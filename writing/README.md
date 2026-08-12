# CADMR Writing Workflow

This directory manages paper writing section by section. It is a project-management and drafting scaffold, not a formal result ledger and not an Overleaf mirror.

## Workflow

Paper Planning -> Section Planning -> Task-Level Drafting -> Section Merge -> Section Review -> Working-Draft Approval -> Citation/Evidence Completion -> Final Approval -> Overleaf Export.

Workflow tasks are not manuscript subsections. A task is a controlled unit of work such as an evidence audit, motivation draft, result inventory, merge, review, or LaTeX export. Visible manuscript subsection limits are tracked in `section_registry.yaml`.

## State Machines

Paper states: NOT_STARTED, STRUCTURE_PROPOSED, STRUCTURE_APPROVED, SECTION_DRAFTING, SECTION_REVIEW, PAPER_INTEGRATION, PAPER_AUDIT, OVERLEAF_READY, SUBMISSION_READY.

`SECTION_DRAFTING` remains the paper phase while any required main section listed in `project_spec.yaml` is below `MERGED_DRAFT_DONE`. `PAPER_INTEGRATION` requires all configured main sections to be at least merged, unless the human-controlled workflow explicitly activates full-paper integration.

Writing statuses: NOT_STARTED, DRAFTING, MERGED, INTERNAL_REVIEW_DONE, REVISION_REQUIRED, WORKING_DRAFT_APPROVED, FINAL_APPROVED.

Citation statuses: NOT_CHECKED, CITATION_PENDING, PARTIALLY_VERIFIED, CITATION_COMPLETE.

Evidence statuses: NOT_CHECKED, EVIDENCE_PENDING, PARTIALLY_VERIFIED, EVIDENCE_COMPLETE.

Preview export readiness and Overleaf readiness are independent section fields. `preview_export_ready: true` records a validated internal preview artifact and is non-gating. It does not imply approval, canonical export, submission readiness, or `overleaf_ready: true`.

Task states: NOT_STARTED, READY, IN_PROGRESS, DRAFTED, REVIEW_REQUIRED, REVISION_REQUIRED, COMPLETE, BLOCKED, SKIPPED.

Working-draft approval and final approval are separate explicit human decisions. Missing citations or evidence may remain at working-draft approval, but final approval, Overleaf readiness, and submission readiness require their gates to pass.

## Commands

```bash
python scripts/paper_workflow.py status
python scripts/paper_workflow.py next
python scripts/paper_workflow.py validate
python scripts/paper_workflow.py section-status --section 01_introduction
python scripts/paper_workflow.py task-status --task INTRO-T01
python scripts/paper_workflow.py approve-section --section 01_introduction --confirm-human-approval
python scripts/citation_workflow.py package
python scripts/citation_workflow.py import-verified --input verified_citations.yaml
python scripts/citation_workflow.py audit
python scripts/paper_workflow.py final-approve-section --section 01_introduction --confirm-human-approval
python scripts/paper_workflow.py validate-preview --section 01_introduction --artifact overleaf_preview/sections/01_introduction.tex --bibliography overleaf_preview/references.bib
```

Use `scripts/validate_writing_workflow.py --strict` before trusting state changes.

## Evidence And Citations

Empirical claims need result IDs from `writing/results_manifest.yaml`. Literature claims need exact-sentence requests in `writing/citation_requests.yaml` and verified keys from `writing/citation_manifest.yaml`. Candidate paper names do not count as citations. Missing sources remain marked TODO-EVIDENCE or TODO-CITATION and do not block drafting or working-draft approval. Do not invent numbers, citations, or statistical-significance language.

## Overleaf

Codex may generate section-body fragments under `writing/assets/latex/` only after final approval. Codex must not create `main.tex`, modify a venue template, or directly update the external Overleaf project.

Internal previews under `overleaf_preview/` are tracked separately through `preview_export_ready` and `overleaf_preview/validation.yaml`; they never satisfy the canonical Overleaf export gate.

## Example Prompts

1. Use the scientific-writing-workflow skill. Initialize paper. Do not draft manuscript prose.
2. Use the scientific-writing-workflow skill. Show the current paper status. Do not modify files. Report overall progress, current section, current task, blocked tasks, missing evidence, missing citations, and next recommended task.
3. Use the scientific-writing-workflow skill. Start section 01_introduction. Complete only INTRO-T01. Audit the literature and repository evidence needed to define the research gap. Create the required task output. Do not draft the full Introduction. Update task and section state. Recommend the next task.
4. Use the scientific-writing-workflow skill. Complete INTRO-T02 only. Draft the motivation and practical problem using the approved gap analysis. Do not write the contribution list or merge the section. Use only verified sources.
5. Use the scientific-writing-workflow skill. Merge section 01_introduction. Only proceed if all required draft tasks are complete. Create merged_draft.md. Do not approve the section.
6. Use the scientific-writing-workflow skill. Review section 01_introduction. Perform logic, citation, claim, terminology, and subsection-fragmentation checks. Create review.md. Do not revise or approve the section.
7. Use the scientific-writing-workflow skill. Revise section 01_introduction according to review.md and the following human feedback: [INSERT HUMAN FEEDBACK]. Do not strengthen unsupported claims.
8. Use the scientific-writing-workflow skill. The human researcher explicitly approves the wording and structure of section 01_introduction as a working draft. Record WORKING_DRAFT_APPROVED without resolving citation or evidence TODOs.
9. Use the scientific-writing-workflow skill. Generate structured citation requests, import only human-verified citation metadata, and audit inserted support. Do not search or invent metadata.
10. Use the scientific-writing-workflow skill. The human researcher explicitly gives final approval after citation and evidence completion. Record FINAL_APPROVED.
11. Use the scientific-writing-workflow skill. Export final-approved section 01_introduction as an Overleaf-ready LaTeX fragment. Do not create main.tex.
12. Use the scientific-writing-workflow skill. Start the next section after the Introduction.
13. Use the scientific-writing-workflow skill. Run a full paper audit after all required sections are merged. Do not auto-approve the paper.
