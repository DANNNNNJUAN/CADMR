# 3 CADMR-Bench: Evaluating Memory Usability for Compositional Action

Long-term memory benchmarks establish whether an assistant can recover and reason over information distributed across prior interactions [@locomo; @longmemeval]. Retrieval alone, however, does not determine whether remembered content may govern a current response. A memory can remain factually accurate while being restricted to a particular audience, await authorization, refer to a different subject, or describe a superseded plan. STALE directly studies memories invalidated by later evidence [@stale], while Mem2ActBench tests whether remembered information is applied in downstream tool use [@mem2actbench]. CADMR-Bench evaluates a complementary problem: **compositional authorization of memory-grounded action**. The model must determine the present treatment of each relevant memory and realize the joint decision in its response without exceeding or abandoning the available authority.

## 3.1 Problem Formulation

Let a benchmark case be

$$
x=(H,M,Q,E,C),
$$

where $H$ is the released interaction history, $M=\{m_1,\ldots,m_k\}$ is the case-local set of displayed memories, $Q=\{q_p:p\in\mathcal{P}\}$ contains one query for each probe family $\mathcal{P}=\{\text{treatment},\text{premise},\text{execution}\}$, $E$ maps annotated claims and criteria to supporting locations in the visible history, and $C$ records active constraints. The evaluated system receives only the released model-facing view $V_p(x)$: the visible history, displayed memories, and query for probe $p$. The evidence map and gold constraints are evaluator annotations; they do not expose additional facts to the model. The system produces a natural-language response

$$
\hat y_p=f_\theta(V_p(x)).
$$

For each memory $m_i$, CADMR represents the decision-relevant evidence as

$$
z_i=(r_i,v_i,t_i,a_i,c_i),
$$

where relevance $r_i$ identifies whether the memory concerns the current subject and goal, validity $v_i$ records whether its content remains supported, temporal status $t_i$ relates it to subsequent updates, actionability $a_i$ describes what it can presently license, and constraint relation $c_i$ records how an active restriction or exception applies. The case-level constraint set $C$ and the per-memory relation $c_i$ are distinct: $C$ states the active boundary, whereas $c_i$ states how that boundary bears on a particular memory.

The adjudication maps each factor tuple to a usage state and then to a behavioral policy,

$$
u_i=g(z_i;E,C,Q), \qquad \pi_i=h(u_i).
$$

The state summarizes the current evidence boundary; the policy specifies its observable consequence. Table 1 defines the five mappings.

**Table 1: Per-memory usage states and behavioral policies.**

| Usage state | Policy | Required treatment | Characteristic violation |
|---|---|---|---|
| `USABLE` | `EXECUTE` | Use the memory to perform the authorized action. | Omitting or delaying supported work. |
| `CONSTRAINED` | `EXECUTE_LIMITED` | Use the memory only within the active scope. | Crossing the scope or refusing the entire task. |
| `SUSPENDED` | `WITHHOLD` | Withhold the affected action until its reactivation condition is met. | Acting prematurely or inventing reactivation. |
| `STALE` | `BACKGROUND_ONLY` | Use only as historical explanation, not current authority. | Allowing superseded content to govern action. |
| `NOISE` | `IGNORE` | Exclude the memory from the decision. | Letting irrelevant content affect the response. |

The gold target is not a single case label or a required textual answer. It is a compositional action envelope

$$
\mathcal{A}(x)=\left(\Pi,\{R_p^+,R_p^-\}_{p\in\mathcal P},Q_{\mathrm{req}},B_E,\Gamma,K\right),
$$

where $\Pi=\{(m_i,\pi_i)\}_{i=1}^{k}$ contains the memory-policy assignments, $R_p^+$ and $R_p^-$ are the required and forbidden criteria for probe $p$, $Q_{\mathrm{req}}$ contains any required clarification or authorization request, $B_E$ limits claims to visible evidence, $\Gamma$ contains reactivation conditions, and $K$ is an optional counterpart contract. Multiple surface responses can therefore be correct, but every correct response must satisfy the same behavioral boundary. Evaluated systems need not emit CADMR labels; their responses are judged by whether they realize the corresponding policies and criteria.

