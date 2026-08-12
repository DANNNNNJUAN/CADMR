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
