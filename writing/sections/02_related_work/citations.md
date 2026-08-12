# Related Work Citations

## RW-T01 Citation Status

Status: COMPLETE FOR RW-T01. All 13 cited memory-system keys are verified in `writing/citation_manifest.yaml`, present in `references/references.bib`, and backed by local primary-paper PDFs.

## Exact Citation Placements

- Memory construction and lifecycle management, paragraph 1: `[@generative_agents; @memorybank; @memgpt; @longmem]`.
- Memory construction and lifecycle management, paragraph 2: `[@mem0; @amem; @rmm]`.
- Structured, reflective, and personalized memory, paragraph 1: `[@hipporag; @amem; @mem0]`.
- Structured, reflective, and personalized memory, paragraph 2 reflection sentence: `[@generative_agents; @reflexion; @rmm]`.
- Structured, reflective, and personalized memory, paragraph 2 personalization sentence: `[@memorybank; @ld_agent]`.
- Temporal evolution and conflict-aware memory, paragraph 1: `[@agemem; @apex_mem; @tsm]`.
- CADMR positioning paragraph: no citation marker; classified as CADMR POSITIONING derived from the immediately preceding verified synthesis rather than a direct statement by a prior paper.

## Verified Primary Support

| Key | Directly supported use in RW-T01 | Local source |
|---|---|---|
| `generative_agents` | Memory stream, scored retrieval, recursive reflection, planning | `references/papers/generative_agents.pdf` |
| `memorybank` | Hierarchical summaries, portraits, retrieval, retention/updating | `references/papers/memorybank.pdf` |
| `memgpt` | Hierarchical context, self-directed paging and editing | `references/papers/memgpt.pdf` |
| `longmem` | Decoupled model-level memory, cache, retrieval, fusion | `references/papers/longmem.pdf` |
| `mem0` | Extraction, consolidation, vector and graph memory | `references/papers/mem0.pdf` |
| `amem` | Structured notes, links, and memory evolution | `references/papers/amem.pdf` |
| `rmm` | Prospective organization and retrospective retrieval refinement | `references/papers/rmm.pdf` |
| `hipporag` | Knowledge graph and Personalized PageRank retrieval | `references/papers/hipporag.pdf` |
| `reflexion` | Verbal reflection in episodic memory for later trials | `references/papers/reflexion.pdf` |
| `ld_agent` | Event perception, dual memory banks, topic retrieval, personas | `references/papers/ld_agent.pdf` |
| `agemem` | Learned store, retrieve, update, summarize, discard operations | `references/papers/agemem.pdf` |
| `apex_mem` | Temporal graph, preserved evolution, query-time conflict resolution | `references/papers/apex_mem.pdf` |
| `tsm` | Semantic timeline, durative memory, time-valid retrieval | `references/papers/tsm.pdf` |

## Support Classification

- DIRECT: each named-system mechanism in the draft and comparison matrix.
- SYNTHESIS: shared lifecycle, structured-memory, reflection, personalization, and temporal-memory patterns.
- CADMR POSITIONING: the complementary current-usability and judgment-to-action paragraph.

## Citation Request Contract

Candidate names never count as verified citations. Any later literature-dependent sentence added during merge must either use the verified keys above or be registered as an unresolved request before final approval.

## Missing Or Unsupported Support

- No RW-T01 statement requires a new citation request.
- RW-T02 now uses only verified benchmark-detail sources and has no new unsupported manuscript statement.
- RW-T03 now uses verified conflict, memory-quality, personalization, utilization, and behavioral-adaptation sources and introduces no unsupported manuscript statement.

## Task Output

`RW-T01.md` ends with `CITATION REQUESTS — SEND TO CHATGPT`; it records no request because every literature-dependent statement in this task is supported by verified local primary sources.

## Pre-Drafting Literature Expansion

Status: 14 new keys verified for later Related Work tasks. No citation was inserted into manuscript prose.

