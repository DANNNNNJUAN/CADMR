# Appendix C. CADMR Data Model and Retrieval Details

Status: REVISION CANDIDATE - HUMAN REVIEW PENDING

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

Status: REVISION CANDIDATE - HUMAN REVIEW PENDING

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
   actionable, and current or temporally unknown.

A contradicted item becomes `STALE` only when invalidation or replacement is
also established; otherwise it becomes `NOISE`. Uncovered combinations use a
conservative fallback: a prohibition or uncertain validity yields
`SUSPENDED`, partial relevance yields `CONSTRAINED`, and other unresolved
combinations yield `NOISE`. This residual fallback cannot produce `USABLE`.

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

## Citation Requests

None. These appendices expand the proposed method and implementation contract;
they do not introduce literature-dependent performance claims.
