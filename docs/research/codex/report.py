"""Generate answer.md from the three gzipped CSVs produced by simulate.py."""
from collections import defaultdict
from math import comb, sqrt
from statistics import mean, stdev
from pathlib import Path
import csv
import gzip

from simulate import SIZES, LOADS, TRIALS

def records(name):
    with gzip.open(name+'.csv.gz', 'rt') as f:
        rows = csv.reader(f)
        next(rows)
        yield from rows

curves = defaultdict(list)
samples = defaultdict(list)
groups = defaultdict(list)
for n,k,key,r,i,x in records('curves'):
    n,k,r,i,x = map(int,(n,k,r,i,x))
    a = curves[n,k,key]
    assert len(a) == i-1 and r == TRIALS
    a.append(x)
for n,k,key,*row in records('trials'):
    samples[int(n),int(k),key].append(tuple(map(int,row)))
for n,k,g,*row in records('groups'):
    groups[int(n),int(k),int(g)].append(tuple(map(int,row)))
T = TRIALS
for (n,k,key),rows in samples.items():
    assert len(rows)==T
    for j,p in enumerate(LOADS,1):
        assert sum(r[j] for r in rows)==curves[n,k,key][(p*n+50)//100-1]

def first(n,k,key):
    return next((i for i,x in enumerate(curves[n,k,key],1)
                 if 5*(i*T-x)>=4*n*T and 20*x<=i*T), None)

def f(n,k,key,i):
    return 100*curves[n,k,key][i-1]/(T*i)

def summarize(n,k,key):
    rows = samples[n,k,key]
    vals = [100*(r[5]-(4*n+4)//5)/r[5] for r in rows if r[5]]
    return (len(vals), mean(vals) if vals else None,
            stdev(vals)/sqrt(len(vals)) if len(vals)>1 else None,
            100*mean(r[6] for r in rows))

patterns = [('Immediate',''),('FIFO 1%','F1'),('FIFO 10%','F10'),('FIFO 50%','F50'),
            ('Random 1%','R1'),('Random 10%','R10'),('Random 50%','R50'),
            ('All N','All'),('All 9N/8','Long'),('Offline','D')]

def policies(pat):
    if pat=='D': return ['D']
    if not pat: return ['A']
    return ['A',pat+'B',pat+'C']

def winner(n,pat,ks=range(2,9)):
    assert first(n,1,"A") is None
    for k in ks:
        passing = [key for key in policies(pat) if first(n,k,key)]
        if passing:
            key = min(passing, key=lambda x: f(n,k,x,first(n,k,x)))
            return k,key
    raise ValueError((n,pat))

lines = []
def prose(s):
    lines.extend([s.strip(),''])

def table(headers, rows, left=1):
    def write(row):
        assert len(row) == len(headers)
        lines.append('| ' + ' | '.join(map(str,row)) + ' |')
    write(headers)
    write(['---']*left + ['---:']*(len(headers)-left))
    for row in rows:
        write(row)
    lines.append('')

def percent(x):
    return '0' if x==0 else ('<0.001' if x<0.0005 else f'{x:.3f}')

def curves_table(n, entries):
    def values(k,key):
        if k=='N':
            return [f'{(100*n//(100-p)+1)/n:.4f}' for p in (1,5,10)]+[0]*4+['same']
        totals = curves[n,k,key]
        out = []
        for p in (1,5,10):
            i = next((i for i,x in enumerate(totals,1) if 100*x > p*i*T),None)
            out.append(f'{i/n:.4f}' if i else '—')
        for p in LOADS:
            out.append(percent(f(n,k,key,(p*n+50)//100)))
        return out+[' / '.join(crossing_median(n,key,k,p) for p in range(3))]
    table(['Case','k','α at F >1%','α at F >5%','α at F >10%','F(.5) %','F(.8) %','F(.9) %','F(1) %','Median α, 1 / 5 / 10%'],
          ([name,k,*values(k,key)] for name,key,ks in entries for k in ks),2)

def crossing_median(n,key,k,p):
    vals = sorted(r[7+p] or 2*n for r in samples[n,k,key])
    m = vals[(T-1)//2]
    return f'{m/n:.4f}' if m<=9*n//8 else '—'

def recommendations():
    rows = []
    for name,p in patterns:
        row=[name]
        for n in SIZES:
            k,key=winner(n,p)
            i=first(n,k,key)
            row += [f'{k}{key[-1]} · {i/n:.4f} · {f(n,k,key,i):.2f}%']
        row.append(' / '.join(str(winner(n,p,[2,3,4,8])[0]) for n in SIZES))
        rows.append(row)
    table(['Pattern','256','1024','4096','Listed k only'],rows)
    rows=[]
    for name,p in patterns:
        row=[name]
        for n in SIZES:
            k,key=winner(n,p)
            count,m,se,good=summarize(n,k,key)
            assert count==T
            row.append(f'{m:.2f} ± {1.96*se:.2f} · {good:.1f}%')
        rows.append(row)
    return rows

def share_prob(n,k,g,r):
    return sum((-1)**(j+1)*comb(r,j)*(comb(k,j)/comb(n,j))**g
               for j in range(1,min(k,r)+1))

def group_table():
    rows=[]
    def fmt(x):
        return f'{x:.5g}' if x else '0'
    for n in SIZES:
        for g in (2,4):
            for k in (4,8):
                data = groups[n,k,g]
                assert len(data)==T
                shared,gross,net,avoided,misses = (sum(r[j] for r in data) for j in range(1,6))
                assert gross==net+avoided and gross==shared*(g-1)
                rows.append([n,g,k,fmt(100*share_prob(n,k,g,n)),fmt(100*share_prob(n,k,g,round(n/5))),
                             shared,fmt(100*shared*g/(n*T)),fmt(100*gross/(n*T)),
                             fmt(100*net/(n*T)),fmt(100*avoided/(n*T))])
    for g in (2,4):
        rows.append(['all',g,'N',100,100,'all',100,100-100//g,100-100//g,0])
    table(['N','g','k','Fresh %','20% free %','Shares','Share %','Gross %','Net %','Avoided pp'],rows)

def appendix():
    ks=(2,3,4,5,6,7,8)
    for n in SIZES:
        prose(f'### Pool of {n}')
        prose('A and D apply to every pattern. Use A for every online policy at W = 1. The first and last rows cover every policy at k = 1 and k = N.')
        curves_table(n,[('All policies','A',[1]),('A','A',ks),('D','D',ks),('All policies','A',['N'])])
        prose('**All funded before the first request**')
        curves_table(n,[(name+' '+b,p+b,ks) for p,name in [('All','N'),('Long','9N/8')] for b in 'BC'])
        prose('**B at batch end when the batch size itself varies**')
        table(['k','F(.5) %','F(.8) %','F(.9) %','F(1) %'],
              ([k]+[percent(f(n,k,'End'+str(p) if p!=100 else 'AllB',(p*n+50)//100)) for p in LOADS] for k in ks))
        for letter,label in [('F','FIFO'),('R','Random')]:
            prose(f'**{label} requests from a sliding window**')
            curves_table(n,[(f'{w}% {b}',f'{letter}{w}{b}',ks) for w in (1,10,50) for b in 'BC'])

def exact_hit(n,k):
    """E[time] and P(F <= .05 at first 80% utilization) for A."""
    h=(4*n+4)//5
    probs=[1.0]+[0.0]*(h//19)
    duration=0
    for s in range(h):
        p=comb(s,k)/comb(n,k)
        duration+=1/(1-p)
        # Truncated convolution with P(f failures before success)=(1-p)p^f.
        prev=0
        for i,x in enumerate(probs):
            prev=probs[i]=(1-p)*x+p*prev
    return duration/n, min(1.0, sum(probs))

def theory():
    prose(r"""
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
""")
    def hit_percent(n,k):
        x=100*exact_hit(n,k)[1]
        if x<0.0005:
            return '<0.001'
        if x>99.9995:
            return '>99.999'
        return f'{x:.3f}'
    rows=[]
    for k in range(1,9):
        a=sum(.8**(j*k+1)/(j*k+1) for j in range(500))
        rows.append([k,f'{a:.5f}',f'{100*(1-.8/a):.3f}']+[hit_percent(n,k) for n in SIZES])
    table(['k','α at u=.8','F % limit','P 256 %','P 1024 %','P 4096 %'],rows)
    prose(r"""
### B and C with future requests hidden

B decrements the current item's counts before comparing unused candidates. It counts every other funded item containing that token. A random ordering within each set breaks ties. The remaining sets and used tokens become correlated. Substituting $u^k$ for the next fallback probability would discard the information B uses.

C processes funding events in arrival order. It finds a shortest augmenting path from each new item, exploring candidates in random order. Earlier reservations survive unless reassignment is needed to increase cardinality. One augmentation suffices since a single new item increases the optimum by at most one.

On a request, C consumes the reserved token. If the item is unmatched but has an unused candidate, that candidate must be reserved by another item. C transfers the reservation and immediately spends it. This keeps the matching maximum before deletion and never falls back voluntarily. Removing both ends of a matched edge leaves a maximum matching, since a larger remainder plus that edge would improve the old optimum. An unmatched item with no candidate can simply be removed. This implements reoptimization without solving from scratch. The code caches failed searches only when all reached owners are confined to already reserved or consumed tokens. Future arrivals add no tokens, and a spent reservation disappears with its token.

With no further arrivals C therefore achieves D's **total** for any spend order. Its prefixes can differ from D. For example, on four tokens let A₁ and A₂ each have {1,2} and A₃ and A₄ each have {1,3}. A maximum matching can reserve 1, 2 and 3 for A₁, A₂ and A₃. If the requests start A₁, A₃, A₄, C spends 1 and 3, then falls back. D can cover this prefix with 2, 1 and 3. Both serve three of the four in total. This is why the experiment specifies both batch size and matching tie rules.
""")
    prose(r"""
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
""")

def grouped():
    prose(r"""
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
""")
    group_table()
    prose(r"""
At k = 8, pairs saved **3.56% of the pool net** for N = 256, falling to **0.19%** for N = 4096. Groups of four shared only ten times across the finite-k experiments, all at N = 256 and k = 8.

For the rare four-item cases a simulated zero can be uninformative. Even without simulating, the mean share probability over this workload lies between the average of $P_{g,k}(N-ig)$ over $i=0,\ldots,N/g-1$ and $P_{g,k}(N)$. Before group i at most ig tokens have been spent. Multiplying these bounds by $(g-1)/g$ bounds gross savings as a fraction of the pool.
""")
    table(['N','k','Mean share probability, g = 4','Expected gross tokens saved per N items'],
          ([n,k,f'{lo:.3g} to {hi:.3g}',f'{lo*3*n/4:.3g} to {hi*3*n/4:.3g}']
           for n in SIZES for k in (4,8)
           for lo,hi in [(mean(share_prob(n,k,4,r) for r in range(4,n+1,4)),share_prob(n,k,4,n))]))
    prose(r"""
For k = N every group shares until the Nth group consumes the last token. This serves gN items before exhaustion, saving 50% or 75% of tokens per item. Beyond that point entire groups fall back. At item load $\alpha$ on group boundaries the cumulative item fallback fraction is $\max(0,1-g/\alpha)$.
""")

def method():
    prose(r"""
## Experiment and conventions

* Each funded item has an independent uniformly sampled k-subset without replacement within the item. Funding and request selection are independent of these sets. Unfunded items have no effect. This is a random workload. Adversarial ordering or selecting funded items by their token sets could change the results.
* **Immediate** has W = 1. **FIFO** spends the oldest of W and refills with one new independent item. **Random** chooses uniformly among W and refills the same way. All rolling windows start full, without draining at the measurement horizon. The actual widths for 1%, 10%, 50% are (3, 26, 128), (10, 102, 512), (41, 410, 2048) in ascending N.
* **All N** funds N items before any spend and requests them in a random permutation. **All 9N/8** repeats with a larger fixed batch so even the 10% crossing is observed. These are separate workloads. The controller never sees future request order. For a batch ending exactly at each checkpoint, use the separate batch-end B table, the A curve and the D curve for C. A batch that stops at one checkpoint cannot define a first crossing along a different batch.
* **A** is uniform unused, **B** least-contended, **C** maximum matching, **D** offline optimum for the prefix. D may rearrange assignments to evaluate the bound. The online policies never change a spent token. To pair comparisons, each trial uses the same item sets in request order for every workload. Independent scheduling maps them to funding slots. The algorithms only access items as funded. Random order within a sampled set supplies the tie breaker.
* All rolling and reference curves run to $9N/8$. No pool can serve more than N individual requests, so all three limits must have been crossed by then. The all-N batch stops at 1. For that batch a dash means **no crossing through 1**. A and D are shown once on their longer horizon. Ignore crossings after 1 when using them for the shorter batch.
""")

def reproducibility():
    prose(r"""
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
""")

def main():
    prose(r"""
# Single-use token allocation

**The smallest k depends on how much of the workload is visible.** Across all three pool sizes, the mean target takes **6** choices for immediate spends or a 1% window, **5** for a 10% window, and **3** for a known N-item batch. With a 50% window it takes **3 under FIFO** and **4 under uniform random requests**. If restricted to the original choices {1, 2, 3, 4, 8, N}, use **8** wherever 5 or 6 is needed.

[Recommendations](#recommendations) · [Experiment](#experiment-and-conventions) · [Analysis](#why-these-numbers-arise) · [Groups](#grouped-spends) · [Reproduction](#reproduction-and-checks) · [Full tables](#fallback-tables) · [256](#pool-of-256) · [1024](#pool-of-1024) · [4096](#pool-of-4096)

## Recommendations

I require **mean utilization ≥ 80% and mean cumulative fallbacks ≤ 5% at the same spend count**. For individual spends, $u=\alpha(1-F)$. For example, at N = 4096 and k = 5, A has only 4.76% fallbacks at load 0.8, but has used just 76.2% of the pool. By the time mean utilization reaches 80%, fallbacks have risen to 6.28%. With 5% fallbacks it takes load 0.8421 to reach the target.

I scanned every spend count, then chose the smallest k with a qualifying count. Among policies passing at that k the table shows the lowest measured F at their respective first qualifying counts. Small differences can be sampling noise. Each cell gives **k and policy · load · cumulative fallbacks**. A picks randomly, B picks the least-contended token, C maintains a maximum matching and D is the offline bound. The last column restricts k to the original list, ordered by N.
""")
    risk=recommendations()
    prose("""
* **1% window.** A at k = 6 already passes. B and C give similar small improvements. There is little reason to maintain a matching here just to meet the mean target.
* **10% window.** Both B and C pass at k = 5. At N = 4096 even the better of the two at k = 4 misses about 7% when mean utilization first reaches 80%.
* **50% window.** At N = 4096 with FIFO and k = 3, C gives 1.44% versus B's 5.66%. With random requests and k = 4, B gives 4.71% versus C's 5.08%. Maximizing the current matching size does not optimize the next random prefix. FIFO favors C's preservation of previously matched items.
* **Known batch.** Use C at k = 3 for N items. Increasing the batch to 9N/8 changes which future items compete for tokens. At N = 4096, C at k = 3 then gives 6.48% at 80% use. The best tested minimum becomes k = 4 with B. Knowing the batch size matters.

### How often an individual run passes

These are **mean F at first reaching 80% use ± approximate 95% Monte Carlo half-width, in percentage points · percentage of trials that met both limits at some point**. Each row uses the selection above. All selected runs reached 80%. The interval is 1.96 sample standard errors across trials at their own stopping times. It estimates uncertainty in the mean. Individual runs vary more. A run can recover from an earlier crossing. The hit test allows this.
""")
    table(['Pattern','256','1024','4096'],risk)
    prose("""
The mean target gives no per-run guarantee. For example, 4B with random requests and a 50% window passed in only 60.8% of N = 256 trials. Even a measured 100% is finite-sample evidence. For an absolute guarantee under arbitrary draws, all items could have the same k-set. At least ⌈0.8N⌉ choices are then necessary, and that many suffice because every item has a free candidate until that many successes.
""")
    method()
    theory()
    grouped()
    reproducibility()
    prose("""
## Fallback tables

The first three numerical columns give **load α at the first strict crossing of the trial-mean cumulative fraction**. The next four give mean cumulative fallback **percent** at the nearest integer spend counts to 0.5N, 0.8N, 0.9N and N. The final column gives **median first-crossing loads across individual trials** in the same 1%, 5%, 10% order. It is the first load by which at least half the trials have crossed. A dash means the indicated crossing was not observed by the horizon, or fewer than half crossed for a median. A displayed zero means no observed misses at that point. Small positive percentages are flagged or rounded. The k = N row is exact.

Crossing the mean curve and taking a median of crossings answer different questions. One early miss in the first 99 spends immediately breaks 1% in that run, even if later successes bring it back below 1%. The simulation checks every spend before rounding loads to four decimals.
""")
    appendix()
    Path('answer.md').write_text('\n'.join(lines),encoding='utf-8')

if __name__ == '__main__':
    main()
