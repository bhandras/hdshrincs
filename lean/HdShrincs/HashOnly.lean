/-
The deterministic core of the unforgeability proof for the hash-only P2MR
mode (Theorem 3 in the paper).

An address is a script tree whose leaves are a blind and a 48-byte key in
SHRINCS layout: seed, stateless-root slot, stateful-root slot. An option leaf
holds an anchor root in the stateful slot and a constant in the stateless
slot. The fallback leaf holds a stateless root in the stateless slot and the
constant in the stateful slot. The blind is hashed into the leaf and used for
nothing else. The verifier knows none of this. It checks the script against
the tree and then checks the signature against the slot that matches the
signature's kind. Lean keeps the slot contents abstract: "disabled" below
means whatever the unused slot of that leaf holds.

Statement: if the hashes bind the target address, the signed-message hash
binds what the signer signed, and no script belongs to two addresses, then a
witness accepted for a fresh (index, message) pair is one of four things, each
about that witness's own script, signature and computed message:

* a stateful signature for an anchor of that address on a message the signer
  never signed under that anchor,
* a stateless signature for that address's stateless key on a message the
  signer never signed under that key,
* a stateless signature that verifies against the disabled slot of an option leaf,
* a stateful signature that recomputes to the disabled slot of the fallback leaf.
-/
import HdShrincs.P2mr

namespace HdShrincs
namespace HashOnly

/-- A leaf digest of the honest tree has only its own script as a preimage. -/
theorem leaf_unique {α δ : Type} (h : ScriptHash α δ) :
    ∀ (t : STree α), h.Binds t → ∀ a, a ∈ t.leaves →
      ∀ v, h.L v = h.L a → v = a := by
  intro t
  induction t with
  | leaf a0 =>
      intro hb a ha v hv
      simp only [ScriptHash.Binds] at hb
      have : a = a0 := by simpa [STree.leaves] using ha
      subst this
      exact hb.1 v hv
  | node l r ihl ihr =>
      intro hb a ha v hv
      simp only [ScriptHash.Binds] at hb
      obtain ⟨_, _, hbl, hbr⟩ := hb
      have : a ∈ l.leaves ∨ a ∈ r.leaves := by simpa [STree.leaves] using ha
      rcases this with h1 | h1
      · exact ihl hbl a h1 v hv
      · exact ihr hbr a h1 v hv

/-- The byte-string types, kept abstract. `Slot` is a 16-byte root slot,
`Blind` the per-address nonce.
`SMsg` is the output of the signed-message hash. -/
structure Ty where
  Dig : Type
  Blind : Type
  Seed : Type
  Slot : Type
  Msg : Type
  SMsg : Type
  SfSig : Type
  SlSig : Type

/-- A leaf script: the blind, then the 48-byte key. -/
structure Script (T : Ty) where
  blind : T.Blind
  seed : T.Seed
  sl : T.Slot
  sf : T.Slot

/-- The primitives. `rootSf` recomputes a stateful root from a signature.
`slOk seed root bound μ σ` is the stateless verifier for the key
(seed, root) on the message (bound, μ): the draft's verifier prepends the
stateful-root slot to the message. -/
structure Prims (T : Ty) where
  h : ScriptHash (Script T) T.Dig
  sigMsg : T.Dig → T.Msg → T.SMsg
  rootSf : T.Seed → T.SMsg → T.SfSig → Option T.Slot
  slOk : T.Seed → T.Slot → T.Slot → T.SMsg → T.SlSig → Prop

inductive Sig (T : Ty) where
  | sf : T.SfSig → Sig T
  | sl : T.SlSig → Sig T

structure Wit (T : Ty) where
  sig : Sig T
  script : Script T
  path : List (Bool × T.Dig)

variable {T : Ty}

/-- The signature check of the opcode: the kind of the signature picks the slot. -/
def sigOk (P : Prims T) (s : Script T) (m : T.Msg) : Sig T → Prop
  | .sf σ => P.rootSf s.seed (P.sigMsg (P.h.L s) m) σ = some s.sf
  | .sl σ => P.slOk s.seed s.sl s.sf (P.sigMsg (P.h.L s) m) σ

