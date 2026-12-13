# HD-SHRINCS

Watch-only key derivation for SHRINCS, a hash-based post-quantum signature proposal for Bitcoin.

> **Research prototype. Do not use with funds.**
> Not peer reviewed. No human cryptographic review. The anchor signature is a simplified
> stand-in, not the SHRINCS reference code. The Bitcoin output type used in the examples
> (witness v2, 32-byte program) is hypothetical. No such output type exists.

## Problem and result

BIP32 lets a wallet hand out an extended public key. A holder derives fresh addresses and cannot
spend. SHRINCS has no such thing: only the signer can compute a fresh public key for the stateful
part. HD-SHRINCS gives a watch-only party a view key of `49 + 16N` bytes. From it the party derives
32-byte destinations without the signer, as many as the index space allows (2^32 in the
prototype). Spends are unlinkable to anyone without the view key. A normal spend is a 663-byte witness and uses only hashing. When the pool of one-time anchors
runs out, or signing state is lost, the signer uses a stateless 4,395-byte fallback based on a
zero-knowledge proof. Several fallback inputs of one wallet can share one proof.

## FAQ

Short answers, no cryptography needed. Details are further down and in the paper.

**What does this add?**

An xpub for post-quantum keys. A wallet hands a server a view key. The server derives fresh
addresses and cannot spend. Spends do not link to each other on chain. SHRINCS alone cannot do
this: only the signer can make a new public key.

**Does it need its own soft fork?**

No. Normal spends need only what any SHRINCS deployment on P2MR needs.

| Needed for | Consensus change | Specific to this scheme? |
|---|---|---|
| Normal spends | P2MR outputs (BIP 360, draft) | No |
| Normal spends | A SHRINCS signature opcode. Neither draft defines one yet | No |
| Normal spends | Stack elements above 520 bytes, as any hash-based signature needs | No |
| Unlinkable fallback (optional) | An opcode that checks the fallback proof | Yes |

The derivation itself is a wallet standard, like BIP32. Nodes never see it. To a node, a normal
spend is a script-path spend with an ordinary SHRINCS key in the leaf.

**What if the proof opcode never ships?**

Then the fallback leaf holds a plain hash-based key instead. The normal path is unchanged. The cost:
fallback spends of one wallet link to each other. This repo implements the proof fallback only.

**What if the soft fork ships no SHRINCS opcode at all?**

Then the normal path has no opcode and this scheme does not apply. It needs a stateful or one-time
hash-based signature check. A fork with only a stateless scheme such as SLH-DSA is not enough.

**Why not keep BIP32 on the Schnorr path and add one post-quantum key as backup?**

That works until a quantum computer exists, and an address here can carry a Schnorr leaf too. After
that day:

- The Schnorr leaf is unsafe, so every spend goes through the backup.
- The backup key cannot be re-derived per address. All backup spends of an account show the same
  key and link to each other.
- Each backup spend is a stateless signature of several KB (5,777 bytes with SHRINCS).
- An EC xpub gives a quantum attacker every child private key. Every xpub handed to a server
  becomes a spend key.

This scheme is for that period: post-quantum everyday spends that stay watch-only derivable and
unlinkable.

**What does a spend cost?**

Per input, serialized witness. The first and last two rows are measured (`examples/05_p2mr.py`).

| Input | Witness bytes | vbytes |
|---|---:|---:|
| P2TR key spend | 66 | 57.50 |
| One SHRINCS key in a P2MR leaf, no HD (computed, not built) | 605 | 192.25 |
| HD-SHRINCS normal spend on P2MR | 733 | 224.25 |
| HD-SHRINCS normal spend on P2MR, w = 256 anchors | 477 | 160.25 |
| HD-SHRINCS proof fallback on P2MR | 4,419 | 1,145.75 |

HD costs 128 bytes per spend on P2MR: four 32-byte hashes in the control block.

The w = 256 row costs 8.5 times the verification hashing, and the opcode must accept a signature
parameter set that is not in the SHRINCS draft.

**What is the catch?**

- The view key grows. It is `49 + 16N` bytes for `N` normal-path addresses, 16,433 bytes for 1,024.
  A BIP32 xpub is constant size.
- The signer keeps state: which one-time keys are used. A wallet restored from seed has lost that
  state and must use the fallback for its existing addresses.
- When the `N` are used up, the signer hands out more, or spends fall back.

**Which cryptography does it rely on?**

