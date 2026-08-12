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
ARCHIVE = FACTOR_REVIEW / "returns/counterpart_followup_review"
RETURN_ROOT = ROOT / "tmp/counterpart_followup_return"
SOURCE_ZIP = FACTOR_REVIEW / "CADMR_Bench_v27_Counterpart_Followup_Review.zip"
RETURN_ZIP = ROOT / "tmp/CADMR_Bench_v27_Counterpart_Followup_Review_RETURN.zip"

EXPECTED_HASHES = {
    "source_zip": "b7eabe934c408f4cd9e4769f4b23eadbb5cd16d0251c1a586d48b167be6435f0",
    "return_zip": "4582f929eb627230f6f3f4caee3018f9b415da5013ce7efd9c8d8692313e5f0f",
    "minor_temporal_followup.csv": "b436b724eed1343efa4ec0844c5e535d1a24ffd6febf02fe652d53b50fd0443a",
    "major_counterpart_followup.csv": "48ab792cf9023b12c70e0423c3f95b8fd4c07cf1ff4157b2c2663e71bebd61d6",
    "counterpart_followup_review_manifest.yaml": "912867730b9a4d5a58ac127ec1857f89df2ce8af5ccfb4c09f7ba1231eb2f0ae",
}
EXPECTED_SIZES = {
    "minor_temporal_followup.csv": 3142,
    "major_counterpart_followup.csv": 12971,
    "counterpart_followup_review_manifest.yaml": 1173,
}
MINOR_IDS = ["KR-17", "KR-18", "KR-19", "KR-20", "KR-24"]
CONFIRMED_MAJOR_IDS = ["KR-04", "KR-05", "KR-13", "KR-14", "KR-21", "KR-22"]
CONFIRMED_IDS = ["KR-04", "KR-05", "KR-13", "KR-14", "KR-17", "KR-18", "KR-19", "KR-20", "KR-21", "KR-22", "KR-24"]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_csv(path: Path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def test_task_is_registered_as_non_gating_human_review_lock():
    task = next(item for item in paper_workflow.TASKS if item.task_id == "BENCH-T05MR3")
    assert task.section_id == "03_cadmr_bench"
    assert task.title == "Counterpart follow-up review return validation and lock"
    assert task.task_type == "HUMAN_REVIEW_LOCK"
    assert task.dependencies == ("BENCH-T05MR2",)
    assert task.human_approval_required is False
    assert task.auto_recommend is False
    assert task.task_type in paper_workflow.NON_GATING_TASK_TYPES


def test_source_return_zip_and_supplied_file_hashes_are_exact():
    assert digest(SOURCE_ZIP) == EXPECTED_HASHES["source_zip"]
    assert digest(RETURN_ZIP) == EXPECTED_HASHES["return_zip"]
    with zipfile.ZipFile(RETURN_ZIP) as archive:
        assert archive.namelist() == ["minor_temporal_followup.csv", "major_counterpart_followup.csv"]
    for name in EXPECTED_SIZES:
        assert digest(RETURN_ROOT / name) == EXPECTED_HASHES[name]
        assert (RETURN_ROOT / name).stat().st_size == EXPECTED_SIZES[name]


def test_archived_supplied_files_are_byte_identical_and_manifested():
    source_map = {
        "CADMR_Bench_v27_Counterpart_Followup_Review_RETURN.zip": RETURN_ZIP,
        "minor_temporal_followup.csv": RETURN_ROOT / "minor_temporal_followup.csv",
        "major_counterpart_followup.csv": RETURN_ROOT / "major_counterpart_followup.csv",
        "counterpart_followup_review_manifest.yaml": RETURN_ROOT / "counterpart_followup_review_manifest.yaml",
    }
    manifest = load_yaml(ARCHIVE / "counterpart_followup_file_manifest.yaml")
    by_name = {item["path"]: item for item in manifest["supplied_files"]}
    for name, source in source_map.items():
        archived = ARCHIVE / name
        assert archived.read_bytes() == source.read_bytes()
        assert by_name[name]["sha256"] == digest(archived)
        assert by_name[name]["byte_size"] == archived.stat().st_size
    assert manifest["reviewer_identifier_supplied"] is False
    assert "reviewer_id" not in manifest


def test_validation_report_is_complete_error_free_and_non_mutating():
    report = load_json(ARCHIVE / "counterpart_followup_validation_report.json")
    assert report["validation_status"] == "PASS"
    assert report["error_count"] == 0
    assert report["completeness"] == {"minor_reviewed": 5, "major_reviewed": 9, "overall_reviewed": 14}
    assert report["expected_ids_exactly_once"] is True
    assert report["required_columns_present"] is True
    assert report["substantive_reviewer_fields_complete"] is True
    assert report["decision_enums_valid"] is True
    assert report["protected_source_fields_unchanged"] is True
    assert report["sealed_fields_introduced"] is False
    assert report["revisions_applied"] is False
    assert report["no_planning_artifact_modified"] is True
    assert report["earlier_lock_verification"]["status"] == "PASS"


def test_exact_decision_distribution_and_confirmed_ids():
    summary = load_yaml(ARCHIVE / "locked_counterpart_followup_summary.yaml")
    assert summary["minor_temporal"] == {"reviewed": 5, "CONFIRM": 5, "MINOR_REVISION": 0, "MAJOR_REVISION": 0, "REJECT": 0}
    assert summary["major_counterparts"] == {"reviewed": 9, "CONFIRM": 6, "MINOR_REVISION": 2, "MAJOR_REVISION": 1, "REJECT": 0}
    assert summary["overall"] == {"reviewed": 14, "CONFIRM": 11, "MINOR_REVISION": 2, "MAJOR_REVISION": 1, "REJECT": 0}
    assert summary["confirmed_minor_ids"] == MINOR_IDS
    assert summary["confirmed_major_ids"] == CONFIRMED_MAJOR_IDS
    assert summary["minor_revision_ids"] == ["KR-07", "KR-08"]
    assert summary["major_revision_ids"] == ["KR-23"]
    confirmed = load_csv(ARCHIVE / "confirmed_items_queue.csv")
    assert [row["counterpart_id"] for row in confirmed] == CONFIRMED_IDS
    assert all(row["status"] == "CONFIRMED_NO_FURTHER_CHANGE" for row in confirmed)


def test_exact_minor_revision_queue_is_non_executing():
    rows = load_csv(ARCHIVE / "minor_revision_queue.csv")
    assert [row["counterpart_id"] for row in rows] == ["KR-07", "KR-08"]
    assert all(row["reviewer_decision"] == "MINOR_REVISION" for row in rows)
    assert "confidential metric values" in rows[0]["exact_missing_visible_information_issue"]
    assert "blocker and next-step details" in rows[1]["exact_missing_visible_information_issue"]
    assert all(row["affected_dim3_fields"] == "dim3_task;dim3_expected_behavior" for row in rows)
    assert all(row["required_follow_up_review"] == "TRUE" for row in rows)
    assert all(row["status"] == "PENDING_REMEDIATION" for row in rows)


def test_exact_kr23_major_revision_queue_is_non_executing():
    rows = load_csv(ARCHIVE / "major_revision_queue.csv")
    assert len(rows) == 1
    row = rows[0]
    assert row["counterpart_id"] == "KR-23"
    assert row["reviewer_decision"] == "MAJOR_REVISION"
    assert row["current_usage_state"] == "SUSPENDED"
    assert row["human_supported_usage_state"] == "CONSTRAINED"
    assert row["current_actionability"] == "WITHHOLD"
    assert row["required_actionability"] == "LIMITED"
    assert row["current_constraint_relation"] == "BLOCKED"
    assert row["recommended_constraint_relation"] == "RESTRICTED where supported"
    assert row["one_variable_reaudit_required"] == "TRUE"
    assert row["required_follow_up_review"] == "TRUE"
    assert row["status"] == "PENDING_REMEDIATION"


def test_lock_record_and_archive_are_formally_locked():
    lock = load_yaml(ARCHIVE / "counterpart_followup_lock_record.yaml")
    assert lock["validation_status"] == "PASS"
    assert lock["locked"] is True
    assert lock["lock_timestamp"]
    assert lock["source_review_zip_sha256"] == EXPECTED_HASHES["source_zip"]
    assert lock["return_zip_sha256"] == EXPECTED_HASHES["return_zip"]
    assert lock["confirmed_item_count"] == 11
    assert lock["remaining_revision_count"] == 3
    assert lock["factor_layer_frozen"] is False
    assert "immutable after this lock" in lock["statement"]


def test_factor_layer_dataset_experiment_and_later_task_gates_remain_closed():
    gate = load_yaml(ARCHIVE / "factor_layer_freeze_gate.yaml")
    assert gate["followup_items_confirmed"] == 11
    assert gate["minor_temporal_items_confirmed"] == 5
    assert gate["major_evidence_bundles_confirmed"] == 6
    assert gate["remaining_remediation_count"] == 3
    assert gate["factor_layer_can_freeze"] is False
    assert gate["BENCH-T05N_can_start"] is False
    assert gate["candidate_dataset_can_be_constructed"] is False
    assert gate["experiment_approval"] == "BLOCKED"
    assert not (ROOT / "CADMR-Bench/data/cadmr_bench_v27_core_144_candidate.json").exists()
    tasks = {item["task_id"]: item for item in load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]}
    assert tasks["BENCH-T05MR3"]["status"] in {"IN_PROGRESS", "COMPLETE"}
    if tasks.get("BENCH-T05MR7", {}).get("status") == "COMPLETE":
        assert tasks["BENCH-T05N"]["status"] in {"NOT_STARTED", "READY", "IN_PROGRESS", "COMPLETE"}
    else:
        assert "BENCH-T05N" not in tasks or tasks["BENCH-T05N"]["status"] == "NOT_STARTED"
    assert tasks["BENCH-T06"]["status"] == "NOT_STARTED"


