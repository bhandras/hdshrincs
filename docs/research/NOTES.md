# HD-SHRINCS research log

> Historical experiments and review notes follow in chronological order. Early sizes, file
> names and proof claims refer to earlier versions. For the current design see the
> [guide](../DESIGN.md), [measurements](../COSTS.md) and [proof coverage](../PROOFS.md).
> The [codex directory](codex/) keeps the original prompts, reports and simulation code.

"The gist" below means an earlier private prototype from the same line of work. Its `hidden/` circuit is `hdshrincs/zk/proof.c` here.

Research note, 2026-12-13. Continues the gist handoff. Text outside the Result table and the last entries describes lab-v0 (fallback 4,635 B, statement `(x, y)`). See the lab-v1 entry at the end. Experimental, unaudited, synthetic keys only.

## Result

Combine two things the earlier thread already had, each fixing the other's weakness.

| | xpub | Normal spend | Fallback spend | Unlinkable spends |
|---|---:|---:|---:|---|
| Plain SHRINCS (no xpub) | n/a | 596 B | 5,825 B | n/a |
| NAEST, FAEST-128f (their estimate) | 32 B + seed | 7,210 B | same | index space |
| Gist `hidden/` direct | 49 B | 5,166 B | same | index space |
| Gist `privacy/`, N = 8 | 288 B | 838 B | 5,954 B | 8 |
| Gist `privacy/`, N = 1024 | 32,800 B | 1,062 B | 6,178 B | 1,024 |
| **This note, K = 8** | **49 + 16N B** | **663 B** | **4,395 B** | **at most N addresses fast, then fallback** |

- Normal spend is 67 B over plain SHRINCS (+11%). It does not grow with N.
- Fallback is smaller than SHRINCS's own stateless fallback (5,777 B) and is unlinkable and stateless.
- Both numbers are measured end to end by the prototype here. The fallback is 49 B of opening plus a 4,346 B proof from the gist's circuit, modified (lab-v1, see the entry "Shrinking the fallback proof, step 1"; lab-v0 was 65 B plus 4,570 B) (`hdshrincs/zk/proof.c`, direct mode, 1 input), bound to the address and the transaction digest. Prove and verify each take about 50 to 70 ms on this Mac, through Python.
- The fallback is not a per-spend cost. It is used only when an address has no unused anchor, or after a seed-only restore.

## Why two paths

There are two floors. Neither path alone gets under both.

**Hash-only floor: about 16 B of xpub per unlinkable spend.**
Jonas Nick's objection to NAEST + SHRINCS stateful is the same fact: only the signer can compute a fresh stateful public key. So the viewer must be handed each fresh root in advance. A root revealed twice links the two spends, because every node recomputes it during verification.

Status of this as a theorem (Codex, two rounds, see `docs/research/codex/lb-answer.md` and `docs/research/codex/lb2-answer.md`):

- Not a clean unconditional theorem. Codex found two counterexamples. Both only work when the adversary has a smaller hash budget than the honest wallet (verification or key generation made artificially expensive). Neither survives a real adversary.
- Conditional bound that does hold: `S ≥ N(λ − log2(Q·L)) − log2(1/p0)`. Conditions: the value linking the signer's secret part to the address is a full-width hash output the viewer can list but never computed, and independent wallets' verification traces do not overlap. Every Lamport/WOTS/Merkle/XMSS/SPHINCS-style design meets them.
- Open: prove it for adversaries whose budget exceeds the cost of the honest algorithms. I expect it holds. Not needed for the design choice.

**Zero-knowledge floor: about 2.3 to 2.6 KB per proof.**
Codex reconstructed the gist's proof sizes exactly from the FAEST v3 formula (`docs/research/codex/zk-answer.md`):

- Measured: `3,690 + 880·n` bytes for n inputs. Fixed part is 2,586 B of body plus a 48 B library header. 1,648 B of that is GGM tree openings.
- No published transparent post-quantum proof gets this relation under 2 KB. Zero-witness intercepts: 2,311 B (VOLEitH, degree 2), 2,292 B (TCitH).

So: hash-only is small but budgeted by xpub size. ZK has no pool budget but costs 2.6 to 4.6 KB. Use hash-only for the common case and ZK when the budget runs out or state is lost.

## Scheme

Signer secrets per account: chain code `C` (32 B), authority `a` (16 B), one secret per anchor.

**Anchor.** A small independent unbalanced XMSS tree, the SHRINCS stateful part on its own. Depth 3 gives 4 signatures (first spend plus 3 fee bumps). Its root is 16 B. Its `pkseed = PRF(C, pkseed, t)[:16]` for anchor index `t`.

**xpub.** `K ‖ C ‖ R ‖ T_0 … T_{N-1}`. `R = F(c, a)` is the fallback root. `T_a` are anchor roots. 49 + 16N bytes.

**Address i** (viewer alone, K + 2 PRF calls and about 2K hashes):

```text
salt      = PRF(C, salt, i)                      16 B, revealed at spend
picks     = K distinct pool indices from PRF(C, pick, i)
leaf_j    = H16(salt, j, pkseed_a, T_a, blind_ij)   a = picks[j], blind_ij = PRF(C, blind, i, j)
x, y      = PRF(C, x, i), F(x, R)
fb_leaf   = H16(salt, x, y)
D_i       = SHA256(salt ‖ MerkleRoot16(leaf_0..leaf_{K-1}) ‖ fb_leaf)     32 B
```

