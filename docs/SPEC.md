# HD-SHRINCS lab format

**Status: lab-v1, will change.** Derived from `hdshrincs/pool.py`. If this file and the code
disagree, the code is right and this file is a bug. Research prototype, not for funds.

All integers are big-endian. `||` is concatenation. `[x]` is one byte. `u32(i)` is `i` as 4 bytes,
`0 <= i < 2^32`.

## 1. Constants and primitives

| Name | Value |
|---|---|
| `TAG` | `b"shrincs-hd-pool/lab-v1/"` |
| `CHAINS` | 32 (w = 16 set; the w = 256 set has 16, see "Anchor parameter sets") |
| `W` | 16 (w = 16 set; 256 for the other set) |
| `TARGET` | 240 (target digit sum, w = 16 set; 2040 for w = 256) |
| `FAST` | `0x00` (also the kind byte of the w = 16 set) |
| `FALLBACK` | `0x01` |
| `INNER` | `b"hd-lab/root/v1!\0"` (16 bytes). Must equal `inner_key` in `hdshrincs/zk/proof.c`. |

Definitions, as coded:

| Name | Definition | Output |
|---|---|---|
| `prf(key, label, parts...)` | `HMAC-SHA256(key, TAG \|\| label \|\| "/" \|\| parts)` | 32 B |
| `h16(label, parts...)` | `SHA-256(TAG \|\| label \|\| "/" \|\| parts)[:16]` | 16 B |
| `dest(salt, opt_root, fb_leaf)` | `SHA-256(TAG \|\| "dest/" \|\| salt \|\| opt_root \|\| fb_leaf)` | 32 B |
| `H_msg(pkseed, q, r, ctr, msg)` | `SHA-256(TAG \|\| "Hmsg/" \|\| pkseed \|\| [q] \|\| r \|\| ctr(2) \|\| msg)[:16]`, digits for w = 16: the 16 high nibbles of the bytes in order, then the 16 low nibbles in order. 32 digits. The w = 256 set uses another label and digit rule, see "Anchor parameter sets". | 32 digits (w = 16) |
| `F(k, v)` | `AES128_k(v) XOR v`, both 16 B, via `zk.f` | 16 B |

`F` without the proof library (stand-in): `h16("Fzk", k, v)`. Addresses differ between the two.
Run `./build.sh` to get the real `F`.

Anchor hashes, all `h16` with these labels:

| Use | Call |
|---|---|
| Chain step | `h16("F", pkseed, [q, c, s], x)` (w = 16 labels. The w = 256 set uses `F256`, `T256`, `Hmsg256`.) |
| WOTS public key | `h16("T", pkseed, [q], chain_tops)` |
| Anchor tree node | `h16("H", pkseed, [j], left, right)` |
| Option leaf | `h16("opt", salt, [j], pkseed, anchor_root, blind)` |
| Option tree node | `h16("node", salt, [depth], u32(n), left, right)` |
| Fallback leaf | `h16("fb", salt, y)` |

## 2. View key

Size: `49 + 16N` bytes.

| Offset | Length | Field |
|---:|---:|---|
| 0 | 1 | `K` |
| 1 | 32 | chain code `C` |
| 33 | 16 | fallback root `R` |
| 49 + 16t | 16 | anchor root `T_t`, for `t` in `0..N-1` |

Decode rejects `len < 65` or `(len - 49) % 16 != 0`. `N` is implied by the length.

## 3. Signer secrets

From a 32-byte seed, `n` anchors, `k` choices, depth `d`, account number:

| Value | Derivation |
|---|---|
| master `m` | `prf(seed, "account", u32(account), u32(n), [k, d])` for the w = 16 set. For another set the kind byte is appended: `... [k, d] \|\| [kind]` (see "Anchor parameter sets"). |
| chain code `C` | `prf(m, "chain")` |
| authority `a` | `prf(m, "authority")[:16]` |
| fallback root `R` | `F(INNER, a)` |
| anchor secret `sk_t` | `prf(m, "anchor", u32(t))` |
| anchor `pkseed_t` | `prf(C, "pkseed", u32(t))[:16]` |

Parameter rules: seed is 32 bytes, `K` is a power of two, `1 <= K <= N`. The verifier accepts at most
10 levels, so `K <= 1024`.

## 4. Anchor (stateful signature)

An anchor has `d + 1` one-time leaves `q = 0..d`. It is an unbalanced tree: leaf `q` hangs off a spine
node `j = q`.

