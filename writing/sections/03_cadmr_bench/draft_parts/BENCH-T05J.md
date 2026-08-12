Task: BENCH-T05J — 480-case source reconciliation and successor specification
Status: COMPLETE
Task type: BENCHMARK_REMEDIATION_PLANNING
Human approval required: no
Source: `CADMR-Bench/data/cadmr_bench_v26_hard_80each_60session_humanized.json`
Source SHA-256: `9320f291b209208b919adc39d84603a78ee5f355428b30f1819a0357335c1108`
Source status: SOURCE_SELECTED_NOT_APPROVED
Planned successor: `cadmr_bench_v27_480_candidate` / `cadmr_bench_schema_v1_candidate`
Planned successor status: NOT_CREATED

# Scope Completed

This task verifies the owner-selected immutable source and specifies release authority, schema/rubric/factor migration, SUSPENDED coverage, semantic-core policy, intentional counterfactuals, split construction, full-history evidence, evaluator protocol, human review, workflow realignment, release gates, future tasks, and risks. It does not create or approve a successor dataset.

# Key Decisions Proposed

- V26 integrity: PASS at 480 unique cases and the exact owner-designated hash/size.
- Semantic structure: 120 exact normalized cores x four surface/history variants; no current genuine counterfactual group.
- Recommended size: Option B, 144 cases (120 representatives + 24 rebuilt counterfactual counterparts), subject to human approval.
- Dim2: 320 concrete misleading premises and 160 partial premises; retain 240, minor rewrite 80, replace 160.
- Factor migration: 936 fully automatic after validation; 240 NOISE annotations require validity/temporal review.
- SUSPENDED: proposed 24 annotations in 24 cases, four per category, through genuine temporary-blocker counterparts.
- Grounding: automated audit classifies 480/480 FULLY_GROUNDED; human semantic confirmation remains mandatory.
- Split: 48 development / 48 validation / 48 hidden test under Option B, with atomic core/skeleton/counterfactual isolation.
- Human review: Option B, one full review plus independent risk-focused second review.

# Outputs

The complete specification is in `writing/sections/03_cadmr_bench/audits/BENCH-T05J/`:

1. `version_role_registry.md`
2. `v26_v01_gap_matrix.md`
3. `semantic_core_inventory.md`
4. `semantic_core_disposition.md`
5. `size_policy_options.md`
6. `rubric_migration_plan.md`
7. `dim2_premise_audit.md`
8. `factor_migration_plan.md`
9. `suspended_coverage_plan.md`
10. `counterfactual_group_plan.md`
11. `split_design.md`
12. `full_history_grounding_audit.md`
13. `evaluator_reconciliation_plan.md`
14. `human_review_options.md`
15. `workflow_realignment_plan.md`
16. `successor_acceptance_criteria.md`
17. `implementation_task_plan.md`
18. `risk_register.md`

# Open Human Decisions

1. Approve Option B and the provisional 144-case target, or select A/C.
2. Approve the 24-case SUSPENDED target and trigger distribution.
3. Approve which 24 cores receive counterfactual counterparts.
4. Approve split option and public/hidden access policy.
5. Approve human-review Option B and its exact risk strata/sample size.
6. Approve rubric migration rules and NOISE validity/temporal alternatives.
7. Approve judge provider/model/revision and primary evaluation protocol later.
8. Approve the final corrected candidate release only after build, audits, review, and adjudication.

CITATION REQUESTS — SEND TO CHATGPT

None. This is a repository-grounded benchmark planning task and introduces no literature claim.

REVIEW PACKAGE — COPY THIS ENTIRE SECTION TO CHATGPT

Task ID: BENCH-T05J
Changed planning outputs: this task record and the 18 files listed above.
Claims used: repository facts only; no manuscript claim was added or approved.
Evidence sources: v26 source and reports; v0/v0.1 release, schema, protocol, evaluator, audit, and review artifacts; v18 directfix/report lineage; BENCH-T01–T05, T05G, T05I, T05H; canonical-release discovery audit.
Citation status: not applicable; no citation metadata changed.
TODO markers: planned v27 remains NOT_CREATED; v26 remains SOURCE_SELECTED_NOT_APPROVED; human decisions above remain pending.
Workflow target: BENCH-T05J COMPLETE; Section 03 TASK_DRAFTING; paper SECTION_DRAFTING; progress unchanged; BENCH-T06 NOT_STARTED; experiments BLOCKED.
Validation: strict workflow validation passed with 0 errors and 0 warnings; 31 relevant workflow, progress, skill, and v0.1 schema tests passed.
Next recommended task: human approval of the size/SUSPENDED/review design, followed by BENCH-T05K only if separately registered and authorized. BENCH-T05K was not registered or started.
