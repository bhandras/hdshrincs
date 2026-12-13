This is a pure mathematics / theoretical cryptography question (random-oracle-model information theory). It supports the design of a deterministic-wallet key-derivation standard for hash-based signatures (SHRINCS, a post-quantum signature proposal for Bitcoin). No software systems are involved; I want definitions, a theorem, and a proof or a counterexample.

## Setting

All parties have oracle access to a random function H: {0,1}* -> {0,1}^λ. Algorithms are computationally unbounded but make at most q oracle queries (so the only hardness available is the randomness of H; no number-theoretic, lattice, or block-cipher assumptions, and no non-black-box use of H such as proving statements about H's circuit).

A "public-derivation wallet" is a tuple of oracle algorithms:

- Gen^H(seed) -> (sk, V). V is the "view key", |V| = S bits.
- Addr^H(V, i) -> D_i for any index i (unbounded number of indices). The view-key holder runs this alone.
- Spend^H(sk, i, m) -> w. A spending witness for address D_i and message m.
- Verify^H(D, m, w) -> {0,1}. Deterministic, public.

Required properties:

1. Correctness.
2. View-key holders cannot spend: any q-query algorithm given V (but not sk) outputs (i, m, w) with Verify(D_i, m, w) = 1 with probability at most ε_uf. (Assume it sees no honest witnesses for that i.)
3. Unlinkability for N spends: for N distinct indices, the public transcripts (D_i, m_i, w_i), i = 1..N, are indistinguishable (advantage ≤ ε_link for q-query distinguishers that do NOT hold V) from N transcripts produced by N independently generated wallets.

## Conjecture

In this model, S ≥ N·(λ − o(λ)) − O(log(1/ε)) − (small terms). In words: each unlinkable spend consumes about λ bits of the view key, so a constant-size view key cannot support an unbounded number of unlinkable spends when the verifier only uses H as a black box.

Motivating example that meets the bound: V = (chain code, T_1..T_N) where each T_k is the Merkle root of an independent one-time/few-time hash-based signing tree; D_i commits to T_k-specific values; a spend reveals one T_k; reusing T_k across two spends is publicly detectable because any observer running Verify recomputes T_k.

## What I want

1. Precise definitions tightening the above where needed (say what you changed and why).
2. Either a rigorous proof of the conjecture (a compression / presampling / "predict oracle outputs at unqueried points with S bits of advice" argument seems natural), or a concrete counterexample construction, or a corrected statement with the right bound. Be explicit about every step where the argument could leak (e.g. partially-known values, adaptive verifiers, witness data that is never hashed, D_i values stored rather than derived, values learned by the view-key holder from earlier spends on a public ledger).
3. Is the bound tight? Compare with the example above (S ≈ N·λ + chain code).
4. Does the bound survive if the view key is periodically refreshed by the signer (interactive top-up), and how should the theorem be stated then?
5. Which standard techniques lie outside the model and therefore escape the bound (e.g. zero-knowledge proofs of knowledge about a concrete one-way function, algebraic key homomorphisms)? One paragraph, no need for detail.
6. A short honest assessment of how confident you are in each claim, and which step a referee would attack first.

Write the answer as a self-contained note in Markdown to the file `answer.md` in the current directory. Prefer rigor over length. Do not write code.
