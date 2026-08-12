Task: RW-T01 — Memory system literature synthesis
Status: COMPLETE
Claim IDs: none; literature synthesis and CADMR positioning
Evidence sources:
- writing/citation_manifest.yaml
- references/references.bib
- references/papers/generative_agents.pdf
- references/papers/memorybank.pdf
- references/papers/memgpt.pdf
- references/papers/longmem.pdf
- references/papers/mem0.pdf
- references/papers/amem.pdf
- references/papers/rmm.pdf
- references/papers/hipporag.pdf
- references/papers/reflexion.pdf
- references/papers/ld_agent.pdf
- references/papers/agemem.pdf
- references/papers/apex_mem.pdf
- references/papers/tsm.pdf
Citation keys: generative_agents; memorybank; memgpt; longmem; mem0; amem; rmm; hipporag; reflexion; ld_agent; agemem; apex_mem; tsm
Open issues:
- The final Related Work ordering remains subject to later section merge and review.
- Benchmark-centered comparison is reserved for RW-T02.

## Draft

### Memory Construction and Lifecycle Management

Long-term memory systems differ in their retrieval algorithms, in what they preserve, and in how stored information changes. Earlier memory-augmented architectures established several lifecycle patterns. Generative Agents records observations in a natural-language memory stream, retrieves entries using recency, importance, and relevance, and writes higher-level reflections and plans back into that stream. MemoryBank stores dialogue records alongside hierarchical event summaries and user portraits, while an updating mechanism inspired by the Ebbinghaus forgetting curve adjusts retention through forgetting and reinforcement. MemGPT instead treats the context window as a managed resource: an agent moves information between main context and external recall or archival storage through self-directed function calls. At the model level, LongMem decouples a frozen memory encoder from a trainable residual reader, caches past attention key-value representations, and retrieves them for subsequent language modeling [@generative_agents; @memorybank; @memgpt; @longmem].

These designs frame memory construction as a selective lifecycle rather than an ever-growing transcript. Their mechanisms cover observation capture, summarization, consolidation, context paging, representation caching, updating, and retention. Later systems make selection and maintenance more explicit. Mem0 extracts candidate memories, consolidates related information, and supports vector and graph-based storage; A-Mem creates structured notes, links related memories, and updates existing notes as new information arrives; and RMM combines prospective reflection for organizing memories at different granularities with retrospective reflection for refining retrieval from cited evidence [@mem0; @amem; @rmm]. Across these systems, retrieval quality depends on upstream decisions about what is represented, merged, retained, or revised, making lifecycle policy part of the reasoning surface rather than a separate storage concern.

### Structured, Reflective, and Personalized Memory

A second line of work increases the structure available for associative recall and experience reuse. HippoRAG builds a knowledge graph from passages and uses Personalized PageRank to connect query concepts through multi-hop associations, positioning graph traversal as an alternative to isolated vector matches. A-Mem and Mem0 likewise use linked or graph-augmented representations, although their construction processes emphasize evolving notes and consolidated conversational memories, respectively [@hipporag; @amem; @mem0]. The shared design choice is to preserve relations among memory units so that retrieval can surface connected evidence rather than independently ranked fragments.

Reflection-oriented systems use stored experience to alter later decisions. Generative Agents recursively derives abstract reflections from observations, whereas Reflexion stores verbal feedback in an episodic memory buffer and reuses it in subsequent trials. RMM applies reflection both before storage organization and during retrieval refinement [@generative_agents; @reflexion; @rmm]. For personalized dialogue, MemoryBank combines retrieved events with evolving user portraits, and LD-Agent coordinates event perception, separate short- and long-term memory banks, topic-based retrieval, and dynamic user and agent personas [@memorybank; @ld_agent]. These approaches show that response integration can draw on more than recalled facts: summaries, reflections, topics, and personas can all mediate how prior experience conditions generation. Their primary aims differ, however, from an explicit decision about whether a retrieved item is permitted and appropriate to guide the present response.

### Temporal Evolution and Conflict-Aware Memory

