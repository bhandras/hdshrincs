# Referee report

**Major revision.** Theorem 1 has a repairable reduction. Theorem 2 is false for an allowed allocation rule. Proposition 2 is false as stated. Line numbers refer to paper.tex unless named otherwise.

## 1. Theorem 1 (W-UF) — gap

**Salt bound — gap.** “Salts are 128-bit values of a function of the uniformly random \(C\)” (245–246) gives no independence. For independent uniform salts, each triple agrees with probability \(2^{-256}\), so even \(\binom I3/2^{256}\) suffices. Assume the tail directly or add PRF advantage for an \(I\)-evaluation test of this event alone. Replacing the whole function in W-UF would be unjustified since the adversary knows \(C\).

**Bad — wrong.** “A hash query therefore names at most \(\mu\) honest hash values that it could collide with” (249) fails twice.

* Bad literally counts unrelated output matches. Tags separate inputs. Outputs can still coincide. Count only comparisons needed by verification. Once the destination input is bound, the three short roles (option, node, fallback) are correct. At matching salt and position each has at most \(\mu\) targets. The factor three is conservative. Enforce canonical \(j\) and depth, e.g. bind depth in dest. Otherwise explicitly include wrong-height and leaf/node comparisons against the honest root. A second fallback opening is already a fallback hash hit.
* The verifier takes the salt from the witness. A dest query can hit **any** of \(I\) destinations. Precompute honest commitments for the analysis. Charge \(Iq_H/2^{256}\) for fresh dest inputs and \(\binom I2/2^{256}\) for distinct honest inputs colliding. Count final verification in \(q_H\).

**Freshness — gap.** “distinct indices have distinct destinations” (267) also requires excluding *identical* dest inputs. Two equal salts are allowed. Scheme.lean:132–142 assumes injective salts. Simplest repair throughout is to abort on any salt repeat (cost \(\binom I2/2^{128}\) plus the PRF test), then use \(\mu=1\). Now all honest short inputs have distinct labels. After fixing their outputs, each fresh relevant query hits its target with probability \(2^{-128}\). No separate \(x_i\)-collision penalty is needed for W-UF. Descending from dest through equal children or through fb gives the stated split.

**(a) — gap.** “chooses \(C\) and \(a\) itself” (270–272) handles real fallback proofs correctly. But Assumption 3 supplies public seeds already. A fresh \(C\) need not reproduce them, which the holder can check. Give the reduction \(C\) with matching challenge keys, or let it specify their public seeds. Specify independent uniform master material or charge seed derivation separately. Stateful signing within \(d+1\) and context freshness then suffice.

**(b) — correct order, gap in Assumption 6.** “Replace the honest proofs by simulated ones … Extract” (274–277) is exactly the order Assumption 4 needs. Hybridize observable fresh, correctly bound fallback success. Require adaptive simulation in one consistent oracle environment and efficient extraction on a fresh statement/context. This costs \(q_{fb}\mathrm{Adv}^{zk}\) and one extraction error. The inverter needs only \(R\). Equal inner outputs give inversion, even for \(a'\ne a\).

“Given uniform \(a\) and public \(x\)” (211–213) has the right winning equations but leaves \(x\)'s distribution and selection unspecified. Sample independent uniform \(a,C\), give both to the solver, and let it output \(i,a'\) satisfying those equations at \(x_i=\mathrm{PRF}(C,\text{x},i)\). This covers adaptive target selection. A single independent challenge key cannot simply be embedded under disclosed \(C\).

## 2. Lemma 1 — wrong

“independent of everything else the adversary sees” (292–293) fails even for honest fee bumps. For \(K>1\) the next position equals the first with probability one. The opening itself is verifiable using \(j\). Require a uniform ordering conditional on the set, with allocation state, choice and success independent of that ordering given the set. State alone could remember the first pick. With unbiased sampling without replacement, exactly \((K-1)!\) of \(K!\) orders put the chosen anchor at each position. Claim uniformity only for first allocation conditional on that allocation information. Bumps reveal no further positions. Hiding the remaining permutation from oracle queries needs H4.

## 3. Theorem 2 (W-UNL) — wrong

**Counterexample.** “with a position-independent anchor rule” (303–304) allows choosing the smallest unused public seed among picks. Take \(N=K=2\) and request one fast spend at each of two indices. Both succeed. Real seeds appear sorted. Independent wallets each reveal their minimum, so a strict decrease occurs with probability nearly \(1/2\) even with ideal randomness. Require selection using only indices, availability and independent coins, independent of anchor contents and leaf order.

