from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "CADMR-Bench/scripts/run_v28_core_final3_successor.py"


def load_module():
    spec = importlib.util.spec_from_file_location("final3_successor", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_owner_authority_is_exact_and_checksum_bound():
    module = load_module()
    authority = module.verify_authority()
    assert authority["status"] == "PASS"
    assert authority["counts"] == {
        "confirm": 16, "correct": 2, "reject": 1, "blockers": 2, "patch_operations": 5,
    }


def test_final_slots_are_three_unpaired_two_memory_contracts():
    module = load_module()
    authority = module.verify_authority()
    assert set(module.FINAL_SLOTS) == {"F420-0298", "F420-0245", "F420-0246"}
    for slot in module.FINAL_SLOTS:
        spec = authority["ledger"][slot]
        assert spec["target_memory_count"] == 2
        assert spec["record_kind"] == "UNPAIRED"
        assert spec["pair_group"] is None
        assert spec["pair_role"] is None


def test_materialization_applies_only_checksum_bound_authority():
    module = load_module()
    report_path = module.OUTPUT / "materialization/materialization_report.json"
    if not report_path.is_file():
        return
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["confirm_applied"] == 16
    assert report["correct_applied"] == 2
    assert report["reject_applied"] == 1
    assert report["patch_operations_applied"] == 5
    assert report["unauthorized_patches"] == 0
    assert report["new_history_events"] == 0
    assert report["new_evidence_items"] == 0
    assert report["semantic_identity_changes"] == 0
    assert report["factory_confirmed"] == 417


def test_human_queue_never_prefills_decisions_or_locks():
    module = load_module()
    manifest_path = module.OUTPUT / "manifest.yaml"
    if not manifest_path.is_file():
        return
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    assert manifest["task_status"] in {"FINAL3_HUMAN_REVIEW_READY", "FINAL3_BLOCKERS_RECORDED"}
    assert manifest["human_decisions_fabricated"] == 0
    assert manifest["core480_locked"] is False
    assert manifest["factory420_locked"] is False
    assert manifest["long_generated"] is False
    queue = load_jsonl(module.HUMAN_REVIEW / "human_review_queue.jsonl")
    assert all(row["human_decision"] == "PENDING" for row in queue)
    assert all(row["successor_case"]["human_decision"] == "PENDING" for row in queue)


def test_success_quota_is_exact_when_three_candidates_exist():
    module = load_module()
    path = module.HUMAN_REVIEW / "quota_preview.json"
    if not path.is_file():
        return
    quota = json.loads(path.read_text(encoding="utf-8"))
    if quota["eligible_successors"] == 3:
        assert quota["provisional_records"] == 480
        assert quota["memory_distribution"] == {"2": 192, "3": 218, "4": 70, "5": 0}
        assert quota["pair_groups"] == 72
        assert quota["paired_records"] == 144
        assert quota["unpaired_records"] == 276
        assert quota["orphaned_pair_members"] == 0
        assert quota["target_met"] is True


def test_output_checksums_cover_every_file():
    module = load_module()
    sums = module.OUTPUT / "SHA256SUMS.txt"
    if not sums.is_file():
        return
    expected = {}
    for line in sums.read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        expected[name] = digest
    actual = {
        str(path.relative_to(module.OUTPUT))
        for path in module.OUTPUT.rglob("*")
        if path.is_file() and path.name != "SHA256SUMS.txt"
    }
    assert set(expected) == actual
    assert all(module.sha256(module.OUTPUT / name) == digest for name, digest in expected.items())
