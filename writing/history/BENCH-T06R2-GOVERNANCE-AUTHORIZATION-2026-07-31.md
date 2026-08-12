# BENCH-T06R2 Governance Authorization

- Task ID: `BENCH-T06R2`
- Date: `2026-07-31`
- Branch: `BENCHMARK_RELEASE`
- Authorization: explicit repository-owner authorization in the current chat
- Metric protocol: `CADMR-AE-v1.1`

The repository owner authorizes only `BENCH-T06R2` to build and lock a new
144-case CADMR-Bench release from the superseding v2 factor and rubric freezes,
using deterministic per-memory policy assignments and composite action
envelopes. The task may assign deterministic release splits, create public and
sealed artifacts, generate audits and release statistics, and produce Section
03 table sources.

The task must preserve all locked human-review returns, predecessor and v2
freezes, reviewer-confirmed semantic content, and failed `BENCH-T06`,
`BENCH-T06R`, and `BENCH-T05MR9` provenance. It may not implement or modify
evaluator, judge, or scorer code; run inference, judge calls, predictions,
scoring, or experiments; modify manuscript prose or results; or authorize or
start `EVAL-T02R`, `EVAL-T03R`, `BENCH-WRITE-T01R`, or experiments.

Successful completion may mark only the dataset, split assignment, and action
envelope projection as locked and may record the release candidate as ready for
evaluator implementation. Experiment approval remains blocked pending evaluator
freeze.
