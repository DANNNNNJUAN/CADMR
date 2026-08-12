# BENCH-T06 Governance Authorization

Date: 2026-07-31
Authorization: EXPLICIT_REPOSITORY_OWNER_DECISION
Task type: BENCHMARK_RELEASE
Dependencies: BENCH-T05O, EVAL-T01

The repository owner authorizes BENCH-T06 to assemble the final 144-case
CADMR-Bench release only from the frozen factor and rubric layers, project
CADMR-AE-v1 evaluation contracts deterministically, assign balanced release
splits, compute release statistics, and prepare Section 03 table sources.

The task must stop with REVISION_REQUIRED if any policy-mode mapping is
ambiguous. It may not modify frozen inputs or locked human-review returns,
introduce new probe or rubric semantics, modify evaluator or scorer code, run
inference, generate predictions or model scores, approve experiments, or revise
manuscript prose.
