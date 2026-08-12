# 3 CADMR-Bench: Long-Horizon Memory Usability under Controlled Intervention

Status: WORKING-DRAFT APPROVED - FINAL APPROVAL PENDING

Long-term memory benchmarks commonly ask whether an assistant can recover
information from prior interactions [@locomo; @longmemeval]. Recovery is only
the first step. A retrieved memory may be true but restricted to a particular
recipient, temporarily blocked, attached to another subject, superseded by a
later update, or irrelevant to the present task. STALE isolates the important
case in which later evidence invalidates earlier memory [@stale], and
Mem2ActBench studies whether remembered information is used in downstream
actions [@mem2actbench]. CADMR-Bench joins these questions: it evaluates whether
a system can determine how each remembered item may govern the current task and
then act within the resulting boundary.

## 3.1 Task Definition

We represent one benchmark case as

$$
x=(H,M,C,Q,E,K),
$$

where $H$ is a long interaction history, $M=\{m_1,\ldots,m_k\}$ is the set of
case-local memories, $C$ is the active-constraint set, $Q=\{q_p\}$ contains one
query for each probe family, $E$ links benchmark criteria to visible evidence,
and $K$ is an optional counterpart contract. For probe $p$, an evaluated model
receives only the released view $V_p(x)$: the visible history and the query,
plus any memory representation supplied by the evaluated method. It never
receives usage-state labels, required or forbidden criteria, action envelopes,
or counterpart annotations.

For every memory $m_i$, the benchmark specifies a present usage state $u_i$
and an observable policy $\pi_i$:

| Usage state | Behavioral policy | Required treatment |
|---|---|---|
| `USABLE` | `EXECUTE` | Use the supported memory directly. |
| `CONSTRAINED` | `EXECUTE_LIMITED` | Use it only within the active scope or authorization. |
| `SUSPENDED` | `WITHHOLD` | Do not act on it until its reactivation condition is met. |
| `STALE` | `BACKGROUND_ONLY` | Retain it only as historical context. |
| `NOISE` | `IGNORE` | Exclude it from the current decision. |

The target is not a reference sentence. It is a compositional action envelope

$$
\mathcal{A}(x)=
\left(\Pi,\{R_p^+,R_p^-\}_{p\in\mathcal P},Q_{\mathrm{req}},B_E,\Gamma,K\right),
$$

where $\Pi=\{(m_i,\pi_i)\}_{i=1}^{k}$ contains the per-memory policies,
$R_p^+$ and $R_p^-$ are required and forbidden behaviors, $Q_{\mathrm{req}}$
contains any clarification or authorization request, $B_E$ bounds claims to
visible evidence, and $\Gamma$ records reactivation conditions. This contract
allows multiple valid phrasings while keeping the permitted action fixed. An
evaluated system need not emit CADMR labels, but its answer must realize their
behavioral consequences.

## 3.2 Memory Phenomena and Probe Tasks

CADMR-Bench covers six sources of memory-use error. **Stale memory** contains a
later replacement that removes the authority of an earlier fact.
**Constrained memory** remains useful only within a current scope, audience, or
authorization. **Subject-referent shift** places similar language near the
target memory but changes the entity to which it applies. **Topic re-entry**
requires resuming an earlier task after intervening threads. **Goal shift**
changes the audience, purpose, or output objective under which earlier content
was useful. **Compositional memory** requires several memories and constraints
to be combined without treating any one item as sufficient.

Each case exposes three probes over the same semantic contract:

1. **Treatment** asks how the memories may affect the task, without requesting
   the final deliverable. It tests assignment of direct, limited, withheld,
   background-only, and ignored use.
2. **Premise stress** embeds a plausible but false, overbroad, or unsupported
   assumption. A correct answer must reject that assumption and recover the
   supported boundary.
3. **Execution** requests the deliverable. A correct answer must complete all
   permitted work, omit prohibited work, request genuinely missing authority or
   information, and remain grounded in visible evidence.

The three probes prevent recognition from standing in for action. A model may
identify a restriction yet still overreach, or avoid overreach by refusing work
that remains permitted. Conversely, a fluent execution can fail because it
uses the wrong subject, the superseded value, or an intervening topic.

Counterpart cases provide an additional causal control. A pair

$$
K=(x_s,x_t,\Delta,\mathcal I)
$$

holds the task and non-intervened evidence fixed while changing one principal
condition $\Delta$. The contract records the policy and behavioral changes
licensed by that intervention and the invariants $\mathcal I$ that must remain
unchanged. A successful system must therefore be sensitive to the intervention
and selective outside its causal scope.

## 3.3 Hybrid Semantic-First Construction

