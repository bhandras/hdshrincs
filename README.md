# HD-SHRINCS

**Watch-only wallets for hash-based Bitcoin signatures.**

A shop can issue a fresh address for every invoice while its signing device stays offline.
[BIP32](https://bips.dev/32/) gives wallets this feature through an extended public key (xpub).
HD-SHRINCS explores how to offer it with [SHRINCS](https://github.com/SHRINCS/shrincs-bip),
a proposed hash-based signature scheme for Bitcoin.

> **Research only. Never use real funds or wallet backups.** The prototype uses simplified
> signatures and hypothetical Bitcoin rules. It has had no independent human cryptographic review.

[Try it](#try-it) · [FAQ](#faq) · [Proof coverage](docs/PROOFS.md) · [Paper](paper/hdshrincs.pdf) · [Specification](docs/SPEC.md)

## How it works

The trick is to wait until **spending** to assign a signing key. Issuing an invoice costs
nothing from the wallet's supply of fast spends. A shop can abandon thousands of unpaid
invoices without using a single signing key.

1. **Set up.** The signer prepares a pool of small signing trees called *anchors*. It gives
   the server a view key containing their public roots and the information needed for recovery spends.
2. **Receive.** For each invoice, the server derives an address that commits to eight candidate
   anchors and a fallback key. The server can recognize payments but has no signing keys.
3. **Spend.** The signer picks an available candidate and reserves it for that address.
   The spend reveals the chosen key and a Merkle path showing it was one of the options.
4. **Fall back.** If all eight candidates belong to other addresses, or the signer lost its
   record of used keys, it can still spend with a larger stateless signature.

For example, a view key with 64 anchors can derive **2³² addresses** in one account.
At most **64 distinct addresses** can use the fast path. Some may need the fallback sooner
because their candidates overlap. The signer must remember which keys it used.

## Try it

Run from the repository root with Python 3.12. This example uses only the standard library.
It models a payment locally using the **hash-only** variant of Pay to Merkle Root (P2MR).

```sh
python3 examples/06_hash_only.py
```

The example verifies a fast spend, simulates losing the signing device, then shows which
recovery spends a chain observer can link. Here is the same API with a smaller walkthrough.
Paste it into Python from the repository root.

```python
from hashlib import sha256
from hdshrincs import hashonly as hd, p2mr

# Offline wallet. Only the encoded view key goes to the shop.
seed = sha256(b"public demo seed").digest()
wallet = hd.Signer(seed, n=64, k=8, depth=3, m=4)
view_key = wallet.view.encode()

# Shop server. Issue invoice 7 without contacting the wallet.
shop = hd.View.decode(view_key)
print(shop.address(7))
output = shop.script_pubkey(7)

# Offline wallet. Use a synthetic transaction digest for this demo.
digest = sha256(b"spend invoice 7").digest()
witness = wallet.spend(7, digest)
assert hd.verify(output, digest, witness)
print(p2mr.witness_size(witness))  # 751

# After losing signing state, spend a different coin using the fallback.
restored = hd.Signer(seed, n=64, k=8, depth=3, m=4, restored=True)
digest = sha256(b"spend invoice 9").digest()
witness = restored.spend_stateless(9, digest)
assert hd.verify(shop.script_pubkey(9), digest, witness)
print(p2mr.witness_size(witness))  # 5884
```

The signer stores its state in memory. Recreating it from the same seed without
`restored=True` risks signing twice with a one-time key. The [restore example](examples/07_bip39_restore.py)
shows why this matters.

## What does it cost?

The example exports **1,125 bytes** once. Each additional anchor adds 16 bytes to the
view key. Increasing the pool size leaves the fast witness the same size.

| Spend | Serialized witness | Per input |
|---|---:|---:|
| Taproot key spend, for comparison | 66 B | 57.50 vB |
| Plain SHRINCS on P2MR, estimated | 605 B | 192.25 vB |
| HD-SHRINCS, first fast spend | 751 B | 228.75 vB |
| HD-SHRINCS, hash-only fallback | 5,884 B | 1,512.00 vB |

The extra **146 bytes** over plain SHRINCS pay for four 32-byte hashes and 18 bytes
of script that hide the key behind a per-address random value.
[Measurements](docs/COSTS.md) cover whole transactions, fee bumps and other variants.

## FAQ

### Is this a drop-in replacement for a BIP32 xpub?

No. Both let a server derive addresses without the signer. Here the server builds a
spending policy from precomputed keys. It cannot derive an unlimited tree of fresh
signing keys. The view key grows with the fast-spend budget.

### Why not keep a Schnorr xpub and add one post-quantum backup key?

That keeps everyday spends small. But as long as Schnorr alone can authorize a spend,
anyone who can break Schnorr can bypass the backup. If the wallet moves to the backup
path, every spend reveals the same key and links those payments. HD-SHRINCS lets the
shop keep issuing addresses while the signer uses distinct hash-based keys for fast spends.

### What can an observer link?

The view-key holder can track the entire account. For other observers, fast spends
from distinct addresses reveal different anchors. Two hash-only fallback spends
that use the same stateless key reveal that link. The example uses four such keys.
Amounts, timing and transaction history can still link payments.

### What happens when the pool runs out?

Receiving continues. If no candidate is free, `spend()` raises `LookupError`.
The caller can use `spend_stateless()`. Pool top-ups are still a design question.

### Can I bump the fee?

Yes. With the example's depth of three, an address gets four fast signatures,
including the original spend. They use different one-time keys under the same anchor.
Further signatures require the fallback.

### Can I recover from BIP39 words?

Keep the original parameters and any passphrase with the backup. Together they
reproduce the addresses, but the words do not record which one-time keys were used.
A restored signer must use the fallback. See [Recovery](docs/RECOVERY.md).

### Could this run on Bitcoin today?

No. The examples use synthetic transactions. Bitcoin would need [P2MR](https://bips.dev/360/),
a SHRINCS verification opcode and a way to handle signatures larger than the
[520-byte limit per stack element](https://bips.dev/342/).

### Does HD-SHRINCS need its own soft fork?

No extra fork is needed for hash-only derivation once Bitcoin supports SHRINCS
spends on P2MR. The wallet chooses the candidate keys and nodes verify a script path.
The optional zero-knowledge fallback would need an extra opcode to check the proof.

### Why does the paper say 663 bytes?

The paper starts with a native research format. Its first fast witness is 663 bytes
before Bitcoin framing. This guide uses a P2MR script tree, which takes 751 bytes
including framing. The [design guide](docs/DESIGN.md) compares all three variants.

## Explore the research

- [Design](docs/DESIGN.md) explains how the wallet selects anchors and how the optional
  zero-knowledge proof changes recovery privacy.
- [Proof coverage](docs/PROOFS.md) separates the security arguments in the [paper](paper/hdshrincs.pdf) from the [Lean results](lean/README.md) and open questions.
- [Run the experiments](docs/RUN.md) lists all seven examples, the tests and the optional proof build.
- [Specification](docs/SPEC.md) gives the byte layouts. [Research notes](docs/research/NOTES.md)
  record earlier designs and review history.

## License

No license has been chosen. The optional proof build fetches libtalos_voleith (AGPL-3.0-only).
