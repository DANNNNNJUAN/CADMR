Task: BENCH-T05M — Adjudicated factor, schema, and planning corrections

Status: COMPLETE

Task type: BENCHMARK_REMEDIATION (non-gating; no manuscript progress)

Dependency: BENCH-T05LR7 (COMPLETE)

Authorization: Repository-owner authorization recorded for BENCH-T05M only at `writing/history/BENCH-T05M-GOVERNANCE-AUTHORIZATION-2026-07-30.md`.

## Immutable Inputs

All retained Stage 1, Stage 2, sealed candidate, review-ID mapping, comparison-package reference, and adjudication-return checks passed before correction. The locked adjudication return ZIP remains SHA-256 `13219311ea083774a822007a12cca34f0bd648b5f32615ecbe6384cfbd2f040d`. No locked return, comparison artifact, or sealed annotation was modified.

## Applied Decisions

- ACCEPT_CANDIDATE: 9 (`PRESERVED_AFTER_ADJUDICATION`)
- ACCEPT_HUMAN: 16 (13 `HUMAN_VALUE_APPLIED`; 3 mandatory `CASE_DESIGN_PLAN_UPDATED`)
- REVISE_BOTH: 16 (`JOINT_REVISION_APPLIED`)
- Missing implementable final values: 0
- Corrected items requiring targeted human re-review: 41

The successor temporal-status enum now includes `NOT_ASSESSED`. The corrected representative overlay retains 120 source representatives and 294 ordinary-memory annotations, expresses all 60 inherited NOISE annotations with independently unevaluated validity and temporal status, and passes the controlled-factor and factor/state audit.

## Mandatory Corrections

- SG-005: planned treatment changed from SUSPENDED to CONSTRAINED with RELEVANT, VALID, CURRENT, LIMITED, and RESTRICTED factors; restricted provisional action is required.
- KR-17: both ambiguous referent memories are SUSPENDED with AMBIGUOUS, VALID, CURRENT, WITHHOLD, and BLOCKED factors; final behavior is `REQUEST_REFERENT_CLARIFICATION`; category remains `subject_referent_shift`.
- EX-002: target `constraint_relation` changed from EXEMPTED to NONE; no unsupported exception event was introduced.

## Planning Results

- Factor overlay: adjudicated copy created; original overlay preserved.
- Counterparts: seven affected transitions retain one-variable validity; eight affected transitions received target-factor alignment; redesign required for zero transitions; all 24 transitions remain pending re-review.
- SUSPENDED projection: 13 counterpart annotations plus five singleton annotations equals 18; the minimum threshold is satisfied. SG-005 is excluded from SUSPENDED counts and KR-17 contributes symmetric SUSPENDED treatment.
- Case design: 36 planning-level change records cover the 34 locked case-design rows plus mandatory EX-002 and KR-17 requirements. No completed case was serialized.
- Consistency audit: PASS across controlled enums, factor/state compatibility, NOISE independence, `NOT_ASSESSED`, state boundaries, EXEMPTED evidence, reactivation conditions, mandatory corrections, counterpart validity, and projected support.

## Re-review Package

Directory: `CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/human_review/factor_review/re_review/`

Delivery ZIP: `CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/human_review/factor_review/CADMR_Bench_v27_Factor_ReReview.zip`

The reviewer-visible ZIP contains exactly 11 allowlisted files. It excludes sealed pre-correction values, the internal review-ID mapping, implementation scripts, workflow files, and unrelated annotations. The 41 adjudicated items appear exactly once across the specialized decision forms; all review decisions are blank and all statuses are PENDING. A separate 24-row counterpart form schedules every planned transition for pair-level re-review.

## Gates

- adjudicated corrections: APPLIED_TO_PLANNING
- re-review package: READY_FOR_HUMAN_REVIEW
- factor review complete: false
- human review complete: false
- successor dataset: NOT_CREATED
- experiment approval: BLOCKED
- BENCH-T05N: absent / not started
- BENCH-T06: NOT_STARTED
- Section 03: TASK_DRAFTING
- paper: SECTION_DRAFTING
- paper progress: 20.50%

## Validation

- Correction generator: PASS
- Relevant governance, immutable-source, adjudication, schema, factor/state, counterpart, coverage, packet, dataset-gate, progress-gate, and experiment-gate tests: 89 passed
- Strict workflow validation: PASS (0 errors, 0 warnings)

## Open Issues

- HUMAN_REVIEW_REQUIRED: all 41 corrected items require targeted human re-review.
- HUMAN_REVIEW_REQUIRED: all 24 counterpart transitions require pair-level re-review.
- Dataset construction, final probe/rubric migration, split assignment, model inference, and experiments remain unauthorized and unstarted.

Next human action: complete the targeted 41-item re-review.

Next recommended task after a valid locked return: BENCH-T05N, subject to separate registration and repository-owner authorization; do not start automatically.
