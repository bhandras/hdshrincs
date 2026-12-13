"""ctypes wrapper for zk/proof.c, direct mode only (h=0, one input).

Statement: public (x, y). Witness: 16-byte authority a.
Relation:  R = f(INNER, a) and y = f(x, R), with f(k, v) = AES128_k(v) XOR v.
The Fiat-Shamir label binds the statement and a caller context, so a proof
is a signature of knowledge on that context. Experimental, not reviewed.
"""
import ctypes as c
import hashlib
import hmac
from pathlib import Path
import secrets

D = b"shrincs-hd-pool/lab-v0/vole-f5cd17b-em128s-v3/"
INNER = b"hd-lab/root/v1!\0"          # must equal inner_key in proof.c
LIB = c.CDLL(str(Path(__file__).resolve().parents[2] / ".deps/hidden.so"))
LIB.compress128.argtypes = [c.c_char_p, c.c_char_p, c.c_void_p]
LIB.compress128.restype = None
LIB.run_relation.argtypes = [c.c_size_t]*2 + [c.c_char_p]*4 + [c.c_void_p, c.c_size_t]
LIB.run_relation.restype = c.c_size_t


def f(key, value):
    if len(key) != 16 or len(value) != 16:
        raise ValueError("two 16-byte blocks required")
    out = c.create_string_buffer(16)
    LIB.compress128(key, value, out)
    return out.raw


def _label(x, y, context):
    if len(x) != 16 or len(y) != 16:
        raise ValueError("bad statement")
    return hashlib.sha256(D + x + y + context).digest()


def prove(x, y, authority, context):
    if len(authority) != 16:
        raise ValueError("bad authority")
    label = _label(x, y, context)
    coins = hmac.digest(authority, D + b"coins/" + label + secrets.token_bytes(32), "sha256")
    buf = c.create_string_buffer(65536)
    n = LIB.run_relation(0, 1, x + y, label, authority, coins, buf, len(buf))
    if n == 0:
        raise RuntimeError("proof failed")
    return buf.raw[:n]


def verify(x, y, proof, context):
    if not 0 < len(proof) <= 65536:
        return False
    return bool(LIB.run_relation(0, 1, x + y, _label(x, y, context), None, None,
                                 c.create_string_buffer(proof, len(proof)), len(proof)))
