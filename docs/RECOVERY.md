# Recovering addresses after losing state

The seed and original wallet parameters give you back the same
addresses. To find payments, you still need to scan the blockchain.
Even a complete scan can't tell you which one-time keys are safe
to use.

Suppose you sign a replacement transaction to raise the fee, but the
original confirms before you broadcast the replacement. The chain
shows one signature. You've used two keys. Only the signer's
[state store](../hdshrincs/state.py) records both.

**Use synthetic data only.**
[Example 07](../examples/07_bip39_restore.py)
uses a public BIP39 test vector. The [prototype](../hdshrincs/bip39.py)
accepts a sentence without checking its checksum.

```
words  --BIP39: PBKDF2-HMAC-SHA512, 2048 rounds-->         64-byte BIP39 seed
       --HMAC-SHA512 with key "HD-SHRINCS seed", 32 bytes-->  wallet seed
```

HD-SHRINCS and BIP32 use different HMAC labels in the second step.
The [seed specification](LAB.md#seed-from-bip39-words) gives the
exact inputs.

## Backup checklist

Keep a copy of the wallet parameters with the words. The parameters
are public, and this prototype leaves you to choose values that a
standard could fix, much as BIP44 fixes a derivation path.

| Item | In the words? | If it is wrong |
|---|---|---|
| Words | yes | a different wallet without an error |
| Passphrase, if one was used | no | a different wallet without an error |
| `N`, `K`, anchor depth, account number, anchor parameter set | no | a different wallet without an error |
| `M` (hash-only mode) | no | some addresses match, the others are missing |
| Which one-time keys are used, which anchor serves which address | no | cannot be recovered |

## Recovery steps

1. Derive the wallet seed with `bip39.seed_from_words`. Include the
   original passphrase if you used one.
2. Load the original parameters and set `restored=True`. This disables
   fast signing while letting you reproduce the original view key.
3. Derive the output scripts again, starting at index 0. Scan for
   matching outputs through the range of issued indices, including
   gaps. If you rely on a gap limit as in BIP32 wallets, a long run
   of unused addresses can hide later payments. The prototype leaves
   scanning to the wallet.
4. Spend any funds you find through the fallback. The old addresses
   can still receive payments, and those coins also use the fallback.
5. To use the fast path again, move the funds to a wallet created
   from fresh words.

For the hash-only wallet, each fallback witness takes 5,886 bytes.
A sweep reveals which inputs share one of the `M` stateless keys,
even across transactions. Grouping inputs in one transaction
already links them.

The experimental P2MR proof costs 4,419 bytes including framing.
The native proof format takes 4,395 bytes before framing and lets
several inputs share a proof.

## Mistakes to avoid

**Starting over with `create=True`.** A signer without its record
normally refuses fast spends. Starting a new wallet from a used seed
resets the counters and can reuse a one-time key. Signing different
messages with that key can enable a forgery. Step 8 of example 07
reproduces the mistake.

**Trusting an old snapshot.** A device image, file backup or VM
snapshot can predate the latest signature. A plain state file can't
detect that rollback. The prototype has a hook for a monotonic
counter but no hardware counter. If the record may be stale, restore
with `restored=True`.

**Running two independent signers.** Two devices with the same words
can both pick the same one-time key. Keep one signer and give the
other devices the view key.

**Reusing the words for a new pool.** After losing state you can't
establish that a particular account number has never signed on any
device. Fresh words supply the new randomness SHRINCS requires.

**Deriving the seed from a BIP32 key.** Anyone who recovers that
elliptic-curve private key could then derive the wallet seed too.
Start from the BIP39 seed as shown above.

**Guessing the parameters.** A wrong value can silently change some
or all addresses. In particular, finding one familiar address doesn't
tell you that `M` is correct.
