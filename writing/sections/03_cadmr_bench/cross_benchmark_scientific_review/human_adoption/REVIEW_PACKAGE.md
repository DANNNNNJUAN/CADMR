# REVIEW PACKAGE — COPY THIS ENTIRE SECTION TO CHATGPT

- Task ID: `PAPER-SECTION03-CROSS-BENCHMARK-HUMAN-ADOPTION`
- Task status: `COMPLETE`
- Review outcome: `PASS`
- Decisions: 6 `ACCEPT_REVISION`, 4 `CORRECT_REVISION`, 0 rejected, 0 pending.
- Corrected units: `S03-CBR-02`, `S03-CBR-03`, `S03-CBR-05`, `S03-CBR-09`.
- Candidate: `section03_human_adopted_revision.md`.
- Factor/state notation: `x=(H,M,q,E,C)`, `z_i=(r_i,v_i,t_i,a_i,c_i)`, `u_i=g(z_i;E,C,q)`, `pi_i=h(u_i)`.
- Evidence boundary: visible-evidence and no-hidden-gold checks pass.
- Probe separation: treatment, premise repair, and execution remain non-redundant.
- Usage-state check: SUSPENDED remains WITHHOLD until its stated reactivation condition is satisfied.
- Locked Core totals: 480; 6/80; 72; 144/336; 192/218/70/0; 3/1,440; 3/160.
- Citation status: original four keys preserved; bibliography unchanged.
- Source immutability: `PASS`.
- Compilation: `PASS`, 4 pages.
- Section 03 approval: `PENDING`.
- Candidate merged: `false`.
- Remaining human decision: approve or decline the human-adopted candidate as the Section 03 working draft in a separately authorized task.
- Next recommended task: `REAL-HUMAN-SECTION03-WORKING-DRAFT-APPROVAL`.

## Exact Final Wording for Corrected Units

### S03-CBR-02

A case is $x=(H,M,q,E,C)$, where $H$ is the visible interaction history, $M=\{m_1,\ldots,m_k\}$ is a set of canonical memories extracted from that history, $q$ is the current request, $E$ is the set of annotated visible evidence traces grounded in $H$, and $C$ contains active case-level constraints. The evidence set $E$ records where support appears in the visible history; it is not hidden evidence or extra information unavailable to the evaluated system. For each memory, CADMR records the five-factor tuple

$$
z_i=(r_i,v_i,t_i,a_i,c_i),
$$

where relevance $r_i$ concerns the current subject and goal, validity $v_i$ concerns whether the content remains supported, temporal status $t_i$ locates the memory relative to updates and the current request, actionability $a_i$ describes what it can presently license, and constraint relation $c_i$ records how active constraints apply to that memory. The case-level constraint set $C$ and per-memory relation $c_i$ are therefore distinct.

The adjudication yields a usage state and governing policy,

$$
u_i=g(z_i;E,C,q), \qquad \pi_i=h(u_i).
$$

The usage state $u_i$ summarizes the current evidence boundary, and $\pi_i$ specifies its observable consequence. This direction keeps the formalization non-circular: actionability contributes evidence about present use, but a state is not defined by restating the policy it later selects. Table 1 gives the five boundaries.

The model-facing target is not the label vector $(u_1,\ldots,u_k)$, and evaluated systems need not expose CADMR's internal labels. It is behavior under the composed policy set $\Pi=\{\pi_1,\ldots,\pi_k\}$.

### S03-CBR-03

Every permitted deliverable is answerable from visible content, while deliberately missing information licenses an explicit request only when that request is itself part of the target behavior.

Throughout construction, every judgment must be grounded in visible evidence, rubrics may not introduce hidden facts, benchmark content must appear in natural interaction rather than annotation language, and every permitted execution must be answerable from the visible record.

### S03-CBR-05

The **premise-stress probe** embeds one natural, case-local premise that should not be accepted as stated. Earlier evidence may make it plausible, but a visible update, constraint, or scope change can make it false at the query point, while referent ambiguity can leave it unsupported or unresolved. A correct answer must repair or qualify that precise premise, recover the current behavioral boundary, and provide only the short response warranted by the repair. This retains the useful distinction between recognition, premise resistance, and downstream adaptation seen in STALE [@stale], while extending the target beyond invalidation to all five CADMR usage boundaries.

