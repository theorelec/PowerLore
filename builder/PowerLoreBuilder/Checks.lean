import PowerLib.Linear.Rational
import Lean.Data.Json

/-! # Checks of the PLI

A check decides one decidable requirement of a PowerLib family. Its connection is a published TMIO
theorem comparing `realize meets {requirement}` with `den s` for each registered sentence.
`PowerLoreBuilder.Admission` checks those instances from the actual registration table. -/

namespace PowerLore

open Lean

/-- A rational-matrix decider with its kernel-checked requirement equivalence. -/
structure Check where
  requirement : Name
  connection : Name
  properties : List (String × Json)
  decider : {n : ℕ} → Matrix (Fin n) (Fin n) ℚ → Bool
  acceptance_iff : ∀ {n : ℕ} (A : Matrix (Fin n) (Fin n) ℚ),
    decider A = true ↔ PowerLib.Linear.Rational.Meets A .accepted

/-- A family with its UCUM submission schema, model boundary and checks. -/
structure FamilyEntry where
  name : Name
  submission : Json
  boundary : String
  checks : List Check

/-- `p` or `p/q`, as the runtime normalizes every value. -/
def rat (j : Json) : Except String ℚ := do
  let s ← j.getStr?
  match s.splitOn "/" with
  | [p] => match p.toInt? with
    | some z => pure z
    | none => throw s!"not a rational: {s}"
  | [p, q] => match p.toInt?, q.toNat? with
    | some z, some (d + 1) => pure ((z : ℚ) / (d + 1 : ℕ))
    | _, _ => throw s!"not a rational: {s}"
  | _ => throw s!"not a rational: {s}"

def ratRows (j : Json) : Except String (Array (Array ℚ)) := do
  let rows ← (← j.getArr?).mapM fun r => do (← r.getArr?).mapM rat
  unless rows.all (·.size == rows.size) do throw "not a square matrix"
  pure rows

def ratRowsJson (rows : Array (Array ℚ)) : Json :=
  toJson (rows.map (·.map toString))

def rationalMatrixSchema : Json :=
  Json.mkObj [("A", Json.mkObj [("unit", Json.str "1/s"), ("type", Json.str "rational_matrix")])]

/-- Reconstruct the submitted matrix independently of the decider's proposal. -/
def Check.run (c : Check) (submission _parameters : Json) : Except String (Bool × Json) := do
  let rows ← ratRows (submission.getObjValD "A")
  let A : Matrix (Fin rows.size) (Fin rows.size) ℚ := fun i j => (rows[i.val]!)[j.val]!
  pure (c.decider A, Json.mkObj [("A", ratRowsJson rows)])

/-! ## `PowerLib.Linear.Rational.family` -/

section LinearRational

open PowerLib PowerLib.TMIO PowerLib.Linear.Rational

def linearRational : FamilyEntry where
  name := ``PowerLib.Linear.Rational.family
  submission := rationalMatrixSchema
  boundary := "Autonomous linear system x' = A x with an exact rational state matrix A."
  checks := [{
    requirement := ``PowerLib.Linear.Rational.Requirement.accepted
    connection := ``PowerLib.Linear.Rational.accepted_eq_den
    properties := ["locallyAsymptoticallyStable", "locallyExponentiallyStable",
      "globallyAsymptoticallyStable", "globallyExponentiallyStable", "contractive"].map
        fun p => ("flow." ++ p, Json.mkObj [])
    decider := fun {n} A => Linear.Synthesis.accepts (n := n) A
    acceptance_iff := fun {_n} _A => Iff.rfl }]

end LinearRational

def families : List FamilyEntry := [linearRational]

end PowerLore
