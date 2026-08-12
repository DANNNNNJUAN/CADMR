# BENCH-T05 Release Audit Record

- Date: 2026-07-30
- Task: BENCH-T05 — CADMR-Bench quality control and leakage checks
- Task outcome: COMPLETE after validation
- Release decision: BLOCKED FOR FORMAL EXPERIMENTS
- Canonical artifact: `CADMR-Bench/data/cadmr_medium_final.json`
- SHA-256: `da1732812bd88575994a7429cfbc0fd4f731e0883608ffbb450f0f3efcc4ac5e`
- Structural decision: PASS; checksum, core counts, schema, references, IDs, probes, required values, and session ordering match expectations.
- Blocking finding 1: 24 high-similarity same-skeleton pairs cover 48 cases.
- Blocking finding 2: no dim2 probe states a concrete misleading premise.
- Blocking finding 3: all shared rubrics contain action-specific requirements not uniformly applicable to dim1/dim2.
- Blocking finding 4: all ten topic_reentry full histories omit task-specific details retained in gold memory/rubric content.
- Additional issue: category-specific probe templates reveal expected reasoning form in every case.
- Human-review status: 60-case checklist created; all reviewer fields remain PENDING.
- Section state: TASK_DRAFTING; unmerged; human approval PENDING.
- Scientific code, benchmark data, builders, schemas, evaluators, raw results, and bibliography metadata were not modified.
