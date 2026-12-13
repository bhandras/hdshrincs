# HD-SHRINCS

Watch-only key derivation for SHRINCS, a hash-based post-quantum signature proposal for Bitcoin.

> **Research prototype. Do not use with funds.**
> Not peer reviewed. No human cryptographic review. The anchor signature is a simplified
> stand-in, not the SHRINCS reference code. The Bitcoin output type used in the examples
> (witness v2, 32-byte program) is hypothetical. No such output type exists.

## What it is

BIP32 for post-quantum Bitcoin keys.

Today a wallet gives a server an xpub. The server makes a fresh address for every payment and
cannot spend. SHRINCS, the hash-based signature proposed for Bitcoin, cannot do this: only the
signer can make a new public key. HD-SHRINCS brings it back.

- **A view key.** The wallet hands it out once. Whoever holds it derives addresses. Nobody
  holding it can spend.
- **Unlinkable spends.** Everyday spends of one wallet do not link to each other on chain.
- **Small spends.** An everyday spend is a 751-byte witness. A plain SHRINCS key in the same
  output type is 605.
- **Hashes only.** SHA-256, as in SHRINCS itself. No elliptic curves, no lattices.
- **No soft fork of its own.** It needs P2MR and a SHRINCS signature opcode, which any SHRINCS
  deployment needs anyway.
- **Your words still work.** A BIP39 backup restores every key and every address.

What it costs:

| | BIP32 with Taproot today | HD-SHRINCS |
|---|---|---|
| Safe against a quantum computer | no | yes |
| Key handed to the server | 78 bytes | 16 bytes per address that will spend cheaply: 1,125 bytes for 64 |
| Everyday spend, per input | 57.5 vB | 228.75 vB |
| Spend after a restore from words | 57.5 vB | 1,512 vB, until the funds move to a new wallet |
| Signer must remember what it signed | no | yes |

These numbers are for hash-only mode, the mode that needs no opcode of its own. A second mode
replaces the 5,884-byte fallback spend with a 4,419-byte zero-knowledge proof that links nothing,
and needs its own opcode. The FAQ covers both. The original format without P2MR is described from
"How it works" on.

## FAQ

Short answers with numbers, no cryptography needed. Details are further down and in the paper.
Unless a row says otherwise, numbers are for hash-only mode on P2MR with the default parameters
(`K = 8`, anchor depth 3, w = 16). They are measured by the prototype. The sizes in the usage
answer are pinned by `test_faq_numbers` in `tests/test_bip39.py`.

**What does this add?**

An xpub for post-quantum keys. A wallet hands a server a view key. The server derives fresh
addresses and cannot spend. Spends do not link to each other on chain. SHRINCS alone cannot do
this: only the signer can make a new public key.

**How would I use it?**

A shop with a hardware wallet and a web server, as with a BIP32 xpub today.

```python
from hdshrincs import bip39, hashonly as ho
# WORDS is the BIP39 sentence. sighash is the digest of the transaction to sign.

# 1. Wallet. Holds the words. 64 cheap-spend addresses, 4 stateless keys.
seed = bip39.seed_from_words(WORDS)
wallet = ho.Signer(seed, n=64, k=8, depth=3, m=4)
view_key = wallet.view.encode()            # 1,125 bytes. Give it to the server.

# 2. Server. No secrets, no contact with the wallet.
server = ho.View.decode(view_key)
script_pubkey = server.script_pubkey(7)    # address for invoice 7

# 3. Wallet, later. Spend the coin that paid invoice 7.
stack = wallet.spend(7, sighash)           # 751-byte witness
assert ho.verify(script_pubkey, sighash, stack)

# 4. Device lost. Rebuild from the words. No signing state, so fallback only.
restored = ho.Signer(seed, n=64, k=8, depth=3, m=4, restored=True)
stack = restored.spend_stateless(9, sighash)   # 5,884-byte witness
```

| Step | Who | Cost |
|---|---|---|
| Make the view key | wallet, once | 1,125 bytes for `N = 64` |
| Derive an address | server, any index up to 2^32 | about 0.1 ms in Python, no round trip |
| Spend a coin | wallet | 751-byte witness, 228.75 vB per input |
| Bump the fee of that spend | wallet | 16 bytes more per bump |
| Spend after a restore from words | wallet | 5,884-byte witness, 1,512 vB per input |

Runnable versions: `examples/01_watch_only_invoices.py`, `examples/06_hash_only.py`,
`examples/07_bip39_restore.py`.

**How many addresses and keys can one seed make?**

Addresses never run out. Cheap spends are what the view key rations.

| | How many | Limited by |
|---|---|---|
| Addresses to receive on | 2^32 per account, 2^32 accounts | 32-bit indexes |
| Addresses that can spend cheaply | `N` per view key, at most 65,535 | 16 bytes of view key each |
| Cheap signatures per address | 4 | enough for three fee bumps |
| Fallback spends | 2^40 per stateless key | SHRINCS parameter |

- **What makes a spend cheap is an anchor:** a small SHRINCS key whose 16-byte root sits in the
  view key. One anchor serves one address.
- **The four signatures** have witnesses of 751, 767, 783 and 783 bytes. The fifth is refused and
  that address then spends on the fallback.
- **A nearly empty pool costs a little.** Each address may use only 8 of the `N` anchors.
  Simulated at `N = 1024`: 0.04% of spends fall back when half the pool is used, 1.7% at 80%,
  4.0% at 90%.
