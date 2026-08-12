Task: BENCH-T05LR2 — Staged human-review packet separation
Status: COMPLETE
Task type: HUMAN_REVIEW_PREPARATION
Dependency: BENCH-T05LR COMPLETE
Human approval: NOT_REQUIRED for packet preparation
Manuscript progress impact: NONE

# Scope completed

BENCH-T05LR2 separates the existing factor-review delivery into a genuinely
blinded Stage 1 package and a separately withheld Stage 2 package. It adds a
non-mutating Stage 1 return validator, an unpopulated lock template, coordinator
instructions, an internal sealed-material manifest, and package validation
records. It does not conduct human review, alter candidate annotations, construct
cases or a successor dataset, run inference, approve experiments, or modify
manuscript prose.

# Source integrity

All registered protected-source hashes remain unchanged:

- v26: `9320f291b209208b919adc39d84603a78ee5f355428b30f1819a0357335c1108`
- v0: `da1732812bd88575994a7429cfbc0fd4f731e0883608ffbb450f0f3efcc4ac5e`
- v0.1: `965e25eca7f929adf3fc79e2989bdc807e9b2907b4d58735629cedf89ee579cc`
- factor overlay: `3ac1a0f6255b4bed03ba4ae7c10fff46f491f3012947198e026c069f4f554ed9`
- factor audit: `96218d1e6997d2923a291cb620984fe9c3a5fd49649ec08661850e997c055b2a`
- NOISE queue: `6599ccb66a21c3939ec295af78eefe3a839cb2b4160ed5310c476e94477dc44b`
- counterpart transitions: `25b0717e4f9383d01612259eec0b5f67c4507c6cf09d799ef1f2e8e1a10c7a87`
- approved counterpart plan: `e0ac67ec1d798f62d8e092329cce3691465dd29ac40a3243f8ec89647aba4dcb`
- singleton selection: `ca9ad1109f98ffe1212d326871a99eaf5b5e34bed62d125b9be833f87a4d3c9f`
- singleton designs: `02203438a98cd86f0482492c75761416b7ac71b072014cd13f390928c2240e26`
- singleton queue: `0f43d483711ec221ff8091e94b95a3830cda5a20bd501425a70362a8ee88e658`

The nine protected substantive review files also retain their pre-task hashes.
The original combined ZIP is unchanged at
`7176cb0f166d061bc23f4571536f557ea2272b3f85ace10f36ec72a2e833d060`.

# Stage 1 package

Path: `CADMR_Bench_v27_Factor_Reviewer_Stage1.zip`

SHA-256: `e295e032fc0caf60263563fb54b7c186a75846ca41e3b3b45540901a3ebcd7aa`

Exact contents:

1. `reviewer_instructions_stage1.md`
2. `blinded_noise_cases.json`
3. `noise_factor_review.csv`
4. `counterpart_stage1_source_factors.csv`
5. `review_schema.json`
6. `acceptance_policy.md`
7. `stage1_return_instructions.md`

It contains all 60 memory-factor rows and all 24 counterpart source-factor rows.
It contains no Stage 2 form, proposed intervention sheet, sealed annotation, ID
mapping, candidate overlay, expected transition, audit result, or workflow file.

# Stage 2 package

Path: `CADMR_Bench_v27_Factor_Reviewer_Stage2.zip`

SHA-256: `675bd2a6d595d731a6beb4a0b5ccc53473a0c22e62f901fd9f8908245ee0260c`

Exact contents:

1. `reviewer_instructions_stage2.md`
2. `counterpart_stage2_transition_review.csv`
3. `suspended_singleton_review.csv`
4. `kr17_special_review.csv`
5. `exempted_review.csv`
6. `review_schema.json`
7. `acceptance_policy.md`
8. `stage2_return_instructions.md`

It contains 24 transition rows, six singleton rows, one KR-17 row, and four
EXEMPTED rows. It contains no Stage 1 response form, sealed annotation, ID
mapping, automated compatibility result, candidate PASS decision, adjudication
outcome, or reviewer answer.

# Locking protocol

`validate_stage1_return.py` non-mutatively checks exact columns and IDs, 60/24
row coverage, duplicates, unknown IDs, required completion, allowed enums,
counterpart JSON structure, and forbidden candidate-gold fields.
`stage1_lock_record_template.yaml` contains no reviewer identity, packet hash,
return hash, timestamp, or completed lock. The human operator must archive the
original return, calculate hashes, run validation, inspect the return, and only
then set `locked: true`. Stage 1 cannot be altered after Stage 2 disclosure.

# Combined ZIP

`CADMR_Bench_v27_Factor_Reviewer.zip` was retained unchanged and marked
`DEPRECATED_FOR_REVIEW_DISTRIBUTION` in internal records because it contains
both stages and does not enforce staged blinding. It must not be distributed.

# Workflow state

- BENCH-T05LR2: COMPLETE.
- Factor review: READY_FOR_STAGE1_HUMAN_REVIEW.
- Candidate dataset: NOT_CREATED.
- Human review: NOT_STARTED.
- Experiment approval: BLOCKED.
- BENCH-T05M: not registered or started.
- BENCH-T06: NOT_STARTED.
- Paper: SECTION_DRAFTING.
- Manuscript progress: 20.50%, unchanged.

# Validation

- Stage-package separation, counts, blank fields, sealed exclusions, source
  hashes, original-ZIP preservation, lock-template state, validator acceptance,
  validator rejection, and workflow-gate tests: PASS.
- Relevant tests: 36 passed.
- Strict writing-workflow validation: 0 errors, 0 warnings.

# Citation status

No manuscript prose, claim, or citation changed. No citation request is required.

# REVIEW PACKAGE — COPY THIS ENTIRE SECTION TO CHATGPT

1. BENCH-T05LR2 status: COMPLETE.
2. Source integrity: all registered source, planning, substantive-review, and
   combined-ZIP hashes remain unchanged.
3. Stage 1 ZIP: `CADMR_Bench_v27_Factor_Reviewer_Stage1.zip`; exact seven-file
   contents are listed above.
4. Stage 2 ZIP: `CADMR_Bench_v27_Factor_Reviewer_Stage2.zip`; exact eight-file
   contents are listed above.
5. Stage 1 blinding: PASS; it contains only contexts, 60 memory rows, 24 source
   factor rows, shared schema/policy, and Stage 1 instructions.
6. Stage 2 exposure: PASS; proposed interventions and design-review forms are
   isolated and explicitly withheld until a validated human lock exists.
7. Sealed exclusion: PASS for both ZIPs; sealed annotations, mappings, overlays,
   automated results, comparison utilities, and adjudication materials are absent.
8. Locking utilities: `validate_stage1_return.py`,
   `stage1_locking_instructions.md`, and an unpopulated
   `stage1_lock_record_template.yaml` are ready for a real return.
9. Combined ZIP: retained unchanged but `DEPRECATED_FOR_REVIEW_DISTRIBUTION`.
10. Validation: 36 relevant tests passed; strict validation passed with zero
    errors and zero warnings.
11. Human fields: all substantive response fields remain blank; the lock template
    remains PENDING and unlocked.
12. Fabrication: no reviewer identity, review decision, return hash, timestamp,
    completed lock, or human approval was fabricated.
13. Gates: factor review READY_FOR_STAGE1_HUMAN_REVIEW; dataset NOT_CREATED;
    human review NOT_STARTED; experiments BLOCKED; progress 20.50%; T05M absent;
    T06 NOT_STARTED.
14. Exact next action: distribute only
    `CADMR_Bench_v27_Factor_Reviewer_Stage1.zip` to the assigned real reviewer.
