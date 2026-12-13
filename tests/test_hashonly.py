"""Tests for hdshrincs/hashonly.py and hdshrincs/stateless.py. Synthetic seeds only.
The opcode is hypothetical. Nothing here needs the proof library."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hdshrincs import bitcoin as btc
from hdshrincs import hashonly as ho
from hdshrincs import p2mr
from hdshrincs import pool
from hdshrincs import stateless

SEED = bytes(range(32))
MSG = b"m" * 32


def flip(b, pos):
    return b[:pos] + bytes([b[pos] ^ 1]) + b[pos + 1:]


def windows(stack):
    data = btc.witness_bytes(stack)
    return {data[k:k + 16] for k in range(len(data) - 15)}


class Stateless(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = stateless.Key(b"a" * 16, b"b" * 16, b"c" * 16)
        cls.sig = cls.key.sign(b"hello")

    def test_size_matches_the_draft(self):
        self.assertEqual(stateless.SIG_BYTES, 1 + 16 + 2240 + 5 * 704)
        self.assertEqual(len(self.sig), 5777)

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
        cls.cold = ho.Signer(SEED, n=16, k=8, depth=3, m=4)
        cls.view = ho.View.decode(cls.cold.view.encode())
        # two addresses on the same stateless key, one on another
        by_key = {}
        for i in range(40):
            by_key.setdefault(cls.view.key_index(i), []).append(i)
        (cls.a, cls.b), cls.c = next(v[:2] for v in by_key.values() if len(v) > 1), None
        cls.c = next(i for i in range(40) if cls.view.key_index(i) != cls.view.key_index(cls.a))
        cls.st = {i: cls.cold.spend_stateless(i, MSG) for i in (cls.a, cls.b, cls.c)}

    def test_view_key(self):
        self.assertEqual(len(self.cold.view.encode()), 37 + 16 * (16 + 4))
        self.assertEqual(self.view, self.cold.view)
        with self.assertRaises(ValueError):
            ho.View.decode(self.cold.view.encode()[:-1])

    def test_fast_spend_unchanged(self):
        spk = self.view.script_pubkey(20)
        st = self.cold.spend(20, MSG)
        self.assertEqual([len(x) for x in st], [548, 50, 129])
        self.assertEqual(p2mr.witness_size(st), 733)
        self.assertTrue(ho.verify(spk, MSG, st))
        bump = self.cold.spend(20, b"n" * 32)
        self.assertEqual(p2mr.witness_size(bump), 749)
        self.assertTrue(ho.verify(spk, b"n" * 32, bump))

    def test_stateless_spend(self):
        spk = self.view.script_pubkey(self.a)
        st = self.st[self.a]
        self.assertEqual([len(x) for x in st], [5777, 50, 33])
        self.assertEqual(p2mr.witness_size(st), 5866)
        self.assertTrue(ho.verify(spk, MSG, st))
        self.assertFalse(ho.verify(spk, b"x" * 32, st))
        self.assertFalse(ho.verify(self.view.script_pubkey(self.b), MSG, st))
        for item, pos in ((0, 5), (0, 3000), (1, 3), (1, 20), (1, 40), (2, 0), (2, 9)):
            bad = list(st)
            bad[item] = flip(st[item], pos)
            self.assertFalse(ho.verify(spk, MSG, bad), (item, pos))

    def test_paths_do_not_cross(self):
        spk = self.view.script_pubkey(self.a)
        fast = self.cold.spend(self.a, MSG)
        st = self.st[self.a]
        self.assertTrue(ho.verify(spk, MSG, fast))
        # a stateless signature against an option leaf, a stateful one against the fallback leaf
        self.assertFalse(ho.verify(spk, MSG, [st[0], fast[1], fast[2]]))
        self.assertFalse(ho.verify(spk, MSG, [fast[0], st[1], st[2]]))

    def test_linking_is_exactly_by_stateless_key(self):
        a, b, c = self.st[self.a], self.st[self.b], self.st[self.c]
        # same key: the 32 key bytes are visible in both
        shared = windows(a) & windows(b)
        self.assertIn(a[1][1:17], shared)
        self.assertIn(a[1][17:33], shared)
        self.assertEqual(a[1][1:33], b[1][1:33])
        self.assertNotEqual(a[1][33:49], b[1][33:49])       # blinds differ
        # another key: nothing in common
        self.assertFalse(windows(a) & windows(c))
        # a fast spend shares nothing with any stateless spend
        fast = self.cold.spend(21, MSG)
        for st in (a, b, c):
            self.assertFalse(windows(fast) & windows(st))

    def test_restored_signer_and_empty_pool(self):
        lost = ho.Signer(SEED, n=16, k=8, depth=3, m=4, restored=True)
        self.assertEqual(lost.view, self.cold.view)
        with self.assertRaises(LookupError):
            lost.spend(self.c, MSG)
        self.assertTrue(ho.verify(self.view.script_pubkey(self.c), MSG, self.st[self.c]))
        small = ho.Signer(SEED, n=8, k=8, depth=0, m=1)
        for i in range(8):
            small.spend(i, MSG)
        with self.assertRaises(LookupError):
            small.spend(8, MSG)
        st = small.spend_stateless(8, MSG)
        self.assertTrue(ho.verify(small.view.script_pubkey(8), MSG, st))

    def test_addresses(self):
        spks = {self.view.script_pubkey(i) for i in range(30)}
        self.assertEqual(len(spks), 30)
        self.assertNotIn(p2mr.script_pubkey(self.cold.pool.view, 0), spks)
        other = ho.Signer(bytes(32), n=16, k=8, depth=0, m=1)
        self.assertNotIn(other.view.script_pubkey(0), spks)
        self.assertTrue(self.view.address(0).startswith("bcrt1z"))

    def test_w256_fast_spend(self):
        cold = ho.Signer(SEED, n=16, k=8, depth=1, m=1, wots=pool.W256)
        st = cold.spend(0, MSG)
        self.assertEqual(p2mr.witness_size(st), 477)
        self.assertTrue(ho.verify(cold.view.script_pubkey(0), MSG, st))


if __name__ == "__main__":
    unittest.main(verbosity=2)
