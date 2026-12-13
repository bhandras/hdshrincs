"""Tests and size accounting for hdshrincs/pool.py. Synthetic seeds only."""
import collections
import itertools
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hdshrincs import pool as hd

SEED = bytes(range(32))


def fields(wit):
    """All 16-byte aligned fields of a fast witness, plus the recomputed root."""
    levels = wit[2]
    body = wit[3:]
    out = {body[i:i+16] for i in range(0, 48, 16)}
    tail = 16 * (levels + 1)
    sig, path = body[48:-tail], body[-tail:]
    out |= {sig[1:17]} | {sig[20+i:36+i] for i in range(0, len(sig) - 20, 16)}
    out |= {path[i:i+16] for i in range(0, tail, 16)}
    return out


class Pool(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cold = hd.Signer(SEED, n=64, k=8, depth=3)
        cls.view = hd.View.decode(cls.cold.view.encode())

    def test_view_derives_without_signer(self):
        self.assertEqual(len(self.view.encode()), 49 + 16 * 64)
        addrs = {self.view.address(i) for i in range(5000)}
        self.assertEqual(len(addrs), 5000)

    def test_fast_spend_and_size(self):
        cold = hd.Signer(SEED, n=64, k=8, depth=3, account=1)
        d = cold.view.address(7)
        w = cold.spend(7, b"tx")
        self.assertTrue(hd.verify(d, b"tx", w))
        self.assertEqual(len(w), 3 + 48 + 548 + 16 * 4)   # 663

    def test_rejects(self):
        cold = hd.Signer(SEED, n=64, k=8, depth=3, account=2)
        d, w = cold.view.address(3), cold.spend(3, b"tx")
        self.assertFalse(hd.verify(d, b"other", w))
        self.assertFalse(hd.verify(cold.view.address(4), b"tx", w))
        for pos in (1, 5, 21, 37, 53, 80, 300, len(w) - 40, len(w) - 1):
            bad = w[:pos] + bytes([w[pos] ^ 1]) + w[pos+1:]
            self.assertFalse(hd.verify(d, b"tx", bad), pos)

    def test_view_holder_cannot_use_foreign_anchor(self):
        # A view holder knows every anchor root and blind, but no WOTS secret.
        # Signing with an anchor of its own gives a different recomputed root.
        cold = hd.Signer(SEED, n=64, k=8, depth=3, account=3)
        other = hd.Signer(bytes(32), n=64, k=8, depth=3)
        d = cold.view.address(9)
        salt, picks, blinds, leaves, _, _, fb = cold.view.parts(9)
        key = other._anchors[0]
        sig = key.sign(d + b"tx")
        forged = (hd.FAST + bytes([0, 3]) + salt + cold.view.pkseed(picks[0]) +
                  blinds[0] + sig + hd._siblings(salt, leaves, 0) + fb)
        self.assertFalse(hd.verify(d, b"tx", forged))

    def test_fee_bump_reuses_anchor(self):
        cold = hd.Signer(SEED, n=64, k=8, depth=3, account=4)
        d = cold.view.address(1)
        w1 = cold.spend(1, b"tx")
        w2 = cold.spend(1, b"tx with higher fee")
        self.assertTrue(hd.verify(d, b"tx with higher fee", w2))
        self.assertEqual(len(w2), len(w1) + 16)

    def test_no_shared_field_across_spends(self):
        cold = hd.Signer(SEED, n=64, k=8, depth=3, account=5)
        seen = []
        for i in range(24):
            w = cold.spend(i, b"tx%d" % i)
            self.assertTrue(hd.verify(cold.view.address(i), b"tx%d" % i, w))
            root = hd.anchor_root_from_sig(w[51:-64], w[19:35],
                                           cold.view.address(i) + b"tx%d" % i)
            seen.append(fields(w) | {root})
        for a, b in itertools.combinations(seen, 2):
            self.assertFalse(a & b)

    def test_revealed_position_is_uniform(self):
        # Half-fill a pool, then look at the leaf position j of later spends.
        # A position-dependent rule ("first free") would push j away from 0.
        counts = collections.Counter()
        for account in range(20, 26):
            cold = hd.Signer(SEED, n=64, k=8, depth=0, account=account)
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
        cold = hd.Signer(SEED, n=64, k=8, depth=3, account=10)
        roots = set()
        for n in range(4):
            msg = b"tx%d" % n
            w = cold.spend(2, msg)
            tail = 16 * (w[2] + 1)
            roots.add(hd.anchor_root_from_sig(w[51:-tail], w[19:35],
                                              cold.view.address(2) + msg))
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
        cold = hd.Signer(SEED, n=8, k=8, depth=1, account=6)
        for i in range(8):
            cold.spend(i, b"tx")
        with self.assertRaises(LookupError):
            cold.spend(8, b"tx")
        opens = [cold.fallback_opening(i) for i in (8, 9, 10)]
        for i, o in zip((8, 9, 10), opens):
            self.assertIsNotNone(hd.fallback_statement(cold.view.address(i), o))
        parts = [{o[j:j+16] for j in range(1, 65, 16)} for o in opens]
        for a, b in itertools.combinations(parts, 2):
            self.assertFalse(a & b)
        self.assertIsNone(hd.fallback_statement(cold.view.address(9), opens[0]))


@unittest.skipIf(hd.zk is None, "proof library not built, run ./build.sh")
class Fallback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cold = hd.Signer(SEED, n=8, k=8, depth=1, account=7)
        cls.view = hd.View.decode(cls.cold.view.encode())

    def test_spend_and_size(self):
        d = self.view.address(5)
        w = self.cold.spend_fallback(5, b"tx")
        self.assertTrue(hd.verify_fallback(d, b"tx", w))
        self.assertEqual(len(w), 65 + 4570)

    def test_rejects(self):
        d = self.view.address(6)
        w = self.cold.spend_fallback(6, b"tx")
        self.assertFalse(hd.verify_fallback(d, b"other tx", w))
        self.assertFalse(hd.verify_fallback(self.view.address(7), b"tx", w))
        for pos in (1, 17, 33, 49, 65, 200, 2000, len(w) - 1):
            bad = w[:pos] + bytes([w[pos] ^ 1]) + w[pos+1:]
            self.assertFalse(hd.verify_fallback(d, b"tx", bad), pos)

    def test_proof_does_not_move_between_addresses(self):
        d1, d2 = self.view.address(1), self.view.address(2)
        w1, w2 = self.cold.spend_fallback(1, b"tx"), self.cold.spend_fallback(2, b"tx")
        self.assertFalse(hd.verify_fallback(d2, b"tx", w2[:65] + w1[65:]))
        self.assertFalse(hd.verify_fallback(d1, b"tx", w1[:65] + w2[65:]))

    def test_view_holder_cannot_prove(self):
        # The view holds R but not the authority behind it. Using R itself, or
        # any other 16 bytes, as the witness must not give an accepted proof.
        # In practice the honest prover refuses first, so this does not
        # exercise the verifier against a prover that skips its own check.
        d = self.view.address(3)
        opening = self.cold.fallback_opening(3)
        x, y = opening[17:33], opening[33:49]
        ctx = hd.TAG + b"fallback/" + d + b"tx"
        for guess in (self.view.fb_root, bytes(16), x):
            try:
                proof = hd.zk.prove(x, y, guess, ctx)
            except RuntimeError:
                continue            # prover refused the wrong witness
            self.assertFalse(hd.verify_fallback(d, b"tx", opening + proof))

    def test_works_after_pool_is_empty_and_state_is_lost(self):
        cold = hd.Signer(SEED, n=8, k=8, depth=1, account=8)
        for i in range(8):
            cold.spend(i, b"tx")
        with self.assertRaises(LookupError):
            cold.spend(8, b"tx")
        restored = hd.Signer(SEED, n=8, k=8, depth=1, account=8)   # no state kept
        w = restored.spend_fallback(8, b"tx")
        self.assertTrue(hd.verify_fallback(cold.view.address(8), b"tx", w))

    def test_no_shared_field_and_fresh_proofs(self):
        ws = [self.cold.spend_fallback(i, b"tx") for i in (10, 11, 12)]
        heads = [{w[j:j+16] for j in range(1, 65, 16)} for w in ws]
        for a, b in itertools.combinations(heads, 2):
            self.assertFalse(a & b)
        again = self.cold.spend_fallback(10, b"tx")
        self.assertNotEqual(again[65:], ws[0][65:])     # randomized proof
        # Any 16-byte window two proofs of this wallet share must also show
        # up in a proof from an unrelated wallet (format constants, padding).
        def windows(w):
            return {w[j:j+16] for j in range(65, len(w) - 15)}
        other = hd.Signer(bytes(32), n=8, k=8, depth=1)
        public = windows(other.spend_fallback(0, b"tx")) | {bytes(16)}
        for a, b in itertools.combinations(map(windows, ws), 2):
            self.assertFalse((a & b) - public)


def sizes():
    print("\nsizes in bytes (witness only, no tx framing)")
    print("  plain SHRINCS first stateful spend: 596 (548 sig + 48 pk)")
    print("  plain SHRINCS stateless spend:      5825 (5777 sig + 48 pk)")
    for k in (2, 4, 8, 16, 1024):
        levels = k.bit_length() - 1
        print(f"  pooled fast spend, k={k:<5}        {3 + 48 + 548 + 16*(levels+1)}")
    if hd.zk:
        import time
        cold = hd.Signer(SEED, n=8, k=8, depth=1, account=9)
        t0 = time.perf_counter(); w = cold.spend_fallback(0, b"tx")
        t1 = time.perf_counter(); ok = hd.verify_fallback(cold.view.address(0), b"tx", w)
        t2 = time.perf_counter()
        assert ok
        print(f"  pooled fallback spend:              {len(w)} (65 opening + {len(w)-65} proof,"
              f" measured; prove {1000*(t1-t0):.0f} ms, verify {1000*(t2-t1):.0f} ms)")
    else:
        print("  pooled fallback spend:              not built, run ./build.sh")
    for n in (64, 256, 1024, 4096):
        print(f"  xpub with {n:>4} anchors:             {49 + 16*n}")


if __name__ == "__main__":
    sizes()
    unittest.main(verbosity=2)
