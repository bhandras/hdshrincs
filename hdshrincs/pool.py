"""Pooled watch-only derivation for SHRINCS-style keys. Research model only.

Synthetic fixtures. Not a Bitcoin verifier. Signing state is in state.py. An
anchor is a SHRINCS stateful key on its own, pk_seed || zeros(16) || root: an
unbalanced tree (UXMSS) built, signed and verified with the SHRINCS reference
code in vendor/shrincs.py. A second parameter set (w=256, 16 chains, target
sum 2040) halves the chain bytes for about 8.5 times the verification
hashing. It is a different signature scheme, not a SHRINCS parameter set: no
SHRINCS verifier accepts it, and on-chain use would need its own consensus
rules, as the proof fallback does. It keeps this repo's own lab code.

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
from functools import cache
import hashlib
import hmac
import secrets

from . import state
from .vendor import shrincs as ref

TAG = b"shrincs-hd-pool/lab-v1/"
FAST, FALLBACK = b"\x00", b"\x01"
CTX = b""                   # SHRINCS context string. A scheme BIP would fix it.
DISABLED = bytes(16)        # the constant in an unused root slot
MAX_DEPTH = 252             # deepest anchor tree: no leaf at height 2, see anchor_verify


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


W16 = Wots(FAST, 4)         # SHRINCS draft: 32 chains, target 240. Signed by ref.
W256 = Wots(b"\x02", 8)     # 16 chains, target 2040. Lab code below.
WOTS = {W256.kind: W256}    # sets the lab code verifies
INNER = b"hd-lab/root/v1!\0"


def prf(key, label, *parts):
    return hmac.digest(key, TAG + label + b"/" + b"".join(parts), "sha256")


def h16(label, *parts):
    return hashlib.sha256(TAG + label + b"/" + b"".join(parts)).digest()[:16]


def u32(i):
    if type(i) is not int or not 0 <= i < 2**32:
        raise ValueError("bad index")
    return i.to_bytes(4, "big")


# ------------------------------------------- WOTS+C, lab code for W256 ---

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


# ------------------------------------------ SHRINCS anchor (draft code) ---

def sign_stateful(msg, ctx, sk_seed, sk_prf, pkseed, root, depth, ctr):
    """Stateful SHRINCS signature for the key pkseed || zeros(16) || root,
    a UXMSS tree (shape 0) of `depth`, with counter `ctr`. This is the
    stateful branch of the draft's shrincs_sign, step by step: leaf
    selection, context framing, PRF_msg_sf, root-bound H_msg_sf, FXMSS
    signing, header. The key is not shrincs_keygen output (it has no
    stateless part), so the stateless branch is never taken."""
    if len(ctx) > 255:
        raise ValueError("context too long")
    shape = ref.FXMSS_SHAPE_UNBALANCED
    pos = ref.shrincs_sf_leaf_select(bytes([shape, depth]), ctr)
    if pos is None:
        raise RuntimeError("anchor exhausted")
    index, height = pos
    bound = bytes([0, len(ctx)]) + ctx + DISABLED + msg
    r = ref.PRF_msg_sf(sk_prf, pkseed, height, index, bound)
    digest = ref.H_msg_sf(r, pkseed, root, height, index, bound)
    sig = ref.fxmss_sign(digest, sk_seed, index, height, pkseed, shape, depth)
    if isinstance(sig, ref.Err):
        raise RuntimeError("grinding failed")
    width = ref.ceildiv(min(ref.FXMSS_HEIGHT - height, ref.FXMSS_INDEX_BITS), 8)
    return bytes([height]) + r + index.to_bytes(width, "big") + sig


class Anchor:
    """One pool entry: the SHRINCS key pk_seed || zeros(16) || root, a UXMSS
    tree of `depth` with depth+1 one-time leaves. Built and signed with the
    draft's code. The 32-byte secret gives sk_seed and sk_prf. pk_seed is
    public and comes from the chain code."""
    def __init__(self, sk, pkseed, depth):
        if len(sk) != 32 or len(pkseed) != 16 or not 1 <= depth <= MAX_DEPTH:
            raise ValueError("bad anchor parameters")
        self._sk_seed, self._sk_prf = sk[:16], sk[16:]
        self.pkseed, self.depth = pkseed, depth
        self.root = ref.fxmss_node(self._sk_seed, 0, ref.FXMSS_HEIGHT, pkseed,
                                   ref.FXMSS_SHAPE_UNBALANCED, depth)
        self.next = 0   # for standalone use; a Signer keeps its counters in a state.Ledger

    def sign(self, msg, ctx=CTX):
        """Standalone use: sign with the next leaf of this object's counter."""
        q = self.next
        if q > self.depth:
            raise RuntimeError("anchor exhausted")
        self.next += 1
        return self.sign_at(q, msg, ctx)

    def sign_at(self, q, msg, ctx=CTX):
        """Sign with leaf q. The caller must have recorded leaf q as used."""
        return sign_stateful(msg, ctx, self._sk_seed, self._sk_prf, self.pkseed,
                             self.root, self.depth, q)


