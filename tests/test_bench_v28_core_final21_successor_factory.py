from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "CADMR-Bench/scripts/run_v28_core_final21_successor_factory.py"


def load_module():
    spec = importlib.util.spec_from_file_location("final21_successor_factory", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_owner_authority_is_exactly_bound():
    module = load_module()
    authority = module.verify_authority()
    assert authority["counts"] == {"confirm": 14, "correct": 4, "reject": 21, "blocker": 0, "patch_operations": 10}
    assert module.sha256(module.AUTHORITY / "owner_adoption_statement.md") == module.OWNER_STATEMENT_SHA256


def test_materialization_and_final21_ledger_are_exact():
    module = load_module()
    authority = module.verify_authority()
    materialized = module.materialize(authority)
    ledger = module.build_final21_ledger(authority, materialized)
    assert len(materialized["confirmed"]) == 399
    assert len(ledger) == 21
    assert len({row["slot_id"] for row in ledger}) == 21
    assert sum(bool(row.get("pair_group")) for row in ledger) == 4
    assert sum(not row.get("pair_group") for row in ledger) == 17
    assert sorted({row.get("pair_group") for row in ledger if row.get("pair_group")}) == ["PAIR-037", "PAIR-069"]


def test_final_package_preserves_pending_human_review_when_present():
    module = load_module()
    if not (module.OUTPUT / "manifest.yaml").is_file():
        return
    manifest = yaml.safe_load((module.OUTPUT / "manifest.yaml").read_text(encoding="utf-8"))
    assert manifest["task_status"] == "FINAL21_HUMAN_REVIEW_READY"
    assert manifest["factory"]["confirmed_records"] == 399
    assert manifest["factory"]["successor_slots"] == 21
    assert manifest["factory"]["locked"] is False
    assert manifest["long"]["generated"] is False
    queue = load_jsonl(module.HUMAN_REVIEW / "human_review_queue.jsonl")
    assert all(row["human_decision"] == "PENDING" for row in queue)
    assert all(row["successor_case"]["human_decision"] == "PENDING" for row in queue)
    registry = yaml.safe_load((ROOT / "writing/task_registry.yaml").read_text(encoding="utf-8"))
    task = next(
        row for row in registry["tasks"]
        if row["task_id"] == module.TASK_ID
    )
    assert task["factory"]["eligible_successors"] == manifest["factory"]["eligible_successors"]
    assert task["factory"]["final_blockers"] == manifest["factory"]["final_blockers"]


def test_quota_preview_is_exact_when_all_successors_are_eligible():
    module = load_module()
    path = module.HUMAN_REVIEW / "quota_preview.json"
    if not path.is_file():
        return
    quota = json.loads(path.read_text(encoding="utf-8"))
    assert quota["core480_locked"] is False
    if quota["all_successors_eligible"]:
        assert quota["status"] == "PASS"
        assert quota["final_records"] == 480
        assert quota["memory_distribution"] == {"2": 192, "3": 218, "4": 70, "5": 0}
        assert (quota["pair_groups"], quota["paired_records"], quota["unpaired_records"]) == (72, 144, 276)
        assert quota["orphaned_pair_members"] == 0
