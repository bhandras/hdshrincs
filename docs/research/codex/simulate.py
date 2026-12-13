#!/usr/bin/env python3
"""Finite single-use allocation experiment. Python 3.9+, standard library only."""
import argparse
import csv
import gzip
import random
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import accumulate
from pathlib import Path

SIZES = (256, 1024, 4096)
SEED = 20261213
TRIALS = 1024
WINDOWS = (1, 10, 50)
LOADS = (50, 80, 90, 100)


def seed_for(n, k, trial):
    return ((SEED * 10000 + n) * 10 + k) * 1000000 + trial


def naive(edges, n):
    """Random order within each set supplies a fresh uniform tie break."""
    used = bytearray(n)
    fail = bytearray(len(edges))
    for i, e in enumerate(edges):
        for t in e:
            if not used[t]:
                used[t] = 1
                break
        else:
            fail[i] = 1
    return fail


def least(edges, n, arrivals, w, length):
    """edges are indexed in request order. arrivals lists their funding order."""
    count = [0] * n
    used = bytearray(n)
    for j in arrivals[:w]:
        for t in edges[j]:
            count[t] += 1
    fail = bytearray(length)
    for i in range(length):
        low, best = w, -1
        for t in edges[i]:
            count[t] -= 1
            if not used[t] and count[t] < low:
                low, best = count[t], t
        if best < 0:
            fail[i] = 1
        else:
            used[best] = 1
        if i + w < len(arrivals):
            for t in edges[arrivals[i + w]]:
                count[t] += 1
    return fail


class Matching:
    """Maximum matching. -1 = free, -2 = consumed. No future order comparisons."""
    def __init__(self, edges, n):
        self.edges = edges
        self.owner = [-1] * n
        self.mate = [-1] * len(edges)
        self.closed = bytearray(n)
        self.seen = [-1] * n
        self.parent = [-1] * n

    def add(self, root):
        """One shortest augmenting path suffices after adding one item."""
        owner, mate = self.owner, self.mate
        edges, closed = self.edges, self.closed
        seen, parent = self.seen, self.parent
        queue = [root]
        for j in queue:
            for t in edges[j]:
                if closed[t] or seen[t] == root:
                    continue
                seen[t] = root
                parent[t] = j
                if owner[t] == -1:
                    while t != -1:
                        j = parent[t]
                        owner[t] = j
                        mate[j], t = t, mate[j]
                    return True
                queue.append(owner[t])
        # Every reached token is reserved. Its owner has no way out of
        # this set plus previously closed tokens. Spending only removes
        # such a token together with its reservation, never freeing it.
        for j in queue[1:]:
            closed[mate[j]] = 1
        return False

    def spend(self, i):
        """If unmatched, swap with a reserving item before consuming."""
        t = self.mate[i]
        if t < 0:
            for t in self.edges[i]:
                if self.owner[t] != -2:
                    assert self.owner[t] >= 0
                    self.mate[self.owner[t]] = -1
                    break
            else:
                return 1
        self.mate[i] = -1
        self.owner[t] = -2
        self.closed[t] = 1
        return 0


def online(edges, n, arrivals, w, length):
    state = Matching(edges, n)
    for j in arrivals[:w]:
        state.add(j)
    fail = bytearray(length)
    for i in range(length):
        fail[i] = state.spend(i)
        if i + w < len(arrivals):
            state.add(arrivals[i + w])
    return fail


def offline(edges, n):
    """Cardinality increments give optimal successes for every prefix."""
    state = Matching(edges, n)
    return bytearray(not state.add(j) for j in range(len(edges)))


def schedule(w, length, rng):
    """Assign request-indexed iid edges to funding slots by random removal."""
    slots = list(range(w))
    order = [None] * (length + w - 1)
    for i in range(length):
        pos = rng.randrange(w)
        order[slots[pos]] = i
        slots[pos] = i + w
    # Assign the never-requested items contiguous unused indices.
    for j, slot in enumerate(s for s in slots if s < len(order)):
        order[slot] = length + j
    return order


def group_trial(edges, n, g, base):
    """Immediate groups. Share if possible, otherwise serve sequentially."""
    used = bytearray(n)
    shared = misses = 0
    for i in range(0, n, g):
        common = set(edges[i]).intersection(*edges[i+1:i+g])
        if common:
            for t in edges[i]:
                if t in common and not used[t]:
                    used[t] = 1
                    shared += 1
                    break
            else:
                common.clear()
        if not common:
            for j in range(i, i + g):
                for t in edges[j]:
                    if not used[t]:
                        used[t] = 1
                        break
                else:
                    misses += 1
    gross = shared * (g - 1)
    assert sum(used) == n - gross - misses
    return shared, gross, n - base - sum(used), base - misses, misses


