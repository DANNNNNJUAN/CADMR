# 4 CADMR Framework


## 4.1 Problem Formulation and Framework Overview

At interaction time $t$, a memory-augmented assistant receives a query $q_t$,
retrieved ordinary-memory candidates
$\widehat{M}_t=\{m_1,\ldots,m_n\}$, and retrieved active constraints
$\widehat{C}_t$. Retrieval establishes that an item may be useful to inspect;
it does not establish that the item is authorized to control the current
response. CADMR therefore determines how every retrieved memory may be used
under the current query, subject, goal, time, and constraints before generation.

CADMR represents the usability assessment for memory $m_i$ as

$$
\boldsymbol{a}_i=(E_i,V_i,R_i,P_i,A_i,T_i),
$$

where $E_i$ denotes evidence support, $V_i$ current validity, $R_i$ relevance,
$P_i$ permission, $A_i$ actionability, and $T_i$ temporal status. The language
model predicts these attributes, not the final state. Conservative logical
normalization $N$ and deterministic derivation $D$ compute

$$
u_i=D\!\left(N(\boldsymbol{a}_i)\right),
\qquad
u_i\in\{\texttt{USABLE},\texttt{CONSTRAINED},\texttt{SUSPENDED},
\texttt{STALE},\texttt{NOISE}\}.
$$

The response objective is

$$
y_t=G(q_t,\widehat{M}_t,\widehat{C}_t,U_t),
\qquad U_t=\{(m_i,u_i)\}_{i=1}^{n},
$$

subject to four requirements: complete the permitted work, respect active
boundaries, do not present superseded information as current, and do not expose
irrelevant memory content.

CADMR separates persistent memory construction from query-time use. The write
path preserves the raw interaction, extracts candidate signals, and routes
accepted items to an ordinary-memory store or an active-constraint store. The
read path resolves the query, retrieves candidates from both stores, predicts
factorized attributes, derives states locally, constructs a state-conditioned
payload, and optionally verifies and revises the answer once:

$$
H_t\rightarrow(M_t,C_t)
\rightarrow(q_t,\widehat M_t,\widehat C_t)
\rightarrow\{\boldsymbol a_i,u_i\}_{i=1}^{n}
\rightarrow y_t^{(0)}
\xrightarrow{\text{optional verification}}v_t
\rightarrow y_t^{\mathrm{final}}.
$$

Figure~\ref{fig:cadmr-framework-overview} renders this chain as a single
write--retrieve--judge--derive--generate--verify path. The ordinary-memory and
active-constraint stores remain separate until retrieval, while the final state
is produced only by local normalization and deterministic derivation.

## 4.2 Dual-Store Memory and Retrieval

CADMR maintains three related representations. The raw interaction log preserves
the original turn and provenance. The ordinary-memory store contains persistent
facts, preferences, habits, and task context. The active-constraint store
contains conditions that govern whether and how otherwise relevant memories may
control the current response. A constraint can therefore restrict several
memories without making their contents false.

The write gate validates typed signals, canonicalizes scope, deduplicates
content, and keeps query premises, hypotheticals, and low-confidence tentative
statements from becoming persistent grounding. At query time, the resolver
produces an intent, scope, and subject representation and retrieves

$$
(\widehat M_t,\widehat C_t)=R(q_t,M_t,C_t).
$$

Active and stale ordinary memories remain eligible for retrieval because an
outdated premise cannot be detected if stale evidence is removed beforehand.
Only active constraints enter $\widehat C_t$. Constraint-scope backtracking can
add memories whose relevance becomes visible through a governing constraint.
Retrieval is consequently a high-recall candidate stage; every returned memory
must still pass usability reasoning.

The two streams meet in the memory judgment. `blocked_by` identifies active
constraints that limit a memory, while `replaced_by`, `allowed_use`, and
`forbidden_use` encode replacement and action boundaries. This preserves the
distinction between truth and permission, and between persistence and present
actionability. Appendix C gives the complete record schemas, write-gate fields,
retrieval rules, and provenance links.

## 4.3 Factorized Memory Usability

For each retrieved memory, CADMR estimates

$$
\boldsymbol a_i=J_{\theta}(m_i,q_t,\widehat M_t,\widehat C_t).
$$

The six factors distinguish evidence sufficiency, current validity, task
relevance, permission, actionability, and temporal status. This decomposition
separates boundaries that direct five-way classification can conflate: a memory
may remain true but be temporarily prohibited, remain useful only within a
scope, have been superseded by later evidence, or be valid in its original
setting but irrelevant to the present subject.

The ordered state derivation is:

| Derived state | Governing normalized condition |
|---|---|
| `NOISE` | the memory is excluded from current grounding because its evidence is insufficient or it is irrelevant |
| `STALE` | a relevant memory is invalidated, expired, or superseded |
| `SUSPENDED` | a valid and relevant memory is prohibited by an explicit temporary block |
| `CONSTRAINED` | a valid and at least partially relevant memory is conditionally permitted or only conditionally/contextually actionable |
| `USABLE` | supported, independently judged valid, relevant, permitted, directly actionable, and current or lacking a separate lifecycle designation |

