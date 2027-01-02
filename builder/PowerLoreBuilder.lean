import PowerLib.Linear.Rational
import PowerLib.LibrarySearch
import Lean.Data.Json

/-! # Checks of the PLI

A check decides one decidable requirement of a PowerLib family. Its connection is a published TMIO
theorem comparing `realize meets {requirement}` with `den s` for each registered sentence.

This one module holds the registered checks, the kernel audit of their connection instances, the
catalog export functions and the checker program. One module means one Lean process loads the
checker's import closure, once, when the builder typechecks it. -/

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

/-! ## Kernel checks over the actual registered deciders and connection instances -/

namespace PowerLore
open Lean Elab Command

/-- Read the outer registered connection certificate without interpreting proposition text. -/
def relation? (type : Expr) : Option String := Id.run do
  let mut e := type
  while e.isForall do e := e.bindingBody!
  unless e.isAppOfArity ``PowerLib.TMIO.Statement 2 do return none
  let .str ns ctor := e.appArg!.getAppFn.constName | return none
  unless ns == ``PowerLib.TMIO.ConnectionClaim do return none
  pure (if ctor.startsWith "eq" then some "=" else if ctor.startsWith "le" then some "≤" else none)

def checkAllowedAxioms (name : Name) : CommandElabM Unit := do
  let axioms := PowerLib.Search.declarationAxioms (← getEnv) name
  unless axioms.all PowerLib.Search.allowedAxiom do
    throwError "Unapproved transitive axiom in {name}: {axioms}"

def auditRegisteredChecks : CommandElabM Unit := do
  checkAllowedAxioms ``PowerLore.families
  let mut seen : Array Name := #[]
  let mut instances : Nat := 0
  for (f, fi) in families.zipIdx do
    unless f.submission == rationalMatrixSchema do
      throwError "No verified decoder for submission schema of {f.name}"
    for (c, ci) in f.checks.zipIdx do
      if seen.contains c.requirement then
        throwError "Duplicate checker name: {c.requirement}"
      seen := seen.push c.requirement
      let env ← getEnv
      let some entry := PowerLib.Search.describe env c.connection |
        throwError "Connection is not a theorem: {c.connection}"
      let some kind := PowerLib.Knowledge.kindOf? env c.connection |
        throwError "Connection lacks a registered tmio kind: {c.connection}"
      unless kind == .M || kind == .TM do
        throwError "Checker requires an M or T-M connection: {c.connection}"
      checkAllowedAxioms c.connection
      let some relation := relation? entry.type |
        throwError "Connection has no supported comparison: {c.connection}"
      let familyTerm ← `(PowerLore.families.get ⟨$(Syntax.mkNumLit (toString fi)), by decide +kernel⟩)
      let checkTerm ← `(($familyTerm).checks.get ⟨$(Syntax.mkNumLit (toString ci)), by decide +kernel⟩)
      let requirement := mkIdent c.requirement
      let family := mkIdent f.name
      let n := mkIdent `n
      let binding ← `(example {n : Nat} (A : Matrix (Fin n) (Fin n) ℚ) :
        ($checkTerm).decider A = true ↔ ($family (n := n)).meets A $requirement :=
        ($checkTerm).acceptance_iff A)
      elabCommand binding
      for (property, parameters) in c.properties do
        unless property.startsWith "flow." && parameters == Json.mkObj [] do
          throwError "No verified property instantiation for {property}"
        let propertyTerm := mkIdent (.str ``PowerLib.Flow.Property (property.drop 5).toString)
        let left ← `(PowerLib.TMIO.realize (($family (n := $n)).meets) {($requirement)})
        let right ← `(($family (n := $n)).den (.flow $propertyTerm))
        let conclusion ← if relation == "=" then `($left = $right) else `($left ⊆ $right)
        let instanceProof ← `($(mkIdent c.connection) (n := $n) (P := $propertyTerm)
          (by first | exact Or.inr rfl | exact Or.inl trivial))
        let command ← `(example {$n : Nat} : $conclusion := $instanceProof)
        elabCommand command
        instances := instances + 1
  logInfo m!"POWERLORE_CONNECTIONS_OK: {seen.size} checkers; {instances} kernel-checked property instances"

run_cmd auditRegisteredChecks

def catalog : CommandElabM (Array Json) := do
  let env ← getEnv
  let entries ← PowerLib.Knowledge.classifiedEntriesInEnvironment
  entries.mapM fun registered => do
    let some e := PowerLib.Search.describe env registered.name |
      throwError "Registered declaration is not a theorem: {registered.name}"
    checkAllowedAxioms e.name
    let type ← liftTermElabM <| PrettyPrinter.ppExpr e.type
    let fields := [("name", toJson e.name.toString), ("kind", toJson registered.kind.label),
      ("module", toJson e.moduleName.toString), ("universes", toJson (e.levelParams.map toString)),
      ("type", toJson type.pretty), ("axioms", toJson (e.axioms.map toString))]
    let classification := (e.kind.map fun k => ("class", toJson k.label)).toList
    let relation := ((relation? e.type).map fun r => ("relation", toJson r)).toList
    pure <| Json.mkObj (fields ++ classification ++ relation)

def familyJson (f : FamilyEntry) : Json :=
  Json.mkObj [("name", toJson f.name.toString), ("submission", f.submission),
    ("boundary", toJson f.boundary),
    ("checks", toJson (f.checks.map fun c => Json.mkObj [
      ("name", toJson c.requirement.toString), ("connection", toJson c.connection.toString),
      ("properties", Json.mkObj c.properties)]))]

end PowerLore

/-! ## The checker program: one request on stdin, one reply on stdout (spec/PLI.md) -/

open Lean PowerLore

partial def readAll (s : IO.FS.Stream) (acc : String := "") : IO String := do
  let line ← s.getLine
  if line.isEmpty then pure acc else readAll s (acc ++ line)

def decideRequest (text : String) : Except String (Bool × Json) := do
  let req ← Json.parse text
  let name ← req.getObjValAs? String "checker"
  let some c := (families.flatMap (·.checks)).find? (·.requirement.toString == name)
    | throw s!"unknown checker {name}"
  let property ← req.getObjValAs? String "property"
  unless c.properties.any (fun entry => entry.1 == property) do
    throw s!"unsupported property {property}"
  c.run (req.getObjValD "submission") (req.getObjValD "parameters")

def reply : Except String (Bool × Json) → Json
  | .ok (pass, input) => Json.mkObj [("verdict", toJson (if pass then "pass" else "fail")),
      ("diagnostics", Json.arr #[]), ("input", input)]
  | .error reason => Json.mkObj [("verdict", toJson "invalid"),
      ("diagnostics", Json.arr #[Json.mkObj [("reason", toJson reason)]])]

def main : IO Unit := do
  IO.println (reply (decideRequest (← readAll (← IO.getStdin)))).compress
