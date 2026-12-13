This is a combinatorics / probability question (balls-into-bins with limited choices, online bipartite matching) with a small simulation. It models a resource-allocation step in a deterministic wallet design for hash-based post-quantum signatures. Pure math plus a Python simulation; nothing else.

## Model

There is a pool of N single-use tokens. Items (think "payment addresses") are created over time. Each item i is assigned, at creation, a uniformly random set of k distinct tokens out of N (k is a small constant; also consider the degenerate case k = N where every item may use any token).

Only some items become "funded". Each funded item must later be "spent" exactly once. Spending item i consumes one unused token from i's k-set. If none of i's k tokens is unused, the spend "falls back" to an expensive path (it does not consume a token).

The controller (the wallet) knows, at any time, the full set of currently funded-but-unspent items and their k-sets, and which tokens are used. It does not know future funded items or the order in which the user will ask to spend. When asked to spend item i it must choose the token immediately and irrevocably.

Variant B ("grouped spends"): a spend request names a group of g items at once (inputs of one transaction). The group may share a single token if that token is in the k-set of every item in the group; otherwise each item uses its own token. Tokens are still single-use across groups.

## Questions

1. For k ∈ {1, 2, 3, 4, 8, N}, what fraction of spends falls back, as a function of load α = (number of spends so far)/N, under:
   (a) naive policy: pick a uniformly random unused token from the item's set;
   (b) "least-contended" policy: pick the unused token that appears in the fewest k-sets of the other currently funded-unspent items;
   (c) matching policy: maintain a maximum bipartite matching between currently funded-unspent items and unused tokens, and spend along it (re-optimizing after each arrival/spend);
   (d) offline optimum (all funded items known up front) as an upper bound — relate this to the known k-ary cuckoo hashing / random k-XORSAT orientation thresholds (≈0.5, 0.918, 0.977 for k = 2, 3, 4) and cite them.
2. Simulate with N ∈ {256, 1024, 4096}, several arrival/spend patterns: (i) all funded items known before any spend; (ii) steady state with a sliding window of W funded-unspent items for W/N ∈ {0.01, 0.1, 0.5}; (iii) FIFO spend immediately after funding (window 1). Report the load α at which the cumulative fallback fraction first exceeds 1%, 5%, 10%, and the fallback fraction at α = 0.5, 0.8, 0.9, 1.0.
3. Closed forms or good approximations where available (e.g. policy (a) with window 1 is a simple ODE: a token set is fully used with probability u^k where u is the used fraction).
4. Variant B: for g ∈ {2, 4} and k ∈ {4, 8, N}, how often can a group share one token, and how much pool capacity does that save?
5. Recommendation table: for a target of "at most 5% fallbacks while using at least 80% of the pool", which (k, policy) is the smallest k that works in each arrival pattern?

Write a self-contained Python 3 simulation (standard library only, or numpy if available) in the current directory, run it, and write results plus analysis to `answer.md` in the current directory. Keep run time under about 10 minutes. State random seeds and number of trials.
