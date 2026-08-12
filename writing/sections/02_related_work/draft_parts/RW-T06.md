Task: RW-T06 - Citation and positioning review
Status: COMPLETE
Review outcome: REVISION_REQUIRED
Reviewed artifact: writing/sections/02_related_work/merged_draft.md
Reviewed SHA-256: 2b6128c12eba436b679385ea1229bcefe24d7fdf51181964975f7c60493e7629
Claim IDs: RW-POS-01; RW-POS-02; RW-POS-03; RW-POS-04; RW-POS-05 (BLOCKED)
Evidence sources:
- writing/sections/02_related_work/draft_parts/RW-T01.md
- writing/sections/02_related_work/draft_parts/RW-T02.md
- writing/sections/02_related_work/draft_parts/RW-T03.md
- writing/sections/02_related_work/draft_parts/RW-T04.md
- writing/sections/02_related_work/evidence.md
- writing/sections/02_related_work/citations.md
- writing/sections/02_related_work/related_work_matrix.md
- writing/sections/02_related_work/cadmr_positioning_matrix.md
- writing/sections/01_introduction/final.md
- writing/claims.yaml
- writing/terminology.yaml
- writing/citation_manifest.yaml
- writing/citation_requests.yaml
- references/references.bib
- all 28 cited local primary PDFs under references/papers/
- CADMR-Bench/README.md
- cadmr/stores.py
- cadmr/usability_judge.py
- cadmr/usability_state.py
- cadmr/pipeline.py
- cadmr/verifier.py
Citation status: All 28 visible keys are verified and registered; placement revision is required for the LoCoMo/LongMemEval and LOCCO/MemBench cluster.
Open issues:
- MAJOR: remove the unsupported completeness comparison attached to STALE.
- MAJOR: replace the PersonaMem absence formulation with a scoped statement about its reported evaluation target.
- MAJOR: split the first benchmark citation cluster so paper-specific citations are attached to the corresponding sentences.
- MINOR/STYLE: neutralize three evaluative or chronology-sensitive phrases.
- EverMemBench remains cited using its verified arXiv record.
- RW-POS-05 remains BLOCKED.

# Exact Reviewed Draft

# Related Work

## 2.1 Long-Term Memory Systems for LLM Agents

Long-term memory systems differ in what they preserve and how recalled information enters later reasoning. Earlier memory-augmented architectures established several lifecycle patterns: Generative Agents combines an observation stream with reflection and planning; MemoryBank uses dialogue records, hierarchical summaries, user portraits, and retention updates; MemGPT manages movement between limited context and external stores; and LongMem provides model-level breadth by retrieving cached attention representations through a decoupled reader [@generative_agents; @memorybank; @memgpt; @longmem]. These designs extend persistent memory through selective recording, summarization, retention, context management, and representation reuse.

Later systems emphasize structured organization, reflection, and personalization. Mem0 extracts and consolidates conversational memories in vector or graph stores, A-Mem links and updates structured notes, and RMM uses prospective and retrospective reflection to organize memory and refine retrieval [@mem0; @amem; @rmm]. HippoRAG supports associative multi-hop retrieval through knowledge-graph organization and Personalized PageRank; Reflexion reuses verbal feedback stored as episodic experience; and LD-Agent combines topic-based retrieval with short- and long-term memory and evolving personas [@hipporag; @reflexion; @ld_agent]. Collectively, these approaches make construction and organization central to what can later be recalled and reused.

Memory maintenance has also become agentic and temporally explicit. AgeMem learns storage, retrieval, updating, summarization, and discarding operations; APEX-MEM preserves information evolution and reconciles conflicting records at query time; and TSM retrieves time-valid context from evolving events, topics, and personas [@agemem; @apex_mem; @tsm]. Temporal validity and conflict reconciliation therefore already form important parts of memory management. CADMR addresses a complementary question after candidate recall: whether remembered information is currently appropriate and permitted to guide behavior under the present context and active constraints.

## 2.2 Benchmarks for Long-Term and Dynamic Memory

