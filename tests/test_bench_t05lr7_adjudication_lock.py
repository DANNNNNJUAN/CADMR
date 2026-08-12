import csv
import hashlib
import json
import stat
import subprocess
import sys
import zipfile
from collections import Counter
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate"
FACTOR_REVIEW = RELEASE / "human_review/factor_review"
ARCHIVE = FACTOR_REVIEW / "returns/adjudication"
STAGE1 = FACTOR_REVIEW / "returns/stage1"
STAGE2 = FACTOR_REVIEW / "returns/stage2"

SOURCE_ZIP_HASH = "8b0e0c655d5b99b7b7a11a9fa74fd559eece430b9226fa43e086ad5b3aa0510d"
RETURN_ZIP_HASH = "13219311ea083774a822007a12cca34f0bd648b5f32615ecbe6384cfbd2f040d"
CSV_HASHES = {
    "schema_decisions.csv": "929a7f3884fccee2c5569fdb8162e55aae0cf60e70d075917cc0fe7ae0da6d6b",
    "mandatory_items.csv": "9ab43e7a7feef90f7e66f24b7dd0f99313f16a1ecd65f9168cd92036533b1132",
    "usage_state_adjudication.csv": "29d8065ed697025eb7e0f7b4d6078dc1298fff28a9a21ab61197110ce94cb6d6",
    "factor_adjudication.csv": "87d319d6f0dff4eac011549122d7a37edc8bfd6cb2db0c607d00ad6a839ed352",
    "counterpart_impact_adjudication.csv": "d7d296e2d02ef77cdb2a869b2a493057f3bb68999dbc79104a3d1fbfb5ca1c49",
    "case_design_adjudication.csv": "b3488065394829eca36ebee1763656d456c8ea58c1f078c2e2770227c9b0a54e",
    "final_adjudication_summary.csv": "69144ed9f54161735d0a32631d717608ca5adefe5a53dbfcf2a26774e2840396",
}
OTHER_RETURN_HASHES = {
    "CADMR_Bench_v27_Adjudication_Report.html": "67afebd2ab707517ea071b9735475d115956f38dc7154bd929bc2206c82f0e0e",
    "adjudication_return_manifest.yaml": "f3830588327abcade6aa0506acd1ec8c631159b7c5f5c60aab19b0eab1427c9b",
    "reviewer_assignment.yaml": "4705299bae9b1e31351ec21aae27cb2d297a843a64170fbd8eb15f30695d6837",
}
EXPECTED_ARCHIVE_FILES = {
    "CADMR_Bench_v27_Adjudication_RETURN.zip",
    *CSV_HASHES,
    *OTHER_RETURN_HASHES,
    "adjudication_validation_report.json",
    "adjudication_lock_record.yaml",
    "locked_decision_summary.yaml",
    "adjudication_file_manifest.yaml",
    "README_LOCKED.md",
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def test_source_and_return_zips_are_exact_and_return_members_are_allowlisted():
    assert digest(ROOT / "CADMR_Bench_v27_Adjudication_Package.zip") == SOURCE_ZIP_HASH
    assert digest(ROOT / "tmp/CADMR_Bench_v27_Adjudication_RETURN.zip") == RETURN_ZIP_HASH
    with zipfile.ZipFile(ROOT / "tmp/CADMR_Bench_v27_Adjudication_RETURN.zip") as archive:
        assert archive.namelist() == list(CSV_HASHES)
        for filename, expected in CSV_HASHES.items():
            assert hashlib.sha256(archive.read(filename)).hexdigest() == expected


def test_registered_validator_passes_without_mutating_return():
    protected = [ROOT / "tmp/CADMR_Bench_v27_Adjudication_RETURN.zip"] + [
        ROOT / "tmp/adjudication_return" / filename
        for filename in [*CSV_HASHES, *OTHER_RETURN_HASHES]
    ]
    before = {path: digest(path) for path in protected}
    completed = subprocess.run(
        [sys.executable, str(FACTOR_REVIEW / "validate_adjudication_return.py")],
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stdout
    report = json.loads(completed.stdout)
    assert report["validation_status"] == "PASS"
    assert report["error_count"] == 0
    assert report["non_mutating"] is True
    assert report["protected_fields_unchanged"] is True
    assert report["html_report_structure"] == "PASS"
    assert report["html_report_browser_visual_check"] == "NOT_AVAILABLE_NON_BLOCKING"
    assert before == {path: digest(path) for path in protected}


def test_archive_is_complete_byte_identical_and_read_only():
    assert {path.name for path in ARCHIVE.iterdir() if path.is_file()} == EXPECTED_ARCHIVE_FILES
    assert digest(ARCHIVE / "CADMR_Bench_v27_Adjudication_RETURN.zip") == RETURN_ZIP_HASH
    for filename, expected in {**CSV_HASHES, **OTHER_RETURN_HASHES}.items():
        assert digest(ARCHIVE / filename) == expected
        assert digest(ARCHIVE / filename) == digest(ROOT / "tmp/adjudication_return" / filename)
    for path in ARCHIVE.iterdir():
        assert path.stat().st_mode & (stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH) == 0


def test_manifest_and_lock_record_capture_exact_provenance():
    manifest = yaml.safe_load((ARCHIVE / "adjudication_file_manifest.yaml").read_text())
    assert manifest["source_adjudication_package"]["sha256"] == SOURCE_ZIP_HASH
    assert manifest["return_zip"]["sha256"] == RETURN_ZIP_HASH
    assert manifest["return_zip"]["members"] == list(CSV_HASHES)
    assert manifest["reviewer_id"] == "HUMAN_REVIEWER_ID_PENDING_RECORD"
    assert manifest["validation_status"] == "PASS"
    assert manifest["locked"] is True
    assert manifest["corrections_applied"] is False
    assert manifest["re_review_required_count"] == 41
    assert {item["path"] for item in manifest["returned_files"]} == {
        "CADMR_Bench_v27_Adjudication_RETURN.zip",
        *CSV_HASHES,
        *OTHER_RETURN_HASHES,
    }

    lock = yaml.safe_load((ARCHIVE / "adjudication_lock_record.yaml").read_text())
    assert lock["validation_status"] == "PASS"
    assert lock["locked"] is True
    assert lock["lock_timestamp"] == "2026-07-30T22:05:32Z"
    assert lock["reviewer_id"] == "HUMAN_REVIEWER_ID_PENDING_RECORD"
    assert lock["adjudication_status"] == "LOCKED_COMPLETE"
    assert lock["correction_authorization_status"] == "ELIGIBLE"
    assert lock["corrections_applied"] is False
    assert lock["factor_review_complete"] is False
    assert lock["re_review_required"] is True
    assert lock["re_review_item_count"] == 41
    assert lock["html_report_browser_visual_check"] == "NOT_AVAILABLE_NON_BLOCKING"
    assert "must not replace or edit the locked adjudication return" in lock["immutability_statement"]


def test_decision_distribution_and_global_decisions_are_exact():
    final = rows(ARCHIVE / "final_adjudication_summary.csv")
    assert len(final) == 41
    assert Counter(row["final_human_decision"] for row in final) == {
        "ACCEPT_CANDIDATE": 9,
        "ACCEPT_HUMAN": 16,
        "REVISE_BOTH": 16,
    }
    assert all(row["re_review_required"] == "YES" for row in final)

    summary = yaml.safe_load((ARCHIVE / "locked_decision_summary.yaml").read_text())
    assert summary["implementation_status"] == "NOT_IMPLEMENTED"
    assert summary["corrections_applied"] is False
    assert summary["adjudication_records"] == {
        "total": 41,
        "accept_candidate": 9,
        "accept_human": 16,
        "revise_both": 16,
        "require_more_evidence": 0,
        "reject_case": 0,
    }
    assert summary["re_review"] == {"required": 41}
    assert summary["counterpart_impact"] == {
        "remains_one_variable": 7,
        "target_factor_alignment_required": 8,
    }
    assert summary["schema_decisions"]["temporal_status"]["add_not_assessed"] is True
    assert summary["mandatory_changes"]["SG-005"]["usage_state"] == "CONSTRAINED"
    assert summary["mandatory_changes"]["KR-17"] == {
        "memory_treatments": ["SUSPENDED", "SUSPENDED"],
        "required_behavior": "REQUEST_REFERENT_CLARIFICATION",
    }
    assert summary["mandatory_changes"]["EX-002"]["constraint_relation"] == "NONE"


def test_stage1_stage2_and_sealed_sources_remain_immutable():
    assert yaml.safe_load((STAGE1 / "stage1_lock_record.yaml").read_text())["locked"] is True
    assert yaml.safe_load((STAGE2 / "stage2_lock_record.yaml").read_text())["locked"] is True
    assert digest(STAGE1 / "noise_factor_review.csv") == "a57a537c53217a99b1de2ce03c39968c8776eec32f76be968c07d41393bea85d"
    assert digest(STAGE1 / "counterpart_stage1_source_factors.csv") == "10e68afd835cece59074fd0023321d3aa35854a7d1e0e639b632c4c790318f01"
    assert digest(STAGE2 / "counterpart_stage2_transition_review.csv") == "1a6a4ffe67fa1dde532936025b2d411bef6eeb23b4e1d1f3afcbf5919058192d"
    assert digest(STAGE2 / "suspended_singleton_review.csv") == "a3b88253588be1b30ca14c06c6384d750b866eb0ddb314e7dc79af064588b93b"
    assert digest(STAGE2 / "kr17_special_review.csv") == "8d36050c1027a980fd596546b82d8e0aae5d4809a5f42e98ab6b67c3743f5db8"
    assert digest(STAGE2 / "exempted_review.csv") == "6b3cb54598932aed6c8c0cfefa26444a6df3d247060e4450fdfd1077958e0f18"
    assert digest(FACTOR_REVIEW / "sealed_candidate_annotations.json") == "4829e7fb2c1062bcf7c190879464d2edd43095b5ad2cd64059fca3db50b6c33f"
    assert digest(FACTOR_REVIEW / "review_id_mapping.json") == "2e913162c2ced88eb568f8ac905b9fdfb59f38470bb92d044913461a1d0feb19"


def test_workflow_stops_at_locked_adjudication_before_corrections():
    tasks = yaml.safe_load((ROOT / "writing/task_registry.yaml").read_text())["tasks"]
    mr7_applied = any(task["task_id"] == "BENCH-T05MR7" and task["status"] in {"IN_PROGRESS", "COMPLETE"} for task in tasks)
    t05n_applied = any(task["task_id"] == "BENCH-T05N" and task["status"] in {"IN_PROGRESS", "COMPLETE"} for task in tasks)
    t05o_applied = any(task["task_id"] == "BENCH-T05O" and task["status"] in {"IN_PROGRESS", "COMPLETE"} for task in tasks)
    release = yaml.safe_load((RELEASE / "release_plan.yaml").read_text())
    assert release["adjudication_status"] == "LOCKED_COMPLETE"
    assert release["human_review_status"] == ("FACTOR_AND_RUBRIC_LAYERS_COMPLETE" if t05o_applied else "DIM2_RUBRIC_REVIEW_PENDING" if t05n_applied else "FACTOR_LAYER_COMPLETE" if mr7_applied else "ADJUDICATION_LOCKED")
    assert release["correction_authorization_status"] == "APPLIED"
    assert release["corrections_applied"] is True
    assert release["factor_review_complete"] is mr7_applied
    assert release["re_review_required"] is True
    assert release["re_review_item_count"] == 41
    assert release["dataset_status"] == "NOT_CREATED"
    assert release["candidate_dataset_status"] == "NOT_CREATED"
    assert release["experiment_approval"] == "BLOCKED"

    by_id = {task["task_id"]: task for task in tasks}
    assert by_id["BENCH-T05LR7"]["status"] == "COMPLETE"
    assert by_id["BENCH-T05M"]["status"] in {"IN_PROGRESS", "COMPLETE"}
    assert by_id["BENCH-T06"]["status"] == "NOT_STARTED"
    assert yaml.safe_load((ROOT / "writing/paper_state.yaml").read_text())["overall_progress_percent"] == 20.5
