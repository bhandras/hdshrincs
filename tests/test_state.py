"""Tests for hdshrincs/state.py: durable signing state. Synthetic seeds only."""
import hashlib
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hdshrincs import bitcoin as btc
from hdshrincs import hashonly as ho
from hdshrincs import p2mr
from hdshrincs import pool
from hdshrincs import state
from hdshrincs.vendor import shrincs as ref

SEED = bytes(range(32))
PARAMS = dict(n=16, k=8, depth=1)


def signer(store, create=False, **kw):
    return pool.Signer(SEED, **{**PARAMS, **kw}, store=store, create=create)


def leaf_of(sig, depth=1):
    """The leaf q a draft stateful signature used, read from its height and
    index bytes (one index byte for these depths)."""
    pos = {ref.shrincs_sf_leaf_select(bytes([0, depth]), q): q for q in range(depth + 1)}
    return pos[(sig[17], sig[0])]


def native_leaf(w, depth=1):
    return leaf_of(w[67:], depth)


class FailingStore(state.MemoryStore):
    """Fails the next write, before it lands or after it lands."""
    def __init__(self, data=None):
        super().__init__(data)
        self.fail = None

    def save(self, data):
        mode, self.fail = self.fail, None
        if mode == "before":
            raise state.StateError("disk full")
        super().save(data)
        if mode == "after":
            raise state.StateError("lost the acknowledgement")


class Persistence(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.dir.name, "wallet.state")

    def tearDown(self):
        self.dir.cleanup()

    def test_restart_keeps_assignments_and_counters(self):
        s = signer(state.FileStore(self.path), create=True)
        w1 = s.spend(3, b"first")
        a = s.anchor_of(3)
        self.assertEqual(s.next_leaf(a), 1)
        again = signer(state.FileStore(self.path))
        self.assertEqual((again.anchor_of(3), again.next_leaf(a)), (a, 1))
        w2 = again.spend(3, b"bump")              # the same anchor, the next leaf
        self.assertEqual((native_leaf(w1), native_leaf(w2)), (0, 1))
        self.assertEqual(w2[51:67], w1[51:67])
        self.assertTrue(pool.verify(s.view.address(3), b"bump", w2))
        third = signer(state.FileStore(self.path))
        with self.assertRaisesRegex(RuntimeError, "exhausted"):   # depth 1: two leaves
            third.spend(3, b"third")
        self.assertEqual([f for f in os.listdir(self.dir.name) if f.endswith(".tmp")], [])

    def test_record_format(self):
        s = signer(state.FileStore(self.path), create=True)
        s.spend(5, b"m")
        body, tag = open(self.path, "rb").read().split(b"\n")[:2]
        self.assertEqual(len(tag), 64)
        self.assertIn(b'"format":"hdshrincs-state/lab-v1"', body)
        self.assertIn(b'"seq":1', body)
        self.assertIn(('"assigned":[[5,%d]]' % s.anchor_of(5)).encode(), body)
        self.assertIn(('"next":[[%d,1]]' % s.anchor_of(5)).encode(), body)
        self.assertIn(state.pool_id(s.view, 1).hex().encode(), body)

    def test_missing_state_means_fallback_only(self):
        s = signer(state.FileStore(self.path))
        self.assertEqual(s.free(0), [])
        with self.assertRaisesRegex(LookupError, "no signing state"):
            s.spend(0, b"m")
        self.assertFalse(os.path.exists(self.path))

    def test_create_refuses_to_overwrite(self):
        signer(state.FileStore(self.path), create=True).spend(1, b"m")
        before = open(self.path, "rb").read()
        with self.assertRaises(state.StateError):
            signer(state.FileStore(self.path), create=True)
        self.assertEqual(open(self.path, "rb").read(), before)

    def test_edited_or_foreign_record_is_refused(self):
        signer(state.FileStore(self.path), create=True).spend(1, b"m")
        data = open(self.path, "rb").read()
        last = b"1" if data[-2:-1] != b"1" else b"2"
        cases = {
            "edited body": data.replace(b'"seq":1', b'"seq":0'),
            "edited tag": data[:-2] + last + b"\n",
            "not a record": b"not a record",
        }
        for why, bad in cases.items():
            s = signer(state.MemoryStore(bad))
            with self.assertRaisesRegex(LookupError, "use the fallback path"):
                s.spend(2, b"m")
            self.assertIn("fails authentication", s._ledger.error, why)
        other = pool.Signer(bytes(32), **PARAMS, store=state.MemoryStore(data))
        self.assertIn("fails authentication", other._ledger.error)
        # The same wallet secret with other parameters: authentic, another pool.
        wider = signer(state.MemoryStore(data), k=4)
        self.assertIsNotNone(wider._ledger.error)

    def test_hashonly_restart_across_proof_engines(self):
        # Exercise the switch even on CI, where the C library is absent.
        engine = pool.proof_engine() or Mock(f=Mock(return_value=bytes(16)))
        store = state.FileStore(self.path)
        params = dict(n=4, k=2, depth=2, m=1, store=store)
        with patch.object(pool, "proof_engine", return_value=None):
            cold = ho.Signer(SEED, create=True, **params)
            spk = cold.view.script_pubkey(0)
            cold.spend(0, p2mr_txc(spk))
            anchor = cold.pool.anchor_of(0)
        for q, backend in enumerate((engine, None), start=1):
            with patch.object(pool, "proof_engine", return_value=backend):
                again = ho.Signer(SEED, **params)
                self.assertEqual(again.view.encode(), cold.view.encode())
                self.assertEqual(again.view.script_pubkey(0), spk)
                self.assertEqual(again.pool.anchor_of(0), anchor)
                self.assertEqual(again.pool.next_leaf(anchor), q)
                txc = p2mr_txc(spk, bytes([q]))
                self.assertTrue(ho.verify(spk, txc, again.spend(0, txc)))

    def test_wrong_address_preserves_proof_wallet_state(self):
        store = state.FileStore(self.path)
        cold = signer(store, create=True)
        txc = p2mr_txc(p2mr.script_pubkey(cold.view, 1))
        before = store.load()
        with self.assertRaisesRegex(ValueError, "spent output"):
            p2mr.spend(cold, 0, txc)
        self.assertEqual(store.load(), before)
        again = signer(store)
        self.assertIsNone(again.anchor_of(0))
        stack = p2mr.spend(again, 1, txc)
        self.assertTrue(p2mr.verify(txc.spent[0].script_pubkey, txc, stack))

    def test_wrong_address_preserves_hashonly_wallet_state(self):
        store = state.FileStore(self.path)
        cold = ho.Signer(SEED, **PARAMS, m=1, store=store, create=True)
        txc = p2mr_txc(cold.view.script_pubkey(1))
        before = store.load()
        with self.assertRaisesRegex(ValueError, "spent output"):
            cold.spend(0, txc)
        self.assertEqual(store.load(), before)
        again = ho.Signer(SEED, **PARAMS, m=1, store=store)
        self.assertIsNone(again.pool.anchor_of(0))
        stack = again.spend(1, txc)
        self.assertTrue(ho.verify(txc.spent[0].script_pubkey, txc, stack))

    def test_hashonly_signer_passes_the_store(self):
        store = state.MemoryStore()
        cold = ho.Signer(SEED, n=8, k=8, depth=1, m=1, store=store, create=True)
        cold.spend(0, p2mr_txc(cold.view.script_pubkey(0)))
        again = ho.Signer(SEED, n=8, k=8, depth=1, m=1, store=store)
        self.assertEqual(again.pool.anchor_of(0), cold.pool.anchor_of(0))


