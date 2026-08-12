# EVAL-T02 Governance Authorization

Date: 2026-07-31
Authorization: EXPLICIT_REPOSITORY_OWNER_DECISION
Task type: EVALUATOR_IMPLEMENTATION
Dependencies: EVAL-T01, BENCH-T06

The repository owner authorizes EVAL-T02, after both dependencies are complete,
to migrate the existing CADMR-Bench Python evaluation pipeline to CADMR-AE-v1
prediction and judge schemas, deterministic action-envelope and counterpart
metrics, diagnostics, serialization, and a validation-only CLI.

The task may not modify the dataset, frozen gold, factors, rubrics, scientific
model code, manuscript prose, or results; run inference; call an external judge;
generate experimental scores; or approve experiments. The authorization does not
permit implementation against a guessed or incomplete final dataset schema.
