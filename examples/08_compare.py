"""First-spend costs for a list of independent roots and a shared anchor pool.

Python 3.12, standard library only. Run from the repository root.
"""
import argparse
from math import comb
from pathlib import Path
import sys
from random import Random

PLAIN = 607  # Estimated first witness for a plain SHRINCS leaf.
FALLBACK = 5886
SEED = 20261214
TRIALS = 4096
SPENDS = (20, 32, 50, 64, 100, 256, 512, 1000)


def expected_rates(n, k, limit):
    """Cumulative fallback fraction after each distinct first spend.

    With `a` occupied anchors, all k candidates are occupied with probability
    C(a,k)/C(n,k). Success increases occupancy by one. Failure leaves it fixed.
    """
    miss = [comb(a, k) / comb(n, k) for a in range(n + 1)]
    mass = [1.0] + [0.0] * n
    failures = 0.0
    for requests in range(1, limit + 1):
        next_mass = [0.0] * (n + 1)
        for a, probability in enumerate(mass):
            fallback = probability * miss[a]
            failures += fallback
            next_mass[a] += fallback
            if a < n:
                next_mass[a + 1] += probability - fallback
        mass = next_mass
        yield failures / requests


def simulate(n, k, checkpoints, trials, seed):
    """Draw independent candidate sets and pick uniformly among free anchors."""
    rng = Random(seed)
    totals = dict.fromkeys(checkpoints, 0)
    limit = max(checkpoints)
    for _ in range(trials):
        taken = set()
        for request in range(1, limit + 1):
            if len(taken) < n:
                free = [a for a in rng.sample(range(n), k) if a not in taken]
                if free:
                    taken.add(rng.choice(free))
            if request in totals:
                totals[request] += request - len(taken)
    return {s: totals[s] / (s * trials) for s in checkpoints}


def mean_bytes(k, rate):
    """One extra 32-byte sibling per doubling of the candidate count."""
    fast = 753 + 32 * ((k.bit_length() - 1) - 3)
    return fast + (FALLBACK - fast) * rate


def plot(path):
    """Draw the expected witness sizes with fixed scales for direct comparison."""
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 840 390" role="img">',
        '<title>Mean witness bytes per input for first spends from distinct addresses</title>',
        '<rect width="840" height="390" fill="white"/>',
        '<g font-family="sans-serif" font-size="15" fill="#24354c">',
        '<text x="68" y="26" font-weight="bold">Mean witness bytes per input</text>',
    ]

    def x(s):
        return 68 + 600 * s / 512

    def y(size):
        return 328 - size * 0.047

    for size in range(0, 6001, 1000):
        svg.append(f'<path d="M68 {y(size)}h600" stroke="#dbe2ea"/>')
        svg.append(f'<text x="58" y="{y(size)+5}" text-anchor="end">{size:,}</text>')
    for s in range(0, 513, 64):
        svg.append(f'<text x="{x(s)}" y="350" text-anchor="middle">{s}</text>')
    svg.append('<text x="368" y="379" text-anchor="middle">Distinct addresses spent from</text>')
    for n, color in [(64, "#006c69"), (256, "#7441ae")]:
        rates = expected_rates(n, 8, 512)
        sizes = [mean_bytes(8, r) for r in rates]
        points = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(sizes, 1))
        svg.append(f'<polyline points="{points}" stroke="{color}" stroke-width="3" fill="none"/>')
        svg.append(f'<text x="680" y="{y(sizes[-1])+5}" fill="{color}">{n} anchors</text>')
    svg.append(f'<path d="M68 {y(PLAIN)}h600" stroke="#994414" stroke-width="2" stroke-dasharray="6 4"/>')
    svg.append(f'<text x="680" y="{y(PLAIN)+5}" fill="#994414">List (estimate)</text>')
    path.write_text("\n".join(svg + ["</g></svg>", ""]))


def benchmark():
    """Compare CPU time on fresh synthetic seeds. Run once in a new process."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from hashlib import sha256, sha512
    from time import process_time
    from hdshrincs import hashonly as hd, p2mr
    from hdshrincs.vendor import shrincs as ref

    start = process_time()
    for i in range(8):
        seed = sha512(b"demo" + bytes([i])).digest()[:48]
        _, pk = ref.shrincs_keygen(seed, bytes([ref.FXMSS_SHAPE_UNBALANCED, 3]))
        script = bytes([49, p2mr.FLAG_SHRINCS]) + pk + bytes([p2mr.OP_CHECKSIG])
        p2mr.leaf_hash(script, p2mr.MUX_LEAF)
    print(f"8 independent roots: {process_time() - start:.3f} CPU seconds")
    start = process_time()
    view = hd.Signer(sha256(b"public demo seed").digest(), create=True).view
    print(f"HD setup: {process_time() - start:.3f} CPU seconds")
    start = process_time()
    for i in range(1000):
        view.script_pubkey(i)
    print(f"1,000 output scripts: {process_time() - start:.3f} CPU seconds")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plot", type=Path, help="write the expected-cost chart as SVG")
    parser.add_argument("--timings", action="store_true", help="time the reference code")
    args = parser.parse_args()
    if args.plot:
        plot(args.plot)
    if args.timings:
        benchmark()
    observed = simulate(64, 8, SPENDS, TRIALS, SEED)
    print("spends  expected  simulated  mean witness bytes per input")
    for s, rate in enumerate(expected_rates(64, 8, max(SPENDS)), 1):
        if s in observed:
            print(f"{s:6}  {rate:10.5%}  {observed[s]:9.3%}  {mean_bytes(8, rate):8.1f}")
