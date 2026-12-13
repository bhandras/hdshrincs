"""P2MR (BIP 360) encoding of an HD-SHRINCS address. Research model only.

HYPOTHETICAL OPCODES. `OP_CHECKSHRINCS` (0xBB) and `OP_CHECKHDPROOF` (0xBC)
do not exist. They sit in BIP 342 OP_SUCCESS slots and stand in for "check a
SHRINCS signature against a 48-byte key" and "check the fallback proof".
Nothing here is a consensus proposal.

This is a template matcher, not a script interpreter. `verify` accepts
exactly two leaf script shapes and rejects every other script.

Rules follow BIP 360 draft v0.13.0:
- Output: witness version 2, program = Merkle root, scriptPubKey 0x52 0x20 <root>.
- Leaf hash:   tagged_hash("TapLeaf", 0xC0 || varint(len) || script).
- Branch hash: tagged_hash("TapBranch", min(a, b) || max(a, b)).
- Script-path witness: script inputs, leaf script, control block.
  Control block: 0xC1, then 32 bytes per path element, leaf to root.
  No internal key.

Tree for address i: branch(options_root, fallback_leaf). Option leaves sit at
depth 1 + log2(K), the fallback leaf at depth 1.

Option leaf:   <blind> OP_DROP <pk_seed || zeros(16) || anchor_root> OP_CHECKSHRINCS
  68 bytes. The 48-byte push has the layout of a SHRINCS key pk_seed ||
  sl_root || sf_root. The anchor root is in the stateful-root slot. The
  stateless-root slot is the constant zeros(16). The SHRINCS draft describes
  disabling only the stateful part this way (sf_root = zeros(16)). A zero
  stateless root is an HD-SHRINCS extension: the draft's verifier accepts it,
  but the draft's text does not cover it, and the key is not shrincs_keygen
  output. Each component has its own key generation here. The blind is a
  per-address nonce that hides the
  leaf. It is pushed and dropped, so it is in the leaf hash and nowhere else.
  The blind must not sit in a root slot: the opcode accepts any signature
  whose recomputed root equals the slot, and many leaves share a seed, so a
  view-key holder would search against all their blinds at once.
Fallback leaf: 0x20 || x || y || OP_CHECKHDPROOF

`OP_CHECKSHRINCS` accepts either kind of SHRINCS signature for the key in the
leaf, as the SHRINCS draft's verifier does: a stateful one is checked against
the stateful-root slot, a stateless one against the stateless-root slot.
`hashonly.py` uses that for a fallback leaf that needs no second opcode.
"""
import hmac

from . import bitcoin as btc
from . import pool
from .pool import F, TAG, prf, u32
from .vendor import shrincs as ref

LEAF_VERSION = 0xC0
CONTROL_BYTE = LEAF_VERSION | 1
OP_CHECKSHRINCS = 0xBB
OP_CHECKHDPROOF = 0xBC
OP_DROP = 0x75
DISABLED = bytes(16)            # constant for an unused root slot
KEY_SCRIPT_BYTES = 68
MAX_PATH = 128
SIGNED_TAG = "HdShrincs/p2mr/lab-v1"


# ------------------------------------------------------------ scripts ---

def key_script(blind, pkseed, sl_root, sf_root):
    """<blind> OP_DROP <pk_seed || sl_root || sf_root> OP_CHECKSHRINCS."""
    if any(len(v) != 16 for v in (blind, pkseed, sl_root, sf_root)):
        raise ValueError("16-byte fields required")
    return (b"\x10" + blind + bytes([OP_DROP]) + b"\x30" + pkseed + sl_root
            + sf_root + bytes([OP_CHECKSHRINCS]))


def parse_key_script(script):
    """(blind, pk_seed, sl_root, sf_root), or None for any other script."""
    if (len(script) != KEY_SCRIPT_BYTES or script[0] != 0x10 or script[17] != OP_DROP
            or script[18] != 0x30 or script[-1] != OP_CHECKSHRINCS):
        return None
    return script[1:17], script[19:35], script[35:51], script[51:67]


def option_script(pkseed, blind, root):
    """Stateful key only: the stateless-root slot is the constant."""
    return key_script(blind, pkseed, DISABLED, root)


def fallback_script(x, y):
    if len(x) != 16 or len(y) != 16:
        raise ValueError("16-byte fields required")
    return b"\x20" + x + y + bytes([OP_CHECKHDPROOF])


# -------------------------------------------------------------- hashing ---

def leaf_hash(script):
    return btc.tagged_hash(
        "TapLeaf", bytes([LEAF_VERSION]) + btc.varint(len(script)) + script)


def branch(a, b):
    lo, hi = (a, b) if a <= b else (b, a)
    return btc.tagged_hash("TapBranch", lo + hi)


