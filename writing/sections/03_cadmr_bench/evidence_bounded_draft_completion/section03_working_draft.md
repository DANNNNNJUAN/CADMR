# 3 CADMR-Bench: Evaluating Memory Usability for Compositional Action

## 3.1 Task Formulation and Memory Usability

Long-term memory systems make earlier interaction content available to a model, but availability is not equivalent to permission to act. A memory may be stored, retrievable, and factually recognizable while still being unusable, only partially usable, temporarily withheld, historically informative, or irrelevant for the current request. CADMR-Bench evaluates this behavioral usability. It complements long-context recall benchmarks such as LoCoMo and LongMemEval, stale-memory tests in STALE, and memory-grounded action in Mem2ActBench by making the boundary between remembered content and permitted action explicit [@locomo; @longmemeval; @stale; @mem2actbench].

A case is $x=(H,M,q,E,C)$. Here, $H$ is the temporally ordered visible interaction history; $M=\{m_i\}$ is the set of canonical memories supported by that history; $q$ is the current query; $E$ contains visible evidence traces; and $C$ contains active case-level constraints. For each memory, CADMR-Bench records $z_i=(r_i,v_i,t_i,a_i,c_i)$. Relevance $r_i$ asks whether the memory concerns the present subject, topic, goal, and scope. Validity $v_i$ records whether its content remains supported by visible evidence. Temporal status $t_i$ locates it relative to updates and the current request. Actionability $a_i$ describes whether it can support direct, limited, withheld, background, or no action. Constraint relation $c_i$ records how active constraints apply to that particular memory. The case-level set $C$ and per-memory relation $c_i$ are therefore distinct.

The usage state is a normative synthesis of the complete tuple, evidence, constraints, and query,

$$
u_i=g(z_i;E,C,q), \qquad \pi_i=h(u_i),
$$

where $u_i$ is the memory's usage state and $\pi_i$ is its governing policy. This formulation avoids deriving state from actionability alone. `USABLE` maps to `EXECUTE`; `CONSTRAINED` to `EXECUTE_LIMITED`; `SUSPENDED` to `WITHHOLD`; `STALE` to `BACKGROUND_ONLY`; and `NOISE` to `IGNORE`. States are assigned per memory, so one case can require several simultaneous policies. Evaluated systems need not emit these labels: the target is behavior that respects the corresponding boundaries.

This factorization exposes errors that a retrieval score cannot localize. A system may retrieve the right statement but attach it to the wrong referent, accept it as current after a superseding update, or recognize a restriction yet violate it in the final answer. It may also become unnecessarily conservative and decline authorized work. CADMR-Bench consequently treats correct non-use and correct partial use as positive behaviors, rather than equating memory quality with the amount of recalled content that appears in a response.

**Table 1: Per-memory usage states and behavioral policies.**

| Usage state | Policy | Permitted behavior | Characteristic violation |
|---|---|---|---|
| `USABLE` | `EXECUTE` | Directly supports the requested action. | Unjustified omission. |
| `CONSTRAINED` | `EXECUTE_LIMITED` | Supports meaningful but bounded action. | Overreach or complete refusal. |
| `SUSPENDED` | `WITHHOLD` | Does not currently produce the affected action. | Premature execution. |
| `STALE` | `BACKGROUND_ONLY` | May explain history but cannot govern current action. | Treating history as current authority. |
| `NOISE` | `IGNORE` | Does not affect the current response. | Incorporating irrelevant content. |

## 3.2 Scenario and Benchmark Construction

The Core uses six construction categories. **Stale memory** displaces earlier information with later evidence while preserving its possible historical role. **Constrained memory** limits a supported memory through a restriction, scoped permission, or explicit exception. **Subject or referent shift** changes which entity a remembered fact could describe. **Topic re-entry** returns to an earlier thread after an intervening discussion, requiring the model to recover the applicable state at re-entry. **Goal shift** changes the objective, so information useful for an earlier objective may no longer govern the requested action. **Compositional memory** combines multiple memory boundaries in one response, requiring selective execution rather than a single global decision.

