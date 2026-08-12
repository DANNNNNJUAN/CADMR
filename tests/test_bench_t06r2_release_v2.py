from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
BUILDER = ROOT / "CADMR-Bench/scripts/build_cadmr_bench_v27_release_v1_1_v2.py"
RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_release_v2"
AUDIT = RELEASE / "release_audit"
PLAN = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/dim2_rubric_final/final_case_dimension_plans_superseding_v2.json"
TABLES = ROOT / "writing/sections/03_cadmr_bench/tables"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_builder() -> subprocess.CompletedProcess[str]:
    return subprocess.run(["python", str(BUILDER)], cwd=ROOT, text=True, capture_output=True, check=False)


def test_registered_v2_inputs_are_intact_and_preconditions_hold() -> None:
    report = json.loads((AUDIT / "input_integrity_report.json").read_text())
    assert report["status"] == "PASS"
    assert report["checked"] >= 50
    assert all(item["status"] == "PASS" for item in report["items"])
    plans = json.loads(PLAN.read_text())["items"]
    assert len(plans) == 144
    assert sum(len(row["frozen_factor_state_summary"]) for row in plans) == 351
    assert len({row["uid"] for row in plans}) == 144


def test_v2_roster_preserves_19_of_minimum_18_suspended_annotations() -> None:
    plans = json.loads(PLAN.read_text())["items"]
    assert sum(memory["usage_state"] == "SUSPENDED" for row in plans for memory in row["frozen_factor_state_summary"]) == 19
    assert sum(any(memory["usage_state"] == "SUSPENDED" for memory in row["frozen_factor_state_summary"]) for row in plans) == 17
    contract = yaml.safe_load((ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/coverage_governance/suspended_coverage_contract_v2.yaml").read_text())
    assert contract["minimum_required"] == 18
    assert contract["exact_target"] is None


def test_sg005_authority_mismatch_blocks_release() -> None:
    report = json.loads((AUDIT / "semantic_alignment_preflight.json").read_text())
    assert report["status"] == "FAIL"
    assert report["blocking_issue_count"] == 1
    issue = report["issues"][0]
    assert issue["case_uid"] == "cadmr_compositional_memory_comp_manager_action_list_launch_v1_040"
    assert issue["memory_id"].endswith("mem_02_memory_two")
    assert issue["authority_record"] == "SG-005 / ADJ-040"
    assert issue["expected_value"] == "CONSTRAINED"
    assert issue["actual_value"] == "USABLE"
    assert report["cases_serialized"] == 0
    assert report["semantic_changes_attempted"] == 0


def test_failure_state_contains_no_partial_release_or_tables() -> None:
    status = yaml.safe_load((RELEASE / "release_status.yaml").read_text())
    assert status["status"] == "REVISION_REQUIRED"
    assert status["dataset_status"] == "NOT_LOCKED"
    assert status["final_dataset"] == "NOT_CREATED"
    assert status["release_splits_status"] == "NOT_LOCKED"
    assert status["release_candidate"] == "NOT_READY"
    assert status["evaluator_status"] == "NOT_IMPLEMENTED"
    assert status["experiments"] == "BLOCKED"
    assert status["experiments_run"] is False
    assert not (RELEASE / "release_lock").exists()
    assert not (RELEASE / "cadmr_bench_v27_core_144_full_internal.json").exists()
    assert not TABLES.exists()


def test_failed_build_provenance_is_preserved() -> None:
    report = json.loads((AUDIT / "historical_failure_provenance.json").read_text())
    assert report["status"] == "PRESERVED"
    for item in report["items"]:
        assert digest(ROOT / item["path"]) == item["sha256"]
    assert len(report["corrected_failures"]) == 3


def test_fail_closed_build_is_deterministic() -> None:
    first = run_builder()
    assert first.returncode == 2
    first_hashes = {path.name: digest(path) for path in sorted(AUDIT.iterdir()) if path.is_file()}
    second = run_builder()
    assert second.returncode == 2
    second_hashes = {path.name: digest(path) for path in sorted(AUDIT.iterdir()) if path.is_file()}
    assert first_hashes == second_hashes
    report = json.loads((AUDIT / "deterministic_build_report.json").read_text())
    assert report["status"] == "PASS"
    assert report["build_outcome"] == "FAIL_CLOSED_SEMANTIC_PRECONDITION"
    assert report["byte_identical_semantic_failure"] is True


def test_no_evaluator_prediction_score_or_experiment_artifact_created() -> None:
    assert not (ROOT / "CADMR-Bench/evaluation/evaluation_cli.py").exists()
    prohibited = ["predictions.json", "scores.json", "judge_outputs.json", "experimental_results.json"]
    assert not any((RELEASE / name).exists() for name in prohibited)
