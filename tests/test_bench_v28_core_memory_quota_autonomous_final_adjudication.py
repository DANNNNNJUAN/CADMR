from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "CADMR-Bench/scripts/run_v28_core_memory_quota_autonomous_final_adjudication.py"


def load_module():
    spec = importlib.util.spec_from_file_location("autonomous_final_adjudication", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_authority_preflight_is_checksum_bound():
    module = load_module()
    authority = module.verify_inputs()
    assert authority["status"] == "PASS"
    assert (len(authority["risk"]), len(authority["patches"]), len(authority["successors"])) == (5, 20, 13)
    assert authority["f290_ledger"]["target_memory_count"] == 2
    assert authority["f290_ledger"]["pair_group"] is None


def test_output_package_preserves_human_authority_when_present():
    module = load_module()
    output = module.OUTPUT
    if not (output / "manifest.yaml").is_file():
        return
    manifest = yaml.safe_load((output / "manifest.yaml").read_text(encoding="utf-8"))
    assert manifest["task_status"] in {
        "FINAL_OWNER_ADOPTION_PACKAGE_READY",
        "FINAL_OWNER_DECISION_WITH_BLOCKERS_REQUIRED",
    }
    assert manifest["human_decisions_modified"] == 0
    assert manifest["core480_locked"] is False
    assert manifest["long_generated"] is False
    assert manifest["experiments_run"] is False
    for name in ("owner_confirm.jsonl", "owner_correct.jsonl", "owner_reject.jsonl", "final_blockers.jsonl"):
        for row in load_jsonl(output / name):
            assert row.get("human_decision") == "PENDING"
    for row in load_jsonl(output / "exact_patch_registry.jsonl"):
        assert row["patches_applied"] == 0
        assert row["new_history_events"] == 0
        assert row["new_evidence_items"] == 0


def test_quota_preview_never_claims_a_lock_when_present():
    module = load_module()
    path = module.OUTPUT / "quota_preview.json"
    if not path.is_file():
        return
    preview = json.loads(path.read_text(encoding="utf-8"))
    assert preview["core480_locked"] is False
    assert preview["target_memory_distribution"] == {"2": 192, "3": 218, "4": 70, "5": 0}
    if preview["materialized_records_with_f420_0290"] == 480:
        assert preview["materialized_memory_distribution"] == {"2": 192, "3": 218, "4": 70, "5": 0}


def test_pair_recommendations_are_atomic_when_present():
    module = load_module()
    path = module.OUTPUT / "pair_atomic_decisions.jsonl"
    if not path.is_file():
        return
    rows = load_jsonl(path)
    assert all(row["atomic"] is True for row in rows)
    assert all(len(row["member_slots"]) == 2 for row in rows)
    assert all(row["human_decision"] == "PENDING" for row in rows)
