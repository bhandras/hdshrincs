"""Tests and size accounting for hdshrincs/p2mr.py. Synthetic seeds only.
The CHECKSIGMUX scheme flags and the proof opcode are hypothetical, see the
module docstring."""
import hashlib
import sys
import unittest
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hdshrincs import bitcoin as btc
from hdshrincs import hashonly
from hdshrincs import p2mr
from hdshrincs import pool

SEED = bytes(range(32))
NEEDS_ZK = unittest.skipIf(pool.proof_engine() is None, "run ./build.sh first")


def flip(b, pos):
    return b[:pos] + bytes([b[pos] ^ 1]) + b[pos + 1:]


def txc(view, i, tag=b"tx", outputs=1):
    """A one-input transaction spending address i. The tag picks the funding
    outpoint, so another tag is another message."""
    tx = btc.Tx(2, [btc.TxIn(hashlib.sha256(tag).digest(), 0)],
                [btc.TxOut(90_000 - n, b"\x51\x20" + bytes(32)) for n in range(outputs)], 0)
    return btc.TxContext(tx, 0, (btc.TxOut(100_000, p2mr.script_pubkey(view, i)),))


class Fast(unittest.TestCase):
    def test_fast_spend_and_size(self):
        s = pool.Signer(SEED, account=1, create=True)
        spk = p2mr.script_pubkey(s.view, 7)
        st = p2mr.spend(s, 7, txc(s.view, 7))
        self.assertTrue(p2mr.verify(spk, txc(s.view, 7), st))
        # sig 548 + hash_type, script 69, control 1 + 32 * (1 + log2 K) = 129
        self.assertEqual([len(x) for x in st], [549, 69, 129])
        self.assertEqual(p2mr.witness_size(st), 753)
        st2 = p2mr.spend(s, 7, txc(s.view, 7, b"tx bumped"))
        self.assertTrue(p2mr.verify(spk, txc(s.view, 7, b"tx bumped"), st2))
        self.assertEqual(p2mr.witness_size(st2), 769)
        self.assertEqual(st2[1], st[1])           # same anchor, same leaf

    def test_address_shape(self):
        s = pool.Signer(SEED, account=1, create=True)
        spk = p2mr.script_pubkey(s.view, 3)
        self.assertEqual(spk[:2], b"\x52\x20")
        self.assertEqual(spk[2:], p2mr.root(s.view, 3))
        addr = p2mr.address(s.view, 3)
        self.assertTrue(addr.startswith("bcrt1z"))
        self.assertEqual(btc.segwit_decode("bcrt", addr), (2, spk[2:]))

    def test_rejections(self):
        s = pool.Signer(SEED, account=2, create=True)
        spk, c = p2mr.script_pubkey(s.view, 3), txc(s.view, 3)
        st = p2mr.spend(s, 3, c)
        self.assertTrue(p2mr.verify(spk, c, st))
        self.assertFalse(p2mr.verify(spk, txc(s.view, 3, b"other"), st))
        self.assertFalse(p2mr.verify(p2mr.script_pubkey(s.view, 4), txc(s.view, 4), st))
        self.assertFalse(p2mr.verify(p2mr.script_pubkey(s.view, 4), c, st))
        sig, script, control = st
        for pos in (0, 1, 100, 300, len(sig) - 2, len(sig) - 1):
            self.assertFalse(p2mr.verify(spk, c, [flip(sig, pos), script, control]), pos)
        # script: blind 1..16, flag 19, pkseed 20..35, stateless slot 36..51, root 52..67
        for pos in (1, 16, 19, 20, 35, 36, 51, 52, 67):
            self.assertFalse(p2mr.verify(spk, c, [sig, flip(script, pos), control]), pos)
        for pos in (1, 40, len(control) - 1):
            self.assertFalse(p2mr.verify(spk, c, [sig, script, flip(control, pos)]), pos)
        for byte in (0xC0, 0xC1, 0xC2):          # parity bit or leaf version wrong
            self.assertFalse(p2mr.verify(spk, c, [sig, script, bytes([byte]) + control[1:]]))
        self.assertFalse(p2mr.verify(spk, c, [sig, script, control[:-32]]))
        self.assertFalse(p2mr.verify(spk, c, [sig, script, control + bytes(32) * 128]))
        self.assertFalse(p2mr.verify(spk, c, [sig, script, control[:-1]]))
        self.assertFalse(p2mr.verify(spk, c, [sig, script]))
        self.assertFalse(p2mr.verify(spk, c, [b"", sig, script, control]))
        self.assertFalse(p2mr.verify(spk[:-1], c, st))
        self.assertFalse(p2mr.verify(b"\x51\x20" + spk[2:], c, st))

    def test_unknown_script_rejected(self):
        # A tree built by hand around a script that is neither template.
        script = b"\x51"                       # OP_TRUE
        leaf = p2mr.leaf_hash(script)
        other = p2mr.leaf_hash(b"\x52")
        spk = btc.script_pubkey(p2mr.branch(leaf, other))
        view = pool.Signer(SEED, account=2).view
        tx = txc(view, 1)
        c = btc.TxContext(tx.tx, 0, (btc.TxOut(100_000, spk),))
        self.assertFalse(p2mr.verify(spk, c, [b"", script, bytes([0xC1]) + other]))
        # Right length and ends, an undefined flag or wrong template bytes.
        s = pool.Signer(SEED, account=2, create=True)
        st = p2mr.spend(s, 1, txc(s.view, 1))
        for bad in (st[1][:19] + b"\x03" + st[1][20:], b"\x31" + st[1][1:]):
            leaf = p2mr.leaf_hash(bad, p2mr.MUX_LEAF)
            spk = btc.script_pubkey(p2mr.branch(leaf, other))
            c = btc.TxContext(tx.tx, 0, (btc.TxOut(100_000, spk),))
            self.assertFalse(p2mr.verify(spk, c, [st[0], bad, bytes([0xC3]) + other]))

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
        s = pool.Signer(SEED, account=5, create=True)
        wits = []
        for i in range(12):
            c = txc(s.view, i, b"tx%d" % i)
            st = p2mr.spend(s, i, c)
            self.assertTrue(p2mr.verify(p2mr.script_pubkey(s.view, i), c, st))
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
            p2mr.spend(s, 1, txc(s.view, 1))


