# Proposed Replacement for Appendix E.5

Status: REVISION CANDIDATE - HUMAN REVIEW PENDING

## E.5 Repeat Judgment and Adjudication

Strong language-model judges can provide scalable judgments for open-ended
responses and have shown substantial agreement with human preferences in
controlled and crowdsourced settings. They are not treated here as an
infallible reference: prior work documents position, verbosity,
self-enhancement, and reasoning biases [@llm_as_judge_mtbench]. Structured
criteria and form-based judgments can improve correspondence with human ratings
[@g_eval], while evaluator prompting, explanation requirements, and output
format can materially change that correspondence [@closer_llm_evaluation].

CADMR-AE therefore uses a repeated, auditable process. Initial and repeat
judgments receive the same condition-blinded evidence, criterion contract, and
structured output schema. Agreement is computed at criterion, evidence, policy,
and counterpart-component level. Disagreements are routed to adjudication
rather than resolved by choosing the more favorable score. The deterministic
scorer consumes only shape-valid consensus or adjudicated records.

Every evaluated condition uses the same policy-judgment interface. Method
identity, gold usage-state labels, and model-internal traces are hidden from the
shared judge. This prevents a structured-memory method from receiving a
privileged policy score while a baseline is inferred from answer style alone.
Internal traces may be reported separately for diagnosis, but they cannot
override the shared judged policy assignment.

The protocol consequently uses the LLM judge as a controlled semantic assessor,
not as the metric implementation. Criterion satisfaction, evidence aliases,
duplicate penalties, policy identities, and final metric aggregation remain
subject to deterministic validation.