- WOTS secret for chain `c` of leaf `q`: `prf(sk, "wots", [q, c])[:16]`.
- Chain value after `steps` steps from `start`: apply the chain step for `s = start .. start+steps-1`.
- WOTS public key: tops of all chains after `W - 1` steps (15 for w = 16), hashed with `"T"`.
- Randomizer: `r = prf(sk, "r", [q], msg)[:16]`.
- Signing grinds `ctr` from 0 to 65535 until the digits of `H_msg` sum to the target (240 for w = 16). Failure raises an error.
- Tree: `rest[d]` is the last leaf. For `j = d-1 .. 0`: `rest[j] = H(pkseed, j, leaf_j, rest[j+1])`.
  The anchor root is `rest[0]`.

Stateful signature layout for w = 16, `q`-th signature (548 + 16q bytes for `q < d`). The w = 256
layout is in "Anchor parameter sets".

| Offset | Length | Field |
|---:|---:|---|
| 0 | 1 | kind byte (`FAST`, `0x00`, for w = 16) |
| 1 | 16 | randomizer `r` |
| 17 | 1 | leaf index `q` |
| 18 | 2 | counter `ctr` |
| 20 | 512 | 32 chain values, 16 B each |
| 532 | 16 min(q+1, d) | auth nodes: `rest[q+1]` (omitted if `q = d`), then `leaf_{q-1} .. leaf_0` |

Root recomputation (`anchor_root_from_sig`): the kind byte selects the parameter set. Reject if it is
unknown, the signature is too short, the tail is not a multiple of 16, or the auth count is not `q`
or `q+1`. Complete the chains from digit `d_c` to `W - 1`, hash to the WOTS public key (reject if the
digit sum is not the target). If there are `q+1` auth nodes,
combine the leaf with `auth[0]` as `H(pkseed, q, node, auth[0])`. Then for `j = q-1 .. 0` take
`H(pkseed, j, leaf_j, node)` with `leaf_j` from the remaining auth nodes.

## 5. Address derivation

Input: view key, index `i`. No signer needed.

1. `salt = prf(C, "salt", u32(i))[:16]`.
2. `blind_j = prf(C, "blind", u32(i), [j])[:16]` for `j = 0..K-1`.
3. Picks. For `ctr = 0, 1, ...`: `a = int(prf(C, "pick", u32(i), u32(ctr))[:8]) mod N`. Append `a` if it is
   new. Stop at `min(K, N)` picks. The order of picks is the leaf position `j`.
4. `pkseed(a) = prf(C, "pkseed", u32(a))[:16]`.
5. `leaf_j = h16("opt", salt, [j], pkseed(a_j), T_{a_j}, blind_j)`.
6. `y = F(salt, R)`. The salt is the AES key of the outer step. There is no separate `x`.
   `fb_leaf = h16("fb", salt, y)`.
7. `opt_root` = fold of the `K` leaves. Level 0 is the leaves. At depth `dp`, parent `n` is
   `h16("node", salt, [dp], u32(n), level[2n], level[2n+1])`. Repeat until one value remains. For
   `K = 1` the root is the leaf.
8. `D_i = dest(salt, opt_root, fb_leaf)`. This is the 32-byte destination.

## 6. Fast witness

`levels = log2(K)`. Total length: `3 + 48 + (532 + 16 min(q+1, d)) + 16(levels + 1)` for w = 16. For w = 256
replace 532 with 276 (see "Anchor parameter sets").

Layout for w = 16, `K = 8`, first signature (`q = 0`):

| Offset | Length | Field |
|---:|---:|---|
| 0 | 1 | `FAST` |
| 1 | 1 | position `j` |
| 2 | 1 | `levels` (3) |
| 3 | 16 | `salt` |
| 19 | 16 | anchor `pkseed` |
| 35 | 16 | `blind_j` |
| 51 | 548 | stateful signature (section 4), on `D_i \|\| msg` |
| 599 | 48 | Merkle siblings, bottom level first (`levels` x 16 B) |
| 647 | 16 | `fb_leaf` |
| **Total** | **663** | |

At depth three, successive native witnesses at K = 8 use 663, 679, 695 and 695 bytes.

## 7. Fallback witness

| Offset | Length | Field |
|---:|---:|---|
| 0 | 1 | `FALLBACK` |
| 1 | 16 | `salt` |
| 17 | 16 | `y` |
| 33 | 16 | `opt_root` |
| 49 | 4,346 | proof |
| **Total** | **4,395** | |

The opening is 49 bytes (`pool.OPENING`).

