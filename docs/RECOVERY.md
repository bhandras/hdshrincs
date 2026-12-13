# Recovering addresses after losing state

Use synthetic data only. [Example 07](../examples/07_bip39_restore.py) runs a recovery
with a public BIP39 test vector. The [seed code](../hdshrincs/bip39.py) accepts a sentence
without validating its checksum.

The seed and original wallet parameters recover the addresses. They cannot tell the signer
which one-time keys have already signed. Even a signature that never reached the chain
may have used a key. The signer keeps this record in its state store
([state.py](../hdshrincs/state.py)), not in the words.

```
words  --BIP39: PBKDF2-HMAC-SHA512, 2048 rounds-->         64-byte BIP39 seed
       --HMAC-SHA512 with key "HD-SHRINCS seed", 32 bytes-->  wallet seed
```

BIP32 uses a different HMAC label at the second step. See [the seed specification](SPEC.md#seed-from-bip39-words).

## Backup checklist

| Item | In the words? | If it is wrong |
|---|---|---|
| Words | yes | a different wallet without an error |
| Passphrase, if one was used | no | a different wallet without an error |
| `N`, `K`, anchor depth, account number, anchor parameter set | no | a different wallet without an error |
| `M` (hash-only mode) | no | some addresses match, the others are missing |
| Which one-time keys are used, which anchor serves which address | no | cannot be recovered |

The parameters are not secret. Write them down with the words. A deployed standard would fix them,
as BIP44 fixes its path.

## Recovery steps

1. Words to wallet seed (`bip39.seed_from_words`).
2. Build the signer with the original parameters and `restored=True`. That turns the fast path off.
3. Re-derive the view key. It is identical to the old one.
4. Scan addresses 0, 1, 2, ... for funds, with a gap limit as for BIP32. The prototype has no
   scanner.
5. Spend what is found on the fallback path. Hash-only mode: 5,886 bytes per input. The native proof costs 4,395 bytes before framing, or several inputs can share one proof.
   The P2MR proof fallback costs 4,419 bytes including framing.
6. To get cheap spends back, move the funds to a wallet made from new words.

The old addresses keep working after a restore. Coins sent to them spend on the fallback.

## Mistakes to avoid

| Do not | Why |
|---|---|
| Fast-spend from a restored wallet | The wallet does not know which one-time keys are used. A one-time key that signs two messages lets others forge with it. `restored=True` blocks this, and so does a signer that starts without its state record. Example 07, step 8, shows the reuse when a restore is started as a new wallet with `create=True`. |
| Restore an old device image, file backup or VM snapshot and go on fast-spending | Old state is lost state. A plain state file does not notice: only a monotonic counter catches an old record, and the prototype has the hook for one but no hardware counter. If the copy is older than the last signature, restore from the words with `restored=True`. |
| Sign on two devices made from the same words | They do not share state. One device signs. The others hold the view key only. |
| Start a new pool from the same words | A new pool needs randomness that is not in the seed. This is the SHRINCS rule for lost state. A new account number is safe only if it never signed on any device, which a restore cannot check. New words are certain. |
| Take the wallet seed from a BIP32 key (an xprv or a child key) | Then a broken elliptic-curve key leads to it. Take it from the BIP39 seed as above. |
| Guess the parameters | Some or all addresses can silently change. |

One privacy cost in hash-only mode: fallback spends that share one of the `M` stateless keys link
to each other. A sweep after a restore shows those groups. Inputs of one transaction are linked
anyway.
