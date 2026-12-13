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
runs out, or signing state is lost, the signer uses a stateless 4,635-byte fallback based on a
zero-knowledge proof.

## Results

Witness bytes, excluding transaction framing. From the evaluation table in `paper/hdshrincs.tex`.

| Scheme | View key | Normal spend | Fallback | Unlinkable spends |
|---|---|---:|---:|---|
| Plain SHRINCS | none | 596 | 5,825 | n/a |
| NAEST (FAEST-128f, estimate) | 32 B + seed | 7,210 | same | index space |
| Proof per spend, plus a SHRINCS key (earlier prototype) | 49 | 5,166 | same | index space |
| All-N commitment, N = 1024 (earlier prototype) | 32,800 | 1,062 | 6,178 | 1,024 |
| **HD-SHRINCS, K = 8** | `49 + 16N` | **663** | **4,635** | at most N addresses fast, then fallback |

- Normal spend is 67 bytes over plain SHRINCS. It does not grow with N.
- A fee bump on the same address costs 16 more bytes.
- Fallback is 65 bytes of opening plus a 4,570-byte proof.
- Fallback prove and verify take 50 to 80 ms each through Python (paper, section Evaluation).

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
- a fallback leaf from `(x_i, y_i = F(x_i, R))`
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
    FB[fallback leaf: s_i, x_i, y_i] --> D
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

### 4. Fallback spend (4,635 bytes)

1. The signer opens the fallback leaf: salt, `x_i`, `y_i` and the option root.
2. It attaches a non-interactive proof that it knows `a` with `y = F(x, F(c, a))`. The destination and
   message are absorbed into the proof transcript.
3. The verifier checks the opening against `D_i`, then the proof.

No signing state is used. The prototype proof is VOLE-in-the-Head (FAEST v3, EM-128s parameters) via
libtalos_voleith.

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

Bitcoin helpers live in `hdshrincs/bitcoin.py`, tested by `tests/test_bitcoin.py`.

## Repo layout

| Path | Contents |
|---|---|
| `hdshrincs/pool.py` | The scheme: view key, addresses, signer, both verifiers. |
| `hdshrincs/bitcoin.py` | Bitcoin transaction helpers for the examples (hypothetical witness v2 output). |
| `hdshrincs/zk/engine.py` | ctypes wrapper for the fallback proof. |
| `hdshrincs/zk/proof.c` | The AES relation circuit on libtalos_voleith. |
| `build.sh` | Fetches and builds libtalos_voleith, then `proof.c`, into `.deps/`. |
| `tests/test_pool.py`, `tests/test_bitcoin.py` | Tests and size accounting. |
| `examples/` | Four runnable examples. |
| `lean/` | Lean 4 formalization. See `lean/README.md`. |
| `paper/hdshrincs.pdf`, `paper/hdshrincs.tex` | The paper: scheme, model, theorems, evaluation, limits. |
| `docs/SPEC.md` | Byte-level specification of the lab format. |
| `docs/research/NOTES.md` | Research note. |
| `docs/research/codex/` | Prompts and answers from the second-model checks, including `referee-prompt.md` and `referee-answer.md`. |

## Status

Scope of the theorems: one wallet, classical adversary, random-oracle model.

**Machine-checked in Lean.** Deterministic core only. See `lean/README.md`.

- The case split of the unforgeability theorem, under a second-preimage hypothesis on the hashes.
- The pigeonhole: `N + 1` addresses over `N` anchors share one.
- A projection identity for a fixed assignment of anchors (small, see `lean/README.md`).
- Byte counts.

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
- The proof verifier is not tested against a cheating prover. Tests only show the honest prover
  refusing a wrong witness.
- The anchor signature is a simplified SHRINCS stateful path, not the reference implementation.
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
| HD-SHRINCS fallback | 4,803 | 1,200.75 | 12,008 |

A fee bump adds 16 bytes (16 WU).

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

1. Shrink the fallback proof. Candidates in `docs/research/NOTES.md` and the paper: 4,394 bytes (AES,
   endpoint optimisation, projection), about 2,640 bytes (multivariate quadratic map, parameters not
   validated).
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
- Wuille, BIP32: Hierarchical Deterministic Wallets.

## License

No license chosen yet. `build.sh` fetches libtalos_voleith, which is AGPL-3.0-only, at build time.
It is not vendored.