The proof is for the relation: public pairs `(x_j, y_j)`, secret 16-byte `a`, with
`R = F(INNER, a)` and `y_j = F(x_j, R)` for every `j`. For an address, `x_j` is its salt. Measured
size is `3642 + 704n` bytes for `n` pairs sharing one authority. Here `n = 1`. The witness inside
the proof is `96 + 64n` bytes. The 48-byte library header is not sent. The verifier rebuilds it
from the circuit and the parameter set. The verifier rejects a proof whose length is not exactly
`3642 + 704n`.

Proof context (Fiat-Shamir): `TAG || "fallback/" || [n] || D_1 .. D_n || msg`
(`pool._fallback_context`). The engine hashes
`SHA-256(D_ENGINE || len(statement) as 2 bytes || statement || context)` as the label, where
`statement = x_1 || y_1 || .. || x_n || y_n` and
`D_ENGINE = b"shrincs-hd-pool/lab-v1/vole-f5cd17b-em128s-v3/"`. The engine accepts 1 to 32 pairs
(`zk.MAX_PAIRS`). Proof buffer limit is 65,536 bytes.

## 8. Verification

### 8.1 Fast path: `verify(dest, msg, wit)`

No view key, no pool, no index.

1. Reject if `len(dest) != 32`, `len(wit) < 50`, or `wit[0] != FAST`.
2. `j = wit[1]`, `levels = wit[2]`. Reject if `levels > 10`, `j >> levels != 0`, or
   `len(wit) < 51 + 16(levels + 1)`.
3. Read `salt`, `pkseed`, `blind` at offsets 3, 19, 35. Let `tail = 16(levels + 1)`. The signature is
   `wit[51 : -tail]`. The path is `wit[-tail:]`.
4. Recompute `root = anchor_root_from_sig(sig, pkseed, dest || msg)`. Reject on failure. The root is
   never read from the witness.
5. `node = h16("opt", salt, [j], pkseed, root, blind)`.
6. For `depth = 0 .. levels-1`: `sib = path[16*depth : 16*depth+16]`. If bit `depth` of `j` is 0,
   the pair is `(node, sib)`, else `(sib, node)`. `node = h16("node", salt, [depth], u32(j >> (depth+1)), pair)`.
7. Accept iff `dest(salt, node, path[-16:]) == dest` (constant-time compare).

### 8.2 Fallback: `verify_fallback(dest, msg, wit)`

1. Reject if the proof library is not built.
2. Split `wit` into `opening = wit[:49]` and `proof = wit[49:]`. This is `verify_fallback_batch`
   with one destination.
3. Reject if `len(opening) != 49`, `opening[0] != FALLBACK`, or `len(dest) != 32`.
4. Read `salt, y, opt_root` at offsets 1, 17, 33. Reject unless
   `dest(salt, opt_root, h16("fb", salt, y)) == dest`. The statement pair is `(salt, y)`.
5. Verify `proof` for the pair with context `TAG || "fallback/" || [1] || dest || msg`. Reject if
   the proof length is not 4,346.
6. Accept iff the proof verifies.

### 8.3 Shared proof: `verify_fallback_batch(dests, msg, openings, proof)`

1. Reject if the proof library is not built, if `n = len(dests)` is not in `1..32`, or if
   `len(openings) != n`.
2. Check every opening against its destination as in 8.2 steps 3 and 4. Reject if any fails.
3. Verify `proof` for the `n` pairs, in order, with context
   `TAG || "fallback/" || [n] || D_1 .. D_n || msg`. Reject if the proof length is not `3642 + 704n`.
4. Accept iff the proof verifies.

## Shared proof

`Signer.spend_fallback_batch(indices, msg)` returns `(openings, proof)`. One proof covers `n`
fallback inputs of one wallet.

| Item | Value |
|---|---|
| Openings | `49n` bytes |
| Proof | `3642 + 704n` bytes |
| Total | `49n + 3642 + 704n` bytes |
| 4 inputs | 6,654 bytes (4 separate spends: 4 x 4,395 = 17,580) |
| 16 inputs | 15,690 bytes |

- The context binds `n`, the order of the destinations and the message. Reordering or dropping an
  input fails verification.
- A shared proof links its inputs to each other. Spending them in one transaction already does.
- A batch proof appended to a single opening fails `verify_fallback`.

## 9. Signer state rules

