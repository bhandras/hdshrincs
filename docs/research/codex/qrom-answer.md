# Hash-only wallets in the QROM

Write $R=2^{256}$, $P=2^{128}$ and $D=2^b$ for the outer range, inner range and blind space. Here $b=128$. Use injective tagged encodings, independent random functions with quantum XOR access, and classical wallet calls and outputs. All query counts are upper bounds. Cap probability bounds at one. The signature games must use the **same** public oracles as the wallet and adversary. PRF and signing interfaces stay classical.

## 1. W-UF

**Theorem.** For $I$ valid indices, $u=I(K+1)$, at most $d+1$ signatures per anchor and $2^{40}$ per stateless key, put
$$
 C_R(q)=\frac{(2e\sqrt{10}\,(q+1)^{3/2}+\sqrt{2})^2}{R}.
$$
With $q_H$ counting all $L,B,S$ calls by the adversary and game, including target derivation and verification,
$$
 \operatorname{Adv}^{\rm W\text{-}UF}
 \le \epsilon_{\rm sig}+\epsilon_{\rm sl}+\epsilon_{\rm slot}
     +\epsilon_{\rm prf}(q_{\rm gen})+\binom{u}{2}/D+C_R(q_H).
$$
The advantages are those of the reductions below. Section 2 bounds $\epsilon_{\rm slot}$ separately.

