# Size of a hash-based wallet spend

I count bytes in a single, self-contained spend. The verifier already has the address. It reconstructs the anchor root from the signature. The viewer's private database is **not** public verification data. For Q4 I also give the answer if a large public key is free.

I use “128 bits” for a classical **work exponent**. A term of order $q/2^{128}$ in a random-oracle bound qualifies, up to constants. It does not mean success probability at most $2^{-128}$ after many queries. I count the hash calls made while checking a forgery as well. Tags encode the protocol, key, operation and position unambiguously. Outside the cited proof specifications, a 32-byte hash below means two independently tagged 16-byte calls on the **whole** input. Expanding one 16-byte result cannot give 128-bit generic collision resistance.

The work limits used for examples are my choices. There is no signing, verification, key-generation or public-key budget in the question. Consequently the smallest figures below are constructions or restricted searches, not universal minima.

## Q1. One-time signature size

**Best size I can justify.** 224 bytes at the smallest ordinary radix-table point, 208 with 12 chains and more grinding, or 48 at an impractical two-chain extreme.  
**Confidence.** High for the counts and one-use argument. Low for any claim of global optimality.

### Exact radix counts

Let $b=\log_2 w$, $l=\lceil128/b\rceil$, and $u=2^{128-b(l-1)}$. Parse a uniform 128-bit string with zero padding on the **left**. The first digit ranges from 0 to $u-1$. The rest range from 0 to $w-1$. Write $P_a(z)=1+z+\cdots+z^{a-1}$. Then

$$
 N_S=[z^S]P_u(z)P_w(z)^{l-1},\qquad
 p_S=N_S/2^{128},\qquad E_S=1/p_S.
$$

The coefficient counts accepted words. Independent retries are geometric. A zero coefficient makes signing impossible. With a fixed randomizer and a 16-bit counter, exhaustion has probability $(1-p_S)^{65536}$. Retry with fresh randomness if the format allows it.

A signature reveals the value after $a_i$ steps on chain $i$. Signing from the starts takes $S$ chain calls after grinding. Verification takes $l(w-1)-S$ if **all** chains have length $w-1$. The two columns after “Chain bytes” include a 16-byte unpredictable randomizer, first with a separate 2-byte counter and then using fresh randomizers themselves as trials. Both omit the two wallet index bytes and XMSS path.

| w | l | u | Chain bytes | With counter | Randomizer only | Verify for any S | Chosen S | Verify | Mean trials |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 4 | 64 | 4 | 1,024 | 1,042 | 1,040 | 192 − S | 96 | 96 | 22.48 |
| 16 | 32 | 16 | 512 | 530 | 528 | 480 − S | 240 | 240 | 65.68 |
| 64 | 22 | 4 | 352 | 370 | 368 | 1,386 − S | 663 | 723 | 213.75 |
| 256 | 16 | 256 | 256 | 274 | 272 | 4,080 − S | 2,040 | 2,040 | 748.01 |
| 1,024 | 13 | 256 | 208 | 226 | 224 | 13,299 − S | 6,265 | 7,034 | 2,605.91 |

I chose the floor of the mean, $((l-1)(w-1)+u-1)/2$. For example, 128 bits give 21 full sextets and two bits, so the mean is $(21\cdot 63+3)/2=663$. If the public key uses a shorter first chain of length $u-1$, subtract $w-u$ verification calls. That gives 663 and 6,266 for radices 64 and 1,024. Full independent digits from an expanded oracle give a different table. At radix 1,024, the ordinary counter exhausts about once in $8.4\cdot 10^{10}$ signatures.

For a compressed WOTS public key add one digest call and one endpoint-vector hash to verification, assuming an arbitrary-input oracle. SHA-256 compression counts depend on framing. For the original spend, $512+16+2+2+16=548$.

### Why fewer than 16 values work

Use a fresh unpredictable trial string and hash the full message, key context and trial string together. If the wallet first reduces an adversarial message to a **public unsalted 128-bit digest**, collisions at about $2^{64}$ work can transfer a signature. The 128-bit digest here must be the randomized digest, or the external message itself must have a suitable binding guarantee.

* Equal-sum distinct vectors are incomparable. Moving forward on one or more chains forces an earlier value on another. With independent key, chain and step domains, the latter requires hitting an honest hash target. Compress the endpoints in their own domain.
* Reusing the same vector on another message requires hitting the **specific accepted word**. A fresh query succeeds with probability $2^{-128}$ when every accepted word has exactly one 128-bit encoding. Although the conditional entropy is only $\log_2 N_S$, an independent trial passes with probability $N_S/2^{128}$. Their product is $(N_S/2^{128})/N_S$. The verifier must enforce the rejection rule.
* Simply hashing to $m<128$ bits gives only $m$ bits against digest reuse. One valid alternative is to require the other $128-m$ bits to be zero. This multiplies the usual mean trials by $2^{128-m}$. For 15 byte-wide digits and $S=1,912$, the cost is $2^{128}/[z^{1912}]P_{256}^{15}\approx185,528$ trials and $3,825-1,912=1,913$ verification steps. Size is $15\cdot 16+16=256$ bytes.

