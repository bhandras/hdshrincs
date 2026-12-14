"""The vendored SHRINCS reference code is the file from bitcoin/bips#2407."""
import hashlib
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hdshrincs.vendor import shrincs

SHA256 = "37fd6d8a771bafaf73ab1baf4524ca7d17f482d6e8128be27427c14701e13020"


class VendorTest(unittest.TestCase):
    def test_file_is_pinned(self):
        with open(shrincs.__file__, "rb") as f:
            self.assertEqual(hashlib.sha256(f.read()).hexdigest(), SHA256)

    def test_stateful_round_trip(self):
        sk, pk = shrincs.shrincs_keygen(bytes(range(48)), bytes([0, 3]))
        sig = shrincs.shrincs_sign(b"msg", b"", sk, 0, None)
        self.assertEqual(len(sig), 548)
        self.assertTrue(shrincs.shrincs_verify(b"msg", sig, b"", pk))
        self.assertFalse(shrincs.shrincs_verify(b"msh", sig, b"", pk))


if __name__ == "__main__":
    unittest.main()
