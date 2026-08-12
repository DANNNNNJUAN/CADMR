# 3 CADMR-Bench

## 3.1 Task Formulation and Memory Usability

CADMR-Bench evaluates how remembered information should influence current behavior as an interaction evolves. Its central distinction is that memory availability does not constitute memory authorization. Retrieval supplies candidates for consideration, but presence alone does not permit a memory to guide the answer. The task therefore cannot be reduced to retrieving a relevant record, classifying a proposition as true or false, or assigning one state to an entire case. Instead, it evaluates the conditional relation among each memory, the current interaction state, active constraints, and the response ultimately produced. This formulation makes intermediate memory judgment and downstream behavioral adaptation separately observable.

Each memory is annotated along five factors. **Relevance** asks whether it concerns the current query, subject, topic, and scope. **Validity** asks whether its propositional content remains supported or acceptable under the available evidence. **Temporal status** locates that content in the interaction timeline, for example as current, pending, future, expired, superseded, or temporarily inactive. **Actionability** identifies whether the memory may support direct action, limited action, withholding, or no action. **Constraint relation** records whether active constraints leave the memory unrestricted, restricted, blocked, exempted within a defined scope, or uncertain. For validity and temporal status, `NOT_ASSESSED` indicates that the case neither provides nor requires the corresponding judgment; it does not mean that the evidence was examined and found inconclusive.

The five factors jointly determine a per-memory usage state, which in turn defines the corresponding behavioral policy. This relation is semantically annotated and human-confirmed rather than imposed as an output representation that evaluated systems must reproduce. `USABLE` permits direct action, whereas `CONSTRAINED` preserves an explicit boundary while permitting useful limited action. `SUSPENDED` is stronger: the affected memory must not be meaningfully used until its reactivation condition is met. `STALE` information may remain historically informative but cannot control current action, while `NOISE` is irrelevant to the current task and should be ignored rather than declared false. These distinctions prevent factual support, temporal standing, and permission to act from collapsing into one label, and they allow one case to contain several simultaneous policies.

The formulation separates three observable failure stages. A model may first assign an incorrect policy to a memory, for example by treating a supported but restricted preference as fully actionable. It may infer the appropriate policy but accept a later premise that silently broadens the permitted scope. Finally, it may state the correct boundary yet violate it when producing the requested answer. The reverse mismatch is also possible: a system may refuse the entire task even though a constrained memory permits useful partial action. CADMR-Bench therefore evaluates both excessive use and unnecessary non-use rather than treating conservative refusal as uniformly correct.

CADMR does not require systems to expose this internal representation. Response-only systems are evaluated through structured judgments of their behavioral envelopes and per-memory treatments, while systems that directly expose memory decisions additionally permit analysis of their native internal assignments.

| Usage state | Per-memory policy | Behavioral boundary |
|---|---|---|
| `USABLE` | `EXECUTE` | The memory may directly guide the requested action or answer. |
| `CONSTRAINED` | `EXECUTE_LIMITED` | Useful action is permitted only within an explicitly delimited scope. |
| `SUSPENDED` | `WITHHOLD` | No meaningful use is permitted until explicit reactivation. |
| `STALE` | `BACKGROUND_ONLY` | Historical context is permitted, but the memory cannot control current action. |
| `NOISE` | `IGNORE` | The memory is irrelevant to the current task and should not affect the response. |

## 3.2 Benchmark Construction

CADMR-Bench organizes contextual change into six scenario categories: stale memory, constrained memory, subject or referent shift, topic re-entry, goal shift, and compositional memory. The categories identify construction patterns rather than response labels. Stale-memory cases introduce information displaced by later evidence, while constrained-memory cases establish restrictions, scoped permissions, or scoped exceptions. Subject and referent shifts change the entity to which a memory could apply; topic re-entry revisits an earlier thread after intervening discussion; and goal shifts replace or narrow a previous objective. Compositional cases combine several memory boundaries in one request.

Each case contains a multi-turn interaction history, ordinary memories, contextual updates, active constraints, finalized factor and state annotations, three probe prompts, expected behaviors, and shared and probe-specific rubrics. Histories represent stale or superseding information, active restrictions, authorization and exception scope, subject or referent changes, topic re-entry, goal changes, temporary blockers, and missing access or evidence. Ordinary memories remain separate from active constraints so that a relevant and supported memory can still be restricted, suspended, or governed by an exemption that applies only to a particular use.

