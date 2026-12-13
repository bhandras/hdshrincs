# Referee report

**Revise the proofs. Both quantum bounds survive the repairs below.** The main gaps are shared oracle access, the choice of which scripts to program, and conditioning on distinctness. The Position lemma needs a stronger hypothesis. The claimed numerical cap on game queries needs a path limit. I found no missing additive probability term under the corrected conventions.

Line numbers refer to `section.tex` unless a filename is given. I use $H_{16}$ for the draft's 16-byte hash.

## 1. The three facts

**(a) Collisions, 325–331. Correct.** [CFHL, Theorem 5.29, p. 21](https://arxiv.org/pdf/2010.11658#page=21) gives
$$
\left(2(q+1)ek\sqrt{10(q+1)/M}+\sqrt{2/M}\right)^2.
$$
Set $k=1$ and $M=2^n$. The extra query is already included. Since $(q+1)^{3/2}\ge1$, the coefficient can be rounded up from $(2e\sqrt{10}+\sqrt2)^2=346.18835\ldots$ to 347. [Zhandry, Theorem 3.1](https://arxiv.org/pdf/1312.1027#page=4) also checks out.

Use a disjoint union of tagged domains with injective encodings. For $B$ use the sorted pair, allowing equal entries. Reversibly compute the canonical input in scratch space, query once by XOR, then undo the encoding. Swapping children gives the same input. Cross-tag equal outputs count as collisions.

**(b) Hybrid, 332–338. Correct for controlled function queries. Scope gap for unrestricted changing oracles.** Fix the random tapes and base tables. Purify classical communication and measurements by keeping a transcript copy, and pad shorter runs. Require the same initial state and intervening operations. The two query gates may depend on time and on the **same history register**. Define $P_t$ on history and query input wherever these two gates can differ. Comparing the answers along two separately realized histories would not suffice. An oracle that secretly updates memory even on identical answers need not satisfy the claim.

The backward telescoping proof then works. The prefix uses the first oracle, the suffix is a common isometry, and $(O'_t-O_t)(I-P_t)=0$. This is the [BBBV hybrid method, Theorem 3.3](https://arxiv.org/pdf/quant-ph/9701001#page=7). No output factor is missing. For normalized purifications $v,w$, any event has probability difference at most the trace distance $\sqrt{1-|\langle v,w\rangle|^2}\le\|v-w\|_2$. Average after this comparison.

**(c) Search, 339–346. Correct. Add the last inequality.** Equivalently sample $H'$ independently uniform on nonzero values at each input, sample independent Bernoulli marks of rate $p=2^{-n}$ independently of $H'$, then overwrite marked values with zero to get $H$. This proves the claimed independence. In the $H'$ run the expected query mass on $M$ is $p$ per full query. Cauchy–Schwarz gives $\mathbb E\delta^2\le4q^2p$.

For fixed tables let $\Pi_M$ test the classical output and let $v,v'$ be the two final states. By projection and the $L^2$ triangle inequality,
$$
\sqrt{\mathbb E\|\Pi_M v\|^2}
\le \sqrt{\mathbb E\|\Pi_M v'\|^2}+\sqrt{\mathbb E\delta^2}
\le (1+2q)\sqrt p .
$$
Square this. The output-event bound alone would be too weak. Use $\le p$ for the baseline if failure outputs are allowed. Count any oracle-dependent setup.

## 2. Quantum W-UF

- **Key event, 169–174, 359. Correct.** The repeat test needs only PRF outputs on distinct blind inputs. Giving $C$ to the wallet adversary causes no PRF simulation problem here.
- **Set $X$, 361–370. Correct with an explicit end pass.** Include both spend logs, even recorded refusals. Complete every recorded tree, including ones skipped on refusal, and evaluate $S$ on all its leaves for **each** recorded message. Include the target tree and the submitted verification path, $L$ and $S$. On malformed outputs the finder can fail. The extra evaluations occur after the adversary finishes.
- **Collision finder, 367–370. Correct.** Run the entire experiment, keep the game's classical input/output pairs and emit any two distinct canonical inputs with equal values. This costs $q_H+q_G$ with all completion work included. Independent oracles and coins can be fixed as auxiliary randomness. No extraction from a superposition, guessing loss or extra verification query is needed.
- **Query cap, 109–112, 320–321, 365–366. Unsupported bound in this excerpt.** Define $q_s$ as a cap on Spend calls. With caching, one tree costs $K+1$ leaf and $K$ branch evaluations. Adding all messages costs $K+1$ more per record. The target plus verification costs at most $2K+3+h$ for submitted depth $h$. Thus $q_G\le q_s(3K+2)+2K+3+h_{\max}$ suffices. The printed cap works if Verify rejects paths longer than 128 before hashing. The honest tree depth does not limit a submitted path. Cite or impose that rule, or retain the actual query budget.
- **Completion, 184–196, 372–375. Correct with abstract types.** Embed real digests in a larger type closed under fresh formal leaf and unordered branch terms. Give $S$ a corresponding enlarged output type and define signature checks arbitrarily on formal messages. Keep the table on $X$ and give every other tagged input its own disjoint term, including inputs containing terms. This is a proof device, never an oracle supplied to the adversary. Outside Bad, uniqueness up to child swap and leaf/branch separation give `hb` (`P2mr.lean:47–54`). Injectivity of completed $S$ gives `hsm` even for unused options (`HashOnly.lean:166–173`). Script disjointness gives `hone`. Acceptance and all actual signed values are unchanged. The four conclusions concern the submitted witness (`HashOnly.lean:134–158,175–217`).
- **Reductions, 215–229, 314–320, 377–379, 397–398. Assumption gap.** Passing $L,B,S$ through is expressly allowed. The list for the assumption adversaries omits $H_{16}$. A private independent copy cannot reproduce the hash used by the challenger's keys and signatures. State explicitly that each reduction has superposition access to all four public oracles, sharing the relevant tables with its challenger. Keep signing and challenge PRF queries classical. This also covers H1. Given that convention, the reductions respect the per-key limits and need no guess of the winning key.
- **Slots, 127–133, 381–385. False sentence, correct bound.** Key generation can hit zero. No rejection rule is stated. Delete the last clause of 383–384. Run key generation, the slot adversary and verification as one search algorithm, outputting the tagged input of the final comparison hash on acceptance. Count **all** $H_{16}$ calls in $q_{16}$, including setup, simulation and final checks. The search bound already covers earlier zero hits. The classical $q_{16}/2^{128}$ bound follows by a union bound on fresh inputs. No extra key-generation term or seed multiplier is due. This uses the final-hash property asserted at 128–129.

## 3. Quantum W-UNL

**(a) $G_1$, 247, 258–265, 400–409. Gap for adaptive indices.** A fixed set of distinct scripts independent of $L$ gives the exact H1 distribution by independent replacement. The list of indices eventually named can depend on previous $L$ answers. Fixing every address at key generation does not make that selected list independent of $L$.

Use a deterministic cap $q_a$. After H1, pre-sample $q_a$ address records in order of first use, padding unused records. Bind a new index to the next record and reuse it thereafter. Sample the shared pools once, use the actual shared anchor references in the real game, and give each ideal record its own wallet and the prescribed shared fallback pool. The fresh per-index random-function outputs have exactly this law. Now all $n$ scripts are independent of $L$ as a collection, even if some records are never used. They need not be mutually independent. Use fixed query caps throughout the bounds.

**(b) Hybrid, 411–424. Correct direction and constants with the following construction.** In both games use $y_\ell$ directly for tree computations and signing. Only the adversary's $L$ gate changes. In $G_2$ maintain an override table populated only at openings. Define it even on duplicates, for example by letting the latest opening win. Never check for a duplicate against a hidden script.

Fix the other randomness and treat $b_\ell$ as an external tape entry read only at opening. Let $U_\ell$ project onto histories where $\ell$ is still unopened. The subnormalized vector $U_\ell\phi_t$ in $G_2$ is the same for every value of that entry. Indeed, unopened histories have never read it, and opened histories never return to this subspace. This concerns the working state with the hidden tape held outside it. A register literally storing the blind would itself depend on it. Adaptivity causes no problem, including queries before first use of an address.

For fixed key suffix $c_\ell$, the input projections $Q_{b,c_\ell}$ for distinct blinds are orthogonal. Thus
$$
\mathbb E_{b_\ell}\|Q_{b_\ell,c_\ell}U_\ell\phi_t\|^2
=2^{-128}\sum_b\|Q_{b,c_\ell}U_\ell\phi_t\|^2\le 2^{-128}.
$$
The union over unopened scripts bounds the difference projector. Sum squared masses, then use Cauchy–Schwarz to get $\mathbb E\|P_t\phi_t\|^2\le n/2^{128}$ and $\mathbb E\|P_t\phi_t\|\le\sqrt n/2^{64}$. Telescoping costs $2q_H\sqrt n/2^{64}$ per game, counting only $L$ queries.

**(c) Distinctness, 401–403, 415–422. Conditioning gap.** Given distinct scripts and the other blinds, some blind values may be excluded. The uniform average above would then be unjustified. Let $D$ mean all scripts are distinct. Charge $\Pr[D^c]\le\binom n2/2^{128}$ once per game. Apply the fixed-tape comparison only on $D$, bounding its contribution by
$$
2\sum_t\mathbb E[\mathbf1_D\|P_t\phi_t\|]
\le 2\sum_t\mathbb E\|P_t\phi_t\|.
$$
Here use the union projector from (b) on **all** tapes. This keeps the $G_2$ average unconditional. For an exact H1 game on all tapes, define $G_1$ on duplicates by sampling one digest per distinct script and using it for all copies. The separate charge covers those tapes. Do not condition the final coupling.

**(d) Equality, 282–298, 426–429. Correct with a common evolving oracle.** Equality of classical transcript laws alone would be insufficient. Share base tables, digests, blinds, fallback material and the real allocation with the scheduler. The scheduler determines success. On the first success the ideal wallet has no competing address. Couple the two chosen positions by a common uniform $j$ (see §5). Complete each hidden permutation uniformly subject to that choice. Give the two newly exposed anchors the same fresh seed, secret and signing coins, keeping their state for subsequent calls. One can defer sampling unused key material conditional on the common hash tables. Accidental equality with a previous key value is allowed.

Each classical history now produces the same reply and the same override update, even on duplicate scripts. Thus the entire next quantum oracle gate agrees on every input. Induction on classical messages and quantum operations gives identical adversary states. This also covers fallback before fast and adaptive refusals.

**(e) Bound, 388–395, 429. Correct after these fixes.** Twice the statistical charge is $n(n-1)/2^{128}\le n^2/2^{128}$. Twice the hybrid cost is $4q_H\sqrt n/2^{64}$. H1 already counts both games, once real and at most $q_a$ ideal. The sampled scheme needs $(q_a+1)\mathrm{Adv}^{\rm prf}$. The stated three-stage derivation allows the looser $3(q_a+1)\mathrm{Adv}^{\rm prf}$ with the largest relevant evaluation budget.

## 4. What the bounds mean

**Thresholds, 432–444. Correct approximations.** The exact collision expression reaches one at $((2^{128}-\sqrt2)/(2e\sqrt{10}))^{2/3}-1\approx2^{82.598}$, the 347 relaxation near $2^{82.520}$. The other crossings are $(2^{64}-1)/2$ and $2^{62}/\sqrt n$ for $n>0$, before integer rounding. The first two budgets include game work.

**Interpretation, 440–447. Wrong attribution.** The $2^{256/3}$ generic collision scale is for the wallet's 32-byte hashes ([Zhandry, Theorem 2.2](https://arxiv.org/pdf/1312.1027#page=4)). The $2^{64}$ search scale is for a 16-byte zero target. A collision of arbitrary type or an arbitrary zero preimage need not yield an accepted witness. Label these generic query costs. Neither proves a security level for the two signature assumptions.

**Exposed digests, 101–108, 447–449. Overstatement.** Every successful fast path gives $L(f_i)$ and the sibling subtree roots on the option path. The bottom option sibling is a leaf for a perfect tree with $K\ge2$. For $K=1$ there is none. For $K=3$ the shallow option can have a two-leaf sibling subtree. The opened option's own digest is computable. A fallback path gives $\rho_i$, which itself is an option digest for $K=1$.

**Grover and linking, 232–244, 447–452. Correct conditional cost, wrong general conclusion.** Fix one known full key suffix $c$ and an exposed digest set $T$. Search over blinds $b$ with predicate $L(b;c)\in T$. For $u$ distinct marked blinds the query scale is $\Theta(2^{64}/\sqrt u)$, assuming coherent membership testing. For $r$ Grover iterations the success probability is $\sin^2((2r+1)\arcsin\sqrt{u/2^{128}})$ ([Boyer et al., §3](https://arxiv.org/pdf/quant-ph/9605034#page=2)). This gives the stated small-query order up to constants. Count marks under **one** suffix, allowing for accidental hits. Counting every observed digest regardless of key gives no such speedup.

A fallback-key match is allowed in both games. A hidden option matching another address's exposed anchor can distinguish. For example, take $K=N=2$ and fast-spend two different addresses. In real, the second must use the other anchor, so its sibling is under the first exposed key. In ideal, the second wallet's sibling key is independently generated. Search for the second sibling digest under the first key. Accidental matches aside, only real has the planted solution. This explains the signal that a fallback match lacks. The attack and bound have matching parameter dependence only when $u$ is comparable to $n$. Delete the unconditional threshold claim.

**32-byte blind, 453–455. Correct with fresh full-width PRF outputs.** The hybrid denominator becomes $2^{128}$, the W-UF birthday denominator $2^{257}$, and the quantum W-UNL duplicate-blind denominator can also become $2^{256}$. One revealed script grows by 16 bytes. The slot bound stays unchanged. At this width even an unrelated digest has one expected preimage over all blinds for a fixed suffix, so the 16-byte interpretation of a hit cannot simply be carried over.

## 5. Position and the classical section

**Position, 60–76. False as a standalone lemma under marginal independence.** Independence of the view from the permutation, even given the pick set, need not hold jointly with the allocation state. For $K=N=2$ label anchors by bits. Let $R$ be the position of anchor zero and $T$ an independent fair bit naming the already assigned anchor. A prior view consisting of $V=R\oplus T$ is independent of $R$. Rule A must choose $1-T$, so $j=1\oplus V$. Requesting the spend only when $V=0$ forces $j=1$. This abstract view satisfies the stated hypothesis. H2 rules it out.

Require the permutation to remain uniform given the set, pre-choice history (including any adversary state), assigned indices and allocation coins **jointly**. For a quantum view require the corresponding conditional state to be permutation-independent. State the conclusion for the first **successful** fast spend and later successes. Refusal reveals no position. Under this condition the selected anchor is fixed given those data, so its inverse position is uniform.

**Uses, 74–79, 282–298, 426–429. Both hash-only H2 uses pass.** Defer the order until the first success. Earlier addresses, fallback paths and oracle updates use independent position digests and opened data. Refusals use sets only. Nothing exposed uses this permutation, jointly with the allocator. This proves the stronger condition even when path lengths reveal depth. H4 is absent and cannot be checked. At 77–79 the smallest-seed example biases selection but does not generally sort successive seeds across different pick sets. Restrict the ordering example to $K=N$.

**Classical W-UF, 153–230. Correct.** The tagged birthday bound includes all game and adversary queries. For unused leaves even a formal $L$ value can be fed to the completed $S$. The log overapproximation in `HashOnly.lean:117–129` only strengthens freshness. The same completion convention as in §2 suffices.

**Classical W-UNL, 247–280. Correct with an explicit reference game.** Use the first-use records from §3 and evaluate early guesses in the unconditioned delayed-programming game. A previous miss in the original game need not leave a blind uniform. For each address count a hit only when its seeds are distinct. That local test uses no blind, and the query seed then selects at most one candidate. Its unopened blind costs $2^{-128}$ even for a guess before naming. Union bound over addresses and queries. Charge the within-address seed and cross-address blind pairs separately as in 265–270. The resulting cost per game is $(q_a q_H+\binom n2)/2^{128}$, giving the displayed classical bound. At 93–95, 258–264 and 68–69 specify separate PRF inputs, uniform key indices and unbiased ordered sampling without replacement after H1. Distinct indices alone do not ensure uniform order. A biased sampler would need a separate comparison to the uniform scheduler.

**Wording, 287–290, 302–307.** Fresh key material can repeat by chance. Say it was previously unexposed. A revealed anchor supplies the known suffix for blind search, as in §4. Replace “does not help” with the remaining per-guess cost.

**Verification scope.** I checked the linked theorem statements and search formula directly, derived the probability estimates above, and compiled both supplied files unchanged with Lean 4.14.0. `#print axioms HdShrincs.HashOnly.forgery_reduces` reported only `propext`. Lean checks the deterministic implication. The game reductions and probability bounds were checked by hand. I did not verify the prototype, external verifier details, the missing H4 or a literature-wide claim of “best known.”
