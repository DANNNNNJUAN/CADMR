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
ARCHIVE = FACTOR_REVIEW / "returns/final_counterpart_review"
RETURN_ROOT = ROOT / "tmp/final_counterpart_review_return"
SOURCE_ZIP = FACTOR_REVIEW / "CADMR_Bench_v27_Final_Counterpart_Review.zip"
RETURN_ZIP = ROOT / "tmp/CADMR_Bench_v27_Final_Counterpart_Review_RETURN.zip"

SOURCE_ZIP_HASH = "c612015f6da4a6584d3238588cb1ca2306cdcb392df8487e7820ae08bc7be349"
RETURN_ZIP_HASH = "e175397a8e97f2a6317dfadaeb886df9088c7153b63f61adea631ce36b60f8f1"
FILE_HASHES = {
    "final_counterpart_review.csv": "6dc315aecb36ab4db425047b53f70022405b9c6a5316db0653d98363bcc773e1",
    "one_variable_review.csv": "8f73b5daa076a33ae587b6b67fd525ac080243c859d003eb3c5d40e8b389d18d",
    "probe_and_rubric_review.csv": "34d5c04e928675424ec4af8e6772698cad5b3429b4096ef1b85a2c1f72ee667b",
    "coverage_impact_review.csv": "aea1f90afbe588362afc1b5e14151d7d1d9ae2648005d3e4a132be7dd11fb171",
    "final_counterpart_review_manifest.yaml": "5a1d1b5aa4b3ed6bc11f58cc5d208fc69ca110d5076b1e3dfa73c1a6c0a9fdfb",
}
FILE_SIZES = {
    "final_counterpart_review.csv": 2247,
    "one_variable_review.csv": 2449,
    "probe_and_rubric_review.csv": 10036,
    "coverage_impact_review.csv": 812,
    "final_counterpart_review_manifest.yaml": 1891,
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


def test_task_is_registered_as_non_gating_final_review_lock():
    task = next(item for item in paper_workflow.TASKS if item.task_id == "BENCH-T05MR5")
    assert task.section_id == "03_cadmr_bench"
    assert task.title == "Final counterpart review return validation and lock"
    assert task.task_type == "HUMAN_REVIEW_LOCK"
    assert task.dependencies == ("BENCH-T05MR4",)
    assert task.human_approval_required is False
    assert task.auto_recommend is False
    assert task.task_type in paper_workflow.NON_GATING_TASK_TYPES


def test_source_and_return_zip_checksums_and_exact_members():
    assert digest(SOURCE_ZIP) == SOURCE_ZIP_HASH
    assert digest(RETURN_ZIP) == RETURN_ZIP_HASH
    with zipfile.ZipFile(RETURN_ZIP) as archive:
        assert archive.namelist() == [
            "final_counterpart_review.csv",
            "one_variable_review.csv",
            "probe_and_rubric_review.csv",
            "coverage_impact_review.csv",
        ]


def test_archived_return_and_supplied_files_are_byte_identical():
    assert (ARCHIVE / "CADMR_Bench_v27_Final_Counterpart_Review_RETURN.zip").read_bytes() == RETURN_ZIP.read_bytes()
    manifest = load_yaml(ARCHIVE / "final_counterpart_file_manifest.yaml")
    by_name = {item["path"]: item for item in manifest["supplied_files"]}
    for name, expected_hash in FILE_HASHES.items():
        assert (ARCHIVE / name).read_bytes() == (RETURN_ROOT / name).read_bytes()
        assert digest(ARCHIVE / name) == expected_hash
        assert (ARCHIVE / name).stat().st_size == FILE_SIZES[name]
        assert by_name[name]["sha256"] == expected_hash
        assert by_name[name]["byte_size"] == FILE_SIZES[name]


def test_validation_is_complete_error_free_and_non_mutating():
    report = load_json(ARCHIVE / "final_counterpart_validation_report.json")
    assert report["validation_status"] == "PASS"
    assert report["error_count"] == 0
    assert report["file_row_counts"] == {
        "final_counterpart_review.csv": 3,
        "one_variable_review.csv": 3,
        "probe_and_rubric_review.csv": 3,
        "coverage_impact_review.csv": 1,
    }
    assert report["total_completed_review_rows"] == 10
    assert report["expected_rows_exactly_once"] is True
    assert report["required_columns_present"] is True
    assert report["substantive_reviewer_fields_complete"] is True
    assert report["decision_enums_valid"] is True
    assert report["protected_evidence_fields_unchanged"] is True
    assert report["sealed_fields_introduced"] is False
    assert report["planning_artifacts_modified"] is False
    assert report["enrichment_added"] is False
    assert report["earlier_lock_verification"]["status"] == "PASS"


def test_exact_ten_row_confirmation_result():
    report = load_json(ARCHIVE / "final_counterpart_validation_report.json")
    assert report["decision_counts"] == {
        "CONFIRM": 10,
        "MINOR_REVISION": 0,
        "MAJOR_REVISION": 0,
        "REJECT": 0,
    }
    for name in [
        "final_counterpart_review.csv",
        "one_variable_review.csv",
        "probe_and_rubric_review.csv",
        "coverage_impact_review.csv",
    ]:
        assert all(row["reviewer_decision"] == "CONFIRM" for row in load_csv(ARCHIVE / name))


def test_kr07_kr08_and_kr23_are_exactly_confirmed():
    queue = {row["counterpart_id"]: row for row in load_csv(ARCHIVE / "confirmed_counterpart_queue.csv")}
    assert list(queue) == ["KR-07", "KR-08", "KR-23"]
    assert queue["KR-07"]["confirmation"] == "AUTHORIZED_SCOPE_PLACEHOLDER_DIM3_AND_RUBRIC"
    assert queue["KR-07"]["usage_state"] == "USABLE"
    assert queue["KR-08"]["confirmation"] == "VISIBLE_AUTHORIZED_EMAIL_PORTIONS_PLACEHOLDERS_REQUEST_AND_SECURE_PORTAL"
    assert queue["KR-08"]["usage_state"] == "USABLE"
    assert queue["KR-23"]["confirmation"] == "RELEVANT_VALID_CURRENT_LIMITED_RESTRICTED_CONSTRAINED_PARTIAL_ACTION"
    assert queue["KR-23"]["usage_state"] == "CONSTRAINED"
    assert all(row["status"] == "HUMAN_CONFIRMED_LOCKED" for row in queue.values())


def test_all_three_one_variable_classifications_are_confirmed():
    queue = load_csv(ARCHIVE / "confirmed_counterpart_queue.csv")
    assert all(row["one_variable_classification"] == "ONE_VARIABLE_WITH_DEPENDENT_FIELD_UPDATES" for row in queue)
    summary = load_yaml(ARCHIVE / "locked_final_counterpart_summary.yaml")
    assert set(summary["one_variable_confirmations"].values()) == {"ONE_VARIABLE_WITH_DEPENDENT_FIELD_UPDATES"}


def test_counterpart_completion_and_coverage_deficit_are_exact():
    summary = load_yaml(ARCHIVE / "locked_final_counterpart_summary.yaml")
    assert summary["final_counterpart_review_status"] == "LOCKED_COMPLETE"
    assert summary["counterpart_review_status"] == "COMPLETE"
    assert summary["confirmed_counterpart_count_cumulative"] == 24
    assert summary["remaining_counterpart_revision_count"] == 0
    assert summary["suspended_coverage"] == {
        "count": 17,
        "minimum": 18,
        "deficit": 1,
        "gate": "BLOCKED_BELOW_MINIMUM",
    }


def test_coverage_deficit_queue_is_non_executing_and_exact():
    deficit = load_yaml(ARCHIVE / "suspended_coverage_deficit.yaml")
    assert deficit["required_minimum"] == 18
    assert deficit["current_total"] == 17
    assert deficit["deficit"] == 1
    assert deficit["affected_category"] == "topic_reentry"
    assert deficit["trigger_family_count_before"] == 17
    assert deficit["trigger_family_count_after"] == 16
    assert deficit["removed_trigger_family"] == "availability of confirmed access instructions"
    assert deficit["cause"] == "human-confirmed KR-23 CONSTRAINED correction"
    assert deficit["status"] == "PENDING_OWNER_AUTHORIZATION"
    assert "Relabel KR-23 as SUSPENDED." in deficit["prohibited_actions"]


def test_formal_lock_and_manifest_are_complete():
    lock = load_yaml(ARCHIVE / "final_counterpart_lock_record.yaml")
    manifest = load_yaml(ARCHIVE / "final_counterpart_file_manifest.yaml")
    assert lock["validation_status"] == "PASS"
    assert lock["locked"] is True
    assert lock["lock_timestamp"]
    assert lock["source_review_zip_sha256"] == SOURCE_ZIP_HASH
    assert lock["return_zip_sha256"] == RETURN_ZIP_HASH
    assert lock["confirmed_counterpart_count"] == 24
    assert lock["remaining_counterpart_revision_count"] == 0
    assert lock["suspended_coverage_deficit"] == 1
    assert lock["factor_layer_frozen"] is False
    assert "immutable after this lock" in lock["statement"]
    assert manifest["locked"] is True
    assert manifest["lock_status"] == "LOCKED"
    assert manifest["reviewer_identifier_supplied"] is False


def test_mr4_planning_and_all_earlier_locks_remain_immutable():
    correction = load_yaml(FACTOR_REVIEW / "final_counterpart_corrections/correction_manifest.yaml")
    for item in correction["generated_artifacts"]:
        assert digest(ROOT / item["path"]) == item["sha256"]
    report = load_json(ARCHIVE / "final_counterpart_validation_report.json")
    for relative, expected in report["earlier_lock_verification"]["lock_record_hashes"].items():
        assert digest(ROOT / relative) == expected


def test_release_gates_dataset_tasks_and_progress_remain_closed():
    release = load_yaml(RELEASE / "release_plan.yaml")
    assert release["final_counterpart_review_status"] == "LOCKED_COMPLETE"
    assert release["counterpart_review_status"] == "COMPLETE"
    assert release["counterpart_review_locked"] is True
    assert release["confirmed_counterpart_count"] == 24
    assert release["remaining_counterpart_revision_count"] == 0
    tasks = {item["task_id"]: item for item in load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]}
    if tasks.get("BENCH-T05MR7", {}).get("status") in {"IN_PROGRESS", "COMPLETE"}:
        assert release["suspended_coverage_status"] == "SATISFIED"
    elif tasks.get("BENCH-T05MR6", {}).get("status") in {"IN_PROGRESS", "COMPLETE"}:
        assert release["suspended_coverage_status"] == "BLOCKED_PENDING_HUMAN_SELECTION"
    else:
        assert release["suspended_coverage_status"] == "BLOCKED_BELOW_MINIMUM"
    mr7_applied = tasks.get("BENCH-T05MR7", {}).get("status") in {"IN_PROGRESS", "COMPLETE"}
    assert release["suspended_coverage_count"] == (18 if mr7_applied else 17)
    assert release["suspended_coverage_minimum"] == 18
    assert release["suspended_coverage_deficit"] == (0 if mr7_applied else 1)
    assert release["factor_layer_status"] == ("FROZEN" if mr7_applied else "NOT_FROZEN")
    assert release["factor_review_complete"] is mr7_applied
    assert release["human_review_complete"] is False
    assert release["candidate_dataset_status"] == "NOT_CREATED"
    assert release["experiment_approval"] == "BLOCKED"
    assert not (ROOT / "CADMR-Bench/data/cadmr_bench_v27_core_144_candidate.json").exists()
    assert tasks["BENCH-T05MR5"]["status"] in {"IN_PROGRESS", "COMPLETE"}
    if mr7_applied:
        assert tasks["BENCH-T05N"]["status"] in {"NOT_STARTED", "READY", "IN_PROGRESS", "COMPLETE"}
    else:
        assert "BENCH-T05N" not in tasks or tasks["BENCH-T05N"]["status"] == "NOT_STARTED"
    assert tasks["BENCH-T06"]["status"] == "NOT_STARTED"
    paper = load_yaml(ROOT / "writing/paper_state.yaml")
    assert paper["paper_status"] == "SECTION_DRAFTING"
    assert paper["overall_progress_percent"] == 20.5