- **An empty pool:** the signer hands the server more anchors, 16 bytes each, up to 2^32 per
  account. Until then spends fall back. The top-up format is not specified yet.

**How big is the view key?**

`37 + 16(N + M)` bytes in hash-only mode, `49 + 16N` in the native format. That is 16 bytes per
cheaply spendable address. A BIP32 xpub is 78 bytes for any number of addresses.

| Cheap-spend addresses `N` | View key, `M = 4` |
|---:|---:|
| 64 | 1,125 B |
| 256 | 4,197 B |
| 1,024 | 16,485 B |
| 4,096 | 65,637 B |
| 65,535 (the most one view key holds) | 1,048,661 B |

**What does a spend cost?**

Per input. All rows except the plain SHRINCS row are measured (`examples/05_p2mr.py`,
`examples/06_hash_only.py`). Fees are rounded up.

| Input | Witness bytes | vbytes | Fee at 10 sat/vB | Inputs per 1M vB |
|---|---:|---:|---:|---:|
| P2TR key spend | 66 | 57.50 | 575 sat | 17,391 |
| One SHRINCS key in a P2MR leaf, no HD (computed, not built) | 605 | 192.25 | 1,923 sat | 5,201 |
| HD-SHRINCS normal spend | 751 | 228.75 | 2,288 sat | 4,371 |
| HD-SHRINCS normal spend, w = 256 anchors | 495 | 164.75 | 1,648 sat | 6,069 |
| HD-SHRINCS proof fallback | 4,419 | 1,145.75 | 11,458 sat | 872 |
| HD-SHRINCS hash-only fallback | 5,884 | 1,512.00 | 15,120 sat | 661 |

A whole payment, one input and two outputs:

| Transaction | vsize | Fee at 10 sat/vB |
|---|---:|---:|
| Taproot key spend | 154 vB | 1,540 sat |
| HD-SHRINCS normal spend | 326 vB | 3,260 sat |
| HD-SHRINCS hash-only fallback | 1,609 vB | 16,090 sat |

- HD costs 146 bytes per spend over a plain SHRINCS key on P2MR: four 32-byte hashes in the
  control block, plus 18 bytes for the blind in the key leaf.
- The w = 256 row costs 8.5 times the verification hashing, and the opcode must accept a signature
  parameter set that is not in the SHRINCS draft.

**What happens when I lose the device? Do my BIP39 words work?**

The words bring back every key and every address. They do not bring back the signing state.

- One set of words can back a BIP32 wallet and this one. The wallet seed comes from the words
  through hashes only.
- The restored wallet must not use the cheap path. Every coin it finds spends on the fallback.
- Example: sweeping 10 coins after a restore costs 10 x 1,512 = 15,120 vB for the inputs, 151,200
  sat at 10 sat/vB. On the cheap path the same inputs are 2,287.5 vB, 22,875 sat.
- To get cheap spends back, move the funds to a wallet made from new words.
- Also needed for a restore: the passphrase if one was used, and `N`, `K`, depth, account number
  and `M`. A wrong value gives a different wallet with no error.

See "Restore from seed" for the steps and for what to avoid.

**How private is it?**

| Who | Sees |
|---|---|
| The view-key holder | Every address and every spend of the account, as with a BIP32 xpub. Cannot spend. |
| A chain observer, normal spends | Nothing that links two spends. Two witnesses share no 16-byte window except a public constant (tested). |
| A chain observer, hash-only fallback spends | Which of the `M` stateless keys a spend used. |

- With `F` fallback spends, about `F(F-1)/(2M)` pairs link. 10 fallback spends: about 11 linked
  pairs at `M = 4`, under 1 at `M = 64`, all 45 at `M = 1`.
- The proof fallback links nothing, at the price of its own opcode.
- Amounts, timing and the transaction graph are outside the scheme, as for any address scheme.

**How strong is it?**

Hash-only mode. The table gives the work at which each proved bound stops saying anything.

| Attack | Classical | Quantum |
|---|---|---|
| View-key holder spends, via the tree and message hashes | 2^128 hash queries | about 2^83 |
| View-key holder spends, via the unused key slot | 2^128 | about 2^63 |
| Observer links two spends | 2^128 guesses | about 2^62 (best known attack: about 2^64) |
| Anyone forges a signature | as SHRINCS | as SHRINCS |

- The 2^63 and 2^64 figures are the level of the 16-byte hashes SHRINCS itself uses.
- The linking figures drop with wallet size, by the square root of the number of leaves in play.
  See "Against a quantum attacker".
- The proofs are on paper, checked twice by a second model, with one part machine-checked in
  Lean. No human has reviewed them.

**Does it need its own soft fork?**

No. The scheme has a mode that needs nothing beyond P2MR, a SHRINCS signature opcode and the
stack element limit. That mode is implemented (`hdshrincs/hashonly.py`, see "Hash-only mode").

| Needed for | Consensus change | Specific to this scheme? |
|---|---|---|
| Normal spends, both modes | P2MR outputs (BIP 360, draft) | No |
| Normal spends, both modes | A SHRINCS signature opcode. Neither draft defines one yet | No |
| Normal spends, both modes | Stack elements above 520 bytes, as any hash-based signature needs | No |
| Hash-only fallback | Nothing more. The fallback is a SHRINCS stateless signature | No |
| Proof fallback (optional, unlinkable) | An opcode that checks the fallback proof | Yes |

