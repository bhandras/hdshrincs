/-
Binding of a BIP 341 / BIP 360 script tree.

This is the tree form used by the P2MR encoding. It differs from
`Merkle.lean` in three ways: the tree need not be balanced, a branch hash
carries no height, and the two children are sorted before hashing, so a path
is a list of siblings with no directions.

Statement: if no other input hashes to a leaf or branch digest of the honest
tree, and no leaf digest is a branch digest, then a script whose path
recomputes the honest root is one of the honest leaves.
-/
namespace HdShrincs

/-- A binary tree with scripts of type `α` at the leaves. -/
inductive STree (α : Type) where
  | leaf : α → STree α
  | node : STree α → STree α → STree α

/-- `L` is the leaf hash. `B` is the branch hash after sorting, so it is
symmetric in practice. The proof does not need symmetry. -/
structure ScriptHash (α δ : Type) where
  L : α → δ
  B : δ → δ → δ

variable {α δ : Type}

def STree.root (h : ScriptHash α δ) : STree α → δ
  | .leaf a => h.L a
  | .node l r => h.B (STree.root h l) (STree.root h r)

def STree.leaves : STree α → List α
  | .leaf a => [a]
  | .node l r => STree.leaves l ++ STree.leaves r

/-- What the verifier computes from a leaf digest and the control block,
with the path listed from the root down. The sibling may sit on either
side, which covers the sorted order. -/
def climb (h : ScriptHash α δ) (x : δ) : List (Bool × δ) → δ
  | [] => x
  | (b, s) :: ps => if b then h.B s (climb h x ps) else h.B (climb h x ps) s

/-- `h` binds the honest tree: a branch digest of the tree has only its two
honest children as a preimage pair, in either order; a leaf digest has only
its script; and leaf and branch digests do not meet. One side of every
equation is an honest value. -/
def ScriptHash.Binds (h : ScriptHash α δ) : STree α → Prop
  | .leaf a => (∀ v, h.L v = h.L a → v = a) ∧ (∀ x y, h.B x y ≠ h.L a)
  | .node l r =>
      (∀ x y, h.B x y = h.B (STree.root h l) (STree.root h r) →
          (x = STree.root h l ∧ y = STree.root h r) ∨
          (x = STree.root h r ∧ y = STree.root h l)) ∧
      (∀ v, h.L v ≠ h.B (STree.root h l) (STree.root h r)) ∧
      ScriptHash.Binds h l ∧ ScriptHash.Binds h r

/-- **Script-tree binding.** A script that climbs to the honest root is one
of the honest leaves. -/
theorem script_binding (h : ScriptHash α δ) :
    ∀ (t : STree α), h.Binds t → ∀ (v : α) (path : List (Bool × δ)),
      climb h (h.L v) path = t.root h → v ∈ t.leaves := by
  intro t
  induction t with
  | leaf a =>
      intro hb v path hp
      simp only [ScriptHash.Binds] at hb
      obtain ⟨hL, hsep⟩ := hb
      cases path with
      | nil =>
          have : v = a := hL v (by simpa [climb, STree.root] using hp)
          simp [STree.leaves, this]
      | cons q ps =>
          obtain ⟨b, s⟩ := q
          cases b with
          | true => exact absurd (by simpa [climb, STree.root] using hp) (hsep _ _)
          | false => exact absurd (by simpa [climb, STree.root] using hp) (hsep _ _)
  | node l r ihl ihr =>
      intro hb v path hp
      simp only [ScriptHash.Binds] at hb
      obtain ⟨hB, hsep, hbl, hbr⟩ := hb
      cases path with
      | nil => exact absurd (by simpa [climb, STree.root] using hp) (hsep v)
      | cons q ps =>
          obtain ⟨b, s⟩ := q
          cases b with
          | true =>
              have hp' : h.B s (climb h (h.L v) ps) =
                  h.B (STree.root h l) (STree.root h r) := by
                simpa [climb, STree.root] using hp
              rcases hB _ _ hp' with ⟨_, hc⟩ | ⟨_, hc⟩
              · simp [STree.leaves, ihr hbr v ps hc]
              · simp [STree.leaves, ihl hbl v ps hc]
          | false =>
              have hp' : h.B (climb h (h.L v) ps) s =
                  h.B (STree.root h l) (STree.root h r) := by
                simpa [climb, STree.root] using hp
              rcases hB _ _ hp' with ⟨hc, _⟩ | ⟨hc, _⟩
              · simp [STree.leaves, ihl hbl v ps hc]
              · simp [STree.leaves, ihr hbr v ps hc]

end HdShrincs