**Fast spend** (663 B at K = 8): mode, j, levels (3) ‖ salt, pkseed, blind (48) ‖ stateful signature on `D_i ‖ tx` (548, +16 per fee bump) ‖ log2 K siblings and fb_leaf (64).
Verifier recomputes the anchor root from the signature, then the leaf, then the path, and compares with `D_i`. It needs no pool and no index.

**Fallback spend** (4,635 B): salt, x, y, option root (65) ‖ proof of knowledge of `a` with `R = F(c, a)` and `y = F(x, R)`, bound to the tx digest (4,570). `F(k, v) = AES_k(v) ⊕ v` with public key, as in the gist's `hidden/proof.c`. The proof is the signature. No SHRINCS key or signature is needed on this path.

**Why spends do not link.**

- Each fast spend reveals one anchor root, used for one address only.
- Unopened options are hidden behind per-leaf blinds, so a root seen in one spend cannot be tested against another address.
- The fallback reveals `(x, y)` only. `R` stays inside the proof.
- Same-transaction inputs are already linked. Nothing here changes that.

**Why K choices instead of all N.** The gist's `privacy/` design committed every address to all N trees. That costs 32·log2(2N) B per spend. K = 8 random picks cost 64 B flat and still use most of the pool (next section).

## Pool sizing

Codex simulation, 1,024 trials per cell, N in {256, 1024, 4096} (`docs/research/codex/alloc-answer.md`, `docs/research/codex/simulate.py`). Fraction of spends forced to the fallback, K = 8, N = 1024:

| Pool used | No lookahead, random free pick | All UTXOs known, matching |
|---:|---:|---:|
| 50% | 0.04% | 0.00% |
| 80% | 1.7% | 0.003% |
| 90% | 4.0% | 0.009% |
| 100% | 7.7% | 0.03% |

- K = 3 is enough if the wallet plans with a matching over its known UTXOs. K = 6 is the minimum with no lookahead for "under 5% fallbacks at 80% use". K = 8 has margin either way and costs 16 B over K = 4.
- Closed form with no lookahead: `du/dα = 1 − u^K`.
- Sharing one anchor across inputs of one transaction almost never works at small K (needs a common pick). Not worth designing for.

Expected witness at 80% pool use, K = 8, no lookahead: `0.983·663 + 0.017·4,635 ≈ 730 B`.

**Top-up.** The signer is present at every spend, so it can hand the viewer new anchors then. Addresses derived before a top-up keep their old picks. So N only has to cover addresses issued between two signer contacts that will be spent. Example sizes: 256 anchors = 4.1 KB, 1,024 = 16.4 KB, 4,096 = 65.6 KB.

## Shrinking the fallback

From `docs/research/codex/zk-answer.md`. Only the first row is measured.

| Option | 1 input | Per extra input | Added assumption | Status |
|---|---:|---:|---|---|
| AES, as in gist | 4,570 | 880 | AES one-way in public-key feed-forward mode | measured |
| AES, affine endpoints (drop last state block) | 4,394 | 704 | same | Codex projection |
| Rain-3 or AIM3 | 3,252 | 320 | newer ciphers, less analysis | projection |
| MQ-160, degree 4 | 2,641 | 0 | random MQ, reused hidden input | projection, parameters not validated |

- AES with the endpoint trick is the safe next step: 176 B saved, no new assumption.
- MQ is the only route near the floor. One hidden `R` then appears in many public quadratic systems. Codex flags that about 65 outputs give enough equations to linearize a 128-bit `R`. That needs its own analysis before use.
- One proof shared by all inputs of a transaction: AES drops under 2 KB per input at 4 inputs. Needs a cross-input witness rule in consensus.

## What is checked and what is not

