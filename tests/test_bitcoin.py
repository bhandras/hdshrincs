"""Tests for bitcoin.py. Vectors are from BIP350 and BIP341."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hdshrincs import bitcoin as btc

# BIP 341 wallet test vectors (bip-0341/wallet-test-vectors.json), keyPathSpending[0].
BIP341_TX = (
    "02000000097de20cbff686da83a54981d2b9bab3586f4ca7e48f57f5b55963115f3b334e9c01000000000000"
    "0000d7b7cab57b1393ace2d064f4d4a2cb8af6def61273e127517d44759b6dafdd990000000000fffffffff8"
    "e1f583384333689228c5d28eac13366be082dc57441760d957275419a418420000000000fffffffff0689180"
    "aa63b30cb162a73c6d2a38b7eeda2a83ece74310fda0843ad604853b0100000000feffffffaa5202bdf6d8cc"
    "d2ee0f0202afbbb7461d9264a25e5bfd3c5a52ee1239e0ba6c0000000000feffffff956149bdc66faa968eb2"
    "be2d2faa29718acbfe3941215893a2a3446d32acd050000000000000000000e664b9773b88c09c32cb70a2a3"
    "e4da0ced63b7ba3b22f848531bbb1d5d5f4c94010000000000000000e9aa6b8e6c9de67619e6a3924ae25696"
    "bb7b694bb677a632a74ef7eadfd4eabf0000000000ffffffffa778eb6a263dc090464cd125c466b5a9966772"
    "0b1c110468831d058aa1b82af10100000000ffffffff0200ca9a3b000000001976a91406afd46bcdfd22ef94"
    "ac122aa11f241244a37ecc88ac807840cb0000000020ac9a87f5594be208f8532db38cff670c450ed2fea8fc"
    "defcc9a663f78bab962b0065cd1d"
)
BIP341_UTXOS = [
    (420000000, "512053a1f6e454df1aa2776a2814a721372d6258050de330b3c6d10ee8f4e0dda343"),
    (462000000, "5120147c9c57132f6e7ecddba9800bb0c4449251c92a1e60371ee77557b6620f3ea3"),
    (294000000, "76a914751e76e8199196d454941c45d1b3a323f1433bd688ac"),
    (504000000, "5120e4d810fd50586274face62b8a807eb9719cef49c04177cc6b76a9a4251d5450e"),
    (630000000, "512091b64d5324723a985170e4dc5a0f84c041804f2cd12660fa5dec09fc21783605"),
    (378000000, "00147dd65592d0ab2fe0d0257d571abf032cd9db93dc"),
    (672000000, "512075169f4001aa68f15bbed28b218df1d0a62cbbcf1188c6665110c293c907b831"),
    (546000000, "5120712447206d7a5238acc7ff53fbe94a3b64539ad291c7cdbc490b7577e4b17df5"),
    (588000000, "512077e30a5522dd9f894c3f8b8bd4c4b2cf82ca7da8a3ea6a239655c39c050ab220"),
]
BIP341_SIGHASHES = [     # input index, hash_type, sigHash
    (0, 0x03, "2514a6272f85cfa0f45eb907fcb0d121b808ed37c6ea160a5a9046ed5526d555"),
    (1, 0x83, "325a644af47e8a5a2591cda0ab0723978537318f10e6a63d4eed783b96a71a4d"),
    (3, 0x01, "bf013ea93474aa67815b1b6cc441d23b64fa310911d991e713cd34c7f5d46669"),
    (4, 0x00, "4f900a0bae3f1446fd48490c2958b5a023228f01661cda3496a11da502a7f7ef"),
    (6, 0x02, "15f25c298eb5cdc7eb1d638dd2d45c97c4c59dcaec6679cfc16ad84f30876b85"),
    (7, 0x82, "cd292de50313804dabe4685e83f923d2969577191a3e1d2882220dca88cbeb10"),
    (8, 0x81, "cccb739eca6c13a8a89e6e5cd317ffe55669bbda23f2fd37b0f18755e008edd2"),
]


def parse_tx(raw):
    """A non-witness transaction, for the vectors."""
    pos = 0

    def take(n):
        nonlocal pos
        pos += n
        return raw[pos - n:pos]

    def varint():
        first = take(1)[0]
        return first if first < 0xfd else int.from_bytes(take({0xfd: 2, 0xfe: 4, 0xff: 8}[first]), "little")

    version = int.from_bytes(take(4), "little")
    inputs = []
    for _ in range(varint()):
        txid, vout = take(32), int.from_bytes(take(4), "little")
        take(varint())
        inputs.append(btc.TxIn(txid, vout, int.from_bytes(take(4), "little")))
    outputs = []
    for _ in range(varint()):
        value = int.from_bytes(take(8), "little")
        outputs.append(btc.TxOut(value, take(varint())))
    return btc.Tx(version, inputs, outputs, int.from_bytes(take(4), "little"))


V1_ADDR = "bc1p0xlxvlhemja6c4dqv22uapctqupfhlxm9h8z3k2e72q4k9hcz7vqzk5jj0"
V1_PROG = bytes.fromhex(
    "79be667ef9dcbbac55a06295ce870b07029bfcdb2dce28d959f2815b16f81798")


class Bech32m(unittest.TestCase):
    def test_valid_vectors(self):
        vectors = [
            (V1_ADDR, "bc", 1, V1_PROG),
            ("tb1pqqqqp399et2xygdj5xreqhjjvcmzhxw4aywxecjdzew6hylgvsesf3hn0c",
             "tb", 1, bytes.fromhex(
                 "000000c4a5cad46221b2a187905e5266362b99d5e91c6ce24d165dab93e86433")),
            ("bc1sw50qgdz25j", "bc", 16, bytes.fromhex("751e")),
        ]
        for addr, hrp, ver, prog in vectors:
            self.assertEqual(btc.segwit_decode(hrp, addr), (ver, prog), addr)
            self.assertEqual(btc.segwit_encode(hrp, ver, prog), addr)

    def test_invalid(self):
        bad = [
            # checksum computed over the wrong data
            "bc1p0xlxvlhemja6c4dqv22uapctqupfhlxm9h8z3k2e72q4k9hcz7vqh2y7hd",
            # one character changed
            V1_ADDR[:-1] + "1",
            # wrong hrp for decode
            "tb1pqqqqp399et2xygdj5xreqhjjvcmzhxw4aywxecjdzew6hylgvsesf3hn0c",
            # mixed case
            V1_ADDR[:10].upper() + V1_ADDR[10:],
        ]
        for addr in bad:
            self.assertEqual(btc.segwit_decode("bc", addr), (None, None), addr)

    def test_v2_round_trip(self):
        dest = bytes(range(32))
        addr = btc.address(dest)
        self.assertTrue(addr.startswith("bcrt1z"))
        self.assertEqual(btc.segwit_decode("bcrt", addr), (2, dest))
        self.assertEqual(btc.script_pubkey(dest), b"\x52\x20" + dest)
        self.assertNotEqual(btc.address(dest, "bc"), addr)


class Transactions(unittest.TestCase):
    def test_varint(self):
        self.assertEqual(btc.varint(0xfc), b"\xfc")
        self.assertEqual(btc.varint(0xfd), b"\xfd\xfd\x00")
        self.assertEqual(btc.varint(0x10000), b"\xfe\x00\x00\x01\x00")

    def test_p2tr_key_spend_weight(self):
        spk = b"\x51\x20" + bytes(32)
        tx = btc.Tx(2, [btc.TxIn(bytes(32), 0)], [btc.TxOut(1000, spk)], 0,
                    [[bytes(64)]])
        self.assertEqual(tx.weight(), 444)
        self.assertEqual(tx.vsize(), 111)
        self.assertNotEqual(tx.txid(), tx.wtxid())

    def test_no_witness_means_equal_ids(self):
        tx = btc.Tx(2, [btc.TxIn(bytes(32), 0)], [btc.TxOut(1, b"\x51")])
        self.assertEqual(tx.txid(), tx.wtxid())

    def test_input_weights(self):
        self.assertEqual(btc.p2tr_key_input_weight(), 230)
        self.assertEqual(btc.shrincs_plain_input_weight(), 4 * 41 + 1 + 3 + 548 + 1 + 48)
        self.assertEqual(btc.scheme_input_weight(bytes(663)), 4 * 41 + 1 + 3 + 663)

    def test_sighash_commits_to_outputs_and_amounts(self):
        spent = [btc.TxOut(5000, btc.script_pubkey(bytes(32)))]
        def tx(v):
            return btc.Tx(2, [btc.TxIn(bytes(32), 0)], [btc.TxOut(v, b"\x51")])
        a = btc.sighash(tx(4000), 0, spent)
        self.assertEqual(len(a), 32)
        self.assertNotEqual(a, btc.sighash(tx(3900), 0, spent))
        self.assertNotEqual(a, btc.sighash(tx(4000), 0, [btc.TxOut(5001, spent[0].script_pubkey)]))
        self.assertEqual(a, btc.sighash(tx(4000), 0, spent))


class Bip341Message(unittest.TestCase):
    """SigMsg against the BIP 341 vectors: every hash type, ext_flag 0."""
    def setUp(self):
        self.tx = parse_tx(bytes.fromhex("".join(BIP341_TX)))
        self.spent = tuple(btc.TxOut(a, bytes.fromhex(s)) for a, s in BIP341_UTXOS)

    def test_vectors(self):
        self.assertEqual(self.tx.serialize(), bytes.fromhex("".join(BIP341_TX)))
        for index, hash_type, want in BIP341_SIGHASHES:
            txc = btc.TxContext(self.tx, index, self.spent)
            got = btc.tagged_hash("TapSighash", b"\x00" + btc.sig_msg(txc, hash_type, 0))
            self.assertEqual(got.hex(), want, (index, hash_type))

    def test_tapscript_extension(self):
        txc = btc.TxContext(self.tx, 3, self.spent)
        leaf = bytes(range(32))
        msg = b"\x00" + btc.sig_msg(txc, 1, 1) + leaf + b"\x01" + b"\xff" * 4
        self.assertEqual(btc.tapscript_sighash(txc, 1, leaf, key_version=1),
                         btc.tagged_hash("TapSighash", msg))
        self.assertEqual(btc.sig_msg(txc, 1, 1)[-5], 2)          # spend_type: ext_flag 1
        self.assertNotEqual(btc.tapscript_sighash(txc, 1, leaf, key_version=0),
                            btc.tapscript_sighash(txc, 1, leaf, key_version=1))

    def test_invalid(self):
        with self.assertRaises(ValueError):
            btc.sig_msg(btc.TxContext(self.tx, 0, self.spent), 0x04, 1)
        with self.assertRaises(ValueError):          # SIGHASH_SINGLE beyond the outputs
            btc.sig_msg(btc.TxContext(self.tx, 3, self.spent), btc.SIGHASH_SINGLE, 1)
        with self.assertRaises(ValueError):
            btc.TxContext(self.tx, 0, self.spent[:-1])


if __name__ == "__main__":
    unittest.main(verbosity=2)
