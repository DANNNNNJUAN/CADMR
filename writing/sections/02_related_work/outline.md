# Related Work Outline

Status: PRE-MERGE PLAN. The visible structure and compression plan guide RW-T05 but do not perform the merge.

## Section Purpose

Position CADMR against prior memory systems, dynamic-memory benchmarks, and work on memory utilization and behavioral adaptation using verified primary sources and restrained comparative language.

## 2.1 Long-Term Memory Systems for LLM Agents

**Purpose**

Synthesize how agent memory is constructed, stored, consolidated, updated, organized, retrieved, reflected upon, personalized, and reconciled over time.

**Primary papers**

`generative_agents`, `memorybank`, `memgpt`, `longmem`, `mem0`, `amem`, `rmm`, `hipporag`, `reflexion`, `ld_agent`, `agemem`, `apex_mem`, `tsm`, `evolving_conditional_memory`, `personaagent`; optional distinct dimensions: `memory_r1`, `lightmem`, `hiagent`.

**Key synthesis**

Memory-system design has expanded from streams, hierarchical stores, and retrieval into linked/graph organization, reflection, personalized records, learned lifecycle actions, temporal state, conflict resolution, and response/action integration.

**CADMR positioning**

CADMR is complementary to these system designs: it treats retrieved items as candidates and explicitly evaluates current usability under the present context and active constraints before they guide behavior.

**Claims requiring citations**

- Every named architecture or mechanism requires its primary-paper key.
- Cross-paper trend claims are `SYNTHESIS`, not direct claims by a single source.

**Material already covered in Introduction**

The Introduction briefly names early architectures, Mem0/A-MEM/RMM, HippoRAG/Reflexion/LD-Agent, and AgeMem/APEX-MEM/TSM.

**Material that must not be repeated**

Do not repeat the Introduction's historical list or one-sentence system summaries verbatim; emphasize design trade-offs and problem dimensions.

**Human-reviewed paper-inclusion decisions**

- LongMem remains in visible RW-T01 prose for model-level breadth.
- LightMem remains internal or appendix-only unless efficiency becomes a visible paper axis.
- Memory-R1 remains internal or appendix-only because its learned-operation contribution overlaps with AgeMem at the current level of synthesis.
- HiAgent remains internal because it primarily concerns hierarchical in-trial working memory rather than persistent user memory.
- The optional works remain absent from visible RW-T01 prose under these decisions.

## 2.2 Benchmarks for Long-Term and Dynamic Memory

**Purpose**

Compare benchmark targets across recall, multi-session reasoning, temporal change, evolving profiles, invalidation, forgetting, composition, streaming evolution, intermediate judgment, and downstream behavior.

**Primary papers**

`locomo`, `longmemeval`, `stale`, `mem2actbench`, `personamem`, `membench`, `memoryagentbench`, `minerva_memory`, `locco`, `evermembench`, `evo_memory`.

**Key synthesis**

Benchmarks now cover much more than retrieval: long-term QA, knowledge update, invalidated memories, evolving user profiles, memory-supported tool action, factual/reflective levels, selective forgetting, programmable composition, chronological decay, collaborative memory awareness, and streaming experience reuse.

**CADMR positioning**

CADMR-Bench studies the joint interaction among current usability resolution, resistance to misleading memory-grounded premises, and consistency between the intermediate judgment and final response. This is complementary-scope positioning, not an exclusivity claim.

**Claims requiring citations**

- Benchmark capabilities marked `YES` or `PARTIAL` in `related_work_matrix.md` require the corresponding primary benchmark key.
- STALE's invalidation/premise/adaptation scope, Mem2ActBench's tool action, and PersonaMem's evolving-profile response selection must be acknowledged directly.

**Material already covered in Introduction**

The Introduction briefly describes LoCoMo, LongMemEval, STALE, and the memory-management behavior study.

**Material that must not be repeated**

Do not restate the Introduction's two benchmark sentences; compare task dimensions and evaluation outputs instead.

**Unresolved questions**

- `CITE-RW-001`: formal KDD proceedings metadata for EverMemBench remains unverified; cite the arXiv preprint meanwhile.
- `CITE-RW-003`: PersonaMem's explicit active-constraint handling is unclear and must not be inferred.
- `CITE-RW-002`: any first/only/no-existing-benchmark claim is novelty-sensitive and unsupported.

## 2.3 Memory Utilization, Behavioral Adaptation, and CADMR Positioning

**Purpose**

Distinguish successful access to memory from using memory appropriately in personalized responses, task execution, tool calls, premise resistance, and final behavior.

**Primary papers**

`stale`, `memory_management_impacts`, `mem2actbench`, `personamem`, `personalens`, `evolving_conditional_memory`, `personaagent`.

**Key synthesis**

Recent work evaluates behavioral consequences of memory addition/deletion, resistance to invalidated memories, current-profile response selection, personalized task success, evolving personalized generation, and memory-guided tool action.

