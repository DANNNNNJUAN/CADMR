# BENCH-T05M Governance Authorization

Task: BENCH-T05M — Adjudicated factor, schema, and planning corrections

Authorization date: 2026-07-30

Authorization status: AUTHORIZED

Repository-owner decision:

> The repository owner authorizes BENCH-T05M only to apply the immutable BENCH-T05LR7 adjudication decisions to the successor schema and planning artifacts, then prepare all 41 corrected items for targeted human re-review. The task may not modify locked review returns or sealed annotations, construct the successor dataset, run inference, start BENCH-T05N or BENCH-T06, complete human re-review, or advance manuscript and experiment gates.

Authoritative dependency: BENCH-T05LR7 (COMPLETE)

Immutable adjudication package:

- Path: `CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/human_review/factor_review/returns/adjudication/CADMR_Bench_v27_Adjudication_RETURN.zip`
- SHA-256: `13219311ea083774a822007a12cca34f0bd648b5f32615ecbe6384cfbd2f040d`

Required terminal state:

- corrections: APPLIED_TO_PLANNING
- re-review package: READY_FOR_HUMAN_REVIEW
- factor review: incomplete
- candidate dataset: NOT_CREATED
- experiment approval: BLOCKED
- manuscript progress: unchanged

This authorization is task-specific and does not authorize BENCH-T05N,
BENCH-T06, dataset construction, model inference, or experiment execution.