class Checksigmux(unittest.TestCase):
    """The CHECKSIGMUX rules that the key leaves follow."""
    @classmethod
    def setUpClass(cls):
        cls.s = pool.Signer(SEED, n=64, k=8, depth=3, account=11, create=True)

    # The address commits to F (pool.F), and the proof engine and its SHA-256
    # stand-in give different F, so the values that depend on it are pinned for
    # both: address, BIP 342 message, witness hash.
    VECTOR = {
        True: ("52200b4b049d50373f64542d81029d86f1c8974759f54c83155f73d40eae31077eb3",  # ./build.sh
               "6a083a3248db10ceae59f5ca77a6b93211d5dc8d9c889ae6cc8ab144c322bca9",
               "a3c7e9cc1562bb0046b872afb2f74a29ae2fd036e7c6960fb59af2f3052a1f22"),
        False: ("52200a8a2608226b5bf89f1d7aa3351565cf77d8fc4ef8b0584d7594cbe1199cf77e",  # stand-in
                "6143db1ae8545c268c1e56bee0a8100a449aaaded17bf737f9c1bd70bb1963b1",
                "37d4b8d282fb41c7dc8a28f16a9e05534b7cfea40c058b7cbbec24ec6243b19f"),
    }

    def test_vector(self):
        # Pinned: address, leaf hash, BIP 342 message and the whole witness.
        s = pool.Signer(SEED, n=16, k=8, depth=3, account=20, create=True)
        c = txc(s.view, 7)
        self.assertEqual(s.free(7)[0], 12)
        st = p2mr.spend(s, 7, c, anchor=12)
        leaf = p2mr.leaf_hash(st[1], p2mr.MUX_LEAF)
        spk, msg, wit = self.VECTOR[pool.proof_engine() is not None]
        self.assertEqual(p2mr.script_pubkey(s.view, 7).hex(), spk)
        self.assertEqual(leaf.hex(),
                         "b20a5b4b3ea9341a13d00574495d2ef29f267650c22f7a7df4ccdaacb0009d8b")
        self.assertEqual(p2mr.key_sighash(c, leaf, p2mr.FLAG_SHRINCS, btc.SIGHASH_ALL).hex(), msg)
        self.assertEqual(hashlib.sha256(btc.witness_bytes(st)).hexdigest(), wit)
        self.assertTrue(p2mr.verify(p2mr.script_pubkey(s.view, 7), c, st))

    def test_leaf_version_control_byte_and_flag(self):
        st = p2mr.spend(self.s, 0, txc(self.s.view, 0))
        sig, script, control = st
        self.assertEqual(control[0], 0xC3)
        self.assertEqual(script[18:20], b"\x31" + bytes([p2mr.FLAG_SHRINCS]))
        self.assertEqual(script[-1], p2mr.OP_CHECKSIG)
        options, hashes, _, _, _ = p2mr._tree(self.s.view, 0)
        self.assertEqual(hashes, [p2mr.leaf_hash(o, 0xC2) for o in options])
        self.assertNotEqual(hashes[0], p2mr.leaf_hash(options[0], 0xC0))

    def test_message_is_the_bip342_message(self):
        # key_version is the flag. The draft verifier accepts the signature
        # on that message, and only on that one.
        c = txc(self.s.view, 1)
        sig, script, _ = p2mr.spend(self.s, 1, c)
        leaf = p2mr.leaf_hash(script, 0xC2)
        _, pkseed, sl_root, sf_root, _ = p2mr.parse_key_script(script)
        key = pkseed + sl_root + sf_root
        for version, ok in ((p2mr.FLAG_SHRINCS, True), (0, False)):
            msg = btc.tapscript_sighash(c, btc.SIGHASH_ALL, leaf, key_version=version)
            self.assertEqual(p2mr.ref.shrincs_verify(msg, sig[:-1], pool.CTX, key), ok)

    def test_hash_types(self):
        for n, ht in enumerate((btc.SIGHASH_ALL, btc.SIGHASH_NONE, btc.SIGHASH_SINGLE,
                                0x81, 0x82, 0x83)):
            i, c = 2 + n, txc(self.s.view, 2 + n)
            spk = p2mr.script_pubkey(self.s.view, i)
            st = p2mr.spend(self.s, i, c, hash_type=ht)
            self.assertEqual(st[0][-1], ht)
            self.assertTrue(p2mr.verify(spk, c, st), ht)
            for other in (0x00, 0x04, 0x80, ht ^ 0x80):
                bad = [st[0][:-1] + bytes([other])] + st[1:]
                self.assertFalse(p2mr.verify(spk, c, bad), (ht, other))
        # SIGHASH_NONE does not commit to the outputs, SIGHASH_ALL does.
        c, spk = txc(self.s.view, 9), p2mr.script_pubkey(self.s.view, 9)
        st = p2mr.spend(self.s, 9, c, hash_type=btc.SIGHASH_NONE)
        more = txc(self.s.view, 9, outputs=2)
        self.assertTrue(p2mr.verify(spk, more, st))
        st = p2mr.spend(self.s, 9, c, hash_type=btc.SIGHASH_ALL)
        self.assertFalse(p2mr.verify(spk, more, st))

    def test_bad_hash_types_take_no_anchor(self):
        c = btc.TxContext(btc.Tx(2, [btc.TxIn(bytes(32), 0)], [], 0), 0,
                          (btc.TxOut(1, p2mr.script_pubkey(self.s.view, 10)),))
        for ht in (btc.SIGHASH_DEFAULT, 0x04, btc.SIGHASH_SINGLE):   # SINGLE: no output 0
            with self.assertRaises(ValueError):
                p2mr.spend(self.s, 10, c, hash_type=ht)
        self.assertEqual(len(self.s.free(10)), 8)

    def test_empty_and_oversized_signature(self):
        c, spk = txc(self.s.view, 11), p2mr.script_pubkey(self.s.view, 11)
        st = p2mr.spend(self.s, 11, c)
        self.assertFalse(p2mr.verify(spk, c, [b""] + st[1:]))
        self.assertFalse(p2mr.verify(spk, c, [bytes(6001)] + st[1:]))

    def test_sigops_budget(self):
        # 50 plus the serialized witness. The scheme BIP sets the cost.
        c, spk = txc(self.s.view, 12), p2mr.script_pubkey(self.s.view, 12)
        st = p2mr.spend(self.s, 12, c)
        self.assertEqual(p2mr.sigops_budget(st), 803)
        self.assertTrue(p2mr.verify(spk, c, st, sigops_cost=803))
        self.assertFalse(p2mr.verify(spk, c, st, sigops_cost=804))

    def test_spent_output_must_be_this_address(self):
        c = txc(self.s.view, 13)
        st = p2mr.spend(self.s, 13, c)
        self.assertFalse(p2mr.verify(p2mr.script_pubkey(self.s.view, 13), txc(self.s.view, 14), st))


