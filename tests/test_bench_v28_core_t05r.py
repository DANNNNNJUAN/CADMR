from __future__ import annotations

import hashlib
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
AUTHORITY = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/integrated_pilot_18_locked"
OUT = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_batches/core_batch_001_24"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(name: str) -> dict:
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def test_locked_protocol_and_blueprint_hashes_are_unchanged() -> None:
    report = load("preflight_report.json")
    assert report["locked_protocol_checksum_entries"] == 34
    assert report["locked_protocol_checksum_mismatches"] == 0
    assert report["direct_protected_hash_mismatches"] == 0
    assert all(row["match"] for row in report["protected_hashes"])
    assert sha(AUTHORITY / "final_checksums.sha256") == "d54184ac9327f2e1a6e96e36732c6c61f21445cc1fd08490dcd2c5f3d3b9694e"


def test_historical_pending_assertions_are_removed_without_review_mutation() -> None:
    report = load("historical_test_correction_report.json")
    assert report["obsolete_pending_state_assertions"] == 0
    assert report["historical_review_artifacts_modified"] == 0
    assert report["corrected_historical_tests_passed"] == 29
    assert report["review_snapshot_hashes_verified"] is True


def test_blueprint_pair_preflight_fails_on_all_new_pair_groups() -> None:
    report = load("blueprint_pair_consistency_report.json")
    assert report["status"] == "FAIL"
    assert report["new_counterpart_pairs"] == 48
    assert report["eligible_counterpart_pairs"] == 0
    assert report["categories_with_eligible_pair"] == []
    expected = {
        "MEMORY_COUNT_MISMATCH", "TRIGGER_SUBFAMILY_MISMATCH",
        "STATE_COMBINATION_MISMATCH", "POLICY_COMBINATION_MISMATCH",
        "PREMISE_ERROR_MISMATCH", "REQUIRED_REQUEST_MISMATCH",
        "EVIDENCE_BOUNDARY_MISMATCH",
    }
    assert set(report["issue_counts"]) == expected
    assert all(report["issue_counts"][key] == 48 for key in expected)
    assert all(not row["eligible_for_single_intervention_production"] for row in report["pairs"])


def test_preflight_fails_closed_before_generation() -> None:
    report = load("preflight_report.json")
    assert report["blockers"] == ["BLUEPRINT_NEW_PAIR_SLOTS_INCONSISTENT_WITH_SINGLE_INTERVENTION_CONTRACT"]
    assert report["production_cases_generated"] == 0
    assert report["counterpart_pairs_generated"] == 0
    assert report["unpaired_cases_generated"] == 0
    assert report["probe_tasks_generated"] == 0
    assert report["external_api_calls"] == 0


def test_failed_t05r_generated_nothing_before_the_authorized_successor() -> None:
    provenance = load("batch_generation_provenance.json")
    assert provenance["task_id"] == "BENCH-V28-CORE-T05R"
    assert provenance["generation_started"] is False
    assert provenance["stopped_at"] == "BLUEPRINT_PREFLIGHT"
    successor = [json.loads(line) for line in (OUT / "batch_core_24.jsonl").read_text().splitlines()]
    assert len(successor) == 24
    assert all(row["provenance"]["task_id"] == "BENCH-V28-CORE-T05R-CLOSEDLOOP" for row in successor)


def test_pilot_is_excluded_from_final_production_ledger() -> None:
    report = load("pilot_production_boundary.json")
    pilot = report["integrated_pilot_18"]
    final = report["final_v28_core"]
    assert pilot["role"] == "PROTOCOL_CALIBRATION_AND_VALIDATION"
    assert pilot["counts_toward_final_480"] is False
    assert pilot["eligible_for_validation_or_hidden_test"] is False
    assert final == {
        "target_cases": 480, "production_cases_before_this_task": 0,
        "cases_generated_by_this_task": 0, "production_cases_after_this_task": 0,
        "remaining_after_this_task": 480,
    }


def test_failure_manifest_preserves_all_downstream_gates() -> None:
    tasks = yaml.safe_load((ROOT / "writing/task_registry.yaml").read_text())["tasks"]
    failed = next(row for row in tasks if row["task_id"] == "BENCH-V28-CORE-T05R")
    assert failed["status"] == "REVISION_REQUIRED"
    assert failed["preflight"]["status"] == "FAILED_CLOSED"
    assert failed["preflight"]["production_cases_generated"] == 0
    assert failed["next_batch"] == {"authorized": False, "started": False}
    assert failed["long_generation"] == {"authorized": False, "started": False}


def test_scope_boundaries_are_unchanged() -> None:
    report = load("validation_report.json")
    assert report["batch_002_started"] is False
    assert report["long_histories_generated"] == 0
    assert report["evaluator_modified"] is False
    assert report["experiments_run"] is False
    assert report["manuscript_prose_modified"] is False
    expected = "3e2430f1abae4f5a365dffd1913e8135ca32206ee4ffb6f84b9e1b7abb619d19"
    assert sha(ROOT / "writing/sections/03_cadmr_bench/merged_draft.md") == expected


def test_workflow_task_is_authorized_and_active_or_revision_required() -> None:
    tasks = yaml.safe_load((ROOT / "writing/task_registry.yaml").read_text())["tasks"]
    task = next(row for row in tasks if row["task_id"] == "BENCH-V28-CORE-T05R")
    assert task["task_type"] == "CORE_PRODUCTION_BATCH"
    assert task["status"] in {"IN_PROGRESS", "REVISION_REQUIRED"}
    assert task["human_approval_required"] is True and task["human_approval"] == "PENDING"
    assert task["generation_mode"] == "CODEX_DIRECT" and task["external_api_calls"] == 0