The derivation itself is a wallet standard, like BIP32. Nodes never see it. To a node, a normal
spend is a script-path spend with an ordinary SHRINCS key in the leaf.

**What if the proof opcode never ships?**

Use hash-only mode. The fallback leaf is a SHRINCS key and the normal path is unchanged. The cost:

- The fallback witness is 5,884 bytes, against 4,419 for the proof.
- Two fallback spends link to each other when they use the same one of the wallet's `M` stateless
  keys. Linking one to a fast spend needs a 16-byte blind: 2^128 guesses, or about 2^64 hash
  evaluations on a quantum computer.
- The view key carries `M` more 16-byte roots.

**What if the soft fork ships no SHRINCS opcode at all?**

Then the normal path has no opcode and this scheme does not apply. It needs a stateful or one-time
hash-based signature check. A fork with only a stateless scheme such as SLH-DSA is not enough.

**Why not keep BIP32 on the Schnorr path and add one post-quantum key as backup?**

That works until a quantum computer exists, and an address here can carry a Schnorr leaf too. After
that day:

- The Schnorr leaf is unsafe, so every spend goes through the backup.
- The backup key cannot be re-derived per address. All backup spends of an account show the same
  key and link to each other.
- Each backup spend is a stateless signature of several KB: 5,777 bytes with SHRINCS, against 751
  for a normal spend here.
- An EC xpub gives a quantum attacker every child private key. Every xpub handed to a server
  becomes a spend key.
- Hash-only mode with `M = 1` is that design plus a post-quantum everyday path. Larger `M` splits
  the backup spends into `M` unlinkable groups.

This scheme is for that period: post-quantum everyday spends that stay watch-only derivable and
unlinkable.

**What is the catch?**

- **The view key grows.** 16 bytes per cheaply spendable address: 16,485 bytes for 1,024. A BIP32
  xpub is 78 bytes.
- **The signer keeps state.** It must record each one-time key before it signs. Lost state means
  fallback spends, about 6.6 times the fee.
- **One signing device per set of words.** Two devices do not share state.
- **A spend is about 4 times a Taproot spend** (228.75 against 57.5 vB per input). Most of that is
  the SHRINCS signature, not the HD part.

**Which cryptography does it rely on?**

- Normal spends: SHA-256 only, the same as SHRINCS.
- Hash-only mode: SHA-256 only, on both paths.
- Proof fallback: also AES-128 and a VOLE-in-the-Head proof. One of the AES assumptions is not
  standard (see Status).
- No elliptic curves, no lattices.

**Can I use it?**

No. It is a research prototype. It is not peer reviewed, the opcodes do not exist, and the anchor
signature is a simplified stand-in for SHRINCS.

## Results

Witness bytes, excluding transaction framing. From the evaluation table in `paper/hdshrincs.tex`.

| Scheme | View key | Normal spend | Fallback | Unlinkable spends |
|---|---|---:|---:|---|
| Plain SHRINCS | none | 596 | 5,825 | n/a |
| NAEST (FAEST-128f, estimate) | 32 B + seed | 7,210 | same | index space |
| Proof per spend, plus a SHRINCS key (earlier prototype) | 49 | 5,166 | same | index space |
| All-N commitment, N = 1024 (earlier prototype) | 32,800 | 1,062 | 6,178 | 1,024 |
| **HD-SHRINCS, K = 8** | `49 + 16N` | **663** | **4,395** | at most N addresses fast, then fallback |

- Normal spend is 67 bytes over plain SHRINCS. It does not grow with N.
- A fee bump on the same address costs 16 more bytes.
- Fallback is 49 bytes of opening plus a 4,346-byte proof. It was 4,635 bytes (65 + 4,570) in format lab-v0.
- Fallback prove and verify take 50 to 80 ms each through Python (paper, section Evaluation).
- With the w = 256 anchor set a normal spend is 407 bytes (495 on P2MR) for 8.5 times the
  verification hashing. Not in the SHRINCS draft. See "Smaller signatures: w = 256 anchors".

## How it works

Parameters: pool size `N`, choices per address `K` (power of two), anchor depth `d`.

### 1. View key

The view key holds `K`, a 32-byte chain code `C`, a 16-byte fallback root `R`, and `N` anchor roots
of 16 bytes each. An anchor is the stateful part of SHRINCS on its own: a small unbalanced tree of
WOTS+C leaves. Anchor secrets and the fallback authority `a` stay with the signer. `R = F(c, a)`
with `F(k, v) = AES128_k(v) XOR v` and `c` a public constant.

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

No signer is needed. Byte-level steps are in `docs/SPEC.md`.

### 3. Fast spend (663 bytes at K = 8)

1. The signer picks the anchor by Rule A: a function of the set of pick indices of the address, the
   set of anchors already assigned, and fresh coins. Never by leaf position (leaks pool occupancy)
   and never by anchor contents (orders the revealed seeds). The prototype picks uniformly among
   the unassigned picks.
2. It signs `D_i || message` with that anchor's next leaf.
3. The witness carries the position `j`, the salt, the anchor seed, the blind, the signature, the
   Merkle siblings and the fallback leaf.
4. The verifier recomputes the anchor root from the signature. The root is never sent. It then
   rebuilds the leaf, folds the path and compares with `D_i`.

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
| 16 | 15,690 | |

A shared proof links its inputs to each other. Spending them in one transaction already does.

### 5. When the pool runs out

