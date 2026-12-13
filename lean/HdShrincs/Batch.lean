import HdShrincs.Scheme

/-!
Binding for the native shared fallback proof. We model the verifier after
parsing. Lists retain order and multiplicity. The proof checker takes the
ordered statements, ordered destinations (whose length gives the count),
message and proof. Byte encoding and cryptographic extraction are external.
-/

namespace HdShrincs.Batch

/-- A parsed native opening, without the proof shared by the batch. -/
structure Opening (T : Ty) where
  salt : T.Salt
  y : T.Y
  optRoot : T.Dig

variable {T : Ty}

/-- The opening computed from an honest address. -/
def canonical (P : Prims T) (d : AddrData T) : Opening T :=
  ⟨d.salt, d.y, d.tree.root (P.optH d.salt)⟩

/-- Check each opening against the corresponding destination. Reject
unequal lengths, including a valid prefix with leftover openings. -/
def opens (P : Prims T) : List T.Dest → List (Opening T) → Prop
  | [], [] => True
  | D :: ds, o :: os =>
    P.destH o.salt o.optRoot (P.fbH o.salt o.y) = D ∧ opens P ds os
  | _, _ => False

/-- The interface to one proof covering the entire batch. -/
abbrev Check (T : Ty) :=
  List (T.Salt × T.Y) → List T.Dest → T.Msg → T.Proof → Prop

/-- Abstract counterpart of verify_fallback_batch for parsed inputs. -/
def verify (P : Prims T) (check : Check T) (ds : List T.Dest)
    (m : T.Msg) (os : List (Opening T)) (proof : T.Proof) : Prop :=
  1 ≤ ds.length ∧ ds.length ≤ 32 ∧ opens P ds os ∧
    check (os.map fun o => (o.salt, o.y)) ds m proof

/-- Binding fixes the entire ordered list, including every option root. -/
theorem openings_iff (P : Prims T) (ds : List (AddrData T))
    (hb : ∀ d ∈ ds, P.Binds d) (os : List (Opening T)) :
    opens P (ds.map (AddrData.dest P)) os ↔ os = ds.map (canonical P) := by
  induction ds generalizing os with
  | nil => cases os <;> simp [opens]
  | cons d ds ih =>
    have hd := hb d (by simp)
    have ht := ih (fun x hx => hb x (by simp [hx]))
    cases os with
    | nil => simp [opens]
    | cons o os =>
      simp only [List.map_cons, opens, ht, List.cons.injEq]
      constructor
      · rintro ⟨h, rfl⟩
        obtain ⟨hs, hr, hy⟩ := hd.dest _ _ _ h
        rw [hs] at hy
        have hval := hd.fb _ hy
        cases o
        simp_all [canonical]
      · rintro ⟨rfl, rfl⟩
        exact ⟨rfl, rfl⟩

/-- Acceptance is equivalent to using the honest openings and passing
the *same* submitted proof for the honest ordered statement and context. -/
theorem batch_binding (P : Prims T) (check : Check T) (ds : List (AddrData T))
    (hb : ∀ d ∈ ds, P.Binds d) (m : T.Msg) (os : List (Opening T)) (proof : T.Proof) :
    verify P check (ds.map (AddrData.dest P)) m os proof ↔
      1 ≤ ds.length ∧ ds.length ≤ 32 ∧ os = ds.map (canonical P) ∧
      check (ds.map fun d => (d.salt, d.y)) (ds.map (AddrData.dest P)) m proof := by
  rw [verify, List.length_map, openings_iff P ds hb]
  constructor <;> rintro ⟨lo, hi, rfl, h⟩ <;>
    exact ⟨lo, hi, rfl, by simpa [List.map_map, Function.comp_def, canonical] using h⟩

/-- If one input is fresh, no earlier batch had this proof context.
Only the fresh input needs a unique destination. Other indices may repeat. -/
theorem context_fresh {I D M : Type} (dest : I → D) (is : List I) (m : M)
    (log : List (List I × M)) (i : I) (hi : i ∈ is)
    (unique : ∀ j, dest j = dest i → j = i)
    (fresh : ∀ e ∈ log, i ∈ e.1 → e.2 ≠ m) :
    ∀ e ∈ log, (e.1.map dest, e.2) ≠ (is.map dest, m) := by
  intro e he eq
  obtain ⟨hd, hm⟩ := Prod.mk.inj eq
  have h : dest i ∈ e.1.map dest := by
    rw [hd]
    exact List.mem_map.mpr ⟨i, hi, rfl⟩
  obtain ⟨j, hj, hji⟩ := List.mem_map.mp h
  exact fresh e he (unique j hji ▸ hj) hm

end HdShrincs.Batch