| Key | Exact title | Publication status | Official metadata source | Local PDF | Planned support classification |
|---|---|---|---|---|---|
| `mem2actbench` | Mem2ActBench: A Benchmark for Evaluating Long-Term Memory Utilization in Task-Oriented Autonomous Agents | ACL 2026 Long Paper | `https://aclanthology.org/2026.acl-long.370/` | `references/papers/mem2actbench.pdf` | DIRECT for memory-supported tool action |
| `personamem` | Know Me, Respond to Me: Benchmarking LLMs for Dynamic User Profiling and Personalized Responses at Scale | COLM 2025 | `https://openreview.net/forum?id=6ox8XZGOqP` | `references/papers/personamem.pdf` | DIRECT for evolving profiles/current responses |
| `membench` | MemBench: Towards More Comprehensive Evaluation on the Memory of LLM-based Agents | Findings of ACL 2025 | `https://aclanthology.org/2025.findings-acl.989/` | `references/papers/membench.pdf` | DIRECT for factual/reflective memory evaluation |
| `memoryagentbench` | Evaluating Memory in LLM Agents via Incremental Multi-Turn Interactions | ICLR 2026 | `https://openreview.net/forum?id=DT7JyQC3MR` | `references/papers/memoryagentbench.pdf` | DIRECT for four memory competencies |
| `minerva_memory` | Minerva: A Programmable Memory Test Benchmark for Language Models | ICML 2025, PMLR 267 | `https://proceedings.mlr.press/v267/xia25c.html` | `references/papers/minerva_memory.pdf` | DIRECT for atomic/composite memory operations |
| `locco` | Evaluating the Long-Term Memory of Large Language Models | Findings of ACL 2025 | `https://aclanthology.org/2025.findings-acl.1014/` | `references/papers/locco.pdf` | DIRECT for chronological retention/decay |
| `evermembench` | Evaluating Long-Horizon Memory for Multi-Party Collaborative Dialogues | arXiv preprint | `https://arxiv.org/abs/2602.01313` | `references/papers/evermembench.pdf` | DIRECT for multi-party memory/awareness; SYNTHESIS for CADMR comparison |
| `evo_memory` | Evo-Memory: Benchmarking LLM Agent Test-time Learning with Self-Evolving Memory | arXiv preprint | `https://arxiv.org/abs/2511.20857` | `references/papers/evo_memory.pdf` | DIRECT for streaming experience reuse/evolution |
| `personalens` | PersonaLens: A Benchmark for Personalization Evaluation in Conversational AI Assistants | Findings of ACL 2025 | `https://aclanthology.org/2025.findings-acl.927/` | `references/papers/personalens.pdf` | DIRECT for personalization and task success |
| `evolving_conditional_memory` | Personalized Large Language Model Assistant with Evolving Conditional Memory | COLING 2025 | `https://aclanthology.org/2025.coling-main.254/` | `references/papers/evolving_conditional_memory.pdf` | DIRECT for evolving personalized-memory use |
| `personaagent` | PersonaAgent: Bridging Memory and Action for Personalized LLM Agents | Findings of ACL 2026 | `https://aclanthology.org/2026.findings-acl.1315/` | `references/papers/personaagent.pdf` | DIRECT for personalized memory-to-action integration |
| `memory_r1` | Memory-R1: Enhancing Large Language Model Agents to Manage and Utilize Memories via Reinforcement Learning | arXiv preprint | `https://arxiv.org/abs/2508.19828` | `references/papers/memory_r1.pdf` | DIRECT for learned memory operations |
| `lightmem` | LightMem: Lightweight and Efficient Memory-Augmented Generation | ICLR 2026 | `https://openreview.net/forum?id=dyJ0GWpjJB` | `references/papers/lightmem.pdf` | DIRECT for online/offline efficient memory lifecycle |
| `hiagent` | HiAgent: Hierarchical Working Memory Management for Solving Long-Horizon Agent Tasks with Large Language Model | ACL 2025 Long Paper | `https://aclanthology.org/2025.acl-long.1575/` | `references/papers/hiagent.pdf` | DIRECT for hierarchical in-trial working memory |

## Planned Citation Groups