- At most `N` addresses can be spent on the fast path. Any `N + 1` fast spends share an anchor, and
  any observer can see that.
- An address with no unused anchor among its `K` picks uses the fallback.
- The signer is present at every spend and can hand the view key holder more anchors then. An
  address derived before a top-up keeps its old picks.
- Simulation at N = 1024, K = 8, no lookahead: 0.04% of spends fall back at 50% pool use, 1.7% at
  80%, 4.0% at 90%.

### 6. Restore from seed

Short version: the words bring back every key and every address. They do not bring back the
signing state, so a restored wallet spends on the fallback path only.

**BIP39 words work.** Code: `hdshrincs/bip39.py`. Example: `examples/07_bip39_restore.py`.

```
words  --BIP39: PBKDF2-HMAC-SHA512, 2048 rounds-->         64-byte BIP39 seed
       --HMAC-SHA512 with key "HD-SHRINCS seed", 32 bytes-->  wallet seed
```

- Only hashes are involved, so any existing BIP39 backup can be used.
- The same words can also back a BIP32 wallet. BIP32 keys its first hash with "Bitcoin seed",
  this scheme with "HD-SHRINCS seed". Neither wallet can be computed from the other.
- A broken elliptic-curve key gives the attacker a BIP32 private key and chain code. It does not
  give the words or the BIP39 seed, so this wallet stays safe.
- 12 words hold 128 bits. That is about 2^64 quantum search steps, each one a full PBKDF2 run, the
  same level as the 16-byte hashes of SHRINCS. 24 words give margin.
- The prototype does not check the checksum word. A real wallet must.

**What a restore needs.**

| Item | In the words? | If it is wrong |
|---|---|---|
| Words | yes | a different, empty wallet. No error |
| Passphrase, if one was used | no | a different, empty wallet. No error |
| `N`, `K`, anchor depth, account number, anchor parameter set | no | a different, empty wallet. No error |
| `M` (hash-only mode) | no | some addresses match, the others are missing |
| Which one-time keys are used, which anchor serves which address | no | cannot be recovered |

The parameters are not secret. Write them down with the words. A deployed standard would fix them,
as BIP44 fixes its path.

**Steps.**

1. Words to wallet seed (`bip39.seed_from_words`).
2. Build the signer with the original parameters and `restored=True`. That turns the fast path off.
3. Re-derive the view key. It is identical to the old one.
4. Scan addresses 0, 1, 2, ... for funds, with a gap limit as for BIP32. The prototype has no
   scanner.
5. Spend what is found on the fallback path. Hash-only mode: 5,884 bytes per input. Proof
   fallback: 4,395 bytes, or one shared proof for several inputs (`examples/03`).
6. To get cheap spends back, move the funds to a wallet made from new words.

The old addresses keep working after a restore. Coins sent to them spend on the fallback.

**What to avoid.**

| Do not | Why |
|---|---|
| Fast-spend from a restored wallet | The wallet does not know which one-time keys are used. A one-time key that signs two messages lets others forge with it. `restored=True` blocks this. Example 07, step 8, shows the reuse without the flag. |
| Restore an old device image, file backup or VM snapshot and go on fast-spending | Old state is lost state, and nothing warns you. If the copy is older than the last signature, restore from the words with `restored=True`. |
| Sign on two devices made from the same words | They do not share state. One device signs. The others hold the view key only. |
| Start a new pool from the same words | A new pool needs randomness that is not in the seed. This is the SHRINCS rule for lost state. A new account number is safe only if it never signed on any device, which a restore cannot check. New words are certain. |
| Take the wallet seed from a BIP32 key (an xprv or a child key) | Then a broken elliptic-curve key leads to it. Take it from the BIP39 seed as above. |
| Guess the parameters | A wrong value gives a different wallet with no error. |

One privacy cost in hash-only mode: fallback spends that share one of the `M` stateless keys link
to each other. A sweep after a restore shows those groups. Inputs of one transaction are linked
anyway.

## Quick start

```sh
python3 tests/test_pool.py     # fast path, no dependencies
python3 tests/test_bitcoin.py  # Bitcoin helpers
python3 tests/test_p2mr.py     # P2MR encoding
python3 tests/test_hashonly.py # hash-only mode, no dependencies
python3 tests/test_bip39.py    # BIP39 words to wallet seed, restore
python3 examples/06_hash_only.py
python3 examples/07_bip39_restore.py
./build.sh                     # builds libtalos_voleith at a pinned commit; needs git, cmake, a C compiler
python3 tests/test_pool.py     # now also runs the fallback path

cd lean && lake build          # Lean proofs
cd paper && tectonic hdshrincs.tex   # paper
```

Without `./build.sh` the fallback tests skip themselves. The fast path then uses a SHA-256 stand-in
for `F`, so addresses differ from a built run.

## Examples

| File | What it shows |
|---|---|
| `examples/01_watch_only_invoices.py` | A merchant server derives invoice addresses from the view key only. |
| `examples/02_spend_and_fee_bump.py` | Builds a spend transaction, its weight and fee. An RBF bump costs 16 more bytes. Compares with P2TR and plain SHRINCS. |
| `examples/03_restore_and_fallback.py` | A seed-only restore must use the stateless fallback. |
| `examples/04_chain_observer.py` | What a chain observer can and cannot link. |
| `examples/05_p2mr.py` | The same addresses as P2MR (BIP 360) script trees with hypothetical opcodes. Witness stack items, fee bump, fallback, size table. |
| `examples/06_hash_only.py` | Hash-only mode. Fast spend, then stateless spends from a seed-only restore, which spends link, and a size table. Needs no `./build.sh`. |
| `examples/07_bip39_restore.py` | BIP39 words to a wallet, a restore from the words alone, what the restored wallet can and must not do. Needs no `./build.sh`. |