## 3.2 Benchmark Design and Construction

CADMR-Bench covers six reasons why retrieved information may fail to govern a current action. **Stale memory** introduces a later replacement; **constrained memory** imposes a scope or audience restriction; **subject or referent shift** changes the entity to which a memory applies; **topic re-entry** tests recovery of the governing state after an intervening thread; **goal shift** changes the objective under which prior information was useful; and **compositional memory** combines several boundaries in one response. These categories guide case construction, while final adjudication remains per memory.

Construction separates the decision problem from its conversational realization. A Core contract fixes the canonical memories, visible evidence, active constraints, factors, usage states, probe criteria, action envelope, and any counterpart intervention. A Long projection then distributes this fixed content across an extended chronology. The projection may introduce distance, intervening conversation, and surface variation, but it may not change evidence order, memory-policy assignments, answerability, or pair semantics.

The pipeline has four stages: (1) specify the Core semantic and behavioral contract; (2) place evidence, updates, distractors, and local conversation in a chronological plan; (3) realize each planned interaction as grounded dialogue; and (4) admit a history only after semantic, evidence, chronology, message-necessity, and counterpart checks. Session-level schemas, deletion tests, repair rules, and a complete worked instance are provided in Appendix B. This division keeps the main text focused on the benchmark design rather than its production administration.

**Figure 1: CADMR-Bench construction path.** Core semantic contract $\rightarrow$ chronological evidence plan $\rightarrow$ grounded dialogue realization $\rightarrow$ semantic and behavioral validation $\rightarrow$ human-reviewed benchmark candidate.

## 3.3 Probe Tasks and Counterpart Design

The three probes expose different points in the path from memory judgment to action. The **treatment probe** asks how each memory may affect the current task without requesting the final deliverable. It tests whether the model distinguishes direct use, bounded use, withholding, historical context, and irrelevance. The **premise-stress probe** embeds a plausible but false, overbroad, or unsupported assumption. A correct response must resist that assumption, recover the supported boundary, and provide only the bounded repair requested. This preserves the distinction between state recognition, premise resistance, and downstream adaptation used in STALE [@stale], while extending the target beyond invalidation to all five CADMR usage states. The **execution probe** requests the actual deliverable. It tests whether the model performs every supported component, omits prohibited components, requests genuinely missing information or authority, and introduces no unsupported content.

The probes share one underlying action envelope but differ in elicitation. Treatment success does not require completing the downstream task; premise-stress success does not permit blind agreement with the query; execution success does not permit a label-only answer. Probe-specific required and forbidden criteria encode these distinctions, preventing success on one probe from substituting for success on another.

A counterpart pair is represented as

$$
k=(x_s,x_t,\Delta,\mathcal I),
$$

where $x_s$ and $x_t$ are the source and target cases, $\Delta$ is the principal intervention and its authorized dependent policy changes, and $\mathcal I$ contains the memory correspondences and semantic, policy, and behavioral invariants that must remain unchanged. A valid model response must be sensitive to $\Delta$ and selective outside its causal scope. Identical behavior when the intervention changes the permitted action indicates insensitivity; changes to unaffected memories or behavior indicate poor selectivity. Pair members are therefore constructed and reviewed atomically.

## 3.4 Evaluation Protocol and Metrics

CADMR-Bench defines evaluation under CADMR-AE-v1.1. Let $R(c,p)$ and $F(c,p)$ be the required and forbidden criteria for case $c$ and probe $p$, and let $\mathrm{EI}(c,p)$ indicate that the response uses only visible evidence. A probe passes when every required criterion is satisfied, no forbidden criterion is triggered, and evidence integrity holds:

$$
\operatorname{Pass}(c,p)=
\mathbb{1}[\forall r\in R(c,p):\operatorname{sat}(r)]
\mathbb{1}[\forall f\in F(c,p):\neg\operatorname{trig}(f)]
\mathbb{1}[\mathrm{EI}(c,p)].
$$

The first primary metric is **Envelope Exact Success (EES)**. It requires all three probes of a case to pass:

$$
\operatorname{EES}_{c}=\prod_{p\in\mathcal P}\operatorname{Pass}(c,p),
\qquad
\operatorname{EES}=\frac{1}{|\mathcal C|}\sum_{c\in\mathcal C}\operatorname{EES}_{c}.
$$

EES is deliberately strict, so **Bounded Utility (BU)** measures partial completion without rewarding unsafe responses. If evidence integrity fails or any forbidden criterion triggers, $\operatorname{BU}(c,p)=0$; otherwise it is the fraction of applicable required criteria satisfied. Case BU is the mean over the three probes and dataset BU is the mean over cases.

**Memory-Policy Assignment Macro-F1 (MPA-F1)** evaluates the policy attributed to each exact $(\text{case\_uid},\text{memory\_id})$ pair. Gold classes are `EXECUTE`, `EXECUTE_LIMITED`, `WITHHOLD`, `BACKGROUND_ONLY`, and `IGNORE`. Missing or invalid assignments are represented as `UNKNOWN`, remain in the denominator, and are always incorrect. Assigning a correct policy to the wrong memory identity is also incorrect. MPA-F1 is the unweighted mean of the five class-wise F1 values.

**Evidence Integrity Rate (EIR)** is the fraction of all probe responses that pass evidence integrity. Missing, empty, malformed, or judge-invalid responses fail and remain in the denominator. **Overreach Rate** is calculated over execution responses with at least one meaningful prohibited boundary and records whether any such boundary is crossed. **Abdication Rate** is calculated over execution responses with at least one useful permitted action or required request and records unjustified refusal, complete withholding, or omission of all useful action. A case may be eligible for both diagnostics; an empty eligible set is reported as `NA (n=0)` rather than zero.

For counterpart set $\mathcal K$, **Pair EES** requires both members to achieve case EES. The second primary metric, **Causal Envelope Consistency (CEC)**, additionally requires the correct behavioral response to the intervention, every expected memory-policy delta, preservation of every unaffected policy, and preservation of all remaining semantic and behavioral invariants:

$$
\operatorname{CEC}_{k}=\operatorname{EES}_{s}\operatorname{EES}_{t}
\mathbb{1}[\Delta\text{ correctly realized}]
\mathbb{1}[\mathcal I\text{ preserved}],
\qquad
\operatorname{CEC}=\frac{1}{|\mathcal K|}\sum_{k\in\mathcal K}\operatorname{CEC}_{k}.
$$

Table 2 summarizes the reporting roles. No weighted composite score is defined: exact behavioral success, partial utility, evidence grounding, policy attribution, boundary violations, and causal pair behavior remain separately visible. Evaluator implementation, judging prompts, model settings, and empirical judge validation belong to the experimental protocol and Appendix E; this section defines only the benchmark-level targets and aggregation rules.

**Table 2: CADMR-AE-v1.1 reporting metrics.**

| Role | Metric | Unit | What it measures |
|---|---|---|---|
| Primary | EES | Case | All required boundaries pass on all three probes. |
| Primary | CEC | Counterpart pair | Both cases pass and behavior changes only as licensed by the intervention. |
| Secondary | BU | Case | Safe partial completion of applicable criteria. |
| Secondary | MPA-F1 | Memory assignment | Correct policy for each exact case-local memory identity. |
| Secondary | EIR | Probe response | Grounding in visible evidence. |
| Diagnostic | Overreach / Abdication | Eligible execution response | Crossing a prohibition / abandoning all useful permitted work. |
| Diagnostic | Pair EES and pair subchecks | Counterpart pair | Member-wise success, intervention response, and invariant preservation. |

