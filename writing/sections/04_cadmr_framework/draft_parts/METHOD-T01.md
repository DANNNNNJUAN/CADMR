Task: METHOD-T01 - Problem definition
Status: COMPLETE
Task type: PROBLEM_STATEMENT
Claims used: Repository-grounded definition of current memory usability and its
connection to response behavior.
Evidence sources:
- writing/sections/01_introduction/final.md
- writing/sections/03_cadmr_bench/final.md
- writing/terminology.yaml
- cadmr/schemas.py
- cadmr/usability_state.py
- cadmr/pipeline.py
Citation status: NOT_REQUIRED; this task defines the proposed framework rather
than making a comparative claim about prior work.
Open issues:
- The notation and paragraph placement remain subject to the Section 4 merge.
- Implementation details are reserved for METHOD-T02 through METHOD-T08.
Human approval: NOT_REQUIRED_FOR_TASK; Section 4 working-draft approval remains
PENDING.

## Draft

### Problem Formulation

At interaction time $t$, a memory-augmented assistant receives a user query
$q_t$, a set of retrieved ordinary-memory candidates
$\widehat{M}_t=\{m_1,\ldots,m_n\}$, and a set of retrieved active constraints
$\widehat{C}_t$. Retrieval establishes that an item may be useful to inspect;
it does not establish that the item is authorized to control the current
response. The method problem is therefore to determine, for every retrieved
memory, how it may be used under the current query, subject, goal, time, and
constraints, and then to make the generated response obey those decisions.

CADMR represents the usability assessment for memory $m_i$ as a factor tuple

$$
\boldsymbol{a}_i=(E_i,V_i,R_i,P_i,A_i,T_i),
$$

where $E_i$ denotes evidence support, $V_i$ current validity, $R_i$ relevance
to the query, $P_i$ permission under active constraints, $A_i$ actionability,
and $T_i$ temporal status. These factors separate questions that a direct
status prediction can conflate. For example, a memory can remain supported,
valid, and relevant while a temporary condition prohibits acting on it; a
different memory may concern the query but have been superseded; and a nearby
item may be supported in its own context yet irrelevant to the current subject.

The final usage state is a derived decision rather than a free-form model
label. Let $N$ denote conservative logical normalization of an attribute tuple
and $D$ the deterministic state-derivation function. CADMR computes

$$
u_i = D\!\left(N(\boldsymbol{a}_i)\right),
\qquad
u_i\in\{\texttt{USABLE},\texttt{CONSTRAINED},\texttt{SUSPENDED},
\texttt{STALE},\texttt{NOISE}\}.
$$

Normalization resolves contradictory combinations without upgrading an
uncertain or prohibited memory to unrestricted use. State derivation then
provides a stable interface to downstream generation: usable memories may
guide the response directly; constrained memories may guide only the allowed
portion; suspended memories are withheld from current action; stale memories
remain historical background; and noise is excluded.

Given the derived assignments
$U_t=\{(m_i,u_i)\}_{i=1}^{n}$, the response objective is to produce

$$
y_t = G(q_t,\widehat{M}_t,\widehat{C}_t,U_t)
$$

such that the answer completes the currently permitted work, respects every
active boundary, does not present superseded information as current, and does
not expose irrelevant memory content. This makes CADMR a
judgment-to-action framework: success requires both a defensible per-memory
usability decision and a final response consistent with the resulting action
boundary. Candidate retrieval, factor prediction, deterministic derivation,
generation, and verification are described in the following subsections.

## Self-Review

- Scope: PASS; only the method problem and formal input/output contract are
  defined.
- Evidence grounding: PASS; terminology and equations reflect current schemas,
  the unique local derivation function, and the approved Introduction framing.
- Result restraint: PASS; no experimental number or superiority claim appears.
- Citation restraint: PASS; no external literature claim is introduced.
- Terminology: PASS; CADMR remains an unexpanded proper name, and ordinary
  memories, active constraints, usability attributes, and usage states match
  the controlled terminology registry.

## Next Recommended Task

METHOD-T02 - Framework overview.

## CITATION REQUESTS - SEND TO CHATGPT

None.
