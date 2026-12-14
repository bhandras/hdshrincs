/-
Byte accounting, checked by evaluation. Layouts are in docs/SPEC.md.
-/
namespace HdShrincs

/-- SHRINCS stateful signature: indicator, randomizer, leaf index, counter,
32 chain values, and `q + 1` authentication nodes for the `q`-th signature.
Holds for `q` below the anchor depth and `q + 1 <= 8`, where the leaf index
is one byte. In general the index is `ceil(min(t, 64) / 8)` bytes at leaf
depth `t` (docs/SPEC.md, section 4). Every use below has `q <= 2`. -/
def statefulSig (q : Nat) : Nat := 1 + 16 + 1 + 2 + 32 * 16 + 16 * (q + 1)

/-- The same signature with `chains` chain values. 32 for w = 16, 16 for w = 256. -/
def statefulSigC (chains q : Nat) : Nat := 1 + 16 + 1 + 2 + chains * 16 + 16 * (q + 1)

/-- Chain calls in one verification: every chain is walked to its top, and
the digits sum to the target. -/
def verifyCalls (chains w target : Nat) : Nat := chains * (w - 1) - target

/-- Fast witness for a signature of `sig` bytes. -/
def fastWitnessS (levels sig : Nat) : Nat := 3 + 4 * 16 + sig + 16 * (levels + 1)

/-- Fast witness: 3 header bytes, salt, anchor seed, blind, anchor root, the
signature, `levels` siblings and the fallback leaf. -/
def fastWitness (levels q : Nat) : Nat := 3 + 4 * 16 + statefulSig q + 16 * (levels + 1)

/-- Measured proof size for `n` outputs sharing one authority (lab-v1).
3642 fixed, then 64 witness bytes times 11 repetitions per output. -/
def proofBytes (n : Nat) : Nat := 3642 + 704 * n

/-- The lab-v0 proof: one more committed state per output and a 48-byte header. -/
def proofBytesV0 (n : Nat) : Nat := 3690 + 880 * n

/-- Fallback opening: mode byte, salt, y, option root. -/
def openingBytes : Nat := 1 + 3 * 16

/-- Fallback witness: the opening, then the proof. -/
def fallbackWitness : Nat := openingBytes + proofBytes 1

/-- `n` fallback inputs of one wallet sharing one proof. -/
def fallbackBatch (n : Nat) : Nat := n * openingBytes + proofBytes n

def xpubBytes (anchors : Nat) : Nat := 1 + 32 + 16 + 16 * anchors

/-- A serialized witness item of `n` bytes: compact-size length, then the bytes. -/
def item (n : Nat) : Nat := (if n < 253 then 1 else 3) + n

/-- The native fast witness as one stack item, with the item count. -/
def fastSerialized (levels q : Nat) : Nat := 1 + item (fastWitness levels q)

/-- A CHECKSIGMUX key leaf script: push 16 (blind), OP_DROP, push 49 (scheme
flag and 48-byte key), OP_CHECKSIG. -/
def keyScript : Nat := (1 + 16) + 1 + (1 + 1 + 48) + 1

/-- P2MR fast witness: item count, signature with its hash_type byte, 69-byte
option script, control block of one byte and `levels + 1` siblings of 32 bytes. -/
def p2mrFast (levels q : Nat) : Nat :=
  1 + item (statefulSig q + 1) + item keyScript + item (1 + 32 * (levels + 1))

/-- `p2mrFast` for a signature of `sig` bytes, before its hash_type byte. -/
def p2mrFastS (levels sig : Nat) : Nat :=
  1 + item (sig + 1) + item keyScript + item (1 + 32 * (levels + 1))

/-- SHRINCS stateless signature: indicator, randomizer, `k` FORS openings of
`a + 1` values, and `d` XMSS signatures of `len` chain values and `h` nodes. -/
def statelessSig (k a d len h : Nat) : Nat := 1 + 16 + 16 * k * (a + 1) + d * 16 * (len + h)