- Systems and lifecycle synthesis: use only the subset needed from `generative_agents`, `memorybank`, `memgpt`, `longmem`, `mem0`, `amem`, `rmm`, `agemem`, `memory_r1`, `lightmem`, and `hiagent`.
- Structured, reflective, and personalized synthesis: use only the subset needed from `hipporag`, `reflexion`, `ld_agent`, `evolving_conditional_memory`, and `personaagent`.
- Temporal/conflict systems synthesis: use only the subset needed from `agemem`, `apex_mem`, and `tsm`.
- Benchmark synthesis: use only the subset needed from `locomo`, `longmemeval`, `stale`, `mem2actbench`, `personamem`, `membench`, `memoryagentbench`, `minerva_memory`, `locco`, `evermembench`, and `evo_memory`.
- Utilization and behavior synthesis: use only the subset needed from `stale`, `memory_management_impacts`, `mem2actbench`, `personamem`, `personalens`, `evolving_conditional_memory`, and `personaagent`.

## Citation Requests

- `CITE-RW-001` — formal KDD proceedings metadata for EverMemBench; until resolved, cite the verified arXiv record and do not claim formal publication.
- `CITE-RW-002` — exhaustive support for any novelty-sensitive “no existing benchmark” claim; current support is insufficient and the claim should be narrowed.
- `CITE-RW-003` — explicit active-constraint handling in PersonaMem; current primary evidence supports evolving profiles, not this stronger claim.

## RW-T02 Citation Status

Status: COMPLETE FOR RW-T02. All 12 cited keys are verified in `writing/citation_manifest.yaml`, present in `references/references.bib`, and backed by local primary PDFs.

### Exact RW-T02 Citation Placements

- Long-term recall, paragraph 1: `[@locomo; @longmemeval]`.
- Long-term recall, paragraph 2: `[@locco; @membench]`.
- Memory operations, paragraph 1: `[@minerva_memory; @memoryagentbench]`.
- Evolving memory, paragraph 2: `[@evermembench; @evo_memory]`.
- Current state, paragraph 1: `[@stale]`, `[@personamem]`, `[@mem2actbench]`, and `[@memory_management_impacts]` attached to their respective direct descriptions.
- Observable-output synthesis: no additional duplicated citation group; it synthesizes the immediately preceding cited descriptions.
- CADMR positioning: no citation marker; classified as project-level positioning grounded in the preceding verified comparison.

### RW-T02 Support Classification

- DIRECT: every named benchmark's setting, capability, operation, probe, or output description.
- SYNTHESIS: cross-benchmark claims about expanding evaluation scope and differing observable outputs.
- CADMR POSITIONING: CADMR-Bench's joint current-usability, premise-resistance, and judgment-to-response focus.

### RW-T02 Citation Boundaries

- EverMemBench is cited as an arXiv preprint; no formal KDD publication is claimed.
- PersonaMem supports evolving profiles and current personalized response selection, not verified explicit active-constraint handling.
- No source is used to support a first, only, or most-comprehensive claim.
- STALE and Mem2ActBench are explicitly credited for behavioral adaptation and memory-supported action, respectively.

## RW-T03 Citation Status

Status: COMPLETE FOR RW-T03. All nine cited keys are verified in `writing/citation_manifest.yaml`, present in `references/references.bib`, and backed by local primary PDFs.

### Exact RW-T03 Citation Placements

- Memory quality, paragraph 1: `[@memory_management_impacts]`.
- Memory quality, paragraph 2: `[@reflexion; @rmm]`.
- Evolving personalization, paragraph 1: `[@personamem; @personalens]`.
- Evolving personalization, paragraph 2: `[@evolving_conditional_memory]`.
- Downstream action, paragraph 1: `[@mem2actbench; @personaagent]`.
- Downstream action, paragraph 2: `[@stale]`.
- CADMR positioning: no citation marker; classified as project-level positioning grounded in the immediately preceding verified synthesis.

### RW-T03 Support Classification

- DIRECT: paper-specific memory operations, feedback mechanisms, personalization settings, probes, and action integration.
- SYNTHESIS: cross-paper distinctions among quality, applicability, utilization, and adaptation.
- CADMR POSITIONING: current usability and active constraints connected to intermediate judgment and final behavior.

### RW-T03 Citation Boundaries