Long-term-memory benchmarks have expanded from retrieval toward multi-session reasoning and change over time. LoCoMo evaluates recall and reasoning over extended conversations, while LongMemEval isolates information extraction, multi-session and temporal reasoning, knowledge updates, and abstention within extended user-assistant histories. This decomposition helps distinguish failure to locate relevant history from failure to reason over it, update it, or abstain appropriately. LOCCO studies retention and decay, and MemBench distinguishes factual and reflective memory while considering effectiveness, efficiency, and capacity [@locomo; @longmemeval; @locco; @membench]. Their scores consequently reflect different combinations of access, temporal interpretation, updating, retention, and response quality rather than one uniform notion of memory performance.

Operation-oriented benchmarks expose additional failure stages. Minerva tests atomic and compositional search, recall, editing, matching, comparison, and stateful processing, whereas MemoryAgentBench evaluates retrieval, test-time learning, long-range understanding, and selective forgetting in incremental interaction [@minerva_memory; @memoryagentbench]. Their competency-specific outputs can separate failures that an end-to-end answer score would combine. EverMemBench adds multi-party, cross-topic, and evolving-decision settings, and Evo-Memory evaluates streaming retrieval, integration, reuse, and experience update [@evermembench; @evo_memory]. Operation traces and memory-awareness measures can provide partial intermediate evidence about memory processing, but they are not explicit predictions of current memory usability or CADMR usage states.

The closest behavioral benchmarks expose distinct outputs. STALE separately evaluates whether invalidated memory is resolved, misleading premises are resisted, and downstream behavior adapts [@stale]. Its probes make both state assessment and behavioral consequences observable without covering every current-usability relation. PersonaMem evaluates evolving user profiles and current-profile response alignment without establishing separately represented active constraints [@personamem]. Mem2ActBench requires persistent preferences and task state to guide tool selection and parameter grounding, directly evaluating memory-supported action [@mem2actbench]. Answer correctness, profile alignment, intermediate probes, and executable action thus reveal different stages of memory use; generic systems can be evaluated behaviorally without emitting CADMR's internal states.

## 2.3 Memory Utilization, Behavioral Adaptation, and CADMR Positioning

Memory content can affect execution independently of retrieval accuracy. Prior work identifies an experience-following tendency: greater similarity between a current task and a retrieved experience is associated with greater similarity in the agent's subsequent output. Controlled interventions further show that noisy or misaligned experiences may influence later behavior [@memory_management_impacts]. Reflective feedback and retrieval refinement can likewise influence later decisions [@reflexion; @rmm]. These mechanisms can improve experience reuse, but memory quality is not equivalent to current memory usability.

Personalization systems connect evolving history to responses through current profiles, situational context, and feedback-updated records [@personamem; @personalens; @evolving_conditional_memory]. Memory-supported action systems similarly connect persistent preferences to tool behavior and refine personalized memory from action outcomes [@mem2actbench; @personaagent]. These capabilities already link memory to downstream behavior, yet profile alignment is not automatically active-constraint reasoning, and tool success is not explicit usability resolution. STALE further establishes premise resistance and behavioral adaptation as evaluation targets [@stale]; premise resistance is one component of the broader judgment-to-action relationship.

Prior systems and benchmarks therefore address temporal evolution, conflict reconciliation, personalization, invalidation, premise resistance, and memory-supported action. CADMR-Bench positively organizes current memory usability, premise resistance, and judgment-to-action consistency within one evaluation framework. CADMR separately represents ordinary memory and active constraints, exposes an intermediate usability judgment, and evaluates whether final behavior follows that judgment. Temporal validity alone is not an active constraint, generic baselines need not emit CADMR usage states, and this positioning does not imply that earlier work lacks conflict handling, personalization, behavioral evaluation, or memory-to-action integration.

# Counts

- Section 2.1: 259 words, 3 paragraphs.
- Section 2.2: 298 words, 3 paragraphs.
- Section 2.3: 247 words, 3 paragraphs.
- Total visible body: 804 words, 9 paragraphs, 3 subsections.
- Unique visible citation keys: 28.

# Sentence-Level Evidence Audit

Key: `Close` records whether citation placement is sufficiently close. Project descriptions use repository paths rather than external citations.

