# PowerLib Interface 1.0 (draft)

Produced by every PowerLib release build. Never committed to PowerLib. Read by PowerLore.

## Layout

```
pli.json
catalog/<shard>.json
families.json
aliases.json
admission.ok
checkers/<platform>/<program>
```

All paths are relative to the directory holding `pli.json`.

## pli.json

```json
{
  "pli": "1.0",
  "powerlib": { "version": "0.1.0", "commit": "<sha>", "lean": "v4.37.1", "mathlib": "<sha>" },
  "files": { "catalog/Passive.json": "<sha256>", "families.json": "<sha256>" }
}
```

`files` lists every other file with its SHA-256. The manifest hash is the SHA-256 of `pli.json`.

## catalog

```json
{
  "entries": [
    {
      "id": "powerlib.Passive.RL.chain_eq_semantics",
      "module": "PowerLib.Passive.RL",
      "kind": "TM",
      "class": "domain",
      "statement": "<pretty-printed type>",
      "claim": { "family": "Passive.RL", "relation": "exact" },
      "scope": "<module header: Scope or Model boundary>",
      "source": "<module header: Source>",
      "axioms": ["propext", "Classical.choice", "Quot.sound"]
    }
  ]
}
```

`id` is stable. `kind` is one of `T M TM MI IO`. `class` is `foundation` or `domain`. `claim` is the parsed `connection%` conclusion when present.

## families.json

```json
{
  "families": [
    {
      "id": "Passive.RL",
      "properties": ["contractive"],
      "submission": {
        "R": { "unit": "ohm", "type": "rational" },
        "L": { "unit": "H", "type": "rational" }
      },
      "boundary": "<model boundary text>",
      "checkers": [
        {
          "id": "rl.contractive",
          "property": "contractive",
          "criterion": "exact",
          "soundness": "powerlib.Interface.RL.check_sound",
          "programs": { "linux-x86_64": "checkers/linux-x86_64/powerlib-check" }
        }
      ]
    }
  ]
}
```

A rational is a string `p` or `p/q`. `criterion` is `exact` (converse proved) or `sound`.

## aliases.json

```json
{ "aliases": { "<old id>": "<new id>" } }
```

## Checker protocol

Input on stdin:

```json
{ "checker": "rl.contractive", "submission": { "R": "2", "L": "1" } }
```

Output on stdout:

```json
{ "verdict": "pass", "diagnostics": [ { "condition": "0 < R", "value": "2" } ] }
```

`verdict` is `pass`, `fail` or `invalid`. Exit code 0 for all three.

## Mapping

| verdict | criterion | status | level |
|---|---|---|---|
| pass | any | ACCEPTED | C |
| fail | exact | REFUTED | C |
| fail | sound | NOT_ESTABLISHED | C |
| invalid | any | REJECTED | — |
