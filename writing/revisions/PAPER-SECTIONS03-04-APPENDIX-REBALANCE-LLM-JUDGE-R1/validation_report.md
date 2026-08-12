# Revision Package Validation

Status: ADOPTION VALIDATION PASS; GLOBAL WORKFLOW VALIDATOR REPORTS LEGACY AUTHORITY ERRORS

## Candidate Checks

- Citation manifest YAML parses: PASS.
- Citation request YAML parses: PASS.
- BibTeX keys are unique: PASS (`34/34`).
- Every citation key used by the revision candidates is registered: PASS.
- All three new papers have an official primary-source metadata record and a
  local PDF: PASS.
- New citation requests are classified `DIRECT` by the offline citation audit,
  and both exact adopted sentences are present: PASS.
- Section 3 candidate word count: 1,133.
- Section 4 candidate word count: 1,136.
- Appendices C/D candidate word count: 1,461.
- Appendix E.5 replacement word count: 236.

## Adopted Working-Draft Outputs

After explicit R1-R5 approval, the deterministic materializer adopted the
approved candidates. Each `final.md` is byte-identical to its corresponding
`merged_draft.md`:

| Artifact | SHA-256 |
|---|---|
| `writing/sections/03_cadmr_bench/final.md` | `ab671ccd0cbb58bb41bc7b1ad76f111e59673799eb05584b4615174fd3100bc9` |
| `writing/sections/04_cadmr_framework/final.md` | `843124fc04482373467d506adfbf4fead05ce35c5c7fedf8e733654b0b0e3b01` |
| `writing/sections/10_appendix/final.md` | `7ecb403e8edcb1384e2697a57731f246819ccebb3a352e472b852a2bd90dde0f` |

The materializer compiles and is idempotent. Running it twice leaves the
Appendix hash unchanged.

## Global Validator Boundary

`python scripts/validate_writing_workflow.py --strict` completes but reports six
workflow-governance errors. Four are existing Section 3/Appendix local-versus-
global task-registry synchronization errors. Two arise because the legacy
`REAL-HUMAN-SECTION03-MODELING-METRICS-APPENDIX-WORKING-DRAFT-ADOPTION`
validator intentionally requires the prior byte authority, whereas this later
human-approved successor has different canonical hashes. The R1-R5 adoption is
recorded task-locally and is not represented by that legacy hard-coded check.

This package therefore claims adopted-content, citation, source-hash, and
materializer checks. It does not claim a clean global workflow-governance
validation. Final manuscript approval remains pending.
