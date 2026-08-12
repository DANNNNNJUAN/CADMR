# INTRO-T06 Contribution Drafting

Task: INTRO-T06 Contribution drafting

Status: COMPLETE

Claim IDs:

- `INTRO-C01`: Problem formulation
- `INTRO-C02`: CADMR-Bench
- `INTRO-C03`: CADMR framework
- `INTRO-C04`: Empirical and diagnostic evaluation

Evidence sources:

- `writing/sections/01_introduction/draft_parts/INTRO-T01.md`
- `writing/sections/01_introduction/draft_parts/INTRO-T02.md`
- `writing/sections/01_introduction/draft_parts/INTRO-T03.md`
- `writing/sections/01_introduction/draft_parts/INTRO-T04.md`
- `writing/sections/01_introduction/draft_parts/INTRO-T05.md`
- `writing/claims.yaml`
- `writing/terminology.yaml`
- `writing/results_manifest.yaml`
- `CADMR-Bench/README.md`
- `cadmr/pipeline.py`
- `cadmr/stores.py`
- `cadmr/retrieval.py`
- `cadmr/schemas.py`
- `cadmr/usability_judge.py`
- `cadmr/usability_state.py`
- `cadmr/answer_generator.py`
- `cadmr/verifier.py`

Result IDs:

- None. `writing/results_manifest.yaml` currently registers no authoritative results.
- TODO-EVIDENCE: human-designated authoritative result IDs are required before the evaluation contribution can state empirical findings or improvements.

Citation keys:

- None required for these repository-supported structural contribution drafts.
- TODO-CITATION: verified local citation keys remain necessary for any literature-positioning language added during section merge.

Open issues:

- TODO-HUMAN-DECISION: confirm the exact expansion of `CADMR`; only the canonical project and framework name is used here.
- The four contribution categories are approved as the working structure; individual contribution claims remain PROPOSED with human approval PENDING.
- TODO-HUMAN-DECISION: approve or revise the final wording of the four individual contribution claims before section approval.
- TODO-EVIDENCE: no authoritative result source is registered, so the fourth contribution is framed as an evaluation and diagnostic plan rather than a performance claim.
- BLOCKED: quantitative improvements, comparative performance conclusions, and statistical-significance claims cannot be added without authoritative results and applicable statistical tests.

Proposed contribution bullets:

- **PROPOSED [INTRO-C01]: We formulate long-term memory use as a unified usability-reasoning problem.** The formulation separates whether a memory concerns the current query (relevance), remains factually or temporally valid (validity), is permitted and appropriate to guide the present response (usability), and is correctly reflected in the assistant's final action (behavioral adaptation), thereby connecting intermediate judgment to downstream behavior.

- **PROPOSED [INTRO-C02]: We introduce CADMR-Bench for evaluating dynamic memory usability.** The benchmark assesses three complementary capabilities: Usability Resolution identifies which memories may guide the current response; Premise Resistance tests whether misleading premises grounded in memories that are no longer usable under the current context are resisted; and Action Adaptation examines whether final behavior follows the usability judgment and active constraints. This design distinguishes intermediate memory judgment from downstream behavior.

- **PROPOSED [INTRO-C03]: We introduce CADMR as a factorized usability-reasoning framework.** CADMR separates ordinary memories from active constraints, predicts interpretable usability attributes, normalizes logically inconsistent attribute combinations, and deterministically derives usage states. It also supports conditional verification and revision when the configured verifier identifies conflicts between an initial response and the structured memory judgments.

- **PROPOSED [INTRO-C04]: We design a systematic empirical and diagnostic evaluation.** The provisional evaluation scope spans models, retrieval and memory baselines, three evaluation dimensions, six benchmark categories, component ablations, and case-level diagnostic analyses. No authoritative result source is currently registered; TODO-EVIDENCE: the final paper should replace this provisional statement with "We conduct..." and supported findings only after human-designated sources establish the relevant results.

Human decisions required:

- TODO-HUMAN-DECISION: confirm the exact expansion of `CADMR` before an expanded form appears in manuscript prose.
- The four contribution categories are approved as the working structure: problem formulation, CADMR-Bench, CADMR framework, and empirical and diagnostic evaluation.
- TODO-HUMAN-DECISION: approve or revise the final wording of the four individual contribution claims.
- TODO-HUMAN-DECISION: confirm whether empirical findings are sufficiently mature to state as results or should remain framed as an evaluation plan.

Next recommended task:

`INTRO-T07`: Merge Introduction, contingent on successful strict workflow validation and satisfied dependencies.
