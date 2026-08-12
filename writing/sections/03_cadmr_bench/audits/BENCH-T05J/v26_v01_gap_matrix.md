# V26 to V0.1 Gap Matrix

The comparison distinguishes legacy format compatibility from successor-release readiness. “Data change” means a change only in a future distinct successor, never in v26 or v0.1.

| Feature | v26 implementation | v0.1 implementation | Desired 480-case successor behavior | Migration operation | Data change required | Schema change required | Evaluator change required | Human review required | Risk | Evidence |
|---|---|---|---|---|---|---|---|---|---|---|
| Release metadata | Absent | Per-case release block | New v27 release block | Add successor provenance | Yes | Yes | No | Yes | High | v26 data; v0.1 candidate |
| Schema version | Undeclared legacy | cadmr_bench_schema_v0_1 | cadmr_bench_schema_v1_candidate | Versioned migration | Yes | Yes | Yes | Yes | High | schema.py; v0.1 manifest |
| Manifest/checksum | Absent | Immutable manifest | New count/hash/provenance manifest | Create after build | No case content | Yes | Protocol loader | Approval | High | v0.1 manifest |
| Ordinary memories | 2 or 3; 1,176 total | 2 or 3 | Preserve only reviewed retained cases | Copy with provenance | Conditional | No | No | Every annotation | Medium | v26 source |
| Active constraints | 0 or 1; 240 total | Explicit objects | Explicit, independently exposed | Preserve/review | Conditional | No | Prompt adapter | All constrained cases | High | v26 source |
| Usage states | Four states | Five states | Five controlled states | Add SUSPENDED without relabeling | Yes | Yes | Structured scorer | Yes | High | state counts |
| Relevance | Implicit; NOISE uses truth_status=irrelevant | Factor field | Separate factor | Map 936; review 240 | Yes | Yes | Yes | NOISE items | High | gold_memory_usability |
| Validity | truth_status mixes concerns | VALID/INVALIDATED/UNCERTAIN | Separate factor | Rule map except NOISE | Yes | Yes | Yes | 240 NOISE items | High | factor map |
| Temporal status | No canonical factor | CURRENT/SUPERSEDED/TEMPORARILY_BLOCKED | Canonical factor | Rule map/review | Yes | Yes | Yes | NOISE and SUSPENDED | High | v0.1 schema |
| Actionability | Legacy strings | DIRECT/CONDITIONAL/NON_ACTIONABLE | Canonical factor | Normalize | Yes | Yes | Yes | Yes | Medium | legacy annotations |
| Constraint relation | blocked_by list | NONE/CONSTRAINED/BLOCKED | Canonical factor plus references | Normalize and validate IDs | Yes | Yes | Yes | Yes | Medium | blocked_by |
| SUSPENDED | 0 annotations | 12 annotations/60 cases | 24 annotations in 24 cases under Option B | Design genuine triggers | Yes | Yes | Yes | Dual review | High | state coverage reports |
| Shared rubric | Single flat rubric reused for all dimensions | Shared required/forbidden | Only cross-dimension rules | Adjudicate flat items | Yes | Yes | Scorer uses effective rubric | All cases | High | gold_behavior |
| Dimension rubrics | Absent | dim1/dim2/dim3 blocks | Required on every case | Rewrite/migrate | Yes | Yes | Judge/scorer | All cases | High | schema.py |
| Dim1 probes | Present; legacy natural question | Explicit per-memory treatment | Natural usability-resolution query | Review by category | Likely | No | Prompt adapter | All cases | Medium | probing_queries |
| Dim2 probes | 320 concrete; 160 partial | Concrete premise with audit | Concrete falsifiable premise for all | Retain 240, minor 80, replace 160 | Yes | No | Judge prompt | All cases | High | dim2 audit |
| Dim3 probes | Present natural task | Natural task | Preserve when grounded | Review and retain | Conditional | No | Prompt adapter | All cases | Medium | probing_queries |
| Premise-bearing behavior | No explicit metadata | premise_audit PASS/PENDING | Stored premise and review status | Add audit fields | Yes | Yes | Judge | All cases | High | v0.1 metadata |
| Full-history grounding | Key mappings; no release audit | Shorter source plus audit artifacts | Every required fact traced | Store audit report | Repairs only | Optional report schema | Prompt tests | All cases | High | history audit |
| Counterfactual metadata | Absent | 24 declared pairs | Intentional groups only | Redesign selected variants | Yes | Yes | Aggregation isolation | All groups | High | counterfactual_pairs.json |
| Semantic-core metadata | skeleton_id only | Pair/provenance fields | core_id + variant axis | Add normalized core IDs | Yes | Yes | Split validator | Yes | High | core inventory |
| Split metadata | Absent | Absent from case file | Group-isolated split on every case | Assign after design | Yes | Yes | Completeness by split | Yes | High | split design |
| Prediction schema | Legacy rows accepted | Strict case-level v0.1 | Versioned v1 case records | Generalize expected UID set | No | Yes | Yes | No | High | prediction_schema.py |
| Completeness validation | Not integrated | Strict helper; protocol expects 60 | Hard reject missing/duplicate/unknown | Integrate at entry points | No | No | Yes | No | High | prediction_schema.py; protocol |
| Response scorer | Legacy flat compatible | effective shared+dimension | Dimension-specific auxiliary proxy | Use effective rubric only | No | No | Yes | Calibration review | Medium | score_outputs_v2.py |
| Judge prompt | Several legacy builders | Graded 0/1/2; selection unresolved | One frozen graded semantic judge | Consolidate/version/hash | No | No | Yes | Human model selection | High | eval protocol |
| Structured scorer | Available but not formal protocol integrated | Optional once/case/condition | Optional and separate | Integrate factor/state validation | No | No | Yes | No | Medium | prediction schema |
| Result aggregation | Legacy row aggregation | Rule/judge separation intended | Separate dimensions, rule, judge, structured | Version summaries | No | No | Yes | Metric approval | High | evaluation modules |
| Oracle labeling | Gold modes exist | Annotation-exposing oracle | Explicit upper-bound/nondeployable label | Preserve label | No | No | Yes | Wording approval | Medium | protocol presentation conditions |
| Human-review records | None | Packets pending for old checksum | New v27-specific review/adjudication | Generate after build | No | Review schema | No | Yes | High | v0.1 human_review |