- Normal spends: SHA-256 only, the same as SHRINCS.
- Proof fallback: also AES-128 and a VOLE-in-the-Head proof. One of the AES assumptions is not
  standard (see Status).
- No elliptic curves, no lattices.

**Can I use it?**

No. It is a research prototype. It is not peer reviewed, the opcodes do not exist, and the anchor
signature is a simplified stand-in for SHRINCS.

## Results

Witness bytes, excluding transaction framing. From the evaluation table in `paper/hdshrincs.tex`.

| Scheme | View key | Normal spend | Fallback | Unlinkable spends |
|---|---|---:|---:|---|
| Plain SHRINCS | none | 596 | 5,825 | n/a |
| NAEST (FAEST-128f, estimate) | 32 B + seed | 7,210 | same | index space |
| Proof per spend, plus a SHRINCS key (earlier prototype) | 49 | 5,166 | same | index space |
| All-N commitment, N = 1024 (earlier prototype) | 32,800 | 1,062 | 6,178 | 1,024 |
| **HD-SHRINCS, K = 8** | `49 + 16N` | **663** | **4,395** | at most N addresses fast, then fallback |

- Normal spend is 67 bytes over plain SHRINCS. It does not grow with N.
- A fee bump on the same address costs 16 more bytes.
- Fallback is 49 bytes of opening plus a 4,346-byte proof. It was 4,635 bytes (65 + 4,570) in format lab-v0.
- Fallback prove and verify take 50 to 80 ms each through Python (paper, section Evaluation).
- With the w = 256 anchor set a normal spend is 407 bytes (477 on P2MR) for 8.5 times the
  verification hashing. Not in the SHRINCS draft. See "Smaller signatures: w = 256 anchors".

## How it works

Parameters: pool size `N`, choices per address `K` (power of two), anchor depth `d`.

### 1. View key

The view key holds `K`, a 32-byte chain code `C`, a 16-byte fallback root `R`, and `N` anchor roots
of 16 bytes each. An anchor is the stateful part of SHRINCS on its own: a small unbalanced tree of
WOTS+C leaves. Anchor secrets and the fallback authority `a` stay with the signer. `R = F(c, a)`
with `F(k, v) = AES128_k(v) XOR v` and `c` a public constant.

### 2. Address derivation

For address `i`, the view key holder computes:

- a salt and `K` distinct pool indices from `PRF(C, ...)`
- one option leaf per index, each hiding its anchor root behind a blind
- a fallback leaf from `y_i = F(salt_i, R)`
- the destination: a hash of the salt, the Merkle root of the `K` option leaves, and the fallback leaf

```mermaid
flowchart TD
    S[salt s_i] --> D
    subgraph OPT[K option leaves]
        L0[leaf 0: pkseed, anchor root, blind]
        L1[leaf 1]
        LK[leaf K-1]
    end
    L0 --> MR[Merkle root]
    L1 --> MR
    LK --> MR
    MR --> D[destination D_i = SHA-256 of s_i, Merkle root, fallback leaf]
    FB[fallback leaf: s_i, y_i] --> D
```

No signer is needed. Byte-level steps are in `docs/SPEC.md`.

### 3. Fast spend (663 bytes at K = 8)

1. The signer picks the anchor by Rule A: a function of the set of pick indices of the address, the
   set of anchors already assigned, and fresh coins. Never by leaf position (leaks pool occupancy)
   and never by anchor contents (orders the revealed seeds). The prototype picks uniformly among
   the unassigned picks.
2. It signs `D_i || message` with that anchor's next leaf.
3. The witness carries the position `j`, the salt, the anchor seed, the blind, the signature, the
   Merkle siblings and the fallback leaf.
4. The verifier recomputes the anchor root from the signature. The root is never sent. It then
   rebuilds the leaf, folds the path and compares with `D_i`.

The verifier needs no view key, no pool and no index.

### 4. Fallback spend (4,395 bytes)

1. The signer opens the fallback leaf: salt, `y_i` and the option root (49 bytes).
2. It attaches a non-interactive proof that it knows `a` with `y = F(salt, F(c, a))`. The destination and
   message are absorbed into the proof transcript.
3. The verifier checks the opening against `D_i`, then the proof.

No signing state is used. The prototype proof is VOLE-in-the-Head (FAEST v3, EM-128s parameters) via
libtalos_voleith. The proof is 4,346 bytes. The size formula is `3642 + 704n` for `n` inputs sharing one proof.

#### Shared proof for several inputs