**Shadow — gap.** “a shadow copy of the real wallet's allocation” (184–186) leaves coupling unspecified. Use actual allocation in real. In ideal run a separate single-wallet scheduler with the same law on the adaptive requests. Advance the corresponding independent signer only on approval. Track reservations, bumps and exhaustion identically. An independent shadow gating real signing could approve an impossible spend.

**H1–H3 — gaps.** “Apply the same hybrids” (314) misses multiplicities. Count distinct indices touched through either oracle as \(q_a\). Specify independent derivation keys. Two single-key PRF switches cover one wallet. Budget multi-user advantages or sum over ideal wallets and any switched shadow. H2's \(q_{fb}\) factor works with adaptive simulation. Assumption 7 fits H3 precisely because after H2 nothing observable needs \(R\) except through the supplied \(y_i\). Assign challenge pairs lazily per index, consistently on repeats. Run the simulator also on substituted, potentially false statements, defining failure explicitly. One shared authority costs \(\mathrm{Adv}^{hprf}(q_a)\), independent authorities cost up to \(q_a\mathrm{Adv}^{hprf}(1)\) by hybridization.

**H4 — gap.** “never opened” (322–325) depends on future requests. Sample leaf digests lazily and program their oracle entries consistently on first opening. Charge guesses before disclosure, including prior queries. With distinct salts and positional tags, one query targets at most one hidden blind or hidden pair. Thus \(2q_H/2^{128}\) is conservative. Salt and \(x\) repeats together cost at most \(q_a^2/2^{128}\) per side. Compute sibling subtrees normally from these leaves using the shared oracle. Their digests need no independent replacement. Preserve the same tree and fb across both paths.

**Conclusion — gap.** “distinct coordinates” (331–336) needs an adaptive coupling. Under the repaired rule, couple refusals and first positions, draw fresh anchor randomness on first use, then retain that anchor's entire signing tape and counter per address. Induct on requests with shared oracle answers. The entire history of one address uses one coordinate. No signature unforgeability is needed. Triangle inequality permits twice a common upper bound only after correcting both sides' costs.

## 4. Lean — gap between model and manuscript

“This is exactly the hypothesis” (256–258) is **wrong**. Scheme.lean:50–53 and Merkle.lean:22–25 require global injectivity and leaf/node separation, impossible for these finite digests. Require only that equality to the target honest dest, fb, or each traversed honest subtree digest forces the same constructor and arguments for the corresponding verifier call. Separately require destination uniqueness against logged indices. The induction still works after threading the local hypotheses down the path (Merkle.lean:82–121). Add node indices to model the actual hash (17–19).

**Correct** under its hypotheses, forgery_reduces (Scheme.lean:148–178) constructs the two fresh cases. Its conclusion is existential. A fresh proof alone is no cryptographic break.

**Wrong.** “The deterministic core of both proofs is machine checked” (77) overstates Unlink.lean. Lines 33–55 prove a genuine fixed-selector bijection. Both factor identities (63–101) close by `rfl` once the transcript form is assumed. Neither derives that form nor handles adaptive selection or repeated addresses. Relabel row 409 as a conditional projection identity. Budget.lean:53–63 proves pigeonhole only. Sizes.lean:22–33 checks arithmetic only.

## 5. Proposition 2 — wrong

“or equals \(D_i\)” (368) does not follow from (i). For each of \(N\) indices and each one-bit message store in the view key the first \(t=\lambda/4\) bits of the hash of an independent uniform \(\lambda\)-bit secret. Publish both prefixes as the destination. Reveal the corresponding secret and verify its prefix with one query. Address derivation makes no queries. Conditions (i) and (ii) are vacuous. Independent traces intersect with probability \(2^{-\lambda}\). Wallets factor exactly and polynomial-query fresh forgery is negligible by a union bound over prefixes. Yet \(S=N\lambda/2\) contradicts the claimed \(N(\lambda-O(\log N))-o(1)\) for polynomial \(N\), \(Q=3N\), \(q=f=1\).

Require the final answer to equal \(D_i\), define \(q\) bounding address calls, allow unbounded local search with bounded oracle calls, and budget the observer for all verifications. Bound **any** pair intersection or union-bound pairs. Then (ii) keeps targets outside all derivation queries. Guess advice, replay derivations first, then guess distinct first-query slots. Each conditional list hit costs at most \(L/2^\lambda\), giving (d).

## 6. Claims — wrong as stated

Qualify “unlimited” (41, 436) by index space and security budgets. “\(N\) fast” is a ceiling on distinct addresses. Label 663 bytes first-use at \(K=8\). Restrict “unlinkability against everyone else” (71) to the repaired game. Drop “lose nothing” (72), unsupported multi-wallet and quantum extrapolations (281–286), and “must choose” (393). Measurements establish no universal proof-size floor.
