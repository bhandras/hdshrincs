/-
The last step of the unlinkability proof.

After the hybrids in the paper (PRF outputs replaced by random values,
proofs simulated, unopened leaves replaced by random digests), one fast
spend shows a function `tr` of two things only: the randomness of its
address and the randomness of the one anchor it opens.

This file proves that the real wallet (one table of anchors, each opened by
at most one address) and `m` independent wallets compute the *same* function
`view tr` of `m` distinct table coordinates, and that selecting distinct
coordinates of a table is a product projection up to a bijection. The uniform
distribution on a table therefore pushes forward to the uniform distribution
on those coordinates in both worlds. That measure-theoretic sentence is the
only part left to the paper.
-/
namespace HdShrincs

/-- A bijection, spelled out so the file needs no library. -/
structure Bij (α β : Type) where
  to : α → β
  inv : β → α
  left : ∀ a, inv (to a) = a
  right : ∀ b, to (inv b) = b

/-- Table coordinates that a selector does not hit. -/
def Rest {J : Type} {m : Nat} (sel : Fin m → J) : Type :=
  { j : J // ∀ k, sel k ≠ j }

open Classical in
/-- A table over `J` is the same thing as its values on `m` distinct selected
coordinates together with its values everywhere else. -/
noncomputable def splitBij {J R : Type} {m : Nat} (sel : Fin m → J)
    (inj : ∀ a b, sel a = sel b → a = b) :
    Bij (J → R) ((Fin m → R) × (Rest sel → R)) where
  to f := (fun k => f (sel k), fun j => f j.1)
  inv p := fun j =>
    if h : ∃ k, sel k = j then p.1 (choose h)
    else p.2 ⟨j, fun k hk => h ⟨k, hk⟩⟩
  left f := by
    funext j
    by_cases h : ∃ k, sel k = j
    · simp only [dif_pos h]
      rw [choose_spec h]
    · simp only [dif_neg h]
  right p := by
    apply Prod.ext
    · funext k
      have h : ∃ k', sel k' = sel k := ⟨k, rfl⟩
      simp only [dif_pos h]
      rw [inj _ _ (choose_spec h)]
    · funext j
      have h : ¬ ∃ k, sel k = j.1 := fun ⟨k, hk⟩ => j.2 k hk
      simp only [dif_neg h]
      rfl

section Worlds

variable {AnchorRand AddrRand Out Idx : Type} {N m : Nat}

/-- One wallet, `m` spends. Spend `k` is for address `idx k` and opens anchor
`assign k`. `addr` and `anch` are the wallet's randomness tables. -/
def realView (tr : AddrRand → AnchorRand → Out) (idx : Fin m → Idx)
    (assign : Fin m → Fin N) (addr : Idx → AddrRand) (anch : Fin N → AnchorRand) :
    Fin m → Out :=
  fun k => tr (addr (idx k)) (anch (assign k))

/-- `m` independent wallets, one spend each. Wallet `k` has its own tables. -/
def idealView (tr : AddrRand → AnchorRand → Out) (idx : Fin m → Idx)
    (assign : Fin m → Fin N) (addr : Fin m × Idx → AddrRand)
    (anch : Fin m × Fin N → AnchorRand) : Fin m → Out :=
  fun k => tr (addr (k, idx k)) (anch (k, assign k))

/-- What an observer sees, as a function of `m` address values and `m` anchor values. -/
def view (tr : AddrRand → AnchorRand → Out) (a : Fin m → AddrRand)
    (b : Fin m → AnchorRand) : Fin m → Out :=
  fun k => tr (a k) (b k)

theorem pair_inj {A : Type} (g : Fin m → A) :
    ∀ a b : Fin m, (a, g a) = (b, g b) → a = b :=
  fun _ _ h => (Prod.mk.inj h).1

/-- **Real world.** With distinct addresses and one anchor per address, the
transcript is `view tr` of the selected coordinates of the two tables. -/
theorem real_factors (tr : AddrRand → AnchorRand → Out) (idx : Fin m → Idx)
    (assign : Fin m → Fin N) (hidx : ∀ a b, idx a = idx b → a = b)
    (hassign : ∀ a b, assign a = assign b → a = b)
    (addr : Idx → AddrRand) (anch : Fin N → AnchorRand) :
    realView tr idx assign addr anch =
      view tr ((splitBij idx hidx).to addr).1 ((splitBij assign hassign).to anch).1 :=
  rfl

/-- **Ideal world.** The same function of selected coordinates, for any
`idx` and `assign`: coordinates of different wallets are always distinct. -/
theorem ideal_factors (tr : AddrRand → AnchorRand → Out) (idx : Fin m → Idx)
    (assign : Fin m → Fin N) (addr : Fin m × Idx → AddrRand)
    (anch : Fin m × Fin N → AnchorRand) :
    idealView tr idx assign addr anch =
      view tr ((splitBij (fun k => (k, idx k)) (pair_inj idx)).to addr).1
        ((splitBij (fun k => (k, assign k)) (pair_inj assign)).to anch).1 :=
  rfl

/-- Every choice of the selected coordinates is reached, with the rest of
the table free. So no value of the selected coordinates is favoured. -/
theorem selected_free {J R : Type} (sel : Fin m → J)
    (inj : ∀ a b, sel a = sel b → a = b) (want : Fin m → R) (rest : Rest sel → R) :
    ((splitBij sel inj).to ((splitBij sel inj).inv (want, rest))) = (want, rest) :=
  (splitBij sel inj).right (want, rest)

end Worlds

end HdShrincs
