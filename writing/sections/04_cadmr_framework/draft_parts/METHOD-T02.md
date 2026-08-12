Task: METHOD-T02 - Framework overview
Status: COMPLETE
Task type: METHOD_DESCRIPTION
Claims used: Repository-grounded description of the CADMR processing path and
the interfaces between storage, retrieval, usability reasoning, generation,
and verification.
Evidence sources:
- writing/sections/04_cadmr_framework/draft_parts/METHOD-T01.md
- writing/sections/01_introduction/final.md
- writing/terminology.yaml
- cadmr/pipeline.py
- cadmr/schemas.py
- cadmr/stores.py
- cadmr/retrieval.py
- cadmr/usability_judge.py
- cadmr/usability_state.py
- cadmr/goal_reconstructor.py
- cadmr/answer_generator.py
- cadmr/verifier.py
Citation status: NOT_REQUIRED; this task describes the implemented framework
rather than making a comparative claim about prior work.
Open issues:
- The final figure layout and subsection placement remain subject to the
  Section 4 merge.
- Component-specific algorithms are reserved for METHOD-T03 through METHOD-T08.
Human approval: NOT_REQUIRED_FOR_TASK; Section 4 working-draft approval remains
PENDING.

## Draft

### Framework Overview

CADMR separates persistent memory construction from query-time memory use. On
the write path, each user interaction is first preserved in a raw interaction
log. A signal extractor identifies candidate memory-bearing content, and a
write gate routes accepted signals either to the ordinary-memory store or to
the active-constraint store. This separation gives stable facts, preferences,
and task context a representation distinct from requirements that bound what
the assistant may currently do. The raw log remains available as provenance,
while the two structured stores provide the objects consumed at inference
time.

On the read path, the current user input is resolved into a structured query
description containing its intent, scope, and subject. Retrieval then returns
candidate ordinary memories and active constraints. The retriever is designed
for candidate recall: it selects active or historically retained memories by
scope, retrieves applicable active constraints, and can backtrack from a
retrieved constraint to memories in the same scope. A retrieved item is not
thereby authorized for use. Authorization is established only by the
subsequent usability stage.

For every retrieved ordinary memory, the usability judge predicts the six
attributes introduced above: evidence support, current validity, relevance,
permission, actionability, and temporal status. CADMR validates and
conservatively normalizes each attribute tuple before applying the single
deterministic state-derivation function. The pipeline reconciles every
judgment against this local derivation before any downstream component receives
it. Thus, even when a language-model judge supplies the attributes, it cannot
directly choose or override the final usage state.

The query-time computation can be summarized as

$$
H_t \longrightarrow (M_t,C_t)
\longrightarrow (q_t,\widehat{M}_t,\widehat{C}_t)
\longrightarrow \{\boldsymbol{a}_i,u_i\}_{i=1}^{n}
\longrightarrow y_t
\longrightarrow v_t,
$$

where $H_t$ is the interaction history, $M_t$ and $C_t$ are the two persistent
stores, $\widehat{M}_t$ and $\widehat{C}_t$ are the retrieved candidates,
$\boldsymbol{a}_i$ and $u_i$ are the normalized attributes and derived state
for memory $m_i$, $y_t$ is the candidate response, and $v_t$ is the
verification result.

Before response generation, an optional goal-reconstruction component may
identify retained goal elements, changed elements, required plan components,
and forbidden actions. The answer generator then receives the query,
reconciled memory judgments, retrieved memories, and active constraints.
Directly usable content may ground the answer; constrained content is exposed
only with its applicable boundary; stale and suspended content may control what
must not be treated as current action guidance; and noise content is hidden
from the language-model answer payload. This interface turns the derived states
into an explicit action envelope rather than leaving memory selection implicit
inside free-form generation.

Finally, the verifier checks the candidate answer against the already
reconciled judgments, retrieved constraints, and reconstructed goal. It does
not repeat extraction, retrieval, or usability classification, and it cannot
replace the locally derived states. If it reports an eligible violation, the
core pipeline performs one bounded revision using the violation evidence and
then verifies the revised answer. The returned result retains the query,
retrieved objects, factorized judgments, state summary, generator output, and
verification trace, providing a structured account of how candidate memory was
translated into response behavior.

## Self-Review

- Scope: PASS; this task provides only the framework-level dataflow and module
  boundaries.
- Implementation fidelity: PASS; the description follows the current
  `CADMRPipeline.run()` path and does not attribute repeated-until-pass behavior
  to the core pipeline.
- Evidence grounding: PASS; all named representations and stages are present in
  the cited repository modules.
- Result restraint: PASS; no experimental result or unsupported superiority
  claim is introduced.
- Citation restraint: PASS; no external literature claim is introduced.
- Terminology: PASS; the text uses the controlled terms ordinary memory, active
  constraint, factorized usability reasoning, logical normalization,
  deterministic usage-state derivation, verification, and conditional
  revision.

## Next Recommended Task

METHOD-T03 - Ordinary-memory and active-constraint representation.

## CITATION REQUESTS - SEND TO CHATGPT

None.
