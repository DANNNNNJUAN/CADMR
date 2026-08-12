Task: METHOD-T09 - Method variants and ablation mapping
Status: COMPLETE
Task type: ABLATION_ANALYSIS
Claims used: Repository-grounded definitions of the controlled method variants;
no numerical result or interpretation is included.
Evidence sources:
- writing/sections/04_cadmr_framework/draft_parts/METHOD-T02.md
- writing/sections/04_cadmr_framework/draft_parts/METHOD-T05.md
- writing/sections/04_cadmr_framework/draft_parts/METHOD-T08.md
- CADMR-Bench/eval/run_cadrm_ablation_eval.py
- cadmr/pipeline.py
Citation status: NOT_REQUIRED; these are internal controlled variants of the
proposed method.
Open issues:
- Numerical ablation results and their interpretation belong exclusively in the
  experiments section.
Human approval: NOT_REQUIRED_FOR_TASK; Section 4 working-draft approval remains
PENDING.

## Draft

### Method Variants

We define controlled variants that remove one representational or reasoning
component while retaining the surrounding evaluation interface. They are
implemented in a benchmark-side adapter and do not modify the CADMR core.

The three principal component ablations are:

- **Binary-status.** The five-state usability decision is replaced by an
  independent binary judge that outputs only `usable` or `unusable`. It does
  not receive or produce the five CADMR state labels, constraint links, or
  allowed/forbidden-use fields. Binary-positive memories are passed as
  `USABLE`; binary-negative memories are withheld as `NOISE`. Retrieval,
  response generation, and configured response verification otherwise retain
  the CADMR interfaces. This isolates the contribution of fine-grained memory
  policies beyond a use/do-not-use split.

- **Single-store.** Ordinary memories and active constraints are loaded into
  one ordinary-memory store. Constraint text receives a synthetic memory
  identifier, while the active-constraint retrieval channel is empty. The
  remaining usability, generation, and verification components operate without
  separately typed constraint objects. This isolates the effect of preserving
  constraint identity and control fields rather than representing every item
  as undifferentiated memory text.

- **Retrieve-then-verify.** The pre-answer usability stage emits no structured
  memory judgments. A plain retrieval-augmented generator answers from the
  retrieved memories and visible active constraints, after which a generic
  verifier checks only final-answer constraint violations and related surface
  failures. The verifier is explicitly prohibited from classifying memories as
  usable, constrained, suspended, stale, or noise. This variant tests whether
  post-hoc checking can substitute for pre-generation usability reasoning.

The implementation also exposes four variants that decompose the factorized
reasoning path itself. **Direct-5** asks a language model to choose one of the
five states directly. **Attr-Raw** predicts the six attributes and derives a
state without conflict normalization. **Attr-Norm** adds conservative
normalization and deterministic derivation but uses a no-op response verifier.
**Attr-Norm-Verify** is the complete factorized path with normalization,
deterministic derivation, configured verification, and bounded revision. These
variants distinguish the effects of factorization, normalization, and
post-generation checking without changing the benchmark schema.

All variants retain the same output-row shape so that the evaluator can consume
their answers and structured traces uniformly. Method definitions are fixed
here; experimental settings, scores, and negative findings are reported later.

## Self-Review

- Scope: PASS; variants are defined without reporting results.
- Implementation fidelity: PASS; each definition matches the task-local
  ablation pipeline and its actual component substitutions.
- Fairness wording: PASS; the text says which components are retained or
  removed and does not imply that all variants expose identical internal
  evidence.
- Result restraint: PASS; no numerical or directional performance claim is
  included.
- Citation restraint: PASS; no external comparative claim is introduced.

## Next Recommended Task

METHOD-T10 - Merge framework section.

## CITATION REQUESTS - SEND TO CHATGPT

None.
