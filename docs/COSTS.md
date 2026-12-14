# Costs and measurements

Unless specified, these are hash-only P2MR numbers with eight choices, anchor depth
three, four stateless keys and `w = 16`. The inputs include 41 non-witness bytes.
The [FAQ test](../tests/test_bip39.py) checks the README wallet and transaction sizes.

## View key

`37 + 16(N + M)` bytes in hash-only mode, `49 + 16N` in the native format. That is 16 bytes per
anchor. A BIP32 xpub is 78 bytes for any number of addresses.

| Maximum fast addresses `N` | View key, `M = 4` |
|---:|---:|
| 64 | 1,125 B |
| 256 | 4,197 B |
| 1,024 | 16,485 B |
| 4,096 | 65,637 B |
| 65,535 (the most one view key holds) | 1,048,661 B |

## P2MR spending costs

The [P2MR](../examples/05_p2mr.py) and [hash-only](../examples/06_hash_only.py)
examples show the size calculations. Plain SHRINCS is an estimate. Fees use the
stated example rate and round up to whole satoshis.

| Input | Witness bytes | vbytes | Fee at 10 sat/vB | Inputs per 1M vB |
|---|---:|---:|---:|---:|
| P2TR key spend | 66 | 57.50 | 575 sat | 17,391 |
| One SHRINCS key in a P2MR leaf, no HD (computed, not built) | 607 | 192.75 | 1,928 sat | 5,188 |
| HD-SHRINCS normal spend | 753 | 229.25 | 2,293 sat | 4,362 |
| HD-SHRINCS normal spend, w = 256 anchors | 497 | 165.25 | 1,653 sat | 6,051 |
| HD-SHRINCS proof fallback | 4,419 | 1,145.75 | 11,458 sat | 872 |
| HD-SHRINCS hash-only fallback | 5,886 | 1,512.50 | 15,125 sat | 661 |

A whole payment, one input and two outputs:

| Transaction | vsize | Fee at 10 sat/vB |
|---|---:|---:|
| Taproot key spend | 154 vB | 1,540 sat |
| HD-SHRINCS normal spend | 326 vB | 3,260 sat |
| HD-SHRINCS hash-only fallback | 1,609 vB | 16,090 sat |

- HD costs 146 bytes per spend over a plain SHRINCS key on P2MR: four 32-byte hashes in the
  control block, plus 18 bytes for the blind in the key leaf.
- Key-leaf signatures carry a `hash_type` byte, as CHECKSIGMUX requires (it has no
  `SIGHASH_DEFAULT`), and sign the BIP 342 message of the spending transaction.
- The w = 256 row costs 8.5 times the verification hashing. It is not a SHRINCS signature: no
  SHRINCS verifier accepts it, and it needs consensus rules of its own (see "Smaller signatures").

## How often does the fallback matter?

### What if the signer sends addresses in advance?

A signer can refill an address list whenever it signs. If the wallet runs out
between signing sessions, it needs another contact to issue a fresh address.
A view key lets it keep issuing addresses even after the last anchor is taken.

For 1,000 independent SHRINCS addresses, the signer generates 1,000 stateless
roots. The example pool uses four stateless roots and 64 stateful anchors.
It saves signer work at setup, but every first spend costs more. A fallback
also links spends that reveal the same key.

The table assumes 1,000 addresses, a shared network and encoding, an intact
signing record and one signature per address that spends.

| Strategy | Initial transfer | Refills after setup | Total transferred | First witness |
|---|---:|---:|---:|---:|
| Independent roots upfront | 32,000 B | 0 | 32,000 B | 607 B estimated |
| Independent roots in batches of 64 | 2,048 B | 15 | 32,000 B | 607 B estimated |
| View key with 64 anchors and 4 fallback keys | 1,125 B | 0 | 1,125 B | 753 B or 5,886 B |

The last batch contains 40 roots. The 15 refills only require extra signer
contacts when they cannot wait for the next signing session. For rescans,
keep the issued index range, including gaps. A list also needs the roots
or access to the signer to regenerate them.

At 36 raw roots the view key uses fewer transfer bytes. Independent keys
still have the smaller first witness. Even with the same pool, **how many
addresses spend** matters more for fees than how many the wallet issues.

![Expected witness bytes for two pool sizes and an independent list](first-spends.svg)

Both curves use eight candidates. The dashed line estimates the first
witness for an independent key. At 100 first spends the mean is about
2,603 bytes with 64 anchors and 753 with 256 anchors. Increasing the pool
also increases the initial view key and signer setup work.

### README wallet with 64 anchors

Each row counts the first spend from each of `s` distinct addresses.
Rates include all fallback requests up to that point. The last column
uses the model rate before rounding.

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

For `a` occupied anchors, the next address falls back with probability
`C(a,K) / C(N,K)`, where `C` counts combinations. This assumes independent,
uniform sets of distinct candidates and requests chosen independently of
the sets. A success moves the occupancy from `a` to `a + 1`. A fallback
leaves it unchanged. Propagate those probabilities from an empty pool.
For cumulative fallback fraction `r`, the mean is `753 + (5886 - 753) r`
bytes. The model excludes retries, lost state and spend ordering based
on candidates. At 1,000 first spends, at least 936 must use fallback
regardless of the model.

