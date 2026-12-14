"""Tests for hdshrincs/hashonly.py and hdshrincs/stateless.py. Synthetic seeds only.
The CHECKSIGMUX scheme flag is hypothetical. Nothing here needs the proof library."""
import hashlib
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hdshrincs import bitcoin as btc
from hdshrincs import hashonly as ho
from hdshrincs import p2mr
from hdshrincs import pool
from hdshrincs import stateless
from hdshrincs.vendor import shrincs as ref

SEED = bytes(range(32))


def txc(view, i, tag=b"m"):
    """A one-input transaction spending address i. The tag picks the funding
    outpoint, so another tag is another message."""
    tx = btc.Tx(2, [btc.TxIn(hashlib.sha256(tag).digest(), 0)],
                [btc.TxOut(90_000, b"\x51\x20" + bytes(32))], 0)
    return btc.TxContext(tx, 0, (btc.TxOut(100_000, view.script_pubkey(i)),))


def flip(b, pos):
    return b[:pos] + bytes([b[pos] ^ 1]) + b[pos + 1:]


def windows(stack):
    """Every 16-byte window of the witness. The public constant of an unused
    root slot is the same in every wallet, so it is cut out first."""
    data = btc.witness_bytes(stack).replace(p2mr.DISABLED, b"")
    return {data[k:k + 16] for k in range(len(data) - 15)}


class Standalone(unittest.TestCase):
    def test_import_never_loads_proof_library(self):
        # Other tests may already have loaded the lab, so check a fresh process.
        subprocess.run([sys.executable, "-c",
                        "import sys, hdshrincs.hashonly; assert 'hdshrincs.zk.engine' not in sys.modules"],
                       cwd=Path(__file__).resolve().parents[1], check=True)

    @patch.object(pool, "proof_engine", side_effect=AssertionError("unexpected proof engine"))
    def test_hashonly_vectors(self, _engine):
        # Synthetic fixtures from #16, with a fixed anchor for a reproducible witness.
        wallet = ho.Signer(hashlib.sha256(b"public demo seed").digest(), create=True)
        view = ho.View.decode(wallet.view.encode())
        self.assertEqual(hashlib.sha256(view.encode()).hexdigest(),
                         "cd1130550d3d811e7b5dda1f7707de622f18497444ae130fdba7ba3c3b64a528")
        for i, expected in [
            (7, "ba214e84f1a98f75eed021d9fe01dba558d0d6f8d7ec860f21747cd21a63bec5"),
            (14, "d8bd46b511bf3a93e19e2d7e2c41ee51407fb4b7e382bfe5c9190c5889437afb"),
        ]:
            c = txc(view, i)
            stack = wallet.spend(i, c, anchor=12) if i == 7 else wallet.spend_stateless(i, c)
            self.assertTrue(ho.verify(view.script_pubkey(i), c, stack))
            self.assertEqual(hashlib.sha256(btc.witness_bytes(stack)).hexdigest(), expected)


class Stateless(unittest.TestCase):
    """The draft's stateless signature through stateless.Key, checked with
    the draft's shrincs_verify. Each signature takes seconds in Python."""
    ROOT = "329914a36b16817727059e15e7057326"
    SIG = "6672c990e05b592a377e2977c6c4740f"     # SHA-256 of the signature, first 16 bytes

    @classmethod
    def setUpClass(cls):
        cls.key = stateless.Key(b"a" * 16, b"b" * 16, b"c" * 16)
        cls.sig = cls.key.sign(b"hello")

    def test_size_matches_the_draft(self):
        self.assertEqual(stateless.SIG_BYTES, 1 + 16 + 2240 + 5 * 704)
        self.assertEqual(len(self.sig), 5777)

    def test_matches_shrincs_sign(self):
        self.assertEqual(self.key.root.hex(), self.ROOT)
        self.assertEqual(hashlib.sha256(self.sig).hexdigest()[:32], self.SIG)
        # shrincs_sign takes its stateless branch when there is no state.
        seckey = b"a" * 16 + b"b" * 16 + b"c" * 16 + self.key.root + bytes([0, 1]) + bytes(16)
        self.assertEqual(ref.shrincs_sign(b"hello", b"", seckey, None, None), self.sig)
        key = b"c" * 16 + self.key.root + bytes(16)
        self.assertEqual(self.key.public_key, key)
        self.assertTrue(ref.shrincs_verify(b"hello", self.sig, b"", key))
        # A changed stateful slot changes the message the signature covers.
        self.assertFalse(ref.shrincs_verify(b"hello", self.sig, b"", key[:32] + b"x" * 16))

    def test_context(self):
        sig = self.key.sign(b"hello", b"wallet context")
        self.assertTrue(stateless.verify(b"c" * 16, self.key.root, b"hello", sig, b"wallet context"))
        self.assertFalse(stateless.verify(b"c" * 16, self.key.root, b"hello", sig))
        self.assertFalse(stateless.verify(b"c" * 16, self.key.root, b"hello", self.sig,
                                          b"wallet context"))
        with self.assertRaises(ValueError):
            self.key.sign(b"hello", bytes(256))

    def test_verify_and_reject(self):
        root = self.key.root
        self.assertTrue(stateless.verify(b"c" * 16, root, b"hello", self.sig))
        self.assertFalse(stateless.verify(b"c" * 16, root, b"hellp", self.sig))
        self.assertFalse(stateless.verify(b"d" * 16, root, b"hello", self.sig))
        self.assertFalse(stateless.verify(b"c" * 16, b"x" * 16, b"hello", self.sig))
        self.assertFalse(stateless.verify(b"c" * 16, root, b"hello", self.sig[:-1]))
        # indicator, randomizer, FORS secret, FORS path, each WOTS and XMSS path
        for pos in (0, 1, 17, 40, 2256, 2257, 2820, 2960, 3700, 4400, 5100, 5776):
            self.assertFalse(
                stateless.verify(b"c" * 16, root, b"hello", flip(self.sig, pos)), pos)

    def test_other_key_other_root(self):
        self.assertNotEqual(stateless.Key(b"a" * 16, b"b" * 16, b"d" * 16).root, self.key.root)


