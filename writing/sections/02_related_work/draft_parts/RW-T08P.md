# RW-T08P Internal LaTeX Preview Export

Task ID: RW-T08P

Task type: PREVIEW_EXPORT

Status: COMPLETE

Section: 02_related_work

Purpose: Export and validate a non-canonical Related Work working-draft preview.

## Source Integrity

- Related Work visible bodies: IDENTICAL.
- Related Work visible-body SHA-256: `c9e4a3b82ae3dabdbe608bb902085b88d2ffc9d35acee7b7d350a19c7a3199cb`.
- Related Work `final.md` SHA-256: `7d91549d62a76a40f4a2d7d985992deb1805dd5f2b5c548cab9d0063c66f1ddc`.
- Related Work `merged_draft.md` SHA-256: `f673b74e7884312b9fd6140bd4123d071d2e6c93eb792d95311c33b957996887`.
- Introduction `final.md` SHA-256: `07d37267df91e4392f67f7fff6f4718f865d9ac448bcf65e852f038c612cb97c`.
- Verified bibliography SHA-256: `1fb5e063a0d0fbc35f227279d3c20b5e78ad2a2dfc56fbfd8d5d805dd953a088`.
- Citation manifest SHA-256: `c4d2dae8310a30e3dc6a404589e17bfbb35b0ed95a6bb6a7fa4e2d3002c9e1ef`.
- Citation requests SHA-256: `75a0e1e9c366acfcfaba8256e4747023194ff6ad44ca12237faed3cc1f806427`.
- Related Work structure: three subsections, nine paragraphs, approximately 807 body words, 28 unique citation keys.

## Generated Artifacts

- `overleaf_preview/preview_introduction.tex`
- `overleaf_preview/sections/01_introduction.tex`
- `overleaf_preview/sections/02_related_work.tex`
- `overleaf_preview/references.bib`
- `overleaf_preview/CADMR_Introduction_RelatedWork_Overleaf_Preview.zip`

## Citation Conversion Inventory

1. `[@generative_agents; @memorybank; @memgpt; @longmem]` -> `\cite{generative_agents,memorybank,memgpt,longmem}`
2. `[@mem0; @amem; @rmm]` -> `\cite{mem0,amem,rmm}`
3. `[@hipporag; @reflexion; @ld_agent]` -> `\cite{hipporag,reflexion,ld_agent}`
4. `[@agemem; @apex_mem; @tsm]` -> `\cite{agemem,apex_mem,tsm}`
5. `[@locomo; @longmemeval]` -> `\cite{locomo,longmemeval}`
6. `[@locco; @membench]` -> `\cite{locco,membench}`
7. `[@minerva_memory; @memoryagentbench]` -> `\cite{minerva_memory,memoryagentbench}`
8. `[@evermembench; @evo_memory]` -> `\cite{evermembench,evo_memory}`
9. `[@stale]` -> `\cite{stale}`
10. `[@personamem]` -> `\cite{personamem}`
11. `[@mem2actbench]` -> `\cite{mem2actbench}`
12. `[@memory_management_impacts]` -> `\cite{memory_management_impacts}`
13. `[@reflexion; @rmm]` -> `\cite{reflexion,rmm}`
14. `[@personamem; @personalens; @evolving_conditional_memory]` -> `\cite{personamem,personalens,evolving_conditional_memory}`
15. `[@mem2actbench; @personaagent]` -> `\cite{mem2actbench,personaagent}`
16. `[@stale]` -> `\cite{stale}`

## Bibliography Union

- Introduction unique citation keys: 17.
- Related Work unique citation keys: 28.
- Combined unique citation keys: 28.
- Shared keys: all 17 Introduction keys.
- Exported BibTeX entries: 28.
- Synchronization convention: only the union of keys cited by the exported Introduction and Related Work fragments.
- Metadata source: exact verified entries from `references/references.bib`; no metadata was invented or rewritten.

## Validation

- Deterministic Related Work Markdown-to-LaTeX comparison: PASS.
- Introduction source-to-preview normalized comparison: PASS.
- Related Work paragraph preservation: PASS, nine paragraphs.
- Citation group order and conversion: PASS, 16 groups.
- Citation-key existence: PASS.
- Duplicate BibTeX keys: none.
- Balanced braces and environments: PASS.
- Section hierarchy and main-file order: PASS.
- Each section input exactly once: PASS.
- Markdown citation syntax in visible LaTeX: none.
- Internal workflow markers in visible LaTeX: none.
- Absolute local paths in visible LaTeX: none.
- Local LaTeX engine: unavailable; compilation was not performed.
- ZIP integrity: PASS; all four archived files tested successfully.
- Strict writing-workflow validation: PASS with zero errors and zero warnings.
- Relevant workflow tests: PASS, 64 tests.

## ZIP Contents

- `preview_introduction.tex`
- `references.bib`
- `sections/01_introduction.tex`
- `sections/02_related_work.tex`

## State Transition

- Final task state: COMPLETE after registered static preview validation.
- Section state: WORKING_DRAFT_APPROVED.
- Writing state: WORKING_DRAFT_APPROVED.
- Citation status: CITATION_COMPLETE.
- Evidence status: EVIDENCE_COMPLETE.
- Preview export readiness: true.
- Final approval: PENDING.
- Overleaf readiness: false.
- Paper state: SECTION_DRAFTING.
- Scientific-writing progress: unchanged at 16.33 percent.

## Manual Checks

- Upload and compile the ZIP in Overleaf because no local LaTeX engine is installed.
- This internal preview is non-canonical and not submission-ready.
