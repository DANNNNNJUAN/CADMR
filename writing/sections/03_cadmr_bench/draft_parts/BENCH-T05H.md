Task: BENCH-T05H — Blinded dual-review packet preparation
Status: COMPLETE
Task type: HUMAN_REVIEW_PREPARATION
Manuscript progress impact: NONE

## Source integrity

- Release: `cadmr_bench_v0_1_medium_candidate`
- Schema: `cadmr_bench_schema_v0_1`
- Candidate path: `CADMR-Bench/data/cadmr_bench_v0_1_medium_candidate.json`
- SHA-256 before and after: `965e25eca7f929adf3fc79e2989bdc807e9b2907b4d58735629cedf89ee579cc`
- Byte size: 531016
- Cases: 60; counterfactual pairs: 24; nonpaired cases: 12
- State counts verified: USABLE 66, CONSTRAINED 17, STALE 15,
  SUSPENDED 12, NOISE 30

## Review design

The review package implements four controlled phases:

1. Stage 1 blind single-case semantic review, including neutral oversight items.
2. Stage 2 category, rubric, and topic-reentry review after the Stage 1 lock.
3. Stage 3 counterfactual-pair review after independent single-case review.
4. Post-review gold comparison and adjudication after completed A/B forms return.

Stage 1 hides candidate state labels, factor annotations, category/subtype,
gold rubrics, automated findings, pair dispositions, treatment changes, the
other reviewer’s forms, and adjudication content. Memory and constraint order
is preserved. Later phases are stored separately and are not included in the
initial delivery ZIPs.

## Randomization

- Reviewer A seed: 78828
- Reviewer B seed: 113403
- Each order contains all 60 UIDs exactly once.
- A and B orders differ.
- Counterfactual partners are never consecutive.
- Adjacent cases never share a category.
- The sealed index-to-UID mappings are stored only in
  `reviewer_order_mapping.json`.

## Files created

Review preparation implementation:

- `CADMR-Bench/scripts/prepare_blinded_review_packets.py`
- `CADMR-Bench/scripts/compare_completed_blinded_reviews.py`
- `CADMR-Bench/tests/test_blinded_review_packet.py`

Blinded review directory:

- `reviewer_instructions.md`
- `reviewer_A_cases.json`
- `reviewer_B_cases.json`
- `reviewer_A_case_form.csv`
- `reviewer_B_case_form.csv`
- `reviewer_A_category_form.csv`
- `reviewer_B_category_form.csv`
- `reviewer_A_rubric_form.csv`
- `reviewer_B_rubric_form.csv`
- `suspended_A.csv`
- `suspended_B.csv`
- `topic_reentry_A.csv`
- `topic_reentry_B.csv`
- `counterfactual_pairs_A.csv`
- `counterfactual_pairs_B.csv`
- `adjudication_queue.csv`
- `sealed_candidate_gold.json`
- `reviewer_order_mapping.json`
- `review_schema.json`
- `acceptance_policy.md`
- `import_and_compare_instructions.md`
- `packet_validation.json`
- `CADMR_Bench_v0_1_Reviewer_A.zip`
- `CADMR_Bench_v0_1_Reviewer_B.zip`

Workflow registration and state files were updated through
`paper_workflow.py migrate` and controlled task transitions.

## Coverage

- Stage 1 case packets: 60 cases per reviewer.
- Case forms: history/evidence, every ordinary memory, all active constraints,
  Dim1, Dim2, Dim3, leakage/cueing, and overall decision.
- Rubric forms: every shared and dimension-specific required/forbidden item,
  with item-level retain/revise/move/remove decisions left PENDING.
- Neutral oversight: all 12 candidate SUSPENDED annotations, with five-way
  state choices and required explanations; candidate labels are hidden.
- Topic re-entry: all ten cases, with one editable evidence-trace row per
  required rubric fact.
- Pair review: all 24 declared pairs, with no automatic disposition, decisive
  change, or expected treatment shown.
- Adjudication: header-only queue; no issue or decision was fabricated.

## ZIP contents

Each initial reviewer ZIP contains only:

- `reviewer_instructions.md`
- `stage1/reviewer_cases.json`
- `stage1/case_form.csv`
- `stage1/oversight_set.csv`

The ZIPs exclude `sealed_candidate_gold.json`,
`reviewer_order_mapping.json`, category/rubric/topic sheets, pair sheets, the
other reviewer’s material, and all adjudication files. Later-phase forms must
be released separately after the required locks.

## Comparison and adjudication preparation

`compare_completed_blinded_reviews.py` is prepared but was not run. It refuses
forms containing blank or PENDING fields. After genuine forms are supplied, it
can compute raw and per-state agreement, Cohen’s kappa, factor-level agreement,
case and dimension agreement, rubric-item agreement, and pair-disposition
agreement. It creates an adjudication queue for the registered disagreement
conditions but never resolves issues or approves the candidate.

## Acceptance policy

No case may be approved while a major issue, unsupported gold, invalid Dim2
premise, rubric misalignment, disputed state/factor, leakage, or unresolved
counterfactual-pair validity remains. Candidate-level review additionally
requires complete independent A/B review, dedicated oversight, evidence
tracing, pair dispositions, adjudication, revisions, re-review, no PENDING
fields, and a stored final reviewer/adjudicator record. None of these
conditions is marked satisfied by this task.

## Validation

- Packet-generation integrity checks: PASS.
- Reviewer A/B order and separation checks: PASS.
- Stage 1 gold-key and metadata blinding scan: PASS.
- Coverage and PENDING-field checks: PASS.
- ZIP exclusion checks: PASS.
- Comparison utility correctly refuses current uncompleted forms: PASS.
- Focused workflow and packet tests: 36 passed.
- Full repository test suite: 540 passed in 21.34 seconds.
- Strict workflow validation: PASS.

## Workflow state

- BENCH-T05H: COMPLETE.
- BENCH-T05I: COMPLETE and unchanged.
- Candidate: CANDIDATE_READY_FOR_HUMAN_REVIEW.
- Human review: PENDING.
- Experiment approval: BLOCKED.
- BENCH-T06: NOT_STARTED.
- Paper: SECTION_DRAFTING.
- Section 03: TASK_DRAFTING, unmerged and unapproved.
- Overall manuscript progress: 20.50%, unchanged.

## Distribution procedure

1. Send Reviewer A only `CADMR_Bench_v0_1_Reviewer_A.zip` and Reviewer B only
   `CADMR_Bench_v0_1_Reviewer_B.zip`.
2. Reviewers independently complete and return Stage 1 case and oversight
   forms without consulting each other or repository gold.
3. Archive each return and verify the Stage 1 lock before separately releasing
   that reviewer’s category, rubric, and topic-reentry forms.
4. Release the corresponding pair form only after independent single-case
   review is locked.
5. After both complete packages return, place them in separate A/B directories
   and run the comparison utility according to
   `import_and_compare_instructions.md`.
6. Give the generated queue and sealed gold only to an authorized adjudicator.

## Human decisions required

- Assign two real independent reviewers.
- Record reviewer assignments outside the first-pass packet.
- Enforce phase locks and preserve separate returns.
- Complete all substantive review fields.
- Adjudicate every disagreement and require corrections/re-review where needed.
- Approve or reject the candidate only through a later authorized task.

## Next action

Distribute the two Stage 1 ZIPs to two real independent reviewers. Packet
preparation does not start human review, adjudication, BENCH-T06, or formal
experiments.

## Citation status

No manuscript claim or external citation was introduced. No citation request
is required.