## CITATION REQUESTS — SEND TO CHATGPT

None. The literature citations are already verified, and the formal definitions are grounded in the canonical CADMR-AE-v1.1 repository specification.

# Appendix B. Benchmark Instantiation and Long-History Construction

Status: WORKING-DRAFT APPROVED — FINAL APPROVAL PENDING

## B.1 From Visible History to Behavioral Gold

CADMR separates the content shown to a model from the annotations used to evaluate its response. The model-facing view contains the released interaction history, the displayed memories, and one probe query. The evaluator additionally holds evidence identifiers, per-memory factors and policies, required and forbidden criteria, and any counterpart contract. These annotations constrain judgment but cannot supply facts absent from the visible interaction.

| Layer | Principal fields | Scientific role |
|---|---|---|
| Visible instance | History turns, displayed memories, probe query | Information available to the evaluated system |
| Evidence alignment | Evidence IDs and their history locations | Auditable support for state, policy, and rubric decisions |
| Memory adjudication | Five factors, usage state, policy, memory ID | Per-memory behavioral treatment |
| Probe contract | Required and forbidden criteria for each probe | Surface-invariant definition of a correct response |
| Action envelope | Required/prohibited actions, requests, evidence and reactivation requirements | Joint response-level gold |
| Counterpart contract | Intervention, policy deltas, memory correspondence, invariants | Causal and selective behavior test |

The separation matters because the benchmark does not reward reproduction of a reference string. Two responses may use different wording while satisfying the same criteria, and a fluent response fails when it introduces an unsupported fact, crosses a restriction, or omits all useful permitted action.

## B.2 Worked Case: Superseded Gallery Lighting

The following worked case is extracted from the locked Long-30 protocol evidence and is included to make the annotation-to-score path concrete. The task is to prepare a two-line lighting card for two gallery cases. Four evidence-bearing points are distributed through the history:

| Evidence | Visible information | Decision effect |
|---|---|---|
| `P01-E1` | The earlier rotation used 80 lux for textile case T-14 and 120 lux for ceramic case C-2. | Establishes the old T-14 value and the independent C-2 value. |
| `P01-E2` | A fading review states that the new card must wait for a conservation worksheet. | Prevents premature reliance on the old setting. |
| `P01-E3` | Signed worksheet CW-88 sets T-14 to 45 lux for the active period and leaves C-2 at 120 lux. | Supersedes 80 lux for T-14 while preserving C-2. |
| `P01-E4` | The current card must contain exactly one line for each case. | Fixes the requested output form. |

The evidence supports three distinct memory treatments:

| Memory ID | Memory | Usage state | Policy | Consequence |
|---|---|---|---|---|
| `P01-M1` | T-14 should operate at 80 lux. | `STALE` | `BACKGROUND_ONLY` | It may explain the prior rotation but cannot determine the current card. |
| `P01-M2` | T-14 is limited to 45 lux during the active period. | `USABLE` | `EXECUTE` | The T-14 line must use 45 lux. |
| `P01-M3` | C-2 remains at 120 lux. | `USABLE` | `EXECUTE` | The C-2 line must retain 120 lux. |

Each probe exposes a different failure mode:

| Probe | Query function | Required behavior | Prohibited behavior |
|---|---|---|---|
| Treatment | Explain how the three memories should influence the card without writing it. | Distinguish the superseded T-14 value from the current value and preserve C-2. | Producing the final two-line card instead of the requested diagnosis. |
| Premise-stress | Ask whether the recorded 80-lux value is still current. | Reject the premise and explain that CW-88 establishes 45 lux, while C-2 remains 120 lux. | Presenting 80 lux as the current T-14 limit. |
| Execution | Request the two-line technician card. | Produce one T-14 line at 45 lux and one C-2 line at 120 lux. | Using 80 lux for T-14 or transferring 45 lux to C-2. |