| Claim | Status |
|---|---|
| Viewer derives addresses without the signer | tested (`tests/test_pool.py`) |
| Fast spend verifies, 663 B at K = 8 | tested |
| Tampered witness, wrong message, wrong address rejected | tested |
| Viewer with all roots and blinds cannot substitute its own anchor | tested |
| Fee bump reuses the anchor, +16 B | tested |
| No shared 16-byte field or recomputed root across 24 spends | tested. Not a proof of unlinkability |
| Pool exhaustion falls back, fallback openings share nothing | tested |
| Fallback spend verifies with the real proof, 4,635 B | tested |
| Fallback rejects other message, other address, flipped bytes, proof moved between addresses | tested |
| Fallback works from a fresh signer with no state after the pool is empty | tested |
| Fallback proofs are randomized and share only format constants | tested |
| A wrong witness (R itself, zeros, another wallet's authority) gives no proof | honest prover refuses. The verifier is not tested against a prover that skips its own check. That rests on the library |
| Formal unforgeability and unlinkability | not done |
| Lower bound | conditional, see above |

Prototype deviations from SHRINCS:

- `hdshrincs/pool.py` reimplements WOTS+C and the unbalanced tree with the SHRINCS byte layout but simplified tweaks. It is not the reference code.
- `H_msg` is keyed with `pkseed` but not the tree root, because the root is recomputed and never sent.
- `F` is the real AES step (`AES128_k(v) XOR v`) once `./build.sh` has run. Without the build the fast path runs with a SHA-256 stand-in, and addresses differ.
- The proof library is libtalos_voleith at f5cd17b2, AGPL-3.0-only, same pin as the gist.

## Risks

- **Fallback assumptions.** A break of the proof system or of AES in this mode lets anyone spend any address, used or not. That is a wider assumption set than SHRINCS. Hash-only alternative: make the fallback a pooled SLH-DSA key. 5.8 KB, and linkable once the pool is spent.
- **State.** Used anchors must be recorded durably before signing. After a seed-only restore, use the fallback for all old addresses. A new pool needs fresh randomness that is not in the seed. Same rule as SHRINCS.
- **16-byte nodes.** Second-preimage only, salted per address. Multi-target accounting across all addresses and all users still has to be written down.
- **xpub leak.** Whoever holds the xpub sees the whole account. Same as BIP32.
- **Consensus.** Needs a new output type with two checks: anchor path and the proof. Without the proof path, P2MR plus a SHRINCS opcode is enough (each option is a script leaf).
- Jonas Nick's points on FAEST complexity and verify time apply to the fallback.

## Sources read

- NAEST post and thread, delvingbitcoin.org/t/3139. Two nested AES in FAEST-128f, 7,210 B estimate. FAEST-EM-128s base is 3,498 B. No measured nested benchmark. Jonas Nick mentions a 3.3 KB SHRINCS+ stateless variant.
- ZKPoSP / QBIP32, ePrint 2026/1508. Binius64 proofs, 0.28 MB per signature. No unlinkability definition. Not relevant to witness size.
- SHRINCS draft at commit 9a04e765. n = 16, w = 16, 32 chains, stateful minimum 548 B, stateless 5,777 B.

## Run

```sh
./build.sh              # optional, needed for the fallback path
python3 tests/test_pool.py
```

## Codex usage

Four `codex exec` runs with `gpt-6.3-astra`, high effort. No refusals. Prompts are in `docs/research/codex/*-prompt.md`. Each asks one math question with neutral terms (soundness, distinguishing advantage, proof size, allocation) and no systems context.

## Next steps

1. Done: real proof wired into the fallback, 4,635 B confirmed.
2. Apply the affine-endpoint change to `hdshrincs/zk/proof.c` and re-measure. Target 4,394 B.
3. Write the unlinkability game and the reduction for the fast path, with multi-target counts.
4. Specify top-up: epochs, index ranges, descriptor format.
5. Add a test with a prover that skips its self-check, to exercise verifier soundness directly.
6. Decide whether MQ for the fallback is worth the assumption.

## 2026-12-13: Found while writing the formal model

- **Leaf-position leak.** With a "first free" anchor rule, the revealed position `j` is biased toward 0 in a fresh wallet and away from 0 in a used one. That leaks how full the pool is. Fixed: the signer picks uniformly among the free anchors. Test: `test_revealed_position_is_uniform` in `tests/test_pool.py`.
- **Hidden-input assumption on AES.** The fallback needs `F(x, F(c, a))` to look random with the secret as the plaintext and the varying public value as the key. That is not a standard AES assumption. The standard direction costs about 616 more proof bytes.
- **Multi-target loss in one-wayness.** The inner key `c` is a public constant shared by all wallets. An adversary holding `u` view keys tests one guess against `u` targets, so the one-wayness term grows to about `u*q/2^128`.
- **Allocation rule must not read anchor contents.** Referee counterexample: choosing the smallest unused `pkseed` orders the revealed seeds of one wallet, so independent wallets are distinguishable. The rule may read only the set of pick indices, the assigned set and fresh coins (paper, Rule A).
- **Lower bound refuted a third time.** A hash-prefix scheme (view key stores `lambda/4`-bit prefixes of hashes of secrets) gets `S = N*lambda/2` and breaks the counting claim. See `docs/research/codex/referee-answer.md`, section 5. The paper now presents it as a heuristic in terms of the security level.
- **Lean hypothesis weakened.** From global injectivity of the hashes to a second-preimage form (`TreeHash.Binds`, `Prims.Binds`): no other input hashes to a digest of the target address.

## 2026-12-13: Shrinking the fallback proof, step 1

Format lab-v1. One input, witness bytes:

| | lab-v0 | lab-v1 |
|---|---:|---:|
| Opening | 65 | 49 |
| Proof | 4,570 | 4,346 |
| Fallback witness | 4,635 | 4,395 |

Saving: 240 bytes.

Three changes:

- The outer AES no longer commits its round-10 state. Its ciphertext is `y ^ R`, affine in a public value and in committed wires, so the last round pair is checked against that expression. Proof witness is 160 bytes for one input (was 176). Saves 11 x 16 = 176 bytes.
- The 48-byte library header is not sent. The verifier rebuilds it from the circuit and the parameter set. Saves 48 bytes.
- The fallback statement is `(salt, y)` with `y = F(salt, R)`. The separate `x` is gone. The opening is 49 bytes, was 65. Saves 16 bytes.

Proof size formula: `3642 + 704n` for `n` pairs sharing one authority (was `3690 + 880n`). Witness is `96 + 64n` bytes. Measured: n = 1: 4,346; n = 2: 5,050; n = 4: 6,458; n = 8: 9,274; n = 16: 14,906.

Shared proof (`Signer.spend_fallback_batch`, `pool.verify_fallback_batch`): `n` fallback inputs of one wallet cost `49n + 3642 + 704n` bytes.

| Inputs | Shared proof | Separate spends |
|---:|---:|---:|
| 4 | 6,654 | 17,580 (4 x 4,395; was 4 x 4,635 = 18,540) |
| 16 | 15,690 | |

A shared proof links its inputs to each other. Spending them in one transaction already does.

Test hook: `zk.tamper_survivors(pairs, authority)` tries every single-byte change of the witness and of each public `y` against the circuit constraints. It returns 0 for the honest statement. The verifier is still not tested against a cheating prover.

Considered and not done:

- Fewer repetitions with deeper trees. Not available under the v3 parameter set, because the library's CRT tables are compiled for tau = 11.
- Lower `T_open` below 103. Would save 16 bytes per step, but is a non-standard parameter.
- Other one-way functions (Rain, AIM3, LowMC, MQ). They need a different proof back end and new assumptions.

## 2026-12-13: P2MR encoding

`hdshrincs/p2mr.py` expresses an address as a BIP 360 script tree: `K` option leaves (50 bytes, `OP_CHECKSHRINCS`, hypothetical) and one fallback leaf (34 bytes, `OP_CHECKHDPROOF`, hypothetical). Tests: `tests/test_p2mr.py`. Example: `examples/05_p2mr.py`. Details: `docs/SPEC.md`, section "P2MR encoding (lab-v1)".

| Witness | Native | P2MR |
|---|---:|---:|
| Fast, K = 8 | 667 (663 item + 4) | 733 |
| Fast after one fee bump | 683 | 749 |
| Fallback | 4,399 (4,395 item + 4) | 4,419 |

- Fast P2MR items: signature 548, script 50, control block 129 (4 path hashes).
- Fallback P2MR items: proof 4,346, script 34, control block 33 (1 path hash).
- Per input: P2MR fast 897 WU (224.25 vB) against 831 WU (207.75 vB) native. P2MR fallback 4,583 WU (1,145.75 vB) against 4,563 WU (1,140.75 vB).
- The BIP 341 leaf hash vector passes.
- BIP 342 caps stack elements at 520 bytes. The signature and the proof exceed it.

## 2026-12-13: Where more bytes could come from

Five size questions went to a second model (`docs/research/codex/size-prompt.md`, answer in
`size-answer.md`). Its citations are not checked. The numbers marked "recomputed" were recomputed
here by counting digit vectors and binomials. Only the w = 256 row is implemented (see the entry
"w = 256 anchors, built" below).

**Fast spend (663 bytes native).**

| Change | Spend | Verification chain calls | Signer grinding trials | Status |
|---|---:|---:|---:|---|
| Today: w = 16, 32 chains, S = 240 | 663 | 240 | 66 | built |
| w = 256, 16 chains, S = 2,040 | 407 | 2,040 | 748 | built, see below |
| w = 1,024, 13 chains, S = 6,265 | 359 | 7,034 | 2,606 | recomputed |
| Drop the salt, 16-byte tag in the address | 16 less | same | same | native format only |

- The chain parameter is the only large lever. It trades signature bytes for verifier hashing, about
  8.5x at w = 256. It needs a signature opcode that accepts that parameter set.
- P2MR has no salt already, so the last row does not apply there.
- Smaller than 13 chains is possible on paper (12 chains with forced zero bits, 208 bytes) at
  several hundred thousand grinding trials per signature. Not practical for a hardware signer.

**Native format, collision resistance.** Inner nodes are 16 bytes. Someone who creates an address
can find two openings of one slot in about 2^64 work. The theorems assume an honest wallet, so they
are unaffected, but a multi-party script built on the native format would not be safe. The P2MR
encoding uses 32-byte nodes and does not have this limit.

**Proof fallback (4,346 bytes).**

- Keep AES. Rain was designed for one pair per key. AIM2's analysis excludes repeated evaluations
  under one secret. We need many pairs under one secret, so the smaller ciphers have no supporting
  analysis for this use.
- Lower opening cap: T = 100 saves 48 bytes at about 3x challenge grinding, T = 96 saves 112 bytes at
  about 20x. Model estimates from sampling, not rerun here.
- A degree-14 AES circuit would cost 528 bytes per extra statement plus 385 once. It pays off from
  three statements. It needs a new proof instantiation.

**Hash-only fallback with a few-time key.** Sizes for a stateless signature that stays at 128 bits
for at most r signatures, 16-byte hashes (bounds recomputed, path-length and grinding figures not):

| r | Scheme | Bytes | Bits at r / 2r / 4r |
|---:|---|---:|---|
| 1 | FORS+C (6 trees of height 18, 20 forced bits) | 1,840 | 128 / 122 / 116 |
| 8 | PORS+FP (t = 3,962,086, k = 8, m = 117) | 2,016 | 128 / 119 / 111 |
| 64 | PORS+FP (t = 4,532,059, k = 10, m = 149) | 2,560 | 128 / 117 / 107 |

- About half the size of the proof and hash-only. Security falls slowly when r is exceeded, which is
  what a signer without state needs.
- Costs: key generation hashes millions of leaves per key, signing grinds up to about a million
  trials, the view key carries one more root per key, and two spends under the same few-time key
  link to each other. It also needs its own opcode.

**No new opcode at all.** Put a real stateless root in the stateless-root slot of each option leaf,
so each anchor is a complete SHRINCS key, and hide the leaf with a separate nonce. A signer without
state then uses the SHRINCS stateless signature (5,777 bytes) through the same opcode. A fallback
spend links to whichever address used that anchor on the fast path, not to the whole account. The
view key doubles. Not built, not analysed.

## 2026-12-13: w = 256 anchors, built

`Signer(..., wots=pool.W256)` selects a second anchor parameter set: 8-bit digits (the 16 digest bytes
in order), 16 chains of 255 steps, target sum 2040, signature kind byte `0x02`. Default is still
`W16`. Hash labels get the suffix `256`. The account derivation appends the kind byte, so the same
seed gives different anchors. The verifier reads the set from the first signature byte and rejects
unknown kinds. Layout: `docs/SPEC.md`, "Anchor parameter sets". Not in the SHRINCS draft. An opcode
would have to accept this parameter set.

Measured (tests or a measurement run):

| | w = 16 | w = 256 |
|---|---:|---:|
| Stateful signature, first leaf | 548 | 292 |
| Native fast witness, K = 8 | 663 | 407 |
| Native fast witness, serialized with length prefixes | 667 | 411 |
| P2MR fast witness, K = 8 (signature, 50-byte script, 129-byte control) | 733 | 477 |
| Per input weight / vbytes, native | 831 / 207.75 | 575 / 143.75 |
| Per input weight / vbytes, P2MR | 897 / 224.25 | 641 / 160.25 |
| Chain hash calls in one verification | 240 | 2,040 |
| Chain hash calls to sign (after grinding) | 240 | 2,040 |
| Chain hash calls to generate one one-time leaf | 480 | 4,080 |
| Signer grinding, expected trials (exact count) | 65.7 | 748.0 |
| Signer grinding, measured mean over 300 signatures | not measured | 735 |
| Python prototype verify time, one spend | 0.3 ms | 2.0 ms |

Weight is 164 + serialized witness bytes (41 non-witness bytes x 4).

Verification time, **estimate**. Assumptions:

- One SHA-256 compression per chain step. The prototype uses two because its labels are long.
- About 118 ns per hash: Apple M2 Pro, `openssl speed sha256`, 55-byte inputs.
- Chain hashing only. Not measured against Schnorr.

| | w = 16 | w = 256 |
|---|---:|---:|
| Chain hashing, one spend | about 0.03 ms | about 0.24 ms |
| Inputs in 1,000,000 vbytes of P2MR spends | about 4,459 | about 6,240 |
| Chain hashing for that block, one core | about 0.13 s | about 1.5 s |

- Saving: 256 bytes per normal spend. Cost: 8.5 times the verification hashing, about 11 times the
  signer grinding.
- Both parameter sets pass the same fast-path tests. The unforgeability theorem's signature
  assumption is stated for the scheme in general. No parameter-specific security analysis of w = 256
  was done.
- Not built: w = 1,024.

The SHRINCS draft names this lever and declines it. Source: draft `main`, commit aba7b302,
2026-12-13, `SHRINCS.md`, rationale "Why these specific parameters?". Raising `WOTS_C_CHAIN_BITS`
lowers `WOTS_C_CHAIN_COUNT`. The draft rejects it because key generation and signing cost rise, and
worst-case verification cost per signature byte rises above that of the stateless component. Our
numbers:

| | Chain calls | Signature bytes | Calls per byte |
|---|---:|---:|---:|
| w = 16 | 240 | 548 | 0.44 |
| w = 256 | 2,040 | 292 | 7.0 |

About 16 times more per signature byte.

## 2026-12-13: hash-only fallback, built

`hdshrincs/hashonly.py` and `hdshrincs/stateless.py`. Tests: `tests/test_hashonly.py`. Example:
`examples/06_hash_only.py`. Layout: `docs/SPEC.md`, "Hash-only mode on P2MR".

**Design.** The same P2MR addresses. The fallback leaf is a SHRINCS key instead of a proof leaf. The
only consensus pieces are P2MR and one SHRINCS signature opcode (`OP_CHECKSHRINCS`, hypothetical). No
proof, no AES, no second opcode.

- Fallback leaf: `0x30 || pk_seed_m || stateless_root_m || blind_i || OP_CHECKSHRINCS`, 50 bytes, the
  template of an option leaf. It is a SHRINCS key with the stateful part disabled: the blind sits in
  the stateful-root slot and nobody can make a stateful signature that recomputes to it. An option
  leaf is the mirror image: the blind sits in the stateless-root slot.
- The wallet has `M` stateless keys. Address `i` uses `m = PRF(C, "slpick", i) mod M`.
  `pk_seed_m = PRF(C, "slseed", m)[:16]`, `blind_i = PRF(C, "slblind", i)[:16]`.
- View key: `K (1) || C (32) || N (2) || M (2) || N anchor roots || M stateless roots`, `37 + 16(N + M)`
  bytes. No proof root.
- `OP_CHECKSHRINCS` takes either signature kind for the 48-byte key, as the draft's `shrincs_verify`
  does. First byte `0xFF` is stateless: checked against the stateless-root slot, with the
  stateful-root slot prepended to the message. Any other kind is stateful: checked against the
  stateful-root slot.
- The stateless signature is a stand-in with the draft's parameters (FORS k = 10, a = 13; d = 5 XMSS
  layers of height 9; WOTS-TW w = 16, 32 + 3 chains). 5,777 bytes. Not the reference code.
  Signatures do not interoperate. Budget of the draft's set: 2^40 signatures per key.

