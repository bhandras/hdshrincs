# Watch-only address derivation for SHRINCS

With [BIP32](https://bips.dev/32/), a watch-only wallet needs just an
extended public key (xpub) to generate fresh receiving addresses. It can
derive a new public key for each address while the signer stays offline.

[SHRINCS](https://github.com/bitcoin/bips/blob/7bfbd444c4dd8b3899413509b4c0fec5a5c3a1de/bip-XXXX.md),
a proposed hash-based signature scheme for Bitcoin, has no equivalent
to BIP32's public key derivation. One way around that is to have the
signer generate a batch of addresses in advance. Once the list runs out,
the wallet has to ask for more.

With HD-SHRINCS, the signer gives the wallet a fixed pool of public keys.
The wallet can then create addresses on its own by committing to several
of those keys at a time. The signer can wait until the coins are spent
to choose which key to use.

## Two addresses, one pool

In the [README example](../README.md#example-usage), the wallet has a pool
of 64 keys called **anchors**. It picks eight as candidates for each address.
Since picking an anchor doesn't reserve it, the same one can turn up on
several lists.

Take addresses 7 and 14. They have three anchors in common, including
anchor 12.

![Addresses 7 and 14 share candidates 12, 18 and 32. Address 7 claims 12, leaving seven choices for address 14, which claims 32.](img/two-addresses.svg)

Suppose we spend from address 7 first. All eight candidates are available,
so the signer picks one uniformly at random. In the diagram it picks 12.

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

## What does the signer need to remember?

Knowing that anchor 12 belongs to address 7 tells the signer which
anchor to use. But each anchor in this wallet contains four **one-time
keys**. Which one should it use next?

The first spend from address 7 used the first key in anchor 12. If we
raise the fee by signing a replacement transaction, we use the second.
The next time we sign for address 7, we'll need the third.

That's what **stateful** means here. The signer keeps a counter for
each anchor so it knows which one-time key to use next. Before it signs,
it saves the updated counter to disk. A crash between those two steps
can cost us an unused key. That's preferable to using the same key
twice, which could let someone forge a signature.

The **stateless** way to sign requires no such counter. The signer still
needs the secret key, but it can sign without knowing which messages it
signed before or how many times it used that key.

![A 48-byte SHRINCS public key contains a public seed and two roots. The first stateful signature is 548 bytes. A stateless signature is 5,777 bytes.](img/shrincs-key.svg)

The difference in size is why HD-SHRINCS uses both. The first stateful
signature from an anchor takes 548 bytes. That's the **fast path**.

A stateless signature takes 5,777 bytes. Each address commits to one of
the account's four stateless keys as a **fallback**. We can still spend
from address 7 if we've used all four one-time keys in anchor 12, or
if we've lost track of which ones we used.

<details>
<summary><strong>Why can a one-time key sign only once?</strong> A short guide to SHRINCS</summary>

Start with a secret value at position 0. Hash it once to get the value at
position 1, then keep going until you reach position 15. Publish that last
value.

If I give you the value at position 9, you can check it by hashing it six
times and comparing the result with the public end of the chain. Getting
back to position 8 would require reversing a hash step.

A one-time signature uses 32 such chains, one for each hex digit of a
128-bit message digest. Each digit tells the signer which position to
reveal on its chain. The verifier hashes forward from those positions to
reconstruct the public key.

![A digit of 9 reveals position 9. A second signature revealing position 4 on the same chain also exposes positions 5 through 8.](img/hash-chains.svg)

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

![Four one-time keys sit one, two, three and three levels below the anchor root. Their signatures take 548, 564, 580 and 580 bytes.](img/merkle-tree.svg)

The 32 chain values take 512 bytes. The first key sits just below the
root, so the verifier needs only one 16-byte sibling hash. Another 20 bytes
of metadata bring the first signature to 548 bytes. The last two keys are
at the same depth, so their signatures are the same size.

</details>

## How the wallet builds address 7

How did the wallet pick those eight candidates for address 7? At setup,
the signer gave it the public roots of all 64 anchors and four fallback
keys, along with a 32-byte chain code. The chain code determines which
keys go into each address.

Together with five bytes of parameters, these make up the 1,125-byte
**view key**. Anyone who has it can track the whole account, but it
contains no signing secrets.

![The signer keeps the seed and signing records. The view key contains 1,024 bytes of anchor roots, 64 bytes of fallback roots, 32 bytes of chain code and five bytes of parameters.](img/view-key.svg)

The wallet assigns each address a 32-bit index, giving it up to 2³²
addresses per account. For index `7`, it uses HMAC-SHA256 with the chain
code to select eight distinct anchors and one fallback key. It then
builds a script for each key, adding a different 16-byte value called a
**blind** to each script.

Given the same view key and index, the wallet always builds the same
nine scripts. It combines them into a Merkle tree whose 32-byte root
is encoded in the proposed [Pay to Merkle Root (P2MR)](https://bips.dev/360/)
address.

![Address 7 has eight anchor scripts and a fallback script for key 2. Spending with anchor 12 reveals its script and four sibling hashes along the path to the output root.](img/address-tree.svg)

Follow the green line up from anchor 12. To reconstruct the root, the
verifier needs one hash from the other side of each fork. At the bottom
that's the hash of anchor 48's script. One level up, a single hash covers
both 32 and 37. The next covers the other four anchors.

The last hash covers the fallback script.

Those four hashes travel with anchor 12's script and signature in the
transaction's **witness**. The other eight scripts stay hidden.

### Why does each script need a blind?

It turns out that addresses 7 and 14 share more than three anchors.
They also use the **same fallback key**, number 2.

Without a blind, the two fallback scripts would be identical, so the
last hash in each witness would match. An observer could link the two
spends even though we picked different anchors and never used the
fallback.

Adding a different blind to each script changes that last hash. The blind
has done its job by the time the script runs, so the script simply drops
it before checking the signature.

<details>
<summary><strong>Inside a 69-byte script</strong></summary>

```text
<blind> OP_DROP
<flag || pk_seed || sl_root || sf_root>
OP_CHECKSIG
```

The second push contains a one-byte scheme flag and a 48-byte SHRINCS
public key. A candidate script puts the anchor root in the stateful slot
(`sf_root`) and zeros in the stateless slot (`sl_root`). A fallback script
does the reverse. The [wallet specification](SPEC.md#2-derive-an-output)
gives the byte layout and derivation rules.

</details>

## What if all eight candidates are taken?

The signer can use the fallback immediately, even if some anchors
elsewhere in the pool are still free. The first spend then takes
**5,886 witness bytes**, up from **753** on the fast path.

It also reveals the fallback key. If both addresses 7 and 14 take this
path, anyone can see key 2 in both witnesses. The blinds still make the
script hashes different, but the public keys are right there to compare.

Even on the fast path, amounts, timing and transaction structure can link
payments. The [privacy analysis](PROOFS.md#2-check-what-the-privacy-comparison-preserves)
also estimates what it would take to recover a blind once another spend
has revealed the key. For a single exposed leaf hash, the estimate is
about 2⁶⁴ quantum hash queries.

### What survives a restore?

With the seed and original wallet parameters, we can rebuild the keys
and addresses. Restoring from backup words also requires any passphrase
used to create the wallet. The seed tells us nothing about which anchors
we assigned or how far their counters advanced.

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
the [model](COSTS.md#how-often-does-the-fallback-matter) puts the expected
share of fallback spends at **30.2%** with one candidate and **1.1%** with
eight.

Those extra choices add three 32-byte hashes to the witness. A fourth
hash covers the fallback. Add 18 bytes for the blind and its script
instructions and the first fast spend costs **146 extra witness bytes**
compared with a single independent SHRINCS key.

![First witnesses take an estimated 607 bytes for an independent key, 753 bytes on the fast path and 5,886 bytes on fallback. The fast path adds 128 bytes of hashes and 18 bytes for the blind.](img/witness-bytes.svg)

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
753. The pool size is part of the account's key derivation, so increasing
it creates a new account. Existing addresses keep their original candidates.

## Comparison with precomputed addresses

For many wallets, a list of independent addresses is the simpler choice.
Ten thousand P2MR output roots take just 320 kB, and the signer can send
another batch whenever it comes online to sign. Independent keys also
have the smaller first witness.

The expensive part is generating the keys. Ten thousand independent
SHRINCS keys require 10,000 stateless roots. The pool we've been using
needs four, plus 64 small stateful trees.

With a list, the question is how many addresses the wallet will issue
**between signing sessions**. If it runs out, it has to wait for the signer
before it can issue another address.

With a pool, what matters is how many distinct addresses will spend
**over the life of the account**. The wallet can keep issuing addresses
after the last anchor is taken, but every new address will need the larger
fallback witness. Spends that reveal the same fallback key are linkable.

The pool saves the most work when the wallet issues many addresses
between signing sessions and eventually spends from relatively few.

## What remains open?

Bitcoin would need P2MR and an active SHRINCS scheme under the proposed
[CHECKSIGMUX rules](https://github.com/pqc-workgroup/CHECKSIGMUX/blob/81bcdb2/leaf-version-0xc2.mediawiki).
The SHRINCS reference verifier accepts a key with a zero stateless root.
The draft does not specify that use, and its key generator produces both
roots together. Whether implementations will accept separately generated
components remains open.

The security arguments have had no independent human cryptographic review.

[Run the example](../README.md#example-usage) · [Read the spec](SPEC.md) ·
[Check the numbers](COSTS.md) · [Read the paper](../paper/hdshrincs.pdf) ·
[SHRINCS draft discussion](https://github.com/bitcoin/bips/pull/2407)
