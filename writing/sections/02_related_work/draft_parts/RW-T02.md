Task: RW-T02 - Memory benchmark literature synthesis
Status: COMPLETE
Purpose: Synthesize how benchmarks evaluate long-term recall, evolving memory, current state, and downstream memory use while positioning CADMR-Bench against complementary prior scope.
Claim IDs: none; literature synthesis and CADMR positioning
Evidence sources:
- writing/sections/02_related_work/evidence.md
- writing/sections/02_related_work/citations.md
- writing/sections/02_related_work/related_work_matrix.md
- writing/citation_manifest.yaml
- references/references.bib
- references/papers/locomo.pdf
- references/papers/longmemeval.pdf
- references/papers/locco.pdf
- references/papers/membench.pdf
- references/papers/minerva_memory.pdf
- references/papers/memoryagentbench.pdf
- references/papers/evermembench.pdf
- references/papers/evo_memory.pdf
- references/papers/stale.pdf
- references/papers/personamem.pdf
- references/papers/mem2actbench.pdf
- references/papers/memory_management_impacts.pdf
Citation keys: locomo; longmemeval; locco; membench; minerva_memory; memoryagentbench; evermembench; evo_memory; stale; personamem; mem2actbench; memory_management_impacts
Open issues:
- EverMemBench is cited as a verified arXiv preprint; no formal KDD publication is claimed.
- No absolute novelty claim about joint evaluation is supported or included.
- PersonaMem supports evolving profiles and current personalized responses; explicit active-constraint handling remains unverified and is not claimed.

Benchmark synthesis:

### Long-Term Recall and Multi-Session Reasoning

A central long-term-memory evaluation question is whether information remains accessible and can be appropriately applied after interactions extend across many turns or sessions. LoCoMo situates question answering, event summarization, and dialogue generation in long conversations grounded in personas and temporal event graphs, thereby testing factual, multi-hop, and temporal dependencies over extended histories. LongMemEval isolates five abilities within extended user-assistant interaction histories: information extraction, multi-session reasoning, temporal reasoning, knowledge updates, and abstention. It also analyzes indexing, retrieval, and reading separately, which helps distinguish failures in access from failures in answering without requiring a model to emit an explicit memory-usability state [@locomo; @longmemeval].

Related benchmarks vary what persistence means and how it is observed. LOCCO studies chronological retention and decay, including rehearsal and category-dependent persistence, whereas MemBench combines factual and reflective memory with participation and observation settings and evaluates effectiveness, efficiency, and capacity [@locco; @membench]. Together, these benchmarks move beyond a single notion of recall: their outputs include answer correctness, retrieval recall, judge-based response scores, retention across periods, and measures of memory capacity or temporal efficiency. This diversity matters because an end-to-end answer score can combine retrieval and reasoning errors, while a retrieval metric exposes one stage of the process. None of these output choices should be interpreted as requiring the explicit intermediate usability prediction used by CADMR-Bench.

### Memory Operations and Evolving Memory

A second group of benchmarks treats memory as an object that must be manipulated, maintained, or composed. Minerva programmatically generates atomic tests for search, recall, editing, matching, comparison, and stateful processing, then combines such operations in composite tests. MemoryAgentBench instead organizes incremental multi-turn interaction around accurate retrieval, test-time learning, long-range understanding, and selective forgetting, directly testing update and forgetting alongside access [@minerva_memory; @memoryagentbench]. These designs expose operation-specific outputs rather than reducing all memory quality to final conversational accuracy: a model may retrieve correctly yet fail to edit, compare, consolidate, or selectively remove information.

The scope expands further when histories contain multiple participants or when experience accumulates during deployment. EverMemBench uses multi-party and multi-group conversations with cross-topic interleaving and evolving decisions, evaluating fine-grained recall, memory awareness, and profile understanding. Evo-Memory restructures tasks as sequential streams in which agents retrieve, reuse, integrate, and update experience after interaction [@evermembench; @evo_memory]. The former broadens conversational memory toward attribution, cross-topic composition, and evolving collaborative state, while the latter evaluates self-evolving experience reuse across successive tasks. Their principal outputs include question-answering quality, memory-awareness or profile measures, task success, progress, and efficiency. Memory-awareness scores and memory-operation traces provide intermediate evidence, but they are not assumed to be equivalent to a current-usability judgment under active constraints.

### Current State and Downstream Behavior

