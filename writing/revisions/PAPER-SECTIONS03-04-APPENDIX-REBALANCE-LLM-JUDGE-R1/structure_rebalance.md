# Main-Text and Appendix Rebalance

Status: internal writing recommendation; human adoption pending.

## Reference Pattern

The supplied memory papers consistently keep the conceptual contribution in the
main paper and place reproducibility detail in appendices. STALE presents its
problem, taxonomy, construction summary, evaluation protocol, and experiments
in the main text, while extended judge validation, diagnostic cases, and full
CUPMEM design details appear in later appendices. Agentic-memory work similarly
keeps the learning interface and principal objective in the method section and
uses appendices for implementation and training details. RMM places dataset
description, case studies, and complete prompts in appendices. The proposed
CADMR organization follows that pattern without copying wording or scientific
claims from those papers.

## Material Kept in the Main Text

### Section 3

- benchmark task and released-view boundary;
- five usage states and behavioral policies;
- action-envelope definition;
- six phenomena and three probes;
- counterpart intervention definition;
- three-stage semantic-first construction;
- EES and CEC definitions; and
- a compact candidate profile and release-status qualification.

### Section 4

- dual-store motivation;
- factor tuple and deterministic derivation architecture;
- high-recall retrieval principle;
- compact five-state rule table;
- state-conditioned generation policy;
- one-bounded-revision verifier; and
- concise ablation definitions.

## Material Moved or Kept in Appendices

### Appendix B: benchmark construction

- exact session, thread, message, token, and state counts;
- detailed counterpart construction contract;
- naturalizer visibility restrictions;
- complete deterministic gate list; and
- source paths, hashes, and provisional-release provenance.

### New Appendix C: data model and retrieval

- complete ordinary-memory and active-constraint tuples;
- field definitions and write routing;
- query resolution and constraint-scope backtracking; and
- `blocked_by`, `replaced_by`, and use-boundary links.

### New Appendix D: factorization and compatibility

- complete attribute enumerations;
- logical-conflict list and normalization behavior;
- residual conservative fallbacks;
- parsing diagnostics and field-level fallback;
- legacy five-state compatibility mapping;
- detailed payload visibility; and
- exact controlled-variant implementation differences.

### Appendix E: evaluator protocol

- evidence alias reconciliation and criterion satisfiability;
- full EES/CEC component definitions;
- secondary and diagnostic metrics;
- repeat judgment and adjudication; and
- shared condition-blinded Judge boundaries.

## Assembly Recommendation

Do not overwrite the approved Section 3 or Appendix B/E automatically. After
human review, adopt the Section 3 candidate, the Section 4 candidate, Appendices
C/D, and the Appendix E.5 replacement as one atomic manuscript-structure
revision. Appendix lettering should remain B/C/D/E so existing cross-references
need only local updates.

