# Proposed Implementation Task Plan

These task IDs are specifications only. They are not registered or started.

| Task | Scope | Dependencies | Permitted paths | Inputs | Outputs | Acceptance | Rollback | Experiment gate effect |
|---|---|---|---|---|---|---|---|---|
| BENCH-T05K | Schema and release-metadata migration | T05J + human size decision | schemas/builders/tests/new v27 path only | v26 + T05J specs | Versioned schema, builder plan, provenance fields | Schema tests and immutable-source check | Delete candidate outputs only; preserve v26 | Keeps blocked |
| BENCH-T05L | Factors and SUSPENDED | T05K + human target | successor builder/audits/new candidate | factor plan | Five-factor annotations and genuine SUSPENDED cases | Factor-state validation; coverage target | Rebuild candidate from v26 | Keeps blocked |
| BENCH-T05M | Rubrics and Dim2 | T05K/L | successor content transforms/audits | rubric + Dim2 audits | Dimension rubrics and concrete premises | All cases pass structural audit; human queue generated | Rebuild candidate | Keeps blocked |
| BENCH-T05N | Core diversification/counterfactuals | T05K-M + size decision | successor content/metadata only | core dispositions | Selected cases and intentional groups | No unintended duplicate axes | Restore prior candidate build | Keeps blocked |
| BENCH-T05O | Grounding and splits | T05N | successor histories/split metadata/audits | history audit | Grounded histories and isolated split assignment | No missing evidence or group crossing | Rebuild histories/splits | Keeps blocked |
| BENCH-T05P | Evaluator and strict protocol | T05K/O | eval/config/tests; no results | v0.1 protocol + candidate | Versioned adapters/scorers/protocol draft | Completeness and rubric-selection tests | Revert evaluator branch | Keeps blocked |
| BENCH-T05Q | Automated release audit | T05K-P | reports/new release package | candidate + evaluator | Integrity/quality/leakage/duplication reports | All build gates pass | No source changes | Keeps blocked |
| BENCH-T05R | Human-review packet/execution | T05Q + human protocol approval | new v27 review package/history | audited candidate | Independent forms, completed reviews | Required coverage and signatures | Invalidate packet on checksum change | Keeps blocked |
| BENCH-T05S | Adjudication and corrected freeze | T05R | candidate/release/history only | review decisions | Corrected candidate, adjudication, manifest/checksum | All release blockers closed | Prior candidate retained as history | Keeps experiments blocked pending judge |
| BENCH-T05T | Judge freeze and experiment authorization | T05S + explicit human approval | eval config/history only; no inference in authorization step | approved release + judge decision | Immutable judge protocol and authorization record | Protocol gate passes | Revoke authorization without altering release | May unblock only after explicit approval |