`Signer.spend_fallback_batch(indices, msg)` returns `n` openings and one proof. The cost is
`49n + 3642 + 704n` bytes.

| Inputs | Shared proof | Separate spends |
|---:|---:|---:|
| 4 | 6,654 | 17,580 |
| 16 | 15,690 | |

A shared proof links its inputs to each other. Spending them in one transaction already does.

### 5. When the pool runs out

- At most `N` addresses can be spent on the fast path. Any `N + 1` fast spends share an anchor, and
  any observer can see that.
- An address with no unused anchor among its `K` picks uses the fallback.
- The signer is present at every spend and can hand the view key holder more anchors then. An
  address derived before a top-up keeps its old picks.
- Simulation at N = 1024, K = 8, no lookahead: 0.04% of spends fall back at 50% pool use, 1.7% at
  80%, 4.0% at 90%.

### 6. Restore from seed

- The view key and all addresses are re-derived from the seed.
- Used leaves are not in the seed, so the restored signer must not use the fast path. It uses the
  fallback for every existing address.
- A new pool needs randomness that is not in the seed. This is the SHRINCS rule for lost state.

## Quick start

```sh
python3 tests/test_pool.py     # fast path, no dependencies
python3 tests/test_bitcoin.py  # Bitcoin helpers
python3 tests/test_p2mr.py     # P2MR encoding
./build.sh                     # builds libtalos_voleith at a pinned commit; needs git, cmake, a C compiler
python3 tests/test_pool.py     # now also runs the fallback path

cd lean && lake build          # Lean proofs
cd paper && tectonic hdshrincs.tex   # paper
```

Without `./build.sh` the fallback tests skip themselves. The fast path then uses a SHA-256 stand-in
for `F`, so addresses differ from a built run.

## Examples

| File | What it shows |
|---|---|
| `examples/01_watch_only_invoices.py` | A merchant server derives invoice addresses from the view key only. |
| `examples/02_spend_and_fee_bump.py` | Builds a spend transaction, its weight and fee. An RBF bump costs 16 more bytes. Compares with P2TR and plain SHRINCS. |
| `examples/03_restore_and_fallback.py` | A seed-only restore must use the stateless fallback. |
| `examples/04_chain_observer.py` | What a chain observer can and cannot link. |
| `examples/05_p2mr.py` | The same addresses as P2MR (BIP 360) script trees with hypothetical opcodes. Witness stack items, fee bump, fallback, size table. |

Bitcoin helpers live in `hdshrincs/bitcoin.py`, tested by `tests/test_bitcoin.py`.

## Repo layout

| Path | Contents |
|---|---|
| `hdshrincs/pool.py` | The scheme: view key, addresses, signer, both verifiers. |
| `hdshrincs/bitcoin.py` | Bitcoin transaction helpers for the examples (hypothetical witness v2 output). |
| `hdshrincs/p2mr.py` | P2MR (BIP 360) encoding of an address, with hypothetical opcodes. |
| `hdshrincs/zk/engine.py` | ctypes wrapper for the fallback proof. |
| `hdshrincs/zk/proof.c` | The AES relation circuit on libtalos_voleith. |
| `build.sh` | Fetches and builds libtalos_voleith, then `proof.c`, into `.deps/`. |
| `tests/test_pool.py`, `tests/test_bitcoin.py`, `tests/test_p2mr.py` | Tests and size accounting. |
| `examples/` | Five runnable examples. |
| `lean/` | Lean 4 formalization. See `lean/README.md`. |
| `paper/hdshrincs.pdf`, `paper/hdshrincs.tex` | The paper: scheme, model, theorems, evaluation, limits. |
| `docs/SPEC.md` | Byte-level specification of the lab format. |
| `docs/research/NOTES.md` | Research note. |
| `docs/research/codex/` | Prompts and answers from the second-model checks, including `referee-prompt.md` and `referee-answer.md`. |

## Status

Scope of the theorems: one wallet, classical adversary, random-oracle model.

**Tested.** Both anchor parameter sets (w = 16 and w = 256) pass the same fast-path tests.

**Machine-checked in Lean.** Deterministic core only. See `lean/README.md`.

- The case split of the unforgeability theorem, under a second-preimage hypothesis on the hashes.
- Tree binding for the P2MR form (sorted branches, unbalanced tree): `script_binding`.
- The pigeonhole: `N + 1` addresses over `N` anchors share one.
- A projection identity for a fixed assignment of anchors (small, see `lean/README.md`).
- Byte counts.

