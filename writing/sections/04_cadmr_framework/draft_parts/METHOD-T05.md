Task: METHOD-T05 - Factorized usability judgment
Status: COMPLETE
Task type: METHOD_DESCRIPTION
Claims used: Repository-grounded definition of the six usability attributes,
attribute-only LLM judgment, field-level fallback, and diagnostics.
Evidence sources:
- writing/sections/04_cadmr_framework/draft_parts/METHOD-T01.md
- writing/sections/04_cadmr_framework/draft_parts/METHOD-T04.md
- cadmr/schemas.py
- cadmr/usability_judge.py
- cadmr/usability_state.py
- cadmr/pipeline.py
Citation status: NOT_REQUIRED; this task documents the proposed inference
mechanism.
Open issues:
- Attribute-level empirical calibration belongs in the evaluation section and
  is not asserted here.
Human approval: NOT_REQUIRED_FOR_TASK; Section 4 working-draft approval remains
PENDING.

## Draft

### Factorized Usability Judgment

For each retrieved memory $m_i$, CADMR estimates a structured usability tuple
conditioned on the current query, the other retrieved memories, and active
constraints:

$$
\boldsymbol{a}_i
=J_{\theta}(m_i,q_t,\widehat{M}_t,\widehat{C}_t)
=(E_i,V_i,R_i,P_i,A_i,T_i).
$$

The six factors answer distinct questions. Evidence support $E_i$ records
whether the item is supported, insufficiently supported, or contradicted.
Validity $V_i$ distinguishes currently valid, invalidated, and uncertain
content. Relevance $R_i$ measures whether the memory bears on the current query
fully, partially, or not at all. Permission $P_i$ represents unrestricted,
conditional, or prohibited use under active constraints. Actionability $A_i$
distinguishes direct action, conditional action, contextual use, and
non-actionability. Temporal status $T_i$ records whether the item is current,
temporarily blocked, expired, superseded, or temporally unresolved.

Factorization prevents several semantically different cases from being hidden
inside one free-form class decision. A memory may be supported, valid, and
relevant while conditionally permitted; it may be relevant but superseded; or
it may be true in another subject or scope yet irrelevant to the present
query. The attributes preserve these differences before they are compressed
into the downstream five-state interface.

The language-model judge receives the structured query, candidate ordinary
memories, and active constraints. Its output is required to contain the six
attributes for each candidate, together with auditable fields such as
`blocked_by`, `replaced_by`, `allowed_use`, `forbidden_use`, and a concise
reason. The prompt explicitly withholds authority over the final
`usage_status`: the model compares evidence and constraints, but local code
performs the class assignment. In particular, `blocked_by` is restricted to
retrieved active-constraint identifiers, preventing a generated reference from
creating an unseen constraint.

CADMR processes memories in bounded batches and constructs a rule-based
judgment for every candidate before calling the language model. This
rule-derived judgment serves as a safe fallback, not as an additional vote.
If a model call fails or omits a candidate, the corresponding fallback record
is retained. If the model returns only some valid attributes, CADMR accepts
those fields and fills each missing or invalid field from the fallback tuple.
Malformed identifiers and out-of-enumeration values are discarded rather than
silently entering the state rules.

The judge records diagnostic information without interrupting the rest of the
batch: failed calls, missing judgments, attribute parse failures, field-level
fallbacks, logical conflicts, derived-state counts, and disagreement between a
legacy model-reported status and the locally derived status. Older mocks and
persisted outputs that contain only a five-state label remain readable through
an explicit compatibility mapping, but the current inference prompt no longer
asks the language model to choose that label.

The output of this stage is therefore not an unrestricted classification. It
is a set of typed, inspectable premises for the deterministic procedure that
follows:

$$
\{\boldsymbol{a}_i,\mathrm{blocked\_by}_i,
\mathrm{replaced\_by}_i,\mathrm{use\_rules}_i\}_{i=1}^{n}.
$$

Logical validation, conservative repair, and five-state derivation are applied
locally as described next.

## Self-Review

- Scope: PASS; this task defines attribute prediction and parsing but does not
  duplicate state-derivation rules.
- Implementation fidelity: PASS; batching, per-field fallback, identifier
  filtering, legacy compatibility, and diagnostics match `LLMUsabilityJudge`.
- Authority boundary: PASS; the draft states that the language model cannot
  determine the final usage state.
- Result restraint: PASS; no attribute accuracy or performance claim appears.
- Citation restraint: PASS; no external comparative claim is introduced.

## Next Recommended Task

METHOD-T06 - Attribute normalization and state derivation.

## CITATION REQUESTS - SEND TO CHATGPT

None.