def trial(n, k, index):
    seed = seed_for(n, k, index)
    rng = random.Random(seed)
    timing = random.Random(-seed - 10**19)
    length = 9*n//8
    edges = [rng.sample(range(n), k) for _ in range(length + n//2 - 1)]
    a = naive(edges[:length], n)
    d = offline(edges[:length], n) if k > 1 else a
    curves = {'A': a, 'D': d}
    groups = {}
    if k in (4, 8):
        for g in (2, 4):
            groups[g] = group_trial(edges, n, g, sum(a[:n]))
    if k > 1:
        for pct in WINDOWS:
            w = (n*pct + 50)//100
            for kind, order in [('F', range(length+w-1)),
                                ('R', schedule(w, length, timing))]:
                name = kind + str(pct)
                curves[name+'B'] = least(edges, n, order, w, length)
                curves[name+'C'] = online(edges, n, order, w, length)
        # One N-item batch, and a longer batch to study horizon sensitivity.
        for h, name in [(n, 'All'), (length, 'Long')]:
            order = list(range(h))
            timing.shuffle(order)
            curves[name+'B'] = least(edges, n, order, h, h)
            curves[name+'C'] = online(edges, n, order, h, h)
            assert sum(curves[name+'C']) == sum(d[:h])
        # For a fresh batch ending at each checkpoint B sees a different graph.
        for pct in (50, 80, 90):
            h = (n*pct + 50)//100
            curves['End'+str(pct)] = least(edges, n, range(h), h, h)
    return curves, groups


def simulate_cell(args):
    n, k, trials = args
    totals, metrics, group = {}, defaultdict(list), defaultdict(list)
    target = (4*n + 4)//5
    for b in range(trials):
        curves, groups = trial(n, k, b)
        for g, row in groups.items():
            group[g].append(row)
        upper = list(accumulate(curves['D']))
        for key, fail in curves.items():
            if key not in totals:
                totals[key] = [0] * len(fail)
            cum = list(accumulate(fail))
            if key not in ('A','D'):
                assert all(x >= y for x, y in zip(cum, upper))
            totals[key] = list(map(int.__add__, totals[key], cum))
            if key.startswith('End'):
                continue
            t = target
            while t <= len(cum) and t - cum[t-1] < target:
                t = target + cum[t-1]
            # Can a run meet both criteria at any point? A later clean
            # streak can restore the fraction after first hitting 80%.
            good = any(20*cum[j-1] <= j for j in range(t, min(len(cum),20*n//19)+1))
            checks = [cum[(n*p+50)//100-1] for p in LOADS]
            crossings = [0, 0, 0]
            level = 0
            for j, x in enumerate(cum, 1):
                while level < 3 and 100*x > (1, 5, 10)[level]*j:
                    crossings[level] = j
                    level += 1
                if level == 3:
                    break
            metrics[key].append((*checks, t if t <= len(cum) else 0, int(good), *crossings))
    return n, k, totals, metrics, group


def brute(edges, active, available):
    """Independent tiny-instance optimum by subset DP."""
    masks = {0}
    for i in active:
        masks |= {m | (1 << t) for m in masks for t in edges[i] if t in available}
    return max(bin(m).count('1') for m in masks)


def check():
    rng = random.Random(217)
    for _ in range(400):
        n = rng.randrange(2, 9)
        edges = [rng.sample(range(n), rng.randint(1, n)) for _ in range(16)]
        w = rng.randrange(1, 8)
        order = schedule(w, 17-w, rng)
        assert sorted(order) == list(range(16))
        state = Matching(edges, n)
        active, free = set(), set(range(n))
        def verify():
            assert sum(x >= 0 for x in state.owner) == brute(edges, active, free)
            for i, t in enumerate(state.mate):
                if t >= 0:
                    assert i in active and t in free and t in edges[i] and state.owner[t] == i
        for j, item in enumerate(order):
            active.add(item)
            state.add(item)
            verify()
            if j >= w - 1:
                i = j - w + 1
                active.remove(i)
                old = free.copy()
                miss = state.spend(i)
                free = {t for t, x in enumerate(state.owner) if x != -2}
                assert miss == (not old.intersection(edges[i]))
                assert len(old - free) == 1 - miss and (old - free).issubset(edges[i])
                verify()
        for h in range(1, 17):
            assert h - sum(offline(edges[:h], n)) == brute(edges, range(h), set(range(n)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--trials', type=int, default=TRIALS)
    parser.add_argument('--workers', type=int, default=6)
    parser.add_argument('--out', type=Path, default=Path('.'))
    args = parser.parse_args()
    start = time.monotonic()
    check()
    print('Tiny matching checks passed.', flush=True)
    args.out.mkdir(exist_ok=True, parents=True)
    cells = [(n,k,args.trials) for n in reversed(SIZES) for k in range(8,0,-1)]
    with ProcessPoolExecutor(args.workers) as pool, \
         gzip.open(args.out/'curves.csv.gz','wt',newline='',compresslevel=5) as cf, \
         gzip.open(args.out/'trials.csv.gz','wt',newline='') as tf, \
         gzip.open(args.out/'groups.csv.gz','wt',newline='') as gf:
        c, t, g = map(csv.writer,(cf,tf,gf))
        c.writerow(['N','k','policy','trials','spends','total_fallbacks'])
        t.writerow(['N','k','policy','trial','m50','m80','m90','m100','first80','ever_met','gt1','gt5','gt10'])
        g.writerow(['N','k','g','trial','shared','gross','net','avoided','misses'])
        for n,k,totals,metrics,group in pool.map(simulate_cell,cells):
            for key, values in totals.items():
                c.writerows((n,k,key,args.trials,i,x) for i,x in enumerate(values,1))
            for key, values in metrics.items():
                t.writerows((n,k,key,i,*row) for i,row in enumerate(values))
            for size, values in group.items():
                g.writerows((n,k,size,i,*row) for i,row in enumerate(values))
            print(n,k,round(time.monotonic()-start,2),'s',flush=True)


if __name__ == '__main__':
    main()
