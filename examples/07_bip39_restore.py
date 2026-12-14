"""BIP39 words to an HD-SHRINCS hash-only wallet, and a restore from the words alone.

Key leaves use CHECKSIGMUX with a HYPOTHETICAL scheme flag: CHECKSIGMUX
assigns none yet. The signatures
are the SHRINCS draft's, made with its reference code, which takes about ten
seconds per stateless signature in Python. The funding outpoint is fake. Nothing here talks to a node.
The words are the public BIP39 test mnemonic. They must never hold funds.
Needs no C library.
"""
import hashlib
import hmac
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hdshrincs import bip39
from hdshrincs import bitcoin as btc
from hdshrincs import hashonly as ho
from hdshrincs import p2mr
from hdshrincs import state

WORDS = "abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon about"
PARAMS = dict(n=16, k=8, depth=1, m=4)
VECTOR = ("5eb00bbddcf069084889a8ab9155568165f5c453ccb85e70811aaed6f6da5fc1"
          "9a5ac40b389cd370d086206dec8aa6c43daea6690f20ad3d8d48b2d2ce9e38e4")
COIN = hashlib.sha256(b"fake regtest funding tx").digest()


def tx_digest(view, i, value=60_000):
    """What a signature of a fake one-input spend of address i commits to."""
    tx = btc.Tx(2, [btc.TxIn(COIN, i)],
                [btc.TxOut(value, b"\x51\x20" + bytes(range(32)))], 0)
    return btc.TxContext(tx, 0, (btc.TxOut(100_000, view.script_pubkey(i)),))


def main():
    print("1. words to seeds")
    s64 = bip39.bip39_seed(WORDS)
    seed = bip39.wallet_seed(s64)
    print(f"  BIP39 seed   {s64.hex()[:16]}... (64 bytes)")
    print(f"  wallet seed  {seed.hex()[:16]}... (32 bytes)")
    print(f"  BIP39 seed equals the published test vector: {s64.hex() == VECTOR}")

    print("\n2. separation from BIP32")
    master = hmac.digest(b"Bitcoin seed", s64, "sha512")
    print(f"  BIP32 master key  {master[:32].hex()[:16]}...")
    print(f"  wallet seed       {seed.hex()[:16]}...")
    print(f"  different: {master[:32] != seed}")

    print("\n3. original device")
    cold = ho.Signer(seed, **PARAMS, create=True)
    view = cold.view
    print(f"  view key: {len(view.encode())} bytes")
    sh = tx_digest(view, 0)
    stack = cold.spend(0, sh)
    print(f"  fast spend of address 0: witness {p2mr.witness_size(stack)} bytes, "
          f"verifies: {ho.verify(view.script_pubkey(0), sh, stack)}")

    print("\n4. device lost, restore from the words")
    lost = ho.Signer(bip39.seed_from_words(WORDS), restored=True, **PARAMS)
    print(f"  same view key: {lost.view.encode() == view.encode()}")
    same = all(lost.view.script_pubkey(i) == view.script_pubkey(i) for i in range(3))
    print(f"  first 3 addresses identical: {same}")

    print("\n5. what the restored wallet must not do")
    sh1 = tx_digest(view, 1)
    try:
        lost.spend(1, sh1)
        print("  fast spend NOT refused (unexpected)")
    except LookupError as e:
        print(f"  fast spend refused: {e}")

    print("\n6. what it can do")
    st = lost.spend_stateless(1, sh1)
    print(f"  stateless spend of address 1: witness {p2mr.witness_size(st)} bytes, "
          f"verifies: {ho.verify(view.script_pubkey(1), sh1, st)}")

    print("\n7. wrong inputs give a different wallet, silently")
    def vk(**kw):
        words_seed = bip39.seed_from_words(WORDS, kw.pop("passphrase", ""))
        return ho.Signer(words_seed, **{**PARAMS, **kw}).view.encode()
    print(f"  passphrase 'x': view key differs: {vk(passphrase='x') != view.encode()}")
    print(f"  n=32 instead of 16: view key differs: {vk(n=32) != view.encode()}")
    print(f"  account=1: view key differs: {vk(account=1) != view.encode()}")
    wrong_m = ho.Signer(seed, **{**PARAMS, "m": 2}).view
    moved = sum(wrong_m.script_pubkey(i) != view.script_pubkey(i) for i in range(40))
    print(f"  m=2 instead of 4: {moved} of the first 40 addresses differ, the rest match")

    print("\n8. the mistake: a restore treated as a new wallet")
    a = cold.pool.anchor_of(0)
    naive = ho.Signer(seed, **PARAMS, create=True)   # rebuilt from the words with a new state
    print(f"  address 0 was spent with anchor {a}. On the original device that anchor's")
    print(f"  next unused one-time leaf is {cold.pool.next_leaf(a)}.")
    print(f"  A signer rebuilt from the words with create=True thinks it is {naive.pool.next_leaf(a)}.")
    other = tx_digest(view, 0, value=50_000)    # another transaction spending address 0
    stack2 = naive.spend(0, other, anchor=a)
    ok = ho.verify(view.script_pubkey(0), other, stack2)
    print(f"  It signs a second message with the used leaf, and the signature verifies: {ok}")
    assert ok
    print("  One one-time key, two messages: others can now forge with it. Never do this.")

    print("\n9. a signer that keeps its state in a file")
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "wallet.state")
        first = ho.Signer(seed, **PARAMS, store=state.FileStore(path), create=True)
        first.spend(0, tx_digest(view, 0))
        a = first.pool.anchor_of(0)
        again = ho.Signer(seed, **PARAMS, store=state.FileStore(path))
        print(f"  restarted with its file: anchor {a} continues at leaf {again.pool.next_leaf(a)}")
        lost = ho.Signer(seed, **PARAMS, store=state.FileStore(os.path.join(folder, "gone")))
        try:
            lost.spend(0, tx_digest(view, 0))
            raise AssertionError("a signer without its file must not fast-spend")
        except LookupError as e:
            print(f"  restarted without it: fast spend refused ({e})")
    print("  A plain file swapped for an older copy while the wallet is off goes unnoticed;")
    print("  pair it with a monotonic counter (state.py).")


if __name__ == "__main__":
    main()
