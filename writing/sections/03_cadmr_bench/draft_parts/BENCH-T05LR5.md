Task: BENCH-T05LR5 — Candidate-gold comparison and disagreement queue
Status: COMPLETE
Task type: HUMAN_REVIEW_COMPARISON
Dependency: BENCH-T05LR4 COMPLETE
Human approval: NOT_REQUIRED
Manuscript progress impact: NONE

# Scope completed

After independently verifying both immutable review locks, this task opened the
sealed candidate annotations and internal neutral-ID mapping, compared them with
the locked Stage 1 and Stage 2 returns, and generated 21 internal comparison and
queue artifacts. It did not adjudicate a difference, modify candidate or human
annotations, apply a correction, construct benchmark data, run inference, or
change manuscript prose.

# Integrity and mapping

- Stage 1 lock: verified `locked: true`; locked CSV hashes unchanged.
- Stage 2 lock: verified `locked: true`; locked CSV hashes unchanged.
- Sealed annotations SHA-256 before and after comparison:
  `4829e7fb2c1062bcf7c190879464d2edd43095b5ad2cd64059fca3db50b6c33f`.
- Review-ID mapping SHA-256 before and after comparison:
  `2e913162c2ced88eb568f8ac905b9fdfb59f38470bb92d044913461a1d0feb19`.
- Mapping validation: PASS for 60 Stage 1 memory reviews, 24 Stage 1
  counterpart reviews, 24 Stage 2 counterpart reviews, six singletons, one
  KR-17 record, and four EXEMPTED records; no unmapped, omitted, or duplicate
  in-scope ID was found.

# Comparison results

- Factor comparison rows: 904. Exact rates over comparable rows are relevance
  99.4253%, validity 91.9540%, temporal status 38.5057%, actionability 79.8246%,
  and constraint relation 78.8136%.
- Factor classifications: 584 exact, 94 compatible, 150 not comparable, 73
  substantive disagreements, and three candidate-uncertainty differences.
- Usage-state comparison: 156/180 exact, or 86.6667%; 24 substantive state
  disagreements.
- Human NOT_ASSESSED/UNCERTAIN item contexts: 84. Candidate uncertainty item
  contexts: 83. These are candidate-versus-human comparisons, not human
  inter-annotator reliability; Cohen's kappa is not reported.
- NOISE review: all 60 retained NOISE; validity and temporal status were
  NOT_ASSESSED in all 60; five irrelevance findings were referent-related; no
  NOISE-only source revision was required.
- Counterpart sources: 57 memory rows; 42 exact source-state matches and 15
  state disagreements; 20 memory rows across 15 transitions require review.
- Counterpart interventions: all 24 locked decisions are APPROVE. Twenty plans
  have separately queued source or target annotation issues; intervention
  approval does not erase those issues.
- Singletons: five APPROVE/SUSPENDED; SG-005 is
  MAJOR_REVISION/CONSTRAINED. Singleton factor fields are NOT_COMPARABLE because
  the locked form did not collect the five factors separately.
- KR-17: candidate SUSPENDED/NOISE versus locked human
  SUSPENDED/SUSPENDED with REQUEST_REFERENT_CLARIFICATION. The first state does
  not change; the second state and related factor/case design require
  adjudication. Separate human factor values were not invented.
- EXEMPTED: three approvals; EX-002 is REVISE_INTERVENTION with human relation
  NONE.

# State confusion matrix

| Candidate | Human | Count |
|---|---|---:|
| CONSTRAINED | CONSTRAINED | 7 |
| CONSTRAINED | STALE | 6 |
| CONSTRAINED | USABLE | 6 |
| NOISE | NOISE | 83 |
| NOISE | SUSPENDED | 1 |
| STALE | STALE | 9 |
| SUSPENDED | CONSTRAINED | 1 |
| SUSPENDED | SUSPENDED | 17 |
| USABLE | CONSTRAINED | 9 |
| USABLE | STALE | 1 |
| USABLE | USABLE | 40 |

# Queues and provisional impact

- No action: 86.
- Documentation only: 90.
- Factor revision: 76.
- State revision: 24.
- Case-design revision: 34.
- Mandatory known revision: three.
- Adjudication: 41.

Every adjudication decision and rationale is blank, every implementation task
is PENDING_AUTHORIZATION, and every queue row is PENDING. The mandatory queue
contains SG-005, KR-17, and EX-002.

If locked human decisions are later adopted, the projected 351 annotations are
USABLE 165, CONSTRAINED 65, STALE 32, SUSPENDED 18, and NOISE 71. This is a
planning projection only: gold remains unmodified and no dataset exists. The 18
human-supported SUSPENDED annotations cover five categories and five accepted
singleton trigger families. All 24 counterpart interventions, five singleton
plans, and three EXEMPTED relations remain valid at their respective review
levels; 41 comparison items remain queued for adjudication and later re-review.

# Outputs

The comparison directory contains exactly the 21 required files under
`CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/human_review/factor_review/comparison/`.
The reproducible internal generator is
`human_review/factor_review/compare_locked_candidate_human.py`.

# Changed files

- Added the internal comparison generator and the 21 files in the comparison
  directory.
- Added this task record and focused comparison tests; updated the preceding
  Stage 2 workflow test for the new comparison-complete state.