Benchmarks increasingly test whether remembered information supports an appropriate response or action under change. STALE constructs cases in which later evidence invalidates earlier memories and separately probes state resolution, premise resistance, and implicit policy adaptation. It therefore already evaluates invalidated memories, resistance to stale premises, and behavioral adaptation [@stale]. PersonaMem evaluates whether models infer evolving user profiles from multi-session histories and select responses aligned with the profile's current state; this supports current personalized response evaluation, but does not by itself establish explicit active-constraint handling [@personamem]. Mem2ActBench shifts the observable output to executable behavior by requiring agents to recover dispersed preferences and task states for tool selection and parameter grounding in underspecified tasks [@mem2actbench]. Complementary empirical work on memory addition and deletion further shows why downstream execution must be observed: retrieved experiences can shape later agent outputs, so memory-management choices affect behavior beyond access alone [@memory_management_impacts].

These evaluations make the retrieval-use distinction observable in different ways. STALE compares memory-state assessment with responses to misleading premises and downstream situations; PersonaMem scores current-profile-aligned response selection; and Mem2ActBench evaluates tool and parameter correctness. Other benchmarks report answer accuracy, recall, memory operations, or task success. The comparison therefore concerns which stages and outputs a benchmark exposes, not whether prior work evaluates behavior at all.

CADMR positioning:

Existing benchmarks evaluate complementary parts of long-term-memory capability, including recall, temporal reasoning, updating, forgetting, composition, evolving profiles, invalidated memories, and memory-supported action. CADMR-Bench focuses on the joint relationship among current memory usability, resistance to misleading premises, and consistency between the usability judgment and the final response. This focus overlaps with STALE on invalidation, premise resistance, and behavioral adaptation, and with Mem2ActBench on downstream memory-supported action. CADMR-Bench separates intermediate judgment and downstream behavior through distinct probes, but generic baselines need not expose CADMR's internal state representation. The distinction therefore lies in how these capabilities are organized and connected within the evaluation, rather than in claiming that prior benchmarks omit temporal change, conflict handling, or behavioral consequences.

Human decisions required:
- Decide during Related Work merge whether the observable-output distinction should remain a full paragraph or be compressed.
- Preserve EverMemBench's arXiv status unless authoritative proceedings metadata is separately verified.
- Preserve the restricted PersonaMem description unless direct evidence for explicit active-constraint handling is later supplied.

## Paragraph-Purpose Map

| Paragraph | Purpose | Classification |
|---|---|---|
| A1 | Contrast LoCoMo's extended conversational tasks with LongMemEval's capability taxonomy and stage analysis | DIRECT + SYNTHESIS |
| A2 | Compare retention, reflective memory, capacity, efficiency, and observable outputs | DIRECT + SYNTHESIS |
| B1 | Synthesize atomic/composite operations with incremental update and selective forgetting | DIRECT + SYNTHESIS |
| B2 | Compare collaborative memory awareness with streaming experience evolution | DIRECT + SYNTHESIS |
| C1 | Establish prior coverage of invalidation, evolving profiles, tool action, and behavioral effects | DIRECT |
| C2 | Clarify that benchmark outputs expose different stages and need not include explicit usability-state predictions | SYNTHESIS |
| P1 | Position CADMR-Bench as a joint judgment-to-action evaluation without an exclusivity claim | CADMR POSITIONING |

## Source-to-Statement Evidence Map

| Source | Directly supported statement |
|---|---|
| `locomo` | Extended multi-session conversations with QA, event summarization, dialogue generation, and temporal dependencies |
| `longmemeval` | Information extraction, multi-session and temporal reasoning, knowledge updates, abstention, and stage analysis |
| `locco` | Chronological retention, decay, rehearsal, and category-dependent persistence |
| `membench` | Factual/reflective memory, participation/observation settings, effectiveness, efficiency, and capacity |
| `minerva_memory` | Atomic search/recall/edit/match/compare/state operations and composite tests |
| `memoryagentbench` | Retrieval, test-time learning, long-range understanding, selective forgetting, and incremental interaction |
| `evermembench` | Multi-party/group, cross-topic, evolving decisions, recall, awareness, and profile understanding |
| `evo_memory` | Streaming retrieval, experience reuse, integration, and update during deployment |
| `stale` | Invalidated memories, state resolution, premise resistance, and policy adaptation |
| `personamem` | Evolving profile inference and current-profile-aligned response selection |
| `mem2actbench` | Memory-supported tool selection and parameter grounding |
| `memory_management_impacts` | Effects of memory addition/deletion and retrieved experience on later agent execution |

