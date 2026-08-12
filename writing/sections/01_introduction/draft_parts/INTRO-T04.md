# INTRO-T04 Central Problem Statement

Task: INTRO-T04 Central problem statement

Status: COMPLETE

Claim IDs:

- None registered in `writing/claims.yaml`.

Evidence sources:

- `writing/sections/01_introduction/draft_parts/INTRO-T01.md`
- `writing/sections/01_introduction/draft_parts/INTRO-T02.md`
- `writing/sections/01_introduction/draft_parts/INTRO-T03.md`
- `writing/terminology.yaml`
- `writing/citation_manifest.yaml`
- `CADMR-Bench/README.md`
- `cadmr/schemas.py`
- `cadmr/usability_state.py`

Citation keys:

- None verified locally. TODO-CITATION: local BibTeX keys are still missing for the verified references listed in `INTRO-T01`.

Open issues:

- TODO-CITATION: add local BibTeX keys before converting literature-framing language into final manuscript prose.
- TODO-HUMAN-DECISION: approve or revise the central problem framing before section merge.
- TODO-HUMAN-DECISION: approve or revise the proposed scheduling vignette before section merge.

Draft:

PROPOSED: Long-term memory can improve the continuity of LLM assistants, but the central difficulty is not exhausted by storing or retrieving past information. A memory is relevant when it concerns the current query or topic, yet relevance alone does not determine whether it should guide the present answer. A remembered fact may have become invalid because later evidence supersedes it, or it may remain factually true while becoming constrained, temporarily inappropriate, or useful only as background under the user's current subject, goal, state, and active constraints. This distinction separates memory validity from memory usability: the former concerns whether the remembered information still holds, while the latter concerns whether it is permitted and appropriate to use as current grounding or action guidance. TODO-CITATION: connect this framing to the verified memory-system and memory-benchmark references once local citation keys are available.

PROPOSED: The research problem therefore spans two linked decisions. First, a system must make an intermediate memory judgment that determines which retrieved information may guide the response, under what conditions, and whether a misleading premise should be resisted. Second, the final assistant response must behaviorally adapt to that judgment by respecting active constraints and producing an answer aligned with the currently usable memory state. A correct intermediate judgment does not automatically guarantee correct downstream behavior, because the response generator may still reuse inappropriate content, ignore constraints, or fail to compose multiple relevant memories into an appropriate action. This motivates a benchmark and framework that evaluate the full judgment-to-action process, from memory relevance and validity through Usability Resolution, Premise Resistance, and Action Adaptation.

Human decisions required:

- TODO-HUMAN-DECISION: approve the proposed central problem statement before it is used in the merged Introduction.
- The five internal usage-state labels are deferred to the CADMR Framework section rather than enumerated in Introduction prose.

Next recommended task:

`INTRO-T05`: High-level CADMR overview.
