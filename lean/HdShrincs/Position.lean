import HdShrincs.Unlink

/-!
The position lemma after the game has hidden the order of the picks.

Fix the pick set A, the history, the assigned anchors and the allocation
coins jointly. On success Rule A now selects a fixed member t of A. The
remaining randomness is a uniform bijection from positions to A. We split
that bijection into the revealed position and an ordering normalized to
put t at a fixed reference position. The second factor is the same for
every position. No probability library is needed for this counting step.
-/

namespace HdShrincs.Position

variable {k : Nat} {A : Type}

/-- Exchange two positions, including the case where they coincide. -/
private def swap (i j x : Fin k) : Fin k :=
  if x = i then j else if x = j then i else x

private theorem swap_twice (i j x : Fin k) : swap i j (swap i j x) = x := by
  by_cases hi : x = i
  · subst x
    by_cases h : j = i <;> simp [swap, h]
  by_cases hj : x = j
  · subst x
    simp [swap, hi]
  simp [swap, hi, hj]

/-- Reorder a fixed candidate set without changing its members. -/
private def exchange (i j : Fin k) (p : Bij (Fin k) A) : Bij (Fin k) A where
  to x := p.to (swap i j x)
  inv t := swap i j (p.inv t)
  left x := by simp only [p.left, swap_twice]
  right t := by simp only [swap_twice, p.right]

private theorem exchange_twice (i j : Fin k) (p : Bij (Fin k) A) :
    exchange i j (exchange i j p) = p := by
  simp [exchange, swap_twice]

/-- All orderings in which the selected anchor appears at position i. -/
def At (t : A) (i : Fin k) := { p : Bij (Fin k) A // p.inv t = i }

/-- Every possible position has the same number of orderings. -/
def positionBij (t : A) (ref : Fin k) :
    Bij (Bij (Fin k) A) (Fin k × At t ref) where
  to p := (p.inv t, ⟨exchange (p.inv t) ref p, by simp [exchange, swap]⟩)
  inv z := exchange z.1 ref z.2.val
  left p := exchange_twice _ _ p
  right z := by
    obtain ⟨j, p, hp⟩ := z
    have h : (exchange j ref p).inv t = j := by
      change swap j ref (p.inv t) = j
      rw [hp]
      by_cases he : ref = j <;> simp [swap, he]
    apply Prod.ext
    · exact h
    · apply Subtype.ext
      change exchange ((exchange j ref p).inv t) ref (exchange j ref p) = p
      rw [h, exchange_twice]

/-- The first coordinate is exactly the position revealed by the spend. -/
theorem revealed_position (t : A) (ref : Fin k) (p : Bij (Fin k) A) :
    ((positionBij t ref).to p).1 = p.inv t := rfl

end HdShrincs.Position
