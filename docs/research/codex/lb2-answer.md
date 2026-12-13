# Public verification traces do not force linear view keys

**The proposed bound is false, even in class C.** Step (c) fails. The
same frontier input can occur in every spend of *every* wallet. The shared
random oracle makes this possible without any external setup. A second
gap in (d) is that freshness against each of $N$ separate decoders need
not imply freshness against their union.

The counterexample exploits the exact **forgery** budget. Generation
precomputes a public but expensive signing secret. A fresh address costs
another expensive computation. Either fits in $q$ calls. Both together
exceed $q$. Every verifier can show the same root in public. Even an
observer who computes the signing secret cannot use it to distinguish
wallets in the main example. Giving that computation to the forger for
free would change the game.

## 1. Games and result

Use one random function $H$ with $\lambda$-bit outputs, shared even by
independent wallets. All tuple encodings are injective, with disjoint
domain tags. Queries are classical. Local computation is free. Coins are
independent of $H$, with no free oracle-dependent advice. Gen, Addr and
Spend each have $q$ calls per invocation. Verify has $q_v$. Correctness
holds for every oracle and seed. Indices and messages are finite strings.

* A forger gets $V$, at most $q$ calls **in total** including preprocessing,
  and up to $K$ adaptive honest spends, with repeats allowed. We even give
  it their full verification traces. It outputs $(i,m,w)$ at an index it
  never requested. The challenger computes the target address and verifies
  separately. There is no free target signing computation.
* For any fixed $N$ distinct indices and fixed messages, the observer sees
  indices, addresses, messages, witnesses and full verification traces.
  It has another $Nq_v+q$ calls. Linking advantage is the absolute gap
  between one wallet and $N$ independent wallets.

**Theorem 1.** For every $\lambda\ge1$ and integer $K\ge0$, put

$$
 d=(K+1)\lambda+1,\quad M=2(K+1)d,\quad
 h=4(M+1),\quad q=6(M+1),\quad q_v=d+3,\quad T=(3K+4)q.
$$

There is a class C scheme and a message-checking scheme outside literal C,
both with

$$
 S=2\lambda,\qquad
 \epsilon_{\rm uf}\le
 \frac{\binom{T}{2}+q+d+1}{2^\lambda},\qquad
 \epsilon_{\rm link}=0
 \quad\text{for every finite }N.
$$

The exact-privacy version deliberately makes all but one index wallet
independent. The games impose no ownership or address separation axiom.
**A second version makes every index depend on a private wallet seed** and
has the same forgery bound and
$\epsilon_{\rm link}\le 2(Nq_v+q)2^{-\lambda}$. Thus the failure persists
for arbitrary polynomial horizons with wallet-specific addresses.
For example $K=N=\lambda$ gives polynomial query costs and exponentially
small errors, yet only $2\lambda$ view bits. Here even $Q$ and the maximum
field count are polynomial, so the proposed bound with high success
probability would give $\lambda^2-O(\lambda\log\lambda)$ bits. The
construction is unsafe for deployment.

## 2. A public family of subsets

Use $M$ labels arranged in $d$ rows of $2(K+1)$ columns. For each
$z\in\{0,1\}^\lambda$ fix a set $B_z$ choosing one label per row, such
that

$$
 B_z\not\subseteq \bigcup_{u\in U} B_u
 \quad\text{whenever } z\notin U,\quad |U|\le K.
$$

For $K=0$ any choices work. Otherwise choose one uniform column
independently for each word and row. For a fixed $z$ and an ordered list
of $K$ other words (repetitions allowed), coverage in one row has probability at most
$K/[2(K+1)]\le1/2$. All rows are covered with probability at most
$2^{-d}$. There are at most $2^{(K+1)\lambda}$ tuples. The union bound
is less than one. Pad shorter nonempty lists by repetitions. Fix the
lexicographically first good table by finite exhaustive search. This
costs no queries and uses no oracle advice.

## 3. Construction

