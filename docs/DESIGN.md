# Address derivation and spending

The [README](../README.md) uses hash-only P2MR. The [paper](../paper/hdshrincs.pdf)
also analyzes an experimental native format. The table compares three address formats.
Changing the fallback changes the commitment and therefore the address.

| Format | View key in bytes | First fast witness | Fallback witness | Fallback mechanism |
|---|---:|---:|---:|---|
| Hash-only P2MR | `37 + 16(N + M)` | 753 B | 5,886 B | Stateless signature |
| P2MR with proof | `49 + 16N` | 753 B | 4,419 B | Zero-knowledge proof in a script leaf |
| Native with proof | `49 + 16N` | 683 B | 4,399 B | Zero-knowledge proof in the native format |

All three rows include Bitcoin witness framing, with eight choices and the default
`w = 16`. Remove the stack count and item length from the native row to get the
paper's 679 and 4,395 bytes. See [measurements](COSTS.md) and [proof scope](PROOFS.md).

## Eight candidate anchors per address

For address index 7, the watch-only wallet derives eight distinct indices into the
pool of `N` anchors. Each anchor is a small tree of one-time keys. The wallet derives
a separate 16-byte blind for each candidate from the chain code, address index and
candidate position. The blind hides the candidate key in the leaf commitment.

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

The signer waits for a spend before assigning an anchor. It chooses uniformly among
the candidates still free and records the assignment before it signs. Later signatures
for the same address use the next leaf of that anchor. With depth three, the four
serialized witnesses are 753, 769, 785 and 785 bytes. The fifth fast attempt raises
`RuntimeError` because that anchor is exhausted.

For a new address with no free candidate the signer raises `LookupError`. Both cases
allow an explicit fallback. The prototype has no top-up protocol. Changing `N` in the
constructor changes key derivation, so increasing it cannot extend an existing pool.

## Hash-only P2MR

[hashonly.py](../hdshrincs/hashonly.py) and [p2mr.py](../hdshrincs/p2mr.py) construct
the scripts. The w = 16 anchor signatures and the stateless signatures are the SHRINCS draft's,
made with the vendored reference implementation. [stateless.py](../hdshrincs/stateless.py) wraps
it for the fallback signature (FORS k = 10 trees of height 13, a hypertree of 5 XMSS layers of
height 9, WOTS-TW with w = 16). A fallback key is `pk_seed || sl_root || zeros(16)`. It is not
`shrincs_keygen` output, because it has no stateful part, so the wrapper writes out the stateless
branch of `shrincs_sign`. Verification is the draft's `shrincs_verify`, unchanged. The draft's
budget for this parameter set is 2^40 signatures per key.

### The leaf

Fallback leaf script, 69 bytes, a CHECKSIGMUX leaf (leaf version 0xc2) with the same template as
an option leaf:

`<blind_i> OP_DROP <FLAG_SHRINCS || pk_seed_m || stateless_root_m || zeros(16)> OP_CHECKSIG`

- It is a SHRINCS key with the stateful part disabled. The stateful-root slot is the constant
  `zeros(16)`, as the SHRINCS draft suggests for disabling a component.
- The per-address blind is pushed and dropped. It is in the leaf hash and used for nothing else.
- An option leaf is the mirror image: the stateless-root slot is `zeros(16)` and the anchor root is
  in the stateful-root slot. That zero slot is an HD-SHRINCS extension. The SHRINCS draft describes
  disabling only the stateful part (`sf_root = zeros(16)`). Its verifier accepts a zero stateless
  root, but its text does not cover one, and it requires signing keys to be `shrincs_keygen` output,
  which always has both roots. Here each component has its own key generation. Safety rests on the
  paper's "Disabled slots" assumption. [Issue #17](https://github.com/bhandras/hdshrincs/issues/17)
  tracks whether the draft will support these keys.
- The wallet has `M` stateless keys. Address `i` uses key `m = uint64be(PRF(C, "slpick", i)[:8]) mod M`.
  `pk_seed_m = PRF(C, "slseed", m)[:16]`, `blind_i = PRF(C, "slblind", i)[:16]`.
- View key: `K (1) || C (32) || N (2) || M (2) || N anchor roots || M stateless roots`, which is
  `37 + 16(N + M)` bytes. No proof root.
- CHECKSIGMUX assigns no scheme flags yet, so the SHRINCS flag (0x01) is a placeholder, as is the
  signature's sigops cost. Until a SHRINCS flag is defined and active, CHECKSIGMUX lets any
  non-empty signature pass for a key with an undefined flag: such a leaf would be anyone-can-spend.
- The signature is the draft's, over the BIP 342 message with `key_version` set to the flag,
  followed by a `hash_type` byte. CHECKSIGMUX allows stack elements of up to 6,000 bytes in its
  leaves, enough for the 5,778-byte stateless signature. The proof leaf of the other P2MR variant
  keeps leaf version 0xc0 and a hypothetical opcode (`OP_CHECKHDPROOF`).