Bitcoin helpers live in `hdshrincs/bitcoin.py`, tested by `tests/test_bitcoin.py`.

## Repo layout

| Path | Contents |
|---|---|
| `hdshrincs/pool.py` | The scheme: view key, addresses, signer, both verifiers. |
| `hdshrincs/bitcoin.py` | Bitcoin transaction helpers for the examples (hypothetical witness v2 output). |
| `hdshrincs/p2mr.py` | P2MR (BIP 360) encoding of an address, with hypothetical opcodes. |
| `hdshrincs/hashonly.py` | Hash-only mode: view key with `M` stateless roots, stateless fallback leaf, signer. |
| `hdshrincs/bip39.py` | BIP39 words to the 32-byte wallet seed. |
| `hdshrincs/stateless.py` | Stand-in for the SHRINCS stateless signature (draft parameters and sizes). |
| `hdshrincs/zk/engine.py` | ctypes wrapper for the fallback proof. |
| `hdshrincs/zk/proof.c` | The AES relation circuit on libtalos_voleith. |
| `build.sh` | Fetches and builds libtalos_voleith, then `proof.c`, into `.deps/`. |
| `tests/test_pool.py`, `tests/test_bitcoin.py`, `tests/test_p2mr.py`, `tests/test_hashonly.py`, `tests/test_bip39.py` | Tests and size accounting. |
| `examples/` | Seven runnable examples. |
| `lean/` | Lean 4 formalization. See `lean/README.md`. |
| `paper/hdshrincs.pdf`, `paper/hdshrincs.tex` | The paper: scheme, model, theorems, evaluation, limits. |
| `docs/SPEC.md` | Byte-level specification of the lab format. |
| `docs/research/NOTES.md` | Research note. |
| `docs/research/codex/` | Prompts and answers from the second-model checks, including `referee-prompt.md` and `referee-answer.md`. |

## Status

Scope of the theorems: one wallet, random-oracle model. Native format: classical adversary only.
Hash-only mode: classical and quantum adversary.

**Tested.** Both anchor parameter sets (w = 16 and w = 256) pass the same fast-path tests.
Hash-only mode (`tests/test_hashonly.py`, no proof library needed):

- Stateless signature size (5,777 bytes), verification, rejection of changed message, key, root,
  length and flipped bytes.
- View key encode, decode and size.
- Fast spend: 751 bytes, 767 after a fee bump, 495 with w = 256.
- Fallback spend: stack `[5,777, 68, 33]`, 5,884 bytes witness, wrong message, wrong address and
  tampered items rejected.
- The two paths do not cross: a stateless signature fails in an option leaf, a stateful one fails
  in the fallback leaf.
- Linking: two spends on the same stateless key share its 32 key bytes, spends on different keys
  share nothing, a fast spend shares nothing with a fallback spend.
- A signer restored from seed and a signer with an empty pool both spend on the fallback.

**Machine-checked in Lean.** Deterministic core only. See `lean/README.md`.

- The case split of the unforgeability theorem, under a second-preimage hypothesis on the hashes.
- Tree binding for the P2MR form (sorted branches, unbalanced tree): `script_binding`.
- The pigeonhole: `N + 1` addresses over `N` anchors share one.
- A projection identity for a fixed assignment of anchors (small, see `lean/README.md`).
- Byte counts.

**Hash-only mode on P2MR.** Paper section "Security of the hash-only mode".

- Both theorems are restated and proved on paper: view-key holders cannot spend, and spends are
  unlinkable except that fallback spends show which of the `M` stateless keys they use.
- The case split of the first one is machine-checked (`lean/HdShrincs/HashOnly.lean`).
- Two referee passes by a second model. The first found a wrong hash term, a missing signing limit
  and two false steps in the unlinkability proof. The second, on the repaired version with the
  constant-slot leaf, found no wrong bound and five smaller proof gaps. All are repaired. The last
  repairs were not refereed again.
- The blind-slot weakness found during the proofs is fixed by the constant-slot leaf. See "Blind
  slots" in "Hash-only mode".
- Both theorems are also proved for a quantum adversary (paper section "Quantum adversaries").
  A second model derived the bounds independently and reached the same ones, then refereed the
  section. It found no wrong bound and several gaps in the argument, all repaired. The repairs
  were not refereed again.
- The stateless signature is a stand-in, not the SHRINCS reference code.

**Not proved for the proof fallback on P2MR.** The original two theorems are stated for the native
format. Only the tree-binding step is redone for the P2MR proof leaf.

**Proved on paper only.**

- Every probability bound.
- The hybrids and the adaptive induction of the unlinkability theorem.
- The position lemma (first revealed position is uniform under Rule A).

**Heuristic.** The lower bound on view key size is a heuristic argument, not a theorem. Three
stronger formulations were refuted. The reading that survives is about one security level's worth
of view-key bits per unlinkable spend.

**Assumed or untested.**

- The assumptions in the paper section "Assumptions". The hidden-input AES assumption is
  non-standard: the secret is the plaintext and the varying public value is the key. The standard
  direction costs about 616 more proof bytes.
