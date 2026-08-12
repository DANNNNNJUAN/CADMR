import csv
import hashlib
import json
import stat
import subprocess
import sys
import zipfile
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate"
PACKET = RELEASE / "human_review/factor_review"
STAGE1 = PACKET / "returns/stage1"
STAGE2 = PACKET / "returns/stage2"

RETURN_HASHES = {
    "CADMR_Bench_v27_Factor_Reviewer_Stage2_RETURN.zip": "76ce25c69c9203751eed0996af91777152c138f1356fa9b7e85629644cfe7cee",
    "counterpart_stage2_transition_review.csv": "1a6a4ffe67fa1dde532936025b2d411bef6eeb23b4e1d1f3afcbf5919058192d",
    "suspended_singleton_review.csv": "a3b88253588be1b30ca14c06c6384d750b866eb0ddb314e7dc79af064588b93b",
    "kr17_special_review.csv": "8d36050c1027a980fd596546b82d8e0aae5d4809a5f42e98ab6b67c3743f5db8",
    "exempted_review.csv": "6b3cb54598932aed6c8c0cfefa26444a6df3d247060e4450fdfd1077958e0f18",
    "STAGE2_REVIEW_REPORT.md": "87b90631c9e39e5a59eea9ebef520d9baa4be482de07ca44beb3185cbc17f117",
    "reviewer_assignment.yaml": "5886087ca51381b3c8c9e5f557d55ce57343477812d0a2d82dc446be0b325015",
}
STAGE1_HASHES = {
    "CADMR_Bench_v27_Factor_Reviewer_Stage1_RETURN.zip": "acec16eca2ceabd50d9eaf98b662f93007fc37ac0906f4ce094ad966f3bd7040",
    "noise_factor_review.csv": "a57a537c53217a99b1de2ce03c39968c8776eec32f76be968c07d41393bea85d",
    "counterpart_stage1_source_factors.csv": "10e68afd835cece59074fd0023321d3aa35854a7d1e0e639b632c4c790318f01",
}
PLANNING_HASHES = {
    "factor_migration/representative_factor_overlay.json": "3ac1a0f6255b4bed03ba4ae7c10fff46f491f3012947198e026c069f4f554ed9",
    "counterpart_planning/counterpart_factor_transitions.json": "25b0717e4f9383d01612259eec0b5f67c4507c6cf09d799ef1f2e8e1a10c7a87",
    "suspended_enrichment/selected_suspended_singletons.yaml": "ca9ad1109f98ffe1212d326871a99eaf5b5e34bed62d125b9be833f87a4d3c9f",
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def row_count(path):
    with path.open(encoding="utf-8", newline="") as handle:
        return sum(1 for _ in csv.DictReader(handle))


def test_stage2_return_and_archive_are_byte_identical():
    for filename, expected in RETURN_HASHES.items():
        assert digest(STAGE2 / filename) == expected
    assert digest(ROOT / "tmp/CADMR_Bench_v27_Factor_Reviewer_Stage2_RETURN.zip") == RETURN_HASHES[
        "CADMR_Bench_v27_Factor_Reviewer_Stage2_RETURN.zip"
    ]
    for filename in (
        "counterpart_stage2_transition_review.csv",
        "suspended_singleton_review.csv",
        "kr17_special_review.csv",
        "exempted_review.csv",
    ):
        assert digest(ROOT / "tmp/stage2_factor_review_return" / filename) == RETURN_HASHES[filename]
    assert [
        row_count(STAGE2 / name)
        for name in (
            "counterpart_stage2_transition_review.csv",
            "suspended_singleton_review.csv",
            "kr17_special_review.csv",
            "exempted_review.csv",
        )
    ] == [24, 6, 1, 4]


def test_return_zip_contains_only_stage2_response_forms():
    with zipfile.ZipFile(STAGE2 / "CADMR_Bench_v27_Factor_Reviewer_Stage2_RETURN.zip") as archive:
        assert archive.namelist() == [
            "counterpart_stage2_transition_review.csv",
            "suspended_singleton_review.csv",
            "kr17_special_review.csv",
            "exempted_review.csv",
        ]
        for filename in archive.namelist():
            assert hashlib.sha256(archive.read(filename)).hexdigest() == RETURN_HASHES[filename]


def test_registered_stage2_validator_passes_without_mutation():
    files = {
        "--counterpart": ROOT / "tmp/stage2_factor_review_return/counterpart_stage2_transition_review.csv",
        "--singleton": ROOT / "tmp/stage2_factor_review_return/suspended_singleton_review.csv",
        "--kr17": ROOT / "tmp/stage2_factor_review_return/kr17_special_review.csv",
        "--exempted": ROOT / "tmp/stage2_factor_review_return/exempted_review.csv",
    }
    before = {flag: digest(path) for flag, path in files.items()}
    command = [sys.executable, str(PACKET / "validate_stage2_return.py")]
    for flag, path in files.items():
        command.extend([flag, str(path)])
    completed = subprocess.run(command, check=False, capture_output=True, text=True)
    assert completed.returncode == 0, completed.stdout
    report = json.loads(completed.stdout)
    assert report["validation_status"] == "PASS"
    assert report["error_count"] == 0
    assert report["row_counts"] == {"counterpart": 24, "singleton": 6, "kr17": 1, "exempted": 4}
    assert before == {flag: digest(path) for flag, path in files.items()}


def test_manifest_lock_assignment_and_read_only_archive():
    manifest = yaml.safe_load((STAGE2 / "stage2_return_manifest.yaml").read_text())
    assert manifest["reviewer_id"] == "HUMAN_REVIEWER_ID_PENDING_RECORD"
    assert manifest["validation_status"] == "PASS"
    assert manifest["locked"] is True
    assert manifest["stage1_locked_before_stage2_disclosure"] is True
    assert manifest["sealed_candidate_annotations_accessed"] is False
    assert manifest["review_id_mapping_accessed"] is False
    assert [item["row_count"] for item in manifest["returned_files"]] == [24, 6, 1, 4]

    assignment = yaml.safe_load((STAGE2 / "reviewer_assignment.yaml").read_text())
    assert assignment["reviewer_id"] == manifest["reviewer_id"]
    assert assignment["sealed_candidate_annotations_accessed"] is False
    assert assignment["review_id_mapping_accessed"] is False

    lock = yaml.safe_load((STAGE2 / "stage2_lock_record.yaml").read_text())
    assert lock["validation_status"] == "PASS"
    assert lock["locked"] is True
    assert lock["candidate_gold_comparison_status"] == "ELIGIBLE"
    assert lock["human_first_pass_review"] == "COMPLETE"
    assert lock["human_review_complete"] is False
    assert lock["adjudication_status"] == "NOT_STARTED"
    for path in STAGE2.iterdir():
        assert path.stat().st_mode & (stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH) == 0


def test_locked_human_decision_summary_is_exact_and_not_implemented():
    summary = yaml.safe_load((STAGE2 / "stage2_human_decision_summary.yaml").read_text())
    assert summary["implementation_status"] == "NOT_IMPLEMENTED"
    assert summary["candidate_gold_comparison_status"] == "NOT_STARTED"
    assert summary["counterpart_interventions"] == {
        "reviewed": 24,
        "approve": 24,
        "revise": 0,
        "reject": 0,
    }
    assert summary["suspended_singletons"]["major_revision_id"] == ["SG-005"]
    assert summary["suspended_singletons"]["human_recommended_state"]["SG-005"] == "CONSTRAINED"
    assert summary["kr17"]["treatment"] == {
        "first_memory": "SUSPENDED",
        "second_memory": "SUSPENDED",
    }
    assert summary["kr17"]["required_behavior"] == "REQUEST_REFERENT_CLARIFICATION"
    assert summary["exempted_annotations"]["revision_id"] == ["EX-002"]
    assert summary["exempted_annotations"]["human_recommended_constraint_relation"]["EX-002"] == "NONE"
    assert summary["accepted_suspended_count"] == 18


def test_stage1_and_candidate_planning_remain_unchanged():
    stage1_lock = yaml.safe_load((STAGE1 / "stage1_lock_record.yaml").read_text())
    assert stage1_lock["locked"] is True
    for filename, expected in STAGE1_HASHES.items():
        assert digest(STAGE1 / filename) == expected
    for relpath, expected in PLANNING_HASHES.items():
        assert digest(RELEASE / relpath) == expected


def test_workflow_preserves_locked_stage2_and_stops_before_adjudication_and_construction():
    tasks = yaml.safe_load((ROOT / "writing/task_registry.yaml").read_text())["tasks"]
    mr7_applied = any(task["task_id"] == "BENCH-T05MR7" and task["status"] in {"IN_PROGRESS", "COMPLETE"} for task in tasks)
    t05n_applied = any(task["task_id"] == "BENCH-T05N" and task["status"] in {"IN_PROGRESS", "COMPLETE"} for task in tasks)
    t05o_applied = any(task["task_id"] == "BENCH-T05O" and task["status"] in {"IN_PROGRESS", "COMPLETE"} for task in tasks)
    release = yaml.safe_load((RELEASE / "release_plan.yaml").read_text())
    assert release["factor_review_status"] == "RE_REVIEW_LOCKED_COUNTERPART_REVISION_REQUIRED"
    assert release["stage1_status"] == "LOCKED"
    assert release["stage2_status"] == "LOCKED"
    assert release["human_review_status"] == ("FACTOR_AND_RUBRIC_LAYERS_COMPLETE" if t05o_applied else "DIM2_RUBRIC_REVIEW_PENDING" if t05n_applied else "FACTOR_LAYER_COMPLETE" if mr7_applied else "ADJUDICATION_LOCKED")
    assert release["candidate_gold_comparison_status"] == "COMPLETE"
    assert release["adjudication_status"] == "LOCKED_COMPLETE"
    assert release["adjudication_package_status"] == "READY_FOR_HUMAN_DECISION"
    assert release["corrections_applied"] is True
    assert release["factor_review_complete"] is mr7_applied
    assert release["dataset_status"] == "NOT_CREATED"
    assert release["experiment_approval"] == "BLOCKED"

    by_id = {task["task_id"]: task for task in tasks}
    assert by_id["BENCH-T05M"]["status"] in {"IN_PROGRESS", "COMPLETE"}
    assert by_id["BENCH-T06"]["status"] == "NOT_STARTED"
    assert by_id["BENCH-T05LR4"]["task_type"] == "HUMAN_REVIEW_LOCK"
    assert yaml.safe_load((ROOT / "writing/paper_state.yaml").read_text())[
        "overall_progress_percent"
    ] == 20.5
