from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import stat
import subprocess
import sys
import zipfile
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
CANDIDATE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate"
REVIEW = CANDIDATE / "human_review/five_singleton_alignment_review"
ARCHIVE = REVIEW / "returns/final"
RETURN_SOURCE = ROOT / "tmp/five_singleton_alignment_review/return"
RETURN_ZIP = ROOT / "tmp/CADMR_Bench_v27_Five_Singleton_Alignment_Direct_Review_Return.zip"
TARGETS = {
    "SE-01": "cadmr_goal_shift_goal_manager_update_to_action_list_v1_079",
    "SE-02": "cadmr_goal_shift_goal_workshop_outline_to_handout_v1_056",
    "SE-03": "cadmr_topic_reentry_topic_client_note_return_v1_014",
    "SE-04": "cadmr_topic_reentry_topic_research_plan_return_v1_006",
    "SE-06": "cadmr_subject_referent_shift_subject_airport_pickup_vs_weather_note_v1_019",
}
CSV_HASHES = {
    "singleton_alignment_direct_correction.csv": "759c4e8868ebb647385fa87257291a8c6dbdf5163a7fd67721b5f9bda114a47c",
    "dimension_design_direct_correction.csv": "e0b5c4534a2da48e082f4518a705ca2f2f4574f8ee71c53315f29cbbc2801137",
    "rubric_direct_correction.csv": "de47800df61a17ef0e70f5df7a32aede3ba7d8bebe34f225476f3a20b07c5fa2",
    "coverage_alignment_confirmation.csv": "db355741527e0e950e03c8757cdeb03ca2ebe2934f4f1798c04497b1d7067259",
}
CSV_SIZES = {
    "singleton_alignment_direct_correction.csv": 82636,
    "dimension_design_direct_correction.csv": 9643,
    "rubric_direct_correction.csv": 34290,
    "coverage_alignment_confirmation.csv": 3966,
}
PREDECESSOR_HASHES = {
    "factor_layer_freeze/factor_layer_freeze_manifest.yaml": "21b1ad6c7bf11e31cb3abf481cd762de887d61ab233d8a322c198701a3ed238d",
    "rubric_layer_freeze/rubric_layer_freeze_manifest.yaml": "d9a3a06eae2e981e89ae4397685a04d25adf2c276439fa8a28286ca94b0df597",
    "dim2_rubric_final/final_case_dimension_plans.json": "cfa24fb28a0f54ce92000bce59d9399052e5fd6298d8e5a224d6ecbbddae52e9",
    "dim2_rubric_final/final_effective_rubrics.json": "17308c3f59535cd6f1c7200dbf07866a1b99db46ef1078749b2fc9909878e5b5",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_csv(path: Path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def load_workflow_module():
    spec = importlib.util.spec_from_file_location("paper_workflow", ROOT / "scripts/paper_workflow.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


paper_workflow = load_workflow_module()


def test_task_registration_and_informed_authorization_are_exact():
    tasks = load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]
    task = next(item for item in tasks if item["task_id"] == "BENCH-T05MR9")
    assert task["section_id"] == "03_cadmr_bench"
    assert task["task_type"] == "BENCHMARK_REMEDIATION"
    assert task["dependencies"] == ["BENCH-T05MR8"]
    assert task["human_approval_required"] is False
    assert task["human_approval"] == "NOT_REQUIRED"
    assert task["auto_recommend"] is False
    assert task["status"] in {"IN_PROGRESS", "REVISION_REQUIRED"}
    assert task["remediation_authorization"] == paper_workflow.BENCHMARK_REMEDIATION_AUTHORIZATIONS["BENCH-T05MR9"]
    assert paper_workflow.benchmark_remediation_authorization_issues(task, tasks, ROOT) == []
    assert next(item for item in tasks if item["task_id"] == "BENCH-T05MR8")["status"] == "COMPLETE"


def test_source_and_return_zip_hashes_sizes_and_boundaries_are_exact():
    source_zip = REVIEW / "CADMR_Bench_v27_Five_Singleton_Alignment_Direct_Review.zip"
    assert sha256(source_zip) == "4173c81f0459cdda042584730d3474631206f08f154ec613787c26b682f351ca"
    assert source_zip.stat().st_size == 89029
    assert sha256(RETURN_ZIP) == "55bf5d77bc60a5ec88122acbedfdfdd85fd7ec13b155f0a5b80a30c52d98fad2"
    assert RETURN_ZIP.stat().st_size == 22753
    with zipfile.ZipFile(RETURN_ZIP) as archive:
        assert archive.namelist() == list(CSV_HASHES)


def test_archived_return_files_are_byte_exact_and_read_only():
    assert sha256(ARCHIVE / RETURN_ZIP.name) == sha256(RETURN_ZIP)
    assert (ARCHIVE / RETURN_ZIP.name).read_bytes() == RETURN_ZIP.read_bytes()
    for name, expected_hash in CSV_HASHES.items():
        archived = ARCHIVE / name
        source = RETURN_SOURCE / name
        assert archived.read_bytes() == source.read_bytes()
        assert sha256(archived) == expected_hash
        assert archived.stat().st_size == CSV_SIZES[name]
    for path in ARCHIVE.iterdir():
        assert stat.S_IMODE(path.stat().st_mode) == 0o444


def test_human_return_validation_passes_with_zero_errors():
    report = load_json(ARCHIVE / "five_singleton_return_validation_report.json")
    assert report["validation_status"] == "PASS"
    assert report["error_count"] == 0
    assert report["errors"] == []
    assert report["protected_source_fields_unchanged"] is True
    assert report["cross_file_consistency"] is True
    assert report["row_counts"] == {
        "singleton_alignment_direct_correction.csv": 5,
        "dimension_design_direct_correction.csv": 5,
        "rubric_direct_correction.csv": 5,
        "coverage_alignment_confirmation.csv": 1,
    }


def test_decisions_confirmations_ids_and_reviewer_metadata_are_preserved():
    report = load_json(ARCHIVE / "five_singleton_return_validation_report.json")
    assert report["decision_distribution"] == {
        "CONFIRM_PROPOSED": 0,
        "CORRECT_AND_CONFIRM": 5,
        "REJECT": 0,
    }
    assert report["final_confirmations"] == 5
    assert report["singleton_ids"] == list(TARGETS)
    assert report["uids"] == list(TARGETS.values())
    assert report["reviewer_ids_exact"] == ["HUMAN_REVIEWER_ID_PENDING_RECORD"]
    assert report["review_timestamps_exact"] == ["2026-07-31T19:57:09Z"]
    summary = load_yaml(ARCHIVE / "locked_five_singleton_decision_summary.yaml")
    assert summary["locked"] is True
    assert summary["decision_counts"] == report["decision_distribution"]


def test_all_reviewer_final_semantic_fields_are_complete_and_inventoried():
    rows = load_csv(ARCHIVE / "singleton_alignment_direct_correction.csv")
    inventory = load_json(ARCHIVE / "reviewer_final_value_inventory.json")
    assert len(rows) == 5
    assert inventory["case_count"] == 5
    assert {item["singleton_id"]: item["uid"] for item in inventory["cases"]} == TARGETS
    for row in rows:
        assert row["review_decision"] == "CORRECT_AND_CONFIRM"
        assert row["final_confirmation"] == "CONFIRMED_AFTER_CORRECTION"
        assert row["reviewer_id"] == "HUMAN_REVIEWER_ID_PENDING_RECORD"
        assert row["review_timestamp"] == "2026-07-31T19:57:09Z"
        for field, value in row.items():
            if field.startswith("reviewer_final_"):
                assert value


def test_lock_record_is_immutable_and_records_actual_failure_gate():
    lock = load_yaml(ARCHIVE / "five_singleton_return_lock_record.yaml")
    assert lock["validation_status"] == "PASS"
    assert lock["locked"] is True
    assert lock["lock_timestamp"].endswith("Z")
    assert lock["implementation_status"] == "BLOCKED_COVERAGE_MISMATCH"
    assert lock["factor_layer_v2_created"] is False
    assert lock["rubric_layer_v2_created"] is False
    assert lock["dataset_created"] is False
    assert lock["release_splits_assigned"] is False
    assert lock["experiments_run"] is False
    assert "immutable after this lock" in lock["immutable_statement"]


def test_annotation_level_projection_fails_closed_at_19_not_18():
    projection = load_json(ARCHIVE / "five_singleton_return_validation_report.json")["coverage_preflight"]
    assert projection["status"] == "FAIL"
    assert projection["counting_unit"] == "memory_annotation"
    assert projection["case_count"] == 144
    assert projection["memory_annotation_count"] == 351
    assert projection["suspended_before_alignment"] == 13
    assert projection["changed_cases"] == 5
    assert projection["changed_memory_annotations"] == 6
    assert projection["suspended_after_exact_reviewer_projection"] == 19
    assert projection["expected_exact"] == 18
    assert projection["excess"] == 1
    assert projection["coverage_gate"] == "BLOCKED_COUNT_MISMATCH"
    conflict = projection["blocking_conflict"]
    assert conflict["singleton_id"] == "SE-06"
    assert conflict["memory_id"].endswith("_mem_02_nearby_note")
    assert conflict["implemented_field"] == "NOT_IMPLEMENTED"


def test_exact_projected_state_changes_explain_the_six_annotation_delta():
    changes = load_json(ARCHIVE / "five_singleton_return_validation_report.json")["coverage_preflight"]["changes"]
    assert len(changes) == 6
    assert {item["singleton_id"] for item in changes} == set(TARGETS)
    assert sum(item["singleton_id"] == "SE-06" for item in changes) == 2
    assert all(item["reviewer_final_usage_state"] == "SUSPENDED" for item in changes)
    nearby = next(item for item in changes if item["memory_id"].endswith("_mem_02_nearby_note"))
    assert nearby["before_usage_state"] == "NOISE"
    assert nearby["reviewer_final_usage_state"] == "SUSPENDED"


def test_archive_manifest_records_exact_hashes_sizes_and_lock_time_state():
    manifest = load_yaml(ARCHIVE / "five_singleton_return_file_manifest.yaml")
    assert manifest["archive_status"] == "LOCKED"
    assert manifest["source_zip"]["sha256"] == "4173c81f0459cdda042584730d3474631206f08f154ec613787c26b682f351ca"
    assert manifest["source_zip"]["size_bytes"] == 89029
    assert manifest["return_zip"]["sha256"] == "55bf5d77bc60a5ec88122acbedfdfdd85fd7ec13b155f0a5b80a30c52d98fad2"
    assert manifest["return_zip"]["size_bytes"] == 22753
    assert {item["path"]: item["sha256"] for item in manifest["completed_return_files"]} == CSV_HASHES
    assert {item["path"]: item["size_bytes"] for item in manifest["completed_return_files"]} == CSV_SIZES
    assert manifest["implementation_status"] == "NOT_YET_APPLIED"
    assert manifest["implementation_gate"] == "BLOCKED_COVERAGE_MISMATCH"
    assert manifest["superseding_freeze_status"] == "NOT_YET_CREATED"
    assert manifest["coverage_status"] == "13_OF_18_PENDING_IMPLEMENTATION"
    assert manifest["projected_annotation_coverage"] == "19_OF_18_CONFLICT"


def test_mr9_created_no_partial_implementation_and_successor_is_attributed_to_mr9r():
    manifest = load_yaml(CANDIDATE / "five_singleton_alignment_final/implementation_manifest.yaml")
    assert manifest["task_id"] == "BENCH-T05MR9R"
    assert manifest["status"] == "EXACTLY_APPLIED"
    assert manifest["supersedes"] == "BENCH-T05MR9 exact-count implementation gate only"
    assert not (REVIEW / "implementation_to_human_diff.csv").exists()
    assert not (REVIEW / "implementation_fidelity_report.json").exists()


def test_predecessor_freezes_and_final_materializations_are_unchanged():
    for relpath, expected in PREDECESSOR_HASHES.items():
        assert sha256(CANDIDATE / relpath) == expected
    audit = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_release/release_audit/semantic_alignment_preflight.json"
    assert sha256(audit) == "d80b9d22758244d80b13ead81daa57506999c43ab777a073f16505c5a3aa622b"


def test_no_dataset_split_evaluator_inference_or_experiment_was_started():
    assert not (ROOT / "CADMR-Bench/data/cadmr_bench_v27_core_144_candidate.json").exists()
    assert not (ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_release/release_lock").exists()
    lock = load_yaml(ARCHIVE / "five_singleton_return_lock_record.yaml")
    assert lock["dataset_created"] is False
    assert lock["release_splits_assigned"] is False
    assert lock["experiments_run"] is False


def test_lock_script_refuses_to_overwrite_the_immutable_archive():
    before = {path.name: sha256(path) for path in ARCHIVE.iterdir()}
    result = subprocess.run(
        [sys.executable, "CADMR-Bench/scripts/lock_apply_five_singleton_alignment_return.py"],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "Immutable archive already exists" in result.stderr
    after = {path.name: sha256(path) for path in ARCHIVE.iterdir()}
    assert after == before


def test_paper_progress_remains_workflow_derived():
    paper = load_yaml(ROOT / "writing/paper_state.yaml")
    tasks = load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]
    sections = load_yaml(ROOT / "writing/section_registry.yaml")["sections"]
    assert paper["overall_progress_percent"] == round(
        paper_workflow.calculate_paper_progress(sections, tasks) * 100, 3
    )


def test_strict_workflow_validation_passes_in_fail_closed_state():
    result = subprocess.run(
        [sys.executable, "scripts/validate_writing_workflow.py", "--strict"],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
