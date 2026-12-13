# Size questions for a hash-based signature encoding (mathematics only)

Purpose: I am writing a research paper on key derivation for hash-based signatures in a Bitcoin
wallet. I need independent answers to five self-contained size questions. Each is a question about
parameters, counting, or known results in the literature. Please answer each one separately, show
the arithmetic, cite papers by title where you rely on them, and say plainly when you are unsure or
when a number is your own estimate. Write the full answer to `answer.md` in the current directory.
No code is needed, but you may write and run small Python scripts to check arithmetic.

Common setting: all hashes are SHA-256 truncated to n = 16 bytes, modelled as random oracles.
Target: 128-bit classical security. "Size" means bytes sent by the signer to the verifier.

## Setting

A signer has a pool of N one-time keys ("anchors"). Anchor a has a public 16-byte seed s_a and a
16-byte root T_a. A verifier-side party (the "viewer") knows all (s_a, T_a) and a secret 32-byte
value C. Address i is a 32-byte digest D_i that commits to K = 8 anchors chosen by a PRF from C.
To spend address i the signer picks one of its K anchors that no other address has used and signs.
An outside observer (who does not know C) must not be able to tell which two spends belong to the
same viewer, and must not learn anything from one spend that it can test against another spend.

Current encoding of a spend, 663 bytes:
- 548 bytes: a WOTS+C signature with w = 16, 32 chains of 16 bytes, target sum 240, no checksum
  chains, a 2-byte grinding counter, a 16-byte randomizer, 2 bytes of indices, and one 16-byte
  authentication node of an unbalanced XMSS tree (each later signature under the same anchor adds
  16 bytes).
- 115 bytes of commitment opening: 3 header bytes, a 16-byte per-address salt, the anchor seed s_a
  (16), a per-leaf blind (16), three Merkle siblings (48), and one more sibling for a second kind of
  leaf (16). Leaf j is H(salt, j, s_a, T_a, blind_j). The blinds are needed because (s_a, T_a) of a
  sibling anchor become public later, when some other address spends that anchor.

## Q1. One-time signature size

For WOTS+C style signatures (target sum, no checksum chains) on a 128-bit message digest with
16-byte chain values, tabulate for w in {4, 16, 64, 256, 1024}: number of chains, signature bytes,
number of hash calls in verification as a function of the target sum S, and the expected number of
signer grinding attempts as a function of S. For each w give one sensible choice of S and the
resulting numbers. Then: is there any known hash-based one-time signature with fewer than 16 chain
values of 16 bytes at this security level (for example by shortening the digest that is encoded,
with the signer grinding extra structure)? State the security argument and its cost. What is the
smallest one-time signature you can justify, and what does verification cost?

## Q2. Commitment overhead

The 115-byte opening above reveals one of K = 8 committed pairs (s_a, T_a) and must hide the other
seven, even after those seven pairs become public later. Binding must hold at about 128 bits with
up to 2^40 addresses in existence (multi-target). What is the smallest opening you can construct in
the random-oracle model, as a function of K? Give the construction and the binding and hiding
arguments. Is there a lower bound? Consider at least: dropping the salt, deriving the blind of the
opened leaf from other fields, non-Merkle commitments to a set of K values, and unbalanced trees.

## Q3. Marginal cost of one more statement in a VOLE-in-the-Head proof

A proof system (FAEST v3 style, EM-128s parameters, 11 repetitions) has size
2201 + 55 d + 11 W bytes, where d is the maximum constraint degree (currently 7) and W is the
number of witness bytes. The prover knows one secret 16-byte R. For n public 16-byte values
x_1..x_n the public outputs are y_j = G(x_j, R). Currently G(x, R) = AES-128_x(R) xor R, which
costs W = 64 bytes per j (four committed AES states), so each extra statement adds 704 bytes.
Requirements on G: (i) given many pairs (x_j, y_j), finding R is hard; (ii) the y_j for distinct
x_j are jointly pseudorandom to someone who does not know R; (iii) given R and x, finding R' != R
with G(x, R') = G(x, R) is hard.
List candidate functions G with fewer witness bytes per statement (for example designs over
GF(2^128) or GF(2^8) with few multiplications or inversions: Rain, AIM/AIM2, MiMC-like maps,
LowMC, others). For each: witness bytes per statement at the best degree d, the change in the
55 d term, the best known attack when the adversary sees n pairs with chosen or random x_j for
n up to 2^20, and whether the design was analysed for that many pairs. Which candidate would you
pick and what would the per-statement cost be?

## Q4. Few-time stateless hash-based signature

What is the smallest stateless hash-based signature with 16-byte hashes that keeps 128-bit security
when at most r signatures are ever made under one key, for r in {1, 2, 4, 8, 16, 64}? Consider FORS,
FORS+C, PORS+FP, and anything better you know. For each r give the parameters, the size in bytes,
the security level after exactly r signatures on adversarially chosen messages, and how fast the
security falls after r is exceeded (say at 2r and 4r).

## Q5. Anything else

Given the setting, where else could bytes be saved in the 663-byte spend, or in a 4,346-byte proof
whose fixed part is 2,586 bytes (of which 2,000 are GGM tree openings and commitments)? Name
concrete published techniques and the bytes each would save. Separate what is established from
what is speculative.

## Output

`answer.md` with sections Q1 to Q5. Start each section with a two-line summary: best size you can
justify, and confidence (high, medium, low). Tables where they help.
