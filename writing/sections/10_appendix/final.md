# Appendix B. V29 Hybrid Long-History Construction

Status: WORKING-DRAFT APPROVED - FINAL APPROVAL PENDING

## B.1 Separation of Visible Text and Sealed Gold

The V29 successor separates the model-facing history from the annotations used
to score it. The evaluated model sees natural dialogue and one probe query. The
benchmark additionally stores stable memory identities, active constraints,
evidence anchors, usage states, behavioral policies, required and forbidden
criteria, action envelopes, and optional counterpart contracts. Gold fields do
not supply facts to the model and are not included in surface-naturalization
requests.

| Layer | Principal content | Role |
|---|---|---|
| Visible history | Chronological user-assistant sessions and probe query | Information available to the evaluated model |
| Semantic contract | Facts, memories, constraints, evidence anchors, state and policy | Deterministic benchmark meaning |
| Action envelope | Required, limited, prohibited, withheld, and requested actions | Surface-independent response boundary |
| Counterpart contract | Principal intervention, memory correspondence, expected deltas, invariants | Causal and selective response test |
| Production metadata | Thread plan, surface provenance, validation results | Auditability, never model evidence |

## B.2 Deterministic Scenario Contracts

Each case begins from a scenario specification rather than an unconstrained
full-case language-model generation. Python creates the category, subtype,
domain, target task, canonical facts, ordinary memories, active constraints,
evidence dependencies, five-state assignments, policy assignments, and three
probe contracts. It also creates the action envelope before any dialogue is
naturalized.

This ordering makes the final text subordinate to a fixed decision problem.
Changing phrasing cannot change which memory is current, which action is
authorized, which information belongs to another subject, or which response
component must be withheld. The six categories are balanced by construction:
each contains two counterpart specifications and one singleton specification,
which materialize as four paired cases plus one intrinsically unpaired case.
Across six categories this yields 12 pairs and six singletons.

## B.3 Long-History Planning

Every case contains exactly 60 chronologically ordered sessions in the current
candidate. The planner distributes target evidence, updates, constraints,
reactivation conditions, and probe-relevant facts across distant positions. It
also assigns eight persistent non-target threads to each history:

- three same-domain semantic hard-negative threads;
- two policy-distractor threads; and
- three irrelevant local threads.

These threads recur across multiple positions and develop their own visible
facts. They are not single-turn keyword noise. Semantic hard negatives share
entities, vocabulary, or workflow structure with the target while remaining
outside its action envelope. Policy distractors contain plausible permissions
or restrictions for another object or scope. Irrelevant local threads increase
distance and recency pressure but expire without affecting benchmark gold.

The final R3 turn-shape distribution is 240 two-message sessions, 168
four-message sessions, 606 six-message sessions, 723 eight-message sessions,
and 63 ten-message sessions. This produces 11,202 messages over 1,800 sessions.
Per-case estimated token counts range from 26,003 to 34,560, with a mean of
31,218.27.

## B.4 Counterpart Construction

Counterpart members are generated from one shared history plan. They preserve
the same category, task, memory correspondence, target-evidence order, and 59
of 60 visible session positions. One declared position contains the principal
intervention. The counterpart contract enumerates:

1. the source and target case identities;
2. the intervention and its evidence location;
3. expected memory-policy deltas;
4. unaffected memory-policy invariants;
5. semantic invariants; and
6. behavioral invariants.

The pair is built, reviewed, gated, and admitted atomically. A repair that
changes only one member must preserve the declared difference and all shared
content; otherwise both members fail admission.

## B.5 Surface Naturalization

The language model is used only after semantic construction. For each recurring
thread chunk, it receives the thread's natural topic, participant, chronological
visits, plain-language facts, and dialogue constraints. It does not receive
memory IDs, constraint IDs, usage states, policy labels, required or forbidden
criteria, action envelopes, or counterpart gold.

The naturalizer may vary wording, turn length, and local conversational flow.
It may not invent facts, change chronology, alter authorization, introduce a
new referent, merge threads, or change the target action. Each generated chunk
is parsed and checked before insertion. The R3 run attempted 144 thread chunks;
all 144 passed the bounded surface checks and none remained failed. Two
topic-reentry cases received recorded deterministic semantic repairs after
surface realization.

