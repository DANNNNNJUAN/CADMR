# CADMR Positioning Matrix

Status: INTERNAL EVIDENCE AID. This matrix supports RW-T04 and the later Related Work merge; it is not a manuscript table.

## Value Legend

- `YES`: directly and centrally supported by the primary source.
- `PARTIAL`: directly related but narrower, indirect, or not exposed as the same construct.
- `NO`: excluded by the documented task design. No close-comparator cell currently requires this value.
- `UNCLEAR`: primary-source evidence is insufficient for a positive or negative determination.
- `NOT_APPLICABLE`: the dimension does not apply to the work's research target.

## Closest-Comparator Positioning Matrix

| Work | Work type | Primary research target | Memory lifecycle management | Temporal/state evolution | Conflict or invalidation | Evolving personalization | Active constraints | Intermediate judgment | Premise resistance | Final response/action | Judgment-to-action relationship | Main observable output | Direct overlap with CADMR | Complementary distinction | Safe manuscript positioning | Prohibited claim | Citation key | Evidence status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| STALE | Benchmark and prototype system | Implicitly invalidated conversational memory | PARTIAL | YES | YES | NOT_APPLICABLE | PARTIAL | YES | YES | YES | PARTIAL | State Resolution, Premise Resistance, and Implicit Policy Adaptation outputs | Invalidation, misleading premises, and downstream adaptation | Concentrates on implicit conflict rather than the broader set of relevance, validity, constraint, topic, goal, and composition cases | STALE directly evaluates invalidated memory, premise resistance, and behavioral adaptation; CADMR-Bench organizes these concerns with broader current-usability cases and explicit judgment-to-action probes. | Prior benchmarks do not evaluate invalidation or behavioral adaptation. | `stale` | VERIFIED |
| Mem2ActBench | Benchmark | Applying persistent memory to underspecified tool tasks | PARTIAL | YES | PARTIAL | PARTIAL | UNCLEAR | PARTIAL | NOT_APPLICABLE | YES | PARTIAL | Tool selection and parameter correctness | Downstream use of remembered preferences and task state | Evaluates executable action grounding rather than explicit usability-state resolution | Mem2ActBench evaluates memory-supported tool action; CADMR-Bench additionally examines whether memory should guide the action under the current context. | Existing benchmarks evaluate retrieval but not action. | `mem2actbench` | VERIFIED |
| PersonaMem | Benchmark | Dynamic profile inference and current personalized responses | PARTIAL | YES | PARTIAL | YES | UNCLEAR | PARTIAL | NOT_APPLICABLE | YES | PARTIAL | Current-profile-aligned response selection | Evolving state and response alignment | Centers profile evolution rather than separately represented active constraints and memory-usability labels | PersonaMem evaluates evolving profiles and responses aligned with the current profile state; explicit CADMR-style active-constraint handling remains unclear. | PersonaMem cannot reason about constraints or changing state. | `personamem` | VERIFIED |
| MemoryAgentBench | Benchmark | Core competencies of incremental memory agents | YES | YES | YES | NOT_APPLICABLE | UNCLEAR | PARTIAL | NOT_APPLICABLE | PARTIAL | PARTIAL | Competency-specific accuracy and recall | Updating, selective forgetting, long-range integration, and incremental interaction | Separates memory competencies rather than current usability and final-behavior consistency | MemoryAgentBench evaluates update, forgetting, and incremental interaction; CADMR-Bench studies a different organization around current usability and downstream behavior. | Prior benchmarks do not evaluate updates or forgetting. | `memoryagentbench` | VERIFIED |
| EverMemBench | Benchmark | Long-horizon collaborative conversational memory | PARTIAL | YES | PARTIAL | YES | UNCLEAR | PARTIAL | NOT_APPLICABLE | PARTIAL | PARTIAL | QA across recall, memory awareness, and profile understanding | Evolving multi-person state, cross-topic interaction, and intermediate awareness | Focuses collaborative attribution, awareness, and profiles rather than explicit usability authorization | EverMemBench evaluates evolving multi-person and multi-group memory, memory awareness, and profile understanding; CADMR-Bench targets a complementary current-usability relationship. | Multi-person or evolving memory has not been evaluated previously. | `evermembench` | VERIFIED ARXIV |
| Evo-Memory | Benchmark and framework | Test-time evolution through streaming experience reuse | YES | YES | PARTIAL | NOT_APPLICABLE | UNCLEAR | PARTIAL | NOT_APPLICABLE | YES | PARTIAL | Task success, progress, efficiency, and memory-operation traces | Streaming retrieval, integration, update, and behavior | Evaluates cross-task experience evolution rather than explicit per-memory usability under active constraints | Evo-Memory evaluates streaming retrieval, experience integration, and update; CADMR addresses whether recalled information is currently usable for a particular response. | Existing work does not evaluate streaming memory or experience reuse. | `evo_memory` | VERIFIED ARXIV |
| APEX-MEM | Memory system | Temporally grounded conversational memory and query-time conflict resolution | YES | YES | YES | PARTIAL | UNCLEAR | PARTIAL | UNCLEAR | PARTIAL | PARTIAL | Resolved memory summary and downstream response context | Preserved information evolution and conflict reconciliation | Resolves temporal conflicts inside a memory system rather than benchmarking the complete judgment-to-action relationship | APEX-MEM preserves information evolution and resolves conflicting information at query time; CADMR makes current usability and downstream consistency explicit evaluation targets. | Prior systems do not resolve memory conflicts. | `apex_mem` | VERIFIED |
| TSM | Memory system | Time-valid retrieval from evolving persistent states | YES | YES | PARTIAL | YES | UNCLEAR | PARTIAL | UNCLEAR | PARTIAL | PARTIAL | Temporally filtered context and response quality | Temporal validity, evolving topics/personas, and response conditioning | Temporal appropriateness is one input to usability rather than the whole usability judgment | TSM retrieves temporally appropriate persistent states; CADMR considers temporal validity together with relevance and active constraints before evaluating final behavior. | Temporal validity has not been studied in prior memory systems. | `tsm` | VERIFIED |
| How Memory Management Impacts LLM Agents | Empirical study | Behavioral effects of memory addition, deletion, and retrieved experience | YES | PARTIAL | PARTIAL | NOT_APPLICABLE | NOT_APPLICABLE | PARTIAL | NOT_APPLICABLE | YES | PARTIAL | Execution similarity and task performance under memory interventions | Memory quality and downstream behavioral effects | Studies experience quality and replay rather than explicit current-usability states | Memory-management research shows that stored and retrieved experience can shape later execution; CADMR examines the structured judgment that should mediate such use. | Prior work does not study how memory affects behavior. | `memory_management_impacts` | VERIFIED |
| PersonaAgent | Memory-action system | Personalized memory and action alignment | YES | YES | PARTIAL | YES | UNCLEAR | PARTIAL | UNCLEAR | YES | PARTIAL | Personalized action and task outcomes | Personalized memory connected to tools and user-facing action | Implements memory-action integration rather than an explicit benchmark of usability judgment consistency | PersonaAgent links personalized memory and action modules; CADMR focuses on whether each retrieved memory is currently permitted to guide behavior and whether behavior follows that judgment. | No prior system connects personalized memory to action. | `personaagent` | VERIFIED |
| CADMR-Bench and CADMR | Project benchmark and framework | Dynamic memory usability and judgment-to-action consistency | PARTIAL | YES | YES | PARTIAL | YES | YES | YES | YES | YES | Usability Resolution, Premise Resistance, Action Adaptation, usage states, and response verification | Reference row | Separately represents ordinary memory and active constraints and evaluates both intermediate judgment and final behavior | CADMR makes active constraints explicit in its task and system representation and evaluates intermediate memory judgment separately from final behavior. | CADMR is the first or sole framework to organize these capabilities jointly. | NOT_APPLICABLE | VERIFIED REPOSITORY |