| ID | Exact sentence | Type | Attached support | Primary evidence | Strength | Close | Revision |
|---|---|---|---|---|---|---|---|
| 2.1-P1-S1 | Long-term memory systems differ in what they preserve and how recalled information enters later reasoning. | SYNTHESIS | Paragraph cluster | RW-T01; system PDFs | FULL | YES | NO |
| 2.1-P1-S2 | Earlier memory-augmented architectures established several lifecycle patterns: Generative Agents combines an observation stream with reflection and planning; MemoryBank uses dialogue records, hierarchical summaries, user portraits, and retention updates; MemGPT manages movement between limited context and external stores; and LongMem provides model-level breadth by retrieving cached attention representations through a decoupled reader [@generative_agents; @memorybank; @memgpt; @longmem]. | DIRECT + SYNTHESIS | `generative_agents`, `memorybank`, `memgpt`, `longmem` | corresponding four PDFs | PARTIAL | YES | YES: remove evaluative “breadth” |
| 2.1-P1-S3 | These designs extend persistent memory through selective recording, summarization, retention, context management, and representation reuse. | SYNTHESIS | preceding cluster | corresponding four PDFs | FULL | YES | NO |
| 2.1-P2-S1 | Later systems emphasize structured organization, reflection, and personalization. | SYNTHESIS | paragraph clusters | RW-T01; six PDFs | FULL | YES | NO |
| 2.1-P2-S2 | Mem0 extracts and consolidates conversational memories in vector or graph stores, A-Mem links and updates structured notes, and RMM uses prospective and retrospective reflection to organize memory and refine retrieval [@mem0; @amem; @rmm]. | DIRECT | `mem0`, `amem`, `rmm` | corresponding PDFs | FULL | YES | NO |
| 2.1-P2-S3 | HippoRAG supports associative multi-hop retrieval through knowledge-graph organization and Personalized PageRank; Reflexion reuses verbal feedback stored as episodic experience; and LD-Agent combines topic-based retrieval with short- and long-term memory and evolving personas [@hipporag; @reflexion; @ld_agent]. | DIRECT | `hipporag`, `reflexion`, `ld_agent` | corresponding PDFs | FULL | YES | NO |
| 2.1-P2-S4 | Collectively, these approaches make construction and organization central to what can later be recalled and reused. | SYNTHESIS | preceding clusters | six PDFs | FULL | YES | NO |
| 2.1-P3-S1 | Memory maintenance has also become agentic and temporally explicit. | SYNTHESIS | paragraph cluster | RW-T01; three PDFs | FULL | YES | NO; chronology is defensible and non-exclusive |
| 2.1-P3-S2 | AgeMem learns storage, retrieval, updating, summarization, and discarding operations; APEX-MEM preserves information evolution and reconciles conflicting records at query time; and TSM retrieves time-valid context from evolving events, topics, and personas [@agemem; @apex_mem; @tsm]. | DIRECT | `agemem`, `apex_mem`, `tsm` | corresponding PDFs | FULL | YES | NO |
| 2.1-P3-S3 | Temporal validity and conflict reconciliation therefore already form important parts of memory management. | SYNTHESIS | preceding cluster | `apex_mem`, `tsm` PDFs | FULL | YES | NO |
| 2.1-P3-S4 | CADMR addresses a complementary question after candidate recall: whether remembered information is currently appropriate and permitted to guide behavior under the present context and active constraints. | POSITIONING | repository evidence | terminology; stores; judge; README | FULL | N/A | NO |
| 2.2-P1-S1 | Long-term-memory benchmarks have expanded from retrieval toward multi-session reasoning and change over time. | SYNTHESIS | paragraph cluster | benchmark PDFs | PARTIAL | YES | YES: narrow linear progression |
| 2.2-P1-S2 | LoCoMo evaluates recall and reasoning over extended conversations, while LongMemEval isolates information extraction, multi-session and temporal reasoning, knowledge updates, and abstention within extended user-assistant histories. | DIRECT | keys occur two sentences later | `locomo`, `longmemeval` PDFs | FULL | NO | YES: attach keys here |
| 2.2-P1-S3 | This decomposition helps distinguish failure to locate relevant history from failure to reason over it, update it, or abstain appropriately. | SYNTHESIS | delayed `longmemeval` | `longmemeval` PDF | FULL | PARTIAL | YES with preceding citation move |
| 2.2-P1-S4 | LOCCO studies retention and decay, and MemBench distinguishes factual and reflective memory while considering effectiveness, efficiency, and capacity [@locomo; @longmemeval; @locco; @membench]. | DIRECT | four-key cluster | `locco`, `membench` PDFs | FULL | PARTIAL | YES: retain only `locco`, `membench` here |
| 2.2-P1-S5 | Their scores consequently reflect different combinations of access, temporal interpretation, updating, retention, and response quality rather than one uniform notion of memory performance. | SYNTHESIS | preceding benchmark evidence | four PDFs | FULL | YES | NO |
| 2.2-P2-S1 | Operation-oriented benchmarks expose additional failure stages. | SYNTHESIS | paragraph clusters | four PDFs | FULL | YES | NO |
| 2.2-P2-S2 | Minerva tests atomic and compositional search, recall, editing, matching, comparison, and stateful processing, whereas MemoryAgentBench evaluates retrieval, test-time learning, long-range understanding, and selective forgetting in incremental interaction [@minerva_memory; @memoryagentbench]. | DIRECT | `minerva_memory`, `memoryagentbench` | corresponding PDFs | FULL | YES | NO |
| 2.2-P2-S3 | Their competency-specific outputs can separate failures that an end-to-end answer score would combine. | SYNTHESIS | preceding cluster | corresponding PDFs | FULL | YES | NO |
| 2.2-P2-S4 | EverMemBench adds multi-party, cross-topic, and evolving-decision settings, and Evo-Memory evaluates streaming retrieval, integration, reuse, and experience update [@evermembench; @evo_memory]. | DIRECT | `evermembench`, `evo_memory` | corresponding PDFs | FULL | YES | NO |
| 2.2-P2-S5 | Operation traces and memory-awareness measures can provide partial intermediate evidence about memory processing, but they are not explicit predictions of current memory usability or CADMR usage states. | COMPARATIVE | preceding cluster | two PDFs; positioning matrix | FULL | YES | NO |
| 2.2-P3-S1 | The closest behavioral benchmarks expose distinct outputs. | COMPARATIVE | following citations | RW-T04 matrix | FULL | YES | NO |
| 2.2-P3-S2 | STALE separately evaluates whether invalidated memory is resolved, misleading premises are resisted, and downstream behavior adapts [@stale]. | DIRECT | `stale` | `references/papers/stale.pdf` | FULL | YES | NO |
| 2.2-P3-S3 | Its probes make both state assessment and behavioral consequences observable without covering every current-usability relation. | COMPARATIVE | `stale`; project comparison | STALE PDF; RW-T04 | PARTIAL | YES | YES: remove undefined completeness comparison |
| 2.2-P3-S4 | PersonaMem evaluates evolving user profiles and current-profile response alignment without establishing separately represented active constraints [@personamem]. | DIRECT + COMPARATIVE | `personamem` | PersonaMem PDF; RW-T04 | PARTIAL | YES | YES: scope to reported evaluation target |
| 2.2-P3-S5 | Mem2ActBench requires persistent preferences and task state to guide tool selection and parameter grounding, directly evaluating memory-supported action [@mem2actbench]. | DIRECT | `mem2actbench` | Mem2ActBench PDF | FULL | YES | NO |
| 2.2-P3-S6 | Answer correctness, profile alignment, intermediate probes, and executable action thus reveal different stages of memory use; generic systems can be evaluated behaviorally without emitting CADMR's internal states. | SYNTHESIS + CADMR_PROJECT_DESCRIPTION | preceding papers; README | PDFs; CADMR-Bench/README.md | FULL | YES | NO |
| 2.3-P1-S1 | Memory content can affect execution independently of retrieval accuracy. | SYNTHESIS | following study | memory-management PDF | FULL | YES | NO |
| 2.3-P1-S2 | Prior work identifies an experience-following tendency: greater similarity between a current task and a retrieved experience is associated with greater similarity in the agent's subsequent output. | DIRECT | citation after next linked sentence | `memory_management_impacts` PDF | FULL | YES | NO |
| 2.3-P1-S3 | Controlled interventions further show that noisy or misaligned experiences may influence later behavior [@memory_management_impacts]. | DIRECT | `memory_management_impacts` | corresponding PDF | FULL | YES | NO |
| 2.3-P1-S4 | Reflective feedback and retrieval refinement can likewise influence later decisions [@reflexion; @rmm]. | SYNTHESIS | `reflexion`, `rmm` | corresponding PDFs | FULL | YES | NO |
| 2.3-P1-S5 | These mechanisms can improve experience reuse, but memory quality is not equivalent to current memory usability. | SYNTHESIS + POSITIONING | preceding papers; terminology | PDFs; terminology.yaml | FULL | YES | OPTIONAL STYLE: replace “improve” with neutral scope wording |
| 2.3-P2-S1 | Personalization systems connect evolving history to responses through current profiles, situational context, and feedback-updated records [@personamem; @personalens; @evolving_conditional_memory]. | DIRECT + SYNTHESIS | three-key cluster | corresponding PDFs | FULL | YES | NO |
| 2.3-P2-S2 | Memory-supported action systems similarly connect persistent preferences to tool behavior and refine personalized memory from action outcomes [@mem2actbench; @personaagent]. | DIRECT + SYNTHESIS | two-key cluster | corresponding PDFs | FULL | YES | NO |
| 2.3-P2-S3 | These capabilities already link memory to downstream behavior, yet profile alignment is not automatically active-constraint reasoning, and tool success is not explicit usability resolution. | COMPARATIVE | preceding clusters; terminology | PDFs; RW-T04; terminology | FULL | YES | NO |
| 2.3-P2-S4 | STALE further establishes premise resistance and behavioral adaptation as evaluation targets [@stale]; premise resistance is one component of the broader judgment-to-action relationship. | DIRECT + POSITIONING | `stale` | STALE PDF; terminology | FULL | YES | NO |
| 2.3-P3-S1 | Prior systems and benchmarks therefore address temporal evolution, conflict reconciliation, personalization, invalidation, premise resistance, and memory-supported action. | SYNTHESIS | preceding section-wide sources | cited PDFs | FULL | YES | NO |
| 2.3-P3-S2 | CADMR-Bench positively organizes current memory usability, premise resistance, and judgment-to-action consistency within one evaluation framework. | CADMR_PROJECT_DESCRIPTION | repository evidence | CADMR-Bench/README.md; metrics | FULL | N/A | YES: remove “positively” |
| 2.3-P3-S3 | CADMR separately represents ordinary memory and active constraints, exposes an intermediate usability judgment, and evaluates whether final behavior follows that judgment. | CADMR_PROJECT_DESCRIPTION | repository evidence | stores; judge; pipeline; verifier; README | FULL | N/A | NO: “evaluates whether” is accurate and non-guaranteeing |
| 2.3-P3-S4 | Temporal validity alone is not an active constraint, generic baselines need not emit CADMR usage states, and this positioning does not imply that earlier work lacks conflict handling, personalization, behavioral evaluation, or memory-to-action integration. | POSITIONING | terminology and repository | terminology.yaml; README; RW-T04 | FULL | N/A | NO |