Fix a distinguished index $i_0$. Sample a uniform $\lambda$-bit seed $t$.
For the exact-privacy version let $b_i=t$ at $i_0$ and $b_i=0^\lambda$
elsewhere. For the wallet-specific version let $b_i=t$ everywhere.

There are two kinds of length-$h$ chains. The first is global. The second
has a separate domain for each index.

$$
 a_0=0^\lambda,\quad a_j=H_G(j,a_{j-1}),\quad a=a_h,
 \qquad
 y_{i,0}=b_i,\quad y_{i,j}=H_P(i,j,y_{i,j-1}),\quad y_i=y_{i,h}.
$$

For labels $\ell=1,\ldots,M$ define, in fixed order,

$$
 X_\ell=H_X(\ell,a),\qquad Y_\ell=H_Y(\ell,X_\ell),\qquad
 R=H_R(Y_1,\ldots,Y_M).
$$

* **Gen** computes $a,X,Y,R$. Keep $(t,a,R)$ for signing. Give the
  viewer $V=(t,R)$.
* **Addr** computes $y_i$ and returns $D_i=H_D(i,y_i,R)$.
* **Spend** computes $y_i$ and the label arrays from $a$. Set $z=y_i$.
  Output $w=(i,y_i,W)$ where $W$ has $X_\ell$ on $B_z$ and $Y_\ell$
  elsewhere.
