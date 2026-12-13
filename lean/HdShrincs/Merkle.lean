/-
Binding of a tagged Merkle path, in the collision-free model.

The paper bounds the probability that some hash query hits a digest of the
honest tree on a different input. This file proves what follows once that
event is excluded: a path that recomputes the honest root opens exactly the
honest leaf at that position, and has exactly the honest length.
-/
namespace HdShrincs

/-- Perfect binary tree of depth `n` with leaf payloads in `α`. -/
inductive PTree (α : Type) : Nat → Type
  | leaf : α → PTree α 0
  | node : PTree α n → PTree α n → PTree α (n + 1)

/-- `L` hashes a leaf payload. `N d a b` hashes two children whose height is `d`. -/
structure TreeHash (α δ : Type) where
  L : α → δ
  N : Nat → δ → δ → δ

variable {α δ : Type}

/-- Root of an honest tree. -/
def PTree.root (h : TreeHash α δ) : {n : Nat} → PTree α n → δ
  | _, .leaf a => h.L a
  | n + 1, .node l r => h.N n (PTree.root h l) (PTree.root h r)

/-- Leaf reached by a top-first list of directions. `true` means go right. -/
def PTree.get : {n : Nat} → PTree α n → List Bool → Option α
  | _, .leaf a, [] => some a
  | _, .leaf _, _ :: _ => none
  | _, .node _ _, [] => none
  | _, .node l r, b :: bs => if b then PTree.get r bs else PTree.get l bs

/-- All leaf payloads, left to right. -/
def PTree.leaves : {n : Nat} → PTree α n → List α
  | _, .leaf a => [a]
  | _, .node l r => PTree.leaves l ++ PTree.leaves r

/-- What a verifier computes from a leaf digest and a top-first path of
`(direction, sibling)` pairs. The height tag of a step is the number of
steps below it, so a verifier cannot be handed a different tree shape. -/
def recompute (h : TreeHash α δ) (x : δ) : List (Bool × δ) → δ
  | [] => x
  | (b, s) :: ps =>
      if b then h.N ps.length s (recompute h x ps)
      else h.N ps.length (recompute h x ps) s

theorem PTree.get_mem : ∀ {n : Nat} (t : PTree α n) (p : List Bool) (v : α),
    t.get p = some v → v ∈ t.leaves := by
  intro n t
  induction t with
  | leaf a =>
      intro p v hv
      cases p with
      | nil =>
          simp only [PTree.get, Option.some.injEq] at hv
          simp [PTree.leaves, hv]
      | cons b bs => simp [PTree.get] at hv
  | node l r ihl ihr =>
      intro p v hv
      cases p with
      | nil => simp [PTree.get] at hv
      | cons b bs =>
          cases b with
          | true =>
              simp only [PTree.get, if_true] at hv
              simp [PTree.leaves, ihr bs v hv]
          | false =>
              simp only [PTree.get] at hv
              simp [PTree.leaves, ihl bs v (by simpa using hv)]

/-- `h` binds the honest tree `t`: no other input hashes to one of its leaf
or node digests, and no leaf digest is a node digest. One side of every
equation is an honest value, so this is second-preimage resistance, not
collision resistance. -/
def TreeHash.Binds (h : TreeHash α δ) : {n : Nat} → PTree α n → Prop
  | _, .leaf a =>
      (∀ v, h.L v = h.L a → v = a) ∧ (∀ d x y, h.N d x y ≠ h.L a)
  | n + 1, .node l r =>
      (∀ d x y, h.N d x y = h.N n (PTree.root h l) (PTree.root h r) →
          d = n ∧ x = PTree.root h l ∧ y = PTree.root h r) ∧
      (∀ v, h.L v ≠ h.N n (PTree.root h l) (PTree.root h r)) ∧
      TreeHash.Binds h l ∧ TreeHash.Binds h r

/-- **Path binding.** If `h` binds the honest tree, a path that recomputes
its root has the honest length and opens the honest leaf at the position its
directions name. -/
theorem path_binding (h : TreeHash α δ) :
    ∀ {n : Nat} (t : PTree α n), h.Binds t → ∀ (v : α) (path : List (Bool × δ)),
      recompute h (h.L v) path = t.root h →
      path.length = n ∧ t.get (path.map Prod.fst) = some v := by
  intro n t
  induction t with
  | leaf a =>
      intro hb v path hp
      simp only [TreeHash.Binds] at hb
      obtain ⟨hL, hsep⟩ := hb
      cases path with
      | nil =>
          have : v = a := hL v (by simpa [recompute, PTree.root] using hp)
          simp [PTree.get, this]
      | cons q ps =>
          obtain ⟨b, s⟩ := q
          cases b with
          | true => exact absurd (by simpa [recompute, PTree.root] using hp) (hsep _ _ _)
          | false => exact absurd (by simpa [recompute, PTree.root] using hp) (hsep _ _ _)
  | node l r ihl ihr =>
      rename_i m
      intro hb v path hp
      simp only [TreeHash.Binds] at hb
      obtain ⟨hN, hsep, hbl, hbr⟩ := hb
      cases path with
      | nil => exact absurd (by simpa [recompute, PTree.root] using hp) (hsep v)
      | cons q ps =>
          obtain ⟨b, s⟩ := q
          cases b with
          | true =>
              have hp' : h.N ps.length s (recompute h (h.L v) ps) =
                  h.N m (PTree.root h l) (PTree.root h r) := by
                simpa [recompute, PTree.root] using hp
              obtain ⟨hlen, _, hc⟩ := hN _ _ _ hp'
              obtain ⟨_, hg⟩ := ihr hbr v ps hc
              exact ⟨by simp [hlen], by simp [PTree.get, hg]⟩
          | false =>
              have hp' : h.N ps.length (recompute h (h.L v) ps) s =
                  h.N m (PTree.root h l) (PTree.root h r) := by
                simpa [recompute, PTree.root] using hp
              obtain ⟨hlen, hc, _⟩ := hN _ _ _ hp'
              obtain ⟨_, hg⟩ := ihl hbl v ps hc
              exact ⟨by simp [hlen], by simp [PTree.get, hg]⟩

end HdShrincs
