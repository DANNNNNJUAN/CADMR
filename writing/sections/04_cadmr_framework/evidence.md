# Evidence

Status: INVENTORIED; PAPER AUTHORITY PENDING HUMAN CONFIRMATION

## Repository facts

- Pipeline ordering and bounded revision: `cadmr/pipeline.py`
- Core schemas and backward-compatible attributes: `cadmr/schemas.py`
- Raw log and dual JSON-backed stores: `cadmr/stores.py`
- Signal extraction and validation: `cadmr/extractor.py`
- Persistent-write routing: `cadmr/write_gate.py`
- Scope retrieval and constraint backtracking: `cadmr/retrieval.py`
- Rule and LLM usability judges: `cadmr/usability_judge.py`
- Logical validation, normalization, derivation, and legacy mapping:
  `cadmr/usability_state.py`
- State-conditioned answer payload: `cadmr/answer_generator.py`
- Optional goal interface: `cadmr/goal_reconstructor.py`
- Configurable verification: `cadmr/verifier.py`
- Benchmark-side controlled variants:
  `CADMR-Bench/eval/run_cadrm_ablation_eval.py`

## Result sources

None used. Section 4 contains no experimental number or result claim.

## Dataset statistics

None used. Benchmark construction and statistics belong to Section 3.

## Missing evidence

None for the current implementation-description claims. Human confirmation is
still required before these sources become paper-authoritative for Section 4.

## Conflicts

- The base verifier is a no-op, while substantive behavior requires a
  configured verifier. The merged draft discloses this distinction.
- The core performs at most one revision; task-local experimental loops are not
  described as core behavior.
- Goal reconstruction is pluggable and defaults to a no-op; the merged draft
  does not present it as universally active.

## Human decisions

- Confirm the visible subsection structure.
- Confirm whether the complete rule table stays in the main text or moves to an
  appendix.
- Confirm repository paths above as paper-authoritative implementation evidence.
