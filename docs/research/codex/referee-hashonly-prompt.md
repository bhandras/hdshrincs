You are refereeing one section of a mathematics / theoretical cryptography paper draft. Please act as a careful, sceptical referee. This is a proof-checking task: definitions, reductions, probability bounds.

Files in this directory:
- `section.tex`: background (security model, Rule A, Definitions W-UF and W-UNL, Assumptions on hashes, PRF and the anchor signature, the Position lemma) followed by THE SECTION UNDER REVIEW, "Security of the hash-only mode". It contains a scheme description, two new assumptions, a remark on a multi-target term, Theorem W-UF (hash-only mode), a definition of W-UNL up to stateless keys, Theorem W-UNL (hash-only mode), and proofs.
- `HashOnly.lean`, `P2mr.lean`: Lean 4 files (no Mathlib). The paper's W-UF proof invokes `HashOnly.forgery_reduces` for its case split. They compile; you do not need to compile them, only read them.

Background you may need: the scheme is a deterministic wallet over hash-based signatures. An "anchor" is a few-time stateful hash-based signature key (Merkle tree of d+1 one-time keys). A "stateless key" is an SLH-DSA style key. Both verifiers end by comparing a recomputed 16-byte root with a 16-byte slot taken from the leaf script; all hashes inside the signature schemes are keyed with the 16-byte seed from the script. A leaf script is (seed, stateless-root slot, stateful-root slot). Rule A and the scheduler are defined in the background part.

Please check, and report on each point separately:

1. Theorem W-UF (hash-only mode). Is every step of the proof valid? Specifically: (i) is the event E_C and its bound right, and is it enough for the hypothesis `hone` of the Lean theorem; (ii) do events (B1), (B2) imply the Lean hypotheses `hb` and `hsm` after the passage from "queried inputs" to "all inputs", and is the count of targets right; (iii) do the four cases of the Lean `Break` type map correctly onto Assumptions "Anchor signature", "Stateless signature" and "Disabled slots", with freshness of the forged message justified in cases (a) and (b); (iv) is any term missing from the bound, or is any term wrong by more than a constant?

2. Assumption "Disabled slots" and the remark after it. Is the claimed bound lambda * q_H / 2^128 correct under the stated modelling? Is the described matching strategy (a holder of the view key generates a key of its own under an honest seed and varies the last hash until the root equals one of lambda blinds) really a lambda-target search, for both the stateful and the stateless verifier, given that the signed message depends on the address? Is the claim that a constant slot gives lambda = 1 right?

3. Definition "W-UNL up to stateless keys". Is it a meaningful definition? Does it hide anything it should not, or is there a simpler adversary that distinguishes real from ideal for a reason the definition was not meant to allow?

4. Theorem W-UNL (hash-only mode). Is every hybrid valid and is the bound right? In particular: the claim that at most q_a unopened leaves share a seed; the consistency term; the claim that sorted branch hashing shows no leaf position; whether fee bumps (repeated fast spends of one address with the same leaf) and a fast spend followed by a fallback spend of the same address are handled; whether the refusal pattern is identically distributed; whether anything revealed by a fast spend of address i (the anchor seed and root) lets the adversary test membership of that anchor in the unopened leaves of another address i' with fewer than 2^128/q_a work.

5. Does the Lean theorem `forgery_reduces` say what the paper says it says? Are its hypotheses satisfiable and not vacuous? Is anything the paper needs missing from it?

For every problem you find: say where it is, why it is a problem, how serious it is (wrong theorem / wrong bound / gap in a proof that can be closed / presentation), and give the fix if you see one. If a step is correct, say so briefly. Do not pad the report: if a point is fine, one line is enough.

Write the report to `answer.md` in this directory.
