You are refereeing a mathematics / theoretical cryptography manuscript. This is a proof-checking task: pure mathematics about hash functions modelled as random oracles, Merkle trees, and reduction proofs. No code needs to be run against any system.

Files in this directory:
- paper.tex: the manuscript (LaTeX).
- Merkle.lean, Scheme.lean, Budget.lean, Unlink.lean, Sizes.lean: Lean 4 files that the manuscript cites. They already compile; you do not need to build them.

Please act as a careful, sceptical referee. Write your report to answer.md in this directory.

For each item give a verdict (correct / wrong / gap) and, where wrong or gapped, the smallest fix.

1. Theorem 1 (W-UF). Check every step: the bound on the event Bad (count of roles, the factor mu, the term I^3/2^256 for three addresses sharing a 128-bit salt), the case split, the two reductions. Is the reduction in case (a) sound given that the reduction must also answer fallback queries (it knows the authority a)? In case (b), is the order "simulate proofs, then extract" consistent with simulation-extractability as stated in Assumption 4? Is Assumption 6 (second preimage in the input) the right statement for what the proof needs, and is it stated as a well-defined game? Is any term missing from the bound (for example PRF terms, collisions among x_i, or the adversary finding a second opening of the fallback leaf)?
2. Lemma 1 (Position). Is the claim true as stated? Check the hidden assumption that the chosen anchor is independent of the order rho given the set. Does the adversary learn anything about rho from other openings of the same address (fee bumps reuse the anchor, so the same j)?
3. Theorem 2 (W-UNL). Check the hybrids H1-H4 and the final step. Specific worries: (i) the game definition with a "shadow" wallet deciding refusals: is it well defined and does it make the real and ideal games comparable? (ii) H3 uses Assumption 7 with q_a values while R itself is never given to the adversary: is that right? (iii) H4: sibling digests on an opened path are hashes of unopened leaves; are they covered? (iv) the final step claims the transcript is a function of per-address uniform values and of one anchor's randomness; do the stateful signatures of one anchor (several, for fee bumps) fit that? (v) is the factor 2 and each term justified?
4. Do the Lean statements actually match the manuscript's use of them? In particular: does `forgery_reduces` in Scheme.lean capture the case split in Theorem 1, and is the hypothesis `Prims.Ideal` (global injectivity) stronger than what "outside Bad" gives (injectivity only relative to honest values)? If stronger, say exactly what weaker hypothesis would suffice and whether the Lean proof would go through with it. Does Unlink.lean prove anything non-trivial, and is the manuscript's description of it accurate?
5. Proposition 2 (conditional counting bound): is the proof sketch consistent with its statement?
6. Any overclaim in the abstract, introduction or tables relative to what is proved.

Be concrete. Quote the sentence you object to. Do not rewrite the paper. Keep the report under 1500 words.
