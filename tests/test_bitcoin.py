"""Tests for bitcoin.py. Vectors are from BIP350."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hdshrincs import bitcoin as btc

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


if __name__ == "__main__":
    unittest.main(verbosity=2)