Recent systems make memory maintenance and temporal interpretation increasingly explicit. AgeMem exposes storage, retrieval, updating, summarization, and discarding as agent actions and learns policies for coordinating short- and long-term memory. APEX-MEM represents dialogue as a temporally grounded entity-event property graph and uses non-overwriting append storage to preserve revisions and contradictions. Its retrieval agent resolves evolving or conflicting information at query time and produces a compact memory summary. TSM organizes atomic and durative memories along semantic time, consolidates temporally continuous information into persistent topics and personas, and applies temporal filtering so retrieved context is time-valid and duration-consistent [@agemem; @apex_mem; @tsm]. Together, these systems address complementary parts of temporal memory: learned lifecycle control, preservation and reconciliation of information evolution, and retrieval aligned with the time implied by a query.

Prior systems therefore increasingly address how memories are constructed, organized, updated, retrieved, reflected upon, and reconciled over time. CADMR focuses on a complementary layer: explicitly determining whether each retrieved memory is currently usable under the present context and active constraints, and whether that judgment is reflected in the final response. This positioning treats retrieval as candidate recall and does not imply that temporal reasoning, conflict handling, constraint sensitivity, or response adaptation are absent from earlier systems. Instead, it separates the quality of memory management from the downstream judgment-to-action consistency that CADMR is designed to evaluate and control.

## Internal Comparison Matrix

This matrix is an internal synthesis aid and is not automatically a manuscript table.

| Work | Memory representation | Construction/update | Organization | Retrieval | Reflection/evolution | Temporal/conflict handling | Response integration | Main focus | Relationship to CADMR | Positioning caveat |
|---|---|---|---|---|---|---|---|---|---|---|
| Generative Agents | Natural-language memory stream of observations, reflections, and plans | Perceptions are recorded; reflections and plans are written back | Ordered stream with timestamps and reflection links | Combined recency, importance, and relevance | Recursive higher-level reflection | Recency is modeled; no dedicated factual-conflict resolver | Retrieved memories inform planning and behavior | Believable simulated-agent behavior | Supplies structured experience candidates and a memory-to-action path | Reflection and planning should not be equated with CADMR-style usability authorization |
| MemoryBank | Dialogue records, hierarchical event summaries, and user portraits | Summarization plus forgetting-curve updating and reinforcement | Layered raw, event-summary, global-summary, and portrait memory | Embedding-based retrieval over stored memories | Portraits and summaries evolve | Time-dependent retention; no dedicated query-time conflict taxonomy | Retrieved memory, portrait, and summaries augment the prompt | Long-term personalized companionship | Provides lifecycle-managed personalized candidates | Selective retention is not the same as present-context usability |
| MemGPT | Main context plus external recall and archival storage | Self-directed function calls edit and move information | Operating-system-inspired memory hierarchy | Timestamp, text, and embedding search with paging | Working context and stored information can be edited | Manages context pressure and tiers rather than explicit factual conflict | Retrieved external information is moved into main context | Virtual context management | Controls candidate availability under bounded context | Hierarchical context management does not by itself decide whether recalled content should guide action |
| LongMem | Cached attention key-value memory with frozen backbone and residual SideNet | Past representations are cached and the memory bank is updated | Decoupled encoder, retriever, and reader | Token-to-chunk retrieval from cached representations | Memory-augmented model adaptation | Addresses representation staleness, not user-state conflict | Retrieved representations are fused into model hidden states | Model-level long-context memory | Offers model-level candidate recall upstream of usability reasoning | Its “memory staleness” concerns representation drift and should not be conflated with factual invalidity |
| Mem0 | Extracted textual memories with optional graph memory | Extraction, consolidation, and memory updates | Vector store and graph-augmented relations | Semantic and graph-supported retrieval | Consolidation evolves stored memory | Supports updates; temporal conflict is not its sole focus | Retrieved memories condition personalized responses | Scalable conversational memory | Supplies constructed and consolidated candidates | System scope should not be reduced to retrieval alone |
| A-Mem | Structured notes with attributes and links | New notes are generated and related memories can be updated | Interconnected Zettelkasten-inspired network | Semantic retrieval over structured memories and links | Memory links and content evolve with new entries | Evolution is modeled without a dedicated current-usability taxonomy | Retrieved notes provide context to the agent | Agentic memory organization | Adds relational and evolving candidate structure | Note evolution is not evidence that all active constraints have been resolved |
| RMM | Multi-granularity reflective memories and cited evidence | Prospective organization and retrospective retrieval refinement | Topic-like organization across granularities | Reflection-guided adaptive retrieval | Prospective and retrospective reflection | Long-term evolution is considered; no general conflict-state taxonomy is claimed here | Refined evidence supports personalized dialogue | Reflective memory management | Improves which evidence reaches downstream judgment | Reflection should not be characterized as incapable of constraint-sensitive behavior |
| HippoRAG | Knowledge graph linking passage concepts and entities | New passages are integrated into the graph | Associative graph structure | Personalized PageRank and passage retrieval | Graph grows as experience is added | No dedicated temporal-conflict mechanism in the cited design | Retrieved passages support answer generation | Multi-hop associative retrieval | Strengthens candidate recall across connected evidence | It is a retrieval architecture, not a direct test of final-response usability consistency |
| Reflexion | Natural-language reflections in episodic memory | Feedback-derived reflections are appended between trials | Episodic buffer of prior reflections | Relevant or recent reflections are reused in later trials | Verbal reinforcement alters subsequent decisions | Cross-trial experience is retained; temporal fact conflict is not the focus | Reflections condition the next action or policy trace | Learning from verbal feedback | Demonstrates memory-mediated behavioral change | Task feedback reuse differs from judging user memories under active constraints |
| LD-Agent | Events, short- and long-term memory banks, and user/agent personas | Event perception, summarization, and persona updates | Topic-indexed memory with separate banks | Topic-based retrieval | Dynamic persona modeling and experience accumulation | Tracks dialogue evolution without a general query-time conflict resolver | Retrieved events and personas condition dialogue responses | Long-term personalized dialogue | Provides personalized candidates and response context | Persona evolution should not be treated as equivalent to current usability judgment |
| AgeMem | Coordinated short- and long-term memory | Store, retrieve, update, summarize, and discard are agent actions | Separate memory scales coordinated by a learned policy | Retrieval is one learned operation among several | Maintenance policy updates or removes memories | Update and discard mitigate stale content; no claim of a full CADMR taxonomy | Selected memories support task execution | Learned memory lifecycle management | Learned operation selection is complementary to interpretable usability judgment |
| APEX-MEM | Temporally grounded entity-event property graph | Non-overwriting event and fact insertion preserves provenance | Domain-agnostic ontology with temporal properties | Multi-tool graph, temporal, and search retrieval | Full information evolution is retained | Query-time resolution of contradictions and revisions | A compact resolved memory summary supports response generation | Temporal conversational memory and conflict resolution | Its conflict resolution is directly relevant but does not cover every subject, goal, or active-constraint case evaluated by CADMR |
| TSM | Temporal knowledge graph plus point-wise episodic and durative topic/persona memories | Periodic episodic and durative-memory refresh | Semantic timeline with hierarchical persistent states | Dense retrieval followed by temporal filtering and reranking | Continuous information is consolidated into evolving states | Retrieves time-valid, duration-consistent context | Temporally grounded memories condition response generation | Semantic-time memory | Contributes temporal-validity evidence before usability judgment | Temporal appropriateness is one component of, not a synonym for, current usability |

