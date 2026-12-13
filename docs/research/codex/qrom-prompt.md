This is a question in theoretical cryptography: lifting two classical random-oracle proofs to the quantum random-oracle model (QROM). It is a mathematics task: definitions, reductions, probability bounds. Please work it out carefully and independently.

Files in this directory:
- `section.tex`: a security model (Definitions W-UF and W-UNL, Rule A), assumptions, a Position lemma, and then a section "Security of the hash-only mode" with a scheme description, Theorem W-UF (hash-only mode), a definition "W-UNL up to stateless keys", Theorem W-UNL (hash-only mode), and their proofs. Both proofs are for a CLASSICAL adversary.
- `HashOnly.lean`: a Lean 4 file with the deterministic case split that the W-UF proof uses (`forgery_reduces`).

Setting for the new question. The adversary is a quantum algorithm. It has quantum (superposition) access to the random oracles L, B, S (32-byte outputs) and to the 16-byte keyed hash H_16 used inside the two signature schemes. All interaction with the wallet (Addr and Spend queries, the view key, the final output) is classical. The PRF and the two signature assumptions are assumed to hold against quantum adversaries that make classical signing / PRF queries.

Please answer the following, each in its own section.

1. W-UF against a quantum adversary. The classical proof uses the event "two distinct queried inputs collide" and a completion H' that is defined from the table of queried inputs. A quantum adversary has no such table. Give a proof that works in the QROM. State the theorem with an explicit bound. Say precisely which set of inputs must be collision-free, who can compute it, and why the Lean hypotheses `hb`, `hsm` then hold for a suitable completion. State exactly which published QROM lemma you use for the collision term, with its exact statement and constant, and the source (authors, title, year, theorem number if you are sure of it; say so if you are not sure).

2. The "Disabled slots" assumption against a quantum adversary. What is the right bound for producing an input on which the keyed 16-byte random oracle returns 0^16, with q quantum queries, when the adversary may choose among many seeds? State the lemma you use, exactly, with constant and source. Does the number of seeds, leaves or wallets enter?

3. W-UNL against a quantum adversary. The classical proof samples leaf digests independently and programs L when a leaf is first opened; the bad event is a query to L on a script before that leaf is opened. In the QROM that argument does not go through as written. Give a proof that does. Be explicit about: (a) which lemma handles the fact that the oracle and the sampled digest are inconsistent before opening (one-way-to-hiding in some form, adaptive reprogramming, or something else), with its exact statement, constant and source; (b) how you handle that leaves are opened at adaptively chosen times, so the set of "hidden" points changes during the game; (c) whether the argument is per leaf (a hybrid over leaves) or global, and what loss that causes; (d) the final bound. Then say whether the bound is tight: what is the best quantum strategy you can see against unlinkability in this scheme (for example a Grover search for a 16-byte blind given a revealed anchor seed and root and a sibling digest), what does it cost, and how far is that from your bound?

4. Parameter consequences. The blind is 16 bytes. All of L, B, S have 32-byte outputs. The hashes inside the signature schemes are 16 bytes. For each of the three results above, state the number of quantum queries at which the bound becomes vacuous, and the number at which the best known strategy succeeds with constant probability. Would a 32-byte blind change any of these, and by how much?

5. Anything in the classical proofs that you believe is wrong or does not survive the move to a quantum adversary and is not covered by points 1 to 3.

Be precise about what you have verified versus what you recall. If you are not sure of a constant or a theorem number in a cited paper, say "not sure" rather than guessing. Do not pad.

Write the answer to `answer.md` in this directory.