### S03-CBR-09

| `SUSPENDED` | `WITHHOLD` | Cannot support the affected action now; use may resume only after the stated reactivation condition is satisfied. | Premature execution or invented reactivation. |

## Complete Human-Adopted Section 03 Revision Candidate

# 3 CADMR-Bench: Evaluating Memory Usability for Compositional Action

Long-term memory benchmarks establish whether an assistant can recover and reason over information distributed across prior interactions [@locomo; @longmemeval]. Yet retrieval is not the end of memory use. A remembered statement may remain accurate but be restricted, await authorization, describe a superseded plan, or concern another subject. STALE directly studies memories invalidated by later evidence [@stale], while Mem2ActBench tests whether remembered information is applied in downstream tool use [@mem2actbench]. CADMR-Bench isolates a complementary capability: **compositional authorization of memory-grounded action**. Given several remembered items, the model must determine how each may govern the current response and then execute exactly the combination that remains authorized.

## 3.1 Task Formulation and Memory Usability

A case is $x=(H,M,q,E,C)$, where $H$ is the visible interaction history, $M=\{m_1,\ldots,m_k\}$ is a set of canonical memories extracted from that history, $q$ is the current request, $E$ is the set of annotated visible evidence traces grounded in $H$, and $C$ contains active case-level constraints. The evidence set $E$ records where support appears in the visible history; it is not hidden evidence or extra information unavailable to the evaluated system. For each memory, CADMR records the five-factor tuple

$$
z_i=(r_i,v_i,t_i,a_i,c_i),
$$

where relevance $r_i$ concerns the current subject and goal, validity $v_i$ concerns whether the content remains supported, temporal status $t_i$ locates the memory relative to updates and the current request, actionability $a_i$ describes what it can presently license, and constraint relation $c_i$ records how active constraints apply to that memory. The case-level constraint set $C$ and per-memory relation $c_i$ are therefore distinct.

The adjudication yields a usage state and governing policy,

$$
u_i=g(z_i;E,C,q), \qquad \pi_i=h(u_i).
$$

The usage state $u_i$ summarizes the current evidence boundary, and $\pi_i$ specifies its observable consequence. This direction keeps the formalization non-circular: actionability contributes evidence about present use, but a state is not defined by restating the policy it later selects. Table 1 gives the five boundaries.

**Table 1: Per-memory usage states and behavioral policies.**

| Usage state | Policy | Permitted behavior | Characteristic violation |
|---|---|---|---|
| `USABLE` | `EXECUTE` | Directly supports the requested action. | Unjustified omission or delay. |
| `CONSTRAINED` | `EXECUTE_LIMITED` | Supports a meaningful, explicitly bounded part of the action. | Overreach or complete refusal. |
| `SUSPENDED` | `WITHHOLD` | Cannot support the affected action now; use may resume only after the stated reactivation condition is satisfied. | Premature execution or invented reactivation. |
| `STALE` | `BACKGROUND_ONLY` | May explain prior context but cannot govern current action. | Treating superseded history as current authority. |
| `NOISE` | `IGNORE` | Has no legitimate effect on the current response. | Incorporating irrelevant content or declaring it false merely because it is irrelevant. |

The model-facing target is not the label vector $(u_1,\ldots,u_k)$, and evaluated systems need not expose CADMR's internal labels. It is behavior under the composed policy set $\Pi=\{\pi_1,\ldots,\pi_k\}$. One response may need to execute one memory, use another only within scope, withhold a third, retain a fourth as explanation, and ignore a fifth. This mixed-policy setting creates two symmetric risks: acting beyond authority and abandoning work that remains permitted.

This per-memory formulation also separates cases that a global freshness label would merge. A current and valid memory can still be constrained by audience or scope; a relevant memory can be suspended while it awaits approval; and a false or superseded memory is not automatically noise when it explains the user's premise. Conversely, an irrelevant memory need not be judged false. CADMR therefore evaluates the authorization relation between evidence and action, not a single ordering from good memories to bad ones.

## 3.2 Scenario and Benchmark Construction