# Citation-Cluster Audit

| Cluster | Clause-level result | Shared synthesis | Split/move | Representation |
|---|---|---|---|---|
| `generative_agents; memorybank; memgpt; longmem` | All four clauses are directly supported. | Lifecycle-pattern synthesis is supported. | No split required. | All four substantive; replace only “breadth.” |
| `mem0; amem; rmm` | Extraction/consolidation, linked note evolution, and two-direction reflection are directly supported. | Structured construction/organization is supported. | No. | All substantive. |
| `hipporag; reflexion; ld_agent` | PPR graph retrieval, episodic reflection, and dual-bank/persona dialogue clauses are directly supported. | Reflection/personalization grouping is fair. | No. | All substantive. |
| `agemem; apex_mem; tsm` | Learned operations, preserved evolution/conflict resolution, and time-valid retrieval are directly supported. | Temporal/agentic synthesis is supported without equating temporal validity and constraints. | No. | All substantive. |
| `locomo; longmemeval; locco; membench` | Every paper supports its attributed clause. | Broad benchmark synthesis is supported. | YES: move `locomo; longmemeval` to their sentence and leave `locco; membench` on theirs. | All substantive. |
| `minerva_memory; memoryagentbench` | Atomic/composite operations and four competencies are directly supported. | Failure-stage synthesis is fair. | No. | Both substantive. |
| `evermembench; evo_memory` | Collaborative/cross-topic evolution and streaming experience update are directly supported. | Intermediate-evidence boundary is fair. | No. | Both substantive; EverMemBench remains arXiv. |
| `personamem; personalens; evolving_conditional_memory` | Current profiles, situational context, and feedback-updated records map respectively to the three papers. | Personalization synthesis is supported. | No. | All substantive. |
| `mem2actbench; personaagent` | Tool/parameter grounding and memory-action feedback are directly supported. | Memory-supported action synthesis is supported. | No. | Both substantive. |

