# HD-SHRINCS explained

**An xpub for hash-based signatures: a 1,125-byte view key that derives unlimited addresses, with no signer in the loop.**

This article is for developers who know Bitcoin script trees, xpubs and witness weight.
It assumes nothing about hash-based signatures. Part 1 builds SHRINCS from plain hashes.
Part 2 states the wallet problem. Part 3 is the construction. Parts 4 to 6 cover costs,
privacy and status.

The short version:

| | |
|---|---|
| Watch-only wallet holds | A 1,125-byte view key |
| Addresses it can derive | 2^32 per account, offline |
| Normal spend | 753 witness bytes (a plain SHRINCS key: 607) |
| Fallback spend | 5,886 witness bytes |
| Addresses that can spend cheaply | 64 with the example parameters |
| Cryptography | Hashes only |

---

## Part 1. Hash-based signatures in ten minutes

### Why hashes

A large quantum computer breaks elliptic-curve signatures. It does not break hash functions.
A signature scheme built only from a hash function stays secure as long as the hash is hard
to invert. SHRINCS is such a scheme, proposed for Bitcoin. Its hash is SHA-256 truncated to
16 bytes.

### A one-time signature from hash chains

Start with one secret value. Hash it 15 times. You get a chain of 16 values. Publish the
last one.

Anyone can walk a chain forward by hashing. Nobody can walk it backward.

Now make 32 such chains. Hash the message to 128 bits and read it as 32 hex digits. Each
digit picks a position on its own chain. The signature is the value at that position, for
every chain.

![32 hash chains. Each message digit selects one value to reveal](img/hash-chains.svg)

The verifier hashes each revealed value forward to the end of its chain and compares the
ends with the public key. The signature is 32 values of 16 bytes: 512 bytes.

One gap remains. A forger can also walk forward. From a signature on digit 9 they can make
one for digit 10. SHRINCS closes this by accepting only messages whose 32 digits add up to
exactly 240. The signer tries a 2-byte counter until the message hash fits. To raise one
digit a forger would have to lower another, and that means walking a chain backward.

### Why it is one-time

Sign two different messages with the same chains and each chain has two revealed positions.
The forger keeps the lower one. Enough chains now sit low enough that the forger can find
other messages they can sign. The lower panel of the picture shows one chain after two
signatures.

So each set of chains signs once. This rule drives everything that follows.

### Many signatures from one key

To sign more than once, make several one-time keys and put them under a Merkle tree. The
16-byte root is the public key. A signature is a one-time signature plus the hashes that
connect its key to the root.

SHRINCS uses a lopsided tree. The first key hangs right under the root, so the first
signature carries one extra hash. Each later signature carries one more.

![A lopsided Merkle tree over four one-time keys](img/merkle-tree.svg)

The first signature is 548 bytes: 512 bytes of chain values, one 16-byte tree hash, and
20 bytes of counter, randomizer and framing. Most coins are spent once, so most signatures
are the small one.

### The catch: state

The signer must remember which one-time keys are used. That is a counter, and it must be
written to disk before each signature leaves the device.

A counter can go backward. Restore a wallet from an old backup and the counter is old.
The next signature reuses a one-time key. That can leak the key.

### The stateless backup

SHRINCS pairs the stateful tree with a second key that needs no counter. It is a very large
tree of few-time keys. The signer picks a leaf at random for each signature. With so many
leaves, a harmful repeat is unlikely for about 2^40 signatures.

The price is size. A stateless signature is 5,777 bytes.

### A SHRINCS key

A SHRINCS public key is 48 bytes: a public seed and the two roots.

![A 48-byte SHRINCS key with a stateless root and a stateful root](img/shrincs-key.svg)

Use the stateful path every day. Use the stateless path when the counter cannot be trusted.

| Scheme | Public key | Signature |
|---|---:|---:|
| Schnorr (BIP 340) | 32 B | 64 B |
| SHRINCS, stateful, first signature | 48 B | 548 B |
| ML-DSA-44 (lattice, for scale) | 1,312 B | 2,420 B |
| SHRINCS, stateless | 48 B | 5,777 B |

---

## Part 2. The wallet problem

### What an xpub gives you

