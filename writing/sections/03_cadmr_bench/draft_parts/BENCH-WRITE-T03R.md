Task: BENCH-WRITE-T03R - Final scientific and editorial polish of CADMR-Bench
Status: COMPLETE
Task type: SECTION_EDITORIAL_REVISION
Claims used: Repository-grounded descriptive and methodological claims only.
Evidence sources: Locked v3 release statistics and audits, final Section 03 CSV
tables, finalized semantic annotations, and CADMR-AE-v1.1.
Citation status: CITATION_COMPLETE; no external citation is required for original
CADMR definitions or repository-grounded release facts.
TODO markers: None in primary manuscript prose.
Human approval: WORKING_DRAFT_APPROVED after subsequent minor-edit review

Changed files:
- `.codex/skills/scientific-writing-workflow/SKILL.md`
- `scripts/paper_workflow.py`
- `scripts/validate_writing_workflow.py`
- `scripts/export_section03_preview.py`
- `tests/test_bench_write_t01r_section_completion.py`
- `tests/test_bench_write_t03r_final_polish.py`
- Section 03 manuscript, audit, task, table, workflow-state, history, and internal-preview artifacts declared by the task contract

The complete revised manuscript is available at
`writing/sections/03_cadmr_bench/section_human_approval_version.md` and exactly
matches `writing/sections/03_cadmr_bench/section_draft.md`.

## CITATION REQUESTS — SEND TO CHATGPT

None.

## REVIEW PACKAGE — COPY THIS ENTIRE SECTION TO CHATGPT

1. **BENCH-WRITE-T03R status:** COMPLETE; subsequent human review approved the Section 03 working draft.
2. **Final Section 03 path:** `writing/sections/03_cadmr_bench/section_human_approval_version.md`.
3. **Final word count:** 1,921 prose words excluding tables.
4. **Final structure:** 3.1 Task Formulation and Memory Usability; 3.2 Benchmark Construction; 3.3 Probe and Counterpart Design; 3.4 Compositional Action-Envelope Evaluation; 3.5 Dataset Statistics and Quality Control.
5. **Factor-to-state revision:** "The five factors jointly determine a per-memory usage state, which in turn defines the corresponding behavioral policy." The next sentence records semantic annotation and human confirmation without imposing an output representation on evaluated systems.
6. **Response-only revision:** response-only outputs receive structured behavioral-envelope and per-memory treatment judgments, while directly exposed decisions additionally permit analysis of native internal assignments.
7. **CONSTRAINED revision:** its table boundary now permits useful action "within an explicitly delimited scope"; restrictions, scoped permissions, scoped exceptions, and partial authorized action remain covered in prose.
8. **Rubric compression:** two sentences now distinguish shared from probe-specific criteria and required from forbidden criteria.
9. **Metric compression:** two sentences separate strict conjunctive EES/CEC from diagnostic BU, MPA-F1, EIR, overreach, abdication, and pair diagnostics; no weighted overall score is introduced.
10. **Final transition:** the specification is model-, judge-, and inference-independent; CADMR is one approach; evaluator and runtime protocol move to Experimental Setup.
11. **Other edits:** limited `NOT_ASSESSED` to validity and temporal status; clarified response-only MPA-F1 compatibility; refined scoped-exemption wording; tightened retrieval/authorization, probe, counterpart, mixed-state, appendix, and quality-control prose.
12. **Main-text tables:** exactly three retained: usage-state mapping; probe/counterpart design; composition/policy/human-review summary.
13. **Numerical consistency:** PASS with zero mismatches against `release_statistics.json`; all required 144/6/24, 120/24, 96/48/24, 351/11/133, 15/9, 19/17/18, 130/14/0, and 48/48/48 values are preserved.
14. **Claim audit:** PASS; no result, experiment, evaluator-validation, novelty, superiority, significance, dual-review, or inter-annotator-agreement claim was introduced.
15. **Citation status:** CITATION_COMPLETE; no citations were added or removed.
16. **Citation requests:** none.
17. **Preview path:** `overleaf_preview/preview_cadmr_bench.tex`; fragment at `overleaf_preview/sections/03_cadmr_bench.tex`.
18. **Validation and tests:** 55 relevant tests passed; strict workflow validation passed with 0 errors and 0 warnings; static section/preview/report checks passed; every v3 release checksum passed.
19. **Issues:** BLOCKING none; MAJOR none; MINOR none; INFORMATIONAL public reviewer identity provenance remains outside this task.
20. **Protected scope:** no dataset, schema, protocol, freeze, release, evaluator, judge, scorer, builder, experiment, result, or other manuscript section was modified.
21. **Human action recorded:** Section 03 is approved as a working draft under canonical status `WORKING_DRAFT_APPROVED`.
22. **Next task recommendation:** proceed to the next planned major section when explicitly requested; do not start final approval, evaluator work, experiments, or results automatically.
