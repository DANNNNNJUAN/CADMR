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

The authoritative R3 source is
`pilot30_revision_r3.jsonl` with SHA-256
`2d7c705232c488d7304f84b5adda236d0411bd285d8e443ea40fa970d3f9fcfa`.
The evaluation adapter materializes the same cases at
`pilot30_revision_r3_adapted.json` with SHA-256
`2375a0e2bab818b02a6fd9f1ed5ac6ff353c5b3e45c9e1fe33738258c28d601a`.
The bytes are frozen as a `PROVISIONAL_PLACEHOLDER_FROZEN` development
snapshot. Human review remains `PENDING`; the 30-case pilot is not the final
large-scale benchmark and is not authoritative for final paper results.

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
promoted. A flagged criterion remains visible and blocks formal release; it is
not silently deleted. Fourth, criterion matching permits natural synonyms and
paraphrases while retaining exact checks for identities, numbers, permissions,
and prohibited actions.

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
I_k=\frac{\mathbb{1}[\text{unaffected policy invariants preserved}]
+\mathbb{1}[\text{semantic invariants preserved}]
+\mathbb{1}[\text{behavioral invariants preserved}]}{3}.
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

Open-ended responses are judged in a repeated, auditable process. Initial and
repeat judgments use the same blinded contract and structured output schema.
Agreement is computed at criterion, evidence, policy, and pair-component level.
Disagreements are routed to adjudication rather than resolved by choosing the
more favorable score. The final deterministic scorer consumes only validated
consensus or adjudicated records.

Every condition uses the same policy-judgment interface. This prevents a method
with internal memory labels from receiving a privileged policy score while a
baseline is inferred from answer style alone. Model-internal traces may be
reported separately as diagnostics, but they cannot override the shared judged
policy assignment.

## E.6 Candidate Reporting Boundary

The evaluator implementation and metric definitions are frozen for
reproducibility, while the V29 dataset is frozen only as a provisional
placeholder. This does not make either artifact authoritative for final paper
results. Formal result authority still requires the expanded dataset, completed
human review, judge-reliability validation, and a separately authorized
experiment run. No model performance number is inferred from this construction
appendix.

## Citation Requests

None. This appendix documents checksum-bound repository contracts and does not
introduce new literature-dependent claims.