class Wots256(unittest.TestCase):
    def test_fast_spend_is_497_bytes(self):
        cold = pool.Signer(SEED, n=16, k=8, depth=1, wots=pool.W256, create=True)
        spk, c = p2mr.script_pubkey(cold.view, 0), txc(cold.view, 0)
        st = p2mr.spend(cold, 0, c)
        self.assertEqual([len(x) for x in st], [293, 69, 129])
        self.assertEqual(p2mr.witness_size(st), 497)
        self.assertEqual(st[1][19], p2mr.FLAG_W256)
        self.assertTrue(p2mr.verify(spk, c, st))
        self.assertFalse(p2mr.verify(spk, txc(cold.view, 0, b"x"), st))
        # A decoded view needs the parameter set to give the same addresses.
        self.assertNotEqual(p2mr.script_pubkey(pool.View.decode(cold.view.encode()), 0), spk)
        self.assertEqual(p2mr.script_pubkey(pool.View.decode(cold.view.encode(), pool.W256), 0),
                         spk)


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
                blind, pkseed, sl_root, sf_root, flag = p2mr.parse_key_script(script)
                self.assertEqual((sl_root, flag), (p2mr.DISABLED, p2mr.FLAG_SHRINCS))
                self.assertEqual((pkseed, sf_root), (signer.view.pkseed(a), signer.view.anchors[a]))
                self.assertEqual(script[:1] + script[17:19], b"\x10\x75\x31")
                blinds.add(blind)
        self.assertEqual(len(blinds), 20 * 8)

    def test_old_leaf_shapes_are_rejected(self):
        # The 50-byte leaf with the blind in a root slot, and the 68-byte leaf
        # with the hypothetical OP_CHECKSHRINCS (0xBB).
        self.assertIsNone(p2mr.parse_key_script(b"\x30" + bytes(48) + b"\xbb"))
        self.assertIsNone(p2mr.parse_key_script(
            b"\x10" + bytes(16) + b"\x75\x30" + bytes(48) + b"\xbb"))
        good = p2mr.key_script(b"b" * 16, b"s" * 16, bytes(16), b"r" * 16)
        self.assertEqual(p2mr.parse_key_script(good),
                         (b"b" * 16, b"s" * 16, bytes(16), b"r" * 16, p2mr.FLAG_SHRINCS))
        for pos in (0, 17, 18, 19, 68):
            bad = good[:pos] + bytes([good[pos] ^ 4]) + good[pos + 1:]
            self.assertIsNone(p2mr.parse_key_script(bad), pos)

    def test_script_sizes(self):
        self.assertEqual(len(p2mr.option_script(bytes(16), bytes(16), bytes(16))), 69)
        self.assertEqual(p2mr.KEY_SCRIPT_BYTES, 69)
        self.assertEqual(len(p2mr.fallback_script(bytes(16), bytes(16))), 34)


