Task: METHOD-T03 - Memory and constraint representation
Status: COMPLETE
Task type: METHOD_DESCRIPTION
Claims used: Repository-grounded description of CADMR's raw-interaction,
ordinary-memory, and active-constraint representations and their query-time
linkage.
Evidence sources:
- writing/sections/04_cadmr_framework/draft_parts/METHOD-T01.md
- writing/sections/04_cadmr_framework/draft_parts/METHOD-T02.md
- writing/terminology.yaml
- cadmr/schemas.py
- cadmr/stores.py
- cadmr/extractor.py
- cadmr/write_gate.py
- cadmr/pipeline.py
- cadmr/retrieval.py
- cadmr/usability_judge.py
Citation status: NOT_REQUIRED; this task documents the proposed system's data
model and implemented write path.
Open issues:
- The final notation may be shortened when Section 4 is merged.
- Retrieval ranking and usability derivation are reserved for METHOD-T04 and
  METHOD-T05/METHOD-T06.
Human approval: NOT_REQUIRED_FOR_TASK; Section 4 working-draft approval remains
PENDING.

## Draft

### Ordinary Memory and Active Constraints

CADMR maintains three related but non-interchangeable representations. The raw
interaction log stores the original user turn with an interaction identifier,
timestamp, speaker, and text. It is append-only and provides provenance for
later structured records. The ordinary-memory store contains persistent facts,
preferences, habits, and task context. The active-constraint store contains
conditions that govern whether and how otherwise relevant information may
control the current response. Separating the latter two is important because a
constraint is not merely another fact to retrieve: it can change the permitted
use of several memories without making their contents false.

An ordinary memory is represented as

$$
m_i=(\mathrm{id}_i,x_i,s_i,\gamma_i,k_i,z_i,\rho_i,\mathcal{E}_i,
t_i^{c},t_i^{u}),
$$

where $x_i$ is the stored content, $s_i$ the subject, $\gamma_i$ a set of
scopes, $k_i$ a stability descriptor, $z_i$ the record status, $\rho_i$ a
confidence value, $\mathcal{E}_i$ the source-interaction identifiers, and
$t_i^{c},t_i^{u}$ the creation and update times. The persistent status allows
the store to retain both active and stale records. Retaining a stale record
preserves historical context, but does not authorize the record to serve as a
current fact; that distinction is enforced later by usability judgment.

An active constraint uses a parallel provenance structure but adds fields that
encode its control semantics:

$$
c_j=(\mathrm{id}_j,x_j,s_j,\gamma_j,p_j,r_j,\tau_j,z_j,o_j,\rho_j,
\mathcal{E}_j,t_j^{c},t_j^{u}).
$$

Here $p_j$ is priority, $r_j$ is constraint strength, $\tau_j$ is structured
valid-time information, $z_j$ distinguishes active, expired, superseded, and
confirmation-needed constraints, $o_j$ records the source, and $\rho_j$ is
confidence. These fields permit the read path to distinguish, for example, a
currently active hard boundary from a superseded condition. In particular,
temporary suspension is inferred only when structured time metadata indicates
a temporary window; it is not inferred from isolated words in the constraint
text.

The write path first extracts typed signals rather than writing the input text
directly into either store. Each signal records its type, content, subject,
scope, confidence, and evidence text. Validation removes empty or malformed
items, canonicalizes scopes, bounds confidence values, and deduplicates
identical typed content. The write gate then applies a type- and
confidence-sensitive routing decision. High-confidence ordinary-memory signals
are promoted to the ordinary store, whereas high-confidence active-constraint
signals are promoted to the constraint store. Query intent and hypothetical
content are not persisted as stable memory; premises embedded in questions are
reserved for verification; and low-confidence or uncertain signals are not
promoted to either persistent store. This prevents a current request,
counterfactual, or tentative intention from silently becoming long-term
grounding.

The two stores remain separate at rest but are joined during query-time
reasoning. Both record subject and scope, enabling the retriever to select
ordinary memories and active constraints for the same query context. Retrieved
constraints can also cause scope backtracking so that memories governed by
those constraints remain available for judgment. The usability stage then
records the relationship explicitly: a memory judgment lists the identifiers
of constraints in `blocked_by`, together with its allowed and forbidden uses.
Consequently, a constraint does not replace a memory or erase its provenance.
Instead, it changes the memory's action envelope for the current query, which
the deterministic state derivation exposes to generation as
`CONSTRAINED` or, when a structured temporary prohibition applies,
`SUSPENDED`.

This representation preserves two distinctions needed downstream. First,
truth and permission remain separate: a memory can be supported and valid even
when current conditions limit its use. Second, persistence and current
actionability remain separate: keeping an item in storage does not imply that
it may control the response. CADMR therefore defers the final usage decision
until the query, subject, scope, time, and active constraints are jointly
available.

## Self-Review

- Scope: PASS; the draft covers only representation, write routing, provenance,
  and cross-store linkage.
- Implementation fidelity: PASS; fields and status values match the current
  Pydantic schemas and JSON-backed stores.
- Safety of claims: PASS; the text does not claim that a short-term buffer is
  persistently implemented, only that low-confidence items are not promoted to
  the two persistent stores.
- Result restraint: PASS; no experimental result or performance claim appears.
- Citation restraint: PASS; no external comparative claim is introduced.
- Terminology: PASS; ordinary memory, active constraint, provenance, logical
  separation, and action envelope are used consistently with the controlled
  terminology and preceding tasks.

## Next Recommended Task

METHOD-T04 - Candidate retrieval.

## CITATION REQUESTS - SEND TO CHATGPT

None.
