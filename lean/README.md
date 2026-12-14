# Lean formalization

Lean 4 proofs of the deterministic core of the HD-SHRINCS security argument. No dependencies. The
files contain no `sorry`.

## What is proved

| File | Theorem | Statement |
|---|---|---|
| `HdShrincs/Merkle.lean` | `path_binding` | If the hashes bind an honest tree (`TreeHash.Binds`), a path that recomputes its root has the honest length and opens the honest leaf at the position its directions name. |
| `HdShrincs/P2mr.lean` | `script_binding` | The same for a BIP 341 / BIP 360 script tree: unbalanced, sorted branches, no heights. If the hashes bind the honest tree (`ScriptHash.Binds`: second-preimage on honest leaf and branch values, and no leaf digest equals a branch digest), a script whose control-block path reaches the honest root is one of the honest leaves. |
| `HdShrincs/Scheme.lean` | `fast_binding` | Given `P.Binds d`, an accepted fast witness contains a signature that recomputes to the root of an anchor committed in address `d`, on (destination, message). |
| `HdShrincs/Scheme.lean` | `fb_binding` | Given `P.Binds d`, an accepted fallback witness proves that address's own statement, bound to (destination, message). In lab-v1 the statement is `(salt, y)`. There is no `x`. |
| `HdShrincs/Scheme.lean` | `forgery_reduces` | Given `hb : P.Binds (W i)` and `hD` (no other index has the same destination), a witness accepted for a fresh (index, message) pair yields a fresh anchor signature or a fresh proof (`Break`). |
| `HdShrincs/HashOnly.lean` | `leaf_unique`, `forgery_reduces` | The case split for the hash-only P2MR mode. Hypotheses: `hb` (the tree hashes bind the target address), `hsm` (no other input of the signed-message hash reaches a value the signer could have signed for a recorded pair), `hone` (no leaf script of the target address belongs to another address), and the pair is fresh on both paths. Conclusion (`Break`, stated about the submitted witness and the message the verifier computed): a fresh stateful signature under an anchor of that address, or a fresh stateless signature under its stateless key, or a stateless signature that verifies against the disabled slot of an option leaf, or a stateful signature that recomputes to the disabled slot of the fallback leaf. |
| `HdShrincs/Budget.lean` | `budget`, `shared_anchor` | Pigeonhole only. An injection from `Fin m` into `Fin n` forces `m <= n`. `n + 1` addresses over `n` anchors: two share an anchor. |
| [Position.lean](HdShrincs/Position.lean) | `positionBij`, `revealed_position` | For a fixed selected anchor, orderings of the pick set correspond exactly to a position and an ordering with that anchor at a reference position. Every position has the same number of orderings. |
| `HdShrincs/Unlink.lean` | `splitBij`, `real_factors`, `ideal_factors`, `selected_free` | See below. |
| `HdShrincs/Sizes.lean` | `stateful_first`, `fast_k8`, `fast_k8_overhead`, `fee_bump`, `fallback_total`, `fallback_saving`, `batch_of_4`, `fallback_below_shrincs_stateless`, `sig_w256`, `fast_k8_w256`, `fast_w256_saving`, `p2mr_fast_k8_w256`, `verify_calls_w16`, `verify_calls_w256`, `stateless_sig`, `p2mr_stateless`, `p2mr_stateless_over_proof`, `view_hash_only_1024_64`, `view_hash_only_64_4`, `view_hash_only_1024_4`, `p2mr_third_signature`, `key_script`, `p2mr_fast_k8`, `p2mr_fast_overhead`, `p2mr_fee_bump`, `p2mr_fallback`, `p2mr_fallback_overhead`, `xpub_1024`, `proof_fit` | Byte counts, checked by `decide`: first stateful signature 548, fast witness 679 at K = 8 (83 over 596), fee bump +16, fallback 4,395 (below 5,825), saving of 240 over lab-v0, 4 fallback inputs with a shared proof 6,654, view key 16,433 at 1,024 anchors, CHECKSIGMUX key leaf script 69, P2MR fast witness 753 at K = 8 (497 with w = 256), P2MR hash-only fallback witness 5,886, hash-only view key 1,125 at N = 64 and 16,485 at N = 1,024 (M = 4), third signature of an address 785, proof size formula `3642 + 704n` fits five measured sizes (n = 1, 2, 4, 8, 16). |

### `Unlink.lean` is small

- For a fixed, injective assignment of anchors, the real and ideal transcripts are the same function
  `view tr` of distinct table coordinates (`real_factors`, `ideal_factors`).
- Selecting distinct coordinates of a table is a product projection up to a bijection (`splitBij`).
- It assumes the transcript form. It does not model adaptive queries. The induction in the paper's
  proof of the unlinkability theorem is on paper only.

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

The hashes bind the target address. This is a second-preimage condition, not global injectivity.

- `TreeHash.Binds h t` (`Merkle.lean`): no other input hashes to a leaf or node digest of the honest
  tree `t`, and no leaf digest equals a node digest. One side of every equation is an honest value.
- `Prims.Binds P d` (`Scheme.lean`): `TreeHash.Binds` for the option tree of `d`, no other `y` gives the fallback
  leaf of `d`, and no other (salt, option root, fallback leaf) gives its
  destination.

- `HashOnly.forgery_reduces` uses `ScriptHash.Binds` for the whole script tree, plus the same kind of
  condition on the signed-message hash (`hsm`). `hone` is a property of key generation, not of the
  hashes.

The paper calls the failure of this hypothesis the event `Bad` and bounds its probability. Lean
proves what follows once it holds.

## What is not formalized

- Any probability or advantage bound, including the bound on `Bad`.
- The unlinkability hybrids and the adaptive induction. The counting step in the position lemma
  assumes Rule A has selected a fixed anchor given the set, history, allocation state and coins.
  It remains a paper argument that the order is uniform conditional on all those data together.
  The result concerns the first successful spend. Fee bumps reuse its position.
- The heuristic lower bound on view key size.
- The cryptographic assumptions (PRF, anchor signature, proof system, AES-based assumptions).
- That the Python and C code implement the model. The primitives are abstract in Lean.
- The Lean node hash carries a height tag and no node index. The prototype also hashes the index.

## Build

The toolchain is pinned in `lean-toolchain`. With `elan` installed:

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
