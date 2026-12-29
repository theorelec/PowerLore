<h1>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/logo-horizontal-lihua-transparent.svg">
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/logo-horizontal-qingdai-transparent.svg">
    <img src="https://raw.githubusercontent.com/theorelec/PowerLore/main/docs/assets/logo-horizontal-qingdai-transparent.svg" alt="PowerLore" height="45">
  </picture>
</h1>

**[PowerLib](https://github.com/theorelec/powerlib)**
· **[Interface](spec/PLI.md)**
· **[Rules](RULES.md)**

PowerLore answers power-system questions from the kernel-checked results of PowerLib.

## PowerLib

[PowerLib](https://github.com/theorelec/powerlib) holds every definition, theorem and proof, in Lean 4.
Each release publishes the PowerLib Interface (PLI): catalog, families, checkers and manifest.
PowerLore reads only that interface. It contains no Lean and adds no mathematics.

```
PowerLib ──release──▶ PLI ──read──▶ PowerLore ──▶ people, agents
```

Questions PowerLib cannot yet answer return as `GAP` and go back to PowerLib as issues.

## Trust

| Level | Meaning |
|---|---|
| K | Kernel-checked |
| C | Compiled checker with a kernel-checked soundness theorem |
| N | Numerical or untrusted |
| L | Language-model text |

## License

`AGPL-3.0-only`. See `LICENSE`.