# Closest-Comparator Fairness Audit

| Comparator | Credited capability and evidence | Overlap with CADMR | Claimed difference | Fairness decision |
|---|---|---|---|---|
| STALE | Invalidation, State Resolution, Premise Resistance, and Implicit Policy Adaptation; directly stated in the STALE paper. | Strong overlap on invalidation, premise resistance, intermediate state assessment, and behavior. | Draft says it does not cover every current-usability relation. | Capability credit is fair; difference is vague and unsupported as written. Narrowing is mandatory. |
| PersonaMem | Evolving profiles and current-profile response alignment; primary task definition. | State evolution and downstream alignment. | Draft infers no separately represented active constraints. | Overlap is fair; absence formulation is too strong. Reframe around the reported evaluation target. |
| Mem2ActBench | Tool selection, parameter grounding, and executable memory-supported action; primary benchmark construction. | Direct memory-to-action overlap. | Usability resolution remains conceptually distinct from action success. | Fair and not understated. |
| LongMemEval | Extraction, multi-session/temporal reasoning, updates, and abstention; primary benchmark definition. | Validity, update, and long-horizon reasoning. | Different outputs and stages rather than explicit CADMR states. | Fair, but citation must move closer. |
| MemoryAgentBench | Retrieval, test-time learning, long-range understanding, selective forgetting; primary benchmark definition. | Update, forgetting, and intermediate competencies. | Competency outputs are not explicit usability predictions. | Fair and appropriately scoped. |
| APEX-MEM | Preserved information evolution and query-time conflict resolution; primary system paper. | Strong temporal/conflict overlap. | CADMR additionally frames current usability and downstream consistency as explicit targets. | Fair; does not deny conflict handling. |
| TSM | Time-valid, duration-consistent retrieval from evolving states; primary system paper. | Temporal validity and response conditioning. | Temporal validity alone is not an active constraint. | Fair and definitionally precise. |
| PersonaAgent | Personalized memory connected to actions and refined by outcomes; primary paper. | Direct memory-action integration. | Action success is distinct from explicit usability resolution. | Fair and not understated. |
| memory_management_impacts | Experience-following, memory addition/deletion, and behavioral effects; primary empirical study. | Shows that retrieved experience influences behavior. | Does not provide CADMR current-usability labels. | Draft does not overstate this difference; wording is conditional and fair. |

