# Reference-Structure Review

Status: internal writing evidence; not manuscript prose.

The six supplied papers were used as organizational references, not as sources
for unverified CADMR claims or copied wording. Their common high-quality pattern
is to keep the main method section conceptually narrow and move prompts,
implementation details, extended taxonomies, and procedural checks to an
appendix.

## Structural Patterns Retained

| Reference | Main-text organization observed | CADMR adaptation |
|---|---|---|
| `2605.06527v1` | Problem notation, conflict mechanism, taxonomy, benchmark construction, then evaluation | Define memory usability first, introduce the six phenomena second, and place construction before metrics. |
| `2605.06716v1 (1)` | Taxonomy and conceptual drivers precede detailed mechanisms | Explain why retrieval is insufficient before presenting the benchmark pipeline. |
| `2601.01885v3` | Problem formulation, system interface, learning procedure, reward, then experiments | Separate the benchmark contract from the evaluated model and from empirical results. |
| `2505.16067v2` | Decomposes memory operations and states before experimental comparisons | Keep memory state, behavioral policy, and action envelope as distinct objects. |
| `2504.19413v1` | Compact architecture in the main paper; prompts and operational details in appendices | Keep only the semantic-first construction architecture in Section 3 and move exact production controls to Appendix B. |
| `2503.08026v2` | Separates complementary memory stages, then evaluates each through ablations | Present treatment, premise resistance, and execution as separate probes, with evaluation details in Appendix E. |

## Resulting Section Architecture

The revision uses four main subsections:

1. **Task definition:** visible inputs, per-memory usability, policy mapping,
   and the action envelope.
2. **Phenomena and probes:** the six categories and three probe families.
3. **Hybrid construction:** deterministic semantics, long-history planning,
   LLM surface realization, counterpart control, and quality gates.
4. **Evaluation and candidate profile:** EES, CEC, diagnostics, candidate
   composition, and explicit non-authoritative status.

Appendix B holds schema and production details. Appendix E holds structured
judging, evidence reconciliation, metric formulas, repeat/adjudication rules,
and complete candidate statistics. This avoids the previous mismatch in which
Section 3 described a locked Core-to-Long projection while the V29 successor
was actually created from a deterministic scenario contract followed by long
history planning and bounded LLM surface realization.

## Deliberately Excluded

- No result table is imported into Section 3.
- No diagnostic ablation is presented as a formal paper result.
- No claim of human approval or release readiness is made.
- No V29 construction artifact is described as a locked benchmark release.
- No evaluation protocol is described as frozen while v1.2 remains a candidate.
