# Section 3 to Appendix Crosswalk

## Appendix A: Formal Annotation Specification

Main-text links:

- Section 3.1 five-factor definition;
- usage-state and policy correspondence;
- distinction between active case constraints and per-memory
  `constraint_relation`;
- `NOT_ASSESSED` versus `UNCERTAIN`;
- reactivation-condition semantics.

Appendix contents:

- complete factor enumerations and definitions;
- factor-tuple examples for all five usage states;
- boundary cases for `CONSTRAINED`, `SUSPENDED`, `STALE`, and `NOISE`;
- evidence-trace and reactivation-condition requirements;
- annotation schema field descriptions.

Primary repository support:

- `locked_core_480/core_memories.jsonl`;
- `action_envelope_metric_spec_v1_1.yaml`;
- final factor-validation artifacts referenced by the Core release.

## Appendix B: Construction and Long-Context Protocol

Main-text links:

- Section 3.2 scenario taxonomy;
- case components and four construction principles;
- Core-to-Long semantic-invariance statement;
- Figure 2 stage details.

Appendix contents:

- six categories and trigger subfamilies;
- full Core case schema and evidence-boundary rules;
- final accepted Long session, timestamp, noise, and naturalization protocol;
- semantic and pair invariance checks;
- long-context statistics after Long-480 lock.

Primary repository support:

- `locked_core_480/cadmr_bench_v28_core_480.jsonl`;
- final authoritative Long-480 manifest and release files: unresolved.

## Appendix C: Probe, Rubric, and Envelope Specification

Main-text links:

- Section 3.3 three probes;
- Section 3.4 action-envelope definition;
- overreach and abdication concepts.

Appendix contents:

- complete probe contracts and query-construction restrictions;
- case-local false-premise requirements;
- required and forbidden observable criteria;
- required requests, evidence boundaries, and reactivation fields;
- one complete public unpaired example and one complete public counterpart
  example;
- action-envelope schema.

Primary repository support:

- `probe_protocol_v2_1_locked.md`;
- `locked_core_480/core_probes.jsonl`;
- `locked_core_480/core_criteria.jsonl`;
- `locked_core_480/core_action_envelopes.jsonl`.

## Appendix D: Counterpart Contracts

Main-text links:

- Section 3.3 principal intervention, delta, invariants, and atomic review;
- Section 3.4 Causal Envelope Consistency concept.

Appendix contents:

- one compact row per pair where feasible;
- pair identity, category, principal intervention, direct or dependent deltas,
  and invariant classes;
- pair-level answerability and split co-location checks.

Machine-readable detail:

- complete pair contracts remain in the released data rather than raw JSON in
  the paper.

Primary repository support:

- `locked_core_480/core_pair_groups_72.jsonl`;
- pair fields in `locked_core_480/cadmr_bench_v28_core_480.jsonl`;
- `locked_core_480/core_split_ledger.json`.

## Appendix E: Human Review and Quality Assurance

Main-text links:

- Section 3.5 human correction and replacement boundary;
- concise validation concepts.

Appendix contents:

- review decision taxonomy;
- distinction between model-based checks and final human decisions;
- local semantic-preserving correction versus rejection and replacement;
- answerability, leakage, duplicate, near-isomorph, pair, reference, and
  deterministic-rebuild checks;
- true final human-reviewer count once an identity ledger is available;
- no inter-annotator-agreement claim unless actually measured.

Primary repository support:

- `locked_core_480/core_human_confirmation_manifest.json`;
- `locked_core_480/core_validation_report.json`;
- dedicated Core post-lock audit: unresolved.

## Appendix F: Full Dataset Statistics

Main-text links:

- Section 3.5 compact composition table.

Appendix contents:

- factor, usage-state, and policy distributions;
- memory count and mixed-policy distributions;
- category and subfamily coverage;
- counterpart transition and required-request distributions;
- planning split balance;
- Core text-length summaries;
- final Long session, turn, token, noise, and naturalness statistics.

Primary repository support:

- locked Core ledgers and JSONL files;
- final authoritative Long-480 statistics: unresolved.

## Provenance Excluded from the Paper

Workflow task IDs, replacement and successor history, review queue paths,
intermediate archives, checksum history, rejected-version chronology, and
case-level adjudication logs remain repository provenance only.