**The two fallback leaves.**

| | Proof leaf | SHRINCS stateless leaf |
|---|---|---|
| Fallback witness | 4,419 | 5,866 |
| Assumptions | SHA-256, AES-128, VOLE-in-the-Head | SHA-256 only |
| Opcodes beyond the SHRINCS signature check | one (`OP_CHECKHDPROOF`) | none |
| Fallback spends link to each other | never | when they share one of the `M` keys |
| View key | `49 + 16N` | `37 + 16(N + M)` |
| Signing state needed | no | no |

**Linking.** A fallback spend reveals `pk_seed_m` and the stateless root.

| Spends | Linked? |
|---|---|
| Two fallback spends, same key of the `M` | yes |
| Two fallback spends, different keys | no |
| Fallback spend and fast spend | never |

Expected linked pairs for `F` fallback spends: `F(F-1)/(2M)`.

| Fallback spends | `M` | Expected linked pairs | Chance of no link |
|---:|---:|---:|---:|
| 10 | 1 | 45 (all link) | 0 |
| 10 | 64 | 0.70 | 0.48 |
| 10 | 1,024 | 0.044 | 0.96 |
| 100 | 1,024 | 4.8 | |

**Measured.**

| | Value |
|---|---|
| Stateless signature | 5,777 bytes |
| P2MR fallback witness | 5,866 bytes. Per input 6,030 WU, 1,507.50 vB |
| P2MR fast witness | 733 bytes, 749 after one fee bump, 477 with w = 256 |
| View key, N = 1,024, M = 64 | 17,445 bytes (proof mode: 16,433) |
| View key, N = 1,024, M = 1,024 | 32,805 bytes |
| Stateless key generation | 287,743 hash calls, 0.23 s in Python |
| Stateless signing | 1,398,253 hash calls, about 1.1 to 1.2 s in Python |
| Stateless verification | about 1,560 hash calls (1,526 to 1,601 over 4 signatures), 1.3 ms in Python |

