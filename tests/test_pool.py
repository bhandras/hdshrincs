"""Tests and size accounting for hdshrincs/pool.py. Synthetic seeds only."""
import collections
import hashlib
import itertools
import random
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hdshrincs import pool as hd
from hdshrincs.vendor import shrincs as ref

SEED = bytes(range(32))


def fields(wit):
    """All 16-byte aligned fields of a fast witness, the anchor root included."""
    levels = wit[2]
    body = wit[3:]
    out = {body[i:i+16] for i in range(0, 64, 16)}
    tail = 16 * (levels + 1)
    sig, path = body[64:-tail], body[-tail:]
    out |= {sig[1:17]} | {sig[20+i:36+i] for i in range(0, len(sig) - 20, 16)}
    out |= {path[i:i+16] for i in range(0, tail, 16)}
    return out


class Pool(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cold = hd.Signer(SEED, n=64, k=8, depth=3, create=True)
        cls.view = hd.View.decode(cls.cold.view.encode())

    def test_view_derives_without_signer(self):
        self.assertEqual(len(self.view.encode()), 49 + 16 * 64)
        addrs = {self.view.address(i) for i in range(5000)}
        self.assertEqual(len(addrs), 5000)

    def test_fast_spend_and_size(self):
        cold = hd.Signer(SEED, n=64, k=8, depth=3, account=1, create=True)
        d = cold.view.address(7)
        w = cold.spend(7, b"tx")
        self.assertTrue(hd.verify(d, b"tx", w))
        self.assertEqual(len(w), 3 + 64 + 548 + 16 * 4)   # 679

    def test_rejects(self):
        cold = hd.Signer(SEED, n=64, k=8, depth=3, account=2, create=True)
        d, w = cold.view.address(3), cold.spend(3, b"tx")
        self.assertFalse(hd.verify(d, b"other", w))
        self.assertFalse(hd.verify(cold.view.address(4), b"tx", w))
        for pos in (1, 5, 21, 37, 53, 67, 80, 300, len(w) - 40, len(w) - 1):
            bad = w[:pos] + bytes([w[pos] ^ 1]) + w[pos+1:]
            self.assertFalse(hd.verify(d, b"tx", bad), pos)

    def test_view_holder_cannot_use_foreign_anchor(self):
        # A view holder knows every anchor root and blind, but no WOTS secret.
        # A signature from an anchor of its own fails under the honest root,
        # and its own root is not in the address.
        cold = hd.Signer(SEED, n=64, k=8, depth=3, account=3, create=True)
        other = hd.Signer(bytes(32), n=64, k=8, depth=3)
        d = cold.view.address(9)
        salt, picks, blinds, leaves, _, fb = cold.view.parts(9)
        key = other._anchors[0]
        sig = key.sign(d + b"tx")
        for root in (cold.view.anchors[picks[0]], key.root):
            forged = (hd.FAST + bytes([0, 3]) + salt + cold.view.pkseed(picks[0]) +
                      blinds[0] + root + sig + hd._siblings(salt, leaves, 0) + fb)
            self.assertFalse(hd.verify(d, b"tx", forged))

    def test_fee_bump_reuses_anchor(self):
        cold = hd.Signer(SEED, n=64, k=8, depth=3, account=4, create=True)
        d = cold.view.address(1)
        w1 = cold.spend(1, b"tx")
        w2 = cold.spend(1, b"tx with higher fee")
        self.assertTrue(hd.verify(d, b"tx with higher fee", w2))
        self.assertEqual(len(w2), len(w1) + 16)

    def test_no_shared_field_across_spends(self):
        cold = hd.Signer(SEED, n=64, k=8, depth=3, account=5, create=True)
        seen = []
        for i in range(24):
            w = cold.spend(i, b"tx%d" % i)
            self.assertTrue(hd.verify(cold.view.address(i), b"tx%d" % i, w))
            seen.append(fields(w))
        for a, b in itertools.combinations(seen, 2):
            self.assertFalse(a & b)

    @patch.object(hd, "secrets")
    def test_revealed_position_is_uniform(self, pool_secrets):
        # Replay the same draws so sampling noise can't randomly fail CI.
        # Only the pool's choice of a free candidate is under test here.
        pool_secrets.randbelow.side_effect = random.Random(0).randrange

        # After half the anchors are taken, always picking the first free
        # candidate would still favor early positions in the witness.
        counts = collections.Counter()
        for account in range(20, 26):
            cold = hd.Signer(SEED, n=64, k=8, depth=1, account=account, create=True)
            done = 0
            for i in range(200):
                try:
                    w = cold.spend(i, b"tx")
                except LookupError:
                    continue
                done += 1
                if done > 32:
                    counts[w[1]] += 1
        total = sum(counts.values())
        self.assertGreater(total, 150)
        for j in range(8):
            self.assertLess(abs(counts[j] / total - 1 / 8), 0.08, counts)

    def test_fee_bump_keeps_its_anchor(self):
        cold = hd.Signer(SEED, n=64, k=8, depth=3, account=10, create=True)
        roots = set()
        for n in range(4):
            msg = b"tx%d" % n
            w = cold.spend(2, msg)
            self.assertTrue(hd.verify(cold.view.address(2), msg, w))
            roots.add(w[51:67])
        self.assertEqual(len(roots), 1)
        with self.assertRaises(RuntimeError):
            cold.spend(2, b"fifth")      # anchor has 4 leaves

    def test_restored_signer_has_no_fast_path(self):
        cold = hd.Signer(SEED, n=64, k=8, depth=3, account=11, restored=True)
        self.assertEqual(cold.free(0), [])
        with self.assertRaises(LookupError):
            cold.spend(0, b"tx")
        self.assertEqual(cold.view.encode(),
                         hd.Signer(SEED, n=64, k=8, depth=3, account=11).view.encode())

    def test_exhaustion_falls_back(self):
        cold = hd.Signer(SEED, n=8, k=8, depth=1, account=6, create=True)
        for i in range(8):
            cold.spend(i, b"tx")
        with self.assertRaises(LookupError):
            cold.spend(8, b"tx")
        opens = [cold.fallback_opening(i) for i in (8, 9, 10)]
        for i, o in zip((8, 9, 10), opens):
            self.assertIsNotNone(hd.fallback_statement(cold.view.address(i), o))
        parts = [{o[j:j+16] for j in range(1, 49, 16)} for o in opens]
        for a, b in itertools.combinations(parts, 2):
            self.assertFalse(a & b)
        self.assertIsNone(hd.fallback_statement(cold.view.address(9), opens[0]))


class DraftAnchor(unittest.TestCase):
    """Anchors are SHRINCS stateful keys pk_seed || zeros(16) || root, signed
    through pool.sign_stateful and checked by the draft's shrincs_verify."""
    SK, PKSEED = bytes(range(32)), bytes(range(32, 48))
    ROOT = "6b2eb9e1c51ea209d0172281939af6bf"
    # SHA-256 of the signature of b"msg" with each leaf, first 16 bytes.
    SIGS = ["15caf3ac6705551591e07823320b8f05", "5f1b64095e2452b6cc5c459623d09910",
            "0913b115e866341a62c3f1d24481acf5", "a879fddcef7c095fd4d93396cff5f9a9"]

    def test_every_leaf_matches_shrincs_sign(self):
        anchor = hd.Anchor(self.SK, self.PKSEED, 3)
        self.assertEqual(anchor.root.hex(), self.ROOT)
        key = self.PKSEED + hd.DISABLED + anchor.root
        seckey = self.SK + self.PKSEED + hd.DISABLED + bytes([0, 3]) + anchor.root
        for q, (size, height, digest) in enumerate(zip(
                (548, 564, 580, 580), (254, 253, 252, 252), self.SIGS)):
            sig = anchor.sign(b"msg")
            self.assertEqual(sig, ref.shrincs_sign(b"msg", hd.CTX, seckey, q, None))
            self.assertEqual((len(sig), sig[0]), (size, height))
            self.assertEqual(hashlib.sha256(sig).hexdigest()[:32], digest)
            self.assertTrue(ref.shrincs_verify(b"msg", sig, hd.CTX, key))
            self.assertTrue(hd.anchor_verify(sig, self.PKSEED, anchor.root, b"msg"))
            self.assertFalse(ref.shrincs_verify(b"msh", sig, hd.CTX, key))
            self.assertFalse(ref.shrincs_verify(b"msg", sig, b"other context", key))
        with self.assertRaises(RuntimeError):
            anchor.sign(b"msg")             # 4 leaves at depth 3

    def test_context(self):
        anchor = hd.Anchor(self.SK, self.PKSEED, 1)
        key = self.PKSEED + hd.DISABLED + anchor.root
        sig = anchor.sign(b"msg", b"wallet context")
        self.assertTrue(ref.shrincs_verify(b"msg", sig, b"wallet context", key))
        self.assertFalse(ref.shrincs_verify(b"msg", sig, b"", key))
        with self.assertRaises(ValueError):
            anchor.sign(b"msg", bytes(256))

    def test_depth_rules(self):
        for depth in (0, 253, 256):
            with self.assertRaises(ValueError):
                hd.Anchor(self.SK, self.PKSEED, depth)
            with self.assertRaises(ValueError):
                hd.Signer(SEED, n=8, k=8, depth=depth)

    def test_no_anchor_signature_starts_with_the_w256_byte(self):
        # anchor_verify reads first byte 0x02 as W256. To the draft it is leaf
        # height 2, which a tree has from depth 253 on.
        anchor = hd.Anchor(self.SK, self.PKSEED, hd.MAX_DEPTH)
        anchor.next = hd.MAX_DEPTH                  # its last leaf, the deepest
        sig = anchor.sign(b"msg")
        self.assertEqual((hd.MAX_DEPTH, sig[0]), (252, 3))
        self.assertTrue(hd.anchor_verify(sig, self.PKSEED, anchor.root, b"msg"))
        # One level deeper the draft signs at height 2: shrincs_verify takes it,
        # anchor_verify reads it as W256 and refuses. Hence the bound.
        sk_seed, sk_prf = self.SK[:16], self.SK[16:]
        root = ref.fxmss_node(sk_seed, 0, ref.FXMSS_HEIGHT, self.PKSEED,
                              ref.FXMSS_SHAPE_UNBALANCED, 253)
        sig = hd.sign_stateful(b"msg", hd.CTX, sk_seed, sk_prf, self.PKSEED, root, 253, 253)
        self.assertEqual(sig[:1], hd.W256.kind)
        self.assertTrue(ref.shrincs_verify(b"msg", sig, hd.CTX, self.PKSEED + hd.DISABLED + root))
        self.assertFalse(hd.anchor_verify(sig, self.PKSEED, root, b"msg"))


@unittest.skipIf(hd.proof_engine() is None, "proof library not built, run ./build.sh")
class Fallback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cold = hd.Signer(SEED, n=8, k=8, depth=1, account=7, create=True)
        cls.view = hd.View.decode(cls.cold.view.encode())

    def test_spend_and_size(self):
        d = self.view.address(5)
        w = self.cold.spend_fallback(5, b"tx")
        self.assertTrue(hd.verify_fallback(d, b"tx", w))
        self.assertEqual(len(w), 49 + 4346)

    def test_rejects(self):
        d = self.view.address(6)
        w = self.cold.spend_fallback(6, b"tx")
        self.assertFalse(hd.verify_fallback(d, b"other tx", w))
        self.assertFalse(hd.verify_fallback(self.view.address(7), b"tx", w))
        for pos in (1, 17, 33, 49, 200, 2000, len(w) - 1):
            bad = w[:pos] + bytes([w[pos] ^ 1]) + w[pos+1:]
            self.assertFalse(hd.verify_fallback(d, b"tx", bad), pos)

    def test_proof_does_not_move_between_addresses(self):
        d1, d2 = self.view.address(1), self.view.address(2)
        w1, w2 = self.cold.spend_fallback(1, b"tx"), self.cold.spend_fallback(2, b"tx")
        self.assertFalse(hd.verify_fallback(d2, b"tx", w2[:49] + w1[49:]))
        self.assertFalse(hd.verify_fallback(d1, b"tx", w1[:49] + w2[49:]))

    def test_view_holder_cannot_prove(self):
        # The view holds R but not the authority behind it. Using R itself, or
        # any other 16 bytes, as the witness must not give an accepted proof.
        # In practice the honest prover refuses first, so this does not
        # exercise the verifier against a prover that skips its own check.
        d = self.view.address(3)
        opening = self.cold.fallback_opening(3)
        x, y = opening[1:17], opening[17:33]      # x is the salt
        ctx = hd._fallback_context([d], b"tx")
        for guess in (self.view.fb_root, bytes(16), x):
            try:
                proof = hd.proof_engine().prove([(x, y)], guess, ctx)
            except RuntimeError:
                continue            # prover refused the wrong witness
            self.assertFalse(hd.verify_fallback(d, b"tx", opening + proof))

    def test_constraints_bind_every_byte(self):
        # Every single-byte change of the witness or of a public y must break
        # at least one circuit constraint. 0 survivors is the only good answer.
        opening = self.cold.fallback_opening(3)
        pair = (opening[1:17], opening[17:33])
        self.assertEqual(hd.proof_engine().tamper_survivors([pair], self.cold._authority), 0)
        opening2 = self.cold.fallback_opening(4)
        pair2 = (opening2[1:17], opening2[17:33])
        self.assertEqual(hd.proof_engine().tamper_survivors([pair, pair2], self.cold._authority), 0)

    def test_shared_proof(self):
        idx = [0, 1, 2, 3]
        dests = [self.view.address(i) for i in idx]
        openings, proof = self.cold.spend_fallback_batch(idx, b"tx")
        self.assertTrue(hd.verify_fallback_batch(dests, b"tx", openings, proof))
        self.assertEqual(sum(map(len, openings)) + len(proof), 6654)
        self.assertFalse(hd.verify_fallback_batch(dests[::-1], b"tx", openings[::-1], proof))
        self.assertFalse(hd.verify_fallback_batch(dests[::-1], b"tx", openings, proof))
        self.assertFalse(hd.verify_fallback_batch(dests[:3], b"tx", openings[:3], proof))
        self.assertFalse(hd.verify_fallback_batch(dests, b"other", openings, proof))
        self.assertFalse(hd.verify_fallback(dests[0], b"tx", openings[0] + proof))

    def test_proof_size_formula(self):
        for n in (1, 2, 4):
            _, proof = self.cold.spend_fallback_batch(list(range(20, 20 + n)), b"tx")
            self.assertEqual(len(proof), hd.proof_engine().proof_size(n))
            self.assertEqual(len(proof), 3642 + 704 * n)

    def test_works_after_pool_is_empty_and_state_is_lost(self):
        cold = hd.Signer(SEED, n=8, k=8, depth=1, account=8, create=True)
        for i in range(8):
            cold.spend(i, b"tx")
        with self.assertRaises(LookupError):
            cold.spend(8, b"tx")
        restored = hd.Signer(SEED, n=8, k=8, depth=1, account=8)   # no state kept
        w = restored.spend_fallback(8, b"tx")
        self.assertTrue(hd.verify_fallback(cold.view.address(8), b"tx", w))

    def test_no_shared_field_and_fresh_proofs(self):
        ws = [self.cold.spend_fallback(i, b"tx") for i in (10, 11, 12)]
        heads = [{w[j:j+16] for j in range(1, 49, 16)} for w in ws]
        for a, b in itertools.combinations(heads, 2):
            self.assertFalse(a & b)
        again = self.cold.spend_fallback(10, b"tx")
        self.assertNotEqual(again[49:], ws[0][49:])     # randomized proof
        # Any 16-byte window two proofs of this wallet share must also show
        # up in a proof from an unrelated wallet (format constants, padding).
        def windows(w):
            return {w[j:j+16] for j in range(49, len(w) - 15)}
        other = hd.Signer(bytes(32), n=8, k=8, depth=1)
        public = windows(other.spend_fallback(0, b"tx")) | {bytes(16)}
        for a, b in itertools.combinations(map(windows, ws), 2):
            self.assertFalse((a & b) - public)


class Wots256(unittest.TestCase):
    """The second anchor parameter set: w = 256, 16 chains, target sum 2040."""
    @classmethod
    def setUpClass(cls):
        cls.cold = hd.Signer(SEED, n=16, k=8, depth=3, wots=hd.W256, create=True)
        cls.view = hd.View.decode(cls.cold.view.encode())

    def test_sizes_and_fee_bump(self):
        d = self.view.address(0)
        w = self.cold.spend(0, b"tx")
        self.assertEqual(len(w), 3 + 64 + 292 + 16 * 4)   # 423
        self.assertTrue(hd.verify(d, b"tx", w))
        bump = self.cold.spend(0, b"tx, higher fee")
        self.assertEqual(len(bump), len(w) + 16)
        self.assertTrue(hd.verify(d, b"tx, higher fee", bump))
        self.assertEqual(bump[19:35], w[19:35])           # same anchor

    def test_rejections(self):
        d = self.view.address(1)
        w = self.cold.spend(1, b"tx")
        self.assertFalse(hd.verify(d, b"other", w))
        self.assertFalse(hd.verify(self.view.address(2), b"tx", w))
        for pos in (67, 68, 86, 96, 216, len(w) - 70):    # kind, r, counter, chains, auth
            bad = w[:pos] + bytes([w[pos] ^ 1]) + w[pos+1:]
            self.assertFalse(hd.verify(d, b"tx", bad), pos)
        self.assertFalse(hd.verify(d, b"tx", w[:67] + hd.W16.kind + w[68:]))

    def test_sets_do_not_mix(self):
        other = hd.Signer(SEED, n=16, k=8, depth=3)
        self.assertNotEqual(other.view.address(3), self.view.address(3))
        self.assertFalse(set(other.view.anchors) & set(self.view.anchors))
        # one seed and one anchor key under both sets: different leaves and roots
        a16 = hd.Anchor(b"k" * 32, b"s" * 16, 1)
        a256 = hd.LabAnchor(b"k" * 32, b"s" * 16, 1, hd.W256)
        self.assertNotEqual(a16.root, a256.root)
        sig = a256.sign(b"m")
        self.assertEqual(hd.anchor_root_from_sig(sig, b"s" * 16, b"m"), a256.root)
        self.assertIsNone(hd.anchor_root_from_sig(b"\x03" + sig[1:], b"s" * 16, b"m"))

    def test_verification_work(self):
        """Chain calls in one verification: 480 - 240 and 4080 - 2040. The
        W16 chain step is the draft's F, the W256 one the lab label F256."""
        seen = collections.Counter()
        real_h16, real_f = hd.h16, ref.F

        def counting(label, *parts):
            seen[label] += 1
            return real_h16(label, *parts)

        def counting_f(*args):
            seen[b"F"] += 1
            return real_f(*args)

        for wots, label, want in ((hd.W16, b"F", 240), (hd.W256, b"F256", 2040)):
            cold = hd.Signer(SEED, n=8, k=8, depth=1, wots=wots, create=True)
            w = cold.spend(0, b"tx")
            hd.h16, ref.F = counting, counting_f
            try:
                seen.clear()
                self.assertTrue(hd.verify(cold.view.address(0), b"tx", w))
            finally:
                hd.h16, ref.F = real_h16, real_f
            self.assertEqual(seen[label], want)

    def test_no_shared_field_across_spends(self):
        wits = [self.cold.spend(i, b"tx") for i in range(4, 10)]
        for a, b in itertools.combinations(wits, 2):
            self.assertFalse(fields(a) & fields(b))


def sizes():
    print("\nsizes in bytes (witness only, no tx framing)")
    print("  plain SHRINCS first stateful spend: 596 (548 sig + 48 pk)")
    cold = hd.Signer(SEED, n=8, k=8, depth=3, wots=hd.W256, create=True)
    print(f"  pooled fast spend, k=8, w=256:      {len(cold.spend(0, b'tx'))}"
          " (16 chains; 2040 chain calls to verify against 240)")
    print("  plain SHRINCS stateless spend:      5825 (5777 sig + 48 pk)")
    for k in (2, 4, 8, 16, 1024):
        levels = k.bit_length() - 1
        print(f"  pooled fast spend, k={k:<5}        {3 + 64 + 548 + 16*(levels+1)}")
    if hd.proof_engine():
        import time
        cold = hd.Signer(SEED, n=8, k=8, depth=1, account=9, create=True)
        t0 = time.perf_counter(); w = cold.spend_fallback(0, b"tx")
        t1 = time.perf_counter(); ok = hd.verify_fallback(cold.view.address(0), b"tx", w)
        t2 = time.perf_counter()
        assert ok
        print(f"  pooled fallback spend:              {len(w)} ({hd.OPENING} opening + {len(w)-hd.OPENING} proof,"
              f" measured; prove {1000*(t1-t0):.0f} ms, verify {1000*(t2-t1):.0f} ms)")
        openings, proof = cold.spend_fallback_batch([0, 1, 2, 3], b"tx")
        total = sum(map(len, openings)) + len(proof)
        print(f"  shared proof, 4 fallback inputs:    {total} ({total // 4} per input, "
              f"vs {4 * len(w)} for 4 separate proofs)")
    else:
        print("  pooled fallback spend:              not built, run ./build.sh")
    for n in (64, 256, 1024, 4096):
        print(f"  xpub with {n:>4} anchors:             {49 + 16*n}")


if __name__ == "__main__":
    sizes()
    unittest.main(verbosity=2)
