# Referee report on the hash-only mode

**Both displayed bounds survive under the intended sampling and allocation rules.** Two proof steps need repair. The slot reduction uses the wrong wallet. H2 misses a query made before a later opening. Neither repair adds a probability term. The running-time claim for W-UF needs qualification.

Line numbers refer to `section.tex` unless a Lean file is named.

## 1. W-UF

**(i) Correct, lines 144–161, 179.** Take the index type to be the full allowed domain of size $I$. For $r=I(K+1)$, script equality implies blind equality. Distinct blind inputs give a random-function bound of $\binom r2/2^{128}\le r^2/2^{129}$. The PRF test concerns key generation alone. It never has to give the hidden challenge key $C$ to the wallet adversary. Excluding all repetitions is stronger than `hone`, which only excludes sharing a target leaf across indices.

**Running-time gap, lines 145–148, 156–161.** The PRF test can enumerate the entire domain even for an adversary making one spend query. Charge that time and storage separately from the three forgery reductions. Testing for duplicate blinds alone suffices and avoids generating signature keys. The $q_{gen}$ budget covers the evaluations, but does not establish “similar running time.”

**(ii) Correct, lines 163–181.** Count distinct tagged inputs, canonicalizing branch pairs. Each new answer matches a previous one with probability at most the number of previous answers divided by $2^{256}$, even adaptively. Including the game's calls gives $\binom{q_H}2/2^{256}\le q_H^2/2^{257}$. No extra term for final verification is needed.

- The target tree, actual signing computations and accepted verification are queried. Arbitrary path siblings need no known preimages.
- **Not every candidate signed input is queried.** A fast query need not hash the message for an unused option. This is harmless. Outside Bad the queried table is injective. Complete it with disjoint formal constructors for unqueried leaves, unordered branches and signed messages, allowing symbolic digest arguments recursively. This gives both directions of leaf/branch separation and uniqueness in `hb`. It also gives `hsm` even when **both** sides are unqueried, including scripts of refused queries.
- For clarity, enlarge Lean's `Dig` and `SMsg` beyond byte strings and let signature checks reject symbolic messages. Only actual checks and actual signatures must transfer back. No injective completion into 32 bytes is claimed.

**(iii) Cases (a) and (b) correct, lines 184–207.** Each reduction can generate the other family independently given $C$. Any previous oracle signing of the output message under the selected key supplies a `SignedSf` or `SignedSl` witness. In (b) remove the common fixed-length zero prefix first. Then `hsm` gives the same message and leaf digest, `hb` gives the same script, and `hone` gives the same index, contradicting freshness. The signing caps match. Neither key uniqueness nor guessing the key index is needed.

**Cases (c) and (d), proof gap, lines 114–117, 188–191, 208–210.** An independently generated wallet need not have the challenger's seeds. Run the wallet adversary on the **supplied** view key and simulate spends with the supplied secrets. The outputs are exactly right, respectively $(a,T_a\|\mu^*,\sigma^*)$ and $(k,\mu^*,\sigma^*)$. One reduction handles their union.

**(iv) No missing probability term.** Explicitly identify L, B and S as independent tagged 256-bit random oracles under lines 47–48, 81–83, with injective input encodings. State the finite index domain and distinct blind derivation inputs. Use fixed query upper bounds throughout, including game calls. The slot estimate below needs its own counter.

## 2. Disabled slots and the old encoding

**Correct with a counter clarification, lines 20, 114–124, 146–147.** Let $Q_s$ bound all relevant 128-bit oracle calls, including generation, preprocessing and final verification. Acceptance requires a zero final hash, even if the adversary never evaluated it. A union bound gives $Q_s/2^{128}$. The L/B/S-only $q_H$ of line 146 cannot be substituted here. Each fresh input has one target across all leaves, seeds and wallets. Sharing the constant provides no multiplier at fixed total work. A success may be reusable for the same seed, so failures across leaves should not be treated as independent.

**Old work estimate correct as a generic search estimate, lines 126–139.** With $u$ distinct target blinds under one seed, a fresh candidate root hits with probability $u/2^{128}$. The mean search cost is $2^{128}/u$, excluding setup, target collection and signing. Typically $u\approx\lambda$. Fresh roots can repeat. The stated 26 and 10 bits follow for $M=64$. This requires the described controllable sibling and, for the stateless case, a randomiser giving roughly half probability of selecting the retained half after the match. These are construction details beyond the abstract verification equations. **Presentation, line 127.** The displayed fields shrink from 64 to 48 bytes. Identify the extra two encoding bytes or correct the count.

## 3. W-UNL up to stateless keys