## Source-to-Statement Evidence Map

| Source | DIRECT support used | SYNTHESIS use |
|---|---|---|
| `generative_agents` | Natural-language memory stream; recency/importance/relevance retrieval; reflection and planning | Early lifecycle and reflection patterns |
| `memorybank` | Hierarchical summaries, portraits, retrieval, forgetting and reinforcement | Selective retention and personalized response context |
| `memgpt` | Main/external context hierarchy; self-directed paging and editing | Hierarchical context management |
| `longmem` | Decoupled frozen encoder and residual reader; cached key-value retrieval | Model-level long-term memory |
| `mem0` | Extraction, consolidation, vector retrieval, and graph memory | Construction and linked-memory lifecycle |
| `amem` | Structured notes, links, and memory evolution | Relational organization and evolving memory |
| `rmm` | Prospective organization and retrospective retrieval refinement | Reflective memory management |
| `hipporag` | Knowledge graph and Personalized PageRank multi-hop retrieval | Associative structured recall |
| `reflexion` | Verbal feedback stored in episodic memory for later trials | Experience reuse across decisions |
| `ld_agent` | Event perception, dual memory banks, topic retrieval, dynamic personas | Personalized long-term dialogue |
| `agemem` | Learned store/retrieve/update/summarize/discard operations | Agentic lifecycle control |
| `apex_mem` | Non-overwriting temporal property graph and query-time conflict resolution | Preservation and reconciliation of evolution |
| `tsm` | Semantic timeline, durative memory, temporal filtering | Time-valid persistent-state retrieval |