/-- The verifier: the script is in the tree, and the signature is good for it. -/
def verify (P : Prims T) (D : T.Dig) (m : T.Msg) (w : Wit T) : Prop :=
  climb P.h (P.h.L w.script) w.path = D ∧ sigOk P w.script m w.sig

/-- What the view key derives for one address. Every leaf of the tree is the
fallback script or one of the option scripts. -/
structure AddrData (T : Ty) where
  tree : STree (Script T)
  options : List (Script T)
  fb : Script T
  shape : ∀ s, s ∈ tree.leaves → s = fb ∨ s ∈ options

def AddrData.dest (P : Prims T) (d : AddrData T) : T.Dig := d.tree.root P.h

def AddrData.scripts (d : AddrData T) : List (Script T) := d.fb :: d.options

variable {Idx : Type}

/-- Messages the signer may have signed with the stateful key (seed, root):
one per fast query, under an option script of the queried address. -/
def SignedSf (P : Prims T) (W : Idx → AddrData T) (fastLog : List (Idx × T.Msg))
    (seed : T.Seed) (root : T.Slot) (μ : T.SMsg) : Prop :=
  ∃ i m s, (i, m) ∈ fastLog ∧ s ∈ (W i).options ∧ s.seed = seed ∧ s.sf = root ∧
    μ = P.sigMsg (P.h.L s) m

/-- Messages the signer signed with the stateless key (seed, root): one per
fallback query, with the stateful-root slot of that leaf bound in. -/
def SignedSl (P : Prims T) (W : Idx → AddrData T) (fbLog : List (Idx × T.Msg))
    (seed : T.Seed) (root bound : T.Slot) (μ : T.SMsg) : Prop :=
  ∃ i m, (i, m) ∈ fbLog ∧ (W i).fb.seed = seed ∧ (W i).fb.sl = root ∧
    (W i).fb.sf = bound ∧ μ = P.sigMsg (P.h.L (W i).fb) m

/-- The four ways the submitted witness `w` for (`i`, `m`) can win. Every
case is about the script and signature of `w` itself and the message
`sigMsg (L w.script) m` that the verifier computed. -/
inductive Break (P : Prims T) (W : Idx → AddrData T)
    (fastLog fbLog : List (Idx × T.Msg)) (i : Idx) (m : T.Msg) (w : Wit T) : Prop where
  /-- A fresh stateful signature under an anchor of address `i`. -/
  | anchor (σ : T.SfSig) :
      w.sig = .sf σ → w.script ∈ (W i).options →
      P.rootSf w.script.seed (P.sigMsg (P.h.L w.script) m) σ = some w.script.sf →
      ¬ SignedSf P W fastLog w.script.seed w.script.sf (P.sigMsg (P.h.L w.script) m) →
      Break P W fastLog fbLog i m w
  /-- A fresh stateless signature under the stateless key of address `i`. -/
  | stateless (σ : T.SlSig) :
      w.sig = .sl σ → w.script = (W i).fb →
      P.slOk (W i).fb.seed (W i).fb.sl (W i).fb.sf (P.sigMsg (P.h.L (W i).fb) m) σ →
      ¬ SignedSl P W fbLog (W i).fb.seed (W i).fb.sl (W i).fb.sf
          (P.sigMsg (P.h.L (W i).fb) m) →
      Break P W fastLog fbLog i m w
  /-- A stateless signature that verifies against the disabled slot of an option leaf. -/
  | slotSl (σ : T.SlSig) :
      w.sig = .sl σ → w.script ∈ (W i).options →
      P.slOk w.script.seed w.script.sl w.script.sf (P.sigMsg (P.h.L w.script) m) σ →
      Break P W fastLog fbLog i m w
  /-- A stateful signature that recomputes to the disabled slot of the fallback leaf. -/
  | slotSf (σ : T.SfSig) :
      w.sig = .sf σ → w.script = (W i).fb →
      P.rootSf (W i).fb.seed (P.sigMsg (P.h.L (W i).fb) m) σ = some (W i).fb.sf →
      Break P W fastLog fbLog i m w