class HashOnly(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cold = ho.Signer(SEED, n=16, k=8, depth=3, m=4, create=True)
        cls.view = ho.View.decode(cls.cold.view.encode())
        # two addresses on the same stateless key, one on another
        by_key = {}
        for i in range(40):
            by_key.setdefault(cls.view.key_index(i), []).append(i)
        (cls.a, cls.b), cls.c = next(v[:2] for v in by_key.values() if len(v) > 1), None
        cls.c = next(i for i in range(40) if cls.view.key_index(i) != cls.view.key_index(cls.a))
        cls.st = {i: cls.cold.spend_stateless(i, txc(cls.view, i)) for i in (cls.a, cls.b, cls.c)}

    def test_view_key(self):
        self.assertEqual(len(self.cold.view.encode()), 37 + 16 * (16 + 4))
        self.assertEqual(self.view, self.cold.view)
        with self.assertRaises(ValueError):
            ho.View.decode(self.cold.view.encode()[:-1])

    def test_fast_spend_unchanged(self):
        spk = self.view.script_pubkey(20)
        st = self.cold.spend(20, txc(self.view, 20))
        self.assertEqual([len(x) for x in st], [549, 69, 129])
        self.assertEqual(p2mr.witness_size(st), 753)
        self.assertTrue(ho.verify(spk, txc(self.view, 20), st))
        bump = self.cold.spend(20, txc(self.view, 20, b"n"))
        self.assertEqual(p2mr.witness_size(bump), 769)
        self.assertTrue(ho.verify(spk, txc(self.view, 20, b"n"), bump))

    def test_stateless_wrong_address(self):
        with self.assertRaisesRegex(ValueError, "spent output"):
            self.cold.spend_stateless(self.a, txc(self.view, self.b))

    def test_stateless_spend(self):
        spk, c = self.view.script_pubkey(self.a), txc(self.view, self.a)
        st = self.st[self.a]
        self.assertEqual([len(x) for x in st], [5778, 69, 33])
        self.assertEqual((st[0][-1], st[2][0]), (btc.SIGHASH_ALL, 0xC3))
        self.assertEqual(p2mr.witness_size(st), 5886)
        self.assertEqual(p2mr.sigops_budget(st), 5936)
        self.assertEqual((self.a, hashlib.sha256(btc.witness_bytes(st)).hexdigest()),
                         (0, "7a025edfe49343e281ffcaf290df62aaf292952cbae5be3fb0edcc11d0daf4a2"))
        self.assertTrue(ho.verify(spk, c, st))
        self.assertFalse(ho.verify(spk, c, st, sigops_cost=5937))
        self.assertFalse(ho.verify(spk, txc(self.view, self.a, b"x"), st))
        self.assertFalse(ho.verify(self.view.script_pubkey(self.b), txc(self.view, self.b), st))
        for item, pos in ((0, 5), (0, 3000), (0, 5777), (1, 3), (1, 19), (1, 21), (1, 40),
                          (2, 0), (2, 9)):
            bad = list(st)
            bad[item] = flip(st[item], pos)
            self.assertFalse(ho.verify(spk, c, bad), (item, pos))

    def test_fallback_leaf_slots(self):
        # Stateful part disabled with the constant. The blind is outside the
        # key, so the root slots of a fallback leaf do not depend on the address.
        keys = set()
        for i in range(40):
            blind, pkseed, sl_root, sf_root, flag = p2mr.parse_key_script(
                self.view.fallback_script(i))
            m = self.view.key_index(i)
            self.assertEqual((sf_root, flag), (p2mr.DISABLED, p2mr.FLAG_SHRINCS))
            self.assertEqual((pkseed, sl_root), (self.view.key_seed(m), self.view.stateless[m]))
            keys.add((pkseed, sl_root, sf_root))
        self.assertLessEqual(len(keys), 4)

    def test_self_made_key_does_not_fit_a_slot(self):
        # A stateful key made by someone else under the honest seed, tried on
        # the fallback leaf. Its root would have to equal the constant.
        spk, c = self.view.script_pubkey(self.a), txc(self.view, self.a)
        st = self.st[self.a]
        _, pkseed, _, sf_root, flag = p2mr.parse_key_script(st[1])
        own = pool.Anchor(b"z" * 32, pkseed, 3)
        signed = p2mr.key_sighash(c, p2mr.leaf_hash(st[1], p2mr.MUX_LEAF), flag, btc.SIGHASH_ALL)
        sig = own.sign(signed)
        self.assertTrue(pool.anchor_verify(sig, pkseed, own.root, signed))
        self.assertNotEqual(own.root, sf_root)
        self.assertFalse(ho.verify(spk, c, [sig + b"\x01", st[1], st[2]]))

    def test_paths_do_not_cross(self):
        spk, c = self.view.script_pubkey(self.a), txc(self.view, self.a)
        fast = self.cold.spend(self.a, c)
        st = self.st[self.a]
        self.assertTrue(ho.verify(spk, c, fast))
        # a stateless signature against an option leaf, a stateful one against the fallback leaf
        self.assertFalse(ho.verify(spk, c, [st[0], fast[1], fast[2]]))
        self.assertFalse(ho.verify(spk, c, [fast[0], st[1], st[2]]))

    def test_linking_is_exactly_by_stateless_key(self):
        a, b, c = self.st[self.a], self.st[self.b], self.st[self.c]
        # same key: the 32 key bytes are visible in both
        shared = windows(a) & windows(b)
        self.assertIn(a[1][20:36], shared)                  # pk_seed
        self.assertIn(a[1][36:52], shared)                  # stateless root
        self.assertEqual(a[1][19:], b[1][19:])              # the whole key push
        self.assertNotEqual(a[1][1:17], b[1][1:17])         # blinds differ
        # another key: nothing in common
        self.assertFalse(windows(a) & windows(c))
        # a fast spend shares nothing with any stateless spend
        fast = self.cold.spend(21, txc(self.view, 21))
        for st in (a, b, c):
            self.assertFalse(windows(fast) & windows(st))

    def test_restored_signer_and_empty_pool(self):
        lost = ho.Signer(SEED, n=16, k=8, depth=3, m=4, restored=True)
        self.assertEqual(lost.view, self.cold.view)
        with self.assertRaises(LookupError):
            lost.spend(self.c, txc(self.view, self.c))
        self.assertTrue(ho.verify(self.view.script_pubkey(self.c), txc(self.view, self.c),
                                  self.st[self.c]))
        small = ho.Signer(SEED, n=8, k=8, depth=1, m=1, create=True)
        for i in range(8):
            small.spend(i, txc(small.view, i))
        with self.assertRaises(LookupError):
            small.spend(8, txc(small.view, 8))
        st = small.spend_stateless(8, txc(small.view, 8))
        self.assertTrue(ho.verify(small.view.script_pubkey(8), txc(small.view, 8), st))

    def test_addresses(self):
        spks = {self.view.script_pubkey(i) for i in range(30)}
        self.assertEqual(len(spks), 30)
        self.assertNotIn(p2mr.script_pubkey(self.cold.pool.view, 0), spks)
        other = ho.Signer(bytes(32), n=16, k=8, depth=1, m=1)
        self.assertNotIn(other.view.script_pubkey(0), spks)
        self.assertTrue(self.view.address(0).startswith("bcrt1z"))

    def test_w256_fast_spend(self):
        cold = ho.Signer(SEED, n=16, k=8, depth=1, m=1, wots=pool.W256, create=True)
        st = cold.spend(0, txc(cold.view, 0))
        self.assertEqual(p2mr.witness_size(st), 497)
        self.assertTrue(ho.verify(cold.view.script_pubkey(0), txc(cold.view, 0), st))
        view = ho.View.decode(cold.view.encode(), pool.W256)
        self.assertEqual(view.script_pubkey(0), cold.view.script_pubkey(0))


if __name__ == "__main__":
    unittest.main(verbosity=2)
