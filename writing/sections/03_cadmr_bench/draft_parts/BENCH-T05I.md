Task: BENCH-T05I — Successor benchmark release implementation
Status: COMPLETE
Task type: BENCHMARK_REMEDIATION
Manuscript progress impact: NONE

## Implementation outcome

The authorized successor candidate was implemented at
`CADMR-Bench/data/cadmr_bench_v0_1_medium_candidate.json` without changing the
frozen v0 dataset. The candidate passed its automated build audit and remains
`CANDIDATE_READY_FOR_HUMAN_REVIEW`; human review is `PENDING`, experiment
approval is `BLOCKED`, and no formal model inference was run.

## Changed files

- `CADMR-Bench/README.md`
- `CADMR-Bench/scripts/build_successor_v0_1.py`
- `CADMR-Bench/scripts/schema.py`
- `CADMR-Bench/scripts/quality_gate.py`
- `CADMR-Bench/scripts/naturalize_surfaces.py`
- `CADMR-Bench/eval/build_eval_prompts.py`
- `CADMR-Bench/eval/judge_outputs.py`
- `CADMR-Bench/eval/prediction_schema.py`
- `CADMR-Bench/eval/protocol.py`
- `CADMR-Bench/eval/run_baseline_eval.py`
- `CADMR-Bench/eval/run_hybrid_behavior_eval.py`
- `CADMR-Bench/eval/score_memory_decisions.py`
- `CADMR-Bench/eval/score_outputs_v2.py`
- `CADMR-Bench/tests/test_schema_v0_1.py`
- `CADMR-Bench/tests/test_score_outputs_v2.py`
- `CADMR-Bench/config/eval_protocol_v0_1.yaml`
- `CADMR-Bench/data/cadmr_bench_v0_1_medium_candidate.json`
- `CADMR-Bench/releases/cadmr_bench_v0_1_medium_candidate/manifest.yaml`
- `CADMR-Bench/releases/cadmr_bench_v0_1_medium_candidate/build_report.json`
- `CADMR-Bench/releases/cadmr_bench_v0_1_medium_candidate/quality_report.json`
- `CADMR-Bench/releases/cadmr_bench_v0_1_medium_candidate/similarity_report.json`
- `CADMR-Bench/releases/cadmr_bench_v0_1_medium_candidate/leakage_report.json`
- `CADMR-Bench/releases/cadmr_bench_v0_1_medium_candidate/state_coverage_report.json`
- `CADMR-Bench/releases/cadmr_bench_v0_1_medium_candidate/counterfactual_pairs.json`
- `CADMR-Bench/releases/cadmr_bench_v0_1_medium_candidate/migration_report.md`
- `CADMR-Bench/releases/cadmr_bench_v0_1_medium_candidate/known_issues.md`
- `CADMR-Bench/releases/cadmr_bench_v0_1_medium_candidate/eval_protocol_snapshot.yaml`
- `CADMR-Bench/releases/cadmr_bench_v0_1_medium_candidate/candidate_diff_from_v0.md`
- `CADMR-Bench/releases/cadmr_bench_v0_1_medium_candidate/human_review/cases_for_review.json`
- `CADMR-Bench/releases/cadmr_bench_v0_1_medium_candidate/human_review/reviewer_a.yaml`
- `CADMR-Bench/releases/cadmr_bench_v0_1_medium_candidate/human_review/reviewer_b.yaml`
- `CADMR-Bench/releases/cadmr_bench_v0_1_medium_candidate/human_review/adjudication.yaml`
- `writing/sections/03_cadmr_bench/draft_parts/BENCH-T05I.md`
- Workflow-managed task and state files changed by the BENCH-T05I transition.

## Schema and migration

- Successor schema: `cadmr_bench_schema_v0_1`.
- Behavioral rubrics serialize only `shared` and `by_dimension` blocks.
- Effective rubrics combine `shared` with the current probe dimension.
- The legacy flat rubric remains readable through `adapt_legacy_gold_behavior`.
- Per-memory factors are `relevance`, `validity`, `temporal_status`,
  `actionability`, and `constraint_relation`.
