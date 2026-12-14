"""The same addresses as BIP 360 P2MR script trees, spent and measured.

Key leaves use CHECKSIGMUX (leaf version 0xC2) with HYPOTHETICAL scheme flags:
CHECKSIGMUX assigns none yet. OP_CHECKHDPROOF (0xBC) is a HYPOTHETICAL opcode.
The verifier is a template matcher, not a script interpreter.
The funding outpoint is fake. Nothing here talks to a node.
"""
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hdshrincs import bitcoin as btc
from hdshrincs import p2mr
from hdshrincs import pool

FUNDED, PAYMENT, FEE = 100_000, 60_000, 2_000


def build(coin, change_spk, witness=None):
    return btc.Tx(2, [btc.TxIn(coin, 0)],
                  [btc.TxOut(PAYMENT, b"\x51\x20" + bytes(range(32))),
                   btc.TxOut(FUNDED - PAYMENT - FEE, change_spk)], 0,
                  [witness] if witness else [])


def show_stack(stack, labels):
    for label, item in zip(labels, stack):
        print(f"    {label:<14}{len(item):>5} bytes (+{len(btc.varint(len(item)))} length)")
    print(f"    witness total {p2mr.witness_size(stack)} bytes")


def annotate(script):
    print(f"    leaf script {script.hex()}")
    print(f"      {script[:1].hex()}  push 16")
    print(f"      {script[1:17].hex()}  blind, a per-address nonce")
    print(f"      {script[17:18].hex()}  OP_DROP")
    print(f"      {script[18:19].hex()}  push 49")
    print(f"      {script[19:20].hex()}  CHECKSIGMUX scheme flag, SHRINCS (hypothetical value)")
    print(f"      {script[20:36].hex()}  pk_seed")
    print(f"      {script[36:52].hex()}  stateless-root slot, the constant")
    print(f"      {script[52:68].hex()}  anchor root (stateful-root slot)")
    print(f"      {script[68:].hex()}  OP_CHECKSIG")


def main():
    signer = pool.Signer(hashlib.sha256(b"example-05").digest(), n=64, k=8, depth=3, create=True)
    view = signer.view
    print("three P2MR addresses from the view key")
    for i in range(3):
        print(f"  {i}: {p2mr.address(view, i)}")
        print(f"     scriptPubKey {p2mr.script_pubkey(view, i).hex()}")

    coin = hashlib.sha256(b"fake regtest funding tx").digest()
    spk = p2mr.script_pubkey(view, 0)
    spent = btc.TxOut(FUNDED, spk)
    change_spk = p2mr.script_pubkey(view, 1)

    tx = build(coin, change_spk)
    txc = btc.TxContext(tx, 0, (spent,))
    stack = p2mr.spend(signer, 0, txc)          # SIGHASH_ALL
    tx.witnesses = [stack]
    print("\nfast spend, 1 input, 2 outputs")
    show_stack(stack, ["signature", "script", "control block"])
    print(f"    signature: 548-byte SHRINCS signature, then hash_type {stack[0][-1]:#04x}")
    annotate(stack[1])
    print(f"    control block: {stack[2][0]:#04x} (leaf version 0xc2) + {(len(stack[2]) - 1) // 32}"
          " x 32 bytes (3 option siblings, then the fallback leaf hash)")
    print(f"    sigops budget 50 + witness = {p2mr.sigops_budget(stack)}")
    ok = p2mr.verify(spk, txc, stack)
    print(f"    verifies: {ok}, tx vsize {tx.vsize()}")
    assert ok

    tx2 = build(coin, change_spk)
    tx2.outputs[1].value -= 1000
    txc2 = btc.TxContext(tx2, 0, (spent,))
    stack2 = p2mr.spend(signer, 0, txc2)
    delta = p2mr.witness_size(stack2) - p2mr.witness_size(stack)
    print("\nfee bump, same address")
    print(f"    witness {p2mr.witness_size(stack2)} bytes, +{delta} bytes, "
          f"same leaf: {stack2[1] == stack[1]}, verifies: {p2mr.verify(spk, txc2, stack2)}")
    assert delta == 16

    # Second anchor parameter set: w = 256, 16 chains. Not a SHRINCS signature:
    # its option leaves carry a second hypothetical scheme flag. A small pool
    # keeps key generation fast.
    signer256 = pool.Signer(hashlib.sha256(b"example-05").digest(), n=16, k=8,
                            depth=1, wots=pool.W256, create=True)
    view256 = signer256.view
    spk256 = p2mr.script_pubkey(view256, 0)
    spent256 = btc.TxOut(FUNDED, spk256)
    tx256 = build(coin, p2mr.script_pubkey(view256, 1))
    txc256 = btc.TxContext(tx256, 0, (spent256,))
    stack256 = p2mr.spend(signer256, 0, txc256)
    print("\nfast spend with the w = 256 anchor set (scheme flag "
          f"{stack256[1][19]:#04x}, kind byte {stack256[0][:1].hex()}), K = 8")
    show_stack(stack256, ["signature", "script", "control block"])
    ok = p2mr.verify(spk256, txc256, stack256)
    print(f"    verifies: {ok}")
    assert ok
    native256 = signer256.spend(5, b"probe")
    assert pool.verify(view256.address(5), b"probe", native256)

    rows = [("P2TR key spend", [bytes(btc.SCHNORR_SIG)]),
            ("plain SHRINCS", [bytes(btc.SHRINCS_SIG), bytes(btc.SHRINCS_PK)]),
            ("native HD-SHRINCS fast", [bytes(len(signer.spend(5, b"probe")))]),
            ("native HD-SHRINCS fast, w=256", [bytes(len(native256))]),
            ("P2MR HD-SHRINCS fast", stack),
            ("P2MR HD-SHRINCS fast, w=256", stack256)]

    if pool.proof_engine() is None:
        print("\nfallback spend skipped: run ./build.sh first")
    else:
        wallet = pool.Signer(hashlib.sha256(b"example-05").digest(), n=64, k=8,
                             depth=3, restored=True)
        ftx = build(coin, change_spk)
        ftxc = btc.TxContext(ftx, 0, (spent,))
        fstack = p2mr.spend_fallback(wallet, 0, ftxc)
        print("\nfallback spend from a restored signer (no anchor state)")
        show_stack(fstack, ["proof", "script", "control block"])
        print(f"    leaf script {fstack[1].hex()}")
        print(f"      20  push 32, then x (16), y (16), then bc OP_CHECKHDPROOF (hypothetical)")
        ok = p2mr.verify(spk, ftxc, fstack)
        print(f"    verifies: {ok}")
        assert ok
        native = wallet.spend_fallback(2, b"probe")
        rows += [("native fallback", [bytes(len(native))]), ("P2MR fallback", fstack)]

    print("\nper input, outpoint and sequence included")
    print(f"  {'input type':<32}{'witness B':>10}{'weight':>8}{'vbytes':>9}")
    for name, items in rows:
        wu = btc.input_weight(items)
        print(f"  {name:<32}{p2mr.witness_size(items):>10}{wu:>8}{wu / 4:>9.2f}")


if __name__ == "__main__":
    main()
