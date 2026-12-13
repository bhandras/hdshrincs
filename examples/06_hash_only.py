"""Hash-only mode: the fallback leaf is a SHRINCS key, so no proof and no second opcode.

Key leaves use CHECKSIGMUX with a HYPOTHETICAL scheme flag: CHECKSIGMUX
assigns none yet. The signatures
are the SHRINCS draft's, made with its reference code, which takes about ten
seconds per stateless signature in Python. The funding outpoint is fake. Nothing here talks to a node.
Synthetic seed only.
"""
import hashlib
import itertools
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hdshrincs import bitcoin as btc
from hdshrincs import hashonly as ho
from hdshrincs import p2mr
from hdshrincs import pool

SEED = hashlib.sha256(b"example-06").digest()
PARAMS = dict(n=16, k=8, depth=1, m=4)
FUNDED, PAYMENT, FEE = 100_000, 60_000, 2_000
COIN = hashlib.sha256(b"fake regtest funding tx").digest()
PROOF_FALLBACK_WITNESS = 4_419      # measured in examples/05_p2mr.py (needs ./build.sh)


def tx_digest(view, i):
    """What a signature of a fake one-input spend of address i commits to."""
    tx = btc.Tx(2, [btc.TxIn(COIN, i)],
                [btc.TxOut(PAYMENT, b"\x51\x20" + bytes(range(32))),
                 btc.TxOut(FUNDED - PAYMENT - FEE, view.script_pubkey(i + 100))], 0)
    return btc.TxContext(tx, 0, (btc.TxOut(FUNDED, view.script_pubkey(i)),))


def show_stack(stack, labels):
    for label, item in zip(labels, stack):
        print(f"    {label:<18}{len(item):>5} bytes (+{len(btc.varint(len(item)))} length)")
    print(f"    witness total     {p2mr.witness_size(stack)} bytes")


def annotate(script):
    print(f"    leaf script {script.hex()}")
    print(f"      {script[:1].hex()}  push 16")
    print(f"      {script[1:17].hex()}  blind, a per-address nonce")
    print(f"      {script[17:18].hex()}  OP_DROP")
    print(f"      {script[18:19].hex()}  push 49")
    print(f"      {script[19:20].hex()}  CHECKSIGMUX scheme flag, SHRINCS (hypothetical value)")
    print(f"      {script[20:36].hex()}  pk_seed of stateless key m")
    print(f"      {script[36:52].hex()}  stateless root of key m")
    print(f"      {script[52:68].hex()}  stateful-root slot, disabled with the constant")
    print(f"      {script[68:].hex()}  OP_CHECKSIG")


def pick_addresses(view):
    """Two addresses on different stateless keys, and two on one other key."""
    by_key = {}
    for i in range(60):
        by_key.setdefault(view.key_index(i), []).append(i)
    pairs = [k for k, v in by_key.items() if len(v) >= 2]
    shared = pairs[0]
    others = [k for k in by_key if k != shared]
    return [by_key[others[0]][0], by_key[others[1]][0]] + by_key[shared][:2]


def main():
    cold = ho.Signer(SEED, **PARAMS, create=True)
    view = ho.View.decode(cold.view.encode())       # what a watch-only party holds
    n, m = len(view.base.anchors), len(view.stateless)
    print(f"view key: {len(cold.view.encode())} bytes = 37 + 16 x ({n} anchors + {m} stateless keys)")
    print("three addresses from the view key")
    for i in range(3):
        print(f"  {i}: {view.address(i)}  (stateless key {view.key_index(i)} of {m})")

    # Fast path: the same as proof mode.
    spk = view.script_pubkey(0)
    sh = tx_digest(view, 0)
    stack = cold.spend(0, sh)
    print("\nfast spend of address 0")
    show_stack(stack, ["signature", "script", "control block"])
    ok = ho.verify(spk, sh, stack)
    print(f"    verifies: {ok}")
    assert ok

    # Fallback path from a signer restored from the seed.
    lost = ho.Signer(SEED, restored=True, **PARAMS)
    assert lost.view == cold.view
    try:
        lost.spend(0, sh)
        raise AssertionError("fast path should need signing state")
    except LookupError as e:
        print(f"\nrestored from seed: fast path raises LookupError ({e})")

    picked = pick_addresses(view)
    print("\nstateless spends from the restored signer: a 5,777-byte signature and the hash_type")
    spends = {}
    for i in picked:
        sh_i = tx_digest(view, i)
        st = lost.spend_stateless(i, sh_i)
        ok = ho.verify(view.script_pubkey(i), sh_i, st)
        print(f"  address {i:>2}, stateless key {view.key_index(i)}: "
              f"stack {[len(x) for x in st]}, witness {p2mr.witness_size(st)} bytes, verifies: {ok}")
        assert ok
        spends[i] = st
    first = spends[picked[0]]
    print("\nfallback leaf of address", picked[0])
    annotate(first[1])
    print(f"    control block: 0xc3 (leaf version 0xc2) + 1 x 32 bytes (the option root)")

    print("\nwhat an observer can link (compares the 32 key bytes script[20:52])")
    for a, b in itertools.combinations(picked, 2):
        same = spends[a][1][20:52] == spends[b][1][20:52]
        print(f"  addresses {a:>2} and {b:>2}: {'linked, same stateless key' if same else 'not linked'}")
    print("  a fast spend never shares a key with a fallback spend:")
    print(f"    fast script key bytes {stack[1][20:52].hex()[:16]}... "
          f"not in any fallback: {all(stack[1][20:52] != s[1][20:52] for s in spends.values())}")

    w256 = ho.Signer(SEED, n=16, k=8, depth=1, m=1, wots=pool.W256, create=True)
    probe = tx_digest(w256.view, 0)
    fast256 = w256.spend(0, probe)
    assert ho.verify(w256.view.script_pubkey(0), probe, fast256)
    proof_fb = [bytes(4346), bytes(34), bytes(33)]
    assert p2mr.witness_size(proof_fb) == PROOF_FALLBACK_WITNESS

    rows = [("P2TR key spend", [bytes(btc.SCHNORR_SIG)]),
            ("P2MR fast", stack),
            ("P2MR fast, w = 256", fast256),
            ("P2MR proof fallback (ex. 05)", proof_fb),
            ("P2MR hash-only fallback", first)]
    print("\nper input, outpoint and sequence included")
    print(f"  {'input type':<32}{'witness B':>10}{'weight':>8}{'vbytes':>9}")
    for name, items in rows:
        wu = btc.input_weight(items)
        print(f"  {name:<32}{p2mr.witness_size(items):>10}{wu:>8}{wu / 4:>9.2f}")
    print("  The proof fallback row uses the constant 4,419 from examples/05_p2mr.py.")


if __name__ == "__main__":
    main()
