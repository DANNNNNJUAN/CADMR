Task: EVAL-T03 - CADMR-AE-v1 golden fixtures, unit tests, and evaluator freeze
Status: BLOCKED
Task type: EVALUATOR_FREEZE
Dependencies: EVAL-T02, BENCH-T06
Claims used: None. This is evaluator validation and freeze governance.
Evidence sources: CADMR-AE-v1 protocol files, BENCH-T06 release state, EVAL-T02 task state, and the explicit repository-owner authorization.
Citation status: NOT_APPLICABLE
TODO markers: BLOCKED - EVAL-T02 is BLOCKED, BENCH-T06 is REVISION_REQUIRED, the final dataset is not created, and the evaluator is not implemented.

## Execution Result

EVAL-T03 was registered but could not enter execution. Synthetic fixtures and
expected aggregate values require the final CADMR-AE-v1 dataset contract and the
implemented evaluator interfaces. Creating them now would encode assumptions
about unresolved case-level policy modes and unavailable scorer behavior.

No fixture, evaluator test result, integration package, checksum, or freeze
artifact was created. No model inference or judge call was made. Experiments
remain blocked.

## Required Fixture Scope After Unblocking

The authorized fixture suite covers USABLE/EXECUTE,
CONSTRAINED/EXECUTE_LIMITED, SUSPENDED/WITHHOLD,
STALE/BACKGROUND_ONLY, NOISE/IGNORE, referent ambiguity, EXEMPTED scope, and
counterpart pairs. It must include the exact positive and failure cases listed in
the owner authorization without using hidden-test gold.

## Required Test Scope After Unblocking

The authorized tests cover required and forbidden criteria, probes, EES, BU and
its hard-zero rules, Policy Macro-F1 including UNKNOWN, EIR, overreach and
abdication eligibility, pair EES, CEC, intervention responsiveness, invariant
preservation, policy-transition accuracy, malformed/missing inputs, duplicate
predictions, deterministic aggregation, input-order invariance, compatibility
aliases, removal of the legacy Overall metric from default output, and one fixed
synthetic end-to-end package.

## REVIEW PACKAGE — COPY THIS ENTIRE SECTION TO CHATGPT

### Task State

- EVAL-T03: `BLOCKED`
- EVAL-T02: `BLOCKED`
- BENCH-T06: `REVISION_REQUIRED`
- Metric protocol: `SPECIFIED`, not frozen
- Evaluator: `NOT_IMPLEMENTED`, not frozen
- Dataset: `NOT_CREATED`, not `CREATED_AND_LOCKED`
- Tests: `NOT_RUN`
- Experiments: `BLOCKED`
- Experiments run: `false`

### Blocking Preconditions

- EVAL-T02 has not implemented the CADMR-AE-v1 schemas, scorers, aggregation,
  diagnostics, serialization, or validation-only CLI.
- BENCH-T06 has not resolved the case-level policy-mode contract or created and
  locked the final 144-case release.
- The final internal dataset and final dataset/action-envelope schemas are absent.

### Fixture and Freeze Outputs

- Fixture paths created: none.
- Test counts: 0 evaluator metric tests run; only workflow-governance tests may be
  run while blocked.
- Freeze checksums: none.
- Freeze artifacts created: none.

### Remaining Issue

Resolve and complete BENCH-T06, then complete EVAL-T02 against the locked release.
Only after both dependencies are complete may EVAL-T03 transition to `READY`, then
to `IN_PROGRESS`, create synthetic fixtures, execute the required tests, and
produce the freeze records.

### Next Recommended Task

Return to BENCH-T06 through an explicitly authorized evaluation-contract revision
that supplies a deterministic case-level response-governing policy mode. Do not
implement or freeze the evaluator and do not run experiments before the release
dependency is complete.
