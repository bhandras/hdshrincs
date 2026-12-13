"""Pooled watch-only derivation for SHRINCS-style keys. Research model only.

Synthetic fixtures. Not the SHRINCS reference code, not a Bitcoin verifier,
no durable signer state. The stateful signature follows the SHRINCS byte
layout (n=16, w=16, 32 chains, target sum 240, unbalanced tree) so sizes are
comparable, but the tweak encodings are simplified. A second parameter set
(w=256, 16 chains, target sum 2040) halves the chain bytes for about 8.5
times the verification hashing. It is a different signature scheme, not a
SHRINCS parameter set: no SHRINCS verifier accepts it, and on-chain use
would need its own consensus rules, as the proof fallback does.

Idea
----
xpub   = chain code C, fallback root R, and a pool of N one-time anchors.
         An anchor is the 16-byte root of a small independent stateful tree.
address = commitment to K anchors picked from the pool by PRF(C, i), each
         behind its own blind, plus one fallback leaf y_i = F(salt_i, R).
fast spend     = open one unused anchor, sign with it. Hash-only.
fallback spend = open the fallback leaf and prove knowledge of the authority
         behind R in zero knowledge (NAEST-style). The proof is the signature.
         Several fallback inputs of one wallet can share one proof.
         Needs ./build.sh (zk/proof.c on libtalos_voleith). Without the build
         the fast path still runs, with a SHA-256 stand-in for F.
"""
from dataclasses import dataclass, field
import hashlib
import hmac
import secrets

try:
    from .zk import engine as zk
except OSError:             # proof library not built
    zk = None

TAG = b"shrincs-hd-pool/lab-v1/"
FAST, FALLBACK = b"\x00", b"\x01"


@dataclass(frozen=True)
class Wots:
    """WOTS+C parameter set: a 128-bit digest cut into digits of `bits` bits,
    one chain per digit, no checksum chains. `kind` is the first byte of a
    signature and tells the verifier which set to use."""
    kind: bytes
    bits: int

    @property
    def w(self):
        return 1 << self.bits

    @property
    def chains(self):
        return 128 // self.bits

    @property
    def target(self):               # the mean digit sum
        return self.chains * (self.w - 1) // 2

    def label(self, name):
        """Hash label. The draft set keeps the plain names; any other set
        gets its own domain, so values of two sets never meet."""
        return name if self.bits == 4 else name + b"%d" % self.w

    def digits(self, d):
        if self.bits == 8:
            return list(d)
        return [b >> 4 for b in d] + [b & 15 for b in d]


W16 = Wots(FAST, 4)         # SHRINCS draft: 32 chains, target 240
W256 = Wots(b"\x02", 8)     # 16 chains, target 2040
WOTS = {p.kind: p for p in (W16, W256)}
INNER = b"hd-lab/root/v1!\0"


def prf(key, label, *parts):
    return hmac.digest(key, TAG + label + b"/" + b"".join(parts), "sha256")


def h16(label, *parts):
    return hashlib.sha256(TAG + label + b"/" + b"".join(parts)).digest()[:16]


def u32(i):
    if type(i) is not int or not 0 <= i < 2**32:
        raise ValueError("bad index")
    return i.to_bytes(4, "big")


# ---------------------------------------------------------------- WOTS+C ---

def _chain(p, x, start, steps, pkseed, q, c):
    for s in range(start, start + steps):
        x = h16(p.label(b"F"), pkseed, bytes([q, c, s]), x)
    return x


def _digits(p, pkseed, q, r, ctr, msg):
    # SHRINCS also keys H_msg with sf_root. Here the root is recomputed by the
    # verifier and never sent, so it cannot be an input. pkseed is per anchor.
    d = hashlib.sha256(TAG + p.label(b"Hmsg") + b"/" + pkseed + bytes([q]) + r +
                       ctr.to_bytes(2, "big") + msg).digest()[:16]
    return p.digits(d)


def _wots_sk(sk, q, c):
    return prf(sk, b"wots", bytes([q, c]))[:16]


def _wots_pk(p, sk, pkseed, q):
    tops = b"".join(_chain(p, _wots_sk(sk, q, c), 0, p.w - 1, pkseed, q, c)
                    for c in range(p.chains))
    return h16(p.label(b"T"), pkseed, bytes([q]), tops)