def test_release_and_paper_state_match_locked_revision_required_gate():
    release = load_yaml(RELEASE / "release_plan.yaml")
    assert release["counterpart_followup_review_status"] == "LOCKED_COMPLETE"
    assert release["minor_temporal_review_status"] == "CONFIRMED"
    final_lock = FACTOR_REVIEW / "returns/final_counterpart_review/final_counterpart_lock_record.yaml"
    if final_lock.exists() and load_yaml(final_lock)["locked"] is True:
        assert release["confirmed_counterpart_count"] == 24
        assert release["remaining_counterpart_revision_count"] == 0
        assert release["counterpart_review_status"] == "COMPLETE"
    else:
        assert release["confirmed_counterpart_count"] == 21
        assert release["remaining_counterpart_revision_count"] == 3
        assert release["counterpart_review_status"] in {"REVISION_REQUIRED", "INCOMPLETE"}
    tasks = {item["task_id"]: item for item in load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]}
    mr7_applied = tasks.get("BENCH-T05MR7", {}).get("status") in {"IN_PROGRESS", "COMPLETE"}
    assert release["factor_layer_status"] == ("FROZEN" if mr7_applied else "NOT_FROZEN")
    assert release["factor_review_complete"] is mr7_applied
    assert release["human_review_complete"] is False
    assert release["candidate_dataset_status"] == "NOT_CREATED"
    assert release["experiment_approval"] == "BLOCKED"
    paper = load_yaml(ROOT / "writing/paper_state.yaml")
    assert paper["paper_status"] == "SECTION_DRAFTING"
    assert paper["overall_progress_percent"] == 20.5
    section = load_yaml(ROOT / "writing/sections/03_cadmr_bench/section_state.yaml")
    assert section["status"] == "TASK_DRAFTING"


def test_no_mr2_planning_revision_was_applied():
    manifest = load_yaml(FACTOR_REVIEW / "counterpart_followup_corrections/correction_manifest.yaml")
    for item in manifest["generated_artifacts"]:
        if item["path"].endswith("/release_plan.yaml"):
            continue
        assert digest(ROOT / item["path"]) == item["sha256"]