**Not proved for the P2MR encoding.** The two theorems are stated for the native format. Only the
tree-binding step is redone for P2MR.

**Proved on paper only.**

- Every probability bound.
- The hybrids and the adaptive induction of the unlinkability theorem.
- The position lemma (first revealed position is uniform under Rule A).

**Heuristic.** The lower bound on view key size is a heuristic argument, not a theorem. Three
stronger formulations were refuted. The reading that survives is about one security level's worth
of view-key bits per unlinkable spend.

**Assumed or untested.**

- The assumptions in the paper section "Assumptions". The hidden-input AES assumption is
  non-standard: the secret is the plaintext and the varying public value is the key. The standard
  direction costs about 616 more proof bytes.
- A constraint-level tamper test passes: every single-byte change of the witness or of a public `y`
  breaks a circuit constraint (`zk.tamper_survivors` returns 0).
- The proof verifier is still not tested against a cheating prover. Tests only show the honest prover
  refusing a wrong witness.
- The anchor signature is a simplified SHRINCS stateful path, not the reference implementation.
- The unforgeability theorem's signature assumption is stated for the scheme in general. No
  parameter-specific security analysis of w = 256 was done here.
- Signer state is in memory only. A real signer needs durable state before signing.

**Review.** A second model refereed the first draft (`docs/research/codex/referee-answer.md`). It found
errors in the unlinkability theorem, the position lemma, the hash-event count in the unforgeability
theorem and the lower-bound claim. The current paper has the repairs. A second pass on the repaired
paper was cut off by that model's content filter before it wrote a report; the three points visible
in its log are fixed too (paper, section Method). The repaired proofs have not had a complete second
review. No human cryptographic review.

## Bitcoin cost

Per input at 10 sat/vB, from `examples/02_spend_and_fee_bump.py`. The output type is hypothetical.

| Input type | Weight (WU) | vbytes | Fee (sat) |
|---|---:|---:|---:|
| P2TR key spend | 230 | 57.50 | 575 |
| Plain SHRINCS (548 sig + 48 pk) | 765 | 191.25 | 1,913 |
| HD-SHRINCS fast | 831 | 207.75 | 2,078 |
| HD-SHRINCS fallback | 4,563 | 1,140.75 | 11,408 |

A fee bump adds 16 bytes (16 WU).

## Smaller signatures: w = 256 anchors

`Signer(..., wots=pool.W256)` builds anchors with digits of 8 bits: 16 chains of up to 255 steps
instead of 32 chains of up to 15. The default stays `W16`, the SHRINCS draft set. The verifier reads
the set from the first byte of the signature. Byte layout: `docs/SPEC.md`, "Anchor parameter sets".

The same seed gives different anchors and addresses for the two sets.

| | w = 16 | w = 256 |
|---|---:|---:|
| Stateful signature, first leaf | 548 | 292 |
| Native fast witness, K = 8 | 663 | 407 |
| Native fast witness, serialized with length prefixes | 667 | 411 |
| P2MR fast witness, K = 8 | 733 | 477 |
| Per input weight / vbytes, native | 831 / 207.75 | 575 / 143.75 |
| Per input weight / vbytes, P2MR | 897 / 224.25 | 641 / 160.25 |
| Chain hash calls in one verification | 240 | 2,040 |
| Chain hash calls to sign (after grinding) | 240 | 2,040 |
| Chain hash calls to generate one one-time leaf | 480 | 4,080 |
| Signer grinding, expected trials | 65.7 | 748.0 |
| Signer grinding, measured mean over 300 signatures | not measured | 735 |
| Python prototype verify time, one spend | 0.3 ms | 2.0 ms |

Verification time, **estimate**. Assumptions:

- One SHA-256 compression per chain step. The prototype uses two, because its hash labels are long.
- About 118 ns per hash, measured on an Apple M2 Pro with `openssl speed sha256` at 55-byte inputs.
- Chain hashing only. Not measured against Schnorr, so there is no Schnorr comparison here.

| | w = 16 | w = 256 |
|---|---:|---:|
| Chain hashing, one spend | about 0.03 ms | about 0.24 ms |
| Inputs in 1,000,000 vbytes of P2MR spends | about 4,459 | about 6,240 |
| Chain hashing for that block, one core | about 0.13 s | about 1.5 s |

What it costs:

- 8.5 times the verification hashing, and about 11 times the signer grinding.
- It is not in the SHRINCS draft. An opcode would have to accept this parameter set.
- No parameter-specific security analysis was done here (see Status).