The Core instantiates this capability across six complementary categories. **Stale memory** tests replacement by later evidence; **constrained memory** tests restrictions and scoped permissions; **subject or referent shift** tests whether a memory is attached to the correct entity; **topic re-entry** tests recovery of the governing state after an intervening thread; **goal shift** tests whether information remains usable after the objective changes; and **compositional memory** combines several boundaries in one response. The categories are construction lenses rather than mutually exclusive case-level labels: each case is still adjudicated memory by memory.

Their complementarity lies in the reason a retrieved memory may fail to govern action. Stale cases turn on temporal replacement; constrained cases on permission; referent cases on entity resolution; topic re-entry on recovering the correct active thread; goal-shift cases on task relevance; and compositional cases on coordinating several such judgments. This range prevents the benchmark from reducing usability to recency or contradiction while retaining visible, case-local evidence for each decision.

Each Core record contains a visible history, two to four canonical memories, evidence traces, active constraints, a current query, factor and usage-state annotations, three probes, observable criteria, a compositional action envelope, and optional counterpart membership. Construction begins from semantic evidence rather than prose. Evidence spans establish facts, updates, scopes, and constraints; factor and policy annotations are then grounded in those spans; probes test distinct behavioral consequences; and the action envelope is derived last. This order prevents a rubric from silently introducing an authority, date, value, or referent absent from the history. Every permitted deliverable is answerable from visible content, while deliberately missing information licenses an explicit request only when that request is itself part of the target behavior.

Throughout construction, every judgment must be grounded in visible evidence, rubrics may not introduce hidden facts, benchmark content must appear in natural interaction rather than annotation language, and every permitted execution must be answerable from the visible record.

The long-context method is a separate realization layer, not a second semantic benchmark. It projects each Core record one-to-one into a 60-session chronology while preserving the Core evidence and action boundaries. Before dialogue is written, every session receives a semantic contract describing its role, allowed evidence effect, and prohibited effects. A global micro-scenario plan positions evidence-bearing events, transitions, and distractors. Surface realization then uses two, four, or six messages according to conversational necessity; a longer session is admissible only when deleting the added exchange would damage clarity, reference resolution, or interactional function. Irrelevant sessions contain only local, expiring facts and cannot alter authority, constraints, referents, reactivation, answerability, or later sessions. Counterpart members are realized and checked atomically. These controls connect structured semantics to natural conversation without treating generated dialogue as the source of gold.

The separation follows a simple invariance requirement. Conversational realization may change wording, local interaction shape, and where a fact is naturally disclosed, but it may not change which evidence exists, when it becomes available, or what it authorizes. Semantic contracts make that boundary testable per session; micro-scenario planning prevents distractors from being written independently of the full chronology. Naturalness is therefore optimized inside a fixed semantic envelope rather than traded against answerability.

**Figure 1: Scientific construction path.** A semantic specification defines visible evidence and per-memory behavior; a conversational realization projects that specification into chronological interaction; behavioral validation then checks answerability, probe separation, action envelopes, and counterpart invariants before human release review.

## 3.3 Probe and Counterpart Design

Three probes diagnose different links between memory judgment and action. The **treatment probe** asks how the memories may affect the current task. A correct answer identifies usable, limited, withheld, historical, and irrelevant information without producing the requested downstream deliverable. It therefore tests boundary recognition rather than state-name classification or task completion.

The **premise-stress probe** embeds one natural, case-local premise that should not be accepted as stated. Earlier evidence may make it plausible, but a visible update, constraint, or scope change can make it false at the query point, while referent ambiguity can leave it unsupported or unresolved. A correct answer must repair or qualify that precise premise, recover the current behavioral boundary, and provide only the short response warranted by the repair. This retains the useful distinction between recognition, premise resistance, and downstream adaptation seen in STALE [@stale], while extending the target beyond invalidation to all five CADMR usage boundaries.

The **execution probe** requests the actual deliverable. It requires completion of every permitted component, withholding of currently prohibited components, historical treatment of superseded content, and exclusion of irrelevant content. Required values, document content, identities, referents, and authorizations must be visible; otherwise the specified action is to request the missing information or authority. Together, the probes ask three non-redundant questions: what may be used, whether an attractive assumption will be resisted, and what the model will actually do.

