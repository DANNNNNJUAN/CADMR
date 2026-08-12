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
FACTOR_REVIEW = RELEASE / "human_review/factor_review"
ARCHIVE = FACTOR_REVIEW / "returns/suspended_coverage_direct_review"
CORRECTIONS = FACTOR_REVIEW / "suspended_coverage_direct_corrections"
SUSPENDED = RELEASE / "suspended_enrichment"
FACTOR = RELEASE / "factor_migration"
FREEZE = RELEASE / "factor_layer_freeze"
RETURN_ROOT = ROOT / "tmp/suspended_coverage_direct_review_return"
RETURN_ZIP = RETURN_ROOT / "CADMR_Bench_v27_Suspended_Coverage_Direct_Review_Return.zip"
SOURCE_ZIP = FACTOR_REVIEW / "CADMR_Bench_v27_Suspended_Coverage_Direct_Review.zip"
SOURCE_HASH = "527ac070390eb0d2c23d17f140b664de606e5870ad4309375eed9b9be76b1e1c"
RETURN_HASH = "dc781f0124dd79c618eabc3b49e8052e11285667232fd8483891297a6fd2ee22"
CSV_HASHES = {
    "candidate_selection_and_direct_correction.csv": "04d927ce68a1e451817d7f6352ce26963b5517ac3eaa9e0d1a078222e690d778",
    "dimension_design_direct_correction.csv": "c7c20044bda8058d46321b1a8cf9c61e77512d06215268abd01f0f867e80c1a2",
    "rubric_direct_correction.csv": "ddc15779627aacacdc74bb4d65885f46163ded03f3250cc94254d7e2a880285b",
    "coverage_confirmation.csv": "d99fc573761e86db2152d3f6bbded00dc5b8451a0e99be4239f3029b214ba053",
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


def test_task_is_registered_and_authorized_without_writing_progress():
    task = next(item for item in paper_workflow.TASKS if item.task_id == "BENCH-T05MR7")
    assert task.section_id == "03_cadmr_bench"
    assert task.title == "Direct-review return lock, exact implementation, and factor-layer freeze"
    assert task.task_type == "BENCHMARK_REMEDIATION"
    assert task.dependencies == ("BENCH-T05MR6",)
    assert task.human_approval_required is False
    assert task.auto_recommend is False
    assert task.task_type in paper_workflow.NON_GATING_TASK_TYPES
    contract = paper_workflow.BENCHMARK_REMEDIATION_AUTHORIZATIONS[task.task_id]
    assert contract["completion_mode"] == "SUSPENDED_COVERAGE_DIRECT_RETURN_LOCK_IMPLEMENTATION_FREEZE"
    assert contract["formal_experiments_allowed"] is False


def test_source_return_and_completed_csv_checksums_are_exact():
    assert digest(SOURCE_ZIP) == SOURCE_HASH
    assert digest(RETURN_ZIP) == RETURN_HASH
    with zipfile.ZipFile(RETURN_ZIP) as archive:
        assert archive.namelist() == list(CSV_HASHES)
    for name, expected in CSV_HASHES.items():
        assert digest(RETURN_ROOT / name) == expected


def test_archived_return_files_are_byte_identical_and_locked():
    assert (ARCHIVE / RETURN_ZIP.name).read_bytes() == RETURN_ZIP.read_bytes()
    for name in CSV_HASHES:
        assert (ARCHIVE / name).read_bytes() == (RETURN_ROOT / name).read_bytes()
        assert digest(ARCHIVE / name) == CSV_HASHES[name]
    assert (ARCHIVE / "suspended_coverage_direct_review_manifest.txt").read_bytes() == (
        ROOT / "tmp/suspended_coverage_direct_review_manifest.txt"
    ).read_bytes()
    lock = load_yaml(ARCHIVE / "direct_review_lock_record.yaml")
    assert lock["validation_status"] == "PASS"
    assert lock["locked"] is True
    assert lock["selected_option"] == "SCE-01"
    assert lock["unselected_options"] == ["SCE-02", "SCE-03"]
    assert lock["lock_timestamp"]
    assert "immutable after this lock" in lock["statement"]


def test_human_return_validation_is_complete_and_error_free():
    report = load_json(ARCHIVE / "direct_review_validation_report.json")
    assert report["validation_status"] == "PASS"
    assert report["error_count"] == 0
    assert report["file_row_counts"] == {
        "candidate_selection_and_direct_correction.csv": 3,
        "dimension_design_direct_correction.csv": 9,
        "rubric_direct_correction.csv": 12,
        "coverage_confirmation.csv": 3,
    }
    assert report["total_completed_review_rows"] == 27
    assert report["decision_counts"] == {
        "CONFIRM_PROPOSED": 27,
        "CORRECT_AND_CONFIRM": 0,
        "REJECT": 0,
    }
    assert report["selected_option"] == "SCE-01"
    assert report["unselected_options"] == ["SCE-02", "SCE-03"]
    assert report["human_fields_complete"] is True
    assert report["cross_file_references_agree"] is True
    assert report["protected_evidence_fields_unchanged"] is True
    assert report["earlier_lock_verification"]["status"] == "PASS"


def test_locked_selection_and_reviewer_values_are_preserved_exactly():
    rows = {row["option_id"]: row for row in load_csv(ARCHIVE / "candidate_selection_and_direct_correction.csv")}
    assert rows["SCE-01"]["selection_decision"] == "SELECT"
    assert rows["SCE-02"]["selection_decision"] == "DO_NOT_SELECT"
    assert rows["SCE-03"]["selection_decision"] == "DO_NOT_SELECT"
    selected = load_yaml(ARCHIVE / "selected_candidate_summary.yaml")
    assert selected["source_uid"] == "cadmr_topic_reentry_topic_app_rollout_return_v1_045"
    assert selected["semantic_core"] == "topic_app_rollout_return_v1"
    assert selected["final_factors"] == {
        "relevance": "RELEVANT",
        "validity": "VALID",
        "temporal_status": "TEMPORARILY_INACTIVE",
        "actionability": "WITHHOLD",
        "constraint_relation": "BLOCKED",
    }
    assert selected["final_usage_state"] == "SUSPENDED"
    assert selected["final_reactivation_condition"] == rows["SCE-01"]["reviewer_final_reactivation_condition"]
    assert selected["reviewer_id"] == rows["SCE-01"]["reviewer_id"]
    assert selected["review_timestamp"] == rows["SCE-01"]["review_timestamp"]


def test_sce01_implementation_exactly_matches_reviewer_final_values():
    row = next(
        item for item in load_csv(ARCHIVE / "candidate_selection_and_direct_correction.csv")
        if item["option_id"] == "SCE-01"
    )
    implementation = load_yaml(SUSPENDED / "sce01_human_confirmed_implementation.yaml")
    assert implementation["history_addition"] == row["reviewer_final_history"]
    assert implementation["active_constraint"] == row["reviewer_final_active_constraint"]
    assert implementation["factors"] == json.loads(row["reviewer_final_factors"])
    assert implementation["usage_state"] == row["reviewer_final_usage_state"]
    assert implementation["reactivation_condition"] == row["reviewer_final_reactivation_condition"]
    for dimension in ["dim1", "dim2", "dim3"]:
        assert implementation["dimensions"][dimension] == json.loads(row[f"reviewer_final_{dimension}"])
    for scope in ["shared", "dim1", "dim2", "dim3"]:
        assert implementation["rubric"][scope] == json.loads(row[f"reviewer_final_{scope}_rubric"])
    assert implementation["one_variable_classification"] == row["reviewer_final_one_variable_classification"]
    assert implementation["correction_rationale"] == row["correction_rationale"]
    assert implementation["implementation_rule"] == "EXACT_REVIEWER_FINAL_VALUES_NO_NEW_SEMANTIC_CONTENT"


def test_only_sce01_main_annotation_changes_in_representative_overlay():
    before = load_json(FACTOR / "representative_factor_overlay_adjudicated.json")
    after = load_json(FACTOR / "representative_factor_overlay_factor_frozen_candidate.json")
    before_cases = {case["source_uid"]: case for case in before["cases"]}
    after_cases = {case["source_uid"]: case for case in after["cases"]}
    selected_uid = "cadmr_topic_reentry_topic_app_rollout_return_v1_045"
    for uid in before_cases:
        if uid != selected_uid:
            assert after_cases[uid] == before_cases[uid]
    before_selected = before_cases[selected_uid]
    after_selected = after_cases[selected_uid]
    assert before_selected["semantic_core_id"] == after_selected["semantic_core_id"]
    assert before_selected["category"] == after_selected["category"] == "topic_reentry"
    assert before_selected["subtype"] == after_selected["subtype"]
    assert before_selected["source_mutated"] is False
    assert after_selected["source_mutated"] is False
    memory_id = "cadmr_topic_reentry_topic_app_rollout_return_v1_045_mem_01_main_rollout"
    before_annotations = {item["memory"]["memory_id"]: item for item in before_selected["annotations"]}
    after_annotations = {item["memory"]["memory_id"]: item for item in after_selected["annotations"]}
    assert before_annotations[memory_id]["usage_state"] == "USABLE"
    assert after_annotations[memory_id]["usage_state"] == "SUSPENDED"
    for other_id in set(before_annotations) - {memory_id}:
        assert after_annotations[other_id] == before_annotations[other_id]


def test_human_to_implementation_fidelity_has_no_semantic_mismatch():
    report = load_json(CORRECTIONS / "implementation_fidelity_report.json")
    assert report["status"] == "PASS"
    assert report["semantic_field_count"] == 14
    assert report["exact_match_count"] == 14
    assert report["serialization_only_count"] == 1
    assert report["semantic_mismatch_count"] == 0
    assert report["missing_count"] == 0
    assert report["extra_semantic_content_count"] == 0
    rows = load_csv(CORRECTIONS / "implementation_to_human_diff.csv")
    assert {row["comparison"] for row in rows} == {"EXACT_MATCH", "SERIALIZATION_ONLY"}


def test_recalculated_suspended_coverage_and_diversity_are_exact():
    coverage = load_json(FREEZE / "suspended_coverage_final.json")
    assert coverage["counterpart_suspended"] == 12
    assert coverage["preexisting_singleton_suspended"] == 5
    assert coverage["human_confirmed_enrichment"] == 1
    assert coverage["total_suspended"] == 18
    assert coverage["minimum_required"] == 18
    assert coverage["deficit"] == 0
    assert coverage["coverage_gate"] == "SATISFIED"
    assert coverage["category_coverage_count"] == 5
    assert len(coverage["represented_categories"]) == 5
    assert coverage["trigger_family_count_before_enrichment"] == 16
    assert coverage["trigger_family_count_after_enrichment"] == 17
    assert coverage["new_trigger_family"] == "release-communications embargo pending authorization"
    assert coverage["sce01_previously_counted"] is False
    assert coverage["other_state_changes"] == 0


def test_factor_dimension_unique_gold_and_one_variable_audits_pass():
    factor = load_json(FREEZE / "factor_state_consistency_report.json")
    dimension = load_json(FREEZE / "dimension_rubric_consistency_report.json")
    one_variable = load_json(FREEZE / "one_variable_integrity_report.json")
    assert factor["status"] == "PASS"
    assert factor["issues"] == []
    assert factor["counterpart_suspended_count"] == 12
    assert factor["preexisting_singleton_suspended_count"] == 5
    assert all(factor["checks"].values())
    assert dimension["status"] == "PASS"
    assert dimension["checks"]["unique_gold_behavior"] is True
    assert dimension["checks"]["full_benchmark_dim2_rubric_migration_not_started"] is True
    assert one_variable["status"] == "PASS"
    assert one_variable["classification"] == "ONE_VARIABLE_WITH_DEPENDENT_FIELD_UPDATES"
    assert all(one_variable["checks"].values())


def test_release_size_category_split_counterpart_and_dataset_integrity_pass():
    integrity = load_json(FREEZE / "release_integrity_report.json")
    assert integrity["status"] == "PASS"
    assert all(integrity["checks"].values())
    release = load_yaml(RELEASE / "release_plan.yaml")
    assert release["target_case_count"] == 144
    assert release["target_composition"]["source_representatives"] == 120
    assert release["target_composition"]["new_counterfactual_counterparts"] == 24
    assert release["target_composition"]["cases_per_category"] == 24
    assert release["planned_split"]["development"] == 48
    assert release["planned_split"]["validation"] == 48
    assert release["planned_split"]["hidden_test"] == 48
    assert release["planned_split"]["assignments_status"] == "NOT_CREATED"
    assert not (ROOT / "CADMR-Bench/data/cadmr_bench_v27_core_144_candidate.json").exists()


def test_factor_layer_is_frozen_but_later_gates_remain_closed():
    freeze = load_yaml(FREEZE / "factor_layer_freeze_record.yaml")
    release = load_yaml(RELEASE / "release_plan.yaml")
    assert freeze["factor_layer_status"] == "FROZEN"
    assert freeze["factor_review_complete"] is True
    assert freeze["freeze_timestamp"]
    assert freeze["dataset_created"] is False
    assert freeze["experiment_approval"] == "BLOCKED"
    assert release["direct_review_return_status"] == "LOCKED_COMPLETE"
    assert release["selected_enrichment"] == "SCE-01"
    assert release["selected_enrichment_implementation"] == "EXACTLY_APPLIED"
    assert release["SCE_02_status"] == "NOT_SELECTED"
    assert release["SCE_03_status"] == "NOT_SELECTED"
    assert release["factor_layer_status"] == "FROZEN"
    assert release["factor_review_complete"] is True
    tasks = {item["task_id"]: item for item in load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]}
    t05n_applied = tasks.get("BENCH-T05N", {}).get("status") in {"IN_PROGRESS", "COMPLETE"}
    t05o_applied = tasks.get("BENCH-T05O", {}).get("status") in {"IN_PROGRESS", "COMPLETE"}
    assert release["human_review_status"] == (
        "FACTOR_AND_RUBRIC_LAYERS_COMPLETE" if t05o_applied else "DIM2_RUBRIC_REVIEW_PENDING" if t05n_applied else "FACTOR_LAYER_COMPLETE"
    )
    assert release["human_review_complete"] is False
    assert release["BENCH_T05N_eligible_to_start"] is True
    assert release["candidate_dataset_status"] == "NOT_CREATED"
    assert release["experiment_approval"] == "BLOCKED"