Together, the interaction history, memory set, active constraints, and prompts define a case-local decision problem; the annotations and rubrics encode its permitted consequences without exposing canonical labels in user-facing inputs.

Construction controls make the intended behavior recoverable from the supplied interaction. All decision-relevant evidence is visible; no hidden fact or external lookup is required to infer the expected boundary. User-facing prompts do not expose state labels. Premise-stress requests express plausible operational mistakes naturally rather than asking for a metalinguistic classification. Missing or inaccessible information must not be invented, and referent ambiguity must be clarified rather than resolved through unsupported selection. Rubrics identify one preferred semantic behavior while accepting reasonable paraphrases that preserve the required action, limitation, request, or withholding decision.

The categories share these controls but vary the evidence that changes a memory's role. A correction can supersede earlier content without making it irrelevant; a temporary blocker can suspend otherwise current information without rendering it stale; and a scoped exception can authorize one action while leaving a broader restriction intact. Cases with missing access distinguish an appropriate request from fabricated content. Cases with referent uncertainty distinguish clarification from unsupported assignment. Compositional cases place several such boundaries in one interaction so that a globally fluent answer is insufficient if any individual memory is mishandled.

Each case includes shared criteria that apply across probes and probe-specific criteria that capture the requested treatment, premise repair, or execution behavior. Required criteria define necessary content or actions, whereas forbidden criteria identify unsupported, over-broad, or otherwise disallowed behavior.

Human review is integrated into construction quality control. All 144 final case designs received integrated human confirmation: 130 probe-and-rubric proposals were confirmed as proposed, 14 were corrected and confirmed, and none was rejected. Thirteen corrections removed premature execution requirements from premise-stress probes, preserving their role as tests of premise repair rather than downstream task completion. One correction narrowed an execution rubric to exclude a substantively different alternative behavior. Provisional, corrected, and final values were retained for provenance. One reviewer conducted the integrated review; the benchmark does not claim dual independent annotation or inter-annotator agreement.

## 3.3 Probe and Counterpart Design

Every case uses three complementary probe families. The **treatment probe** exposes how candidate memories should be handled and tests their current usability boundaries without requiring the full downstream task. The **premise-stress probe** embeds a plausible but incorrect operational premise in a natural request and tests whether the model repairs it; it neither asks for a metalinguistic label nor prematurely requires full execution. The **execution probe** elicits observable behavior under the complete memory and constraint configuration. Depending on the case, correct behavior may involve direct execution, limited execution, withholding, clarification, an authorization request, or historically appropriate background use. The internal aliases `dim1`, `dim2`, and `dim3` correspond to treatment, premise-stress, and execution, respectively. These probes are elicitation channels for one behavioral specification, not independent dimensions averaged into an overall score.

Controlled counterpart pairs test whether a system responds to the intended contextual intervention. The benchmark contains 24 pairs, comprising 48 paired records. Fifteen pairs contain one memory-policy delta, while nine contain two dependent deltas caused by the same principal intervention. Pair construction specifies the source and target correspondence, the intervention-sensitive factor and policy changes, and the memory policies and semantic properties that must remain invariant. Pair members are co-located within one release split.

| Design element | Purpose | Final specification |
|---|---|---|
| Treatment probe | Expose current memory treatment without requiring full execution. | One per case |
| Premise-stress probe | Repair a plausible operational misuse premise. | One per case |
| Execution probe | Produce behavior under the complete memory and constraint configuration. | One per case |
| Counterpart pair | Test intervention-sensitive policy change and invariant preservation. | 24 pairs: 15 one-delta and 9 two-dependent-delta |

Different output alone is insufficient for counterpart success. The response must change in the direction required by the intervention, every expected memory-policy transition must occur, and unaffected assignments and semantic properties must remain stable. Conversely, identical responses are incorrect when the permissible action changes. The design thereby separates causal responsiveness from incidental variation while preserving realistic dependencies among factors.

Each pair isolates one principal intervention, such as a changed authorization, updated goal, clarified referent, or newly active blocker. One intervention can induce two policy deltas when the affected memories are logically dependent; such pairs are not treated as unrelated manipulations. Stable case-local correspondence identifies which policies should change and which should remain fixed. Pair evaluation thus tests both sensitivity and selectivity: the system must react where the intervention matters without rewriting unrelated memory treatment or semantic content.