- A constraint-level tamper test passes: every single-byte change of the witness or of a public `y`
  breaks a circuit constraint (`zk.tamper_survivors` returns 0).
- The proof verifier is still not tested against a cheating prover. Tests only show the honest prover
  refusing a wrong witness.
- The anchor signature is a simplified SHRINCS stateful path, not the reference implementation.
- The unforgeability theorem's signature assumption is stated for the scheme in general. No
  parameter-specific security analysis of w = 256 was done here.
- Signer state is in memory only. A real signer needs durable state before signing.

**Review.** A second model refereed the first draft (`docs/research/codex/referee-answer.md`). It found
errors in the unlinkability theorem, the position lemma, the hash-event count in the unforgeability
theorem and the lower-bound claim. The current paper has the repairs. A second pass on the repaired
paper was cut off by that model's content filter before it wrote a report; the three points visible
in its log are fixed too (paper, section Method). The repaired proofs have not had a complete second
review. No human cryptographic review.

## Bitcoin cost

Per input at 10 sat/vB, from `examples/02_spend_and_fee_bump.py`. The output type is hypothetical.

| Input type | Weight (WU) | vbytes | Fee (sat) |
|---|---:|---:|---:|
| P2TR key spend | 230 | 57.50 | 575 |
| Plain SHRINCS (548 sig + 48 pk) | 765 | 191.25 | 1,913 |
| HD-SHRINCS fast | 831 | 207.75 | 2,078 |
| HD-SHRINCS fallback | 4,563 | 1,140.75 | 11,408 |

A fee bump adds 16 bytes (16 WU).

## Smaller signatures: w = 256 anchors

`Signer(..., wots=pool.W256)` builds anchors with digits of 8 bits: 16 chains of up to 255 steps
instead of 32 chains of up to 15. The default stays `W16`, the SHRINCS draft set. The verifier reads
the set from the first byte of the signature. Byte layout: `docs/SPEC.md`, "Anchor parameter sets".

The same seed gives different anchors and addresses for the two sets.

| | w = 16 | w = 256 |
|---|---:|---:|
| Stateful signature, first leaf | 548 | 292 |
| Native fast witness, K = 8 | 663 | 407 |
| Native fast witness, serialized with length prefixes | 667 | 411 |
| P2MR fast witness, K = 8 | 751 | 495 |
| Per input weight / vbytes, native | 831 / 207.75 | 575 / 143.75 |
| Per input weight / vbytes, P2MR | 915 / 228.75 | 659 / 164.75 |
| Chain hash calls in one verification | 240 | 2,040 |
| Chain hash calls to sign (after grinding) | 240 | 2,040 |
| Chain hash calls to generate one one-time leaf | 480 | 4,080 |
| Signer grinding, expected trials | 65.7 | 748.0 |
| Signer grinding, measured mean over 300 signatures | not measured | 735 |
| Python prototype verify time, one spend | 0.3 ms | 2.0 ms |

Verification time, **estimate**. Assumptions:

- One SHA-256 compression per chain step. The prototype uses two, because its hash labels are long.
- About 118 ns per hash, measured on an Apple M2 Pro with `openssl speed sha256` at 55-byte inputs.
- Chain hashing only. Not measured against Schnorr, so there is no Schnorr comparison here.

| | w = 16 | w = 256 |
|---|---:|---:|
| Chain hashing, one spend | about 0.03 ms | about 0.24 ms |
| Inputs in 1,000,000 vbytes of P2MR spends | about 4,371 | about 6,070 |
| Chain hashing for that block, one core | about 0.12 s | about 1.5 s |

What it costs:

- 8.5 times the verification hashing, and about 11 times the signer grinding.
- It is not in the SHRINCS draft. An opcode would have to accept this parameter set.
- No parameter-specific security analysis was done here (see Status).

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

## Relation to P2MR and the SPHINCS-backup HD proposal

conduition's "Post Quantum HD Wallets with fallback SPHINCS keys" (bitcoindev, 28 March 2026) keeps
BIP32 for a Schnorr leaf and adds one SPHINCS key per account as a backup leaf of a P2MR (BIP360)
output. That key cannot be rerandomized, so every unhardened child commits to the same one, hidden
until spent by a per-address nonce in the leaf script.

| | SPHINCS-backup proposal | HD-SHRINCS |
|---|---|---|
| Everyday spend | Schnorr, not post-quantum | 663 B hash-based, post-quantum |
| View key | constant size | `49 + 16N` bytes, `N` fast addresses |
| Backup or fallback spend | shared SPHINCS key, hash-only | 4,395 B proof, AES and VOLE-in-the-Head assumptions |
| Backup spends link to each other | yes, same key revealed | no |

- The two fit together. The destination here is a Merkle root over `K` option leaves and one
  fallback leaf, which is the shape of a P2MR output. An option leaf is that proposal's script form:
  a nonce (our blind), then the anchor key.
- Measured, not estimated: `hdshrincs/p2mr.py` encodes the same address as a P2MR script tree and
  `examples/05_p2mr.py` spends it. Fast witness 751 bytes at K = 8 (667 serialized native), 767 after a
  fee bump. Fallback witness 4,419 bytes (4,399 serialized native). The extra bytes are the 68-byte
  key leaf script and the control block, which carries 32-byte hashes.
