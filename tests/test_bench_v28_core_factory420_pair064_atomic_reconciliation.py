from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import yaml

from scripts.paper_workflow import benchmark_remediation_completion_issues, read_yaml


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "CADMR-Bench/scripts/run_v28_core_factory420_pair064_atomic_reconciliation.py"
OUTPUT = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_factory/"
    "core_prod_factory_remaining_420/pair064_atomic_reconciliation"
)


def load_module():
    spec = importlib.util.spec_from_file_location("pair064_atomic_reconciliation", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_authority_has_exactly_two_pending_pair064_exceptions_and_one_blocker():
    module = load_module()
    _, base, intervention, authority = module.verify_authority()
    assert {row["case_uid"] for row in authority["exceptions"]} == {
        module.BASE_UID, module.INTERVENTION_UID,
    }
    assert all(row["human_decision"] == "PENDING" for row in authority["exceptions"])
    assert all(row["failures"] == ["PAIR-064: memory counts differ"] for row in authority["exceptions"])
    assert len(base["memories"]) == 4
    assert len(intervention["memories"]) == 5
    assert base["task_family"] == intervention["task_family"] == "wildlife_collar_download_setup"
    assert base["invariants"] == intervention["invariants"]
    assert len(authority["patch_logs"]) == 4


def test_recommendation_is_bounded_and_does_not_adopt_or_execute():
    recommendation = json.loads((OUTPUT / "pair064_recommendation.json").read_text())
    replacement = json.loads((OUTPUT / "pair064_replacement_seed.json").read_text())
    manifest = yaml.safe_load((OUTPUT / "manifest.yaml").read_text())
    assert recommendation["recommendation"] == "BOUNDED_PAIR_NORMALIZATION"
    assert recommendation["human_decision"] == "PENDING"
    assert recommendation["unmatched_memory_id"] == "M404-DOCK"
    assert recommendation["unmatched_memory_classification"] == "REPRESENTATIONAL_MERGE"
    assert recommendation["final_equal_memory_count"] == 5
    assert manifest["task_status"] == "PAIR064_OWNER_DECISION_READY"
    assert manifest["human_decisions_modified"] == 0
    assert manifest["patches_applied"] == 0
    assert manifest["replacements_generated"] == 0
    assert replacement["applicable"] is False
    assert replacement["replacement_generated"] is False


def test_correspondence_is_complete_and_marks_only_ac_as_intervention_affected():
    artifact = json.loads((OUTPUT / "pair064_memory_correspondence.json").read_text())
    rows = artifact["complete_proposed_correspondence"]
    assert len(rows) == 5
    assert [row["source"]["memory_id"] for row in rows] == [
        "M403-SIGNAL", "M403-RECEIVER", "M403-TABLET", "M403-AC", "M403-DOCK",
    ]
    assert [row["target"]["memory_id"] for row in rows] == [
        "M404-SIGNAL", "M404-RECEIVER", "M404-TABLET", "M404-AC", "M404-DOCK",
    ]
    affected = [row for row in rows if row["source"]["pair_behavior"] == "INTERVENTION_AFFECTED"]
    assert len(affected) == 1
    assert affected[0]["source"]["memory_id"] == "M403-AC"
    assert affected[0]["source"]["usage_state"] == "USABLE"
    assert affected[0]["target"]["usage_state"] == "SUSPENDED"
    assert artifact["unmatched_fifth_memory"]["classification"] == "REPRESENTATIONAL_MERGE"
    assert artifact["unmatched_fifth_memory"]["criterion_references"]
    assert artifact["unmatched_fifth_memory"]["envelope_references"]


def test_patch_is_exactly_five_non_applied_operations_with_all_zero_change_proofs():
    patch = json.loads((OUTPUT / "pair064_bounded_patch.json").read_text())
    operations = patch["json_patch"]
    assert patch["applicable"] is True
    assert patch["patches_applied"] == 0
    assert len(operations) == 5
    assert [(row["op"], row["path"]) for row in operations] == [
        ("replace", "/compiled_case/memories/3"),
        ("add", "/compiled_case/memories/4"),
        ("replace", "/compiled_case/action_envelope/memory_policy_assignments/3"),
        ("add", "/compiled_case/action_envelope/memory_policy_assignments/4"),
        ("replace", "/compiled_case/compiled_fingerprint"),
    ]
    assert all(patch[key] == 0 for key in (
        "semantic_changes", "new_evidence", "new_behavior", "lost_reasoning_components"
    ))
    assert all(patch["proofs"].values())
    assert patch["probes_criteria_and_envelope_contracts"] == "UNCHANGED"


def test_output_checksums_and_source_immutability_are_closed():
    validation = json.loads((OUTPUT / "validation_report.json").read_text())
    assert validation["status"] == "PASS"
    assert validation["sole_blocker_verified"] is True
    assert validation["source_immutability"]["status"] == "PASS"
    assert validation["source_immutability"]["changed_files"] == []
    assert validation["source_immutability"]["added_or_removed_files"] == []
    assert validation["source_immutability"]["before"] == validation["source_immutability"]["after"]
    checksums = {}
    for line in (OUTPUT / "SHA256SUMS.txt").read_text().splitlines():
        digest, name = line.split("  ", 1)
        checksums[name] = digest
    expected = {
        path.name for path in OUTPUT.iterdir()
        if path.is_file() and path.name != "SHA256SUMS.txt"
    }
    assert set(checksums) == expected
    assert all(sha256(OUTPUT / name) == digest for name, digest in checksums.items())


def test_pair064_workflow_completion_gate_passes():
    tasks = read_yaml(ROOT / "writing/task_registry.yaml")["tasks"]
    task = next(
        row for row in tasks
        if row["task_id"] == "BENCH-V28-CORE-PROD-FACTORY420-PAIR064-ATOMIC-RECONCILIATION"
    )
    assert benchmark_remediation_completion_issues(task, tasks, ROOT) == []
