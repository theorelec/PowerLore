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
PowerLore builds the PowerLib Interface (PLI) from each PowerLib release tag, used as is: catalog, families, checkers and manifest.
The runtime reads only that interface. It contains no Lean and adds no mathematics.

```
PowerLib <tag> ──build──▶ PLI ──read──▶ PowerLore ──▶ people, agents
```

With [elan](https://github.com/leanprover/elan) installed, install the project with `python -m pip install -e .`, then run `python builder/build.py <tag> <new dir>`.
The builder reuses matching checkouts and caches. Use `--stage prepare`, `--stage checker` or `--stage catalog`, without an output directory, to run stages separately; only the full build assembles a PLI. Use `--refresh-dependencies` to restore missing dependency caches.
On a machine with little memory, build serially with `LEAN_NUM_THREADS=1 python builder/build.py ...`: Lake then runs one process at a time, and each Lean process uses one thread.

Questions PowerLib cannot yet answer return as `GAP` and go back to PowerLib as issues.

## Trust

| Level | Meaning |
|---|---|
| K | Kernel-checked |
| C | Compiled checker with a kernel-checked connection theorem |
| N | Numerical or untrusted |
| L | Language-model text |

## License

`AGPL-3.0-only`. See `LICENSE`.