| Rule | Reason |
|---|---|
| One anchor serves one address. | A root revealed twice links the two spends. Any `N+1` fast spends share an anchor. |
| Rule A: a new address takes its anchor as a function of the set of its pick indices, the set of assigned anchors and fresh coins. The prototype picks uniformly among the unassigned picks. | Never by leaf position: a "first free" rule makes `j = 0` likely in a fresh wallet and unlikely in a used one, which leaks pool occupancy. Never by anchor contents: a rule such as "smallest unused pkseed" orders the revealed seeds. Test: `test_revealed_position_is_uniform`. |
| A caller may pass `anchor=` to follow its own plan. | The plan must obey Rule A. |
| A fee bump reuses the address's anchor and signs with its next leaf. | The anchor is already linked to the address. The last two leaves have equal path length. |
| An anchor with `d + 1` leaves allows `d + 1` signatures. | The next one raises an error. |
| An address with no free pick must use the fallback. | `spend` raises `LookupError`. |
| After a restore from seed alone (`Signer(..., restored=True)`), the fast path is disabled. | Used leaves are not in the seed. Reusing a leaf is unsafe. Only `spend_fallback` and `spend_fallback_batch` work. |
| A new pool after restore needs randomness that is not in the seed. | Generating a new pool is not implemented. A new account number from the same seed is safe only if it never signed on any device. |
| A signer made from an old copy of the state is a restored signer. | Leaves used after the copy was taken are unknown to it. |
| One signing device per seed. | Two devices do not share state. |
| State is in memory only. | A real signer must write state durably before signing. |

## 10. Deviations from the SHRINCS draft

- `H_msg` is keyed by `pkseed` but not by the root. The verifier recomputes the root and never
  receives it, so it cannot be an input.
- Tweak encodings are simplified: the chain step, WOTS public key and tree node use the `h16` calls
  in section 1, not the draft's address encoding.
- The byte layout of the stateful signature of the default set follows SHRINCS (`n = 16`, `w = 16`,
  32 chains, target sum 240, unbalanced tree), so sizes are comparable. The w = 256 set is not in
  the draft. The code is not the reference implementation.
- There is no SHRINCS stateless part in the anchor. The stateless path is replaced by the proof-based
  fallback.
- Anchors are independent small trees, one per pool entry, not one SHRINCS key.
- In the P2MR encoding an option-leaf key has `sl_root = zeros(16)`. The draft describes disabling
  only the stateful part. Keys are not `shrincs_keygen` output.

## Anchor parameter sets

The anchor one-time signature (WOTS+C) has two parameter sets. `Signer(..., wots=pool.W256)` selects
the second. The default is `W16`. Source: `Wots`, `W16`, `W256`, `WOTS` in `hdshrincs/pool.py`.

W256 is a different signature scheme, not a SHRINCS parameter set. The SHRINCS draft fixes
`WOTS_C_CHAIN_BITS = 4` and reads the first signature byte as a leaf height, not as a parameter
selector, so no SHRINCS verifier accepts a W256 signature. Choosing W256 in a wallet cannot make it
valid under the draft. On-chain use needs rules of its own: a separately specified and activated
CHECKSIGMUX scheme flag, or an amendment to the draft before it is deployed. Either must specify
the encoding, the domain separation and the verification cost, and review the security of the
parameter set. It is the second option, after the proof fallback, that needs rules beyond SHRINCS.

| | `W16` (default) | `W256` |
|---|---:|---:|
| Kind byte | `0x00` | `0x02` |
| Digit bits | 4 | 8 |
| Chains | 32 | 16 |
| Chain length (steps) | 15 | 255 |
| Target digit sum | 240 | 2040 |
| Stateful signature, `q = 0` | 548 bytes | 292 bytes |
| Additional bytes per leaf before the last | 16 | 16 |
| Additional bytes for the final leaf | 0 | 0 |
| Label suffix | none | `256` (`F256`, `T256`, `Hmsg256`) |

The label suffix keeps the hash values of the two sets apart.

### Digit rule

`digest = H_msg(...)`, the 16 bytes of the SHA-256 output.

| Set | Digits |
|---|---|
| `W16` | 32 digits: the 16 high nibbles in byte order, then the 16 low nibbles in byte order |
| `W256` | 16 digits: the 16 bytes in order, each byte is one digit |

Signing grinds `ctr` until the digits sum to the target. Expected trials: 65.7 for `W16`, 748.0 for
`W256`.

### W256 signature layout

`q`-th signature, `292 + 16q` bytes for `q < d` (first leaf, `q = 0`: 292 bytes):

| Offset | Length | Field |
|---:|---:|---|
| 0 | 1 | kind byte `0x02` |
| 1 | 16 | randomizer `r` |
| 17 | 1 | leaf index `q` |
| 18 | 2 | counter `ctr` |
| 20 | 256 | 16 chain values, 16 B each |
| 276 | 16 min(q+1, d) | auth nodes, as in section 4 |

