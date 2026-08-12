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
ARCHIVE = FACTOR_REVIEW / "returns/re_review"
RETURN_DIR = ROOT / "tmp/factor_re_review_return"
SOURCE_ZIP = FACTOR_REVIEW / "CADMR_Bench_v27_Factor_ReReview.zip"
RETURN_ZIP = ROOT / "tmp/CADMR_Bench_v27_Factor_ReReview_RETURN.zip"

EXPECTED_HASHES = {
    "factor_re_review.csv": "7373300ee8a1a42bf8a823d3019b70c6bd016e5da1a4029db2742dd4131d43a4",
    "usage_state_re_review.csv": "3084f0e7eaa9bf77b2391143243d03033607312c76b58d31e30d1316aa85e262",
    "counterpart_re_review.csv": "ef5367cc7b1a9bce8d030e9f0fc7dd7349b6b99fce25e3f66b0cebc3b4b75978",
    "case_design_re_review.csv": "8feb234eaa35c7e6127088d63f9dfd7e1780aae4d48297769539db6ae5f97905",
    "mandatory_items_re_review.csv": "f142bc3176b31c19cdc524ca8a9c985571f78497f9af9d27770a1f18373bdbfc",
}
EXPECTED_SIZES = {
    "factor_re_review.csv": 22589,
    "usage_state_re_review.csv": 22439,
    "counterpart_re_review.csv": 35777,
    "case_design_re_review.csv": 17293,
    "mandatory_items_re_review.csv": 3447,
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


def test_task_is_registered_as_non_gating_human_review_lock():
    task = next(item for item in paper_workflow.TASKS if item.task_id == "BENCH-T05MR1")
    assert task.title == "Targeted re-review return validation and lock"
    assert task.task_type == "HUMAN_REVIEW_LOCK"
    assert task.dependencies == ("BENCH-T05M",)
    assert task.auto_recommend is False
    assert task.human_approval_required is False
    assert task.task_type in paper_workflow.NON_GATING_TASK_TYPES


def test_source_and_return_zip_hashes_and_exact_members():
    assert digest(SOURCE_ZIP) == "82a03f09b0839950a446dc0906d65ab564a523170b2b228404a2dc25fc59a248"
    assert digest(RETURN_ZIP) == "65e7bf1b52200d7d6724f86bb3623f3d1d7e9416eb0a9bf006c6e5e7e092b250"
    with zipfile.ZipFile(RETURN_ZIP) as archive:
        assert archive.namelist() == list(EXPECTED_HASHES)
        assert all(archive.read(name) == (RETURN_DIR / name).read_bytes() for name in EXPECTED_HASHES)


def test_all_five_csv_hashes_sizes_and_archive_bytes_are_exact():
    for name, expected in EXPECTED_HASHES.items():
        source = RETURN_DIR / name
        archived = ARCHIVE / name
        assert digest(source) == digest(archived) == expected
        assert source.stat().st_size == archived.stat().st_size == EXPECTED_SIZES[name]
        assert source.read_bytes() == archived.read_bytes()
    assert (ARCHIVE / "Factor_ReReview_Report.md").read_bytes() == (
        RETURN_DIR / "Factor_ReReview_Report.md"
    ).read_bytes()
    assert (ARCHIVE / "factor_re_review_manifest.yaml").read_bytes() == (
        RETURN_DIR / "factor_re_review_manifest.yaml"
    ).read_bytes()


def test_validation_is_complete_and_error_free():
    report = load_json(ARCHIVE / "re_review_validation_report.json")
    assert report["validation_status"] == "PASS"
    assert report["error_count"] == 0
    assert report["completeness"]["targeted_reviewed"] == 41
    assert report["completeness"]["counterparts_reviewed"] == 24
    assert report["protected_source_fields_unchanged"] is True
    assert report["sealed_fields_introduced"] is False
    assert report["corrections_applied"] is False
    assert report["immutable_source_verification"]["status"] == "PASS"


def test_exact_targeted_and_counterpart_decision_distributions():
    summary = load_yaml(ARCHIVE / "locked_re_review_summary.yaml")
    assert summary["targeted_items"] == {
        "reviewed": 41,
        "CONFIRM": 41,
        "MINOR_REVISION": 0,
        "MAJOR_REVISION": 0,
        "REJECT": 0,
    }
    assert summary["counterparts"] == {
        "reviewed": 24,
        "CONFIRM": 10,
        "MINOR_REVISION": 5,
        "MAJOR_REVISION": 9,
        "REJECT": 0,
    }
    assert summary["overall"] == {
        "CONFIRM": 51,
        "MINOR_REVISION": 5,
        "MAJOR_REVISION": 9,
        "REJECT": 0,
    }
    assert summary["mandatory_items_confirmed"] == ["SG-005", "KR-17", "EX-002"]


def test_exact_minor_revision_queue_and_temporal_issue():
    rows = load_csv(ARCHIVE / "minor_counterpart_correction_queue.csv")
    assert [row["counterpart_id"] for row in rows] == ["KR-17", "KR-18", "KR-19", "KR-20", "KR-24"]
    assert all(row["locked_reviewer_decision"] == "MINOR_REVISION" for row in rows)
    assert all("UNCERTAIN" in row["affected_memories"] for row in rows)
    assert all("NOT_ASSESSED" in row["affected_memories"] for row in rows)
    assert all(row["status"] == "MINOR_TEMPORAL_REMEDIATION_PENDING_AUTHORIZATION" for row in rows)


def test_exact_major_revision_queue_and_missing_evidence():
    rows = load_csv(ARCHIVE / "major_counterpart_remediation_queue.csv")
    expected = ["KR-04", "KR-05", "KR-07", "KR-08", "KR-13", "KR-14", "KR-21", "KR-22", "KR-23"]
    assert [row["counterpart_id"] for row in rows] == expected
    assert all(row["locked_reviewer_decision"] == "MAJOR_REVISION" for row in rows)
    assert all(json.loads(row["missing_review_evidence"]) for row in rows)
    assert all(json.loads(row["existing_internal_content"])["classification"] == "PARTIAL_PLANNING_DESCRIPTIONS_PRESENT" for row in rows)
    assert all(row["intervention_redesign_currently_justified"] == "False" for row in rows)
    assert all(row["required_follow_up_review"] == "True" for row in rows)
    assert all(row["status"] == "MAJOR_EVIDENCE_REMEDIATION_PENDING_AUTHORIZATION" for row in rows)


def test_lock_record_manifest_and_immutable_statement():
    lock = load_yaml(ARCHIVE / "re_review_lock_record.yaml")
    manifest = load_yaml(ARCHIVE / "re_review_file_manifest.yaml")
    assert lock["validation_status"] == "PASS"
    assert lock["locked"] is True
    assert lock["lock_timestamp"] == "2026-07-30T23:03:58Z"
    assert lock["reviewer_id"] == "HUMAN_REVIEWER_ID_PENDING_RECORD"
    assert "immutable after this lock" in lock["statement"]
    assert manifest["locked"] is True
    assert manifest["lock_status"] == "LOCKED"
    assert manifest["row_counts"] == {
        "factor_re_review.csv": 15,
        "usage_state_re_review.csv": 14,
        "counterpart_re_review.csv": 24,
        "case_design_re_review.csv": 9,
        "mandatory_items_re_review.csv": 3,
    }
    assert manifest["minor_revision_count"] == 5
    assert manifest["major_revision_count"] == 9
    assert manifest["factor_review_complete"] is False
    assert manifest["counterpart_review_resolved"] is False


def test_queues_and_factor_freeze_gate_remain_non_executing():
    assert len(load_csv(ARCHIVE / "confirmed_correction_queue.csv")) == 41
    assert len(load_csv(ARCHIVE / "minor_counterpart_correction_queue.csv")) == 5
    assert len(load_csv(ARCHIVE / "major_counterpart_remediation_queue.csv")) == 9
    gate = load_yaml(ARCHIVE / "factor_layer_freeze_gate.yaml")
    assert gate["corrected_items_confirmed"] == 41
    assert gate["factor_layer_can_freeze"] is False
    assert gate["factor_layer_status"] == "NOT_FROZEN"
    assert gate["BENCH-T05N_can_start"] is False


def test_no_planning_correction_dataset_or_experiment_was_applied():
    correction_manifest = load_yaml(FACTOR_REVIEW / "corrections/correction_manifest.yaml")
    for item in correction_manifest["modified_planning_artifacts"]:
        assert digest(ROOT / item["path"]) == item["sha256"]
    assert not (ROOT / "CADMR-Bench/data/cadmr_bench_v27_core_144_candidate.json").exists()
    release = load_yaml(RELEASE / "release_plan.yaml")
    assert release["targeted_re_review_status"] == "LOCKED_COMPLETE"
    assert release["corrected_factor_items_status"] == "CONFIRMED"
    assert release["counterpart_review_status"] in {"REVISION_REQUIRED", "INCOMPLETE", "COMPLETE"}
    tasks = {item["task_id"]: item for item in load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]}
    mr7_applied = tasks.get("BENCH-T05MR7", {}).get("status") in {"IN_PROGRESS", "COMPLETE"}
    assert release["factor_layer_status"] == ("FROZEN" if mr7_applied else "NOT_FROZEN")
    assert release["factor_review_complete"] is mr7_applied
    assert release["human_review_complete"] is False
    assert release["candidate_dataset_status"] == "NOT_CREATED"
    assert release["experiment_approval"] == "BLOCKED"


def test_workflow_tasks_and_progress_remain_closed():
    tasks = load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]
    by_id = {task["task_id"]: task for task in tasks}
    assert by_id["BENCH-T05M"]["status"] == "COMPLETE"
    assert by_id["BENCH-T05MR1"]["status"] in {"IN_PROGRESS", "COMPLETE"}
    assert by_id["BENCH-T05N"]["status"] in {"IN_PROGRESS", "COMPLETE"}
    assert by_id["BENCH-T05MR7"]["status"] == "COMPLETE"
    assert by_id["BENCH-T06"]["status"] == "NOT_STARTED"
    paper = load_yaml(ROOT / "writing/paper_state.yaml")
    assert paper["paper_status"] == "SECTION_DRAFTING"
    assert paper["overall_progress_percent"] == 20.5
    section = load_yaml(ROOT / "writing/sections/03_cadmr_bench/section_state.yaml")
    assert section["status"] == "TASK_DRAFTING"