def p2mr_txc(spk, tag=b"m"):
    tx = btc.Tx(2, [btc.TxIn(hashlib.sha256(tag).digest(), 0)],
                [btc.TxOut(90_000, b"\x51\x20" + bytes(32))], 0)
    return btc.TxContext(tx, 0, (btc.TxOut(100_000, spk),))


class Crashes(unittest.TestCase):
    def test_failed_write_signs_nothing_and_turns_the_fast_path_off(self):
        store = FailingStore()
        s = signer(store, create=True)
        before = store.data
        store.fail = "before"
        with self.assertRaisesRegex(LookupError, "state write failed"):
            s.spend(2, b"m")
        self.assertEqual(store.data, before)
        self.assertEqual(s.free(2), [])
        with self.assertRaises(LookupError):
            s.spend(4, b"m")                  # stays off, even once the disk is back
        again = signer(store)                 # restart: the old record, nothing used
        self.assertIsNone(again.anchor_of(2))
        self.assertTrue(pool.verify(again.view.address(2), b"m", again.spend(2, b"m")))

    def test_uncertain_write_keeps_the_leaf_used(self):
        store = FailingStore()
        s = signer(store, create=True)
        store.fail = "after"                  # landed, but the signer cannot know
        with self.assertRaises(LookupError):
            s.spend(2, b"m")
        again = signer(store)
        a = again.anchor_of(2)
        self.assertEqual(again.next_leaf(a), 1)
        w = again.spend(2, b"m2")             # leaf 1, never leaf 0 again
        self.assertEqual(native_leaf(w), 1)

    def test_crash_after_the_write_before_signing(self):
        store = state.MemoryStore()
        s = signer(store, create=True)
        boom = RuntimeError("power cut")

        def crash(*args, **kw):
            raise boom
        a = s.free(6)[0]
        for anchor in s._anchors:
            anchor.sign_at = crash
        with self.assertRaises(RuntimeError):
            s.spend(6, b"m", anchor=a)
        again = signer(store)                 # the reserved leaf stays used
        self.assertEqual((again.anchor_of(6), again.next_leaf(a)), (a, 1))
        self.assertEqual(native_leaf(again.spend(6, b"m")), 1)

    def test_exhaustion_is_written_before_the_last_signature(self):
        store = state.MemoryStore()
        s = signer(store, create=True)
        seen = []
        anchor = s._anchors[s.free(9)[0]]
        real = anchor.sign_at

        def watch(q, msg, *rest):
            seen.append((q, signer(state.MemoryStore(store.data)).next_leaf(s.anchor_of(9))))
            return real(q, msg, *rest)
        anchor.sign_at = watch
        a = s.free(9)[0]
        s.spend(9, b"one", anchor=a)
        s.spend(9, b"two")
        self.assertEqual(seen, [(0, 1), (1, 2)])   # 2 = depth + 1: exhausted, on record
        with self.assertRaisesRegex(RuntimeError, "exhausted"):
            s.spend(9, b"three")

    def test_p2mr_spend_uses_the_ledger(self):
        store = FailingStore()
        s = signer(store, create=True)
        store.fail = "before"
        spk = p2mr.script_pubkey(s.view, 1)
        with self.assertRaises(LookupError):
            p2mr.spend(s, 1, p2mr_txc(spk))
        again = signer(store)
        st = p2mr.spend(again, 1, p2mr_txc(spk))
        self.assertTrue(p2mr.verify(spk, p2mr_txc(spk), st))
        self.assertEqual(signer(store).next_leaf(again.anchor_of(1)), 1)


