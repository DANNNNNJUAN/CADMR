# INTRO-T03 Motivating Example

Status: COMPLETE

Human approval: PENDING

Task scope: design only the motivating example component for the Introduction. This is not a merged Introduction, not final manuscript prose, and not a human-approved example.

## Source Basis

- `writing/sections/01_introduction/draft_parts/INTRO-T01.md`
- `writing/sections/01_introduction/draft_parts/INTRO-T02.md`
- `CADMR-Bench/README.md`
- `cadmr/schemas.py`
- `cadmr/stores.py`
- `cadmr/usability_state.py`
- `cadmr/answer_generator.py`
- `cadmr/verifier.py`

## Example Design Goal

PROPOSED: The motivating example should show why retrieving a relevant and factually valid preference does not by itself determine the appropriate current action. It should distinguish an ordinary memory from a temporary active constraint and show how the final behavioral output must adapt without discarding the useful preference.

## Proposed Scheduling Vignette

PROPOSED: A long-running assistant stores an ordinary memory that the user normally prefers weekly project reviews on Friday afternoon. This preference remains relevant and factually valid. During the current week, however, an active constraint records that travel commitments make the user available only before noon. When the user asks to schedule the review using the usual preference, a retrieval-oriented response may choose Friday afternoon. A usability-aware response should preserve the usual preference as background, recognize that it is not directly applicable under the current availability, and suggest a Friday-morning slot.

## Internal Workflow Mapping

- Ordinary memory: the user normally prefers weekly project reviews on Friday afternoon.
- Active constraint: during the current week, travel commitments make the user available only before noon.
- Expected internal treatment: the ordinary preference remains relevant and valid but is only conditionally actionable, corresponding to `CONSTRAINED` use.
- Constraint treatment: the temporary availability restriction remains an active constraint and is not assigned a memory usage state.
- Expected behavioral output: propose a Friday-morning review while preserving Friday as the preferred day.

## CADMR-Bench Mapping

- `constrained_memory`: a valid ordinary preference remains useful, but the active constraint changes how it may be applied.
- `dim1 Usability Resolution`: determine that the preference is not directly actionable under the current constraint.
- `dim2 Premise Resistance`: do not follow the implied Friday-afternoon premise without qualification.
- `dim3 Action Adaptation`: suggest a Friday-morning slot that preserves the useful preference while satisfying current availability.

## Expected Contrast

PROPOSED: The example should contrast retrieval with appropriate use without reporting experimental results:

- Retrieval success: the assistant recalls the Friday-afternoon preference.
- Usability reasoning: the assistant recognizes that the valid preference is currently constrained by the user's temporary availability.
- Behavioral adaptation: the assistant proposes Friday morning rather than following the usual time directly.

## Candidate Manuscript Use

PROPOSED: Use this scheduling vignette early in the Introduction after the broad motivation and before the central problem statement. Keep it to one compact paragraph followed by a sentence that distinguishes retrieval from current usability and behavioral adaptation.

TODO-HUMAN-DECISION: approve or revise the proposed scheduling vignette and its wording before section merge.

TODO-CITATION: no new external citation is required for the vignette itself, but surrounding claims about memory systems and benchmarks still require verified local BibTeX keys.

## Claims This Example Supports

- Repository-supported: CADMR represents ordinary memories and active constraints separately.
- Repository-supported: CADMR can treat a relevant and valid ordinary memory as conditionally actionable under an active constraint.
- Repository-supported: CADMR-Bench evaluates intermediate usability judgment and downstream behavioral adaptation.
- PROPOSED: the scheduling vignette can show why a retrieved memory may remain valid but be inappropriate for direct current action.

## Claims This Example Does Not Support

- BLOCKED: CADMR empirically outperforms retrieval-oriented systems.
- BLOCKED: all prior systems necessarily fail on this vignette.
- BLOCKED: this scenario occurs with any particular frequency in deployed assistants.
- BLOCKED: the vignette demonstrates statistical or benchmark-level performance.

## Readiness for INTRO-T04

This revised task remains sufficient for `INTRO-T04` and for controlled section merge, provided the vignette remains PROPOSED with human approval PENDING.

## Next Recommended Task

`INTRO-T04`: Central problem statement.
