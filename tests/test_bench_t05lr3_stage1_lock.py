import csv
import hashlib
import json
import stat
import zipfile
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate"
PACKET = RELEASE / "human_review/factor_review"
ARCHIVE = PACKET / "returns/stage1"

EXPECTED_HASHES = {
    "CADMR_Bench_v27_Factor_Reviewer_Stage1_RETURN.zip": "acec16eca2ceabd50d9eaf98b662f93007fc37ac0906f4ce094ad966f3bd7040",
    "noise_factor_review.csv": "a57a537c53217a99b1de2ce03c39968c8776eec32f76be968c07d41393bea85d",
    "counterpart_stage1_source_factors.csv": "10e68afd835cece59074fd0023321d3aa35854a7d1e0e639b632c4c790318f01",
    "STAGE1_REVIEW_REPORT.md": "9e92ca6a0335e0ee8d190af636d8f44819644e6f8bd8d7e88a364718c45a7e15",
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def row_count(path):
    with path.open(encoding="utf-8", newline="") as handle:
        return sum(1 for _ in csv.DictReader(handle))


def test_authoritative_return_is_archived_byte_for_byte():
    for filename, expected in EXPECTED_HASHES.items():
        assert digest(ARCHIVE / filename) == expected
    assert digest(ROOT / "tmp/CADMR_Bench_v27_Factor_Reviewer_Stage1_RETURN.zip") == EXPECTED_HASHES[
        "CADMR_Bench_v27_Factor_Reviewer_Stage1_RETURN.zip"
    ]
    assert digest(ROOT / "tmp/stage1_factor_review_return/noise_factor_review.csv") == EXPECTED_HASHES[
        "noise_factor_review.csv"
    ]
    assert digest(ROOT / "tmp/stage1_factor_review_return/counterpart_stage1_source_factors.csv") == EXPECTED_HASHES[
        "counterpart_stage1_source_factors.csv"
    ]
    assert row_count(ARCHIVE / "noise_factor_review.csv") == 60
    assert row_count(ARCHIVE / "counterpart_stage1_source_factors.csv") == 24
    for path in ARCHIVE.iterdir():
        assert path.stat().st_mode & (stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH) == 0


def test_return_zip_has_only_the_two_locked_csvs():
    with zipfile.ZipFile(ARCHIVE / "CADMR_Bench_v27_Factor_Reviewer_Stage1_RETURN.zip") as archive:
        assert archive.namelist() == [
            "noise_factor_review.csv",
            "counterpart_stage1_source_factors.csv",
        ]
        assert hashlib.sha256(archive.read("noise_factor_review.csv")).hexdigest() == EXPECTED_HASHES[
            "noise_factor_review.csv"
        ]
        assert hashlib.sha256(archive.read("counterpart_stage1_source_factors.csv")).hexdigest() == EXPECTED_HASHES[
            "counterpart_stage1_source_factors.csv"
        ]


def test_manifest_validation_and_lock_records_are_complete():
    manifest = yaml.safe_load((ARCHIVE / "stage1_return_manifest.yaml").read_text())
    assert manifest["release_id"] == "cadmr_bench_v27_core_144_candidate"
    assert manifest["reviewer_id"] == "HUMAN_REVIEWER_ID_PENDING_RECORD"
    assert manifest["validation_status"] == "PASS"
    assert manifest["lock_status"] == "LOCKED"
    assert manifest["locked"] is True
    assert manifest["stage2_disclosed_before_return"] is False
    assert manifest["sealed_candidate_annotations_accessed_by_lock_task"] is False
    assert [item["row_count"] for item in manifest["returned_files"]] == [60, 24]

    validation = json.loads((ARCHIVE / "stage1_validation_report.json").read_text())
    assert validation["validation_status"] == "PASS"
    assert validation["error_count"] == 0
    assert validation["non_mutating"] is True
    assert validation["checks"]["candidate_gold_fields"] == "PASS_NONE_FOUND"
    assert validation["checks"]["sealed_material_accessed"] == "NO"

    lock = yaml.safe_load((ARCHIVE / "stage1_lock_record.yaml").read_text())
    assert lock["validation_status"] == "PASS"
    assert lock["locked"] is True
    assert lock["stage2_distribution_status"] == "ELIGIBLE_FOR_DISTRIBUTION"
    assert lock["human_review_complete"] is False
    assert lock["noise_factor_review_sha256"] == EXPECTED_HASHES["noise_factor_review.csv"]
    assert lock["counterpart_source_review_sha256"] == EXPECTED_HASHES[
        "counterpart_stage1_source_factors.csv"
    ]


def test_stage2_integrity_is_verified_without_sealed_files():
    stage2 = ROOT / "CADMR_Bench_v27_Factor_Reviewer_Stage2.zip"
    assert digest(stage2) == "675bd2a6d595d731a6beb4a0b5ccc53473a0c22e62f901fd9f8908245ee0260c"
    with zipfile.ZipFile(stage2) as archive:
        assert archive.namelist() == [
            "reviewer_instructions_stage2.md",
            "counterpart_stage2_transition_review.csv",
            "suspended_singleton_review.csv",
            "kr17_special_review.csv",
            "exempted_review.csv",
            "review_schema.json",
            "acceptance_policy.md",
            "stage2_return_instructions.md",
        ]
        assert "sealed_candidate_annotations.json" not in archive.namelist()
        assert "review_id_mapping.json" not in archive.namelist()


def test_review_and_experiment_gates_are_not_overadvanced():
    tasks = yaml.safe_load((ROOT / "writing/task_registry.yaml").read_text())["tasks"]
    mr7_applied = any(task["task_id"] == "BENCH-T05MR7" and task["status"] in {"IN_PROGRESS", "COMPLETE"} for task in tasks)
    t05n_applied = any(task["task_id"] == "BENCH-T05N" and task["status"] in {"IN_PROGRESS", "COMPLETE"} for task in tasks)
    t05o_applied = any(task["task_id"] == "BENCH-T05O" and task["status"] in {"IN_PROGRESS", "COMPLETE"} for task in tasks)
    release = yaml.safe_load((RELEASE / "release_plan.yaml").read_text())
    assert release["factor_review_status"] == "RE_REVIEW_LOCKED_COUNTERPART_REVISION_REQUIRED"
    assert release["stage1_status"] == "LOCKED"
    assert release["stage2_status"] == "LOCKED"
    assert release["human_review_status"] == ("FACTOR_AND_RUBRIC_LAYERS_COMPLETE" if t05o_applied else "DIM2_RUBRIC_REVIEW_PENDING" if t05n_applied else "FACTOR_LAYER_COMPLETE" if mr7_applied else "ADJUDICATION_LOCKED")
    assert release["dataset_status"] == "NOT_CREATED"
    assert release["experiment_approval"] == "BLOCKED"

    task_by_id = {task["task_id"]: task for task in tasks}
    assert task_by_id["BENCH-T05M"]["status"] in {"IN_PROGRESS", "COMPLETE"}
    assert task_by_id["BENCH-T06"]["status"] == "NOT_STARTED"
    assert task_by_id["BENCH-T05LR3"]["task_type"] == "HUMAN_REVIEW_LOCK"
    assert yaml.safe_load((ROOT / "writing/paper_state.yaml").read_text())[
        "overall_progress_percent"
    ] == 20.5
