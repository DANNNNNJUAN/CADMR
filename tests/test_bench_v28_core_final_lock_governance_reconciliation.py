import hashlib
import importlib.util
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate"
OUTPUT = RELEASE / "final_lock_governance_reconciliation"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


FINAL_LOCK = load_module(
    "final_lock_noise_regression",
    ROOT / "CADMR-Bench/scripts/run_v28_core_factory420_final_lock.py",
)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_noise_validator_accepts_both_authorized_forms_and_rejects_relevant_direct():
    legal = [
        {
            "relevance": "IRRELEVANT", "validity": "VALID", "temporal_status": "CURRENT",
            "actionability": "NONE", "constraint_relation": "NONE",
        },
        {
            "relevance": "IRRELEVANT", "validity": "NOT_ASSESSED",
            "temporal_status": "NOT_ASSESSED", "actionability": "NONE",
            "constraint_relation": "NONE",
        },
    ]
    for factors in legal:
        case = {"slot_id": "fixture", "memories": [{
            "memory_id": "noise", "semantic_class": "NOISE_IRRELEVANT",
            "factors": factors, "usage_state": "NOISE", "policy": "IGNORE",
        }]}
        assert FINAL_LOCK.factor_state_policy_failures([case]) == []
    invalid = {"slot_id": "fixture", "memories": [{
        "memory_id": "relevant", "semantic_class": "NOISE_IRRELEVANT",
        "factors": {
            "relevance": "RELEVANT", "validity": "VALID", "temporal_status": "CURRENT",
            "actionability": "DIRECT", "constraint_relation": "NONE",
        },
        "usage_state": "NOISE", "policy": "IGNORE",
    }]}
    assert len(FINAL_LOCK.factor_state_policy_failures([invalid])) == 1


def test_three_human_authorized_noise_memories_are_preserved():
    report = json.loads((OUTPUT / "noise_factor_authority_report.json").read_text())
    assert report["status"] == "PASS"
    assert report["approved_human_semantics_preserved"] is True
    assert report["memory_records_modified"] == 0
    assert {row["memory_id"] for row in report["affected_memories"]} == {
        "A1-M0269-OTHER", "A1-M0269-BARRIER", "A1-M0270-OTHER",
    }
    for row in report["affected_memories"]:
        assert row["factors"] == {
            "relevance": "IRRELEVANT", "validity": "VALID", "temporal_status": "CURRENT",
            "actionability": "NONE", "constraint_relation": "NONE",
        }
        assert row["usage_state"] == "NOISE"
        assert row["policy"] == "IGNORE"


def test_memory_contract_fails_closed_with_exact_distribution():
    reconciliation = json.loads((OUTPUT / "memory_contract_reconciliation.json").read_text())
    assert reconciliation["classification"] == "ORIGINAL_CONTRACT_STILL_CONTROLS"
    assert reconciliation["authorized_distribution"] == {"2": 192, "3": 218, "4": 70, "5": 0}
    assert reconciliation["actual_distribution"] == {"2": 38, "3": 354, "4": 76, "5": 12}
    assert reconciliation["delta_actual_minus_authorized"] == {"2": -154, "3": 136, "4": 6, "5": 12}
    assert reconciliation["passes"] is False
    assert reconciliation["lock_permitted"] is False


def test_five_memory_inventory_and_lock_state():
    rows = [json.loads(line) for line in (OUTPUT / "five_memory_case_inventory.jsonl").read_text().splitlines()]
    assert len(rows) == 12
    assert {row["production_slot"] for row in rows} == {
        "F420-0257", "F420-0258", "F420-0403", "F420-0404", "F420-0407",
        "F420-0408", "F420-0411", "F420-0412", "F420-0413", "F420-0414",
        "F420-0419", "F420-0420",
    }
    manifest = yaml.safe_load((OUTPUT / "manifest.yaml").read_text())
    assert manifest["task_status"] == "MEMORY_CONTRACT_REMEDIATION_REQUIRED"
    assert manifest["factory420"]["locked"] is False
    assert manifest["core480"]["locked"] is False


def test_source_immutability_and_output_checksums():
    report = json.loads((OUTPUT / "source_immutability_report.json").read_text())
    assert report["status"] == "PASS"
    assert all(value is False for key, value in report.items() if key.endswith("_modified"))
    expected_source_hashes = {
        RELEASE / "final_lock_attempt/manifest.yaml": "c31916d27031e15c9fe5099bbaba56b5de27c00b47dbb7511070a37bbc435393",
        RELEASE / "production_factory/core_prod_factory_remaining_420/pair016_owner_seeded_final/integration/combined_frozen_cases_418.jsonl": "278c84319d1a87b5db38a7be9720136bab121372252477b8dbd59270ecd18a15",
        RELEASE / "blueprint_v3_closed_loop/quota_ledger_v3.json": "10abe0fe70ade9857b9750825091b670687834ca6fa240c644ebe71b838c3a3d",
    }
    assert all(sha256(path) == digest for path, digest in expected_source_hashes.items())
    checksums = {}
    for line in (OUTPUT / "SHA256SUMS.txt").read_text().splitlines():
        digest, name = line.split("  ", 1)
        checksums[name] = digest
    expected = {
        str(path.relative_to(OUTPUT)) for path in OUTPUT.rglob("*")
        if path.is_file() and path.name != "SHA256SUMS.txt"
    }
    assert set(checksums) == expected
    assert all(sha256(OUTPUT / name) == digest for name, digest in checksums.items())
