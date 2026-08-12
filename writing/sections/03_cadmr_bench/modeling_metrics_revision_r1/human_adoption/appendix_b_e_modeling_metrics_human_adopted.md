# Appendix B. Benchmark Instantiation and Worked Example

Status: PROPOSED — PENDING HUMAN REVIEW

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

**TODO-HUMAN-DECISION:** Before final paper approval, confirm that this case may serve as the public demonstration instance and will not be counted as an undisclosed held-out item.

## B.3 Construction as a Scientific Control

Construction proceeds from a semantic contract to a chronological realization. First, the contract fixes the memories, evidence, factors, policies, probe criteria, and response boundary. Second, a history plan distributes the evidence, updates, distractors, and unrelated interactions without changing their causal order. Third, dialogue realizes each planned event using only information available at that point. Finally, semantic, evidence, chronology, message-necessity, and counterpart checks determine admission.

The purpose of these controls is not to prescribe one writing style. It is to prevent conversational naturalization from changing the evaluated problem. Additional turns are admissible only when they release or resolve information needed later; unrelated local facts expire at the end of their session; and a repair cannot add authority, evidence, conditions, dates, referents, or answer options. These constraints connect the visible dialogue to the gold contract while allowing surface variation.

## B.4 Human Adjudication Outcomes

Human review resolves scientific rather than merely editorial questions. `CONFIRM_PROPOSED` affirms that the visible history, memory treatment, probes, and action envelope express the intended problem. `CORRECT_AND_CONFIRM` supplies an exact final value for a local defect and identifies every dependent annotation that must remain synchronized. `REJECT_PATTERN` records that a local edit cannot restore the intended semantics and requires replacement of the full history or both members of a counterpart pair. Counterpart decisions are atomic because approving only one member would invalidate the causal comparison.

## CITATION REQUESTS — SEND TO CHATGPT

None. The worked example and annotation structure are derived from checksum-bound repository artifacts.

# Appendix E. Evaluation Protocol and Diagnostic Interpretation

Status: PROPOSED — PENDING HUMAN REVIEW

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

## E.5 Deferred Empirical Validation

The following items require evidence from the later evaluator and experimental workflow and are intentionally not claimed here:

- **TODO-EVIDENCE:** implementation conformance tests for the structured judge and deterministic aggregators;
- **TODO-EVIDENCE:** repeated-call stability under the final judge configuration;
- **TODO-EVIDENCE:** agreement between the automatic judge and an independently annotated human sample;
- **TODO-EVIDENCE:** final dataset composition, split statistics, and release-level validation for Long-480;
- **TODO-EVIDENCE:** model results, uncertainty estimates, and error distributions.

These items must be supplied from their authoritative artifacts before final approval. They are not inferred from Long-30 construction audits.

## CITATION REQUESTS — SEND TO CHATGPT

None. Appendix E specifies CADMR's own evaluation contract and clearly marks all empirical validation as pending evidence.
