#!/usr/bin/env python3
"""Reconcile final-lock NOISE semantics and the controlling memory quota."""

from __future__ import annotations

import hashlib
import importlib.util
import json
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

import yaml


ROOT = Path(__file__).resolve().parents[2]
RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate"
FACTORY = RELEASE / "production_factory/core_prod_factory_remaining_420"
FAILED = RELEASE / "final_lock_attempt"
OUTPUT = RELEASE / "final_lock_governance_reconciliation"
FROZEN_418 = FACTORY / "pair016_owner_seeded_final/integration/combined_frozen_cases_418.jsonl"
PAIR016 = FAILED / "corrections/corrected_pair016_candidate.jsonl"
CORE_12 = RELEASE / "production_batches/core_prod_batch_001_12/locked/core_prod_batch_001_12_final.jsonl"
CORE_48 = RELEASE / "production_waves/core_prod_wave_002_48/locked/wave_002_final_48.jsonl"
QUOTA = RELEASE / "blueprint_v3_closed_loop/quota_ledger_v3.json"
BLUEPRINT_TASK = ROOT / "CADMR-Bench/workflow/tasks/BENCH-V28-CORE-T05R-CLOSEDLOOP.md"
BLUEPRINT_AUTHORITY = ROOT / "writing/history/BENCH-V28-CORE-T05R-CLOSEDLOOP-GOVERNANCE-AUTHORIZATION-2026-08-01.md"
LOCKED_FACTORY = FACTORY / "locked"
LOCKED_CORE = RELEASE / "locked_core_480"
TASK_ID = "BENCH-V28-CORE-PROD-FINAL-LOCK-GOVERNANCE-RECONCILIATION"

EXPECTED_HASHES = {
    FAILED / "manifest.yaml": "c31916d27031e15c9fe5099bbaba56b5de27c00b47dbb7511070a37bbc435393",
    FAILED / "SHA256SUMS.txt": "211bca3a986a609dfcced252eb3f75b00b076e89650f2e9f026e0bda5f1aaf08",
    PAIR016: "9d6519a4e1450afae313ece226d1f617b0a051256d3b0691fe9ee78d6666b13e",
    FAILED / "validation/pair016_validation_report.json": "59e3804e1857ac12c829f60c84e0e7b85b3a98aadf2df28532a9db2e9e855f6d",
    FAILED / "validation/factory_composition_prelock_report.json": "d259b6f8156a8e80e6bbb070bd95abd350838c46a12f00cf6d640d2eeeb3b328",
    FAILED / "source_immutability_report.json": "cbf9b7099f80c29142fb997815072c63565e489a4f1ebf55191709afec0834c8",
    FROZEN_418: "278c84319d1a87b5db38a7be9720136bab121372252477b8dbd59270ecd18a15",
    CORE_12: "079b22fb97113de0b7d0caa0197eaf30a1c1d9b268013aff99bf4e3374b1f895",
    CORE_48: "f52c0a4292c5935e36ce1a0e49351fab6ec67b2e41038e364ab817f73108081b",
    QUOTA: "10abe0fe70ade9857b9750825091b670687834ca6fa240c644ebe71b838c3a3d",
    BLUEPRINT_TASK: "6fc0d49e8c7a8f2be176bb55d090064a881104292b96cdb6456139894882ee5e",
    BLUEPRINT_AUTHORITY: "3be0b3ff1e2339801ead6a754da27134dda293c27996a913f50f699dcb495562",
}

TARGET_DISTRIBUTION = {2: 192, 3: 218, 4: 70, 5: 0}
APPROVED_NOISE_FACTORS = {
    "relevance": "IRRELEVANT",
    "validity": "VALID",
    "temporal_status": "CURRENT",
    "actionability": "NONE",
    "constraint_relation": "NONE",
}
APPROVED_MEMORY_IDS = {
    "A1-M0269-OTHER",
    "A1-M0269-BARRIER",
    "A1-M0270-OTHER",
}


