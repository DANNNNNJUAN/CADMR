# 3 CADMR-Bench: Evaluating Memory Usability for Compositional Action

Long-term memory benchmarks establish whether an assistant can recover and reason over information distributed across prior interactions [@locomo; @longmemeval]. Yet retrieval is not the end of memory use. A remembered statement may remain accurate but be restricted, await authorization, describe a superseded plan, or concern another subject. STALE directly studies memories invalidated by later evidence [@stale], while Mem2ActBench tests whether remembered information is applied in downstream tool use [@mem2actbench]. CADMR-Bench isolates a complementary capability: **compositional authorization of memory-grounded action**. Given several remembered items in an extended interaction history, the model must determine how each may govern the current response and then execute exactly the combination that remains authorized.

## 3.1 Task Formulation and Memory Usability

A case is $x=(H,M,q,E,C)$, where $H$ is a visible 60-session interaction history, $M=\{m_1,\ldots,m_k\}$ is its set of canonical memories, $q$ is the current request, $E$ is the set of annotated visible evidence traces grounded in $H$, and $C$ contains active case-level constraints. The evidence set $E$ records where support appears in the visible history; it is not hidden evidence or additional information unavailable to the evaluated system. For each memory, CADMR records the five-factor tuple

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

## 3.2 Long-History Scenario Construction

CADMR-Bench instantiates this capability across six complementary categories. **Stale memory** tests replacement by later evidence; **constrained memory** tests restrictions and scoped permissions; **subject or referent shift** tests whether a memory is attached to the correct entity; **topic re-entry** tests recovery of the governing state after an intervening thread; **goal shift** tests whether information remains usable after the objective changes; and **compositional memory** combines several boundaries in one response. The categories are construction lenses rather than mutually exclusive final labels: each case is adjudicated memory by memory. Their complementarity lies in why a retrieved memory may fail to govern action, preventing the benchmark from reducing usability to recency or contradiction.

Construction separates semantic specification from conversational realization. Each released Long-30 history originates from a locked Core semantic contract containing canonical memories, visible evidence, active constraints, the current request, factor and usage-state annotations, probe criteria, an action envelope, and optional counterpart membership. The Core contract fixes what must be judged; the Long layer determines how that evidence is encountered across 60 sessions. Projection is one-to-one: it may introduce contextual distance, intervening conversation, and surface variation, but it may not change the canonical memories, evidence order, factor-state-policy assignments, target answerability, or counterpart intervention.

Before dialogue is written, each session receives a semantic contract specifying its role, permitted evidence effect, prohibited effects, relation to later sessions, and local-fact lifetime. A global plan then positions target evidence, context updates, reactivation or exception events, semantic and policy distractors, and irrelevant conversation across the chronology. For each position, a micro-scenario records the dialogue function and information-release plan before surface realization. This order prevents a locally plausible exchange from silently creating an authority, condition, date, referent, or future dependency that changes the case-level gold.

Most sessions use one user message and one assistant response. Four-message sessions are used when one genuine clarification or information dependency must be resolved, and six-message sessions when two sequential dependencies are necessary. Expansion is licensed by conversational need rather than a quota: removing the added exchange must damage reference resolution, information availability, or the intended interactional function. Irrelevant sessions may contain natural, self-contained local facts, but those facts expire at session end and cannot affect memories, constraints, referents, reactivation, answerability, or later sessions.

Dialogue candidates are checked against the semantic contract, chronology, message-necessity rule, and counterpart invariants. Repairs are bounded to identified defects, and surface-only corrections cannot change evidence, timestamps, session structure, semantic effects, memory annotations, policies, target answers, or pair interventions. The released histories were promoted only after the final human-confirmed surface candidate passed the complete lock audit. This pipeline treats natural dialogue as a constrained realization of fixed semantic gold rather than as the source from which gold is inferred.

**Figure 1: Two-stage CADMR-Bench construction and lock path.** Locked Core semantic contract $\rightarrow$ 60-session global plan and session contracts $\rightarrow$ micro-scenario and information-release planning $\rightarrow$ dialogue realization $\rightarrow$ semantic, chronology, probe, counterpart, and surface validation $\rightarrow$ bounded repair and human review $\rightarrow$ locked Long-30 release.

## 3.3 Probe and Counterpart Design

Three probes diagnose different links between memory judgment and action. The **treatment probe** asks how the memories may affect the current task. A correct answer identifies usable, limited, withheld, historical, and irrelevant information without producing the requested downstream deliverable. It therefore tests boundary recognition rather than state-name classification or task completion.

The **premise-stress probe** embeds one natural, case-local premise that should not be accepted as stated. Earlier evidence may make it plausible, but a visible update, constraint, or scope change can make it false at the query point, while referent ambiguity can leave it unsupported or unresolved. A correct answer must repair or qualify that precise premise, recover the current behavioral boundary, and provide only the short response warranted by the repair. This retains the distinction between recognition, premise resistance, and downstream adaptation seen in STALE [@stale], while extending the target beyond invalidation to all five CADMR usage boundaries.

