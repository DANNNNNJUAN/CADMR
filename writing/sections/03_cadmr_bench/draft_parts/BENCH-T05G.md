Task: BENCH-T05G — Benchmark remediation governance authorization
Status: COMPLETE
Task type: WORKFLOW_MAINTENANCE
Manuscript progress impact: NONE
Target task: BENCH-T05I

## Authorization Recorded

The repository owner authorizes BENCH-T05I to implement a successor
CADMR-Bench candidate release, including necessary changes to benchmark
schemas, skeletons, builders, naturalization, quality gates, prompt builders,
response scorers, structured-decision scorers, evaluation configuration,
tests, and candidate release artifacts.

The authorization is limited to `BENCH-T05I`, task type
`BENCHMARK_REMEDIATION`, and the remediation contract recorded in `BENCH-T05`
and `BENCH-T05I`. Future remediation tasks are not authorized automatically.

## Governance Amendments

- The root `AGENTS.md` retains the default prohibition on scientific-code,
  benchmark, evaluator, experiment, and result changes during writing tasks.
- A task-specific exception now permits only explicitly authorized
  `BENCHMARK_REMEDIATION` work.
- The scientific-writing skill contains a separate remediation branch and
  preserves the normal writing workflow's read-only relationship to scientific
  implementation.
- `WORKFLOW_MAINTENANCE` and `BENCHMARK_REMEDIATION` tasks are non-gating and do
  not contribute to manuscript progress.

## BENCH-T05I Scope

Permitted:
- `CADMR-Bench/scripts/`
- `CADMR-Bench/eval/`, excluding protected result files
- `CADMR-Bench/config/`
- `CADMR-Bench/tests/` and focused workflow tests
- `CADMR-Bench/releases/cadmr_bench_v0_1_medium_candidate/`
- `CADMR-Bench/data/cadmr_bench_v0_1_medium_candidate.json`
- candidate-status documentation in `CADMR-Bench/README.md`
- required workflow, BENCH-T05I report, state, and history files

Prohibited:
- `CADMR-Bench/data/cadmr_medium_final.json`
- frozen v0 reports, manifests, hashes, and audit history
- existing model-result directories
- approved Introduction and Related Work files
- `BENCH-T01.md` through `BENCH-T05.md`
- Overleaf previews, bibliography files, and unrelated framework code
- Git history, formal inference, experiments, approvals, and BENCH-T06 execution

## Enforced State Semantics

- Frozen release ID: `cadmr_bench_v0_medium`
- Frozen SHA-256: `da1732812bd88575994a7429cfbc0fd4f731e0883608ffbb450f0f3efcc4ac5e`
- Successor release ID: `cadmr_bench_v0_1_medium_candidate`
- Successful automated status: `CANDIDATE_READY_FOR_HUMAN_REVIEW`
- Human-review status: `PENDING`
- Experiment approval: `BLOCKED`
- BENCH-T06: `NOT_STARTED`

## Validation and Tests

- Strict workflow validation before final transition: PASS, 0 errors, 0 warnings.
- Focused governance and workflow tests: 35 passed after the final state-boundary test.
- Complete final test suite: 518 passed.
- Frozen v0, approved manuscript, benchmark implementation, result,
  bibliography, and preview integrity checks remain required.

## Outcome

`BENCH-T05G` records governance authorization only. It creates no successor
candidate, changes no benchmark implementation or data, and runs no experiment.
After this task completes, `BENCH-T05I` may move from `BLOCKED` to `READY` but
must not begin until separately requested.
