"""Fund an address, spend it on the fast path, fee-bump it, compare sizes.

The funding outpoint is fake (regtest-style). Nothing here talks to a node.
"""
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hdshrincs import bitcoin as btc
from hdshrincs import pool

FEE_RATE = 10            # sat/vB
FUNDED = 100_000         # sats
PAYMENT = 60_000
FALLBACK_CONST = 4395    # bytes, size of a real fallback witness


def build(coin, change_dest, change, witness=None):
    return btc.Tx(2, [btc.TxIn(coin, 0)],
                [btc.TxOut(PAYMENT, b"\x51\x20" + bytes(range(32))),
                 btc.TxOut(change, btc.script_pubkey(change_dest))], 0,
                [[witness]] if witness else [])


def show(label, tx, wit, fee):
    print(f"  {label}")
    print(f"    witness bytes {len(wit)}, weight {tx.weight()}, vsize {tx.vsize()}, "
          f"fee {fee} sat ({fee / tx.vsize():.2f} sat/vB)")


def spend(signer, view, coin, spent, i, change, witness_len):
    """Sign a tx whose change output is `change`. Return (tx, sighash)."""
    dest = view.address(i)
    tx = build(coin, view.address(1), change)
    sh = btc.sighash(tx, 0, [spent])
    wit = signer.spend(i, sh)
    assert len(wit) == witness_len
    assert pool.verify(dest, sh, wit)
    tx.witnesses = [[wit]]
    return tx, wit


def fallback_size(signer):
    if pool.proof_engine() is None:
        return FALLBACK_CONST, "constant (library not built)"
    wit = signer.spend_fallback(2, b"size probe")
    return len(wit), "measured from a real spend_fallback witness"


def main():
    signer = pool.Signer(hashlib.sha256(b"example-02").digest(), n=64, k=8, depth=3, create=True)
    view = signer.view
    coin = hashlib.sha256(b"fake regtest funding tx").digest()
    spent = btc.TxOut(FUNDED, btc.script_pubkey(view.address(0)))
    print(f"invoice 0 funded with {FUNDED} sats at {btc.address(view.address(0))}")

    # Witness length is known up front (3 + 64 + 548 + 16 * (log2 k + 1) for
    # the first spend of an anchor), so the fee can be fixed before signing.
    first_len = 3 + 64 + 548 + 16 * 4
    weight = build(coin, view.address(1), 0, bytes(first_len)).weight()
    fee1 = -(-weight * FEE_RATE // 4)
    print("\nfirst spend, 1 input, 2 outputs")
    tx1, w1 = spend(signer, view, coin, spent, 0, FUNDED - PAYMENT - fee1, first_len)
    show("attempt 1", tx1, w1, fee1)
    print(f"    verifies with pool.verify: True")

    # RBF: the same address reuses its anchor, so the witness grows by one
    # 16-byte tree node and the fee has to cover that.
    rbf_rate = 20
    weight2 = build(coin, view.address(1), 0, bytes(first_len + 16)).weight()
    fee2 = -(-weight2 * rbf_rate // 4)
    tx2, w2 = spend(signer, view, coin, spent, 0, FUNDED - PAYMENT - fee2, first_len + 16)
    print("\nreplace-by-fee: lower the change, same input")
    show(f"attempt 2 at {rbf_rate} sat/vB", tx2, w2, fee2)
    print(f"    witness is {len(w2) - len(w1)} bytes larger than attempt 1")
    print(f"    same prevout: {tx1.inputs[0].txid == tx2.inputs[0].txid}, "
          f"change {tx1.outputs[1].value} -> {tx2.outputs[1].value}, "
          f"new txid differs: {tx1.txid() != tx2.txid()}")
    print("    verifies with pool.verify: True")

    fb_len, fb_src = fallback_size(signer)
    # Second anchor parameter set (w = 256, not a SHRINCS signature): a real
    # spend from a small pool, verified.
    s256 = pool.Signer(hashlib.sha256(b"example-02").digest(), n=16, k=8, depth=1,
                       wots=pool.W256, create=True)
    dest256 = s256.view.address(0)
    tx256 = build(coin, s256.view.address(1), FUNDED - PAYMENT)
    sh256 = btc.sighash(tx256, 0, [btc.TxOut(FUNDED, btc.script_pubkey(dest256))])
    w256 = s256.spend(0, sh256)
    assert pool.verify(dest256, sh256, w256)
    rows = [("P2TR key spend", btc.p2tr_key_input_weight()),
            ("plain SHRINCS (548 sig + 48 pk)", btc.shrincs_plain_input_weight()),
            ("this scheme, fast", btc.scheme_input_weight(w1)),
            ("HD-SHRINCS fast, w=256", btc.scheme_input_weight(w256)),
            ("this scheme, fallback", btc.scheme_input_weight(bytes(fb_len)))]
    print(f"\nper-input cost at {FEE_RATE} sat/vB (fallback witness: {fb_len} bytes, {fb_src})")
    print(f"  {'input type':<34}{'weight':>8}{'vbytes':>10}{'fee sat':>10}")
    for name, wu in rows:
        print(f"  {name:<34}{wu:>8}{wu / 4:>10.2f}{-(-wu * FEE_RATE // 4):>10}")


if __name__ == "__main__":
    main()