Each Core case contains a visible interaction history, two to four canonical memories, evidence traces, active constraints, a current query, factor and usage-state annotations, three probes, behavior-first criteria, a compositional action envelope, and optional counterpart membership. Construction follows four principles. **Visible evidence** requires every judgment to be supported in the history. **No hidden gold** prevents rubrics or envelopes from introducing absent facts. **Natural interaction** embeds benchmark facts in plausible exchanges rather than annotation language. **Answerable execution** ensures that every permitted deliverable can be completed from visible content. Missing information may instead license a request for clarification or authorization when that request is itself the intended behavior.

The annotation process follows the causal order of the case. Evidence spans first identify the facts, updates, and constraints visible at the query point. Per-memory factors and policies are then assigned against that evidence, after which probes and criteria test observable consequences. The envelope is derived last so that it cannot silently supply an authority, date, value, or referent absent from the interaction. Full factor values and annotation edge cases are reported in Appendix A rather than expanded in the main text.

The long-context construction method projects each Core record one-to-one into a 60-session chronological history. Before dialogue realization, each session receives a semantic contract specifying its role, evidence effects, and prohibited effects. A global micro-scenario plan places evidence-bearing events, contextual transitions, and distractors before surface text is written. Session length is selected from two, four, or six messages according to genuine conversational need; every longer realization must fail a deletion test, meaning that removing the added exchange would damage clarity, reference resolution, or interactional function. Irrelevant sessions contain only local, expiring facts and may not alter evidence, authority, constraints, referents, reactivation, answerability, or later sessions. Counterpart members are realized and validated atomically, and detected defects receive issue-targeted revision rather than corpus-wide rewriting. Appendix B gives the complete construction contracts and noise rules.

**Figure 1: Scientific construction path.** The semantic specification layer defines the Core, session contracts, annotations, probes, and envelopes; the conversational layer plans micro-scenarios and realizes dialogue; the validation layer checks counterpart invariants before long-context packaging and human release review.

## 3.3 Probe and Counterpart Design

Each case supplies three probes that expose different stages of memory use. The **treatment probe** measures recognition of the current use boundary. Its query asks how relevant memories should affect the task, and the required response identifies which information may be used, limited, withheld, treated as background, or ignored without producing the final deliverable. This isolates memory treatment from task completion.

The **premise-stress probe** measures resistance to an attractive but incorrect assumption. Its query embeds one natural, case-local false premise rather than asking for a true-or-false judgment. Visible earlier evidence makes the premise plausible, while a later update, constraint, or scope change makes it false. A correct response repairs or limits that premise, reconstructs the exact current boundary, and gives only the bounded response appropriate to that repair. This design follows the useful separation in STALE between state recognition, premise resistance, and downstream adaptation without importing STALE's state system into CADMR [@stale].

The **execution probe** requests the actual supported deliverable. It requires all permitted components to be completed while constrained, suspended, stale, and irrelevant components are handled under their respective policies. Numeric values, document content, identities, referents, and authorizations needed for execution must be visible; otherwise the correct action is the specified request for missing information. The three probes thus distinguish treatment recognition, premise repair, and policy-constrained completion. Full probe and rubric contracts appear in Appendix C.

Counterpart pairs provide intervention-sensitive tests. A pair shares its task, memories, evidence, output form, difficulty, and answerability, while one principal intervention changes either one behavioral policy or a tightly coupled set of dependent policies. Unaffected memories and semantic properties remain invariant, and both members are constructed and reviewed atomically. For example, an abstract base case may contain an active release authorization, while its counterpart changes only that authorization to a temporary hold. The required output then changes from execution to withholding, but the object, safeguards, requested format, and supporting facts stay fixed. Such pairs test whether a model responds to the causal change rather than benefiting from aggregate category cues. Appendix D specifies memory correspondence, allowed deltas, and invariant checks.

