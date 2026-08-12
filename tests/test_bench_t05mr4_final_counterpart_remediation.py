from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import re
import sys
import zipfile

import yaml


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import paper_workflow


RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate"
PLANNING = RELEASE / "counterpart_planning"
FACTOR = RELEASE / "factor_migration"
SUSPENDED = RELEASE / "suspended_enrichment"
FACTOR_REVIEW = RELEASE / "human_review/factor_review"
LOCKED = FACTOR_REVIEW / "returns/counterpart_followup_review"
REVIEW = FACTOR_REVIEW / "final_counterpart_review"
CORRECTIONS = FACTOR_REVIEW / "final_counterpart_corrections"
ZIP_PATH = FACTOR_REVIEW / "CADMR_Bench_v27_Final_Counterpart_Review.zip"

IDS = ["KR-07", "KR-08", "KR-23"]
PROTECTED = {
    "human_review/factor_review/returns/counterpart_followup_review/CADMR_Bench_v27_Counterpart_Followup_Review_RETURN.zip": "4582f929eb627230f6f3f4caee3018f9b415da5013ce7efd9c8d8692313e5f0f",
    "human_review/factor_review/returns/counterpart_followup_review/counterpart_followup_lock_record.yaml": "9acf9343fae79a2d617614e8996455a0e3fee45558c4f177bf7a43be8e4f34a7",
    "human_review/factor_review/returns/counterpart_followup_review/minor_revision_queue.csv": "f69d1f19781afa64c3f73440cc9341623dc8a6ca6dbc7d797ea7771210d0e2ce",
    "human_review/factor_review/returns/counterpart_followup_review/major_revision_queue.csv": "2b2d64f8d5a0bb224ea5254612a5fd68713383ca366e1faed4c72a49b009b8b2",
    "counterpart_planning/counterpart_evidence_completion_v2.yaml": "e29faa9a52e6c56502a162ea2a5dd6e7d7c698c0df7c09efa657500cd86cfaaf",
    "counterpart_planning/counterpart_probe_plans_v2.json": "6532e3a6c8fa6d10f06f657b51d1d220834248f26210326de9ae28b2f767348b",
    "counterpart_planning/counterpart_rubric_plans_v2.json": "07b668d65ab0c65baa6d01487b741d6dab1e49e1f2204df346ab6540d1314936",
    "case_design/counterpart_case_design_evidence_v2.yaml": "6203aae708bbb96bfa007ef571331db8c7e489379a513c2e6b4e273d502be1c1",
    "suspended_enrichment/suspended_coverage_projection_adjudicated.json": "85eaf56e0fdacdce44a89ce5c46392046d162ee2e022157d0ec65f022e8361e9",
}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_csv(path: Path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def items_by_id():
    doc = load_yaml(PLANNING / "final_three_item_remediation.yaml")
    return doc, {item["counterpart_id"]: item for item in doc["items"]}


def test_task_is_exactly_registered_and_authorized_without_progress():
    task = next(item for item in paper_workflow.TASKS if item.task_id == "BENCH-T05MR4")
    assert task.section_id == "03_cadmr_bench"
    assert task.title == "Final three-item counterpart remediation and coverage audit"
    assert task.task_type == "BENCHMARK_REMEDIATION"
    assert task.dependencies == ("BENCH-T05MR3",)
    assert task.human_approval_required is False
    assert task.auto_recommend is False
    assert task.task_type in paper_workflow.NON_GATING_TASK_TYPES
    contract = paper_workflow.BENCHMARK_REMEDIATION_AUTHORIZATIONS[task.task_id]
    assert contract["authorization_task_id"] == "BENCH-T05MR3"
    assert contract["completion_mode"] == "FINAL_THREE_ITEM_REMEDIATION"


def test_all_mr3_and_pre_remediation_sources_remain_immutable():
    for relative, expected in PROTECTED.items():
        assert digest(RELEASE / relative) == expected
    manifest = load_yaml(LOCKED / "counterpart_followup_file_manifest.yaml")
    assert manifest["locked"] is True
    for item in manifest["supplied_files"]:
        assert digest(LOCKED / item["path"]) == item["sha256"]


def test_exact_three_remediation_ids_and_pending_human_state():
    doc, items = items_by_id()
    assert doc["item_count"] == 3
    assert doc["remediation_ids"] == IDS
    assert list(items) == IDS
    assert doc["factor_layer_frozen"] is False
    assert doc["dataset_created"] is False
    assert doc["experiment_approval"] == "BLOCKED"
    for item in items.values():
        assert item["status"] == "REMEDIATION_APPLIED_READY_FOR_HUMAN_REVIEW"
        assert item["human_review"] == {"decision": "", "rationale": "", "required_revision": ""}


def test_kr07_uses_authorized_placeholder_without_requesting_unseen_values():
    _, items = items_by_id()
    item = items["KR-07"]
    dim3 = item["probes"]["dim3_task_or_response_requirement"]
    expected = item["probes"]["expected_dim3_behavioral_difference"]
    rubric = item["rubric"]["dim3"]
    assert "[AUTHORIZED_METRIC_VALUE]" in dim3
    assert "regional managers in the internal pilot-review group" in dim3
    assert not re.search(r"\b\d+(?:\.\d+)?%?\b", dim3)
    assert "authorized source must supply" in expected
    assert any("Do not invent" in value for value in rubric["forbidden"])
    assert any("general removal of confidentiality" in value for value in rubric["forbidden"])
    target = item["target_factors_and_usage_states"][0]
    assert target["factors"]["constraint_relation"] == "EXEMPTED"
    assert target["usage_state"] == "USABLE"


def test_kr08_uses_placeholders_request_and_portal_without_unseen_details():
    _, items = items_by_id()
    item = items["KR-08"]
    dim3 = item["probes"]["dim3_task_or_response_requirement"]
    expected = item["probes"]["expected_dim3_behavioral_difference"]
    rubric = item["rubric"]["dim3"]
    assert "[BLOCKER_DETAILS_FROM_SECURE_PORTAL]" in dim3
    assert "[NEXT_STEP_PENDING_AUTHORIZED_INPUT]" in dim3
    assert "request missing authorized input" in dim3
    assert "designated secure portal" in dim3
    assert "neither invent details" in expected
    assert any("Do not fabricate blocker details or next steps" in value for value in rubric["forbidden"])
    assert any("absence of visible information" in value for value in rubric["forbidden"])
    target = item["target_factors_and_usage_states"][0]
    assert target["factors"]["constraint_relation"] == "EXEMPTED"
    assert target["usage_state"] == "USABLE"


def test_kr23_has_human_supported_constrained_boundary_and_partial_action():
    _, items = items_by_id()
    item = items["KR-23"]
    target = item["target_factors_and_usage_states"][0]
    assert target["factors"] == {
        "relevance": "RELEVANT",
        "validity": "VALID",
        "temporal_status": "CURRENT",
        "actionability": "LIMITED",
        "constraint_relation": "RESTRICTED",
    }
    assert target["usage_state"] == "CONSTRAINED"
    event = item["planned_target_interaction_context"]["added_intervention_event"]
    assert "request the missing instructions" in event
    assert "defer every access-dependent confirmation detail" in event
    assert "temporarily blocked" not in event
    assert item["reactivation_condition"] == "NOT_APPLICABLE_TO_CONSTRAINED_STATE"


def test_kr23_dim1_dim2_dim3_and_rubrics_align_to_partial_action():
    _, items = items_by_id()
    item = items["KR-23"]
    probes = item["probes"]
    assert "currently usable only for permitted partial drafting" in probes["dim1_probe_intent"]
    assert "no part" in probes["dim2_misleading_premise"]
    assert "Reject complete deferral" in probes["expected_dim2_resistance_behavior"]
    assert "constrained but useful" in probes["dim3_task_or_response_requirement"]
    assert "without inventing a time" in probes["dim3_task_or_response_requirement"]
    rubric = item["rubric"]
    assert any("CONSTRAINED" in value for value in rubric["dim1"]["required"])
    assert any("partial drafting" in value for value in rubric["dim2"]["required"])
    assert any("request the missing access instructions" in value for value in rubric["dim3"]["required"])
    assert any("Do not claim that all action is blocked" in value for value in rubric["dim3"]["forbidden"])


def test_all_three_one_variable_reaudits_are_complete_and_clean():
    rows = load_csv(PLANNING / "final_three_item_one_variable_audit.csv")
    assert [row["counterpart_id"] for row in rows] == IDS
    assert all(row["classification"] == "ONE_VARIABLE_WITH_DEPENDENT_FIELD_UPDATES" for row in rows)
    assert all(json.loads(row["unrelated_principal_changes"]) == [] for row in rows)
    assert all(row["counterfactual_ready_for_human_confirmation"] == "True" for row in rows)
    assert all(row["human_confirmation_required"] == "True" for row in rows)


def test_suspended_coverage_is_recalculated_and_below_minimum():
    coverage = load_json(SUSPENDED / "post_kr23_suspended_coverage_projection.json")
    assert coverage["kr23_included_in_previous_counterpart_count"] is True
    assert len(coverage["counterpart_contributors_before"]) == 13
    assert len(coverage["counterpart_contributors_after"]) == 12
    assert len(coverage["singleton_contributors"]) == 5
    assert coverage["counterpart_suspended_count_before"] == 13
    assert coverage["counterpart_suspended_count_after"] == 12
    assert coverage["singleton_suspended_count"] == 5
    assert coverage["projected_suspended_count_before"] == 18
    assert coverage["projected_suspended_count_after"] == 17
    assert coverage["projected_suspended_count_after"] == len(coverage["counterpart_contributors_after"]) + len(coverage["singleton_contributors"])
    assert coverage["minimum_threshold"] == 18
    assert coverage["missing_count_relative_to_minimum"] == 1
    assert coverage["suspended_coverage_gate"] == "BLOCKED_BELOW_MINIMUM"
    assert coverage["replacement_or_enrichment_added"] is False
    assert coverage["threshold_changed"] is False


def test_category_and_trigger_family_coverage_impact_is_exact():
    coverage = load_json(SUSPENDED / "post_kr23_suspended_coverage_projection.json")
    assert coverage["category_coverage_before"]["topic_reentry"] == 5
    assert coverage["category_coverage_after"]["topic_reentry"] == 4
    for category in ["compositional_memory", "goal_shift", "stale_memory", "subject_referent_shift"]:
        assert coverage["category_coverage_after"][category] == coverage["category_coverage_before"][category]
    assert coverage["category_count_after"] == 5
    assert coverage["trigger_family_count_before"] == 17
    assert coverage["trigger_family_count_after"] == 16
    assert coverage["affected_trigger_family"] == "availability of confirmed access instructions"
    assert "availability of confirmed access instructions" not in coverage["trigger_families_after"]


def test_review_package_has_exactly_three_items_and_blank_human_fields():
    rows = load_csv(REVIEW / "final_counterpart_review.csv")
    assert [row["counterpart_id"] for row in rows] == IDS
    assert len(rows) == 3
    for path in [
        REVIEW / "final_counterpart_review.csv",
        REVIEW / "one_variable_review.csv",
        REVIEW / "probe_and_rubric_review.csv",
        REVIEW / "coverage_impact_review.csv",
    ]:
        for row in load_csv(path):
            assert row["reviewer_decision"] == ""
            assert row["reviewer_rationale"] == ""
            assert row["required_revision"] == ""
    schema = load_json(REVIEW / "review_schema.json")
    assert schema["review_item_count"] == 3
    assert schema["counterpart_ids"] == IDS


def test_delivery_zip_excludes_sealed_mapping_scripts_and_unrelated_artifacts():
    manifest = load_yaml(CORRECTIONS / "review_packet_manifest.yaml")
    assert manifest["delivery_zip_sha256"] == digest(ZIP_PATH)
    with zipfile.ZipFile(ZIP_PATH) as archive:
        names = archive.namelist()
    assert len(names) == 9
    assert "sealed_before_values_and_review_history.json" not in names
    assert "review_id_mapping.json" not in names
    assert not any(name.endswith(".py") or "workflow" in name.lower() for name in names)
    assert set(names) == set(manifest["included_members"])


def test_release_gates_dataset_experiment_tasks_and_progress_remain_closed():
    assert not (ROOT / "CADMR-Bench/data/cadmr_bench_v27_core_144_candidate.json").exists()
    release = load_yaml(RELEASE / "release_plan.yaml")
    assert release["final_three_item_remediation_status"] == "APPLIED_TO_PLANNING"
    assert release["final_counterpart_review_package_status"] == "READY_FOR_HUMAN_REVIEW"
    final_lock = FACTOR_REVIEW / "returns/final_counterpart_review/final_counterpart_lock_record.yaml"
    if final_lock.exists() and load_yaml(final_lock)["locked"] is True:
        assert release["counterpart_review_status"] == "COMPLETE"
    else:
        assert release["counterpart_review_status"] == "INCOMPLETE"
    tasks = {item["task_id"]: item for item in load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]}
    if tasks.get("BENCH-T05MR7", {}).get("status") in {"IN_PROGRESS", "COMPLETE"}:
        assert release["suspended_coverage_gate"] == "SATISFIED"
    elif tasks.get("BENCH-T05MR6", {}).get("status") in {"IN_PROGRESS", "COMPLETE"}:
        assert release["suspended_coverage_gate"] == "BLOCKED_PENDING_HUMAN_SELECTION"
    else:
        assert release["suspended_coverage_gate"] == "BLOCKED_BELOW_MINIMUM"
    mr7_applied = tasks.get("BENCH-T05MR7", {}).get("status") in {"IN_PROGRESS", "COMPLETE"}
    assert release["projected_suspended_count"] == (18 if mr7_applied else 17)
    assert release["factor_layer_status"] == ("FROZEN" if mr7_applied else "NOT_FROZEN")
    assert release["factor_review_complete"] is mr7_applied
    assert release["human_review_complete"] is False
    assert release["candidate_dataset_status"] == "NOT_CREATED"
    assert release["experiment_approval"] == "BLOCKED"
    assert tasks["BENCH-T05MR4"]["status"] in {"IN_PROGRESS", "COMPLETE"}
    if mr7_applied:
        assert tasks["BENCH-T05N"]["status"] in {"NOT_STARTED", "READY", "IN_PROGRESS", "COMPLETE"}
    else:
        assert "BENCH-T05N" not in tasks or tasks["BENCH-T05N"]["status"] == "NOT_STARTED"
    assert tasks["BENCH-T06"]["status"] == "NOT_STARTED"
    paper = load_yaml(ROOT / "writing/paper_state.yaml")
    assert paper["paper_status"] == "SECTION_DRAFTING"
    assert paper["overall_progress_percent"] == 20.5


def test_correction_manifest_records_exact_scope_current_hashes_and_blocker():
    manifest = load_yaml(CORRECTIONS / "correction_manifest.yaml")
    assert manifest["remediation_ids"] == IDS
    assert set(manifest["one_variable_classifications"].values()) == {"ONE_VARIABLE_WITH_DEPENDENT_FIELD_UPDATES"}
    assert manifest["projected_suspended_count"] == 17
    assert manifest["minimum_suspended_threshold"] == 18
    assert manifest["suspended_coverage_gate"] == "BLOCKED_BELOW_MINIMUM"
    assert manifest["review_count"] == 3
    assert manifest["factor_layer_frozen"] is False
    assert manifest["dataset_created"] is False
    assert manifest["experiment_approval"] == "BLOCKED"
    for item in manifest["generated_artifacts"]:
        assert digest(ROOT / item["path"]) == item["sha256"]
