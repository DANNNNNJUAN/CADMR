from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "CADMR-Bench/scripts/run_v28_core_memory_quota_final19_split_resume.py"


def load_module():
    spec = importlib.util.spec_from_file_location("final19_split", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def rows(path: Path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def test_authoritative_input_and_partition() -> None:
    module = load_module()
    authority = module.verify_inputs()
    assert authority["status"] == "PASS"
    assert authority["checksum_files"] == 573
    assert len(authority["lists"]["bulk_confirm_eligible"]) == 127
    assert len(authority["lists"]["bulk_correct_eligible"]) == 20
    assert len(authority["lists"]["recommend_reject"]) == 5
    assert sum(len(item["target_slots"]) for item in authority["blockers"]) == 14


def test_branch_a_freezes_127_without_semantic_changes() -> None:
    module = load_module()
    frozen = rows(module.OUTPUT / "branch_a/frozen_bulk_confirm_successors.jsonl")
    source = {
        row["slot_id"]: row
        for row in rows(module.SOURCE / "compiler/reviewer_final_successors.jsonl")
    }
    report = json.loads((module.OUTPUT / "branch_a/validation_report.json").read_text())
    assert report == {
        "adopted_and_frozen": 127,
        "adoption_exceptions": 0,
        "list_sha256": module.EXPECTED_HASHES["ai_adoption_assist/bulk_confirm_eligible.jsonl"],
        "semantic_changes": 0,
        "status": "COMPLETE",
    }
    for case in frozen:
        prior = source[case["slot_id"]]
        assert case["visible_history"] == prior["visible_history"]
        assert case["evidence_ledger"] == prior["evidence_ledger"]
        assert case["memories"] == prior["memories"]
        assert case["probes"] == prior["probes"]
        assert case["human_decision"] == "CONFIRM_PROPOSED"
        assert case["case_status"] == "HUMAN_CONFIRMED_CASE_LEVEL_FROZEN"


def test_branch_b_registry_is_unapplied_and_dual_validated() -> None:
    module = load_module()
    manifest = yaml.safe_load((module.PATCH_ROOT / "manifest.yaml").read_text())
    eligible = rows(module.PATCH_ROOT / "eligible_patch_records.jsonl")
    exceptions = rows(module.PATCH_ROOT / "patch_draft_exceptions.jsonl")
    assert manifest["status"] == "COMPLETE"
    assert len(eligible) == manifest["patch_drafts_eligible"] == 12
    assert len(exceptions) == manifest["patch_draft_exceptions"] == 8
    assert manifest["patch_operations"] == 45
    assert manifest["patches_applied"] == 0
    assert manifest["validators"] == {"P1": "PASS", "P2": "PASS"}
    digest = hashlib.sha256((module.PATCH_ROOT / "eligible_patch_records.jsonl").read_bytes()).hexdigest()
    assert digest == manifest["registry_sha256"]
    assert all(row["status"] == "PATCH_DRAFT_ELIGIBLE_FOR_OWNER_APPROVAL" for row in eligible)


def test_branch_c_preserves_fail_closed_partition() -> None:
    module = load_module()
    report = json.loads((module.BRANCH_C / "orchestration/factory_report.json").read_text())
    queue = rows(module.BRANCH_C / "human_review_queue.jsonl")
    blockers = rows(module.BRANCH_C / "blockers/final_blockers.jsonl")
    assert report["author_jobs_configured"] == 6
    assert report["reviewer_jobs_configured"] == 6
    assert report["auditor_jobs_configured"] == 3
    assert report["attempts_used"] == 3
    assert report["reviewer_added_core_evidence"] == 0
    assert len(queue) == report["eligible_successor_records"] == 13
    assert sum(len(row["target_slots"]) for row in blockers) == report["final_reauthor_blockers"] == 1
    assert all(row["human_decision"] == "PENDING" for row in queue)


def test_final_human_package_and_quota_preview() -> None:
    module = load_module()
    summary = json.loads((module.FINAL_REVIEW / "combined_summary.json").read_text())
    assert summary["human_review"] == {
        "blocker_successor_records": 13,
        "decisions_modified": 0,
        "existing_risk_records": 5,
        "final_blocker_records": 1,
        "patch_review_records": 20,
    }
    assert summary["provisional_quota"]["records_materialized"] == 479
    assert summary["provisional_quota"]["memory_distribution"] == {"2": 191, "3": 218, "4": 70}
    assert summary["provisional_quota"]["core480_locked"] is False
    assert all(row["human_decision"] == "PENDING" for row in rows(module.FINAL_REVIEW / "existing_risk_queue_5.jsonl"))
    assert all(row["human_decision"] == "PENDING" for row in rows(module.FINAL_REVIEW / "blocker_successor_queue.jsonl"))


def test_protected_reauthor_source_remains_hash_bound() -> None:
    module = load_module()
    for name, expected in module.EXPECTED_HASHES.items():
        assert hashlib.sha256((module.SOURCE / name).read_bytes()).hexdigest() == expected
    manifest = yaml.safe_load((module.OUTPUT / "split_resume_manifest.yaml").read_text())
    assert manifest["source_immutability"] == "PASS"
    assert manifest["core480"]["locked"] is False
    assert manifest["long"]["generated"] is False
    assert manifest["experiments"]["run"] is False