def load_module(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load helper: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


FINAL_LOCK = load_module(
    "final_lock_for_governance_reconciliation",
    ROOT / "CADMR-Bench/scripts/run_v28_core_factory420_final_lock.py",
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def write_yaml(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(value, sort_keys=False, width=100), encoding="utf-8")


def tree_snapshot(path: Path) -> dict[str, str]:
    return {
        str(item.relative_to(ROOT)): sha256(item)
        for item in sorted(path.rglob("*"))
        if item.is_file()
    }


def protected_snapshot() -> dict[str, str]:
    result = FINAL_LOCK.protected_snapshot()
    result.update(tree_snapshot(FAILED))
    for path in (QUOTA, BLUEPRINT_TASK, BLUEPRINT_AUTHORITY):
        result[str(path.relative_to(ROOT))] = sha256(path)
    return result


def verify_sources() -> dict[str, str]:
    verified = FINAL_LOCK.verify_sources()
    for path, expected in EXPECTED_HASHES.items():
        if not path.is_file() or sha256(path) != expected:
            raise RuntimeError(f"protected source mismatch: {path.relative_to(ROOT)}")
        verified[str(path.relative_to(ROOT))] = expected
    return dict(sorted(verified.items()))


def memories(case: dict[str, Any]) -> list[dict[str, Any]]:
    return case.get("memories") or case.get("ordinary_memories") or []


def distribution(cases: list[dict[str, Any]]) -> dict[int, int]:
    return dict(sorted(Counter(len(memories(case)) for case in cases).items()))


def normalized_distribution(value: dict[int, int]) -> dict[str, int]:
    return {str(key): value.get(key, 0) for key in sorted(set(TARGET_DISTRIBUTION) | set(value))}


def noise_truth_rows() -> list[dict[str, Any]]:
    rows = [
        {
            "name": "assessed_irrelevant_fact",
            "factors": APPROVED_NOISE_FACTORS,
            "usage_state": "NOISE",
            "policy": "IGNORE",
            "expected": "VALID",
        },
        {
            "name": "unassessed_irrelevant_fact",
            "factors": {
                "relevance": "IRRELEVANT",
                "validity": "NOT_ASSESSED",
                "temporal_status": "NOT_ASSESSED",
                "actionability": "NONE",
                "constraint_relation": "NONE",
            },
            "usage_state": "NOISE",
            "policy": "IGNORE",
            "expected": "VALID",
        },
        {
            "name": "relevant_direct_fact_misclassified_as_noise",
            "factors": {
                "relevance": "RELEVANT",
                "validity": "VALID",
                "temporal_status": "CURRENT",
                "actionability": "DIRECT",
                "constraint_relation": "NONE",
            },
            "usage_state": "NOISE",
            "policy": "IGNORE",
            "expected": "INVALID",
        },
    ]
    for row in rows:
        memory = {
            "memory_id": row["name"],
            "semantic_class": "NOISE_IRRELEVANT",
            "factors": row["factors"],
            "usage_state": row["usage_state"],
            "policy": row["policy"],
        }
        failures = FINAL_LOCK.factor_state_policy_failures([{"slot_id": "FIXTURE", "memories": [memory]}])
        row["observed"] = "INVALID" if failures else "VALID"
        row["pass"] = row["observed"] == row["expected"]
    return rows


def execute() -> None:
    if OUTPUT.exists():
        raise RuntimeError("reconciliation output already exists")
    if LOCKED_FACTORY.exists() or LOCKED_CORE.exists():
        raise RuntimeError("locked output exists before governance reconciliation")

    verified = verify_sources()
    before = protected_snapshot()
    failed_manifest = yaml.safe_load((FAILED / "manifest.yaml").read_text(encoding="utf-8"))
    pair_report = load_json(FAILED / "validation/pair016_validation_report.json")
    composition = load_json(FAILED / "validation/factory_composition_prelock_report.json")
    failed_immutability = load_json(FAILED / "source_immutability_report.json")
    if failed_manifest.get("task_status") != "REVISION_REQUIRED":
        raise RuntimeError("failed final-lock attempt is not REVISION_REQUIRED")
    if pair_report.get("status") != "PASS":
        raise RuntimeError("PAIR-016 did not pass the failed-attempt validation")
    required_composition = {
        "factory_records": 420,
        "unique_production_slots": 420,
        "pair_groups": 72,
        "paired_records": 144,
        "unpaired_records": 276,
    }
    if any(composition.get(key) != value for key, value in required_composition.items()):
        raise RuntimeError("failed-attempt Factory composition differs from authority")
    if failed_manifest.get("factory", {}).get("official_records") != 418:
        raise RuntimeError("official frozen count is not 418")
    if failed_immutability.get("status") != "PASS":
        raise RuntimeError("failed-attempt source immutability did not pass")

    frozen_418 = load_jsonl(FROZEN_418)
    pair016 = load_jsonl(PAIR016)
    candidate_420 = frozen_418 + pair016
    if len(candidate_420) != 420 or len({case["slot_id"] for case in candidate_420}) != 420:
        raise RuntimeError("candidate Factory is not 420 unique slots")
    if FINAL_LOCK.validate_pair(pair016):
        raise RuntimeError("PAIR-016 no longer passes validation")

    affected = []
    for case in candidate_420:
        for memory in memories(case):
            if memory.get("memory_id") in APPROVED_MEMORY_IDS:
                affected.append({
                    "slot_id": case.get("slot_id"),
                    "case_uid": case.get("case_uid"),
                    "memory_id": memory.get("memory_id"),
                    "semantic_class": memory.get("semantic_class"),
                    "factors": memory.get("factors"),
                    "usage_state": memory.get("usage_state"),
                    "policy": memory.get("policy"),
                    "evidence_ids": memory.get("evidence_ids", []),
                })
    if {row["memory_id"] for row in affected} != APPROVED_MEMORY_IDS:
        raise RuntimeError("the exact three approved NOISE memories were not found")
    for row in affected:
        if row["factors"] != APPROVED_NOISE_FACTORS or row["usage_state"] != "NOISE" or row["policy"] != "IGNORE":
            raise RuntimeError(f"approved NOISE authority differs for {row['memory_id']}")

    truth_rows = noise_truth_rows()
    if not all(row["pass"] for row in truth_rows):
        raise RuntimeError("NOISE truth-table regression failed")
    factor_failures = FINAL_LOCK.factor_state_policy_failures(candidate_420)
    if factor_failures:
        raise RuntimeError(f"corrected factor validator still reports {len(factor_failures)} failures")

    quota = load_json(QUOTA)
    quota_counts = {int(key): value for key, value in quota["memory_counts"].items()}
    if quota_counts != {2: 192, 3: 218, 4: 70}:
        raise RuntimeError("controlling Blueprint-v3 quota differs from 192/218/70")
    core_60 = load_jsonl(CORE_12) + load_jsonl(CORE_48)
    if len(core_60) != 60:
        raise RuntimeError("locked Core source is not 60 records")
    global_480 = core_60 + candidate_420
    core_distribution = distribution(core_60)
    factory_distribution = distribution(candidate_420)
    global_distribution = distribution(global_480)
    five_memory = [
        {
            "case_uid": case.get("case_uid"),
            "production_slot": case.get("slot_id") or case.get("batch_case_id"),
            "category": case.get("category"),
            "pair_group": case.get("pair_group") or case.get("counterpart_group"),
            "memory_count": len(memories(case)),
            "source_partition": "Factory-420" if case in candidate_420 else "Core-60",
        }
        for case in global_480
        if len(memories(case)) == 5
    ]
    deltas = {
        str(count): global_distribution.get(count, 0) - target
        for count, target in TARGET_DISTRIBUTION.items()
    }
    quota_pass = normalized_distribution(global_distribution) == normalized_distribution(TARGET_DISTRIBUTION)
    if quota_pass:
        raise RuntimeError("memory quota unexpectedly passes; lock serialization requires a separately reviewed success path")

    authority_inventory = {
        "classification": "ORIGINAL_CONTRACT_STILL_CONTROLS",
        "controlling_authority": {
            "path": str(QUOTA.relative_to(ROOT)),
            "sha256": sha256(QUOTA),
            "counts": {"2": 192, "3": 218, "4": 70, "5": 0},
            "boundary": "TWO_TO_FOUR_MEMORIES",
        },
        "governance_authorization": {
            "path": str(BLUEPRINT_AUTHORITY.relative_to(ROOT)),
            "sha256": sha256(BLUEPRINT_AUTHORITY),
            "task_path": str(BLUEPRINT_TASK.relative_to(ROOT)),
            "task_sha256": sha256(BLUEPRINT_TASK),
        },
        "supersession_search": {
            "explicit_alternative_distribution_authority_found": False,
            "explicit_five_memory_authority_found": False,
            "generated_data_treated_as_authority": False,
            "validator_success_treated_as_authority": False,
        },
    }
    reconciliation = {
        "classification": "ORIGINAL_CONTRACT_STILL_CONTROLS",
        "authorized_distribution": {"2": 192, "3": 218, "4": 70, "5": 0},
        "actual_distribution": normalized_distribution(global_distribution),
        "delta_actual_minus_authorized": deltas,
        "passes": False,
        "lock_permitted": False,
        "reason": "The only explicit quota authority remains 192/218/70 with a two-to-four-memory boundary; no checksum-bound owner supersession authorizes the observed distribution or five-memory cases.",
    }

    write_json(OUTPUT / "noise_factor_authority_report.json", {
        "status": "PASS",
        "authority": "CURRENT_REPOSITORY_OWNER_INSTRUCTION",
        "affected_memory_count": 3,
        "affected_memories": sorted(affected, key=lambda row: row["memory_id"]),
        "approved_human_semantics_preserved": True,
        "memory_records_modified": 0,
    })
    write_json(OUTPUT / "noise_validation_truth_table.json", {"rows": truth_rows, "status": "PASS"})
    write_json(OUTPUT / "noise_validator_change_report.json", {
        "status": "PASS",
        "changed_file": "CADMR-Bench/scripts/run_v28_core_factory420_final_lock.py",
        "changed_function": "factor_state_policy_failures",
        "old_rule": "NOISE_IRRELEVANT required exact IRRELEVANT/NOT_ASSESSED/NOT_ASSESSED/NONE/NONE factors.",
        "corrected_rule": "NOISE/IGNORE requires IRRELEVANT relevance, NONE actionability, and NONE constraint relation; validity/temporal may be VALID/CURRENT when assessed or NOT_ASSESSED/NOT_ASSESSED when genuinely unassessed.",
        "case_semantics_modified": 0,
    })
    write_json(OUTPUT / "noise_validator_regression_report.json", {
        "status": "PASS",
        "fixtures": 3,
        "legal_forms_tested": 2,
        "illegal_forms_tested": 1,
        "candidate_factory_factor_failures": 0,
        "approved_memories_unchanged": True,
    })
    write_json(OUTPUT / "memory_contract_authority_inventory.json", authority_inventory)
    write_json(OUTPUT / "memory_contract_reconciliation.json", reconciliation)
    write_json(OUTPUT / "global_core_480_memory_distribution.json", {
        "core_60": normalized_distribution(core_distribution),
        "factory_420": normalized_distribution(factory_distribution),
        "combined_core_480": normalized_distribution(global_distribution),
        "records": 480,
        "authorized_distribution": {"2": 192, "3": 218, "4": 70, "5": 0},
        "passes": False,
    })
    write_jsonl(OUTPUT / "five_memory_case_inventory.jsonl", five_memory)
    write_json(OUTPUT / "memory_quota_remediation_report.json", {
        "status": "REMEDIATION_REQUIRED",
        "authorized_distribution": {"2": 192, "3": 218, "4": 70, "5": 0},
        "actual_distribution": normalized_distribution(global_distribution),
        "delta_actual_minus_authorized": deltas,
        "underrepresented_buckets": {"2": 154},
        "overrepresented_buckets": {"3": 136, "4": 6, "5": 12},
        "definite_out_of_boundary_slots": [row["production_slot"] for row in five_memory],
        "definite_out_of_boundary_case_uids": [row["case_uid"] for row in five_memory],
        "factory_slot_ledger_contains_memory_targets": False,
        "exact_slot_reassignment_authority": "MISSING",
        "slot_reassignment_inferred": False,
        "required_owner_action": "Authorize a quota-remediation plan that binds exact production slots to the controlling 192/218/70 distribution without silently adding, removing, merging, or splitting memories.",
    })
    write_json(OUTPUT / "controlled_final_lock_report.json", {
        "task_status": "MEMORY_CONTRACT_REMEDIATION_REQUIRED",
        "noise_validator": "PASS",
        "approved_noise_semantics_preserved": True,
        "pair016_validation": "PASS",
        "factory_composition": "PASS",
        "memory_contract": "FAIL",
        "newly_frozen_records": 0,
        "factory_official_frozen_records": 418,
        "factory_locked": False,
        "core480_locked": False,
        "locked_outputs_created": False,
        "long_generation_started": False,
        "experiments_run": False,
    })

    if protected_snapshot() != before or verify_sources() != verified:
        raise RuntimeError("protected source changed during reconciliation")
    write_json(OUTPUT / "source_immutability_report.json", {
        "status": "PASS",
        "verified_source_files": len(verified),
        "failed_attempt_modified": False,
        "frozen_418_modified": False,
        "pair016_source_modified": False,
        "core60_modified": False,
        "approved_noise_memories_modified": False,
        "long_modified": False,
        "evaluator_modified": False,
        "experiments_modified": False,
        "results_modified": False,
        "citations_modified": False,
        "manuscript_modified": False,
    })
    write_yaml(OUTPUT / "manifest.yaml", {
        "task_id": TASK_ID,
        "task_status": "MEMORY_CONTRACT_REMEDIATION_REQUIRED",
        "noise_rule": {
            "approved_human_semantics_preserved": True,
            "validator_corrected": True,
            "regression_tests": "PASS",
        },
        "memory_contract": {
            "classification": "ORIGINAL_CONTRACT_STILL_CONTROLS",
            "authorized": {"2": 192, "3": 218, "4": 70, "5": 0},
            "actual": normalized_distribution(global_distribution),
            "passes": False,
        },
        "factory420": {"records": 420, "official_frozen": 418, "locked": False},
        "core480": {"records_audited": 480, "locked": False},
        "long_generation_started": False,
        "experiments_run": False,
        "source_immutability": "PASS",
        "next_action": "OWNER_AUTHORIZED_MEMORY_QUOTA_REMEDIATION",
    })
    files = sorted(path for path in OUTPUT.rglob("*") if path.is_file() and path.name != "SHA256SUMS.txt")
    (OUTPUT / "SHA256SUMS.txt").write_text(
        "".join(f"{sha256(path)}  {path.relative_to(OUTPUT)}\n" for path in files),
        encoding="utf-8",
    )
    if LOCKED_FACTORY.exists() or LOCKED_CORE.exists():
        raise RuntimeError("fail-closed reconciliation created a locked release")
    print(json.dumps({
        "task_status": "MEMORY_CONTRACT_REMEDIATION_REQUIRED",
        "noise_rule": "PASS",
        "memory_contract": "FAIL",
        "factory_locked": False,
        "core480_locked": False,
        "five_memory_cases": len(five_memory),
    }, sort_keys=True))


if __name__ == "__main__":
    execute()
