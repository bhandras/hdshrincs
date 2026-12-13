# Referee report on the hash-only mode

**W-UF needs a corrected hash bound and an explicit signing limit.** The adaptive choice of the signed message invalidates (B2)'s probability estimate. The four-way reduction works. **W-UNL can keep its displayed bound** under the intended uniform sampling model, with a different collision argument. The disabled-slot upper bound holds conditionally. Tightness needs more structure than the final hash comparison.

Line references are to `section.tex` unless a Lean file is named. Write $R=2^{128}$ and $D=2^{256}$. I use classical random-oracle queries, distinct tags and unambiguous encodings.

## 1. W-UF

### (i) The key event and `hone` (86–92, 148–153)

**Correct, subject to the derivation cost.** Take $I$ to bound the entire allowed index domain, including the forgery. Put $n=I(K+1)$. For each same-type pair, equality requires equal independent blinds, even for a repeated key. For a mixed pair it requires equal seeds from distinct derivation domains. Each necessary event has probability $1/R$ in the random-function experiment. The union bound $\binom n2/R$ suffices. Excluding all duplicates is stronger than `hone`, which only needs separation across addresses.

The PRF test concerns the marginal probability of a key event. It need never give anyone the challenge key $C$. It can test the union of the necessary events above using only referenced seeds. Alternatively, generate roots lazily and test script equality directly. **Specification gap.** The $3n$ budget allows one evaluation per index choice, blind and referenced seed. Lines 86–88 do not specify such a sampler. Give its cost or use the actual evaluation bound. Account for any truncation or sampling bias, also in H1 below. State the domain $I$ explicitly. Counting funded addresses alone would not restrict the game at 16–20.

### (ii) Hash targets and the passage to total functions (155–173)

**Counts correct.** A full binary tree with $K+1$ leaves has $K$ internal nodes. The two upper bounds are $I(2K+1)$ and $q_s(K+1)$. The latter covers both logs and all candidate scripts, as required by `HashOnly.lean:151–152`.

**(B1) works.** Compare tagged inputs, canonicalizing branch pairs before comparison. Include both directions of leaf/branch confusion. One can expose all honest trees first, charging each new honest output against earlier honest outputs and each later query against the honest targets. This gives the stated (B1) term if $q_H$ includes that enumeration. For lazy accounting the repair below avoids enumerating unused trees.

**(B2) is underestimated by more than a constant.** Fix one known fallback script $f_i$. Among $Q$ distinct messages the probability of a repeated $\mathsf S(\mathsf L(f_i),m)$ is

$$
1-\prod_{r=0}^{Q-1}(1-r/D) \simeq \binom Q2/D
\quad (Q\ll\sqrt D).
$$

On a collision, request a fallback spend for one message and submit the same witness for the other. The prefix $b'_i$ is unchanged. This wins with $q_s=1$ and no fresh signature. The recorded target was selected **after** seeing the outputs. For fixed $I,K$ the discrepancy from the claimed linear estimate grows with $Q$. This refutes the estimate for Bad even if other terms in the final inequality are numerically larger.

**Repair and Lean bridge.** Exclude any collision between distinct queried tagged inputs of $\mathsf L,\mathsf B,\mathsf S$, including the game's signing and final verification calls. This costs at most $\binom{q_H}{2}/D$. It suffices to do the following.

