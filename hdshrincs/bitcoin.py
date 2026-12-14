"""Minimal Bitcoin plumbing for the HD-SHRINCS lab. Stdlib only.

HYPOTHETICAL OUTPUT TYPE. Witness version 2 with the meaning used here
(`OP_2 PUSH32 <dest>`, where dest is a 32-byte HD-SHRINCS destination) does
not exist in Bitcoin. It is a lab stand-in for "a new output type that
commits to a 32-byte destination". Addresses default to the regtest HRP
("bcrt") so they cannot be mistaken for mainnet addresses.

Witness convention: the whole scheme witness (fast or fallback) is ONE
witness stack item.
"""
from dataclasses import dataclass, field
import hashlib

# --------------------------------------------------------------- bech32m ---

CHARSET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
BECH32M_CONST = 0x2bc830a3


def _polymod(values):
    gen = (0x3b6a57b2, 0x26508e6d, 0x1ea119fa, 0x3d4233dd, 0x2a1462b3)
    chk = 1
    for v in values:
        top = chk >> 25
        chk = (chk & 0x1ffffff) << 5 ^ v
        for i in range(5):
            chk ^= gen[i] if (top >> i) & 1 else 0
    return chk


def _hrp_expand(hrp):
    return [ord(c) >> 5 for c in hrp] + [0] + [ord(c) & 31 for c in hrp]


def bech32m_encode(hrp, data):
    """data is a list of 5-bit values."""
    values = _hrp_expand(hrp) + list(data)
    mod = _polymod(values + [0] * 6) ^ BECH32M_CONST
    check = [(mod >> 5 * (5 - i)) & 31 for i in range(6)]
    return hrp + "1" + "".join(CHARSET[d] for d in list(data) + check)


def bech32m_decode(s):
    """Return (hrp, 5-bit data without checksum) or (None, None)."""
    if any(ord(c) < 33 or ord(c) > 126 for c in s):
        return None, None
    if s.lower() != s and s.upper() != s:
        return None, None
    s = s.lower()
    pos = s.rfind("1")
    if pos < 1 or pos + 7 > len(s) or len(s) > 90:
        return None, None
    if any(c not in CHARSET for c in s[pos + 1:]):
        return None, None
    data = [CHARSET.find(c) for c in s[pos + 1:]]
    hrp = s[:pos]
    if _polymod(_hrp_expand(hrp) + data) != BECH32M_CONST:
        return None, None
    return hrp, data[:-6]


def convertbits(data, frombits, tobits, pad=True):
    acc, bits, out = 0, 0, []
    maxv = (1 << tobits) - 1
    for v in data:
        if v < 0 or v >> frombits:
            return None
        acc = (acc << frombits) | v
        bits += frombits
        while bits >= tobits:
            bits -= tobits
            out.append((acc >> bits) & maxv)
    if pad:
        if bits:
            out.append((acc << (tobits - bits)) & maxv)
    elif bits >= frombits or (acc << (tobits - bits)) & maxv:
        return None
    return out


def segwit_encode(hrp, version, program):
    """Encode a witness program as a bech32m address (BIP350)."""
    if not 0 <= version <= 16:
        raise ValueError("bad witness version")
    if not 2 <= len(program) <= 40:
        raise ValueError("bad program length")
    return bech32m_encode(hrp, [version] + convertbits(program, 8, 5))


def segwit_decode(hrp, addr):
    """Return (version, program) or (None, None).

    Only bech32m is accepted, so version 0 addresses are rejected here.
    That is enough for this lab, which never uses version 0.
    """
    got, data = bech32m_decode(addr)
    if got != hrp or not data:
        return None, None
    prog = convertbits(data[1:], 5, 8, False)
    if prog is None or not 2 <= len(prog) <= 40 or data[0] > 16 or data[0] == 0:
        return None, None
    return data[0], bytes(prog)


# ----------------------------------------------------- hypothetical output ---

def script_pubkey(dest):
    """OP_2 PUSH32 <dest>. Hypothetical, see the module docstring."""
    if len(dest) != 32:
        raise ValueError("dest must be 32 bytes")
    return b"\x52\x20" + dest