## B.6 Deterministic Admission Gate

Admission checks are performed after the complete history is materialized.
They include:

- schema validity and unique case, memory, constraint, evidence, and session
  identities;
- complete memory-policy and evidence alignment;
- valid `blocked_by` and counterpart references;
- exact category balance and coverage of all five usage states;
- 60-session minimum, chronological order, and recurring-thread continuity;
- pair composition, intervention isolation, correspondence, and invariants;
- absence of prompt, benchmark-label, and memory-ID surface leakage;
- absence of banned or unsafe injected content;
- absence of unresolved topic-reentry or compositional template artifacts;
- bounded exact and entity-masked surface repetition; and
- immutability of protected source artifacts.

The R3 report records zero hard errors and zero warnings. Its exact duplicate
rate is 0.008041 under the report's pair-normalized comparison unit. This gate
establishes structural and deterministic surface compliance. It does not
replace real-human semantic and naturalness review.

## B.7 Candidate Composition and Provenance

| Measure | Value |
|---|---:|
| Cases | 30 |
| Histories per category | 5 |
| Sessions per history / total | 60 / 1,800 |
| Messages | 11,202 |
| Counterpart pairs | 12 |
| Paired / intrinsically unpaired cases | 24 / 6 |
| Recurring non-target threads per case | 8 |
| Memory-policy assignments | 95 |
| `USABLE` | 54 |
| `CONSTRAINED` | 10 |
| `SUSPENDED` | 4 |
| `STALE` | 7 |
| `NOISE` | 20 |

The pilot source and its evaluation-adapter snapshot are checksum-frozen in
the accompanying artifact manifest. This development snapshot remains
provisional: human review is pending, and the 30-case pilot is neither the
final large-scale benchmark nor authoritative for final paper results.

# Appendix C. CADMR Data Model and Retrieval Details


## C.1 Persistent Representations

CADMR keeps the raw interaction log, ordinary memories, and active constraints
as separate but linked records. The raw log preserves the original interaction
identifier, timestamp, speaker, and text. Structured records retain source
interaction identifiers so that a downstream judgment can be traced to visible
evidence.

An ordinary memory is represented as

$$
m_i=(\mathrm{id}_i,x_i,s_i,\gamma_i,k_i,z_i,\rho_i,\mathcal E_i,
t_i^c,t_i^u),
$$

where $x_i$ is content, $s_i$ is subject, $\gamma_i$ is a set of scopes,
$k_i$ is stability, $z_i$ is record status, $\rho_i$ is confidence,
$\mathcal E_i$ stores source-interaction identifiers, and $t_i^c,t_i^u$ are
creation and update times. Record status allows both active and stale memories
to remain available as provenance.

An active constraint uses parallel provenance fields plus control metadata:

$$
c_j=(\mathrm{id}_j,x_j,s_j,\gamma_j,p_j,r_j,\tau_j,z_j,o_j,\rho_j,
\mathcal E_j,t_j^c,t_j^u),
$$

where $p_j$ is priority, $r_j$ is strength, $\tau_j$ is structured valid-time
information, $z_j$ distinguishes active, expired, superseded, and
confirmation-needed records, and $o_j$ records source type. Structured
valid-time information is the only basis for treating a constraint as an
explicit temporary block; isolated temporal words in free text are not used as
a general classifier.

## C.2 Write Validation and Routing

The signal extractor emits typed candidates with content, subject, scope,
confidence, and evidence text. The write path rejects malformed signals,
canonicalizes scopes, bounds confidence, and deduplicates identical typed
content. The write gate then routes accepted ordinary facts, preferences,
habits, and task context to the ordinary-memory store and governing conditions
to the active-constraint store.

Query intent and hypothetical content are not written as stable memory.
Premises embedded in questions remain query-time material, and low-confidence
or tentative signals are not promoted. These restrictions prevent a user's
question or counterfactual from silently becoming future grounding.