## Primary-Source Evidence Notes for YES and PARTIAL Cells

- **STALE (`stale`)**: later evidence invalidates earlier memory; State Resolution exposes an intermediate assessment, Premise Resistance tests misleading assumptions, and Implicit Policy Adaptation evaluates downstream behavior. Type-II propagated conflicts provide partial constraint-like restriction, but the paper does not establish a separate ordinary-memory/active-constraint representation.
- **Mem2ActBench (`mem2actbench`)**: persistent histories contain evolving preferences and task states; agents must retrieve and apply them to tool selection and parameter grounding. Retrieval/application analysis gives partial intermediate evidence, but explicit usability labels and active-constraint separation are not established.
- **PersonaMem (`personamem`)**: static and dynamic profile attributes evolve across sessions, and responses are selected against the current profile state. Preference supersession gives partial conflict and lifecycle coverage; profile inference provides partial intermediate evidence. Explicit active constraints remain unclear.
- **MemoryAgentBench (`memoryagentbench`)**: accurate retrieval, test-time learning, long-range understanding, and selective forgetting are evaluated in incremental multi-turn interaction. Fact consolidation and forgetting directly cover update and invalidation-like revision; competency separation provides partial intermediate evidence rather than an explicit usability judgment.
- **EverMemBench (`evermembench`)**: multi-party and multi-group histories include cross-topic interaction and evolving decisions; fine-grained recall, memory awareness, and profile understanding are directly evaluated. Decision revisions provide partial conflict coverage, while response and judgment-to-action coverage remain narrower. The verified source is the arXiv preprint.
- **Evo-Memory (`evo_memory`)**: sequential task streams require experience retrieval, integration, reuse, and memory update during deployment. Memory operations expose intermediate process evidence and task metrics expose final behavior; conflict handling is partial because invalidation is not the central target.
- **APEX-MEM (`apex_mem`)**: a non-overwriting temporal property graph preserves revisions and contradictions, and a retrieval agent resolves conflicts at query time to produce a compact memory summary. Response integration and intermediate assessment are partial because the cited work does not separately benchmark CADMR-style usability labels and final consistency.
- **TSM (`tsm`)**: semantic-time organization, persistent topics/personas, periodic update, and temporal filtering directly support lifecycle, state evolution, personalization, and time-valid retrieval. Conflict, intermediate judgment, and response integration are partial because temporal filtering is narrower than general usability resolution.
- **How Memory Management Impacts LLM Agents (`memory_management_impacts`)**: controlled addition/deletion changes an evolving memory bank, retrieved-record similarity is associated with later execution similarity, and noisy or misaligned experience can affect task behavior. Intermediate evidence concerns retrieval and experience quality rather than usability.
- **PersonaAgent (`personaagent`)**: episodic and semantic personalized memories inform a personalized action module; action outcomes and recent interactions refine memory/persona state. Update, personalization, and final action are direct; conflict handling and intermediate judgment are partial, and active-constraint separation remains unclear.
- **CADMR-Bench and CADMR**: repository evidence separates ordinary memories and active constraints, judges factorized usability attributes, derives usage states, evaluates Usability Resolution, Premise Resistance, and Action Adaptation, and conditionally verifies/revises responses. General memory lifecycle management and evolving personalization are partial because they are not the primary research target. Sources: `CADMR-Bench/README.md`, `cadmr/stores.py`, `cadmr/usability_judge.py`, `cadmr/usability_state.py`, `cadmr/pipeline.py`, and `cadmr/verifier.py`.

