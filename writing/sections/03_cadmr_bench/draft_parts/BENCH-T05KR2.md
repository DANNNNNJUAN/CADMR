Task: BENCH-T05KR2 — Counterpart decisions and intervention repair
Status: COMPLETE
Task type: HUMAN_DECISION_RECORDING
Dependency: BENCH-T05KR COMPLETE
Gating: no
Auto-recommend: false

# Scope Completed

This planning task records the repository owner's exact decisions for all 24 BENCH-T05KR rows, specifies eleven approved minor revisions, provides two non-implemented redesign alternatives for each of four intervention repairs, ranks three frozen-representative replacement cores for each of four replacement decisions, revises SUSPENDED policy, rebalances coverage, and creates a 24-row freeze-ready plan. It creates no counterpart case, migrated annotation, probe, rubric, result, or manuscript prose.

# Protected Inputs

- v26 SHA-256: `9320f291b209208b919adc39d84603a78ee5f355428b30f1819a0357335c1108`.
- 120-representative manifest SHA-256: `816ae964acc419bd38e66c5c520d2f295506cc5272e2ad16fa758b160c28977c`.
- Authoritative 24-core selection SHA-256: `7aeb42477a0fe50b8b1cb38dc1300ca46d671139ebafc5fd402fbd0de2d99ebd`.
- BENCH-T05KR decision table SHA-256: `98b8cb877537eac61b8fc033af0ab2b7bb5ba1d188be37ce3c98c9ae3985112b`.
- All protected inputs remain unchanged.

# Owner Decisions

- APPROVE_AS_PROPOSED: KR-15, KR-16, KR-20, KR-21, KR-24.
- APPROVE_WITH_MINOR_REVISION: KR-01, KR-02, KR-03, KR-09, KR-10, KR-12, KR-13, KR-14, KR-17, KR-22, KR-23.
- REVISE_INTERVENTION: KR-04, KR-05, KR-11, KR-18.
- SELECT_DIFFERENT_CORE: KR-06, KR-07, KR-08, KR-19.

Owner decisions are stored separately from generated `implementation_rationale`; no first-person human rationale was fabricated.

# Plan Status

- `READY_AS_PROPOSED`: 5.
- `READY_WITH_MINOR_REVISION`: 11.
- `REVISED_INTERVENTION_PENDING_APPROVAL`: 4.
- `REPLACEMENT_CORE_PENDING_APPROVAL`: 4.
- Freeze-ready plan rows: 24, four per category.
- Overall plan: `FREEZE_READY_PENDING_HUMAN_CONFIRMATION_AND_COVERAGE_GATE`.
- SUSPENDED: 11 owner-approved/approved-with-minor; 12 achievable if the recommended KR-04 redesign is approved; minimum 18 and preferred 24 are not met.

# Protected State

- Authoritative counterpart selection manifest: unchanged.
- Benchmark datasets, schema, builders, evaluators, and scorers: unchanged.
- BENCH-T05L: not registered or started.
- BENCH-T06: NOT_STARTED.
- Manuscript prose and progress: unchanged.

CITATION REQUESTS — SEND TO CHATGPT

None. This task records repository-owner benchmark-planning decisions and repository-grounded technical audits.

REVIEW PACKAGE — COPY THIS ENTIRE SECTION TO CHATGPT

Task ID: BENCH-T05KR2. Changed files: task/workflow registration state plus the nine requested planning outputs and this task record. Evidence: protected v26, representative and selection manifests, schema, semantic-core inventories, and BENCH-T05J/K/KR records. TODO-HUMAN-DECISION: four redesign choices, four replacement-core choices, SUSPENDED threshold repair, and separate BENCH-T05L authorization. Workflow target: task COMPLETE; Section 03 and paper progress unchanged; BENCH-T05L unstarted; BENCH-T06 NOT_STARTED. Next action: explicit human review of the eight pending row plans and the six-annotation SUSPENDED threshold shortfall.
