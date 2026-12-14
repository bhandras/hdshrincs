"""P2MR (BIP 360) encoding of an HD-SHRINCS address. Research model only.

Key leaves use CHECKSIGMUX (pqc-workgroup/CHECKSIGMUX, commit 81bcdb2):
leaf version 0xC2, where OP_CHECKSIG picks the signature scheme from a flag
byte in front of the key. HYPOTHETICAL FLAGS: CHECKSIGMUX assigns no scheme
flags yet, so `FLAG_SHRINCS` (0x01) and `FLAG_W256` (0xFE, the lab anchor
scheme, not SHRINCS) are placeholders that a scheme BIP and an activation
would have to define. (A companion draft in the same CHECKSIGMUX commit
proposes 0x02 for BIP 340 Schnorr.) Under CHECKSIGMUX a key with an undefined
flag succeeds unconditionally on any non-empty signature: until a SHRINCS
flag is defined and active, these leaves would be anyone-can-spend. Never
fund them. The proof leaf keeps leaf version 0xC0 with
`OP_CHECKHDPROOF` (0xBC), a HYPOTHETICAL opcode in a BIP 342 OP_SUCCESS slot.
Nothing here is a consensus proposal.

This is a template matcher, not a script interpreter. `verify` accepts
exactly two leaf script shapes and rejects every other script.

Rules follow BIP 360 draft v0.13.0:
- Output: witness version 2, program = Merkle root, scriptPubKey 0x52 0x20 <root>.
- Leaf hash:   tagged_hash("TapLeaf", leaf_version || varint(len) || script).
- Branch hash: tagged_hash("TapBranch", min(a, b) || max(a, b)).
- Script-path witness: script inputs, leaf script, control block.
  Control block: leaf_version | 1 (0xC3 for a key leaf, 0xC1 for the proof
  leaf), then 32 bytes per path element, leaf to root. No internal key.

Tree for address i: branch(options_root, fallback_leaf). Option leaves sit at
depth 1 + log2(K), the fallback leaf at depth 1.

Option leaf:   <blind> OP_DROP <flag || pk_seed || zeros(16) || anchor_root> OP_CHECKSIG
  69 bytes, leaf version 0xC2. The 48 bytes after the flag have the layout of a
  SHRINCS key pk_seed || sl_root || sf_root. The anchor root is in the
  stateful-root slot. The stateless-root slot is the constant zeros(16). The
  SHRINCS draft describes disabling only the stateful part this way (sf_root =
  zeros(16)). A zero stateless root is an HD-SHRINCS extension: the draft's
  verifier accepts it, but the draft's text does not cover it, and the key is
  not shrincs_keygen output. Each component has its own key generation here.
  The blind is a per-address nonce that hides the leaf. It is pushed and
  dropped, so it is in the leaf hash and nowhere else. The blind must not sit
  in a root slot: the verifier accepts any signature whose recomputed root
  equals the slot, and many leaves share a seed, so a view-key holder would
  search against all their blinds at once.
Fallback leaf: 0x20 || x || y || OP_CHECKHDPROOF, leaf version 0xC0.

A key-leaf signature is signature_data || hash_type. hash_type is a BIP 341
value other than SIGHASH_DEFAULT. The signed message is the BIP 341/342
signature message with ext_flag = 1 and key_version = flag. Under
FLAG_SHRINCS, signature_data is a SHRINCS signature and is checked by the
draft's shrincs_verify for the 48-byte key: a stateful one against the
stateful-root slot, a stateless one against the stateless-root slot.
`hashonly.py` uses that for a fallback leaf that needs no second opcode.
"""
import hmac

from . import bitcoin as btc
from . import pool
from .pool import F, TAG, prf, u32
from .vendor import shrincs as ref

TAPSCRIPT_LEAF = 0xC0           # BIP 342, the proof leaf
MUX_LEAF = 0xC2                 # CHECKSIGMUX, the key leaves
FLAG_SHRINCS = 0x01             # HYPOTHETICAL: no CHECKSIGMUX flag is assigned yet
FLAG_W256 = 0xFE                # HYPOTHETICAL, the lab W256 anchor scheme
FLAGS = (FLAG_SHRINCS, FLAG_W256)
OP_CHECKSIG = 0xAC
OP_CHECKHDPROOF = 0xBC
OP_DROP = 0x75
DISABLED = bytes(16)            # constant for an unused root slot
KEY_SCRIPT_BYTES = 69
MAX_PATH = 128
MAX_ELEMENT = 6000              # CHECKSIGMUX stack element limit
SIGOPS_COST = 50                # HYPOTHETICAL: a scheme BIP must set the cost. 50 is BIP 342's.