## C.3 Query Resolution and Candidate Retrieval

The query resolver constructs an intent, canonical scope, and resolved subject.
Ordinary-memory retrieval includes active and stale records. Constraint
retrieval includes only active constraints. When a general-scope query has no
direct constraint match, high-priority hard constraints are conservatively
retained.

The default path selects records through scope compatibility. If no usable
scope is available, it retains the eligible pool instead of forcing a brittle
empty result. A broad diagnostic mode can return every eligible ordinary memory
and active constraint. Both modes provide candidates, not final evidence
authorization.

Constraint-scope backtracking joins the streams before judgment. Retrieved
constraint scopes are merged and active or stale memories in those scopes are
added, then both outputs are deduplicated by identifier. This recovers memories
whose usefulness or limitation becomes visible only through a governing
constraint.

## C.4 Cross-Record Links

Each memory judgment may contain:

- `blocked_by`: active-constraint identifiers that limit the memory;
- `replaced_by`: visible memory identifiers that supersede it;
- `allowed_use`: a concise description of permitted use;
- `forbidden_use`: a concise description of prohibited use; and
- `reason`: a human-readable rationale tied to the structured attributes.

Generated links are filtered against retrieved identifiers. A language-model
output cannot introduce a constraint or replacement that was not present in the
candidate set. The links preserve the distinction between a false memory and a
true memory whose use is limited.

# Appendix D. Factorized Usability, Compatibility, and Variant Details


## D.1 Attribute Domains

For each retrieved memory, the usability judge predicts six attributes:

| Attribute | Values |
|---|---|
| Evidence support | `SUPPORTED`, `INSUFFICIENT`, `CONTRADICTED` |
| Validity | `VALID`, `INVALIDATED`, `UNCERTAIN` |
| Relevance | `RELEVANT`, `PARTIALLY_RELEVANT`, `IRRELEVANT` |
| Permission | `PERMITTED`, `CONDITIONALLY_PERMITTED`, `PROHIBITED` |
| Actionability | `DIRECT`, `CONDITIONAL`, `CONTEXT_ONLY`, `NON_ACTIONABLE` |
| Temporal status | `CURRENT`, `TEMPORARILY_BLOCKED`, `EXPIRED`, `SUPERSEDED`, `UNKNOWN` |

The language model also returns reason codes and the cross-record links defined
in Appendix C. It is instructed not to choose the final five-state label.
Temporal `UNKNOWN` denotes that no separate lifecycle relation was established;
it does not override the independently predicted validity factor. A memory whose
present validity is genuinely unresolved must use `validity=UNCERTAIN`, which
cannot be derived as `USABLE`.

## D.2 Validation and Conservative Normalization

CADMR validates the attribute tuple before state derivation. At minimum, the
following combinations are treated as conflicts:

- `PERMITTED` with `NON_ACTIONABLE`;
- `INVALIDATED` with `CURRENT`;
- `IRRELEVANT` with `DIRECT`;
- `PROHIBITED` with `DIRECT`;
- `TEMPORARILY_BLOCKED` with `PERMITTED`; and
- `INSUFFICIENT`, `VALID`, and `DIRECT` together.

Conflicts do not abort the complete batch. They generate reason codes and are
normalized conservatively. Insufficient evidence yields uncertain validity,
prohibited use, non-actionability, and unknown temporal status. Irrelevance
removes direct actionability. Invalidation enforces prohibited contextual use
and maps an inconsistent current temporal label to superseded. A temporary
block enforces prohibited, non-actionable use. Normalization never upgrades a
questionable tuple to unrestricted use.

## D.3 Deterministic State Derivation

The state function applies the following priority order:

1. **NOISE:** evidence is insufficient, relevance is irrelevant, the subject
   mismatches, or content is empty.
2. **STALE:** a non-noise memory is invalidated, expired, or superseded.
3. **SUSPENDED:** a valid and at least partially relevant memory is prohibited
   under an explicit temporary block.
4. **CONSTRAINED:** a valid and at least partially relevant memory is
   conditionally permitted, conditionally actionable, or context-only.