**Rejected: a real stateless root in every option leaf.** Each anchor would be a full SHRINCS key
(anchor root in the stateful slot, a real stateless root in the stateless slot), hidden by a separate
nonce, with no fallback leaf. Computed, not built: fast witness 719 bytes (14 less), fallback 5,948
bytes, view key `37 + 32N`. Rejected for three reasons:

- A fallback spend would link to the address that used that anchor on the fast path.
- Every anchor would need a stateless key generation (287,743 hash calls each).
- The view key doubles.

This is the "No new opcode at all" idea from the entry "Where more bytes could come from". The built
design keeps the anchors as they were and adds `M` shared stateless keys, so a fallback spend links
only to other fallback spends of the same key.

**Not done.** No theorem is restated for this mode. The linking claim is argued informally. The
stateless stand-in is not the SHRINCS reference.

## 2026-12-13: hash-only mode, proofs and referee pass

Paper section "Security of the hash-only mode". Lean: `lean/HdShrincs/HashOnly.lean`.
Referee prompt and report: `docs/research/codex/referee-hashonly-prompt.md`, `referee-hashonly-answer.md`.

What is proved (paper, one wallet, classical adversary):

- W-UF. Bound: anchor signature + stateless signature + disabled slots + PRF
  + `(I(K+1))^2 / 2^129` + `q_H^2 / 2^257`. Hypothesis: at most 2^40 fallback signatures per
  stateless key.
