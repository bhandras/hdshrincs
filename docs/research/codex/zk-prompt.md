This is a quantitative question about proof sizes of published zero-knowledge proof-of-knowledge systems built from symmetric primitives (VOLE-in-the-Head / FAEST family, MPC-in-the-Head, Threshold-Computation-in-the-Head). It is design-space math for a research note on deterministic wallets for hash-based post-quantum signatures. I want formulas and byte estimates, with sources, not software.

## The relation to be proven

Public: 128-bit strings x_1..x_n and y_1..y_n.
Witness: a 128-bit secret a.
Statement: R = F(c, a) for a fixed public constant c, and y_j = F(x_j, R) for every j, where R is never revealed.
F(k, v) = E_k(v) XOR v, with E a block cipher used with a PUBLIC key k (so the key schedule is outside the witness; this is the "Even–Mansour style" trick used by FAEST-EM).

So the circuit is n+1 evaluations of a public-key permutation on secret inputs. The Fiat–Shamir transcript also binds an arbitrary message, so the proof acts as a signature of knowledge.

## Measured data points (libtalos_voleith, parameter set "EM-128s v3", AES-128 with a degree-7 S-box encoding, 80 witness bytes per AES evaluation plus 16 bytes for a)

| n | proof bytes |
|---|---|
| 1 | 4570 |
| 2 | 5450 |
| 4 | 7210 |
| 8 | 10730 |
| 16 | 17770 |

So the fit is about 3690 + 880·n bytes, i.e. 880 bytes per additional 80-byte witness block, which suggests τ = 11 repetitions.

## Questions

1. Reconstruct the proof-size formula for this proof system (FAEST v2 style: number of repetitions τ, GGM/batched all-but-one vector commitment opening size, witness-dependent part, constant part) and check it against the data above. State the formula symbolically and plug in numbers.
2. What is the asymptotic floor for λ = 128 as the witness length ℓ → 0, for the "s" (small) parameter sets, and what dominates it? How much do grinding / "one tree" batched commitments / larger trees buy, and at what prover-time cost?
3. For the n = 1 relation above (two nested one-way evaluations with the middle value hidden), estimate the proof size if E is replaced by each of these, using the best published in-the-head technique for each, and cite the paper for each number: (a) AES-128 as now, (b) Rijndael-256 or other wide-block variants if they help, (c) Rain, (d) AIM / AIM2, (e) LowMC, (f) a multivariate-quadratic one-way map (as in MQOM, "MQ on my Mind", or VOLEitH-MQ variants), (g) any other primitive you think gives the smallest proof. For each: witness bits per evaluation, estimated proof bytes for n = 1, marginal bytes per extra y_j, and the hardness assumption added. Note that composition of two quadratic maps is degree 4; say how the proof system handles the degree (extra witness for the middle value vs. higher-degree checks) and what that costs.
4. Is there any published transparent (no trusted setup), plausibly post-quantum proof system that would prove this relation in under 2 KB at 128-bit security? Under 1.5 KB? If not, explain the obstruction quantitatively.
5. If the proof may be shared by all n inputs of one transaction, give bytes-per-input as a function of n for the best two options from question 3.
6. A table summarizing: option, assumption, proof bytes for n = 1, n = 4, n = 16, prover/verifier time class, maturity (standardization-track, peer-reviewed, preprint).

Be explicit about which numbers are taken from papers (cite them), which are computed from formulas, and which are your extrapolations. If you can check current literature online, do; if not, say so and give your knowledge cutoff. Write the answer as a self-contained Markdown note to `answer.md` in the current directory. You may write and run small Python scripts for arithmetic and fitting; keep them in this directory.
