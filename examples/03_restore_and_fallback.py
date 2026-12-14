"""Device lost: rebuild from the seed alone, spend only on the fallback path."""
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hdshrincs import bitcoin as btc
from hdshrincs import pool

SEED = hashlib.sha256(b"example-03").digest()
PARAMS = dict(n=16, k=8, depth=1)


def tx_for(coin, value):
    return btc.Tx(2, [btc.TxIn(coin, 0)],
                  [btc.TxOut(value - 2000, b"\x51\x20" + bytes(range(32)))])


def main():
    if pool.proof_engine() is None:
        print("run ./build.sh first")
        return

    wallet = pool.Signer(SEED, **PARAMS, create=True)
    view = wallet.view

    coin0 = hashlib.sha256(b"fake funding 0").digest()
    spent0 = btc.TxOut(50_000, btc.script_pubkey(view.address(0)))
    tx = tx_for(coin0, 50_000)
    sh = btc.sighash(tx, 0, [spent0])
    wit = wallet.spend(0, sh)
    print(f"original device: fast spend of address 0, witness {len(wit)} bytes, "
          f"valid {pool.verify(view.address(0), sh, wit)}")

    print("\nthe device is lost. Rebuild from the seed alone.")
    restored = pool.Signer(SEED, restored=True, **PARAMS)
    print(f"  same view key: {restored.view.encode() == view.encode()}")
    print("  it does not know which one-time leaves are used, so fast spends are off")
    try:
        restored.spend(1, b"anything")
    except LookupError as e:
        print(f"  spend(1) refused: {e}")

    coin1 = hashlib.sha256(b"fake funding 1").digest()
    spent1 = btc.TxOut(80_000, btc.script_pubkey(view.address(5)))
    tx = tx_for(coin1, 80_000)
    sh = btc.sighash(tx, 0, [spent1])
    wit = restored.spend_fallback(5, sh)
    ok = pool.verify_fallback(view.address(5), sh, wit)
    tx.witnesses = [[wit]]
    print("\nfallback spend of address 5 from the restored signer")
    print(f"  witness {len(wit)} bytes ({pool.OPENING} opening + {len(wit) - pool.OPENING} proof)")
    print(f"  verifies with pool.verify_fallback: {ok}")
    print(f"  tx weight {tx.weight()}, vsize {tx.vsize()}")
    print(f"  fast verifier accepts it: {pool.verify(view.address(5), sh, wit)}")
    sweep(restored, view)


def sweep(restored, view):
    """Spend 4 funded addresses in one transaction with one shared proof."""
    idx = [10, 11, 12, 13]
    dests = [view.address(i) for i in idx]
    coins = [hashlib.sha256(b"sweep funding %d" % i).digest() for i in idx]
    spent = [btc.TxOut(40_000, btc.script_pubkey(d)) for d in dests]
    tx = btc.Tx(2, [btc.TxIn(c, 0) for c in coins],
                [btc.TxOut(4 * 40_000 - 8000, b"\x51\x20" + bytes(range(32)))])
    sighashes = [btc.sighash(tx, k, spent) for k in range(len(idx))]
    msg = hashlib.sha256(b"".join(sighashes)).digest()
    openings, proof = restored.spend_fallback_batch(idx, msg)
    ok = pool.verify_fallback_batch(dests, msg, openings, proof)
    total = sum(map(len, openings)) + len(proof)
    single = len(restored.spend_fallback(idx[0], msg))
    print("\nsweep: 4 funded addresses, one transaction, one shared proof")
    print(f"  verifies with pool.verify_fallback_batch: {ok}")
    print(f"  total witness {total} bytes ({4} x {pool.OPENING} openings + {len(proof)} proof)")
    print(f"  per input {total / 4:.0f} bytes")
    print(f"  4 separate proofs would cost {4 * single} bytes")


if __name__ == "__main__":
    main()