# Active-Constraint Audit

- “currently appropriate and permitted to guide behavior” matches the canonical memory-usability definition. “Appropriate” captures present context, state, goal, and subject; “permitted” captures active restrictions. Retain both.
- PersonaMem sentence: primary evidence directly supports evolving profiles and current-profile response alignment. It does not directly support the stronger absence wording “without establishing.” Use a scoped target statement instead.
- Persistent preferences and task state in Mem2ActBench are not relabeled as active constraints.
- Temporal validity in TSM is explicitly kept distinct from active constraints.
- Query-time conflict resolution in APEX-MEM is credited without calling it constraint-based usability resolution.
- STALE invalidation is credited without treating it as the complete active-constraint problem.

# Judgment-to-Action Audit

- Retrieval, memory operations, memory-awareness measures, profile alignment, state assessment, premise resistance, executable tool action, and final adaptation remain distinct.
- EverMemBench awareness and Evo-Memory traces are described as partial intermediate evidence, not explicit usability judgments.
- PersonaMem profile alignment is not equated with constraint compliance.
- Mem2ActBench tool success is not equated with usability resolution.
- STALE State Resolution is not equated with complete judgment-to-action consistency.
- Generic systems are explicitly not required to emit CADMR usage states, consistent with `CADMR-Bench/README.md`.

# CADMR Project-Description Audit

