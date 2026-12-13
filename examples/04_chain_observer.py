"""What a chain observer can and cannot link, versus the view-key holder."""
import collections
import hashlib
import itertools
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hdshrincs import bitcoin as btc
from hdshrincs import pool

W = 16


def seed(label):
    return hashlib.sha256(label).digest()


def spend_many(signer, count):
    """Return [(dest, witness)] for `count` fast spends from addresses 0..count-1."""
    out = []
    for i in range(count):
        dest = signer.view.address(i)
        msg = hashlib.sha256(b"tx %d" % i).digest()
        wit = signer.spend(i, msg)
        assert pool.verify(dest, msg, wit)
        out.append((dest, wit))
    return out


def windows(wit):
    """Every 16-byte window at every offset."""
    return {wit[j:j + W] for j in range(len(wit) - W + 1)}


def max_overlap(sets_a, sets_b=None):
    """Largest shared-window count over all pairs, plus one example."""
    pairs = (itertools.combinations(sets_a, 2) if sets_b is None
             else itertools.product(sets_a, sets_b))
    best, example = 0, set()
    for a, b in pairs:
        shared = a & b
        if len(shared) > best:
            best, example = len(shared), shared
    return best, example


def report(label, best, example):
    print(f"  {label}: {best}")
    for s in sorted(example)[:5]:
        print(f"    shared window {s.hex()}")


def main():
    params = dict(n=64, k=8, depth=3)
    a = pool.Signer(seed(b"example-04 wallet A"), **params, create=True)
    b = pool.Signer(seed(b"example-04 wallet B"), **params, create=True)
    spends_a, spends_b = spend_many(a, 12), spend_many(b, 12)
    win_a = [windows(w) for _, w in spends_a]
    win_b = [windows(w) for _, w in spends_b]
    print(f"2 wallets x 12 fast spends, {len(spends_a[0][1])}-byte witnesses, "
          f"{len(next(iter(win_a)))} windows each at every byte offset")

    print("\nshared 16-byte windows between any two witnesses")
    report("max within wallet A ", *max_overlap(win_a))
    report("max within wallet B ", *max_overlap(win_b))
    report("max across A and B  ", *max_overlap(win_a, win_b))

    print("\nrevealed leaf position j (byte 1 of a fast witness), 256-anchor wallet")
    big = pool.Signer(seed(b"example-04 big"), n=256, k=8, depth=3, create=True)
    counts, done = collections.Counter(), 0
    for i in range(200):
        try:
            w = big.spend(i, b"tx %d" % i)
        except LookupError:
            continue
        counts[w[1]] += 1
        done += 1
    for j in range(8):
        print(f"  j={j}: {counts[j]:>3}  {'#' * counts[j]}")
    print(f"  {done} spends, uniform would be {done / 8:.1f} per position")

    # The chain shows only the destination being spent. The view holder
    # recomputes addresses and matches them.
    spent = [d for d, _ in spends_a + spends_b]
    for label, signer in (("A", a), ("B", b)):
        known = {signer.view.address(i): i for i in range(100)}
        hits = sorted(known[d] for d in spent if d in known)
        print(f"\nview-key holder of wallet {label}, scanning 100 indexes against 24 spent outputs")
        print(f"  links {len(hits)} spends: indexes {hits}")


if __name__ == "__main__":
    main()