def anchor_verify(sig, pkseed, root, msg, ctx=CTX):
    """Check an anchor signature against the anchor root. First byte 0x02 is
    the lab W256 scheme. Anything else goes to the draft's shrincs_verify,
    unchanged, for the key pkseed || zeros(16) || root. To the draft 0x02
    would be leaf height 2, a leaf 253 levels deep. Anchors stop at depth
    MAX_DEPTH = 252, whose deepest leaves sit at height 3, so no anchor
    signature starts with 0x02. The draft allows deeper trees; this verifier
    does not take them."""
    if sig[:1] == W256.kind:
        got = anchor_root_from_sig(sig, pkseed, msg)
        return got is not None and hmac.compare_digest(got, root)
    return ref.shrincs_verify(msg, sig, ctx, pkseed + DISABLED + root)


# ---------------------------------------- lab anchor (W256, not SHRINCS) ---

def _node(pkseed, j, left, right):
    return h16(b"H", pkseed, bytes([j]), left, right)


class LabAnchor:
    """A W256 pool entry: depth+1 one-time leaves, leaf 0 is cheapest to open.
    This repo's own tree and hashing, not the SHRINCS draft's."""
    def __init__(self, sk, pkseed, depth, wots=W256):
        if wots.kind not in WOTS:
            raise ValueError("the lab anchor is for W256 only")
        self.sk, self.pkseed, self.depth, self.wots = sk, pkseed, depth, wots
        self.leaves = [_wots_pk(wots, sk, pkseed, q) for q in range(depth + 1)]
        rest = self.leaves[depth]
        self.rest = {depth: rest}
        for j in range(depth - 1, -1, -1):
            rest = self.rest[j] = _node(pkseed, j, self.leaves[j], rest)
        self.root = rest
        self.next = 0   # for standalone use; a Signer keeps its counters in a state.Ledger

    def sign(self, msg):
        """Standalone use: sign with the next leaf of this object's counter."""
        q = self.next
        if q > self.depth:
            raise RuntimeError("anchor exhausted")
        self.next += 1
        return self.sign_at(q, msg)

    def sign_at(self, q, msg):
        """Sign with leaf q. The caller must have recorded leaf q as used."""
        r = prf(self.sk, b"r", bytes([q]), msg)[:16]
        auth = b"" if q == self.depth else self.rest[q + 1]
        auth += b"".join(self.leaves[j] for j in range(q - 1, -1, -1))
        return self.wots.kind + r + bytes([q]) + _wots_sign(
            self.wots, self.sk, self.pkseed, q, r, msg) + auth


def anchor_root_from_sig(sig, pkseed, msg):
    """Recompute the root of a W256 lab anchor from its signature, 292+16q
    bytes. None for any other signature."""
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

@cache
def proof_engine():
    """Load the optional native library on first use by a lab format."""
    try:
        from .zk import engine
    except OSError:
        return None
    return engine


