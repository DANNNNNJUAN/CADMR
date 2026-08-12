# Related Work Evidence

## RW-T01 Scope

Task: `RW-T01 — Memory system literature synthesis`

Evidence status: VERIFIED FOR RW-T01. This inventory covers the 13 memory-system papers used by the task. It does not complete the benchmark or conflict-and-behavior evidence required by RW-T02 and RW-T03.

## Theme 1: Memory Construction and Lifecycle Management

- `generative_agents` — natural-language memory stream; observation capture; retrieval using recency, importance, and relevance; reflections and plans written back to memory. Source: `references/papers/generative_agents.pdf`.
- `memorybank` — dialogue records, hierarchical event summaries, user portraits, embedding-based retrieval, and forgetting-curve retention/updating. Source: `references/papers/memorybank.pdf`.
- `memgpt` — main and external context, recall and archival storage, self-directed memory editing, paging, and search. Source: `references/papers/memgpt.pdf`.
- `longmem` — frozen memory encoder, trainable residual SideNet, cached attention key-value memory, token-to-chunk retrieval, and memory fusion. Source: `references/papers/longmem.pdf`.
- `mem0` — extraction, consolidation, vector retrieval, update operations, and graph memory. Source: `references/papers/mem0.pdf`.
- `amem` — Zettelkasten-inspired structured notes, generated attributes, links, and updates to related memories. Source: `references/papers/amem.pdf`.
- `rmm` — prospective reflection for multi-granularity organization and retrospective reflection for evidence-based retrieval refinement. Source: `references/papers/rmm.pdf`.

## Theme 2: Structured, Reflective, and Personalized Memory

- `hipporag` — knowledge-graph organization, integration of new passages, Personalized PageRank, and multi-hop associative retrieval. Source: `references/papers/hipporag.pdf`.
- `reflexion` — verbal feedback encoded as natural-language reflections in an episodic memory buffer and reused in later trials. Source: `references/papers/reflexion.pdf`.
- `ld_agent` — event perception, separate short- and long-term memory banks, topic-based retrieval, and dynamic user and agent personas. Source: `references/papers/ld_agent.pdf`.
- `generative_agents`, `memorybank`, `mem0`, `amem`, and `rmm` also contribute direct evidence to this theme through reflection, portraits, graph organization, linked notes, and reflective retrieval.

## Theme 3: Temporal Evolution and Conflict-Aware Memory

- `agemem` — learned coordination of short- and long-term memory through store, retrieve, update, summarize, and discard actions. Source: `references/papers/agemem.pdf`.
- `apex_mem` — temporally grounded entity-event property graph, non-overwriting append storage, preservation of revisions and contradictions, and query-time conflict resolution. Source: `references/papers/apex_mem.pdf`.
- `tsm` — semantic timeline, atomic episodic memory, durative topics and personas, periodic update, dense retrieval, and temporal filtering for time-valid and duration-consistent context. Source: `references/papers/tsm.pdf`.

## Cross-Paper Synthesis Evidence

- Lifecycle synthesis: the cited systems jointly show that extraction, storage, consolidation, summarization, paging, updating, retention, and discarding affect which memories become available to later reasoning.
- Structured-memory synthesis: graphs, linked notes, reflection buffers, topic indexes, and personas preserve relations or abstractions beyond independently ranked text fragments.
- Temporal synthesis: AgeMem, APEX-MEM, and TSM address different parts of memory evolution through learned maintenance, preservation and reconciliation of revisions, and semantic-time retrieval.
- CADMR positioning: prior systems increasingly address memory construction, organization, updating, retrieval, reflection, temporal state, conflict handling, and response integration. CADMR is positioned as a complementary current-usability and judgment-to-action layer, not as evidence that these capabilities are absent from prior work.

## Evidence Classification

- DIRECT: paper-specific architecture, representation, update, retrieval, reflection, temporal, conflict, or response-integration descriptions grounded in the corresponding local primary PDF.
- SYNTHESIS: statements combining directly supported design choices across two or more papers.
- CADMR POSITIONING: project-level interpretation connecting the verified synthesis to current memory usability and final-response consistency.

