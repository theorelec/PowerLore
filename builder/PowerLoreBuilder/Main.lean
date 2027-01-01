import PowerLoreBuilder.Checks

/-! The checker program: one request on stdin, one reply on stdout (spec/PLI.md). -/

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
