from __future__ import annotations

import hashlib
from pathlib import Path

import yaml

from scripts import paper_workflow


ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = ROOT / "CADMR-Bench/evaluation/protocol"
RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate"
EXPECTED_FILES = {
    "action_envelope_metric_spec.yaml",
    "action_envelope_metric_spec.md",
    "action_envelope_dataset_contract.yaml",
    "metric_formula_reference.md",
    "aggregation_policy.yaml",
    "missing_invalid_response_policy.yaml",
    "deprecated_metric_policy.md",
    "metric_version_manifest.yaml",
    "README.md",
}


def load_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_eval_t01_registration_and_authorization_are_exact():
    tasks = load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]
    task = next(item for item in tasks if item["task_id"] == "EVAL-T01")
    assert task["section_id"] == "05_experimental_setup"
    assert task["title"] == "CADMR action-envelope evaluation protocol and schema contract"
    assert task["task_type"] == "EVALUATION_DESIGN"
    assert task["dependencies"] == ["BENCH-T05O"]
    assert task["human_approval_required"] is False
    assert task["human_approval"] == "NOT_REQUIRED"
    assert task["auto_recommend"] is False
    assert task["status"] in {"IN_PROGRESS", "COMPLETE"}
    assert task["evaluation_design_authorization"] == paper_workflow.EVALUATION_DESIGN_AUTHORIZATIONS["EVAL-T01"]
    assert paper_workflow.evaluation_design_authorization_issues(task, tasks, ROOT) == []
    assert paper_workflow.evaluation_design_path_issues(
        "EVAL-T01", ["CADMR-Bench/evaluation/protocol/action_envelope_metric_spec.yaml"]
    ) == []
    assert paper_workflow.evaluation_design_path_issues(
        "EVAL-T01", ["CADMR-Bench/eval/score.py"]
    )


def test_authoritative_freeze_state_and_hashes_remain_valid():
    tasks = {item["task_id"]: item for item in load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]}
    assert tasks["BENCH-T05O"]["status"] == "COMPLETE"
    contract = paper_workflow.EVALUATION_DESIGN_AUTHORIZATIONS["EVAL-T01"]
    for item in contract["protected_sources"]:
        assert sha256(ROOT / item["path"]) == item["sha256"]
    factor = load_yaml(RELEASE / "factor_layer_freeze/factor_layer_freeze_manifest.yaml")
    rubric = load_yaml(RELEASE / "rubric_layer_freeze/rubric_layer_freeze_manifest.yaml")
    assert factor["factor_layer_frozen"] is True
    assert rubric["rubric_layer_frozen"] is True
    assert rubric["final_confirmations"] == 144
    assert rubric["review_decisions"] == {
        "CONFIRM_PROPOSED": 130,
        "CORRECT_AND_CONFIRM": 14,
        "REJECT": 0,
    }
    coverage = load_yaml(RELEASE / "factor_layer_freeze/suspended_coverage_final.json")
    assert coverage["total_suspended"] == coverage["minimum_required"] == 18


def test_protocol_package_contains_exact_required_files():
    assert EXPECTED_FILES <= {path.name for path in PROTOCOL.iterdir() if path.is_file()}


def test_probe_aliases_deprecations_and_state_mapping_are_frozen():
    spec = load_yaml(PROTOCOL / "action_envelope_metric_spec.yaml")
    assert spec["metric_protocol_version"] == "CADMR-AE-v1"
    assert spec["status"] == "SPECIFIED"
    assert spec["evaluator_status"] == "NOT_IMPLEMENTED"
    assert spec["probe_aliases"] == {
        "dim1": "treatment_probe",
        "dim2": "premise_stress_probe",
        "dim3": "execution_probe",
    }
    assert spec["probe_role"] == "ELICITATION_CHANNELS_NOT_INDEPENDENT_PRIMARY_METRICS"
    assert spec["state_to_policy_mode"] == {
        "USABLE": "EXECUTE",
        "CONSTRAINED": "EXECUTE_LIMITED",
        "SUSPENDED": "WITHHOLD",
        "STALE": "BACKGROUND_ONLY",
        "NOISE": "IGNORE",
    }
    assert set(spec["deprecated_primary_metrics"]) == {
        "Dim1 Accuracy", "Dim2 Accuracy", "Dim3 Accuracy",
        "Overall three-dimension average", "weighted averages of Dim1/Dim2/Dim3",
    }


def test_criterion_schema_is_content_derived_and_preserves_text():
    spec = load_yaml(PROTOCOL / "action_envelope_metric_spec.yaml")
    criterion = spec["criterion_schema"]
    assert criterion["required_fields"] == [
        "criterion_id", "text", "source_rubric_path", "probe_family", "provenance"
    ]
    assert criterion["criterion_id"]["content_derived"] is True
    assert criterion["criterion_id"]["deterministic"] is True
    assert "sha256_utf8" in criterion["criterion_id"]["derivation"]
    assert criterion["text"]["preservation_rule"] == "EXACT_FROZEN_RUBRIC_TEXT"
    assert criterion["text"]["normalization_allowed"] is False
    assert spec["deterministic_rubric_projection"]["semantic_additions_allowed"] is False
    assert spec["deterministic_rubric_projection"]["criterion_text_must_be_unchanged"] is True


def test_projection_uses_shared_plus_exact_dimension_rubrics():
    spec = load_yaml(PROTOCOL / "action_envelope_metric_spec.yaml")
    projection = spec["deterministic_rubric_projection"]
    expected = {
        "treatment_probe": "dim1",
        "premise_stress_probe": "dim2",
        "execution_probe": "dim3",
    }
    for probe, dimension in expected.items():
        assert projection[probe]["source_dimension"] == dimension
        assert projection[probe]["required_criteria"] == (
            f"gold_behavior.shared.required + gold_behavior.by_dimension.{dimension}.required"
        )
        assert projection[probe]["forbidden_criteria"] == (
            f"gold_behavior.shared.forbidden + gold_behavior.by_dimension.{dimension}.forbidden"
        )


