from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "CADMR-Bench/scripts/run_v28_core_memory_quota_final19.py"


def load_module():
    spec = importlib.util.spec_from_file_location("memory_quota_final19", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_authoritative_reauthor166_package_is_checksum_complete() -> None:
    module = load_module()
    report = module.verify_checksum_inventory()
    assert report["status"] == "PASS"
    assert report["inventory_match"] is True
    assert report["declared_files"] == 573
    assert report["bad_hashes"] == []


def test_final19_authority_fails_closed_without_exact_bulk_correct_patches() -> None:
    module = load_module()
    report = module.verify_authority()
    assert report["recommendation_counts"] == {
        "bulk_confirm_eligible": 127,
        "bulk_correct_eligible": 20,
        "manual_review_required": 0,
        "recommend_reject": 5,
    }
    assert report["candidate_hashes_verified"] == 152
    assert report["pair_atomicity"] == "PASS"
    assert report["correction_authority"]["status"] == "FAIL"
    assert report["correction_authority"]["executable_patch_records"] == 0
    assert report["correction_authority"]["missing_patch_records"] == 20


def test_final19_blocker_contract_is_exact() -> None:
    module = load_module()
    blockers = module.verify_authority()["blockers"]
    assert blockers["atomic_units"] == 12
    assert blockers["unpaired_slots"] == 10
    assert blockers["pair_groups"] == 2
    assert blockers["paired_slots"] == 4
    assert blockers["total_slots"] == 14
    assert blockers["target_memory_counts"] == {"2": 10, "3": 4}


def test_preflight_records_no_adoption_freeze_or_worker_launch() -> None:
    module = load_module()
    before = module.source_snapshot()
    status = module.run_preflight()
    after = module.source_snapshot()
    assert status == "MEMORY_QUOTA_FINAL19_CORRECTION_AUTHORITY_REQUIRED"
    assert before == after
    validation = json.loads((module.OUTPUT / "validation_report.json").read_text())
    manifest = yaml.safe_load((module.OUTPUT / "manifest.yaml").read_text())
    assert validation["fail_closed"] is True
    assert validation["records_frozen"] == 0
    assert validation["worker_jobs_started"] == 0
    assert validation["human_review_queue_created"] is False
    assert manifest["core480"]["locked"] is False
    assert manifest["long"]["generated"] is False
    assert not (module.OUTPUT / "human_review/human_review_queue.jsonl").exists()
