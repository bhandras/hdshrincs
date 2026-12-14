# HD-SHRINCS lab format

For the wallet in the README, start with the
[wallet specification](SPEC.md). To check a particular byte or
reproduce a test vector, use the relevant encoding below.

- [Native format](#1-constants-and-primitives) covers the original
  proof wallet. Sections 1–8 follow it from key generation to
  verification.
- [Signing state](#9-signer-state-rules) explains what the signer
  saves before it produces a signature.
- [P2MR](#p2mr-encoding-lab-v1) puts the proof in a script tree.
  [Hash-only P2MR](#hash-only-mode-on-p2mr) replaces that proof
  with a stateless SHRINCS signature.
- [BIP39](#seed-from-bip39-words) gives the seed derivation shared
  by the formats.

**Lab-v1 is experimental and may change. Never fund these outputs.**
The implementation in [pool.py](../hdshrincs/pool.py) takes
precedence if the descriptions disagree.

All integers are big-endian. Write `||` for concatenation, `[x]`
for one byte and `u32(i)` for the four bytes of `0 <= i < 2^32`.

## 1. Constants and primitives

| Name | Value |
|---|---|
| `TAG` | `b"shrincs-hd-pool/lab-v1/"` |
| `CHAINS` | 32 (w = 16 set; the w = 256 set has 16, see "Anchor parameter sets") |
| `W` | 16 (w = 16 set; 256 for the other set) |
| `TARGET` | 240 (target digit sum, w = 16 set; 2040 for w = 256) |
| `FAST` | `0x00` |
| `FALLBACK` | `0x01` |
| `CTX` | `b""`, the SHRINCS context string of anchor signatures. A scheme BIP would fix it. |
| `INNER` | `b"hd-lab/root/v1!\0"` (16 bytes). Must equal `inner_key` in `hdshrincs/zk/proof.c`. |

The native format uses these functions to derive keys and hash
the components of an address.

| Name | Definition | Output |
|---|---|---|
| `prf(key, label, parts...)` | `HMAC-SHA256(key, TAG \|\| label \|\| "/" \|\| parts)` | 32 B |
| `h16(label, parts...)` | `SHA-256(TAG \|\| label \|\| "/" \|\| parts)[:16]` | 16 B |
| `dest(salt, opt_root, fb_leaf)` | `SHA-256(TAG \|\| "dest/" \|\| salt \|\| opt_root \|\| fb_leaf)` | 32 B |
| `H_msg(pkseed, q, r, ctr, msg)` | W256 lab anchors only: `SHA-256(TAG \|\| "Hmsg256/" \|\| pkseed \|\| [q] \|\| r \|\| ctr(2) \|\| msg)[:16]`, one digit per byte, see "Anchor parameter sets". W16 anchors use the draft's `H_msg_sf` (section 4). | 16 digits |
| `F(k, v)` | `AES128_k(v) XOR v`, both 16 B, via `zk.f` | 16 B |

Without the proof library, `h16("Fzk", k, v)` stands in for `F`.
Running `./build.sh` enables the AES implementation, which changes
the addresses that depend on `F`.

The address hashes and W256 anchor hashes use `h16` with the labels
below. W16 anchors use the
[draft functions](#4-anchor-stateful-signature).

| Use | Call |
|---|---|
| Chain step, W256 lab anchor | `h16("F256", pkseed, [q, c, s], x)` |
| WOTS public key, W256 lab anchor | `h16("T256", pkseed, [q], chain_tops)` |
| Anchor tree node, W256 lab anchor | `h16("H", pkseed, [j], left, right)` |
| Option leaf | `h16("opt", salt, [j], pkseed, anchor_root, blind)` |
| Option tree node | `h16("node", salt, [depth], u32(n), left, right)` |
| Fallback leaf | `h16("fb", salt, y)` |

## 2. View key

A native view key takes `49 + 16N` bytes. The first 49 bytes hold
everything the wallet needs apart from the anchor roots.

| Offset | Length | Field |
|---:|---:|---|
| 0 | 1 | `K` |
| 1 | 32 | chain code `C` |
| 33 | 16 | fallback root `R` |
| 49 + 16t | 16 | anchor root `T_t`, for `t` in `0..N-1` |

The decoder infers `N` from the length. It rejects `len < 65` or
`(len - 49) % 16 != 0`.

## 3. Signer secrets

Start with a 32-byte seed, an account number, `n` anchors, `k`
choices per address and depth `d`. Derive the account secret first.
The public anchor seeds never enter the secret seed derivation.

| Value | Derivation |
|---|---|
| master `m` | `prf(seed, "account", u32(account), u32(n), [k, d])` for the w = 16 set. For another set the kind byte is appended: `... [k, d] \|\| [kind]` (see "Anchor parameter sets"). |
| chain code `C` | `prf(m, "chain")` |
| authority `a` | `prf(m, "authority")[:16]` |
| fallback root `R` | `F(INNER, a)` |
| anchor secret `sk_t` | `prf(m, "anchor", u32(t))`, 32 bytes |
| anchor `sk_seed_t`, `sk_prf_t` | `sk_t[0:16]`, `sk_t[16:32]` (W16 anchors) |
| anchor `pkseed_t` | `prf(C, "pkseed", u32(t))[:16]` |

Choose a power of two for `K` with `1 <= K <= N`. The verifier
allows at most ten levels (`K <= 1024`). The account encoding also
has to fit `K` in a byte.

The draft allows deeper trees, but the lab limits depth to
`1 <= d <= 252`. A W16 signature starts with a leaf height of at
least `255 - d`. Keeping that byte at 3 or above lets the native
verifier distinguish it from the W256 marker `0x02`.

## 4. Anchor (stateful signature)

An anchor uses the stateful half of SHRINCS. Its public key is
`pkseed || zeros(16) || T`, where `T` is the root of an unbalanced
FXMSS tree (UXMSS, shape `0`). Depth `d` gives `d + 1` one-time
WOTS+C leaves.

For W16, the [reference implementation](../hdshrincs/vendor/shrincs.py)
from bitcoin/bips#2407 at `7bfbd44` builds, signs and verifies the
tree. See [anchor parameter sets](#anchor-parameter-sets) for W256.

Compute `T = fxmss_node(sk_seed, 0, FXMSS_HEIGHT, pkseed, 0, d)`.
The tree leans left. For counter `q < d` the signer uses index 1
at height `254 - q`. At `q = d` it uses index 0 at height `255 - d`.
Any further attempt raises an error.

Because `shrincs_keygen` always produces both roots, the wrapper
`pool.sign_stateful` runs just the stateful branch of `shrincs_sign`
with `state_ctr = q`, `sl_root = zeros(16)` and context `CTX`.

1. Select the leaf with `shrincs_sf_leaf_select`.
2. Form `0x00 || len(CTX) || CTX || zeros(16) || msg`.
3. Compute `R = PRF_msg_sf(...)` and `H_msg_sf(R, pkseed, T, ...)`.
4. Call `fxmss_sign` and add the header.

Tests compare every leaf with `shrincs_sign` on the same secret
key bytes. For verification, `pool.anchor_verify` calls the draft's
`shrincs_verify(msg, sig, CTX, pkseed || zeros(16) || T)` unchanged.
The verifier needs `T` before it can compute `H_msg_sf`.

For signature `q`, let `t = min(q + 1, d)` be the leaf depth.
The signature takes `531 + ceil(min(t, 64) / 8) + 16t` bytes.
The offsets below assume `t <= 8`, so the leaf index fits in one
byte and the total simplifies to `532 + 16t`. At depth three
the four signatures take 548, 564, 580 and 580 bytes.

| Offset | Length | Field |
|---:|---:|---|
| 0 | 1 | leaf height, `255 - t` (254 for the first signature) |
| 1 | 16 | randomizer `R` |
| 17 | 1 | leaf index, `ceil(min(t, 64) / 8)` bytes |
| 18 | 2 | grinding counter |
| 20 | 512 | 32 chain values, 16 B each |
| 532 | 16t | authentication path |

## 5. Address derivation

The watch-only wallet needs the view key and address index `i`.
It can perform every step locally.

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

Let `levels = log2(K)`. For W16 with `t = min(q + 1, d) <= 8`,
the leaf index takes one byte and the whole witness takes
`3 + 64 + (532 + 16t) + 16(levels + 1)` bytes. For deeper leaves,
use the signature size in section 4. For W256 replace 532 with 276.

The table follows the first W16 signature (`q = 0`) with `K = 8`.

| Offset | Length | Field |
|---:|---:|---|
| 0 | 1 | `FAST` |
| 1 | 1 | position `j` |
| 2 | 1 | `levels` (3) |
| 3 | 16 | `salt` |
| 19 | 16 | anchor `pkseed` |
| 35 | 16 | `blind_j` |
| 51 | 16 | anchor root `T` |
| 67 | 548 | stateful signature (section 4), on `D_i \|\| msg` |
| 615 | 48 | Merkle siblings, bottom level first (`levels` x 16 B) |
| 663 | 16 | `fb_leaf` |
| **Total** | **679** | |

The witness includes the anchor root because the verifier needs
it to compute the draft's message hash.

A fee bump uses the next leaf of the same anchor. Usually the
path grows by one node (16 bytes), with two exceptions. Moving
to depth 9, 17, …, 57 adds a leaf-index byte too, for 17 bytes
in all. Moving to the final leaf adds nothing because the last
two leaves sit at the same depth. At depth three and `K = 8` the
successive native witnesses take 679, 695, 711 and 711 bytes.

## 7. Fallback witness

| Offset | Length | Field |
|---:|---:|---|
| 0 | 1 | `FALLBACK` |
| 1 | 16 | `salt` |
| 17 | 16 | `y` |
| 33 | 16 | `opt_root` |
| 49 | 4,346 | proof |
| **Total** | **4,395** | |

The first 49 bytes form the opening (`pool.OPENING`). The rest
proves that one secret 16-byte value `a` accounts for every public
pair `(x_j, y_j)`. Each `x_j` is the address salt. Compute
`R = F(INNER, a)` once, then require `y_j = F(x_j, R)` for every `j`.

For `n` pairs the prover uses `96 + 64n` bytes of private witness
data. The transmitted proof takes exactly `3642 + 704n` bytes.
The verifier rejects any other length and reconstructs the omitted
48-byte library header from the circuit and parameter set. The
single-input example above uses `n = 1`.

Proof context (Fiat-Shamir): `TAG || "fallback/" || [n] || D_1 .. D_n || msg`
(`pool._fallback_context`). The engine hashes
`SHA-256(D_ENGINE || len(statement) as 2 bytes || statement || context)` as the label, where
`statement = x_1 || y_1 || .. || x_n || y_n` and
`D_ENGINE = b"shrincs-hd-pool/lab-v1/vole-f5cd17b-em128s-v3/"`. The engine accepts 1 to 32 pairs
(`zk.MAX_PAIRS`). Proof buffer limit is 65,536 bytes.

## 8. Verification

### 8.1 Fast path: `verify(dest, msg, wit)`

The verifier can check the spend from the destination, message
and witness alone.

1. Reject if `len(dest) != 32`, `len(wit) < 67`, or `wit[0] != FAST`.
2. `j = wit[1]`, `levels = wit[2]`. Reject if `levels > 10`, `j >> levels != 0`, or
   `len(wit) < 67 + 16(levels + 1)`.
3. Read `salt`, `pkseed`, `blind`, `root` at offsets 3, 19, 35, 51. Let `tail = 16(levels + 1)`. The
   signature is `wit[67 : -tail]`. The path is `wit[-tail:]`.
4. `node = h16("opt", salt, [j], pkseed, root, blind)`.
5. For `depth = 0 .. levels-1`: `sib = path[16*depth : 16*depth+16]`. If bit `depth` of `j` is 0,
   the pair is `(node, sib)`, else `(sib, node)`. `node = h16("node", salt, [depth], u32(j >> (depth+1)), pair)`.
6. Reject unless `dest(salt, node, path[-16:]) == dest` (constant-time compare).
7. Accept iff `anchor_verify(sig, pkseed, root, dest || msg)` (section 4, and "How the verifier
   picks the set").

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

An anchor stays with the first address that uses it. Revealing
the same root for a second address would link the two spends.
This limits the fast path to `N` distinct addresses, even if some
anchors still have unused leaves.

**Rule A.** To assign an anchor, the signer may use the set of
candidate indices, the set of assigned anchors and fresh randomness.
The prototype picks uniformly among free candidates. Callers that
supply `anchor=` must follow the same rule.

Why restrict the choice? Always taking the first free candidate
would reveal position `j = 0` often in a new wallet and less often
as the pool fills. Picking the smallest unused `pkseed` would impose
an order on the revealed seeds. See `test_revealed_position_is_uniform`.

- A fee bump uses the next leaf on the same anchor. The last two
  leaves have equal path lengths. After `d + 1` signatures, the
  next fast attempt raises an error.
- If a new address has no free candidate, `spend` raises `LookupError`.
- After `Signer(..., restored=True)` the native signer can only use
  `spend_fallback` and `spend_fallback_batch`. Treat an old copy of
  the signing record the same way. It can't tell you which leaves
  the signer used after the copy was made.

Keep one signing device per seed. Independent devices can't see
each other's reservations. After losing state, a new pool needs
fresh randomness. The prototype has no operation to generate a
fresh pool on restore. A new account number with the same seed
would be safe only if no device had ever signed for that account.

### 9.1 Signing state

The draft requires the signer to persist its counter before
returning a signature and record exhaustion before signing with
the last leaf (bitcoin/bips#2407 at `7bfbd44`, `bip-XXXX.md`
lines 2992–2998 and `bip-XXXX/docs/state.md`).

HD-SHRINCS saves each reservation **before signing starts**. A
crash after reservation can cost an unused leaf. Reversing the
order could let a restarted signer use the same leaf twice.

`Signer(..., store=, counter=, create=)` uses a
[state.Ledger](../hdshrincs/state.py) to track the anchor for each
assigned address and the next leaf of each anchor. Each reservation
rewrites the whole record. The [state tests](../tests/test_state.py)
cover startup, reservations and restarts.

```
body = canonical JSON (sorted keys, no spaces) of
       {"format": "hdshrincs-state/lab-v1", "pool": hex(pool_id), "seq": seq,
        "assigned": [[address, anchor], ...], "next": [[anchor, leaf], ...]}
record = body || "\n" || hex(HMAC-SHA256(mac_key, body)) || "\n"
```

| Field | Meaning |
|---|---|
| `pool_id` | `SHA-256("hdshrincs-state/anchors" \|\| [K] \|\| C \|\| concat(anchor roots in order) \|\| [d] \|\| kind)`, `kind` the anchor set's kind byte, `0x00` for W16 and `0x02` for W256. A record of another pool is refused. |
| `mac_key` | `prf(m, "state-mac")`. An edited record is refused. |
| `seq` | 0 for a new wallet, +1 per write. |
| `assigned` | Sorted pairs. Each address at most once, each anchor at most once, each anchor one of the address's picks. |
| `next` | Sorted pairs, `1 <= leaf <= d + 1`. The next unused leaf; `d + 1` records an exhausted anchor. An anchor not listed has used no leaf. The anchors listed are exactly the assigned ones. |

All signers using the same anchors must share one store. The fallback root is
excluded from `pool_id` so installing or removing the proof engine leaves the
hash-only wallet's assignments and counters intact.

#### Reserving a leaf

Hold both the signer's lock and the store's exclusive lock
throughout the following steps. On POSIX, `FileStore` uses
`flock` on `path + ".lock"`.

1. Reread the record. Continue with the last known record or
   adopt a newer valid record for this pool. Disable fast signing
   if the record is missing, older, or different at the same `seq`.
   Check the external counter even if the record looks unchanged.
   If `seq` trails the counter, refuse the record.
2. Reuse the address's anchor or choose one under Rule A. Read its
   next leaf `q`. If `q > d`, the anchor is exhausted.
3. Write the assignment and `next = q + 1`, then advance the
   external counter to the new `seq` if present.
4. Only after those steps succeed, sign with leaf `q`. Keeping both
   locks until signing finishes prevents concurrent signatures as
   required by the draft (`bip-XXXX.md` line 2991).

If the write fails or its outcome is uncertain, this signer disables
fast signing (`LookupError`). Either the old or the new record is
safe because the signer never used leaf `q`. Once a reservation
has been recorded, it stands even if no signature came out.

#### Starting the signer

| Store | Result |
|---|---|
| `create=True`, empty store and new counter | New wallet. The first record (`seq = 0`) is written at once. |
| `create=True`, store or counter already used | `StateError`: refuses to overwrite. |
| Valid record of this pool, `seq` not below the counter | Fast path on. The counter catches up to `seq`. |
| No record, a refused record, or `seq` below the counter | Fast path off: fallback only. |
| No store, no `create` | No signing state: fallback only. |
| No store, `create=True` | New wallet whose record lives in memory for the life of the object: tests and examples. |
| `restored=True` | Fast path off, whatever the store holds. |

On POSIX, `state.FileStore` writes a temporary file in the same
directory, calls `fsync` on it, renames it over the old record and
calls `fsync` on the directory. Several processes can share one file
because each rereads it under the lock.

An old backup still has a valid authentication tag. If you restore
one while no signer is running, the file alone can't detect the
rollback. The `counter` hook accepts an external monotonic counter
with `read()` and `advance(value)`, such as a TPM NV counter or a
secure element. `MemoryCounter` and `MemoryStore` are for tests.

**Use `create=True` only for a new wallet.** Starting over with a
used seed and an empty store resets every anchor to leaf 0.

## 10. Deviations from the SHRINCS draft

The default W16 anchor uses the draft reference code for signing
and verification. The differences lie in how the wallet makes and
uses the keys.

- Each pool entry has an independent stateful tree. Its key sets
  `sl_root = zeros(16)`. The draft describes disabling only the
  stateful part, and `shrincs_keygen` always produces both roots.
  This question also applies to the P2MR option leaves.
- The native format carries the anchor root in the witness, adding
  16 bytes over a design that could recompute it. A proof handles
  fallback separately from the anchors.
- W256 uses a different tree, hashing rules and message hash.

## Anchor parameter sets

The signer defaults to W16, the draft's stateful signature from
section 4. To try the experimental WOTS+C variant, pass
`Signer(..., wots=pool.W256)`. Its implementation lives in
[pool.py](../hdshrincs/pool.py) under `Wots`, `W256`, `WOTS`,
`LabAnchor` and `anchor_root_from_sig`.

**W256 requires its own verification rules.** The SHRINCS draft
fixes `WOTS_C_CHAIN_BITS = 4` and interprets the first signature
byte as a leaf height. A draft verifier won't accept W256.

On-chain use would require either a separate, active CHECKSIGMUX
flag or a change to the draft before deployment. Both routes need
a security review of the parameters and rules for the encoding,
domain separation and verification cost. The proof fallback also
needs rules beyond SHRINCS.

| | `W16` (default) | `W256` |
|---|---:|---:|
| First signature byte | leaf height (254 for the first signature) | kind byte `0x02` |
| Digit bits | 4 | 8 |
| Chains | 32 | 16 |
| Chain length (steps) | 15 | 255 |
| Target digit sum | 240 | 2040 |
| Stateful signature, `q = 0` | 548 bytes | 292 bytes |
| Additional bytes per leaf before the last | 16, or 17 where the leaf index gains a byte (section 4) | 16 |
| Additional bytes for the final leaf | 0 | 0 |
| Hashing | the draft's ADRS-tweaked `F`, `T_sf`, `H`, `H_msg_sf`, `H_grind` | `h16` labels `F256`, `T256`, `Hmsg256`, `H` |

The two sets never share a hash input: the draft prefixes `pkseed || zeros(48) || ADRS`, the lab code
`TAG`.

### Digit rule

| Set | Digits |
|---|---|
| `W16` | the draft's: `H_grind` of the message digest and the counter, cut by `base_2b` into 32 4-bit digits |
| `W256` | `H_msg(...)` (section 1), 16 digits: the 16 bytes in order, each byte is one digit |

Signing grinds the counter until the digits sum to the target. Expected trials: 65.7 for `W16`, 748.0
for `W256`.

### W256 signature layout

`q`-th signature, `292 + 16q` bytes for `q < d` (first leaf, `q = 0`: 292 bytes):

| Offset | Length | Field |
|---:|---:|---|
| 0 | 1 | kind byte `0x02` |
| 1 | 16 | randomizer `r` |
| 17 | 1 | leaf index `q` |
| 18 | 2 | counter `ctr` |
| 20 | 256 | 16 chain values, 16 B each |
| 276 | 16 min(q+1, d) | auth nodes, as below |

For `q = 0`, `q < d`: the one auth node at offset 276 is `rest[1]`. Total 292.

The tree is this repo's own: `rest[d]` is the last leaf, `rest[j] = H(pkseed, j, leaf_j, rest[j+1])`
for `j = d-1 .. 0`, and the root is `rest[0]`. WOTS secret for chain `c` of leaf `q`:
`prf(sk, "wots", [q, c])[:16]`. Randomizer: `prf(sk, "r", [q], msg)[:16]`. Auth nodes: `rest[q+1]`
(omitted if `q = d`), then `leaf_{q-1} .. leaf_0`.

The fast witness (section 6) shrinks by the same amount: 423 bytes for `K = 8`, first leaf (427
serialized with length prefixes).

### How the verifier picks the set

`anchor_verify(sig, pkseed, root, msg)` reads the first byte of the signature.

- `0x02`: `W256`. `anchor_root_from_sig` recomputes the root (length rule
  `1 + 16 + 1 + 2 + 16 * 16 + 16m`, with `m` auth nodes, `m` in `{q, q+1}`), and it must equal `root`.
  To the draft, `0x02` would be leaf height 2, a leaf 253 levels deep. Anchors stop at depth 252
  (section 3), so no anchor signature starts with it.
- Anything else: the draft's `shrincs_verify(msg, sig, CTX, pkseed || zeros(16) || root)`.

This is the native format's rule. A P2MR key leaf names the scheme in its CHECKSIGMUX flag instead
(`FLAG_W256` or `FLAG_SHRINCS`, "P2MR encoding"), and the verifier dispatches on the flag. Nothing
else in the witness formats changes. The native fast witness and the P2MR stack have the same
fields.

### Account derivation

For a non-default set the kind byte is appended to the master derivation:

`m = prf(seed, "account", u32(account), u32(n), [k, d] || [kind])`

For `W16` nothing is appended. The same seed with `W256` therefore gives a different `m`, different
anchors and different addresses.

## P2MR encoding (lab-v1)

The [P2MR implementation](../hdshrincs/p2mr.py) expresses the
spending choices in a BIP 360 script tree (draft v0.13.0).
This encoding is separate from the native format in sections 5–8.
The prototype matches two script templates without running a full
script interpreter. See the
[tests](../tests/test_p2mr.py) and [example](../examples/05_p2mr.py)
for the scripts it recognizes.

Key leaves use version `0xC2` from
[CHECKSIGMUX](https://github.com/pqc-workgroup/CHECKSIGMUX)
(commit `81bcdb2`). The first byte of `flag || pubkey_data` tells
`OP_CHECKSIG` which signature scheme to use. The proposal assigns
no flags yet, so the lab uses two placeholders.

| Constant | Byte | Scheme |
|---|---|---|
| `FLAG_SHRINCS` | `0x01` | Draft SHRINCS |
| `FLAG_W256` | `0xFE` | Experimental W256 anchors |

A companion draft at the same commit proposes `0x02` for BIP 340
Schnorr, so the lab avoids it. **Never fund these outputs.** Under
CHECKSIGMUX, any non-empty signature succeeds for an undefined flag.
Until the relevant flag is defined and active, anyone could spend
through these leaves.

The proof leaf uses version `0xC0` and the hypothetical opcode
`OP_CHECKHDPROOF` (`0xBC`) in a BIP 342 OP_SUCCESS slot.

### Leaf scripts

Option leaf, 69 bytes, leaf version `0xC2`:
`<blind> OP_DROP <flag || pk_seed || zeros(16) || anchor_root> OP_CHECKSIG`. One per pick `j`, with
`a = picks[j]`:

| Offset | Bytes | Field |
|---:|---:|---|
| 0 | 1 | `0x10` (push 16) |
| 1 | 16 | `blind = blinds[j]` |
| 17 | 1 | `0x75` `OP_DROP` |
| 18 | 1 | `0x31` (push 49) |
| 19 | 1 | `flag`: `FLAG_SHRINCS`, or `FLAG_W256` for a pool of `W256` anchors |
| 20 | 16 | `pk_seed = view.pkseed(a)` |
| 36 | 16 | `zeros(16)` (stateless-root slot, disabled) |
| 52 | 16 | `root = view.anchors[a]` (stateful-root slot) |
| 68 | 1 | `0xAC` `OP_CHECKSIG` |

The 48 bytes after the flag have the layout of a SHRINCS key `pk_seed || sl_root || sf_root`. The
unused slot is the public constant `zeros(16)`. The SHRINCS draft describes disabling only the
stateful part this way (`sf_root = zeros(16)`). A zero stateless root is an HD-SHRINCS extension: the
draft's `shrincs_verify` accepts the key, but the draft's text does not cover it, and the draft
requires a signing key to be `shrincs_keygen` output, which always has both roots. Option-leaf and
fallback-leaf keys are made by per-component key generation instead (section 3, "Hash-only mode on
P2MR"). Its security rests on the "Disabled slots" assumption of the paper. The blind
is a per-address nonce. It is pushed and dropped: it is in the leaf hash and used for nothing else.
It is not in a root slot, so a view-key holder has one target per seed, not one per leaf.

The flag is not in the view key. The anchor parameter set is a wallet parameter like `N`, `K` and
the depth: `View.decode(data, wots)` takes it, and a wrong one gives other addresses.

Fallback leaf, 34 bytes, leaf version `0xC0`:

| Bytes | Field |
|---:|---|
| 1 | `0x20` (push 32) |
| 16 | `x = prf(chain, "p2mr-x", u32(i))[:16]` |
| 16 | `y = F(x, fb_root)` |
| 1 | `0xBC` `OP_CHECKHDPROOF` |

### Tree and hashing

- `leaf_hash(s, v) = tagged_hash("TapLeaf", [v] || varint(len(s)) || s)`, with `v = 0xC2` for an
  option leaf and `v = 0xC0` for the proof leaf.
- `branch(a, b) = tagged_hash("TapBranch", min(a, b) || max(a, b))`, children sorted
  lexicographically.
- `options_root` is the balanced Merkle root over the `K` option leaf hashes in order of `j`.
- `root = branch(options_root, leaf_hash(fallback_script, v))`.
- Option leaves are at depth `1 + log2 K` (4 at K = 8). The fallback leaf is at depth 1.
- scriptPubKey: `[0x52][0x20] || root`. Witness version 2, the root is the program. No internal key.
- `K` must be a power of two (the signer already requires it).

### Signed message

A key-leaf signature is `signature_data || hash_type`. `hash_type` is one of the BIP 341 values
`0x01`, `0x02`, `0x03`, `0x81`, `0x82`, `0x83`. CHECKSIGMUX does not allow `SIGHASH_DEFAULT`, so
there is no 64-byte form. The scheme signs the BIP 342 message with `key_version = flag`:

`key_sighash = tagged_hash("TapSighash", 0x00 || SigMsg(hash_type, 1) || leaf_hash || flag || 0xffffffff)`

`SigMsg` is BIP 341's (`bitcoin.sig_msg`, checked against the BIP 341 test vectors). With
`SIGHASH_ALL`, the default of `spend`, it commits to the transaction (every input and output), the
input index and every spent output. The other types commit to less, as in BIP 341:
`SIGHASH_NONE` to no output, `SIGHASH_SINGLE` to the output at this input's index only, and
`SIGHASH_ANYONECANPAY` to this input's outpoint, amount, `scriptPubKey` and sequence in place of
every input and spent output. `leaf_hash` is the key leaf's, with leaf version `0xC2`.
`0xffffffff` is `codesep_pos`: the templates have no `OP_CODESEPARATOR`.
`bitcoin.TxContext(tx, index, spent)` carries what it needs. SHRINCS signs `key_sighash` with
`ctx = CTX` (empty), so a SHRINCS signature is `shrincs_sign(key_sighash, CTX, ...)` followed by
`hash_type`.

The proof leaf commits to `TAG || "p2mr-fallback/" || leaf_hash || tapscript_sighash(SIGHASH_DEFAULT,
leaf_hash)`, the BIP 342 message with `key_version = 0`.

### Witness stacks

Script path, in order: script inputs, leaf script, control block. Control block: `leaf_version | 1`
(`0xC3` for a key leaf, `0xC1` for the proof leaf: P2MR has no internal key, so the parity bit is
always set) then 32 bytes per path element, from the leaf up to the root.

| Path | Item | Bytes | With length prefix |
|---|---|---:|---:|
| Fast, K = 8, w = 16 | signature (first use of an anchor) and `hash_type` | 549 | 552 |
| | option script | 69 | 70 |
| | control block `1 + 4 * 32` | 129 | 130 |
| | stack count | | 1 |
| | **witness** | | **753** |
| Fast, after one fee bump, w = 16 | signature and `hash_type` | 565 | 568 |
| | **witness** | | **769** |
| Fallback | proof | 4,346 | 4,349 |
| | fallback script | 34 | 35 |
| | control block `1 + 32` | 33 | 34 |
| | stack count | | 1 |
| | **witness** | | **4,419** |

Each fee bump on the same address adds 16 bytes (one more tree node in the signature; exceptions
in section 6): at depth three the four fast witnesses take 753, 769, 785 and 785 bytes. With the
w = 256 set the first-use signature is 292 bytes and the P2MR fast witness is 497 bytes (K = 8).

### Spending

For both P2MR variants the signer checks that address `i` matches the scriptPubKey
of `txc.spent[txc.index]`. A mismatch raises `ValueError` before the signer reserves
a leaf, signs a message or generates a fallback proof.

For a fast spend, call
`spend(signer, i, txc, anchor=None, hash_type=SIGHASH_ALL)`.

1. Reject an invalid `hash_type` or `SIGHASH_SINGLE` without a
   matching output. Both raise `ValueError` before reservation.
2. In one ledger operation, `signer._sign_fast` picks the anchor
   under section 9, records leaf `q` as used, then calls
   `Anchor.sign_at` on `key_sighash`.
3. Append the hash type to get
   `signature = sign_at(q, key_sighash) || hash_type`. Return
   `[signature, script, control]`.

For the proof fallback, run `./build.sh` first. The signer calls
`zk.prove([(x, y)], authority, context)` with the proof-leaf
context above and returns `[proof, script, control]`.

### Verifier: `verify(script_pubkey, txc, stack, sigops_cost=SIGOPS_COST)`

The verifier checks the following conditions without a view key.

1. `script_pubkey` is 34 bytes, `0x52 0x20 <program>`, and it is the output that input
   `txc.index` spends.
2. The stack has exactly 3 items.
3. Control block: the parity bit of byte 0 is set, the rest is a multiple of 32 bytes, at most 128
   elements. `v = control[0] & 0xFE`.
4. `leaf = leaf_hash(script, v)`. Fold the path with `branch`. Compare with the program in constant
   time.
5. Match the script against the two templates only.
   - Key leaf, `v = 0xC2`: 69 bytes, starts `0x10`, `script[17] = 0x75`, `script[18] = 0x31`,
     `script[19]` a known flag, ends `0xAC`. The signature is 1 to 6,000 bytes (the CHECKSIGMUX stack
     element limit; an empty one fails). Its last byte is `hash_type`, which must be a BIP 341 value
     other than `SIGHASH_DEFAULT`. With `pk_seed = script[20:36]`, `sl_root = script[36:52]`,
     `sf_root = script[52:68]`:
     - `FLAG_SHRINCS`: the draft's `shrincs_verify(key_sighash, sig_data, CTX, pk_seed || sl_root ||
       sf_root)`.
     - `FLAG_W256`: the lab root recomputation must equal `sf_root`.
     - Then the sigops budget: CHECKSIGMUX charges the scheme's cost after verification against a
       budget of `50 + witness size`. The SHRINCS draft does not set a cost yet; `SIGOPS_COST = 50` is
       a placeholder.
   - Proof leaf, `v = 0xC0`: 34 bytes, starts `0x20`, ends `0xBC`: `zk.verify([(x, y)], proof,
     context)`.
   - Any other script or leaf version: reject.

2026-12-13: key leaves changed from 50 to 68 bytes. The blind moved out of the root slot into
`<blind> OP_DROP`, and the unused slot is `zeros(16)`. Addresses from before this change are not
compatible.

2026-12-13, later: key leaves are CHECKSIGMUX leaves (69 bytes, leaf version `0xC2`, flag byte,
`OP_CHECKSIG`), the signature carries `hash_type`, and the message is the BIP 342 sighash instead of
a tagged hash of the leaf and a caller's digest. Addresses from before this change are not
compatible.

## Hash-only mode on P2MR

The [hash-only wallet](../hdshrincs/hashonly.py) replaces the
proof leaf with a SHRINCS fallback key. This changes the root and
the address. The option leaves, tree structure, hashing rules,
signed message format and fast witness stay the same.

This variant needs P2MR and a hypothetical CHECKSIGMUX flag for
SHRINCS. It uses neither AES nor `OP_CHECKHDPROOF`. The
[stateless wrapper](../hdshrincs/stateless.py) calls the
[reference code](../hdshrincs/vendor/shrincs.py), and `p2mr.verify`
passes both kinds of SHRINCS signature to `shrincs_verify`.
See [example 06](../examples/06_hash_only.py) and the
[hash-only tests](../tests/test_hashonly.py).

### View key

`hashonly.View.encode()` writes two big-endian counts. `N` counts
anchors and `M` counts stateless keys.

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
| stateless root `root_m` | the draft's `sl_root` for `(sk_seed_m, pk_seed_m)`: `xmss_node(sk_seed_m, 0, 9, pk_seed_m, 4, 0)` |

`pk_seed_m` is public and derived from `C`, so the view key holder can rebuild every fallback leaf
from the `M` stateless roots.

### Fallback leaf

69 bytes, leaf version `0xC2`, the same template as the option leaf:
`<blind_i> OP_DROP <FLAG_SHRINCS || pk_seed_m || stateless_root_m || zeros(16)> OP_CHECKSIG`.

| Offset | Bytes | Field |
|---:|---:|---|
| 0 | 1 | `0x10` (push 16) |
| 1 | 16 | `blind_i` |
| 17 | 1 | `0x75` `OP_DROP` |
| 18 | 1 | `0x31` (push 49) |
| 19 | 1 | `FLAG_SHRINCS` (`0x01`, HYPOTHETICAL), whatever the anchor set |
| 20 | 16 | `pk_seed_m` |
| 36 | 16 | `root_m` (stateless-root slot) |
| 52 | 16 | `zeros(16)` (stateful-root slot, disabled) |
| 68 | 1 | `0xAC` `OP_CHECKSIG` |

The 48 bytes after the flag have the layout of a SHRINCS key `pk_seed || sl_root || sf_root`. The
stateful part is disabled with the constant `zeros(16)`, as the SHRINCS draft suggests. The blind is
pushed and dropped. An option leaf is the mirror image: its stateless-root slot (offset 36) is
`zeros(16)` and its anchor root is in the stateful slot (offset 52). That zero stateless slot is the
HD-SHRINCS extension described in "P2MR encoding": the draft describes only the zero stateful slot
used here.

Tree: `root = branch(options_root, leaf_hash(fallback_script))`, as before. The fallback leaf is at
depth 1.

### Key leaf dispatch

At step 5 of P2MR verification, read `pk_seed = script[20:36]`,
`sl_root = script[36:52]` and `sf_root = script[52:68]`. Strip the
final `hash_type` byte to get `sig_data`. Set `signed = key_sighash`.

| Flag | Kind | Check |
|---|---|---|
| `FLAG_W256` | W256 lab anchor | the root recomputed from `sig_data` must equal `sf_root` |
| `FLAG_SHRINCS` | SHRINCS | the draft's `shrincs_verify(signed, sig_data, CTX, pk_seed \|\| sl_root \|\| sf_root)`, unchanged |

A first signature byte of `0xFF` tells `shrincs_verify` to check
the stateless root (`sl_root`). Any other first byte selects the
stateful root (`sf_root`).

For a stateless signature on an option leaf, the recomputed root
would have to equal `zeros(16)`. The same holds for a stateful
signature on a fallback leaf. Each case amounts to a 128-bit hash
search with one target per seed.

### Message covered by the stateless signature

The draft prepends the stateful root to the message. In a fallback
leaf that slot is zero, so the signer covers
`zeros(16) || key_sighash` inside the draft's context prefix.
Those 48 bytes consist of the 16-byte constant and the 32-byte
BIP 342 digest for the fallback leaf (version `0xC2`,
`key_version = FLAG_SHRINCS`). The leaf hash binds the blind.

### Witness

Stack `[signature, script, control block]`.

| Item | Bytes | With length prefix |
|---|---:|---:|
| stateless signature and `hash_type` | 5,778 | 5,781 |
| fallback script | 69 | 70 |
| control block `0xC3` + option root | 33 | 34 |
| stack count | | 1 |
| **witness** | | **5,886** |

Per input, with 41 non-witness bytes: 164 + 5,886 = 6,050 WU, 1,512.50 vB.

The fast witness is as in the P2MR section: 753 bytes, 769 after one fee bump, 497 with `W256`.

Spending: `Signer.spend_stateless(i, txc, hash_type=SIGHASH_ALL)` signs with stateless key `m`. It needs no anchor state.
`Signer.spend` is the fast path and raises `LookupError` when the signer was restored from seed or
the address has no free anchor.

### Stateless signature layout

Source: `hdshrincs/stateless.py`, a wrapper around the SHRINCS reference code
(`hdshrincs/vendor/shrincs.py`). 5,777 bytes: the indicator and the draft's 5,776-byte SLH-DSA
signature.

| Offset | Length | Field |
|---:|---:|---|
| 0 | 1 | indicator `0xFF` (`FXMSS_HEIGHT`) |
| 1 | 16 | randomizer `R` |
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

Key: `root_m = xmss_node(sk_seed_m, 0, 9, pk_seed_m, 4, 0)`, the draft's `sl_root`. The public key
is `pk_seed_m || root_m || zeros(16)`.

Signing (`stateless.Key.sign(msg, ctx)`), the stateless branch of the draft's `shrincs_sign` for that
key: `0xFF || slh_dsa_sign(zeros(16) || msg, ctx, sk_seed_m, sk_prf_m, pk_seed_m, root_m, opt_rand)`.
`slh_dsa_sign` adds the context prefix `0x00 || len(ctx) || ctx`, derives `R` with `PRF_msg_sl`
(`opt_rand = pk_seed_m` in the default deterministic mode) and the FORS and hypertree indices with
`H_msg_sl`. The context is `CTX`.

Verification (`stateless.verify`): the draft's `shrincs_verify(msg, sig, ctx,
pk_seed_m || root_m || zeros(16))`, unchanged. It prepends the stateful-root slot to the message.

### Deviations from the SHRINCS draft

- None in the signature: it is made and checked with the draft's reference code.
- The key has no stateful part, so it is not `shrincs_keygen` output. Its stateful slot is
  `zeros(16)`, which the draft allows.
- Secret derivation is from the pool signer's account secret.
- The stateful part of the wallet is the anchors (section 4), one small SHRINCS stateful key per
  pool entry, not one stateful tree per key.

## Seed from BIP39 words

`hdshrincs/bip39.py`. Hashes only.

| Step | Definition |
|---|---|
| Sentence | the words, NFKD-normalized, joined by single spaces |
| Salt | `"mnemonic" + passphrase`, NFKD-normalized |
| BIP39 seed (64 bytes) | `PBKDF2-HMAC-SHA512(password = sentence, salt, 2048 rounds, 64 bytes)`. This is BIP39 unchanged. |
| Wallet seed (32 bytes) | `HMAC-SHA512(key = "HD-SHRINCS seed", msg = BIP39 seed)[0:32]` |

Pass the 32-byte result as `seed` to `pool.Signer` or
`hashonly.Signer`. At the same step BIP32 computes
`HMAC-SHA512(key = "Bitcoin seed", msg = BIP39 seed)`.
The different labels separate the two derivations.

The prototype ships without a word list, so it can't check the
checksum in the last word. For the public test vector, use
`abandon` eleven times followed by `about`, with no passphrase.
The wallet seed should be
`307e29c939c7a7a2919acdeceeedb4f7645fdd9f47a8fb99ddf146458299fd49`.

Keep the original `account`, `N`, `K`, `depth` and anchor parameter
set. Changing any of them changes the account key (section 3).
A wrong `M` is harder to spot. It leaves the account key intact
and changes only addresses whose stateless key index moves.

On [restore](RECOVERY.md), set `restored=True`. As described in
section 9, `spend` will then raise `LookupError`.

## Changes within lab-v1

- 2026-12-13: W16 anchors are the SHRINCS draft's stateful keys, made with its reference code
  (section 4). The secret seeds are `sk_t[0:16]` and `sk_t[16:32]`. Anchor roots, view keys and
  addresses change. The native fast witness carries the anchor root: 679 bytes at `K = 8`, was 663.
  W256 anchors keep their lab code. The anchor depth must be between 1 and 252.
- 2026-12-13: hash-only stateless keys and signatures are the SHRINCS draft's, made with its
  reference code. Stateless roots, hash-only view keys and addresses change. Sizes do not.
- 2026-12-13: P2MR key leaves are CHECKSIGMUX leaves and sign the BIP 342 message with a `hash_type`
  byte ("P2MR encoding"). P2MR addresses change. Witnesses grow by 2 bytes: 753 fast, 5,886
  hash-only fallback.
- 2026-12-13: the signer records each leaf in a durable state before it signs (section 9.1).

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
