# Does each unlinkable spend cost a hash output in the view key?

**No, under the stated query budget.** There is a deterministic construction with
$S=2\lambda$ for every finite $N$. Both errors are at most
$2^{-\lambda+O(\log\lambda)}$ for polynomially many prior spends.
The same construction is **publicly linkable with two verification budgets**.
It is a counterexample to the proposed theorem, unsuitable for a wallet standard.

The distinction is between receiving $N$ valid witnesses and receiving the
results of running $N$ verifiers. A public encoding can cost more than half
the observer's entire query budget to decode once. One decoded witness reveals
the common signing root. A private address salt prevents testing that root
against the other addresses.

## 1. Experiments

Use one shared random function $H$, including in the independent-wallet
experiment. All queries are classical. Write $H_d(\cdots)$ for injective,
uniquely parsed encodings with disjoint domain tags $d$. Seeds and algorithm
coins are independent of $H$. There is no oracle-dependent advice or free
record of another party's queries.

* Each invocation of an honest algorithm costs at most $q$ queries. Each
  adversary has $q$ queries **total**, including preprocessing and any
  verification it performs. The challenger's calls are separate. A lifetime
  cap on honest calls would preclude even one fresh query per address for
  arbitrarily many addresses.
* Indices and messages are arbitrary finite strings. Correctness requires
  acceptance for every honest spend, for every seed and oracle.
* In the forgery game the adversary receives $V$. It may request up to
  $K$ honest transcripts for adaptive index-message pairs, allowing
  repeats. It wins by outputting $(i,m,w)$ at a never-requested index
  with $\mathrm{Verify}^H(\mathrm{Addr}^H(V,i),m,w)=1$.
  $K=0$ gives the view-only game. Parameterizing the ledger avoids silently
  granting unlimited free oracle-dependent data. The proof even allows the
  decoded witnesses of those $K$ spends.
* In the linking game fix any $N$ distinct indices and any messages,
  independently of the seed and oracle. Use the same pairs in both worlds.
  Give the observer the indices and the public triples, without $V$.
  Generate them with one seed or with $N$ independent seeds. Advantage is
  the absolute difference of acceptance probabilities. Fixing the messages
  excludes a sender announcing its identity in the message.

## 2. Counterexample

**Theorem.** Put $q=64(\lambda+1)^2$, $L=q/2+1$, and $T=(K+4)q$.
There is a wallet with perfect correctness, $S=2\lambda$, and

$$
 \epsilon_{\rm uf}\le \frac{\binom T2+2T}{2^\lambda},
 \qquad
 \epsilon_{\rm link}\le \frac{6q}{2^\lambda}.
$$

The second bound holds for every finite $N$, independently of $K$ in
the separate forgery game. For example take $N=K=\lambda$ and set
$\epsilon$ to the larger displayed error bound. Even charging
$O(\log(1/\epsilon))=O(\lambda)$ leaves a proposed leading term of order
$\lambda^2$, against $2\lambda$ actual bits. This rules out the conjecture
with lower-order losses.

### Wallet and public encoding

The seed consists of independent uniform $\lambda$-bit strings $a,t$.
Section 3 constructs a deterministic hash signature with secret $a$,
public root $R$ of length $\lambda$, and fixed-length signature
$\sigma_a(i,m)$. Its verifier reconstructs a candidate root from the
signature, index and message. It uses separate oracle domains.

* **Gen** keeps $(a,t)$ and gives the viewer $V=(R,t)$.
* **Addr** computes $s_i=H_{\rm salt}(t,i)$ and
  $D_i=H_{\rm addr}(i,R,s_i)$.
* **Spend** forms $P_i=(s_i,\sigma_a(i,m))$, parsed as $B$ blocks of
  $\lambda$ bits each. It outputs $w=(i,C_i)$, with

$$
 U_i=\bigoplus_{h=1}^{L}H_{\rm share}(i,h),\qquad
 C_{i,j}=P_{i,j}\mathbin{\oplus} H_{\rm pad}(i,U_i,j)
 \quad(1\le j\le B).
$$

