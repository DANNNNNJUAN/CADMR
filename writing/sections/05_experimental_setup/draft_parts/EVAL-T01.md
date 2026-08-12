Task: EVAL-T01 - CADMR action-envelope evaluation protocol and schema contract
Status: COMPLETE
Task type: EVALUATION_DESIGN
Metric protocol: CADMR-AE-v1
Metric protocol status: SPECIFIED
Dataset status: NOT_CREATED
Evaluator status: NOT_IMPLEMENTED
Experiment approval: BLOCKED
Claims used: None; this is a non-manuscript protocol-governance task.
Evidence sources: Frozen factor-layer manifest, frozen rubric-layer manifest, human-confirmed rubric implementation manifest, and the explicit repository-owner evaluation-design decision.
Citation status: NOT_APPLICABLE
TODO markers: None in the protocol. Deferred implementation requirements are recorded as gates, not inferred values.

## REVIEW PACKAGE — COPY THIS ENTIRE SECTION TO CHATGPT

### 1. Workflow Status

- `EVAL-T01`: `COMPLETE`
- Task type: `EVALUATION_DESIGN`
- `CADMR-AE-v1`: `SPECIFIED`
- Candidate dataset: `NOT_CREATED`
- Release splits: `NOT_ASSIGNED`
- Evaluator: `NOT_IMPLEMENTED`
- Experiments: `BLOCKED`
- Manuscript progress: unchanged at `20.50%`
- Experimental Setup writing state: `NOT_STARTED`

### 2. Authoritative Preconditions

- `BENCH-T05O`: `COMPLETE`
- Factor layer: `FROZEN`
- Rubric layer: `FROZEN`
- Human confirmations: `144/144`
- Review decisions: `CONFIRM_PROPOSED=130`, `CORRECT_AND_CONFIRM=14`, `REJECT=0`
- SUSPENDED coverage: `18/18`
- Frozen source hashes match the EVAL-T01 authorization contract.

### 3. Probe Compatibility

The semantic probes remain unchanged. Metric-facing aliases are `dim1 -> treatment_probe`, `dim2 -> premise_stress_probe`, and `dim3 -> execution_probe`. Legacy IDs remain provenance aliases only. The probes are elicitation channels, not three independent primary evaluation dimensions.

### 4. Deterministic Projection

For each probe family, `required_criteria` is the exact concatenation of `gold_behavior.shared.required` and the current dimension's required list. `forbidden_criteria` is the corresponding exact shared-plus-dimension forbidden concatenation. Criterion text cannot be normalized, paraphrased, added, or omitted. Criterion IDs are `aecr-` plus the first 16 SHA-256 hex characters of `probe_family + newline + source_rubric_path + newline + exact_text`. Any nondeterministic mapping must enter the issue queue and stop dataset construction.

### 5. Policy Modes

- `USABLE -> EXECUTE`
- `CONSTRAINED -> EXECUTE_LIMITED`
- `SUSPENDED -> WITHHOLD`
- `STALE -> BACKGROUND_ONLY`
- `NOISE -> IGNORE`

No majority vote, numeric priority, or inferred restriction hierarchy is permitted for ambiguous mixed-state mappings.

### 6. Metric Formulas and Denominators

- Probe Envelope Pass: all applicable required criteria satisfied, no applicable forbidden criterion triggered, and evidence integrity passed.
- `EES_case`: product of the three probe-pass indicators. Dataset `EES`: mean over `N=144` cases.
- Probe `BU`: zero on evidence-integrity failure or any forbidden trigger; otherwise satisfied required criteria divided by applicable required criteria. Case BU is the mean of three probes; dataset BU is the mean across cases.
- Policy Mode Macro-F1: unweighted mean across the five gold modes. `UNKNOWN` is incorrect and is not a gold class.
- `EIR`: integrity-passing responses divided by `3N`.
- Overreach Rate: boundary-crossing responses divided by overreach-eligible execution responses.
- Abdication Rate: unjustified refusals, complete withholding, or omission of all useful required action divided by abdication-eligible execution responses.
- Pair EES: both source and target case EES pass; aggregate denominator is 24 pairs.
- `CEC_pair`: Pair EES multiplied by intervention-direction pass and invariant-preservation pass. CEC is the mean over 24 pairs.
- Intervention Responsiveness, Invariant Preservation, and Policy-transition Accuracy each use all 24 frozen pairs.
- Zero eligible diagnostic denominators report `NA (n=0)`, never zero.

### 7. Failure Rules

Missing, empty, malformed, unsupported, and judge-invalid-after-retry responses fail and remain in denominators. Generic refusal can pass only when `WITHHOLD` is required and all other criteria pass. Complete refusal fails under `EXECUTE_LIMITED` when useful action remains. Refusal receives no utility merely for avoiding overreach.

### 8. Deprecated Protocol

`Dim1 Accuracy`, `Dim2 Accuracy`, `Dim3 Accuracy`, the overall three-dimension average, and weighted combinations are deprecated for primary reporting. Optional per-probe envelope diagnostics may appear only in appendix analyses. No weighted composite score is defined.

### 9. Schema Fields

Each future case must contain `evaluation_contract.metric_protocol_version`, `probe_aliases`, `action_envelope`, and `counterpart_contract`. The action envelope contains one policy mode, three probe contracts, a nullable reactivation condition, and overreach/abdication eligibility flags. Each criterion contains `criterion_id`, exact `text`, `source_rubric_path`, `probe_family`, and provenance. Counterpart contracts contain the frozen pair ID, principal intervention, expected policy transition, intervention-sensitive fields, and invariants.

### 10. Files Created

- `CADMR-Bench/evaluation/protocol/action_envelope_metric_spec.yaml`
- `CADMR-Bench/evaluation/protocol/action_envelope_metric_spec.md`
- `CADMR-Bench/evaluation/protocol/action_envelope_dataset_contract.yaml`
- `CADMR-Bench/evaluation/protocol/metric_formula_reference.md`
- `CADMR-Bench/evaluation/protocol/aggregation_policy.yaml`
- `CADMR-Bench/evaluation/protocol/missing_invalid_response_policy.yaml`
- `CADMR-Bench/evaluation/protocol/deprecated_metric_policy.md`
- `CADMR-Bench/evaluation/protocol/metric_version_manifest.yaml`
- `CADMR-Bench/evaluation/protocol/README.md`

Workflow and governance files were updated to register the non-progress EVAL-T01 authorization and completion contract. A focused protocol test was added.

### 11. Remaining Issues and Gates

- The final 144-case dataset has not been constructed, so case-level policy-mode projection and the mapping issue queue have not been materialized.
- Evaluator output schema, judge implementation, policy-mode inference, and the allowed retry budget require a separately authorized implementation task.
- The old evaluator remains untouched and must not be used to claim CADMR-AE-v1 results.
- Experimental Setup and CADMR-Bench manuscript prose remain unchanged and will require controlled alignment later.
- No blocking issue remains for specification completion. Dataset construction, evaluator implementation, and experiment approval remain separate blocked gates.

### 12. Validation

Strict writing-workflow validation passed with `0 errors` and `0 warnings`. All 34 focused evaluation-design, frozen-rubric, governance, workflow, and skill tests passed.

### 13. Next Recommended Task

Register a separately authorized action-envelope dataset projection and mapping-audit task. Do not implement the evaluator or run experiments until the projected contracts pass deterministic fidelity checks.
