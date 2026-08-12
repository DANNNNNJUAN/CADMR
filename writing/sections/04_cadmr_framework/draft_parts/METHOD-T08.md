Task: METHOD-T08 - Verification and revision
Status: COMPLETE
Task type: METHOD_DESCRIPTION
Claims used: Repository-grounded description of optional answer verification,
violation cleanup, eligible revision triggers, and one bounded revision.
Evidence sources:
- writing/sections/04_cadmr_framework/draft_parts/METHOD-T07.md
- cadmr/verifier.py
- cadmr/pipeline.py
- cadmr/answer_generator.py
Citation status: NOT_REQUIRED; this task documents the implemented verification
path.
Open issues:
- The base `AnswerVerifier` is a no-op; substantive verification requires the
  LLM verifier or another configured implementation.
Human approval: NOT_REQUIRED_FOR_TASK; Section 4 working-draft approval remains
PENDING.

## Draft

### Verification and Bounded Revision

When substantive response verification is configured, CADMR checks the
candidate answer against the reconciled memory judgments, retrieved active
constraints, optional goal plan, and structured pipeline trace. Verification
is downstream consistency checking: it does not repeat extraction or retrieval,
reclassify memories, or override the attributes and states established by the
local derivation function.

The verifier evaluates whether the answer uses a constrained memory as
unconditional advice, treats stale content as current, incorporates noise,
violates an active constraint, omits a required goal component, introduces an
unsupported claim, remains generic despite available case details, or fails to
compose multiple required memories. Its structured output contains a pass
decision, typed violations with short evidence and related identifiers,
missing components, and a revision flag.

CADMR does not trust the verifier's raw status interpretation blindly.
Reported violations are normalized to a fixed type set and checked against the
authoritative judgment map. For example, a verifier cannot relabel a supplied
`USABLE` memory as stale or noise, and language that explicitly rejects an old
premise is not retained as a stale-memory-use violation. After this cleanup,
the pipeline recomputes pass and revision status from the remaining violations
and missing components rather than accepting an inconsistent raw flag.

Let $V$ denote the configured verifier. The first check is

$$
v_t^{(0)}=V(y_t,U_t,\widehat{C}_t,g_t),
$$

where $g_t$ is the optional goal plan. If the cleaned result contains an
eligible violation, CADMR constructs a bounded revision context containing the
prior answer, typed violation evidence, the verifier reason, and short patterns
that should not be repeated. The generator then receives the same
state-filtered evidence channels plus this sanitized feedback:

$$
y_t^{(1)}=G_{\phi}(\mathcal{P}_t,v_t^{(0)}),
\qquad
v_t^{(1)}=V(y_t^{(1)},U_t,\widehat{C}_t,g_t).
$$

Eligible triggers include stale-memory use, constraint violation, noise use,
missing goal content, unsupported claims, vague answers, incomplete
composition, missing specific details, and other verifier failures. Revision
feedback is length-bounded and cannot add new memory evidence. The generator is
again instructed to use direct and limited evidence according to their
original state-conditioned channels.

The core pipeline performs at most one such revision. It returns the revised
answer and second verification result together with the first result, revision
trigger types, and an explicit `revision_attempted` marker. It does not loop
until the verifier passes. This bounded design preserves a clear trace and
prevents verification from becoming an unbounded answer-generation controller.

Verification is configurable. The default base verifier returns a no-op pass,
so claims about substantive post-generation checking apply only when the LLM
verifier or another nontrivial verifier is installed. Under either
configuration, the final structured output preserves the judgments,
diagnostics, answer, and verification record for downstream inspection.

## Self-Review

- Scope: PASS; this task covers verification and conditional revision only.
- Implementation fidelity: PASS; violation cleanup, trigger types, feedback
  sanitization, second verification, and the one-revision bound match the core
  pipeline.
- Configuration fidelity: PASS; the no-op default is disclosed explicitly.
- Authority boundary: PASS; the verifier is not described as a second
  usability judge.
- Result restraint: PASS; no empirical reduction in violations is claimed.
- Citation restraint: PASS; no external comparative claim is introduced.

## Next Recommended Task

METHOD-T09 - Method variants and ablation mapping.

## CITATION REQUESTS - SEND TO CHATGPT

None.
