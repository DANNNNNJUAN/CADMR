Task: EVAL-T02 - CADMR action-envelope judge schemas, scorer, and evaluation CLI
Status: BLOCKED
Task type: EVALUATOR_IMPLEMENTATION
Dependencies: EVAL-T01, BENCH-T06
Claims used: None. This is evaluator implementation governance.
Evidence sources: CADMR-AE-v1 protocol files, current CADMR-Bench evaluation Python, BENCH-T06 release status, and the explicit repository-owner authorization.
Citation status: NOT_APPLICABLE
TODO markers: BLOCKED - BENCH-T06 is REVISION_REQUIRED and the final internal dataset and final schemas do not exist.

## Implementation-Change Inventory

Inspection covered the Python files under `CADMR-Bench/eval/` and the current
specification-only files under `CADMR-Bench/evaluation/`.

- Prediction schema: `CADMR-Bench/eval/prediction_schema.py` currently defines
  `cadmr_bench_prediction_v0_1`, one case-level record with a `responses` mapping
  keyed by `dim1`, `dim2`, and `dim3`, plus `adapt_legacy_rows`.
- Judge prompt/schema: `judge_outputs_binary.py` and
  `judge_outputs_case_level.py` embed legacy dimension-oriented prompts and
  parse ad hoc JSON. Both contain external OpenAI-compatible call paths.
- Per-probe scoring: `score_outputs.py` and `score_outputs_v2.py` score legacy
  rows using required/forbidden text proxies and a `dim` field. They are not
  CADMR-AE-v1 criterion-result scorers.
- Structured decision scoring: `score_memory_decisions.py` computes memory-state
  diagnostics and macro-F1 for legacy structured judgments, not case policy modes.
- Case aggregation: legacy scorer and judge modules average per-dimension fields;
  no EES or BU implementation exists.
- Pair aggregation: no CADMR-AE-v1 counterpart pair scorer or CEC implementation
  exists in the current evaluation package.
- CLI: scoring and judging are exposed through separate module CLIs. There is no
  unified action-envelope validation/scoring CLI or dry-run command.
- Result serialization: current modules emit JSON/JSONL summaries and judgments;
  the required CADMR-AE-v1 CSV/JSONL artifact set is absent.
- Legacy aggregation: default summaries retain `dim1`/`dim2`/`dim3` groupings and
  legacy score averages. These must become opt-in diagnostics only after EVAL-T02
  is unblocked.
- Reuse plan: migrate `prediction_schema.py` compatibility logic and shared
  JSON/JSONL/CLI utilities; replace default aggregation rather than adding a
  disconnected second scoring path. Keep external judge invocation outside static
  tests and dry-run validation.

## REVIEW PACKAGE — COPY THIS ENTIRE SECTION TO CHATGPT

### 1. Registration and State

- EVAL-T02: `BLOCKED`
- EVAL-T01: `COMPLETE`
- BENCH-T06: `REVISION_REQUIRED`
- Evaluator code: `NOT_IMPLEMENTED`
- Experiments: `BLOCKED`
- External judge calls: `0`
- Model inference: `0`
- Experimental scores created: `0`

### 2. Blocking Preconditions

The task requires a completed BENCH-T06 release and its checksum-bound final
schema. The following required sources are absent:

- `CADMR-Bench/releases/cadmr_bench_v27_core_144/cadmr_bench_schema_v1.yaml`
- `CADMR-Bench/releases/cadmr_bench_v27_core_144/action_envelope_schema_v1.yaml`
- `CADMR-Bench/releases/cadmr_bench_v27_core_144/cadmr_bench_v27_core_144_full_internal.json`

The existing `release_status.yaml` records `REVISION_REQUIRED`, final dataset
`NOT_CREATED`, release splits `NOT_ASSIGNED`, and action-envelope projection
`REVISION_REQUIRED`. Implementing prediction validation or scoring against an
assumed schema would violate the dependency contract.

### 3. Files Changed

Only workflow-governance, skill, authorization-history, task-state, and this
inventory record were changed. No file under `CADMR-Bench/eval/` or
`CADMR-Bench/evaluation/` was modified, and no prompt/schema/scorer/CLI module was
created.

### 4. Remaining Issue

Resolve the BENCH-T06 mixed-state case-level policy-mode contract, complete and
lock the 144-case release, and generate the final dataset schemas. EVAL-T02 may
then transition from `BLOCKED` to `READY`, followed by a separate transition to
`IN_PROGRESS` before evaluator implementation begins.

### 5. Next Recommended Task

Return to BENCH-T06 through an explicitly authorized evaluation-contract revision
that supplies a deterministic case-level response-governing policy mode. Do not
implement the evaluator or run experiments before BENCH-T06 is complete.

### 6. Validation

- Python syntax validation: `PASS`.
- Focused EVAL-T01/EVAL-T02, BENCH-T06, workflow, state-machine, and skill tests:
  `40 passed`.
- Strict writing-workflow validation: `PASS`, `0 errors`, `0 warnings`.
- Experimental Setup writing state remains `NOT_STARTED` and paper progress remains
  unchanged.