## Exact Citation Placements

- Theme A, paragraph 1: `[@locomo; @longmemeval]`.
- Theme A, paragraph 2: `[@locco; @membench]`.
- Theme B, paragraph 1: `[@minerva_memory; @memoryagentbench]`.
- Theme B, paragraph 2: `[@evermembench; @evo_memory]`.
- Theme C, paragraph 1: separate citations for `[@stale]`, `[@personamem]`, `[@mem2actbench]`, and `[@memory_management_impacts]`.
- CADMR positioning: no citation inserted because it is project-level positioning grounded in the preceding verified synthesis.

## Capability Comparison Summary

| Capability | Primary benchmark coverage | Main observable output |
|---|---|---|
| Long-term recall and multi-session reasoning | LoCoMo, LongMemEval, LOCCO, MemBench | QA, response score, recall, retention, capacity, efficiency |
| Atomic/composite operations and forgetting | Minerva, MemoryAgentBench | Operation-specific correctness and competency scores |
| Collaborative and streaming evolution | EverMemBench, Evo-Memory | QA, awareness/profile scores, task success, progress, efficiency |
| Invalidated memory and premise resistance | STALE | State judgment and behavioral response |
| Evolving profile | PersonaMem | Current-response selection accuracy |
| Memory-supported action | Mem2ActBench | Tool selection and parameter correctness |

## Fairness and Scope Check

- LoCoMo and LongMemEval are credited for temporal and multi-session reasoning, not reduced to retrieval.
- LOCCO and MemBench retain their distinct retention, reflective-memory, efficiency, and capacity emphases.
- Minerva and MemoryAgentBench are credited for composition, updating, forgetting, and incremental interaction.
- EverMemBench remains an arXiv work and is credited for collaborative, evolving, and awareness-oriented evaluation.
- Evo-Memory is credited for streaming experience reuse and update.
- STALE is explicitly acknowledged as covering invalidation, premise resistance, and behavioral adaptation.
- PersonaMem is limited to verified evolving-profile and current-response scope.
- Mem2ActBench is explicitly acknowledged as a downstream action benchmark.
- No benchmark is characterized as requiring CADMR's internal state representation.

## Review Issues

- BLOCKING: NONE.
- MAJOR: NONE.
- MINOR: EverMemBench's formal proceedings status remains unresolved, so its verified arXiv status is used.
- STYLE: The observable-output comparison may be compressed at merge if RW-T03 covers similar retrieval-to-behavior distinctions.

## Self-Review

- Scientific accuracy: PASS against verified local primary PDFs and the conservative benchmark matrix.
- Evidence grounding: PASS; all paper-specific descriptions map to local sources.
- Citation grounding: PASS; all 12 keys are verified and registered.
- Fair positioning: PASS; overlap with STALE, PersonaMem, Mem2ActBench, MemoryAgentBench, and other temporal/streaming benchmarks is explicit.
- Terminology: PASS; current memory usability and final response follow canonical CADMR terminology.
- Scope: PASS; three visible subsections, no CADMR construction details, results, merge, approval, or RW-T03 work.

## Questions for ChatGPT

1. Does the three-theme structure remain problem-oriented rather than benchmark-by-benchmark?
2. Is the observable-output distinction clear without implying that explicit usability labels are universally required?
3. Does the STALE discussion fully acknowledge its premise-resistance and adaptation scope?
4. Is PersonaMem described narrowly enough to avoid inferring active-constraint handling?
5. Does the Mem2ActBench comparison fairly separate tool execution from general response adaptation?
6. Is EverMemBench's arXiv preprint status sufficiently caveated?
7. Does the CADMR-Bench positioning identify a useful relationship without becoming a novelty claim?

## Next Recommended Task

RW-T03 - Conflict, memory quality, and behavior literature synthesis, after explicit human instruction.

## CITATION REQUESTS — SEND TO CHATGPT

No new citation request is required for the drafted wording. Existing guardrails remain: `CITE-RW-001` retains EverMemBench as an arXiv work until formal proceedings metadata is verified; `CITE-RW-002` blocks absolute novelty wording about joint evaluation; and `CITE-RW-003` blocks attributing explicit active-constraint handling to PersonaMem without direct primary evidence. Each affected statement was narrowed, so none blocks RW-T02 completion.
