"""SHRINCS stateless signature, made with the draft's reference code.

A stateless key is the stateless part of a SHRINCS key on its own:
pk_seed || sl_root || zeros(16). The stateful part is disabled with the
constant zeros(16), which the draft allows. sl_root is the root of the top
XMSS tree of the draft's SLH-DSA variant: FORS with k = 10 trees of height
a = 13, a hypertree of d = 5 layers of height h' = 9, WOTS-TW with w = 16.
A signature is 5,777 bytes, the indicator 0xFF and a 5,776-byte SLH-DSA
signature:

    indicator 1 | randomizer 16 | FORS 2,240 | hypertree 5 x 704

The key is not shrincs_keygen output (it has no stateful part), so Key.sign
is the stateless branch of the draft's shrincs_sign written out for it.
verify is the draft's shrincs_verify, unchanged. Both come from
vendor/shrincs.py. The draft's budget is 2^40 signatures per key.
"""
from functools import lru_cache

from .vendor import shrincs as ref

N = 16
SIG_BYTES = ref.SHRINCS_SL_SIGNATURE_SIZE           # 5,777
INDICATOR = bytes([ref.FXMSS_HEIGHT])               # 0xFF
DISABLED = bytes(16)                                # the stateful-root slot
CTX = b""                                           # as pool.CTX
BUDGET = ref.STATELESS_SIGNATURE_BUDGET             # 2^40


@lru_cache(maxsize=None)
def _root(sk_seed, pkseed):
    # The draft's sl_root: the root of the top hypertree layer.
    return ref.xmss_node(sk_seed, 0, ref.SPHX_XMSS_HEIGHT, pkseed,
                         ref.SPHX_LAYER_COUNT - 1, 0)


class Key:
    """One stateless key. Key generation builds the top XMSS tree."""
    def __init__(self, sk_seed, sk_prf, pkseed):
        if len(sk_seed) != N or len(sk_prf) != N or len(pkseed) != N:
            raise ValueError("16-byte fields required")
        self.pkseed, self._sk_seed, self._sk_prf = pkseed, sk_seed, sk_prf
        self.root = _root(sk_seed, pkseed)

    @property
    def public_key(self):
        return self.pkseed + self.root + DISABLED

    def sign(self, msg, ctx=CTX, opt_rand=None):
        """0xFF || slh_dsa_sign(zeros(16) || msg, ...), as shrincs_sign does
        for a key whose sf_root is zeros(16). opt_rand None is the draft's
        deterministic mode."""
        if len(ctx) > 255:
            raise ValueError("context too long")
        return INDICATOR + ref.slh_dsa_sign(DISABLED + msg, ctx, self._sk_seed, self._sk_prf,
                                            self.pkseed, self.root, opt_rand)


def verify(pkseed, root, msg, sig, ctx=CTX):
    """The draft's shrincs_verify for the key pkseed || root || zeros(16)."""
    if len(pkseed) != N or len(root) != N:
        return False
    return ref.shrincs_verify(msg, sig, ctx, pkseed + root + DISABLED)
