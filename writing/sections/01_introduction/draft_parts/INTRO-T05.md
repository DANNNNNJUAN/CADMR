# INTRO-T05 High-Level CADMR Overview

Task: INTRO-T05 High-level CADMR overview

Status: COMPLETE

Claim IDs:

- None registered in `writing/claims.yaml`.

Evidence sources:

- `writing/sections/01_introduction/draft_parts/INTRO-T01.md`
- `writing/sections/01_introduction/draft_parts/INTRO-T02.md`
- `writing/sections/01_introduction/draft_parts/INTRO-T03.md`
- `writing/sections/01_introduction/draft_parts/INTRO-T04.md`
- `writing/terminology.yaml`
- `writing/citation_manifest.yaml`
- `CADMR-Bench/README.md`
- `cadmr/pipeline.py`
- `cadmr/stores.py`
- `cadmr/retrieval.py`
- `cadmr/schemas.py`
- `cadmr/usability_state.py`
- `cadmr/usability_judge.py`
- `cadmr/answer_generator.py`
- `cadmr/verifier.py`

Citation keys:

- None required for the repository-supported system description in this task.
- TODO-CITATION: local BibTeX keys remain missing for any later literature-positioning language.

Open issues:

- TODO-HUMAN-DECISION: approve or revise this high-level characterization before section merge.
- TODO-HUMAN-DECISION: the exact expansion of `CADMR` remains unverified in `writing/terminology.yaml`; use only the project method name until resolved.

Draft:

PROPOSED: CADMR-Bench defines dynamic memory usability as an evaluation problem that extends beyond topical retrieval. Across six categories, it tests context changes involving invalidated or constrained information, subject or referent shifts, topic reentry, goal shifts, and composition of multiple memories. The benchmark organizes evaluation along three complementary dimensions: Usability Resolution assesses which retrieved memories may guide the current response; Premise Resistance assesses whether misleading premises are resisted; and Action Adaptation assesses whether final behavior follows the resulting judgment and active constraints. CADMR-Bench therefore defines and measures the problem at both the intermediate-judgment and final-behavior levels.

PROPOSED: CADMR provides one concrete framework for addressing this problem while remaining separate from CADMR-Bench. It represents ordinary memories and active constraints separately and treats retrieval as candidate recall rather than final authorization. The framework predicts factorized usability attributes, normalizes logically inconsistent combinations, and deterministically derives usage states that guide response generation. When a non-noop verifier is configured, eligible conflicts between an initial response and the structured memory judgments can conditionally trigger revision. This sequence connects candidate retrieval, structured usability reasoning, and behavioral output without making retrieval itself the final decision about memory use.

Human decisions required:

- TODO-HUMAN-DECISION: approve the proposed overview before it is used in the merged Introduction.
- TODO-HUMAN-DECISION: verify the exact expansion of `CADMR` before introducing an expanded name in manuscript prose.

Next recommended task:

`INTRO-T06`: Contribution drafting, contingent on successful strict workflow validation.
