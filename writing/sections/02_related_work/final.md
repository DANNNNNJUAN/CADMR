Section: Related Work
Status: HUMAN_REVIEW_PENDING
Source: writing/sections/02_related_work/merged_draft.md
Claim IDs:
- RW-POS-01
- RW-POS-02
- RW-POS-03
- RW-POS-04
Citation status: CITATION_COMPLETE
Evidence status: EVIDENCE_COMPLETE
Open issues:
- RW-POS-05 and equivalent absolute novelty claims remain blocked.
- EverMemBench remains cited using its verified arXiv record.
- Working-draft and final human approval remain pending.
Overleaf ready: no

# Related Work

## 2.1 Long-Term Memory Systems for LLM Agents

Long-term memory systems differ first in how they construct and organize what can
later be recalled. Their mechanisms include observation and reflection streams,
hierarchical summaries and retention updates, movement between working context
and external stores, cached model-level representations, structured note graphs,
associative retrieval, episodic feedback, and persona-aware memory banks
[@generative_agents; @memorybank; @memgpt; @longmem; @mem0; @amem; @rmm;
@hipporag; @reflexion; @ld_agent]. These choices shape persistence and access,
but successful access does not determine whether recalled content may govern a
current response.

A second axis is maintenance under change. AgeMem treats storage, retrieval,
updating, summarization, and discarding as agent actions; APEX-MEM preserves
information evolution and reconciles conflicting records; and TSM retrieves
time-valid states across evolving events, topics, and personas [@agemem;
@apex_mem; @tsm]. CADMR begins after this candidate-recall stage and asks a
different question: whether each retrieved item is currently appropriate and
permitted to guide behavior under the present context and active constraints.

## 2.2 Benchmarks for Long-Term and Dynamic Memory

Long-term-memory benchmarks expose different stages of failure. LoCoMo and
LongMemEval cover extended-history recall, multi-session and temporal reasoning,
knowledge updates, and abstention; LOCCO studies retention and decay; and
MemBench separates factual and reflective memory while measuring effectiveness,
efficiency, and capacity [@locomo; @longmemeval; @locco; @membench]. Minerva and
MemoryAgentBench further separate memory operations such as search, editing,
comparison, test-time learning, long-range understanding, and selective
forgetting [@minerva_memory; @memoryagentbench]. These decompositions improve
intermediate observability, although their internal outputs are not equivalent
to a current per-memory usability policy.

Other benchmarks emphasize evolution and downstream use. EverMemBench and
Evo-Memory cover cross-topic or streaming histories in which decisions,
profiles, and experience change over time [@evermembench; @evo_memory]. STALE
separately observes invalidated-memory resolution, resistance to misleading
premises, and downstream adaptation [@stale]. PersonaMem evaluates alignment
with an evolving user profile, whereas Mem2ActBench requires persistent
preferences and task state to guide tool selection and parameter grounding
[@personamem; @mem2actbench]. These tasks demonstrate that memory evaluation can
extend beyond recall without requiring generic systems to emit CADMR's internal
state representation.

## 2.3 Memory Utilization, Behavioral Adaptation, and CADMR Positioning

Memory-to-action coupling is the final comparison axis. Retrieved experiences,
reflective feedback, evolving profiles, and persistent preferences can all shape
later responses or tool behavior [@memory_management_impacts; @reflexion; @rmm;
@personamem; @personalens; @evolving_conditional_memory; @mem2actbench;
@personaagent]. These results establish that memory affects execution, but they
do not make memory quality, profile alignment, temporal validity, permission,
and present actionability interchangeable.

CADMR-Bench focuses on the relationship among per-memory usability, resistance
to an operationally misleading premise, and compliance of the final response
with a shared action envelope. CADMR separately represents ordinary memory and
active constraints and exposes an intermediate usability judgment before
generation. This positioning does not imply that earlier work lacks temporal
change, conflict handling, personalization, or behavioral evaluation; it
isolates whether recalled content is authorized to affect the current action.