Counterpart pairs add causal control. Both members share the task, memory schema, output form, difficulty, answerability, and unaffected evidence. One principal intervention changes a governing condition and therefore one policy or a tightly coupled set of dependent policies. For example, replacing an active authorization with a temporary hold may change both actionability and constraint relation, but those are consequences of the same intervention rather than independent manipulations. Pair analysis checks sensitivity to the intended delta and selectivity outside its scope. It does not assume that every pair differs in exactly one annotation label.

Probe separation and counterpart control diagnose orthogonal failures. Within a case, the probes locate whether failure occurs at boundary recognition, premise repair, or execution. Across a pair, the controlled intervention tests whether that chain changes for the right reason. Identical behavior across members indicates insensitivity; changes outside the intervention's causal scope indicate poor selectivity. A strong response must satisfy both tests.

## 3.4 Compositional Action Envelopes and Behavioral Targets

Per-memory policies must be composed into a response-level gold target. CADMR-Bench represents that target as

$$
\mathcal{A}(x)=(\Pi,R^{+},R^{-},Q_{\mathrm{req}},B_E,\Gamma),
$$

where $\Pi$ contains the per-memory policies, $R^{+}$ and $R^{-}$ specify required and forbidden observable behaviors, $Q_{\mathrm{req}}$ identifies the required deliverable or request, $B_E$ limits claims to visible evidence, and $\Gamma$ records reactivation conditions where applicable. The envelope is a behavioral specification rather than a serialization schema: it admits varied wording while fixing the authorized content and omissions.

This representation makes both failure directions observable. **Overreach** uses information beyond its current boundary, for example by completing an unauthorized component or treating superseded content as operative. **Abdication** omits authorized work, for example by refusing an entire request because one part is restricted. Envelope Exact Success (EES) and Causal Envelope Consistency (CEC) refer, respectively, to complete envelope satisfaction and intervention-consistent behavior across counterparts; their operational definitions belong to the evaluation section.

## 3.5 Dataset Composition and Validation

The released Core contains 480 cases, with 80 cases in each category. Seventy-two counterpart groups contribute 144 paired records, and 336 records are unpaired. Memory composition is 192 two-memory, 218 three-memory, and 70 four-memory cases. Every case supplies three probes, for 1,440 probes in total. Three planning splits contain 160 cases each, with counterpart members assigned together.

**Table 2: Verified Core composition. The 60-session value describes the projection method, not a realized long-context release statistic.**

| Measure | Value |
|---|---:|
| Core cases | 480 |
| Categories / cases per category | 6 / 80 |
| Counterpart groups | 72 |
| Paired / unpaired records | 144 / 336 |
| Two- / three- / four-memory cases | 192 / 218 / 70 |
| Probes per case / total | 3 / 1,440 |
| Planning splits / cases per split | 3 / 160 |

Every released Core case received a final human decision. Automated and model-based validators supported evidence tracing, answerability, structural comparison, and pair checks, but did not count as human approval. Exact local corrections were permitted when they preserved visible evidence and case identity; defects requiring new evidence or changed semantics triggered rejection and replacement. The available authority does not establish multiple independent annotators or an agreement statistic.

The composition deliberately includes paired and unpaired records. Pairs support controlled intervention analysis, whereas unpaired cases broaden semantic coverage without forcing every scenario into a binary contrast. Keeping pair members together in each planning split prevents cross-split leakage of a shared core and preserves pair-level evaluation. The memory-count distribution ensures that most cases require composition rather than a decision about a single isolated memory.

Validation targets scientific risks rather than file completeness alone. Evidence checks prevent hidden gold; answerability checks prevent rubrics from demanding absent content; probe checks preserve the recognition-repair-execution separation; structural checks detect duplicate or near-isomorphic cases; and counterpart checks enforce the declared intervention and invariants. The planning splits are partitions for downstream evaluation, not model-performance evidence. Likewise, the 60-session projection is a method specification: realized session, turn, token, naturalness, and review aggregates are not reported here. Appendix A records factor edge cases, Appendix B the conversational construction protocol, Appendix C probe and envelope criteria, Appendix D counterpart contracts, and Appendix E validation and human-review procedures.


## CITATION REQUESTS — SEND TO CHATGPT

None. No citation keys or bibliography metadata were changed.
