# Section 03 Final Editorial Change Log

- Task: `BENCH-WRITE-T03R`
- Scope: sentence-level scientific and editorial revision only
- Source: `writing/sections/03_cadmr_bench/section_draft.md`
- Structure: five approved subsections retained without renaming or reordering
- Main-text tables: three retained

## Required Revisions

1. Replaced the former factor-resolution sentence with: "The five factors jointly determine a per-memory usage state, which in turn defines the corresponding behavioral policy." The following sentence records that the relation is semantically annotated and human-confirmed without requiring evaluated systems to reproduce the representation.
2. Replaced implementation-oriented response-output language with the approved distinction between response-only behavioral-envelope evaluation and optional structured per-memory policy analysis.
3. Revised the `CONSTRAINED` behavioral boundary from "within the active restriction or exception" to "within an explicitly delimited scope." The surrounding prose continues to cover restrictions, scoped permissions, scoped exceptions, and partial authorized action.
4. Compressed the shared and probe-specific rubric explanation to two sentences defining shared/probe-specific, required, and forbidden criteria.
5. Compressed the metric hierarchy to two sentences. EES and CEC remain strict conjunctive measures; BU, MPA-F1, EIR, and diagnostics retain their explanatory roles; no weighted overall score is introduced.
6. Replaced the closing paragraph with a model-independent benchmark statement and a direct transition to CADMR and the Experimental Setup section.

## Additional Sentence-Level Edits

- Tightened repeated explanations of retrieval versus authorization, mixed-state composition, probe roles, and counterpart behavior.
- Improved transitions between construction controls, probes, pairs, metrics, and quality control.
- Used present tense for benchmark definitions and past tense for completed construction and review actions.
- Removed unnecessary implementation-sounding phrases while retaining the internal aliases `dim1`, `dim2`, and `dim3` once.
- Preserved every verified numerical claim and introduced no model result, novelty, superiority, statistical-significance, dual-review, or inter-annotator-agreement claim.

## Human-Review Minor Edits

1. Limited `NOT_ASSESSED` explicitly to validity and temporal status, matching the final factor distributions.
2. Clarified that response-only outputs receive structured behavioral-envelope and per-memory treatment judgments, while systems exposing memory decisions additionally permit analysis of native internal assignments.
3. Rephrased the exemption sentence so that the exemption governs a particular use rather than describing the memory itself as exempted.

## Protected Scope

No dataset, schema, protocol, freeze, release, evaluator, judge, scorer, builder, experiment, result, or other manuscript section was modified.