* **Verify** parses $(i',y',W)$ and uses $z'=y'$. For each label in
  $B_{z'}$ compute $H_Y(\ell,W_\ell)$. Use $W_\ell$ unchanged on all
  other labels. Hash this vector under $H_R$ to get $R'$. Accept exactly
  when the last answer $H_D(i',y',R')$ equals $D$.

Parsing and label selection depend only on witness bits. Every nonfinal
answer is used solely as a full-width field of the next layer. Malformed
encodings can be mapped to a fixed well-formed tuple before evaluation
if a last query is required on every input. This is literal class C.
The message is unused here. The game tests fresh indices only, so changing
a message at a previously signed index does not win.

**Outside C.** Instead set $z=H_Z(i,y_i,m)$ and include $z$ in the
witness. Verify separately checks $z'=H_Z(i',y',m)$ and uses the supplied
$z'$ for label selection. It requires both this check and the address
check. This extra comparison violates the stated restriction. It binds
the selector to the message. The bound is only for fresh indices. Once $y_i$
is public the forger can compute $a$ and sign another message at that
index within $q$. Neither version claims ordinary signature security.

Correctness follows by reconstructing exactly $Y$. Gen costs $h+2M+1$,
Addr $h+1$, Spend at most $h+2M+1$, and Verify at most $d+3$. Spend can
also return the address within $q$ by caching $R$ and using one extra
call. All inequalities hold with the parameters above.

## 4. Proof of Theorem 1

### Linking

Condition on the entire function $H$. In the exact version, at most one
challenge depends on a wallet seed. That seed has the same uniform law
in both games. All other data, including all traces, are identical
functions of $H$ and the fixed pairs. This proves equality of the joint
laws even with unlimited observer queries. One can also drop $t$ entirely
and use public starts everywhere, giving $S=\lambda$ and identical wallets.

In the wallet-specific version, replace each challenged first chain
answer by an independent uniform word, leaving the observer's first-step
oracle untouched. Compute everything else honestly from these words.
This simulation is common to both worlds. The real law is obtained by
installing those words at $(P,i,1,t_i)$, where $t_i$ denotes the assigned
seed. These entries are distinct by index and used nowhere else except
for the chain starts. Verification never queries them. In the simulation
the seeds are unused, and each observer query specifies at most one index
and one guess. A union bound over all queries in the simulation gives
$(Nq_v+q)2^{-\lambda}$ per world. Coupling until the first hit and adding
the two bounds proves the claim.

### Forgery

Across Gen, at most $K$ calls each to Addr, Spend and Verify, the forger,
and final Addr and Verify, there are at most $T$ calls. By lazy sampling,
distinct evaluated inputs collide in output with probability at most
$\binom T2 2^{-\lambda}$. We bound guesses separately, without conditioning
on collision avoidance.

Here is the information accounting for the two chains. Call a chain step
*earned* when the forger itself queries it in order, starting at step one.
Count only the longest such prefix. For an index requested on the ledger
we may immediately disclose its entire index chain. It is ineligible as a
target. We may also disclose all $Y_\ell$ initially, and all $X_\ell$
once the global chain is earned. Otherwise only the labels selected by
ledger spends are released.

Charge a guess for any of the following before the indicated disclosure.

1. A forger query to a chain step with its correct predecessor still
   hidden, including a jump over an unearned step.
2. A forger query $H_X(\ell,a)$ before earning $a$.
3. A forger query $H_Y(\ell,X_\ell)$ with $X_\ell$ still hidden.
4. In the final parsed witness, a correct fresh-index endpoint before
   earning it, or a correct still-hidden secret in a selected slot.

The probability of any charge is at most $(q+1+d)2^{-\lambda}$. Here
are details because the ledger and the target are adaptive. Presample
independent uniform words for all positive chain steps and all $X,Y$
labels. Prescribing their defining oracle entries gives the exact random
function law. Each step has its own tag or coordinates, and its input
is determined before its independent output. Use ordinary independent
tables on the remaining inputs. Equivalently, compare with a simulation
that uses the arrays for honest computations and leaves hidden-input
entries unprogrammed externally until their input becomes known. At
disclosure install the prescribed entry, retaining any earlier conflicting
answer in the simulation. The first steps are installed initially.
Track prefixes by queries at the prescribed inputs in order, even after
a conflict, and give the true prefix words as they are earned. A conflict
already implies an earlier guess.

In that simulation an unearned predecessor, $a$ before completion, or an
unreleased $X_\ell$ is unused in the visible history. In particular $R$
is computed from independent $Y$ words, and releasing selected $X$ words
does not use $a$. Ledger selection uses only the requested index chain
and, in the second scheme, the separate $Z$ table. When a chain input
becomes known, its next answer is available by querying, not by disclosure
of the input alone. Thus each external query tests at most one hidden
word by its tag and coordinates. At output, the parsed endpoint and at
most $d$ selected slots each test one word. Use the actual parsed
selector, even for an inconsistent witness. Record hits silently in this
simulation and union bound without conditioning on earlier misses. The
real and simulated histories agree up to the first hit.

Now exclude collisions and charges. Acceptance forces
$(i',y',R')=(i,y_i,R)$ by the final hash. Equality of root hashes forces
the authentic vector. Each selected image hash then forces the authentic
$X_\ell$. The fresh index has a selector different from every earlier
selector. In C this follows from distinct final index-chain inputs, and
outside C from distinct $Z$ inputs. The subset property gives at least
one selected label never released by the ledger, even for adaptively
chosen messages and repeated requests.

The correct endpoint therefore required $h$ forger queries at the fresh
index. The correct previously unsigned label required earning $a$, another
$h$ forger queries in a disjoint domain. This contradicts $2h>q$.
Adding the two bad-event bounds proves the theorem.

**Where the separation ends.** A forger with $2h+2M+1$ calls computes
both chains and signs from scratch. A free global precomputation also
breaks the scheme. The observer's extra budget belongs to a different
experiment. Neither its oracle history nor Gen's private trace is supplied
to the forger. The result holds for any chosen ledger cap $K$ with the
displayed parameters, not for unbounded history at fixed parameters.

## 5. What survives of the proposed proof

Write $A_i$ for the inputs of a legal $q$-call viewer strategy computing
$D_i$, and $T_i$ for the inputs of the honest verification at that index.
Use the plain Addr algorithm for each $A_i$ below. Reserve $K$ for the
ledger cap.

**(a) Correct.** For any fixed legal strategy with a fresh target,
$\Pr[T_i\subseteq A_i]\le\epsilon_{\rm uf}$. After the strategy, enumerate
witnesses locally. Simulate Verify using the recorded answers, abandoning
a trial at its first unknown query. A fully simulated accepting witness
wins. The honest witness suffices on the event in question. To ensure
termination, bound the enumeration and simulation time by an arbitrary
finite cutoff, then let it tend to infinity. The success events increase
to cover the stated event. This uses deterministic verification, with no
class restriction. The strategy must really be available in the forgery
game, including any auxiliary data.

**(b) Repairable.** Addr need not query a preimage of $D_i$. It might
read $D_i$ from $V$. Include $D_i$ itself as a candidate. If the last
verification input is outside $A_i$, its answer is already on the list.
Otherwise take the last occurrence of an outside query. If every nonfinal
answer feeds at least one later query as a recoverable full field, that
later query is inside $A_i$. List the possible fields of all $A_i$ inputs.
Only one outgoing edge is needed. With at most $f$ extractable candidate
fields per input the list size is at most $L=1+qf$. No collision exclusion
is needed. Injective encoding alone gives no small numerical bound on $f$.
This argument assumes actual use. If dead queries are allowed, use the
live dependency graph when it is reproducible from public inputs and
witness bits, and apply (a) by simulating only that graph. A dead query
alone proves nothing about a frontier. Literal C also needs care in
applications. Using digest bits to choose branches or chain lengths is
an additional use of an answer unless those bits come from outside
verification. The frontier argument itself tolerates extra uses if the
required full-field edges still exist.

**(c) False.** The observer need not recognize which query is outside
$A_i$. It can test a public superset event, such as any intersection
between two traces. Its shared-world probability is bounded by the
*independent-world probability plus* $\epsilon_{\rm link}$. In the class C
construction with plain Addr, the only outside-to-inside edge is from the
root query to the address query. The root input is the same vector in every
wallet. For $N\ge2$ the independent repetition probability is one, even
for the wallet-specific version. The repetition requires no collision.

**(d) Conditional theorem.** Let $A=\bigcup_i A_i$. A single decoder
given $V$ can run all $N$ address computations, but this can cost $Nq$.
The forgery game need not allow that strategy. Whenever
$T_i\not\subseteq A_i$, let $x_i$ be the last verification input outside
$A_i$ in trace order. Define

$$
 \beta=\Pr_{\rm same}\big[\exists i:\ x_i\text{ is defined and }x_i\in A\big],\qquad
 \delta=\Pr_{\rm ind}\big[\exists i<j:\ T_i\cap T_j\ne\varnothing\big].
$$

Assume the live full-field condition in (b) and put $L=1+qf$.
Suppose a procedure replays all relevant honest queries in at most $Q$
calls, counting Gen, address derivations if needed, spends, verifications
and any computation used to find the inputs. If

$$
 p_0=1-N\epsilon_{\rm uf}-\beta-\delta-\epsilon_{\rm link}>0,
$$

then

$$
 \boxed{S\ \ge\ N\big(\lambda-\log_2(QL)\big)-\log_2(1/p_0).}
$$

By (a) all $x_i$ exist except with probability at most $N\epsilon_{\rm uf}$.
By (b) the list from $D_i$ and the fields of $A_i$ contains $H(x_i)$.
Excluding the event defining $\beta$ keeps every $x_i$ outside the
combined decoder. The public intersection test gives distinctness except
with probability at most $\delta+\epsilon_{\rm link}$. A union bound
gives simultaneous success at least $p_0$. A narrower public test suffices
if it catches every relevant repetition.

Alternatively choose the last outside input relative to $A$ itself.
List fields of all of $A$ for each index, using $L=1+Nqf$, and replace
$\beta$ by $\Pr_{\rm same}[\exists i:\ T_i\not\subseteq A_i,\ T_i\subseteq A]$.
This only charges traces entirely covered by the union after local success.

For completeness, the counting step is the conditional lemma of
round1, Section 4. Fix all oracle-independent tapes. Try each of the
$2^S$ view strings separately, running the decoder first. Impose query
and list caps even on invalid strings, using increasing time cutoffs
and taking the limit if needed. For a fixed trial, conditional on its
trace, untouched entries remain independent
uniform. Replay the honest procedure. Guess the positions of the first
fresh calls to the $N$ assigned distinct outside inputs, at most $Q^N$
choices. In chronological order, for each designated position require
freshness and membership of its answer in the assigned list. The input
is chosen before its answer. The conditional probability is at most
$L2^{-\lambda}$ per position. Union bound over positions and strings,
then average over tapes. The true string is among the trials and
reordering does not change oracle values. Hence
$p_0\le2^S Q^N(L2^{-\lambda})^N$. Conditioning on a trial string being
correct would invalidate this proof.

**Ledger accounting.** The conditional theorem holds for every $K$ with
$\epsilon_{\rm uf}=\epsilon_{\rm uf}(K)$ because zero prior requests are
legal. It uses no ledger advice. Theorem 1 handles the stronger attack
with all $K$ requests. If a different decoder actually needs free history,
charge its full encoded length $b$ by replacing $S$ with $S+b$, or
regenerate the history from fixed trial advice and independent tapes
and include its queries in the decoder set. Conditioning on history
requires proving that the relevant untouched entries are still uniform.
Oracle-dependent ledger data do not have this property automatically.

## 6. Truncated links

**(e) The counting adjustment is correct. The attack is not general.**
For $L$ candidates for a specified $r$-bit projection with fibers of size
$2^{\lambda-r}$, lift each candidate to its possible full answers. The
same bound has $r$ in place of $\lambda$. Distinct projection choices
must also be counted if unknown.

Even known targets need not be independently replaceable. Take a single
uniform secret $u\in\{0,1\}^\lambda$, let
$F(w)=(\operatorname{pref}_r H_0(w),\operatorname{pref}_r H_1(w))$,
and verify by comparing $H_2(F(w))$ to $D=H_2(F(u))$. Give the attacker
even $F(u)$. Both truncated links use the **same witness**. With $t'$ calls
its success is at most

$$
 (t'+1)\big(2^{-2r}+2\cdot 2^{-\lambda}\big).
$$

To see this, give both leaf answers at the first probe of either leaf
at a word, and include the final witness as a probe. Sample the target
pair uniformly and plant it at the hidden uniform $u$. Until probing
$u$, the unplanted simulation is identical. Hitting $u$ costs at most
$(t'+1)2^{-\lambda}$ by a silent union bound. In the unplanted simulation
each new word matches both targets with probability $2^{-2r}$. A
different pair matching the root costs at most $(t'+1)2^{-\lambda}$,
including final verification. Thus for $\lambda\ge 2r$ the joint work can
be of order $2^{2r}$, achievable by trying independent words. This local
example refutes the proposed replacement rule. An isolated freely
variable subtree with a known target and a usable surrounding witness
would support the usual $2^r$ search. An address alone supplies neither
in general. A small error at one fixed query cap also says nothing by
itself about security at larger caps.

## 7. Design and confidence

**Design.** Public validation alone does not establish a cost of
$\kappa$ view bits per spend or a need for zero knowledge or algebra.
For a wallet standard, require meaningful separation of ownership and
resistance to adversaries who can precompute public data, run multiple
honest algorithms and reuse public history. The example fails those
requirements. Under simultaneous fresh predictions, small independent
repetition and small counting losses, the conditional theorem does give
a linear cost. Whether stronger security games force those hypotheses
remains open here.

**Confidence.** High in (a), the stated field and counting lemmas, the
failure of (c), and the truncation counterexample. High in Theorem 1
under the exact separate budgets. A referee should first check whether
the forger gets any free global preprocessing or the observer's accumulated
queries. Either can destroy the separation. Within the stated game the
main proof obligation is the adaptive disclosure argument in Section 4,
especially that the ledger reveals selected secrets without exposing the
global chain endpoint or an unearned fresh-index chain.