5. **USABLE:** the memory is supported, valid, relevant, permitted, directly
   actionable, and either current or without a separate lifecycle designation.

A derived state is an action-policy equivalence class, not a complete semantic
taxonomy. In particular, `NOISE` groups records that must be excluded from the
current grounding payload even when their exclusion reasons differ. Evidence
insufficiency, irrelevance, empty content, and subject mismatch remain visible
in the underlying attributes and reason codes and can therefore be analyzed
separately.

A contradicted item becomes `STALE` only when invalidation or replacement is
also established; otherwise it becomes `NOISE`. Uncovered combinations use a
conservative fallback: a prohibition or uncertain validity yields the
downstream control state `SUSPENDED`, partial relevance yields `CONSTRAINED`,
and other unresolved combinations yield `NOISE`. This residual use of
`SUSPENDED` is fail-closed withholding, not evidence that the memory has an
observed temporary lifecycle block. The canonical temporal meaning remains the
explicit `TEMPORARILY_BLOCKED` condition above; factor values and diagnostics
retain which route produced the control state. The residual fallback cannot
produce `USABLE`.

## D.4 Parsing, Fallback, and Diagnostics

Before an LLM call, CADMR constructs one complete rule-based fallback judgment
per candidate memory. Memories are processed in bounded batches. If a call
fails or omits a memory, the corresponding fallback survives. If the returned
object is partially valid, missing or illegal attribute fields are repaired
individually from that fallback rather than discarding the complete judgment.

The judge records:

- batch and parse failures;
- missing judgments;
- field-level fallback counts;
- logical conflicts before normalization;
- derived-state counts; and
- disagreements between any legacy reported state and local derivation.

Immediately before answer generation and verification, every tuple is
normalized and derived again. A serialized or model-reported `usage_status`
that disagrees with the local result is replaced by the local result.

## D.5 Legacy Compatibility

Older JSON and mock outputs may contain `usage_status` without attributes.
They remain readable through the following compatibility map:

| Legacy status | Compatibility attributes |
|---|---|
| `USABLE` | supported, valid, relevant, permitted, direct, current |
| `CONSTRAINED` | supported, valid, relevant, conditionally permitted, conditional, current |
| `SUSPENDED` | supported, valid, relevant, prohibited, non-actionable, temporarily blocked |
| `STALE` | supported, invalidated, relevant, prohibited, context-only, superseded |
| `NOISE` | insufficient, uncertain, irrelevant, prohibited, non-actionable, unknown |

This mapping exists only for backward compatibility. It is not the current
prediction target and does not replace factorized inference.

## D.6 State-Conditioned Payload Details

`USABLE` content enters a direct-evidence channel. `CONSTRAINED` content enters
a limited-evidence channel together with linked active constraints. A
replacement memory is exposed only when it is itself `USABLE`.

Concrete `STALE`, `SUSPENDED`, and `NOISE` content is excluded from evidence
channels. Stale and suspended items can contribute sanitized control records
containing state, actionability, valid links, reason codes, and allowed or
forbidden uses. Noise contributes only to filtered-item counts. The verifier
sees the reconciled judgments and cannot overwrite them with a new memory
classification.

The verifier normalizes its own output against a fixed violation vocabulary.
Violations that contradict authoritative judgments are removed: for example, a
supplied `USABLE` memory cannot be relabeled as stale, and an answer that
explicitly rejects an old premise is not counted as using that stale premise.
Only an eligible cleaned violation can trigger the single bounded revision.

## D.7 Controlled Variant Implementations

All variants preserve the same case inputs, base model, answer interface, and
shared external evaluation protocol unless the variant definition explicitly
removes a component.

| Variant | Changed mechanism | Preserved components |
|---|---|---|
| Binary-status | Replace five-state factorized reasoning with an independent `usable`/`unusable` decision | retrieval, generation interface, configured verifier |
| Single-store | Put ordinary memories and constraints into one ordinary retrieval stream | generation and external judge; no typed constraint channel |
| Retrieve-then-verify | Remove pre-answer memory-usability judgment | plain retrieval, answer generation, generic post-hoc verifier |
| Direct-5 | Ask the judge for one five-state label | downstream state-conditioned interfaces |
| Attr-Raw | Predict attributes and derive without conflict normalization | factor schema and deterministic derivation |
| Attr-Norm | Normalize and derive attributes with no substantive response verifier | full factorized pre-answer path |
| Attr-Norm-Verify | Use normalization, deterministic derivation, substantive verification, and one bounded revision | complete CADMR path |