**Collision lemma.** Kai-Min Chung, Serge Fehr, Yu-Hsuan Huang and Tai-Ning Liao, [*On the Compressed-Oracle Technique, and Post-Quantum Security of Proofs of Sequential Work*](https://arxiv.org/pdf/2010.11658v4#page=21), EUROCRYPT 2021, full version Theorem 5.29. For a uniform random function on a finite domain with range of size $r$, any algorithm making $q$ rounds of up to $k$ parallel quantum queries outputs distinct $x,x'$ with equal images with probability at most
$$
 \left(2(q+1)ek\sqrt{10(q+1)/r}+\sqrt{2/r}\right)^2 .
$$
Here $e$ is Euler's number. Take $k=1,r=R$. Encode the three tags as disjoint parts of one domain. Sort the two branch inputs reversibly, retaining the original registers. One logical call costs one oracle query. Independent auxiliary oracles can be fixed in this query bound.

**Classical evidence.** The collision finder runs the whole experiment, including the quantum adversary. It logs only classical challenger computations. The following set $T$ suffices, with repeats removed.

* All $L$ and canonical $B$ inputs of the honest target tree.
* For every actual signature, $L(s)$ and $S(L(s),m)$ inputs for the script used.
* The submitted script's $L$ input, every canonical $B$ input in its path fold, and the verifier's $S$ input.

Here each entry denotes the tagged input together with its recorded answer. Include cached values from their original computation. Only accepting runs matter. The finder can simply log the superset of all game calls and output any two distinct inputs with equal answers, including across tags. No extra queries, guess of a pair, or measurement of adversary queries is needed. Thus the probability of acceptance with a collision on $T$ is at most $C_R(q_H)$.

**Completion.** Fix an accepting classical record with no such collision. Embed ordinary digests in a larger type of finite terms. Keep recorded $L,B$ answers on $T$. Else use fresh, disjoint constructors $\mathrm{Leaf}(s)$ and $\mathrm{Node}(x,y)$, allowing children themselves to be terms. Similarly embed ordinary signed messages and use $\mathrm{Msg}(x,m)$ off the recorded $S$ domain. Extend signature checks to reject symbolic messages. This is a mathematical interpretation *after* the run. It need not simulate the adversary.

For unordered binding, take node arguments modulo swap. For ordered binding, present every honest node with its children sorted by their real digests, swapping subtrees as needed. Set each path direction bit to realize the same sort during the fold. Keep a recorded $B$ answer only on the canonical ordered pair, using fresh terms even for a noncanonical reversal. This preserves the root, scripts, path result and signature inputs. It avoids assuming an ordered injectivity property of a commutative function.

* `hb` holds recursively. A target leaf digest determines a unique script and cannot be a branch output. A target branch digest determines its child pair and cannot be a leaf output. Fresh constructors cannot reach recorded bytes.
* `hsm` holds because completed $S$ is injective on **all** pairs, including extended digests. For unused scripts of logged addresses the input may already be recorded, or its output may be symbolic. Either way it has a unique preimage. No enumeration of unused signing inputs is needed.
* `hone` holds if no script repeats across addresses. Any such repeat entails a blind repeat. A separate classical-query PRF test checks all $u$ blinds for repeats using at most $q_{\rm gen}$ evaluations. Under a random function its success is at most $\binom u2/D$. This bounds the key event without replacing a PRF whose key $C$ the W-UF adversary knows.

**Reduction.** Apply `HashOnly.lean:166–220`. Every real signing input and the submitted verification survive completion. Equality to an actual signed digest forces the same message and leaf digest by `hsm`, the same script by `hb`, then the same index by `hone`. This contradicts freshness. The stronger Lean signing logs include every actual signature (`HashOnly.lean:117–132`).

For a matching kind, submit the witness signature at the target anchor on $\mu^*$ or at the target stateless key on $0^{16}\Vert\mu^*$, where $\mu^*=S(L(s^*),m^*)$. Each reduction receives $C$ and the challenged roots, generates the other family, and forwards just the challenged signing calls. Rule A and the caps respect the signing budgets. For a mismatched kind one reduction with all secrets submits either the option's stateless check on $T_t\Vert\mu^*$ or the fallback's stateful check on $\mu^*$. Each reduction can select its output from the classical witness and wallet. None needs to detect the global key event. Union bounding gives the theorem.

## 2. Disabled slots

**Preimage lemma.** Takashi Yamakawa and Mark Zhandry, [*Classical vs Quantum Random Oracles*](https://par.nsf.gov/servlets/purl/10326782#page=36), 2021, Corollary 4.13 in the March 5 full version. For uniform $H:\{0,1\}^m\to\{0,1\}^n$ and any $q$-quantum-query algorithm outputting $x$,
$$
 \Pr[H(x)=0^n]\le (2q+1)^2/2^n .
$$
This includes an unqueried final guess. Embed any bounded input domain in fixed-length strings.

Use $x=(\mathrm{tag},\mathrm{seed},\mathrm{data})$ including every parameter to the hash. An accepting disabled verification provides the input to its final root hash by `section.tex:121–127`. Run key generation, the adversary and verification up to that input, then output it. Thus
$$
 \epsilon_{\rm slot}\le (2q+1)^2/P.
$$
Here $q$ includes all previous inner calls, including any preprocessing that produced the supplied keys. With the last call included in $q_{16}$ one may use $(2q_{16}-1)^2/P$ for $q_{16}\ge1$ by stopping just before it. The accepting path must actually compare that hash to zero. There is **no factor for seeds, leaves or wallets**. Every candidate has the same single target. An arbitrary zero preimage need not encode a valid signature.

## 3. W-UNL up to stateless keys

Use `section.tex:224–229`. **Keep the fallback leaves real throughout.** Their keys are shared in both games after the PRF step. Only option leaves need hiding.

Let $a=q_a$ bound distinct named indices, $Q$ bound adversary queries to $L$ (one can use $q_H$), and put
$$
 \delta=\frac{\binom{aK}{2}+a^2K}{D},\qquad
 h=a\left(1+\binom K2/P\right).
$$
Then the absolute difference in output-one probabilities satisfies
$$
 \boxed{\displaystyle
 \operatorname{Adv}^{\rm W\text{-}UNL}
 \le \epsilon_{\rm deriv}+2\delta+4Q\sqrt{h/D}.}
$$
For the sampled-secret scheme $\epsilon_{\rm deriv}\le(a+1)\epsilon_{\rm prf}$, taking the maximum per replacement at the required resources. The three-stage derivation described at `section.tex:253–256` gives $3(a+1)\epsilon_{\rm prf}$ if each stage admits the stated PRF hybrid. No signature hardness is used.

**Hiding lemma.** Andris Ambainis, Mike Hamburg and Dominique Unruh, [*Quantum Security Proofs Using Semi-classical Oracles*](https://www.shiftleft.org/papers/semiclassical/semiclassical.pdf#page=5), CRYPTO 2019, **Theorem 3 in the linked full version**. Let $E\subseteq X$, functions $G,H:X\to Y$ agreeing outside $E$, and a bit string $z$ have arbitrary joint distribution. For any quantum oracle algorithm $A$ of query depth $d$ (possibly nonunitary), let $p_H,p_G$ be its output-one probabilities on $z$. Choose a uniform round in $1,\ldots,d$, run $A^H(z)$ up to that round, measure all query inputs just before the call in the computational basis and let $T$ be the set of outcomes. For $p_{\rm guess}=\Pr[T\cap E\ne\varnothing]$,
$$
 |p_H-p_G|\le 2d\sqrt{p_{\rm guess}},\qquad
 |\sqrt{p_H}-\sqrt{p_G}|\le 2d\sqrt{p_{\rm guess}}.
$$
The same bounds hold using $A^G$ for the guessing experiment. We use sequential queries and measure in the delayed game only.

**Prepare both games.** Replace the hidden PRF once in the real wallet and once per ideal wallet as it is needed. This uses classical calls. Assume separate derivation domains and unbiased sampling of ordered distinct picks and key indices. After replacement, assign the next of $a$ pre-sampled address records to each newly named index, remembering the map. This works because fresh index-specific random-function outputs are exchangeable and independent of the name, conditional on the global key pools. Pre-sample even unused records, including ideal wallets and scheduler picks. Allocation still runs online. This handles queries before the first mention of an index.

In either game write $s_j$ for option scripts, $j=1,\ldots,aK$. Sample independent uniform digests $y_j$ and an independent base oracle $F$ for $L$. Use $y_j$ for option leaves in every tree and signing computation. Use $F(f_i)$ for fallbacks. Keep $B,S,H_{16}$ unchanged. For a set $U$ of opened option identifiers define two **fixed functions** on an enlarged domain:
$$
 \begin{aligned}
 G(U,x)&=\begin{cases}
 y_j & x=s_j\text{ for some }j,\\
 F(x)&\text{otherwise},
 \end{cases}\\
 H(U,x)&=\begin{cases}
 y_j & x=s_j\text{ for some }j\in U,\\
 F(x)&\text{otherwise}.
 \end{cases}
 \end{aligned}
$$
Break ties by least eligible identifier. The wrapper supplies $U$ itself on every adversary query, adding an option at its first successful opening, before returning the witness. Refusals add nothing. Repeated spends keep the same entry. The adversary cannot set $U$. All other wrapper operations coincide, including use of cached digests. The wrapper can take the sampled tables, wallet data and other oracles as private $z$ in the lemma. It exposes only prescribed answers.

**Full programming.** Outside a duplicate option script or an option equal to a fallback, $G$ is distributed exactly as a random $L$ with the correct option values and genuine fallback evaluations. Indeed, conditional on scripts, independent uniform values replace distinct entries of an independent table. The scripts do not depend on $L$. Duplicate fallbacks already agree. The exceptional probability is at most $\delta$ by counting pairs and requiring equal blinds. This costs $\delta$ per game. Run the synthetic games even on duplicates, without testing for them.

**Adaptive openings.** The fixed exceptional set is
$$
 E=\{(U,x):\exists j\notin U,\ x=s_j\}.
$$
Off $E$ the functions agree even with the tie rule. A query in the delayed execution sees only the slice at its current $U$. Pad to $Q$ rounds with a dummy outside $E$ if needed. For $Q=0$ the cost is zero.

In the $H$ execution, condition on nonblind data, fallback blinds, the classical history and opened option blinds up to the measured query. Every unopened option blind is still independent uniform. To see this, defer sampling each until opening. Trees use $y_j$, Rule A reads no blind, and $H$ consults only opened entries. Thus even the residual quantum state and the measured $x$ use no unopened blind. Do not condition on future openings or on absence of duplicates.

Let $c_i$ count equal-seed pairs among the $K$ options of record $i$. For any measured $x$, at most $1+c_i$ options there have its seed, since $r$ copies contribute $\binom r2\ge r-1$ for $r\ge1$. Each candidate still needs its blind to match. Hence
$$
 p_{\rm guess}\le \frac{\mathbb E[\sum_i (1+c_i)]}{D}
 =\frac{a(1+\binom K2/P)}{D}.
$$
The expectation is unconditional over all pre-sampled records. Within each, distinct picks have independent uniform seeds. Across records they may be highly correlated. This avoids a separate seed birthday term even for longer blinds. The lemma costs **$2Q\sqrt{h/D}$ per game globally**. There is no hybrid per leaf or opening.

**Equality of delayed games.** Couple the real allocator to the scheduler with identical sets, coins and counters. Share $F,B,S,H_{16}$, fallback keys, choices, blinds, signing state and option digests. Before a first successful fast spend, that record's permutation of picks is unused in observable computations. Conditional on the set, allocation and past, the selected position is uniform by Rule A. Couple it to the independent wallet's uniform selected position. This also couples path lengths and sibling values.

A newly assigned real anchor has never been assigned elsewhere. Its seed and secret can be drawn now, just as for the ideal wallet's selected anchor. Couple the draws, compute roots with the same $H_{16}$, and couple blinds, signature randomness and subsequent state. This uses independence of the underlying draws even if public values coincide. Unopened options never need their key material in the delayed simulation. The same script-to-digest entries become visible in the same order, including any tie. Thus the adversary receives identical oracle actions and classical responses at each step, so its quantum state has the same law. Adding both game changes proves the bound.

### Tightness

A matching digest matters only when **anchor sharing differs between worlds**. A fallback key is a poor test because sharing it is allowed. For example, take $K=N=2$. Fast-spend two indices. The second must use the other anchor. Its option sibling digest $y$ therefore commits in the real game to the first revealed anchor $(p,T)$ with a new blind. In the ideal game that sibling has an independent key. Search for
$$
 L(b';p,0^{16},T)=y .
$$
For a 128-bit blind the real world has a solution. In the random-function ideal world a spurious solution has probability at most $1/P+D/R$ by seed coincidence or a random digest match. [Quantum search with unknown solution count](https://arxiv.org/abs/quant-ph/9605034) costs $O(\sqrt D)$ calls for constant advantage. For general pools a chosen sibling need not use that anchor. If its real overlap probability is small, a single test gives correspondingly small advantage.

**Many targets.** Take $K=N=1$. Open one anchor and obtain $t=a-1$ other option digests via fallback paths ($\rho_i$ is one leaf). Search the same blind domain against the set of digests. For $1\le t\ll\sqrt D$ the real game has at least $t$ distinct marked blinds with high probability. The ideal false-match probability is at most $t/P+tD/R$. For $b=128$ and moderate $t$, the cost is $\Theta(\sqrt{D/t})$ queries with coherent set membership, plus $t$ classical witnesses. This realizes the worst-case $\sqrt a$ loss.

For $b=256$, random matches matter. With one independent target the ideal probability of **no** match is $(1-1/R)^D\approx e^{-1}$, whereas a real match is guaranteed. Bounded-error search with sufficiently small constant error still distinguishes. For many distinct targets the background count is approximately $t$ in both games and the real game adds about $t$ planted inputs. More precisely, conditional on distinct real planted blinds and outputs the count is $t+\mathrm{Bin}(D-t,t/R)$, versus $\mathrm{Bin}(D,t/R)$ for independent distinct ideal targets. Exclude ideal seed matches at cost at most $t/P$. For growing $t\ll\sqrt D$ these counts concentrate near $2t$ and $t$. Grover search tuned to $t$ marks gives different constant acceptance probabilities (after $j$ iterations with $m$ marks the probability is $\sin^2((2j+1)\arcsin\sqrt{m/D})$). Thus the same query scale works.

The bound is tight in **constant-advantage query order in these worst cases**. At small $Q$, the planted search signal scales as $Q^2t/D$ versus the upper bound of order $Q\sqrt{a/D}$. I do not claim a tight small-advantage bound or one for every $N,K,a$.

## 4. Parameter consequences

These are thresholds for the indicated terms alone. A sum can reach one sooner. Assume small PRF, signature and birthday terms when reading the query thresholds.

| Term | First vacuous bound, up to rounding | Constant-success or constant-advantage strategy |
|---|---:|---:|
| W-UF, outer collisions | $q_H=((2^{128}-\sqrt2)/(2e\sqrt{10}))^{2/3}-1\approx 2^{82.60}$ | $\Theta(2^{256/3})\approx 2^{85.33}$ outer queries |
| Disabled slots, also in W-UF | $q=(2^{64}-1)/2$, about $2^{63}$ | $\Theta(2^{64})$ inner queries for zero search |
| W-UNL, 16-byte blind | $Q=2^{62}/\sqrt h$ | $\Theta(2^{64}/\sqrt t)$ for $t$ usable targets as above |
| W-UNL, 32-byte blind | $Q=2^{126}/\sqrt h$ | $\Theta(2^{128}/\sqrt t)$ under the same conditions |

* **Outer W-UF.** Fix a fallback leaf using the view key. Find a collision in $m\mapsto S(L(f_i),m)$, spend one message, and reuse the witness on the other. The random-function upper algorithm requires a sufficiently large message domain, e.g. $\Omega(2^{128})$ messages. See Mark Zhandry, [*A Note on the Quantum Collision and Set Equality Problems*](https://www.rintonpress.com/xxqic15/qic-15-78/0557-0567.pdf), 2015, Theorem 6.
* **Full W-UF.** If the controllable final sibling described at `section.tex:133–137` is available, the fallback's disabled stateful slot also gives a wallet forgery at the $2^{64}$ scale. Fix a signable subtree and search over the sibling for root zero under that seed. A full $P$ independent candidate inputs give probability $1-(1-1/P)^P$ of having a solution. Sign the target digest using the retained key. This is conditional on the verifier structure, which is absent from the files. There is no exact overall security level from unspecified $\epsilon_{\rm sig},\epsilon_{\rm sl},\epsilon_{\rm prf}$. The inner output length alone does not establish a signature attack cost.
* **Address budget.** At fixed $a$, $h\approx a$ for ordinary $K$. With $a$ growing, count wallet work separately. In the $K=N=1$ example, charging also $\Theta(t)$ game calls gives total order $t+\sqrt{D/t}$, minimized at order $D^{1/3}$ if enough indices and spends are available. That is $2^{42.67}$ versus $2^{85.33}$, not the fixed-address exponent.
* **Longer blinds.** Changing $b$ from 128 to 256 multiplies fixed-budget hiding query scales by $2^{64}$ and divides both blind-repeat terms by $2^{128}$. The W-UF birthday bound alone reaches one at $u\approx\sqrt{2D}$ and the W-UNL pair term at $\binom{aK}{2}+a^2K\ge D/2$. These are sufficient proof exclusions. A repeated blind alone need not repeat a script. Neither outer collision nor inner zero-search complexity changes.

## 5. Classical proof qualifications and verification

* **Position needs a history condition.** `section.tex:60–70` is valid for a fresh permutation independent of the allocation history. Rule A alone does not imply this for adaptive selection in the original game. For example, with $K=N=2$ and a rule choosing the least available index, a view-key holder can choose which address to spend first by the position of anchor 1. Even without the view key, the public commitments can depend on order. Use the lemma after hiding, as above. Sorted branches hide direction bits, but depth or known siblings can still reveal position information.
* **Unused inputs.** `section.tex:185–187` infers that an unsigned leaf's $S$ value is symbolic because the signer skipped it. Another party may have queried it. The recorded-input case also gives uniqueness, so the classical conclusion survives.
* **Scope.** The proof requires each anchor's observable signing behavior to depend only on its own key, message, local state, public oracles and signing coins. An exposed global anchor index or wallet-wide counter would need separate treatment. The PRF replacement also requires exact sampling as assumed above. A biased sampler would need its own distribution bound.

I checked the cited formulas and numbers in the linked versions and read both supplied files. The reductions, enlarged-domain construction and parameter calculations are derived here. I did not compile Lean or inspect the imported `HdShrincs.P2mr`, the prototype, or the signature verifier implementations.