def _wots_sign(p, sk, pkseed, q, r, msg):
    for ctr in range(2**16):
        d = _digits(p, pkseed, q, r, ctr, msg)
        if sum(d) == p.target:
            return ctr.to_bytes(2, "big") + b"".join(
                _chain(p, _wots_sk(sk, q, c), 0, d[c], pkseed, q, c)
                for c in range(p.chains))
    raise RuntimeError("grinding failed")


def _wots_pk_from_sig(p, sig, pkseed, q, r, msg):
    d = _digits(p, pkseed, q, r, int.from_bytes(sig[:2], "big"), msg)
    if sum(d) != p.target:
        return None
    tops = b"".join(_chain(p, sig[2+16*c:18+16*c], d[c], p.w - 1 - d[c], pkseed, q, c)
                    for c in range(p.chains))
    return h16(p.label(b"T"), pkseed, bytes([q]), tops)


# ------------------------------------------- unbalanced tree (one anchor) ---

def _node(pkseed, j, left, right):
    return h16(b"H", pkseed, bytes([j]), left, right)


class Anchor:
    """One pool entry: depth+1 one-time leaves, leaf 0 is cheapest to open."""
    def __init__(self, sk, pkseed, depth, wots=W16):
        self.sk, self.pkseed, self.depth, self.wots = sk, pkseed, depth, wots
        self.leaves = [_wots_pk(wots, sk, pkseed, q) for q in range(depth + 1)]
        rest = self.leaves[depth]
        self.rest = {depth: rest}
        for j in range(depth - 1, -1, -1):
            rest = self.rest[j] = _node(pkseed, j, self.leaves[j], rest)
        self.root = rest
        self.next = 0   # in-memory only. A real signer needs durable state.

    def sign(self, msg):
        q = self.next
        if q > self.depth:
            raise RuntimeError("anchor exhausted")
        self.next += 1
        r = prf(self.sk, b"r", bytes([q]), msg)[:16]
        auth = b"" if q == self.depth else self.rest[q + 1]
        auth += b"".join(self.leaves[j] for j in range(q - 1, -1, -1))
        return self.wots.kind + r + bytes([q]) + _wots_sign(
            self.wots, self.sk, self.pkseed, q, r, msg) + auth


def anchor_root_from_sig(sig, pkseed, msg):
    """Recompute the anchor root from a stateful signature. Its first byte
    names the parameter set: 548+16q bytes for w=16, 292+16q for w=256."""
    p = WOTS.get(sig[:1])
    if p is None:
        return None
    fixed = 1 + 16 + 1 + 2 + 16 * p.chains
    if len(sig) < fixed or (len(sig) - fixed) % 16:
        return None
    r, q = sig[1:17], sig[17]
    auth = [sig[i:i+16] for i in range(fixed, len(sig), 16)]
    node = _wots_pk_from_sig(p, sig[18:fixed], pkseed, q, r, msg)
    if node is None or len(auth) not in (q, q + 1):
        return None
    if len(auth) == q + 1:          # inner leaf: combine with the rest node
        node = _node(pkseed, q, node, auth[0])
        auth = auth[1:]
    for j, leaf in zip(range(q - 1, -1, -1), auth):
        node = _node(pkseed, j, leaf, node)
    return node


# ------------------------------------------------------------- addresses ---

def F(x, r):
    """Fallback one-way step: AES128_x(r) XOR r, the function the proof covers.
    The public key x is the address salt, so the opening does not carry it.
    Addresses differ between the real F and the stand-in."""
    return zk.f(x, r) if zk else h16(b"Fzk", x, r)


def _leaf(salt, j, pkseed, root, blind):
    return h16(b"opt", salt, bytes([j]), pkseed, root, blind)


