# Section 3 Modeling, Metrics, and Appendix Revision — Human Review

Task: `PAPER-SECTION03-MODELING-METRICS-APPENDIX-REVISION-R1`

Status: `CANDIDATE_READY_FOR_HUMAN_REVIEW`

This package revises only Section 3.1-3.4 and proposed Appendices B/E. Section 3.5 is intentionally absent and must not be drafted until the repository owner supplies the completed Long-480 release evidence.

## Files to review

1. Section 3 candidate: `writing/sections/03_cadmr_bench/modeling_metrics_revision_r1/section03_revision.md`
2. Appendix candidate: `writing/sections/10_appendix/modeling_metrics_revision_r1/appendix_b_e_revision.md`
3. Structured revision summary: `writing/sections/03_cadmr_bench/modeling_metrics_revision_r1/structured_diff.md`
4. Evidence ledger: `writing/sections/03_cadmr_bench/modeling_metrics_revision_r1/evidence_ledger.jsonl`
5. Decision queue: `writing/sections/03_cadmr_bench/modeling_metrics_revision_r1/human_review/human_review_queue.jsonl`

## Eight independent decisions

| Review ID | Scope | Required decision |
|---|---|---|
| `S03-MMR-01` | Model-visible input, evaluator annotations, and response function | `ACCEPT_REVISION`, `CORRECT_REVISION`, or `REJECT_REVISION` |
| `S03-MMR-02` | Factors, states, policies, and action envelope | same |
| `S03-MMR-03` | Compressed Section 3.2 | same |
| `S03-MMR-04` | Probe and counterpart formalization | same |
| `S03-MMR-05` | Metrics and aggregation | same |
| `APP-B-MMR-01` | Field crosswalk and gallery worked example | same |
| `APP-E-MMR-01` | Structured judge interface and metric details | same |
| `APP-E-MMR-02` | Counterpart example, diagnostics, and deferred evidence | same |

`CORRECT_REVISION` must provide an exact field path, old value, final value, reason, and dependent fields. Approval of the worked case must also decide whether it may be designated as a public demonstration item before final paper approval.

## Protected boundaries

- The current authoritative Section 3 and Appendix files remain unchanged.
- This package does not approve, merge, or export its candidates.
- It does not authorize Section 3.5, Long-480 construction, evaluator implementation, experiments, results, Section 4, or Overleaf work.
