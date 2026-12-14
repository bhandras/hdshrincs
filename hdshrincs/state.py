"""Durable signing state for the fast path. Research model only.

A one-time leaf of an anchor signs once. Signing two messages with it lets
others forge. So the signer writes down that a leaf is used before any signing
code runs, as the SHRINCS draft requires of its own counter (bitcoin/bips#2407
at 7bfbd44, bip-XXXX.md L2992-2998, and its state guide bip-XXXX/docs/state.md).
HD-SHRINCS has more state than the draft's one counter: the anchor of each
address that has spent, and the next leaf of each anchor.

The state is one record, rewritten whole on every reservation:

    body = canonical JSON {"format", "pool", "seq", "assigned", "next"}
    file = body || "\\n" || hex(HMAC-SHA256(mac_key, body)) || "\\n"

- format:   "hdshrincs-state/lab-v1".
- pool:     hex of the anchor pool identity (see `pool_id`). All fallback
            variants using the same anchors share their leaf counters.
- seq:      write counter, 0 for a new wallet, +1 per write.
- assigned: [[address, anchor], ...], sorted. One anchor per address that
            has spent, one address per anchor.
- next:     [[anchor, leaf], ...], sorted, leaf >= 1: the next unused leaf.
            leaf = depth + 1 records an exhausted anchor. An anchor not listed
            has used no leaf.

mac_key comes from the wallet secret, so an edited record is refused.

Order of a fast spend, all under the store's exclusive lock: read the record
again, reserve the leaf and write the new record (and advance the monotonic
counter, if there is one), then sign. No two signatures run at once, as the
draft requires (bip-XXXX.md L2991). Reading again under the lock keeps several
signer processes on one file consistent: a newer record of the same pool is
adopted, an older or conflicting one turns the fast path off. A failed or
uncertain write turns the fast path off too: the record on disk may be the old
one or the new one, and either is safe, because nothing was signed with the
new leaf.

Rollback. A file restored from a backup can be older than the leaves already
used. Authentication does not catch that, so a plain file alone is not
rollback-resistant. `Counter` is the hook for a monotonic counter outside the
file (a TPM NV counter, a secure element): the record's seq must not be below
it, checked on every read: at start and again before each signature.
`MemoryCounter` is for tests only. Without trustworthy state, after a restore
from the words or when the record is missing, refused or older than the
counter, the signer uses only the stateless fallback.
"""
import contextlib
import hashlib
import hmac
import json
import os
import secrets
import threading

try:
    import fcntl
except ImportError:         # not POSIX: FileStore.lock only locks within the process
    fcntl = None

FORMAT = "hdshrincs-state/lab-v1"


class StateError(Exception):
    """The state cannot be read, trusted or written."""


def pool_id(view, depth):
    """Identify the fast signing keys independently of the fallback engine."""
    return hashlib.sha256(b"hdshrincs-state/anchors" + bytes([view.k]) + view.chain
                          + b"".join(view.anchors) + bytes([depth]) + view.wots.kind).digest()


# ------------------------------------------------------------- storage ---

class FileStore:
    """One file, replaced atomically: a new temporary file in the same
    directory, fsync, rename over the old one, fsync of the directory. A reader
    sees the old record or the new one, never a mix. `lock` takes an exclusive
    flock on `path + ".lock"`, so signer processes on one file take turns.
    POSIX. Not rollback-resistant on its own: pair it with a counter."""
    _local = threading.Lock()

    def __init__(self, path):
        self.path = os.path.abspath(path)

    @contextlib.contextmanager
    def lock(self):
        with self._local:
            if fcntl is None:
                yield
                return
            fd = os.open(self.path + ".lock", os.O_RDWR | os.O_CREAT, 0o600)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX)
                yield
            finally:
                os.close(fd)        # releases the flock

    def load(self):
        try:
            with open(self.path, "rb") as f:
                return f.read()
        except FileNotFoundError:
            return None

    def save(self, data):
        folder, name = os.path.split(self.path)
        tmp = os.path.join(folder, f".{name}.{secrets.token_hex(8)}.tmp")
        try:
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            try:
                view = memoryview(data)
                while view:
                    view = view[os.write(fd, view):]
                os.fsync(fd)
            finally:
                os.close(fd)
            os.replace(tmp, self.path)
            dfd = os.open(folder, os.O_RDONLY)
            try:
                os.fsync(dfd)
            finally:
                os.close(dfd)
        except OSError as e:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise StateError(f"state write failed: {e}") from e


class MemoryStore:
    """The record in memory: for tests and examples. Lost when the process
    ends, so a signer rebuilt from the seed must not use the fast path."""
    def __init__(self, data=None):
        self.data = data
        self._lock = threading.Lock()

    def lock(self):
        return self._lock

    def load(self):
        return self.data

    def save(self, data):
        self.data = bytes(data)


class MemoryCounter:
    """A monotonic counter in memory, for tests. A real one lives outside the
    storage that holds the record and cannot be wound back."""
    def __init__(self, value=0):
        self.value = value

    def read(self):
        return self.value

    def advance(self, value):
        if value < self.value:
            raise StateError("a monotonic counter cannot go back")
        self.value = value


# ------------------------------------------------------------- ledger ---

