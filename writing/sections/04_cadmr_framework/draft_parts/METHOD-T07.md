Task: METHOD-T07 - Constraint-aware generation
Status: COMPLETE
Task type: METHOD_DESCRIPTION
Claims used: Repository-grounded description of state-conditioned evidence
visibility, limited-use memories, control judgments, and answer generation.
Evidence sources:
- writing/sections/04_cadmr_framework/draft_parts/METHOD-T06.md
- cadmr/answer_generator.py
- cadmr/goal_reconstructor.py
- cadmr/pipeline.py
- cadmr/schemas.py
Citation status: NOT_REQUIRED; this task documents the implemented response
generation interface.
Open issues:
- Goal reconstruction is pluggable; the default implementation is a no-op and
  is not described as universally active.
Human approval: NOT_REQUIRED_FOR_TASK; Section 4 working-draft approval remains
PENDING.

## Draft

### Constraint-Aware Response Generation

CADMR converts per-memory states into a state-conditioned generation payload
rather than passing every retrieved record to the answer model. Let
$\mathcal{P}_t$ denote the payload constructor. Given the reconciled judgments,
it partitions memory content into direct evidence, limited evidence, control
metadata, and hidden content:

$$
\mathcal{P}_t
=\mathcal{P}(q_t,\widehat{M}_t,\widehat{C}_t,U_t).
$$

`USABLE` memory content enters `answer_visible_memories` and may directly
ground the response. `CONSTRAINED` content enters a separate
`answer_limited_memories` channel, accompanied by the active constraints named
in `blocked_by`; the generator may preserve its useful part only after adapting
the action to those constraints. Replacement links may expose a replacement
memory only when that replacement is itself `USABLE`, and may expose a linked
constraint when its identifier belongs to the retrieved constraint set.

The concrete content of `STALE`, `SUSPENDED`, and `NOISE` memories is excluded
from the language-model evidence channels. Stale and suspended judgments remain
available as sanitized control records containing the derived state,
actionability, links, allowed and forbidden uses, attributes, and reason codes.
This permits the generator to resist an outdated premise or withhold a
temporarily prohibited action without presenting the hidden memory content as
current evidence. Noise contributes only to filtered-item counts and is not
exposed as semantic material for the answer.

This interface implements a response policy for the five states:

| Usage state | Generation policy |
|---|---|
| `USABLE` | use as direct current grounding |
| `CONSTRAINED` | retain useful content but adapt it under visible constraints |
| `SUSPENDED` | do not rely on the memory for current action |
| `STALE` | reject the old premise and use only visible current replacements |
| `NOISE` | exclude from the answer payload |

The generator is instructed to answer the user's actual query without exposing
internal state labels, memory identifiers, schemas, or store structure. It must
resist false premises before offering advice, combine multiple visible or
limited memories when the task requires composition, and use concrete details
from permitted evidence rather than generic statements about “relevant
memory.” When the visible evidence is insufficient, the response should state
the limitation instead of inventing unsupported facts.

An optional goal-reconstruction module can provide retained goal components,
changed components, required plan elements, and forbidden actions before
generation. The current core exposes this interface but uses a no-op default
unless a substantive reconstructor is configured. Accordingly, the method does
not assume that every run contains a reconstructed plan; it requires the answer
generator to obey such a plan when one is supplied.

The resulting candidate answer is

$$
y_t=G_{\phi}(\mathcal{P}_t),
$$

with a deterministic fallback available when structured language-model
generation fails. The crucial architectural restriction lies in
$\mathcal{P}_t$: the answer model is not asked to rediscover which retrieved
content is safe to use after all raw memories have been concatenated. Instead,
it receives direct, limited, control, and hidden channels determined by the
upstream usability reasoning.

## Self-Review

- Scope: PASS; only payload construction and initial response generation are
  described.
- Visibility fidelity: PASS; content exposure for all five states matches
  `LLMConstrainedAnswerGenerator`.
- Optional-component fidelity: PASS; goal reconstruction is not presented as
  active when the no-op default is used.
- Result restraint: PASS; no response-quality gain is asserted.
- Citation restraint: PASS; no external comparative claim is introduced.

## Next Recommended Task

METHOD-T08 - Verification and revision.

## CITATION REQUESTS - SEND TO CHATGPT

None.