For `q = 0`, `q < d`: the one auth node at offset 276 is `rest[1]`. Total 292.

The fast witness (section 6) grows or shrinks by the same amount: 407 bytes for `K = 8`, first leaf
(411 serialized with length prefixes).

### How the verifier picks the set

`anchor_root_from_sig` reads the first byte of the signature and looks it up in `WOTS`.

- `0x00`: `W16`. `0x02`: `W256`.
- Any other value: reject.
- Then the length rule is `1 + 16 + 1 + 2 + 16 * chains + 16m`, with `m` auth nodes, `m` in `{q, q+1}`.

Nothing else in the witness formats changes. The native fast witness and the P2MR stack have the same
fields.

### Account derivation

For a non-default set the kind byte is appended to the master derivation:

`m = prf(seed, "account", u32(account), u32(n), [k, d] || [kind])`

For `W16` nothing is appended. The same seed with `W256` therefore gives a different `m`, different
anchors and different addresses.

## P2MR encoding (lab-v1)

Source: `hdshrincs/p2mr.py`. Tests: `tests/test_p2mr.py`. Example: `examples/05_p2mr.py`.

The same address, expressed as a BIP 360 (draft v0.13.0) script tree. Both opcodes are
HYPOTHETICAL. `OP_CHECKSHRINCS` (`0xBB`) and `OP_CHECKHDPROOF` (`0xBC`) sit in BIP 342 OP_SUCCESS
slots and do not exist. The verifier here is a template matcher, not a script interpreter. This
encoding is separate from the native format in sections 5 to 8.

### Leaf scripts

Option leaf, 68 bytes: `<blind> OP_DROP <pk_seed || zeros(16) || anchor_root> OP_CHECKSHRINCS`.
One per pick `j`, with `a = picks[j]`:

| Offset | Bytes | Field |
|---:|---:|---|
| 0 | 1 | `0x10` (push 16) |
| 1 | 16 | `blind = blinds[j]` |
| 17 | 1 | `0x75` `OP_DROP` |
| 18 | 1 | `0x30` (push 48) |
| 19 | 16 | `pk_seed = view.pkseed(a)` |
| 35 | 16 | `zeros(16)` (stateless-root slot, disabled) |
| 51 | 16 | `root = view.anchors[a]` (stateful-root slot) |
| 67 | 1 | `0xBB` `OP_CHECKSHRINCS` |

