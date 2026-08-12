from __future__ import annotations

import importlib.util
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "CADMR-Bench/scripts/run_v28_core_factory420_consolidated_resolution.py"


def load_module():
    spec = importlib.util.spec_from_file_location("factory420_consolidated", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def load_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def test_authority_and_successor_partition_are_exact():
    module = load_module()
    module.verify_protected()
    out = module.OUT
    authority = json.loads((out / "owner_pair_rejection_authority.json").read_text())
    pending = load_jsonl(out / "successor_pending_queue_176.jsonl")
    ledger = load_jsonl(out / "replacement_slot_ledger_21.jsonl")
    assert authority["rejected_pair_count"] == 8
    assert authority["rejected_records"] == 16
    assert authority["pair_atomicity"] is True
    assert len(pending) == 176
    assert all(row["human_decision"] == "PENDING" for row in pending)
    assert len(ledger) == 21
    assert sum(row["generation"] == "NEW" for row in ledger) == 19
    assert sum(row["generation"] == "PRESERVED_EXISTING" for row in ledger) == 2


def test_jobs_are_isolated_and_pair_preserving():
    module = load_module()
    out = module.OUT
    author_jobs = load_jsonl(out / "replacement/orchestration/author_jobs.jsonl")
    adjudicator_jobs = load_jsonl(out / "second_pass/orchestration/adjudicator_jobs.jsonl")
    assert len(author_jobs) == 10
    assert len({row["job_id"] for row in author_jobs}) == 10
    assert len(adjudicator_jobs) == 8
    assert sum(row["records"] for row in adjudicator_jobs) == 176
    pair_to_jobs = {}
    for job in adjudicator_jobs:
        rows = load_jsonl(out / f"second_pass/jobs/{job['job_id']}/input/records.jsonl")
        for row in rows:
            if row.get("pair_group"):
                pair_to_jobs.setdefault(row["pair_group"], set()).add(job["job_id"])
    assert all(len(jobs) == 1 for jobs in pair_to_jobs.values())


def test_completed_manifest_preserves_governance_if_present():
    module = load_module()
    manifest_path = module.OUT / "manifest.yaml"
    if not manifest_path.exists():
        return
    import yaml

    manifest = yaml.safe_load(manifest_path.read_text())
    assert manifest["status"] == "CONSOLIDATED_RESOLUTION_READY"
    assert manifest["factory"]["case_level_frozen"] == 223
    assert manifest["replacement"]["total_slots"] == 21
    assert manifest["replacement"]["newly_generated_slots"] == 19
    assert manifest["second_pass"]["human_decisions_modified"] == 0
    assert manifest["long_generation_started"] is False
    assert manifest["human_approval_fabricated"] is False