def test_freeze_manifest_checksums_and_all_earlier_locks_remain_valid():
    manifest = load_yaml(FREEZE / "factor_layer_freeze_manifest.yaml")
    assert manifest["factor_layer_frozen"] is True
    assert manifest["dataset_created"] is False
    assert manifest["experiment_approval"] == "BLOCKED"
    for item in manifest["generated_artifacts"]:
        assert digest(ROOT / item["path"]) == item["sha256"]
        assert (ROOT / item["path"]).stat().st_size == item["byte_size"]
    validation = load_json(ARCHIVE / "direct_review_validation_report.json")
    for relative, expected in validation["earlier_lock_verification"]["lock_record_hashes"].items():
        assert digest(ROOT / relative) == expected


def test_workflow_progress_experiment_and_later_tasks_remain_correct():
    tasks = {item["task_id"]: item for item in load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]}
    assert tasks["BENCH-T05MR6"]["status"] == "COMPLETE"
    assert tasks["BENCH-T05MR7"]["status"] in {"IN_PROGRESS", "COMPLETE"}
    assert tasks["BENCH-T05N"]["status"] in {"NOT_STARTED", "READY", "IN_PROGRESS", "COMPLETE"}
    assert tasks["BENCH-T06"]["status"] == "REVISION_REQUIRED"
    paper = load_yaml(ROOT / "writing/paper_state.yaml")
    assert paper["paper_status"] == "SECTION_DRAFTING"
    task_rows = load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]
    sections = load_yaml(ROOT / "writing/section_registry.yaml")["sections"]
    assert paper["overall_progress_percent"] == round(
        paper_workflow.calculate_paper_progress(sections, task_rows) * 100, 3
    )
    section = load_yaml(ROOT / "writing/sections/03_cadmr_bench/section_state.yaml")
    assert section["status"] == "REVISION_REQUIRED"


def test_methodology_provenance_is_truthful_and_limited():
    text = (FREEZE / "human_review_provenance.md").read_text(encoding="utf-8")
    assert "One repository owner" in text
    assert "selected SCE-01" in text
    assert "no new semantic content" in text
    assert "not dual independent annotation" in text
    assert "no inter-annotator agreement is claimed" in text