def address(dest, hrp="bcrt"):
    """Witness version 2 bech32m address for a 32-byte destination."""
    return segwit_encode(hrp, 2, dest)


# ----------------------------------------------------------- transactions ---

def varint(n):
    if n < 0xfd:
        return bytes([n])
    if n <= 0xffff:
        return b"\xfd" + n.to_bytes(2, "little")
    if n <= 0xffffffff:
        return b"\xfe" + n.to_bytes(4, "little")
    return b"\xff" + n.to_bytes(8, "little")


def dsha(b):
    return hashlib.sha256(hashlib.sha256(b).digest()).digest()


def tagged_hash(tag, data):
    t = hashlib.sha256(tag.encode()).digest()
    return hashlib.sha256(t + t + data).digest()


@dataclass
class TxIn:
    txid: bytes          # 32 bytes, internal byte order
    vout: int
    sequence: int = 0xfffffffd   # signals RBF

    def serialize(self):
        return (self.txid + self.vout.to_bytes(4, "little") + b"\x00" +
                self.sequence.to_bytes(4, "little"))


@dataclass
class TxOut:
    value: int           # sats
    script_pubkey: bytes

    def serialize(self):
        return (self.value.to_bytes(8, "little") +
                varint(len(self.script_pubkey)) + self.script_pubkey)


def witness_bytes(items):
    """Serialized witness stack for one input."""
    return varint(len(items)) + b"".join(varint(len(x)) + x for x in items)


