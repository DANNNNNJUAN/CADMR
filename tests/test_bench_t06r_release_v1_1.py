from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import yaml

from scripts import paper_workflow


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "CADMR-Bench/scripts/build_cadmr_bench_v27_release_v1_1.py"
RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_release"
AUDIT = RELEASE / "release_audit"
FAILED_RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144"

EXPECTED_BLOCKERS = {
    (
        "SE-01",
        "cadmr_goal_shift_goal_manager_update_to_action_list_v1_079",
        "cadmr_goal_shift_goal_manager_update_to_action_list_v1_079_mem_02_current_goal",
    ),
    (
        "SE-02",
        "cadmr_goal_shift_goal_workshop_outline_to_handout_v1_056",
        "cadmr_goal_shift_goal_workshop_outline_to_handout_v1_056_mem_02_current_goal",
    ),
    (
        "SE-03",
        "cadmr_topic_reentry_topic_client_note_return_v1_014",
        "cadmr_topic_reentry_topic_client_note_return_v1_014_mem_01_main_topic",
    ),
    (
        "SE-04",
        "cadmr_topic_reentry_topic_research_plan_return_v1_006",
        "cadmr_topic_reentry_topic_research_plan_return_v1_006_mem_01_main_research",
    ),
    (
        "SE-06",
        "cadmr_subject_referent_shift_subject_airport_pickup_vs_weather_note_v1_019",
        "cadmr_subject_referent_shift_subject_airport_pickup_vs_weather_note_v1_019_mem_01_target_memory",
    ),
}

FAILED_RELEASE_HASHES = {
    "build_audits/action_envelope_projection_audit.json":
        "531887ec8e9eec4d3fed59c30ba7b4fa47a76cf6aad5001e2d6c91bddeeba98b",
    "build_audits/mapping_issue_queue.json":
        "13eef2fc3986ea412efa1a29a5e6ca460906cd98197db8355390255e3cbce1b5",
    "build_audits/composition_preflight.json":
        "ed8a3ed4b4cff3003066a9bbd92aeb6caed0e9916938f41d5733434871614e8a",
    "build_audits/input_checksum_audit.json":
        "7f302a49f26f53e22b3bc6b5bbba72bc9525a0ef39095f6b9cc0e16f18fc5412",
    "release_status.yaml":
        "3a15d6313c7552d06f23549cc36ff246fdac9530e19fb0ce3840a4ab519ae5a2",
}

PROHIBITED_OUTPUTS = {
    "cadmr_bench_v27_core_144_full_internal.json",
    "cadmr_bench_v27_core_144_full_internal.jsonl",
    "cadmr_bench_v27_core_144_dev_internal.json",
    "cadmr_bench_v27_core_144_validation_internal.json",
    "cadmr_bench_v27_core_144_hidden_test_internal.json",
    "hidden_test_gold_sealed.json",
    "release_split_assignments.csv",
    "cadmr_bench_v27_core_144_dev.json",
    "cadmr_bench_v27_core_144_validation.json",
    "cadmr_bench_v27_core_144_hidden_test.json",
    "release_manifest.yaml",
    "release_checksums.sha256",
}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def run_builder() -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )


def test_bench_t06r_registration_and_authorization_are_exact() -> None:
    tasks = load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]
    task = next(item for item in tasks if item["task_id"] == "BENCH-T06R")
    assert task["section_id"] == "03_cadmr_bench"
    assert task["task_type"] == "BENCHMARK_RELEASE_AND_STATISTICS"
    assert task["dependencies"] == ["BENCH-T05O", "EVAL-T01R"]
    assert task["human_approval"] == "NOT_REQUIRED"
    assert task["auto_recommend"] is False
    assert task["blocking_issues"] == [
        "Five frozen singleton SUSPENDED designs (SE-01, SE-02, SE-03, SE-04, and SE-06) "
        "are absent from the final human-confirmed case factors, visible contexts, and "
        "rubrics; dataset construction stopped before projection."
    ]
    assert task["benchmark_release_authorization"] == (
        paper_workflow.BENCHMARK_RELEASE_AUTHORIZATIONS["BENCH-T06R"]
    )
    assert paper_workflow.benchmark_release_authorization_issues(task, tasks, ROOT) == []
    assert paper_workflow.find_current_task(tasks)["task_id"] == "BENCH-T06R2"


def test_bench_t06r_protected_inputs_pass_before_semantic_preflight() -> None:
    result = run_builder()
    assert result.returncode == 2, result.stderr
    report = load_json(AUDIT / "input_integrity_report.json")
    assert report["status"] == "PASS"
    assert report["protected_input_count"] == 16
    assert report["manifest_artifact_count"] == 46
    assert report["failure_count"] == 0
    assert all(item["status"] == "PASS" for item in report["protected_inputs"])
    assert all(item["status"] == "PASS" for item in report["manifest_artifacts"])