[Example 08](../examples/08_compare.py) computes the distribution and
checks it against 4,096 simulated wallets using Python 3.12, seed 20261214.
It samples without replacement within each address and chooses uniformly
among the free candidates. Zero observed fallbacks at 20 spends still
allows a small positive probability.

```sh
python3.12 examples/08_compare.py --plot docs/first-spends.svg --timings
```

A sample run on arm64 with Python 3.12.13 took 8.34 CPU seconds to generate
eight independent draft keys and their output roots, 4.64 seconds for the
64-anchor wallet with four stateless keys, and 0.093 seconds for the
watch-only wallet to derive 1,000 output scripts. These are separate
measurements with synthetic seeds. The independent setup sample covers
eight roots, not a full batch. Timings depend on the machine.

### Larger pool simulation

With 1,024 anchors and eight candidates per address, the [simulation](research/codex/alloc-answer.md#pool-of-1024)
measured the following cumulative fallback rates for random requests and a uniform
free choice (policy A). Load counts requests divided by pool size. It includes requests
that fell back, so it differs from the fraction of assigned anchors.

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

`M` is a trade. A larger `M` means fewer links between fallback spends and a larger view key. Each
extra key costs 16 view key bytes and one stateless key generation.

## Native format costs

Per input at 10 sat/vB, from `examples/02_spend_and_fee_bump.py`. The output type is hypothetical.

| Input type | Weight (WU) | vbytes | Fee (sat) |
|---|---:|---:|---:|
| P2TR key spend | 230 | 57.50 | 575 |
| Plain SHRINCS (548 sig + 48 pk) | 765 | 191.25 | 1,913 |
| HD-SHRINCS fast | 847 | 211.75 | 2,118 |
| HD-SHRINCS fallback | 4,563 | 1,140.75 | 11,408 |

The first fee bump adds 16 bytes (16 WU).

## Smaller signatures: w = 256 anchors

`Signer(..., wots=pool.W256)` builds anchors with digits of 8 bits: 16 chains of up to 255 steps
instead of 32 chains of up to 15. The default stays `W16`, the SHRINCS draft set. The native
verifier reads the set from the first byte of the signature: `0x02` for W256, a leaf height of at
least 3 for W16 (anchors stop at depth 252). On P2MR the option leaves carry a second placeholder
CHECKSIGMUX flag (0xFE), and the verifier reads the set from that flag. Byte layout: `SPEC.md`,
"Anchor parameter sets".

**Not valid under the SHRINCS draft.** W256 is a second signature scheme, not a SHRINCS setting.
The draft fixes `WOTS_C_CHAIN_BITS = 4` and reads the first signature byte as a leaf height, so no
SHRINCS verifier accepts a W256 signature, whatever the wallet chooses. On-chain use needs either a
separately specified and activated [CHECKSIGMUX](https://github.com/pqc-workgroup/CHECKSIGMUX)
scheme flag or an amendment to the draft before it is deployed. Either must specify the encoding,
the domain separation and the verification cost, and review the security of the parameter set.
Like the proof fallback, it needs rules beyond SHRINCS.

The same seed gives different anchors and addresses for the two sets.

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

Verification time, **estimate**. Assumptions:

- One SHA-256 compression per chain step. The prototype uses two: the w = 16 reference code
  hashes the constant block `pk_seed || zeros(48)` every time instead of precomputing it, and the
  w = 256 lab code has long hash labels.
- About 118 ns per hash, measured on an Apple M2 Pro with `openssl speed sha256` at 55-byte inputs.
- Chain hashing only. Not measured against Schnorr, so there is no Schnorr comparison here.

| | w = 16 | w = 256 |
|---|---:|---:|
| Chain hashing, one spend | about 0.03 ms | about 0.24 ms |
| Inputs in 1,000,000 vbytes of P2MR spends | about 4,362 | about 6,051 |
| Chain hashing for that block, one core | about 0.12 s | about 1.5 s |

What it costs:

- 8.5 times the verification hashing, and about 11 times the signer grinding.
- Consensus rules of its own, as above.
- No parameter-specific security analysis was done here (see [proof coverage](PROOFS.md)).

The SHRINCS draft names this lever (raise `WOTS_C_CHAIN_BITS`, which lowers `WOTS_C_CHAIN_COUNT`)
and declines it. In its rationale for the parameters, it says the change would raise key generation
and signing cost, and would raise worst-case verification cost per signature byte above that of
the stateless component. Our numbers agree:

| | w = 16 | w = 256 |
|---|---:|---:|
| Chain calls to verify | 240 | 2,040 |
| Signature bytes | 548 | 292 |
| Chain calls per signature byte | 0.44 | 7.0 |

About 16 times more per signature byte.
