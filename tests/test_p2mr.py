"""Tests and size accounting for hdshrincs/p2mr.py. Synthetic seeds only.
The opcodes are hypothetical, see the module docstring."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hdshrincs import bitcoin as btc
from hdshrincs import p2mr
from hdshrincs import pool

SEED = bytes(range(32))
MSG = b"m" * 32
NEEDS_ZK = unittest.skipIf(pool.zk is None, "run ./build.sh first")


def flip(b, pos):
    return b[:pos] + bytes([b[pos] ^ 1]) + b[pos + 1:]


class Fast(unittest.TestCase):
    def test_fast_spend_and_size(self):
        s = pool.Signer(SEED, account=1)
        spk = p2mr.script_pubkey(s.view, 7)
        st = p2mr.spend(s, 7, b"tx")
        self.assertTrue(p2mr.verify(spk, b"tx", st))
        # sig 548, script 68, control 1 + 32 * (1 + log2 K) = 129
        self.assertEqual([len(x) for x in st], [548, 68, 129])
        self.assertEqual(p2mr.witness_size(st), 751)
        st2 = p2mr.spend(s, 7, b"tx bumped")
        self.assertTrue(p2mr.verify(spk, b"tx bumped", st2))
        self.assertEqual(p2mr.witness_size(st2), 767)
        self.assertEqual(st2[1], st[1])           # same anchor, same leaf

    def test_address_shape(self):
        s = pool.Signer(SEED, account=1)
        spk = p2mr.script_pubkey(s.view, 3)
        self.assertEqual(spk[:2], b"\x52\x20")
        self.assertEqual(spk[2:], p2mr.root(s.view, 3))
        addr = p2mr.address(s.view, 3)
        self.assertTrue(addr.startswith("bcrt1z"))
        self.assertEqual(btc.segwit_decode("bcrt", addr), (2, spk[2:]))

    def test_rejections(self):
        s = pool.Signer(SEED, account=2)
        spk = p2mr.script_pubkey(s.view, 3)
        st = p2mr.spend(s, 3, b"tx")
        self.assertTrue(p2mr.verify(spk, b"tx", st))
        self.assertFalse(p2mr.verify(spk, b"other", st))
        self.assertFalse(p2mr.verify(p2mr.script_pubkey(s.view, 4), b"tx", st))
        sig, script, control = st
        for pos in (0, 1, 100, 300, len(sig) - 1):
            self.assertFalse(p2mr.verify(spk, b"tx", [flip(sig, pos), script, control]), pos)
        # script: pkseed 1..16, blind 17..32, root 33..48
        for pos in (1, 16, 17, 32, 33, 48):
            self.assertFalse(p2mr.verify(spk, b"tx", [sig, flip(script, pos), control]), pos)
        for pos in (1, 40, len(control) - 1):
            self.assertFalse(p2mr.verify(spk, b"tx", [sig, script, flip(control, pos)]), pos)
        self.assertFalse(p2mr.verify(spk, b"tx", [sig, script, flip(control, 0)]))
        self.assertFalse(p2mr.verify(spk, b"tx", [sig, script, b"\xc0" + control[1:]]))
        self.assertFalse(p2mr.verify(spk, b"tx", [sig, script, control[:-32]]))
        self.assertFalse(p2mr.verify(spk, b"tx", [sig, script, control + bytes(32) * 128]))
        self.assertFalse(p2mr.verify(spk, b"tx", [sig, script, control[:-1]]))
        self.assertFalse(p2mr.verify(spk, b"tx", [sig, script]))
        self.assertFalse(p2mr.verify(spk, b"tx", [b"", sig, script, control]))
        self.assertFalse(p2mr.verify(spk[:-1], b"tx", st))
        self.assertFalse(p2mr.verify(b"\x51\x20" + spk[2:], b"tx", st))

    def test_unknown_script_rejected(self):
        # A tree built by hand around a script that is neither template.
        script = b"\x51"                       # OP_TRUE
        leaf = p2mr.leaf_hash(script)
        other = p2mr.leaf_hash(b"\x52")
        spk = btc.script_pubkey(p2mr.branch(leaf, other))
        control = bytes([0xC1]) + other
        self.assertFalse(p2mr.verify(spk, b"tx", [b"", script, control]))
        # Right length and ends, wrong template bytes.
        s = pool.Signer(SEED, account=2)
        st = p2mr.spend(s, 1, b"tx")
        bad = b"\x31" + st[1][1:]
        leaf = p2mr.leaf_hash(bad)
        spk = btc.script_pubkey(p2mr.branch(leaf, other))
        self.assertFalse(p2mr.verify(spk, b"tx", [st[0], bad, bytes([0xC1]) + other]))

    def test_recognise_own_scripts(self):
        a, b = pool.Signer(SEED, account=3), pool.Signer(SEED, account=4)
        mine = {p2mr.script_pubkey(a.view, i) for i in range(50)}
        theirs = {p2mr.script_pubkey(b.view, i) for i in range(50)}
        self.assertEqual(len(mine), 50)
        self.assertFalse(mine & theirs)
        view = pool.View.decode(a.view.encode())
        chain = list(theirs)[:20] + list(mine)[:10] + [btc.script_pubkey(bytes(32))]
        found = {s for s in chain
                 if any(p2mr.script_pubkey(view, i) == s for i in range(50))}
        self.assertEqual(found, set(list(mine)[:10]))

    def test_privacy_no_shared_window(self):
        s = pool.Signer(SEED, account=5)
        wits = []
        for i in range(12):
            st = p2mr.spend(s, i, b"tx%d" % i)
            self.assertTrue(p2mr.verify(p2mr.script_pubkey(s.view, i), b"tx%d" % i, st))
            # The constant of the unused root slot is public and the same in
            # every wallet. Cut it out, then no 16-byte window may repeat.
            self.assertEqual(btc.witness_bytes(st).count(p2mr.DISABLED), 1)
            wits.append(btc.witness_bytes(st).replace(p2mr.DISABLED, b""))
        seen = {}
        for n, w in enumerate(wits):
            for off in range(len(w) - 15):
                win = w[off:off + 16]
                self.assertIn(seen.setdefault(win, n), (n,), (n, off))
        # The check above must have teeth: a shared window is detected.
        a, b = bytes(range(40)), bytes(range(5, 45))
        wins = {a[o:o + 16] for o in range(25)}
        self.assertTrue(any(b[o:o + 16] in wins for o in range(25)))

    def test_restored_signer_has_no_fast_path(self):
        s = pool.Signer(SEED, account=6, restored=True)
        with self.assertRaises(LookupError):
            p2mr.spend(s, 1, b"tx")


class Wots256(unittest.TestCase):
    def test_fast_spend_is_495_bytes(self):
        cold = pool.Signer(SEED, n=16, k=8, depth=1, wots=pool.W256)
        spk = p2mr.script_pubkey(cold.view, 0)
        st = p2mr.spend(cold, 0, MSG)
        self.assertEqual([len(x) for x in st], [292, 68, 129])
        self.assertEqual(p2mr.witness_size(st), 495)
        self.assertTrue(p2mr.verify(spk, MSG, st))
        self.assertFalse(p2mr.verify(spk, b"x" * 32, st))


class Hashing(unittest.TestCase):
    def test_bip341_leaf_vector(self):
        # Vector quoted from memory by the requester.
        script = bytes.fromhex(
            "20d85a959b0290bf19bb89ed43c916be835475d013da4b362117393e25a48229b8ac")
        self.assertEqual(
            p2mr.leaf_hash(script).hex(),
            "5b75adecf53548f3ec6ad7d78383bf84cc57b55a3127c72b9a2481752dd88b21")

    def test_branch_sorts(self):
        a, b = bytes(32), bytes([1]) * 32
        self.assertEqual(p2mr.branch(a, b), p2mr.branch(b, a))

    def test_merkle_paths(self):
        hs = [bytes([n]) * 32 for n in range(8)]
        for j in range(8):
            r, path = p2mr.merkle(hs, j)
            node = hs[j]
            for p in path:
                node = p2mr.branch(node, p)
            self.assertEqual(node, r)
            self.assertEqual(len(path), 3)

    def test_option_leaf_slots(self):
        # The blind is pushed and dropped. The stateless-root slot is the
        # constant, so no root slot of any option leaf depends on the address.
        signer = pool.Signer(SEED, n=16, k=8, depth=3)
        blinds = set()
        for i in range(20):
            options, _, _, _, picks = p2mr._tree(signer.view, i)
            for script, a in zip(options, picks):
                blind, pkseed, sl_root, sf_root = p2mr.parse_key_script(script)
                self.assertEqual(sl_root, p2mr.DISABLED)
                self.assertEqual((pkseed, sf_root), (signer.view.pkseed(a), signer.view.anchors[a]))
                self.assertEqual(script[:1] + script[17:19], b"\x10\x75\x30")
                blinds.add(blind)
        self.assertEqual(len(blinds), 20 * 8)

    def test_old_leaf_shape_is_rejected(self):
        # The earlier 50-byte leaf, blind in the stateless-root slot.
        self.assertIsNone(p2mr.parse_key_script(
            b"\x30" + bytes(48) + bytes([p2mr.OP_CHECKSHRINCS])))
        good = p2mr.key_script(b"b" * 16, b"s" * 16, bytes(16), b"r" * 16)
        self.assertEqual(p2mr.parse_key_script(good), (b"b" * 16, b"s" * 16, bytes(16), b"r" * 16))
        for pos in (0, 17, 18, 67):
            bad = good[:pos] + bytes([good[pos] ^ 1]) + good[pos + 1:]
            self.assertIsNone(p2mr.parse_key_script(bad), pos)

    def test_script_sizes(self):
        self.assertEqual(len(p2mr.option_script(bytes(16), bytes(16), bytes(16))), 68)
        self.assertEqual(p2mr.KEY_SCRIPT_BYTES, 68)
        self.assertEqual(len(p2mr.fallback_script(bytes(16), bytes(16))), 34)


@NEEDS_ZK
class Fallback(unittest.TestCase):
    def test_fallback_spend(self):
        s = pool.Signer(SEED, account=7)
        spk = p2mr.script_pubkey(s.view, 2)
        st = p2mr.spend_fallback(s, 2, b"tx")
        self.assertTrue(p2mr.verify(spk, b"tx", st))
        self.assertEqual([len(x) for x in st], [4346, 34, 33])
        self.assertEqual(p2mr.witness_size(st), 1 + (3 + 4346) + (1 + 34) + (1 + 33))
        self.assertEqual(p2mr.witness_size(st), 4419)

    def test_fallback_rejections(self):
        s = pool.Signer(SEED, account=8)
        spk = p2mr.script_pubkey(s.view, 2)
        proof, script, control = p2mr.spend_fallback(s, 2, b"tx")
        self.assertFalse(p2mr.verify(spk, b"other", [proof, script, control]))
        self.assertFalse(p2mr.verify(p2mr.script_pubkey(s.view, 3), b"tx",
                                     [proof, script, control]))
        for pos in (0, 1000, len(proof) - 1):
            self.assertFalse(p2mr.verify(spk, b"tx", [flip(proof, pos), script, control]))
        for pos in (1, 16, 17, 32):
            self.assertFalse(p2mr.verify(spk, b"tx", [proof, flip(script, pos), control]))
        self.assertFalse(p2mr.verify(spk, b"tx", [proof, script, flip(control, 5)]))
        self.assertFalse(p2mr.verify(spk, b"tx", [proof, script, b"\xc0" + control[1:]]))
        self.assertFalse(p2mr.verify(spk, b"tx", [proof, script, b""]))

    def test_restored_signer_fallback_works(self):
        s = pool.Signer(SEED, account=9, restored=True)
        spk = p2mr.script_pubkey(s.view, 4)
        with self.assertRaises(LookupError):
            p2mr.spend(s, 4, b"tx")
        self.assertTrue(p2mr.verify(spk, b"tx", p2mr.spend_fallback(s, 4, b"tx")))

    def test_fallback_bound_to_message(self):
        # A fallback proof cannot be replayed on another message.
        s = pool.Signer(SEED, account=10)
        st = p2mr.spend_fallback(s, 1, b"tx")
        self.assertFalse(p2mr.verify(p2mr.script_pubkey(s.view, 1), b"tx2", st))


if __name__ == "__main__":
    unittest.main()