- The SHRINCS check accepts either signature kind for the 48-byte key, as the draft's
  `shrincs_verify` does. First signature byte `0xFF` is stateless: it is checked against the
  stateless-root slot, with the stateful-root slot prepended to the message. In the fallback leaf
  that slot is `zeros(16)`, so the stateless signature signs `zeros(16) || sighash`. Any other kind is
  stateful and is checked against the stateful-root slot.

### Spends

| Spend | Stack | Serialized witness |
|---|---|---:|
| Fast | signature 548 and `hash_type`, script 69, control block 129 | 753 (497 with w = 256) |
| Fallback | stateless signature 5,777 and `hash_type`, script 69, control block 33 | 5,886 |

- Both P2MR variants use the same fast witness layout.
- The fallback spend needs no signing state. It works for a signer restored from seed and for an
  address whose anchors are all used.

## What a fallback reveals

A hash-only fallback exposes the public seed and root of one of `M` stateless keys.
A repeated key links spends across different addresses. For `F` distinct addresses
chosen independently of earlier spends and uniformly assigned keys, the expected
number of linked pairs is `F(F-1)/(2M)`. For ten addresses this is 11.25 pairs with
four keys, or about 0.70 with 64 keys. Each extra key adds 16 bytes to the view key.

A proof fallback hides the shared authority. This needs an extra verifier and stronger
assumptions. Only the single-input native format has a paper privacy argument for
that fallback. See [proof coverage](PROOFS.md) for what changes with P2MR.

## Native proof construction

The following steps use the native byte counts before Bitcoin framing. The P2MR proof
variant instead commits to a proof script and signs a leaf-specific digest.
[The lab reference](LAB.md) gives both encodings.

Parameters: pool size `N`, choices per address `K` (power of two), anchor depth `d`.

### 1. View key

The view key holds `K`, a 32-byte chain code `C`, a 16-byte fallback root `R`, and `N` anchor roots
of 16 bytes each. An anchor is the stateful part of SHRINCS on its own: a small unbalanced tree of
WOTS+C leaves, built and signed with the SHRINCS reference code. Anchor secrets and the fallback
authority `a` stay with the signer. `R = F(c, a)` with `F(k, v) = AES128_k(v) XOR v` and `c` a
public constant.

### 2. Address derivation

For address `i`, the view key holder computes:

- a salt and `K` distinct pool indices from `PRF(C, ...)`
- one option leaf per index, each hiding its anchor root behind a blind
- a fallback leaf from `y_i = F(salt_i, R)`
- the destination: a hash of the salt, the Merkle root of the `K` option leaves, and the fallback leaf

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

No signer is needed. Byte-level steps are in `LAB.md`.

### 3. Fast spend (679 bytes at K = 8)

1. The signer picks the anchor by Rule A: a function of the set of pick indices of the address, the
   set of anchors already assigned, and fresh coins. Never by leaf position (leaks pool occupancy)
   and never by anchor contents (orders the revealed seeds). The prototype picks uniformly among
   the unassigned picks.
2. It signs `D_i || message` with that anchor's next leaf.
3. The witness carries the position `j`, the salt, the anchor seed, the blind, the anchor root, the
   signature, the Merkle siblings and the fallback leaf.
4. The verifier rebuilds the leaf from the sent root, folds the path and compares with `D_i`. Then
   it checks the signature with the draft's `shrincs_verify` for the key
   `pk_seed || zeros(16) || root`. The root must be sent: the draft's message hash takes it as an
   input.

The verifier needs no view key, no pool and no index.

### 4. Fallback spend (4,395 bytes)

1. The signer opens the fallback leaf: salt, `y_i` and the option root (49 bytes).
2. It attaches a non-interactive proof that it knows `a` with `y = F(salt, F(c, a))`. The destination and
   message are absorbed into the proof transcript.
3. The verifier checks the opening against `D_i`, then the proof.

No signing state is used. The prototype proof is VOLE-in-the-Head (FAEST v3, EM-128s parameters) via
libtalos_voleith. The proof is 4,346 bytes. The size formula is `3642 + 704n` for `n` inputs sharing one proof.

#### Shared proof for several inputs

`Signer.spend_fallback_batch(indices, msg)` returns `n` openings and one proof. The cost is
`49n + 3642 + 704n` bytes.

| Inputs | Shared proof | Separate spends |
|---:|---:|---:|
| 4 | 6,654 | 17,580 |
| 16 | 15,690 | 70,320 |

A shared proof links its inputs to each other. Spending them in one transaction already does.

## Related work

The [paper](../paper/hdshrincs.pdf) compares the design with a Schnorr wallet using a
shared post-quantum backup key, NAEST and ZKPoSP. The [research log](research/NOTES.md)
records the earlier designs and the decision to move blinds out of the unused key slots.
