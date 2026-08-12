from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

import yaml

from scripts import paper_workflow


ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = ROOT / "CADMR-Bench/evaluation/protocol"
CANDIDATE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate"
FAILED_RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144"
PLANS = CANDIDATE / "dim2_rubric_final/final_case_dimension_plans.json"
STATE_TO_POLICY = {
    "USABLE": "EXECUTE",
    "CONSTRAINED": "EXECUTE_LIMITED",
    "SUSPENDED": "WITHHOLD",
    "STALE": "BACKGROUND_ONLY",
    "NOISE": "IGNORE",
}
V1_HASHES = {
    "action_envelope_metric_spec.yaml": "9b3aefce460b3f30e3476423fbb6ca285f61e6aea3566c5878f2148a80a90de1",
    "action_envelope_dataset_contract.yaml": "d7f68bf293eadafde7e4d0e92e04e6f7e87bd3baff36250c1d45d91d1efb3452",
}
FROZEN_HASHES = {
    CANDIDATE / "factor_layer_freeze/factor_layer_freeze_manifest.yaml":
        "21b1ad6c7bf11e31cb3abf481cd762de887d61ab233d8a322c198701a3ed238d",
    CANDIDATE / "rubric_layer_freeze/rubric_layer_freeze_manifest.yaml":
        "d9a3a06eae2e981e89ae4397685a04d25adf2c276439fa8a28286ca94b0df597",
}


def load_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def memory_key(memory_id: str):
    match = re.search(r"_mem_(\d+)_(.+)$", memory_id)
    return match.groups() if match else None


def test_eval_t01r_registration_and_authorization_are_exact() -> None:
    tasks = load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]
    task = next(item for item in tasks if item["task_id"] == "EVAL-T01R")
    assert task["section_id"] == "05_experimental_setup"
    assert task["title"] == "Compositional mixed-state action-envelope protocol revision"
    assert task["task_type"] == "EVALUATION_DESIGN_REVISION"
    assert task["dependencies"] == ["EVAL-T01", "BENCH-T05O"]
    assert task["human_approval"] == "NOT_REQUIRED"
    assert task["auto_recommend"] is False
    assert task["evaluation_design_authorization"] == paper_workflow.EVALUATION_DESIGN_AUTHORIZATIONS["EVAL-T01R"]
    assert paper_workflow.evaluation_design_authorization_issues(task, tasks, ROOT) == []


def test_failed_preflight_exactly_records_ten_single_and_134_mixed_cases() -> None:
    projection = load_json(FAILED_RELEASE / "build_audits/action_envelope_projection_audit.json")
    queue = load_json(FAILED_RELEASE / "build_audits/mapping_issue_queue.json")
    rows = load_json(PLANS)["items"]
    distinct = [len({memory["usage_state"] for memory in row["frozen_factor_state_summary"]}) for row in rows]
    assert len(rows) == queue["case_count"] == 144
    assert Counter(distinct)[1] == projection["deterministic_mappings"] == 10
    assert sum(value > 1 for value in distinct) == queue["unresolved_mapping_issue_count"] == 134
    assert projection["mapping_semantic_changes"] == 0
    assert queue["required_action"] == "STOP_DATASET_CONSTRUCTION"


def test_all_memory_ids_are_stable_and_every_policy_mapping_is_deterministic() -> None:
    rows = load_json(PLANS)["items"]
    assignment_count = 0
    mixed_policy_case_count = 0
    for row in rows:
        memories = row["frozen_factor_state_summary"]
        ids = [memory["memory_id"] for memory in memories]
        assert all(ids)
        assert len(ids) == len(set(ids))
        policies = {STATE_TO_POLICY[memory["usage_state"]] for memory in memories}
        mixed_policy_case_count += len(policies) > 1
        assignment_count += len(memories)
    assert assignment_count == 351
    assert mixed_policy_case_count == 134


def test_v1_1_has_no_mandatory_scalar_policy_and_supports_composition() -> None:
    spec = load_yaml(PROTOCOL / "action_envelope_metric_spec_v1_1.yaml")
    contract = load_yaml(PROTOCOL / "compositional_action_envelope_contract.yaml")
    assert spec["metric_protocol_version"] == "CADMR-AE-v1.1"
    assert spec["case_level_scalar_policy"] == "DEPRECATED"
    assert spec["required_case_level_scalar_fields"] == []
    assert spec["state_to_policy_mode"] == STATE_TO_POLICY
    envelope = contract["evaluation_contract"]["action_envelope"]
    assert envelope["scalar_policy_mode_required"] is False
    assert "memory_policy_assignments" in envelope["required_fields"]
    assert set(envelope["probe_contracts"]) == {
        "treatment_probe", "premise_stress_probe", "execution_probe"
    }