* **Verify** rejects malformed encodings. Using the index $i'$ in the
  witness, it recomputes $U_{i'}$, undoes the XORs, reconstructs $R'$
  from the decoded signature on $(i',m)$, and accepts exactly when
  $D=H_{\rm addr}(i',R',s')$ for the decoded salt $s'$.

The index is in the clear. No secret is needed to decode. Correctness follows
by cancellation and honest root reconstruction. Even a collision of two
path hashes in the signature tree does not affect correctness.

### Privacy proof

Fix either world. The following simulator answers adaptive queries. Think
of each wallet's signing seed as sampled independently of the signature
oracle domains. Those domains are answered honestly throughout.

1. Choose all challenge salts independently and uniformly, leaving the salt
   oracle untouched. Choose the displayed $D_i,C_i$ as independent uniform
   strings of their specified lengths. Answer share queries by ordinary lazy
   sampling.
2. An index opens when the observer has queried all its $L$ distinct
   shares. At most one challenge index can open since $2L>q$. At that
   instant compute its true root and signature, using its assigned seed.
   Set the address entry at $(i,R,s_i)$ to $D_i$ and its pad entries
   at $(i,U_i,j)$ to $C_{i,j}\oplus P_{i,j}$. Answer all other queries
   by ordinary consistent lazy sampling. For definiteness keep old entries
   on conflicts.

The simulator has **identical observable law in both worlds**. Before an
opening nothing it displays depends on the assigned signing seeds. Even
conditional on the entire signature-domain function, the adaptively selected
seed is a fresh uniform string in either world. Only that one seed is ever
used. In particular we need no independence assumption about roots computed
with a shared oracle.

To bound simulation error, couple to a real experiment that samples the
same random strings but sets the corresponding entries from the start.
This represents the real law exactly. The salt inputs are distinct by
index, the address inputs are distinct by index, and the pad inputs are
distinct by index and block. In that order, each prescribed output is fresh
uniform conditional on its inputs and preceding domains. In particular,
XOR with independent uniform ciphertext blocks makes the prescribed pads
uniform even for correlated plaintexts.

The views agree until one of three kinds of queries in the simulator.

| Query | Why its probability per attempt is at most $2^{-\lambda}$ |
|---|---|
| $H_{\rm salt}(t_i,i)$ at the assigned salt seed | The simulator never uses the salt seeds. Even opening a witness discloses only an independently sampled salt. |
| $H_{\rm addr}(i,R_i,s_i)$ before that index opens | Its salt is uniform and unused in the simulated view, even given the root of another spend. |
| $H_{\rm pad}(i,U_i,j)$ before that index opens | At least one share is still unseen. Its independent uniform value makes the XOR uniform conditional on the simulated history. |

Here $t_i,R_i$ denote the seed and root assigned to index $i$. Each
query specifies a single index. There is no factor $N$. The bounds are
unconditional union bounds in the simulator, with hidden hits recorded
silently, **without conditioning on earlier guesses having missed**.
For example, partial pad guesses and arbitrary computations on all the
ciphertexts cannot reveal an unqueried share in that simulation.
An opening uses only signature domains internally, so it cannot make one
of these guesses for free.

Each world is within $3q/2^\lambda$ of the common simulation. The triangle
inequality proves the claim. This accounts for the complete witness bits,
including any plaintext fields a verifier might never hash.

## 3. A hash-only signature and the forgery proof

Here are details to avoid assuming a signature primitive or relying on
secrecy of the encoding. Use a binary tree of depth $\lambda$. A node
$u$ is its path from the root, whose path is the empty string. Each node
has a Lamport key. For $\ell=(u,j,b)$, $1\le j\le\lambda$, $b\in\{0,1\}$,
define

$$
 X_\ell=H_{\rm key}(a,\ell),\quad
 Y_\ell=H_{\rm image}(\ell,X_\ell),\quad
 A_u=H_{\rm node}(u,(Y_{u,j,b})_{j,b}).
$$

Use a fixed vector order. $R=A_{\emptyset}$. To sign a digest $d$
at node $u$, give $X_{u,j,d_j}$ and $Y_{u,j,1-d_j}$ for each $j$.
The verifier hashes each selected secret and inserts the other image to
recover the vector and hence $A_u$.

For the pair $(i,m)$ use the path $p=H_{\rm path}(i,m)$.
The leaf signs $H_{\rm leaf}(i,m)$. Each proper prefix $u$ signs
$H_{\rm pair}(u,A_{u0},A_{u1})$, always the same digest at that node.
Include all $\lambda+1$ node signatures and one sibling commitment at
each of the $\lambda$ edges. Reconstruct from the leaf upwards, ordering
each pair by the path bit. The signer can derive a sibling's commitment
directly from its node key, without visiting its descendants.

**Costs.** Including the salt, $B=1+2\lambda(\lambda+1)+\lambda$.
Gen costs $4\lambda+1$ queries and Addr costs two. Spend can compute and
cache all keys on the path and its siblings in
$(2\lambda+1)(4\lambda+1)$ queries, plus $\lambda+3$ for the path,
digests and salt. Verify uses at most
$(\lambda+1)(\lambda+2)+2$ queries outside decoding. Adding $L+B$
to each of Spend and Verify keeps both below $q$, even including the
two Addr queries alongside Spend.

**Forgery proof.** Across generation, $K$ ledger responses (each Addr
plus Spend), adversary calls, final Addr and final Verify there are at most
$T$ queries. Count only actually evaluated entries. A collision of outputs
on distinct queried inputs has probability at most $\binom T2/2^\lambda$
by lazy sampling, including adaptive queries.

Also count two kinds of guesses by the adversary or the final verifier.

1. A key-domain query using the actual seed $a$.
2. An image-domain query $(\ell,X_\ell)$ while that label's secret has
   never been released in a ledger signature.

These cost at most $2T/2^\lambda$ together. To see this, conceptually
sample independent arrays $X_\ell,Y_\ell$ and the seed $a$. Honest key
generation and signing use the arrays. In the real oracle prescribe the
key and image entries by the displayed equations. This is exact because
the labels separate inputs and the two domains are independent. In a
comparison experiment leave the external key and image tables independent,
installing $Y_\ell$ at $(\ell,X_\ell)$ upon release of $X_\ell$.
An earlier conflicting query is already a guess. Until a guess the views
couple perfectly. In the comparison experiment the seed is unused externally
and an unreleased $X_\ell$ does not affect any visible data, even when
its image is known. Each query names at most one label. A silent union
bound as above gives the claimed cost. Honest internal derivations are
excluded from guesses. The final verifier is included because a forgery
can supply a secret without querying its image first.

Now exclude collisions and guesses. Acceptance forces the witness index,
root and salt to equal the target's by equality of the address hashes.
Start at the authentic root and descend the target path.

* At an authentic node, equality of its node hash forces the entire image
  vector to agree. Each selected secret must be genuine by equality of
  image hashes. The honest vector was evaluated when generating the root
  or computing the child commitments of a previously signed parent.
* If this node has never signed, at least one selected secret is unreleased,
  a guess. If it has signed an internal digest, that digest was always
  identical. Changing one bit requires the unreleased opposite secret.
  Keeping the digest forces both child commitments to agree by absence of
  pair-hash collisions. Thus the next node is authentic.
* The target leaf has never signed. Any ledger pair reaching it would
  give a path-hash collision because the target index is fresh. This ends
  the descent in a contradiction.

This proves the forgery bound. It permits learning all earlier authentication
paths. Repeating a pair releases the same secrets. Changing its message
changes its path unless a collision occurs. The bound becomes vacuous for
large enough $K$ at fixed $\lambda$. The privacy game still requires
distinct indices because the public encoding reuses its pad at a repeated
index.

## 4. What counting does prove

With $2q$ queries an observer can reconstruct two roots and compare them.
They agree in the shared world. For independent seeds, except for seed equality
or an oracle collision in the two root computations, they differ (trace
equal node hashes back through images to key inputs). The independent
agreement probability is at most
$(1+\binom{2(4\lambda+1)}2)2^{-\lambda}$.
Thus even a small change in the query quantifiers matters. Privacy against
every polynomial query budget for one fixed polynomial-cost scheme, or
giving away verification traces, would exclude this example. The conjecture
under those stronger hypotheses is not resolved here.

There is a useful **conditional counting lemma** for the suggested tree
design. Fix the indices. Suppose a decoder, given $b$ bits of
fixed-format advice, uses $H$ and outputs lists $F_1,\ldots,F_N$,
each of size at most $2^{\lambda-r}$. Suppose with probability $p>0$
there are distinct inputs $x_i$ outside the decoder's query set with
$H(x_i)\in F_i$. Require that a specified procedure evaluates these inputs
among at most $Q$ oracle calls, including any calls used to find them.
It may include Gen, Spend and adaptive Verify, and use the original random
tapes, independent of $H$ before the experiment. All oracle-dependent
state must be regenerated or counted as advice. Then

$$
 b\ \ge\ Nr-N\log_2 Q-\log_2(1/p).
$$

**Proof.** Fix the random tapes and try each of the at most $2^b$ advice
strings, treating each trial separately. Run the decoder first. For the
correct string this reordering preserves all answers. Conditional
on the decoder trace for a *fixed trial string*, all untouched entries are
still uniform and independent. Replay the procedure, truncating at $Q$.
Guess the first fresh query position for each $x_i$, at most $Q^N$
choices. For fixed distinct positions, in chronological order, require
freshness and membership in the assigned list. At each position the input
is chosen before its answer, so the conditional success probability is at
most $2^{-r}$. Multiply and union bound to get
$p\le 2^b Q^N 2^{-Nr}$. Average over the tapes. Conditioning instead
on the actual advice being correct would invalidate the independence step.

**Application to visible roots.** Suppose the viewer predicts the exact
root for each spend, each root is a final hash on an input outside the
decoder's queries, and a public observer can extract **all** those roots
within its total budget. Let $\delta$ be the probability of any repeated
root in the independent world. Testing for repetition gives a repetition
probability at most $\delta+\epsilon_{\rm link}$ in the shared world.
Distinct outputs imply distinct inputs. Thus for singleton lists the lemma
applies with $p\ge 1-\delta-\epsilon_{\rm link}$, provided the hash
computations are covered by $Q$. This argument does not assume independent
wallets automatically have independent roots under a shared oracle.

For the proposed table, the decoder simply reads the roots from $V$ and
makes no oracle queries. If the preceding conditions hold, $p$ is near one and
$\log Q=o(\lambda)$, the $N\lambda$-bit root table is first-order
tight **under that prediction requirement**. The chain code is extra.
This comparison assumes a fresh tree per spend over the stated horizon.
The lemma also covers stored addresses when they themselves meet the premise.
Knowing only $r$ bits of each output earns only $r$ bits per position before
losses.

The missing implication is that forgery resistance and transcript privacy
force such predictions. In the counterexample the viewer can predict one
common root repeatedly. The address outputs are queried by Addr itself.
Neither gives $N$ distinct fresh predictions. Public verification being
deterministic does not put all its intermediate values in the observer's
view. Even where all traces are affordable, witness fields need not be
oracle outputs at all.

## 5. Refresh and outside assumptions

**Refresh.** The counterexample needs no refresh, so the general lower bound
also fails with refresh. For the lemma, charge the initial view and the
entire incoming transcript needed to replay the decoder, including any
informative lengths, timing or ledger data. With fixed lengths this gives
$b=S_0+\sum_e b_e+b_{\rm ledger}$. Outgoing messages reproducible from
the viewer's tape and history cost nothing extra. A signer-only lower bound
needs a proof that free public history can be simulated or does not carry
the predictions. Alternatively apply the lemma per epoch conditional on
past history when the required fresh entries remain uniform given that
history. Erasing spent roots can reduce peak storage to one batch while
leaving cumulative communication linear in the table design.

**Outside the model.** Algebraic public derivation such as
[BIP 32 non-hardened derivation](https://github.com/bitcoin/bips/blob/master/bip-0032.mediawiki#public-parent-key--public-child-key)
uses group structure and computational hardness unavailable against free
unbounded local computation. A zero-knowledge proof about a concrete
one-way circuit can exploit a circuit description and computational
assumptions absent here. A black-box random function supplies no such
circuit. Calling a protocol zero knowledge alone does not put it outside
the model.

**Confidence.** High in the counterexample under the explicit classical
budgets, the conditional lemma, and its cumulative refresh accounting.
The table comparison depends on the stated extraction and freshness
conditions. The first question
for a referee is whether an observer really gets only $q$ calls across
the whole ledger. The first proof step to check is delayed programming at
the adaptively chosen opening, especially whether an earlier pad or address
query already fixed an entry. The three silent-hit bounds address precisely
that issue. I have no general linear lower bound for an observer who can
afford all verifications.