class Rollback(unittest.TestCase):
    def test_old_record_is_detected(self):
        store, counter = state.MemoryStore(), state.MemoryCounter()
        s = pool.Signer(SEED, **PARAMS, store=store, counter=counter, create=True)
        s.spend(1, b"m")
        old = store.data
        s.spend(1, b"bump")
        self.assertEqual(counter.read(), 2)
        store.data = old                      # a backup put back
        again = pool.Signer(SEED, **PARAMS, store=store, counter=counter)
        self.assertIn("rolled back", again._ledger.error)
        with self.assertRaises(LookupError):
            again.spend(1, b"m")
        # A deleted record with a used counter: refused, and no new wallet over it.
        store.data = None
        self.assertIn("no signing state",
                      pool.Signer(SEED, **PARAMS, store=store, counter=counter)._ledger.error)
        with self.assertRaises(state.StateError):
            pool.Signer(SEED, **PARAMS, store=store, counter=counter, create=True)

    def test_shared_counter_sees_a_record_put_back_under_a_stale_signer(self):
        # a's own last record is put back after b, on the same store and
        # counter, wrote a newer one: the record is the one a saw, the
        # counter is not.
        store, counter = state.MemoryStore(), state.MemoryCounter()
        a = pool.Signer(SEED, **PARAMS, store=store, counter=counter, create=True)
        a.spend(1, b"m")                               # leaf 0 of its anchor
        b = pool.Signer(SEED, **PARAMS, store=store, counter=counter)
        old = store.data
        b.spend(1, b"bump")                            # leaf 1
        store.data = old                               # a backup put back
        with self.assertRaisesRegex(LookupError, "rolled back"):
            a.spend(1, b"again")                       # would sign with leaf 1 again
        with self.assertRaisesRegex(LookupError, "went back"):
            b.spend(1, b"again")

    def test_without_a_counter_a_rollback_goes_unseen(self):
        # Documented: a plain file is not rollback-resistant.
        store = state.MemoryStore()
        s = signer(store, create=True)
        s.spend(1, b"m")
        old = store.data
        s.spend(1, b"bump")
        store.data = old
        self.assertIsNone(signer(store)._ledger.error)

    def test_counter_behind_the_record_catches_up(self):
        # The write landed, the counter step did not: the record is newer, accepted.
        store, counter = state.MemoryStore(), state.MemoryCounter()
        s = pool.Signer(SEED, **PARAMS, store=store, counter=counter, create=True)
        s.spend(1, b"m")
        counter.value = 0
        again = pool.Signer(SEED, **PARAMS, store=store, counter=counter)
        self.assertIsNone(again._ledger.error)
        self.assertEqual(counter.read(), 1)


