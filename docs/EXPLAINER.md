# Watch-only address derivation for SHRINCS

With [BIP32](https://bips.dev/32/), a watch-only wallet can generate
fresh receiving addresses while the signer stays offline. For each
non-hardened child key, the wallet computes an elliptic-curve point from
the extended public key (xpub) and the child index. Adding that point to
the parent public key gives the child public key.

A sufficiently powerful quantum computer could [recover the private
key](https://bips.dev/360/) from a public key on Bitcoin's elliptic
curve. [SHRINCS][shrincs] is a proposed Bitcoin signature scheme that
uses hashes to resist that attack.

A signer can already generate SHRINCS keys deterministically. For
example, it can derive a seed for each index from a single wallet
seed and use it to generate an independent key pair. Repeating those
steps with the same parameters recovers the same keys.

The watch-only wallet has a different problem. It needs to issue the
next address without the wallet seed or another call to the signer.
A SHRINCS public key contains two hash tree roots, and the draft
provides no way to derive a child public key from them as BIP32 does.

HD-SHRINCS gives the wallet a **view key**. Instead of asking the
signer to generate a new key pair for each address, the wallet builds
fresh addresses from a fixed pool of public keys. Each address commits
to several candidates, leaving the signer free to choose one when the
coins are spent.

[Ordinary SHRINCS](#how-an-ordinary-shrincs-key-works) ·
[HD-SHRINCS](#what-hd-shrincs-changes) ·
[Costs](#how-far-do-64-anchors-go) · [Glossary](#glossary)

## How an ordinary SHRINCS key works

An ordinary SHRINCS key gives the signer two ways to sign. Both
signatures verify against the same 48-byte public key, which holds a
public seed and two tree roots. A root is a single hash that commits to
all the public keys in a tree. SHRINCS feeds the public seed into every
hash in the key's trees, so hashing work aimed at one key doesn't carry
over to a key with a different seed.

![One SHRINCS key pair supports two paths. With a trusted counter and an
unused key, the signer can sign statefully. After losing the counter it
can sign statelessly. Both signatures verify under the same public
key.](img/plain-shrincs.svg)

On the **stateful** path, the signer works through a tree of one-time
keys in order. It keeps a counter so it never signs two different
messages with the same one-time key. The first signature can be as small
as 548 bytes.

The **stateless** path needs the secret key but no counter. A hash of
the message and a randomizer selects a position in a much larger
structure. The key at that position can sign a small number of messages,
so a repeat is tolerable. Along with the message signature, the signer
sends the signatures and Merkle paths that connect it to the public root
through five layers of trees. That brings the total to 5,777 bytes.

This gives an ordinary SHRINCS wallet a way to spend even if it loses
its signing record. Both ways of signing are built into SHRINCS.

## What HD-SHRINCS changes

HD-SHRINCS separates the two components. The signer generates a pool
of small stateful trees, called **anchors**, and a separate set of
stateless keys. Each address has several anchors for the **fast path**
and one stateless key for the **fallback**.

The key generator in the [SHRINCS draft][paths]
creates both components together. Support for generating them separately
remains an [open question](#what-remains-open).

### Two addresses, one pool

The [wallet in the README](../README.md#example-usage) has 64 anchors
and four fallback keys. It picks eight candidate anchors for each
address. Since picking an anchor doesn't reserve it, the same one can
turn up on several lists.

Take addresses 7 and 14. They have three anchors in common, including
anchor 12.

![Addresses 7 and 14 share candidates 12, 18 and 32. Address 7 claims
12, leaving seven choices for address 14, which claims
32.](img/two-addresses.svg)

Suppose we spend from address 7 first. All eight candidates are
available, so the signer picks one uniformly at random. In the diagram
it picks 12.

That leaves address 14 with seven choices. When we spend from it, the
signer skips 12 and picks 32. Anchor 18, the third one they shared, is
still free.

From a node's point of view, anchor 12 would have worked for either
address. Both outputs already commit to it. To verify the first spend,
the node checks that 12 was one of address 7's candidates and verifies
the signature.

So why skip 12 on the second spend? Using it again would reveal the same
public key on-chain and link the two addresses. The signer prevents that
by reserving each anchor permanently for the first address that uses it.

### What does the signer need to remember?

Knowing that anchor 12 belongs to address 7 tells the signer which
anchor to use. But each anchor in this wallet contains four **one-time
keys**. Which one should it use next?

The first spend from address 7 used the first key in anchor 12. If we
raise the fee by signing a replacement transaction, we use the second.
The next time we sign for address 7, we'll need the third.

That's what **stateful** means here. For each anchor it has used, the
signer records two things: the address the anchor belongs to and a
counter for the next one-time key. Before it signs, it saves the
updated record to disk. A crash between those two steps can cost us an
unused key. That's preferable to using the same key twice, which could
let someone forge a signature.

If we use all four keys, or lose track of which ones we've used, address
7 still has its stateless fallback.

<details>
<summary>
<strong>Why can a one-time key sign only once?</strong>
A short guide to SHRINCS
</summary>

Start with a secret value at position 0. Hash it once to get the value
at position 1, then keep going until you reach position 15. Publish that
last value.

If I give you the value at position 9, you can check it by hashing it
six times and comparing the result with the public end of the chain.
Getting back to position 8 would require reversing a hash step.

A one-time signature uses 32 such chains, one for each hex digit of a
128-bit message digest. Each digit tells the signer which position to
reveal on its chain. The verifier hashes forward from those positions to
reconstruct the public key.

![A digit of 9 reveals position 9. A second signature revealing position
4 on the same chain also exposes positions 5 through
8.](img/hash-chains.svg)

There's an obvious problem with the digit 9. Anyone who sees its value
can hash it once and get the value for 10.

SHRINCS deals with this by requiring the 32 digits to add up to 240.
The signer varies a two-byte counter in the hash input until the sum
fits. Now, to increase one digit, you'd have to decrease another. On
that other chain you'd need to go backward.

A second signature can give away exactly what was missing. If it reveals
position 4 on the same chain, positions 5 through 8 are now easy to
compute. Across all 32 chains, the earlier of each pair of positions can
give an observer enough information to sign a different message.

That's why an anchor needs four independent one-time keys to sign four
times. A Merkle tree commits to all four under a single 16-byte root.

![Four one-time keys sit one, two, three and three levels below the
anchor root. Their signatures take 548, 564, 580 and 580
bytes.](img/merkle-tree.svg)

The 32 chain values take 512 bytes. The first key sits just below the
root, so the verifier needs only one 16-byte sibling hash. Another 20
bytes of metadata bring the first signature to 548 bytes. The last two
keys are at the same depth, so their signatures are the same size.

</details>

## How the wallet builds address 7

How did the wallet pick those eight candidates for address 7? At setup,
the signer gave it the public roots of all 64 anchors and four fallback
keys, along with a 32-byte chain code. The chain code determines which
keys go into each address.

Every one of those 68 keys also has its own public seed. The view key
doesn't list the seeds, because the wallet derives each one from the
chain code and the key's number. That's why each key adds only its
16-byte root.

Together with five bytes of parameters, the roots and chain code make
up the 1,125-byte **view key**. Anyone who has it can track the whole
account, but it contains no signing secrets.

![The signer keeps the wallet seed and signing records. The view key
contains 1,024 bytes of anchor roots, 64 bytes of fallback roots, 32
bytes of chain code and five bytes of parameters. The chain code gives
every key its own public seed.](img/view-key.svg)

The wallet assigns each address a 32-bit index, giving it up to 2³²
addresses per account. For index `7`, it uses HMAC-SHA256 with the chain
code to select eight distinct anchors and one fallback key. It then
builds a script for each key, adding a different 16-byte value called a
**blind** to each script.

Given the same view key and index, the wallet always builds the same
nine scripts. It combines them into a Merkle tree whose 32-byte root is
encoded in the proposed [Pay to Merkle Root
(P2MR)](https://bips.dev/360/) address.

![Address 7 has eight anchor scripts and a fallback script for key 2.
Spending with anchor 12 reveals its script and four sibling hashes along
the path to the output root.](img/address-tree.svg)

Follow the green line up from anchor 12. To reconstruct the root, the
verifier needs one hash from the other side of each fork. At the bottom
that's the hash of anchor 48's script. One level up, a single hash
covers both 32 and 37. The next covers the other four anchors.

The last hash covers the fallback script.

Those four hashes travel with anchor 12's script and signature in the
transaction's **witness**. The other eight scripts stay hidden.

### Why does each script need a blind?

It turns out that addresses 7 and 14 share more than three anchors.
They also use the **same fallback key**, number 2.

So both addresses contain key 2's public seed and root, just as both
contain anchor 12's. Each seed belongs to exactly one key, but a key
brings its seed into every address that picks it. With four fallback
keys, each fallback seed sits in about a quarter of all addresses.

Without a blind, the two fallback scripts would be identical, so the
last hash in each witness would match. An observer could link the two
spends even though we picked different anchors and never used the
fallback.

Adding a different blind to each script changes that last hash. The
blind has done its job by the time the script runs, so the script simply
drops it before checking the signature.

<details>
<summary><strong>Inside a 69-byte script</strong></summary>

```text
<blind> OP_DROP
<flag || pk_seed || sl_root || sf_root>
OP_CHECKSIG
```

The second push contains a one-byte scheme flag and a 48-byte SHRINCS
public key. Its `pk_seed` is the public seed of the script's own key:
anchor 12's in the candidate script, fallback key 2's in the fallback
script. Only one of the two root fields is active in each script. The
candidate script sets the stateless root (`sl_root`) to zero. The
fallback script sets the stateful root (`sf_root`) to zero.

![An ordinary SHRINCS key has a public seed and both roots. Anchor 12's
script has anchor 12's seed and only its stateful root. The script for
fallback key 2 has key 2's seed and only its stateless
root.](img/shrincs-key.svg)

The [wallet specification](SPEC.md#2-derive-an-output)
gives the byte layout and derivation rules.

</details>

### How the two trees fit together

The script for anchor 12 contains the root of another Merkle tree.
That gives the verifier two separate things to check.

![The 32-byte root of address 7 commits to nine scripts. One script
contains anchor 12's 16-byte root, which commits to four one-time keys.
The first fast spend uses key 1.](img/two-trees.svg)

The **address tree** shows that address 7 allows a spend with anchor 12.
Its 32-byte root is in the transaction output. The four sibling hashes
travel in the witness's control block.

The **anchor tree** shows that the one-time key used to sign belongs to
anchor 12. Its 16-byte root is in the revealed script. The hashes for
this second path are already inside the SHRINCS signature.

## What if all eight candidates are taken?

The signer can use the fallback immediately, even if some anchors
elsewhere in the pool are still free. The first spend then takes
**5,886 witness bytes**, up from **753** on the fast path.

It also reveals the fallback key. If both addresses 7 and 14 take this
path, anyone can see key 2 in both witnesses. The blinds still make the
script hashes different, but the public keys are right there to compare.

What if only address 14 falls back? Its spend reveals key 2. Someone
looking at address 7's earlier fast spend now has the hash of its
fallback script and a candidate key. To test whether the same key was
used, they'd need to find a blind that makes the script hash match.

A 16-byte blind has 2¹²⁸ possible values. The [privacy
analysis][privacy] estimates
about 2⁶⁴ quantum hash queries to find a match. Amounts, timing and
transaction structure can still link payments independently of the keys.

### What survives a restore?

With the wallet seed and original parameters, the signer can rebuild
the same view key. Restoring from backup words also requires any
passphrase used to create the wallet.

For example, the view key and index 7 give us the script for address 7.
To find out whether anyone paid it, we still have to look for matching
outputs on the blockchain. For a full rescan it helps to keep the range
of indices the wallet issued, including gaps. The [prototype][recovery]
derives the scripts but leaves scanning to the wallet.

The wallet seed tells us nothing about which anchors we assigned or
how far their counters advanced.

Could we reconstruct the counters by scanning the blockchain? Suppose
we signed the fee bump for address 7, but the original transaction
confirmed before we broadcast the replacement. The chain shows the
first key in use. There's no trace of the second.

A scan would suggest that the second key was still available. We've
already used it. That's why a signer [restored without its signing
record](RECOVERY.md) uses the stateless fallback for every spend.

## How far do 64 anchors go?

Since each anchor stays with one address, 64 anchors can serve at most
64 distinct addresses on the fast path. How close we get to that limit
depends on how much choice each address has.

If anchor 12 had been address 14's only candidate, we'd have needed the
fallback as soon as address 7 claimed it. With eight candidates we had
seven other options. Over the first 50 distinct addresses that spend,
the [model][costs] puts the expected share of fallback spends at
**30.2%** with one candidate and **1.1%** with eight.

### Where the 753 bytes go

Here is the first fast spend from address 7, including both Merkle
paths.

| Witness component | Bytes |
|---|---:|
| SHRINCS signature (548) and hash type (1) | 549 |
| Script for anchor 12 | 69 |
| Control block (1 header byte and four 32-byte hashes) | 129 |
| Item count and length prefixes | 6 |
| **Total** | **753** |

A single independent SHRINCS key in a P2MR script would take an
estimated 607 witness bytes. The extra 146 bytes come from the four
sibling hashes (128 bytes) and the blind with its script instructions
(18 bytes).

![First witnesses take an estimated 607 bytes for an independent key,
753 bytes on the fast path and 5,886 bytes on fallback. The fast path
adds 128 bytes of hashes and 18 bytes for the
blind.](img/witness-bytes.svg)

For [fee calculations](COSTS.md#p2mr-spending-costs), include the 41
non-witness bytes of the input. That gives an estimated 192.75 vB for
the independent key, 229.25 vB for the first fast spend and 1,512.50 vB
for a fallback, before rounding the transaction's total virtual size.

### What changes as the pool fills?

As the pool fills up, even eight choices may not help. Once 63 anchors
are taken, a new address has to include the one remaining free anchor
among its eight candidates. The chance of that is just 8 in 64.

| Addresses spent from | Fallback share | Mean witness |
|---:|---:|---:|
| 20 | 0.0002% | 753 B |
| 50 | 1.1% | 809 B |
| 64 | 7.1% | 1,118 B |
| 100 | 36.0% | 2,603 B |

The 7.1% figure is easy to misread. It's the expected share of fallback
spends across **all 64 first spends**. For the **64th spend alone**, the
chance of falling back is already about one in two.

These estimates assume the signer still has its records, the wallet
draws each set of candidates independently and uniformly, and the order
of spends is independent of those choices.

With [256 anchors](first-spends.svg), the view key grows to 4,197 bytes,
but the mean witness at 100 first spends drops from 2,603 bytes to about
753. The pool size is part of the account's key derivation, so
increasing it creates a new account. To get fresh anchors for future
payments, the signer can export a new account's view key. Existing
addresses keep their original candidates.

## Comparison with precomputed addresses

For many wallets, a list of independent addresses is the simpler choice.
Ten thousand P2MR output roots take just 320 kB, and the signer can send
another batch whenever it comes online to sign. Independent keys also
have the smaller first witness.

The expensive part is generating the keys. Ten thousand independent
SHRINCS keys require 10,000 stateless roots. The pool we've been using
needs four, plus 64 small stateful trees.

With a list, the question is how many addresses the wallet will issue
**between signing sessions**. If it runs out, it has to wait for the
signer before it can issue another address.

With a pool, what matters is how many distinct addresses will spend
**over the life of the account**. The wallet can keep issuing addresses
after the last anchor is taken, but every new address will need the
larger fallback witness. Spends that reveal the same fallback key are
linkable.

The pool saves the most work when the wallet issues many addresses
between signing sessions and eventually spends from relatively few.

## What remains open?

Bitcoin would need P2MR and an active SHRINCS scheme under the proposed
[CHECKSIGMUX rules][mux].
The SHRINCS reference verifier accepts a key with a zero stateless root.
The draft does not specify that use, and its key generator produces both
roots together. Whether implementations will accept separately generated
components remains open.

The security arguments have had no independent human cryptographic
review.

## Glossary

- [Anchor](SPEC.md#1-export-a-view-key). A stateful signing tree that
  the signer reserves for one address on its first fast spend.
- [Blind](SPEC.md#2-derive-an-output). A value added to a script so that
  two addresses using the same key have different script hashes.
- [Chain code](SPEC.md#1-export-a-view-key). A 32-byte value in the
  view key. The wallet uses it to derive every key's public seed and
  each address's candidates, fallback key and blinds.
- [Control block](https://bips.dev/360/). The part of a script spend
  that carries the leaf version and the hashes needed to reconstruct the
  output root in P2MR.
- [Merkle path](https://bips.dev/341/). The sibling hashes needed to
  reconstruct a tree's root from one leaf.
- [One-time key][state]. A signing key that can safely sign only one
  message.
- [P2MR](https://bips.dev/360/). Pay to Merkle Root, a proposed Bitcoin
  output that commits to a tree of spending scripts.
- [Public seed](SPEC.md#1-export-a-view-key). The 16-byte `pk_seed` at
  the start of a SHRINCS public key. Every hash in the key's trees takes
  it as input. Each anchor and fallback key has its own.
- [SHRINCS][shrincs]. Short for *Shrunken SPHINCS*, a proposed
  hash-based signature scheme for Bitcoin.
- [Stateful and stateless signing][paths]. Stateful signing needs a
  reliable record of prior use. Stateless signing needs no such record.
- [View key](SPEC.md#1-export-a-view-key). The public roots, chain code
  and parameters a watch-only wallet uses to derive addresses.
- [Witness](https://bips.dev/141/). Data supplied with a transaction
  input to satisfy the spending conditions of the output it spends.
- [Xpub](https://bips.dev/32/). A BIP32 extended public key. It contains
  a public key and chain code for deriving non-hardened child public
  keys.

[Run the example](../README.md#example-usage) ·
[Read the spec](SPEC.md) · [Check the numbers](COSTS.md) ·
[Read the paper](../paper/hdshrincs.pdf) ·
[SHRINCS draft discussion](https://github.com/bitcoin/bips/pull/2407)

[shrincs]: https://github.com/bitcoin/bips/blob/7bfbd44/bip-XXXX.md
[paths]: https://github.com/bitcoin/bips/blob/7bfbd44/bip-XXXX.md#L287
[state]: https://github.com/bitcoin/bips/blob/7bfbd44/bip-XXXX.md#L2974
[mux]: https://github.com/pqc-workgroup/CHECKSIGMUX/tree/81bcdb2
[recovery]: RECOVERY.md#recovery-steps
[privacy]: PROOFS.md#2-check-what-the-privacy-comparison-preserves
[costs]: COSTS.md#how-often-does-the-fallback-matter