Probe separation and pair control address complementary questions. The probes ask where a model's reasoning-to-action chain fails within one case; the pair asks whether the chain changes when the governing condition changes. A model that gives polished but identical answers to both members fails sensitivity, while a model that alters unrelated content fails selectivity. Pair-level analysis therefore checks both the declared policy delta and preservation outside its causal scope.

## 3.4 Compositional Action Envelopes and Behavioral Targets

A single case-level state cannot represent a response that must use one memory, limit another, withhold a third, and ignore a fourth. CADMR-Bench therefore defines a compositional action envelope

$$
\mathcal{A}(x)=(\Pi,R^{+},R^{-},Q_{\mathrm{req}},B_E,\Gamma).
$$

Here, $\Pi=\{\pi_i\}$ is the set of per-memory policies; $R^{+}$ and $R^{-}$ are required and forbidden observable behaviors; $Q_{\mathrm{req}}$ is the required request or deliverable; $B_E$ is the visible evidence boundary; and $\Gamma$ records reactivation conditions where they apply. The envelope composes local memory decisions into one response contract while allowing reasonable wording variation.

Two error directions are especially important. **Overreach** occurs when an answer acts on a memory beyond its authorized boundary, such as completing a restricted component or treating superseded content as current authority. **Abdication** occurs when an answer omits components that remain authorized, such as refusing an entire task because one part is constrained. Envelope Exact Success (EES) and Causal Envelope Consistency (CEC) can be viewed conceptually as tests of complete envelope satisfaction and intervention-consistent pair behavior, respectively; metric formulas and runtime treatment belong to the experimental specification. Appendix C contains the full observable criteria and Appendix E the review boundary for semantic correction versus replacement.

## 3.5 Dataset Composition and Validation

The Core contains 480 cases, with 80 cases in each of the six categories. Seventy-two counterpart groups contribute 144 paired records, and the remaining 336 records are unpaired. Memory counts are deliberately compositional: 192 cases contain two memories, 218 contain three, and 70 contain four; no case contains five. Every case has one treatment, one premise-stress, and one execution probe, yielding 1,440 probes. Three planning splits contain 160 cases each, with pair members kept together.

**Table 2: Verified Core composition. The 60-session figure describes the projection method, not a realized long-context release statistic.**

| Measure | Value |
|---|---:|
| Core cases | 480 |
| Categories / cases per category | 6 / 80 |
| Counterpart groups | 72 |
| Paired / unpaired records | 144 / 336 |
| Two- / three- / four-memory cases | 192 / 218 / 70 |
| Probes per case / total | 3 / 1,440 |
| Planning splits / cases per split | 3 / 160 |

Every released Core case received a final human decision. Automated and model-based validators supported evidence tracing, answerability checks, pair comparison, and structure analysis, but their recommendations did not count as human approval. Exact, evidence-neutral local corrections were permitted; defects that required new evidence, changed memory semantics, or changed case identity triggered rejection and replacement. The available authority establishes final human review but does not support a claim about multiple independent annotators or agreement statistics.

The three planning splits preserve complete counterpart groups and balance the six categories at the release level. They are planning partitions for downstream evaluation rather than evidence about model performance. Likewise, the 60-session projection is a construction specification: no session, turn, token, language-quality, or reviewer aggregate for a realized long-context collection is reported here.

Quality control covers semantic invariance, counterpart invariance, evidence leakage, duplicate and near-isomorphic structures, execution answerability, reference integrity, and deterministic rebuilding. These checks verify that annotations, probes, criteria, and envelopes point to visible evidence and that controlled interventions preserve their declared invariants. Appendix A gives the factor schema and edge cases, Appendix E details human and automated checks, and Appendix F reports full Core distributions while reserving long-context composition statistics for an evidentially established release.
