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

/-- Measured proof size of the fallback relation for `n` inputs. -/
def proofBytes (n : Nat) : Nat := 3690 + 880 * n

/-- Fallback witness: mode byte, salt, x, y, option root, then the proof. -/
def fallbackWitness : Nat := 1 + 4 * 16 + proofBytes 1

def xpubBytes (anchors : Nat) : Nat := 1 + 32 + 16 + 16 * anchors

theorem stateful_first : statefulSig 0 = 548 := by decide
theorem fast_k8 : fastWitness 3 0 = 663 := by decide
theorem fast_k8_overhead : fastWitness 3 0 - (548 + 48) = 67 := by decide
theorem fee_bump : fastWitness 3 1 = fastWitness 3 0 + 16 := by decide
theorem fallback_total : fallbackWitness = 4635 := by decide
theorem fallback_below_shrincs_stateless : fallbackWitness < 5777 + 48 := by decide
theorem xpub_1024 : xpubBytes 1024 = 16433 := by decide

/-- The formula reproduces every proof size measured with the earlier prototype. -/
theorem proof_fit :
    proofBytes 1 = 4570 ∧ proofBytes 2 = 5450 ∧ proofBytes 4 = 7210 ∧
    proofBytes 8 = 10730 ∧ proofBytes 16 = 17770 := by decide

end HdShrincs
