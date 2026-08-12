from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "CADMR-Bench/scripts/assemble_v28_core_prod_batch_001_locked.py"


def load_module():
    spec = importlib.util.spec_from_file_location("assemble_batch_001", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_source_authorities_and_human_confirmation_are_verified():
    module = load_module()
    actual = module.source_preflight()
    accepted, replacement, human = module.verify_authorities()
    assert len(actual) == 14
    assert len(accepted) == 11
    assert replacement["case_uid"] == module.REPLACEMENT_UID
    assert human["final_confirmation"] == "CONFIRMED_PROPOSED"


def test_finalization_changes_only_release_metadata():
    module = load_module()
    accepted, replacement, human = module.verify_authorities()
    cases, provenance = module.finalize_cases(accepted, replacement, human)
    assert len(cases) == 12
    assert all(row["semantic_changes"] == 0 for row in provenance)
    assert all(case["case_status"] == "HUMAN_CONFIRMED_PRODUCTION_LOCKED" for case in cases)
    assert all(case["counts_toward_final_480"] is True for case in cases)


def test_batch_validation_has_exact_counts():
    module = load_module()
    accepted, replacement, human = module.verify_authorities()
    cases, _ = module.finalize_cases(accepted, replacement, human)
    report = module.validate_cases(cases)
    assert report["status"] == "PASS"
    assert report["cases"] == 12
    assert report["memories"] == 39
    assert report["probes"] == 36
    assert report["criteria"] == 123
    assert report["counterpart_pairs"] == 0


def test_assembly_writes_exact_locked_package(tmp_path):
    module = load_module()
    output = tmp_path / "locked"
    manifest = module.assemble(output)
    assert manifest["batch_status"] == "HUMAN_CONFIRMED_AND_LOCKED"
    assert {path.name for path in output.iterdir()} == module.OUTPUT_NAMES
    module.verify_checksum_manifest(output, "SHA256SUMS.txt")
    rows = module.load_jsonl(output / "core_prod_batch_001_12_final.jsonl")
    assert len(rows) == 12
    assert module.REJECTED_UID not in {row["case_uid"] for row in rows}


def test_progress_and_batch_002_are_nonexecuting(tmp_path):
    module = load_module()
    output = tmp_path / "locked"
    module.assemble(output)
    progress = json.loads((output / "core_production_progress_ledger.json").read_text())
    batch_002 = json.loads((output / "batch_002_recommendation.json").read_text())
    assert progress == {
        "category_locked_counts": module.EXPECTED_CATEGORIES,
        "completed_production_batches": 1,
        "current_batch": "core_prod_batch_001_12",
        "exemplar_6_counted": False,
        "historical_144_counted": False,
        "locked_production_cases": 12,
        "pilot_18_counted": False,
        "rejected_cases_counted": False,
        "remaining_core_cases": 468,
        "status": "BATCH_001_LOCKED",
        "target_core_cases": 480,
    }
    assert batch_002["authorized"] is False
    assert batch_002["started"] is False
    assert batch_002["proposed_pairs"] == 0


def test_manifest_does_not_claim_full_release_lock(tmp_path):
    module = load_module()
    output = tmp_path / "locked"
    module.assemble(output)
    manifest = yaml.safe_load((output / "manifest.yaml").read_text())
    assert manifest["full_480_lock"] is False
    assert manifest["experiments_run"] is False
    assert manifest["evaluator_modified"] is False
    assert manifest["manuscript_modified"] is False
