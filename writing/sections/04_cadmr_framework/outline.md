# CADMR Framework Outline

Status: PROPOSED MERGED-DRAFT STRUCTURE; HUMAN APPROVAL PENDING

## Section purpose

Define the CADMR inference problem and describe the implemented path from
persistent memory construction through candidate retrieval, factorized
usability reasoning, state-conditioned generation, and bounded verification.

## Reader takeaway

Retrieval supplies candidates, whereas CADMR determines current permission to
use each memory by predicting six attributes, normalizing them locally,
deriving one of five usage states deterministically, and enforcing the result
through evidence visibility and optional response verification.

## Required claims

- Ordinary memories and active constraints are represented separately.
- Retrieval is candidate recall rather than final authorization.
- The LLM predicts six usability attributes but cannot set the final state.
- `derive_usage_status()` is the authoritative five-state derivation path.
- Generation receives state-conditioned direct, limited, control, and hidden
  channels.
- Substantive verification is configurable and core revision is bounded to one
  attempt.
- Method variants are benchmark-side controlled substitutions, not core
  mutations.

## Required evidence

- `cadmr/schemas.py`, `stores.py`, `extractor.py`, and `write_gate.py`
- `cadmr/retrieval.py`
- `cadmr/usability_judge.py` and `usability_state.py`
- `cadmr/answer_generator.py`, `goal_reconstructor.py`, and `verifier.py`
- `cadmr/pipeline.py`
- `CADMR-Bench/eval/run_cadrm_ablation_eval.py`

## Required citations

None for the current implementation-description claims. Literature comparison
is handled in Introduction and Related Work.

## Visible subsections in merged draft

1. Problem Formulation and Framework Overview
2. Dual-Store Representation and Candidate Retrieval
3. Factorized Usability Reasoning
4. Response Generation and Verification
5. Method Variants

## Figures and tables proposed for later layout

- One end-to-end CADMR architecture figure.
- One compact attribute-to-state derivation table.
- Optional pseudocode for normalization and deterministic derivation.

## Appendix candidates

- Full legacy five-state compatibility mapping.
- Expanded logical-conflict normalization table if venue space is limited.

## Open issues

- Human confirmation of the five-subsection structure is pending.
- Final figure and appendix placement depend on venue formatting.
