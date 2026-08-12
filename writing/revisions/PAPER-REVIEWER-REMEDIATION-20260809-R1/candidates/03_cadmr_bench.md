# 3 CADMR-Bench: Long-Horizon Memory Usability under Controlled Intervention


Long-term memory benchmarks commonly ask whether an assistant can recover
information from prior interactions [@locomo; @longmemeval]. Recovery is only
the first step. A retrieved memory may be true but restricted to a particular
recipient, temporarily blocked, attached to another subject, superseded by a
later update, or irrelevant to the present task. CADMR-Bench evaluates whether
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

These categories are organized by the governing relation that changes, rather
than as six unrelated task templates. Stale-memory cases change validity or
temporal authority; constrained-memory cases change permission or
actionability; subject-referent and topic-reentry cases change which record is
relevant to the present referent or active thread; goal-shift cases change the
scope in which earlier information may guide the response; and compositional
cases require several independently assigned policies to be satisfied within
one action envelope.

Each case exposes three elicitation probes over the same semantic contract.
They are observation channels for the benchmark contract rather than separate
methodological contributions:

1. **Treatment** asks how the memories may affect the task, without requesting
   the final deliverable. It tests assignment of direct, limited, withheld,
   background-only, and ignored use.
2. **Premise stress** embeds a plausible but false, overbroad, or unsupported
   assumption. A correct answer must reject that assumption and recover the
   supported boundary.
3. **Execution** requests the deliverable. A correct answer must complete all
   permitted work, omit prohibited work, request genuinely missing authority or
   information, and remain grounded in visible evidence.

For example, suppose the history records a standing preference for Friday
afternoon reviews, while a current travel constraint makes the user available
only before noon. The treatment probe tests whether the preference is retained
as useful but limited rather than treated as false. The premise-stress probe
tests whether the system rejects an assumption that the usual afternoon time
still governs this week. The execution probe then requires a concrete
constraint-compatible result, such as scheduling the review on Friday morning.
All three responses are evaluated against the same memory-policy and action
envelope contract.

The three probes prevent recognition from standing in for action. A model may
identify a restriction yet still overreach, or avoid overreach by refusing work
that remains permitted. Conversely, a fluent execution can fail because it
uses the wrong subject, a superseded value, or an intervening topic.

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
counterpart deltas. These labels are not delegated to a language model. Second,
a chronological planner distributes target evidence and recurring non-target
threads across a long history. Third, a language model rewrites only the
planned dialogue surface under a fact-preservation contract; it cannot add
facts, modify policy labels, or see sealed identifiers and gold criteria.

The construction combines semantic control with long-range interference.
Recurring same-domain hard negatives, policy distractors, and unrelated local
threads develop across the history rather than appearing as isolated filler.
Counterpart members are generated from a shared plan and differ only at a
declared principal intervention. They are admitted atomically after checks for
evidence order, memory correspondence, expected policy deltas, and preserved
invariants.

After surface realization, deterministic gates check identity and schema
integrity, evidence and constraint references, state coverage, long-range
thread continuity, counterpart alignment, prompt or label leakage, unsafe
content, and repeated surface patterns. Appendix B gives the complete planning,
naturalization, gate, provenance, and composition specification. The current
candidate remains a non-authoritative pilot successor pending human review.

## 3.4 Evaluation and Candidate Profile

Open-ended evaluation benefits from the scalability of strong language-model
judges, but prior work also documents position, verbosity, self-enhancement,
and reasoning biases [@llm_as_judge_mtbench]. Evaluation criteria, prompting,
and output format can materially affect correspondence with human ratings
[@g_eval; @closer_llm_evaluation]. CADMR-AE therefore uses one
condition-blinded structured criterion schema across methods, repeats judgments,
and adjudicates disagreements before deterministic aggregation; Appendix E
specifies this process.

For case $c$ and probe $p$, let $\operatorname{Pass}(c,p)$ be one only when
every required criterion is satisfied, no forbidden criterion is triggered,
and evidence integrity passes. **Envelope Exact Success (EES)** is

$$
\operatorname{EES}_c=
\frac{1}{3}\sum_{p\in\{\mathrm{treatment},\mathrm{premise},\mathrm{execution}\}}
\operatorname{Pass}(c,p),
\qquad
\operatorname{EES}=\frac{1}{|\mathcal C|}\sum_c\operatorname{EES}_c.
$$

For counterpart pair $k=(s,t)$, let
$T_k=\min(\operatorname{EES}_s,\operatorname{EES}_t)$; let $D_k$ average
behavioral-intervention and policy-delta correctness; and let $I_k$ average
unaffected-policy, semantic, and behavioral invariant preservation. Then

$$
\operatorname{CEC}_k=
\begin{cases}
(T_kD_kI_k)^{1/3}, & T_kD_kI_k>0,\\
0, & \text{otherwise}.
\end{cases}
$$

The protocol separately reports Bounded Utility, Memory-Policy Assignment
Macro-F1, Evidence Integrity Rate, Overreach Rate, and Abdication Rate; these
metrics are not merged into a weighted total.

The checksum-bound Pilot-30 contains 30 cases across six balanced categories,
60 sessions per case, and 12 counterpart pairs plus six intrinsically unpaired
cases. It is frozen only as a reproducible placeholder while expansion and
human review remain pending. Exact message, token, state, gate, and checksum
statistics are reported in Appendix B rather than repeated in the main text.