class FakeZk:
    """Stands in for the proof engine: a "proof" is a hash of the statement
    and the context. Checks the plumbing of the proof leaf, not the proof."""
    MAX_PAIRS = 32

    @staticmethod
    def f(x, r):
        return pool.h16(b"Fzk", x, r)

    @staticmethod
    def prove(pairs, authority, context):
        return hashlib.sha256(repr(pairs).encode() + context).digest()

    @staticmethod
    def verify(pairs, proof, context):
        return proof == FakeZk.prove(pairs, None, context)


@unittest.skipIf(pool.proof_engine() is not None, "the real engine is tested below")
class FallbackPlumbing(unittest.TestCase):
    @patch.object(pool, "proof_engine", return_value=FakeZk)
    def test_proof_leaf_message(self, _engine):
        s = pool.Signer(SEED, n=8, k=8, depth=1, account=12, create=True)
        spk, c = p2mr.script_pubkey(s.view, 2), txc(s.view, 2)
        st = p2mr.spend_fallback(s, 2, c)
        self.assertFalse(hashonly.verify(spk, c, st))
        self.assertEqual(st[2][0], 0xC1)            # leaf version 0xC0
        self.assertTrue(p2mr.verify(spk, c, st))
        self.assertFalse(p2mr.verify(spk, txc(s.view, 2, b"other"), st))
        self.assertFalse(p2mr.verify(spk, c, [st[0], st[1], b"\xc3" + st[2][1:]]))


