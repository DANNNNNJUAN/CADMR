#!/usr/bin/env python3
"""Preflight and run the owner-authorized memory-quota FINAL19 successor.

The current authoritative package does not contain executable JSON Patch
records for its 20 bulk-correct recommendations.  This runner therefore
fails closed at the adoption-authority gate and records a reproducible
diagnostic package without freezing records or starting worker jobs.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable

import yaml


ROOT = Path(__file__).resolve().parents[2]
RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate"
SOURCE = RELEASE / "memory_quota_reauthor166"
OUTPUT = RELEASE / "memory_quota_final19"
TASK_ID = "BENCH-V28-CORE-PROD-MEMORY-QUOTA-FINAL19"

EXPECTED_HASHES = {
    "manifest.yaml": "e9655e6cba4e78c88bf9262a1f302a73c07a8911dc216a83f91c8b526de1cb08",
    "SHA256SUMS.txt": "b46dc201569a7f1122c092fe768e920a80e6e69cc30bb21d1f4a0526c40d1be0",
    "ai_adoption_assist/bulk_confirm_eligible.jsonl": "32a877caf557a7a07a56c0f2086cb1b44a748fe621bc91be43a4954c6e6137ee",
    "ai_adoption_assist/bulk_correct_eligible.jsonl": "18b65bdefa36fd50aedb34388c82c7fe62bc83f592b6506aa1581768ce2f975e",
    "ai_adoption_assist/manual_review_required.jsonl": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
    "ai_adoption_assist/recommend_reject.jsonl": "72140f3bf17b43b202323e362dca3c21715fae8f76327a1f1d134484e9d0bf29",
    "compiler/reviewer_final_successors.jsonl": "58f769c2438718a3f4752cfc23391b750d0522972343fbed02967fb9c4af0f9a",
    "blockers/final_blockers.jsonl": "87b4185d69626b4ea98548f65d326892dfd3037e739110df6b6a81b3a5454520",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stable_hash(value: Any) -> str:
    payload = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True
    ).encode()
    return hashlib.sha256(payload).hexdigest()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )


def write_yaml(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(value, sort_keys=False, width=100), encoding="utf-8")


def source_snapshot() -> dict[str, str]:
    return {
        str(path.relative_to(ROOT)): sha256(path)
        for path in sorted(SOURCE.rglob("*"))
        if path.is_file()
    }


def verify_checksum_inventory() -> dict[str, Any]:
    declared: dict[str, str] = {}
    for line in (SOURCE / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        declared[name] = digest
    actual = {
        str(path.relative_to(SOURCE))
        for path in SOURCE.rglob("*")
        if path.is_file() and path.name != "SHA256SUMS.txt"
    }
    bad = [
        name
        for name, digest in declared.items()
        if not (SOURCE / name).is_file() or sha256(SOURCE / name) != digest
    ]
    authority_bad = [
        name
        for name, digest in EXPECTED_HASHES.items()
        if not (SOURCE / name).is_file() or sha256(SOURCE / name) != digest
    ]
    if set(declared) != actual or bad or authority_bad:
        raise RuntimeError(
            "authoritative Reauthor166 checksum verification failed: "
            f"inventory={set(declared) == actual}, bad={bad}, authority_bad={authority_bad}"
        )
    return {
        "status": "PASS",
        "declared_files": len(declared),
        "actual_files": len(actual),
        "inventory_match": True,
        "bad_hashes": [],
        "authority_hashes": EXPECTED_HASHES,
    }


def patch_operations(row: dict[str, Any]) -> list[dict[str, Any]] | None:
    direct = row.get("json_patch_operations")
    if isinstance(direct, list):
        return direct
    by_slot = row.get("json_patch_operations_by_slot")
    if isinstance(by_slot, dict):
        operations = by_slot.get(row.get("slot_id"))
        if isinstance(operations, list):
            return operations
    return None


def verify_authority() -> dict[str, Any]:
    manifest = yaml.safe_load((SOURCE / "manifest.yaml").read_text(encoding="utf-8"))
    expected_manifest = {
        "required_slots": 166,
        "eligible_successors": 152,
        "final_blockers": 14,
    }
    if manifest.get("reauthoring") != {
        **expected_manifest,
        "human_review": "PENDING",
    }:
        raise RuntimeError("Reauthor166 manifest counts do not match FINAL19 authority")

    names = (
        "bulk_confirm_eligible",
        "bulk_correct_eligible",
        "manual_review_required",
        "recommend_reject",
    )
    lists = {
        name: load_jsonl(SOURCE / f"ai_adoption_assist/{name}.jsonl")
        for name in names
    }
    counts = {name: len(rows) for name, rows in lists.items()}
    if counts != {
        "bulk_confirm_eligible": 127,
        "bulk_correct_eligible": 20,
        "manual_review_required": 0,
        "recommend_reject": 5,
    }:
        raise RuntimeError(f"recommendation counts mismatch: {counts}")

    successors = {
        row["slot_id"]: row
        for row in load_jsonl(SOURCE / "compiler/reviewer_final_successors.jsonl")
    }
    listed_slots: list[str] = []
    hash_errors: list[str] = []
    recommendation_errors: list[str] = []
    for name, rows in lists.items():
        for row in rows:
            slot = str(row.get("slot_id"))
            listed_slots.append(slot)
            candidate = successors.get(slot)
            if candidate is None or stable_hash(candidate) != row.get("candidate_sha256"):
                hash_errors.append(slot)
            if row.get("recommendation") != name or row.get("human_decision") != "PENDING":
                recommendation_errors.append(slot)
    if len(listed_slots) != 152 or len(set(listed_slots)) != 152:
        raise RuntimeError("recommendation lists do not partition 152 unique successors")
    if hash_errors or recommendation_errors:
        raise RuntimeError(
            f"recommendation authority mismatch: hash={hash_errors}, fields={recommendation_errors}"
        )

    pair_members: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for name, rows in lists.items():
        for row in rows:
            if row.get("pair_group"):
                pair_members[str(row["pair_group"])].append((str(row["slot_id"]), name))
    split_pairs = {
        pair_id: members
        for pair_id, members in pair_members.items()
        if len(members) != 2 or len({name for _, name in members}) != 1
    }
    if split_pairs:
        raise RuntimeError(f"recommendation lists violate pair atomicity: {split_pairs}")

    blocker_rows = load_jsonl(SOURCE / "blockers/final_blockers.jsonl")
    blocker_slots = [slot for row in blocker_rows for slot in row.get("target_slots", [])]
    ledger = {
        row["slot_id"]: row
        for row in load_jsonl(SOURCE / "slot_ledger/successor_slots_166.jsonl")
    }
    target_counts = Counter(ledger[slot]["target_memory_count"] for slot in blocker_slots)
    unpaired = [row for row in blocker_rows if not str(row.get("unit_id", "")).startswith("PAIR-")]
    pairs = [row for row in blocker_rows if str(row.get("unit_id", "")).startswith("PAIR-")]
    if (
        len(blocker_rows) != 12
        or len(blocker_slots) != 14
        or len(unpaired) != 10
        or len(pairs) != 2
        or sorted(row["unit_id"] for row in pairs) != ["PAIR-064", "PAIR-072"]
        or target_counts != Counter({2: 10, 3: 4})
    ):
        raise RuntimeError("14-slot blocker composition does not match FINAL19 authority")

    correction_rows = lists["bulk_correct_eligible"]
    missing_patch_rows = []
    executable_patch_rows = []
    for row in correction_rows:
        operations = patch_operations(row)
        patch_digest = row.get("patch_sha256") or row.get("json_patch_sha256")
        if operations is None or not operations or not patch_digest:
            missing_patch_rows.append({
                "slot_id": row["slot_id"],
                "candidate_sha256": row["candidate_sha256"],
                "missing_fields": [
                    name
                    for name, present in (
                        ("json_patch_operations", bool(operations)),
                        ("patch_sha256", bool(patch_digest)),
                    )
                    if not present
                ],
            })
        else:
            executable_patch_rows.append(row["slot_id"])

    return {
        "recommendation_counts": counts,
        "recommendation_hashes_verified": True,
        "candidate_hashes_verified": 152,
        "pair_atomicity": "PASS",
        "pair_groups_by_list": {
            pair_id: [slot for slot, _ in members]
            for pair_id, members in sorted(pair_members.items())
        },
        "blockers": {
            "atomic_units": 12,
            "unpaired_slots": 10,
            "pair_groups": 2,
            "paired_slots": 4,
            "total_slots": 14,
            "target_memory_counts": {"2": 10, "3": 4},
            "slots": blocker_slots,
        },
        "correction_authority": {
            "required_records": 20,
            "executable_patch_records": len(executable_patch_rows),
            "missing_patch_records": len(missing_patch_rows),
            "missing": missing_patch_rows,
            "status": "FAIL",
        },
    }


def write_checksums() -> None:
    paths = sorted(
        path for path in OUTPUT.rglob("*")
        if path.is_file() and path.name != "SHA256SUMS.txt"
    )
    (OUTPUT / "SHA256SUMS.txt").write_text(
        "".join(f"{sha256(path)}  {path.relative_to(OUTPUT)}\n" for path in paths),
        encoding="utf-8",
    )


def run_preflight() -> str:
    before = source_snapshot()
    checksum_report = verify_checksum_inventory()
    authority = verify_authority()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    write_json(OUTPUT / "authority/source_checksum_verification.json", checksum_report)
    write_json(OUTPUT / "authority/adoption_authority_preflight.json", authority)
    write_jsonl(
        OUTPUT / "authority/missing_bulk_correct_patch_authority.jsonl",
        authority["correction_authority"]["missing"],
    )
    write_yaml(OUTPUT / "authority/owner_adoption_record.yaml", {
        "task_id": TASK_ID,
        "authority_scope": "CHECKSUM_BOUND_REAUTHOR166_RECOMMENDATION_LISTS",
        "source_hashes": EXPECTED_HASHES,
        "bulk_confirm": {
            "records": 127,
            "owner_decision": "CONFIRM_PROPOSED",
            "authority_executable": True,
        },
        "bulk_correct": {
            "records": 20,
            "owner_decision": "CORRECT_AND_CONFIRM",
            "authority_executable": False,
            "reason": "The checksum-bound list contains no exact JSON Patch operations or patch hashes.",
        },
        "recommend_reject": {
            "records": 5,
            "human_decision": "PENDING",
            "treated_as_human_rejection": False,
        },
        "adoption_applied": False,
        "records_frozen": 0,
    })

    status = "MEMORY_QUOTA_FINAL19_CORRECTION_AUTHORITY_REQUIRED"
    validation = {
        "task_id": TASK_ID,
        "status": status,
        "fail_closed": True,
        "source_checksum_inventory": "PASS",
        "recommendation_lists": "PASS",
        "blocker_ledger": "PASS",
        "correction_patch_authority": "FAIL",
        "adoption_started": False,
        "records_frozen": 0,
        "worker_jobs_started": 0,
        "human_review_queue_created": False,
        "source_immutability": "PASS" if source_snapshot() == before else "FAIL",
    }
    write_json(OUTPUT / "validation_report.json", validation)
    write_yaml(OUTPUT / "manifest.yaml", {
        "task_id": TASK_ID,
        "task_status": status,
        "authoritative_package_verification": "PASS",
        "recommendation_list_hash_verification": "PASS",
        "correction_authority": {
            "status": "DETAILS_REQUIRED",
            "required_patch_records": 20,
            "registered_executable_patch_records": 0,
        },
        "reauthoring": {
            "adopted_and_frozen_successors": 0,
            "pending_existing_successors": 5,
            "blocker_slots": 14,
            "blocker_successors_eligible": 0,
            "final_reauthor_blockers": 14,
        },
        "factory420": {"locked": False},
        "core480": {"locked": False},
        "long": {"generated": False},
        "experiments": {"run": False},
        "source_immutability": validation["source_immutability"],
        "next_owner_action": (
            "Provide one checksum-bound executable JSON Patch record, including exact operations "
            "and patch hash, for each of the 20 bulk-correct UIDs; then authorize a successor resume."
        ),
    })
    write_checksums()
    if source_snapshot() != before:
        raise RuntimeError("protected Reauthor166 source changed")
    print(json.dumps({
        "status": status,
        "package_files_verified": checksum_report["declared_files"],
        "bulk_confirm_authority": 127,
        "bulk_correct_authority_missing": 20,
        "worker_jobs_started": 0,
    }, sort_keys=True))
    return status


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("preflight", "run-all"))
    args = parser.parse_args()
    run_preflight()
    return 2 if args.phase == "run-all" else 0


if __name__ == "__main__":
    raise SystemExit(main())
