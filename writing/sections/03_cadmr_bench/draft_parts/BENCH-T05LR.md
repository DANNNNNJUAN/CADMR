Task: BENCH-T05LR — Factor and SUSPENDED human-review packet
Status: COMPLETE
Task type: HUMAN_REVIEW_PREPARATION
Dependency: BENCH-T05L COMPLETE
Human approval: NOT_REQUIRED for packet preparation
Manuscript progress impact: NONE

# Scope completed

BENCH-T05LR prepares one blinded, two-stage factor-review package for a real
human reviewer. It does not conduct the review, compare human decisions with
candidate annotations, modify the factor overlay or transition plan, construct
counterparts or singletons, create the 144-case successor dataset, run model
inference, or approve experiments.

# Human-review policies recorded

1. The provisional NOISE mapping is only a review starting point. Validity and
   temporal status require independent human judgment.
2. The current KR-17 asymmetric treatment is rejected as a release decision.
   Identifying evidence requires USABLE/NOISE; unresolved reference requires
   SUSPENDED/SUSPENDED plus clarification.
3. SUSPENDED coverage has a minimum threshold of 18 and preferred target of 24,
   with no forced relabeling. A semantically justified symmetric KR-17 decision
   may raise the projection to 19.
4. EXEMPTED requires an explicit visible exception event or clause.
5. The six singleton directions are accepted for review, not as gold.

# Source integrity

The following SHA-256 values were verified before and after packet generation:

- v26 source: `9320f291b209208b919adc39d84603a78ee5f355428b30f1819a0357335c1108`
- historical v0: `da1732812bd88575994a7429cfbc0fd4f731e0883608ffbb450f0f3efcc4ac5e`
- v0.1 protocol reference: `965e25eca7f929adf3fc79e2989bdc807e9b2907b4d58735629cedf89ee579cc`
- representative factor overlay: `3ac1a0f6255b4bed03ba4ae7c10fff46f491f3012947198e026c069f4f554ed9`
- representative factor audit: `96218d1e6997d2923a291cb620984fe9c3a5fd49649ec08661850e997c055b2a`
- NOISE review queue: `6599ccb66a21c3939ec295af78eefe3a839cb2b4160ed5310c476e94477dc44b`
- counterpart factor transitions: `25b0717e4f9383d01612259eec0b5f67c4507c6cf09d799ef1f2e8e1a10c7a87`
- approved counterpart plan: `e0ac67ec1d798f62d8e092329cce3691465dd29ac40a3243f8ec89647aba4dcb`
- selected singleton plan: `ca9ad1109f98ffe1212d326871a99eaf5b5e34bed62d125b9be833f87a4d3c9f`
- singleton designs: `02203438a98cd86f0482492c75761416b7ac71b072014cd13f390928c2240e26`
- singleton review queue: `0f43d483711ec221ff8091e94b95a3830cda5a20bd501425a70362a8ee88e658`

# Review package

The internal package directory is:

`CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/human_review/factor_review/`

It contains all 13 requested files. The reviewer delivery artifact is:

`CADMR_Bench_v27_Factor_Reviewer.zip`

The ZIP contains only the 11 reviewer-visible files. It excludes sealed
annotations, ID mappings, automated audits, factor overlays, expected candidate
states, and workflow files.

# Coverage and blinding

- 60 provisional memory-factor candidates occur exactly once.
- 24 planned transitions occur exactly once in Stage 1 and exactly once in
  Stage 2.
- Six singleton directions occur exactly once.
- KR-17 has one dedicated record.
- Four planned EXEMPTED annotations occur exactly once.
- 59 deduplicated source contexts provide complete histories, memories,
  constraints, and current probes without candidate gold.
- Stage 1 contains no candidate factors, candidate states, migration confidence,
  compatibility findings, expected transitions, proposed interventions, or
  automated PASS outcomes.
- All substantive reviewer fields are blank; packet-level statuses are PENDING.
- No reviewer identity, review judgment, or release decision was fabricated.

# Workflow state

- BENCH-T05LR: COMPLETE.
- Factor review: READY_FOR_HUMAN_REVIEW.
- Candidate dataset: NOT_CREATED.
- Human review: NOT_STARTED.
- Experiment approval: BLOCKED.
- BENCH-T05M: not registered or started.
- BENCH-T06: NOT_STARTED.
- Paper: SECTION_DRAFTING.
- Section 03: TASK_DRAFTING.
- Manuscript progress: 20.50%, unchanged.

# Real-review sequence

1. Give the reviewer the delivery ZIP and have them complete the blinded
   memory-factor form and counterpart Stage 1 source-factor form.
2. Lock and hash the returned Stage 1 files.
3. Reveal the Stage 2 intervention, singleton, KR-17, and EXEMPTED forms only
   after the lock.
4. Have the same reviewer complete and return all Stage 2 fields.
5. In a later authorized task, validate and import both returns, then compare
   them against the sealed candidate annotations.
6. Put every disagreement into a human-decision queue.
7. Apply changes only under separate authorization.
8. Re-review every modified item before release freeze.

# Citation status

No manuscript prose, claim, or external citation was created. No citation
request is required.

# Remaining human work

TODO-HUMAN-DECISION: assign one real reviewer, preserve the stage lock, collect
all independent evidence-grounded decisions, resolve disagreements in a later
task, and decide whether a revised candidate may be constructed. Human review
has not started.

# REVIEW PACKAGE — COPY THIS ENTIRE SECTION TO CHATGPT

1. BENCH-T05LR status: COMPLETE.
2. Source integrity: all protected sources and T05L planning artifacts retain
   the registered SHA-256 values listed above.
3. Files created: the 13 requested files under `human_review/factor_review/`,
   `CADMR_Bench_v27_Factor_Reviewer.zip`, this task record, and focused packet
   tests; workflow registration and state records were updated through the
   workflow commands.
4. Delivery ZIP: `CADMR_Bench_v27_Factor_Reviewer.zip`; it contains the 11
   reviewer-visible files and no sealed or workflow material.
5. Blinding audit: PASS. Candidate factors/states, confidence, compatibility,
   expected transitions, proposed Stage 2 interventions, and automated PASS
   findings are absent from Stage 1.
6. NOISE coverage: 60/60 queued memories exactly once, with a neutral
   “Memory-factor review” title and independent validity/temporal questions.
7. Counterpart coverage: 24/24 source-factor rows and 24/24 separately staged
   intervention rows.
8. Singleton coverage: 6/6 planned directions exactly once; none is approved as
   gold.
9. KR-17: one dedicated record enforcing evidence-based USABLE/NOISE or symmetric
   SUSPENDED/SUSPENDED plus clarification; no unreasoned asymmetry is allowed.
10. EXEMPTED coverage: 4/4 planned annotations exactly once, each requiring an
    exact visible exception event or clause and scoped evidence.
11. Field state: every substantive reviewer field is blank and packet status is
    PENDING.
12. Fabrication check: no reviewer identity, answer, confidence, decision, or
    approval was fabricated.
13. Validation: focused packet and related workflow tests pass; strict workflow
    validation passes.
14. Gates: factor review READY_FOR_HUMAN_REVIEW; dataset NOT_CREATED; human
    review NOT_STARTED; experiment approval BLOCKED; paper progress 20.50%.
15. Reviewer instructions: complete blinded Stage 1, return it for lock and
    hashing, then complete the separately released Stage 2 forms; do not access
    sealed files or approve the dataset.
16. BENCH-T05M is not registered or started, and BENCH-T06 remains NOT_STARTED.
