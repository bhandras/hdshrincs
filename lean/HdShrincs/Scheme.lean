/-
The deterministic core of the unforgeability proof.

Model: no hash query hits a digest of the target address on a different
input (`Prims.Binds`). The paper bounds the probability that this fails.
Under it, an accepted witness for an honest address is one of exactly two
things:

* a signature that recomputes to an anchor root committed in that address,
  on the pair (destination, message), or
* a proof for that address's own fallback statement, bound to the same pair.

If the pair was never signed, that is a break of the anchor signature or of
the proof system. Nothing else can make the verifier accept.
-/
import HdShrincs.Merkle

namespace HdShrincs

/-- The byte-string types of the scheme, kept abstract. -/
structure Ty where
  Dig : Type
  Dest : Type
  Salt : Type
  Seed : Type
  Root : Type
  Blind : Type
  X : Type
  Y : Type
  Msg : Type
  Sig : Type
  Proof : Type

/-- One committed option of an address: position, anchor seed, anchor root, blind. -/
structure Opt (T : Ty) where
  pos : Nat
  seed : T.Seed
  root : T.Root
  blind : T.Blind

/-- The primitives. `rootFromSig` is the public recomputation of an anchor
root from a stateful signature. `proofOk` is the fallback proof verifier. -/
structure Prims (T : Ty) where
  optH : T.Salt → TreeHash (Opt T) T.Dig
  fbH : T.Salt → T.X → T.Y → T.Dig
  destH : T.Salt → T.Dig → T.Dig → T.Dest
  rootFromSig : T.Seed → T.Dest → T.Msg → T.Sig → Option T.Root
  proofOk : T.X → T.Y → T.Dest → T.Msg → T.Proof → Prop

/-- What the view key derives for one address. -/
structure AddrData (T : Ty) where
  depth : Nat
  salt : T.Salt
  tree : PTree (Opt T) depth
  x : T.X
  y : T.Y

variable {T : Ty}

/-- The 32-byte destination. -/
def AddrData.dest (P : Prims T) (d : AddrData T) : T.Dest :=
  P.destH d.salt (d.tree.root (P.optH d.salt)) (P.fbH d.salt d.x d.y)

/-- The hashes bind address `d`: no other input reaches its destination, its
fallback leaf, or a digest of its option tree. One side of every equation is
an honest value of `d`. This is the complement of the event `Bad` in the paper. -/
structure Prims.Binds (P : Prims T) (d : AddrData T) : Prop where
  opt : (P.optH d.salt).Binds d.tree
  fb : ∀ x y, P.fbH d.salt x y = P.fbH d.salt d.x d.y → x = d.x ∧ y = d.y
  dest : ∀ s a b, P.destH s a b = d.dest P →
    s = d.salt ∧ a = d.tree.root (P.optH d.salt) ∧ b = P.fbH d.salt d.x d.y

structure FastWit (T : Ty) where
  pos : Nat
  salt : T.Salt
  seed : T.Seed
  blind : T.Blind
  sig : T.Sig
  path : List (Bool × T.Dig)
  fb : T.Dig

structure FbWit (T : Ty) where
  salt : T.Salt
  x : T.X
  y : T.Y
  optRoot : T.Dig
  proof : T.Proof

inductive Witness (T : Ty) where
  | fast : FastWit T → Witness T
  | fallback : FbWit T → Witness T

/-- Fast-path verifier. The anchor root is recomputed, never taken from the witness. -/
def verifyFast (P : Prims T) (D : T.Dest) (m : T.Msg) (w : FastWit T) : Prop :=
  ∃ r, P.rootFromSig w.seed D m w.sig = some r ∧
    P.destH w.salt
      (recompute (P.optH w.salt) ((P.optH w.salt).L ⟨w.pos, w.seed, r, w.blind⟩) w.path)
      w.fb = D

/-- Fallback verifier: the opening, then the proof bound to (D, m). -/
def verifyFb (P : Prims T) (D : T.Dest) (m : T.Msg) (w : FbWit T) : Prop :=
  P.destH w.salt w.optRoot (P.fbH w.salt w.x w.y) = D ∧ P.proofOk w.x w.y D m w.proof

def verify (P : Prims T) (D : T.Dest) (m : T.Msg) : Witness T → Prop
  | .fast w => verifyFast P D m w
  | .fallback w => verifyFb P D m w

