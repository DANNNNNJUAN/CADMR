from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "CADMR-Bench/scripts/run_v28_core_final21_convergence.py"


def load_module():
    spec = importlib.util.spec_from_file_location("final21_convergence", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_final21_authority_is_checksum_bound_and_exact():
    module = load_module()
    authority = module.verify_inputs()
    assert authority["status"] == "PASS"
    assert len(authority["confirmed"]) == 399
    assert len(authority["queue"]) == 18
    assert sorted(slot for row in authority["blockers"] for slot in row["target_slots"]) == list(module.BLOCKER_SLOTS)
    assert authority["quota"]["memory_distribution"] == {"2": 189, "3": 218, "4": 70, "5": 0}


def test_blocker_slots_are_three_unpaired_two_memory_records():
    module = load_module()
    authority = module.verify_inputs()
    assert authority["pair_determination"]["F420-0245_F420-0246_atomic_pair"] is False
    for slot in module.BLOCKER_SLOTS:
        assert authority["ledger"][slot]["target_memory_count"] == 2
        assert authority["ledger"][slot]["pair_group"] is None
        assert authority["ledger"][slot]["pair_role"] is None


def test_probe_gate_uses_canonical_schema_keys():
    module = load_module()
    assert module.has_exact_probes({"probes": {"treatment_probe": {}, "premise_probe": {}, "execution_probe": {}}})
    assert not module.has_exact_probes({"probes": {"treatment": {}, "premise": {}, "execution": {}}})


def test_quota_base_includes_locked_core60_and_confirmed_factory399():
    module = load_module()
    authority = module.verify_inputs()
    base = module.base_confirmed_distribution(authority)
    assert sum(base.values()) == 459
    assert dict(base) == {2: 175, 3: 214, 4: 70}


def test_stale_branch_b_attempt_artifacts_are_pruned(tmp_path):
    module = load_module()
    module.OUTPUT = tmp_path
    author_dir = tmp_path / "branch_b_final3/authors"
    selected_dir = tmp_path / "branch_b_final3/selected"
    log_dir = tmp_path / "logs"
    for directory in (author_dir, selected_dir, log_dir):
        directory.mkdir(parents=True)
    keep = author_dir / "F420-0184_attempt_1.jsonl"
    stale_author = author_dir / "F420-0184_attempt_2.jsonl"
    stale_selected = selected_dir / "F420-0184_attempt_2.json"
    stale_log = log_dir / "branch_b_author_attempt2_B-A-F420-0184-2.log"
    for path in (keep, stale_author, stale_selected, stale_log):
        path.write_text("checkpoint\n", encoding="utf-8")

    removed = module.prune_stale_branch_b_attempt_artifacts(
        [{"production_slot": "F420-0184", "attempt": 1}]
    )

    assert keep.is_file()
    assert not stale_author.exists()
    assert not stale_selected.exists()
    assert not stale_log.exists()
    assert len(removed) == 3


def test_output_package_never_claims_human_authority_or_locks():
    module = load_module()
    if not (module.OUTPUT / "manifest.yaml").is_file():
        return
    manifest = yaml.safe_load((module.OUTPUT / "manifest.yaml").read_text(encoding="utf-8"))
    assert manifest["task_status"] in {"FINAL_CORE480_OWNER_ADOPTION_PACKAGE_READY", "FINAL_CORE480_OWNER_DECISION_WITH_BLOCKERS_REQUIRED"}
    assert manifest["human_decisions_modified"] == 0
    assert manifest["core480_locked"] is False
    assert manifest["factory420_locked"] is False
    assert manifest["long_generated"] is False
    assert manifest["experiments_run"] is False
    for name in ("owner_confirm.jsonl", "owner_correct.jsonl", "owner_reject.jsonl", "final_blockers.jsonl"):
        assert all(row.get("human_decision") == "PENDING" for row in load_jsonl(module.OUTPUT / name))
    assert all(row.get("patches_applied") == 0 for row in load_jsonl(module.OUTPUT / "exact_patch_registry.jsonl"))


def test_quota_preview_is_exact_if_all_candidates_materialize():
    module = load_module()
    path = module.OUTPUT / "quota_preview.json"
    if not path.is_file():
        return
    quota = json.loads(path.read_text(encoding="utf-8"))
    assert quota["core480_locked"] is False
    assert quota["target_memory_distribution"] == {"2": 192, "3": 218, "4": 70, "5": 0}
    if quota["projected_materialized_core_records"] == 480:
        assert quota["projected_materialized_memory_distribution"] == {"2": 192, "3": 218, "4": 70, "5": 0}
        assert (quota["pair_groups"], quota["paired_records"], quota["unpaired_records"], quota["orphaned_pair_members"]) == (72, 144, 276, 0)
