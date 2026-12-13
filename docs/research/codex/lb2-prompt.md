This is a follow-up pure mathematics question in the random-oracle model (counting / compression arguments). It supports a research note on deterministic-wallet key derivation for hash-based post-quantum signatures. No software involved; I want a theorem with proof, or a counterexample.

`round1.md` in this directory is a note you wrote earlier. Read it first. Its counterexample is accepted: with a single query budget q shared by the verifier and the observer, a constant-size view key can support any number of unlinkable spends, because the observer cannot afford to run two verifications. Its conditional counting lemma (Section 4) is also accepted and should be reused.

In the real setting every observer runs every verification (each spend is validated publicly by every network node). So change the model:

- Verify makes at most q_v queries. The linking observer gets N·q_v + q queries, and in fact is given the full verification trace (all query/answer pairs) of each of the N spends for free.
- Everything else as in round1.md (classical queries, computationally unbounded parties, S-bit view key V, K prior spends visible to the view-key holder in the unforgeability game).

## Claim to prove or refute

Class C ("recompute-and-compare verifiers"): Verify^H(D, m, w) computes a value D' by a deterministic procedure making oracle queries, and accepts iff D' = D, where D' is the answer to Verify's last query; and every oracle answer obtained during verification is used only as a full-width field inside the input of a later query (parsing is injective). This covers Lamport, WOTS/WOTS+C, FORS, Merkle trees, XMSS/LMS/SPHINCS-style hypertrees and compositions of them.

Sketch I want checked:

(a) Lemma 1. Let K be the set of queries made by any fixed q-query view-key-holder strategy that at least computes D_i = Addr(V, i). If view-key holders cannot spend (error ε_uf), then except with small probability the honest verification trace of (D_i, m, w_i) contains a query outside K. Reason: otherwise the view-key holder, being computationally unbounded, can search locally for some w' whose simulated verification stays inside K and accepts; the honest w_i witnesses that the search succeeds.

(b) Frontier. In class C the last query of the trace equals a query whose answer is D_i. Barring oracle collisions it is the same input the view-key holder queried, so it is in K. Walk the verification DAG downward from it. Take an outside query x_i all of whose answers feed, as a full-width field, an inside query. Its answer c_i = H(x_i) is then a substring of an input in K, so the view-key holder can output a list of at most (q · fields) candidates containing c_i without ever querying x_i.

(c) Distinctness. c_i appears in the public verification trace of spend i. If c_i = c_j for two spends of one wallet with probability noticeably above the same event for independent wallets, the observer links. So for N unlinkable spends the frontier points x_1..x_N are distinct with high probability.

(d) Apply the counting lemma of round1.md Section 4 with lists of size L ≤ q · fields: S ≥ N(λ − log2(Q·L)) − log2(1/p), where Q bounds the total queries of Gen, N Spends and N Verifies.

(e) Truncated links. If only r bits of each frontier answer feed forward, the bound degrades to about N·r, but then a party who sees nothing but D_i can replace the subtree below that link with about 2^r work, so r must be at least the target security level κ. Hence S ≳ N·κ.

## What I want

1. Is (a)–(e) correct for class C in the changed model? Fix it into a rigorous theorem with explicit error terms, or show where it fails with a concrete counterexample inside class C.
2. Is the class restriction necessary? Either extend the proof to arbitrary deterministic verifiers in the changed model (observer sees all verification traces), or give a concrete construction outside class C with S = O(λ), unbounded N, small ε_uf and ε_link in the changed model. If you can do neither, say exactly which step blocks the general proof and what the weakest structural assumption is that makes it go through (for example: acceptance depends on the oracle only through answers that are fed forward or compared).
3. Does allowing the view-key holder to see K earlier spends on the ledger (which may contain oracle-dependent data) break the bound? State the theorem with K.
4. One paragraph: what this implies for design. In particular confirm or correct: "with only black-box hashing and public verification by everyone, a view key must hold about κ bits per unlinkable spend; anything better needs a proof system that hides the verification trace (zero-knowledge about a concrete one-way function) or algebraic structure."
5. Confidence per claim, and the step a referee would attack first.

Write a self-contained Markdown note to `answer.md` in the current directory. Rigor over length. No code.