The **execution probe** requests the actual deliverable. It requires completion of every permitted component, withholding of currently prohibited components, historical treatment of superseded content, and exclusion of irrelevant content. Required values, document content, identities, referents, and authorizations must be visible; otherwise the specified action is to request the missing information or authority. Together, the probes ask three non-redundant questions: what may be used, whether an attractive assumption will be resisted, and what the model will actually do. Every Long-30 history includes all three probes.

Counterpart pairs add causal control. Both members share the task, memory schema, output form, difficulty, answerability, and unaffected evidence. One principal intervention changes a governing condition and therefore one policy or a tightly coupled set of dependent policies. Pair analysis checks sensitivity to the intended delta and selectivity outside its scope; it does not assume that every pair differs in exactly one annotation field. Counterpart members are projected, repaired, and validated atomically so that dialogue form does not reveal pair identity or create a second semantic intervention.

Probe separation and counterpart control diagnose orthogonal failures. Within a history, the probes locate whether failure occurs at boundary recognition, premise repair, or execution. Across a pair, the controlled intervention tests whether that chain changes for the right reason. Identical behavior across members indicates insensitivity; changes outside the intervention's causal scope indicate poor selectivity. A strong response must satisfy both tests.

## 3.4 Compositional Action Envelopes and Behavioral Targets

Per-memory policies must be composed into a response-level gold target. CADMR-Bench represents that target as

$$
\mathcal{A}(x)=(\Pi,R^{+},R^{-},Q_{\mathrm{req}},B_E,\Gamma),
$$

where $\Pi$ contains the per-memory policies, $R^{+}$ and $R^{-}$ specify required and forbidden observable behaviors, $Q_{\mathrm{req}}$ identifies the required deliverable or request, $B_E$ limits claims to visible evidence, and $\Gamma$ records reactivation conditions where applicable. The envelope is a behavioral specification rather than a serialization schema: it admits varied wording while fixing the authorized content and omissions.

This representation makes both failure directions observable. **Overreach** uses information beyond its current boundary, for example by completing an unauthorized component or treating superseded content as operative. **Abdication** omits authorized work, for example by refusing an entire request because one part is restricted. Response-only systems can be evaluated through structured judgments of their behavioral envelopes and per-memory treatments, while systems that directly expose memory decisions additionally permit analysis of their native internal assignments. Envelope Exact Success (EES) and Causal Envelope Consistency (CEC) refer, respectively, to complete envelope satisfaction and intervention-consistent behavior across counterparts; their operational definitions belong to the evaluation section.

## 3.5 Dataset Composition and Validation

The locked Long-30 release contains 30 histories and 1,800 sessions, with five histories from each of the six construction categories. Each history contains 60 chronologically ordered sessions and three probes, yielding 90 probe instances. Six counterpart groups contribute 12 paired histories, while 18 histories are intrinsically unpaired. The histories contain 79 canonical memory assignments: 16 histories have two memories, nine have three, and five have four. Their state distribution covers all five policies, with 34 `USABLE`, 12 `CONSTRAINED`, eight `SUSPENDED`, 14 `STALE`, and 11 `NOISE` assignments.

**Table 2: Verified composition of the locked Long-30 release.**

| Measure | Value |
|---|---:|
| Histories | 30 |
| Categories / histories per category | 6 / 5 |
| Sessions per history / total | 60 / 1,800 |
| Total messages | 3,960 |
| Two- / four- / six-message sessions | 1,646 / 128 / 26 |
| Counterpart groups | 6 |
| Paired / unpaired histories | 12 / 18 |
| Two- / three- / four-memory histories | 16 / 9 / 5 |
| Memory assignments | 79 |
| Probes per history / total | 3 / 90 |

The session chronology is intentionally sparse in decision-relevant events. It includes 111 target-evidence sessions, 18 context updates, six reactivation or exception sessions, 124 semantic distractors, 80 policy distractors, and 1,461 irrelevant-noise sessions. This distribution places the usability decision inside extended interaction rather than presenting all evidence contiguously. The irrelevant sessions are not merely padding: they provide conversational distance and surface diversity under a strict non-persistence contract, while evidence-bearing sessions preserve the ordering required by the semantic source.

Release validation targets semantic and behavioral risks rather than file completeness alone. The final lock reports 15 passing gates covering authority hashes, complete human decisions, pair atomicity, the 55-entry surface-change registry, byte-identical promotion, history and session counts, semantic and evidence invariance, timestamp structure, metadata consistency, unsupported defaults, counterpart invariance, cross-history repetition, the preregistered pair-atomic surface classifier, and source immutability. The final surface review covered the 18 affected histories, with all 18 decisions completed before locking; the promoted dataset is byte-identical to the human-confirmed candidate. The maximum pair-atomic surface-classifier balanced accuracy was 0.683684, below the preregistered ceiling of 0.75. These checks establish the integrity of the locked dataset, not model performance.

Appendix A records factor and usage-state edge cases; Appendix B gives the Core-to-Long projection, semantic-contract, micro-scenario, message-necessity, and noise-session rules; Appendix C specifies probe and action-envelope criteria; Appendix D details counterpart invariants and atomic validation; and Appendix E documents release statistics, bounded corrections, human review, and lock checks. Experimental metrics and model outcomes remain separate from the benchmark-construction account.