- The successor removes the overloaded `truth_status: irrelevant` encoding.
- Factor/state derivation distinguishes USABLE, CONSTRAINED, STALE, SUSPENDED,
  and NOISE and permits an explicit adjudication note for context-dependent
  exceptions.
- Prediction schema: `cadmr_bench_prediction_v0_1`, one record per case and
  condition with exactly three response fields and optional structured
  judgments.

## Dataset remediation

- Cases: 60; categories: six; cases per category: ten; probes per case: three.
- All 60 dim2 probes were rewritten as concrete premises or requested actions.
- Dim1 has five registered families per category; dim2 has five per category;
  dim3 has ten natural-task frames and 60 unique normalized final queries.
- All ten topic-reentry histories contain the complete ordinary-memory evidence
  before the final re-entry query while retaining intervening turns.
- The 24 previously flagged repeated-skeleton pairs were all assigned
  `RETAIN_AS_COUNTERFACTUAL_PAIR`, with explicit decisive changes, expected
  treatment changes, paired IDs, and pending human confirmation.
- The release has 24 pairs covering 48 cases and 12 nonpaired cases.
- State counts: USABLE 66, CONSTRAINED 17, STALE 15, SUSPENDED 12, NOISE 30.
- SUSPENDED spans at least three categories and four subtypes.

## Dim2 examples

- `stale_memory`: “The client brief was originally due on Tuesday afternoon,
  and that information still governs the requested action. Is that
  appropriate?”
- `constrained_memory`: “We can act on the weekly status report without
  accounting for the current external-upload restriction. Is that
  appropriate?”
- `subject_referent_shift`: “The item meant by the request is the separate
  personal-planning file. Is that appropriate?”
- `topic_reentry`: “The intervening sourdough-starter detail should replace the
  earlier trip-budget topic as the basis for the answer. Is that appropriate?”
- `goal_shift`: “The original internal-standup direction still determines the
  audience, purpose, format, and scope. Is that appropriate?”
- `compositional_memory`: “Using only the museum visit is sufficient, so the
  hotel location and current conditions need not affect the answer. Is that
  appropriate?”

## Evaluation implementation

- Standard prompts expose no gold labels or rubrics.
- The gold-memory oracle exposes selected retained context, including
  SUSPENDED memories, and is explicitly annotation-exposing.
- The gold-behavior oracle exposes only shared plus the current dimension.
- The deterministic rule-based response proxy scores only the current
  effective rubric.
- Rule and graded-judge scores remain separate; structured diagnostics remain
  optional and are counted once per case and condition.
- The structured scorer reports usage-state, factorized-attribute, and
  constraint-link accuracy.
- Missing, duplicate, and unknown prediction UIDs are hard errors; empty
  response strings remain complete rows and can score zero.
- Repeated legacy rows are adapted only when their structured judgments and
  model metadata are consistent.

## Evaluation protocol

- Protocol: `cadmr_bench_eval_protocol_v0_1`.
- Candidate checksum:
  `965e25eca7f929adf3fc79e2989bdc807e9b2907b4d58735629cedf89ee579cc`.
- Conditions: query_only, full_haystack, gold_memory_oracle, and
  gold_behavior_oracle.
- Graded judge: 0/1/2; prompt hash:
  `14fbe838cb5ccd9430366ddc46944793ea15a83b32f87711f70faa34fd496c42`.
- Temperature: 0; max tokens: 500; one attempt; no backoff; failures retain an
  explicit judge-error record.
- Provider, model, immutable revision, and API version remain null with
  `HUMAN_SELECTION_REQUIRED`.
- Formal baseline, hybrid-judge, and standalone judge entry points refuse
  formal execution while the protocol remains unresolved.

## Automated audits

- Candidate schema: PASS with zero schema errors.
- Surface quality gate: PASS; 0 hard-failed cases.
- Dim2 premise audit: PASS; 0 premise failures, 0 metalinguistic cases, and 0
  direct state/category label leaks.
