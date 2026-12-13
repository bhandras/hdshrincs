"""BIP39 words to an HD-SHRINCS wallet seed. Hashes only, no elliptic curve.

    words --PBKDF2-HMAC-SHA512, 2048 rounds--> 64-byte BIP39 seed
          --HMAC-SHA512(key "HD-SHRINCS seed")[:32]--> 32-byte wallet seed

The first step is BIP39 itself, so any BIP39 backup works. The second step has
its own key. BIP32 uses the key "Bitcoin seed" at the same place, so a BIP32
wallet and this wallet made from the same words share no key material that one
could compute from the other.

The checksum in the last word is not checked here. That needs the 2048-word
list, which this prototype does not ship. A real wallet must check it.
"""
import hashlib
import hmac
import unicodedata

SEED_KEY = b"HD-SHRINCS seed"


def _nfkd(s):
    return unicodedata.normalize("NFKD", s)


def bip39_seed(words, passphrase=""):
    """The 64-byte BIP39 seed of a mnemonic sentence and optional passphrase."""
    sentence = " ".join(_nfkd(words).split())
    if not sentence:
        raise ValueError("empty mnemonic")
    salt = "mnemonic" + _nfkd(passphrase)
    return hashlib.pbkdf2_hmac("sha512", sentence.encode(), salt.encode(), 2048, 64)


def wallet_seed(seed64):
    """The 32-byte seed for pool.Signer or hashonly.Signer."""
    if len(seed64) != 64:
        raise ValueError("a BIP39 seed is 64 bytes")
    return hmac.digest(SEED_KEY, seed64, "sha512")[:32]


def seed_from_words(words, passphrase=""):
    return wallet_seed(bip39_seed(words, passphrase))
