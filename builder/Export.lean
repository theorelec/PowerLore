import PowerLib
import PowerLoreBuilder.Admission

/-! Write `export.json`: the catalog from PowerLib's theorem registry and the families of
`PowerLoreBuilder.Checks`. Run by `build.py` as `lake env lean Export.lean`. -/

open Lean Elab Command PowerLore

#eval show CommandElabM Unit from do
  let out := Json.mkObj [("catalog", toJson (← catalog)),
    ("families", toJson (families.map familyJson))]
  IO.FS.writeFile "export.json" out.compress