A merchant server, an exchange or a mobile wallet holds an xpub. It derives a fresh address
for every payment. The signer stays offline, often in hardware. Nothing has to be arranged
in advance, and the address space never runs out.

This works because elliptic-curve keys can be added. Child public key = parent public key
plus a tweak that anyone with the xpub can compute.

### Why hashes cannot do this

A hash-based public key is a Merkle root over hashes of secrets. There is no public
operation that turns one valid root into another. To make a new key you need the secrets.

### The obvious fix: a list

The signer can generate addresses in advance and hand over a list. This works, and for many
wallets it is the right answer. It has three limits:

- **You must guess the count.** A list that runs dry cannot issue a fresh address until the signer is reached.
- **Each address is a full key.** That includes its own stateless key, which costs about
  288,000 hash calls to generate.
- **Unused addresses are wasted work.** A wallet that issues an address per invoice may
  never see most of them paid, and spends from even fewer.

HD-SHRINCS targets that last case: many addresses issued, few ever spent.

---

## Part 3. HD-SHRINCS

### The idea

We cannot derive new keys. So we derive new *commitments* to a fixed pool of keys.

Every address commits to a few keys from the pool. A key is bound to an address only when
that address first spends. Addresses that never spend cost the pool nothing.

### The pool and the view key

The signer creates the pool once:

- **64 anchors.** An anchor is a small stateful tree of four one-time keys. It has a 16-byte root.
- **4 stateless keys.** Each has a 16-byte root.

The signer exports the roots and a 32-byte chain code. That is the view key.

![The signer keeps secrets and counters. The watch-only wallet gets roots only](img/view-key.svg)

`37 + 16 × (64 + 4) = 1,125` bytes. The view key can derive every address. It cannot sign.

### Deriving an address

For address index `i`, the watch-only wallet runs HMAC-SHA256 under the chain code:

1. Pick 8 distinct anchors out of 64. These are the address's **candidates**.
2. Pick 1 of the 4 stateless keys. This is the **fallback key**.
3. Derive nine 16-byte **blinds**, one per leaf.

Each key goes into its own script leaf. The nine leaves form a script tree. The tree's
32-byte root is the address.

![Address 7 as a script tree: eight candidate leaves and one fallback leaf](img/address-tree.svg)

The output type is P2MR (BIP 360): a Taproot-style script tree with no key path. The leaf
script is 69 bytes:

```text
<blind> OP_DROP <flag || pk_seed || sl_root || sf_root> OP_CHECKSIG
```

A candidate leaf holds the anchor root in the stateful slot and zeros in the stateless
slot. The fallback leaf is the other way round. The flag byte tells the signature check
which scheme to run.

### Why the blind

Two addresses can list the same anchor. Without a blind, both would contain the same leaf,
with the same leaf hash. Merkle paths reveal sibling hashes, so spends would show that two
addresses share a key.

The blind makes every leaf unique to its address. The script drops it before the signature
check. It costs 18 witness bytes.

### Spending

When address 7 spends for the first time, the signer:

1. Looks at its 8 candidates and removes any that another address already claimed.
2. Picks one of the free ones at random.
3. Writes the assignment and the counter to disk.
4. Signs with that anchor's next one-time key.

The witness holds the signature, the one leaf script and the Merkle path.

![Addresses 7 and 14 share three candidates and claim different anchors](img/two-addresses.svg)

The picture uses real values from the example wallet. Addresses 7 and 14 both list anchors
12, 32 and 18. Say address 7 spends first and gets 12. Address 14 can still use 32 or 18.

**The rule that gives privacy:** one anchor, one address, forever. The chain never sees the
same key under two addresses. An observer sees one leaf, one key and four hashes. The other
eight leaves stay hidden behind hashes they cannot open.

An address that spends again, for a second coin or a fee bump, uses the next one-time key
of the same anchor. An anchor has four, so an address gets four cheap signatures:
753, 769, 785 and 785 witness bytes.

### Why 8 candidates and not 1

With one candidate per address, two addresses collide early. That is the birthday problem.
Eight candidates and a late choice fix it.

| Addresses that have spent | Fallback rate, 1 candidate | Fallback rate, 8 candidates |
|---:|---:|---:|
| 20 | 13.5% | 0.0002% |
| 50 | 30.2% | 1.1% |