@NEEDS_ZK
class Fallback(unittest.TestCase):
    def test_fallback_spend(self):
        s = pool.Signer(SEED, account=7, create=True)
        spk, c = p2mr.script_pubkey(s.view, 2), txc(s.view, 2)
        st = p2mr.spend_fallback(s, 2, c)
        self.assertFalse(hashonly.verify(spk, c, st))
        self.assertTrue(p2mr.verify(spk, c, st))
        self.assertEqual([len(x) for x in st], [4346, 34, 33])
        self.assertEqual(st[2][0], 0xC1)
        self.assertEqual(p2mr.witness_size(st), 1 + (3 + 4346) + (1 + 34) + (1 + 33))
        self.assertEqual(p2mr.witness_size(st), 4419)

    def test_fallback_rejections(self):
        s = pool.Signer(SEED, account=8, create=True)
        spk, c = p2mr.script_pubkey(s.view, 2), txc(s.view, 2)
        with self.assertRaisesRegex(ValueError, "spent output"):
            p2mr.spend_fallback(s, 3, c)
        proof, script, control = p2mr.spend_fallback(s, 2, c)
        self.assertFalse(p2mr.verify(spk, txc(s.view, 2, b"other"), [proof, script, control]))
        self.assertFalse(p2mr.verify(p2mr.script_pubkey(s.view, 3), txc(s.view, 3),
                                     [proof, script, control]))
        for pos in (0, 1000, len(proof) - 1):
            self.assertFalse(p2mr.verify(spk, c, [flip(proof, pos), script, control]))
        for pos in (1, 16, 17, 32):
            self.assertFalse(p2mr.verify(spk, c, [proof, flip(script, pos), control]))
        self.assertFalse(p2mr.verify(spk, c, [proof, script, flip(control, 5)]))
        for byte in (0xC0, 0xC3):
            self.assertFalse(p2mr.verify(spk, c, [proof, script, bytes([byte]) + control[1:]]))
        self.assertFalse(p2mr.verify(spk, c, [proof, script, b""]))

    def test_restored_signer_fallback_works(self):
        s = pool.Signer(SEED, account=9, restored=True)
        spk, c = p2mr.script_pubkey(s.view, 4), txc(s.view, 4)
        with self.assertRaises(LookupError):
            p2mr.spend(s, 4, c)
        self.assertTrue(p2mr.verify(spk, c, p2mr.spend_fallback(s, 4, c)))

    def test_fallback_bound_to_message(self):
        # A fallback proof cannot be replayed on another transaction.
        s = pool.Signer(SEED, account=10, create=True)
        st = p2mr.spend_fallback(s, 1, txc(s.view, 1))
        self.assertFalse(p2mr.verify(p2mr.script_pubkey(s.view, 1), txc(s.view, 1, b"tx2"), st))


if __name__ == "__main__":
    unittest.main()
