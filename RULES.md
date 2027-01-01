# Rules

1. PowerLib decides what is true. PowerLore decides how it is reached.
2. PowerLore builds the PLI from a tagged PowerLib release, used as is. The runtime reads only a built PLI, never PowerLib sources or development builds.
3. PowerLore states no theorems and no criteria. The builder only names PowerLib declarations and instantiates PowerLib theorems; Lean's kernel checks every instance. The runtime contains no Lean. Every verdict comes from a PLI checker or a Lean check; anything else is level N.
4. A level is copied from its source. It may be shown lower, never higher.
5. A checker runs only if its SHA-256 matches the manifest.
6. A check's criterion is read from its connection theorem. Only an `=` connection may return `REFUTED`; a failed `≤` check is `NOT_ESTABLISHED`.
7. Every answer carries the PowerLib release, the PLI version and the manifest hash.
8. User parameters are not stored.
9. An uncovered question becomes a `GAP`, reported to PowerLib as an issue.
10. PowerLore outputs are statements about one submission or about the library. New general statements belong in PowerLib.
11. Identifiers are PowerLib's Lean names. Values are exact rationals with UCUM units.
12. PowerLore pins PowerLib tags only. PowerLib's dependencies are read from the tag.