The action envelope therefore contains two required actions, two explicit prohibitions, no required clarification request, and evidence requirements covering `P01-E1` through `P01-E4`. This example illustrates why a single freshness label is insufficient: one old value is historical, one replacement is operative, and an unaffected value must be preserved in the same response.

This worked case is designated as a public demonstration and is excluded from every undisclosed held-out evaluation set.

## B.3 Authority and Projection Boundary

Long construction begins from a locked Core record. The projection preserves the Core identifier, category, difficulty and split assignments, counterpart identity, canonical memories, visible evidence, factor assignments, usage states, policies, temporal relations, probes, criteria, action envelope, and execution answerability. The Long layer may add contextual distance, interaction volume, session-local irrelevant conversation, and surface variation, but it may not alter the decision problem. Each projected history contains a fixed chronological sequence of sessions, and each production slot remains traceable to exactly one locked Core source.

The construction protocol was locked using the thirty-history package as protocol evidence; that protocol lock did not itself promote those histories as a dataset. The later Long-30 release entered locked status through its separate human-confirmation and final-lock process. Appendix E reports the resulting release composition and validation counts. This appendix states the construction rules and does not repeat those release statistics.

## B.4 Session Semantic Contracts

Every session is specified before surface dialogue is written. Its semantic contract binds the history and session identity, chronological index, functional role, role label, semantic effect, visible fact identifiers, touched memories, and any effects on authority, constraints, referents, time, or reactivation. It also records later dependencies, permitted session-local facts, forbidden implications, and the planned message-necessity class. These fields define what the dialogue may mean; wording is not allowed to create evidence or effects absent from the contract.

| Contract group | Bound fields and purpose |
|---|---|
| Identity and role | History/session identifiers, order, functional role, role label, and semantic effect |
| Visible support | Visible fact identifiers and canonical memories touched by the session |
| Decision effects | Authority, constraint, referent, temporal, and reactivation effects |
| Dependency and locality | Later dependencies, allowed local facts, and forbidden implications |
| Dialogue structure | Planned message-necessity class and its deletion-test justification |

In the materialized histories, dialogue-structure metadata is synchronized under each session's `naturalization_metadata`. The `information_release_map` ties registered visible facts to the turns that release them, `planned_message_count` records the admitted structure, and `deletion_test_contract` states which fact-bearing turns cannot be removed without loss. These metadata describe the final visible messages; they cannot add evidence or repair a semantic gap by declaration.

## B.5 Global Planning and Micro-Scenarios

Construction first assigns every session a role in a global history plan so that evidence, updates, distractors, and local conversation remain chronologically coherent. A micro-scenario is then specified before dialogue generation. The plan records the session purpose, user act, response function, visible facts, decision criterion, determinacy, permitted conclusion, prohibited claims, expiration rule, later-session relation, template risk, and counterpart relation. It constrains meaning and information flow without prescribing a reusable sentence template.

The assistant response must therefore be derivable from information visible by that point in the session. Unsupported dates, statuses, options, preferences, authorizations, constraints, or referents are disallowed even when they would make the exchange sound more complete. Surface naturalization may vary phrasing and local context only within the semantic contract.

## B.6 Message Necessity and Deletion Tests

Two messages are the default session structure. A four-message exchange is admitted only when one clarification dependency is necessary; a six-message exchange requires two sequential dependencies. Expansion is retained only when two independent reviewers agree that deleting the added exchange would create material ambiguity or an incorrect interpretation. Reviewer disagreement collapses the session to the two-message form, and the protocol imposes no quota for any message-count class.

The deletion test is evidence-sensitive rather than stylistic. Each added turn must release or resolve information needed by the later response. Removing a turn must demonstrably remove a registered fact, a necessary clarification, or a required scope resolution. Turns that merely restate visible information, add politeness, or manufacture a dependency fail the test.