| Claim | Repository evidence | Exactness and guarantee check | Placement decision |
|---|---|---|---|
| CADMR-Bench organizes current usability, premise resistance, and judgment-to-action consistency. | `CADMR-Bench/README.md`, `cadmr/metrics.py`, benchmark probing dimensions | Supported as project organization; remove stylistic “positively.” It does not assert performance. | Appropriate as final Related Work positioning. |
| CADMR separately represents ordinary memory and active constraints. | `cadmr/stores.py`, `cadmr/schemas.py`, `cadmr/pipeline.py` | Exact and direct. | Appropriate high-level distinction; details belong later. |
| CADMR exposes an intermediate usability judgment. | `cadmr/usability_judge.py`, `cadmr/usability_state.py`, structured output in `pipeline.py` | Exact and direct. | Appropriate at this level. |
| CADMR evaluates whether final behavior follows that judgment. | `CADMR-Bench/README.md`, `cadmr/metrics.py`, `cadmr/verifier.py`, `cadmr/pipeline.py` | “Evaluates whether” is accurate; it does not imply that consistency is ensured. The default no-op verifier makes guarantee language especially inappropriate. | Retain “evaluates whether”; defer implementation details. |

# Novelty, Historical Progression, Readability, and Repetition

## Novelty and Absence Claims

- No explicit first, only, sole, unique, most-comprehensive, or previously-unexplored claim appears.
- `RW-POS-05` remains BLOCKED.
- The STALE completeness phrase is a soft unsupported comparison and must be removed.
- The PersonaMem absence phrase should be scoped to its reported target rather than inferred system absence.
- “expanded from retrieval toward” may imply a strict field progression; use a non-linear coverage statement.

## Historical Progression

- “Earlier memory-augmented architectures” is defensible for the grouped early systems and does not claim that they lack later capabilities.
- “Later systems” is chronologically defensible but can remain because mechanisms, not dates, carry the argument.
- “Memory maintenance has also become agentic and temporally explicit” is representative trend wording supported by AgeMem, APEX-MEM, and TSM.
- “expanded from retrieval toward” should be narrowed because it can suggest a single linear benchmark history.

## Readability

- Nine paragraphs and three subsections are appropriate; no expansion or further compression is recommended.
- Grouped mechanism sentences are dense but readable because each uses parallel clauses and one local citation cluster.
- The first benchmark paragraph has the only materially confusing citation attachment.
- “LongMem provides model-level breadth” and “CADMR-Bench positively organizes” are unnecessary evaluative modifiers.
- The two short local CADMR transitions and one final positioning paragraph are not excessive.

## Semantic Repetition

- Related Work necessarily revisits the Introduction's literature families, but adds technical mechanism and comparator distinctions.
- STALE, PersonaMem, and Mem2ActBench appear in Sections 2.2 and 2.3 for different purposes: benchmark scope first, conceptual boundary second. Their second mentions are compressed and justified.
- Reflexion and RMM appear in Sections 2.1 and 2.3 as system mechanisms and then as behavioral synthesis; the second mention avoids repeating architecture details.
- No scheduling vignette, four-concept definition block, or contribution list is repeated.
- No content should be removed solely for repetition during RW-T07.

# Citation and Bibliography Validation

- All 28 visible keys exist in `references/references.bib`.
- All 28 visible keys exist in `writing/citation_manifest.yaml`.
- BibTeX contains 31 entries and no duplicate keys.
- Every paper-specific clause has primary-source support.
- One citation-placement defect remains: the four-key LoCoMo/LongMemEval/LOCCO/MemBench group is attached only to the latter sentence and should be split.
- Verified formal publications are preserved where registered. EverMemBench remains an arXiv preprint.
- No new citation request is needed; all support problems can be resolved by moving citations or narrowing wording.

# Classified Issues and Exact Proposed Revisions

## BLOCKING

None.

## MAJOR

1. Affected sentences: the LoCoMo/LongMemEval sentence and the LOCCO/MemBench sentence. Issue: citation placement. Evidence: all four PDFs support their clauses, but the four-key cluster is attached only to the latter sentence. Proposed revisions:
   - “LoCoMo evaluates recall and reasoning over extended conversations, while LongMemEval isolates information extraction, multi-session and temporal reasoning, knowledge updates, and abstention within extended user-assistant histories [@locomo; @longmemeval].”
   - “LOCCO studies retention and decay, and MemBench distinguishes factual and reflective memory while considering effectiveness, efficiency, and capacity [@locco; @membench].”
   Mandatory before approval: YES.
