import PowerLoreBuilder.Checks
import PowerLib.LibrarySearch

/-! Kernel checks over the actual registered deciders and connection instances. -/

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