@dataclass
class Tx:
    version: int
    inputs: list
    outputs: list
    locktime: int = 0
    witnesses: list = field(default_factory=list)   # one list of items per input

    def serialize(self, with_witness=True):
        wit = with_witness and any(self.witnesses)
        out = self.version.to_bytes(4, "little")
        if wit:
            out += b"\x00\x01"
        out += varint(len(self.inputs)) + b"".join(i.serialize() for i in self.inputs)
        out += varint(len(self.outputs)) + b"".join(o.serialize() for o in self.outputs)
        if wit:
            stacks = list(self.witnesses) + [[]] * (len(self.inputs) - len(self.witnesses))
            out += b"".join(witness_bytes(s) for s in stacks)
        return out + self.locktime.to_bytes(4, "little")

    def txid(self):
        """Internal byte order. Reverse for the usual hex display."""
        return dsha(self.serialize(with_witness=False))

    def wtxid(self):
        return dsha(self.serialize(with_witness=True))

    def weight(self):
        base = len(self.serialize(with_witness=False))
        return 3 * base + len(self.serialize(with_witness=True))

    def vsize(self):
        return -(-self.weight() // 4)


def sighash(tx, index, spent_outputs):
    """Lab sighash for the native format, modelled on BIP341 SIGHASH_DEFAULT.
    Lab construction, not a consensus proposal. It commits to everything
    BIP341 default commits to except the annex and tapscript fields, which do
    not exist here. P2MR spends use tapscript_sighash below.

    spent_outputs: one TxOut per input, the outputs being spent.
    """
    if len(spent_outputs) != len(tx.inputs):
        raise ValueError("need one spent output per input")
    sha = lambda b: hashlib.sha256(b).digest()
    data = (tx.version.to_bytes(4, "little") +
            tx.locktime.to_bytes(4, "little") +
            sha(b"".join(i.txid + i.vout.to_bytes(4, "little") for i in tx.inputs)) +
            sha(b"".join(o.value.to_bytes(8, "little") for o in spent_outputs)) +
            sha(b"".join(varint(len(o.script_pubkey)) + o.script_pubkey
                         for o in spent_outputs)) +
            sha(b"".join(i.sequence.to_bytes(4, "little") for i in tx.inputs)) +
            sha(b"".join(o.serialize() for o in tx.outputs)) +
            index.to_bytes(4, "little"))
    return tagged_hash("HdShrincs/sighash/lab-v0", data)


# ---------------------------------------- BIP 341 / 342 signature message ---

SIGHASH_DEFAULT, SIGHASH_ALL, SIGHASH_NONE, SIGHASH_SINGLE = 0x00, 0x01, 0x02, 0x03
SIGHASH_ANYONECANPAY = 0x80
HASH_TYPES = (0x00, 0x01, 0x02, 0x03, 0x81, 0x82, 0x83)


@dataclass(frozen=True)
class TxContext:
    """What a BIP 341 signature commits to: the spending transaction, the
    index of the input being signed, and the output each input spends."""
    tx: Tx
    index: int
    spent: tuple

    def __post_init__(self):
        if len(self.spent) != len(self.tx.inputs) or not 0 <= self.index < len(self.tx.inputs):
            raise ValueError("need one spent output per input and a valid index")


def sig_msg(txc, hash_type, ext_flag, annex=None):
    """BIP 341 SigMsg(hash_type, ext_flag), without the epoch byte. Raises
    ValueError for an unknown hash_type and for SIGHASH_SINGLE without an
    output at the input's index."""
    if hash_type not in HASH_TYPES:
        raise ValueError("unknown hash_type")
    sha = lambda b: hashlib.sha256(b).digest()
    tx, index = txc.tx, txc.index
    base, anyone = hash_type & 3, hash_type & SIGHASH_ANYONECANPAY
    out = bytes([hash_type]) + tx.version.to_bytes(4, "little") + tx.locktime.to_bytes(4, "little")
    if not anyone:
        out += sha(b"".join(i.txid + i.vout.to_bytes(4, "little") for i in tx.inputs))
        out += sha(b"".join(o.value.to_bytes(8, "little") for o in txc.spent))
        out += sha(b"".join(varint(len(o.script_pubkey)) + o.script_pubkey for o in txc.spent))
        out += sha(b"".join(i.sequence.to_bytes(4, "little") for i in tx.inputs))
    if base not in (SIGHASH_NONE, SIGHASH_SINGLE):
        out += sha(b"".join(o.serialize() for o in tx.outputs))
    out += bytes([2 * ext_flag + (annex is not None)])
    if anyone:
        i, o = tx.inputs[index], txc.spent[index]
        out += (i.txid + i.vout.to_bytes(4, "little") + o.serialize()
                + i.sequence.to_bytes(4, "little"))
    else:
        out += index.to_bytes(4, "little")
    if annex is not None:
        out += sha(varint(len(annex)) + annex)
    if base == SIGHASH_SINGLE:
        if index >= len(tx.outputs):
            raise ValueError("SIGHASH_SINGLE without a matching output")
        out += sha(tx.outputs[index].serialize())
    return out


def tapscript_sighash(txc, hash_type, leaf_hash, key_version=0, codesep_pos=0xffffffff):
    """BIP 342 message for a script-path signature: SigMsg with ext_flag = 1,
    then the tapleaf hash, key_version and codesep_pos."""
    ext = leaf_hash + bytes([key_version]) + codesep_pos.to_bytes(4, "little")
    return tagged_hash("TapSighash", b"\x00" + sig_msg(txc, hash_type, 1) + ext)


# ------------------------------------------------------ input size helpers ---

# outpoint 36 + empty scriptSig length 1 + sequence 4, all non-witness bytes
INPUT_BASE_BYTES = len(TxIn(bytes(32), 0).serialize())

SCHNORR_SIG = 64
SHRINCS_SIG, SHRINCS_PK = 548, 48     # first stateful spend of plain SHRINCS


def input_weight(items):
    """Weight of one input whose witness stack is `items` (byte strings)."""
    return 4 * INPUT_BASE_BYTES + len(witness_bytes(items))


def input_vbytes(items):
    return input_weight(items) / 4


def p2tr_key_input_weight():
    return input_weight([bytes(SCHNORR_SIG)])


def shrincs_plain_input_weight():
    return input_weight([bytes(SHRINCS_SIG), bytes(SHRINCS_PK)])


def scheme_input_weight(witness):
    """This scheme: the whole witness is one stack item."""
    return input_weight([witness])
