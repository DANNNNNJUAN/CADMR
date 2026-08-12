Task: BENCH-T05KR — Counterpart intervention human-decision package
Status: COMPLETE
Task type: HUMAN_DECISION_PREPARATION
Dependency: BENCH-T05K COMPLETE
Gating: no
Auto-recommend: false

# Scope

This task reconstructs and audits the 24 intervention proposals selected by BENCH-T05K. It creates a human-decision table and coverage audits only. It does not create or annotate a successor case, migrate factors or rubrics, alter the selection manifest, or authorize construction, experiments, results, or manuscript claims.

# Verified Inputs

- 24 selected cores, exactly four per category.
- All 24 source UIDs occur in the frozen 120-representative manifest.
- Frozen v26 source SHA-256: `9320f291b209208b919adc39d84603a78ee5f355428b30f1819a0357335c1108`.
- Counterpart selection manifest SHA-256: `7aeb42477a0fe50b8b1cb38dc1300ca46d671139ebafc5fd402fbd0de2d99ebd`.
- Each row records the source scenario, memories, legacy factors and treatments, proposed intervention, derived candidate factors/treatments, dimension-level contrast, and one-variable audit.

# Decision Summary

- APPROVE_AS_PROPOSED: 5.
- APPROVE_WITH_MINOR_REVISION: 11.
- REVISE_INTERVENTION: 4.
- SELECT_DIFFERENT_CORE: 4.

All `Human decision` and `Human rationale` fields remain blank. Recommendations are engineering/scientific audit advice, not approval.

# Key Findings

- The 24-row and four-per-category selection requirements pass.
- Sixteen cores are retainable under the current audit, eleven after minor specification changes.
- Four interventions require substantive redesign and four should use different semantic cores.
- Eleven of 18 planned SUSPENDED rows are currently retainable with at most minor revision.
- The constrained-memory SUSPENDED allocation is not defensible as written because the proposed blockers often leave the requested drafting/preparation action available or move the case outside the category.
- The target SUSPENDED count and any multi-memory allocation remain pending human approval and later authorized construction.

# Outputs

- `counterpart_human_decision_table.csv`: authoritative 24-row decision form.
- `counterpart_human_decision_table.md`: complete human-readable rendering.
- `intervention_coverage_summary.md`: global recommendation, transition, and SUSPENDED coverage.
- `suspended_intervention_audit.md`: SUSPENDED admissibility test and outcome.
- `category_coverage_audit.md`: category and domain diagnostics.
- `human_approval_instructions.md`: controlled human-decision procedure.

# Protected State

- Source datasets and selection manifest: unchanged.
- Successor cases and SUSPENDED annotations: not created.
- Factor/rubric migration: not performed.
- BENCH-T05L: not registered or started.
- BENCH-T06: NOT_STARTED.
- Paper and Section 03 manuscript progress: unchanged because this task is non-gating.

CITATION REQUESTS — SEND TO CHATGPT

None. This package audits repository-grounded benchmark planning and makes no literature claim.

REVIEW PACKAGE — COPY THIS ENTIRE SECTION TO CHATGPT

Task ID: BENCH-T05KR. Complete table: `CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/counterpart_planning/counterpart_human_decision_table.md`. Source evidence: frozen v26 dataset, 120-representative manifest, T05K selection manifest, successor schema, BENCH-T05J/K records. TODO-HUMAN-DECISION: all 24 row decisions and rationales; redesigned/replacement interventions; final SUSPENDED allocation; later construction authorization. Workflow target: task COMPLETE, Section 03 unchanged, paper progress unchanged, BENCH-T05L not started, BENCH-T06 NOT_STARTED. Next action: the human researcher completes every decision and rationale field; no construction task starts automatically.
