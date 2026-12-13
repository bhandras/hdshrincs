/-
Byte accounting, checked by evaluation. Layouts are in docs/SPEC.md.
-/
namespace HdShrincs

/-- SHRINCS stateful signature: indicator, randomizer, leaf index, counter,
32 chain values, and `q + 1` authentication nodes for the `q`-th signature. -/
def statefulSig (q : Nat) : Nat := 1 + 16 + 1 + 2 + 32 * 16 + 16 * (q + 1)

/-- Fast witness: 3 header bytes, salt, anchor seed, blind, the signature,
`levels` siblings and the fallback leaf. -/
def fastWitness (levels q : Nat) : Nat := 3 + 3 * 16 + statefulSig q + 16 * (levels + 1)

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

theorem stateful_first : statefulSig 0 = 548 := by decide
theorem fast_k8 : fastWitness 3 0 = 663 := by decide
theorem fast_k8_overhead : fastWitness 3 0 - (548 + 48) = 67 := by decide
theorem fee_bump : fastWitness 3 1 = fastWitness 3 0 + 16 := by decide
theorem fallback_total : fallbackWitness = 4395 := by decide
theorem fallback_saving : proofBytesV0 1 + 65 - fallbackWitness = 240 := by decide
theorem batch_of_4 : fallbackBatch 4 = 6654 := by decide
theorem fallback_below_shrincs_stateless : fallbackWitness < 5777 + 48 := by decide
theorem xpub_1024 : xpubBytes 1024 = 16433 := by decide

/-- The formula reproduces every measured proof size (1, 2, 4, 8, 16 outputs). -/
theorem proof_fit :
    proofBytes 1 = 4346 ∧ proofBytes 2 = 5050 ∧ proofBytes 4 = 6458 ∧
    proofBytes 8 = 9274 ∧ proofBytes 16 = 14906 := by decide

end HdShrincs
