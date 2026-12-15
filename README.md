# HD-SHRINCS

HD-SHRINCS lets a watch-only wallet issue fresh Bitcoin addresses
while the signer stays offline. It uses [SHRINCS][shrincs], a
proposed hash-based signature scheme for Bitcoin.

With [BIP32](https://bips.dev/32/), the wallet can derive non-hardened
child public keys from an extended public key (xpub).
SHRINCS has no equivalent. The signer can generate a key pair for
each index from a single seed and reproduce it later, but the
watch-only wallet doesn't have that seed.

HD-SHRINCS leaves the choice of signing key open until the first
spend. The signer exports a **view key** for a fixed pool of public
keys. From that one view key the wallet can derive up to 2³²
addresses per account, each committing to several keys from the pool.

> **Research only. Never use real funds or wallet backups.** The
> prototype uses proposed Bitcoin rules and the SHRINCS reference
> code. It has had no independent human cryptographic review.

**[Read the illustrated explainer](docs/EXPLAINER.md)** ·
[Example usage](#example-usage) · [FAQ](#faq) ·
[Security](#security-and-formal-verification) ·
[Paper](paper/hdshrincs.pdf) · [Specification](docs/SPEC.md)

## How it works

In the [example below](#example-usage), the signer creates 64 small
trees of one-time signing keys, called **anchors**, and four stateless
fallback keys. Every anchor and every fallback key has its own public
seed (`pk_seed`). The view key holds each key's 16-byte root, a chain
code and the pool parameters, 1,125 bytes in all. It doesn't list the
public seeds: the wallet derives each one from the chain code and the
key's number.

For each address index, the watch-only wallet uses the chain code to
pick eight candidate anchors and one fallback key. Every address draws
on the same pool, so a key and its public seed appear in many
addresses. Two keys never share a seed. The wallet builds a
Pay to Merkle Root (P2MR) output with one script per choice. Each
script includes a 16-byte value specific to that address and script,
so a shared key looks different in each commitment.

The watch-only wallet issues addresses without the signer, so it
can't reserve anchors for them. Even after a payment arrives, no
anchor belongs to the address. The signer claims one of the
address's candidates the first time it signs for the address with
an anchor. Addresses that are never spent from use no anchor.

Take [addresses 7 and 14](docs/EXPLAINER.md#two-addresses-one-pool).
Both list anchor 12. When we first spend from address 7, the signer
chooses uniformly at random among its free candidates. Suppose it
picks 12. That anchor now belongs to address 7 for good. If we spend
from address 14 next, the signer still has seven choices.

On this **fast path**, the witness contains a signature, the chosen
script and a Merkle path showing that the script belongs to the
output. If all eight candidates are taken, the signer can use the
larger **stateless fallback** signature. That also works if the
signer loses its record of which one-time keys it used.

## Why not send addresses in advance?

If a batch of addresses lasts until the next signing session, use a
list. The signer can send another batch whenever it signs, and each
address costs less to spend from.

HD-SHRINCS makes sense when the wallet issues many addresses
between signing sessions but spends from few of them. Preparing
1,000 independent SHRINCS keys means computing 1,000 stateless roots.
The view key above lets the wallet issue 1,000 addresses with just
four stateless roots and 64 anchors.

If we spend from only 20 of those addresses, we'll use at most
20 anchors. Spend from all 1,000 and at least 936 will need the
fallback. Each fallback takes 5,886 witness bytes, and anyone can
link spends that reveal the same fallback key.

## Example usage

Run this example from the repository root with Python 3.12. It uses
only the standard library, a public test seed and synthetic
transactions. Allow about 20 seconds for the reference implementation
to generate the keys and sign.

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

The signer keeps a small record: for each anchor in use, the address
it belongs to and its next one-time key. It saves the record before
signing with an anchor. Here the record lives in memory and disappears
when the program exits. To keep it across runs, pass
`store=state.FileStore(path)` and set `create=True` only when
creating a new wallet.

**Never restore a used wallet seed with `create=True`.** That starts
the counters over and can cause the signer to reuse a one-time key.
If the record is gone, use `restored=True` as in the second spend.
The [restore example](examples/07_bip39_restore.py) shows what can
go wrong.

To see which fallback spends an observer can link, run the full
example.

```sh
python3 examples/06_hash_only.py
```

## Performance and trade-offs

The first fast spend costs **146 witness bytes** more than spending
from a single SHRINCS key in the same output format. Four hashes in
the Merkle path account for 128 bytes. The other 18 pay for the
address-specific value and the script instructions that carry it.

| Spend | Serialized witness | Per input |
|---|---:|---:|
| Taproot key spend, for comparison | 66 B | 57.50 vB |
| Plain SHRINCS on P2MR, estimated | 607 B | 192.75 vB |
| HD-SHRINCS, first fast spend | 753 B | 229.25 vB |
| HD-SHRINCS, hash-only fallback | 5,886 B | 1,512.50 vB |

With eight candidates per address, each extra anchor adds 16 bytes
to the view key and nothing to the witness. For `N` anchors and `M`
fallback keys, the view key takes `37 + 16(N + M)` bytes: 37 bytes of
chain code and parameters, then one 16-byte root per key.

The [measurements](docs/COSTS.md) cover whole transactions, fee
bumps and how often the wallet needs the fallback.

## FAQ

### Is this a drop-in replacement for a BIP32 xpub?

No. With BIP32 you can derive a child xpub and hand it to someone
who needs to watch just that branch. An HD-SHRINCS view key covers
one account and draws on the same pool for every address.

### Why not keep a Schnorr xpub and add one post-quantum backup key?

A Schnorr path keeps spends small. But as long as either key can
spend the coins, anyone who breaks Schnorr can bypass the backup.
Using the same backup key across addresses also links the spends
that reveal it.

### What can an observer link?

Anyone with the view key can track the whole account. Other
observers see only the keys the signer reveals on-chain. An unspent
output shows a single 32-byte root. A spend reveals the one script it
uses, including that key's public seed and root. The other scripts
stay hidden behind hashes.

Take addresses 7 and 14 again. They share three candidates, yet
on the fast path each reveals a different anchor. An anchor serves
only one address, so its public seed shows up in that address's
spends alone. Both addresses also use fallback key 2. If both fall
back, anyone can see key 2's seed and root in both witnesses.
Amounts, timing and transaction history can also link payments.

### What happens when the pool runs out?

The wallet can keep issuing addresses. When none of an address's
candidates are free, `spend()` raises `LookupError` and the caller
can use `spend_stateless()`.

You can't add anchors to an existing pool because the signer uses
the pool size `N` to derive the keys. Increasing it gives you a new
account with a new view key. Existing addresses keep their original
candidates.

### Can I bump the fee?

Yes. In the example, each anchor has four one-time keys at depth
three. The original signature uses the first key, leaving three for
replacements or later spends from the same address. After that,
you'll need the fallback.

### Can I recover from BIP39 words?

With the original wallet parameters and any passphrase you used,
the words let you reconstruct the keys and addresses. To find out
whether anyone paid address 7, you still have to scan the blockchain
for its output script. The prototype derives those scripts but leaves
scanning to the wallet.

A scan can miss a signature. If you signed a fee bump and never
broadcast it, you used a one-time key without leaving any trace on
the blockchain. That's why a signer [restored without its signing
record](docs/RECOVERY.md) must use the fallback.

### Could this run on Bitcoin today?

No. The examples assume [P2MR](https://bips.dev/360/) and
[CHECKSIGMUX][mux], which would raise the [520-byte limit][limit]
on stack elements to 6,000 bytes for these scripts. That's enough
for a stateless SHRINCS signature.

Bitcoin would also need an active scheme flag for SHRINCS. The
CHECKSIGMUX draft hasn't assigned any flags yet, so the prototype
uses placeholders. Under the draft rules, any non-empty signature
passes for an undefined flag. **Anyone could spend those outputs.**

### Does HD-SHRINCS need its own soft fork?

If Bitcoin activates P2MR and SHRINCS, the remaining question is
whether the SHRINCS rules allow a public key with a zero stateless
root. If they do, HD-SHRINCS needs no further consensus change.
The wallet handles address derivation and anchor selection, and a
node verifies just the script path the signer used.

The [reference verifier][reference] accepts a zero stateless root,
but the draft leaves this use unspecified. Its key generator creates
both roots together. HD-SHRINCS generates them separately, so a
library that enforces the draft's signing rules may reject these keys.

### Why does the paper say 679 bytes?

The paper measures the first fast witness in a native research format,
before Bitcoin framing. Encoding the spend in a P2MR script tree and
including the framing brings it to 753 bytes. The
[design guide](docs/DESIGN.md) compares the formats.

## Security and formal verification

The [paper](paper/hdshrincs.pdf) asks two questions about a single
wallet. Could someone with the view key forge a spend? Without that
key, could an observer link spends beyond what the shared fallback
keys and the signer's choice of anchors already reveal?

For hash-only P2MR, the analysis covers classical and quantum
adversaries. [Lean](lean/README.md) checks parts of the argument,
including Merkle binding and the verifier cases. The probability
bounds and the adaptive privacy argument remain on paper.
[Proof coverage](docs/PROOFS.md) lists the assumptions and open
questions for each variant.

## Further reading

- [HD-SHRINCS explained](docs/EXPLAINER.md) walks through two
  addresses with diagrams.
- [Wallet specification](docs/SPEC.md) gives the derivation, signing
  and verification rules.
- [Recovery](docs/RECOVERY.md) includes a backup checklist.
- [Run the examples](docs/RUN.md) lists the Python commands.
- [Lab reference](docs/LAB.md) covers experimental formats and byte
  layouts. The [research notes](docs/research/NOTES.md) trace earlier
  designs and reviews.
- [SHRINCS draft BIP](https://github.com/bitcoin/bips/pull/2407)
  includes the [specification][shrincs], [reference code][reference]
  and [state guide][state] at `7bfbd44`. The authors staged the text
  at [SHRINCS/shrincs-bip](https://github.com/SHRINCS/shrincs-bip).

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
[mux]: https://github.com/pqc-workgroup/CHECKSIGMUX
[reference]: https://github.com/bitcoin/bips/blob/7bfbd44/bip-XXXX/impl/shrincs.py
[state]: https://github.com/bitcoin/bips/blob/7bfbd44/bip-XXXX/docs/state.md
[limit]: https://bips.dev/342/