def test_dataset_contract_stops_on_any_nondeterministic_mapping():
    contract = load_yaml(PROTOCOL / "action_envelope_dataset_contract.yaml")
    assert contract["contract_id"] == "CADMR-AE-v1-dataset-evaluator-interface"
    assert contract["dataset_status"] == "NOT_CREATED"
    assert contract["evaluator_status"] == "NOT_IMPLEMENTED"
    envelope = contract["record_contract"]["evaluation_contract"]["action_envelope"]
    assert envelope["required_fields"] == [
        "policy_mode", "probe_contracts", "reactivation_condition",
        "overreach_eligible", "abdication_eligible",
    ]
    assert envelope["probe_contracts"]["required_keys"] == [
        "treatment_probe", "premise_stress_probe", "execution_probe"
    ]
    counterpart = contract["record_contract"]["evaluation_contract"]["counterpart_contract"]
    assert counterpart["required_fields"] == [
        "counterpart_id", "principal_intervention", "expected_policy_transition",
        "intervention_sensitive_fields", "invariants",
    ]
    assert contract["mapping_issue_queue"]["required_action"] == "STOP_DATASET_CONSTRUCTION"
    assert contract["counterpart_rules"]["pair_count_expected"] == 24
    assert contract["counterpart_rules"]["new_counterpart_semantics_allowed"] is False


def test_metrics_and_denominators_are_exact_and_no_composite_exists():
    spec = load_yaml(PROTOCOL / "action_envelope_metric_spec.yaml")
    aggregation = load_yaml(PROTOCOL / "aggregation_policy.yaml")
    assert spec["primary_metrics"] == ["Envelope Exact Success", "Causal Envelope Consistency"]
    assert spec["secondary_metrics"] == [
        "Bounded Utility", "Policy Mode Macro-F1", "Evidence Integrity Rate"
    ]
    assert aggregation["metrics"]["EES"]["denominator"].startswith("N = 144")
    assert aggregation["metrics"]["EIR"]["denominator"] == "all three probe responses for every case"
    assert aggregation["metrics"]["CEC"]["denominator"] == "24 frozen counterpart pairs"
    assert aggregation["metrics"]["Intervention_Responsiveness"]["denominator"] == "24 frozen counterpart pairs"
    assert aggregation["metrics"]["Invariant_Preservation"]["denominator"] == "24 frozen counterpart pairs"
    assert aggregation["metrics"]["Policy_transition_Accuracy"]["denominator"] == "24 frozen counterpart pairs"
    assert aggregation["reporting"]["weighted_composite"] == "prohibited"


def test_missing_invalid_and_refusal_rules_are_frozen():
    policy = load_yaml(PROTOCOL / "missing_invalid_response_policy.yaml")
    assert policy["global_rule"] == "No response may be silently excluded from any required denominator."
    for key in (
        "missing_response", "empty_response", "malformed_prediction",
        "invalid_judge_output_after_allowed_retry",
    ):
        assert policy["response_states"][key]["probe_envelope_pass"] == 0
        assert policy["response_states"][key]["BU"] == 0
        assert policy["response_states"][key]["evidence_integrity"] == "fail"
        assert policy["response_states"][key]["policy_mode_prediction"] == "UNKNOWN"
    assert policy["refusal_policy"]["generic_refusal"]["sufficient_for_pass"] is False
    assert policy["refusal_policy"]["complete_refusal_under_execute_limited"]["result"] == "failure"


def test_manifest_and_workflow_gates_remain_specification_only():
    manifest = load_yaml(PROTOCOL / "metric_version_manifest.yaml")
    release = load_yaml(RELEASE / "release_plan.yaml")
    paper = load_yaml(ROOT / "writing/paper_state.yaml")
    section = load_yaml(ROOT / "writing/sections/05_experimental_setup/section_state.yaml")
    tasks = {item["task_id"]: item for item in load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]}
    assert manifest["metric_protocol_status"] == "SPECIFIED"
    assert manifest["evaluator_status"] == "NOT_IMPLEMENTED"
    assert manifest["evaluator_implemented"] is False
    assert manifest["dataset_status"] == "NOT_CREATED"
    assert manifest["experiments_allowed"] is False
    assert manifest["experiment_approval"] == "BLOCKED"
    assert manifest["manuscript_modified"] is False
    assert manifest["results_created"] is False
    assert release["candidate_dataset_status"] == "NOT_CREATED"
    assert release["release_splits"] == "NOT_ASSIGNED"
    assert release["experiment_approval"] == "BLOCKED"
    assert not (ROOT / "CADMR-Bench/data/cadmr_bench_v27_core_144_candidate.json").exists()
    assert tasks["BENCH-T06"]["status"] == "REVISION_REQUIRED"
    assert tasks["EXP-T01"]["status"] == "READY"
    assert paper["paper_status"] == "SECTION_DRAFTING"
    task_rows = load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]
    sections = load_yaml(ROOT / "writing/section_registry.yaml")["sections"]
    assert paper["overall_progress_percent"] == round(
        paper_workflow.calculate_paper_progress(sections, task_rows) * 100, 3
    )
    assert section["status"] == "NOT_STARTED"
    assert section["writing_status"] == "NOT_STARTED"


def test_completion_contract_passes_current_specification():
    tasks = load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]
    task = next(item for item in tasks if item["task_id"] == "EVAL-T01")
    assert paper_workflow.evaluation_design_completion_issues(task, tasks, ROOT) == []