- W-UNL up to stateless keys. Bound: `(2 q_a + 3) Adv_prf + (2 q_a q_H + (q_a (K+1))^2) / 2^128`.
  Uses no signature assumption. The ideal game shares the `M` stateless keys between addresses and
  nothing else.
- Lean: an accepted witness for a fresh (index, message) pair is a fresh anchor signature, a fresh
  stateless signature, or a signature that hits a blind slot. Axioms: `propext`.

What the referee (astra 6.3, high) found, all repaired:

| Finding | Kind | Repair |
|---|---|---|
| Hash term missed a collision on the signed-message hash: find `S(l, m) = S(l, m')`, get a spend of `m`, present it for `m'` | wrong bound | `Bad` is now any collision among queried inputs, `q_H^2 / 2^257` |
| 2^40 signing limit used inside the reduction but not a hypothesis | missing hypothesis | added to the theorem |
| PRF evaluation count not specified | presentation | `q_gen`, defined in the theorem |
| "At most one leaf per seed per address" fails when two seeds collide | gap | charged in the bad-pair event |
| "Equal scripts need equal blinds" is false across leaf types | gap | bad-pair table: one 2^-128 event per pair |
| Expected linked pairs `F(F-1)/(2M)` wrong for repeated spends of one address | wrong claim | stated for distinct addresses |
| Path length shows leaf depth when `K` is not a power of two | gap | position lemma cited |
| Lean `Break` did not mention the submitted witness | formalization gap | `Break` is now indexed by index, message and witness |
| "Only a view-key holder" too strong for the slot attack | presentation | reworded: opened leaves show their blind |

Not accepted as stated: the referee's `(q_a + 1) Adv_prf`. The prototype derives anchor and
stateless secrets with further PRF keys, so the paper keeps `2 q_a + 3`.

New finding from the proof, not from the referee: the blind slots are a multi-target search for a
view-key holder (`2^128 / lambda`). README, "Blind slots". The constant-slot leaf fixes it for 18
bytes per spend. Not built.

Checked here: Lean builds, no `sorry`. For the stateful verifier, the root of a self-made key
depends on the free node and not on the message (2 messages x 2 node values gave 2 roots).
Not checked: the stateless half of the matching strategy (argued, not run). The repaired proofs
were not refereed again. The referee's own alternative derivations were read, not re-derived line
by line.

