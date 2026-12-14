# Which claims have proofs?

The [paper](../paper/hdshrincs.pdf) studies one wallet in a
random-oracle model. The two security games give the adversary
different information.

- **Unforgeability (W-UF).** Give someone the view key and let
  them request spends. Can they produce a witness the verifier
  accepts for a fresh address index and message pair?
- **Unlinkability (W-UNL).** Keep the view key secret. Can an
  observer tell whether the addresses came from one wallet or
  from separate wallets that share only the information the
  comparison allows?

In either game, a request can depend on previous replies. The
signer follows the allocation rule and never reuses a one-time key.
In the quantum model an adversary can query the public hashes in
superposition. Wallet requests and replies stay classical.

## What makes a spend fresh?

In hash-only P2MR a spend is fresh if the signer has never signed
that particular [address index and message](SPEC.md#signed-message)
together. Two different transactions can have the same signature
message.

For example, `SIGHASH_NONE` leaves the outputs out of the signed
message. Change only the outputs and the old signature still
verifies. That doesn't count as a forgery in this game. The
[sighash tests](../tests/test_p2mr.py) show how `SIGHASH_ALL`
changes the result. The message includes the sighash type itself.

## What to check in the hash-only wallet

Start with *The hash-only P2MR wallet* and *Comparison with
independent addresses* in the paper. Appendix A introduces the
experimental proof fallback, which has its own assumptions.

| Claim | What the argument assumes | Evidence and limits |
|---|---|---|
| A fast spend uses a committed key | Sorted branch and leaf hashes bind the opened script | [P2mr.lean](../lean/HdShrincs/P2mr.lean) checks path binding. [P2MR tests](../tests/test_p2mr.py) exercise the encoding. |
| A view key cannot authorize a fresh spend | Message binding, signature assumptions, disabled slots | Theorems `thm:uf-ho` and `thm:uf-q`. [HashOnly.lean](../lean/HdShrincs/HashOnly.lean) checks the four verifier cases. Draft support for a zero stateless root remains open. |
| Shared fallback keys remain visible | The ideal game shares these keys and the allocation scheduler | Theorems `thm:unl-ho` and `thm:unl-q`. [Hash-only tests](../tests/test_hashonly.py) illustrate the link. Lean covers only parts of the argument. |
| A pool serves at most `N` distinct fast addresses | One anchor stays with one address | [Budget.lean](../lean/HdShrincs/Budget.lean) checks the counting argument. The expected fallback rates also assume independent requests and uniform candidate sets. |
| A restored wallet can spend without its counters | Original parameters and an available stateless key | [Restore tests](../tests/test_bip39.py) cover synthetic backups. [State tests](../tests/test_state.py) cover reservations and restart. The model assumes correct state. |

## Coverage by variant

| Variant | Classical paper arguments | Quantum paper arguments | Lean |
|---|---|---|---|
| Hash-only P2MR (README) | W-UF and W-UNL up to shared fallback keys | Both, with the same leakage | Script binding and four W-UF cases |
| Native, single proof | W-UF and W-UNL | Open | Merkle binding and two W-UF cases |
| P2MR with proof fallback | Both open for this encoding | Open | Script binding and [three verifier cases](../lean/HdShrincs/ProofLeaf.lean) |
| Native, shared proof across inputs | Single-input theorems do not cover the batch | Open | Size arithmetic and [ordered opening binding](../lean/HdShrincs/Batch.lean) |

The [Lean inventory](../lean/README.md) lists the hypotheses behind
each machine-checked statement. The paper's arguments are conditional,
and no independent human cryptographic review has been reported.
You can find each result in the [TeX source](../paper/hdshrincs.tex)
by searching for its label, such as `thm:uf-ho`.

## How to read the proofs

### 1. Start with the verifier

A wallet normally signs statefully for an option and statelessly
for a fallback. The verifier, however, checks the signature type
on either leaf. That gives the proof **four cases** to cover.

In *Security of the hash-only mode* (`thm:uf-ho`), first rule out
duplicate scripts across addresses and collisions involving leaf,
branch or signed-message hashes. Once those possibilities are
excluded, an accepted path must open a committed script.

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

Suppose two addresses both use fallback key 2. Anyone can see
the link in their witnesses. The privacy comparison has to let
an observer see that same link even when separate wallets generated
the addresses.

That's why the ideal wallets share the stateless keys in hash-only
mode. They also share an allocation scheduler so that an observer
can see the same refusals. Amounts, timing, transaction structure,
address reuse and the choice of path all remain visible.

**Quantum privacy limit.** A fast spend reveals the digest of the
fallback leaf. If a later spend reveals a candidate fallback key,
an observer can try to recover the blind that makes the script hash
match. For a 16-byte blind the estimate is about `2^64` quantum hash
queries for one exposed digest, or `2^64 / sqrt(u)` for `u` exposed
digests under that same key. A match can link the addresses.
The [paper](../paper/hdshrincs.pdf) considers a longer blind in
`rem:qlevels`.

To follow the argument, read *Security model*, the position lemma
(`lem:pos`), then `thm:unl-ho` and `thm:unl-q`. The proof replaces
secret derivations with random functions and hides unopened leaves
behind independent digests. Only then can it treat the first
revealed position as uniform.

Rule A matters here. The signer may choose using the set of
candidate indices, occupied indices and fresh randomness. Choosing
by position or by key contents falls outside the argument.

[Unlink.lean](../lean/HdShrincs/Unlink.lean) checks a projection
identity for a fixed, injective assignment.
[Position.lean](../lean/HdShrincs/Position.lean) counts orderings
for a fixed choice. The adaptive argument, joint conditioning in
the position lemma, oracle replacements, probability bounds and
quantum analysis remain on paper.

### 3. Check the model against the code

**Sampling.** After replacing the pseudorandom function (PRF),
the privacy proof assumes uniform ordered draws of distinct
candidates and uniform fallback indices.
[View.picks](../hdshrincs/pool.py)
and [View.key_index](../hdshrincs/hashonly.py) reduce 64-bit draws
modulo `N` and `M`. Both 64 and 4 in the README divide 2⁶⁴ exactly.
Try a modulus of 3 and one residue has an extra preimage. Extending
the bounds to arbitrary sizes needs a bias term or an unbiased
sampler. Changing the sampler can change derived addresses.

**State.** Before signing, the [store](../hdshrincs/state.py)
records assignments and leaf counters. The proofs assume this state
stays correct across signatures. [State tests](../tests/test_state.py)
exercise crashes and rollbacks separately. A file alone can't detect
a rollback. The prototype exposes a hook for a monotonic counter
but supplies no hardware counter.

**Primitives.** For `w = 16` anchors and stateless signatures, the
prototype uses the draft reference code. The pinned
[anchor](../tests/test_pool.py) and
[fallback](../tests/test_hashonly.py) vectors match `shrincs_sign`
byte for byte and pass `shrincs_verify`.
The `w = 256` anchors use this repository's own code. Proof variants
also rely on properties of the proof system and a nonstandard use
of AES with a hidden input. Passing tests and building Lean leave
those assumptions open.

**Implementation.** No refinement proof connects Python and C to
Lean. For example, the native node hash in Lean takes the height,
salt and children. Python includes the node index too.

## Open work

1. Establish both wallet properties for P2MR with a proof leaf.
   Until then, limit claims to the existing games. Shared proofs
   need a separate argument for what a batch reveals.
2. Formalize the adaptive privacy proof and probability estimates.
   The quantum bounds currently rely on paper arguments.
3. Justify the primitive assumptions and sampling choices. Tests
   of the proof constraints and the honest prover's rejection of
   invalid inputs leave open how the verifier handles arbitrary
   provers.
4. Determine whether comparable hash-only designs also need a
   growing view key. [Budget.lean](../lean/HdShrincs/Budget.lean)
   proves the pigeonhole result for this allocation rule. The
   general lower bound remains a heuristic.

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
