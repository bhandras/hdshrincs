# How small can a proof of a hidden wallet derivation be?

Research note · 13 December 2026 · Online literature and source check

**The measured proof is exactly `3,690 + 880n` bytes.** The FAEST v3 body accounts for every byte except a 48-byte library header. A circuit specialized to public outputs should bring the same AES statement to **4,346 bytes for one input and 704 bytes per additional input**, before that header.

**I found no published transparent, plausibly post-quantum proof below 2 KB or 1.5 KB for this statement at the AES-128 target.** The most compact estimates below change the function. A direct 128-bit quadratic map gives **2,597 bytes** on paper, but has no substantiated category-1 security claim here. A wider MQ example gives **2,641 bytes**. Neither inherits MQOM's security estimates. The most useful size reduction that preserves the original statement is to share one proof and specialize the outer AES constraints.

## 1. What is counted

The public statement is the ordered list of pairs $(x_j,y_j)$ and a fixed public constant $c$. The prover knows $a$ and checks

$$
R=E_c(a)\oplus a,\qquad E_{x_j}(R)=y_j\oplus R,\qquad 1\le j\le n.
$$

All strings here are 128 bits. The AES keys are public. Compute their round keys outside the witness. Derive or commit to $R$ only inside the proof. Hash the protocol and circuit identifiers, statement, and message with unambiguous lengths into Fiat–Shamir. The message needs no additional proof bytes. The counts exclude the public pairs, transaction framing and any separate hash-based signature, authentication path or public key.

- **M** means the supplied measurements. I did not rerun the prover.
- **P** means a published result for the specified scheme, generally a **single** one-way function (OWF) with public output.
- **C** means arithmetic using a published formula or the supplied circuit dimensions.
- **X** means a proposed circuit or parameter transfer. The resulting byte counts are reproducible estimates. No paper I found benchmarks this exact composition. “Smallest” below means smallest among the encodings compared, with no global optimality claim.

