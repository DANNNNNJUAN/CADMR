Task: METHOD-T04 - Candidate retrieval
Status: COMPLETE
Task type: METHOD_DESCRIPTION
Claims used: Repository-grounded description of scope-based candidate recall,
active-constraint retrieval, constraint-to-memory backtracking, and
deduplication.
Evidence sources:
- writing/sections/04_cadmr_framework/draft_parts/METHOD-T02.md
- writing/sections/04_cadmr_framework/draft_parts/METHOD-T03.md
- cadmr/pipeline.py
- cadmr/retrieval.py
- cadmr/scope.py
- cadmr/schemas.py
Citation status: NOT_REQUIRED; this task documents the implemented retrieval
stage.
Open issues:
- Learned or embedding-based ranking is outside the current core implementation
  and is not claimed here.
Human approval: NOT_REQUIRED_FOR_TASK; Section 4 working-draft approval remains
PENDING.

## Draft

### Candidate Retrieval

CADMR treats retrieval as a recall stage that constructs the set of items to be
judged, not as a decision that the returned items may be used. The query
resolver first produces a `QueryInfo` object containing the current query,
intent, canonicalized scope, and resolved subject. Given this representation,
the retriever independently gathers ordinary-memory and active-constraint
candidates:

$$
(\widehat{M}_t,\widehat{C}_t)
=R(q_t,M_t,C_t).
$$

For ordinary memory, the eligible pool contains records whose persistent
status is either active or stale. Keeping stale records in the candidate pool
is deliberate: excluding them during retrieval would prevent the usability
stage from detecting an outdated premise or explaining why newer evidence must
control the response. When the query has a nonempty scope, the default
retriever retains records with canonicalized scope overlap. When no usable
scope is available, it returns the eligible pool rather than silently
discarding potentially relevant evidence.

Constraint retrieval is stricter about lifecycle state. Only constraints whose
status is active enter the default candidate pool. The retriever first selects
active constraints that overlap the query scope. For a general-scope query with
no direct match, it conservatively retains high-priority hard constraints,
since omitting such a boundary may be more harmful than presenting it to the
subsequent judge. Expired, superseded, and confirmation-needed constraints do
not enter this active set.

The two retrieval streams interact through constraint-scope backtracking.
After active constraints are retrieved, CADMR merges their scopes and adds
active or stale ordinary memories that overlap those scopes. This operation
recovers a useful-but-limited memory even when its direct overlap with the
query is weak but an applicable constraint exposes the governing context. Both
memory and constraint outputs are then deduplicated by their stable
identifiers.

The core implementation also provides a broad-retrieval mode that returns all
eligible ordinary memories and all active constraints. This mode changes
candidate recall only; it does not bypass factorized usability judgment or
grant direct access to the answer generator. Under either mode, every returned
memory still receives an independent usability judgment. Retrieval therefore
optimizes coverage of potentially relevant evidence and boundaries, while the
following stages decide validity, relevance, permission, temporal status, and
actionability.

This separation is essential to the framework contract. A highly matching
memory may be stale, governed by a current constraint, associated with another
subject, or merely lexical noise. Conversely, a memory that appears only
through constraint backtracking may remain important for a limited action.
CADMR consequently interprets membership in $\widehat{M}_t$ as permission to
inspect, not permission to act.

## Self-Review

- Scope: PASS; only candidate retrieval and its interface to later judgment are
  described.
- Implementation fidelity: PASS; the draft reflects status filtering, scope
  overlap, broad mode, hard-constraint fallback, backtracking, and ID-based
  deduplication in `MemoryRetriever`.
- Claim restraint: PASS; no vector ranking, learned retrieval, or performance
  benefit is claimed.
- Citation restraint: PASS; no external comparative claim is introduced.

## Next Recommended Task

METHOD-T05 - Factorized usability judgment.

## CITATION REQUESTS - SEND TO CHATGPT

None.