1. Preserve the transcript, including the actual target tree and witness computation. Complete unqueried leaf and branch inputs with values outside the target tree's digests. Respect branch sorting. Then `P2mr.lean:47–54` holds.
2. Form the distinct log inputs $(\mathsf L'(s),m_0)$ required by `hsm`. Preserve queried outputs. Give each missing input its own unused output. Map all remaining inputs outside these protected outputs. There is ample room in the nontrivial parameter range, or use abstract enlarged types for unused values in Lean.

This also explains the original events' deterministic role. Outside (B1) and (B2), preserve honest leaf hashes used to specify the targets, and perform the same completion for missing log inputs. Two unevaluated log targets need not have distinct values in the original oracle. The hypotheses hold for this completion. They generally fail for the full random functions.

### (iii) The four reductions (174–202)

**Correct under the signing budgets.** For (a) an earlier signature under $t$ would satisfy `SignedSf`, which overapproximates the log by allowing any option. For (b) equality of the full signed strings gives equality of the fixed-width prefix and of $\mu$. A prior signature under $k$ therefore satisfies `SignedSl`. In either case `hsm` gives the same message and leaf digest, `leaf_unique` the same script, and `hone` the same address. This contradicts freshness. No uniqueness of public keys is needed.

In (c) give the slot challenger $(i^*,j,X,\sigma^*)$ with $X=T_{a_{i^*,j}}\|\mu^*$. In (d) give $(i^*,\mu^*,\sigma^*)$. One slot reduction handles both. The other key family can be sampled locally in (a) and (b). Rule A enforces the anchor budget.

### (iv) The corrected statement (105–109, 136–145, 194–198)

**Missing hypothesis.** The stateless assumption stops at $2^{40}$ signatures per key. Neither the game nor the scheme imposes that limit. Restrict the theorem accordingly, for example by $q_s\le 2^{40}$, or enforce a shared per-key counter in both games. A sentence inside the reduction cannot impose this on the adversary.

With that restriction and the actual PRF budget, replace the entire last fraction at 144 by $\binom{q_H}{2}/2^{256}$ using the repair above. No extra factor for guessing the index, key or signature type is needed.

## 2. Disabled slots and the multi-target remark (111–134)

**Conditional upper bound correct.** Fix the independent derivation table, including seeds and blinds. Let $L$ be the maximum number of *distinct disabled values* for one seed, taking the union over compatible comparisons. Every fresh final-hash input has conditional hit probability at most $L/R$. Count the first evaluation even if it occurred during key generation, and include final verification. Repeated inputs give no new chance. Thus $\min(1,q_H L/R)$ bounds conditional success. Average over the table for an unconditional bound. The paper's script count $\lambda$ is a valid, possibly loose, replacement for $L$. This argument uses the extra independence model in the remark. Ordinary secret-key PRF security alone does not justify replacing a public-$C$ function in the adversary's view.

**Seed multiplicity needs qualification.** Distinct indices can have equal seeds, including across key families. Thus $\lambda\le I$ needs a no-seed-collision condition. For independent uniform seeds its failure probability is at most $\binom{N+M}{2}/R$. The two quoted loads are means for individual keys. A maximum can be much larger, especially for sparse loads. The bit counts are illustrative for a dominant, concentrated fallback load with $M=64$, not universal losses. A constant disabled slot gives $L=1$ even with seed collisions. The script count $\lambda$ can still be large. Keep the dropped blind committed by the leaf hash.

**Matching strategy needs justification.** Count distinct targets for the same seed **and verifier**. A trial against one verifier need not cover a mixed bucket. For $u$ such values and $Q$ independent root trials the hit probability is $1-(1-u/R)^Q$. The slot game allows arbitrary messages. For a wallet spend, the useful construction must retain signing ability *after* learning which address matched.

- **Stateful.** In a nontrivial Merkle tree, retain a signable child subtree and vary the opposite top authentication node. The candidate root is independent of the eventual message. After a match, sign that address's $\mu$ with the retained key and use the matching path.
- **Stateless.** For the usual SLH-DSA hypertree, retain signing capability for one half of the top tree and vary the other top node. After a match, use the matched public root and the required $T_a\|\mu$ in message hashing. Vary the signature randomizer until the top leaf index is in the retained half (about two trials for a uniform bit), then complete the signature. This handles the public root's role in index selection.

Thus address dependence need not cost a factor of the target count. State the free authentication-node and index-selection properties, and separate setup and final signing cost from the root trials. The abstract final-comparison premise alone proves no matching lower bound. “Only a holder” is also too strong. A public opening supplies its script and path. The view key gives access to *unopened* targets.

## 3. W-UNL up to stateless keys (23–44, 205–214)

**Meaningful, with deliberate leakage.** The ideal must use the shared key in the committed fallback leaf from the first address derivation, and in every subsequent signature. With that reading I find no simpler unintended distinguisher. Independent fallback keys would already be distinguishable by comparing two opened public keys. Conversely, this ideal permits *all* effects of sharing those keys, plus the common scheduler's refusals. It does not formalize leakage of just an equality bit. The visible identifier is the seed/root pair, generally not the numerical index $k_i$.

**Wrong expectation for repeated spends.** Two fallbacks at one address match with probability one. The stated expectation holds for $F$ fixed distinct addresses with independent uniform assignments, each used once. For fixed per-address multiplicities $r_i$ independent of the assignments, the expectation is

$$
\sum_i \binom{r_i}{2}+\frac1M\sum_{i<j}r_i r_j.
$$

Adaptive repetition based on observed matches need not obey even this fixed-count calculation.

## 4. W-UNL hybrids

**H1 (83–88, 228–231), accounting mismatch.** Gen already samples independent uniform secrets. Replace only the derivation function keyed by $C$ in real and by each $C_i$ in ideal. Thus $(q_a+1)\operatorname{Adv}^{\rm prf}$ suffices, using a common upper bound for the actual per-key evaluation budgets. The displayed coefficient is conservative. If secret-derivation PRFs are intended, specify their independent master keys in Gen. Require separate derivation domains, uniform ordered sampling without replacement and independent uniform $k_i$. Take $q_a$ as an upper bound covering either oracle, including spend-only indices.

**H2 (232–239), two false claims, same bound after repair.** Distinct indices need not have distinct seeds. Also $(p,b,T)=(p',S,b')$ requires $p=p'$, $b=S$ and $b'=T$, which allows $b\ne b'$. Even pairwise distinct blinds therefore do not ensure consistency.

Put $n=q_a(K+1)$. In each game pre-sample rows in order of first use. Charge **one event per unordered pair of positions** as follows.

| Pair | Event charged |
|---|---|
| Same address, any types | Equal seeds |
| Different addresses, same type | Equal blinds |
| Different addresses, different types | Equal seeds |

Each pair costs $1/R$ before conditioning on the transcript. Within an address the anchor indices are distinct. Mixed seeds come from independent domains. Across addresses a repeated anchor or stateless index is allowed, so the same-type row charges blinds. The union costs at most $\binom n2/R$ per game. Outside it every script is distinct and each seed occurs at most once per address.

Use a comparison game that caches independent leaf digests, programs on first opening and never tests hidden scripts to decide how to answer. Specify a common rule even for conflicts, e.g. overwrite on first opening and charge the disagreement. For a fixed query and address there is at most one candidate of the queried seed outside the row collision event. Its still-hidden blind is independent of the comparison transcript. Count guesses **before address derivation too**. Equivalently, defer each blind until opening or the end of the experiment and compare it with all earlier guesses. Bound intersections with good rows by dropping the other collision exclusions, so no conditional-uniformity assumption about distinct blinds is needed. This costs $q_a q_H/R$ per game. Equal digest outputs at distinct inputs are legal and need no penalty.

Together the two games cost at most

$$
\frac{2q_a q_H+2\binom n2}{R}\le\frac{2q_a q_H+n^2}{R}.
$$

**Equality after H2 (241–252).** Couple the comparison games without conditioning on absence of bad events. Use the same oracles, per-address digest arrays, blinds, stateless keys and index choices $k_i$.

- **Refusals.** Use the real pick sets, Rule A coins, assignments and counters for the ideal scheduler. A scheduler success advances the local wallet once. That wallet has no competing address. Failures advance neither signing state. This couples the pattern for adaptive histories after H2. Equality of marginal scheduling laws alone would not prove equality jointly with prior answers.
- **Anchor and position.** Assign the same fresh key material to the selected, previously unassigned anchor in both games. Given the history, the unused key material is independent of the allocation decision. Fresh draws can coincide in value. The signature must depend only on that key, message, local state and signing coins, as in the described scheme. Sorting removes direction bits, but path length can reveal depth in an imperfect balanced tree. By the Position lemma (59–69), draw one common uniform position and complete each ordering uniformly given its set and chosen anchor at that position. H2 makes this deferred choice possible even after an address or fallback query. No assumption that $K$ is a power of two is needed.
- **Repeated and mixed spends.** Cache the entire per-address tree, chosen option, blinds and opening paths. A fee bump reuses the script and advances the anchor's one-time key counter. A fallback reuses $k_i,b'_i$ and the shared signing key. The last sibling in the fast fold is $\mathsf L(f_i)$ and the fallback path gives $\rho_i$. Both agree with the same cached tree in either order. “Fresh blind” at 249 applies only to first opening.

**Membership (246–248, 255–258).** Knowing $(p,T)$ leaves $\mathsf L(p,b,T)$ with one unknown uniform blind. Even a directly exposed sibling digest gives only a guess test. For one specified other address the extra hit probability is at most $q_H/R$ outside the collision charge, or $q_a q_H/R$ across addresses. There is no faster generic test from the revealed key in this model. This is not a lower bound on inference from allocation. For $K=1$, after the first assignment a first fast refusal at a second address proves overlap. The ideal explicitly permits that signal.

## 5. What Lean proves

**Sound and nonvacuous, with a weaker conclusion than the prose.** `P2mr.lean:39–54,58–100` allows arbitrary path lengths and both orientations, including sorted hashing. `HashOnly.lean:148–167` proves membership and the freshness implication. As a concrete model, take one address with two distinct leaf digests, a third digest for their branch and a spare value for all other inputs. Use empty logs and an accepting anchor signature on an option with the fallback digest as sibling. All hypotheses hold, including acceptance. Nonempty logs are covered by the completion in §1.

**Formalization gap (168–175, `HashOnly.lean:124–156,168–199`).** `Break P W fastLog fbLog` is a proposition with no target index, message or witness parameter. Its statement permits an unrelated break. The proof actually uses the supplied index, script, signature and computed message in each branch. The paper can cite that construction and give the direct case split on the submitted witness, or index `Break` by those data. The reductions can inspect the parsed witness directly. Sampling, oracle completion, signing limits and probability estimates remain paper obligations.