/-- **Reduction skeleton for the hash-only mode.** Hypotheses:
`hb`, the tree hashes bind the target address; `hsm`, no other input of the
signed-message hash reaches a value the signer could have signed for a
recorded pair; `hone`, a script of any address that is a leaf of the target
address belongs to the target address; the pair was never queried on either
path. -/
theorem forgery_reduces (P : Prims T) (W : Idx → AddrData T)
    (fastLog fbLog : List (Idx × T.Msg)) (i : Idx) (m : T.Msg) (w : Wit T)
    (hb : P.h.Binds (W i).tree)
    (hsm : ∀ j s m₀, s ∈ (W j).scripts → ((j, m₀) ∈ fastLog ∨ (j, m₀) ∈ fbLog) →
      ∀ x m', P.sigMsg x m' = P.sigMsg (P.h.L s) m₀ → x = P.h.L s ∧ m' = m₀)
    (hone : ∀ j s, s ∈ (W j).scripts → s ∈ (W i).tree.leaves → j = i)
    (freshFast : (i, m) ∉ fastLog) (freshFb : (i, m) ∉ fbLog)
    (acc : verify P ((W i).dest P) m w) :
    Break P W fastLog fbLog i m w := by
  obtain ⟨hclimb, hsig⟩ := acc
  have hmem : w.script ∈ (W i).tree.leaves :=
    script_binding P.h (W i).tree hb w.script w.path hclimb
  have huniq := leaf_unique P.h (W i).tree hb w.script hmem
  -- A signed message equal to ours was signed for this very (index, message).
  have key : ∀ j s m₀, s ∈ (W j).scripts → ((j, m₀) ∈ fastLog ∨ (j, m₀) ∈ fbLog) →
      P.sigMsg (P.h.L w.script) m = P.sigMsg (P.h.L s) m₀ → j = i ∧ m₀ = m := by
    intro j s m₀ hs hlog heq
    obtain ⟨hL, hm⟩ := hsm j s m₀ hs hlog _ _ heq
    have hss : s = w.script := huniq s hL.symm
    exact ⟨hone j s hs (hss ▸ hmem), hm.symm⟩
  rcases (W i).shape _ hmem with hfb | hopt
  · -- the fallback leaf
    cases hw : w.sig with
    | sf σ =>
        rw [hw] at hsig
        simp only [sigOk] at hsig
        rw [hfb] at hsig
        exact Break.slotSf σ hw hfb hsig
    | sl σ =>
        rw [hw] at hsig
        simp only [sigOk] at hsig
        rw [hfb] at hsig
        refine Break.stateless σ hw hfb hsig ?_
        intro ⟨j, m₀, hlog, _, _, _, hμ⟩
        have hs : (W j).fb ∈ (W j).scripts := by simp [AddrData.scripts]
        rw [← hfb] at hμ
        obtain ⟨hj, hm⟩ := key j _ m₀ hs (Or.inr hlog) hμ
        exact freshFb (hj ▸ hm ▸ hlog)
  · -- an option leaf
    cases hw : w.sig with
    | sf σ =>
        rw [hw] at hsig
        simp only [sigOk] at hsig
        refine Break.anchor σ hw hopt hsig ?_
        intro ⟨j, m₀, s, hlog, hs, _, _, hμ⟩
        have hs' : s ∈ (W j).scripts := by simp [AddrData.scripts, hs]
        obtain ⟨hj, hm⟩ := key j s m₀ hs' (Or.inl hlog) hμ
        exact freshFast (hj ▸ hm ▸ hlog)
    | sl σ =>
        rw [hw] at hsig
        simp only [sigOk] at hsig
        exact Break.slotSl σ hw hopt hsig

end HashOnly
end HdShrincs