# ------------------------------------------------------------ scripts ---

def key_script(blind, pkseed, sl_root, sf_root, flag=FLAG_SHRINCS):
    """<blind> OP_DROP <flag || pk_seed || sl_root || sf_root> OP_CHECKSIG."""
    if any(len(v) != 16 for v in (blind, pkseed, sl_root, sf_root)) or flag not in FLAGS:
        raise ValueError("16-byte fields and a known flag required")
    return (b"\x10" + blind + bytes([OP_DROP]) + b"\x31" + bytes([flag]) + pkseed + sl_root
            + sf_root + bytes([OP_CHECKSIG]))


def parse_key_script(script):
    """(blind, pk_seed, sl_root, sf_root, flag), or None for any other script.
    Only the two flags above are accepted. Under CHECKSIGMUX an undefined
    flag succeeds unconditionally; this matcher rejects it instead."""
    if (len(script) != KEY_SCRIPT_BYTES or script[0] != 0x10 or script[17] != OP_DROP
            or script[18] != 0x31 or script[19] not in FLAGS or script[-1] != OP_CHECKSIG):
        return None
    return script[1:17], script[20:36], script[36:52], script[52:68], script[19]


def option_script(pkseed, blind, root, flag=FLAG_SHRINCS):
    """Stateful key only: the stateless-root slot is the constant."""
    return key_script(blind, pkseed, DISABLED, root, flag)


def fallback_script(x, y):
    if len(x) != 16 or len(y) != 16:
        raise ValueError("16-byte fields required")
    return b"\x20" + x + y + bytes([OP_CHECKHDPROOF])


def flag_of(view):
    """The scheme flag of a view's option leaves."""
    return FLAG_W256 if view.wots is pool.W256 else FLAG_SHRINCS


# -------------------------------------------------------------- hashing ---

def leaf_version(script):
    """0xC2 for a key leaf, 0xC0 for anything else."""
    return MUX_LEAF if parse_key_script(script) is not None else TAPSCRIPT_LEAF


def leaf_hash(script, version=TAPSCRIPT_LEAF):
    return btc.tagged_hash(
        "TapLeaf", bytes([version]) + btc.varint(len(script)) + script)


def script_leaf_hash(script):
    return leaf_hash(script, leaf_version(script))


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
    picks, blinds = view.options(i)
    flag = flag_of(view)
    options = [option_script(view.pkseed(a), blinds[j], view.anchors[a], flag)
               for j, a in enumerate(picks)]
    if fb is None:
        fb = fallback_script(*_fallback_xy(view, i))
    return (options, [leaf_hash(s, MUX_LEAF) for s in options], fb, script_leaf_hash(fb),
            picks)


def root(view, i, fb=None):
    _, hashes, _, fb_hash, _ = _tree(view, i, fb)
    return branch(merkle(hashes, 0)[0], fb_hash)


def script_pubkey(view, i):
    return btc.script_pubkey(root(view, i))


def address(view, i, hrp="bcrt"):
    return btc.address(root(view, i), hrp)


# ---------------------------------------------------------- signatures ---

def key_sighash(txc, leaf, flag, hash_type):
    """The CHECKSIGMUX message for a key leaf: the BIP 341/342 signature
    message with ext_flag = 1 and key_version = flag. SIGHASH_DEFAULT is not
    allowed."""
    if hash_type == btc.SIGHASH_DEFAULT:
        raise ValueError("CHECKSIGMUX requires an explicit hash_type")
    return btc.tapscript_sighash(txc, hash_type, leaf, key_version=flag)


def _control(version, path):
    return bytes([version | 1]) + b"".join(path)


def _fallback_context(leaf, txc):
    # The proof leaf is a 0xC0 tapscript: BIP 342 message, SIGHASH_DEFAULT,
    # key_version 0. It commits to the leaf hash and the whole transaction.
    return TAG + b"p2mr-fallback/" + leaf + btc.tapscript_sighash(txc, btc.SIGHASH_DEFAULT, leaf)


def _checked_option_root(txc, hashes, fb_hash):
    """Match the full address tree to the input before reserving a leaf or signing."""
    option_root = merkle(hashes, 0)[0]
    expected = btc.script_pubkey(branch(option_root, fb_hash))
    if txc.spent[txc.index].script_pubkey != expected:
        raise ValueError("address does not match the spent output")
    return option_root