## Result Sources

Not applicable to RW-T01. The task reports no CADMR or prior-system result values.

## Dataset Statistics

Not applicable to RW-T01.

## Remaining Evidence

- RW-T02 benchmark evidence is now incorporated into `draft_parts/RW-T02.md` using the verified local primary sources recorded below.
- RW-T03 conflict, memory-quality, utilization, personalization, and behavioral-adaptation evidence is now incorporated into `draft_parts/RW-T03.md`.
- TODO-HUMAN-DECISION: final system coverage and compression remain subject to Related Work merge and review.

## Conflicts

None recorded for RW-T01. LongMem's “memory staleness” is explicitly treated as cached-representation drift rather than factual or temporal invalidity.

## Pre-Drafting Literature Expansion (2026-07-29)

Scope: evidence preparation only. This expansion does not create manuscript prose and does not alter task or section state.

### Newly Verified Benchmark Evidence

- `mem2actbench` — persistent histories, fact-evolution chains, and memory-dependent tool selection/parameter grounding. Taxonomy: `TEMPORAL_REASONING`, `KNOWLEDGE_UPDATE`, `ACTION_ADAPTATION`, `TOOL_USE_FROM_MEMORY`; relation: `ACTION_COMPARATOR`. Source: `references/papers/mem2actbench.pdf`.
- `personamem` — dynamic user profiles across multi-session histories and personalized response selection for the current profile state. Taxonomy: `EVOLVING_PROFILE`, `TEMPORAL_REASONING`, `ACTION_ADAPTATION`, `PERSONALIZED_TASK_SUCCESS`; relation: `BENCHMARK_COMPARATOR`. Source: `references/papers/personamem.pdf`.
- `membench` — factual and reflective memory in participation and observation scenarios, evaluated for effectiveness, efficiency, and capacity. Taxonomy: `LONG_TERM_RECALL`, `MULTI_SESSION_REASONING`; relation: `BENCHMARK_COMPARATOR`. Source: `references/papers/membench.pdf`.
- `memoryagentbench` — accurate retrieval, test-time learning, long-range understanding, and selective forgetting in incremental multi-turn interaction. Taxonomy: `LONG_TERM_RECALL`, `KNOWLEDGE_UPDATE`, `SELECTIVE_FORGETTING`, `STREAMING_MEMORY`; relation: `BENCHMARK_COMPARATOR`. Source: `references/papers/memoryagentbench.pdf`.
- `minerva_memory` — programmable atomic and composite memory tests for search, recall, edit, match, compare, and state maintenance. Taxonomy: `MEMORY_EDITING`, `MEMORY_COMPOSITION`; relation: `BENCHMARK_COMPARATOR`. Source: `references/papers/minerva_memory.pdf`.
- `locco` — chronological conversation retention, memory decay, rehearsal, and category-dependent persistence. Taxonomy: `LONG_TERM_RECALL`, `TEMPORAL_REASONING`, `MEMORY_RETENTION`; relation: `BENCHMARK_COMPARATOR`. Source: `references/papers/locco.pdf`.
- `evermembench` — multi-party, multi-group, cross-topic histories with evolving decisions, memory awareness, and profile understanding. Taxonomy: `MULTI_PERSON_MEMORY`, `MEMORY_AWARENESS`, `TEMPORAL_REASONING`, `EVOLVING_PROFILE`; relation: `BENCHMARK_COMPARATOR`. Source: `references/papers/evermembench.pdf`.
- `evo_memory` — sequential task streams that require experience retrieval, reuse, integration, and memory update during deployment. Taxonomy: `STREAMING_MEMORY`, `KNOWLEDGE_UPDATE`, `LEARNED_MEMORY_OPERATIONS`; relation: `PARTIALLY_OVERLAPPING`. Source: `references/papers/evo_memory.pdf`.

### Newly Verified Utilization and Behavior Evidence