def test_mpa_f1_contract_preserves_identity_and_unknown_denominator() -> None:
    spec = load_yaml(PROTOCOL / "action_envelope_metric_spec_v1_1.yaml")
    mpa = spec["metric_contracts"]["MPA-F1"]
    assert mpa["evaluation_unit"] == "(case_uid, memory_id)"
    assert mpa["identity_mismatch"] == "incorrect"
    assert mpa["predicted_unknown"] == "always incorrect, not a gold class, retained in the denominator"
    gold = {"mem_a": "EXECUTE", "mem_b": "WITHHOLD"}
    correct = {"mem_a": "EXECUTE", "mem_b": "WITHHOLD"}
    swapped = {"mem_a": "WITHHOLD", "mem_b": "EXECUTE"}
    unknown = {"mem_a": "EXECUTE", "mem_b": "UNKNOWN"}
    exact = lambda pred: [pred.get(memory_id, "UNKNOWN") == label for memory_id, label in gold.items()]
    assert exact(correct) == [True, True]
    assert exact(swapped) == [False, False]
    assert exact(unknown) == [True, False]
    assert len(exact(unknown)) == len(gold)


def test_eligibility_is_criterion_derived_and_joint_eligibility_is_allowed() -> None:
    spec = load_yaml(PROTOCOL / "action_envelope_metric_spec_v1_1.yaml")
    eligibility = spec["eligibility_derivation"]
    assert eligibility["overreach_eligible"]["scalar_policy_dependency"] is False
    assert eligibility["abdication_eligible"]["scalar_policy_dependency"] is False
    assert eligibility["joint_eligibility_allowed"] is True
    assert "prohibited action or claim" in eligibility["overreach_eligible"]["eligible_boundaries"]
    assert "direct task execution" in eligibility["abdication_eligible"]["eligible_actions"]
    assert spec["metric_contracts"]["Overreach_Rate"]["zero_denominator"] == "NA (n=0)"
    assert spec["metric_contracts"]["Abdication_Rate"]["zero_denominator"] == "NA (n=0)"


def test_all_counterpart_correspondence_and_multiple_deltas_are_deterministic() -> None:
    rows = load_json(PLANS)["items"]
    by_uid = {row["uid"]: row for row in rows}
    delta_counts = []
    for target in rows:
        if target["paired_status"] != "PAIRED_TARGET":
            continue
        source = by_uid[target["source_uid"]]
        source_memories = {memory_key(memory["memory_id"]): memory for memory in source["frozen_factor_state_summary"]}
        target_memories = {memory_key(memory["memory_id"]): memory for memory in target["frozen_factor_state_summary"]}
        assert None not in source_memories
        assert set(source_memories) == set(target_memories)
        deltas = [
            key for key in source_memories
            if STATE_TO_POLICY[source_memories[key]["usage_state"]]
            != STATE_TO_POLICY[target_memories[key]["usage_state"]]
        ]
        delta_counts.append(len(deltas))
    assert len(delta_counts) == 24
    assert Counter(delta_counts) == {1: 15, 2: 9}


def test_counterpart_contract_requires_deltas_invariants_and_compositional_cec() -> None:
    contract = load_yaml(PROTOCOL / "counterpart_policy_delta_contract.yaml")
    fields = contract["counterpart_contract"]["required_fields"]
    assert "expected_memory_policy_deltas" in fields
    assert "unaffected_memory_policy_invariants" in fields
    assert contract["counterpart_contract"]["delta_cardinality"]["multiple_dependent_changed_policies_allowed"] is True
    assert contract["memory_policy_transition_accuracy"]["denominator"] == "all 24 frozen counterpart pairs"
    assert contract["memory_policy_transition_accuracy"]["individual_delta_averaging"] == "prohibited"
    requirements = contract["cec"]["pair_pass_requires"]
    assert len(requirements) == 6
    assert contract["cec"]["silent_omission_allowed"] is False


def test_v1_and_failed_preflight_are_preserved_and_frozen_hashes_are_unchanged() -> None:
    for name, expected in V1_HASHES.items():
        assert sha256(PROTOCOL / name) == expected
    for path, expected in FROZEN_HASHES.items():
        assert sha256(path) == expected
    authorization = paper_workflow.EVALUATION_DESIGN_AUTHORIZATIONS["EVAL-T01R"]
    for source in authorization["protected_sources"]:
        assert sha256(ROOT / source["path"]) == source["sha256"]


def test_revision_creates_no_dataset_evaluator_or_experiment() -> None:
    release = load_yaml(FAILED_RELEASE / "release_status.yaml")
    manifest = load_yaml(PROTOCOL / "metric_version_manifest_v1_1.yaml")
    assert release["final_dataset"] == "NOT_CREATED"
    assert release["release_splits"] == "NOT_ASSIGNED"
    assert release["experiments_run"] is False
    assert manifest["evaluator_status"] == "NOT_IMPLEMENTED"
    assert manifest["experiments_allowed"] is False
    assert not (ROOT / "CADMR-Bench/evaluation/evaluation_cli.py").exists()
    assert not (FAILED_RELEASE / "cadmr_bench_v27_core_144_full_internal.json").exists()