- Both opcodes are hypothetical (`OP_CHECKSHRINCS`, `OP_CHECKHDPROOF`). The option leaf only needs a
  SHRINCS signature-check opcode that accepts a standard 48-byte key. The anchor root goes in the
  stateful-root slot, the stateless-root slot is the constant `zeros(16)`, and the blind is pushed
  and dropped.
- BIP 342 limits stack elements to 520 bytes. A 548-byte signature and a 4,346-byte proof need that
  limit lifted or worked around, as any hash-based signature opcode would.
- A Schnorr leaf can be added beside the fallback leaf without making the option path longer.
- The fallback leaf can be either kind: a SHRINCS stateless key (no new assumption, larger, links
  fallback spends that share a key) or the proof (needs its own opcode). Both are implemented. See
  "Hash-only mode".

## Hash-only mode

Source: `hdshrincs/hashonly.py`, `hdshrincs/stateless.py`. Tests: `tests/test_hashonly.py`. Example:
`examples/06_hash_only.py`. Byte layout: `docs/SPEC.md`, "Hash-only mode on P2MR".

The same P2MR addresses, with a SHRINCS key as the fallback leaf instead of a proof leaf. The
consensus pieces are P2MR and one SHRINCS signature opcode (`OP_CHECKSHRINCS`, still hypothetical).
No proof, no AES, no second opcode.

The stateless signature is a stand-in, not the SHRINCS reference code. `hdshrincs/stateless.py` has
the draft's stateless parameters and signature sizes (FORS k = 10 trees of height 13, hypertree of 5
XMSS layers of height 9, WOTS-TW with w = 16). Address encodings and hash framing are simplified, and
its signatures do not interoperate with SHRINCS. The draft's budget for this
parameter set is 2^40 signatures per key.

### The leaf

Fallback leaf script, 68 bytes, the same template as an option leaf:

`<blind_i> OP_DROP <pk_seed_m || stateless_root_m || zeros(16)> OP_CHECKSHRINCS`

- It is a SHRINCS key with the stateful part disabled. The stateful-root slot is the constant
  `zeros(16)`, as the SHRINCS draft suggests for disabling a component.
- The per-address blind is pushed and dropped. It is in the leaf hash and used for nothing else.
- An option leaf is the mirror image: the stateless-root slot is `zeros(16)` and the anchor root is
  in the stateful-root slot.
- The wallet has `M` stateless keys. Address `i` uses key `m = PRF(C, "slpick", i) mod M`.
  `pk_seed_m = PRF(C, "slseed", m)[:16]`, `blind_i = PRF(C, "slblind", i)[:16]`.
- View key: `K (1) || C (32) || N (2) || M (2) || N anchor roots || M stateless roots`, which is
  `37 + 16(N + M)` bytes. No proof root.
- `OP_CHECKSHRINCS` accepts either signature kind for the 48-byte key, as the draft's
  `shrincs_verify` does. First signature byte `0xFF` is stateless: it is checked against the
  stateless-root slot, with the stateful-root slot prepended to the message. In the fallback leaf
  that slot is `zeros(16)`, so the stateless signature signs `zeros(16) || signed_msg`. Any other kind is
  stateful and is checked against the stateful-root slot.

### Spends

| Spend | Stack | Serialized witness |
|---|---|---:|
| Fast | signature 548, script 68, control block 129 | 751 (495 with w = 256) |
| Fallback | stateless signature 5,777, script 68, control block 33 | 5,884 |

- The fast spend is unchanged.
- The fallback spend needs no signing state. It works for a signer restored from seed and for an
  address whose anchors are all used.

### The two fallback leaves

| | Proof leaf | SHRINCS stateless leaf |
|---|---|---|
| Fallback witness | 4,419 | 5,884 |
| Assumptions | SHA-256, AES-128, VOLE-in-the-Head | SHA-256 only |
| Opcodes beyond the SHRINCS signature check | one (`OP_CHECKHDPROOF`) | none |
| Fallback spends link to each other | never | when they share one of the `M` keys |
| View key | `49 + 16N` | `37 + 16(N + M)` |
| Signing state needed | no | no |

### Linking

A fallback spend reveals `pk_seed_m` and the stateless root.

| Spends | Linked? |
|---|---|
| Two fallback spends, same one of the `M` keys | yes |
| Two fallback spends, different keys | no |
| A fallback spend and a fast spend | no, short of finding a 16-byte blind (see "Against a quantum attacker") |

With `F` fallback spends the expected number of linked pairs is `F(F-1)/(2M)`.

| Fallback spends | `M` | Expected linked pairs | Chance of no link at all |
|---:|---:|---:|---:|
| 10 | 1 | 45 (all link) | 0 |
| 10 | 64 | 0.70 | 0.48 |
| 10 | 1,024 | 0.044 | 0.96 |
| 100 | 1,024 | 4.8 | |

This is now a theorem (paper, "W-UNL, hash-only mode"): without the view key, nothing links two
addresses except a shared stateless key. Two fallback spends of the same address always link, as
they share the address.

### Blind slots

Found while writing the proofs. Fixed.

The earlier leaf put the blind in a root slot:

- What triggered it: the blind sat in a root slot, and the opcode accepts any signature whose
  recomputed root equals that slot.