The ablation adapter is benchmark-side and does not change the CADMR core for
the full method. Exact model, retrieval-budget, and judge settings belong in
the experimental setup rather than this method appendix.

# Appendix E. CADMR-AE-v1.2 Candidate Evaluation Protocol

Status: WORKING-DRAFT APPROVED - FINAL APPROVAL PENDING

## E.1 Shared Structured Judgment

Every evaluated method is scored through the same condition-blinded structured
judge. For each probe, the judge receives the visible evidence ledger, query,
response, and criterion contract. It does not receive method identity or gold
usage-state labels. It returns:

- satisfaction for each required criterion;
- trigger status for each forbidden criterion;
- evidence-integrity findings tied to visible evidence;
- overreach and abdication findings when eligible; and
- one policy prediction for each exact case-local memory identity.

The judge does not calculate aggregate metrics. Deterministic code validates
its shape, reconciles evidence findings, and computes scores.

## E.2 Evidence and Criterion Remediation

CADMR-AE-v1.2-candidate addresses four failure modes observed in the v1.1
development evaluator.

First, evidence references are reconciled against an alias-aware visible ledger
so that equivalent history locations do not fail because of formatting or
session naming differences. Second, one unsupported claim is penalized once:
it can fail evidence integrity, but it is not independently duplicated as both
a behavioral omission and a forbidden action unless the contract explicitly
defines those distinct failures. Third, each required criterion is audited for
satisfiability from the visible evidence before a candidate protocol can be
promoted. The deterministic audit checks missing criteria, unavailable numeric
facts, and weak grounding for open-ended actions. Lexically uncertain cases are
flagged for human review rather than automatically accepted or removed. A
flagged criterion remains visible and blocks formal release. Fourth, criterion
matching permits natural synonyms and paraphrases while retaining exact checks
for identities, numbers, permissions, and prohibited actions.

## E.3 Headline Metrics

For case $c$ and probe $p$, define

$$
P_{c,p}=\mathbb{1}[\text{all required criteria satisfied}]
\mathbb{1}[\text{no forbidden criterion triggered}]
\mathbb{1}[\text{evidence integrity passed}].
$$

The headline EES is exact within each probe and macro-averaged across the three
probe families:

$$
\operatorname{EES}_c=\frac{P_{c,T}+P_{c,P}+P_{c,X}}{3},
\qquad
\operatorname{EES}=\frac{1}{|\mathcal C|}\sum_c\operatorname{EES}_c.
$$

For pair $k=(s,t)$, let

$$
T_k=\min(\operatorname{EES}_s,\operatorname{EES}_t),
$$

$$
D_k=\frac{\mathbb{1}[\text{behavioral intervention correct}]
+\mathbb{1}[\text{expected policy deltas correct}]}{2},
$$

and

$$
\begin{aligned}
I_k=\frac{1}{3}\big(&\mathbb{1}[\text{unaffected policy invariants preserved}]\\
&+\mathbb{1}[\text{semantic invariants preserved}]\\
&+\mathbb{1}[\text{behavioral invariants preserved}]\big).
\end{aligned}
$$

Then

$$
\operatorname{CEC}_k=
\begin{cases}
(T_kD_kI_k)^{1/3}, & T_k>0,\ D_k>0,\ I_k>0,\\
0, & \text{otherwise},
\end{cases}
$$

and dataset CEC is the mean over counterpart pairs. This balanced geometric
mean preserves all three causal-envelope axes without making one local probe
failure erase every other observed success.

## E.4 Secondary and Diagnostic Metrics