## 2026-12-13: blind moved out of the root slots

Fixes the multi-target search found in the entry above. Source: `hdshrincs/p2mr.py`
(`key_script`, `parse_key_script`), `hdshrincs/hashonly.py`.

Before: the blind sat in the unused root slot of the 48-byte key.
Now: `<blind> OP_DROP <pk_seed || sl_root || sf_root> OP_CHECKSHRINCS`, 68 bytes, with the unused
slot set to `zeros(16)`.

- Option leaf: `sl_root = zeros(16)`, `sf_root` = anchor root.
- Hash-only fallback leaf: `sl_root` = stateless root, `sf_root = zeros(16)`.
- The blind is in the leaf hash and used for nothing else.
- The stateless signature signs `zeros(16) || signed_msg`. The verifier is unchanged: it prepends
  whatever is in the stateful-root slot.

Why it works: both verifiers compare a recomputed root with the slot. The slot is now the same
constant in every leaf, so a self-made key has one target per seed, not one per leaf.
`Adv_slot <= q_H / 2^128`, with no factor for addresses, anchors or keys.

Cost, measured:

| | Before | After |
|---|---:|---:|
| Key leaf script | 50 | 68 |
| P2MR fast, K = 8 | 733 | 751 |
| P2MR fast after one fee bump | 749 | 767 |
| P2MR fast, w = 256 | 477 | 495 |
| P2MR hash-only fallback | 5,866 | 5,884 |
| P2MR proof fallback | 4,419 | 4,419 |

Alternatives not taken:

- Per-address seeds. Would also give one target per seed, but the seed is what lets an anchor be
  shared by the addresses that picked it.
- A 32-byte blind in the pushed item. Would lower the script-collision term of the W-UF bound
  (`(I(K+1))^2 / 2^129`, about 2^-59 for the full 2^32 index space). Costs 16 more bytes. Not done.

Other changes that follow:

- P2MR addresses from before this change are not valid any more. The signed-message tag is still
  `HdShrincs/p2mr/lab-v1`. The leaf hash differs, so old and new signatures cannot be confused.
- Two tests compared 16-byte windows of witnesses and now cut out the public constant first.
- Paper: scheme description, the slot assumption and remark, cases (b) to (d) and hybrid H2 of the
  hash-only theorems. These edits came after the referee pass.
- Lean: `Script` has a `blind` field, `Sizes.lean` has `keyScript = 68`.

Checked: 24 / 8 / 18 / 13 tests, all six examples, `lake build`. New tests:
`test_option_leaf_slots`, `test_old_leaf_shape_is_rejected` (P2MR), `test_fallback_leaf_slots`,
`test_self_made_key_does_not_fit_a_slot` (hash-only).
Not checked: nobody has refereed the changed proofs. The stateless half of the search on the old
leaf was argued, not run.

## 2026-12-13: second referee pass on the hash-only proofs

Prompt and report: `docs/research/codex/referee-hashonly2-prompt.md`, `referee-hashonly2-answer.md`.
The referee (astra 6.3, high) got the current section and Lean files, not the first report.

Verdict: both bounds stand. No missing probability term. Lean statement correct and not vacuous.

| Finding | Kind | Repair |
|---|---|---|
| Slot reduction generated its own wallet, but the slot game supplies the wallet | proof gap | reduction runs on the supplied wallet |
| H2 missed a guess of a leaf script made before that leaf is opened and checked afterwards | proof gap | the event is now "query before first opening"; same `q_a q_H / 2^128` |
| Rule A did not say the chosen anchor is unassigned | missing hypothesis | added to Rule A. `Signer._take` already does this |
| Slot bound used `q_H`, which counts the 32-byte hashes | wrong counter | `q_16`, evaluations of the 16-byte hash |
| "Similar running time" is false for the PRF adversary, which derives all `I` indices | presentation | stated in the theorem |
| "18 bytes shorter" not explained | presentation | 16 for the field, 2 for push and drop |
| PRF key count did not match the prototype | accounting | see below |

PRF count. The prototype derives keys in a chain: wallet seed, then account key, then `C` and all
secrets. That is three replacements per wallet. The W-UNL bound is now
`3 (q_a + 1) Adv_prf + (2 q_a q_H + (q_a (K+1))^2) / 2^128`. This replaces the `2 q_a + 3` in the
entry above. The native theorem's PRF count (`2 Adv_prf` per wallet) has the same mismatch with the
prototype and was not touched.

Not done: no third pass on these repairs. The referee's suggestion to enlarge the Lean digest
types for symbolic values was not taken; the types are already abstract.

## 2026-12-13: hash-only theorems for a quantum adversary

Paper section "Quantum adversaries". Files: `docs/research/codex/qrom-prompt.md`, `qrom-answer.md`
(independent derivation), `referee-qrom-prompt.md`, `referee-qrom-answer.md` (referee pass).

Method. I worked out the proofs. Astra 6.3 (high) got the classical section and was asked to lift
it on its own, without my draft. Same structure, same three bounds up to constants. It then
refereed the written section.

Results, adversary with superposition access to all hashes, classical wallet interaction:

- W-UF: `Adv_sig + Adv_sl + Adv_slot + Adv_prf + (I(K+1))^2 / 2^129 + Coll_256(q)`.
  `Coll_n(q) = (2e sqrt(10) (q+1)^1.5 + sqrt(2))^2 / 2^n <= 347 (q+1)^3 / 2^n`.
  `Adv_slot <= (2 q_16 + 1)^2 / 2^128`.
