# PowerLib Interface 1.0 (draft)

Built by PowerLore's `builder/` from a tagged PowerLib release, used as is. Read by the PowerLore runtime.

## Layout

```
pli.json
catalog.json
families.json
checkers/<platform>/powerlib-check
```

All paths are relative to the directory holding `pli.json`.

## pli.json

```json
{
  "pli": "1.0",
  "powerlib": { "tag": "<tag>", "commit": "<sha>" },
  "toolchain": "<lean-toolchain>",
  "dependencies": { "mathlib": "<rev>" },
  "files": { "catalog.json": "<sha256>", "families.json": "<sha256>" }
}
```

`toolchain` and `dependencies` are copied from the tag's `lean-toolchain` and `lake-manifest.json`.
`files` lists every other file with its SHA-256. The manifest hash is the SHA-256 of `pli.json`.

## catalog.json

Every explicitly TMIO-classified PowerLib theorem in the public import. `kind` comes from the
TMIO registry; the independent foundation/domain classification is exported as `class` when present.

```json
{
  "entries": [
    {
      "name": "PowerLib.Linear.Rational.accepted_eq_den",
      "kind": "T-M",
      "module": "PowerLib.Linear.Rational",
      "universes": [],
      "type": "<pretty-printed type>",
      "axioms": ["propext", "Classical.choice", "Quot.sound"],
      "relation": "="
    }
  ]
}
```

`name` is the Lean name. `kind` is a registry label: `T M T-M M-I I-O`. `relation` is present when
the theorem's `connection%` certificate is an equality (`=`) or an order (`≤`, which includes `⊆`).
It is read from the certificate, never from the text.

## families.json

```json
{
  "families": [
    {
      "name": "PowerLib.Linear.Rational.family",
      "submission": { "A": { "unit": "1/s", "type": "rational_matrix" } },
      "boundary": "<model boundary text>",
      "checks": [
        {
          "name": "PowerLib.Linear.Rational.Requirement.accepted",
          "connection": "PowerLib.Linear.Rational.accepted_eq_den",
          "properties": { "flow.contractive": {} },
          "programs": { "linux-x86_64": "checkers/linux-x86_64/powerlib-check" }
        }
      ]
    }
  ]
}
```

A check decides one decidable requirement of the family, `name`. `connection` is the TMIO theorem
comparing `realize meets {name}` with `den s` for each sentence `s` of `properties`; the builder has
Lean's kernel check every such instance. `properties` maps a sentence to the schema of its
parameters, for example `"flow.decay": { "a": { "unit": "1/s", "type": "rational" } }`.

A value has a `type` (`rational` or `rational_matrix`) and a UCUM `unit` (`1` for dimensionless and
per-unit quantities). A rational is `p` or `p/q`. Submissions may also use finite decimals; they are
normalized to `p` or `p/q`.
The CLI parses JSON numeric decimals exactly. MCP clients send decimals as strings; binary
floating-point values are rejected because their original decimal text is no longer available.

## Checker protocol

Input on stdin:

```json
{ "checker": "PowerLib.Linear.Rational.Requirement.accepted", "property": "flow.contractive",
  "submission": { "A": [["-1", "0"], ["0", "-2"]] }, "parameters": {} }
```

Output on stdout:

```json
{ "verdict": "pass", "diagnostics": [], "input": { "A": [["-1", "0"], ["0", "-2"]] } }
```

`verdict` is `pass`, `fail` or `invalid`. Exit code 0 for all three. `input` is the canonical input
the program reconstructed from the submission; the runtime rejects a pass or fail for a different input.

## Mapping

The criterion is read from the check's connection: `=` is `exact`, `≤` is `sound`.

| verdict | criterion | status | level |
|---|---|---|---|
| pass | any | ACCEPTED | C |
| fail | exact | REFUTED | C |
| fail | sound | NOT_ESTABLISHED | C |
| invalid | any | REJECTED | — |

## Levels

C: the compiled program in the PLI. K: the same `input` replayed with `decide +kernel` at the tag
and toolchain `pli.json` records, for example
`example : PowerLib.Linear.Synthesis.accepts !![-1, 0; 0, -2] = true := by decide +kernel`.