## Relation to P2MR and the SPHINCS-backup HD proposal

conduition's "Post Quantum HD Wallets with fallback SPHINCS keys" (bitcoindev, 28 March 2026) keeps
BIP32 for a Schnorr leaf and adds one SPHINCS key per account as a backup leaf of a P2MR (BIP360)
output. That key cannot be rerandomized, so every unhardened child commits to the same one, hidden
until spent by a per-address nonce in the leaf script.

| | SPHINCS-backup proposal | HD-SHRINCS |
|---|---|---|
| Everyday spend | Schnorr, not post-quantum | 663 B hash-based, post-quantum |
| View key | constant size | `49 + 16N` bytes, `N` fast addresses |
| Backup or fallback spend | shared SPHINCS key, hash-only | 4,395 B proof, AES and VOLE-in-the-Head assumptions |
| Backup spends link to each other | yes, same key revealed | no |

- The two fit together. The destination here is a Merkle root over `K` option leaves and one
  fallback leaf, which is the shape of a P2MR output. An option leaf is that proposal's script form:
  a nonce (our blind), then the anchor key.
- Measured, not estimated: `hdshrincs/p2mr.py` encodes the same address as a P2MR script tree and
  `examples/05_p2mr.py` spends it. Fast witness 733 bytes at K = 8 (667 serialized native), 749 after a
  fee bump. Fallback witness 4,419 bytes (4,399 serialized native). The extra bytes are the 50-byte
  leaf script and the control block, which carries 32-byte hashes.
- Both opcodes are hypothetical (`OP_CHECKSHRINCS`, `OP_CHECKHDPROOF`). The option leaf only needs a
  SHRINCS signature-check opcode that accepts a standard 48-byte key. The anchor root goes in the
  stateful-root slot and the blind in the stateless-root slot.
- BIP 342 limits stack elements to 520 bytes. A 548-byte signature and a 4,346-byte proof need that
  limit lifted or worked around, as any hash-based signature opcode would.
- A Schnorr leaf can be added beside the fallback leaf without making the option path longer.
- The fallback leaf can be either kind: a shared hash-based key (no new assumption, larger, links
  fallback spends) or the proof used here (needs its own opcode).

## Limitations

From the paper:

- A break of the proof system or of the one-wayness assumptions lets anyone spend any destination,
  used or not.
- The lower bound on view key size is a heuristic, not a theorem.
- A leaked anchor secret plus the view key endangers the `K/N` fraction of addresses that committed
  to that anchor.
- A new output type with two verifiers is needed. Without the proof path, a Merkle-root output type
  and a SHRINCS opcode suffice.
- As with BIP32, the view key holder sees the whole account.
- Unlinkability excludes amounts, timing, the transaction graph, repeated spends of one
  destination, and the fact that a spend used the fallback.

## Next steps

1. Shrink the fallback proof. Step 1 is done: the fallback went from 4,635 to 4,395 bytes (proof
   4,570 to 4,346, opening 65 to 49), and inputs can share one proof. Remaining options, none done:
   - fewer repetitions with deeper trees (not available under the v3 parameter set: the library's
     tables are compiled for tau = 11)
   - a lower `T_open` than 103 (non-standard parameter, saves 16 bytes per step)
   - other one-way functions (Rain, AIM3, LowMC, MQ), which need a different proof back end and
     new assumptions
2. Cryptanalysis of the hidden-input AES assumption, or switch to the standard direction.
3. Test the proof verifier against a prover that skips its own consistency check.
4. Specify top-up: epochs, index ranges, descriptor format.
5. Human cryptographic review.

## References

- SHRINCS draft BIP, <https://github.com/SHRINCS/shrincs-bip>, commit `9a04e765`.
- nazirk, "Introducing NAEST", Delving Bitcoin topic 3139, November 2026.
- Botta, Pospieszalski, Ragnoli, Ranvier, "ZKPoSP", ePrint 2026/1508.
- Alkadri et al., "Deterministic Wallets in a Quantum World", CCS 2020, ePrint 2020/1149.
- FAEST specification v3.0, <https://faest.info>.
- conduition, "Post Quantum HD Wallets with fallback SPHINCS keys", bitcoindev, 28 March 2026.
- Wuille, BIP32: Hierarchical Deterministic Wallets.

## License

No license chosen yet. `build.sh` fetches libtalos_voleith, which is AGPL-3.0-only, at build time.
It is not vendored.