The forced-bit examples use the zero-chain rule in [*SPHINCS+C: Compressing SPHINCS+ With (Almost) No Cost*](https://eprint.iacr.org/2022/778) and [*Hash-based Signature Schemes for Bitcoin*, §5](https://opencryptology.org/2025/2203). An alternative from [*SPHINCS-α: A Compact Stateless Hash-Based Signature Scheme*](https://opencryptology.org/2022/059) is to unrank a digest into a constant-sum layer. If the layer has at least $2^{128}$ words, use an injection without grinding. Otherwise accept only integers below its size and unrank them. This is the same one-word argument. Unranking costs integer arithmetic.

| My examples | S | Bytes including trial string | Mean trials | Chain verification calls |
|---|---:|---:|---:|---:|
| 12 radix-1,024 digits, 8 forced bits | 6,138 | 208 | 665,466 | 6,138 |
| 8 radix-65,536 digits | 262,140 | 144 | 136,714 | 262,140 |
| 6 radix-$2^{22}$ digits, unrank | 12,582,909 | 112 | 476,625 | 12,582,909 |
| 2 radix-$2^{64}$ digits | $2^{64}-1$ | 48 | $2^{64}$ | $2^{64}-1$ |

For six chains the layer has $2^{109.1375}$ words. For two, the accepted pairs are $(a,2^{64}-1-a)$, exactly $2^{64}$ words. The latter is a mathematical tradeoff only. Even one verification costs about $2^{64}$ hashes, and a bound including verification has a correspondingly large additive term. One chain has a singleton equal-sum layer and would require the signer to do the entire $2^{128}$ search. I exclude that degenerate case. None of these one-use arguments authorizes a second signature.

## Q2. Commitment overhead

**Best size I can justify.** With a unique public address context, 83 bytes for eight anchors, 99 with the second branch. For malicious-creator binding, 131 and 163 bytes respectively under the assumptions below.  
**Confidence.** High for these Merkle counts and the distinction between binding games. Medium for using the shorter format in this wallet.

### Two binding games

1. **Honest-address substitution.** The wallet generated every address honestly. An outsider tries to substitute a different pair at a fixed slot of any address. This is a target second-preimage problem.
2. **Position binding against the creator.** A creator may choose the commitment and produce two valid openings at the same slot to different pairs. This is the usual vector-commitment notion. Two different slots are supposed to open. A bare 128-bit Merkle node allows a birthday collision in roughly $2^{64}$ trials even for one slot. Widening only the root does not repair a collision below it.

If a single candidate 128-bit output can be compared with $2^{40}$ independent known targets, the hit probability is about $2^{-88}$. To retain 128 bits without isolating the targets requires at least $128+40=168$ bits, or 21 bytes, at such a comparison. That width still gives only 84-bit generic collision resistance.

### Construction for honest addresses

Use the existing 32 address bytes as $D_i=A_i\parallel U_i$, with a 16-byte public random address tag and a 16-byte root. This **changes the address format**. The tag is available before verification. Derive it independently per address, for example with a separate PRF domain under $C$. Make the tags unique where possible. With $2^{40}$ uniform tags the probability of any duplication is below $2^{-49}$. A duplicate pools those targets and does not by itself open either address. A global visible viewer ID or a sequential viewer counter would defeat the privacy goal.

Derive independent secret blinds $b_{ij}=\mathrm{PRF}_C(\text{blind},i,j)[:16]$. Use a separate domain for anchor selection. For $v_j=(s_a,T_a)$, compute

$$
 L_j=H(\text{leaf},A_i,j,v_j,b_{ij}),\qquad
 U_{h,p}=H(\text{node},A_i,h,p,U_{h-1,2p},U_{h-1,2p+1}).
$$

Set $U_{0,j}=L_j$. Bind the version, tree shape, leaf type and K in the domain. Use the same tag on the second branch and top merge. Opening sends the header including the slot, $s_a$, $b_{ij}$, and one sibling per level. Recompute $T_a$ from the spend. If it must be transmitted, add 16 bytes to every row.

A differing opening has a first point on its path where different inputs yield the same honest output. With a distinct address and position in that query, it has only one relevant target, giving order $q/2^{128}$ across the set. This reasoning requires an immutable address and honest target generation. If the address must remain an opaque outer digest, an independently available unique context could replace $A_i$. Otherwise the tag has to travel or a wider construction is needed. The final digest cannot just be fed into its own construction.

Even if every hidden pair becomes known, each unopened leaf still has an independent 128-bit unknown input. Until that input is queried, its output is random in the oracle model. This also hides a larger unopened subtree. Each query names its address and slot. The PRF assumption replaces independent blinds with deterministic ones. This is computational hiding. It presumes a single opening per address, fresh independent anchor seeds, no reuse of a revealed anchor and no stable wallet identifier in the headers. The construction does not hide transaction metadata or prove the anchor-selection policy unlinkable.

### Stronger binding and exact accounting

Use two domain-separated calls per leaf and node for 32-byte values throughout, with the 32-byte root as $D_i$. Now a double opening gives a collision, with generic probability of order $q^2/2^{256}$. Count all oracle work across all addresses in $q$. Even a common set of $2^{40}$ honest root targets gives only about $q/2^{216}$ success. No salt is needed for this **binding** argument. Keep fresh 16-byte private blinds for per-opening hiding.

Let $h=\lceil\log_2 K\rceil$, $e=1$ for a separate top sibling and 0 otherwise. These are maximum lengths for a balanced tree, with the specified three header bytes.

| Format | Opening bytes | K = 8, e = 0 | K = 8, e = 1 |
|---|---:|---:|---:|
| Original | $3+16+16+16+16(h+e)$ | 99 | 115 |
| Address carries tag, honest targets | $3+16+16+16(h+e)$ | 83 | 99 |
| 32-byte nodes, per-opening hiding | $3+16+16+32(h+e)$ | 131 | 163 |
| 32-byte nodes, 21-byte blinds | $3+16+21+32(h+e)$ | 136 | 168 |

The last row covers an extra privacy concern. Without an address-specific domain, many disclosed sibling hashes for the **same** later-known pair and slot permit testing one blind guess against all of them. A 21-byte blind covers up to $2^{40}$ such targets. Alternatively supply a unique public context outside the opening. The 131/163 figures assume per-opening hiding or such context. For 128-bit aggregate hiding with no context I would use **136/168**. The extra five blind bytes can come from an independently tagged PRF call. If no value may exceed 16 bytes even by concatenation, I cannot justify standard 128-bit collision binding for this Merkle construction.

### Other ways to count the opening

* **Dropping the salt.** Leaving an untagged 16-byte tree loses the target isolation above. A public salt alone never hides a known candidate pair. A blind derived only from the public pair, address and slot is testable later. Revealing a parent seed that generates all blinds also exposes the closed leaves. A field that was independently secret for each leaf at commitment time can serve twice. Q5 discusses a conditional example.
* **Flat set.** Hash the canonical list of K blinded leaf digests and send the other $K-1$ digests. With 16-byte tagged nodes this costs $35+16(K-1)=147$ bytes before the extra branch. A simple XOR accumulator with an unconstrained residual has no binding, since the residual can offset any opening. Algebraic vector commitments such as [*Vector Commitments and Their Applications*](https://eprint.iacr.org/2011/495) use additional assumptions. Their constant number of group elements gives no hash-only byte bound here.
* **Unbalanced tree.** A chosen slot at depth $d_j$ costs $35+16d_j$ in the honest format. A favorite of eight can cost 51 bytes at depth one, at the expense of the others. Kraft's inequality gives maximum depth at least $\lceil\log_2 K\rceil$ and uniform average at least $\log_2 K$. With one extra type and equal priority for anchors, split one of eight bottom slots into two. Seven anchors cost 83 and one costs 99, averaging **85** under uniform anchor use. The other type now has depth four. This requires permission to change the top-level type layout. Depth or slot frequencies can themselves leak selection information.
* **Lower bound.** The depth argument applies to binary sibling paths. [*Merkle Trees Minimize Verifier Complexity in the ROM*](https://arxiv.org/abs/2611.33508) gives a verifier-query lower bound under its model. It does not establish an exact opening-byte minimum. Without a verifier-work limit one can even omit a few path bits and enumerate them, charging all verification queries to the security bound. I know no general lower bound making 83 bytes optimal.

## Q3. Marginal cost of one more VOLE-in-the-Head statement

**Best size I can justify.** Keep AES with feed-forward. It costs 704 bytes per additional statement today. My degree-14 circuit would cost 528 marginal bytes plus 385 once, if the proof supports it.  
**Confidence.** High for the v3 baseline. Medium for the circuit accounting. Low for claims of 128-bit many-input security for the smaller specialized functions.

### Count the shared secret once

Write $m$ for the number of statements, and $W=16+B+mw$, where $B$ is other shared witness material and $w$ is the marginal witness. At degree 7 the fixed part is $2,201+55\cdot 7=2,586$. For one AES statement this gives $2,586+11(16+64)=3,466$, matching [*FAEST v3: Algorithm Specifications*, Tables 3.1–3.2 and §7](https://faest.info/faest-spec-v3.0.pdf). The 4,346-byte example has $W=160$. It could include two AES statements and 16 other bytes in addition to the secret. Its composition is unspecified.

The degree is the **maximum over the whole proof**. The table gives $55(d-7)$ assuming G sets that maximum. Negative entries become zero if another constraint still needs degree 7. These are feasible encodings or estimates under the question's formula. There is no single best degree independently of $m$, the allowed constraint count and the rest of the circuit.

| Candidate and input convention | d | Extra shared B | w per pair | 11w bytes | Change in degree bytes |
|---|---:|---:|---:|---:|---:|
| $E_x(R)\oplus R$, AES-128, v3 | 7 | 0 | 64 | 704 | 0 |
| Same AES, three-round blocks, my estimate | 14 | 0 | 48 | 528 | +385 |
| Rain-3-128, key R, plaintext x | 2 | 0 | 32 | 352 | −275 |
| Rain-4-128, same convention | 2 | 0 | 48 | 528 | −275 |
| AIM-I, IV x, input R, my exact-relation encoding | 5 | 64 | 0 | 0 | −110 |
| AIM2-I, same convention, my encoding | 3 | 64 | 0 | 0 | −220 |
| LowMC, 128/128, one S-box, 192 rounds, direct | 2 | 0 | 72 | 792 | −275 |
| Same LowMC, if output equations have rank 128 | 2 | 0 | 56 | 616 | −275 |
| MiMC-like, 46 seventh-power rounds, direct | 3 | 0 | 720 | 7,920 | −220 |

**Where the numbers come from**

* **AES.** The AES key x is public, so the verifier computes its schedule. Divide the ten rounds into five two-round blocks. Each side can be evaluated to the middle with degree 7, since byte inversion with zero fixed is $z^{254}$, a product of seven Frobenius powers. Four intermediate states cost $4\cdot 16$. My alternative uses blocks of lengths 3, 3, 2, 2. In a three-round block compute forward and backward one round. Undo the middle affine layers to isolate inversion inputs $a,b$, each of Boolean degree at most 7. Check $a^2b=a$ and $ab^2=b$. These also force zero to map to zero. Squaring **field coordinates over Boolean variables** is linear, so products have degree at most 14. Three boundaries cost $3\cdot 16$. Total change is $385-176m$, breaking even between two and three pairs. This needs a new proof instantiation, degree-dependent soundness analysis, and timing measurements. It is not a v3 parameter set.
* **Rain.** The endpoints are public or affine in R. Commit $r-1$ internal 128-bit states. The same two quadratic equations handle the zero case. This matches the witness lengths of 384 and 512 bits **including R** in [*One Tree to Rule Them All: Optimizing GGM Trees and OWFs for Post-Quantum Signatures*, §5.1](https://opencryptology.org/2024/490). A Davies–Meyer orientation with **public key x** would instead need a separate security argument.
* **AIM and AIM2.** The two initial field powers depend on R and fixed constants, independently of the IV. Commit both once. For $v=u^{2^e-1}$, check $uv=u^{2^e}$ and $uz=v$ with an auxiliary field element $z$ to handle zero exactly. Swap u and v for inverse powers. This gives $4\cdot 16=64$ shared bytes, a sufficient count. The public IV selects an affine layer. Its output raised to $2^5-1$ or $2^3-1$ has degree 5 or 3, then XOR R. No per-IV secret wire needs committing in this encoding. **Zero marginal witness does not imply a suitable PRF.** The repeated evaluations share all of those nonlinear secret intermediates.
* **LowMC.** Three quadratic output bits per S-box give $192\cdot 3/8=72$ bytes. With the AND outputs treated as formal variables, the final state is affine in these variables, the key and plaintext. Eliminate $\rho$ pivots using the public output and substitute back in the quadratic checks. This gives $\lceil(576-\rho)/8\rceil$ bytes. The 56-byte row assumes full rank. I did not verify a specific matrix. The 208-round variant gives $(624-128)/8=62$ bytes at full rank. These are my encodings, not published FAEST measurements.
* **MiMC-like.** Cubing is not a permutation of $\mathbb F_{2^{128}}$, since 3 divides $2^{128}-1$. Seven is coprime to that order. The illustrative choice $\lceil128/\log_2 7\rceil=46$ only counts ordinary degree growth. Each $z^7=z z^2 z^4$ is cubic in bits. Storing 45 internal words costs $45\cdot 16$. Even grouping two rounds at degree at most 9 gives $22\cdot 16=352$ witness bytes, or 3,872 proof bytes with +110 fixed. Neither choice is a security recommendation.

### What the literature supports for up to $2^{20}$ inputs

I distinguish the best results I could verify from an assertion that no better attack exists. The three experiments are different. In particular (iii) gives away R, so ordinary secret-key PRF security alone does not establish it. I take (iii) to mean a random R and a specified x, with classical work counted across oracle calls.

| Family | Evidence and applicable limits |
|---|---|
| AES with feed-forward | In the **ideal-cipher** model each distinct x selects an independent permutation. The output at hidden R is uniform. In a lazy sampling argument, an external cipher query can guess the hidden input or its corresponding hidden output, giving order $q/2^{128}$ advantage for $q$ cipher queries, even with chosen distinct x. A guess for R can be checked against a second pair. Given R and fixed x, a fresh distinct input matches the specified feed-forward output with probability about $1/(2^{128}-1)$. A second preimage need not exist. Generic search is on the $2^{128}$ scale. See [*A Graduate Course in Applied Cryptography*, §8.7.3](https://crypto.stanford.edu/~dabo/cryptobook/BonehShoup_0_4.pdf). The SHA random-oracle assumption does not make real AES an ideal cipher. I found no concrete full-AES result settling all three experiments for $2^{20}$ public keys. |
| Rain-3 and Rain-4 | [*Shorter Signatures Based on Tailor-Made Minimalist Symmetric-Key Crypto*](https://opencryptology.org/2021/692) explicitly targets **one pair per key**. [*Algebraic Attacks on Round-Reduced Rain*](https://eprint.iacr.org/2023/1397) treats reduced rounds, including roughly $2^{120.3}$ encryptions for two rounds at 128 bits. I could not verify a best full 3/4-round bound for the requested many-pair model. I would not extrapolate the single-pair analysis. |
| AIM-I | [*Efficacy and Mitigation of the Cryptanalysis on AIM*](https://csrc.nist.gov/csrc/media/Presentations/2024/efficacy-and-mitigation-of-cryptanalysis-on-aim/images-media/kim-efficacy-migitation-pqc2024.pdf) reports fast exhaustive search at $2^{136.2}$ **bit operations**, versus $2^{146.3}$ for the authors' direct search and $2^{143}$ for their AES benchmark. This is single-instance evidence. I found no qualifying many-IV PRF claim. |
| AIM2-I | [*AIMer Specification v2.1*, §§3 and 6.3](https://aimer-signature.org/docs/AIMer-specification-v2.1.pdf) considers random public keys, including distinct users with independent secrets. The authors exclude repeated evaluations of an instance from their algebraic analysis. I found no best bound for one R across chosen or random IVs. |
| LowMC | [*Mobile Private Contact Discovery at Scale*, Table 2](https://www.usenix.org/system/files/sec19-kales.pdf) selects the 192- and 208-round variants for data limits $2^{32}$ and $2^{64}$. Both cover the count numerically. These are design estimates, with no verified key-second-preimage bound here. [*Cryptanalysis of Full LowMC and LowMC-M*](https://eprint.iacr.org/2020/1034) concerns other parameter sets too. I could not verify a best attack on these exact matrices at $2^{20}$. |
| MiMC-like | [*MiMC: Efficient Encryption and Cryptographic Hashing with Minimal Multiplicative Complexity*](https://eprint.iacr.org/2016/492) and [*Improved Interpolation Attacks on Cryptographic Primitives of Low Algebraic Degree*](https://opencryptology.org/2019/812) do not validate the proposed 128-bit variant. The latter reports $2^{65.5}$ time and $2^{60.2}$ data for 38 rounds of MiMC-129/129, well outside this data budget and a different map. Best result here unknown. |

There is a common quantitative caveat for **every** proposal of the form $E_R(x)$. A permutation never repeats an output on distinct inputs. Independent uniform strings repeat with probability about $\binom{2^{20}}2/2^{128}\approx2^{-89}$. This is a distinguishing advantage at that data limit, not an 89-bit key search. It matters if (ii) demands a strict advantage bound. My choice is the original AES orientation. I would test the 528-byte circuit before changing the primitive.

## Q4. Few-time stateless hash-based signatures

**Best size I can justify.** With a compact root and the work choices below, 112, 1,314, 1,856, 2,016, 2,144 and 2,560 bytes for r = 1, 2, 4, 8, 16 and 64.  
**Confidence.** High for the counting formulas, medium for these parameter choices. I do not know a global minimum or the CUTS+C four- and eight-use exponents.

### What the numbers measure

Use a fresh unpredictable message randomizer for each signing request, including adversarially chosen messages. Hash the complete message with it and the key context. For grinding in my variants, draw fresh 16-byte trial strings and transmit only the successful one. CUTS+C below uses its published randomizer plus counter. A selector needing more than 128 bits uses multiple independent tagged blocks on the same full input and unbiased sampling. Do not first truncate the public message to 128 bits. All tree and chain operations have unique position domains.

In the tables, 128 means the hash-capped exponent reaches the target. I report the negative log base two of the per-trial **coverage** probability, capped at 128 for the hash terms. Coverage means that a fresh message selects only values already derivable from disclosed secrets. For a bound of $p_b$ after b requests the coverage contribution is at most about $(q+1)p_b$ for q oracle trials, plus separate hash-target, PRF and randomization terms. A lower bound on bits can fall even when the true security falls less. It is not an exact forgery time or a worst-case guarantee for each random transcript.

For comparability I chose roughly a million expected selector trials at most ($2^{20}$), up to $2^{23}$ leaves for the subset trees, and a 16-byte root. These permit expensive signing. Public fixed parameters and public key identifiers are excluded. There is no persistent index or mutable state.

| r | Scheme and parameters | Bytes | Bits at r | At 2r | At 4r | Mean trials |
|---:|---|---:|---:|---:|---:|---:|
| 1 | Q1, 6 chains, $w=2^{22}, S=12,582,909$ | 112 | 128 | ≈24.58 | ≈21.39 | 476,625 |
| 2 | CUTS+C, $h=15,w=5,L=81,S=162$, 335 selector bits, 16 counter bits | 1,314 | 128 | unknown | unknown | about $2^{9.5}$ |
| 2 | PORS+FP comparison, $(t,k,m)=(262925,9,97)$ | 1,712 | 128 | ≥117.08 | ≥107.26 | 1,047,858 |
| 4 | PORS+FP, $(7963264,7,108)$ | 1,856 | 128 | ≥120.38 | ≥113.09 | 917,206 |
| 8 | PORS+FP, $(3962086,8,117)$ | 2,016 | 128 | ≥119.66 | ≥111.50 | 704,792 |
| 16 | PORS+FP, $(8157854,8,125)$ | 2,144 | 128 | ≥119.83 | ≥111.75 | 816,774 |
| 64 | PORS+FP, $(4532059,10,149)$ | 2,560 | 128 | ≥117.94 | ≥107.92 | 1,030,707 |

**One use.** My six-chain example costs $6\cdot 16+16=112$ bytes and about 25.2 million chain hashes for key generation. For the reuse estimates I sampled 30,000 independent groups of four uniform accepted vectors. If $a_i$ is the smallest exposed digit on chain i after b signatures, the number of reachable vectors is

$$
 F_b=[z^{S-\sum a_i}]\prod_i P_{w-a_i}(z).
$$

Each vector has one 128-bit selector. I estimated $128-\log_2(\operatorname{mean} F_b)$, with approximate sampling standard errors 0.012 and 0.005 bits. These are **my Monte Carlo estimates**, not bounds. They assume independent randomized signing. The one-use value follows exactly from $F_1=1$. For reproducibility, I used Python’s Random with seed 661, first sampling the seven-chain case ($w=2^{19}$, $S=1,835,004$) for 30,000 groups, then the six-chain case. I drew the first $L-1$ digits with getrandbits and rejected the draw whenever the last digit needed to reach S fell outside the radix.

**Two uses.** [*CUTS: Chained Uniform-sum Tree Signatures*, Tables 1 and 4, Corollary 5.26 and §7.2](https://opencryptology.org/2026/2455.pdf) gives a two-use lower bound of 119.7 coverage bits plus 9.5 grinding bits, rounded down separately. Thus $119.7+9.5=129.2$ before the hash cap. The signature is $81\cdot 16+16+2=1,314$ bytes. Verification takes $(81-1)(2\cdot 5-1)-162=558$ tree calls. The paper leaves useful coverage bounds beyond two uses open. At four and eight uses the checked grinding condition alone still contributes at least 9.5 bits because the conditional coverage probability cannot exceed one. That gives no useful assurance of 128-bit security. Its non-grinding alternative costs $88\cdot 16+16=1,424$ bytes. I would use the PORS row for a quantified overrun margin.

### PORS+FP calculation

Following [*Shorter Hash-Based Signatures Using Forced Pruning*, §4](https://opencryptology.org/2025/2069/versions/20260911T112858Z.pdf), choose k **distinct** leaves uniformly among t. Accept only if the shared authentication path needs at most m sibling nodes. Send k secrets and up to m siblings, padding to $16(1+k+m)$ bytes if a fixed length is wanted. At most bk distinct secrets are known after b signatures. Even if every covered subset passes the path limit,

$$
 p_b\le\frac{\binom{\min(t,bk)}k}{\binom tk},\qquad
 B_b=\min\left(128,\log_2\binom tk-\log_2\binom{\min(t,bk)}k\right).
$$

The bound applies to each union of revealed leaves. It already counts a fresh **unconditional** selector query. Adding the grinding exponent again would overstate security. For r = 64, $\binom{4532059}{10}\ge2^{128}\binom{640}{10}$. Replacing 640 with 1,280 or 2,560 gives 117.9489 or 107.9234 bits. The size is $16(1+10+149)=2,560$. The numeric lower bounds in the table are rounded down.

These are my computed parameters. For each k from 5 through 14 I took the smallest t satisfying the inequality at r, discarded t above $2^{23}$, then chose the smallest m meeting the trial budget for a left-filled tree. This search does not exhaust t, tree shapes or other schemes. To reproduce it, let $F(t,k,j)$ count subsets needing j siblings. An empty selection or a single selected leaf of a one-leaf tree needs zero. At an internal node split k between the children, multiply the two counts and sum over splits. Add one to the two child path lengths exactly when one child is empty and the other is selected. For $a=2^{\lceil\log_2 t\rceil-1}$, the left child has $\min(a,t-a/2)$ leaves for $t>1$. I checked $\sum_j F(t,k,j)=\binom tk$. The mean is $\binom tk/\sum_{j\le m} F(t,k,j)$ uniform subset draws, excluding any internal sampling retries.

### FORS, FORS+C and the public-key tradeoff

For k equal trees of height a, each signature costs $16[1+k(a+1)]$. With g additional checked zero bits, the coverage exponent is at least $g+k(a-\log_2 b)$ for $b\le 2^a$, capped at 128. For independent uniform signatures the exact average coverage probability is $2^{-g}[1-(1-2^{-a})^b]^k$. The bound uses at most b distinct leaves per tree. A doubling costs at most k bits before capping. See [*The SPHINCS+ Signature Framework*](https://eprint.iacr.org/2019/1086) and [*SPHINCS+C*](https://eprint.iacr.org/2022/778). My FORS+C variant replaces a height-20 final tree with 20 checked bits, using the randomizer for grinding. A separate counter would increase the size.

| r | Plain FORS (k,a) | Bytes | Bits r / 2r / 4r | FORS+C (k,a,g) | Bytes | Bits r / 2r / 4r |
|---:|---|---:|---|---|---:|---|
| 1 | 8,16 | 2,192 | 128 / 120 / 112 | 6,18,20 | 1,840 | 128 / 122 / 116 |
| 2 | 8,17 | 2,320 | 128 / 120 / 112 | 6,19,20 | 1,936 | 128 / 122 / 116 |
| 4 | 8,18 | 2,448 | 128 / 120 / 112 | 6,20,20 | 2,032 | 128 / 122 / 116 |
| 8 | 8,19 | 2,576 | 128 / 120 / 112 | 7,19,20 | 2,256 | 128 / 125 / 118 |
| 16 | 8,20 | 2,704 | 128 / 120 / 112 | 7,20,20 | 2,368 | 128 / 125 / 118 |
| 64 | 10,19 | 3,216 | 128 / 120 / 110 | 8,20,20 | 2,704 | 128 / 124 / 116 |

These are lower bounds on coverage bits. For example, at 64 uses the plain row starts at $10(19-6)=130$, then 120 and 110. Mixed tree heights can remove rounding slack. Four trees of height 19 and four of height 20 give $20+4\cdot 19+4\cdot 20-8\cdot 6=128$ bits in 2,640 bytes.

**If the verifier can store a large authenticated public key**, a HORS-style construction removes the paths entirely. See [*Better than BiBa: Short One-time Signatures with Fast Signing*](https://www.cs.bu.edu/~reyzin/papers/one-time-sigs.pdf). My variant gives the verifier all $2^{23}$ individually tagged 16-byte leaf images, **128 MiB per key**, and requires 20 independent zero bits plus a uniform distinct subset. Add 20 to the uncapped PORS bound and send $16(k+1)$ bytes. These figures show why “bytes sent” needs a public-key assumption.

| r | k | Bytes | Coverage bits r / 2r / 4r, capped and rounded down |
|---:|---:|---:|---|
| 1 | 5 | 96 | 128 / 120 / 114 |
| 2 | 6 | 112 | 128 / 128 / 124 |
| 4 | 6 | 112 | 128 / 124 / 118 |
| 8 | 7 | 128 | 128 / 128 / 126 |
| 16 | 7 | 128 | 128 / 126 / 119 |
| 64 | 8 | 144 | 128 / 124 / 116 |

This public key cannot be recovered from the viewer's 16-byte anchor root. Giving only the root reinstates the authentication problem. More generally, allowing near-$2^{128}$ signing work permits nearly all security to come from a public search puzzle. That is why a numerical global minimum without work bounds would be misleading.

## Q5. Other savings in the spend and proof

**Best size I can justify.** A 357-byte first spend keeps the original opening at 7,034 chain calls. A 341-byte variant assumes Q2's tagged address. A 4,234-byte proof trades 112 bytes for about 20.5 times as many challenge trials.  
**Confidence.** High for the byte differences. Medium for the grinding estimates. Low for untested protocol combinations.

### Spend

The following are alternatives measured from **663 bytes**. Each keeps the two index bytes and first XMSS sibling unless stated otherwise. The first three use the published WOTS+C parameter tradeoff in [*Hash-based Signature Schemes for Bitcoin*](https://opencryptology.org/2025/2203). My combined totals are not benchmark results.

| Change | Arithmetic | Save | Total | Main cost |
|---|---|---:|---:|---|
| Radix 256, existing fields | $16(32-16)$ | 256 | 407 | 2,040 chain calls |
| Radix 1,024, existing fields | $16(32-13)$ | 304 | 359 | 7,034 chain calls, need a counter-exhaustion policy |
| Radix 1,024, randomizer as trial | $304+2$ | 306 | 357 | About 2,606 randomized message hashes |
| Previous row plus Q2 public tag | $306+16$ | 322 | 341 | New address semantics, honest-target binding |
| 12 chains with 8 forced bits, public tag | $663-(208+2+16+99)$ | 338 | 325 | About 665,466 randomized message hashes |
| Six-chain unranking, public tag | $663-(112+2+16+99)$ | 434 | 229 | 12,582,909 chain calls |

The 357-byte case preserves whatever binding the original opening provides. If standard malicious-creator binding and aggregate hiding are required, use the 168-byte row instead. The corresponding 13-chain spend is $224+2+16+168=410$ bytes. All figures add 16 bytes for each additional level on the unbalanced path. High verification work is a material constraint for a blockchain verifier.

**Independent or conditional ideas**

* For the original radix, using a fresh trial string instead of the counter alone saves **2 bytes**, yielding 661. This is my encoding change. It can require rehashing a long message. It does not remove the need for unpredictable message randomization.
* If the first XMSS leaf and its tree are uniquely implied by the spend type, an implicit index saves up to **2 bytes**. If an anchor really can never be used again, committing to the WOTS key directly saves **16 more** by deleting the first authentication sibling. This removes the later-signature path. No saving is justified if that path is needed for recovery.
* With Q2's new tree layout, moving the second leaf type to depth four saves **16 bytes on seven of eight** openings, or 14 on average under uniform use. It saves zero on the longest path. Do not remove the extra sibling while still claiming to authenticate an independent second type.
* A possible **16-byte** saving is to preassign each leaf's secret blind as its WOTS message randomizer and retain a separate counter. This is speculative. It requires the value to be unpredictable until the message is fixed, separate oracle domains, a way to handle counter exhaustion, and a proof covering early disclosure and retries. The viewer knows C and may therefore know every such randomizer in advance. I would not use this if the viewer can choose messages. It cannot be combined with repeatedly drawing that same precommitted blind. A blind derived from the later-public anchor pair fails Q2.
* Revealing a seed or root a second time makes spends linkable regardless of WOTS index. The unbalanced XMSS tree can authorize further signatures, but it does not restore privacy. No byte saving here assumes repeated use of an anchor across addresses.

### Proof

The exact split under the supplied formula is

$$
 4,346=11\cdot 160+2,586=1,760+586+2,000,\qquad
 2,000=103\cdot 16+11\cdot 32.
$$

The 103 sibling seeds and 11 two-block commitments match [*FAEST v3: Algorithm Specifications*, Table 3.2 and Figs. 5.2–5.4](https://faest.info/faest-spec-v3.0.pdf). The 586 remaining bytes equal $10\cdot 39+64+6\cdot 16+16+16+4$ for mask corrections, VOLE response, degree-7 proof response, challenge, IV input and counter. [*One Tree to Rule Them All*](https://opencryptology.org/2024/490) already supplies the shared tree and rejection-sampling technique. Its historical improvement saves **zero additional bytes** if simply applied again. The same applies to the v3 masking and AES changes.

**Published mechanism, my parameter estimates.** Keep 11 repetitions, 7 challenge suffix bits and the same commitment widths. Lower the accepted number T of boundary seeds. A fixed-length proof saves exactly $16(103-T)$ bytes. For a valid suffix the 121 remaining bits give eleven uniform 11-bit indices. Let $p_T$ be the chance their boundary fits. The average number of challenge trials is $128/p_T$.

| T | Bytes saved | New proof | Fits per 300,000 valid suffixes | Estimated challenge trials |
|---:|---:|---:|---:|---:|
| 103 | 0 | 4,346 | 10,417 | 3,686 |
| 100 | 48 | 4,298 | 3,206 | 11,978 |
| 98 | 80 | 4,266 | 1,348 | 28,487 |
| 96 | 112 | 4,234 | 508 | 75,591 |
| 93 | 160 | 4,186 | 124 | 309,677 |
| 91 | 192 | 4,154 | 40 | 960,000 |

These are my Monte Carlo estimates using Python's Random with seed 4346. I used the specification's heap with $L=11\cdot 2048$, zero-based leaves $L-1+11j+i$, marked each hidden leaf and its ancestors, and counted $\#\text{marked}-2\cdot 11+1$ boundary seeds. The last row has about 16% relative sampling error. Challenge trials are not full proof regenerations. A smaller threshold changes the abort distribution. Recheck completeness, counter handling and the concrete security bound before adopting it. **T = 96** costs about 20.5 times the baseline challenge trials. It is an example, not an optimum.

**Other possibilities, separate from the published byte counts**

* In a variable-length transport, omit the deterministic zero padding in the opening. The challenge determines the true boundary length. Restore and validate the canonical v3 encoding before verification. At T = 103 my sample saves **31.7 bytes on average**, zero guaranteed, before any new framing. At T = 96 it saves about **25.3 more** on average. This changes transport and can expose a variable length.
* Share a repeated 16-byte secret once in a joint proof. Each eliminated copy saves $11\cdot 16=176$ bytes. If W already includes R only once, the saving is **zero**. Batching otherwise independent wallet disclosures can itself link them.
* Under Q3's proposed degree-14 AES circuit, save $176m-385$ bytes overall. At two AES evaluations the proof **grows by 33**. At three it shrinks by 143. The given 160-byte witness cannot contain three full 64-byte copies. I would not credit this saving to the 4,346-byte example.
* [*Shorter VOLE-in-the-Head-based Signatures from Vector Semi-Commitment*](https://opencryptology.org/2025/1077) changes the commitment protocol and compares against v2. I found no justified net byte reduction for this v3 circuit. Halving each 32-byte leaf commitment would arithmetically save 176 bytes, but truncation alone supplies no corresponding binding proof. I count **zero** established savings there.

For a first experiment I would measure the 357-byte spend and the T = 100 proof independently. Those isolate the two dominant costs, chain verification and challenge grinding, without depending on a new symmetric primitive.
