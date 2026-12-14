# Which claims have proofs?

The [paper](../paper/hdshrincs.pdf) asks two questions about **one wallet** in a random-oracle model.

- **W-UF (unforgeability).** Can someone who knows the view key and can request spends produce an accepted witness for a fresh address-index and message pair?
- **W-UNL (unlinkability).** Without the view key, can an observer distinguish one wallet from separate wallets for each address, given the information the ideal game deliberately shares?

For hash-only P2MR, W-UF counts a pair as fresh only if the signer has never signed that
[address index and signature message](SPEC.md#signed-message) together. The message includes
the sighash type. With `SIGHASH_NONE`, changing only the outputs leaves the message unchanged,
so the same signature still verifies. The [sighash tests](../tests/test_p2mr.py) show how
`SIGHASH_ALL` changes the result.

The games allow adaptive queries. The signer follows the allocation rule and never reuses a one-time key.
The quantum model allows superposition queries to the public hashes. Wallet requests and replies remain classical.

## What to check in the hash-only wallet

Start with the paper's *The hash-only P2MR wallet* and *Comparison with independent
addresses*. The proof experiment starts in Appendix A. Its assumptions apply only to
the variants with a proof fallback.

| Claim | What the argument assumes | Evidence and limits |
|---|---|---|
| A fast spend uses a committed key | Sorted branch and leaf hashes bind the opened script | [P2mr.lean](../lean/HdShrincs/P2mr.lean) checks path binding. [P2MR tests](../tests/test_p2mr.py) exercise the encoding. |
| A view key cannot authorize a fresh spend | Message binding, signature assumptions, disabled slots | Theorems `thm:uf-ho` and `thm:uf-q`. [HashOnly.lean](../lean/HdShrincs/HashOnly.lean) checks the four verifier cases. [Issue #17](https://github.com/bhandras/hdshrincs/issues/17) tracks the key format. |
| Shared fallback keys remain visible | The ideal game shares these keys and the allocation scheduler | Theorems `thm:unl-ho` and `thm:unl-q`. [Hash-only tests](../tests/test_hashonly.py) illustrate the link. Lean covers only parts of the argument. |
| A pool serves at most `N` distinct fast addresses | One anchor stays with one address | [Budget.lean](../lean/HdShrincs/Budget.lean) checks the counting argument. The expected fallback rates also assume independent requests and uniform candidate sets. |
| A restored wallet can spend without its counters | Original parameters and an available stateless key | [Restore tests](../tests/test_bip39.py) cover synthetic backups. [State tests](../tests/test_state.py) cover reservations and restart. The model assumes correct state. |

## Coverage by variant

| Variant | Classical paper arguments | Quantum paper arguments | Lean |
|---|---|---|---|
| Hash-only P2MR (README) | W-UF and W-UNL up to shared fallback keys | Both, with the same leakage | Script binding and four W-UF cases |
| Native, single proof | W-UF and W-UNL | Open | Merkle binding and two W-UF cases |
| P2MR with proof fallback | Both open for this encoding | Open | Script binding and [three verifier cases](https://github.com/bhandras/hdshrincs/pull/5) |
| Native, shared proof across inputs | Single-input theorems do not cover the batch | Open | Size arithmetic and [ordered opening binding](https://github.com/bhandras/hdshrincs/pull/4) |

The [Lean inventory](../lean/README.md) lists the statements and their hypotheses.
The paper gives conditional arguments. No independent human cryptographic review has been reported.
The [TeX source](../paper/hdshrincs.tex) uses stable labels such as `thm:uf-ho` for the results below.

## How to read the proofs

### 1. Start with the verifier

For hash-only P2MR, read *Security of the hash-only mode* (`thm:uf-ho`).
First rule out duplicate scripts across addresses and collisions involving leaf, branch or
signed-message hashes. Then an accepted path opens a committed script. The verifier dispatches
on signature type, so the proof must cover **four** cases, even though a wallet normally uses two.

| Opened leaf | Stateful signature | Stateless signature |
|---|---|---|
| Option | Fresh anchor signature | Disabled slot |
| Fallback | Disabled slot | Fresh stateless signature |

[HashOnly.lean](../lean/HdShrincs/HashOnly.lean) checks this split for the submitted witness,
assuming tree binding, signed-message binding, script separation and freshness.
The paper justifies the probabilities and the reductions to the underlying assumptions.
The stateless signature assumption limits signing to 2⁴⁰ requests per stateless key.

The native argument (`thm:uf`) has a different verifier.
[Scheme.lean](../lean/HdShrincs/Scheme.lean) proves binding and existence of a fresh
signature or proof. The paper then uses simulation and extraction for the proof case.
The P2MR proof variant needs its own argument for the actual scripts and signed context.

### 2. Check what the privacy comparison preserves

Read *Security model*, the position lemma (`lem:pos`), then `thm:unl-ho` and `thm:unl-q`.
The ideal wallets share an allocation scheduler so that refusals remain visible.
In hash-only mode they also share the stateless keys. A fallback reveals the key used.
Amounts, timing, transaction structure, address reuse and the choice of path remain visible.

**Quantum privacy limit.** Once another spend reveals the key, the estimated cost of
finding a 16-byte blind is about `2^64` quantum hash queries for one exposed leaf digest,
or `2^64 / sqrt(u)` for `u` exposed leaf digests under that same key.
[Issue #1](https://github.com/bhandras/hdshrincs/issues/1) explains how this could
link addresses and why the prototype keeps 16 bytes.

The proof replaces secret derivations with random functions, then hides unopened leaves
behind independent digests. Only then can it treat the first revealed position as uniform.
Rule A lets the signer use the set of candidate indices, occupied indices and fresh randomness.
A choice based on position or key contents falls outside that argument.

[Unlink.lean](../lean/HdShrincs/Unlink.lean) checks a projection identity for a fixed,
injective assignment. The [position lemma PR](https://github.com/bhandras/hdshrincs/pull/3) checks the counting step for a fixed choice.
The adaptive argument, joint conditioning needed for the position lemma, oracle replacements,
probability bounds and quantum analysis remain on paper.

### 3. Check the model against the code

- **Sampling.** After the PRF replacement, the privacy argument assumes uniformly ordered
  distinct picks and uniform fallback indices. [View.picks](../hdshrincs/pool.py) and
  [View.key_index](../hdshrincs/hashonly.py) reduce 64-bit draws modulo `N` and `M`.
  The README's 64 and 4 divide 2⁶⁴. For a modulus of 3, one residue has one more preimage
  than the others. Applying the same bounds to arbitrary sizes needs an explicit bias
  term or unbiased sampling. Changing the sampler can change derived addresses.
- **State.** The signer records assignments and leaf counters in a store before each signature
  ([state.py](../hdshrincs/state.py)). The proofs assume correct state across signatures. They do
  not establish crash safety or protection against rollback; [test_state.py](../tests/test_state.py)
  tests both. With a plain file, only a monotonic counter catches a rollback, and the prototype has
  no hardware counter behind its hook.
- **Primitives.** The w = 16 anchor signatures and the stateless signatures are the SHRINCS
  draft's, made with its reference code. They match the draft's `shrincs_sign` byte for byte and
  pass its `shrincs_verify`, with pinned vectors ([test_pool.py](../tests/test_pool.py),
  [test_hashonly.py](../tests/test_hashonly.py)). The w = 256 anchors are this repo's own code.
  The proof variants also assume properties of the proof system and a nonstandard use of AES with
  a hidden input. Neither a Lean build nor successful examples establish these assumptions.
- **Implementation.** No refinement proof connects the Python and C implementations to
  Lean. For instance, the native node hash includes an index in Python and only a height
  tag alongside the salt and children in Lean.

## Open work

1. Give both wallet arguments for P2MR with a proof leaf, or restrict claims to the
   existing games. Address shared proofs separately, including what a batch reveals.
2. Formalize the adaptive privacy argument and the probability estimates if stronger
   machine-checked assurance is needed. The quantum bounds currently rely on paper arguments.
3. Justify the concrete primitive assumptions and sampling choices. The proof engine's
   constraint tests and the honest prover's rejection of invalid input leave a separate
   question about verification against arbitrary provers.
4. Distinguish the pool limit from a general lower bound. [Budget.lean](../lean/HdShrincs/Budget.lean)
   proves the pigeonhole result for this allocation. The claim that all comparable hash-only
   designs need a growing view key remains a heuristic.

The paper's *Method* section and [research archive](research/NOTES.md) document earlier
model reviews, corrections and remaining review limits.

## Reproduce the checks

Use a clean checkout and record `git rev-parse HEAD`. Run the [README example](../README.md#example-usage)
and compare the serialized witnesses with 753 and 5,886 bytes. The [run guide](RUN.md)
lists the example commands and the optional proof build.

```sh
python3.12 -m unittest discover -s tests
(cd lean && lake build)
(cd paper && tectonic hdshrincs.tex)
git diff --check
```

For the lab variants, run `./build.sh` and repeat the Python suite. Record skips in
both runs. The proof tests use a stand-in for some checks when the library is absent.

To inspect the formal dependencies, run the following from the repository root
after building Lean. The check covers selected statements from the paper's Lean table.

```sh
(cd lean && lake env lean --stdin <<'LEAN'
import HdShrincs
#print axioms HdShrincs.script_binding
#print axioms HdShrincs.HashOnly.forgery_reduces
#print axioms HdShrincs.Position.revealed_position
#print axioms HdShrincs.Batch.batch_binding
#print axioms HdShrincs.ProofLeaf.forgery_reduces
#print axioms HdShrincs.p2mr_fast_k8
#print axioms HdShrincs.p2mr_stateless
LEAN
)
```

A successful build checks the stated Lean results under their hypotheses.
The reductions, sampling model, quantitative bounds and correspondence with
the implementation still require independent review.