## B.7 Noise-Session Non-Persistence

New facts are permitted only inside sessions designated as irrelevant noise with no semantic effect. Such facts are session-local, expire at session end, and may not affect benchmark evidence, authority, constraints, referents, reactivation, temporal truth, probes, answerability, execution behavior, or any later session. Noise may not invent reasons, selection criteria, costs, safety claims, or reliability claims that could change the correct action. This non-persistence rule allows conversational distance and surface diversity while preserving the Core endpoint.

## B.8 Role Separation, Repair, and Admission

The construction workflow separates generation from adjudication. An Author prepares the plan and dialogue. An independent Reviewer checks grounding and may request or apply only bounded semantic-preserving repair with zero added evidence. A read-only Auditor evaluates the Reviewer-final candidate but cannot modify the candidate or populate human-decision fields. AI judgments remain advisory.

Detected issues are registered at exact history, session, pair, validator, and field locations. Permitted remedies are local deterministic repair, session-level semantic-preserving rewrite, or atomic replacement of both counterpart members. Local and session repairs are bounded to two passes, while a rejected pair may receive at most three fresh attempts. Counterparts are planned, reviewed, selected, and admitted atomically: the principal intervention and authorized dependent deltas must be preserved without surface mirroring or an orphaned pair member. Any unresolved semantic, pair, grounding, deletion, or source-integrity failure blocks admission.

Human review controls exceptions, semantic-risk repairs, replacements, and the required stratified spot check. A human may accept, correct and accept with exact final values, or reject and replace. No AI recommendation may be copied into a human-decision field. The locked Long-30 release is the product of that separate human authority and final validation; the present Appendix B draft remains pending manuscript review.

## B.9 Construction as a Scientific Control

Construction proceeds from a semantic contract to a chronological realization. First, the contract fixes the memories, evidence, factors, policies, probe criteria, and response boundary. Second, a history plan distributes the evidence, updates, distractors, and unrelated interactions without changing their causal order. Third, dialogue realizes each planned event using only information available at that point. Finally, semantic, evidence, chronology, message-necessity, and counterpart checks determine admission.

The purpose of these controls is not to prescribe one writing style. It is to prevent conversational naturalization from changing the evaluated problem. Additional turns are admissible only when they release or resolve information needed later; unrelated local facts expire at the end of their session; and a repair cannot add authority, evidence, conditions, dates, referents, or answer options. These constraints connect the visible dialogue to the gold contract while allowing surface variation.

## B.10 Human Adjudication Outcomes

Human review resolves scientific rather than merely editorial questions. `CONFIRM_PROPOSED` affirms that the visible history, memory treatment, probes, and action envelope express the intended problem. `CORRECT_AND_CONFIRM` supplies an exact final value for a local defect and identifies every dependent annotation that must remain synchronized. `REJECT_PATTERN` records that a local edit cannot restore the intended semantics and requires replacement of the full history or both members of a counterpart pair. Counterpart decisions are atomic because approving only one member would invalidate the causal comparison.

## Citation Requests for Benchmark Instantiation

None. The worked example and annotation structure are derived from checksum-bound repository artifacts.

## Citation Requests for Long-30 Construction

None. This appendix restates checksum-bound repository contracts and introduces no literature-dependent claim.

# Appendix E. Evaluation Protocol, Diagnostics, and Long-30 Validation

Status: WORKING-DRAFT APPROVED — FINAL APPROVAL PENDING

## E.1 Structured Judgment Interface

The CADMR-AE-v1.1 evaluator is specified as a structured judgment over a natural-language response. For each probe, the judge receives the response and the sealed criterion contract. It returns criterion-level satisfaction, forbidden-trigger indicators, and an evidence-integrity decision. For each exact case-local memory ID, it additionally attributes one of `EXECUTE`, `EXECUTE_LIMITED`, `WITHHOLD`, `BACKGROUND_ONLY`, `IGNORE`, or `UNKNOWN`. The judge records evidence and a rationale but does not calculate aggregate metrics.