**Security convention.** $\lambda=128$ targets [NIST category 1, AES-128 key search](https://csrc.nist.gov/Projects/Post-Quantum-Cryptography/Post-Quantum-Cryptography-Standardization/Evaluation-Criteria/Security-%28Evaluation-Criteria%29). If the requirement is $2^{128}$ sequential quantum oracle queries, the statement itself fails it. Grover search over $a$ takes order $2^{64}$ coherent evaluations for a single solution. A larger proof cannot fix that. See [NIST's discussion of quantum search](https://csrc.nist.gov/projects/post-quantum-cryptography/faqs).

## 2. Exact reconstruction

Let $\ell$ be the **extended** witness length in bits, $W=\ell/8$ in packed bytes, $d=d_{\rm zk}$ the maximum constraint degree, $T=T_{\rm open}$ the seed cap, and $b=n_{\rm leafcom}$ the number of $\lambda$-bit blocks per hidden leaf commitment. Write $H$ for application framing. The [FAEST v3 specification, §3.1, Tables 3.1–3.3 and §5](https://faest.info/faest-spec-v3.0.pdf#page=13) gives the body in bits. In bytes, with byte-aligned witnesses,

$$
S_3=H+\tau W+(d+3)\left\lceil n_{\rm mult}/8\right\rceil+
\frac{\lambda}{8}\left[4+(d-1)+T+b\tau+1\right]+16+4.
$$

The correction strings for $\tau-1$ small VOLEs and the one masked witness together cost $\tau W$. The eleven small VOLE instances share one transcript. The CRT mask generator has a fixed gate count $n_{\rm mult}$ for this set. It does **not** count multiplications in the wallet circuit.

| EM-128s v3 term | Calculation | Bytes |
|---|---:|---:|
| VOLE corrections and masked witness | $10W+W$ | $11W$ |
| CRT mask corrections | $(7+3)\times312/8$ | 390 |
| VOLE consistency response | $4\times16$ | 64 |
| QuickSilver response | $(7-1)\times16$ | 96 |
| GGM sibling seeds, padded to the cap | $103\times16$ | 1,648 |
| Hidden leaf commitments | $2\times11\times16$ | 352 |
| Last challenge, IV preimage, counter | $16+16+4$ | 36 |
| **Fixed body** | | **2,586** |
| Library v1 metadata header | | **48** |

The library's [v3 body calculation](https://github.com/TalosLogic/libtalos_voleith/blob/f5cd17b2832d88313b80931714bf90f5dd6c372b/proof/gf8_proof.c#L306-L356), [allocation](https://github.com/TalosLogic/libtalos_voleith/blob/f5cd17b2832d88313b80931714bf90f5dd6c372b/proof/gf8_proof.c#L499-L508) and [header serializer](https://github.com/TalosLogic/libtalos_voleith/blob/f5cd17b2832d88313b80931714bf90f5dd6c372b/proof/proof_header.c#L1-L14) confirm $H=48$ at the revision checked. The measured binary's revision was not supplied. The header explains the entire residual.

For the supplied circuit $W=16+80(n+1)=96+80n$. Hence **C**

$$
S_{\rm lib}=48+2586+11(96+80n)=3690+880n.
$$

| $n$ | $W$ (B) | Body (C) | With header (C) | Given (M) | Error |
|---:|---:|---:|---:|---:|---:|
| 1 | 176 | 4,522 | 4,570 | 4,570 | 0 |
| 2 | 256 | 5,402 | 5,450 | 5,450 | 0 |
| 4 | 416 | 7,162 | 7,210 | 7,210 | 0 |
| 8 | 736 | 10,682 | 10,730 | 10,730 | 0 |
| 16 | 1,376 | 17,722 | 17,770 | 17,770 | 0 |

**Why the version matters.** The [v2 specification, §3.1](https://faest.info/faest-spec-v2.0.pdf#page=13) uses $8(S_2-H)=\tau(\ell+3\lambda+B)+\lambda(T+b\tau+1)+128+32$, with $B=16$ bits. Its native degree-3 EM-128s has $W=120$ and $S_2=2586+11W=3906$ bytes without framing. The v3 degree-7 fixed cost happens to equal the v2 fixed cost here. The native v3 EM-128s has $W=80$ and **3,466 B** (P). Those 80 bytes **include** its secret input. Substituting 80 new bytes per evaluation is specific to the measured gadget.

## 3. Floors and the cost of smaller openings

At fixed parameters the formal $W\to0$ intercept is as follows (C). A real proof still carries secret inputs. The $n=0$ intercept of the measured line still pays for the inner evaluation.

| Parameter set | Fixed body (B) | Published single OWF (B) | Opening (B) |
|---|---:|---:|---:|
| v2 EM-128s | 2,586 | 3,906 | 2,000 |
| v2 FAEST-128s | 2,746 | 4,506 | 2,160 |
| v3 EM-128s | 2,586 | 3,466 | 2,000 |
| v3 FAEST-128s | 2,746 | 4,066 | 2,160 |

The non-EM sets use $T=102,b=3$. For the measured wrapper the floor is **2,634 B**. For alternative circuits, the **unframed** v3 EM cost in bytes simplifies to

$$
V_d(W)=2201+55d+11W.
$$

Each extra degree adds 39 mask bytes and 16 response bytes. $V_2(0)=2311$, $V_4(0)=2421$, $V_7(0)=2586$. The opening alone is 77.3% of the degree-7 floor and 86.5% of the quadratic floor.

### Where the opening bytes go

[Baum et al., *One Tree to Rule Them All*, ASIACRYPT 2024, §§3–5](https://opencryptology.org/2024/490/versions/20260428T172000Z.pdf) and [FAEST v3, Figs. 5.2, 5.4 and 8.2](https://faest.info/faest-spec-v3.0.pdf#page=27) describe the two savings. The following isolates path bytes at fixed $b=2,\tau=11$.

| Counterfactual or actual format | Seeds | With 352 B of leaf commitments |
|---|---:|---:|
| Independent paths, 128 challenge bits | 128 | 2,400 B |
| Grind 7 bits, independent paths | 121 | 2,288 B |
| Grind 7 bits, interleaved tree, accept at most 103 seeds | 103 | 2,000 B |

**Grinding saves 112 B. Batching plus the cap saves another 288 B.** Interleaving the vectors lets hidden paths share ancestors. The prover increments a counter and hashes the last challenge again if the designated bits or the opening cap fail. It retains the tree and earlier proof work. The verifier checks the accepted challenge once.

If $p_T$ is the probability of fitting the cap conditional on the seven bits, the expected final hash count is $2^7/p_T$. **Independent estimate** from 500,000 uniform challenge tuples, Python Random seed 42. For each of 11 positions $i=0,\ldots,10$, pick an independent 11-bit $j_i$. In one-based heap indexing, mark leaves $22528+11j_i+i$ and all their ancestors. For $h$ distinct marked nodes the seed count is $h-2\tau+1$. This gives the following Monte Carlo estimates, not library timings.

| $T$ | Opening | $p_T$ | Mean final hashes |
|---:|---:|---:|---:|
| 110 | 2,112 B | 18.65% | 686 |
| 103 | 2,000 B | 1.755% | 7,295 |
| 100 | 1,952 B | 0.510% | 25,098 |

Tightening 103 to 100 buys 48 B for about 3.4 times the final hashes. One more forced bit doubles the raw hash work at fixed cap acceptance. The cap and grinding must be analyzed together with Fiat–Shamir security.

**Larger trees.** Split $s=\lambda-w_{\rm grind}$ bits into depths $k_i$ differing by at most one. Leaf work scales with $L=\sum_i2^{k_i}\approx\tau 2^{s/\tau}$, on both sides. Reducing $\tau$ saves a witness copy and $b\lambda/8$ leaf bytes per removed repetition, before retuning the cap and masks. At $s=121$, $\tau=11,10,9$ give 22,528, 45,056 and 106,496 leaves. The last two are illustrations.

The actual v3 EM fast set has 17 repetitions, 120 index bits, 2,304 leaves and a 4,170 B signature. Moving to small saves **704 B** on the native OWF at 9.78 times the leaves. On the same Arrow Lake notebook, signing went from 0.307 to 1.532 ms and verifying from 0.190 to 1.176 ms, about **5.0× and 6.2×** ([v3 Tables 9.1 and 9.3](https://faest.info/faest-spec-v3.0.pdf#page=69), P). The measured application can have different ratios.

## 4. Comparing the primitive choices

Two cost models let us compare different circuits without splicing together pieces of unrelated signature sizes.

1. **V** uses $V_d(W)$ above. It prices bit-level degree-$d$ QuickSilver constraints, including binary extension-field arithmetic expressed in bits. Multiplying two field elements is bilinear. Squaring, Frobenius powers and public binary matrices are linear. This does not imply support in the library's GF(256) API for every circuit.
2. **T** uses the [MQOM v3 specification, batching in §2.1.2, §3.2 and Tables 7–9, 29](https://mqom.org/docs/mqom-v3.0.pdf#page=47). Its level-1 binary shorter one-tree TCitH instance has $\tau=10,N=8192,T=110$. For a quadratic system, the published size formula in bytes is
   $$
   Q(W)=4+10W+16(3+110+3\cdot10)=2292+10W.
   $$
   The correlated-tree instance gives the same size, with $3+10(12+2)$ blocks. At $W=20$, both give **2,492 B** (P). Table 29 gives **2,522 B** for the one-tree VOLE alternative. For the projections I use the one-tree formula. Pack binary equations in groups of 16, padding the equations with zeros if needed. The random batching matrix gets more columns as the equation count grows. The eight batched field elements per repetition stay fixed. Using this for structured, rectangular systems is **X**. It transfers a proof format, with no assumption that a cipher is a random MQ instance.

All estimates below charge for one common $a$, either encode $R$ once or derive it, and enforce every output. Public $x_j$ values are distinct for marginal costs. Unless labeled M, sizes exclude the Talos header. Timings are work classes for both prover and verifier. See §5 for numeric anchors.

### 4.1 AES and wider Rijndael

**AES-128 (X).** [FAEST v3 Table 3.3 and §7, matching round evaluations](https://faest.info/faest-spec-v3.0.pdf#page=47) commit the states at rounds 2, 4, 6 and 8. Between endpoints, evaluate one round forward and one backward and check equality. Either direction has degree at most seven. For the first AES the endpoints are $a$ and $R\oplus a$. For each outer AES they are $R$ and $y_j\oplus R$. All endpoints are affine in public data and the two secret blocks.

Thus $W=32+64(n+1)=96+64n$. This saves the last 16-byte block of every outer call, keeping $R$ hidden. $V_7=3642+704n$, or **$3690+704n$** with the same header. At $n=1$ that is 4,394 B on the library wire versus 4,570 B measured. The assumption is hardness of finding a valid seed under the specified fixed and public keys, including all exposed outputs. Ordinary secret-key AES security alone does not establish this property.

**Rijndael-256 (X).** A 256-bit block changes the interface. For a concrete 128-bit comparison, inject keys and inputs by zero extension, apply the 14-round wide permutation with feed-forward, and take 128 output bits at **each** step. The [same Table 3.3](https://faest.info/faest-spec-v3.0.pdf#page=15) gives six internal states of 256 bits, or 1,536 bits. The omitted 128 output bits must also be supplied privately to run backward in this encoding. Thus $W=32+208(n+1)$ and $V_7=5226+2288n$. The assumption now covers the padded, truncated map. Two independent public keys cannot generally be packed into one wide call. For comparison, the actual full-width EM-256s uses $\lambda=256$, $\ell=1792$ and **14,554 B** for one OWF (P). It answers a different security and width question.

### 4.2 Rain

[One Tree, §2, §5.1 and Tables 10–11](https://opencryptology.org/2024/490/versions/20260428T172000Z.pdf#page=29) gives **384 bits and 2,890 B** for one MandaRain-3-128s OWF (P). It uses the secret as key. Here the key is public and the secret is the input with feed-forward. This changes the inversion assumption. The count still works because key addition and whitening are affine.

For $r$ rounds, commit $r-1$ internal 128-bit words per evaluation. The last S-box output follows from the endpoint and public whitening key. To include inversion at zero, enforce $u^2v=u$ and $uv^2=v$ over the binary field. These constraints are quadratic in **bits**, including at zero. Thus $W=32+16(r-1)(n+1)$.

- **Rain-3** gives $Q=2932+320n$. Directly extending the paper's 11-repetition format instead gives $2890+11(W-48)=3066+352n$, or **3,418 B** at one input (X).
- **Rain-4** gives $Q=3092+480n$. Its published tables disagree on the small signature by 30 B (3,082 versus 3,052). The estimate here uses the round count and $Q$, so it is independent of that discrepancy.

These are projections for public-key Rain with XOR, not security claims for Rainier. [The 2025 Rain/AIM analysis](https://eprint.iacr.org/2025/981) studies the original primitives.

### 4.3 AIM, AIM2 and AIM3

These replace the whole $F$ with a tweakable OWF. The feed-forward is already included. [AIM v1 §3, Table 2](https://csrc.nist.gov/csrc/media/Projects/pqc-dig-sig/documents/round-1/spec-files/AIMer-spec-web.pdf#page=8) and [AIM2 v2.1 §3, Table 3](https://aimer-signature.org/docs/AIMer-specification-v2.1.pdf#page=13) use two 128-bit first-layer outputs. The tweak acts **after** these branches. Commit one pair for $a$ and one pair for $R$. All outer calls reuse the latter pair. The basic witness is therefore $32+2\cdot32=96$ B independent of $n$.

**Do not price the bare 96-byte witness as a complete quadratic AIM2 proof.** For $v=u^{2^e-1}$ the check $uv=u^{2^e}$ leaves $v$ free at $u=0$. Reversing the relation for an inverse Mersenne branch still needs the zero case. [Liu et al., ePrint 2026/2235](https://opencryptology.org/2026/2235) report a forgery in AIMer v2.0 and give corrected encodings. The following explicit size bounds are my own alternative (X).

For a checked power graph use a secret bit $z$, require $zu=zv=0$, and prove $u$ has a nonzero bit when $z=0$. Arrange the 128 bits in a tensor. Contract it against one secret binary vector per axis and require the resulting bit to equal $1+z$. At a nonzero input one can select any set bit with unit vectors. At zero every contraction vanishes. This proves the zero case without revealing its location. No unit-vector test is needed.

- **AIM-I.** Compute the exponent-index 3 branch and the final index 5 power directly, using the committed first-layer values. The two index 27 graphs each cost $1+4+4+4+2=15$ bits with a $4\times4\times4\times2$ tensor. Degree five suffices. $W=96+\lceil30/8\rceil=100$, so $V_5=3576$ B.
- **AIM2-I.** For the four inverse branches (indices 49 and 91), put the branch output on the $u$ side. An $8\times16$ array costs 25 bits per branch including $z$. Evaluate the final index 3 power directly. $W=96+\lceil100/8\rceil=109$, so $V_3=3565$ B.
- **AIM3-I.** [The v3 specification, change log and §3](https://aimer-signature.org/docs/AIMer-specification-v3%20%28Eng%29.pdf#page=14) explains why AIM2 was replaced. AIM3 moves tweak-dependent affine maps before the branches. On its specified nonzero domain, $uv=u^{2^e}+1$ excludes zero automatically. Two internal words per call give the Rain-3 dimensions and $Q=2932+320n$. This requires a policy for invalid tweaks or seeds. It is not a total replacement on arbitrary inputs as specified.

The original AIM and AIM2 figures are historical design comparisons. Fixing an encoding does not repair primitive cryptanalysis. Even for AIM3 one must assess repeated tweaks on the same hidden input.

### 4.4 LowMC

[The Picnic parameter summary in *New Attacks on LowMC*, §2](https://cic.iacr.org/p/1/1/22/pdf#page=5) gives block width, S-boxes per round and round count as $(128,10,20)$ or $(129,43,4)$. A 3-bit permutation and its inverse each have degree at most two. Apply the FAEST matching idea to these layers (X).

- **Exact 128-bit block.** The straightforward count is $20\cdot10\cdot3=600$ AND outputs per call before endpoint savings. A smaller encoding cuts 20 rounds into segments of 6, 6, 6 and 2. Commit three 128-bit checkpoints per call. Match at most three rounds from each side, so $d=8$. Then $W=32+48(n+1)$ and $V_8=3521+528n$. For longer batches, segments 8, 8, 4 give $V_{16}(32+32(n+1))=3785+352n$. Larger degrees increase polynomial work and need separate soundness analysis.
- **Full-layer 129-bit block.** Pad keys and inputs by one bit and truncate each output by one bit. Commit the omitted bit per evaluation. Match two rounds forward to two rounds backward. The degree is four and there are no internal checkpoints. $W=32+\lceil(n+1)/8\rceil$ and the cost is $2773+11\lceil(n+1)/8\rceil$. Keeping all 129 bits instead changes the wallet interface.

Both require public-key feed-forward inversion hardness. The 129-bit result also needs safety under truncation. [Low-data attacks on full-layer LowMC](https://opencryptology.org/2025/1498) concern a different key/data model. The small byte count is insufficient evidence for wallet use.

### 4.5 Multivariate quadratic maps

Let each public tweak seed a quadratic map $P_x$ over binary coordinates. A linear feed-forward term can be folded into $P_x$. Two valid proof strategies are available.

| Width | Commit $a,R$, degree 2 | Derive $R=P_c(a)$, degree 4 | Saving within V |
|---|---:|---:|---:|
| 128 bits | $V_2(32)=2663$, $Q(32)=2612$ | $V_4(16)=2597$ | 66 B |
| 160 bits | $V_2(40)=2751$, $Q(40)=2692$ | $V_4(20)=2641$ | 110 B |

The second strategy evaluates the inner quadratics on the committed bits and uses those degree-two expressions as inputs to every outer quadratic. The highest degree is four. The extra two degrees cost **110 B once**. They remove one copy of $R$ from each of eleven witness corrections or commitments. Evaluate the circuit in factored form to avoid materializing all quartic monomials. Each new $y_j$ adds equations but **zero witness bytes** in either strategy. The degree-four rule uses V. The quadratic TCitH formula cannot simply be reused for degree four.

**Security limitation.** [MQOM v3 Tables 7 and 24](https://mqom.org/docs/mqom-v3.0.pdf#page=48) use **160 variables and 160 equations over GF(2)** at level 1, or 64 each over GF(16) in the other family. A 128-by-128 binary map lacks that parameter justification. The 160-bit row widens the seed and intermediate to 160 bits, derives map coefficients from public tweaks, and can truncate the public outputs to 128 bits. The forward evaluation needs no secret tail bits. This is a changed design.

With $n$ independent tweaks the public outputs give up to $128n$ equations in the **same** $R$. At 16 inputs that is 2,048 equations. A square random-MQ estimate cannot be reused. For example, 128 Boolean variables have only $128+\binom{128}{2}=8256$ distinct nonconstant linear or quadratic monomials. At 65 such outputs there are enough rows for direct linearization if the coefficient matrix has full column rank. This observation concerns privacy of $R$. Recovering $R$ alone does not supply $a$. Even below that count the overdetermined system needs its own analysis. See [MQOM §5](https://mqom.org/docs/mqom-v3.0.pdf#page=79).

### 4.6 Another candidate, Lynx

The [revised Lynx preprint, Eq. (4), Fig. 3 and Table 5](https://opencryptology.org/2026/1099/versions/20261113T060330Z.pdf#page=13) gives $d=2$, $\ell=384$ bits and **2,938 B** for Lynxer-128s (P). Its two inversion outputs feed a quadratic output expression. Treat the public seed as tweak and replace $F$ with the whole OWF on its allowed input domain.

With explicit $R$, $Q(64+32n)=2932+320n$. Alternatively derive $R$ from the first two branch values. It is quadratic, so multiplying it or a linear transform of it by an outer inverse witness is cubic. Then $V_3(48+32n)=2894+352n$, **3,246 B** at $n=1$. The quadratic format wins for $n\ge2$. Both are X. Lynx requires separate confidence in its structured inversion problem, repeated inputs and its key-generation restrictions. Use the revised equations, given the [earlier encoding problem](https://opencryptology.org/2026/2235).

## 5. Comparison at transaction sizes

**Bytes per proof.** All rows except M are projections (X). “Bits/call” counts extra private bits **after** the common seed and, if explicit, the shared middle word. In the measured row the gadget already includes its output. For AIM and AIM2 the two distinct calls are the inner evaluation and one evaluation on $R$, with all subsequent first layers shared. Marginals concern the proof alone.

| Option and assumption | Bits/call | B per extra $y$ | $n=1$ | $n=4$ | $n=16$ | Prover / verifier work | Maturity of source |
|---|---:|---:|---:|---:|---:|---|---|
| AES public-key feed-forward, M with header | 640 | 880 | 4,570 | 7,210 | 17,770 | V7 / V7, AES | FAEST round 3, custom gadget |
| Same AES, affine endpoints | 512 | 704 | 4,346 | 6,458 | 14,906 | V7 / V7, AES | FAEST round 3 |
| Rijndael-256, truncated inversion | 1,664 | 2,288 | 7,514 | 14,378 | 41,834 | V7 / V7, wide AES | FAEST round 3, custom width |
| Rain-3, public-key feed-forward | 256 | 320 | 3,252 | 4,212 | 8,052 | T / T, field inversions | Peer-reviewed MandaRain |
| Rain-4, same assumption with extra round | 384 | 480 | 3,572 | 5,012 | 10,772 | T / T, field inversions | Peer-reviewed MandaRain |
| AIM-I, historical inversion assumption | 271 shared | 0 | 3,576 | 3,576 | 3,576 | V5 / V5, field powers | Superseded, cryptanalysis |
| AIM2-I, historical inversion assumption | 306 shared | 0 | 3,565 | 3,565 | 3,565 | V3 / V3, field powers | Superseded, cryptanalysis |
| AIM3-I, nonzero-domain inversion | 256 | 320 | 3,252 | 4,212 | 8,052 | T / T, field products | AIMer v3 specification |
| LowMC-128, public-key feed-forward | 384 | 528 | 4,049 | 5,633 | 11,969 | V8 / V8, binary matrices | Peer-reviewed LowMC, Picnic |
| Same LowMC-128, fewer checkpoints | 256 | 352 | 4,137 | 5,193 | 9,417 | V16 / V16, higher degree | Same primitive |
| LowMC-129, truncated inversion | 1 | 11 per 8 | 2,784 | 2,784 | 2,806 | V4 / V4, binary matrices | Picnic, custom truncation |
| MQ-128, repeated-map hardness unsubstantiated | 0 | 0 | 2,597 | 2,597 | 2,597 | V4 / V4, dense MQ | Arithmetic illustration |
| MQ-160, wider seed and $R$, quartic | 0 | 0 | 2,641 | 2,641 | 2,641 | V4 / V4, dense MQ | MQOM round 3 dimensions |
| MQ-160, same assumption, explicit $R$ | 0 | 0 | 2,692 | 2,692 | 2,692 | T / T, dense MQ | MQOM round 3 protocol |
| Lynx, structured inversion, derived $R$ | 256 | 352 | 3,246 | 4,302 | 8,526 | V3 / V3, field products | Revised 2026 preprint |
| Lynx, same assumption, explicit $R$ | 256 | 320 | 3,252 | 4,212 | 8,052 | T / T, field products | Revised 2026 preprint |

**How to read time and maturity.** V7, for example, means V with degree seven. V expands 22,528 leaves, generates VOLE material proportional to the committed length per leaf, and checks the circuit. The prover computes polynomial coefficients and grinds. The verifier reconstructs the opened tree and evaluates checks at one challenge. T uses 81,920 leaves for the one-tree choice and ten batched quadratic checks. At fixed parameters, both roles do work linear in the number of evaluations, even on constant-byte rows. Dense MQ requires processing the public coefficients, potentially order $m b^2$ per map for $m$ outputs on $b$ bits. A smaller witness need not give a faster prover.

For a same-backend comparison, pricing the 96-byte Rain-3, AIM3 or explicit-middle Lynx witness at $n=1$ with V instead of T gives $V_2(96)=3367$ B. Rain-4 gives $V_2(128)=3719$ B. Switching to T saves 115 and 147 B respectively.

For scale, [MQOM's native one-tree shorter benchmark](https://mqom.org/) gives 19.1M signing and 18.6M verification cycles on a Core Ultra 7 265U. [One Tree, Table 11](https://opencryptology.org/2024/490/versions/20260428T172000Z.pdf#page=29) reports 2.800/5.895 ms for MandaRain-3-128s with its own VOLE backend. [NIST IR 8413, Table 9](https://nvlpubs.nist.gov/nistpubs/ir/2022/NIST.IR.8413-upd1.pdf#page=97) lists 12,359 B for Picnic3-L1, a useful native MPC-in-the-Head comparison. None of these native numbers measures the proposed wallet circuits.

[FAEST and MQOM advanced to NIST round 3](https://csrc.nist.gov/news/2026/nist-advances-9-candidates-to-the-3rd-round-of-pqc). The maturity column applies to the cited primitive or proof family only. Every custom composition still needs a security analysis. Common assumptions include the PRG and commitment primitives, transcript hashes, and an appropriate Fiat–Shamir argument against quantum adversaries. A proof of knowledge authenticates a message only relative to the intended, independently bound public statement. It does not show that the recovered witness must be the originally issued seed.

## 6. Can one standalone proof fit below 2 KB or 1.5 KB?

**No documented example found for this relation.** The conclusion is the same at 2,000/1,500 bytes and 2,048/1,536 bytes.

- In V, start with the most favorable quadratic check, 16 secret bytes and no auxiliary witness. This already costs $2311+176=2487$ B. Keeping every other term fixed, getting below 2,048 B requires removing at least **28** more 16-byte seeds, taking $T$ from 103 to 75. Below 1,536 B requires **60** fewer seeds, taking $T$ to 43. The opening distribution in §3 shows why this is not a modest tuning change. These counts do not claim those caps are usable.
- For the specialized AES pair, even deleting the entire **1,648 B seed list** leaves $4346-1648=2698$ B. Removing the leaf commitments too would still leave **2,346 B**. Shrinking just the tree cannot achieve 2 KB at these parameters.
- In T the zero-witness intercept is already **2,292 B**. The [TCitH framework](https://opencryptology.org/2023/1573) and [MQOM v3 §6](https://mqom.org/docs/mqom-v3.0.pdf#page=95) offer other tradeoffs. The published short MQOM row still costs 2,492 B for one public-output system.

This is a budget obstruction for the cited formats, **not a lower bound for all transparent proofs**. I also checked [SmallWood+](https://opencryptology.org/2026/2880), [lattice ZK based on LaBRADOR](https://opencryptology.org/2026/1289) and [recent vector semi-commitment work](https://opencryptology.org/2025/1077). I found no matching sub-2-KB construction. A compact standalone signature for another verification equation cannot substitute for proving this seed relation.

**Security gate for long batches.** [FAEST v3 Lemma 10.40](https://faest.info/faest-spec-v3.0.pdf#page=112) states a round soundness bound $d/2^\lambda$ for its specific IOP with hypotheses including $\ell+d-1\le4096$, $C+1\le8192$ for the constraint count, and $d\in\{7,14\}$. This is not a general theorem for every row above. At $n=16$ the measured circuit alone has 11,008 witness bits, and the specialized one has 8,960. The size identity still holds. Check the actual batching hash, constraint count, degree, extraction and Fiat–Shamir losses before assigning a security level. The lemma's range is not evidence of a break outside it.

## 7. Bytes per transaction input

Divide the **whole** proof by $n$ exactly once. The two smallest distinct primitive families by projected size are MQ and full-layer LowMC. For MQ both the literal 128-bit illustration and the wider alternative are shown. For a strict 128-bit interface without widening the seed or using a truncated block cipher, Rain and Lynx give additional reference points.

| Shared proof | B/input as a function of $n$ | 1 | 4 | 16 |
|---|---|---:|---:|---:|
| MQ-128, unvalidated | $2597/n$ | 2,597 | 649.25 | 162.31 |
| MQ-160, changed seed and middle | $2641/n$ | 2,641 | 660.25 | 165.06 |
| LowMC-129, truncated | $(2773+11\lceil(n+1)/8\rceil)/n$ | 2,784 | 696.00 | 175.38 |
| Lynx, smaller of the two projections | $\min(352+2894/n,320+2932/n)$ | 3,246 | 1,053.00 | 503.25 |
| Rain-3 | $320+2932/n$ | 3,252 | 1,053.00 | 503.25 |
| Specialized AES, including 48 B header | $704+3690/n$ | 4,394 | 1,626.50 | 934.63 |
| Measured AES, including header | $880+3690/n$ | 4,570 | 1,802.50 | 1,110.63 |

Add 32 B per input if both public strings must also be carried. With proof bytes alone, the measured AES design falls below **2,000 B/input at four inputs** and **1,500 B/input at six**. The specialized AES projection reaches those points at **three and five**. These savings require one common seed, one hidden $R$, and one transcript binding the full transaction. They do not apply to independent signers.
