/-
The fast-path budget. Each fast spend of a new address opens an anchor no
other address has opened. With `n` anchors that can happen at most `n` times.
-/
namespace HdShrincs

/-- An injection from `Fin m` into `Fin n` forces `m ≤ n`. -/
theorem budget : ∀ (n m : Nat) (f : Fin m → Fin n),
    (∀ a b, f a = f b → a = b) → m ≤ n := by
  intro n
  induction n with
  | zero =>
      intro m f _
      cases m with
      | zero => exact Nat.le_refl 0
      | succ m => exact (f ⟨0, Nat.succ_pos m⟩).elim0
  | succ n ih =>
      intro m f inj
      cases m with
      | zero => exact Nat.zero_le _
      | succ m =>
          have hne : ∀ i : Fin m,
              (f ⟨i.val, Nat.lt_succ_of_lt i.isLt⟩).val ≠ (f ⟨m, Nat.lt_succ_self m⟩).val := by
            intro i h
            have h2 := inj _ _ (Fin.ext h)
            have h3 : i.val = m := congrArg Fin.val h2
            exact absurd h3 (Nat.ne_of_lt i.isLt)
          let g : Fin m → Fin n := fun i =>
            if h : (f ⟨i.val, Nat.lt_succ_of_lt i.isLt⟩).val < (f ⟨m, Nat.lt_succ_self m⟩).val then
              ⟨(f ⟨i.val, Nat.lt_succ_of_lt i.isLt⟩).val, by
                have := (f ⟨m, Nat.lt_succ_self m⟩).isLt
                omega⟩
            else
              ⟨(f ⟨i.val, Nat.lt_succ_of_lt i.isLt⟩).val - 1, by
                have := hne i
                have := (f ⟨i.val, Nat.lt_succ_of_lt i.isLt⟩).isLt
                omega⟩
          have ginj : ∀ a b, g a = g b → a = b := by
            intro a b hab
            have ha := hne a
            have hb := hne b
            have key : (f ⟨a.val, Nat.lt_succ_of_lt a.isLt⟩).val =
                (f ⟨b.val, Nat.lt_succ_of_lt b.isLt⟩).val := by
              simp only [g] at hab
              split at hab <;> split at hab <;> simp only [Fin.mk.injEq] at hab <;> omega
            have h2 := inj _ _ (Fin.ext key)
            have h3 := congrArg Fin.val h2
            exact Fin.ext h3
          exact Nat.succ_le_succ (ih m g ginj)

/-- **Budget.** `n + 1` spends over `n` anchors: two of them open the same
anchor, and every observer recomputes that anchor's root for both. -/
theorem shared_anchor (n : Nat) (assign : Fin (n + 1) → Fin n) :
    ∃ a b, a ≠ b ∧ assign a = assign b := by
  apply Classical.byContradiction
  intro h
  have inj : ∀ a b, assign a = assign b → a = b := by
    intro a b hab
    apply Classical.byContradiction
    intro hne
    exact h ⟨a, b, hne, hab⟩
  have := budget n (n + 1) assign inj
  omega

end HdShrincs
