"""ctypes wrapper for zk/proof.c.

Statement: a list of public pairs (x_j, y_j). Witness: 16-byte authority a.
Relation:  R = f(INNER, a) and y_j = f(x_j, R) for every j,
           with f(k, v) = AES128_k(v) XOR v.
One proof covers all pairs. Its size is 3642 + 704 * len(pairs) bytes.
The Fiat-Shamir label binds the statement and a caller context, so a proof
is a signature of knowledge on that context. Experimental, not reviewed.
"""
import ctypes as c
import hashlib
import hmac
from pathlib import Path
import secrets

D = b"shrincs-hd-pool/lab-v1/vole-f5cd17b-em128s-v3/"
INNER = b"hd-lab/root/v1!\0"          # must equal inner_key in proof.c
MAX_PAIRS = 32                        # MAX_N in proof.c
LIB = c.CDLL(str(Path(__file__).resolve().parents[2] / ".deps/hidden.so"))
LIB.compress128.argtypes = [c.c_char_p, c.c_char_p, c.c_void_p]
LIB.compress128.restype = None
LIB.run_relation.argtypes = [c.c_size_t] + [c.c_char_p]*4 + [c.c_void_p, c.c_size_t]
LIB.run_relation.restype = c.c_size_t
LIB.tamper_survivors.argtypes = [c.c_size_t, c.c_char_p, c.c_char_p]
LIB.tamper_survivors.restype = c.c_long


def proof_size(pairs):
    return 3642 + 704 * pairs


def f(key, value):
    if len(key) != 16 or len(value) != 16:
        raise ValueError("two 16-byte blocks required")
    out = c.create_string_buffer(16)
    LIB.compress128(key, value, out)
    return out.raw


def _statement(pairs):
    if not 1 <= len(pairs) <= MAX_PAIRS or any(len(x) != 16 or len(y) != 16 for x, y in pairs):
        raise ValueError("bad statement")
    return b"".join(x + y for x, y in pairs)


def _label(statement, context):
    # The pair count is implied by the statement length, which is hashed
    # behind a fixed-length prefix D.
    return hashlib.sha256(D + len(statement).to_bytes(2, "big") + statement + context).digest()


def prove(pairs, authority, context):
    if len(authority) != 16:
        raise ValueError("bad authority")
    statement = _statement(pairs)
    label = _label(statement, context)
    coins = hmac.digest(authority, D + b"coins/" + label + secrets.token_bytes(32), "sha256")
    buf = c.create_string_buffer(65536)
    n = LIB.run_relation(len(pairs), statement, label, authority, coins, buf, len(buf))
    if n == 0:
        raise RuntimeError("proof failed")
    return buf.raw[:n]


def verify(pairs, proof, context):
    try:
        statement = _statement(pairs)
    except ValueError:
        return False
    if len(proof) != proof_size(len(pairs)):
        return False
    return bool(LIB.run_relation(len(pairs), statement, _label(statement, context), None, None,
                                 c.create_string_buffer(proof, len(proof)), len(proof)))


def tamper_survivors(pairs, authority):
    """Constraint-system test hook, see proof.c. 0 is the only good answer."""
    return LIB.tamper_survivors(len(pairs), _statement(pairs), authority)