- `personalens` — personalization, response quality, and task success in task-oriented conversational assistance. Taxonomy: `PERSONALIZED_MEMORY`, `RESPONSE_INTEGRATION`, `PERSONALIZED_TASK_SUCCESS`; relation: `ACTION_COMPARATOR`. Source: `references/papers/personalens.pdf`.
- `evolving_conditional_memory` — construction, retrieval, and use of evolving personalized records, including learning personalized knowledge and user feedback. Taxonomy: `MEMORY_EXTRACTION`, `MEMORY_UPDATE`, `PERSONALIZED_MEMORY`, `RESPONSE_INTEGRATION`; relation: `SYSTEM_COMPARATOR`. Source: `references/papers/evolving_conditional_memory.pdf`.
- `personaagent` — episodic and semantic personalized memory connected to a personalized action module, with action outcomes feeding memory refinement. Taxonomy: `PERSONALIZED_MEMORY`, `MEMORY_UPDATE`, `TOOL_ACTION_INTEGRATION`; relation: `ACTION_COMPARATOR`. Source: `references/papers/personaagent.pdf`.

### Optional System Papers Retained for Distinct Dimensions

- `memory_r1` is retained because RL-trained `ADD`, `UPDATE`, `DELETE`, and `NOOP` operations add a learned external-memory control dimension. Source: `references/papers/memory_r1.pdf`.
- `lightmem` is retained because it separates lightweight online filtering/retrieval from topic consolidation and offline sleep-time update, adding an explicit efficiency dimension. Source: `references/papers/lightmem.pdf`.
- `hiagent` is retained because subgoal-chunked in-trial working memory adds a long-horizon action dimension distinct from persistent cross-session user memory. Source: `references/papers/hiagent.pdf`.

### Source-to-Statement Classification

- **DIRECT**: every paper-specific mechanism, benchmark capability, task, metric family, author, title, and venue/status statement registered in `writing/citation_manifest.yaml` and `related_work_matrix.md`.
- **SYNTHESIS**: cross-paper themes concerning recall, lifecycle operations, evolving profiles, temporal conflict, personalization, memory-supported action, and streaming experience reuse.
- **CADMR POSITIONING**: CADMR-Bench evaluates the joint interaction among current memory usability, premise resistance, and realization of the judgment in the final response. This is a project-level synthesis and must not be presented as a direct claim by prior papers.

### CADMR Positioning Note

Existing work evaluates or supports different parts of the long-term-memory problem, including recall, memory operations, evolving profiles, temporal change, invalidated memories, personalization, conflict resolution, and memory-supported action. CADMR-Bench focuses on their joint interaction: whether retrieved memories remain usable under the current state and active constraints, whether misleading premises are resisted, and whether the resulting usability judgment is consistently realized in the final response.

This positioning explicitly acknowledges that STALE evaluates invalidated memory, premise resistance, and behavioral adaptation; Mem2ActBench evaluates memory-supported downstream action; PersonaMem evaluates evolving profiles and current personalized responses; temporal and conflict-aware systems model evolving information; and several benchmarks test update, forgetting, editing, or composition. No first, only, unique, comprehensive, or previously unexplored claim is approved.

### Unresolved Evidence

- `CITE-RW-001`: an official ACM/KDD proceedings record for EverMemBench was not available from an authoritative proceedings page; the verified record remains the arXiv preprint.
- `CITE-RW-002`: any exclusivity claim about jointly evaluating CADMR's dimensions is `NOVELTY_SENSITIVE` and unsupported; use complementary-scope wording.
- `CITE-RW-003`: explicit active-constraint handling in PersonaMem is `UNCLEAR`; do not infer it from evolving-profile evaluation.

## RW-T02 Evidence Inventory

Task: `RW-T02 - Memory benchmark literature synthesis`

Evidence status: VERIFIED FOR RW-T02. All paper-specific benchmark descriptions are grounded in verified local primary PDFs. Cross-benchmark comparisons are classified as synthesis, and CADMR-Bench scope is classified as project positioning.

### Long-Term Recall and Multi-Session Reasoning