- Registered and transitioned BENCH-T05LR5 through the workflow commands,
  updating the task/section registries and state files.
- Updated only comparison-stage fields in `release_plan.yaml` and
  `internal_distribution_manifest.yaml`.
- Claims used: none. Results used: none. Citations used: none.
- Remaining marker: PENDING human adjudication and correction authorization;
  no manuscript TODO marker changed.

# Workflow state

- BENCH-T05LR5: COMPLETE.
- Candidate-gold comparison: COMPLETE.
- Human first-pass review: COMPLETE; full human review: not complete.
- Adjudication: READY, not started.
- Corrections applied: false; factor review complete: false.
- Candidate dataset: NOT_CREATED.
- Experiment approval: BLOCKED.
- BENCH-T05M: absent and not started.
- BENCH-T06: NOT_STARTED.
- Paper: SECTION_DRAFTING at 20.50%, unchanged.

# Citation status

No manuscript prose, claim, result, bibliography, or citation changed. No
citation request is required.

# Validation

- Internal comparison generator: PASS.
- Focused Stage 1, Stage 2, packet, and comparison tests: 32 passed.
- Strict writing-workflow validation: zero errors and zero warnings.
- Final sealed and locked-source checksum audit: PASS.

# REVIEW PACKAGE — COPY THIS ENTIRE SECTION TO CHATGPT

1. BENCH-T05LR5 status: COMPLETE.
2. Locked-source integrity: both lock records remain `locked: true`; all Stage
   1 and Stage 2 locked return hashes match their immutable records.
3. Sealed-source integrity: annotations hash
   `4829e7fb2c1062bcf7c190879464d2edd43095b5ad2cd64059fca3db50b6c33f`
   and mapping hash
   `2e913162c2ced88eb568f8ac905b9fdfb59f38470bb92d044913461a1d0feb19`
   match before and after comparison.
4. Mapping validation: PASS; all 119 neutral review records across the six
   scopes map exactly, with no unmapped human row, omitted target, or duplicate
   in-scope mapping.
5. Factor agreement: relevance 173/174 (99.4253%), validity 160/174
   (91.9540%), temporal status 67/174 (38.5057%), actionability 91/114
   (79.8246%), and constraint relation 93/118 (78.8136%). Totals: 584 exact,
   94 compatible, 150 not comparable, 73 substantive, three candidate
   uncertainty.
6. Usage-state agreement: 156/180 exact (86.6667%); 24 substantive
   disagreements. This is candidate-versus-human agreement, not human
   inter-annotator reliability.
7. State confusion matrix: C→C 7, C→STALE 6, C→U 6, N→N 83, N→SUSP 1,
   STALE→STALE 9, SUSP→C 1, SUSP→SUSP 17, U→C 9, U→STALE 1, U→U 40.
8. NOISE comparison: 60/60 retained NOISE; no switch to any other state;
   validity and temporal status are NOT_ASSESSED for all 60; five referent
   cases; zero NOISE-only source revisions.
9. Counterpart source comparison: 57 memories; 42 exact source states and 15
   state disagreements; 20 memory rows in 15 transitions require review.
10. Counterpart intervention comparison: 24/24 APPROVE; 20 plans retain
    separately queued source/target annotation issues.
11. Singleton comparison: five APPROVE/SUSPENDED; SG-005
    MAJOR_REVISION/CONSTRAINED; human-supported total SUSPENDED count is 18.
12. KR-17: candidate SUSPENDED/NOISE versus human SUSPENDED/SUSPENDED; required
    behavior REQUEST_REFERENT_CLARIFICATION; factor/case revisions remain
    pending adjudication.
13. EXEMPTED comparison: three APPROVE; EX-002 REVISE_INTERVENTION with human
    relation NONE.
14. Queue counts: no action 86; documentation 90; factor revision 76; state
    revision 24; case-design revision 34; mandatory revision 3; adjudication 41.
15. Mandatory queue: SG-005, KR-17, and EX-002 are present with blank decisions,
    blank rationales, PENDING_AUTHORIZATION implementation, and PENDING status.
16. Provisional impact: 351 projected annotations if human decisions are later
    adopted: U165/C65/STALE32/SUSP18/N71; five SUSPENDED categories; five
    accepted singleton trigger families; all 24 interventions, five singleton
    plans, and three EXEMPTED relations remain valid at their review levels.
17. Remaining adjudication: 41 records; no adjudication decision has been made
    and no correction has been authorized.
18. No gold, candidate benchmark data, factor overlay, transition plan,
    singleton plan, schema, builder, evaluator, scorer, or result was modified.
19. No reviewer response, locked return, lock record, sealed annotation, or
    review-ID mapping was modified.
20. Gates: first pass COMPLETE; full factor review false; comparison COMPLETE;
    adjudication READY; corrections false; dataset NOT_CREATED; experiments
    BLOCKED; BENCH-T05M absent; BENCH-T06 NOT_STARTED; progress 20.50%.
21. Validation: comparison generator PASS; mapping and integrity checks PASS;
    focused workflow tests and strict workflow validation PASS.
22. Exact next task: obtain explicit human adjudication and separate correction
    authorization; do not apply corrections or begin dataset construction yet.
