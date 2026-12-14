"""Hash-only HD-SHRINCS on P2MR. Research model only.

Both options and fallback use CHECKSIGMUX key
leaves (leaf version 0xC2) under the SHRINCS scheme flag, which is still
hypothetical.

view key = K, chain code C, N anchor roots, M stateless roots: 37 + 16(N + M) bytes.
address  = P2MR tree of K option leaves and one fallback leaf.

Option leaf:    <blind> OP_DROP <flag || pk_seed_a || zeros(16) || anchor_root> OP_CHECKSIG    (as p2mr.py)
Fallback leaf:  <blind> OP_DROP <flag || pk_seed_m || stateless_root_m || zeros(16)> OP_CHECKSIG

The fallback leaf is a SHRINCS key whose stateful part is disabled the way the
draft suggests: the stateful-root slot is the constant zeros(16). The blind is
a per-address nonce outside the key. Address i uses stateless key
m = PRF(C, i) mod M.

A fast spend is unchanged. A fallback spend is a 5,777-byte stateless
signature and needs no signing state. It reveals pk_seed_m and the stateless
root, so two fallback spends link to each other exactly when they use the
same one of the M keys. Fast spends reveal a separate anchor key.
"""
from dataclasses import dataclass

from . import bitcoin as btc
from . import p2mr
from . import pool
from . import stateless
from .pool import prf, u32


@dataclass(frozen=True)
class View:
    """Watch-only side."""
    base: pool.View             # K, chain code, anchor roots (its proof root is unused)
    stateless: tuple            # M stateless roots, 16 bytes each

    def encode(self):
        b = self.base
        return (bytes([b.k]) + b.chain + len(b.anchors).to_bytes(2, "big")
                + len(self.stateless).to_bytes(2, "big")
                + b"".join(b.anchors) + b"".join(self.stateless))

    @classmethod
    def decode(cls, data, wots=pool.W16):
        """`wots` is the anchor parameter set, a wallet parameter (see pool.View)."""
        k, chain = data[0], data[1:33]
        n, m = int.from_bytes(data[33:35], "big"), int.from_bytes(data[35:37], "big")
        if len(data) != 37 + 16 * (n + m) or not m:
            raise ValueError("bad view key")
        roots = [data[37+16*t:53+16*t] for t in range(n + m)]
        return cls(pool.View(chain, bytes(16), k, tuple(roots[:n]), wots), tuple(roots[n:]))

    def key_index(self, i):
        return int.from_bytes(prf(self.base.chain, b"slpick", u32(i))[:8], "big") % len(self.stateless)

    def key_seed(self, m):
        return prf(self.base.chain, b"slseed", u32(m))[:16]

    def fallback_script(self, i):
        m = self.key_index(i)
        blind = prf(self.base.chain, b"slblind", u32(i))[:16]
        return p2mr.key_script(blind, self.key_seed(m), self.stateless[m], p2mr.DISABLED)

    def root(self, i):
        return p2mr.root(self.base, i, self.fallback_script(i))

    def script_pubkey(self, i):
        return btc.script_pubkey(self.root(i))

    def address(self, i, hrp="bcrt"):
        return btc.address(self.root(i), hrp)


class Signer:
    """Cold side: a pool signer for the fast path plus M stateless keys.
    `store`, `counter` and `create` are the pool signer's (see pool.Signer):
    the fast path's state. The stateless keys need none."""
    def __init__(self, seed, n=64, k=8, depth=3, m=4, account=0, restored=False,
                 wots=pool.W16, store=None, counter=None, create=False):
        if not 1 <= m < 2**16:
            raise ValueError("bad parameters")
        self.pool = pool.AnchorPool(seed, n, k, depth, account, restored, wots,
                                    store, counter, create)
        base = self.pool.view
        secret = self.pool._m
        self._keys = [
            stateless.Key(prf(secret, b"sl-seed", u32(t))[:16],
                          prf(secret, b"sl-prf", u32(t))[:16],
                          prf(base.chain, b"slseed", u32(t))[:16])
            for t in range(m)]
        self.view = View(base, tuple(key.root for key in self._keys))

    def spend(self, i, txc, anchor=None, hash_type=btc.SIGHASH_ALL):
        """Fast path, [signature, script, control] for input txc.index of
        txc.tx. LookupError when the address has no free anchor or the signer
        was restored from seed."""
        return p2mr.spend(self.pool, i, txc, anchor, self.view.fallback_script(i), hash_type)

    def spend_stateless(self, i, txc, hash_type=btc.SIGHASH_ALL):
        """Fallback, [signature, script, control]. Needs no signing state."""
        script = self.view.fallback_script(i)
        _, hashes, _, leaf, _ = p2mr._tree(self.view.base, i, script)
        option_root = p2mr._checked_option_root(txc, hashes, leaf)
        key = self._keys[self.view.key_index(i)]
        signed = p2mr.key_sighash(txc, leaf, p2mr.FLAG_SHRINCS, hash_type)
        sig = key.sign(signed)                          # covers zeros(16) || message
        return [sig + bytes([hash_type]), script, p2mr._control(p2mr.MUX_LEAF, [option_root])]


def verify(script_pubkey, txc, stack, sigops_cost=p2mr.SIGOPS_COST):
    """Verify key leaves only. The lab proof verifier lives in p2mr."""
    return p2mr.verify(script_pubkey, txc, stack, sigops_cost, allow_proof=False)