def merkle(hashes, index):
    """Balanced root over 2^k leaf hashes and the sibling path of `index`,
    from the leaf up."""
    n = len(hashes)
    if n == 0 or n & (n - 1) or not 0 <= index < n:
        raise ValueError("need 2^k leaves and a valid index")
    level, path = list(hashes), []
    while len(level) > 1:
        path.append(level[index ^ 1])
        level = [branch(level[k], level[k + 1]) for k in range(0, len(level), 2)]
        index >>= 1
    return level[0], path


# ------------------------------------------------------------- address ---

def _fallback_xy(view, i):
    x = prf(view.chain, b"p2mr-x", u32(i))[:16]
    return x, F(x, view.fb_root)


def _tree(view, i, fb=None):
    """(option leaf scripts, option leaf hashes, fallback script, fallback hash,
    picks). `fb` replaces the default fallback leaf, the proof leaf."""
    _, picks, blinds, _, _, _ = view.parts(i)
    options = [option_script(view.pkseed(a), blinds[j], view.anchors[a])
               for j, a in enumerate(picks)]
    if fb is None:
        fb = fallback_script(*_fallback_xy(view, i))
    return options, [leaf_hash(s) for s in options], fb, leaf_hash(fb), picks


def root(view, i, fb=None):
    _, hashes, _, fb_hash, _ = _tree(view, i, fb)
    return branch(merkle(hashes, 0)[0], fb_hash)


def script_pubkey(view, i):
    return btc.script_pubkey(root(view, i))


def address(view, i, hrp="bcrt"):
    return btc.address(root(view, i), hrp)


# ---------------------------------------------------------- signatures ---

def signed_msg(leaf, msg):
    """Stand-in for the BIP 342 sighash, which commits to the leaf hash.
    `msg` is the caller's transaction digest."""
    return btc.tagged_hash(SIGNED_TAG, leaf + msg)


def _control(path):
    return bytes([CONTROL_BYTE]) + b"".join(path)


def _fallback_context(leaf, msg):
    return TAG + b"p2mr-fallback/" + leaf + msg


def spend(signer, i, msg, anchor=None, fb=None):
    """Fast path. Returns the witness stack [signature, script, control].
    Uses the signer's allocation rule and state (Signer._take)."""
    j, a = signer._take(i, anchor)
    options, hashes, _, fb_hash, _ = _tree(signer.view, i, fb)
    _, path = merkle(hashes, j)
    sig = signer._anchors[a].sign(signed_msg(hashes[j], msg))
    return [sig, options[j], _control(path + [fb_hash])]


def spend_fallback(signer, i, msg):
    """Stateless path. Returns [proof, script, control]."""
    if pool.zk is None:
        raise RuntimeError("run ./build.sh first")
    options, hashes, fb, fb_hash, _ = _tree(signer.view, i)
    x, y = _fallback_xy(signer.view, i)
    proof = pool.zk.prove([(x, y)], signer._authority,
                          _fallback_context(fb_hash, msg))
    return [proof, fb, _control([merkle(hashes, 0)[0]])]


# ------------------------------------------------------------- verifier ---

def verify(script_pubkey, msg, stack):
    """Public verifier. No view key. Template matcher, not an interpreter."""
    if len(script_pubkey) != 34 or script_pubkey[:2] != b"\x52\x20":
        return False
    if len(stack) != 3:
        return False
    sig, script, control = stack
    if (len(control) < 1 or control[0] != CONTROL_BYTE
            or (len(control) - 1) % 32 or (len(control) - 1) // 32 > MAX_PATH):
        return False
    leaf = leaf_hash(script)
    node = leaf
    for k in range(1, len(control), 32):
        node = branch(node, control[k:k + 32])
    if not hmac.compare_digest(node, script_pubkey[2:]):
        return False
    key = parse_key_script(script)
    if key is not None:
        _, pkseed, sl_root, sf_root = key
        signed = signed_msg(leaf, msg)
        if sig[:1] == pool.W256.kind:       # lab anchor, not a SHRINCS signature
            return pool.anchor_verify(sig, pkseed, sf_root, signed)
        # The draft's verifier, unchanged. A stateless signature (first byte
        # 0xFF) is checked against sl_root with sf_root prepended to the
        # message, a stateful one against sf_root.
        return ref.shrincs_verify(signed, sig, pool.CTX, pkseed + sl_root + sf_root)
    if len(script) == 34 and script[0] == 0x20 and script[-1] == OP_CHECKHDPROOF:
        if pool.zk is None:
            raise RuntimeError("run ./build.sh first")
        return pool.zk.verify([(script[1:17], script[17:33])], sig,
                              _fallback_context(leaf, msg))
    return False


def witness_size(stack):
    return len(btc.witness_bytes(stack))