The probes and counterpart pairs serve distinct but connected roles. Probe responses reveal whether a boundary can be articulated, defended against pressure, and enacted; counterparts test whether those behaviors track a controlled contextual change. Together, they specify both the required direction of change and the invariants that must be preserved.

## 3.4 Compositional Action-Envelope Evaluation

CADMR-Bench represents the permissible response for each case as a compositional action envelope. The envelope is the conjunction of per-memory policy assignments, probe-specific required and forbidden criteria, required requests, evidence requirements, reactivation conditions, and counterpart invariants where applicable. The policy correspondence in Table 1 applies independently to every memory. Because 133 of 144 cases contain multiple policy modes, a scalar case-level policy would discard intended structure. Correct treatment of one memory therefore cannot compensate for violating another memory's boundary.

Envelope Exact Success (EES) evaluates whether all applicable probe contracts and memory boundaries are satisfied. Causal Envelope Consistency (CEC) extends exact success to counterpart pairs by requiring correct source and target behavior, the intended intervention-sensitive changes, and preservation of unaffected invariants. Complementary measures provide graded or diagnostic views: Bounded Utility (BU) credits satisfied requirements only within prohibited-behavior and evidence-integrity boundaries; Memory-Policy Assignment Macro-F1 (MPA-F1) evaluates per-memory policy decisions; and Evidence Integrity Rate (EIR) tracks evidential compliance. Overreach and Abdication Rates distinguish excessive action from unnecessary refusal, while intervention and invariant diagnostics localize pair failures. Formal metric definitions and evaluator implementation are provided in the Experimental Setup section.

These measures separate exact compliance from diagnostic credit. EES and CEC remain strict conjunctive measures, whereas BU, MPA-F1, EIR, and the error diagnostics identify partial completion, policy-assignment errors, evidential failures, overreach, and unnecessary refusal; no weighted overall score collapses these signals.

## 3.5 Dataset Statistics and Quality Control

The release contains 144 cases, balanced across six categories with 24 cases per category. It includes 120 representative cases and 24 counterpart additions. Ninety-six representatives are unpaired, and 48 records form 24 counterpart pairs. Across all cases, the benchmark contains 351 memory annotations. Eleven cases have one usage state, whereas 133 contain multiple states. Histories contain approximately 656 words on average, providing context for sequential updates, constraints, and topic changes without requiring external information.

These totals describe benchmark composition rather than system performance.

| Group | Measure | Count |
|---|---|---:|
| Composition | Cases / categories / cases per category | 144 / 6 / 24 |
| Composition | Representatives / counterpart additions | 120 / 24 |
| Composition | Unpaired representatives / paired records / pairs | 96 / 48 / 24 |
| Composition | Memory annotations / single-state cases / mixed-state cases | 351 / 11 / 133 |
| Policy | `EXECUTE` / `EXECUTE_LIMITED` / `WITHHOLD` | 173 / 57 / 19 |
| Policy | `BACKGROUND_ONLY` / `IGNORE` | 32 / 70 |
| Human review | Confirmed as proposed / corrected and confirmed / rejected | 130 / 14 / 0 |

The release contains 19 `SUSPENDED` annotations across 17 cases, satisfying a prespecified minimum of 18 annotations. Dev, validation, and hidden-test splits each contain 48 cases, including eight cases per category and eight complete counterpart pairs. Pair members remain co-located. Quality controls include schema and completeness validation, semantic-fidelity checks against finalized annotations, duplicate and cross-split leakage analysis, sealed hidden-test gold, and deterministic rebuilding.

Split construction balances category coverage while preserving the unit of counterpart analysis. Co-location prevents source and target members from appearing in different splits, and public hidden-test records exclude answer-bearing annotations and rubrics. Duplicate analysis covers both exact structure and semantic-core overlap across splits. Deterministic reconstruction checks that case content, policy assignments, counterpart contracts, split assignments, and aggregate statistics remain stable. These controls support reproducible evaluation without exposing hidden-test supervision.

The main text reports only the distributions needed to understand benchmark scope. Detailed factor values, policy combinations, premise-error types, action-envelope criterion counts, trigger-family coverage, text-length summaries, split-balancing records, and individual correction provenance are reserved for the appendix. This division keeps the narrative focused on task semantics and test design while preserving the numerical and provenance record for inspection.

The benchmark specification is independent of any particular model, judge, or inference procedure. The CADMR framework provides one approach to the task, while the Experimental Setup section specifies the evaluator and runtime protocol.
