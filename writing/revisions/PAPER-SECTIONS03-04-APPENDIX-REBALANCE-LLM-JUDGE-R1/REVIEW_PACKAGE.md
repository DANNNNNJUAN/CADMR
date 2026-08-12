# Section 3/4 Appendix Rebalance and LLM-Judge Citation Package

Status: HUMAN REVIEW COMPLETE - WORKING-DRAFT ADOPTION APPROVED

## Purpose

This package reduces implementation density in the main paper, adds Appendices
C and D, and supplies verified LLM-as-judge reliability citations. Following
explicit R1-R5 approval, its candidates were adopted into the canonical working
drafts. It does not change benchmark data, evaluation code, model logic, or
experimental outputs.

## Review Order

1. `structure_rebalance.md`
2. `section03_revision_candidate.md`
3. `section04_revision_candidate.md`
4. `appendices_c_d_candidate.md`
5. `appendix_e5_replacement_candidate.md`
6. `citation_audit.md`

## Decision Units

- R1: `APPROVED` - Section 3 compression and Appendix B cross-reference.
- R2: `APPROVED` - Section 4 compression.
- R3: `APPROVED` - new Appendix C.
- R4: `APPROVED` - new Appendix D.
- R5: `APPROVED` - Appendix E.5 reliability paragraph and three citations.

The repository owner explicitly approved all five units on 2026-08-09. This is
working-draft approval only. Final manuscript approval and submission readiness
remain pending.

## Protected Artifacts

The following were protected while the review was pending. Following explicit
R1-R5 approval, their canonical working-draft successors may be materialized by
`materialize_approved_revision.py`:

- `writing/sections/03_cadmr_bench/final.md`
- `writing/sections/03_cadmr_bench/merged_draft.md`
- `writing/sections/04_cadmr_framework/final.md`
- `writing/sections/04_cadmr_framework/merged_draft.md`
- `writing/sections/10_appendix/final.md`
- `writing/sections/10_appendix/merged_draft.md`
- all benchmark, evaluator, model, experiment, and result artifacts.

## Adopted Output Hashes

- Section 3: `ab671ccd0cbb58bb41bc7b1ad76f111e59673799eb05584b4615174fd3100bc9`
- Section 4: `843124fc04482373467d506adfbf4fead05ce35c5c7fedf8e733654b0b0e3b01`
- Appendices B-E: `7ecb403e8edcb1384e2697a57731f246819ccebb3a352e472b852a2bd90dde0f`