## Active-Constraint Audit

| Work | Constraints explicit | Distinct from ordinary memory | Can restrict otherwise valid memory | Directly evaluated | Overall evidence | Boundary note |
|---|---|---|---|---|---|---|
| STALE | PARTIAL | UNCLEAR | PARTIAL | PARTIAL | PARTIAL | Propagated invalidation can make an older memory inappropriate, but separate constraint representation is not established. |
| Mem2ActBench | PARTIAL | UNCLEAR | PARTIAL | PARTIAL | PARTIAL | Historical preferences and requirements constrain tool arguments; CADMR-style active-constraint separation is unclear. |
| PersonaMem | PARTIAL | UNCLEAR | PARTIAL | PARTIAL | PARTIAL | Current profile state can supersede earlier preferences; a distinct active-constraint construct is not established. |
| MemoryAgentBench | UNCLEAR | UNCLEAR | PARTIAL | PARTIAL | PARTIAL | Selective forgetting revises retained information, but response-level active constraints are not the evaluation target. |
| EverMemBench | PARTIAL | UNCLEAR | PARTIAL | PARTIAL | PARTIAL | Evolving decisions and collaborative context can restrict current answers; separate constraint representation is unclear. |
| Evo-Memory | UNCLEAR | UNCLEAR | PARTIAL | PARTIAL | PARTIAL | Experience is updated across streams, but explicit restrictions on otherwise valid memories are not isolated. |
| APEX-MEM | PARTIAL | UNCLEAR | YES | PARTIAL | PARTIAL | Revisions and contradictions alter query-time resolution; active constraints are not represented as a verified separate store. |
| TSM | PARTIAL | UNCLEAR | PARTIAL | PARTIAL | PARTIAL | Query time filters persistent state, but temporal appropriateness is narrower than explicit active constraints. |
| Memory-management study | PARTIAL | NOT_APPLICABLE | UNCLEAR | PARTIAL | PARTIAL | Memory-resource and task-shift conditions are experimental constraints, not verified response-level active constraints. |
| PersonaAgent | PARTIAL | UNCLEAR | PARTIAL | PARTIAL | PARTIAL | Preferences and intentions guide action, while explicit separation from ordinary memory remains unclear. |
| CADMR-Bench and CADMR | YES | YES | YES | YES | YES | Active constraints are separately represented and can limit how an otherwise relevant memory guides behavior. |

