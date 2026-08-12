# BENCH-CORE-RESTORE-T01 Governance Authorization

- Authorization date: `2026-07-31`
- Source: explicit repository-owner instruction
- Recovery source rule: complete, independent, and byte-identical
- Failure policy: fail closed when no trustworthy backup exists
- v4 candidate mutation: prohibited
- Long generation, evaluator changes, manuscript changes, and experiments: prohibited

The repository owner explicitly authorizes BENCH-CORE-RESTORE-T01 only to preserve the altered v3 release forensically, locate and verify an independent byte-identical backup, restore the complete protected v3 tree when every integrity gate passes, isolate destructive legacy tests, and add locked-release write guards. It must fail closed when no trustworthy complete backup exists, must leave the partial v4 candidate byte-identical, and must not resume semantic audit, generate Long histories, modify the manuscript or evaluator, run inference, or run experiments.