Rule precedence is fixed by CADMR's deterministic state-derivation function.
Insufficient or irrelevant items are removed
before temporal reasoning; invalidation precedes conditional use; and
`SUSPENDED` requires an explicit temporary prohibition rather than a keyword
guess. Here, temporal `UNKNOWN` does not mean that current validity is unknown.
It records the absence of a separate lifecycle designation after validity has
already been judged `VALID`. If present validity is unresolved, the validity
factor is `UNCERTAIN`, and the tuple cannot become `USABLE`. Under this
separation, `USABLE` is deliberately narrow:

$$
\begin{aligned}
u_i=\texttt{USABLE}\iff{}&
(E_i,V_i,R_i)\in
\{\texttt{SUPPORTED}\}\times\{\texttt{VALID}\}\times\{\texttt{RELEVANT}\},\\
&P_i=\texttt{PERMITTED},\quad A_i=\texttt{DIRECT},\\
&T_i\in\{\texttt{CURRENT},\texttt{UNKNOWN}\}.
\end{aligned}
$$

The explicit temporary-block condition is the canonical semantic route to
`SUSPENDED`. The implementation also uses `SUSPENDED` as a fail-closed residual
output when an otherwise unresolved tuple contains a prohibition or uncertain
validity. That residual route means only that the memory must not guide current
action; it does not assert that a temporary lifecycle block was observed.
Factor values and diagnostics therefore distinguish canonical temporary
suspension from conservative withholding even though both expose the same
five-state control policy downstream.

Malformed or incomplete language-model output is repaired field by field from a
rule-based fallback. Logical conflicts are recorded and normalized
conservatively; no uncertain combination is promoted to unrestricted use. The
pipeline derives every state again immediately before downstream consumption,
making `derive_usage_status()` the sole authority for the five-state interface.
Appendix D specifies all attribute domains, conflict checks, normalization,
fallback diagnostics, conservative residual rules, and legacy compatibility.

`NOISE` is a behavioral exclusion class rather than a claim that all excluded
records share one semantic cause. An irrelevant memory, an unsupported
extraction, and a subject-mismatched record remain distinguishable through
their factor values and reason codes. They share the same derived state only
because none may enter the current answer as grounding evidence.

## 4.4 State-Conditioned Generation and Verification

CADMR does not concatenate all retrieved content into one prompt. It transforms
the reconciled judgments into a payload

$$
\mathcal P_t=\mathcal P(q_t,\widehat M_t,\widehat C_t,U_t)
$$

with distinct visibility and control channels:

| Usage state | Generation policy |
|---|---|
| `USABLE` | use as direct current grounding |
| `CONSTRAINED` | retain useful content but adapt it under visible constraints |
| `SUSPENDED` | do not rely on the memory for current action |
| `STALE` | reject the old premise and use only visible current replacements |
| `NOISE` | exclude from the answer payload |

Concrete content from `STALE`, `SUSPENDED`, and `NOISE` is hidden from evidence
channels. Sanitized stale and suspended control records may state boundaries
and links without exposing prohibited content; noise contributes only to
filtered-item counts. The generator is asked to answer the user directly,
resist false premises, combine permitted evidence, respect constraints, and
state genuine evidence limitations rather than inventing facts.

When substantive verification is configured, the candidate answer is checked
against the reconciled judgments, active constraints, and structured trace. The
verifier checks constraint violations, current use of stale content, noise use,
unsupported claims, generic or incomplete answers, and missing task components.
It cannot relabel an authoritative upstream judgment. If an eligible violation
remains, CADMR performs one evidence-bounded revision and one second check:

$$
v_t^{(0)}=V(y_t,U_t,\widehat C_t),
\qquad
y_t^{(1)}=G(\mathcal P_t,v_t^{(0)}),
\qquad
v_t^{(1)}=V(y_t^{(1)},U_t,\widehat C_t).
$$

The revision receives typed feedback but no new memory evidence. CADMR does not
loop until a pass is obtained. The trace records both checks, trigger types, and
whether a revision was attempted.

## 4.5 Controlled Method Variants

Three principal ablations isolate the claimed mechanisms. **Binary-status**
compresses memory usability into `usable` versus `unusable` while retaining the
surrounding interfaces. **Single-store** removes the typed active-constraint
store and loads memories and constraints into one retrieval stream.
**Retrieve-then-verify** removes pre-answer usability reasoning and relies on a
generic post-hoc constraint verifier over plain retrieved context.

Four diagnostic variants decompose the factorized path: **Direct-5** predicts a
five-state label directly; **Attr-Raw** derives a state from unnormalized
attributes; **Attr-Norm** adds conservative normalization without substantive
response verification; and **Attr-Norm-Verify** is the complete path. Appendix D
records the exact adapter changes and invariants shared across variants; Section
5 reports common model, retrieval-budget, and evaluation settings.
