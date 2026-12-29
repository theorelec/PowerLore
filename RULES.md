# Rules

1. PowerLib decides what is true. PowerLore decides how it is reached.
2. PowerLore reads only a released PLI. It never reads PowerLib sources or development builds.
3. PowerLore contains no Lean, no proofs and no criteria. Every verdict comes from a PLI checker or a Lean check; anything else is level N.
4. A level is copied from its source. It may be shown lower, never higher.
5. A checker runs only if its SHA-256 matches the manifest.
6. A failed `sound` check is `NOT_ESTABLISHED`. Only an `exact` check may return `REFUTED`.
7. Every answer carries the PLI version and the manifest hash.
8. User parameters are not stored.
9. An uncovered question becomes a `GAP`, reported to PowerLib as an issue.
10. PowerLore outputs are statements about one submission or about the library. New general statements belong in PowerLib.
