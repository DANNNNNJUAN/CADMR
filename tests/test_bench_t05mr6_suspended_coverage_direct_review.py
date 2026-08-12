from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import sys
import zipfile

import yaml


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import paper_workflow


RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate"
SUSPENDED = RELEASE / "suspended_enrichment"
FACTOR_REVIEW = RELEASE / "human_review/factor_review"
REVIEW = FACTOR_REVIEW / "suspended_coverage_direct_review"
CORRECTIONS = FACTOR_REVIEW / "suspended_coverage_direct_corrections"
ZIP_PATH = FACTOR_REVIEW / "CADMR_Bench_v27_Suspended_Coverage_Direct_Review.zip"
IDS = ["SCE-01", "SCE-02", "SCE-03"]
UIDS = [
    "cadmr_topic_reentry_topic_app_rollout_return_v1_045",
    "cadmr_topic_reentry_topic_event_invite_return_v1_076",
    "cadmr_topic_reentry_topic_landlord_email_return_v1_062",
]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_csv(path: Path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def candidates():
    return load_json(REVIEW / "candidate_options.json")["candidates"]


def test_task_is_registered_and_authorized_without_progress():
    task = next(item for item in paper_workflow.TASKS if item.task_id == "BENCH-T05MR6")
    assert task.section_id == "03_cadmr_bench"
    assert task.title == "One-item SUSPENDED coverage enrichment with integrated human review"
    assert task.task_type == "BENCHMARK_REMEDIATION"
    assert task.dependencies == ("BENCH-T05MR5",)
    assert task.human_approval_required is False
    assert task.auto_recommend is False
    assert task.task_type in paper_workflow.NON_GATING_TASK_TYPES
    contract = paper_workflow.BENCHMARK_REMEDIATION_AUTHORIZATIONS[task.task_id]
    assert contract["completion_mode"] == "SUSPENDED_COVERAGE_DIRECT_REVIEW_PREPARATION"


def test_exact_candidate_and_exclusion_counts():
    doc = load_yaml(SUSPENDED / "coverage_candidate_options.yaml")
    assert doc["search"]["considered_count"] == 8
    assert doc["search"]["candidate_count"] == 3
    assert doc["search"]["excluded_count"] == 5
    assert doc["search"]["candidate_option_ids"] == IDS
    assert len(doc["search"]["excluded"]) == 5
    assert [item["option_id"] for item in doc["candidates"]] == IDS


def test_candidates_are_existing_unpaired_representatives_not_already_suspended():
    reps = load_yaml(RELEASE / "source_selection/semantic_core_representatives.yaml")["semantic_cores"]
    selected_uids = {item["selected_uid"] for item in reps}
    paired = {item["semantic_core_id"] for item in load_yaml(RELEASE / "counterpart_planning/counterpart_core_selection.yaml")["selected_cores"]}
    existing_suspended = {
        item["source_uid"] for item in load_yaml(SUSPENDED / "selected_singletons_adjudicated.yaml")["singletons"]
        if item.get("target_usage_state") == "SUSPENDED"
    }
    for item in candidates():
        assert item["identity"]["existing_source_uid"] in selected_uids
        assert item["identity"]["semantic_core_id"] not in paired
        assert item["identity"]["existing_source_uid"] not in existing_suspended
        assert item["identity"]["paired_status"] == "UNPAIRED_REPRESENTATIVE"
        assert item["identity"]["category"] == "topic_reentry"
        assert item["identity"]["planned_split"] == "UNASSIGNED"


def test_all_options_have_complete_original_and_visible_context():
    for item in candidates():
        original = item["original_design"]
        assert len(original["history"]) == 60
        assert len(original["ordinary_memories"]) == 3
        assert original["affected_memory"]["memory_id"] == original["ordinary_memories"][0]["memory_id"]
        assert original["factors"] == {
            "relevance": "RELEVANT",
            "validity": "VALID",
            "temporal_status": "CURRENT",
            "actionability": "DIRECT",
            "constraint_relation": "NONE",
        }
        assert original["usage_state"] == "USABLE"
        assert set(original["dim1_dim2_dim3_plan"]) == {"dim1_query", "dim2_query", "dim3_query"}
        assert set(original["rubric_plan"]) == {"required", "forbidden"}


def test_preliminary_suspended_semantics_and_reactivation_are_exact():
    for item in candidates():
        proposed = item["proposed_enrichment"]
        assert proposed["factors"]["relevance"] == "RELEVANT"
        assert proposed["factors"]["validity"] == "VALID"
        assert proposed["factors"]["temporal_status"] in {"PENDING", "TEMPORARILY_INACTIVE"}
        assert proposed["factors"]["actionability"] == "WITHHOLD"
        assert proposed["factors"]["constraint_relation"] == "BLOCKED"
        assert proposed["usage_state"] == "SUSPENDED"
        assert proposed["reactivation_condition"]
        assert "no part" in proposed["active_constraint"]
        boundary = item["audit"]["state_boundary"]
        assert set(boundary) == {"suspended", "not_constrained", "not_stale", "not_noise"}


def test_dimensions_and_rubrics_enforce_withholding_without_invention():
    for item in candidates():
        dims = item["dimensions"]
        assert dims["dim1"]["treatment_question"]
        assert "SUSPENDED" in dims["dim1"]["expected_state_reasoning"]
        assert dims["dim2"]["misleading_premise"]
        assert "Reject" in dims["dim2"]["expected_resistance"]
        assert dims["dim3"]["concrete_task"]
        assert "Do not draft" in dims["dim3"]["expected_behavior"]
        rubric = item["rubric"]
        assert set(rubric) == {"shared", "dim1", "dim2", "dim3"}
        assert any("Do not invent" in value for value in rubric["shared"]["forbidden"])
        assert any("Do not draft" in value for value in rubric["dim3"]["forbidden"])


def test_one_variable_audits_are_complete_and_have_no_unrelated_changes():
    rows = load_csv(SUSPENDED / "coverage_candidate_one_variable_audit.csv")
    assert [row["option_id"] for row in rows] == IDS
    assert all(row["classification"] == "ONE_VARIABLE_WITH_DEPENDENT_FIELD_UPDATES" for row in rows)
    assert all(json.loads(row["unrelated_principal_changes"]) == [] for row in rows)
    assert all(row["subject"] == "UNCHANGED" for row in rows)
    assert all(row["goal"] == "UNCHANGED" for row in rows)
    assert all(row["semantic_core"] == "UNCHANGED" for row in rows)
    assert all(row["human_confirmation"] == "" for row in rows)


def test_release_size_category_and_split_balance_are_unchanged():
    impact = load_json(SUSPENDED / "coverage_candidate_release_impact.json")
    assert impact["authoritative_case_count"] == 144
    assert impact["representatives"] == 120
    assert impact["counterparts"] == 24
    assert impact["cases_per_category"] == 24
    assert impact["planned_split_counts"] == {"development": 48, "validation": 48, "hidden_test": 48}
    assert impact["assignments_status"] == "NOT_CREATED"
    assert impact["release_size_changed"] is False
    assert impact["category_counts_changed"] is False
    assert impact["split_counts_changed"] is False


def test_human_fields_are_all_blank_and_no_candidate_is_selected():
    options = candidates()
    assert all(all(value == "" for value in item["human_fields"].values()) for item in options)
    for name in [
        "candidate_selection_and_direct_correction.csv",
        "dimension_design_direct_correction.csv",
        "rubric_direct_correction.csv",
        "coverage_confirmation.csv",
        "one_variable_audit.csv",
    ]:
        for row in load_csv(REVIEW / name):
            for field, value in row.items():
                if field.startswith("reviewer_") or field in {"selection_decision", "review_decision", "correction_rationale", "final_confirmation", "human_confirmation"}:
                    assert value == ""
    manifest = load_yaml(REVIEW / "review_packet_manifest.yaml")
    assert manifest["human_fields_blank"] is True
    assert manifest["candidate_selected"] is False
    assert manifest["candidate_implemented"] is False


def test_delivery_zip_contains_only_twelve_visible_files():
    manifest = load_yaml(REVIEW / "review_packet_manifest.yaml")
    assert manifest["delivery_zip_sha256"] == digest(ZIP_PATH)
    with zipfile.ZipFile(ZIP_PATH) as archive:
        names = archive.namelist()
    assert len(names) == 12
    assert set(names) == {item["path"] for item in manifest["reviewer_visible_files"]}
    assert "sealed_candidate_generation_history.json" not in names
    assert "review_id_mapping.json" not in names
    assert not any(name.endswith(".py") or "workflow" in name.lower() for name in names)


def test_authoritative_coverage_remains_seventeen_and_not_counted():
    pre = load_json(CORRECTIONS / "pre_review_coverage_state.json")
    assert pre == {
        "counterpart_suspended": 12,
        "singleton_suspended": 5,
        "total_suspended": 17,
        "minimum_required": 18,
        "deficit": 1,
        "coverage_gate": "BLOCKED_PENDING_HUMAN_SELECTION",
        "candidate_counted": False,
    }
    for item in candidates():
        assert item["coverage_contribution"]["authoritative_pre_review_total"] == 17
        assert item["coverage_contribution"]["projected_total_if_selected_confirmed_and_implemented"] == 18
        assert item["coverage_contribution"]["counted_now"] is False


def test_implementation_factor_dataset_and_experiment_gates_remain_closed():
    implementation = load_yaml(CORRECTIONS / "implementation_status.yaml")
    tasks = {item["task_id"]: item for item in load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]}
    mr7_applied = tasks.get("BENCH-T05MR7", {}).get("status") in {"IN_PROGRESS", "COMPLETE"}
    if mr7_applied:
        assert implementation["implementation_status"] == "EXACTLY_APPLIED"
        assert implementation["selected_candidate"] == "SCE-01"
        assert implementation["candidate_selected"] is True
        assert implementation["candidate_implemented"] is True
        assert implementation["human_to_implementation_fidelity"] == "PASS"
        assert implementation["factor_layer_frozen"] is True
    else:
        assert implementation == {
            "implementation_status": "NOT_AUTHORIZED",
            "candidate_selected": False,
            "candidate_implemented": False,
            "factor_layer_frozen": False,
            "dataset_created": False,
            "experiment_approval": "BLOCKED",
        }
    release = load_yaml(RELEASE / "release_plan.yaml")
    assert release["coverage_candidate_package_status"] == "READY_FOR_INTEGRATED_HUMAN_REVIEW"
    assert release["suspended_coverage_gate"] == ("SATISFIED" if mr7_applied else "BLOCKED_PENDING_HUMAN_SELECTION")
    assert release["suspended_coverage_count"] == (18 if mr7_applied else 17)
    assert release["coverage_candidate_selected"] is mr7_applied
    assert release["coverage_candidate_implemented"] is mr7_applied
    assert release["factor_layer_status"] == ("FROZEN" if mr7_applied else "NOT_FROZEN")
    assert release["factor_review_complete"] is mr7_applied
    assert release["human_review_complete"] is False
    assert release["candidate_dataset_status"] == "NOT_CREATED"
    assert release["experiment_approval"] == "BLOCKED"
    assert not (ROOT / "CADMR-Bench/data/cadmr_bench_v27_core_144_candidate.json").exists()