class Ledger:
    """The anchor assignments and leaf counters of one pool, kept in a store
    (an object with load, save and lock, like FileStore).

    Built with `create=True` for a new wallet: the store must be empty, and the
    first record is written at once. Otherwise the store must hold a valid
    record of this pool; if it does not, `error` says why and the fast path is
    off. `sign_with` is the only way to use a leaf."""
    def __init__(self, store, mac_key, pool, n, depth, picks, create=False, counter=None):
        self._store, self._key, self._pool = store, mac_key, pool
        self._n, self._depth, self._picks = n, depth, picks
        self._counter = counter
        self._lock = threading.Lock()
        self.seq, self.assigned, self.next = 0, {}, {}
        self._seen = None           # the record as last read or written
        self.error = None
        with store.lock():
            data = store.load()
            if create:
                if data is not None:
                    raise StateError("the store already holds a state: refusing to overwrite it")
                if counter is not None and counter.read() != 0:
                    raise StateError("the counter is not new: this store held a state before")
                self._write(0, {}, {})
                return
            if data is None:
                self.error = "no signing state: use the fallback path"
                return
            try:
                self._adopt(data)
            except StateError as e:
                self.error = f"{e}: use the fallback path"

    def _adopt(self, data):
        """Take a record read from the store as the current state."""
        seq, assigned, nxt = self._decode(data)
        if self._counter is not None:
            if seq < self._counter.read():
                raise StateError("state older than the monotonic counter: rolled back")
            self._counter.advance(seq)
        self.seq, self.assigned, self.next, self._seen = seq, assigned, nxt, data

    def _refresh(self):
        """Read the record again, under the store's lock. Another signer on the
        same store may have written a newer one: adopt it. A missing, older or
        conflicting record means a rollback or a writer that does not take the
        lock: refuse. The counter is checked on every read, also when the
        record is the one this signer saw last: another signer on the same
        counter may have written a newer one since, and this one may have
        been put back."""
        data = self._store.load()
        if data != self._seen:
            if data is None:
                raise StateError("the state record disappeared")
            if self._decode(data)[0] <= self.seq:
                raise StateError("the state record went back or changed under this signer")
            self._adopt(data)           # checks the counter
        elif self._counter is not None and self.seq < self._counter.read():
            raise StateError("state older than the monotonic counter: rolled back")

    # Format.

    def _encode(self, seq, assigned, nxt):
        body = json.dumps({"format": FORMAT, "pool": self._pool.hex(), "seq": seq,
                           "assigned": sorted([i, a] for i, a in assigned.items()),
                           "next": sorted([a, q] for a, q in nxt.items())},
                          sort_keys=True, separators=(",", ":")).encode()
        tag = hmac.new(self._key, body, "sha256").hexdigest().encode()
        return body + b"\n" + tag + b"\n"

    def _decode(self, data):
        body, sep, rest = data.partition(b"\n")
        tag = hmac.new(self._key, body, "sha256").hexdigest().encode()
        if not sep or not hmac.compare_digest(rest, tag + b"\n"):
            raise StateError("state record fails authentication")
        try:
            rec = json.loads(body)
            if rec["format"] != FORMAT:
                raise StateError("unknown state format")
            if rec["pool"] != self._pool.hex():
                raise StateError("state record of another pool")
            seq, pairs, counts = rec["seq"], rec["assigned"], rec["next"]
            if not all(type(x) is int for x in [seq, *sum(pairs, []), *sum(counts, [])]):
                raise StateError("malformed state record")
            assigned = {i: a for i, a in pairs}
            nxt = {a: q for a, q in counts}
            ok = (seq >= 0 and len(assigned) == len(pairs)
                  and len(nxt) == len(counts)
                  and len(set(assigned.values())) == len(assigned)
                  and set(assigned.values()) == set(nxt)
                  and all(0 <= i < 2**32 and a in self._picks(i) for i, a in assigned.items())
                  and all(0 <= a < self._n and 1 <= q <= self._depth + 1
                          for a, q in nxt.items()))
        except (KeyError, TypeError, ValueError) as e:
            raise StateError("malformed state record") from e
        if not ok:
            raise StateError("inconsistent state record")
        return seq, assigned, nxt

    def _write(self, seq, assigned, nxt):
        data = self._encode(seq, assigned, nxt)
        self._store.save(data)
        if self._counter is not None:
            self._counter.advance(seq)
        self.seq, self.assigned, self.next, self._seen = seq, assigned, nxt, data

    # Use.

    def lookup(self, i):
        """(anchor of address i or None, set of anchors taken by any address)."""
        return self.assigned.get(i), set(self.next)

    def sign_with(self, i, choose, sign):
        """Use one leaf for address i: in one turn under this ledger's lock and
        the store's lock, read the record again, let `choose(assigned, taken)`
        pick the anchor, record the anchor's next leaf as used, and only then
        call `sign(anchor, leaf)`. Returns (anchor, leaf, signature).
        LookupError when the fast path is off or the write failed, RuntimeError
        when the anchor is exhausted. A recorded leaf stays used whether or not
        a signature comes out."""
        with self._lock, self._store.lock():
            if self.error:
                raise LookupError(self.error)
            try:
                self._refresh()
            except StateError as e:
                self.error = f"{e}: use the fallback path"
                raise LookupError(self.error) from e
            a = choose(*self.lookup(i))
            q = self.next.get(a, 0)
            if q > self._depth:
                raise RuntimeError("anchor exhausted")
            assigned, nxt = dict(self.assigned), dict(self.next)
            assigned[i], nxt[a] = a, q + 1
            try:
                self._write(self.seq + 1, assigned, nxt)
            except Exception as e:      # failed, or unknown whether it landed
                self.error = "state write failed: use the fallback path"
                raise LookupError(self.error) from e
            return a, q, sign(a, q)
