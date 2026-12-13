"""Tests for hdshrincs/bip39.py. The words are public BIP39 test vectors, never for funds.
Nothing here needs the proof library."""
import hashlib
import hmac
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hdshrincs import bip39
from hdshrincs import bitcoin as btc
from hdshrincs import hashonly as ho
from hdshrincs import p2mr

WORDS = "abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon about"
PARAMS = dict(n=16, k=8, depth=1, m=4)


def txc(view, i, tag=b"m"):
    """A one-input transaction spending address i; the tag picks the outpoint."""
    tx = btc.Tx(2, [btc.TxIn(hashlib.sha256(tag).digest(), 0)],
                [btc.TxOut(90_000, b"\x51\x20" + bytes(32))], 0)
    return btc.TxContext(tx, 0, (btc.TxOut(100_000, view.script_pubkey(i)),))


class Bip39(unittest.TestCase):
    def test_bip39_vectors(self):
        self.assertEqual(
            bip39.bip39_seed(WORDS, "TREZOR").hex(),
            "c55257c360c07c72029aebc1b53c05ed0362ada38ead3e3e9efa3708e5349553"
            "1f09a6987599d18264c1e1c92f2cf141630c7a3c4ab7c81b2f001698e7463b04")
        self.assertEqual(
            bip39.bip39_seed(WORDS).hex(),
            "5eb00bbddcf069084889a8ab9155568165f5c453ccb85e70811aaed6f6da5fc1"
            "9a5ac40b389cd370d086206dec8aa6c43daea6690f20ad3d8d48b2d2ce9e38e4")
        self.assertEqual(
            bip39.bip39_seed("legal winner thank year wave sausage worth useful "
                             "legal winner thank yellow", "TREZOR").hex(),
            "2e8905819b8723fe2c1d161860e5ee1830318dbf49a83bd451cfb8440c28bd6f"
            "a457fe1296106559a3c80937a1c1069be3a3a5bd381ee6260e8d9739fce1f607")

    def test_whitespace_and_nfkd(self):
        spaced = "  " + WORDS.replace(" ", " \n  ") + "\n"
        self.assertEqual(bip39.bip39_seed(spaced), bip39.bip39_seed(WORDS))
        # U+00E9 against "e" followed by the combining accent U+0301.
        self.assertEqual(bip39.bip39_seed(WORDS, "\u00e9"),
                         bip39.bip39_seed(WORDS, "e\u0301"))
        self.assertNotEqual(bip39.bip39_seed(WORDS, "\u00e9"),
                            bip39.bip39_seed(WORDS, "e"))

    def test_wallet_seed_is_separate_from_bip32(self):
        s = bip39.bip39_seed(WORDS)
        w = bip39.wallet_seed(s)
        master = hmac.digest(b"Bitcoin seed", s, "sha512")
        self.assertEqual(len(w), 32)
        self.assertNotEqual(w, master[:32])
        self.assertNotEqual(w, master[32:])
        with self.assertRaises(ValueError):
            bip39.wallet_seed(bytes(32))
        with self.assertRaises(ValueError):
            bip39.bip39_seed("")

    def test_wallet_seed_pinned(self):
        self.assertEqual(bip39.seed_from_words(WORDS).hex(),
                         "307e29c939c7a7a2919acdeceeedb4f7645fdd9f47a8fb99ddf146458299fd49")

    def test_restore_gives_same_view_and_refuses_fast_path(self):
        seed = bip39.seed_from_words(WORDS)
        cold = ho.Signer(seed, **PARAMS, create=True)
        lost = ho.Signer(bip39.seed_from_words(WORDS), restored=True, **PARAMS)
        self.assertEqual(lost.view.encode(), cold.view.encode())
        with self.assertRaisesRegex(LookupError, "restored from seed"):
            lost.spend(0, txc(cold.view, 0))
        st = lost.spend_stateless(0, txc(cold.view, 0))
        self.assertTrue(ho.verify(cold.view.script_pubkey(0), txc(cold.view, 0), st))

    def test_passphrase_params_account_change_wallet(self):
        def vk(passphrase="", **kw):
            return ho.Signer(bip39.seed_from_words(WORDS, passphrase),
                             **{**PARAMS, **kw}).view.encode()
        base = vk()
        self.assertNotEqual(vk(passphrase="x"), base)
        self.assertNotEqual(vk(n=32), base)
        self.assertNotEqual(vk(account=1), base)

    def test_wrong_m_changes_some_addresses_only(self):
        seed = bip39.seed_from_words(WORDS)
        a = ho.Signer(seed, **PARAMS).view
        b = ho.Signer(seed, **{**PARAMS, "m": 2}).view
        same = [a.script_pubkey(i) == b.script_pubkey(i) for i in range(40)]
        self.assertTrue(any(same))
        self.assertFalse(all(same))

    def test_a_new_state_for_a_used_seed_reuses_a_one_time_leaf(self):
        """Why the state must not be made again: a signer rebuilt from the
        words as a new wallet (create=True) starts every anchor at leaf 0.
        Rebuilt without its state and without create, it has no fast path."""
        seed = bip39.seed_from_words(WORDS)
        cold = ho.Signer(seed, **PARAMS, create=True)
        cold.spend(0, txc(cold.view, 0))
        a = cold.pool.anchor_of(0)
        self.assertEqual(cold.pool.next_leaf(a), 1)
        stateless = ho.Signer(seed, **PARAMS)
        self.assertEqual(stateless.pool.free(0), [])
        with self.assertRaisesRegex(LookupError, "no signing state"):
            stateless.spend(0, txc(cold.view, 0))
        naive = ho.Signer(seed, **PARAMS, create=True)
        self.assertEqual(naive.pool.next_leaf(a), 0)

    def test_faq_numbers(self):
        """The numbers quoted in the README FAQ, for its N = 64, M = 4 wallet."""
        params = dict(n=64, k=8, depth=3, m=4)
        seed = bip39.seed_from_words(WORDS)
        wallet = ho.Signer(seed, **params, create=True)
        view_key = wallet.view.encode()
        self.assertEqual(len(view_key), 1125)
        server = ho.View.decode(view_key)

        def payment(i):
            tx = btc.Tx(2, [btc.TxIn(bytes(32), 0)],
                        [btc.TxOut(60_000, b"\x51\x20" + bytes(32)),
                         btc.TxOut(38_000, server.script_pubkey(i + 100))], 0)
            return tx, btc.TxContext(tx, 0, (btc.TxOut(100_000, server.script_pubkey(i)),))

        tx, c = payment(7)
        stack = wallet.spend(7, c)
        self.assertTrue(ho.verify(server.script_pubkey(7), c, stack))
        tx.witnesses = [stack]
        self.assertEqual((p2mr.witness_size(stack), tx.vsize()), (753, 326))
        # Four signatures per address at depth 3, then the anchor is used up.
        sizes = [p2mr.witness_size(wallet.spend(7, txc(server, 7, bytes([t])))) for t in range(3)]
        self.assertEqual(sizes, [769, 785, 785])
        with self.assertRaises(RuntimeError):
            wallet.spend(7, txc(server, 7, b"\x09"))

        restored = ho.Signer(seed, restored=True, **params)
        tx, c = payment(9)
        stack = restored.spend_stateless(9, c)
        self.assertTrue(ho.verify(server.script_pubkey(9), c, stack))
        tx.witnesses = [stack]
        self.assertEqual((p2mr.witness_size(stack), tx.vsize()), (5886, 1609))

        tx, _ = payment(7)
        tx.witnesses = [[bytes(64)]]            # a Taproot key spend, for scale
        self.assertEqual(tx.vsize(), 154)
        for n, size in ((256, 4197), (1024, 16485), (4096, 65637), (65535, 1048661)):
            self.assertEqual(37 + 16 * (n + 4), size)

    def test_faq_limits(self):
        """The index widths quoted in the README FAQ."""
        seed = bip39.seed_from_words(WORDS)
        small = dict(n=8, k=8, depth=1, m=1)
        ho.Signer(seed, account=2**32 - 1, **small).view.script_pubkey(2**32 - 1)
        with self.assertRaises(ValueError):
            ho.Signer(seed, account=2**32, **small)
        with self.assertRaises(ValueError):
            ho.Signer(seed, **small).view.script_pubkey(2**32)
        with self.assertRaises(ValueError):
            ho.Signer(seed, **{**small, "m": 2**16})
        # The anchor and stateless counts are 2 bytes each in the view key.
        view = ho.Signer(seed, **small).view.encode()
        self.assertEqual((view[33:35], view[35:37]), (b"\x00\x08", b"\x00\x01"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