def test_bench_t06r_fails_closed_on_five_unintegrated_singletons() -> None:
    result = run_builder()
    assert result.returncode == 2, result.stderr
    report = load_json(AUDIT / "semantic_alignment_preflight.json")
    observed = {
        (issue["singleton_id"], issue["case_uid"], issue["memory_id"])
        for issue in report["issues"]
    }
    assert report["status"] == "FAIL"
    assert report["case_count"] == 144
    assert report["frozen_coverage_suspended_count"] == 18
    assert report["final_case_plan_suspended_count"] == 13
    assert report["suspended_count_difference"] == 5
    assert report["unaligned_singleton_count"] == 5
    assert report["semantic_changes_attempted"] == 0
    assert report["required_action"] == "STOP_DATASET_CONSTRUCTION"
    assert observed == EXPECTED_BLOCKERS
    for issue in report["issues"]:
        mismatch_fields = {item["field"] for item in issue["mismatches"]}
        assert "usage_state" in mismatch_fields
        assert "reactivation_condition" in mismatch_fields
        assert "rubrics.by_dimension.dim1.required" in mismatch_fields
        assert "visible_history_and_constraints" in mismatch_fields


def test_bench_t06r_failure_state_creates_no_partial_release() -> None:
    result = run_builder()
    assert result.returncode == 2, result.stderr
    status = load_yaml(RELEASE / "release_status.yaml")
    projection = load_json(AUDIT / "action_envelope_projection_report.json")
    assert status["status"] == "REVISION_REQUIRED"
    assert status["dataset_status"] == "NOT_LOCKED"
    assert status["final_dataset"] == "NOT_CREATED"
    assert status["release_splits_status"] == "NOT_LOCKED"
    assert status["release_splits"] == "NOT_ASSIGNED"
    assert status["action_envelope_projection"] == "INCOMPLETE"
    assert status["release_candidate"] == "NOT_READY"
    assert status["experiment_approval"] == "BLOCKED"
    assert status["experiments_run"] is False
    assert projection["cases_projected"] == 0
    assert projection["memory_assignments_projected"] == 0
    assert projection["criterion_text_changes"] == 0
    assert projection["semantic_changes"] == 0
    assert not any((RELEASE / name).exists() for name in PROHIBITED_OUTPUTS)
    assert not (RELEASE / "release_lock").exists()
    assert not (ROOT / "writing/sections/03_cadmr_bench/tables").exists()
    section = load_yaml(ROOT / "writing/sections/03_cadmr_bench/section_state.yaml")
    assert section["status"] == "REVISION_REQUIRED"
    assert section["current_task_id"] == "BENCH-T06R2"
    assert len(section["blocking_issues"]) == 2
    assert any("Five frozen singleton SUSPENDED designs" in issue for issue in section["blocking_issues"])
    assert any("SG-005/ADJ-040 requires CONSTRAINED" in issue for issue in section["blocking_issues"])


def test_bench_t06r_preserves_failed_bench_t06_provenance() -> None:
    for relative, expected in FAILED_RELEASE_HASHES.items():
        assert digest(FAILED_RELEASE / relative) == expected


def test_bench_t06r_fail_closed_build_is_deterministic() -> None:
    first = run_builder()
    assert first.returncode == 2, first.stderr
    stable_paths = [
        AUDIT / "input_integrity_report.json",
        AUDIT / "semantic_alignment_preflight.json",
        AUDIT / "action_envelope_projection_report.json",
        AUDIT / "known_issues.yaml",
        AUDIT / "release_quality_report.md",
        RELEASE / "release_status.yaml",
    ]
    first_hashes = {str(path.relative_to(RELEASE)): digest(path) for path in stable_paths}
    second = run_builder()
    assert second.returncode == 2, second.stderr
    second_hashes = {str(path.relative_to(RELEASE)): digest(path) for path in stable_paths}
    report = load_json(AUDIT / "deterministic_build_report.json")
    assert first_hashes == second_hashes
    assert report["status"] == "PASS"
    assert report["build_outcome"] == "FAIL_CLOSED_PRECONDITION"
    assert report["byte_identical_to_prior_run"] is True
    assert report["approved_timestamp_exclusions"] == []


def test_bench_t06r_creates_no_evaluator_or_experiment_artifact() -> None:
    evaluation_files = [
        path.relative_to(ROOT)
        for path in (ROOT / "CADMR-Bench/evaluation").rglob("*")
        if path.is_file()
    ]
    assert evaluation_files
    assert all(path.parts[2] == "protocol" for path in evaluation_files)
    assert not any(path.suffix == ".py" for path in evaluation_files)
    assert not (ROOT / "CADMR-Bench/evaluation/evaluation_cli.py").exists()
    assert not (RELEASE / "predictions.json").exists()
    assert not (RELEASE / "scores.json").exists()