Eight candidates cost three more Merkle hashes than one: 96 witness bytes.

### The fallback

A spend uses the fallback leaf when:

- every candidate of the address is claimed by another address,
- the address has used all four one-time keys of its anchor, or
- the signer cannot trust its counters.

The fallback is a stateless signature. It needs no counter and always works. The witness is
5,886 bytes.

It also has a privacy cost. A fallback spend reveals which of the 4 stateless keys the
address uses. Two fallback spends with the same key are visibly linked.

### Restore from seed words

The seed, or the BIP39 words behind it, restores the view key and every address. It does
not restore the counters.

A restored wallet therefore spends by fallback only. It never resets a counter to zero.
This is the same rule SHRINCS itself sets for lost state.

---

## Part 4. Costs and limits

### Witness bytes

![Witness bytes for a plain key, a fast spend and a fallback, and the 146-byte difference](img/witness-bytes.svg)

| Spend | Witness | Per input |
|---|---:|---:|
| Plain SHRINCS key on P2MR (estimate) | 607 B | 192.75 vB |
| HD-SHRINCS, fast spend | 753 B | 229.25 vB |
| HD-SHRINCS, fallback | 5,886 B | 1,512.50 vB |

The fast spend costs 146 bytes more than a plain key: four more Merkle hashes (128) and
the blind (18).

### The pool limit

64 anchors means at most 64 addresses can spend cheaply. Every address after that pays for
the fallback. The slope starts before 64, because some addresses find all 8 of their
candidates taken.

![Mean witness bytes as more addresses spend, for pools of 64 and 256 anchors](first-spends.svg)

| Addresses that have spent | Spends that fell back | Mean witness |
|---:|---:|---:|
| 20 | 0.0002% | 753 B |
| 50 | 1.1% | 809 B |
| 64 | 7.1% | 1,118 B |
| 100 | 36.0% | 2,603 B |

A larger pool moves the cliff. 256 anchors take a 4,197-byte view key and stay at 753 bytes
past 100 spending addresses.

A pool cannot be extended later. The pool size is part of the account's key derivation. A
bigger pool is a new account with a new view key.

### List or pool?

Both need the signer to spend. A signer that is online to sign can also hand over more
addresses. So a list only runs dry when addresses are issued faster than the signer is
reached.

| | Address list | HD-SHRINCS pool |
|---|---|---|
| Watch-only wallet holds | 32 B per address | 1,125 B, fixed |
| Addresses before the signer is needed again | As many as the list | Unlimited |
| Signer work per address | One full key generation | None |
| First spend | 607 B | 753 B |
| When you guess too low | No fresh addresses until the signer is reached | Pay 5,886 B, lose some privacy |
| Best when | Most addresses spend | Many addresses, few spend, signer rarely reached |

If most of your addresses will spend, use a list.

---

## Part 5. Who sees what

| Observer | Learns |
|---|---|
| Anyone, from fast spends | No key or hash shared by two addresses |
| Anyone, from two fallback spends | Whether they share one of the 4 stateless keys |
| Anyone, from two spends of one address | Same address. Already linked |
| Holder of the view key | Every address of the account, as with an xpub |

A leaked view key costs privacy. It does not let anyone spend.

---

## Part 6. Status

This is a research prototype. Do not use it with funds.

- **Consensus.** It needs P2MR (BIP 360) and a SHRINCS signature check. Neither is active.
- **Key format.** A candidate leaf uses a key whose stateless slot is zeros. The SHRINCS
  reference verifier accepts it. The SHRINCS draft does not specify it.
- **Review.** The security arguments have had no independent human cryptographic review.
- **Code.** A Python prototype with synthetic transactions.

Not covered here: the security proofs, the formal checks, and an experimental variant that
hides the fallback key behind a zero-knowledge proof. See the paper.

### Further reading

- [README](../README.md#example-usage): a runnable example
- [Wallet specification](SPEC.md): byte-level rules
- [Costs](COSTS.md#how-often-does-the-fallback-matter): the fallback model and measurements
- [Paper](../paper/hdshrincs.pdf): model, assumptions and arguments
- [SHRINCS draft](https://github.com/bitcoin/bips/pull/2407)
- [BIP 360, P2MR](https://bips.dev/360/)
