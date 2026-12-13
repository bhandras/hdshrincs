"""Stateless hash-based signature with the SHRINCS draft's parameters.
Research model only.

Structure and sizes follow the stateless part of the SHRINCS draft (an
SLH-DSA variant): FORS with k = 10 trees of height a = 13, then a hypertree
of d = 5 XMSS layers of height h' = 9, each signed with WOTS-TW (w = 16,
32 message chains and 3 checksum chains). A signature is 5,777 bytes:

    indicator 1 | randomizer 16 | FORS 2,240 | hypertree 5 x 704

Not the reference code. Address encodings and hash framing are simplified,
so signatures do not interoperate with SHRINCS. The signature budget of the
draft's parameter set is 2^40 signatures per key.
"""
import hashlib
import hmac

from .pool import TAG

N = 16
D, HP, A, K = 5, 9, 13, 10              # layers, XMSS height, FORS height, FORS trees
W, LEN1, LEN2 = 16, 32, 3
LEN = LEN1 + LEN2
FORS_BYTES = K * (A + 1) * N            # 2,240
XMSS_BYTES = (LEN + HP) * N             # 704
SIG_BYTES = 1 + N + FORS_BYTES + D * XMSS_BYTES     # 5,777
INDICATOR = b"\xff"                     # FXMSS_HEIGHT in the draft
TREE_BITS = HP * (D - 1)                # 36


def _adrs(layer, tree, kp, x, y):
    """Fixed 16-byte position: layer, tree, key pair, two position words."""
    return (bytes([layer]) + tree.to_bytes(8, "big") + kp.to_bytes(2, "big")
            + x.to_bytes(2, "big") + y.to_bytes(3, "big"))


class _Hash:
    """Tweaked hash under one prefix. The prefix is absorbed once per label."""
    def __init__(self, *prefix):
        self._prefix = b"".join(prefix)
        self._base = {}

    def __call__(self, label, adrs, data=b""):
        base = self._base.get(label)
        if base is None:
            base = self._base[label] = hashlib.sha256(
                TAG + b"sl/" + label + b"/" + self._prefix)
        h = base.copy()
        h.update(adrs)
        h.update(data)
        return h.digest()[:N]


# ---------------------------------------------------------------- WOTS-TW ---

def _digits(msg):
    d = [x for b in msg for x in (b >> 4, b & 15)]
    csum = sum(W - 1 - x for x in d)            # at most 480
    return d + [csum >> 8, (csum >> 4) & 15, csum & 15]


def _chain(H, x, start, steps, layer, tree, kp, c):
    for s in range(start, start + steps):
        x = H(b"wots", _adrs(layer, tree, kp, c, s), x)
    return x


def _wots_pk(H, S, layer, tree, kp):
    tops = b"".join(
        _chain(H, S(b"wots", _adrs(layer, tree, kp, c, 0)), 0, W - 1, layer, tree, kp, c)
        for c in range(LEN))
    return H(b"wotspk", _adrs(layer, tree, kp, 0, 0), tops)


def _wots_sign(H, S, msg, layer, tree, kp):
    return b"".join(
        _chain(H, S(b"wots", _adrs(layer, tree, kp, c, 0)), 0, d, layer, tree, kp, c)
        for c, d in enumerate(_digits(msg)))


def _wots_pk_from_sig(H, sig, msg, layer, tree, kp):
    tops = b"".join(
        _chain(H, sig[N*c:N*c+N], d, W - 1 - d, layer, tree, kp, c)
        for c, d in enumerate(_digits(msg)))
    return H(b"wotspk", _adrs(layer, tree, kp, 0, 0), tops)


# ------------------------------------------------------------ Merkle trees ---