def F(x, r):
    """Fallback one-way step: AES128_x(r) XOR r, the function the proof covers.
    The public key x is the address salt, so the opening does not carry it.
    Addresses differ between the real F and the stand-in."""
    zk = proof_engine()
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
    """The xpub. 49 + 16*N bytes. The anchor parameter set is not encoded:
    like N, K and the depth, it is a wallet parameter written down with the
    words. It sets the scheme flag of P2MR option leaves."""
    chain: bytes = field(repr=False)
    fb_root: bytes = field(repr=False)
    k: int
    anchors: tuple[bytes, ...] = field(repr=False)
    wots: Wots = field(default=W16, repr=False)

    def encode(self):
        return bytes([self.k]) + self.chain + self.fb_root + b"".join(self.anchors)

    @classmethod
    def decode(cls, data, wots=W16):
        if len(data) < 65 or (len(data) - 49) % 16:
            raise ValueError("bad view")
        return cls(data[1:33], data[33:49], data[0],
                   tuple(data[i:i+16] for i in range(49, len(data), 16)), wots)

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

    def options(self, i):
        """Candidate indices and their per-address blinds for either format."""
        blinds = [prf(self.chain, b"blind", u32(i), bytes([j]))[:16]
                  for j in range(self.k)]
        return self.picks(i), blinds

    def parts(self, i):
        """Construct the native address, including its proof fallback."""
        salt = prf(self.chain, b"salt", u32(i))[:16]
        picks, blinds = self.options(i)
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
    if len(wit) < 67 or wit[:1] != FAST or len(dest) != 32:
        return False
    j, levels = wit[1], wit[2]
    salt, pkseed, blind, root = wit[3:19], wit[19:35], wit[35:51], wit[51:67]
    tail = 16 * (levels + 1)
    if levels > 10 or j >> levels or len(wit) < 67 + tail:
        return False
    sig, path = wit[67:-tail], wit[-tail:]
    # The anchor root is sent: the draft's message hash takes it as an input.
    # The leaf commits to it and the signature must verify under it.
    node = _leaf(salt, j, pkseed, root, blind)
    for depth in range(levels):
        sib = path[16*depth:16*depth+16]
        pair = (node, sib) if not (j >> depth) & 1 else (sib, node)
        node = h16(b"node", salt, bytes([depth]), u32(j >> (depth + 1)), *pair)
    if not hmac.compare_digest(_dest(salt, node, path[-16:]), dest):
        return False
    return anchor_verify(sig, pkseed, root, dest + msg)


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
    zk = proof_engine()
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