- What an attacker did: made a key of their own under an honest seed and varied one tree node.
  Each try gave a new root. A hit on the blind of any leaf under that seed let them sign for
  that address. The root does not depend on the message (checked on the prototype's verifier).
- Who: someone who knows unopened blinds, so a view-key holder.
- Cost: about `2^128 / lambda` hashes, where `lambda` is the number of funded leaves under one seed.
  `2^16` funded addresses and `M = 64` gave about `2^118`. The whole `2^32` index space gave `2^102`.

The current leaf puts the constant `zeros(16)` in the unused slot and commits the blind with
`<blind> OP_DROP`. There is one target per seed. It costs 18 bytes per spend (733 to 751 fast,
5,866 to 5,884 fallback). Tests `test_option_leaf_slots`, `test_fallback_leaf_slots` and
`test_self_made_key_does_not_fit_a_slot` cover it.

The native format was not affected. The P2MR proof mode's option leaves were.

### Against a quantum attacker

Paper section "Quantum adversaries". The attacker queries the hashes in superposition. The
signature schemes and the PRF are assumed secure against it.

| Property | Holds up to about | What limits it |
|---|---|---|
| View-key holder cannot spend | 2^83 quantum hash queries (collision term) | 32-byte tree and message hashes |
| Same, disabled slot | 2^63 | 16-byte hashes of the signature scheme |
| Spends are unlinkable | 2^62 / sqrt(n), n = leaves of the addresses in play | the 16-byte blind |

- The first two rows are at the level of the hashes SHRINCS itself uses.
- The third row is this scheme's own. A fast spend shows the digest of one neighbouring option
  leaf and of the fallback leaf. If the key in such a leaf is already public from another spend,
  the only unknown in it is the 16-byte blind. A Grover search finds it in about 2^64 hash
  evaluations.
- That gives two links. A neighbouring option leaf under an anchor another address exposed: the two
  addresses belong to one wallet. The fallback leaf under a stateless key a fallback spend exposed:
  a fast spend joins that key's group.
- A 32-byte blind moves both to about 2^128. It costs 16 bytes per spend.
- Decision: the blind stays 16 bytes. The blind length shows in every spend, so a second length
  would split wallets into two visible classes. How to add 32 bytes later is written up in
  [issue 1](https://github.com/bhandras/hdshrincs/issues/1).
- The proof bound is `4 q sqrt(n) / 2^64`. It is looser than the attack for small `q`.

### Measured numbers

| | Value |
|---|---|
| Stateless signature | 5,777 bytes |
| P2MR fallback witness | 5,884 bytes. Per input 6,048 WU, 1,512.00 vB |
| P2MR fast witness | 751 bytes, 767 after one fee bump, 495 with w = 256 |
| View key, N = 1,024, M = 64 | 17,445 bytes (proof mode: 16,433) |
| View key, N = 1,024, M = 1,024 | 32,805 bytes |
| Stateless key generation | 287,743 hash calls, 0.23 s in Python |
| Stateless signing | 1,398,253 hash calls, about 1.1 to 1.2 s in Python |
| Stateless verification | about 1,560 hash calls (1,526 to 1,601 over 4 signatures), 1.3 ms in Python |

`M` is a trade. A larger `M` means fewer links between fallback spends and a larger view key. Each
extra key costs 16 view key bytes and one stateless key generation.

### Run

```sh
python3 tests/test_hashonly.py
python3 examples/06_hash_only.py   # about 7 seconds
```

## Limitations

From the paper:

- A break of the proof system or of the one-wayness assumptions lets anyone spend any destination,
  used or not.
- The lower bound on view key size is a heuristic, not a theorem.
- A leaked anchor secret plus the view key endangers the `K/N` fraction of addresses that committed
  to that anchor.
- The proof fallback needs a new output type with two verifiers. Hash-only mode needs a Merkle-root
  output type and a SHRINCS opcode only.
- As with BIP32, the view key holder sees the whole account.
- Unlinkability excludes amounts, timing, the transaction graph, repeated spends of one
  destination, and the fact that a spend used the fallback.

## Next steps

1. Shrink the fallback proof. Step 1 is done: the fallback went from 4,635 to 4,395 bytes (proof
   4,570 to 4,346, opening 65 to 49), and inputs can share one proof. Remaining options, none done:
   - fewer repetitions with deeper trees (not available under the v3 parameter set: the library's
     tables are compiled for tau = 11)
   - a lower `T_open` than 103 (non-standard parameter, saves 16 bytes per step)
   - other one-way functions (Rain, AIM3, LowMC, MQ), which need a different proof back end and
     new assumptions
2. Cryptanalysis of the hidden-input AES assumption, or switch to the standard direction.
3. Test the proof verifier against a prover that skips its own consistency check.
4. Specify top-up: epochs, index ranges, descriptor format.
5. Human cryptographic review.
6. Replace the stateless stand-in with the SHRINCS reference code.

## References

- SHRINCS draft BIP, <https://github.com/SHRINCS/shrincs-bip>, commit `9a04e765`.
- nazirk, "Introducing NAEST", Delving Bitcoin topic 3139, November 2026.
- Botta, Pospieszalski, Ragnoli, Ranvier, "ZKPoSP", ePrint 2026/1508.
- Alkadri et al., "Deterministic Wallets in a Quantum World", CCS 2020, ePrint 2020/1149.
- FAEST specification v3.0, <https://faest.info>.
- conduition, "Post Quantum HD Wallets with fallback SPHINCS keys", bitcoindev, 28 March 2026.
- Wuille, BIP32: Hierarchical Deterministic Wallets.

## License

No license chosen yet. `build.sh` fetches libtalos_voleith, which is AGPL-3.0-only, at build time.
It is not vendored.
