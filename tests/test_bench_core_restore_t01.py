from __future__ import annotations

import hashlib
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "CADMR-Bench/releases/recovery_forensics/BENCH-CORE-RESTORE-T01"
EXPECTED_MANIFEST = "02f19f8532d61a42adab58589a9b9eee89989cf41e6c4885926fe598282f59de"
EXPECTED_INTERNAL = "a54a7cb1dd949c49f3eaf9bf19940d7a2f22066fa914f885e3245add6bb4768f"
MANUSCRIPT_HASH = "3e2430f1abae4f5a365dffd1913e8135ca32206ee4ffb6f84b9e1b7abb619d19"


def load_json(name: str):
    return json.loads((OUTPUT / name).read_text(encoding="utf-8"))


def test_recovery_task_is_registered_fail_closed():
    tasks = yaml.safe_load((ROOT / "writing/task_registry.yaml").read_text(encoding="utf-8"))["tasks"]
    by_id = {task["task_id"]: task for task in tasks}
    recovery = by_id["BENCH-CORE-RESTORE-T01"]
    assert recovery["task_type"] == "RELEASE_INTEGRITY_RECOVERY"
    assert recovery["status"] == "REVISION_REQUIRED"
    assert recovery["human_approval"] == "PENDING"
    assert recovery["auto_recommend"] is False
    assert by_id["BENCH-CORE-ERRATA-T01"]["resume_allowed"] is False
    assert by_id["BENCH-CORE-ERRATA-T01"]["blocked_by"] == "BENCH-CORE-RESTORE-T01"


def test_integrity_contract_and_backup_failure_are_explicit():
    contract = load_json("expected_v3_integrity_contract.json")
    digests = {row["target"]: row["sha256"] for row in contract["integrity_records"]}
    assert digests["CADMR-Bench/releases/cadmr_bench_v27_core_144_release_v3/release_checksums.sha256"] == EXPECTED_MANIFEST
    assert digests["CADMR-Bench/releases/cadmr_bench_v27_core_144_release_v3/cadmr_bench_v27_core_144_full_internal.json"] == EXPECTED_INTERNAL
    backups = load_json("backup_candidate_inventory.json")
    assert backups["selected_backup"] is None
    assert all(item["trust_decision"].startswith("REJECTED") for item in backups["candidates"])
    validation = load_json("restored_v3_validation_report.json")
    assert validation["restored"] is False
    assert validation["status"] == "NOT_RUN_NO_TRUSTWORTHY_COMPLETE_BACKUP"


def test_v4_and_manuscript_are_preserved():
    report = load_json("v4_preservation_report.json")
    assert report["status"] == "PASS"
    assert report["v4_files_modified"] == 0
    assert report["v4_files_missing"] == 0
    assert report["v4_files_added"] == 0
    assert report["human_review_performed"] is False
    for name in ["merged_draft.md", "final.md", "section_draft.md", "section_human_approval_version.md"]:
        path = ROOT / "writing/sections/03_cadmr_bench" / name
        assert hashlib.sha256(path.read_bytes()).hexdigest() == MANUSCRIPT_HASH


def test_workflow_and_generation_gates_remain_closed():
    state = yaml.safe_load((OUTPUT / "workflow_state_report.yaml").read_text(encoding="utf-8"))
    assert state["section_03"]["status"] == "APPROVAL_SUSPENDED_PENDING_CORE_AUDIT"
    assert state["long_generation"]["status"] == "BLOCKED_PENDING_V4_REVIEW"
    assert state["full_480_generation"] == {"authorized": False, "started": False}
    assert state["destructive_legacy_test"] == {
        "identified": True, "isolated": True, "canonical_release_write_possible": False,
    }
