# Lean formalization

Suppose a verifier accepts a spend the signer never authorized.
Which signature or proof must the witness contain? The Lean 4 model
answers that question under explicit assumptions about the hashes
and keys. The [paper](../paper/hdshrincs.pdf) then bounds the
probability of each outcome.

The files use Lean's standard library, have no external dependencies
and contain no `sorry`. For a comparison of the wallet variants,
see [proof coverage](../docs/PROOFS.md).

## What is proved

### Which script did the witness open?

The first step is to connect a path in the witness to a leaf in
the original tree. The two formats encode paths differently.

- In the native tree, the path gives a direction at every level.
  Given `TreeHash.Binds`, [path_binding](HdShrincs/Merkle.lean)
  shows that a path reaching the original root has the right length
  and opens the leaf at the position those directions specify.
- BIP 341 / BIP 360 script trees can be unbalanced and sort their
  branches without height tags. Under `ScriptHash.Binds`,
  [script_binding](HdShrincs/P2mr.lean) shows that a script whose
  control block leads to the original root belongs to that tree.

### Hash-only P2MR

[HashOnly.lean](HdShrincs/HashOnly.lean) uses `leaf_unique` and
`forgery_reduces` to account for every signature the verifier can
accept. Each script contains two root slots. Even a disabled slot
needs a case in the proof.

| Script | Stateful signature | Stateless signature |
|---|---|---|
| Option | Fresh signature for a committed anchor | Verifies against the disabled slot |
| Fallback | Recomputes to the disabled slot | Fresh signature for the address's stateless key |

The conclusion (`Break`) concerns the submitted witness and the
message the verifier computed. It assumes freshness on both paths
and three further conditions.

- `hb` binds the tree hashes at the target address.
- `hsm` rules out another input to the signed-message hash giving
  a digest the signer could have signed for a recorded pair.
- `hone` says no other address contains a leaf script from the
  target address.

### Native format

In [Scheme.lean](HdShrincs/Scheme.lean), `P.Binds d` ties both
paths to address `d`.

- `fast_binding` shows that the signature on the destination and
  message recomputes to a committed anchor root.
- `fb_binding` ties the proof to the address's fallback statement
  and the same destination and message. In lab-v1 the statement
  is `(salt, y)`. There is no separate `x`.

For a fresh index and message pair, `forgery_reduces` yields a
fresh anchor signature or a fresh proof (`Break`). It requires
`hb : P.Binds (W i)` and `hD`, which rules out another index with
the same destination.

### How many addresses can use the fast path?

[Budget.lean](HdShrincs/Budget.lean) proves the pigeonhole argument.
An injection from `Fin m` into `Fin n` requires `m <= n` (`budget`).
Assign `n + 1` addresses to `n` anchors and two addresses must share
one (`shared_anchor`).

[Position.lean](HdShrincs/Position.lean) fixes the selected anchor.
Every ordering of the candidate set corresponds to a position and
an ordering with that anchor in a reference position (`positionBij`,
`revealed_position`). So the number of orderings is the same at
every position.

### `Unlink.lean` is small

Fix an assignment that gives each address a different anchor.
[Unlink.lean](HdShrincs/Unlink.lean) shows that the real and ideal
transcripts compute the same function `view tr` of distinct table
coordinates (`real_factors`, `ideal_factors`).

Selecting those coordinates amounts to splitting the table into
the selected entries and everything else. The split is a bijection
(`splitBij`, `selected_free`). This step assumes the form of the
transcript. The induction for adaptive queries remains in the paper.

### Which sizes does Lean check?

[Sizes.lean](HdShrincs/Sizes.lean) uses `decide` to check arithmetic
on the layouts. The native counts below exclude Bitcoin framing.
The P2MR witnesses include it.

| Quantity | Bytes | Results |
|---|---:|---|
| First stateful signature | 548 | `stateful_first`, `sig_w16` |
| Native fast spend, `K = 8` | 679, up 83 from 596 | `fast_k8`, `fast_k8_overhead` |
| First fee bump | +16 | `fee_bump`, `p2mr_fee_bump` |
| Native fallback | 4,395, down 240 from lab-v0 and below 5,825 | `fallback_total`, `fallback_saving`, `fallback_below_shrincs_stateless` |
| Four native inputs sharing a proof | 6,654 | `batch_of_4` |
| Native view key, 1,024 anchors | 16,433 | `xpub_1024` |
| CHECKSIGMUX key script | 69 | `key_script` |
| First P2MR fast spend, `K = 8` | 753 | `p2mr_fast_k8`, `p2mr_fast_overhead` |
| Third P2MR fast spend | 785 | `p2mr_third_signature` |
| P2MR proof fallback | 4,419 | `p2mr_fallback`, `p2mr_fallback_overhead` |
| Stateless signature and full P2MR fallback witness, respectively | 5,777 and 5,886 | `stateless_sig`, `p2mr_stateless`, `p2mr_stateless_over_proof` |
| Hash-only view key, 64 or 1,024 anchors with 4 fallback keys | 1,125 or 16,485 | `view_hash_only_64_4`, `view_hash_only_1024_4` |
| Hash-only view key, 1,024 anchors with 64 fallback keys | 17,445 | `view_hash_only_1024_64` |
| W256 first signature, native witness and P2MR witness | 292, 423 and 497 | `sig_w256`, `fast_k8_w256`, `fast_w256_saving`, `p2mr_fast_k8_w256` |