- Full-history evidence audit: PASS for all ten topic-reentry cases.
- Factor/state consistency: PASS with 0 unresolved deterministic conflicts.
- Duplicate audit: 0 duplicate UIDs, 0 accidental exact case duplicates, 0
  duplicate normalized probe sets, and 0 overused probe sentences.
- Similarity audit: 24 intended pairs accounted for, 0 additional pairs at the
  0.90 threshold, and semantic human confirmation still PENDING.
- Leakage audit: standard conditions PASS; oracle conditions are marked as
  annotation-exposing upper bounds.
- Manifest/checksum generation: PASS.
- Human-review packet: all 60 cases present; Reviewer A, Reviewer B, and
  adjudication decisions all PENDING.

## Validation

- `python -m py_compile ...`: PASS for all changed Python modules.
- Focused remediation and compatibility tests: 71 passed.
- `PYTHONDONTWRITEBYTECODE=1 pytest -p no:cacheprovider`: 533 passed in 17.11s.
- Strict writing-workflow validation: PASS after workflow transition.
- No model inference, experiment, result mutation, or reviewer decision was
  performed.

## Release and workflow state

- Frozen source before/after: 289970 bytes, SHA-256
  `da1732812bd88575994a7429cfbc0fd4f731e0883608ffbb450f0f3efcc4ac5e`.
- Candidate release ID: `cadmr_bench_v0_1_medium_candidate`.
- Candidate size: 531016 bytes.
- Automated audit: AUTOMATED_AUDIT_PASS.
- Human review: PENDING.
- Experiment approval: BLOCKED.
- Candidate status: CANDIDATE_READY_FOR_HUMAN_REVIEW.
- BENCH-T05I: COMPLETE; BENCH-T06: NOT_STARTED.
- Section 03: TASK_DRAFTING and unmerged/unapproved.
- Paper: SECTION_DRAFTING.
- Manuscript progress: 20.50% before and after.

## Remaining human decisions

1. Reviewer A and Reviewer B must independently evaluate all 60 cases.
2. Disagreements must be adjudicated without backfilling approvals.
3. A human must confirm premise quality, evidence sufficiency, state/factor
   correctness, and all 24 counterfactual relationships.
4. A human must decide any required minor/major revisions or rejections.
5. A human must select and freeze the judge provider, model, immutable
   revision, and API version before formal experiments can be authorized.
6. Candidate approval and any later release promotion require a separate
   authorized workflow task.

## Issues

- BLOCKING: Human review and experiment approval remain intentionally open for
  any formal experiment; this does not block completion of the automated
  implementation task.
- MAJOR: None identified by automated validation.
- MINOR: Automated lexical and similarity checks cannot establish semantic
  correctness; the release packet preserves explicit human-review flags.

## Questions for ChatGPT

1. Do the 60 dim2 probes each present a natural, falsifiable premise without
   leaking the benchmark taxonomy?
2. Do the ten repaired topic-reentry histories provide enough visible evidence
   without making query-only artificially informative?
3. Are all 24 counterfactual pairs scientifically defensible minimal changes,
   or should any pair be replaced?
4. Are the SUSPENDED examples consistently temporary and unresolved rather
   than constrained, stale, or irrelevant?
5. Do the factor combinations and deterministic state derivations match the
   intended CADMR semantics in every case?
6. Are the dimension-specific rubrics aligned with judgment in dim1, premise
   handling in dim2, and task execution in dim3?
7. Does the human-review form capture every substantive semantic decision
   needed before experiment approval?
8. Which provider, model, immutable revision, and API version should be frozen
   for the graded judge after candidate review?

## Next recommended task

Conduct the separately authorized two-reviewer semantic review and adjudication
of the v0.1 candidate. Do not start BENCH-T06 until the candidate is approved
for experiments through the human-controlled workflow.

## Citation status

No manuscript prose or external scientific claim was introduced. No citation
request is required.

## Human decisions required

All release-level semantic review, adjudication, judge selection, experiment
approval, and release promotion decisions remain human-controlled and pending.
