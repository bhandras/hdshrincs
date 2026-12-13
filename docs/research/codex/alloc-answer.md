# Single-use token allocation

**The smallest k depends on how much of the workload is visible.** Across all three pool sizes, the mean target takes **6** choices for immediate spends or a 1% window, **5** for a 10% window, and **3** for a known N-item batch. With a 50% window it takes **3 under FIFO** and **4 under uniform random requests**. If restricted to the original choices {1, 2, 3, 4, 8, N}, use **8** wherever 5 or 6 is needed.

[Recommendations](#recommendations) · [Experiment](#experiment-and-conventions) · [Analysis](#why-these-numbers-arise) · [Groups](#grouped-spends) · [Reproduction](#reproduction-and-checks) · [Full tables](#fallback-tables) · [256](#pool-of-256) · [1024](#pool-of-1024) · [4096](#pool-of-4096)

## Recommendations

I require **mean utilization ≥ 80% and mean cumulative fallbacks ≤ 5% at the same spend count**. For individual spends, $u=\alpha(1-F)$. For example, at N = 4096 and k = 5, A has only 4.76% fallbacks at load 0.8, but has used just 76.2% of the pool. By the time mean utilization reaches 80%, fallbacks have risen to 6.28%. With 5% fallbacks it takes load 0.8421 to reach the target.

I scanned every spend count, then chose the smallest k with a qualifying count. Among policies passing at that k the table shows the lowest measured F at their respective first qualifying counts. Small differences can be sampling noise. Each cell gives **k and policy · load · cumulative fallbacks**. A picks randomly, B picks the least-contended token, C maintains a maximum matching and D is the offline bound. The last column restricts k to the original list, ordered by N.

| Pattern | 256 | 1024 | 4096 | Listed k only |
| --- | ---: | ---: | ---: | ---: |
| Immediate | 6A · 0.8359 · 4.11% | 6A · 0.8350 · 4.16% | 6A · 0.8350 · 4.18% | 8 / 8 / 8 |
| FIFO 1% | 6C · 0.8359 · 3.97% | 6B · 0.8330 · 3.94% | 6B · 0.8330 · 3.96% | 8 / 8 / 8 |
| FIFO 10% | 5C · 0.8320 · 3.76% | 5C · 0.8330 · 3.91% | 5C · 0.8323 · 3.87% | 8 / 8 / 8 |
| FIFO 50% | 3C · 0.8164 · 1.67% | 3C · 0.8125 · 1.50% | 3C · 0.8118 · 1.44% | 3 / 3 / 3 |
| Random 1% | 6C · 0.8359 · 3.97% | 6B · 0.8330 · 3.95% | 6B · 0.8333 · 3.97% | 8 / 8 / 8 |
| Random 10% | 5C · 0.8359 · 4.16% | 5C · 0.8359 · 4.28% | 5C · 0.8359 · 4.29% | 8 / 8 / 8 |
| Random 50% | 4B · 0.8398 · 4.66% | 4B · 0.8398 · 4.69% | 4B · 0.8396 · 4.71% | 4 / 4 / 4 |
| All N | 3C · 0.8281 · 3.06% | 3C · 0.8262 · 3.11% | 3C · 0.8259 · 3.12% | 3 / 3 / 3 |
| All 9N/8 | 4B · 0.8203 · 2.31% | 4B · 0.8203 · 2.42% | 4B · 0.8201 · 2.44% | 4 / 4 / 4 |
| Offline | 3D · 0.8008 · 0.00% | 3D · 0.8008 · 0.00% | 3D · 0.8000 · 0.00% | 3 / 3 / 3 |

* **1% window.** A at k = 6 already passes. B and C give similar small improvements. There is little reason to maintain a matching here just to meet the mean target.
* **10% window.** Both B and C pass at k = 5. At N = 4096 even the better of the two at k = 4 misses about 7% when mean utilization first reaches 80%.
* **50% window.** At N = 4096 with FIFO and k = 3, C gives 1.44% versus B's 5.66%. With random requests and k = 4, B gives 4.71% versus C's 5.08%. Maximizing the current matching size does not optimize the next random prefix. FIFO favors C's preservation of previously matched items.
* **Known batch.** Use C at k = 3 for N items. Increasing the batch to 9N/8 changes which future items compete for tokens. At N = 4096, C at k = 3 then gives 6.48% at 80% use. The best tested minimum becomes k = 4 with B. Knowing the batch size matters.

### How often an individual run passes

These are **mean F at first reaching 80% use ± approximate 95% Monte Carlo half-width, in percentage points · percentage of trials that met both limits at some point**. Each row uses the selection above. All selected runs reached 80%. The interval is 1.96 sample standard errors across trials at their own stopping times. It estimates uncertainty in the mean. Individual runs vary more. A run can recover from an earlier crossing. The hit test allows this.

| Pattern | 256 | 1024 | 4096 |
| --- | ---: | ---: | ---: |
| Immediate | 4.06 ± 0.09 · 75.1% | 4.16 ± 0.04 · 88.0% | 4.18 ± 0.02 · 98.1% |
| FIFO 1% | 3.87 ± 0.09 · 78.8% | 3.95 ± 0.04 · 93.7% | 3.96 ± 0.02 · 99.9% |
| FIFO 10% | 3.71 ± 0.09 · 80.5% | 3.91 ± 0.05 · 93.2% | 3.87 ± 0.02 · 100.0% |
| FIFO 50% | 1.63 ± 0.07 · 98.0% | 1.52 ± 0.04 · 100.0% | 1.44 ± 0.02 · 100.0% |
| Random 1% | 3.88 ± 0.09 · 76.9% | 3.96 ± 0.04 · 93.5% | 3.96 ± 0.02 · 99.5% |
| Random 10% | 4.10 ± 0.09 · 74.0% | 4.29 ± 0.05 · 84.8% | 4.29 ± 0.02 · 96.7% |
| Random 50% | 4.64 ± 0.10 · 60.8% | 4.70 ± 0.05 · 67.0% | 4.71 ± 0.02 · 78.4% |
| All N | 3.03 ± 0.08 · 94.4% | 3.12 ± 0.04 · 99.8% | 3.11 ± 0.02 · 100.0% |
| All 9N/8 | 2.27 ± 0.06 · 99.4% | 2.42 ± 0.03 · 100.0% | 2.44 ± 0.02 · 100.0% |
| Offline | 0.00 ± 0.00 · 100.0% | 0.00 ± 0.00 · 100.0% | 0.00 ± 0.00 · 100.0% |

The mean target gives no per-run guarantee. For example, 4B with random requests and a 50% window passed in only 60.8% of N = 256 trials. Even a measured 100% is finite-sample evidence. For an absolute guarantee under arbitrary draws, all items could have the same k-set. At least ⌈0.8N⌉ choices are then necessary, and that many suffice because every item has a free candidate until that many successes.

## Experiment and conventions

* Each funded item has an independent uniformly sampled k-subset without replacement within the item. Funding and request selection are independent of these sets. Unfunded items have no effect. This is a random workload. Adversarial ordering or selecting funded items by their token sets could change the results.
* **Immediate** has W = 1. **FIFO** spends the oldest of W and refills with one new independent item. **Random** chooses uniformly among W and refills the same way. All rolling windows start full, without draining at the measurement horizon. The actual widths for 1%, 10%, 50% are (3, 26, 128), (10, 102, 512), (41, 410, 2048) in ascending N.
* **All N** funds N items before any spend and requests them in a random permutation. **All 9N/8** repeats with a larger fixed batch so even the 10% crossing is observed. These are separate workloads. The controller never sees future request order. For a batch ending exactly at each checkpoint, use the separate batch-end B table, the A curve and the D curve for C. A batch that stops at one checkpoint cannot define a first crossing along a different batch.
* **A** is uniform unused, **B** least-contended, **C** maximum matching, **D** offline optimum for the prefix. D may rearrange assignments to evaluate the bound. The online policies never change a spent token. To pair comparisons, each trial uses the same item sets in request order for every workload. Independent scheduling maps them to funding slots. The algorithms only access items as funded. Random order within a sampled set supplies the tie breaker.
* All rolling and reference curves run to $9N/8$. No pool can serve more than N individual requests, so all three limits must have been crossed by then. The all-N batch stops at 1. For that batch a dash means **no crossing through 1**. A and D are shown once on their longer horizon. Ignore crossings after 1 when using them for the shorter batch.

## Why these numbers arise

### A and the two endpoints

Let $m$ count requests, $S_m$ count tokens consumed, $u=S_m/N$ and $\alpha=m/N$. For individual requests $F_m=1-S_m/m$. The next-request probability and the fraction so far can differ sharply.

* **One choice.** Every policy consumes the first occurrence of each token. $E[S_m]=N[1-(1-1/N)^m]$, so the limiting fraction is $1-(1-e^{-\alpha})/\alpha$.
* **Universal choice.** Every policy consumes exactly $\min(m,N)$ tokens. $F_m=\max(0,1-N/m)$. The first strict crossing of fraction $p$ is at $m=\lfloor N/(1-p)\rfloor+1$.
* **A for any window, or any online rule at W = 1 with fresh independent sets.** Conditional on $s$ used tokens, the exact next fallback probability is $p_s=\binom{s}{k}/\binom{N}{k}$. The state stays at $s$ with that probability and otherwise advances to $s+1$. The order of requests must be independent of token sets for this argument.

For fixed k as N grows, $p_s\to u^k$. Thus $du/d\alpha=1-u^k$ from $u(0)=0$. Invert the following strictly increasing function to get the cumulative fraction.

$$
\alpha(u)=\int_0^u\frac{dt}{1-t^k}
=\sum_{j\ge0}\frac{u^{kj+1}}{kj+1},
\qquad F(\alpha)=1-\frac{u(\alpha)}{\alpha}.
$$

For k = 2, $u=\tanh\alpha$. At $u=0.8$, the target requires $\alpha\le0.8/0.95=0.842105\ldots$. The series gives the following check. The last three columns are **exact finite-pool probabilities in percent** of meeting the fallback limit on the first spend reaching 80% use. The waiting times from state $s$ to $s+1$ are independent geometric variables with success probability $1-p_s$. For $h=\lceil0.8N\rceil$, convolve their failure counts through $s=h-1$ up to $\lfloor h/19\rfloor$ failures.

| k | α at u=.8 | F % limit | P 256 % | P 1024 % | P 4096 % |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 1.60944 | 50.293 | <0.001 | <0.001 | <0.001 |
| 2 | 1.09861 | 27.181 | <0.001 | <0.001 | <0.001 |
| 3 | 0.95046 | 15.830 | <0.001 | <0.001 | <0.001 |
| 4 | 0.88668 | 9.775 | 1.049 | <0.001 | <0.001 |
| 5 | 0.85386 | 6.308 | 25.223 | 7.764 | 0.135 |
| 6 | 0.83514 | 4.208 | 73.774 | 87.893 | 98.459 |
| 7 | 0.82372 | 2.879 | 95.679 | 99.953 | >99.999 |
| 8 | 0.81641 | 2.010 | 99.576 | >99.999 | >99.999 |

### B and C with future requests hidden

B decrements the current item's counts before comparing unused candidates. It counts every other funded item containing that token. A random ordering within each set breaks ties. The remaining sets and used tokens become correlated. Substituting $u^k$ for the next fallback probability would discard the information B uses.

C processes funding events in arrival order. It finds a shortest augmenting path from each new item, exploring candidates in random order. Earlier reservations survive unless reassignment is needed to increase cardinality. One augmentation suffices since a single new item increases the optimum by at most one.

On a request, C consumes the reserved token. If the item is unmatched but has an unused candidate, that candidate must be reserved by another item. C transfers the reservation and immediately spends it. This keeps the matching maximum before deletion and never falls back voluntarily. Removing both ends of a matched edge leaves a maximum matching, since a larger remainder plus that edge would improve the old optimum. An unmatched item with no candidate can simply be removed. This implements reoptimization without solving from scratch. The code caches failed searches only when all reached owners are confined to already reserved or consumed tokens. Future arrivals add no tokens, and a spent reservation disappears with its token.

With no further arrivals C therefore achieves D's **total** for any spend order. Its prefixes can differ from D. For example, on four tokens let A₁ and A₂ each have {1,2} and A₃ and A₄ each have {1,3}. A maximum matching can reserve 1, 2 and 3 for A₁, A₂ and A₃. If the requests start A₁, A₃, A₄, C spends 1 and 3, then falls back. D can cover this prefix with 2, 1 and 3. Both serve three of the four in total. This is why the experiment specifies both batch size and matching tie rules.

### D and the cuckoo threshold

Treat each token as a vertex and each item as a hyperedge that can be oriented to one of its vertices. A feasible assignment uses each vertex at most once. Hall's condition says every subfamily needs at least as many neighboring tokens as items. D computes the maximum number assignable in each prefix. Any realized online assignment is feasible for that prefix, so D gives an **upper bound on successes and a lower bound on fallbacks**.

For k = 2, each connected component can serve exactly the smaller of its edge and vertex counts. A tree can orient away from its root. With a cycle, orient the cycle and then the attached trees to cover all vertices. Complex components with excess edges appear above load 1/2. For k ≥ 3 the sharp threshold coincides with the random k-XORSAT satisfiability threshold. See [Fountoulakis and Panagiotou, Sharp Load Thresholds for Cuckoo Hashing](https://arxiv.org/abs/0910.5147) and [Dietzfelbinger et al., Tight Thresholds for Cuckoo Hashing via XORSAT](https://arxiv.org/abs/0912.0287).

A large-N estimate of the whole D curve comes from peeling vertices of degree zero or one, assigning the forced edges as they disappear. In the remaining 2-core take the largest solution $q\in[0,1]$ of $q=1-e^{-x}$, $x=k\alpha q^{k-1}$. The limiting core edge and vertex counts per token are $e=\alpha q^k$ and $v=1-(1+x)e^{-x}$. The excess gives

$$
F_D(\alpha)\simeq \frac{\max(0,e-v)}{\alpha}.
$$

For k ≥ 3 this uses the asymptotic matching size in the core from [Frieze and Melsted, Maximum Matchings in Random Bipartite Graphs and the Space Utilization of Cuckoo Hash Tables](https://arxiv.org/abs/0910.5535). For k = 2 the same excess follows from the giant component. For k ≥ 3 solve $e=v$ on the positive branch. Core emergence alone does not force any misses.

| k | Perfect-assignment threshold | Limiting F(.8) | Limiting F(1) |
|---|---:|---:|---:|
| 2 | 0.500000 | 6.935% | 16.190% |
| 3 | 0.917935 | 0 | 6.076% |
| 4 | 0.976770 | 0 | 2.092% |
| 8 | 0.999660 | 0 | 0.0339% |

The threshold concerns whether **every** item fits with high probability. It differs from any fixed percentage crossing. At k = 2 even D already misses more than 5% at load 0.8 in the limit. The limiting excess fraction increases thereafter. At k = 3 a known batch ending near 0.8 is comfortably below threshold. A rolling window cannot undo earlier choices, so the static threshold alone gives no online guarantee.

## Grouped spends

For an independent group and $r$ unused tokens at request time, inclusion–exclusion gives the exact probability of at least one usable common token.

$$
P_{g,k}(r)=\sum_{j=1}^{\min(k,r)}(-1)^{j+1}\binom{r}{j}
\left(\frac{\binom{k}{j}}{\binom{N}{j}}\right)^g.
$$

Each specified set of j tokens must occur in every member. The expected number common and unused is $r(k/N)^g$. This upper bound is also a good approximation when intersections are rare. At a fixed free fraction the probability scales as $k^2/N$ for pairs and $k^4/N^3$ for fours at fixed k. If earlier allocation decisions used these groups' sets, conditioning only on r need no longer suffice.

I split N independent items in request order into N/g groups. Each group arrives immediately before service. It takes a uniformly random common unused token if possible. Otherwise its items use A sequentially, with individual fallbacks and no subgroup sharing. The baseline uses A on the same ordered items without sharing. Both runs start empty.

* **Fresh** and **20% free** are exact conditional probabilities with $r=N$ and $r=\mathrm{round}(N/5)$. **Shares** counts observed groups out of $1024N/g$. **Share** is their percentage over the full run.
* Each share saves $g-1$ tokens compared with g successful separate spends. **Gross** is that amount summed as a percentage of N. **Net** is the actual reduction in tokens used versus A, also as a percentage of N.
* **Avoided** is the drop in the individual fallback rate in percentage points. Gross = net + avoided in these units. Some saved tokens fund successes that would otherwise fall back.

| N | g | k | Fresh % | 20% free % | Shares | Share % | Gross % | Net % | Avoided pp |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 256 | 2 | 4 | 6.1403 | 1.2408 | 4190 | 3.1967 | 1.5984 | 0.78316 | 0.8152 |
| 256 | 2 | 8 | 22.709 | 4.8875 | 16745 | 12.775 | 6.3877 | 3.5572 | 2.8305 |
| 256 | 4 | 4 | 0.0015259 | 0.00030398 | 0 | 0 | 0 | 0 | 0 |
| 256 | 4 | 8 | 0.024412 | 0.0048637 | 10 | 0.015259 | 0.011444 | 0.0049591 | 0.006485 |
| 1024 | 2 | 4 | 1.5556 | 0.31253 | 4211 | 0.80318 | 0.40159 | 0.1873 | 0.21429 |
| 1024 | 2 | 8 | 6.1021 | 1.2453 | 16600 | 3.1662 | 1.5831 | 0.80471 | 0.77839 |
| 1024 | 4 | 4 | 2.3842e-05 | 4.773e-06 | 0 | 0 | 0 | 0 | 0 |
| 1024 | 4 | 8 | 0.00038147 | 7.6368e-05 | 0 | 0 | 0 | 0 | 0 |
| 4096 | 2 | 4 | 0.3902 | 0.078089 | 4262 | 0.20323 | 0.10161 | 0.044942 | 0.056672 |
| 4096 | 2 | 8 | 1.5532 | 0.31205 | 16752 | 0.7988 | 0.3994 | 0.19054 | 0.20885 |
| 4096 | 4 | 4 | 3.7253e-07 | 7.4488e-08 | 0 | 0 | 0 | 0 | 0 |
| 4096 | 4 | 8 | 5.9605e-06 | 1.1918e-06 | 0 | 0 | 0 | 0 | 0 |
| all | 2 | N | 100 | 100 | all | 100 | 50 | 50 | 0 |
| all | 4 | N | 100 | 100 | all | 100 | 75 | 75 | 0 |

At k = 8, pairs saved **3.56% of the pool net** for N = 256, falling to **0.19%** for N = 4096. Groups of four shared only ten times across the finite-k experiments, all at N = 256 and k = 8.

For the rare four-item cases a simulated zero can be uninformative. Even without simulating, the mean share probability over this workload lies between the average of $P_{g,k}(N-ig)$ over $i=0,\ldots,N/g-1$ and $P_{g,k}(N)$. Before group i at most ig tokens have been spent. Multiplying these bounds by $(g-1)/g$ bounds gross savings as a fraction of the pool.

| N | k | Mean share probability, g = 4 | Expected gross tokens saved per N items |
| --- | ---: | ---: | ---: |
| 256 | 4 | 7.75e-06 to 1.53e-05 | 0.00149 to 0.00293 |
| 256 | 8 | 0.000124 to 0.000244 | 0.0238 to 0.0469 |
| 1024 | 4 | 1.2e-07 to 2.38e-07 | 9.19e-05 to 0.000183 |
| 1024 | 8 | 1.91e-06 to 3.81e-06 | 0.00147 to 0.00293 |
| 4096 | 4 | 1.86e-09 to 3.73e-09 | 5.73e-06 to 1.14e-05 |
| 4096 | 8 | 2.98e-08 to 5.96e-08 | 9.16e-05 to 0.000183 |

For k = N every group shares until the Nth group consumes the last token. This serves gN items before exhaustion, saving 50% or 75% of tokens per item. Beyond that point entire groups fall back. At item load $\alpha$ on group boundaries the cumulative item fallback fraction is $\max(0,1-g/\alpha)$.

## Reproduction and checks

Run in this directory with Python 3 and the standard library. The measured simulation used CPython 3.13.13 and six workers. It took 192 seconds, including the small-instance checks.

```sh
python3 simulate.py
python3 report.py
```

The simulator writes the three compressed CSVs. The second command reads the default run and rebuilds this report. For a quick separate run use `python3 simulate.py --trials 10 --workers 2 --out quick`.

* **1,024 trials** per N and k from 1 through 8. The universal k = N rows are exact. Master seed 20261213. For zero-based trial b, set seed `s = ((20261213*10000 + N)*10 + k)*1000000 + b`. The two Python Random streams use `s` for sets and `-s-10**19` for schedules. The independent small-instance test seed is 217.
* [curves.csv.gz](curves.csv.gz) gives the cumulative fallback count summed over trials at **every** spend. Divide by trials × spends to recover F. Codes F and R give the request order, the number is window percent, and the final letter is policy. All and Long are fixed batches. End codes are separate B batches. A and D are reused across patterns. For k = 1 use A everywhere.
* [trials.csv.gz](trials.csv.gz) contains each trial's four checkpoint **counts**, first spend reaching 80% utilization, indicator of ever meeting both targets and the three first strict crossing spend numbers. Zero in a first-event column means unobserved by the horizon. [groups.csv.gz](groups.csv.gz) gives paired group counts by trial.
* Checks compare C after each arrival and spend, and D on each prefix, with exhaustive subset dynamic programming on 400 small random instances. At full size the simulator checks prefix dominance by D, equality of C and D at both fixed batch ends and grouped-token accounting. The report checks checkpoint sums against the trial file. A separate component-count check agreed with D at every prefix in 36 two-choice trials (trials 0–11 per N).

## Fallback tables

The first three numerical columns give **load α at the first strict crossing of the trial-mean cumulative fraction**. The next four give mean cumulative fallback **percent** at the nearest integer spend counts to 0.5N, 0.8N, 0.9N and N. The final column gives **median first-crossing loads across individual trials** in the same 1%, 5%, 10% order. It is the first load by which at least half the trials have crossed. A dash means the indicated crossing was not observed by the horizon, or fewer than half crossed for a median. A displayed zero means no observed misses at that point. Small positive percentages are flagged or rounded. The k = N row is exact.

Crossing the mean curve and taking a median of crossings answer different questions. One early miss in the first 99 spends immediately breaks 1% in that run, even if later successes bring it back below 1%. The simulation checks every spend before rounding loads to four decimals.

### Pool of 256

A and D apply to every pattern. Use A for every online policy at W = 1. The first and last rows cover every policy at k = 1 and k = N.

| Case | k | α at F >1% | α at F >5% | α at F >10% | F(.5) % | F(.8) % | F(.9) % | F(1) % | Median α, 1 / 5 / 10% |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All policies | 1 | 0.0273 | 0.1055 | 0.2188 | 21.171 | 31.149 | 33.995 | 36.787 | 0.0742 / 0.0742 / 0.1875 |
| A | 2 | 0.1836 | 0.4062 | 0.5898 | 7.457 | 16.919 | 20.306 | 23.862 | 0.2070 / 0.3867 / 0.5820 |
| A | 3 | 0.3555 | 0.6094 | 0.7891 | 2.854 | 10.394 | 13.730 | 17.594 | 0.3320 / 0.6016 / 0.7930 |
| A | 4 | 0.4844 | 0.7344 | 0.8984 | 1.165 | 6.811 | 10.006 | 13.916 | 0.4961 / 0.7383 / 0.9023 |
| A | 5 | 0.5820 | 0.8164 | 0.9648 | 0.471 | 4.639 | 7.650 | 11.556 | 0.5898 / 0.8203 / 0.9648 |
| A | 6 | 0.6562 | 0.8711 | 1.0039 | 0.211 | 3.277 | 5.938 | 9.866 | 0.6523 / 0.8711 / 1.0039 |
| A | 7 | 0.7148 | 0.9102 | 1.0352 | 0.072 | 2.261 | 4.685 | 8.551 | 0.7031 / 0.9102 / 1.0352 |
| A | 8 | 0.7539 | 0.9375 | 1.0547 | 0.035 | 1.646 | 3.784 | 7.578 | 0.7383 / 0.9336 / 1.0508 |
| D | 2 | 0.6172 | 0.7578 | 0.8711 | 0.116 | 6.871 | 11.292 | 16.166 | 0.6289 / 0.7539 / 0.8711 |
| D | 3 | 0.9297 | 0.9883 | 1.0586 | 0 | 0 | 0.129 | 5.976 | 0.9375 / 0.9883 / 1.0625 |
| D | 4 | 0.9883 | 1.0352 | 1.0977 | 0 | 0 | 0 | 2.012 | 0.9922 / 1.0391 / 1.1016 |
| D | 5 | 1.0039 | 1.0469 | 1.1094 | 0 | 0 | 0 | 0.702 | 1.0039 / 1.0508 / 1.1094 |
| D | 6 | 1.0078 | 1.0508 | 1.1133 | 0 | 0 | 0 | 0.246 | 1.0117 / 1.0547 / 1.1133 |
| D | 7 | 1.0117 | 1.0547 | 1.1133 | 0 | 0 | 0 | 0.082 | 1.0117 / 1.0547 / 1.1133 |
| D | 8 | 1.0117 | 1.0547 | 1.1133 | 0 | 0 | 0 | 0.029 | 1.0117 / 1.0547 / 1.1133 |
| All policies | N | 1.0117 | 1.0547 | 1.1133 | 0 | 0 | 0 | 0 | same |

**All funded before the first request**

| Case | k | α at F >1% | α at F >5% | α at F >10% | F(.5) % | F(.8) % | F(.9) % | F(1) % | Median α, 1 / 5 / 10% |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| N B | 2 | 0.2695 | 0.5508 | 0.7617 | 4.097 | 11.247 | 14.210 | 17.571 | 0.2695 / 0.5352 / 0.7578 |
| N B | 3 | 0.5508 | 0.8516 | — | 0.715 | 4.004 | 6.155 | 9.109 | 0.5547 / 0.8438 / — |
| N B | 4 | 0.7344 | 0.9922 | — | 0.154 | 1.596 | 2.981 | 5.248 | 0.7188 / 0.9922 / — |
| N B | 5 | 0.8359 | — | — | 0.033 | 0.756 | 1.650 | 3.498 | 0.8477 / — / — |
| N B | 6 | 0.9023 | — | — | 0.010 | 0.373 | 0.987 | 2.603 | 0.9062 / — / — |
| N B | 7 | 0.9375 | — | — | 0.004 | 0.204 | 0.658 | 2.070 | 0.9414 / — / — |
| N B | 8 | 0.9609 | — | — | 0.002 | 0.113 | 0.456 | 1.737 | 0.9648 / — / — |
| N C | 2 | 0.2656 | 0.5508 | 0.7812 | 4.074 | 10.629 | 13.204 | 16.166 | 0.2695 / 0.5391 / 0.7734 |
| N C | 3 | 0.5977 | 0.9531 | — | 0.581 | 2.718 | 4.091 | 5.976 | 0.5938 / 0.9531 / — |
| N C | 4 | 0.8750 | — | — | 0.067 | 0.652 | 1.135 | 2.012 | 0.8867 / — / — |
| N C | 5 | — | — | — | 0.006 | 0.150 | 0.335 | 0.702 | — / — / — |
| N C | 6 | — | — | — | 0.002 | 0.039 | 0.090 | 0.246 | — / — / — |
| N C | 7 | — | — | — | 0 | 0.012 | 0.031 | 0.082 | — / — / — |
| N C | 8 | — | — | — | 0 | 0.002 | 0.007 | 0.029 | — / — / — |
| 9N/8 B | 2 | 0.2617 | 0.5391 | 0.7422 | 4.312 | 11.814 | 14.893 | 18.366 | 0.2617 / 0.5312 / 0.7383 |
| 9N/8 B | 3 | 0.5234 | 0.8164 | 0.9883 | 0.877 | 4.672 | 7.106 | 10.476 | 0.5273 / 0.8164 / 0.9922 |
| 9N/8 B | 4 | 0.6992 | 0.9453 | 1.0742 | 0.178 | 2.030 | 3.826 | 6.844 | 0.6914 / 0.9492 / 1.0781 |
| 9N/8 B | 5 | 0.8008 | 1.0000 | 1.1016 | 0.045 | 1.035 | 2.317 | 5.107 | 0.7734 / 0.9961 / 1.1055 |
| 9N/8 B | 6 | 0.8555 | 1.0234 | 1.1094 | 0.018 | 0.571 | 1.549 | 4.158 | 0.8672 / 1.0234 / 1.1094 |
| 9N/8 B | 7 | 0.8945 | 1.0352 | 1.1133 | 0.005 | 0.324 | 1.079 | 3.529 | 0.9023 / 1.0352 / 1.1133 |
| 9N/8 B | 8 | 0.9180 | 1.0430 | 1.1133 | 0.001 | 0.189 | 0.800 | 3.075 | 0.9219 / 1.0430 / 1.1133 |
| 9N/8 C | 2 | 0.2422 | 0.5156 | 0.7305 | 4.690 | 11.979 | 14.817 | 17.994 | 0.2539 / 0.5117 / 0.7305 |
| 9N/8 C | 3 | 0.4805 | 0.7969 | 0.9922 | 1.126 | 5.137 | 7.447 | 10.317 | 0.4805 / 0.7969 / 0.9922 |
| 9N/8 C | 4 | 0.6328 | 0.9102 | 1.0703 | 0.381 | 2.874 | 4.782 | 7.581 | 0.6289 / 0.9062 / 1.0742 |
| 9N/8 C | 5 | 0.7188 | 0.9570 | 1.0938 | 0.123 | 1.863 | 3.531 | 6.376 | 0.7031 / 0.9609 / 1.0977 |
| 9N/8 C | 6 | 0.7734 | 0.9805 | 1.1016 | 0.050 | 1.282 | 2.808 | 5.682 | 0.7539 / 0.9844 / 1.1055 |
| 9N/8 C | 7 | 0.8125 | 0.9961 | 1.1055 | 0.020 | 0.918 | 2.311 | 5.212 | 0.8164 / 0.9961 / 1.1094 |
| 9N/8 C | 8 | 0.8438 | 1.0078 | 1.1094 | 0.010 | 0.648 | 1.864 | 4.744 | 0.8516 / 1.0039 / 1.1094 |

**B at batch end when the batch size itself varies**

| k | F(.5) % | F(.8) % | F(.9) % | F(1) % |
| --- | ---: | ---: | ---: | ---: |
| 2 | 2.106 | 9.767 | 13.428 | 17.571 |
| 3 | 0.084 | 2.382 | 4.951 | 9.109 |
| 4 | 0.005 | 0.580 | 1.903 | 5.248 |
| 5 | 0 | 0.178 | 0.841 | 3.498 |
| 6 | 0 | 0.068 | 0.405 | 2.603 |
| 7 | 0 | 0.030 | 0.253 | 2.070 |
| 8 | 0 | 0.012 | 0.162 | 1.737 |

**FIFO requests from a sliding window**

| Case | k | α at F >1% | α at F >5% | α at F >10% | F(.5) % | F(.8) % | F(.9) % | F(1) % | Median α, 1 / 5 / 10% |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1% B | 2 | 0.1914 | 0.4141 | 0.5938 | 7.296 | 16.801 | 20.198 | 23.774 | 0.2109 / 0.4062 / 0.5938 |
| 1% B | 3 | 0.3633 | 0.6133 | 0.7969 | 2.745 | 10.239 | 13.580 | 17.451 | 0.3359 / 0.6094 / 0.7969 |
| 1% B | 4 | 0.4922 | 0.7422 | 0.9023 | 1.118 | 6.668 | 9.887 | 13.825 | 0.5000 / 0.7422 / 0.9062 |
| 1% B | 5 | 0.5938 | 0.8203 | 0.9688 | 0.427 | 4.513 | 7.502 | 11.412 | 0.5977 / 0.8242 / 0.9648 |
| 1% B | 6 | 0.6641 | 0.8750 | 1.0078 | 0.178 | 3.133 | 5.800 | 9.743 | 0.6602 / 0.8789 / 1.0039 |
| 1% B | 7 | 0.7188 | 0.9141 | 1.0352 | 0.065 | 2.146 | 4.584 | 8.492 | 0.7109 / 0.9102 / 1.0352 |
| 1% B | 8 | 0.7617 | 0.9414 | 1.0547 | 0.030 | 1.552 | 3.677 | 7.463 | 0.7461 / 0.9336 / 1.0508 |
| 1% C | 2 | 0.1914 | 0.4141 | 0.5938 | 7.302 | 16.804 | 20.210 | 23.779 | 0.2109 / 0.4062 / 0.5938 |
| 1% C | 3 | 0.3633 | 0.6133 | 0.7969 | 2.744 | 10.248 | 13.597 | 17.476 | 0.3359 / 0.6094 / 0.7969 |
| 1% C | 4 | 0.4922 | 0.7422 | 0.9062 | 1.100 | 6.662 | 9.860 | 13.787 | 0.5039 / 0.7422 / 0.9062 |
| 1% C | 5 | 0.5938 | 0.8242 | 0.9688 | 0.436 | 4.484 | 7.493 | 11.419 | 0.5938 / 0.8242 / 0.9648 |
| 1% C | 6 | 0.6641 | 0.8750 | 1.0078 | 0.183 | 3.137 | 5.782 | 9.725 | 0.6602 / 0.8750 / 1.0078 |
| 1% C | 7 | 0.7227 | 0.9141 | 1.0352 | 0.064 | 2.134 | 4.536 | 8.416 | 0.7109 / 0.9141 / 1.0352 |
| 1% C | 8 | 0.7617 | 0.9414 | 1.0547 | 0.031 | 1.546 | 3.642 | 7.449 | 0.7461 / 0.9414 / 1.0508 |
| 10% B | 2 | 0.2734 | 0.4766 | 0.6445 | 5.601 | 15.472 | 19.046 | 22.770 | 0.2773 / 0.4727 / 0.6445 |
| 10% B | 3 | 0.4492 | 0.6836 | 0.8398 | 1.582 | 8.668 | 12.187 | 16.301 | 0.4570 / 0.6836 / 0.8438 |
| 10% B | 4 | 0.5703 | 0.7969 | 0.9414 | 0.480 | 5.190 | 8.417 | 12.510 | 0.5781 / 0.8008 / 0.9414 |
| 10% B | 5 | 0.6641 | 0.8711 | 1.0000 | 0.169 | 3.148 | 5.959 | 10.070 | 0.6602 / 0.8750 / 1.0000 |
| 10% B | 6 | 0.7344 | 0.9219 | 1.0352 | 0.044 | 1.914 | 4.303 | 8.368 | 0.7227 / 0.9180 / 1.0352 |
| 10% B | 7 | 0.7852 | 0.9531 | 1.0586 | 0.021 | 1.183 | 3.190 | 7.096 | 0.7695 / 0.9570 / 1.0625 |
| 10% B | 8 | 0.8242 | 0.9766 | 1.0742 | 0.006 | 0.769 | 2.398 | 6.097 | 0.8359 / 0.9766 / 1.0742 |
| 10% C | 2 | 0.2773 | 0.4805 | 0.6484 | 5.550 | 15.432 | 19.018 | 22.754 | 0.2734 / 0.4844 / 0.6445 |
| 10% C | 3 | 0.4531 | 0.6836 | 0.8438 | 1.522 | 8.599 | 12.107 | 16.205 | 0.4609 / 0.6797 / 0.8438 |
| 10% C | 4 | 0.5781 | 0.8008 | 0.9414 | 0.455 | 5.094 | 8.333 | 12.463 | 0.5820 / 0.8008 / 0.9453 |
| 10% C | 5 | 0.6758 | 0.8750 | 1.0039 | 0.137 | 2.988 | 5.835 | 9.999 | 0.6680 / 0.8789 / 1.0039 |
| 10% C | 6 | 0.7461 | 0.9258 | 1.0391 | 0.036 | 1.806 | 4.148 | 8.258 | 0.7305 / 0.9219 / 1.0391 |
| 10% C | 7 | 0.8008 | 0.9570 | 1.0625 | 0.008 | 1.037 | 2.973 | 6.973 | 0.7969 / 0.9609 / 1.0625 |
| 10% C | 8 | 0.8359 | 0.9805 | 1.0742 | 0.005 | 0.648 | 2.180 | 5.968 | 0.8477 / 0.9805 / 1.0742 |
| 50% B | 2 | 0.3125 | 0.6016 | 0.7695 | 3.067 | 11.145 | 14.927 | 19.072 | 0.2969 / 0.5977 / 0.7695 |
| 50% B | 3 | 0.6172 | 0.8320 | 0.9688 | 0.348 | 4.115 | 7.232 | 11.492 | 0.6172 / 0.8320 / 0.9688 |
| 50% B | 4 | 0.7422 | 0.9297 | 1.0469 | 0.054 | 1.795 | 4.063 | 7.889 | 0.7266 / 0.9258 / 1.0469 |
| 50% B | 5 | 0.8125 | 0.9766 | 1.0781 | 0.011 | 0.912 | 2.553 | 6.023 | 0.8164 / 0.9766 / 1.0781 |
| 50% B | 6 | 0.8516 | 1.0039 | 1.0938 | 0.003 | 0.524 | 1.766 | 4.995 | 0.8633 / 1.0000 / 1.0977 |
| 50% B | 7 | 0.8828 | 1.0156 | 1.1016 | 0.002 | 0.282 | 1.236 | 4.286 | 0.8945 / 1.0195 / 1.1055 |
| 50% B | 8 | 0.9062 | 1.0273 | 1.1055 | 0 | 0.182 | 0.928 | 3.774 | 0.9102 / 1.0312 / 1.1094 |
| 50% C | 2 | 0.5820 | 0.7070 | 0.8242 | 0.116 | 9.110 | 13.597 | 18.290 | 0.5898 / 0.7109 / 0.8242 |
| 50% C | 3 | 0.7930 | 0.8984 | 0.9922 | 0 | 1.239 | 5.044 | 10.519 | 0.7969 / 0.8984 / 0.9922 |
| 50% C | 4 | 0.9062 | 0.9844 | 1.0586 | 0 | 0.098 | 0.851 | 6.224 | 0.9102 / 0.9844 / 1.0625 |
| 50% C | 5 | 0.9609 | 1.0195 | 1.0898 | 0 | 0.011 | 0.102 | 3.685 | 0.9648 / 1.0234 / 1.0859 |
| 50% C | 6 | 0.9883 | 1.0352 | 1.1016 | 0 | 0.003 | 0.029 | 2.209 | 0.9883 / 1.0391 / 1.1016 |
| 50% C | 7 | 1.0000 | 1.0430 | 1.1055 | 0 | 0.003 | 0.011 | 1.292 | 1.0000 / 1.0469 / 1.1094 |
| 50% C | 8 | 1.0039 | 1.0508 | 1.1094 | 0 | 0.001 | 0.006 | 0.763 | 1.0039 / 1.0508 / 1.1094 |

**Random requests from a sliding window**

| Case | k | α at F >1% | α at F >5% | α at F >10% | F(.5) % | F(.8) % | F(.9) % | F(1) % | Median α, 1 / 5 / 10% |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1% B | 2 | 0.1914 | 0.4141 | 0.5938 | 7.284 | 16.792 | 20.195 | 23.764 | 0.2109 / 0.4102 / 0.5898 |
| 1% B | 3 | 0.3633 | 0.6133 | 0.7969 | 2.753 | 10.236 | 13.585 | 17.476 | 0.3359 / 0.6055 / 0.7969 |
| 1% B | 4 | 0.4922 | 0.7422 | 0.9023 | 1.115 | 6.673 | 9.872 | 13.812 | 0.5039 / 0.7422 / 0.9023 |
| 1% B | 5 | 0.5898 | 0.8203 | 0.9688 | 0.430 | 4.529 | 7.522 | 11.429 | 0.5938 / 0.8203 / 0.9648 |
| 1% B | 6 | 0.6602 | 0.8750 | 1.0078 | 0.185 | 3.166 | 5.789 | 9.732 | 0.6602 / 0.8789 / 1.0078 |
| 1% B | 7 | 0.7227 | 0.9141 | 1.0352 | 0.063 | 2.138 | 4.548 | 8.439 | 0.7109 / 0.9141 / 1.0391 |
| 1% B | 8 | 0.7617 | 0.9414 | 1.0547 | 0.030 | 1.555 | 3.665 | 7.464 | 0.7500 / 0.9414 / 1.0508 |
| 1% C | 2 | 0.1914 | 0.4141 | 0.5938 | 7.291 | 16.797 | 20.201 | 23.772 | 0.2109 / 0.4102 / 0.5938 |
| 1% C | 3 | 0.3633 | 0.6133 | 0.7969 | 2.740 | 10.237 | 13.590 | 17.475 | 0.3359 / 0.6094 / 0.7969 |
| 1% C | 4 | 0.4922 | 0.7422 | 0.9023 | 1.102 | 6.670 | 9.864 | 13.797 | 0.5039 / 0.7422 / 0.9062 |
| 1% C | 5 | 0.5898 | 0.8203 | 0.9688 | 0.437 | 4.510 | 7.508 | 11.418 | 0.5938 / 0.8242 / 0.9688 |
| 1% C | 6 | 0.6602 | 0.8750 | 1.0078 | 0.183 | 3.153 | 5.785 | 9.728 | 0.6562 / 0.8750 / 1.0078 |
| 1% C | 7 | 0.7227 | 0.9141 | 1.0352 | 0.059 | 2.145 | 4.533 | 8.415 | 0.7109 / 0.9141 / 1.0352 |
| 1% C | 8 | 0.7617 | 0.9414 | 1.0547 | 0.031 | 1.557 | 3.643 | 7.433 | 0.7461 / 0.9414 / 1.0508 |
| 10% B | 2 | 0.2500 | 0.4688 | 0.6406 | 5.836 | 15.499 | 19.035 | 22.762 | 0.2578 / 0.4570 / 0.6406 |
| 10% B | 3 | 0.4258 | 0.6758 | 0.8398 | 1.830 | 8.712 | 12.177 | 16.277 | 0.3867 / 0.6719 / 0.8398 |
| 10% B | 4 | 0.5508 | 0.7891 | 0.9414 | 0.647 | 5.337 | 8.511 | 12.521 | 0.5625 / 0.7891 / 0.9414 |
| 10% B | 5 | 0.6445 | 0.8633 | 1.0000 | 0.233 | 3.432 | 6.169 | 10.175 | 0.6445 / 0.8555 / 1.0000 |
| 10% B | 6 | 0.7188 | 0.9141 | 1.0352 | 0.077 | 2.146 | 4.538 | 8.472 | 0.7070 / 0.9141 / 1.0352 |
| 10% B | 7 | 0.7656 | 0.9492 | 1.0586 | 0.040 | 1.446 | 3.477 | 7.224 | 0.7500 / 0.9492 / 1.0586 |
| 10% B | 8 | 0.8047 | 0.9727 | 1.0742 | 0.014 | 0.977 | 2.666 | 6.289 | 0.8086 / 0.9727 / 1.0742 |
| 10% C | 2 | 0.2539 | 0.4688 | 0.6445 | 5.824 | 15.478 | 19.043 | 22.759 | 0.2578 / 0.4609 / 0.6406 |
| 10% C | 3 | 0.4297 | 0.6719 | 0.8398 | 1.791 | 8.770 | 12.232 | 16.288 | 0.3867 / 0.6719 / 0.8398 |
| 10% C | 4 | 0.5547 | 0.7930 | 0.9375 | 0.618 | 5.315 | 8.519 | 12.608 | 0.5586 / 0.7930 / 0.9336 |
| 10% C | 5 | 0.6523 | 0.8672 | 1.0000 | 0.202 | 3.282 | 6.085 | 10.138 | 0.6484 / 0.8711 / 1.0000 |
| 10% C | 6 | 0.7227 | 0.9141 | 1.0352 | 0.071 | 2.120 | 4.503 | 8.495 | 0.7109 / 0.9141 / 1.0352 |
| 10% C | 7 | 0.7734 | 0.9492 | 1.0586 | 0.024 | 1.381 | 3.382 | 7.243 | 0.7578 / 0.9531 / 1.0586 |
| 10% C | 8 | 0.8125 | 0.9727 | 1.0742 | 0.009 | 0.914 | 2.579 | 6.278 | 0.8125 / 0.9727 / 1.0742 |
| 50% B | 2 | 0.2734 | 0.5234 | 0.7031 | 4.581 | 13.274 | 16.793 | 20.618 | 0.2773 / 0.5156 / 0.6992 |
| 50% B | 3 | 0.4922 | 0.7461 | 0.9062 | 1.095 | 6.537 | 9.740 | 13.719 | 0.5000 / 0.7461 / 0.9102 |
| 50% B | 4 | 0.6172 | 0.8555 | 0.9961 | 0.358 | 3.690 | 6.390 | 10.252 | 0.6172 / 0.8477 / 0.9961 |
| 50% B | 5 | 0.7109 | 0.9180 | 1.0391 | 0.095 | 2.177 | 4.443 | 8.204 | 0.7031 / 0.9180 / 1.0391 |
| 50% B | 6 | 0.7734 | 0.9570 | 1.0703 | 0.040 | 1.345 | 3.222 | 6.731 | 0.7539 / 0.9609 / 1.0703 |
| 50% B | 7 | 0.8164 | 0.9805 | 1.0820 | 0.012 | 0.858 | 2.396 | 5.803 | 0.8203 / 0.9805 / 1.0820 |
| 50% B | 8 | 0.8477 | 1.0000 | 1.0938 | 0.011 | 0.585 | 1.815 | 5.077 | 0.8594 / 1.0000 / 1.0898 |
| 50% C | 2 | 0.3164 | 0.5469 | 0.7188 | 3.930 | 12.889 | 16.498 | 20.380 | 0.3047 / 0.5352 / 0.7188 |
| 50% C | 3 | 0.5234 | 0.7500 | 0.9023 | 0.807 | 6.518 | 9.901 | 14.017 | 0.5352 / 0.7500 / 0.9062 |
| 50% C | 4 | 0.6406 | 0.8438 | 0.9805 | 0.201 | 3.836 | 6.860 | 10.950 | 0.6367 / 0.8438 / 0.9844 |
| 50% C | 5 | 0.7109 | 0.8984 | 1.0234 | 0.060 | 2.416 | 5.093 | 9.095 | 0.7031 / 0.8984 / 1.0234 |
| 50% C | 6 | 0.7578 | 0.9297 | 1.0430 | 0.027 | 1.684 | 3.982 | 7.954 | 0.7422 / 0.9297 / 1.0430 |
| 50% C | 7 | 0.7891 | 0.9531 | 1.0625 | 0.008 | 1.184 | 3.228 | 7.068 | 0.7773 / 0.9570 / 1.0625 |
| 50% C | 8 | 0.8164 | 0.9688 | 1.0742 | 0.001 | 0.847 | 2.642 | 6.376 | 0.8242 / 0.9727 / 1.0742 |

### Pool of 1024

A and D apply to every pattern. Use A for every online policy at W = 1. The first and last rows cover every policy at k = 1 and k = N.

| Case | k | α at F >1% | α at F >5% | α at F >10% | F(.5) % | F(.8) % | F(.9) % | F(1) % | Median α, 1 / 5 / 10% |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All policies | 1 | 0.0234 | 0.1035 | 0.2168 | 21.320 | 31.185 | 34.070 | 36.782 | 0.0371 / 0.0879 / 0.2080 |
| A | 2 | 0.1768 | 0.4033 | 0.5869 | 7.521 | 16.953 | 20.389 | 23.807 | 0.1660 / 0.4014 / 0.5840 |
| A | 3 | 0.3447 | 0.6055 | 0.7842 | 2.912 | 10.513 | 13.948 | 17.665 | 0.3438 / 0.6035 / 0.7842 |
| A | 4 | 0.4775 | 0.7285 | 0.8945 | 1.191 | 6.912 | 10.226 | 14.052 | 0.4717 / 0.7295 / 0.8945 |
| A | 5 | 0.5762 | 0.8096 | 0.9590 | 0.506 | 4.739 | 7.817 | 11.674 | 0.5703 / 0.8096 / 0.9600 |
| A | 6 | 0.6475 | 0.8662 | 1.0020 | 0.216 | 3.312 | 6.098 | 9.956 | 0.6465 / 0.8672 / 1.0010 |
| A | 7 | 0.7061 | 0.9043 | 1.0293 | 0.092 | 2.330 | 4.879 | 8.690 | 0.7090 / 0.9053 / 1.0293 |
| A | 8 | 0.7471 | 0.9326 | 1.0488 | 0.044 | 1.689 | 3.976 | 7.689 | 0.7471 / 0.9326 / 1.0488 |
| D | 2 | 0.6221 | 0.7539 | 0.8701 | 0.031 | 6.894 | 11.429 | 16.142 | 0.6260 / 0.7549 / 0.8701 |
| D | 3 | 0.9316 | 0.9863 | 1.0566 | 0 | 0 | 0.017 | 6.046 | 0.9316 / 0.9863 / 1.0576 |
| D | 4 | 0.9883 | 1.0342 | 1.0967 | 0 | 0 | 0 | 2.092 | 0.9883 / 1.0342 / 1.0967 |
| D | 5 | 1.0029 | 1.0469 | 1.1074 | 0 | 0 | 0 | 0.727 | 1.0039 / 1.0469 / 1.1074 |
| D | 6 | 1.0078 | 1.0508 | 1.1104 | 0 | 0 | 0 | 0.249 | 1.0088 / 1.0508 / 1.1104 |
| D | 7 | 1.0098 | 1.0527 | 1.1113 | 0 | 0 | 0 | 0.089 | 1.0098 / 1.0527 / 1.1113 |
| D | 8 | 1.0107 | 1.0527 | 1.1113 | 0 | 0 | 0 | 0.033 | 1.0107 / 1.0527 / 1.1113 |
| All policies | N | 1.0107 | 1.0527 | 1.1113 | 0 | 0 | 0 | 0 | same |

**All funded before the first request**

| Case | k | α at F >1% | α at F >5% | α at F >10% | F(.5) % | F(.8) % | F(.9) % | F(1) % | Median α, 1 / 5 / 10% |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| N B | 2 | 0.2627 | 0.5488 | 0.7568 | 4.063 | 11.247 | 14.304 | 17.551 | 0.2549 / 0.5459 / 0.7559 |
| N B | 3 | 0.5430 | 0.8438 | — | 0.749 | 4.121 | 6.339 | 9.160 | 0.5439 / 0.8447 / — |
| N B | 4 | 0.7275 | 0.9863 | — | 0.159 | 1.650 | 3.097 | 5.372 | 0.7305 / 0.9863 / — |
| N B | 5 | 0.8340 | — | — | 0.035 | 0.757 | 1.719 | 3.584 | 0.8350 / — / — |
| N B | 6 | 0.8936 | — | — | 0.010 | 0.390 | 1.069 | 2.680 | 0.8975 / — / — |
| N B | 7 | 0.9307 | — | — | 0.003 | 0.223 | 0.719 | 2.149 | 0.9307 / — / — |
| N B | 8 | 0.9531 | — | — | 0.001 | 0.130 | 0.495 | 1.800 | 0.9521 / — / — |
| N C | 2 | 0.2559 | 0.5498 | 0.7773 | 4.123 | 10.594 | 13.284 | 16.142 | 0.2451 / 0.5459 / 0.7764 |
| N C | 3 | 0.5918 | 0.9473 | — | 0.574 | 2.781 | 4.179 | 6.046 | 0.5830 / 0.9473 / — |
| N C | 4 | 0.8672 | — | — | 0.073 | 0.663 | 1.209 | 2.092 | 0.8623 / — / — |
| N C | 5 | — | — | — | 0.008 | 0.153 | 0.344 | 0.727 | — / — / — |
| N C | 6 | — | — | — | 0.002 | 0.040 | 0.100 | 0.249 | — / — / — |
| N C | 7 | — | — | — | <0.001 | 0.011 | 0.029 | 0.089 | — / — / — |
| N C | 8 | — | — | — | 0 | 0.003 | 0.009 | 0.033 | — / — / — |
| 9N/8 B | 2 | 0.2559 | 0.5332 | 0.7383 | 4.338 | 11.833 | 14.998 | 18.353 | 0.2441 / 0.5322 / 0.7393 |
| 9N/8 B | 3 | 0.5215 | 0.8115 | 0.9854 | 0.868 | 4.760 | 7.291 | 10.546 | 0.5234 / 0.8115 / 0.9844 |
| 9N/8 B | 4 | 0.6934 | 0.9395 | 1.0723 | 0.202 | 2.118 | 3.992 | 6.996 | 0.6963 / 0.9404 / 1.0723 |
| 9N/8 B | 5 | 0.7959 | 0.9951 | 1.0996 | 0.048 | 1.039 | 2.418 | 5.195 | 0.7998 / 0.9941 / 1.1006 |
| 9N/8 B | 6 | 0.8535 | 1.0195 | 1.1084 | 0.013 | 0.582 | 1.614 | 4.206 | 0.8525 / 1.0205 / 1.1084 |
| 9N/8 B | 7 | 0.8896 | 1.0322 | 1.1104 | 0.006 | 0.345 | 1.136 | 3.584 | 0.8926 / 1.0312 / 1.1104 |
| 9N/8 B | 8 | 0.9121 | 1.0391 | 1.1113 | 0.001 | 0.212 | 0.856 | 3.166 | 0.9141 / 1.0391 / 1.1113 |
| 9N/8 C | 2 | 0.2314 | 0.5117 | 0.7275 | 4.774 | 12.023 | 14.955 | 18.005 | 0.2197 / 0.5098 / 0.7275 |
| 9N/8 C | 3 | 0.4756 | 0.7881 | 0.9873 | 1.184 | 5.248 | 7.579 | 10.398 | 0.4688 / 0.7881 / 0.9893 |
| 9N/8 C | 4 | 0.6270 | 0.9043 | 1.0693 | 0.369 | 2.926 | 4.931 | 7.663 | 0.6260 / 0.9043 / 1.0693 |
| 9N/8 C | 5 | 0.7109 | 0.9521 | 1.0928 | 0.140 | 1.912 | 3.697 | 6.451 | 0.7148 / 0.9512 / 1.0928 |
| 9N/8 C | 6 | 0.7666 | 0.9785 | 1.1016 | 0.057 | 1.341 | 2.938 | 5.748 | 0.7637 / 0.9785 / 1.1016 |
| 9N/8 C | 7 | 0.8057 | 0.9941 | 1.1045 | 0.027 | 0.952 | 2.391 | 5.218 | 0.8086 / 0.9932 / 1.1055 |
| 9N/8 C | 8 | 0.8340 | 1.0059 | 1.1064 | 0.012 | 0.685 | 1.968 | 4.799 | 0.8350 / 1.0059 / 1.1074 |

**B at batch end when the batch size itself varies**

| k | F(.5) % | F(.8) % | F(.9) % | F(1) % |
| --- | ---: | ---: | ---: | ---: |
| 2 | 2.099 | 9.776 | 13.531 | 17.551 |
| 3 | 0.093 | 2.444 | 5.117 | 9.160 |
| 4 | 0.005 | 0.602 | 1.980 | 5.372 |
| 5 | 0.001 | 0.178 | 0.877 | 3.584 |
| 6 | <0.001 | 0.064 | 0.454 | 2.680 |
| 7 | 0 | 0.031 | 0.260 | 2.149 |
| 8 | 0 | 0.012 | 0.160 | 1.800 |

**FIFO requests from a sliding window**

| Case | k | α at F >1% | α at F >5% | α at F >10% | F(.5) % | F(.8) % | F(.9) % | F(1) % | Median α, 1 / 5 / 10% |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1% B | 2 | 0.1855 | 0.4102 | 0.5918 | 7.350 | 16.824 | 20.277 | 23.710 | 0.1719 / 0.4072 / 0.5908 |
| 1% B | 3 | 0.3555 | 0.6123 | 0.7891 | 2.768 | 10.361 | 13.805 | 17.549 | 0.3516 / 0.6123 / 0.7881 |
| 1% B | 4 | 0.4863 | 0.7354 | 0.8984 | 1.115 | 6.748 | 10.073 | 13.927 | 0.4805 / 0.7354 / 0.8975 |
| 1% B | 5 | 0.5840 | 0.8154 | 0.9629 | 0.468 | 4.593 | 7.674 | 11.544 | 0.5801 / 0.8145 / 0.9629 |
| 1% B | 6 | 0.6592 | 0.8711 | 1.0049 | 0.185 | 3.161 | 5.925 | 9.804 | 0.6582 / 0.8721 / 1.0049 |
| 1% B | 7 | 0.7129 | 0.9092 | 1.0322 | 0.080 | 2.208 | 4.734 | 8.558 | 0.7158 / 0.9092 / 1.0312 |
| 1% B | 8 | 0.7539 | 0.9375 | 1.0508 | 0.035 | 1.584 | 3.835 | 7.556 | 0.7529 / 0.9355 / 1.0518 |
| 1% C | 2 | 0.1855 | 0.4102 | 0.5928 | 7.338 | 16.820 | 20.274 | 23.708 | 0.1729 / 0.4072 / 0.5898 |
| 1% C | 3 | 0.3555 | 0.6123 | 0.7891 | 2.769 | 10.355 | 13.802 | 17.541 | 0.3506 / 0.6123 / 0.7881 |
| 1% C | 4 | 0.4873 | 0.7354 | 0.8984 | 1.111 | 6.754 | 10.075 | 13.926 | 0.4805 / 0.7354 / 0.8975 |
| 1% C | 5 | 0.5850 | 0.8154 | 0.9629 | 0.467 | 4.588 | 7.662 | 11.536 | 0.5781 / 0.8145 / 0.9629 |
| 1% C | 6 | 0.6562 | 0.8711 | 1.0049 | 0.191 | 3.173 | 5.942 | 9.812 | 0.6553 / 0.8711 / 1.0039 |
| 1% C | 7 | 0.7139 | 0.9092 | 1.0322 | 0.078 | 2.213 | 4.727 | 8.550 | 0.7168 / 0.9092 / 1.0322 |
| 1% C | 8 | 0.7539 | 0.9375 | 1.0508 | 0.037 | 1.587 | 3.826 | 7.544 | 0.7529 / 0.9365 / 1.0508 |
| 10% B | 2 | 0.2705 | 0.4756 | 0.6426 | 5.670 | 15.473 | 19.108 | 22.724 | 0.2666 / 0.4756 / 0.6426 |
| 10% B | 3 | 0.4424 | 0.6738 | 0.8359 | 1.670 | 8.761 | 12.395 | 16.336 | 0.4434 / 0.6738 / 0.8359 |
| 10% B | 4 | 0.5674 | 0.7910 | 0.9365 | 0.510 | 5.258 | 8.616 | 12.662 | 0.5635 / 0.7920 / 0.9365 |
| 10% B | 5 | 0.6582 | 0.8662 | 0.9961 | 0.168 | 3.228 | 6.165 | 10.211 | 0.6562 / 0.8672 / 0.9951 |
| 10% B | 6 | 0.7285 | 0.9150 | 1.0332 | 0.060 | 2.014 | 4.504 | 8.458 | 0.7305 / 0.9160 / 1.0322 |
| 10% B | 7 | 0.7793 | 0.9502 | 1.0557 | 0.018 | 1.247 | 3.335 | 7.189 | 0.7734 / 0.9502 / 1.0566 |
| 10% B | 8 | 0.8184 | 0.9736 | 1.0723 | 0.007 | 0.801 | 2.522 | 6.196 | 0.8213 / 0.9736 / 1.0713 |
| 10% C | 2 | 0.2793 | 0.4785 | 0.6445 | 5.599 | 15.436 | 19.088 | 22.707 | 0.2734 / 0.4785 / 0.6436 |
| 10% C | 3 | 0.4482 | 0.6768 | 0.8369 | 1.588 | 8.725 | 12.332 | 16.289 | 0.4492 / 0.6777 / 0.8369 |
| 10% C | 4 | 0.5752 | 0.7959 | 0.9395 | 0.462 | 5.116 | 8.477 | 12.566 | 0.5713 / 0.7949 / 0.9404 |
| 10% C | 5 | 0.6699 | 0.8711 | 0.9980 | 0.148 | 3.071 | 6.024 | 10.108 | 0.6670 / 0.8701 / 0.9990 |
| 10% C | 6 | 0.7393 | 0.9209 | 1.0342 | 0.051 | 1.833 | 4.297 | 8.344 | 0.7402 / 0.9219 / 1.0342 |
| 10% C | 7 | 0.7920 | 0.9541 | 1.0576 | 0.015 | 1.115 | 3.140 | 7.053 | 0.7949 / 0.9531 / 1.0576 |
| 10% C | 8 | 0.8330 | 0.9785 | 1.0723 | 0.007 | 0.661 | 2.292 | 6.051 | 0.8350 / 0.9795 / 1.0723 |
| 50% B | 2 | 0.3105 | 0.5986 | 0.7666 | 3.077 | 11.190 | 15.022 | 19.047 | 0.2910 / 0.5977 / 0.7666 |
| 50% B | 3 | 0.6113 | 0.8271 | 0.9648 | 0.376 | 4.238 | 7.459 | 11.560 | 0.6152 / 0.8281 / 0.9648 |
| 50% B | 4 | 0.7383 | 0.9248 | 1.0420 | 0.057 | 1.844 | 4.219 | 8.024 | 0.7383 / 0.9258 / 1.0420 |
| 50% B | 5 | 0.8057 | 0.9736 | 1.0771 | 0.013 | 0.936 | 2.680 | 6.131 | 0.8096 / 0.9727 / 1.0771 |
| 50% B | 6 | 0.8486 | 1.0000 | 1.0928 | 0.005 | 0.524 | 1.841 | 5.042 | 0.8477 / 1.0010 / 1.0918 |
| 50% B | 7 | 0.8789 | 1.0146 | 1.1006 | <0.001 | 0.323 | 1.357 | 4.339 | 0.8760 / 1.0146 / 1.1006 |
| 50% B | 8 | 0.8994 | 1.0244 | 1.1045 | 0 | 0.194 | 1.016 | 3.876 | 0.9023 / 1.0244 / 1.1045 |
| 50% C | 2 | 0.5850 | 0.7061 | 0.8203 | 0.031 | 9.082 | 13.701 | 18.261 | 0.5830 / 0.7061 / 0.8193 |
| 50% C | 3 | 0.7939 | 0.8975 | 0.9912 | 0 | 1.147 | 5.161 | 10.511 | 0.7969 / 0.8965 / 0.9912 |
| 50% C | 4 | 0.9102 | 0.9805 | 1.0576 | 0 | 0.093 | 0.732 | 6.289 | 0.9111 / 0.9814 / 1.0586 |
| 50% C | 5 | 0.9619 | 1.0176 | 1.0859 | 0 | 0.016 | 0.113 | 3.762 | 0.9619 / 1.0176 / 1.0869 |
| 50% C | 6 | 0.9854 | 1.0352 | 1.0996 | 0 | 0.004 | 0.031 | 2.204 | 0.9863 / 1.0342 / 1.0996 |
| 50% C | 7 | 0.9971 | 1.0430 | 1.1055 | 0 | 0.001 | 0.011 | 1.324 | 0.9971 / 1.0430 / 1.1055 |
| 50% C | 8 | 1.0029 | 1.0479 | 1.1084 | 0 | <0.001 | 0.003 | 0.775 | 1.0029 / 1.0479 / 1.1084 |

**Random requests from a sliding window**

| Case | k | α at F >1% | α at F >5% | α at F >10% | F(.5) % | F(.8) % | F(.9) % | F(1) % | Median α, 1 / 5 / 10% |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1% B | 2 | 0.1865 | 0.4102 | 0.5928 | 7.346 | 16.822 | 20.277 | 23.709 | 0.1729 / 0.4082 / 0.5918 |
| 1% B | 3 | 0.3555 | 0.6123 | 0.7891 | 2.783 | 10.350 | 13.797 | 17.534 | 0.3525 / 0.6123 / 0.7881 |
| 1% B | 4 | 0.4863 | 0.7354 | 0.8984 | 1.119 | 6.772 | 10.100 | 13.945 | 0.4785 / 0.7354 / 0.8975 |
| 1% B | 5 | 0.5840 | 0.8145 | 0.9629 | 0.460 | 4.603 | 7.678 | 11.551 | 0.5771 / 0.8135 / 0.9619 |
| 1% B | 6 | 0.6582 | 0.8711 | 1.0049 | 0.190 | 3.169 | 5.944 | 9.818 | 0.6562 / 0.8711 / 1.0039 |
| 1% B | 7 | 0.7119 | 0.9092 | 1.0322 | 0.078 | 2.214 | 4.736 | 8.566 | 0.7148 / 0.9092 / 1.0312 |
| 1% B | 8 | 0.7539 | 0.9375 | 1.0518 | 0.035 | 1.589 | 3.828 | 7.541 | 0.7520 / 0.9355 / 1.0508 |
| 1% C | 2 | 0.1865 | 0.4111 | 0.5928 | 7.340 | 16.820 | 20.275 | 23.708 | 0.1729 / 0.4082 / 0.5908 |
| 1% C | 3 | 0.3555 | 0.6123 | 0.7891 | 2.771 | 10.358 | 13.804 | 17.539 | 0.3516 / 0.6123 / 0.7881 |
| 1% C | 4 | 0.4873 | 0.7354 | 0.8984 | 1.109 | 6.757 | 10.078 | 13.926 | 0.4805 / 0.7354 / 0.8975 |
| 1% C | 5 | 0.5850 | 0.8154 | 0.9629 | 0.466 | 4.594 | 7.670 | 11.549 | 0.5771 / 0.8145 / 0.9629 |
| 1% C | 6 | 0.6572 | 0.8711 | 1.0049 | 0.192 | 3.172 | 5.940 | 9.822 | 0.6543 / 0.8711 / 1.0039 |
| 1% C | 7 | 0.7139 | 0.9092 | 1.0322 | 0.080 | 2.217 | 4.734 | 8.558 | 0.7158 / 0.9092 / 1.0322 |
| 1% C | 8 | 0.7539 | 0.9365 | 1.0518 | 0.039 | 1.590 | 3.831 | 7.539 | 0.7520 / 0.9365 / 1.0508 |
| 10% B | 2 | 0.2432 | 0.4678 | 0.6396 | 5.859 | 15.508 | 19.125 | 22.728 | 0.2373 / 0.4648 / 0.6396 |
| 10% B | 3 | 0.4209 | 0.6670 | 0.8330 | 1.878 | 8.880 | 12.448 | 16.335 | 0.4229 / 0.6660 / 0.8330 |
| 10% B | 4 | 0.5479 | 0.7852 | 0.9355 | 0.651 | 5.432 | 8.700 | 12.682 | 0.5479 / 0.7861 / 0.9336 |
| 10% B | 5 | 0.6396 | 0.8594 | 0.9941 | 0.246 | 3.448 | 6.341 | 10.294 | 0.6416 / 0.8584 / 0.9932 |
| 10% B | 6 | 0.7100 | 0.9102 | 1.0312 | 0.097 | 2.212 | 4.692 | 8.556 | 0.7139 / 0.9102 / 1.0322 |
| 10% B | 7 | 0.7607 | 0.9443 | 1.0547 | 0.036 | 1.480 | 3.597 | 7.320 | 0.7598 / 0.9443 / 1.0537 |
| 10% B | 8 | 0.7998 | 0.9678 | 1.0713 | 0.014 | 1.002 | 2.798 | 6.378 | 0.8047 / 0.9688 / 1.0703 |
| 10% C | 2 | 0.2471 | 0.4678 | 0.6396 | 5.855 | 15.528 | 19.151 | 22.752 | 0.2422 / 0.4658 / 0.6396 |
| 10% C | 3 | 0.4238 | 0.6680 | 0.8330 | 1.839 | 8.885 | 12.441 | 16.346 | 0.4268 / 0.6670 / 0.8340 |
| 10% C | 4 | 0.5498 | 0.7861 | 0.9355 | 0.635 | 5.398 | 8.683 | 12.682 | 0.5498 / 0.7871 / 0.9346 |
| 10% C | 5 | 0.6465 | 0.8623 | 0.9941 | 0.229 | 3.372 | 6.277 | 10.273 | 0.6484 / 0.8633 / 0.9941 |
| 10% C | 6 | 0.7158 | 0.9111 | 1.0312 | 0.091 | 2.158 | 4.654 | 8.558 | 0.7207 / 0.9121 / 1.0312 |
| 10% C | 7 | 0.7676 | 0.9453 | 1.0547 | 0.034 | 1.394 | 3.521 | 7.319 | 0.7656 / 0.9453 / 1.0537 |
| 10% C | 8 | 0.8057 | 0.9688 | 1.0703 | 0.014 | 0.937 | 2.735 | 6.387 | 0.8086 / 0.9688 / 1.0703 |
| 50% B | 2 | 0.2686 | 0.5215 | 0.7012 | 4.543 | 13.300 | 16.876 | 20.564 | 0.2588 / 0.5195 / 0.7012 |
| 50% B | 3 | 0.4854 | 0.7393 | 0.9033 | 1.123 | 6.632 | 9.926 | 13.807 | 0.4795 / 0.7383 / 0.9023 |
| 50% B | 4 | 0.6191 | 0.8516 | 0.9922 | 0.347 | 3.701 | 6.518 | 10.347 | 0.6221 / 0.8516 / 0.9912 |
| 50% B | 5 | 0.7051 | 0.9150 | 1.0381 | 0.110 | 2.204 | 4.566 | 8.281 | 0.7100 / 0.9141 / 1.0391 |
| 50% B | 6 | 0.7637 | 0.9531 | 1.0645 | 0.042 | 1.396 | 3.372 | 6.894 | 0.7627 / 0.9531 / 1.0635 |
| 50% B | 7 | 0.8096 | 0.9785 | 1.0801 | 0.019 | 0.907 | 2.533 | 5.926 | 0.8125 / 0.9795 / 1.0801 |
| 50% B | 8 | 0.8408 | 0.9961 | 1.0898 | 0.007 | 0.617 | 1.974 | 5.209 | 0.8398 / 0.9951 / 1.0898 |
| 50% C | 2 | 0.3135 | 0.5449 | 0.7158 | 3.978 | 12.919 | 16.603 | 20.376 | 0.3086 / 0.5420 / 0.7158 |
| 50% C | 3 | 0.5176 | 0.7451 | 0.8994 | 0.852 | 6.580 | 10.054 | 14.077 | 0.5205 / 0.7461 / 0.8975 |
| 50% C | 4 | 0.6338 | 0.8418 | 0.9766 | 0.211 | 3.852 | 6.963 | 11.011 | 0.6348 / 0.8428 / 0.9775 |
| 50% C | 5 | 0.7051 | 0.8926 | 1.0176 | 0.066 | 2.485 | 5.265 | 9.222 | 0.7090 / 0.8926 / 1.0176 |
| 50% C | 6 | 0.7500 | 0.9258 | 1.0420 | 0.027 | 1.716 | 4.152 | 8.012 | 0.7490 / 0.9268 / 1.0420 |
| 50% C | 7 | 0.7832 | 0.9492 | 1.0576 | 0.009 | 1.223 | 3.358 | 7.148 | 0.7793 / 0.9492 / 1.0586 |
| 50% C | 8 | 0.8096 | 0.9668 | 1.0693 | 0.003 | 0.893 | 2.783 | 6.455 | 0.8115 / 0.9668 / 1.0693 |

### Pool of 4096

A and D apply to every pattern. Use A for every online policy at W = 1. The first and last rows cover every policy at k = 1 and k = N.

| Case | k | α at F >1% | α at F >5% | α at F >10% | F(.5) % | F(.8) % | F(.9) % | F(1) % | Median α, 1 / 5 / 10% |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All policies | 1 | 0.0208 | 0.1030 | 0.2158 | 21.283 | 31.164 | 34.049 | 36.783 | 0.0186 / 0.0984 / 0.2144 |
| A | 2 | 0.1760 | 0.4006 | 0.5847 | 7.556 | 16.993 | 20.400 | 23.828 | 0.1689 / 0.3994 / 0.5845 |
| A | 3 | 0.3455 | 0.6025 | 0.7837 | 2.956 | 10.531 | 13.967 | 17.695 | 0.3430 / 0.6016 / 0.7832 |
| A | 4 | 0.4753 | 0.7285 | 0.8938 | 1.214 | 6.943 | 10.225 | 14.061 | 0.4751 / 0.7288 / 0.8940 |
| A | 5 | 0.5742 | 0.8093 | 0.9590 | 0.511 | 4.757 | 7.797 | 11.689 | 0.5747 / 0.8088 / 0.9587 |
| A | 6 | 0.6460 | 0.8643 | 1.0002 | 0.224 | 3.331 | 6.129 | 10.000 | 0.6470 / 0.8638 / 1.0002 |
| A | 7 | 0.7031 | 0.9033 | 1.0283 | 0.097 | 2.376 | 4.897 | 8.720 | 0.7031 / 0.9026 / 1.0286 |
| A | 8 | 0.7444 | 0.9312 | 1.0476 | 0.043 | 1.728 | 3.985 | 7.752 | 0.7444 / 0.9312 / 1.0476 |
| D | 2 | 0.6218 | 0.7534 | 0.8689 | 0.012 | 6.926 | 11.452 | 16.184 | 0.6226 / 0.7537 / 0.8689 |
| D | 3 | 0.9316 | 0.9854 | 1.0557 | 0 | 0 | 0 | 6.065 | 0.9316 / 0.9854 / 1.0559 |
| D | 4 | 0.9880 | 1.0339 | 1.0959 | 0 | 0 | 0 | 2.080 | 0.9880 / 1.0339 / 1.0959 |
| D | 5 | 1.0029 | 1.0466 | 1.1067 | 0 | 0 | 0 | 0.730 | 1.0032 / 1.0469 / 1.1067 |
| D | 6 | 1.0078 | 1.0508 | 1.1099 | 0 | 0 | 0 | 0.253 | 1.0078 / 1.0510 / 1.1099 |
| D | 7 | 1.0093 | 1.0520 | 1.1108 | 0 | 0 | 0 | 0.095 | 1.0095 / 1.0522 / 1.1106 |
| D | 8 | 1.0100 | 1.0525 | 1.1111 | 0 | 0 | 0 | 0.032 | 1.0100 / 1.0525 / 1.1113 |
| All policies | N | 1.0103 | 1.0527 | 1.1113 | 0 | 0 | 0 | 0 | same |

**All funded before the first request**

| Case | k | α at F >1% | α at F >5% | α at F >10% | F(.5) % | F(.8) % | F(.9) % | F(1) % | Median α, 1 / 5 / 10% |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| N B | 2 | 0.2620 | 0.5464 | 0.7554 | 4.134 | 11.285 | 14.331 | 17.597 | 0.2598 / 0.5461 / 0.7549 |
| N B | 3 | 0.5408 | 0.8440 | — | 0.759 | 4.111 | 6.313 | 9.181 | 0.5386 / 0.8442 / — |
| N B | 4 | 0.7256 | 0.9858 | — | 0.167 | 1.666 | 3.101 | 5.382 | 0.7253 / 0.9856 / — |
| N B | 5 | 0.8320 | — | — | 0.042 | 0.770 | 1.723 | 3.604 | 0.8318 / — / — |
| N B | 6 | 0.8931 | — | — | 0.011 | 0.401 | 1.070 | 2.683 | 0.8928 / — / — |
| N B | 7 | 0.9290 | — | — | 0.003 | 0.224 | 0.715 | 2.164 | 0.9294 / — / — |
| N B | 8 | 0.9521 | — | — | 0.001 | 0.127 | 0.502 | 1.826 | 0.9517 / — / — |
| N C | 2 | 0.2539 | 0.5488 | 0.7759 | 4.134 | 10.619 | 13.301 | 16.184 | 0.2527 / 0.5486 / 0.7759 |
| N C | 3 | 0.5916 | 0.9458 | — | 0.569 | 2.793 | 4.205 | 6.065 | 0.5920 / 0.9456 / — |
| N C | 4 | 0.8687 | — | — | 0.080 | 0.669 | 1.198 | 2.080 | 0.8694 / — / — |
| N C | 5 | — | — | — | 0.010 | 0.164 | 0.350 | 0.730 | — / — / — |
| N C | 6 | — | — | — | 0.001 | 0.041 | 0.103 | 0.253 | — / — / — |
| N C | 7 | — | — | — | 0.001 | 0.011 | 0.033 | 0.095 | — / — / — |
| N C | 8 | — | — | — | <0.001 | 0.002 | 0.009 | 0.032 | — / — / — |
| 9N/8 B | 2 | 0.2546 | 0.5315 | 0.7366 | 4.386 | 11.867 | 15.022 | 18.400 | 0.2537 / 0.5312 / 0.7366 |
| 9N/8 B | 3 | 0.5190 | 0.8110 | 0.9839 | 0.883 | 4.759 | 7.298 | 10.583 | 0.5195 / 0.8113 / 0.9841 |
| 9N/8 B | 4 | 0.6914 | 0.9380 | 1.0720 | 0.207 | 2.138 | 4.011 | 7.014 | 0.6919 / 0.9373 / 1.0715 |
| 9N/8 B | 5 | 0.7932 | 0.9939 | 1.0994 | 0.052 | 1.063 | 2.447 | 5.231 | 0.7937 / 0.9937 / 1.0996 |
| 9N/8 B | 6 | 0.8511 | 1.0190 | 1.1074 | 0.016 | 0.590 | 1.636 | 4.228 | 0.8503 / 1.0188 / 1.1074 |
| 9N/8 B | 7 | 0.8882 | 1.0315 | 1.1099 | 0.005 | 0.344 | 1.153 | 3.604 | 0.8884 / 1.0317 / 1.1099 |
| 9N/8 B | 8 | 0.9119 | 1.0381 | 1.1108 | 0.001 | 0.205 | 0.852 | 3.193 | 0.9126 / 1.0381 / 1.1106 |
| 9N/8 C | 2 | 0.2324 | 0.5090 | 0.7253 | 4.824 | 12.066 | 14.975 | 18.040 | 0.2317 / 0.5076 / 0.7246 |
| 9N/8 C | 3 | 0.4746 | 0.7881 | 0.9863 | 1.178 | 5.249 | 7.574 | 10.425 | 0.4746 / 0.7883 / 0.9861 |
| 9N/8 C | 4 | 0.6250 | 0.9041 | 1.0691 | 0.382 | 2.944 | 4.904 | 7.640 | 0.6245 / 0.9031 / 1.0688 |
| 9N/8 C | 5 | 0.7124 | 0.9529 | 1.0928 | 0.146 | 1.916 | 3.674 | 6.438 | 0.7136 / 0.9529 / 1.0928 |
| 9N/8 C | 6 | 0.7668 | 0.9780 | 1.1011 | 0.061 | 1.334 | 2.925 | 5.736 | 0.7666 / 0.9785 / 1.1008 |
| 9N/8 C | 7 | 0.8042 | 0.9937 | 1.1042 | 0.027 | 0.962 | 2.402 | 5.236 | 0.8037 / 0.9937 / 1.1042 |
| 9N/8 C | 8 | 0.8328 | 1.0044 | 1.1060 | 0.011 | 0.698 | 1.982 | 4.833 | 0.8335 / 1.0042 / 1.1062 |

**B at batch end when the batch size itself varies**

| k | F(.5) % | F(.8) % | F(.9) % | F(1) % |
| --- | ---: | ---: | ---: | ---: |
| 2 | 2.136 | 9.832 | 13.556 | 17.597 |
| 3 | 0.098 | 2.456 | 5.125 | 9.181 |
| 4 | 0.005 | 0.614 | 2.007 | 5.382 |
| 5 | 0.001 | 0.181 | 0.890 | 3.604 |
| 6 | <0.001 | 0.064 | 0.457 | 2.683 |
| 7 | 0 | 0.029 | 0.264 | 2.164 |
| 8 | 0 | 0.014 | 0.162 | 1.826 |

**FIFO requests from a sliding window**

| Case | k | α at F >1% | α at F >5% | α at F >10% | F(.5) % | F(.8) % | F(.9) % | F(1) % | Median α, 1 / 5 / 10% |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1% B | 2 | 0.1873 | 0.4082 | 0.5908 | 7.362 | 16.843 | 20.272 | 23.718 | 0.1846 / 0.4082 / 0.5906 |
| 1% B | 3 | 0.3567 | 0.6106 | 0.7898 | 2.803 | 10.343 | 13.798 | 17.550 | 0.3562 / 0.6101 / 0.7898 |
| 1% B | 4 | 0.4858 | 0.7356 | 0.8984 | 1.120 | 6.768 | 10.056 | 13.917 | 0.4841 / 0.7354 / 0.8987 |
| 1% B | 5 | 0.5837 | 0.8157 | 0.9631 | 0.457 | 4.589 | 7.624 | 11.536 | 0.5830 / 0.8149 / 0.9629 |
| 1% B | 6 | 0.6558 | 0.8701 | 1.0039 | 0.194 | 3.171 | 5.949 | 9.838 | 0.6555 / 0.8704 / 1.0039 |
| 1% B | 7 | 0.7112 | 0.9082 | 1.0312 | 0.083 | 2.242 | 4.735 | 8.572 | 0.7117 / 0.9075 / 1.0312 |
| 1% B | 8 | 0.7532 | 0.9360 | 1.0503 | 0.035 | 1.607 | 3.822 | 7.596 | 0.7520 / 0.9360 / 1.0503 |
| 1% C | 2 | 0.1870 | 0.4084 | 0.5908 | 7.364 | 16.843 | 20.271 | 23.718 | 0.1846 / 0.4080 / 0.5901 |
| 1% C | 3 | 0.3564 | 0.6106 | 0.7896 | 2.803 | 10.350 | 13.802 | 17.556 | 0.3550 / 0.6101 / 0.7898 |
| 1% C | 4 | 0.4856 | 0.7354 | 0.8984 | 1.124 | 6.765 | 10.054 | 13.913 | 0.4836 / 0.7351 / 0.8982 |
| 1% C | 5 | 0.5840 | 0.8157 | 0.9631 | 0.458 | 4.589 | 7.622 | 11.536 | 0.5828 / 0.8152 / 0.9629 |
| 1% C | 6 | 0.6550 | 0.8701 | 1.0039 | 0.199 | 3.176 | 5.952 | 9.839 | 0.6545 / 0.8704 / 1.0039 |
| 1% C | 7 | 0.7124 | 0.9087 | 1.0315 | 0.083 | 2.233 | 4.720 | 8.557 | 0.7136 / 0.9087 / 1.0317 |
| 1% C | 8 | 0.7532 | 0.9363 | 1.0503 | 0.037 | 1.604 | 3.815 | 7.588 | 0.7520 / 0.9360 / 1.0505 |
| 10% B | 2 | 0.2727 | 0.4741 | 0.6416 | 5.699 | 15.505 | 19.119 | 22.746 | 0.2732 / 0.4739 / 0.6416 |
| 10% B | 3 | 0.4409 | 0.6714 | 0.8345 | 1.678 | 8.820 | 12.406 | 16.367 | 0.4385 / 0.6716 / 0.8342 |
| 10% B | 4 | 0.5671 | 0.7903 | 0.9365 | 0.515 | 5.280 | 8.587 | 12.644 | 0.5674 / 0.7896 / 0.9365 |
| 10% B | 5 | 0.6599 | 0.8652 | 0.9954 | 0.165 | 3.223 | 6.152 | 10.215 | 0.6604 / 0.8655 / 0.9951 |
| 10% B | 6 | 0.7290 | 0.9150 | 1.0320 | 0.054 | 1.987 | 4.492 | 8.480 | 0.7280 / 0.9153 / 1.0317 |
| 10% B | 7 | 0.7788 | 0.9487 | 1.0554 | 0.019 | 1.258 | 3.339 | 7.201 | 0.7783 / 0.9487 / 1.0557 |
| 10% B | 8 | 0.8176 | 0.9729 | 1.0713 | 0.007 | 0.809 | 2.505 | 6.223 | 0.8186 / 0.9731 / 1.0710 |
| 10% C | 2 | 0.2795 | 0.4778 | 0.6438 | 5.605 | 15.459 | 19.079 | 22.711 | 0.2803 / 0.4773 / 0.6438 |
| 10% C | 3 | 0.4482 | 0.6765 | 0.8374 | 1.576 | 8.708 | 12.316 | 16.294 | 0.4495 / 0.6768 / 0.8372 |
| 10% C | 4 | 0.5764 | 0.7954 | 0.9395 | 0.463 | 5.132 | 8.460 | 12.549 | 0.5771 / 0.7947 / 0.9395 |
| 10% C | 5 | 0.6699 | 0.8706 | 0.9980 | 0.145 | 3.072 | 5.985 | 10.097 | 0.6711 / 0.8708 / 0.9980 |
| 10% C | 6 | 0.7390 | 0.9199 | 1.0339 | 0.049 | 1.832 | 4.313 | 8.356 | 0.7397 / 0.9199 / 1.0339 |
| 10% C | 7 | 0.7917 | 0.9539 | 1.0569 | 0.018 | 1.100 | 3.115 | 7.051 | 0.7927 / 0.9541 / 1.0569 |
| 10% C | 8 | 0.8311 | 0.9778 | 1.0725 | 0.006 | 0.674 | 2.259 | 6.050 | 0.8298 / 0.9778 / 1.0725 |
| 50% B | 2 | 0.3103 | 0.5979 | 0.7656 | 3.112 | 11.243 | 15.066 | 19.099 | 0.3074 / 0.5979 / 0.7654 |
| 50% B | 3 | 0.6099 | 0.8267 | 0.9644 | 0.375 | 4.253 | 7.436 | 11.577 | 0.6094 / 0.8264 / 0.9641 |
| 50% B | 4 | 0.7366 | 0.9243 | 1.0420 | 0.055 | 1.866 | 4.217 | 8.001 | 0.7375 / 0.9243 / 1.0420 |
| 50% B | 5 | 0.8049 | 0.9727 | 1.0762 | 0.011 | 0.948 | 2.669 | 6.141 | 0.8042 / 0.9727 / 1.0759 |
| 50% B | 6 | 0.8484 | 0.9988 | 1.0920 | 0.003 | 0.531 | 1.847 | 5.061 | 0.8484 / 0.9985 / 1.0923 |
| 50% B | 7 | 0.8779 | 1.0137 | 1.0996 | <0.001 | 0.318 | 1.346 | 4.370 | 0.8770 / 1.0137 / 1.0996 |
| 50% B | 8 | 0.8979 | 1.0232 | 1.1038 | <0.001 | 0.203 | 1.031 | 3.893 | 0.8977 / 1.0232 / 1.1038 |
| 50% C | 2 | 0.5854 | 0.7056 | 0.8198 | 0.012 | 9.110 | 13.697 | 18.275 | 0.5852 / 0.7053 / 0.8198 |
| 50% C | 3 | 0.7949 | 0.8970 | 0.9905 | 0 | 1.125 | 5.148 | 10.539 | 0.7957 / 0.8970 / 0.9902 |
| 50% C | 4 | 0.9111 | 0.9805 | 1.0574 | 0 | 0.094 | 0.640 | 6.259 | 0.9114 / 0.9805 / 1.0576 |
| 50% C | 5 | 0.9624 | 1.0171 | 1.0857 | 0 | 0.017 | 0.108 | 3.745 | 0.9624 / 1.0171 / 1.0857 |
| 50% C | 6 | 0.9851 | 1.0342 | 1.0984 | 0 | 0.004 | 0.031 | 2.229 | 0.9851 / 1.0342 / 1.0984 |
| 50% C | 7 | 0.9963 | 1.0427 | 1.1047 | 0 | 0.001 | 0.010 | 1.327 | 0.9963 / 1.0430 / 1.1047 |
| 50% C | 8 | 1.0024 | 1.0471 | 1.1077 | 0 | <0.001 | 0.004 | 0.794 | 1.0024 / 1.0471 / 1.1077 |

**Random requests from a sliding window**

| Case | k | α at F >1% | α at F >5% | α at F >10% | F(.5) % | F(.8) % | F(.9) % | F(1) % | Median α, 1 / 5 / 10% |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1% B | 2 | 0.1868 | 0.4082 | 0.5908 | 7.369 | 16.842 | 20.270 | 23.717 | 0.1833 / 0.4075 / 0.5903 |
| 1% B | 3 | 0.3560 | 0.6106 | 0.7898 | 2.801 | 10.343 | 13.799 | 17.550 | 0.3560 / 0.6101 / 0.7896 |
| 1% B | 4 | 0.4861 | 0.7351 | 0.8982 | 1.121 | 6.775 | 10.065 | 13.915 | 0.4844 / 0.7351 / 0.8982 |
| 1% B | 5 | 0.5835 | 0.8154 | 0.9629 | 0.464 | 4.595 | 7.625 | 11.541 | 0.5828 / 0.8147 / 0.9631 |
| 1% B | 6 | 0.6553 | 0.8701 | 1.0039 | 0.195 | 3.170 | 5.951 | 9.838 | 0.6550 / 0.8704 / 1.0039 |
| 1% B | 7 | 0.7107 | 0.9080 | 1.0312 | 0.084 | 2.245 | 4.745 | 8.569 | 0.7119 / 0.9077 / 1.0315 |
| 1% B | 8 | 0.7524 | 0.9358 | 1.0503 | 0.036 | 1.614 | 3.831 | 7.596 | 0.7517 / 0.9360 / 1.0503 |
| 1% C | 2 | 0.1868 | 0.4082 | 0.5908 | 7.367 | 16.842 | 20.270 | 23.717 | 0.1833 / 0.4077 / 0.5903 |
| 1% C | 3 | 0.3557 | 0.6104 | 0.7896 | 2.806 | 10.349 | 13.802 | 17.554 | 0.3545 / 0.6096 / 0.7898 |
| 1% C | 4 | 0.4856 | 0.7354 | 0.8984 | 1.124 | 6.766 | 10.056 | 13.912 | 0.4836 / 0.7356 / 0.8987 |
| 1% C | 5 | 0.5835 | 0.8157 | 0.9629 | 0.464 | 4.593 | 7.626 | 11.540 | 0.5820 / 0.8152 / 0.9631 |
| 1% C | 6 | 0.6545 | 0.8699 | 1.0037 | 0.199 | 3.179 | 5.955 | 9.842 | 0.6545 / 0.8704 / 1.0039 |
| 1% C | 7 | 0.7117 | 0.9084 | 1.0315 | 0.084 | 2.239 | 4.727 | 8.559 | 0.7126 / 0.9080 / 1.0315 |
| 1% C | 8 | 0.7527 | 0.9360 | 1.0503 | 0.037 | 1.608 | 3.822 | 7.591 | 0.7517 / 0.9363 / 1.0503 |
| 10% B | 2 | 0.2463 | 0.4663 | 0.6394 | 5.867 | 15.518 | 19.107 | 22.727 | 0.2429 / 0.4663 / 0.6392 |
| 10% B | 3 | 0.4192 | 0.6648 | 0.8325 | 1.886 | 8.907 | 12.449 | 16.374 | 0.4185 / 0.6650 / 0.8323 |
| 10% B | 4 | 0.5479 | 0.7839 | 0.9348 | 0.655 | 5.440 | 8.683 | 12.671 | 0.5474 / 0.7844 / 0.9346 |
| 10% B | 5 | 0.6394 | 0.8586 | 0.9937 | 0.246 | 3.462 | 6.325 | 10.279 | 0.6394 / 0.8584 / 0.9934 |
| 10% B | 6 | 0.7087 | 0.9084 | 1.0305 | 0.094 | 2.242 | 4.730 | 8.586 | 0.7075 / 0.9089 / 1.0305 |
| 10% B | 7 | 0.7598 | 0.9426 | 1.0540 | 0.037 | 1.488 | 3.616 | 7.356 | 0.7605 / 0.9429 / 1.0540 |
| 10% B | 8 | 0.7993 | 0.9673 | 1.0701 | 0.016 | 1.010 | 2.790 | 6.398 | 0.7988 / 0.9675 / 1.0703 |
| 10% C | 2 | 0.2495 | 0.4670 | 0.6394 | 5.859 | 15.534 | 19.120 | 22.737 | 0.2500 / 0.4670 / 0.6387 |
| 10% C | 3 | 0.4221 | 0.6667 | 0.8328 | 1.858 | 8.892 | 12.442 | 16.367 | 0.4226 / 0.6663 / 0.8328 |
| 10% C | 4 | 0.5510 | 0.7861 | 0.9355 | 0.636 | 5.388 | 8.648 | 12.663 | 0.5513 / 0.7854 / 0.9353 |
| 10% C | 5 | 0.6448 | 0.8608 | 0.9939 | 0.237 | 3.396 | 6.266 | 10.274 | 0.6453 / 0.8613 / 0.9944 |
| 10% C | 6 | 0.7151 | 0.9104 | 1.0303 | 0.091 | 2.161 | 4.659 | 8.584 | 0.7158 / 0.9106 / 1.0300 |
| 10% C | 7 | 0.7659 | 0.9443 | 1.0537 | 0.035 | 1.410 | 3.517 | 7.335 | 0.7673 / 0.9446 / 1.0537 |
| 10% C | 8 | 0.8057 | 0.9685 | 1.0693 | 0.015 | 0.940 | 2.706 | 6.390 | 0.8052 / 0.9690 / 1.0696 |
| 50% B | 2 | 0.2688 | 0.5186 | 0.7004 | 4.577 | 13.319 | 16.892 | 20.602 | 0.2664 / 0.5190 / 0.7004 |
| 50% B | 3 | 0.4827 | 0.7388 | 0.9019 | 1.147 | 6.653 | 9.935 | 13.829 | 0.4810 / 0.7388 / 0.9019 |
| 50% B | 4 | 0.6162 | 0.8503 | 0.9919 | 0.351 | 3.733 | 6.525 | 10.340 | 0.6172 / 0.8506 / 0.9922 |
| 50% B | 5 | 0.7019 | 0.9126 | 1.0376 | 0.121 | 2.268 | 4.609 | 8.301 | 0.7017 / 0.9124 / 1.0374 |
| 50% B | 6 | 0.7629 | 0.9517 | 1.0635 | 0.045 | 1.429 | 3.384 | 6.930 | 0.7642 / 0.9517 / 1.0635 |
| 50% B | 7 | 0.8062 | 0.9773 | 1.0793 | 0.018 | 0.937 | 2.563 | 5.955 | 0.8054 / 0.9773 / 1.0793 |
| 50% B | 8 | 0.8396 | 0.9946 | 1.0889 | 0.007 | 0.622 | 1.985 | 5.239 | 0.8401 / 0.9944 / 1.0891 |
| 50% C | 2 | 0.3135 | 0.5449 | 0.7161 | 3.961 | 12.922 | 16.598 | 20.392 | 0.3115 / 0.5439 / 0.7148 |
| 50% C | 3 | 0.5183 | 0.7446 | 0.8984 | 0.845 | 6.604 | 10.063 | 14.103 | 0.5188 / 0.7449 / 0.8982 |
| 50% C | 4 | 0.6355 | 0.8403 | 0.9768 | 0.222 | 3.873 | 6.973 | 11.005 | 0.6343 / 0.8403 / 0.9771 |
| 50% C | 5 | 0.7039 | 0.8926 | 1.0171 | 0.071 | 2.511 | 5.247 | 9.229 | 0.7031 / 0.8923 / 1.0171 |
| 50% C | 6 | 0.7493 | 0.9253 | 1.0413 | 0.026 | 1.728 | 4.156 | 8.044 | 0.7490 / 0.9253 / 1.0413 |
| 50% C | 7 | 0.7822 | 0.9485 | 1.0574 | 0.010 | 1.232 | 3.364 | 7.163 | 0.7810 / 0.9487 / 1.0574 |
| 50% C | 8 | 0.8086 | 0.9653 | 1.0688 | 0.004 | 0.900 | 2.791 | 6.503 | 0.8096 / 0.9656 / 1.0686 |
