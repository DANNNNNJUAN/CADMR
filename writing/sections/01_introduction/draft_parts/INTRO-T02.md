# INTRO-T02 Motivation and Practical Problem

Status: COMPLETE

Task scope: draft only the motivation and practical problem component for the Introduction. This is not a merged Introduction section, not a contribution list, and not an approved final wording.

## Source Basis

- `writing/sections/01_introduction/draft_parts/INTRO-T01.md`
- `CADMR-Bench/README.md`
- `STALE/README.md`
- `cadmr/pipeline.py`
- `cadmr/schemas.py`
- `cadmr/usability_state.py`
- `cadmr/usability_judge.py`
- `cadmr/answer_generator.py`
- `cadmr/verifier.py`
- Verified external paper pages listed in `INTRO-T01`: STALE, How Memory Management Impacts LLM Agents, Mem0, A-MEM, and RMM.

## Controlled Motivation Draft

PROPOSED: Long-term memory helps LLM assistants and agents maintain continuity when relevant user or task information extends beyond a single interaction or context window. Recent systems therefore emphasize persistent storage, extraction, consolidation, organization, and retrieval of past interactions. Mem0, A-MEM, and RMM illustrate different approaches to scalable memory, adaptive organization, and retrieval, while research on memory management indicates that retrieved experience can shape later agent behavior. TODO-CITATION: replace these paper-name references and the broad long-term-memory framing with verified local BibTeX keys before manuscript use.

PROPOSED: Retrieval success alone does not determine whether remembered information should guide the present response. A memory may be topically relevant but outdated, or it may remain relevant and factually valid while becoming inappropriate for direct action because the user's current goal, availability, subject, or active constraints have changed. In such cases, returning the most similar memory can preserve recall while producing a behavioral output that follows an obsolete premise or ignores current conditions.

PROPOSED: The practical challenge is therefore to evaluate both how a system interprets retrieved memory and how that interpretation affects its final behavioral output. An assistant should use memories as current guidance only when they are appropriate under the present context, preserve constrained information as background when useful, resist misleading premises, and adapt its response to the currently applicable evidence and constraints. Evaluating only retrieval can miss failures that arise after relevant information has already been found.

## Claims Used Carefully

- Repository-supported: CADMR separates memory-usability judgment from downstream response generation.
- Repository-supported: CADMR-Bench evaluates both intermediate memory judgment and final behavioral output.
- Citation-supported but missing local BibTeX: Mem0, A-MEM, RMM, STALE, and How Memory Management Impacts LLM Agents.
- BLOCKED: any claim that CADMR is first, best, state-of-the-art, or statistically superior.
- BLOCKED: any quantitative CADMR result claim.

## Open Issues Before Manuscript Use

- TODO-CITATION: add local BibTeX keys for all literature references named here.
- TODO-HUMAN-DECISION: approve or revise the proposed practical-problem framing.
- TODO-EVIDENCE: designate authoritative CADMR result files before any performance motivation is added.
- TODO-EVIDENCE: decide whether the Introduction should mention STALE counts or leave them to Related Work.

## Next Recommended Task

`INTRO-T03`: Motivating example.