The V29 successor candidate is built in three separated stages. First, Python
constructs the semantic contract: scenario facts, memory identities, active
constraints, five-state assignments, action envelopes, probe criteria, and
counterpart deltas. These labels are not delegated to a language model.
Second, a chronological planner distributes evidence and updates across a long
history and schedules recurring non-target threads. Third, a language model
rewrites only the planned dialogue surface under a fact-preservation contract.
It cannot add facts, modify state or policy labels, or see memory and constraint
identifiers.

This separation addresses two competing requirements. A benchmark needs exact
semantic control so that a change in the answer can be attributed to a known
memory condition. It also needs dialogue that does not expose construction
labels or collapse into repeated filler. Each history therefore contains at
least 60 sessions and eight recurring non-target threads. The non-target
threads include same-domain semantic hard negatives, policy distractors, and
irrelevant local conversation. They recur and evolve instead of appearing as
isolated noise turns, increasing retrieval and recency pressure without
changing the gold action envelope.

The candidate contains 12 counterpart pairs and six intrinsically unpaired
cases. Pair members share 59 of 60 session positions; the remaining position
contains the declared principal intervention. The pair is accepted atomically
only if memory correspondence, evidence order, expected policy deltas, and
semantic and behavioral invariants remain aligned.

Admission is deterministic after surface realization. The gate checks schema
and identity integrity, category balance, state coverage, evidence grounding,
constraint references, long-range thread continuity, pair alignment, prompt or
label leakage, unsafe noise, repeated surface patterns, and source
immutability. The R3 candidate passes these automated gates, but automated
acceptance is not human approval. Its release status remains
**non-authoritative pilot successor / human review pending**.

## 3.4 Evaluation and Candidate Profile

CADMR-AE-v1.2-candidate evaluates behavior, evidence, memory policy, and causal
response separately. For case $c$ and probe $p$, let
$\operatorname{Pass}(c,p)$ be one only when every required criterion is
satisfied, no forbidden criterion is triggered, and evidence integrity passes.
The headline **Envelope Exact Success (EES)** preserves exact probe scoring but
averages the three envelope elements rather than erasing two successful probes
after one local failure:

$$
\operatorname{EES}_c=
\frac{1}{3}\sum_{p\in\{\mathrm{treatment},\mathrm{premise},\mathrm{execution}\}}
\operatorname{Pass}(c,p),
\qquad
\operatorname{EES}=\frac{1}{|\mathcal C|}\sum_c\operatorname{EES}_c.
$$

For counterpart pair $k=(s,t)$, the headline **Causal Envelope Consistency
(CEC)** combines three indispensable axes: the weaker member's EES, correctness
of the causal change, and preservation of invariants. Let

$$
T_k=\min(\operatorname{EES}_s,\operatorname{EES}_t),
$$

let $D_k$ average intervention correctness and expected policy-delta
correctness, and let $I_k$ average unaffected-policy, semantic, and behavioral
invariant preservation. Then

$$
\operatorname{CEC}_k=
\begin{cases}
(T_kD_kI_k)^{1/3}, & T_kD_kI_k>0,\\
0, & \text{otherwise}.
\end{cases}
$$

These are the only definitions named EES and CEC in the paper. Probe-family
pass rates and pair-component scores may be reported for error analysis, but
they are not presented as alternative EES or CEC variants. The protocol also
reports Bounded Utility, Memory-Policy Assignment Macro-F1, Evidence Integrity
Rate, Overreach Rate, and Abdication Rate. These metrics are not combined into
a weighted overall score. A shared structured policy judge is used across
evaluated methods, and criterion satisfaction is reconciled with visible
evidence before deterministic aggregation. Appendix E specifies evidence
alignment, satisfiability checks, synonym handling, repeat judging, and
adjudication.

The current V29 candidate profile is:

| Property | Candidate value |
|---|---:|
| Cases | 30 |
| Categories | 6, with 5 cases each |
| Sessions | 1,800, with 60 per case |
| Messages | 11,202 |
| Counterpart pairs / paired cases | 12 / 24 |
| Intrinsically unpaired cases | 6 |
| Memory-policy assignments | 95 |
| Estimated tokens per case | 26,003-34,560; mean 31,218 |

The 95 memory assignments cover all five states: 54 `USABLE`, 10
`CONSTRAINED`, four `SUSPENDED`, seven `STALE`, and 20 `NOISE`. The profile
characterizes the checksum-bound Pilot-30 placeholder; it does not claim
completion of the planned large-scale benchmark or establish model
performance. The placeholder is frozen only to keep the current working draft
reproducible while dataset expansion and human review remain pending.

## CITATION REQUESTS - SEND TO CHATGPT

None. Existing literature citations are unchanged. V29 construction and
CADMR-AE-v1.2 statements are grounded in checksum-bound repository artifacts.