Safe summary: **CADMR makes active constraints an explicit part of its task and system representation.** This positive project description does not assert that every comparator lacks constraint reasoning.

## Judgment-to-Action Audit

| Work | Intermediate memory assessment | Final response evaluated | Tool action evaluated | State/profile selection | Explicit consistency link | Audit conclusion |
|---|---|---|---|---|---|---|
| STALE | YES | YES | NOT_APPLICABLE | YES | PARTIAL | Separate probes expose judgment and behavior, but broader active-constraint and composition consistency is not the sole target. |
| Mem2ActBench | PARTIAL | YES | YES | PARTIAL | PARTIAL | Retrieval/application and action outputs are analyzed without requiring explicit usability-state prediction. |
| PersonaMem | PARTIAL | YES | NOT_APPLICABLE | YES | PARTIAL | Current-profile inference and response alignment are evaluated, not CADMR usage states. |
| MemoryAgentBench | PARTIAL | PARTIAL | NOT_APPLICABLE | NOT_APPLICABLE | PARTIAL | Competency-specific outputs expose stages but do not directly test usability-to-response consistency. |
| EverMemBench | PARTIAL | PARTIAL | NOT_APPLICABLE | YES | PARTIAL | Memory awareness and profile outputs provide intermediate evidence; final consistency is narrower than CADMR's organization. |
| Evo-Memory | PARTIAL | YES | PARTIAL | NOT_APPLICABLE | PARTIAL | Memory-operation traces and task outcomes expose process and behavior across streams. |
| APEX-MEM | PARTIAL | PARTIAL | NOT_APPLICABLE | PARTIAL | PARTIAL | Conflict resolution yields a memory summary used downstream, without a separate consistency benchmark. |
| TSM | PARTIAL | PARTIAL | NOT_APPLICABLE | YES | PARTIAL | Temporal filtering precedes response generation, but explicit judgment-to-action consistency is not separately scored. |
| Memory-management study | PARTIAL | YES | PARTIAL | NOT_APPLICABLE | PARTIAL | Retrieved-experience properties are related to execution behavior, without explicit usability labels. |
| PersonaAgent | PARTIAL | YES | YES | YES | PARTIAL | Personalized memory influences action, but explicit usability judgment consistency is not separately evaluated. |
| CADMR-Bench and CADMR | YES | YES | NOT_APPLICABLE | YES | YES | Intermediate usability and final behavior are separately probed and evaluated together. |

## Safe Positioning Claim Registry

