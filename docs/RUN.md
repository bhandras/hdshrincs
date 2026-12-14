# Running the prototype

Start with example 06. It derives an address from a view key and
spends from it. Example 07 then shows what changes when the signer
has only its backup words and wallet parameters.

Both run on Python 3.12 with the standard library. Use synthetic data
only and run the commands from the repository root.

```sh
python3 examples/06_hash_only.py
python3 examples/07_bip39_restore.py
python3 -m unittest discover -s tests
```

Allow up to a minute per example and a few minutes for the tests.
The Python reference implementation spends much of that time
generating stateless keys and signing.

## Optional proof engine

You only need the C library to try the proof variants. Install Git,
CMake and a C compiler, then run [build.sh](../build.sh). It fetches
a pinned revision of libtalos_voleith and its submodule and builds
the proof engine in `.deps/`.

```sh
./build.sh
python3 -m unittest discover -s tests
python3 examples/03_restore_and_fallback.py
python3 examples/05_p2mr.py
```

Without the library, the test suite skips cases that require the
proof engine. The prototype also substitutes SHA-256 for AES, so
native and P2MR proof addresses change when you install the library.
Hash-only addresses stay the same.

## Examples

Examples 01–04 use the native format. Example 05 moves the proof
into a P2MR script tree, while 06 and 07 use the hash-only wallet.
Check the parameters in each example before comparing their results.

| File | What it shows |
|---|---|
| [01 · Watch only](../examples/01_watch_only_invoices.py) | Derive addresses with just the view key. |
| [02 · Fee bump](../examples/02_spend_and_fee_bump.py) | Compare weight and fees with Taproot and plain SHRINCS. The first replacement adds 16 bytes. |
| [03 · Restore](../examples/03_restore_and_fallback.py) | Spend with a proof after losing the signing record. |
| [04 · Chain observer](../examples/04_chain_observer.py) | See which spends an observer can link. |
| [05 · P2MR](../examples/05_p2mr.py) | Inspect the witness for a first spend, fee bump and fallback under proposed BIP 360 rules with hypothetical CHECKSIGMUX flags and a proof opcode. |
| [06 · Hash-only wallet](../examples/06_hash_only.py) | Compare fast and stateless witness sizes and see which fallback spends share a key. |
| [07 · BIP39 recovery](../examples/07_bip39_restore.py) | Restore the wallet from words and see why the signer disables the fast path. |
| [08 · Address lists](../examples/08_compare.py) | Compare [lists and pools](COSTS.md#how-often-does-the-fallback-matter). Add `--timings` to run the reference code. |

## Lean and paper

To check the [formal proofs](../lean/README.md), install `elan`.
It selects the Lean version pinned in the repository.

```sh
(cd lean && lake build)
```

To rebuild the [paper](../paper/hdshrincs.pdf), install Tectonic
and run the following command.

```sh
(cd paper && tectonic hdshrincs.tex)
```
