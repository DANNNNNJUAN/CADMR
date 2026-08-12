# Evaluator Reconciliation Plan

Legacy tools demonstrate parse compatibility, not protocol readiness. The v0.1 protocol is count/checksum locked to 60 cases, and strict prediction validation is not consistently integrated into scoring entry points.

| Component | V26/legacy | V0.1 | Successor requirement | Required future change |
|---|---|---|---|---|
| Dataset adapter | Reads legacy flat v26 | Reads v0.1 | Read v1 candidate and reject wrong release/hash | New versioned adapter and tests |
| Prediction record | Legacy per-probe rows | Case-level record | One UID/condition with exactly dim1/dim2/dim3 | Generalize schema version and adapters |
| Completeness | Not enforced at scoring entry | Strict helper; count fixed at 60 in protocol | Reject missing, duplicate, unknown, extra, or wrong-split UIDs | Integrate before every scorer/judge |
| Structured judgments | Repeated/heterogeneous | Optional once per case/condition | Optional once, factor/state schema validated | Version structured schema/scorer |
| Rubric selection | Flat rubric reused | Shared + current dimension | Shared + current dimension only | Use effective rubric in all judge/sample builders |
| Rule scorer | Legacy compatible | Deterministic proxy | Auxiliary only; never merged with judge score | Calibrate and label limitations |
| Semantic judge | Multiple legacy paths | Graded judge unresolved | Primary semantic evaluator after immutable config freeze | Consolidate prompt, hash, provider/model/revision |
| Aggregation | Legacy row summaries | Partially separated | Dimension, state, category, split, rule, judge, structured outputs separate | New versioned aggregator |
| Oracle | Gold modes available | gold_behavior_oracle | Annotation-exposing upper bound, nondeployable | Explicit labels and exclusion from deployable comparisons |
| Judgment-to-action scalar | Various diagnostics | Not mandatory | No invented mandatory scalar | Report approved dimensions separately |

Formal evaluation remains blocked until the candidate checksum, split inventory, judge provider/model/immutable revision/API version, prompt hash, scoring versions, failure policy, and aggregation schema are frozen and human-approved.
