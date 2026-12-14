# HD-SHRINCS wallet specification

A watch-only wallet derives receiving addresses while the signer is offline.
The signer assigns a stateful key on the first fast spend from an address. Deriving an
address, monitoring it and receiving funds consume no one-time keys.

This document specifies the [hash-only wallet](../hdshrincs/hashonly.py)
with the draft SHRINCS parameters (`w = 16`). **Research only. Never fund
these outputs.** The Bitcoin rules below are proposals.

## Why derive addresses instead of sending a list?

A signer can generate a batch of independent SHRINCS addresses in advance.
For P2MR the watch-only wallet needs just the 32-byte root of each output
if the network and encoding are agreed. That is a good choice when the
number of addresses is predictable and the signer can replenish the list.

HD-SHRINCS makes a different trade-off. The signer exports a pool of public
roots once. The watch-only wallet can derive more addresses than there are
roots, without asking the signer for another batch. The pool limits how many
**distinct addresses can spend cheaply**.

For the [README wallet](../README.md#example-usage), the view key is 1,125 bytes.
Compare the data sent to the watch-only wallet, excluding shared parameters.

| Addresses to issue | List of P2MR roots | HD-SHRINCS view key |
|---:|---:|---:|
| 32 | 1,024 B | 1,125 B |
| 64 | 2,048 B | 1,125 B |
| 1,000 | 32,000 B | 1,125 B |

The view key takes fewer bytes starting at 36 roots. That comparison covers
initial transfer only. A plain SHRINCS first spend is an estimated 607 witness
bytes. HD-SHRINCS uses 753 bytes on the first fast spend and 5,886 on fallback.
Both designs put a 32-byte root in the output.

A list in batches of 64 needs 15 more signer contacts to issue 1,000 addresses
after the first batch. With no further contact, issuance stops at 64.
The view key needs no refill for issuance. To rescan, keep track of the indices
issued, including gaps. With a list, retain the corresponding roots or regenerate
them with the signer. With a view key, derive them again locally.

If only 20 of 1,000 issued addresses ever spend, the signer needs at most
20 anchor assignments. If all 1,000 spend, at least 936 distinct addresses
must use fallback with this pool. A list of 1,000 independent keys avoids
that competition. See [measurements and simulation](COSTS.md#how-often-does-the-fallback-matter).

## 1. Export a view key

| Parameter | Meaning | Example |
|---|---|---:|
| `N` | Stateful signing trees, called anchors | 64 |
| `K` | Distinct candidate anchors per address | 8 |
| `M` | Stateless fallback keys | 4 |
| `d` | Anchor depth, giving `d + 1` one-time signatures per anchor | 3 |

The signer generates the roots from a 32-byte seed and an account number.
For the lab encoding, `N` and `M` are positive 16-bit counts, `K` is a power
of two that fits in one byte and does not exceed `N`, and `1 <= d <= 252`.
Integers below are big-endian. Brackets denote a single byte.

```text
PRF(key, label, data) = HMAC-SHA256(key, "shrincs-hd-pool/lab-v1/" || label || "/" || data)
s = PRF(seed, "account", u32(account) || u32(N) || [K] || [d])
C = PRF(s, "chain", empty)
```

For anchor `a`, split `PRF(s, "anchor", u32(a))` into two 16-byte halves
for the secret seed and PRF key. Its public seed is
`PRF(C, "pkseed", u32(a))[:16]`. Compute its unbalanced stateful tree root
at depth `d` as in [Anchor](../hdshrincs/pool.py).

For stateless key `t`, take the first 16 bytes of each PRF output.
Use `s` with labels `sl-seed` and `sl-prf` for the two secrets, and `C`
with `slseed` for the public seed. Each uses `u32(t)` as data. Compute the
[stateless root](../hdshrincs/stateless.py) from the secret and public seeds.

Export the following bytes in index order. Keep the seed and signing state
with the signer. Anyone with the view key can track the account.

```text
[K] || C || u16(N) || u16(M) || N anchor roots || M stateless roots
```

Each root is 16 bytes. The view key takes `37 + 16(N + M)` bytes.

## 2. Derive an output

For address index `0 <= i < 2^32`, use the view key alone.

1. For successive counters starting at zero, read the first eight bytes of
   `PRF(C, "pick", u32(i) || u32(counter))` as an integer modulo `N`.
   Skip duplicates until there are `K` candidates. Keep their order.
2. Select fallback key `t` from the first eight bytes of
   `PRF(C, "slpick", u32(i))` modulo `M`. Modulo reduction is exactly
   uniform for power-of-two pool sizes.
3. For each candidate position `j`, take the first 16 bytes of
   `PRF(C, "blind", u32(i) || [j])`. For the fallback use
   `PRF(C, "slblind", u32(i))[:16]`. These values make the leaf commitments
   address-specific even when two addresses share a candidate.
4. Build one script per candidate and one for the fallback. Each uses the
   corresponding public seed and the following 69-byte template.

```text
<blind> OP_DROP <flag || pk_seed || sl_root || sf_root> OP_CHECKSIG
```

| Leaf | Stateless slot | Stateful slot |
|---|---|---|
| Candidate | 16 zero bytes | Anchor root |
| Fallback | Stateless root | 16 zero bytes |

Use the [BIP 341](https://bips.dev/341/) tagged hashes. Hash each script as
`TapLeaf(0xc2 || 0x45 || script)`. Combine adjacent candidate hashes into a
balanced tree. At each branch hash the lexicographically smaller child first.
Combine the candidate tree root with the fallback leaf using the same rule.
The [P2MR](https://bips.dev/360/) scriptPubKey is `0x52 0x20` followed by
that 32-byte root.

### Example with overlapping candidates

With the README seed, account zero and the parameters above, the watch-only
wallet derives these two outputs.

| Index | Anchor candidates in leaf order | Fallback key |
|---:|---|---:|
| 7 | 12, 48, 32, 37, 51, 43, 28, 18 | 2 |
| 14 | 32, 18, 12, 49, 16, 15, 62, 36 | 2 |

Suppose the first spend from index 7 claims anchor 12. Index 14 can still
use 32 or 18 if they are free. It cannot claim 12. Neither address changes.
If both addresses spend via fallback, both reveal key 2 and an observer
can link those spends.

## 3. Spend

Check that the derived scriptPubKey matches the output spent by the requested
transaction input. The wallet address index and transaction input index are
separate values.

- **First fast spend.** Under the store lock, choose uniformly among the
  address's unassigned candidates. Record the assignment and advance the
  leaf counter durably before signing. An uncertain write stops fast signing.
- **Later fast spends.** Use the same anchor and the next unused leaf. At
  depth three the four witnesses are 753, 769, 785 and 785 bytes for `K = 8`.
  Even an unbroadcast signature consumes a leaf.
- **Fallback.** Use the committed stateless key when all candidates are
  taken, the assigned anchor is exhausted or reliable signing state is
  missing. The caller requests this explicitly with `spend_stateless()`.

All signers using the same anchors must share one store. A file alone cannot
detect a restored older copy. See [signing state](LAB.md#91-signing-state)
and [recovery](RECOVERY.md). Changing `N` derives a different account.

## Signed message

The [CHECKSIGMUX proposal](https://github.com/pqc-workgroup/CHECKSIGMUX/blob/81bcdb2/leaf-version-0xc2.mediawiki)
requires an explicit hash type. The wallet defaults to `SIGHASH_ALL`.
Use the BIP 341 signature message `m = SigMsg(hash_type, 1)` and the
[BIP 342](https://bips.dev/342/) extension with the scheme flag as the key version.

```text
digest  = TapSighash(0x00 || m || leaf_hash || flag || 0xffffffff)
witness = [signature || hash_type, script, 0xc3 || sibling_hashes]
```

Sibling hashes run from the selected leaf to the root. A verifier checks the
spent output, reconstructs the root from the script and path, and verifies
the signature against the public key in the script. It needs no view key.
See the [prototype verifier](../hdshrincs/p2mr.py) and [proof scope](PROOFS.md).

## Deployment limits

Bitcoin would need P2MR and rules for checking SHRINCS signatures. The lab
uses a placeholder flag (`0x01`), signature cost and empty context. The
[SHRINCS draft](https://github.com/bitcoin/bips/pull/2407) verifier accepts
the candidate key layout, but the draft does not specify disabling the
stateless slot this way. The paper states the extra assumption explicitly.

[Issue #17](https://github.com/bhandras/hdshrincs/issues/17) tracks support for
these keys. The pinned verifier accepts both forms. The draft's key generator
produces both roots together. This wallet derives the components separately,
so a library that enforces the draft's key import rules may refuse them.

The [lab reference](LAB.md) covers the exact signature layouts, test vectors,
state file and other research formats.