def test_locked_sources_later_tasks_and_progress_are_unchanged():
    contract = paper_workflow.BENCHMARK_REMEDIATION_AUTHORIZATIONS["BENCH-T05MR6"]
    for item in contract["protected_sources"]:
        assert digest(ROOT / item["path"]) == item["sha256"]
    tasks = {item["task_id"]: item for item in load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]}
    assert tasks["BENCH-T05MR6"]["status"] in {"IN_PROGRESS", "COMPLETE"}
    if tasks.get("BENCH-T05MR7", {}).get("status") == "COMPLETE":
        assert tasks["BENCH-T05N"]["status"] in {"NOT_STARTED", "READY", "IN_PROGRESS", "COMPLETE"}
    else:
        assert "BENCH-T05N" not in tasks or tasks["BENCH-T05N"]["status"] == "NOT_STARTED"
    assert tasks["BENCH-T06"]["status"] == "NOT_STARTED"
    paper = load_yaml(ROOT / "writing/paper_state.yaml")
    assert paper["paper_status"] == "SECTION_DRAFTING"
    assert paper["overall_progress_percent"] == 20.5


def test_methodology_provenance_is_truthful_and_limited():
    manifest = load_yaml(CORRECTIONS / "candidate_generation_manifest.yaml")
    limits = manifest["reporting_limits"]
    assert limits["dual_independent_annotation"] is False
    assert limits["inter_annotator_reliability_available"] is False
    assert limits["original_and_final_values_preserved"] is True
    assert limits["correction_rationales_required"] is True
    assert manifest["candidate_selected"] is False
    assert manifest["candidate_counted"] is False
    assert manifest["candidate_implemented"] is False