/-- P2MR hash-only fallback: item count, stateless signature with its hash_type
byte, 69-byte key script, control block with one sibling. -/
def p2mrStateless : Nat :=
  1 + item (statelessSig 10 13 5 35 9 + 1) + item keyScript + item (1 + 32)

/-- Hash-only view key: K, chain code, two counts, `n` anchor roots, `m` stateless roots. -/
def viewHashOnly (n m : Nat) : Nat := 1 + 32 + 2 + 2 + 16 * (n + m)

def p2mrFallback : Nat := 1 + item (proofBytes 1) + item 34 + item (1 + 32)

theorem stateful_first : statefulSig 0 = 548 := by decide
theorem fast_k8 : fastWitness 3 0 = 679 := by decide
theorem fast_k8_overhead : fastWitness 3 0 - (548 + 48) = 83 := by decide
theorem fee_bump : fastWitness 3 1 = fastWitness 3 0 + 16 := by decide
theorem fallback_total : fallbackWitness = 4395 := by decide
theorem fallback_saving : proofBytesV0 1 + 65 - fallbackWitness = 240 := by decide
theorem batch_of_4 : fallbackBatch 4 = 6654 := by decide
theorem fallback_below_shrincs_stateless : fallbackWitness < 5777 + 48 := by decide
theorem key_script : keyScript = 69 := by decide
theorem p2mr_fast_k8 : p2mrFast 3 0 = 753 := by decide
theorem p2mr_fast_overhead : p2mrFast 3 0 = fastSerialized 3 0 + 70 := by decide
theorem p2mr_fee_bump : p2mrFast 3 1 = p2mrFast 3 0 + 16 := by decide
theorem p2mr_fallback : p2mrFallback = 4419 := by decide
theorem p2mr_fallback_overhead : p2mrFallback = (1 + item fallbackWitness) + 20 := by decide
theorem sig_w16 : statefulSigC 32 0 = statefulSig 0 := by decide
theorem sig_w256 : statefulSigC 16 0 = 292 := by decide
theorem fast_k8_w256 : fastWitnessS 3 (statefulSigC 16 0) = 423 := by decide
theorem fast_w256_saving : fastWitness 3 0 - fastWitnessS 3 (statefulSigC 16 0) = 256 := by decide
theorem p2mr_fast_k8_w256 : p2mrFastS 3 (statefulSigC 16 0) = 497 := by decide
theorem verify_calls_w16 : verifyCalls 32 16 240 = 240 := by decide
theorem verify_calls_w256 : verifyCalls 16 256 2040 = 2040 := by decide
theorem stateless_sig : statelessSig 10 13 5 35 9 = 5777 := by decide
theorem p2mr_stateless : p2mrStateless = 5886 := by decide
theorem p2mr_stateless_over_proof : p2mrStateless = p2mrFallback + 1467 := by decide
theorem view_hash_only_1024_64 : viewHashOnly 1024 64 = 17445 := by decide
/-- The view keys quoted in the README FAQ. -/
theorem view_hash_only_64_4 : viewHashOnly 64 4 = 1125 := by decide
theorem view_hash_only_1024_4 : viewHashOnly 1024 4 = 16485 := by decide
/-- Third signature of one address. `statefulSig q` holds for `q` below the anchor depth. The
last leaf, `q` equal to the depth, has the same path length as the one before it, so the fourth
signature at depth 3 is also 785 bytes (measured in `tests/test_bip39.py`). -/
theorem p2mr_third_signature : p2mrFast 3 2 = 785 := by decide
theorem xpub_1024 : xpubBytes 1024 = 16433 := by decide

/-- The formula reproduces every measured proof size (1, 2, 4, 8, 16 outputs). -/
theorem proof_fit :
    proofBytes 1 = 4346 ∧ proofBytes 2 = 5050 ∧ proofBytes 4 = 6458 ∧
    proofBytes 8 = 9274 ∧ proofBytes 16 = 14906 := by decide

end HdShrincs