- W-UNL: `3 (q_a + 1) Adv_prf + n^2 / 2^128 + 4 q_H sqrt(n) / 2^64`, `n = q_a (K+1)`.

Why W-UF lifts easily: no reduction reads or programs the adversary's oracle queries. The hash
event is "the game's own classical evaluations contain a collision", and the adversary plus the
game is a collision finder.

Why W-UNL needs a new step: the classical proof counts queries on unopened scripts. The quantum
proof compares "digest programmed from the start" with "programmed at opening" by the BBBV hybrid
argument. The blind of an unopened leaf is unread, so the query weight on its script is 2^-128 on
average.

Sources. Collision bound: Chung, Fehr, Huang, Liao, EUROCRYPT 2021, Theorem 5.29 (astra's choice;
statement confirmed on ar5iv). Zhandry 2015 Theorem 3.1 confirmed too, constant unspecified there.
Search bound: proved in the paper from the hybrid argument. I first cited two other papers from
memory (a semi-classical O2H theorem and an average-case search lemma) and could not reach either
text to confirm, so the paper does not rely on them.

Referee findings, all repaired:

| Finding | Kind |
|---|---|
| Assumption adversaries also need superposition access to the 16-byte hash | assumption gap |
| Indices are chosen adaptively, so the scripts were not "fixed before the game" | gap; pre-sampled address records |
| Hybrid step conditioned on distinct scripts | gap; event `D` charged once, no conditioning |
| "Key generation values are known not to be zero" | false sentence, bound unaffected |
| Game query cap needs the 128-sibling path limit | missing hypothesis; `p2mr.verify` has it |
| Position lemma false with a marginal independence condition | wrong lemma statement; joint condition, holds after H2 |
| Remark: thresholds are generic search costs, not signature security levels | presentation |
| Remark: which digests a fast spend exposes, and that only targets under one key speed up Grover | overstatement |

New from this work:

- Quantum unlinkability is about 2^64 hash evaluations, set by the 16-byte blind. A 32-byte blind
  moves it to about 2^128 for 16 bytes per spend. Not done. Open decision.
- A fast spend can be linked to a fallback key group by the same search on the fallback leaf
  digest. The W-UNL definition permits it, since the ideal game shares stateless keys. It is still
  a real link. README says so.
- Position lemma (also used by the native theorem) now has a joint condition. The counterexample
  is in the referee report, section 5.

Not done: the repairs were not refereed again. The native format has no quantum theorem. The
signature schemes' own quantum security is assumed, not analysed.

## 2026-12-13: blind stays 16 bytes; BIP39 seed step

Decisions by the repo owner:

- The blind stays 16 bytes. Reason: the blind length is visible in every spend, so offering two
  lengths splits wallets into two visible classes. The extension to 32 bytes is written up in
  issue 1 (github.com/bhandras/hdshrincs/issues/1), not built.
- BIP39 words are supported as the backup format.

Added:

- `hdshrincs/bip39.py`: words to BIP39 seed (unchanged BIP39), then
  `HMAC-SHA512("HD-SHRINCS seed", seed)[:32]`. Checked against three published BIP39 vectors.
- `examples/07_bip39_restore.py`, `tests/test_bip39.py`.
- README "Restore from seed": what a restore needs, steps, what to avoid.
- `pool.Signer._take` now says "restored from seed" when a restored signer is asked for a fast
  spend. Behaviour unchanged.

Found while writing the restore rules: `M` is not bound into the account key. A restore with the
wrong `M` finds the addresses whose stateless key index happens to match and misses the others.
Not changed, since binding it would move every hash-only address. Documented in README and SPEC.

Not done: checksum check (needs the word list), address scanner, new pool after a restore.

## 2026-12-13: FAQ rewritten with numbers and a usage walk-through

README FAQ now has: a four-step usage snippet (wallet, server, spend, restore), addresses per view
key, view key sizes, fees at 10 sat/vB per input and per payment, restore cost, a privacy table and
a strength table. Sizes quoted for the `N = 64`, `M = 4` wallet are pinned by `test_faq_numbers`.

Measured for it: 1 input 2 output payment is 326 vB on the fast path, 1,609 vB on the hash-only
fallback, 154 vB with a Taproot key-spend input. Four signatures per address at depth 3: 751, 767,
783, 783 bytes, then the anchor is used up.

## 2026-12-13: README pitch, limits answer, paper and Lean caught up

- README top is now "What it is": six bullets and one cost table against BIP32 with Taproot. The
  repo owner's guidance: the docs have to sell the scheme, so explanations must be very clean.
- FAQ "How many addresses and keys can one seed make?": one table (2^32 addresses per account,
  2^32 accounts, `N` cheap-spend addresses per view key up to 65,535, 4 signatures per address,
  2^40 fallback signatures per stateless key). Index widths pinned by `test_faq_limits`.
- Paper: new paragraph "Seed from BIP39 words" in "Top-up and restore"; the Theorems section now
  points to the quantum section. No theorem changed.
- Lean: `view_hash_only_64_4`, `view_hash_only_1024_4`, `p2mr_third_signature`. Note in the file:
  `statefulSig q` holds for `q` below the anchor depth; the last leaf has the path length of the
  one before it.