2. Affected sentence: “Its probes make both state assessment and behavioral consequences observable without covering every current-usability relation.” Issue: unsupported completeness comparison and vague scope. Evidence: STALE directly supports the first clause; no registered exhaustive relation set supports the second. Proposed revision: “Its probes make both state assessment and behavioral consequences observable.” Mandatory before approval: YES.
3. Affected sentence: “PersonaMem evaluates evolving user profiles and current-profile response alignment without establishing separately represented active constraints [@personamem].” Issue: absence inferred from reported scope. Evidence: PersonaMem directly reports evolving-profile inference and response alignment; active constraints are not an explicit target of its reported evaluation, but silence does not establish system absence. Proposed revision: “PersonaMem evaluates evolving user profiles and current-profile response alignment, while separately represented active constraints are not an explicit target of its reported evaluation [@personamem].” Mandatory before approval: YES.

## MINOR

1. Affected sentence: “Long-term-memory benchmarks have expanded from retrieval toward multi-session reasoning and change over time.” Issue: potentially linear historical framing. Proposed revision: “Long-term-memory benchmarks cover retrieval, multi-session reasoning, and change over time.” Mandatory before approval: recommended for fairness, not evidence-blocking.

## STYLE

1. Affected clause: “LongMem provides model-level breadth by retrieving...” Proposed revision: “LongMem represents a model-level approach by retrieving cached attention representations through a decoupled reader.” Mandatory: NO, but recommended for neutrality.
2. Affected sentence: “CADMR-Bench positively organizes current memory usability, premise resistance, and judgment-to-action consistency within one evaluation framework.” Proposed revision: remove “positively.” Mandatory: NO, but recommended.
3. Affected sentence: “These mechanisms can improve experience reuse, but memory quality is not equivalent to current memory usability.” Optional revision: “These mechanisms concern how experience is selected and reused, but memory quality is not equivalent to current memory usability.” Mandatory: NO.

# Remaining Citation Requests

- `CITE-RW-001`: formal proceedings metadata for EverMemBench remains unresolved and non-blocking; the visible draft correctly uses the verified arXiv record.
- `CITE-RW-002`: exhaustive first/only joint-evaluation support remains unresolved; the corresponding claim is blocked and absent.
- `CITE-RW-003`: explicit active-constraint handling in PersonaMem remains unresolved; the visible wording must be narrowed to its reported evaluation target.
- No new citation request was created.

# Self-Review

- Complete draft reproduction: PASS.
- Sentence coverage: PASS, all 40 sentences audited.
- Clause-level cluster audit: PASS, all nine required clusters checked.
- Primary-source review: PASS, all 28 local PDFs inspected.
- Comparator fairness: REVISION_REQUIRED for STALE and PersonaMem wording.
- Citation grounding: REVISION_REQUIRED for one split placement.
- CADMR terminology and project evidence: PASS.
- Novelty restraint: PASS; RW-POS-05 remains blocked.
- Readability and subsection control: PASS.
- Scope compliance: PASS; manuscript, claims, bibliography, Introduction, code, and results were not modified.

# Questions for ChatGPT

1. Does removing the STALE completeness clause preserve enough distinction while fully crediting its three evaluation dimensions?
2. Is the proposed PersonaMem target-scoped wording sufficiently cautious, or should active constraints be omitted from that sentence entirely?
3. Should the first benchmark paragraph use two citation clusters exactly as proposed?
4. Is “Long-term-memory benchmarks cover...” preferable to the current progression wording?
5. Does “represents a model-level approach” describe LongMem more neutrally than “provides model-level breadth”?
6. Should “appropriate and permitted” remain paired to preserve both contextual suitability and constraint permission?
7. Does the final CADMR positioning remain suitably high-level without implying a consistency guarantee?

# Recommended Next Task

RW-T07 - Human-guided revision. Apply only the three mandatory revisions and any human-approved MINOR/STYLE revisions. Do not begin automatically.