- `locomo`: extended multi-session conversations; question answering, event summarization, and dialogue generation; factual, multi-hop, and temporal dependencies. Source: `references/papers/locomo.pdf`.
- `longmemeval`: information extraction, multi-session reasoning, temporal reasoning, knowledge updates, abstention, and separate indexing/retrieval/reading analysis. Source: `references/papers/longmemeval.pdf`.
- `locco`: chronological retention and decay, rehearsal, and category-dependent persistence. Source: `references/papers/locco.pdf`.
- `membench`: factual and reflective memory, participation and observation settings, and effectiveness, efficiency, and capacity metrics. Source: `references/papers/membench.pdf`.

### Memory Operations and Evolving Memory

- `minerva_memory`: programmable atomic search, recall, edit, match, compare, and stateful operations plus composite tests. Source: `references/papers/minerva_memory.pdf`.
- `memoryagentbench`: accurate retrieval, test-time learning, long-range understanding, selective forgetting, and incremental multi-turn interaction. Source: `references/papers/memoryagentbench.pdf`.
- `evermembench`: multi-party and multi-group dialogue, cross-topic interaction, evolving decisions, fine-grained recall, memory awareness, and profile understanding. Source: `references/papers/evermembench.pdf`. Publication status remains arXiv preprint.
- `evo_memory`: sequential task streams requiring experience retrieval, reuse, integration, and update during deployment. Source: `references/papers/evo_memory.pdf`.

### Current State and Downstream Behavior

- `stale`: invalidated memories with separate State Resolution, Premise Resistance, and Implicit Policy Adaptation probes. Source: `references/papers/stale.pdf`.
- `personamem`: dynamic profiles across multi-session histories and response selection aligned with the current profile state. Source: `references/papers/personamem.pdf`. Explicit active-constraint handling is not established.
- `mem2actbench`: persistent histories and memory-dependent tool selection and parameter grounding. Source: `references/papers/mem2actbench.pdf`.
- `memory_management_impacts`: controlled memory addition/deletion and the effect of retrieved experiences on later agent execution. Source: `references/papers/memory_management_impacts.pdf`.

### RW-T02 Classification

- DIRECT: benchmark-specific settings, capabilities, probes, operations, and observable outputs.
- SYNTHESIS: comparisons among recall, retention, operations, composition, streaming evolution, profiles, and downstream behavior.
- CADMR POSITIONING: the joint relationship among current memory usability, premise resistance, intermediate judgment, and final response; no exclusivity claim is made.

## RW-T03 Evidence Inventory

Task: `RW-T03 - Conflict, memory quality, utilization, and behavioral adaptation literature synthesis`

Evidence status: VERIFIED FOR RW-T03. All named mechanisms, evaluations, and behavioral targets are supported by verified local primary PDFs. Cross-paper comparisons are synthesis, and the final CADMR relationship is project positioning.

### Memory Quality and Experience-Following Behavior

- `memory_management_impacts`: memory addition and deletion interventions; experience-following behavior; conditional error propagation; misaligned experience replay. Source: `references/papers/memory_management_impacts.pdf`.
- `reflexion`: task feedback converted to verbal reflection, stored in episodic memory, and reused in later trials. Source: `references/papers/reflexion.pdf`.
- `rmm`: prospective reflection for memory organization and retrospective reflection for retrieval refinement based on cited evidence. Source: `references/papers/rmm.pdf`.

### Evolving Personalization and Current Applicability

- `personamem`: evolving user profiles and response selection aligned with the current profile state. Source: `references/papers/personamem.pdf`.
- `personalens`: user preferences, past interactions, situational context, and evaluation of personalization, response quality, and task success. Source: `references/papers/personalens.pdf`.
- `evolving_conditional_memory`: construction, retrieval, and use of personalized records, including dialogue continuation, personalized knowledge, and learning from user feedback. Source: `references/papers/evolving_conditional_memory.pdf`.

### Retrieved Memory and Downstream Action

- `mem2actbench`: memory-dependent tool selection and parameter grounding from persistent histories. Source: `references/papers/mem2actbench.pdf`.
- `personaagent`: episodic and semantic personalized memory connected to personalized action, with action outcomes informing later memory refinement. Source: `references/papers/personaagent.pdf`.
- `stale`: invalidated memory with separate State Resolution, Premise Resistance, and Implicit Policy Adaptation probes. Source: `references/papers/stale.pdf`.

