# Successor Acceptance Criteria

| Gate | Class | Exact acceptance criterion |
|---|---|---|
| Approved case-count/category policy | BUILD_BLOCKING | Human-selected size; every category represented and policy recorded |
| Schema + per-case release metadata | BUILD_BLOCKING | All cases validate under cadmr_bench_schema_v1_candidate |
| Manifest/provenance/checksum | FINAL_RELEASE_BLOCKING | New immutable hash, byte size, counts, source hash, build configuration |
| Exactly three probes | BUILD_BLOCKING | dim1/dim2/dim3 present and nonempty on every case |
| Concrete misleading Dim2 premise | BUILD_BLOCKING | 480/selected-size case audit PASS and human confirmation complete |
| Dimension-specific rubrics | BUILD_BLOCKING | shared + dim1/dim2/dim3 valid and aligned |
| Full-history grounding | EXPERIMENT_BLOCKING | Every required fact traced to history/query/exposed constraint; no unresolved UNGROUNDED |
| Factor/state consistency | BUILD_BLOCKING | Five factors complete; deterministic derivation matches state |
| SUSPENDED support | FINAL_RELEASE_BLOCKING | Human-approved target met without artificial relabeling |
| Semantic-core diversity | FINAL_RELEASE_BLOCKING | No surface-only case counted as a distinct evaluation axis |
| Counterfactual metadata | BUILD_BLOCKING | Every group has one decisive change and expected treatment change |
| Split isolation | EXPERIMENT_BLOCKING | No core/skeleton/counterfactual group crosses splits |
| Exact duplicates | BUILD_BLOCKING | No unintended exact semantic duplicates |
| Near duplicates | FINAL_RELEASE_BLOCKING | Threshold/report/human dispositions complete |
| Template diversity | FINAL_RELEASE_BLOCKING | Prompt-family and wording concentration within approved limits |
| Leakage | EXPERIMENT_BLOCKING | No direct labels, hidden gold, IDs, or unearned premise cues in model-visible fields |
| Prediction completeness | EXPERIMENT_BLOCKING | Hard rejection tested for missing/duplicate/unknown/wrong-condition rows |
| Evaluator compatibility | EXPERIMENT_BLOCKING | All conditions produce exactly three responses; rubric selection tested |
| Rule/judge separation | EXPERIMENT_BLOCKING | Separate outputs; rule proxy explicitly auxiliary |
| Human review | FINAL_RELEASE_BLOCKING | Approved protocol completed for all required units |
| Adjudication | FINAL_RELEASE_BLOCKING | All blocking disagreements resolved and recorded |
| Judge configuration | EXPERIMENT_BLOCKING | Provider/model/revision/API/prompt hash/failure policy immutable |
| Release record | FINAL_RELEASE_BLOCKING | Owner approval recorded; v26 remains unchanged |
| Residual naturalness limitations | DOCUMENTED_LIMITATION_ALLOWED | Nonblocking residuals explicitly quantified after passing minimum gate |
