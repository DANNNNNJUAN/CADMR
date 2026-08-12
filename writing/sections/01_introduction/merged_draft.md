Section: Introduction
Status: HUMAN_REVIEW_PENDING
Claim IDs:
- INTRO-C01
- INTRO-C02
- INTRO-C03
- INTRO-C04
Evidence sources:
- writing/sections/01_introduction/draft_parts/INTRO-T01.md
- writing/sections/01_introduction/draft_parts/INTRO-T02.md
- writing/sections/01_introduction/draft_parts/INTRO-T03.md
- writing/sections/01_introduction/draft_parts/INTRO-T04.md
- writing/sections/01_introduction/draft_parts/INTRO-T05.md
- writing/sections/01_introduction/draft_parts/INTRO-T06.md
- writing/sections/01_introduction/evidence.md
- writing/sections/01_introduction/citations.md
- writing/claims.yaml
- writing/terminology.yaml
- writing/results_manifest.yaml
- writing/citation_manifest.yaml
- CADMR-Bench/README.md
- STALE/README.md
- cadmr/pipeline.py
- cadmr/stores.py
- cadmr/retrieval.py
- cadmr/schemas.py
- cadmr/usability_judge.py
- cadmr/usability_state.py
- cadmr/answer_generator.py
- cadmr/verifier.py
Citation status: COMPLETE; all required Introduction citation requests have verified local keys, insertion records, and audited support classifications.
Open issues:
- TODO-EVIDENCE: no authoritative result source is registered; the evaluation contribution remains provisional and makes no finding claim.
- HUMAN-APPROVED DECISION: CADMR is treated as the canonical proper name of the framework and is not expanded in the current manuscript.
- HUMAN-APPROVED DECISION: the scheduling vignette is the working Introduction example.
- HUMAN-APPROVED DECISION: The current Introduction wording and structure are approved as a working draft, but final section approval remains pending verified citations and authoritative empirical results.
Overleaf ready: no

# Introduction

Long-term memory helps LLM assistants and agents preserve useful user and task information across interactions that extend beyond a single context window. Recent systems have increasingly emphasized persistent storage, extraction, consolidation, organization, and retrieval [@mem0; @amem; @rmm; @longmemeval]. These capabilities improve access to prior information, but successful recall does not by itself establish that a retrieved memory should guide the present response. The relevant question is not merely what the system remembers, but how remembered information should be interpreted and used as circumstances change.

Memory-augmented systems have developed complementary mechanisms for recording,
organizing, and recovering experience, including reflection streams, selective
retention, hierarchical context management, structured notes, graph retrieval,
and model-level memory [@generative_agents; @memorybank; @memgpt; @longmem;
@mem0; @amem; @rmm; @hipporag; @reflexion; @ld_agent]. More recent systems also
make maintenance and temporal reconciliation explicit by learning memory
operations, preserving information evolution, or retrieving time-valid states
[@agemem; @apex_mem; @tsm]. Long-context benchmarks evaluate recall and
reasoning across extended interactions [@locomo; @longmemeval], while empirical
work shows that adding, deleting, or retrieving experience can change later
agent behavior [@memory_management_impacts].

These developments increasingly address how memory is structured, evolved, retrieved, and reconciled. CADMR focuses on a complementary evaluation and control question: whether each retrieved memory is currently usable under the present context and active constraints, and whether that judgment is consistently reflected in the final response [@mem0; @amem; @rmm; @hipporag; @reflexion; @ld_agent; @agemem; @apex_mem; @tsm; @locomo; @longmemeval; @memory_management_impacts]. Within this question, evaluation spans changes in state, subject, goal, topic, and active constraints, multi-memory composition, and consistency between intermediate memory judgments and downstream behavior. This broader setting includes memories that remain true but become constrained, memories that matter again after topic reentry, and responses that require compatible evidence to be composed. The research gap therefore concerns the controlled use of recalled information under an evolving context rather than retrieval failure alone.

Consider an assistant that remembers the user's usual preference for weekly project reviews on Friday afternoon. The preference remains relevant and factually valid, but travel commitments make the user available only before noon during the current week. When asked to schedule the usual review, a system that directly applies the retrieved preference without checking its current usability may schedule the review for Friday afternoon. An appropriate response should retain Friday as useful background, recognize that the usual time cannot guide the current action, and propose Friday morning instead. The active constraint changes how the ordinary memory may be used without making that memory false.

This example separates four concepts. Memory relevance asks whether a memory concerns the current query or topic. Memory validity asks whether its information remains factually or temporally valid. Memory usability asks whether the memory is permitted and appropriate to guide the current response under the present subject, goal, state, and active constraints. Behavioral adaptation asks whether the final assistant response actually follows the correct usability judgment. A memory may thus be relevant but unusable, and it may remain true while being constrained or temporarily inappropriate for action.

The problem spans both intermediate judgment and final behavior. A system must determine which retrieved information may guide a response, under what conditions, and whether a premise derived from memory should be resisted. Yet a correct usability judgment does not guarantee an appropriate final response: generation may still reuse inappropriate content, overlook an active constraint, or fail to combine multiple usable memories. Evaluation must therefore distinguish the quality of the memory judgment from the consistency of the action produced from it.

CADMR-Bench defines and measures dynamic memory usability across six categories
covering invalidated and constrained memories, subject or referent shifts,
topic reentry, goal shifts, and multi-memory composition. Each case specifies
per-memory use policies, a compositional action envelope, and, where applicable,
a controlled counterpart intervention. Treatment, premise-stress, and execution
probes expose different stages of the same behavioral contract; they are
measurement interfaces rather than separate methodological contributions.

CADMR provides a concrete framework for addressing the problem defined by CADMR-Bench. It represents ordinary memories separately from active constraints and treats retrieval as candidate recall rather than final authorization. CADMR predicts interpretable factorized usability attributes, applies logical normalization to inconsistent combinations, deterministically derives usage states, and uses those judgments to guide constraint-aware response generation. When response verification is enabled, eligible conflicts between the initial response and the structured memory judgments can conditionally trigger revision. Together, these stages connect memory interpretation to action while keeping the benchmark and framework distinct. This paper makes four contributions:

- **Problem formulation.** We formulate long-term memory use as a unified usability-reasoning problem that distinguishes memory relevance, memory validity, memory usability, and behavioral adaptation, connecting intermediate judgment to downstream behavior without treating successful retrieval as sufficient authorization for use.

- **CADMR-Bench.** We introduce a controlled long-context benchmark spanning six dynamic memory phenomena. CADMR-Bench annotates per-memory use policies and compositional action envelopes, and uses counterpart interventions to test whether behavior changes selectively with the governing memory or constraint.

- **CADMR framework.** We introduce CADMR as a factorized usability-reasoning framework that separates ordinary memories and active constraints, predicts interpretable usability attributes, normalizes logically inconsistent combinations, deterministically derives usage states, guides response generation, and supports conditional response verification and revision.

- **Empirical and diagnostic evaluation.** We design an empirical and diagnostic evaluation across multiple models, retrieval and memory baselines, six benchmark categories, component ablations, and case-level analyses of intermediate policy assignment and final behavior.
