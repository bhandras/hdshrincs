# HD-SHRINCS wallet specification

A watch-only wallet can derive addresses, watch them and receive
payments while the signer stays offline. None of those operations
uses a one-time key. The signer assigns an anchor to an address
when it first signs a fast spend from that address.

This specification covers the
[hash-only wallet](../hdshrincs/hashonly.py)
with the draft SHRINCS parameters (`w = 16`). **Research only.
Never fund these outputs.** The Bitcoin rules below are proposals.

## Why derive addresses instead of sending a list?

If a batch of addresses lasts until the next signing session, a list
is simpler and costs less to spend from. If it runs out, the wallet
needs the signer to issue another address. It can still receive
payments at the old ones.

Consider a wallet that needs 1,000 addresses before the signer comes
back online. With independent SHRINCS keys the signer has to generate
1,000 stateless roots. The [README wallet](../README.md#example-usage)
uses four stateless roots and 64 anchors to cover the same range.

Both wallets put a 32-byte root in each output. If they agree on the
network and encoding, the signer can send just the roots for a list.
Here's how much data each wallet needs from the signer.

| Addresses to issue | List of P2MR roots | HD-SHRINCS view key |
|---:|---:|---:|
| 32 | 1,024 B | 1,125 B |
| 64 | 2,048 B | 1,125 B |
| 1,000 | 32,000 B | 1,125 B |

At 36 addresses the view key is already smaller. Sending 64 roots
at a time takes 15 refills to reach 1,000, though some refills may
coincide with signing sessions.

The cost on-chain depends on how many distinct addresses the wallet
spends from. If it spends from 20, it needs at most 20 anchors.
If it spends from all 1,000, at least 936 must use the fallback.
Those spends reveal which addresses share a fallback key.

The [first witness](COSTS.md#how-often-does-the-fallback-matter)
takes an estimated 607 bytes for an independent key, 753 bytes on
the fast path and 5,886 bytes on fallback.

For rescans, keep the range of issued indices, including gaps. A
wallet with a list also needs the roots or access to the signer to
regenerate them. With a view key it can derive them locally.

## 1. Export a view key

| Parameter | Meaning | Example |
|---|---|---:|
| `N` | Stateful signing trees, called anchors | 64 |
| `K` | Distinct candidate anchors per address | 8 |
| `M` | Stateless fallback keys | 4 |
| `d` | Anchor depth, giving `d + 1` one-time signatures per anchor | 3 |

Start with a 32-byte seed and an account number. In the lab
encoding, `N` and `M` are positive 16-bit counts. Choose a power of
two for `K` that fits in one byte and is at most `N`. The depth
must satisfy `1 <= d <= 252`.

Encode integers in big-endian order. Brackets denote a single byte.

```text
PRF(key, label, data) = HMAC-SHA256(key, "shrincs-hd-pool/lab-v1/" || label || "/" || data)
s = PRF(seed, "account", u32(account) || u32(N) || [K] || [d])
C = PRF(s, "chain", empty)
```

For each anchor `a`, split `PRF(s, "anchor", u32(a))` in half.
The first 16 bytes give the secret seed and the last 16 give the
PRF key. Derive the public seed as `PRF(C, "pkseed", u32(a))[:16]`.
Use these values to compute the root of the unbalanced stateful tree
at depth `d`, as in [Anchor](../hdshrincs/pool.py).

For each stateless key `t`, use `u32(t)` as the data in three PRF
calls. Take the first 16 bytes of each result.

| Value | PRF key | Label |
|---|---|---|
| Secret seed | `s` | `sl-seed` |
| Secret PRF key | `s` | `sl-prf` |
| Public seed | `C` | `slseed` |

Compute the [stateless root](../hdshrincs/stateless.py) from the
secret and public seeds. Keep the secrets and signing state on the
signer. Export the roots in index order using the layout below.
Anyone who receives this view key can track the account.

```text
[K] || C || u16(N) || u16(M) || N anchor roots || M stateless roots
```

Each root is 16 bytes. The view key takes `37 + 16(N + M)` bytes.
It carries no public seeds. Each key has its own, and anyone with `C`
derives it as above. Addresses share keys, so every address that picks
a key carries that key's seed.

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
4. Build one script per candidate and one for the fallback. Each uses
   its own key's public seed, `PRF(C, "pkseed", u32(a))[:16]` for
   anchor `a` or `PRF(C, "slseed", u32(t))[:16]` for fallback key `t`,
   and the following 69-byte template.

```text
<blind> OP_DROP <flag || pk_seed || sl_root || sf_root> OP_CHECKSIG
```

| Leaf | Stateless slot | Stateful slot |
|---|---|---|
| Candidate | 16 zero bytes | Anchor root |
| Fallback | Stateless root | 16 zero bytes |

Compute the [P2MR](https://bips.dev/360/) output with the tagged
hashes from [BIP 341](https://bips.dev/341/).

1. Hash each script as `TapLeaf(0xc2 || 0x45 || script)`.
2. Pair adjacent candidate hashes to build a balanced tree. At each
   branch, hash the lexicographically smaller child first.
3. Combine the candidate root with the fallback leaf using the same
   ordering rule. Append the resulting 32-byte root to `0x52 0x20`
   to form the scriptPubKey.

### Example with overlapping candidates

With the README seed, account zero and the parameters above, the watch-only
wallet derives these two outputs.

| Index | Anchor candidates in leaf order | Fallback key |
|---:|---|---:|
| 7 | 12, 48, 32, 37, 51, 43, 28, 18 | 2 |
| 14 | 32, 18, 12, 49, 16, 15, 62, 36 | 2 |

If the signer assigns anchor 12 to address 7, it skips 12 when
spending from address 14. The other two shared candidates, 32 and
18, remain available until someone claims them. Neither address
changes. If both spends use the fallback, anyone can link them by
the public key for index 2.

## 3. Spend

The address index identifies the script to derive. The input index
identifies the transaction input spending the output. Check that the
derived scriptPubKey matches that input's previous output.

**First fast spend.** Hold the store lock while choosing uniformly
among the address's free candidates. Save the assignment and advance
the leaf counter durably before signing. Stop fast signing if the
outcome of a write is uncertain.

**Later fast spends.** Use the next unused leaf of the same anchor.
At depth three with `K = 8`, the four witnesses take 753, 769, 785
and 785 bytes. Even a signature you never broadcast consumes a leaf.

**Fallback.** Call `spend_stateless()` explicitly to use the
committed stateless key. You'll need it if all candidates are
taken, the assigned anchor has run out of leaves or the signer
no longer has a reliable record.

All signers using the same anchors must share one store. A file
alone can't detect a rollback to an older copy. See
[signing state](LAB.md#91-signing-state) and [recovery](RECOVERY.md).
Changing `N` derives a different account.

## Signed message

The [CHECKSIGMUX proposal](https://github.com/pqc-workgroup/CHECKSIGMUX/blob/81bcdb2/leaf-version-0xc2.mediawiki)
requires an explicit hash type. The wallet defaults to `SIGHASH_ALL`.
Use the BIP 341 signature message `m = SigMsg(hash_type, 1)` and the
[BIP 342](https://bips.dev/342/) extension with the scheme flag as the key version.

```text
digest  = TapSighash(0x00 || m || leaf_hash || flag || 0xffffffff)
witness = [signature || hash_type, script, 0xc3 || sibling_hashes]
```

List sibling hashes from the selected leaf toward the root. The
[verifier](../hdshrincs/p2mr.py) reconstructs the root from the
script and path, checks it against the spent output and verifies the
signature with the public key in the script. It needs no view key.
See [proof scope](PROOFS.md) for the assumptions behind these checks.

## Deployment limits

Bitcoin would need P2MR and rules for checking SHRINCS signatures.
The lab uses a placeholder flag (`0x01`), a provisional signature
cost and an empty context.

One question concerns the zero stateless root in a candidate script.
The [SHRINCS draft](https://github.com/bitcoin/bips/pull/2407)
verifier accepts that layout, but the draft leaves this use
unspecified. The paper states the extra assumption explicitly.

There's a separate issue at key generation. The draft generates both
roots together. This wallet derives them separately, so a library
that enforces the draft's signing rules may reject the keys.

The [lab reference](LAB.md) gives the signature layouts, test
vectors, state file and other research formats.