## Classification Summary

- DIRECT: statements that attribute a representation, operation, retrieval mechanism, reflection process, temporal mechanism, or response-integration path to one named primary paper.
- SYNTHESIS: cross-paper statements about shared lifecycle, structured retrieval, reflection, personalization, or temporal-memory design choices.
- CADMR POSITIONING: the final paragraph describing current usability and judgment-to-action consistency as a complementary layer; it is not a direct claim made by any cited paper.

## Exact Citation Placements

- Theme 1, paragraph 1: `[@generative_agents; @memorybank; @memgpt; @longmem]`.
- Theme 1, paragraph 2: `[@mem0; @amem; @rmm]`.
- Theme 2, paragraph 1: `[@hipporag; @amem; @mem0]`.
- Theme 2, paragraph 2 reflection sentence: `[@generative_agents; @reflexion; @rmm]`.
- Theme 2, paragraph 2 personalization sentence: `[@memorybank; @ld_agent]`.
- Theme 3, paragraph 1: `[@agemem; @apex_mem; @tsm]`.
- CADMR positioning paragraph: no citation inserted because it is explicitly classified as project positioning derived from the preceding verified synthesis, not a direct prior-paper statement.

## Fairness and Scope Check

- The draft recognizes reflection, memory evolution, learned operations, temporal state, query-time conflict resolution, personalized response generation, and model-level memory.
- It does not claim that prior systems merely retrieve memories or cannot reason over constraints.
- It does not claim that CADMR has unique ownership of dynamic-memory methods.
- It distinguishes LongMem representation staleness from factual or temporal invalidity.
- LoCoMo, LongMemEval, and STALE are not discussed in detail; benchmark synthesis remains reserved for RW-T02.

## Repetition Check Against the Introduction

The draft does not repeat the Introduction's chronological summary sentence. It expands the literature problem-wise by comparing lifecycle policy, representation, retrieval, reflection, temporal evolution, and response integration. The CADMR transition preserves the approved Introduction distinction while adding the minimum section-level positioning needed to connect the synthesis to this paper.

## Self-Review

- Scientific accuracy: PASS against verified local primary papers and citation manifest.
- Evidence grounding: PASS; all named system mechanisms have local primary-source support.
- Citation grounding: PASS; all 13 keys are verified and registered.
- Terminology consistency: PASS; CADMR is unexpanded and “current usability” follows `writing/terminology.yaml`.
- Contribution and result restraint: PASS; no CADMR result, superiority claim, or novelty claim is present.
- Scope compliance: PASS; three visible subsections, no benchmark detail, no RW-T02 work, and no manuscript merge.
- Readiness: COMPLETE; strict validation passed before the final workflow transition.

## Review Issues

- BLOCKING: NONE.
- MAJOR: NONE.
- MINOR: The final merge may compress repeated mentions of Mem0, A-Mem, RMM, Generative Agents, and MemoryBank across themes.
- STYLE: The internal matrix is intentionally dense and should remain internal unless later human review selects a smaller manuscript table.

## Questions for ChatGPT

1. Does the three-theme organization remain problem-oriented rather than becoming a system catalog?
2. Are any direct paper descriptions broader than the mechanisms documented by the cited primary source?
3. Is the distinction between lifecycle management and current usability precise enough?
4. Does the APEX-MEM discussion fairly acknowledge query-time conflict resolution without collapsing it into CADMR's broader scope?
5. Is LongMem's representation-staleness caveat clear and scientifically necessary?
6. Should any repeated system mentions be consolidated during RW-T05 rather than in this task draft?
7. Does the final CADMR positioning avoid novelty and absence claims while still identifying a meaningful complementary layer?

## Next Recommended Task

RW-T02 — Memory benchmark literature synthesis, after explicit human instruction.

## CITATION REQUESTS — SEND TO CHATGPT

None. Every literature-dependent statement in RW-T01 is supported by verified local primary-paper evidence and registered citation keys.
