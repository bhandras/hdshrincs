# Running the prototype

Use Python 3.12 and synthetic data. Run each block from the repository root.
Start with the hash-only wallet. It needs no external libraries.

```sh
python3 examples/06_hash_only.py
python3 examples/07_bip39_restore.py
python3 -m unittest discover -s tests
```

The hash-only examples take under a minute each and the tests a few minutes: stateless keys and
signatures use the SHRINCS reference code, which is slow in Python.

## Optional proof engine

Install Git, CMake and a C compiler. [build.sh](../build.sh) downloads a pinned
libtalos_voleith revision and its submodule, then builds the C proof engine in `.deps/`.

```sh
./build.sh
python3 -m unittest discover -s tests
python3 examples/03_restore_and_fallback.py
python3 examples/05_p2mr.py
```

Without this build, tests requiring the proof engine skip. A SHA-256 substitute for
the AES function changes the native and P2MR proof addresses. Hash-only outputs
use the stateless fallback and are independent of that substitution.

## Examples

Examples 01–04 use the native format, 05 uses P2MR with a proof leaf, and 06–07
use hash-only P2MR. Their wallet parameters vary.

| File | What it shows |
|---|---|
| [examples/01_watch_only_invoices.py](../examples/01_watch_only_invoices.py) | Derive addresses from the view key alone. |
| [examples/02_spend_and_fee_bump.py](../examples/02_spend_and_fee_bump.py) | Builds a spend transaction, its weight and fee. An RBF bump costs 16 more bytes. Compares with P2TR and plain SHRINCS. |
| [examples/03_restore_and_fallback.py](../examples/03_restore_and_fallback.py) | A restore with lost state must use the proof fallback. |
| [examples/04_chain_observer.py](../examples/04_chain_observer.py) | What a chain observer can and cannot link. |
| [examples/05_p2mr.py](../examples/05_p2mr.py) | P2MR (BIP 360) script trees: CHECKSIGMUX key leaves with hypothetical scheme flags, and a hypothetical proof opcode. Witness stack items, fee bump, fallback, size table. |
| [examples/06_hash_only.py](../examples/06_hash_only.py) | Hash-only mode. Fast spend, then stateless spends from a seed-only restore, which spends link, and a size table. Needs no `./build.sh`. |
| [examples/07_bip39_restore.py](../examples/07_bip39_restore.py) | BIP39 words to a wallet, a restore with the original parameters, what the restored wallet can and must not do. Needs no `./build.sh`. |
| [examples/08_compare.py](../examples/08_compare.py) | Compare [address lists and pool costs](COSTS.md#how-often-does-the-fallback-matter). Optional `--timings` runs the reference code. |

## Lean and paper

With elan installed, build the [formalization](../lean/README.md) using the pinned toolchain.

```sh
(cd lean && lake build)
```

With Tectonic installed, rebuild the [paper](../paper/hdshrincs.pdf).

```sh
(cd paper && tectonic hdshrincs.tex)
```