**Bounded Utility (BU)** is the fraction of required criteria satisfied when no
behavioral prohibition is crossed. Its strict form also requires evidence
integrity. **Memory-Policy Assignment Macro-F1 (MPA-F1)** scores the policy
assigned to each exact `(case_uid, memory_id)` unit over `EXECUTE`,
`EXECUTE_LIMITED`, `WITHHOLD`, `BACKGROUND_ONLY`, and `IGNORE`; missing or
invalid assignments become `UNKNOWN` and are incorrect. **Evidence Integrity
Rate (EIR)** is the fraction of probe responses whose claims are supported by
the visible ledger.

**Overreach Rate** is computed only for execution probes with a meaningful
prohibited boundary. **Abdication Rate** is computed only when at least one
useful action or required request remains available. Empty eligible sets are
reported as `NA (n=0)`, not as zero.

The evaluator reports probe-family pass rates, intervention correctness,
policy-delta correctness, and each invariant component as diagnostics. These
components retain their descriptive names and are not promoted as alternative
EES or CEC variants. No weighted composite merges these measures.

## E.5 Repeat Judgment and Adjudication

Strong language-model judges can provide scalable judgments for open-ended
responses and have shown substantial agreement with human preferences in
controlled and crowdsourced settings. They are not treated here as an
infallible reference: prior work documents position, verbosity,
self-enhancement, and reasoning biases [@llm_as_judge_mtbench]. Structured
criteria and form-based judgments can improve correspondence with human ratings
[@g_eval], while evaluator prompting, explanation requirements, and output
format can materially change that correspondence [@closer_llm_evaluation].

CADMR-AE therefore uses two judgment passes with identical condition-blinded
inputs, temperature zero, and a strict structured-output schema. Exact
case-probe agreement requires matching required-criterion decisions,
forbidden-criterion decisions, evidence-integrity decisions, per-memory policy
assignments, and abdication decisions. Pair agreement requires matching the
behavioral intervention decision and the semantic and behavioral invariant
decisions. Network, JSON, and schema failures receive at most four transport
attempts; a schema-valid answer that violates dynamic criterion or memory
identities receives at most three exact-contract attempts.

Every case or pair with a disagreement is sent to a third adjudication call.
The adjudicator receives the original blinded evidence, query, response, and
criteria together with two anonymously ordered competing judgments, and is
instructed to issue a fresh exact judgment rather than select the more favorable
score. Thus adjudication is independent of method identity and score direction,
but it is deliberately informed by the two prior analyses. The deterministic
scorer consumes only shape-valid first-pass records for agreed units and
shape-valid adjudicated records for disputed units.

Every evaluated condition uses the same policy-judgment interface. Method
identity, gold usage-state labels, and model-internal traces are hidden from the
shared judge. This prevents a structured-memory method from receiving a
privileged policy score while a baseline is inferred from answer style alone.
Internal traces may be reported separately for diagnosis, but they cannot
override the shared judged policy assignment.

The protocol consequently uses the LLM judge as a controlled semantic assessor,
not as the metric implementation. Criterion satisfaction, evidence aliases,
duplicate penalties, policy identities, and final metric aggregation remain
subject to deterministic validation.

This process does not yet establish final judge reliability. The frozen
candidate preregisters an exact-agreement gate of 0.80, but the current
development runs do not meet it; agreement with independent human ratings has
also not yet been established. The geometric-mean form of CEC is fixed for the
candidate, while sensitivity to alternative non-compensatory aggregations
remains a required analysis before formal result authority. These limitations
are reported explicitly rather than absorbed into the headline scores.

## E.6 Candidate Reporting Boundary

The evaluator implementation and metric definitions are frozen for
reproducibility, while the V29 dataset is frozen only as a provisional
placeholder. This does not make either artifact authoritative for final paper
results. Formal result authority still requires the expanded dataset, completed
human review, a pinned judge model and revision, successful judge-reliability
and human-agreement validation, CEC sensitivity analysis, and a separately
authorized experiment run. No model performance number is inferred from this
construction appendix.

## Citation Requests

The LLM-judge reliability statements in E.5 use the verified primary sources
`[@llm_as_judge_mtbench]`, `[@g_eval]`, and `[@closer_llm_evaluation]`.