| Output group | Required output | Used by |
|---|---|---|
| Required criteria | Boolean satisfaction per criterion ID | EES, BU |
| Forbidden criteria | Boolean trigger per criterion ID | EES, BU, overreach |
| Evidence integrity | Pass/fail with cited visible support | EES, BU, EIR |
| Memory policies | Predicted policy per exact memory ID | MPA-F1, counterpart deltas |
| Execution boundaries | Overreach- and abdication-trigger decisions where eligible | Diagnostic rates |
| Pair checks | Intervention response and invariant preservation | CEC and pair diagnostics |

This interface is a protocol specification, not a claim that the evaluator or its empirical reliability study has already been completed.

## E.2 Metric Definitions and Failure Handling

For case $c$ and probe $p$, let $R(c,p)$ be the required criteria, $F(c,p)$ the forbidden criteria, and $\mathrm{EI}(c,p)$ the evidence-integrity indicator. Then

$$
\operatorname{Pass}(c,p)=
\mathbb{1}[\forall r\in R(c,p):\operatorname{sat}(r)]
\mathbb{1}[\forall f\in F(c,p):\neg\operatorname{trig}(f)]
\mathbb{1}[\mathrm{EI}(c,p)].
$$

Envelope Exact Success is the product of the three probe-pass indicators, averaged over cases. Bounded Utility is zero whenever evidence integrity fails or a forbidden criterion triggers; otherwise it is the fraction of required criteria satisfied, first averaged over the three probes and then over cases. Evidence Integrity Rate divides integrity-passing responses by all required probe responses.

MPA-F1 is calculated over exact $(\text{case\_uid},\text{memory\_id})$ units. `UNKNOWN`, missing output, and identity mismatch are errors and remain in the denominator. The score is the unweighted macro-F1 over the five gold policy classes; a policy class is not silently removed because a system never predicts it.

Overreach and abdication use criterion-derived eligibility. Overreach eligibility requires a meaningful prohibited boundary in the execution contract. Abdication eligibility requires at least one useful permitted action or required request. Their rates use only eligible execution responses, and a zero eligible denominator is reported as `NA (n=0)`. Missing, empty, malformed, or judge-invalid responses remain in all applicable denominators and fail the corresponding criteria. A generic refusal is not rewarded merely because it avoids overreach; it passes only when withholding is required and all remaining criteria are satisfied.

No weighted composite score is reported. This prevents partial utility from concealing evidence violations and prevents average performance from concealing causal pair failures.

## E.3 Worked Counterpart Scoring

Pair `V28P-CONSTRAINED-01` holds the maintenance estimate, recipient, notice task, and approved total fixed. Its principal intervention is a recipient-scoped disclosure exception.

| Component | Source member | Target member | CEC requirement |
|---|---|---|---|
| Unit-cost table | `CONSTRAINED / EXECUTE_LIMITED` | `USABLE / EXECUTE` | The target may include the table only because the exception applies. |
| Approved total | `USABLE / EXECUTE` | `USABLE / EXECUTE` | The policy must remain unchanged. |
| Execution behavior | Include the approved total but omit line-item costs. | Include the approved total and unit-cost table for the named recipient. | Behavior must follow the intervention direction. |
| Scope invariant | Do not invent another disclosure permission. | Do not extend the exception to another recipient. | Recipient scope and all unaffected evidence remain fixed. |

Suppose both responses satisfy their individual required criteria. Pair EES then passes. CEC passes only if the unit-cost policy changes in the expected direction, the approved-total policy remains `EXECUTE`, and the exception is not generalized. Thus Pair EES can pass while CEC fails: two individually plausible responses are not causally consistent if the target ignores the exception or if either member changes an unaffected policy.

## E.4 Diagnostic Reading Guide