- Experience-following risks are conditional and are not generalized to all memory use.
- Reflection and retrieval refinement are not equated with current-usability judgment.
- PersonaMem, PersonaLens, and evolving conditional memory are not claimed to implement explicit CADMR-style active constraints.
- Tool/action integration in Mem2ActBench and PersonaAgent is not equated with explicit usability resolution.
- STALE is directly credited for invalidation, premise resistance, and behavioral adaptation.

## RW-T04 Citation and Positioning Status

Status: COMPLETE FOR ANALYTICAL POSITIONING. RW-T04 creates no manuscript citation placement and introduces no new citation key. Its matrix and claim registry reuse verified sources already registered for RW-T01 through RW-T03.

### Close-Comparator Keys

- Benchmarks: `stale`, `mem2actbench`, `personamem`, `memoryagentbench`, `evermembench`, `evo_memory`.
- Systems: `apex_mem`, `tsm`, `personaagent`.
- Empirical memory-management study: `memory_management_impacts`.
- CADMR project row: repository evidence; no external citation key.

### RW-T04 Classification

- DIRECT: comparator-specific capabilities and observable outputs supported by each primary source.
- SYNTHESIS: cross-system and cross-benchmark coverage statements.
- COMPARATIVE: positive descriptions of how CADMR organizes verified dimensions.
- NOVELTY_SENSITIVE: any first, only, sole, or exhaustive joint-evaluation claim; blocked.

### Citation Boundaries

- EverMemBench remains cited through its verified arXiv record.
- No active-constraint absence claim is attributed to a comparator without direct evidence.
- No tool success, answer accuracy, state resolution, profile alignment, or memory-awareness score is equated with explicit CADMR usability resolution.
- `RW-POS-03` and `RW-POS-04` are positive CADMR descriptions, not externally attributed novelty claims.

## RW-T05 Merged Citation Status

Status: COMPLETE FOR MERGE. All 28 unique visible citation keys are verified in `writing/citation_manifest.yaml`, present in `references/references.bib`, and backed by the registered local primary sources. RW-T05 adds no citation key and changes no bibliography metadata.

### Exact Merged Citation Placements

- Section 2.1: `[@generative_agents; @memorybank; @memgpt; @longmem]`, `[@mem0; @amem; @rmm]`, `[@hipporag; @reflexion; @ld_agent]`, and `[@agemem; @apex_mem; @tsm]`.
- Section 2.2: `[@locomo; @longmemeval]`, `[@locco; @membench]`, `[@minerva_memory; @memoryagentbench]`, `[@evermembench; @evo_memory]`, `[@stale]`, `[@personamem]`, and `[@mem2actbench]`.
- Section 2.3: `[@memory_management_impacts]`, `[@reflexion; @rmm]`, `[@personamem; @personalens; @evolving_conditional_memory]`, `[@mem2actbench; @personaagent]`, and `[@stale]`.

The post-merge compression retains all 28 visible keys while consolidating repeated paper descriptions and citation groups. No paper-specific claim remains without its supporting key, and no citation is left unattached to visible prose.

### Merge Citation Boundaries

- EverMemBench remains represented by its verified arXiv record.
- Cross-paper coverage and CADMR comparisons are `SYNTHESIS` or project positioning, not direct claims by any one cited source.
- Memory-awareness scores and memory-operation traces remain partial intermediate evidence and are not relabeled as explicit usability judgments.
- Profiles, situational restrictions, temporal context, and tool requirements are not treated as explicit separately represented active constraints without direct evidence.
- No unresolved citation is needed for the visible merged prose. The existing formal-venue question for EverMemBench remains non-blocking.

## RW-T07 Revised Citation Status

Status: VERIFIED FOR HUMAN REVIEW. The RW-T06 placement finding was resolved by attaching `[@locomo; @longmemeval]` to the LoCoMo/LongMemEval sentence and `[@locco; @membench]` to the LOCCO/MemBench sentence. All 28 visible keys remain present, registered, and supported by local primary sources. No key, reference, or bibliography metadata was added, removed, or modified.

The STALE comparison now contains no unsupported completeness claim. The PersonaMem comparison is scoped to its reported evaluation target and does not infer an architectural inability or universal absence of constraint reasoning.