**CADMR positioning**

CADMR separates memory relevance, memory validity, memory usability, and behavioral adaptation, allowing an intermediate usability judgment and the final response to be evaluated independently and jointly.

**Claims requiring citations**

- Paper-specific behavior and metric descriptions are `DIRECT`.
- The claim that these works cover complementary subsets of the judgment-to-action process is `SYNTHESIS`.
- The final CADMR distinction is `CADMR POSITIONING` grounded in repository terminology, not attributed to prior papers.

**Material already covered in Introduction**

The Introduction states the four CADMR concepts and briefly positions STALE and the memory-management behavior study.

**Material that must not be repeated**

Do not redefine all four concepts at Introduction length and do not repeat the scheduling vignette.

**Unresolved questions**

- Decide during later merge whether PersonaAgent belongs primarily here or in Section 2.1.
- Avoid claiming explicit premise resistance or active-constraint reasoning for personalization papers without direct task evidence.

## Internal Table and Appendix Guidance

- The three matrices in `related_work_matrix.md` remain internal aids unless separately approved as manuscript or appendix tables.
- Detailed per-cell evidence and optional-paper justifications are better retained in internal notes or an appendix than in visible Related Work prose.

## RW-T05 Merge Plan

### 2.1 Long-Term Memory Systems for LLM Agents

- Retain: RW-T01's lifecycle synthesis, structured/reflective/personalized synthesis, temporal/conflict synthesis, and restrained complementary-layer transition.
- Compress: six RW-T01 paragraphs into approximately four paragraphs; combine repeated mentions of Mem0, A-Mem, RMM, Generative Agents, and MemoryBank.
- Remove: internal comparison-matrix narration, per-system caveat lists, and optional-paper detail not selected for visible prose.
- Avoid repeating from Introduction: the chronological architecture list and one-sentence descriptions of HippoRAG, Reflexion, LD-Agent, AgeMem, APEX-MEM, and TSM.
- Target: 520-620 words.
- Key citation clusters: `[@generative_agents; @memorybank; @memgpt; @longmem]`, `[@mem0; @amem; @rmm]`, `[@hipporag; @reflexion; @ld_agent]`, `[@agemem; @apex_mem; @tsm]`.
- Final positioning sentence: Prior systems increasingly address memory construction, organization, updating, retrieval, reflection, temporal evolution, conflict resolution, and response integration; CADMR focuses on the complementary question of current usability under present context and active constraints.

### 2.2 Benchmarks for Long-Term and Dynamic Memory

- Retain: RW-T02's long-term/multi-session comparison, operations/evolving-memory synthesis, observable-output distinction, and direct acknowledgements of STALE, PersonaMem, and Mem2ActBench.
- Compress: seven RW-T02 paragraphs into approximately four or five paragraphs; consolidate repeated output lists and place the benchmark-to-CADMR transition at the end.
- Remove: repeated explanations that generic baselines need not expose CADMR internals once the point is stated clearly.
- Avoid repeating from Introduction: the brief LoCoMo/LongMemEval and STALE summary sentences.
- Target: 520-650 words.
- Key citation clusters: `[@locomo; @longmemeval; @locco; @membench]`, `[@minerva_memory; @memoryagentbench; @evermembench; @evo_memory]`, `[@stale; @personamem; @mem2actbench]`.
- Final positioning sentence: CADMR-Bench organizes current usability, premise resistance, and judgment-to-action consistency within one evaluation framework while preserving the complementary scope of prior benchmarks.

### 2.3 Memory Utilization, Behavioral Adaptation, and CADMR Positioning

- Retain: RW-T03's conditional memory-quality analysis, personalization/current-applicability boundary, memory-to-action synthesis, STALE acknowledgement, and final CADMR positioning.
- Compress: seven RW-T03 paragraphs into approximately four paragraphs; mention Reflexion and RMM briefly because their system mechanisms appear in Section 2.1.
- Remove: repeated benchmark taxonomy from RW-T02 and repeated definitions of all four Introduction concepts.
- Avoid repeating from Introduction: the scheduling vignette, contribution bullets, and full relevance/validity/usability/adaptation definitions.
- Target: 480-600 words.
- Key citation clusters: `[@memory_management_impacts; @reflexion; @rmm]`, `[@personamem; @personalens; @evolving_conditional_memory]`, `[@mem2actbench; @personaagent; @stale]`.
- Final positioning sentence: CADMR makes active constraints explicit in its task and system representation and evaluates whether final behavior follows the resulting usability judgment, without implying that prior work lacks constraint reasoning or memory-to-action integration.

### Merge Controls

- Total target: 1,520-1,870 words before venue-specific compression.
- Visible subsection count: three.
- Preserve direct acknowledgement of all close comparators in `cadmr_positioning_matrix.md`.
- Keep `RW-POS-05` and equivalent first/only/sole claims blocked.
- Keep full matrices internal unless a separate human decision selects a reduced manuscript or appendix table.
