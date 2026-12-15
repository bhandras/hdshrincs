# Costs and measurements

For the [README wallet](../README.md#example-usage), the first
fast spend takes 753 witness bytes. The fallback takes 5,886.
To estimate a wallet's fees you need to know how often it will
use each path.

Unless a row says otherwise, the figures below use hash-only P2MR
with eight candidates per address, anchor depth three, four
stateless keys and `w = 16`. The [wallet tests](../tests/test_bip39.py)
check the example parameters and transaction sizes.

## View key

A BIP32 xpub takes 78 bytes however many addresses you derive.
An HD-SHRINCS view key grows with the pool. Each root takes 16 bytes.
The wallet derives each key's public seed from the chain code, so the
view key needs only one root per key.
With `N` anchors and `M` stateless keys, the hash-only wallet needs
`37 + 16(N + M)` bytes. The native format takes `49 + 16N` bytes.

| Maximum fast addresses `N` | View key, `M = 4` |
|---:|---:|
| 64 | 1,125 B |
| 256 | 4,197 B |
| 1,024 | 16,485 B |
| 4,096 | 65,637 B |
| 65,535 (the most one view key holds) | 1,048,661 B |

## P2MR spending costs

The [P2MR](../examples/05_p2mr.py) and
[hash-only](../examples/06_hash_only.py) examples calculate the
sizes below. The plain SHRINCS row is an estimate.

Each input includes 41 bytes outside the witness. For example, the
first fast spend adds `41 + 753/4 = 229.25` virtual bytes. At
10 sat/vB that works out to 2,293 sat after rounding up.

| Input | Witness bytes | vbytes | Fee at 10 sat/vB | Inputs per 1M vB |
|---|---:|---:|---:|---:|
| P2TR key spend | 66 | 57.50 | 575 sat | 17,391 |
| One SHRINCS key in a P2MR leaf, no HD (computed, not built) | 607 | 192.75 | 1,928 sat | 5,188 |
| HD-SHRINCS normal spend | 753 | 229.25 | 2,293 sat | 4,362 |
| HD-SHRINCS normal spend, w = 256 anchors | 497 | 165.25 | 1,653 sat | 6,051 |
| HD-SHRINCS proof fallback | 4,419 | 1,145.75 | 11,458 sat | 872 |
| HD-SHRINCS hash-only fallback | 5,886 | 1,512.50 | 15,125 sat | 661 |

A transaction also carries outputs and framing. For one input and
two outputs, the same fee rate gives the following totals.

| Transaction | vsize | Fee at 10 sat/vB |
|---|---:|---:|
| Taproot key spend | 154 vB | 1,540 sat |
| HD-SHRINCS normal spend | 326 vB | 3,260 sat |
| HD-SHRINCS hash-only fallback | 1,609 vB | 16,090 sat |

The extra 146 bytes on the first fast spend come from four 32-byte
hashes in the control block and 18 bytes for the blind in the key
leaf. Key-leaf signatures cover the BIP 342 message and
include an explicit `hash_type` byte. CHECKSIGMUX has
no `SIGHASH_DEFAULT`.

The 497-byte row uses an
[experimental scheme](#smaller-signatures-w--256-anchors).
It costs 8.5 times as much chain hashing to verify and would need
its own consensus rules.

## How often does the fallback matter?

### What if the signer sends addresses in advance?

Suppose the wallet needs to issue 1,000 addresses. The signer can
send a list up front or replenish it each time it signs. With either
approach it has to generate 1,000 independent stateless roots.

A view key cuts setup to four stateless roots and 64 anchors. The
wallet can keep issuing addresses even when the last anchor is
taken, but the savings at setup come with a cost on-chain. Each
first spend takes more space, and fallback spends can reveal a
shared key.

The comparison assumes a common network and encoding, an intact
signing record and one signature per address spent from.

| Strategy | Initial transfer | Refills after setup | Total transferred | First witness |
|---|---:|---:|---:|---:|
| Independent roots upfront | 32,000 B | 0 | 32,000 B | 607 B estimated |
| Independent roots in batches of 64 | 2,048 B | 15 | 32,000 B | 607 B estimated |
| View key with 64 anchors and 4 fallback keys | 1,125 B | 0 | 1,125 B | 753 B or 5,886 B |

With batches of 64, the last refill contains 40 roots. A refill
only requires an extra call to the signer if the wallet runs out
before the next signing session. Keep the range of issued indices,
including gaps, for rescans. With a list you'll also need the roots
or access to the signer to regenerate them.

At 36 addresses the view key already takes fewer bytes to transfer.
Independent keys still have the smaller first witness. For fees, the
important count is how many addresses the wallet **spends from**.

![Expected witness bytes for two pool sizes and an independent list](first-spends.svg)

Both curves use eight candidates. The dashed line estimates the first
witness for an independent key. At 100 first spends the mean is about
2,603 bytes with 64 anchors and 753 with 256 anchors. Increasing the pool
also increases the initial view key and signer setup work.

### README wallet with 64 anchors

Read the row for 64 as an average over the first 64 distinct
addresses spent from. About 7.1% of those spends use the fallback
in expectation. The chance of falling back on the 64th spend alone
is much higher,
[about one in two](EXPLAINER.md#what-changes-as-the-pool-fills).

Each row counts one spend per address. The last column uses the
expected fallback rate before rounding.

| s | Expected fallback | Simulated fallback | Expected mean witness |
|---:|---:|---:|---:|
| 20 | 0.00019% | 0.000% | 753.0 B |
| 32 | 0.01979% | 0.014% | 754.0 B |
| 50 | 1.08526% | 1.056% | 808.7 B |
| 64 | 7.10761% | 7.062% | 1,117.8 B |
| 100 | 36.04764% | 36.049% | 2,603.3 B |
| 256 | 75.00000% | 75.000% | 4,602.8 B |
| 512 | 87.50000% | 87.500% | 5,244.4 B |
| 1,000 | 93.60000% | 93.600% | 5,557.5 B |

An address falls back when **all** its candidates are taken. If
`a` of `N` anchors are occupied, there are `C(a,K)` ways to choose
`K` occupied anchors out of `C(N,K)` possible sets. The next request
therefore falls back with probability `C(a,K) / C(N,K)`.

Start with an empty pool. A fast spend moves the occupancy from
`a` to `a + 1`, while a fallback leaves it unchanged. Carry those
probabilities forward one request at a time. For a cumulative
fallback fraction `r`, the mean witness takes `753 + (5886 - 753) r`
bytes.

This model assumes independent, uniform sets of distinct candidates
and requests chosen independently of those sets. It excludes retries
and lost state. One bound holds for any order of requests. With
only 64 anchors, at least 936 of 1,000 distinct first spends must
fall back.

[Example 08](../examples/08_compare.py) compares the model with
4,096 simulated wallets using Python 3.12 and seed 20261214. Each
address samples without replacement, and the signer picks uniformly
among the free candidates. At 20 spends, the simulation saw no
fallbacks even though the model gives a small positive probability.

```sh
python3.12 examples/08_compare.py --plot docs/first-spends.svg --timings
```

One run on arm64 with Python 3.12.13 gave these CPU times. Each
measurement used synthetic seeds. The independent-key sample covers
only eight roots, so the timings don't compare two full batches.

| Operation | CPU seconds |
|---|---:|
| Generate eight independent draft keys and their output roots | 8.34 |
| Set up the 64-anchor wallet with four stateless keys | 4.64 |
| Derive 1,000 output scripts with the view key | 0.093 |

### Larger pool simulation

Here **load** means requests divided by pool size. A request still
counts when it falls back, even though it leaves the number of
occupied anchors unchanged.

The [simulation](research/codex/alloc-answer.md#pool-of-1024) used
1,024 anchors, eight candidates per address and random requests.
Under policy A the signer picks uniformly among free candidates.
The table reports cumulative fallback rates.

| Load | 50% | 80% | 90% | 100% |
|---|---:|---:|---:|---:|
| Requests using fallback | 0.044% | 1.689% | 3.976% | 7.689% |

These are workload averages. An address can run out of candidates much earlier.

## Hash-only timings

Timings are from the Python prototype on one machine. The `M` values differ from the README example.

| | Value |
|---|---|
| Stateless signature | 5,777 bytes |
| P2MR fallback witness | 5,886 bytes. Per input 6,050 WU, 1,512.50 vB |
| P2MR fast witness | 753 bytes, 769 after one fee bump, 497 with w = 256 |
| View key, N = 1,024, M = 64 | 17,445 bytes (proof mode: 16,433) |
| View key, N = 1,024, M = 1,024 | 32,805 bytes |
| Stateless key generation | 287,743 hash calls, about 1.6 to 1.8 s with the Python reference code |
| Stateless signing | 1,684,470 hash calls, about 9 to 10 s with the Python reference code |
| Stateless verification | about 1,500 hash calls (1,468 and 1,618 over 2 signatures), about 10 ms in Python |

Increasing `M` makes two fallback spends less likely to reveal the
same key. Each extra key adds 16 bytes to the view key and requires
the signer to generate one more stateless key at setup.

## Native format costs

[Example 02](../examples/02_spend_and_fee_bump.py) calculates the
cost per input at 10 sat/vB for the hypothetical native format.

| Input type | Weight (WU) | vbytes | Fee (sat) |
|---|---:|---:|---:|
| P2TR key spend | 230 | 57.50 | 575 |
| Plain SHRINCS (548 sig + 48 pk) | 765 | 191.25 | 1,913 |
| HD-SHRINCS fast | 847 | 211.75 | 2,118 |
| HD-SHRINCS fallback | 4,563 | 1,140.75 | 11,408 |

The first fee bump adds 16 bytes (16 WU).

## Smaller signatures: w = 256 anchors

A W256 anchor cuts the first signature from 548 to 292 bytes.
It does so by using 16 chains of up to 255 steps each. The default
W16 uses 32 chains of at most 15 steps, so verification costs much
less even though the signature carries more chain values.

**W256 falls outside the SHRINCS draft.** The draft fixes
`WOTS_C_CHAIN_BITS = 4` and reads the first signature byte as a
leaf height. A draft verifier won't accept a W256 signature.

To try the experiment, use `Signer(..., wots=pool.W256)`. Changing
the scheme changes the anchors and addresses even with the same
seed. The [lab encoding](LAB.md#anchor-parameter-sets) distinguishes
them in two ways.

- In the native format the first signature byte is `0x02` for
  W256. For W16 it's a leaf height of at least 3, since the
  prototype limits anchor depth to 252.
- In P2MR the verifier reads the scheme flag in the option leaf.
  W256 uses the placeholder `0xFE`.

Using W256 on-chain would require either a separate, active
[CHECKSIGMUX](https://github.com/pqc-workgroup/CHECKSIGMUX) flag
or a change to the draft before deployment. Both routes require
rules for encoding, domain separation and verification cost, along
with a [security analysis](PROOFS.md) of these parameters.

| | w = 16 | w = 256 |
|---|---:|---:|
| Stateful signature, first leaf | 548 | 292 |
| Native fast witness, K = 8 | 679 | 423 |
| Native fast witness, serialized with length prefixes | 683 | 427 |
| P2MR fast witness, K = 8 | 753 | 497 |
| Per input weight / vbytes, native | 847 / 211.75 | 591 / 147.75 |
| Per input weight / vbytes, P2MR | 917 / 229.25 | 661 / 165.25 |
| Chain hash calls in one verification | 240 | 2,040 |
| Chain hash calls to sign (after grinding) | 240 | 2,040 |
| Chain hash calls to generate one one-time leaf | 480 | 4,080 |
| Signer grinding, expected trials | 65.7 | 748.0 |
| Signer grinding, measured mean over 300 signatures | not measured | 735 |
| Python prototype verify time, one spend (one machine) | 1.4 ms (draft reference code) | 3.4 ms |

**Estimating verification time.** The next table isolates chain
hashing. It assumes one SHA-256 compression per step at about
118 ns per hash, measured with `openssl speed sha256` on an Apple
M2 Pro using 55-byte inputs. We didn't benchmark Schnorr.

The Python prototype actually uses two compressions per step. The
W16 reference code hashes the constant block `pk_seed || zeros(48)`
each time, even though it could precompute it. The W256 lab code
uses long hash labels.

| | w = 16 | w = 256 |
|---|---:|---:|
| Chain hashing, one spend | about 0.03 ms | about 0.24 ms |
| Inputs in 1,000,000 vbytes of P2MR spends | about 4,362 | about 6,051 |
| Chain hashing for that block, one core | about 0.12 s | about 1.5 s |

W256 requires 8.5 times as much chain hashing to verify and about
11 times as many grinding trials to sign. This is the trade-off the
SHRINCS draft describes when it considers raising `WOTS_C_CHAIN_BITS`
to lower `WOTS_C_CHAIN_COUNT`. The draft keeps four-bit digits
because longer chains raise key generation and signing costs and
push worst-case verification work per signature byte above that
of the stateless component.

| | w = 16 | w = 256 |
|---|---:|---:|
| Chain calls to verify | 240 | 2,040 |
| Signature bytes | 548 | 292 |
| Chain calls per signature byte | 0.44 | 7.0 |

Per signature byte, W256 takes about 16 times as many chain hash
calls to verify as W16.
