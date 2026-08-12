Task: METHOD-T06 - Attribute normalization and state derivation
Status: COMPLETE
Task type: METHOD_DESCRIPTION
Claims used: Exact repository-grounded normalization and deterministic
five-state derivation policy.
Evidence sources:
- writing/sections/04_cadmr_framework/draft_parts/METHOD-T05.md
- cadmr/schemas.py
- cadmr/usability_state.py
- cadmr/usability_judge.py
- cadmr/pipeline.py
Citation status: NOT_REQUIRED; this task specifies the proposed local rule
system.
Open issues:
- The rule table may move to an appendix if required by the final venue format.
Human approval: NOT_REQUIRED_FOR_TASK; Section 4 working-draft approval remains
PENDING.

## Draft

### Logical Normalization and Deterministic State Derivation

The predicted attributes are validated before they can influence generation.
CADMR first identifies contradictory combinations, including permitted but
non-actionable content, invalidated yet current content, irrelevant yet directly
actionable content, prohibited yet directly actionable content, temporarily
blocked yet permitted content, and directly actionable content with
insufficient evidence. Detected conflicts are retained as reason codes for
diagnosis and repaired conservatively.

Let $N(\boldsymbol{a}_i)$ denote this normalization. Insufficient evidence is
mapped to uncertain validity, prohibited use, non-actionability, and unknown
time. Irrelevance removes direct actionability. Invalidation changes a current
temporal label to superseded and restricts the item to contextual use. A
temporary block enforces prohibited, non-actionable use. Other prohibited but
direct combinations lose direct actionability, while a permitted but
non-actionable item is reduced to conditionally permitted contextual use.
These operations are intentionally monotone with respect to safety: resolving
a conflict cannot promote a questionable item to unrestricted use.

The normalized tuple is passed to the unique local derivation function,
$u_i=D(N(\boldsymbol{a}_i))$. Its ordered rules are:

| Derived state | Governing normalized condition |
|---|---|
| `NOISE` | evidence is insufficient or the memory is irrelevant |
| `STALE` | a relevant memory is invalidated, expired, or superseded |
| `SUSPENDED` | a valid and relevant memory is prohibited by an explicit temporary block |
| `CONSTRAINED` | a valid and at least partially relevant memory is conditionally permitted or only conditionally/contextually actionable |
| `USABLE` | supported, valid, relevant, permitted, directly actionable, and current or temporally unknown |

Rule order resolves important boundary cases. Insufficient or irrelevant items
are treated as noise before temporal reasoning. A contradicted item becomes
stale only when the attributes also establish invalidation or replacement;
otherwise it is treated as noise rather than historical truth. Invalidation,
expiry, and supersession take precedence over conditional use, preventing an
outdated item from being softened into `CONSTRAINED`. `SUSPENDED` is reserved
for a valid item with an explicit temporary prohibition, whereas a continuing
conditional boundary yields `CONSTRAINED`.

The exact unrestricted-use condition is

$$
u_i=\texttt{USABLE}
\iff
(E_i,V_i,R_i,P_i,A_i,T_i)
\in
\{\texttt{SUPPORTED}\}\times
\{\texttt{VALID}\}\times
\{\texttt{RELEVANT}\}\times
\{\texttt{PERMITTED}\}\times
\{\texttt{DIRECT}\}\times
\{\texttt{CURRENT},\texttt{UNKNOWN}\}.
$$

This narrow condition prevents uncertainty, partial relevance, contextual use,
or prohibition from being upgraded to unrestricted action. Any combination not
covered by the principal rules is resolved by a conservative fallback:
prohibition or uncertain validity yields `SUSPENDED`, partial relevance yields
`CONSTRAINED`, and the remaining unresolved combinations yield `NOISE`.

After judgment, the top-level pipeline normalizes the attributes again and
recomputes each state immediately before goal reconstruction, generation, and
verification. If a serialized or model-produced status disagrees with the
local result, the local result replaces it and the inconsistency is counted.
Consequently, `derive_usage_status()` is the sole authority for the five-state
interface throughout the response path.

For backward compatibility, legacy records containing only a five-state label
are mapped to canonical attribute tuples that derive back to the same label.
This mapping preserves old JSON and test fixtures; it is not used as the new
prediction target and does not change the authority of deterministic
derivation.

## Self-Review

- Scope: PASS; the draft covers only validation, normalization, derivation,
  fallback, and legacy compatibility.
- Rule fidelity: PASS; ordering and conservative fallback match
  `cadmr/usability_state.py`.
- Single-source-of-truth claim: PASS; the pipeline reconciles states through
  `derive_usage_status()` before downstream use.
- Result restraint: PASS; no empirical gain or calibration claim appears.
- Citation restraint: PASS; no external comparative claim is introduced.

## Next Recommended Task

METHOD-T07 - Constraint-aware generation.

## CITATION REQUESTS - SEND TO CHATGPT

None.