class Concurrency(unittest.TestCase):
    def test_parallel_spends_never_share_a_leaf(self):
        store = state.MemoryStore()
        s = pool.Signer(SEED, n=32, k=8, depth=3, store=store, create=True)
        out, errors = [], []
        active, peak, guard = [0], [0], threading.Lock()

        def watched(real):
            def sign_at(*args):
                with guard:
                    active[0] += 1
                    peak[0] = max(peak[0], active[0])
                try:
                    return real(*args)
                finally:
                    with guard:
                        active[0] -= 1
            return sign_at
        for anchor in s._anchors:
            anchor.sign_at = watched(anchor.sign_at)

        def work(i):
            try:
                for t in range(2):
                    w = s.spend(i % 6, b"m%d-%d" % (i, t))
                    out.append((i % 6, w[51:67], native_leaf(w, 3)))
            except (LookupError, RuntimeError) as e:
                errors.append(e)
        threads = [threading.Thread(target=work, args=(i,)) for i in range(12)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        used = [(root, leaf) for _, root, leaf in out]
        self.assertEqual(len(used), len(set(used)))           # no leaf twice
        roots = {}
        for i, root, _ in out:
            self.assertEqual(roots.setdefault(i, root), root)  # one anchor per address
        self.assertEqual(len(out), 6 * 4)                     # 4 leaves at depth 3
        self.assertTrue(all(isinstance(e, RuntimeError) for e in errors))
        self.assertEqual(peak[0], 1)                          # no concurrent signing
        again = pool.Signer(SEED, n=32, k=8, depth=3, store=store)
        self.assertEqual(again._ledger.seq, 24)
        self.assertTrue(all(again.next_leaf(again.anchor_of(i)) == 4 for i in range(6)))


class SharedStore(unittest.TestCase):
    """Several signers on one store take turns and read the record again."""
    def test_two_signers_on_one_file(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "wallet.state")
            a = signer(state.FileStore(path), create=True)
            b = signer(state.FileStore(path))          # loaded before a spends
            w1 = a.spend(1, b"m")
            w2 = b.spend(1, b"bump")                   # adopts a's record
            self.assertEqual(w2[51:67], w1[51:67])
            self.assertEqual((native_leaf(w1), native_leaf(w2)), (0, 1))
            with self.assertRaisesRegex(RuntimeError, "exhausted"):
                a.spend(1, b"third")                   # adopts b's record

    def test_record_swapped_under_a_running_signer(self):
        store = state.MemoryStore()
        s = signer(store, create=True)
        s.spend(1, b"m")
        old = store.data
        s.spend(2, b"m")
        store.data = old                               # no counter needed to see this
        with self.assertRaisesRegex(LookupError, "went back"):
            s.spend(3, b"m")
        store2 = state.MemoryStore()
        t = signer(store2, create=True)
        store2.data = None
        with self.assertRaisesRegex(LookupError, "disappeared"):
            t.spend(1, b"m")

    def test_processes_on_one_file(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "wallet.state")
            signer(state.FileStore(path), create=True, depth=3)
            child = (
                "import sys\n"
                f"sys.path.insert(0, {str(Path(__file__).resolve().parents[1])!r})\n"
                "from hdshrincs import pool, state\n"
                f"s = pool.Signer(bytes(range(32)), n=16, k=8, depth=3,"
                f" store=state.FileStore({path!r}))\n"
                "for t in range(3):\n"
                "    for i in range(3):\n"
                "        try:\n"
                "            w = s.spend(i, bytes([t, i]) + sys.argv[1].encode())\n"
                "        except RuntimeError:\n"
                "            continue\n"
                "        print(i, w[51:67].hex(), w[67], w[84])\n")
            procs = [subprocess.Popen([sys.executable, "-c", child, str(n)],
                                      stdout=subprocess.PIPE, text=True) for n in range(4)]
            lines = []
            for p in procs:
                out, _ = p.communicate(timeout=120)
                self.assertEqual(p.returncode, 0)
                lines += out.split("\n")[:-1]
            used = [tuple(line.split()) for line in lines]
            self.assertEqual(len(used), 3 * 4)                 # 3 addresses, 4 leaves each
            leaves = [(root, h, idx) for _, root, h, idx in used]
            self.assertEqual(len(leaves), len(set(leaves)))    # no leaf twice
            self.assertEqual(len({(i, root) for i, root, _, _ in used}), 3)
            again = signer(state.FileStore(path), depth=3)
            self.assertEqual(again._ledger.seq, 12)


class FileStoreWrites(unittest.TestCase):
    def test_failed_replace_keeps_the_old_record(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "s")
            fs = state.FileStore(path)
            fs.save(b"old")
            real = os.replace

            def broken(*a):
                raise OSError("EIO")
            os.replace = broken
            try:
                with self.assertRaises(state.StateError):
                    fs.save(b"new")
            finally:
                os.replace = real
            self.assertEqual(fs.load(), b"old")
            self.assertEqual(os.listdir(d), ["s"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