The 48-byte push has the layout of a SHRINCS key `pk_seed || sl_root || sf_root`. The unused slot
is the public constant `zeros(16)`. The SHRINCS draft describes disabling only the stateful part
this way (`sf_root = zeros(16)`). A zero stateless root is an HD-SHRINCS extension: the draft's
`shrincs_verify` accepts the key, but the draft's text does not cover it, and the draft requires a
signing key to be `shrincs_keygen` output, which always has both roots. Option-leaf and
fallback-leaf keys are made by per-component key generation instead (section 3, "Hash-only mode on
P2MR"). Its security rests on the "Disabled slots" assumption of the paper. The blind
is a per-address nonce. It is pushed and dropped: it is in the leaf hash and used for nothing else.
It is not in a root slot, so a view-key holder has one target per seed, not one per leaf.

Fallback leaf, 34 bytes:

| Bytes | Field |
|---:|---|
| 1 | `0x20` (push 32) |
| 16 | `x = prf(chain, "p2mr-x", u32(i))[:16]` |
| 16 | `y = F(x, fb_root)` |
| 1 | `0xBC` `OP_CHECKHDPROOF` |

### Tree and hashing

- `leaf_hash(s) = tagged_hash("TapLeaf", [0xC0] || varint(len(s)) || s)`.
- `branch(a, b) = tagged_hash("TapBranch", min(a, b) || max(a, b))`, children sorted
  lexicographically.
- `options_root` is the balanced Merkle root over the `K` option leaf hashes in order of `j`.
- `root = branch(options_root, leaf_hash(fallback_script))`.
- Option leaves are at depth `1 + log2 K` (4 at K = 8). The fallback leaf is at depth 1.
- scriptPubKey: `[0x52][0x20] || root`. Witness version 2, the root is the program. No internal key.
- `K` must be a power of two (the signer already requires it).

### Signed message

`signed_msg(leaf, msg) = tagged_hash("HdShrincs/p2mr/lab-v1", leaf || msg)`. It stands in for the
BIP 342 sighash, which commits to the leaf hash. `msg` is the caller's transaction digest, for
example `bitcoin.sighash`.

### Witness stacks

Script path, in order: script inputs, leaf script, control block. Control block: `[0xC1]` then 32
bytes per path element, from the leaf up to the root.

| Path | Item | Bytes | With length prefix |
|---|---|---:|---:|
| Fast, K = 8, w = 16 | signature (first use of an anchor) | 548 | 551 |
| | option script | 68 | 69 |
| | control block `1 + 4 * 32` | 129 | 130 |
| | stack count | | 1 |
| | **witness** | | **751** |
| Fast, after one fee bump, w = 16 | signature | 564 | 567 |
| | **witness** | | **767** |
| Fallback | proof | 4,346 | 4,349 |
| | fallback script | 34 | 35 |
| | control block `1 + 32` | 33 | 34 |
| | stack count | | 1 |
| | **witness** | | **4,419** |

At depth three the four fast witnesses take 751, 767, 783 and 783 bytes. With the
w = 256 set the first-use signature is 292 bytes and the P2MR fast witness is 495 bytes (K = 8).

### Spending

- Fast: `signer._take(i, anchor)` picks and records the anchor (same rule as `Signer.spend`, section
  9). Signature `= anchor.sign(signed_msg(leaf, msg))`. Stack `[signature, script, control]`.
- Fallback: proof `= zk.prove([(x, y)], authority, TAG || "p2mr-fallback/" || leaf || msg)`.
  Stack `[proof, script, control]`. Needs `./build.sh`.

### Verifier: `verify(script_pubkey, msg, stack)`

No view key. Steps:

1. `script_pubkey` is 34 bytes, `0x52 0x20 <program>`.
2. The stack has exactly 3 items.
3. Control block: byte 0 is `0xC1`, the rest is a multiple of 32 bytes, at most 128 elements.
4. `leaf = leaf_hash(script)`. Fold the path with `branch`. Compare with the program in constant
   time.
5. Match the script against the two templates only.
   - 68 bytes, starts `0x10`, `script[17] = 0x75`, `script[18] = 0x30`, ends `0xBB`: `anchor_root_from_sig(sig, pk_seed, signed_msg(leaf, msg))`
     must equal the root in the script.
   - 34 bytes, starts `0x20`, ends `0xBC`: `zk.verify([(x, y)], proof, context)` with
     `context = TAG || "p2mr-fallback/" || leaf || msg`.
   - Any other script: reject.

2026-12-13: key leaves changed from 50 to 68 bytes. The blind moved out of the root slot into
`<blind> OP_DROP`, and the unused slot is `zeros(16)`. Addresses from before this change are not
compatible.

## Hash-only mode on P2MR

Source: `hdshrincs/hashonly.py`, `hdshrincs/stateless.py`. Tests: `tests/test_hashonly.py`. Example:
`examples/06_hash_only.py`.

The same P2MR tree layout as above uses a SHRINCS fallback key. This changes the root and address. Only
`OP_CHECKSHRINCS` (`0xBB`, HYPOTHETICAL) is needed. No proof, no AES, no `OP_CHECKHDPROOF`. The
verifier is `p2mr.verify`, which now also accepts the stateless signature kind. Option leaves,
tree, hashing, `signed_msg` and the fast witness are as in "P2MR encoding (lab-v1)".

### View key

`hashonly.View.encode()`. Big-endian counts. `N` is the number of anchors, `M` the number of
stateless keys.

| Offset | Length | Field |
|---:|---:|---|
| 0 | 1 | `K` |
| 1 | 32 | chain code `C` |
| 33 | 2 | `N` |
| 35 | 2 | `M` (at least 1) |
| 37 | 16N | anchor roots |
| 37 + 16N | 16M | stateless roots |

Total `37 + 16(N + M)` bytes. There is no fallback root. Decode rejects any other length and `M = 0`.

### Derivations

`PRF` is `pool.prf`. `u32` is a 4-byte big-endian integer.

| Value | Definition |
|---|---|
| key index of address `i` | `m = int(PRF(C, "slpick", u32(i))[:8], big-endian) mod M` |
| `pk_seed_m` | `PRF(C, "slseed", u32(m))[:16]` |
| `blind_i` | `PRF(C, "slblind", u32(i))[:16]` |
| stateless secret seed `sk_seed_m` | `PRF(s, "sl-seed", u32(m))[:16]`, `s` the account secret of the pool signer |
| stateless PRF key `sk_prf_m` | `PRF(s, "sl-prf", u32(m))[:16]` |
| stateless root `root_m` | top XMSS tree root of the key `(sk_seed_m, sk_prf_m, pk_seed_m)` |

`pk_seed_m` is public and derived from `C`, so the view key holder can rebuild every fallback leaf
from the `M` stateless roots.

### Fallback leaf

68 bytes, the same template as the option leaf:
`<blind_i> OP_DROP <pk_seed_m || stateless_root_m || zeros(16)> OP_CHECKSHRINCS`.

| Offset | Bytes | Field |
|---:|---:|---|
| 0 | 1 | `0x10` (push 16) |
| 1 | 16 | `blind_i` |
| 17 | 1 | `0x75` `OP_DROP` |
| 18 | 1 | `0x30` (push 48) |
| 19 | 16 | `pk_seed_m` |
| 35 | 16 | `root_m` (stateless-root slot) |
| 51 | 16 | `zeros(16)` (stateful-root slot, disabled) |
| 67 | 1 | `0xBB` `OP_CHECKSHRINCS` |

The 48-byte push has the layout of a SHRINCS key `pk_seed || sl_root || sf_root`. The stateful part
is disabled with the constant `zeros(16)`, as the SHRINCS draft suggests. The blind is pushed and
dropped. An option leaf is the mirror image: its stateless-root slot (offset 35) is `zeros(16)` and
its anchor root is in the stateful slot (offset 51). That zero stateless slot is the HD-SHRINCS
extension described in "P2MR encoding": the draft describes only the zero stateful slot used here.

Tree: `root = branch(options_root, leaf_hash(fallback_script))`, as before. The fallback leaf is at
depth 1.

### `OP_CHECKSHRINCS` dispatch

For a 68-byte script that starts `0x10`, has `0x75` at offset 17 and `0x30` at offset 18, and ends
`0xBB`, with `pk_seed = script[19:35]`, `sl_root = script[35:51]`, `sf_root = script[51:67]`,
`signed = signed_msg(leaf, msg)`:

| First signature byte | Kind | Check |
|---|---|---|
| `0xFF` | stateless | `stateless.verify(pk_seed, sl_root, sf_root || signed, sig)` |
| anything else | stateful | the anchor root recomputed from `sig`, `pk_seed` and `signed`, must equal `sf_root` |

This is the SHRINCS draft's `shrincs_verify` rule: the verifier prepends the stateful-root slot to
the message of a stateless signature. In the fallback leaf that slot holds `zeros(16)`, so
the stateless signature signs `zeros(16) || signed_msg`. An option leaf accepts a stateless signature
only if its recomputed root is `zeros(16)`, and a fallback leaf accepts a stateful signature only
if its recomputed root is `zeros(16)`. Either is a 128-bit hash search with one target per seed.

### Message covered by the stateless signature

`zeros(16) || signed_msg(leaf_hash, msg)`, with `signed_msg(leaf, msg) = tagged_hash("HdShrincs/p2mr/lab-v1", leaf || msg)`
and `leaf_hash` the leaf hash of the fallback script. 16 + 32 = 48 bytes. The first 16 bytes are the
stateful-root slot, which is the constant. The blind is not signed; it is bound by the leaf hash.

### Witness

Stack `[signature, script, control block]`.

| Item | Bytes | With length prefix |
|---|---:|---:|
| stateless signature | 5,777 | 5,780 |
| fallback script | 68 | 69 |
| control block `0xC1` + option root | 33 | 34 |
| stack count | | 1 |
| **witness** | | **5,884** |

Per input, with 41 non-witness bytes: 164 + 5,884 = 6,048 WU, 1,512.00 vB.

The fast witness is as in the P2MR section: 751 bytes, 767 after one fee bump, 495 with `W256`.

Spending: `Signer.spend_stateless(i, msg)` signs with stateless key `m`. It needs no anchor state.
`Signer.spend` is the fast path and raises `LookupError` when the signer was restored from seed or
the address has no free anchor.

### Stateless signature layout

Source: `hdshrincs/stateless.py`. 5,777 bytes.

| Offset | Length | Field |
|---:|---:|---|
| 0 | 1 | indicator `0xFF` |
| 1 | 16 | randomizer `r` |
| 17 | 2,240 | FORS: 10 trees, each a 16-byte secret value and 13 auth nodes (224 bytes) |
| 2,257 | 3,520 | hypertree: 5 XMSS signatures of 704 bytes, layer 0 first |

One XMSS signature, 704 bytes: a WOTS-TW signature of 35 chains of 16 bytes (560 bytes), then 9 auth
nodes (144 bytes). Layer 0 signs the FORS public key. Each later layer signs the root of the tree
below. The top layer (4) is tree 0. Its root is `root_m`.

| Parameter | Value |
|---|---|
| Node size `n` | 16 bytes |
| FORS trees `k` | 10 |
| FORS tree height `a` | 13 |
| Hypertree layers `d` | 5 |
| XMSS height `h'` | 9 |
| WOTS-TW `w` | 16 |
| WOTS message chains / checksum chains | 32 / 3 |
| Tree index bits | 36 (`h' x (d - 1)`) |
| Signature budget of the draft's set | 2^40 per key |

Message digest: `inner = SHA-256(TAG || "sl/Hmsg/" || r || pk_seed || root || msg)`,
`d = SHA-256(r || pk_seed || inner || 0x00000000)`. The first 17 bytes give the FORS indices (130
bits, 10 x 13), bytes 17 to 21 give the tree index mod 2^36, bytes 22 to 23 the leaf index mod 2^9.
Randomizer: `r = SHA-256(TAG || "sl/R/" || sk_prf || pk_seed || msg)[:16]`.

WOTS digits: the 16-byte node as 32 nibbles (high then low, in byte order), then the 12-bit
checksum `sum(15 - d)` as 3 nibbles.

### Deviations from the SHRINCS draft

- The stateless part is a stand-in. It is not the reference code and signatures do not interoperate.
- Address encodings (the position word in each hash) are simplified: a fixed 16-byte layout of
  layer, tree, key pair and two position words.
- Hash framing is simplified: SHA-256 with a `TAG`-prefixed label and the `pk_seed` prefix,
  truncated to 16 bytes. This is not the draft's framing.
- Message hashing and randomizer derivation are this repo's own, as above.
- Secret derivation is from the pool signer's account secret.
- The stateful part is the anchor of this repo, not one SHRINCS stateful tree per key.
- Sizes and the parameter set are the draft's: indicator, 16-byte randomizer, FORS, five XMSS
  signatures, 5,777 bytes.

## Seed from BIP39 words

`hdshrincs/bip39.py`. Hashes only.

| Step | Definition |
|---|---|
| Sentence | the words, NFKD-normalized, joined by single spaces |
| Salt | `"mnemonic" + passphrase`, NFKD-normalized |
| BIP39 seed (64 bytes) | `PBKDF2-HMAC-SHA512(password = sentence, salt, 2048 rounds, 64 bytes)`. This is BIP39 unchanged. |
| Wallet seed (32 bytes) | `HMAC-SHA512(key = "HD-SHRINCS seed", msg = BIP39 seed)[0:32]` |

- The wallet seed is the `seed` argument of `pool.Signer` and `hashonly.Signer`.
- BIP32 computes `HMAC-SHA512(key = "Bitcoin seed", msg = BIP39 seed)` at the same place. The keys
  differ, so the two outputs are unrelated.
- The checksum in the last word is not checked. That needs the word list, which is not shipped.
- Test vector: the words `abandon` x 11 + `about`, no passphrase, give the wallet seed
  `307e29c939c7a7a2919acdeceeedb4f7645fdd9f47a8fb99ddf146458299fd49`.
- The account key binds `account`, `N`, `K`, `depth` and the anchor parameter set (section 3). A
  restore with a different value gives a different wallet. `M` is not bound: a different `M`
  moves only the addresses whose stateless key index changes.
- A restore passes `restored=True`. `spend` then raises `LookupError`. Section 9 has the rules.

## Changes from lab-v0

- New: second anchor parameter set `W256` (kind byte `0x02`, 16 chains, 292-byte first signature),
  selected by `Signer(..., wots=pool.W256)`. The default is unchanged. See "Anchor parameter sets".
- `TAG` is `b"shrincs-hd-pool/lab-v1/"`. The engine domain `D_ENGINE` is
  `b"shrincs-hd-pool/lab-v1/vole-f5cd17b-em128s-v3/"`.
- The fallback statement is `(salt, y)` with `y = F(salt, R)`. The separate `x` is gone.
- The fallback leaf is `h16("fb", salt, y)`. `View.parts(i)` returns 6 values.
- The fallback opening is 49 bytes, was 65.
- The outer AES does not commit its round-10 state. Its witness is 64 bytes per input instead of 80
  (the proof witness is `96 + 64n` bytes). This saves 176 bytes.
- The 48-byte library header is not sent. This saves 48 bytes.
- Proof size is `3642 + 704n` bytes, was `3690 + 880n`. One input: 4,346 bytes, was 4,570.
- Fallback witness is 4,395 bytes, was 4,635. Saving 240.
- The proof context binds the number of inputs and all destinations.
- New: shared proof (`spend_fallback_batch`, `verify_fallback_batch`).
- New engine test hook `zk.tamper_survivors`.