| ID | Exact wording | Claim type | Supporting citation keys | Support strength | Manuscript destination | Safe to retain | Caveat |
|---|---|---|---|---|---|---|---|
| RW-POS-01 | Prior work increasingly addresses how memories are constructed, organized, updated, retrieved, reflected upon, and reconciled over time. | SYNTHESIS | `generative_agents`, `memorybank`, `memgpt`, `longmem`, `mem0`, `amem`, `rmm`, `hipporag`, `reflexion`, `ld_agent`, `agemem`, `apex_mem`, `tsm` | STRONG REPRESENTATIVE | Section 2.1 | YES | Describe a representative trend, not an exhaustive field-wide chronology. |
| RW-POS-02 | Existing benchmarks evaluate complementary aspects of long-term memory, including recall, updating, forgetting, evolving profiles, invalidation, and memory-supported action. | SYNTHESIS | `locomo`, `longmemeval`, `stale`, `mem2actbench`, `personamem`, `membench`, `memoryagentbench`, `minerva_memory`, `locco`, `evermembench`, `evo_memory` | STRONG REPRESENTATIVE | Section 2.2 | YES | Preserve direct acknowledgements of each overlapping capability. |
| RW-POS-03 | CADMR-Bench organizes current usability, premise resistance, and judgment-to-action consistency within one evaluation framework. | COMPARATIVE | `stale`, `mem2actbench`, `personamem`, `memoryagentbench`, `evermembench`, `evo_memory` plus repository evidence | STRONG FOR PROJECT DESCRIPTION; PARTIAL FOR EXHAUSTIVE COMPARISON | Section 2.2 or 2.3 | YES | Positive description of CADMR-Bench; do not add first, sole, or absence wording. |
| RW-POS-04 | CADMR explicitly separates ordinary memory from active constraints and evaluates whether final behavior follows the resulting usability judgment. | DIRECT | repository evidence; no external citation key | STRONG REPOSITORY | Section 2.3 | YES | Do not infer that prior systems cannot represent constraints or connect memory to behavior. |
| RW-POS-05 | CADMR is the first or only benchmark to jointly evaluate these capabilities. | NOVELTY_SENSITIVE | none sufficient | INSUFFICIENT | PROHIBITED | BLOCKED | Requires exhaustive evidence and explicit human approval; must not enter manuscript prose. |

## Required Acknowledgements

- STALE: invalidated memory, premise resistance, and behavioral adaptation.
- Mem2ActBench: downstream memory-supported tool action.
- PersonaMem: evolving profiles and current-profile response alignment.
- MemoryAgentBench: update, forgetting, and incremental interaction.
- EverMemBench: evolving multi-person and multi-group memory.
- Evo-Memory: streaming retrieval, integration, and update.
- APEX-MEM: preservation of temporal evolution and query-time conflict resolution.
- TSM: retrieval of temporally appropriate persistent states.
- How Memory Management Impacts LLM Agents: downstream effects of stored and retrieved experience.
- PersonaAgent: personalized memory connected to action modules.

## Issue and Novelty Audit

- BLOCKING: `RW-POS-05` and equivalent first/only/sole joint-evaluation claims are unsupported and prohibited.
- MAJOR: Any statement that prior work omits behavioral adaptation, temporal change, invalidation, conflict handling, action, update, forgetting, or evolving profiles would contradict verified sources.
- MAJOR: Active-constraint absence claims are unsupported for close comparators; use `UNCLEAR` and positive CADMR description.
- MINOR: RW-T02 and RW-T03 contain related judgment-to-action transitions that should be consolidated during merge.
- MINOR: PersonaAgent can fit Sections 2.1 or 2.3; use it primarily in 2.3 to avoid architecture repetition.
- STYLE: Keep the full matrices internal and translate them into selective synthesis rather than cell-by-cell narration.
- TERMINOLOGY: Use `current usability`, `active constraint`, `intermediate memory judgment`, `behavioral adaptation`, `Premise Resistance`, and `Action Adaptation` as defined in `writing/terminology.yaml`.

## Evidence Provenance

All prior-work rows derive from verified local primary PDFs and registered citation metadata. No capability classification is inferred from a title alone. `UNCLEAR` is used wherever the primary source does not directly support either a positive or negative conclusion.
