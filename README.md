# HD-SHRINCS

**BIP32-style watch-only address derivation for hash-based signatures.**

A signer with a wallet seed can generate a [SHRINCS][shrincs] key
pair for each index and reproduce it later. A watch-only wallet needs
to issue fresh addresses without access to that seed or the signer.

With [BIP32](https://bips.dev/32/), an extended public key (xpub) lets
the wallet derive non-hardened child public keys. SHRINCS has no
equivalent operation. HD-SHRINCS gives the wallet a **view key** for
deriving addresses from a fixed pool of public keys.

The view key covers up to 2³² addresses per account. Issuing an
address consumes no one-time keys. The signer reserves a key on the
first fast spend from that address.

The first fast spend adds **146 witness bytes** over a single SHRINCS key in the same
output format. A larger stateless signature lets the wallet spend after it exhausts
the available keys or loses its signing state.

> **Research only. Never use real funds or wallet backups.** The prototype uses hypothetical Bitcoin
> rules. The anchor and stateless signatures are the SHRINCS draft's, made with its reference code.
> It has had no independent human cryptographic review.

[Explainer](docs/EXPLAINER.md) · [Example usage](#example-usage) ·
[FAQ](#faq) · [Security](#security-and-formal-verification) ·
[Paper](paper/hdshrincs.pdf) · [Specification](docs/SPEC.md)

## How it works

Each receiving address commits to a Pay to Merkle Root (P2MR) script tree.

1. **View key.** The signer creates `N` small trees of one-time signing keys, called
   *anchors*, and `M` stateless fallback keys. It exports their public roots, a chain
   code and the pool parameters.
2. **Address derivation.** For each index, the view key determines `K` distinct candidate
   anchors and one fallback key. A 16-byte value derived for each leaf makes its
   commitment specific to that address. The wallet commits to all the leaves in one output.
3. **Fast spend.** The signer selects an unassigned candidate uniformly at random and
   reserves it for that address. The witness includes the signature, the selected key's
   script and a Merkle path to the output root.
4. **Fallback.** If the address has no available candidate, or the signer has lost
   its state, the signer can use the stateless key committed to by that address.

With `N = 64` and `K = 8`, at most 64 distinct addresses can use the fast path.
An address may need the fallback sooner if other addresses have already claimed
all eight of its candidates.

## Why not send addresses in advance?

A signer can send more addresses whenever it signs. If a batch lasts until
the next signing session, use a list. Independent keys cost less to spend.

HD-SHRINCS fits a wallet that issues many addresses between signer contacts
and spends from few of them. For 1,000 independent keys, the signer generates
1,000 stateless roots. The example wallet generates four, plus 64 stateful
anchors. Its 1,125-byte view key lets the wallet derive all 1,000 addresses
without a refill.

If only 20 addresses ever spend, the signer needs at most 20 anchors. If all
1,000 spend, at least 936 must use the 5,886-byte fallback. Spends that use
the same fallback key are linkable.

The [wallet specification](docs/SPEC.md) shows how two addresses can share
candidates and still spend with different keys.

## Example usage

Run this Python 3.12 example from the repository root. It uses only the standard
library, a public test seed and synthetic transactions. It takes about 20 seconds:
the stateless keys and signature use the SHRINCS reference code, which is slow in Python.

```python
from hashlib import sha256
from hdshrincs import bitcoin as btc, hashonly as hd, p2mr

# Initialize the signer and export the view key. create=True starts a new wallet.
seed = sha256(b"public demo seed").digest()
params = dict(n=64, k=8, depth=3, m=4)
signer = hd.Signer(seed, create=True, **params)
view_key = signer.view.encode()

# Derive an address and its output script using only the view key.
view = hd.View.decode(view_key)
index = 7
address = view.address(index)
output = view.script_pubkey(index)
print(address)

# A synthetic transaction whose input 0 spends 100,000 sat from an output.
def payment(output):
    tx = btc.Tx(2, [btc.TxIn(sha256(output).digest(), 0)],
                [btc.TxOut(99_000, b"\x51\x20" + bytes(32))])
    return btc.TxContext(tx, 0, (btc.TxOut(100_000, output),))

# Sign and verify a fast spend.
txc = payment(output)
witness = signer.spend(index, txc)
assert hd.verify(output, txc, witness)
print(p2mr.witness_size(witness))  # 753

# Restore without signing state and spend a different output.
restored = hd.Signer(seed, restored=True, **params)
index = 9
output = view.script_pubkey(index)
txc = payment(output)
witness = restored.spend_stateless(index, txc)
assert hd.verify(output, txc, witness)
print(p2mr.witness_size(witness))  # 5886
```

The signer records each one-time key before it signs. With `create=True` and no store, as here,
the record lives in memory. A wallet passes `store=state.FileStore(path)` and sets `create=True`
only on its first run. Without its record a signer has only the fallback, and recreating one from
the seed with `create=True` risks reusing one-time keys. The
[restore example](examples/07_bip39_restore.py) shows why this matters.

Run the full example to see which fallback spends a chain observer can link.

```sh
python3 examples/06_hash_only.py
```

## Performance and trade-offs

The encoded view key takes `37 + 16(N + M)` bytes, or **1,125 bytes** in this example.
With `K` fixed, each additional anchor costs 16 bytes in the view key and leaves
the fast witness size unchanged.

| Spend | Serialized witness | Per input |
|---|---:|---:|
| Taproot key spend, for comparison | 66 B | 57.50 vB |
| Plain SHRINCS on P2MR, estimated | 607 B | 192.75 vB |
| HD-SHRINCS, first fast spend | 753 B | 229.25 vB |
| HD-SHRINCS, hash-only fallback | 5,886 B | 1,512.50 vB |

The extra **146 bytes** over plain SHRINCS pay for four 32-byte hashes and 18 bytes
of script that hide the key behind a per-address random value.
[Measurements](docs/COSTS.md) cover whole transactions, fee bumps and fallback rates.

## FAQ

### Is this a drop-in replacement for a BIP32 xpub?

No. A BIP32 xpub supports recursive public derivation. An HD-SHRINCS view key
derives addresses by combining precomputed commitments. Its size grows with the
number of distinct addresses that can use the fast path.

### Why not keep a Schnorr xpub and add one post-quantum backup key?

A Schnorr path keeps spends small, but anyone who can break Schnorr can bypass
the backup while that path remains valid. Spending through a shared backup key
also links those spends. HD-SHRINCS uses a distinct hash-based anchor for each
address that takes the fast path.

### What can an observer link?

The view-key holder can track the entire account. For other observers, fast spends
from distinct addresses reveal different anchors. Two hash-only fallback spends
that use the same stateless key reveal that link. The example uses four such keys.
Amounts, timing and transaction history can still link payments.

### What happens when the pool runs out?

Address derivation continues. If no candidate is free, `spend()` raises `LookupError`.
The caller can use `spend_stateless()`. A pool cannot be extended. Changing
`N` creates a new account with a new view key. Existing addresses keep their
original candidates.

### Can I bump the fee?

Yes. With the example's depth of three, an address gets four fast signatures,
including the original spend. They use different one-time keys under the same anchor.
Further signatures require the fallback.

### Can I recover from BIP39 words?

With the original wallet parameters and any passphrase, the words
let the signer recreate the keys and addresses. To find payments, a
wallet must still scan the blockchain for matching outputs. The
prototype derives the output scripts but has no blockchain scanner.

The words cannot tell the signer which one-time keys it has used.
A signer restored without that record must use the fallback.
See [Recovery](docs/RECOVERY.md).

### Could this run on Bitcoin today?

No. The examples use synthetic transactions. Bitcoin would need [P2MR](https://bips.dev/360/)
and a SHRINCS scheme flag for [CHECKSIGMUX](https://github.com/pqc-workgroup/CHECKSIGMUX),
whose leaves allow stack elements of up to 6,000 bytes instead of the
[520-byte limit](https://bips.dev/342/). CHECKSIGMUX assigns no scheme flags yet, so the
prototype's flags are placeholders. As drafted, CHECKSIGMUX accepts any non-empty signature for
a key with an undefined flag, so until a SHRINCS flag is active these leaves would be
anyone-can-spend.

### Does HD-SHRINCS need its own soft fork?

No extra consensus rule is needed if P2MR and SHRINCS are active and the
scheme accepts a key with a zero stateless root. The wallet handles derivation
and allocation. Nodes verify one script path. The pinned verifier accepts it,
but the draft does not specify this use. Its key generator produces both
roots together. This wallet generates them separately, so a library that
enforces the draft's signing rules may reject the keys.

### Why does the paper say 679 bytes?

The native research format in the paper has a 679-byte first fast witness
before Bitcoin framing. This guide uses a P2MR script tree, which takes 753 bytes
including framing. The [design guide](docs/DESIGN.md) compares the formats.

## Security and formal verification

The [paper](paper/hdshrincs.pdf) analyzes two properties for a single wallet.
Can a view-key holder forge a spend? Can an observer without the view key link
spends beyond what shared fallback keys and the allocation policy reveal?

For hash-only P2MR, the paper considers classical and quantum adversaries.
[Lean](lean/README.md) checks parts of the argument, including Merkle binding and
the verifier cases. The probability bounds and the adaptive privacy argument
remain on paper. [Proof coverage](docs/PROOFS.md) lists the assumptions and open
questions for each variant.

## Further reading

- [HD-SHRINCS explained](docs/EXPLAINER.md) introduces SHRINCS and the wallet with diagrams.
- [Wallet specification](docs/SPEC.md) covers address derivation, signing and verification.
- [Recovery](docs/RECOVERY.md) explains which state the seed can recover.
- [Run the examples](docs/RUN.md) gives the commands for the Python prototype.
- [Lab reference](docs/LAB.md) covers byte layouts and experimental formats.
  [Research notes](docs/research/NOTES.md) record earlier designs and review history.
- The [SHRINCS draft BIP](https://github.com/bitcoin/bips/pull/2407), as submitted to bitcoin/bips,
  at head `7bfbd44`: specification `bip-XXXX.md`, reference code `bip-XXXX/impl/shrincs.py`, state
  guide `bip-XXXX/docs/state.md`. The text was staged at [SHRINCS/shrincs-bip](https://github.com/SHRINCS/shrincs-bip).

## License

HD-SHRINCS is available under the [MIT License](LICENSE).

The [SHRINCS reference implementation](hdshrincs/vendor/shrincs.py)
is an unmodified copy from [the draft BIP][shrincs] at `7bfbd44`.
It retains its upstream license (`CC0-1.0 OR MIT`).

The optional [lab build](docs/RUN.md#optional-proof-engine) downloads
[libtalos_voleith][vole] and links it into `.deps/hidden.so`. Review
its `AGPL-3.0-only` terms before redistributing that library.

[vole]: https://github.com/TalosLogic/libtalos_voleith/blob/f5cd17b2832d88313b80931714bf90f5dd6c372b/LICENSE
[shrincs]: https://github.com/bitcoin/bips/blob/7bfbd44/bip-XXXX.md