def spend(signer, i, txc, anchor=None, fb=None, hash_type=btc.SIGHASH_ALL):
    """Fast path. Returns the witness stack [signature, script, control] for
    input txc.index of txc.tx. Uses the signer's allocation rule and records
    the leaf before signing (Signer._sign_fast)."""
    if hash_type not in btc.HASH_TYPES or hash_type == btc.SIGHASH_DEFAULT:
        raise ValueError("CHECKSIGMUX requires an explicit, valid hash_type")
    btc.sig_msg(txc, hash_type, 1)          # fail before taking an anchor
    options, hashes, _, fb_hash, _ = _tree(signer.view, i, fb)
    _checked_option_root(txc, hashes, fb_hash)
    flag = flag_of(signer.view)
    j, _, sig = signer._sign_fast(i, anchor,
                                  lambda j: key_sighash(txc, hashes[j], flag, hash_type))
    _, path = merkle(hashes, j)
    return [sig + bytes([hash_type]), options[j], _control(MUX_LEAF, path + [fb_hash])]


def spend_fallback(signer, i, txc):
    """Stateless path. Returns [proof, script, control]."""
    zk = pool.proof_engine()
    if zk is None:
        raise RuntimeError("run ./build.sh first")
    _, hashes, fb, fb_hash, _ = _tree(signer.view, i)
    option_root = _checked_option_root(txc, hashes, fb_hash)
    x, y = _fallback_xy(signer.view, i)
    proof = zk.prove([(x, y)], signer._authority, _fallback_context(fb_hash, txc))
    return [proof, fb, _control(TAPSCRIPT_LEAF, [option_root])]


# ------------------------------------------------------------- verifier ---

def sigops_budget(stack):
    """CHECKSIGMUX keeps BIP 342's budget: 50 plus the serialized witness size."""
    return 50 + witness_size(stack)


def verify(script_pubkey, txc, stack, sigops_cost=SIGOPS_COST, *, allow_proof=True):
    """Public verifier for input txc.index of txc.tx. No view key. Template
    matcher, not an interpreter. `sigops_cost` is what a scheme BIP would
    charge for one signature check; none defines it yet."""
    if len(script_pubkey) != 34 or script_pubkey[:2] != b"\x52\x20":
        return False
    if len(stack) != 3 or txc.spent[txc.index].script_pubkey != script_pubkey:
        return False
    sig, script, control = stack
    if (len(control) < 1 or not control[0] & 1 or (len(control) - 1) % 32
            or (len(control) - 1) // 32 > MAX_PATH):
        return False
    version = control[0] & 0xFE
    leaf = leaf_hash(script, version)
    node = leaf
    for k in range(1, len(control), 32):
        node = branch(node, control[k:k + 32])
    if not hmac.compare_digest(node, script_pubkey[2:]):
        return False
    key = parse_key_script(script)
    if key is not None and version == MUX_LEAF:
        if not sig or len(sig) > MAX_ELEMENT:
            return False            # an empty signature leaves false on the stack
        _, pkseed, sl_root, sf_root, flag = key
        data, hash_type = sig[:-1], sig[-1]
        if hash_type not in btc.HASH_TYPES or hash_type == btc.SIGHASH_DEFAULT:
            return False
        try:
            signed = key_sighash(txc, leaf, flag, hash_type)
        except ValueError:          # SIGHASH_SINGLE without a matching output
            return False
        if flag == FLAG_SHRINCS:
            # The draft's verifier, unchanged. A stateless signature (first
            # byte 0xFF) is checked against sl_root with sf_root prepended to
            # the message, a stateful one against sf_root.
            ok = ref.shrincs_verify(signed, data, pool.CTX, pkseed + sl_root + sf_root)
        else:                       # FLAG_W256, the lab anchor scheme
            got = pool.anchor_root_from_sig(data, pkseed, signed)
            ok = got is not None and hmac.compare_digest(got, sf_root)
        # CHECKSIGMUX charges the cost after verification, before the result.
        return ok and sigops_budget(stack) >= sigops_cost
    if (allow_proof and version == TAPSCRIPT_LEAF and len(script) == 34
            and script[0] == 0x20 and script[-1] == OP_CHECKHDPROOF):
        zk = pool.proof_engine()
        if zk is None:
            raise RuntimeError("run ./build.sh first")
        return zk.verify([(script[1:17], script[17:33])], sig,
                         _fallback_context(leaf, txc))
    return False


def witness_size(stack):
    return len(btc.witness_bytes(stack))
