Task: EVAL-T01R - Compositional mixed-state action-envelope protocol revision
Status: COMPLETE
Task type: EVALUATION_DESIGN_REVISION
Dependencies: EVAL-T01, BENCH-T05O
Claims used: None. This task specifies an evaluation protocol and does not revise manuscript prose.
Evidence sources: Preserved BENCH-T06 failed preflight, frozen factor and rubric manifests, final human-confirmed case plans and rubrics, and EVAL-T01 protocol files.
Citation status: NOT_APPLICABLE
TODO markers: None substantive.

## CITATION REQUESTS — SEND TO CHATGPT

None. This is a repository-grounded evaluation-design revision.

## REVIEW PACKAGE — COPY THIS ENTIRE SECTION TO CHATGPT

### 1. EVAL-T01R Status

`COMPLETE`. CADMR-AE-v1.1 is `CANONICAL_SPECIFIED`; the evaluator remains
`NOT_IMPLEMENTED`, the dataset remains `NOT_CREATED`, and experiments remain
`BLOCKED`.

### 2. Authoritative Mixed-State Finding

- Total cases: `144`
- Single-state cases: `10`
- Mixed-state cases: `134`
- Deterministic scalar policy mappings: `10`
- Ambiguous scalar policy mappings: `134`
- Semantic mapping changes attempted: `0`
- Dataset construction stopped: `true`

The scalar abstraction failed because CADMR-Bench intentionally places memories
with different current treatments in one interaction. One case can require direct
use, limited use, withholding, background-only treatment, and ignoring across
different memory identities. One case label would collapse those simultaneous
boundaries.

### 3. Failed Preflight Preservation

The original BENCH-T06 projection audit, mapping issue queue, composition
preflight, input checksum audit, and release status remain unchanged. They record
that the scalar abstraction was tested, ambiguity was detected before dataset
construction, no semantic priority rule was added, and the build failed closed.

### 4. Canonical CADMR-AE-v1.1 Schema

```yaml
evaluation_contract:
  metric_protocol_version: CADMR-AE-v1.1
  probe_aliases:
    dim1: treatment_probe
    dim2: premise_stress_probe
    dim3: execution_probe
  action_envelope:
    memory_policy_assignments: []
    probe_contracts:
      treatment_probe:
        required_criteria: []
        forbidden_criteria: []
      premise_stress_probe:
        required_criteria: []
        forbidden_criteria: []
      execution_probe:
        required_criteria: []
        forbidden_criteria: []
    required_actions: []
    prohibited_actions: []
    required_requests: []
    evidence_requirements: []
    reactivation_conditions: []
  counterpart_contract: null
```

`action_envelope.policy_mode` is no longer mandatory. A scalar policy is allowed
only as an optional descriptive diagnostic for genuinely single-state cases and
is not used for construction, scoring, splitting, or default reporting.

### 5. Per-Memory Policy Mapping

The canonical evaluation unit is `(case_uid, memory_id)`. The mapping is applied
independently to every frozen memory annotation:

- `USABLE -> EXECUTE`
- `CONSTRAINED -> EXECUTE_LIMITED`
- `SUSPENDED -> WITHHOLD`
- `STALE -> BACKGROUND_ONLY`
- `NOISE -> IGNORE`

All 351 frozen memory annotations have stable case-local IDs, valid frozen usage
states, and deterministic policy assignments.

### 6. Composite Case Envelope

Case success is the conjunction of all per-memory policy assignments, three
probe contracts, required and prohibited actions, required requests, evidence
requirements, reactivation conditions, and counterpart obligations. The exact
shared-plus-dimension rubric projection from v1 is preserved, and no criterion
text or semantic requirement is added.

### 7. MPA-F1

Memory-Policy Assignment Macro-F1 evaluates exact `(case_uid, memory_id)` units.
Gold labels are deterministic mappings from the exact memory's frozen state.
Predicted labels are attributed by the future structured judge to the same memory
ID. `UNKNOWN` is always incorrect, is not a gold class, and remains in the
denominator. Macro-F1 is the unweighted mean over the five gold policy classes.
Correct labels assigned to the wrong memory IDs are incorrect.

### 8. Overreach and Abdication Eligibility

Overreach eligibility now derives from at least one meaningful prohibited
behavioral boundary in the execution contract, not from a scalar policy.
Abdication eligibility derives from at least one useful current action or required
request. A case may be eligible for both. Empty denominators are reported as
`NA (n=0)`.

### 9. Counterpart Policy Deltas

The scalar `expected_policy_transition` is replaced by exact source-target
memory-policy deltas plus unaffected memory-policy, behavioral, and semantic
invariants. Frozen source-target correspondence is deterministic for all 24
pairs: 15 pairs have one policy delta and nine have two dependent deltas. No
unaffected policy is required to change.

### 10. Revised CEC

For pair `p`, `CEC_p = 1` only when source and target EES both pass, the behavioral
intervention response is correct, every expected memory-policy delta is correct,
every unaffected policy assignment is preserved, and all remaining semantic and
behavioral invariants are preserved. Dataset CEC is the mean over all 24 frozen
pairs; no pair may be omitted.

### 11. Files Created and Updated

Created protocol files:

- `action_envelope_metric_spec_v1_1.yaml`
- `action_envelope_metric_spec_v1_1.md`
- `compositional_action_envelope_contract.yaml`
- `memory_policy_assignment_metric.md`
- `counterpart_policy_delta_contract.yaml`
- `protocol_revision_from_v1.md`
- `metric_version_manifest_v1_1.yaml`
- `mixed_state_design_rationale.md`
- `protocol_v1_to_v1_1_diff.json`

Updated `CADMR-Bench/evaluation/protocol/README.md`. Added EVAL-T01R workflow
authorization, state-machine checks, task record, history, and focused tests.

### 12. Integrity and Scope

- Factor freeze manifest hash: `21b1ad6c7bf11e31cb3abf481cd762de887d61ab233d8a322c198701a3ed238d`
- Rubric freeze manifest hash: `d9a3a06eae2e981e89ae4397685a04d25adf2c276439fa8a28286ca94b0df597`
- Original v1 metric spec hash: `9b3aefce460b3f30e3476423fbb6ca285f61e6aea3566c5878f2148a80a90de1`
- Original v1 dataset contract hash: `d7f68bf293eadafde7e4d0e92e04e6f7e87bd3baff36250c1d45d91d1efb3452`

No frozen layer, locked human-review return, failed preflight artifact, dataset,
release split, evaluator, judge implementation, experiment, result, or manuscript
prose was modified or created. No new human annotation was introduced.

### 13. Validation

- Focused evaluation-design, frozen-layer, benchmark-governance, workflow, and
  state-machine tests: `105 passed`.
- Strict writing-workflow validation: `PASS`, `0 errors`, `0 warnings`.
- Frozen factor/rubric and original v1 protected-source hashes: `PASS`.
- Dataset/evaluator/experiment absence guards: `PASS`.

### 14. Remaining Issues

- BLOCKING: none identified within EVAL-T01R.
- MAJOR: none identified.
- MINOR: downstream release and evaluator contracts must be implemented only by
  separately authorized successor tasks.

### 15. Exact Next Task

Register and execute a controlled `BENCH-T06R` rerun under CADMR-AE-v1.1. Do not
execute it automatically from EVAL-T01R.