**Meaningful, lines 29–36, 213–225.** The shared pool and the per-index choice apply already at address creation. Thus matching fallback keys, including across indices, and scheduler refusals are intended leakage. I find no additional distinguishing signal beyond the bound under the intended rules. For fixed distinct indices the ideal expected number of equal-key pairs is $\binom F2/M$. State this for choices independent of the key assignments. In the real game the PRF justifies a computational comparison.

**Allocation hypothesis, lines 9–14, 32–34, 264–268.** Make explicit that a first spend must choose an **unassigned** pick whenever one exists. The input restrictions and all-assigned refusal alone do not imply this. For $N=K=2$ and $d\ge1$, always choosing the minimum unless both are assigned would expose the same anchor at two indices in the real game and independent anchors in the ideal game. That would invalidate W-UNL and undermine the per-anchor signing cap. The stated prototype rule satisfies the intended requirement.

## 4. W-UNL proof

**H1, lines 47–50, 60–68, 83–88, 239–243.** The formal scheme needs only $1+q_a$ PRF replacements. Thus $3+2q_a$ is conservative. Specify disjoint derivation inputs, unbiased key indices and uniform ordered sampling without replacement. Distinct picks alone allow sorted order, which could reveal allocation through path depth. Budget each PRF advantage for the largest simulated key's evaluations and time. **Prototype gap.** If the extra PRF keys come from one wallet seed, justify their joint replacement by independent keys or charge the master derivation hybrid. The formal independent-secret model does not establish that step.

**Bad pairs correct, lines 244–249.** After H1, pre-sample $q_a$ slots in order of first mention, padding unused slots. Within a slot, distinct anchor indices and the separate fallback family give independent seeds. Between slots, blinds are independent even for a repeated key. Each pair pays for exactly one test. The union bound is $\binom n2/2^{128}$ per game. Equal scripts would fail one of those tests. Within-address seed uniqueness also follows.

**Programming gap, lines 251–258.** An adversary can query L on a guess, then open the leaf and check the earlier answer against the path and address. A correct guess can expose inconsistent programming even though the leaf is open at the end.

Use an unconditional H2 that samples independent leaf digests, ignores unopened scripts, and overwrites L at first opening. Couple to H1 up to a bad pair or **any** correct query before first opening, including before first mention. At each query, fix the seed assignments and the visible H2 transcript so far. For each address with distinct seeds, at most one position has the queried seed. If still unopened, its blind is uniform and unused. Charge $2^{-128}$ for that position. Bound the intersection with no bad pair by dropping the blind inequalities, **without conditioning on future success or absence of bad pairs**. Union over addresses and queries gives $q_aq_H/2^{128}$ per game.

**Coupling correct with this repair, lines 260–275.** Couple the unconditional H2 games. Conditioning on no bad pair could bias the games differently. Match real allocation to the scheduler. In H2 the transcript before the first successful fast spend, including any earlier fallback, is independent of that address's hidden permutation. Conditional on the pick sets and selected indices, draw one common uniform position and complete each permutation uniformly subject to that position. Give each newly assigned anchor the same fresh key material and signing coins in both games. Unopened digests reveal nothing about that assignment. Fresh draws can coincide numerically with past seeds or roots.

- Fixed tree shape and matched positions give identical paths and depths for arbitrary $K$.
- Fee bumps reuse the path and advance the same signing state. Exhaustion and allocation refusals agree.
- Fast and fallback openings use the same pre-sampled tree in either order. The fast path's sibling at the root is $L(f_i)$, and the fallback sibling is exactly the fast subtree root $\rho_i$. The fallback pool, messages and signing coins match. The public zero slot reveals no blind and is the same in both games.

**Total correct, lines 228–234.** Two games cost $(2q_aq_H+n(n-1))/2^{128}$ beyond H1, bounded by the displayed expression. Ordinary digest collisions are coupled directly. No signature unforgeability term is needed.

## 5. Lean

**Correct and nonvacuous.** `P2mr.lean:39–59` handles unordered children and arbitrary paths. `HashOnly.lean:134–217` fixes the submitted witness, signature constructor, script and computed message in every case. `SignedSf` overapproximates actual signing by allowing every option for a logged fast query (`HashOnly.lean:117–129`). Its negation suffices. For a concrete satisfiable instance take one index, distinct option and fallback scripts, formal hashes, empty logs and a valid signature with its honest path.

The paper must instantiate the tree and lists exactly, set disabled fields to zero, map scripts back to key indices, and include all actual signings in the logs. Lean's one-way `shape` field alone does not impose these facts (`HashOnly.lean:103–113`). The scheme supplies them. No stronger Lean conclusion is needed.