class AnchorPool:
    """Cold side. The fast path uses a leaf only after `state.Ledger` has
    recorded it (see hdshrincs/state.py)."""
    def __init__(self, seed, n=64, k=8, depth=3, account=0, restored=False,
                 wots=W16, store=None, counter=None, create=False):
        """`store` keeps the signing state (state.FileStore, or anything with
        load, save and lock). `create=True` starts a new wallet in an empty
        store. Without `create`, the store must hold this pool's record, or the
        fast path is off. `counter` is an optional monotonic counter that
        detects a rolled-back record. No store and `create=True`: a new wallet
        whose state lives in memory for the life of this object, for tests and
        examples. No store and no `create`: no signing state, fallback only.

        restored: rebuilt from seed alone. Used leaves are unknown, so the
        fast path is off and only the fallback works, whatever the store holds."""
        self.restored = restored
        if len(seed) != 32 or k & (k - 1) or not 1 <= k <= n or not 1 <= depth <= MAX_DEPTH:
            raise ValueError("bad parameters")
        self._m = prf(seed, b"account", u32(account), u32(n), bytes([k, depth]),
                      b"" if wots is W16 else wots.kind)
        chain = prf(self._m, b"chain")
        seeds = [prf(chain, b"pkseed", u32(a))[:16] for a in range(n)]
        if wots is W16:
            self._anchors = [Anchor(prf(self._m, b"anchor", u32(a)), seeds[a], depth)
                             for a in range(n)]
        else:
            self._anchors = [LabAnchor(prf(self._m, b"anchor", u32(a)), seeds[a], depth,
                                       wots) for a in range(n)]
        roots = tuple(a.root for a in self._anchors)
        self.view = View(chain, self._fallback_root(), k, roots, wots)
        if restored or (store is None and not create):
            store, create = state.MemoryStore(), False      # empty: fast path off
        elif store is None:
            store = state.MemoryStore()                     # new wallet, in memory
        self._ledger = state.Ledger(store, prf(self._m, b"state-mac"),
                                    state.pool_id(self.view, depth), n, depth,
                                    self.view.picks, create, counter)
        if restored:
            self._ledger.error = ("restored from seed, the signing state is lost: "
                                  "use the fallback path")

    def _fallback_root(self):
        """Hash-only wallets supply a separate stateless script per address."""
        return DISABLED

    def anchor_of(self, i):
        """The anchor address i has spent with, or None."""
        return self._ledger.assigned.get(i)

    def next_leaf(self, a):
        """The next unused leaf of anchor a, as recorded. depth + 1: exhausted."""
        return self._ledger.next.get(a, 0)

    def free(self, i):
        """Anchors address i may still open."""
        if self._ledger.error:
            return []
        mine, taken = self._ledger.lookup(i)
        if mine is not None:
            return [mine]
        return [a for a in self.view.picks(i) if a not in taken]

    def _sign_fast(self, i, anchor, message):
        """The fast path's only way to sign. Picks the anchor, records the leaf
        in the ledger, then signs `message(j)` with it, j the anchor's position
        among the picks, all in one turn of the ledger (state.Ledger.sign_with).
        Returns (j, anchor, signature).

        An address keeps its anchor for fee bumps. A new address takes a
        uniformly random free pick. The choice must not depend on the leaf
        position: "first free" would bias the revealed position j toward 0
        in a fresh wallet and away from 0 in a used one, which leaks how
        full the pool is. A wallet may pass `anchor` to follow its own plan,
        as long as that plan looks at anchors and never at positions.
        Raises LookupError when the address has no free anchor or the state
        cannot be used or written, RuntimeError when its anchor is exhausted.
        """
        picks = self.view.picks(i)

        def choose(mine, taken):
            free = [mine] if mine is not None else [a for a in picks if a not in taken]
            if anchor is None:
                if not free:
                    raise LookupError("no free anchor, use the fallback path")
                return free[secrets.randbelow(len(free))]
            if anchor not in free:
                raise ValueError("anchor not available to this address")
            return anchor

        a, _, sig = self._ledger.sign_with(
            i, choose, lambda a, q: self._anchors[a].sign_at(q, message(picks.index(a))))
        return picks.index(a), a, sig


class Signer(AnchorPool):
    """Lab signer for the native and P2MR proof formats."""

    def _fallback_root(self):
        self._authority = prf(self._m, b"authority")[:16]
        return F(INNER, self._authority)

    def spend(self, i, msg, anchor=None):
        """Fast spend. Raises LookupError when the address has no free anchor."""
        salt, picks, blinds, leaves, _, fb_leaf = self.view.parts(i)
        dest = _dest(salt, _fold(salt, leaves), fb_leaf)
        j, a, sig = self._sign_fast(i, anchor, lambda j: dest + msg)
        key = self._anchors[a]
        levels = len(picks).bit_length() - 1
        return (FAST + bytes([j, levels]) + salt + key.pkseed + blinds[j] + key.root +
                sig + _siblings(salt, leaves, j) + fb_leaf)

    def fallback_opening(self, i):
        salt, _, _, leaves, y, _ = self.view.parts(i)
        return FALLBACK + salt + y + _fold(salt, leaves)

    def spend_fallback_batch(self, indices, msg):
        """Stateless spend of several addresses with one shared proof.
        Returns (openings, proof). The proof links these inputs to each other,
        which spending them in one transaction already does."""
        zk = proof_engine()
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