def _fold(salt, leaves):
    level, depth = list(leaves), 0
    while len(level) > 1:
        level = [h16(b"node", salt, bytes([depth]), u32(n), level[2*n], level[2*n+1])
                 for n in range(len(level) // 2)]
        depth += 1
    return level[0]


def _dest(salt, opt_root, fb_leaf):
    return hashlib.sha256(TAG + b"dest/" + salt + opt_root + fb_leaf).digest()


@dataclass(frozen=True)
class View:
    """The xpub. 49 + 16*N bytes."""
    chain: bytes = field(repr=False)
    fb_root: bytes = field(repr=False)
    k: int
    anchors: tuple[bytes, ...] = field(repr=False)

    def encode(self):
        return bytes([self.k]) + self.chain + self.fb_root + b"".join(self.anchors)

    @classmethod
    def decode(cls, data):
        if len(data) < 65 or (len(data) - 49) % 16:
            raise ValueError("bad view")
        return cls(data[1:33], data[33:49], data[0],
                   tuple(data[i:i+16] for i in range(49, len(data), 16)))

    def pkseed(self, a):
        return prf(self.chain, b"pkseed", u32(a))[:16]

    def picks(self, i):
        """K distinct pool indices for address i."""
        out, ctr, n = [], 0, len(self.anchors)
        while len(out) < min(self.k, n):
            a = int.from_bytes(prf(self.chain, b"pick", u32(i), u32(ctr))[:8], "big") % n
            ctr += 1
            if a not in out:
                out.append(a)
        return out

    def parts(self, i):
        salt = prf(self.chain, b"salt", u32(i))[:16]
        blinds = [prf(self.chain, b"blind", u32(i), bytes([j]))[:16]
                  for j in range(self.k)]
        picks = self.picks(i)
        leaves = [_leaf(salt, j, self.pkseed(a), self.anchors[a], blinds[j])
                  for j, a in enumerate(picks)]
        y = F(salt, self.fb_root)
        fb_leaf = h16(b"fb", salt, y)
        return salt, picks, blinds, leaves, y, fb_leaf

    def address(self, i):
        salt, _, _, leaves, _, fb_leaf = self.parts(i)
        return _dest(salt, _fold(salt, leaves), fb_leaf)


def _siblings(salt, leaves, j):
    level, depth, out = list(leaves), 0, b""
    while len(level) > 1:
        out += level[j ^ 1]
        level = [h16(b"node", salt, bytes([depth]), u32(n), level[2*n], level[2*n+1])
                 for n in range(len(level) // 2)]
        j >>= 1
        depth += 1
    return out


def verify(dest, msg, wit):
    """Public verifier for the fast path. No view, no pool, no index."""
    if len(wit) < 50 or wit[:1] != FAST or len(dest) != 32:
        return False
    j, levels = wit[1], wit[2]
    salt, pkseed, blind = wit[3:19], wit[19:35], wit[35:51]
    tail = 16 * (levels + 1)
    if levels > 10 or j >> levels or len(wit) < 51 + tail:
        return False
    sig, path = wit[51:-tail], wit[-tail:]
    # The anchor root is recomputed, never trusted from the witness.
    root = anchor_root_from_sig(sig, pkseed, dest + msg)
    if root is None:
        return False
    node = _leaf(salt, j, pkseed, root, blind)
    for depth in range(levels):
        sib = path[16*depth:16*depth+16]
        pair = (node, sib) if not (j >> depth) & 1 else (sib, node)
        node = h16(b"node", salt, bytes([depth]), u32(j >> (depth + 1)), *pair)
    return hmac.compare_digest(_dest(salt, node, path[-16:]), dest)


OPENING = 49        # mode byte, salt, y, option root


def fallback_statement(dest, opening):
    """Check a fallback opening and return the (x, y) pair the proof must
    cover, with x = salt. None if the opening is wrong. Verifies no proof."""
    if len(opening) != OPENING or opening[:1] != FALLBACK or len(dest) != 32:
        return None
    salt, y, opt_root = opening[1:17], opening[17:33], opening[33:49]
    if not hmac.compare_digest(_dest(salt, opt_root, h16(b"fb", salt, y)), dest):
        return None
    return salt, y


def _fallback_context(dests, msg):
    return TAG + b"fallback/" + bytes([len(dests)]) + b"".join(dests) + msg


def verify_fallback_batch(dests, msg, openings, proof):
    """One proof for several destinations of the same wallet. Every opening is
    checked against its destination, then the proof against all of them."""
    if zk is None:
        raise RuntimeError("run ./build.sh first")
    if not 1 <= len(dests) <= zk.MAX_PAIRS or len(dests) != len(openings):
        return False
    pairs = [fallback_statement(d, o) for d, o in zip(dests, openings)]
    return None not in pairs and zk.verify(pairs, proof, _fallback_context(dests, msg))


def verify_fallback(dest, msg, wit):
    """Public verifier for the fallback path: opening, then the proof bound
    to this destination and message."""
    return verify_fallback_batch([dest], msg, [wit[:OPENING]], wit[OPENING:])


class Signer:
    """Cold side. In-memory state only."""
    def __init__(self, seed, n=64, k=8, depth=3, account=0, restored=False,
                 wots=W16):
        # restored: rebuilt from seed alone. Used leaves are unknown, so the
        # fast path is disabled and only spend_fallback works.
        self.restored = restored
        if len(seed) != 32 or k & (k - 1) or not 1 <= k <= n:
            raise ValueError("bad parameters")
        self._m = prf(seed, b"account", u32(account), u32(n), bytes([k, depth]),
                      b"" if wots is W16 else wots.kind)
        chain = prf(self._m, b"chain")
        self._authority = prf(self._m, b"authority")[:16]
        fb_root = F(INNER, self._authority)
        seeds = [prf(chain, b"pkseed", u32(a))[:16] for a in range(n)]
        self._anchors = [Anchor(prf(self._m, b"anchor", u32(a)), seeds[a], depth,
                                wots) for a in range(n)]
        self.view = View(chain, fb_root, k, tuple(a.root for a in self._anchors))
        self._used = {}       # anchor index -> address index
        self._assigned = {}   # address index -> anchor index

    def free(self, i):
        """Anchors address i may still open."""
        if self.restored:
            return []
        if i in self._assigned:
            return [self._assigned[i]]
        return [a for a in self.view.picks(i) if a not in self._used]

    def _take(self, i, anchor=None):
        """Allocate an anchor to address i and record it. Returns (j, anchor).

        An address keeps its anchor for fee bumps. A new address takes a
        uniformly random free pick. The choice must not depend on the leaf
        position: "first free" would bias the revealed position j toward 0
        in a fresh wallet and away from 0 in a used one, which leaks how
        full the pool is. A wallet may pass `anchor` to follow its own plan,
        as long as that plan looks at anchors and never at positions.
        Raises LookupError when the address has no free anchor.
        """
        free = self.free(i)
        if anchor is None:
            if self.restored:
                raise LookupError("restored from seed, the signing state is lost: "
                                  "use the fallback path")
            if not free:
                raise LookupError("no free anchor, use the fallback path")
            anchor = free[secrets.randbelow(len(free))]
        elif anchor not in free:
            raise ValueError("anchor not available to this address")
        j = self.view.picks(i).index(anchor)
        self._used[anchor] = i
        self._assigned[i] = anchor
        return j, anchor

    def spend(self, i, msg, anchor=None):
        """Fast spend. Raises LookupError when the address has no free anchor."""
        j, anchor = self._take(i, anchor)
        salt, picks, blinds, leaves, _, fb_leaf = self.view.parts(i)
        dest = _dest(salt, _fold(salt, leaves), fb_leaf)
        key = self._anchors[anchor]
        sig = key.sign(dest + msg)
        levels = len(picks).bit_length() - 1
        return (FAST + bytes([j, levels]) + salt + key.pkseed + blinds[j] + sig +
                _siblings(salt, leaves, j) + fb_leaf)

    def fallback_opening(self, i):
        salt, _, _, leaves, y, _ = self.view.parts(i)
        return FALLBACK + salt + y + _fold(salt, leaves)

    def spend_fallback_batch(self, indices, msg):
        """Stateless spend of several addresses with one shared proof.
        Returns (openings, proof). The proof links these inputs to each other,
        which spending them in one transaction already does."""
        if zk is None:
            raise RuntimeError("run ./build.sh first")
        openings = [self.fallback_opening(i) for i in indices]
        dests = [self.view.address(i) for i in indices]
        pairs = [(o[1:17], o[17:33]) for o in openings]
        return openings, zk.prove(pairs, self._authority, _fallback_context(dests, msg))

    def spend_fallback(self, i, msg):
        """Stateless spend. Uses no anchor and no signing state."""
        openings, proof = self.spend_fallback_batch([i], msg)
        return openings[0] + proof
