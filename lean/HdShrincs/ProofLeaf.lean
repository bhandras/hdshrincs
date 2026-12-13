import HdShrincs.HashOnly

/-!
P2MR with a proof leaf. The key template accepts either signature kind.
The other template takes a proof on (x,y) with context (leaf hash, message).
Tree binding alone does not establish freshness of either verifier input.
-/

namespace HdShrincs.ProofLeaf

open HashOnly (Script)

variable {T : HashOnly.Ty} {I Proof : Type}

/-- Both script templates accepted by the parser, including arbitrary
values of both slots in a submitted key. -/
inductive Leaf (T : HashOnly.Ty) where
  | key (s : Script T)
  | fallback (x y : T.Slot)

/-- The verification primitives after parsing. The proof checker takes
x, y, leaf digest, message and the submitted proof, in that order. -/
structure Checks (T : HashOnly.Ty) (Proof : Type) where
  h : ScriptHash (Leaf T) T.Dig
  disabled : T.Slot
  signed : T.Dig → T.Msg → T.SMsg
  root : T.Seed → T.SMsg → T.SfSig → Option T.Slot
  stateless : T.Seed → T.Slot → T.Slot → T.SMsg → T.SlSig → Prop
  proofOk : T.Slot → T.Slot → T.Dig → T.Msg → Proof → Prop

/-- All honest keys have the unused stateless slot disabled. The only
proof script in this tree is for the address's own statement. -/
structure Address (T : HashOnly.Ty) (disabled : T.Slot) where
  tree : STree (Leaf T)
  x : T.Slot
  y : T.Slot
  keys : ∀ s, Leaf.key s ∈ tree.leaves → s.sl = disabled
  statement : ∀ a b, Leaf.fallback a b ∈ tree.leaves → a = x ∧ b = y

/-- Parsed script and payload. The control path is supplied separately. -/
inductive Payload (T : HashOnly.Ty) (Proof : Type) where
  | sf (s : Script T) (sig : T.SfSig)
  | sl (s : Script T) (sig : T.SlSig)
  | zk (x y : T.Slot) (proof : Proof)

def leaf : Payload T Proof → Leaf T
  | .sf s _ | .sl s _ => .key s
  | .zk x y _ => .fallback x y

variable (P : Checks T Proof)

/-- Verification dispatches on the submitted script and signature kind.
The verifier has no information about the wallet's intended use of a slot. -/
def accepts (m : T.Msg) : Payload T Proof → Prop
  | .sf s σ => P.root s.seed (P.signed (P.h.L (.key s)) m) σ = some s.sf
  | .sl s σ => P.stateless s.seed s.sl s.sf (P.signed (P.h.L (.key s)) m) σ
  | .zk x y π => P.proofOk x y (P.h.L (.fallback x y)) m π

def verify (dest : T.Dig) (m : T.Msg) (w : Payload T Proof)
    (path : List (Bool × T.Dig)) : Prop :=
  climb P.h (P.h.L (leaf w)) path = dest ∧ accepts P m w

variable (W : I → Address T P.disabled) (log : List (I × T.Msg))

/-- Fresh even when comparing against every leaf of each logged address.
The log contains requests on both paths. -/
def Fresh (value : T.Dig → T.Msg → α) (v : α) : Prop :=
  ∀ j m, (j, m) ∈ log → ∀ s ∈ (W j).tree.leaves, value (P.h.L s) m ≠ v

/-- The conclusion always concerns the exact payload supplied to verify. -/
def Cases (i : I) (m : T.Msg) : Payload T Proof → Prop
  | .sf s σ =>
    Leaf.key s ∈ (W i).tree.leaves ∧
    P.root s.seed (P.signed (P.h.L (.key s)) m) σ = some s.sf ∧
    Fresh P W log P.signed (P.signed (P.h.L (.key s)) m)
  | .sl s σ =>
    Leaf.key s ∈ (W i).tree.leaves ∧ s.sl = P.disabled ∧
    P.stateless s.seed P.disabled s.sf (P.signed (P.h.L (.key s)) m) σ
  | .zk x y π =>
    x = (W i).x ∧ y = (W i).y ∧
    P.proofOk x y (P.h.L (.fallback x y)) m π ∧
    Fresh P W log Prod.mk (P.h.L (.fallback x y), m)

/-- Binding for the tree and signed messages, plus separation of scripts
between addresses, reduces acceptance for a fresh pair to three cases. -/
theorem forgery_reduces (i : I) (m : T.Msg) (w : Payload T Proof)
    (path : List (Bool × T.Dig))
    (hb : P.h.Binds (W i).tree)
    (sep : ∀ j s, s ∈ (W j).tree.leaves → s ∈ (W i).tree.leaves → j = i)
    (hsm : ∀ j m₀, (j, m₀) ∈ log → ∀ s ∈ (W j).tree.leaves, ∀ x m',
      P.signed (P.h.L s) m₀ = P.signed x m' → (P.h.L s, m₀) = (x, m'))
    (fresh : (i, m) ∉ log)
    (ok : verify P ((W i).tree.root P.h) m w path) :
    Cases P W log i m w := by
  obtain ⟨climbs, valid⟩ := ok
  have mem := script_binding P.h _ hb _ _ climbs
  have ctx : Fresh P W log Prod.mk (P.h.L (leaf w), m) := by
    intro j m₀ req s hs eq
    obtain ⟨hl, hm⟩ := Prod.mk.inj eq
    have same := HashOnly.leaf_unique P.h _ hb _ mem s hl
    have hj := sep j s hs (same.symm ▸ mem)
    exact fresh (by simpa [hj, hm] using req)
  cases w with
  | sf s σ =>
    refine ⟨mem, valid, ?_⟩
    intro j m₀ req l hl eq
    exact ctx j m₀ req l hl (hsm j m₀ req l hl _ _ eq)
  | sl s σ =>
    have disabled := (W i).keys s mem
    refine ⟨mem, disabled, ?_⟩
    simpa only [accepts, disabled] using valid
  | zk x y π =>
    obtain ⟨hx, hy⟩ := (W i).statement x y mem
    exact ⟨hx, hy, valid, ctx⟩

end HdShrincs.ProofLeaf