### RW-T03 Classification and Boundaries

- DIRECT: named mechanisms, benchmark probes, personalization outputs, and action integrations attributed to their primary sources.
- SYNTHESIS: distinctions among memory quality, current applicability, utilization, and behavioral adaptation.
- CADMR POSITIONING: the explicit relationship among current memory usability, active constraints, intermediate judgment, and final behavioral consistency.
- Active-constraint handling remains unverified for the personalization and action papers and is not inferred from profiles, situational context, tool use, or action integration.

## RW-T04 Positioning Evidence Inventory

Task: `RW-T04 - CADMR positioning matrix`

Evidence status: VERIFIED FOR ANALYTICAL POSITIONING. The close-comparator matrix uses the verified primary-paper evidence registered for RW-T01 through RW-T03. CADMR rows use verified repository terminology, benchmark documentation, and implementation paths.

- Prior-work matrix source: `writing/sections/02_related_work/related_work_matrix.md` plus the corresponding verified PDFs under `references/papers/`.
- CADMR source: `CADMR-Bench/README.md`, `cadmr/stores.py`, `cadmr/usability_judge.py`, `cadmr/usability_state.py`, `cadmr/pipeline.py`, and `cadmr/verifier.py`.
- Active-constraint audit rule: use `UNCLEAR` rather than an unsupported negative conclusion when the primary source does not establish distinct constraint representation or direct override evaluation.
- Judgment-to-action audit rule: distinguish intermediate assessment, final response, tool action, profile/state selection, and explicit consistency evaluation.
- Novelty rule: first, only, sole, exhaustive, and equivalent absolute joint-evaluation claims are `NOVELTY_SENSITIVE` and blocked.

### Safe Positioning Evidence

- `RW-POS-01`: supported as representative cross-system synthesis by the verified memory-system sources used in RW-T01.
- `RW-POS-02`: supported as representative cross-benchmark synthesis by the verified benchmark sources used in RW-T02.
- `RW-POS-03`: strongly supported as a CADMR-Bench repository description; comparative exhaustiveness is not claimed.
- `RW-POS-04`: directly supported by separate stores, usability judgment, usage-state derivation, and final response evaluation in the repository.
- `RW-POS-05`: blocked; no exhaustive evidence supports an absolute first/only claim.

## RW-T05 Merge Evidence Inventory

Task: `RW-T05 - Merge Related Work`

Evidence status: VERIFIED FOR MERGED DRAFT. The merge uses only claims and source descriptions already grounded in RW-T01 through RW-T04. No new scientific evidence or result claim was introduced.

- Systems synthesis: `draft_parts/RW-T01.md` and the verified system rows in `related_work_matrix.md`.
- Benchmark synthesis: `draft_parts/RW-T02.md` and the verified benchmark rows in `related_work_matrix.md`.
- Utilization and behavioral synthesis: `draft_parts/RW-T03.md`.
- CADMR positioning: safe claims `RW-POS-01` through `RW-POS-04`, supported by `draft_parts/RW-T04.md`, `cadmr_positioning_matrix.md`, CADMR-Bench documentation, and the registered repository implementation paths.
- Active-constraint rule applied during merge: `YES` requires a distinct representation plus direct evaluation; contextual restrictions remain `PARTIAL`, and absent evidence remains `UNCLEAR`.
- Intermediate-evidence rule applied during merge: memory-awareness scores, operation traces, summaries, profile selection, and learned memory operations remain `PARTIAL` unless the cited work explicitly predicts current usability.
- `RW-POS-05` remains blocked. No first, only, sole, exhaustive, or equivalent novelty statement appears in the visible draft.
- Contribution and empirical-result claims are outside RW-T05 and were not added.

The visible merge contains exactly three subsections and retains the required overlap acknowledgements for STALE, Mem2ActBench, PersonaMem, MemoryAgentBench, EverMemBench, Evo-Memory, APEX-MEM, TSM, the memory-management behavior study, and PersonaAgent.
