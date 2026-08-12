# Structured Revision Diff

Status: human review pending. This file describes scientific changes; it does
not modify the approved Section 3 or Appendix.

| Area | Approved text | V29 successor candidate | Review significance |
|---|---|---|---|
| Benchmark authority | Describes a locked Core-to-Long projection and locked Long-30 | Describes the non-authoritative V29 hybrid pilot | Major: release identity and authority change |
| Construction source | Locked Core record precedes Long projection | Deterministic scenario contract precedes long-history planning | Major: corrects the actual V29 provenance |
| Language-model role | Grounded dialogue realization is described generically | LLM rewrites only recurring-thread dialogue surfaces and never controls labels | Major: makes label isolation explicit |
| Long-history design | Distance, distractors, and local conversation | 60 sessions, eight recurring threads, 59/60 shared pair positions | Major: characterizes V29's difficulty mechanism |
| Counterpart composition | Six pairs and 18 unpaired cases in old Long-30 | 12 pairs and six intrinsically unpaired cases | Major: changes CEC sample structure |
| Memory assignments | 79 assignments in old Long-30 | 95 assignments in V29 | Major: changes evaluation units |
| EES | v1.1 case-level product over three probes | v1.2 exact per-probe pass averaged across probes | Major protocol-version change |
| CEC | v1.1 all-gate binary pair conjunction | v1.2 geometric mean of task, causal-change, and invariant axes | Major protocol-version change |
| Judge | v1.1 structured judgment specification | Shared policy judge, evidence reconciliation, satisfiability audit, repeat and adjudication | Major: evaluation implementation requirements |
| Reporting | Locked release composition and deferred validation | Candidate profile plus explicit promotion blockers | Major: prevents candidate claims from appearing final |

## Preserved Scientific Content

- The benchmark still evaluates memory usability rather than retrieval alone.
- The five usage states and five observable policies remain unchanged.
- The three probe families remain Treatment, Premise, and Execution.
- Required and forbidden behaviors remain surface-independent criteria.
- Evidence integrity, bounded utility, overreach, abdication, and per-memory
  policy assignment remain separately reported.
- Evaluated systems are not required to output CADMR-internal labels.

## Files Intentionally Unchanged

- `writing/sections/03_cadmr_bench/final.md`
- `writing/sections/03_cadmr_bench/merged_draft.md`
- `writing/sections/10_appendix/final.md`
- `writing/sections/10_appendix/merged_draft.md`
- all benchmark candidates, evaluators, model outputs, and result files
- Section 4 and the paper bibliography

## Human Decisions Required Before Adoption

1. Whether V29 should replace locked Long-30 as the benchmark described in the
   paper.
2. Whether the candidate statistics may enter the manuscript before V29 human
   review and release promotion.
3. Whether the phrase "at least 60 sessions" or the current materialization
   "exactly 60 sessions" should define the future large release.
4. Whether the complete evaluation implementation belongs in Appendix E or an
   external reproducibility supplement.

## Owner Decision Recorded

The repository owner selected the CADMR-AE-v1.2-candidate formulas used by the
valid `_v14` ablation evaluation as the paper definitions of EES and CEC. The
paper must not retain separately named strict or behavioral EES/CEC variants or
explain a relationship among such variants. Probe and pair components remain
available only under their own diagnostic names.