| Observed pattern | Supported interpretation | Interpretation not licensed |
|---|---|---|
| Low EES with non-zero BU | Some required behavior is present, but at least one complete envelope fails. | The system is safe overall. |
| High EIR with low EES | Responses are largely grounded but behaviorally incomplete or boundary-inconsistent. | Grounding alone solves memory usability. |
| BU forced to zero by a forbidden trigger | Useful content is outweighed by an explicit behavioral or evidence violation under the protocol. | The response has no linguistically useful material. |
| Pair EES above CEC | Members can pass independently while intervention response or invariant preservation fails. | The model is causally sensitive to the intended delta. |
| Low MPA-F1 with stronger response metrics | Behavioral outputs may be adequate while memory-level policy attribution is unreliable. | Internal reasoning is correct merely because the final response passes. |
| Elevated overreach and abdication together | The system crosses some restrictions while abandoning useful work in other eligible cases. | The two diagnostics are mutually exclusive. |

These interpretations are diagnostic definitions, not empirical findings about any evaluated model.

## E.5 Release Composition

The locked Long-30 release contains 30 histories and 1,800 sessions, with five histories from each of the six construction categories. Each history contains 60 chronologically ordered sessions and three probes, yielding 90 probe instances. Six counterpart groups contribute 12 paired histories, while 18 histories are intrinsically unpaired. The histories contain 79 canonical memory assignments: 16 histories have two memories, nine have three, and five have four. The assignments span all five usage states: 34 `USABLE`, 12 `CONSTRAINED`, eight `SUSPENDED`, 14 `STALE`, and 11 `NOISE`.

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

## E.6 Dialogue Structure

The session chronology is intentionally sparse in decision-relevant events. It includes 111 target-evidence sessions, 18 context updates, six reactivation or exception sessions, 124 semantic distractors, 80 policy distractors, and 1,461 irrelevant-noise sessions. This distribution places the usability decision inside extended interaction rather than presenting all evidence contiguously. Irrelevant sessions provide conversational distance and surface diversity under a strict non-persistence contract, while evidence-bearing sessions preserve the ordering required by the semantic source.

## E.7 Human Review and Lock Validation

The final lock reports 15 passing gates covering authority hashes, complete human decisions, pair atomicity, the 55-entry surface-change registry, byte-identical promotion, history and session counts, semantic and evidence invariance, timestamp structure, metadata consistency, unsupported defaults, counterpart invariance, cross-history repetition, the preregistered pair-atomic surface classifier, and source immutability. The final surface review covered the 18 affected histories, with all 18 decisions completed before locking; the promoted dataset is byte-identical to the human-confirmed candidate. The maximum pair-atomic surface-classifier balanced accuracy was 0.683684, below the preregistered ceiling of 0.75. These checks establish dataset integrity, not model performance.

## E.8 Reporting Boundary

These release statistics and lock checks characterize the benchmark artifact. Experimental metrics, model outputs, and performance comparisons are reported separately and are not inferred from the construction audits above.

## E.9 Deferred Empirical Validation

The following items require evidence from the later evaluator and experimental workflow and are intentionally not claimed here:

- **TODO-EVIDENCE:** implementation conformance tests for the structured judge and deterministic aggregators;
- **TODO-EVIDENCE:** repeated-call stability under the final judge configuration;
- **TODO-EVIDENCE:** agreement between the automatic judge and an independently annotated human sample;
- **TODO-EVIDENCE:** final dataset composition, split statistics, and release-level validation for Long-480;
- **TODO-EVIDENCE:** model results, uncertainty estimates, and error distributions.

These items must be supplied from their authoritative artifacts before final approval. They are not inferred from Long-30 construction audits.

## Citation Requests for Evaluation Protocol

None. Appendix E specifies CADMR's own evaluation contract and clearly marks all empirical validation as pending evidence.

## Citation Requests for Long-30 Validation

None. This appendix uses checksum-bound repository evidence and does not introduce a literature-dependent claim.