/-- **Fast-path binding.** An accepted fast witness contains a signature that
recomputes to the root of an anchor committed in this address, under that
anchor's own seed, on (destination, message). -/
theorem fast_binding (P : Prims T) (d : AddrData T) (hb : P.Binds d) (m : T.Msg)
    (w : FastWit T) (h : verifyFast P (d.dest P) m w) :
    ∃ o, o ∈ d.tree.leaves ∧ P.rootFromSig o.seed (d.dest P) m w.sig = some o.root := by
  obtain ⟨r, hr, hd⟩ := h
  obtain ⟨hs, ha, _⟩ := hb.dest _ _ _ hd
  rw [hs] at ha
  obtain ⟨_, hg⟩ := path_binding (P.optH d.salt) d.tree hb.opt
    ⟨w.pos, w.seed, r, w.blind⟩ w.path ha
  exact ⟨⟨w.pos, w.seed, r, w.blind⟩, PTree.get_mem _ _ _ hg, hr⟩

/-- **Fallback binding.** An accepted fallback witness proves this address's
own statement, bound to (destination, message). -/
theorem fb_binding (P : Prims T) (d : AddrData T) (hb : P.Binds d) (m : T.Msg)
    (w : FbWit T) (h : verifyFb P (d.dest P) m w) :
    w.x = d.x ∧ w.y = d.y ∧ P.proofOk d.x d.y (d.dest P) m w.proof := by
  obtain ⟨hd, hp⟩ := h
  obtain ⟨hs, _, hf⟩ := hb.dest _ _ _ hd
  rw [hs] at hf
  obtain ⟨hx, hy⟩ := hb.fb _ _ hf
  rw [hx, hy] at hp
  exact ⟨hx, hy, hp⟩

variable {Idx : Type}

/-- `W` is the wallet: address data per index. `log` is every (index, message)
pair the honest signer ever answered, on either path. The signer only signs
or proves over (destination, message) for such pairs. `Break` says the
adversary produced one of those two objects for a pair never answered. -/
inductive Break (P : Prims T) (W : Idx → AddrData T) (log : List (Idx × T.Msg)) : Prop where
  | anchor (i : Idx) (m : T.Msg) (o : Opt T) (sig : T.Sig) :
      o ∈ (W i).tree.leaves →
      P.rootFromSig o.seed ((W i).dest P) m sig = some o.root →
      (∀ e ∈ log, ((W e.1).dest P, e.2) ≠ ((W i).dest P, m)) →
      Break P W log
  | proof (i : Idx) (m : T.Msg) (π : T.Proof) :
      P.proofOk (W i).x (W i).y ((W i).dest P) m π →
      (∀ e ∈ log, ((W e.1).dest P, e.2) ≠ ((W i).dest P, m)) →
      Break P W log

/-- **Reduction skeleton.** A wallet forgery on a fresh (index, message) pair
is a fresh anchor signature or a fresh proof. This is the case split of
Theorem 1 in the paper. Hypotheses: the hashes bind the target address, and
distinct indices have distinct destinations. -/
theorem forgery_reduces (P : Prims T) (W : Idx → AddrData T)
    (log : List (Idx × T.Msg)) (i : Idx) (m : T.Msg) (w : Witness T)
    (hb : P.Binds (W i))
    (hD : ∀ j, (W j).dest P = (W i).dest P → j = i)
    (fresh : (i, m) ∉ log) (acc : verify P ((W i).dest P) m w) :
    Break P W log := by
  have hfresh : ∀ e ∈ log, ((W e.1).dest P, e.2) ≠ ((W i).dest P, m) := by
    intro e he heq
    obtain ⟨h1, h2⟩ := Prod.mk.inj heq
    have : e = (i, m) := Prod.ext (hD _ h1) h2
    exact fresh (this ▸ he)
  cases w with
  | fast w =>
      obtain ⟨o, ho, hsig⟩ := fast_binding P (W i) hb m w acc
      exact Break.anchor i m o w.sig ho hsig hfresh
  | fallback w =>
      obtain ⟨_, _, hp⟩ := fb_binding P (W i) hb m w acc
      exact Break.proof i m w.proof hp hfresh

end HdShrincs
