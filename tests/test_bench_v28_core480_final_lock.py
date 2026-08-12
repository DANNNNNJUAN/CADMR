from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "CADMR-Bench/scripts/run_v28_core480_final_lock.py"


def load_runner():
    spec = importlib.util.spec_from_file_location("core480_final_lock", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_final_authority_and_case_contract_are_checksum_bound():
    runner = load_runner()
    verified = runner.verify_sources()
    assert runner.sha256(runner.QUEUE) == runner.QUEUE_SHA256
    assert str(runner.QUEUE.relative_to(runner.ROOT)) in verified
    row = runner.load_jsonl(runner.QUEUE)[0]
    assert row["case_uid"] == runner.CASE_UID
    assert row["human_decision"] == "PENDING"
    report = runner.validate_final_case(row["successor_case"])
    assert report["status"] == "PASS"
    assert report["hidden_extra_memories"] == 0
    assert report["state_policy_mismatches"] == 0


def test_factory_and_core_prelock_contracts_pass():
    runner = load_runner()
    row = runner.load_jsonl(runner.QUEUE)[0]
    cases = runner.load_jsonl(runner.FACTORY_SOURCE) + [row["successor_case"]]
    factory = runner.factory_validation(cases)
    assert factory["status"] == "PASS"
    assert factory["factory_records"] == 420
    assert factory["memory_distribution"] == {"2": 174, "3": 191, "4": 55, "5": 0}
    assert factory["counterpart_pair_groups"] == 72
    assert factory["paired_records"] == 144
    assert factory["unpaired_records"] == 276
    assert factory["split_failures"] == []
    core60 = runner.load_jsonl(runner.CORE_12) + runner.load_jsonl(runner.CORE_48)
    locked_factory = [runner.lock_factory_case(case) for case in cases]
    core = runner.core_validation(core60, locked_factory)
    assert core["status"] == "PASS"
    assert core["memory_distribution"] == {"2": 192, "3": 218, "4": 70, "5": 0}
    assert core["unpaired_records"] == 336


def test_final_lock_builds_complete_packages_without_semantic_changes(tmp_path, monkeypatch):
    runner = load_runner()
    completed = tmp_path / "completed_return"
    locked_factory = tmp_path / "factory_locked"
    locked_core = tmp_path / "core_locked"
    monkeypatch.setattr(runner, "COMPLETED_RETURN", completed)
    monkeypatch.setattr(runner, "LOCKED_FACTORY", locked_factory)
    monkeypatch.setattr(runner, "LOCKED_CORE", locked_core)
    before = runner.source_tree_snapshot()
    result = runner.execute()
    assert result["task_status"] == "CADMR_V28_CORE_480_LOCKED"
    assert result["factory_confirmed"] == 420
    assert result["core_records"] == 480
    assert result["semantic_changes"] == 0
    assert runner.source_tree_snapshot() == before
    assert len(runner.load_jsonl(locked_factory / "factory_core_420_final.jsonl")) == 420
    assert len(runner.load_jsonl(locked_core / "cadmr_bench_v28_core_480.jsonl")) == 480
    assert len(runner.load_jsonl(locked_factory / "factory_pair_groups_72.jsonl")) == 72
    assert len(runner.load_jsonl(locked_core / "core_unpaired_final.jsonl")) == 336
    manifest = yaml.safe_load((locked_core / "release_manifest.yaml").read_text())
    assert manifest["status"] == "HUMAN_CONFIRMED_AND_LOCKED"
    assert manifest["long_generation"] == {"authorized": False, "started": False}
    reviewed = runner.load_jsonl(completed / "human_review_queue.reviewed.jsonl")[0]
    assert reviewed["human_decision"] == "CONFIRM_PROPOSED"
    assert reviewed["successor_case"]["human_decision"] == "CONFIRM_PROPOSED"


def test_hash_mismatch_fails_before_any_lock_output(tmp_path, monkeypatch):
    runner = load_runner()
    monkeypatch.setattr(runner, "QUEUE_SHA256", "0" * 64)
    monkeypatch.setattr(runner, "COMPLETED_RETURN", tmp_path / "completed_return")
    monkeypatch.setattr(runner, "LOCKED_FACTORY", tmp_path / "factory_locked")
    monkeypatch.setattr(runner, "LOCKED_CORE", tmp_path / "core_locked")
    try:
        runner.execute()
    except RuntimeError as exc:
        assert "queue hash mismatch" in str(exc)
    else:
        raise AssertionError("hash mismatch did not fail closed")
    assert not (tmp_path / "completed_return").exists()
    assert not (tmp_path / "factory_locked").exists()
    assert not (tmp_path / "core_locked").exists()


def test_required_release_files_are_declared_by_the_builder():
    runner = load_runner()
    source = SCRIPT.read_text(encoding="utf-8")
    for name in (
        "factory_core_420_final.jsonl", "factory_memories_final.jsonl",
        "factory_probes_final.jsonl", "factory_criteria_final.jsonl",
        "factory_action_envelopes_final.jsonl", "factory_pair_groups_72.jsonl",
        "factory_unpaired_276.jsonl", "factory_validation_report.json",
        "cadmr_bench_v28_core_480.jsonl", "core_memories.jsonl", "core_probes.jsonl",
        "core_criteria.jsonl", "core_action_envelopes.jsonl", "core_pair_groups_72.jsonl",
        "core_unpaired_final.jsonl", "core_validation_report.json", "release_manifest.yaml",
    ):
        assert name in source
    assert runner.TASK_ID == "BENCH-V28-CORE-PROD-CORE480-FINAL-LOCK"