`proof_fit` checks `3642 + 704n` against five measured proof sizes
(`n = 1, 2, 4, 8, 16`). The chain counts for one verification are
240 and 2,040 (`verify_calls_w16` and `verify_calls_w256`).

## Shared native fallback proof

[Batch.lean](HdShrincs/Batch.lean) models the parsed inputs of
[`verify_fallback_batch`](../hdshrincs/pool.py) for one to 32 destinations.

- `openings_iff` proves that binding for each address fixes every opening in order.
  Lengths must match. The statement allows repeated addresses.
- `batch_binding` proves equivalence between acceptance and the length checks, canonical
  openings and acceptance of the submitted proof on the honest ordered pairs, destinations
  and message. The proof checker remains abstract.
- `context_fresh` shows that one fresh index and message pair with a unique destination
  rules out a previously requested batch with the same destination list and message.

These are deterministic steps. The model starts after parsing and uses structured contexts.
It leaves byte encoding, extraction, simulation and batch privacy to separate arguments.
The paper's single-input theorems do not establish security for shared proofs.

## Modelling hypothesis

Each binding assumption fixes one side of the hash comparison to
a value in the target address. We need second-preimage resistance
there, without assuming that hashes are injective everywhere.

- `TreeHash.Binds h t` rules out other inputs that hash to a leaf
  or node digest of the honest tree `t`. No honest leaf digest can
  equal a node digest. `ScriptHash.Binds` applies the corresponding
  conditions to script leaves and sorted branches.
- `Prims.Binds P d` requires `TreeHash.Binds` for the option tree.
  It also rules out another `y` giving the same fallback leaf or
  another triple of salt, option root and fallback leaf giving the
  same destination.
- `HashOnly.forgery_reduces` needs `ScriptHash.Binds` for the whole
  script tree and a similar condition on the signed-message hash
  (`hsm`). Key generation has to establish `hone` separately.

The paper calls failure of the binding hypothesis `Bad` and bounds
its probability. Lean proves what follows when the hypothesis holds.

## What is not formalized

The distinction matters for privacy. Fix the candidate set, history,
allocation state and random coins. Under Rule A that fixes the
chosen anchor, so Lean can count orderings. The paper still has to
show that the order stays uniform conditional on all those facts
together. This result concerns the first successful spend. A fee
bump reuses the same position.

The following work also lies outside the formalization.

- Probability and advantage bounds, including the bound on `Bad`.
- Privacy hybrids and the induction for adaptive requests.
- The heuristic lower bound on view key size.
- Assumptions about the PRF, anchor signatures, proof system and AES.
- Correspondence between the model and the Python and C programs.
  For example, the Lean node hash carries a height tag, while the
  prototype also hashes the node index.

## Build

Install `elan` and run these commands from the repository root.
`lean-toolchain` pins the compiler version.

```sh
cd lean
lake build
```

## P2MR with a proof leaf

[ProofLeaf.lean](HdShrincs/ProofLeaf.lean) models the two parsed script templates in
[`p2mr.verify`](../hdshrincs/p2mr.py). A key script accepts either signature kind,
so a proof leaf and a key leaf give three cases.

For a fresh index and message, `ProofLeaf.forgery_reduces` shows that an accepted
payload contains one of the following.

1. A stateful signature under a committed key on a fresh signed digest.
2. A stateless signature accepted against the disabled slot of a committed key.
3. A proof accepted for the address's own statement with a fresh leaf digest and
   message pair as context.

The theorem assumes honest tree shape, tree binding, separation of scripts across
addresses and binding of the signed-message hash at the logged inputs. It compares
against every leaf of each logged address. These hypotheses still need probability
bounds for the concrete construction. The result leaves parsing, extraction, the
primitive assumptions and the adaptive privacy proof outside Lean.