def _levels(H, label, layer, tree, kp, x, leaves):
    """All levels of a balanced tree, leaves first. `x` tags the tree."""
    levels = [leaves]
    height = 0
    while len(leaves) > 1:
        height += 1
        leaves = [H(label, _adrs(layer, tree, kp, (x << 8) | height, i),
                    leaves[2*i] + leaves[2*i+1]) for i in range(len(leaves) // 2)]
        levels.append(leaves)
    return levels


def _auth(levels, i):
    return b"".join(level[(i >> h) ^ 1] for h, level in enumerate(levels[:-1]))


def _climb(H, label, layer, tree, kp, x, node, i, auth):
    for h in range(len(auth) // N):
        sib = auth[N*h:N*h+N]
        pair = node + sib if not (i >> h) & 1 else sib + node
        node = H(label, _adrs(layer, tree, kp, (x << 8) | (h + 1), i >> (h + 1)), pair)
    return node


def _xmss_levels(H, S, layer, tree):
    return _levels(H, b"xmss", layer, tree, 0, 0,
                   [_wots_pk(H, S, layer, tree, kp) for kp in range(1 << HP)])


# -------------------------------------------------------------------- FORS ---

def _fors_indices(digest):
    v = int.from_bytes(digest, "big") >> (8 * len(digest) - K * A)
    return [(v >> (A * (K - 1 - t))) & ((1 << A) - 1) for t in range(K)]


def _fors_sign(H, S, digest, tree, kp):
    out = b""
    for t, idx in enumerate(_fors_indices(digest)):
        sks = [S(b"fors", _adrs(0, tree, kp, t, i)) for i in range(1 << A)]
        levels = _levels(H, b"fors", 0, tree, kp, t,
                         [H(b"forsleaf", _adrs(0, tree, kp, t, i), sk)
                          for i, sk in enumerate(sks)])
        out += sks[idx] + _auth(levels, idx)
    return out


def _fors_pk_from_sig(H, sig, digest, tree, kp):
    roots = b""
    step = (A + 1) * N
    for t, idx in enumerate(_fors_indices(digest)):
        part = sig[step*t:step*t+step]
        leaf = H(b"forsleaf", _adrs(0, tree, kp, t, idx), part[:N])
        roots += _climb(H, b"fors", 0, tree, kp, t, leaf, idx, part[N:])
    return H(b"forspk", _adrs(0, tree, kp, 0, 0), roots)


# --------------------------------------------------------------- signature ---

def _digest(r, pkseed, root, msg):
    inner = hashlib.sha256(TAG + b"sl/Hmsg/" + r + pkseed + root + msg).digest()
    d = hashlib.sha256(r + pkseed + inner + bytes(4)).digest()
    tree = int.from_bytes(d[17:22], "big") % (1 << TREE_BITS)
    leaf = int.from_bytes(d[22:24], "big") % (1 << HP)
    return d[:17], tree, leaf


class Key:
    """One stateless key. Key generation builds the top XMSS tree."""
    def __init__(self, sk_seed, sk_prf, pkseed):
        if len(sk_seed) != N or len(sk_prf) != N or len(pkseed) != N:
            raise ValueError("16-byte fields required")
        self.pkseed, self._sk_prf = pkseed, sk_prf
        self._H = _Hash(pkseed)
        self._S = _Hash(b"secret/", sk_seed, pkseed)
        self._top = _xmss_levels(self._H, self._S, D - 1, 0)
        self.root = self._top[-1][0]

    def sign(self, msg):
        H, S = self._H, self._S
        r = hashlib.sha256(TAG + b"sl/R/" + self._sk_prf + self.pkseed + msg).digest()[:N]
        digest, tree, leaf = _digest(r, self.pkseed, self.root, msg)
        fors = _fors_sign(H, S, digest, tree, leaf)
        node = _fors_pk_from_sig(H, fors, digest, tree, leaf)
        out = INDICATOR + r + fors
        for layer in range(D):
            levels = self._top if layer == D - 1 else _xmss_levels(H, S, layer, tree)
            out += _wots_sign(H, S, node, layer, tree, leaf) + _auth(levels, leaf)
            node = levels[-1][0]
            leaf, tree = tree & ((1 << HP) - 1), tree >> HP
        return out


def verify(pkseed, root, msg, sig):
    """Public verifier. Recomputes the root of the top tree and compares."""
    if len(sig) != SIG_BYTES or sig[:1] != INDICATOR or len(pkseed) != N or len(root) != N:
        return False
    H = _Hash(pkseed)
    r, fors = sig[1:1+N], sig[1+N:1+N+FORS_BYTES]
    digest, tree, leaf = _digest(r, pkseed, root, msg)
    node = _fors_pk_from_sig(H, fors, digest, tree, leaf)
    at = 1 + N + FORS_BYTES
    for layer in range(D):
        part = sig[at:at+XMSS_BYTES]
        at += XMSS_BYTES
        node = _wots_pk_from_sig(H, part[:LEN*N], node, layer, tree, leaf)
        node = _climb(H, b"xmss", layer, tree, 0, 0, node, leaf, part[LEN*N:])
        leaf, tree = tree & ((1 << HP) - 1), tree >> HP
    return hmac.compare_digest(node, root)
