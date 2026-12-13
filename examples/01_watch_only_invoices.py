"""A merchant server that holds only the view key.

It can derive deposit addresses and watch the chain. It cannot sign.
"""
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hdshrincs import bitcoin as btc
from hdshrincs import pool


def seed(label):
    return hashlib.sha256(label).digest()


def main():
    # Setup, done once on the owner's cold device. Only the encoded view leaves it.
    cold = pool.Signer(seed(b"example-01 merchant"), n=64, k=8, depth=3, create=True)
    exported = cold.view.encode()
    del cold

    # The server starts here with nothing but bytes.
    view = pool.View.decode(exported)
    print(f"view key held by the server: {len(exported)} bytes (49 + 16 * 64)")

    print("\nfive invoice addresses, derived offline")
    spks = {}
    for i in range(5):
        dest = view.address(i)
        spk = btc.script_pubkey(dest)
        spks[spk] = i
        print(f"  invoice {i}: {btc.address(dest)}")
        print(f"             scriptPubKey {spk.hex()}")

    print("\nthe server cannot sign")
    print(f"  View has spend():          {hasattr(view, 'spend')}")
    print(f"  View has spend_fallback(): {hasattr(view, 'spend_fallback')}")

    other = pool.Signer(seed(b"example-01 unrelated wallet"), n=64, k=8, depth=3).view
    mine = {view.address(i) for i in range(1000)}
    theirs = {other.address(i) for i in range(1000)}
    print("\nan unrelated wallet")
    print(f"  address 0:  {btc.address(other.address(0))}")
    print(f"  same as ours at 0:   {other.address(0) == view.address(0)}")
    print(f"  addresses in common over 1000 indexes: {len(mine & theirs)}")

    # A payment shows up as a scriptPubKey in some block. The server checks
    # a gap window of its own addresses against it.
    chain = [btc.script_pubkey(other.address(3)),
             btc.script_pubkey(bytes(32)),
             btc.script_pubkey(view.address(3)),
             btc.script_pubkey(other.address(0))]
    window = {btc.script_pubkey(view.address(i)): i for i in range(20)}
    print("\nscanning 4 outputs from a block against a 20-address window")
    for n, spk in enumerate(chain):
        hit = window.get(spk)
        print(f"  output {n}: " + (f"ours, invoice {hit}" if hit is not None else "not ours"))


if __name__ == "__main__":
    main()
