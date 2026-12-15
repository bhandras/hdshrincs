# Address derivation and spending

The [README wallet](../README.md) gives each address eight ways
to spend with a small signature and one way to spend without a
signing record. All nine scripts contribute to the address, so
changing even the fallback changes where the wallet receives coins.

The prototype has three formats. Start with hash-only P2MR for the
README example. The other two use an experimental proof for recovery,
either in a P2MR script or in the [paper's](../paper/hdshrincs.pdf)
native format.

| Format | View key in bytes | First fast witness | Fallback witness | Fallback mechanism |
|---|---:|---:|---:|---|
| Hash-only P2MR | `37 + 16(N + M)` | 753 B | 5,886 B | Stateless signature |
| P2MR with proof | `49 + 16N` | 753 B | 4,419 B | Zero-knowledge proof in a script leaf |
| Native with proof | `49 + 16N` | 683 B | 4,399 B | Zero-knowledge proof in the native format |

These [measurements](COSTS.md) include Bitcoin witness framing and
use eight candidates with `w = 16`. The paper omits the stack count
and item length in the native format, giving 679 and 4,395 bytes.
The [proofs](PROOFS.md) also differ across formats.

## Eight candidate anchors per address

For address 7, the watch-only wallet picks eight distinct anchors
from a pool of `N`. Each anchor is a small tree of one-time keys with
its own public seed. Another address may pick some of the same trees.

To keep the same candidate from producing the same leaf hash twice,
the wallet adds a 16-byte **blind** to each script. It derives the
blind from the chain code, address index and candidate position.

```mermaid
flowchart TD
    V[View key and address index] --> A[Eight candidate anchors]
    V --> F[One fallback key]
    A --> O[Eight blinded scripts]
    O --> T[Option tree root]
    F --> B[Blinded fallback script]
    T --> R[P2MR output]
    B --> R
```

When the signer first spends from address 7, it chooses uniformly
among the free candidates and records its choice before signing.
Every subsequent fast spend uses the next leaf of that same anchor.
At depth three, the four witnesses take 753, 769, 785 and 785 bytes.

The caller can explicitly request the fallback after either error.

| Reason the fast path failed | Exception |
|---|---|
| A new address has no free candidate | `LookupError` |
| A fifth signature would exceed the assigned anchor's four leaves | `RuntimeError` |

Increasing `N` won't replenish this pool. The signer uses `N` to
derive the keys, so a larger pool belongs to a different account.

## Hash-only P2MR

[hashonly.py](../hdshrincs/hashonly.py) and
[p2mr.py](../hdshrincs/p2mr.py) build the scripts. Both the W16
anchor signatures and the stateless signatures use the SHRINCS
reference implementation.

An ordinary call to `shrincs_keygen` produces a key with two roots.
For the fallback we need only the stateless one. The
[wrapper](../hdshrincs/stateless.py) therefore implements the
stateless branch of `shrincs_sign` directly, using the draft's
parameters. Verification still calls `shrincs_verify` unchanged.

| Component | Parameters |
|---|---|
| FORS | `k = 10` trees of height 13 |
| Hypertree | 5 XMSS layers of height 9 |
| WOTS-TW | `w = 16` |
| Draft signature budget | 2^40 signatures per stateless key |

### The view key and public seeds

The [view key](SPEC.md#1-export-a-view-key) starts with one byte
for `K`, 32 for `C` and two each for `N` and `M`. Next come the
anchor roots, then the stateless roots. The entire key takes
`37 + 16(N + M)` bytes. There's no proof root.

The wallet can reconstruct every public seed from the chain code
`C`. It uses a different label for each kind of key, so even
anchor 2 and stateless key 2 get separate seeds.

| Key | Public seed | Root |
|---|---|---|
| Anchor `a` | `PRF(C, "pkseed", u32(a))[:16]` | Anchor root number `a` |
| Stateless key `m` | `PRF(C, "slseed", u32(m))[:16]` | Stateless root number `m` |

SHRINCS uses the public seed in every hash in a key's trees.
Giving each key its own seed keeps those hashes separate, just as
if the signer had generated the keys independently.

The same key can appear in many addresses. About `K/N` of addresses
include a given anchor and about `1/M` include a given stateless
key. Addresses that share a key use the same public seed and root
but different blinds, so their script hashes differ.

A spend reveals just the key it uses. An anchor's public seed
appears only in spends from the one address that claimed it.
A stateless key's seed appears in every fallback that uses that
key, which [links those spends](#what-a-fallback-reveals).

### The leaf

Both kinds of script use the same 69-byte CHECKSIGMUX template
(leaf version `0xc2`). The fallback script looks like this.

`<blind_i> OP_DROP <FLAG_SHRINCS || pk_seed_m || stateless_root_m || zeros(16)> OP_CHECKSIG`

The script pushes the blind and immediately drops it. The blind
affects the leaf hash but leaves the stack unchanged for the
signature check.

In the fallback key, `pk_seed || sl_root || zeros(16)`, the zero
root disables stateful signing as the draft suggests. An option
leaf does the reverse. It carries an anchor root in the stateful
slot and sets the stateless slot to `zeros(16)`.

**The second case remains open.** The reference verifier accepts
a zero stateless root, but the draft only describes disabling the
stateful component (`sf_root = zeros(16)`). It also requires signing
keys from `shrincs_keygen`. HD-SHRINCS generates the components
separately and relies on the paper's “Disabled slots” assumption.

#### How the wallet picks a fallback key

For address `i` the wallet derives three values.

| Value | Derivation |
|---|---|
| Index among `M` stateless keys | `m = uint64be(PRF(C, "slpick", i)[:8]) mod M` |
| Public seed | `pk_seed_m = PRF(C, "slseed", m)[:16]` |
| Blind | `blind_i = PRF(C, "slblind", i)[:16]` |

#### What the verifier checks

The wallet signs the BIP 342 message with `key_version` set to the
scheme flag, then appends one `hash_type` byte to the signature.
The stateless signature plus that byte takes 5,778 bytes, within
the proposed 6,000-byte limit for CHECKSIGMUX stack elements.

For either 48-byte key, `shrincs_verify` reads the first signature
byte to decide which root to check.

- `0xFF` selects the stateless root. The verifier prepends the
  stateful root to the message, so a fallback signs
  `zeros(16) || sighash`.
- Other values select the stateful root.

The CHECKSIGMUX draft hasn't assigned scheme flags yet. The lab
uses `0x01` for SHRINCS and a provisional signature cost. Under
the draft rules, any non-empty signature passes for an undefined
flag. **Anyone could spend these outputs** until a SHRINCS flag is
defined and active.

The other P2MR variant uses leaf version `0xc0` and a hypothetical
opcode (`OP_CHECKHDPROOF`) for its proof leaf.

### Spends

| Spend | Stack | Serialized witness |
|---|---|---:|
| Fast | signature 548 and `hash_type`, script 69, control block 129 | 753 (497 with w = 256) |
| Fallback | stateless signature 5,777 and `hash_type`, script 69, control block 33 | 5,886 |

Both P2MR variants have the same fast witness layout. In the
hash-only wallet, the fallback works even when the signer has lost
its state or the address has no available anchor.

## What a fallback reveals

A hash-only fallback reveals the public seed and root of one of
`M` stateless keys. If two addresses reveal the same key, anyone
can link the spends.

Take ten distinct addresses that all fall back. With four stateless
keys, expect 11.25 linked pairs among the 45 possible pairs. With
64 keys the expectation drops to about 0.70. Each extra key adds
16 bytes to the view key.

More generally, for `F` distinct addresses the expected number of
linked pairs is `F(F-1)/(2M)`. This assumes independent, uniform key
assignments and addresses chosen independently of earlier spends.

A proof can hide the shared fallback authority, at the cost of
another verifier and stronger assumptions. The paper's privacy
argument for this fallback covers only the single-input native
format. See [proof coverage](PROOFS.md) for the limits on P2MR.

## Native proof construction

The native format uses a pool of `N` anchors of depth `d` and gives
each address `K` choices, where `K` is a power of two. The sizes
below exclude Bitcoin framing. In the P2MR proof variant the wallet
commits to a proof script and signs a digest specific to that leaf.
The [lab reference](LAB.md) gives both encodings.

### 1. View key

The signer keeps the anchor secrets and the fallback authority `a`.
It publishes `K`, a 32-byte chain code `C`, a 16-byte fallback root
`R` and `N` anchor roots of 16 bytes each. As in the hash-only
wallet, the viewer can derive the public seed for anchor `t` as
`PRF(C, "pkseed", u32(t))[:16]`, so the view key omits the seeds.

Each anchor is the stateful part of SHRINCS, a small unbalanced tree
of WOTS+C leaves built and signed with the reference code. To get
the fallback root, compute `R = F(c, a)` with public constant `c`
and `F(k, v) = AES128_k(v) XOR v`.

### 2. Address derivation

The watch-only wallet uses `PRF(C, ...)` to derive a salt and `K`
distinct pool indices for address `i`. It blinds each selected anchor
root in a separate option leaf and computes a fallback leaf from
`y_i = F(salt_i, R)`.

Hashing the salt, the option tree root and the fallback leaf gives
the destination. The signer can stay offline throughout.

```mermaid
flowchart TD
    S[salt s_i] --> D
    subgraph OPT[K option leaves]
        L0[leaf 0: pkseed, anchor root, blind]
        L1[leaf 1]
        LK[leaf K-1]
    end
    L0 --> MR[Merkle root]
    L1 --> MR
    LK --> MR
    MR --> D[destination D_i = SHA-256 of s_i, Merkle root, fallback leaf]
    FB[fallback leaf: s_i, y_i] --> D
```

### 3. Fast spend (679 bytes at K = 8)

1. Choose an anchor under **Rule A**. The choice may depend only on
   the set of candidate indices, the set of assigned anchors and
   fresh randomness. Choosing by position can reveal pool occupancy.
   Choosing by key contents can bias the order of revealed seeds.
   The prototype samples uniformly among free candidates.
2. Sign `D_i || message` with the anchor's next leaf.
3. Send the position `j`, salt, the anchor's public seed, blind,
   anchor root, signature, Merkle siblings and fallback leaf in the
   witness.

The verifier rebuilds the leaf, follows the path and checks the
result against `D_i`. It then calls `shrincs_verify` with the key
`pk_seed || zeros(16) || root`. The witness has to carry the root
because the draft uses it in the message hash. The verifier needs
no view key, pool or address index.

### 4. Fallback spend (4,395 bytes)

The signer opens the fallback leaf with the salt, `y_i` and the
option root (49 bytes). It proves knowledge of `a` satisfying
`y = F(salt, F(c, a))` without using any signing state. The proof
transcript includes both destination and message.

The verifier checks the opening against `D_i` before checking the
proof. For one input the non-interactive proof takes 4,346 bytes.
The prototype uses libtalos_voleith's VOLE-in-the-Head implementation
with FAEST v3, EM-128s parameters.

#### Shared proof for several inputs

`Signer.spend_fallback_batch(indices, msg)` returns `n` openings and
one proof. The proof takes `3642 + 704n` bytes. With the openings,
the total comes to `49n + 3642 + 704n` bytes.

| Inputs | Shared proof | Separate spends |
|---:|---:|---:|
| 4 | 6,654 | 17,580 |
| 16 | 15,690 | 70,320 |

A shared proof links its inputs to each other. Spending them in one transaction already does.

## Related work

The [paper](../paper/hdshrincs.pdf) compares the design with a Schnorr wallet using a
shared post-quantum backup key, NAEST and ZKPoSP. The [research log](research/NOTES.md)
records the earlier designs and the decision to move blinds out of the unused key slots.
