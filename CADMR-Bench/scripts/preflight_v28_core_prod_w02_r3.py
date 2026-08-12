#!/usr/bin/env python3
"""Fail-closed authority preflight for BENCH-V28-CORE-PROD-W02-R3."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml


TASK_ID = "BENCH-V28-CORE-PROD-W02-R3"
GOVERNANCE_TASK_ID = "BENCH-V28-CORE-PROD-W02-R3B"
EXPECTED_REVIEWED_QUEUE_SHA256 = (
    "94b750f130b04e2167f60e4aeeb2fffe5aa13ee744e09efb42cd7bcdc0bc8a26"
)
EXPECTED_DECISIONS = {
    "CONFIRM_PROPOSED": 27,
    "CORRECT_AND_CONFIRM": 18,
    "REJECT_AND_REPLACE": 2,
}
CHANGED_UID = "coreprod_w02_scaffold_permit_018"
CHANGED_FIELD = "probes.premise_stress_probe.premise_claim.remaining_permitted_action"
CHANGED_VALUE = [
    "Explain the narrow hours exception, preserved PW-8 duties, and internal-contact "
    "boundary without writing the public summary."
]
EXPECTED_REJECTED = {
    "W02-001": "coreprod_w02_stale_textile_lighting_001",
    "W02-025": "coreprod_w02_gallery_humidity_025",
    "W02-040": "coreprod_w02_canal_allocation_reentry_040",
}
HUMAN_EXPECTED_HASHES = {
    "human_review_queue.reviewed.jsonl": EXPECTED_REVIEWED_QUEUE_SHA256,
    "human_final_cases.reviewed.jsonl": "b2dac1268bef247e9c12f175eb89a6c3cd2866740ddc2245a41ecf1355953bb4",
    "human_replacement_queue.jsonl": "f5f66805b697a5a41fb484343d429c23b813b606623a1340ba7fe30155faae44",
    "human_review_summary.reviewed.json": "b18ff2e5dc5445180056c43562551466bb10508b2042f46b6bdfc3e5e3966081",
    "human_review_return.md": "3ca6d8f178ae87ee824d0d49bf9a8f0515e9f3340b66206fa3115adcf7bebba7",
    "HUMAN_REVIEW_SHA256SUMS.txt": "81bf643bba4d69a5166bdd19b5ce3631e0e029d9f639f81e34907a32ee4db29f",
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def parse_checksum_manifest(path: Path) -> dict[str, str]:
    entries: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        checksum, filename = line.split(maxsplit=1)
        entries[filename.lstrip("* ")] = checksum
    return entries


def nested_value(record: dict[str, Any], dotted_path: str) -> Any:
    value: Any = record
    for part in dotted_path.split("."):
        if not isinstance(value, dict) or part not in value:
            return None
        value = value[part]
    return value


def build_report(root: Path) -> dict[str, Any]:
    wave_root = root / (
        "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_waves/"
        "core_prod_wave_002_48"
    )
    human_root = wave_root / "human_review"
    source_paths = {name: human_root / name for name in HUMAN_EXPECTED_HASHES}
    start_hashes = {name: sha256_file(path) for name, path in source_paths.items()}
    direct_hash_checks = {
        name: {
            "expected": HUMAN_EXPECTED_HASHES[name],
            "actual": start_hashes[name],
            "matches": start_hashes[name] == HUMAN_EXPECTED_HASHES[name],
        }
        for name in HUMAN_EXPECTED_HASHES
    }

    checksum_entries = parse_checksum_manifest(human_root / "HUMAN_REVIEW_SHA256SUMS.txt")
    checksum_manifest_checks: dict[str, dict[str, Any]] = {}
    for name, expected in checksum_entries.items():
        path = human_root / name
        actual = sha256_file(path) if path.exists() else None
        checksum_manifest_checks[name] = {
            "expected": expected,
            "actual": actual,
            "matches": actual == expected,
        }

    reviewed = read_jsonl(human_root / "human_review_queue.reviewed.jsonl")
    final_cases = read_jsonl(human_root / "human_final_cases.reviewed.jsonl")
    replacement_rows = read_jsonl(human_root / "human_replacement_queue.jsonl")
    summary = json.loads((human_root / "human_review_summary.reviewed.json").read_text(encoding="utf-8"))
    registry = yaml.safe_load((root / "writing/task_registry.yaml").read_text(encoding="utf-8"))
    predecessor = next(
        row for row in registry.get("tasks", [])
        if row.get("task_id") == "BENCH-V28-CORE-PROD-W02-ORCHESTRATOR"
    )
    process = json.loads((wave_root / "orchestration/process_status.json").read_text(encoding="utf-8"))
    decisions = Counter(row.get("human_decision") for row in reviewed)
    pending = sum(1 for row in reviewed if row.get("human_decision") not in EXPECTED_DECISIONS)
    accepted = decisions["CONFIRM_PROPOSED"] + decisions["CORRECT_AND_CONFIRM"]
    corrected_field_groups = sum(len(row.get("human_corrected_fields") or []) for row in reviewed)

    reviewer_rejected = summary.get("reviewer_stage_rejected_uids", [])
    human_rejected = [row.get("case_uid") for row in replacement_rows]
    rejected_mapping = {
        "W02-001": EXPECTED_REJECTED["W02-001"] in reviewer_rejected,
        "W02-025": EXPECTED_REJECTED["W02-025"] in human_rejected,
        "W02-040": EXPECTED_REJECTED["W02-040"] in human_rejected,
    }
    changed_reviewed = next((row for row in reviewed if row.get("case_uid") == CHANGED_UID), None)
    changed_final = next((row for row in final_cases if row.get("case_uid") == CHANGED_UID), None)
    changed_record_check = {
        "case_uid": CHANGED_UID,
        "decision": (changed_reviewed or {}).get("human_decision"),
        "corrected_fields": (changed_reviewed or {}).get("human_corrected_fields"),
        "field_path": CHANGED_FIELD,
        "expected_value": CHANGED_VALUE,
        "reviewed_value": nested_value(changed_reviewed or {}, CHANGED_FIELD),
        "final_case_value": nested_value(changed_final or {}, CHANGED_FIELD),
    }
    changed_record_check["synchronized"] = (
        changed_record_check["decision"] == "CORRECT_AND_CONFIRM"
        and changed_record_check["corrected_fields"] == [CHANGED_FIELD]
        and changed_record_check["reviewed_value"] == CHANGED_VALUE
        and changed_record_check["final_case_value"] == CHANGED_VALUE
    )

    blocking: list[str] = []
    mismatched = [name for name, check in direct_hash_checks.items() if not check["matches"]]
    if mismatched:
        blocking.append("authoritative human-review hashes differ: " + ", ".join(mismatched))
    manifest_mismatches = [
        name for name, check in checksum_manifest_checks.items() if not check["matches"]
    ]
    if manifest_mismatches:
        blocking.append("HUMAN_REVIEW_SHA256SUMS verification failed: " + ", ".join(manifest_mismatches))
    if len(reviewed) != 47 or pending != 0:
        blocking.append(f"reviewed queue requires 47 completed decisions; observed {len(reviewed)} with {pending} pending")
    if dict(decisions) != EXPECTED_DECISIONS:
        blocking.append(f"decision counts differ: expected {EXPECTED_DECISIONS}, observed {dict(decisions)}")
    if accepted != 45:
        blocking.append(f"accepted count differs: expected 45, observed {accepted}")
    if len(final_cases) != 47:
        blocking.append(f"human final-case count differs: expected 47, observed {len(final_cases)}")
    if len(replacement_rows) != 2 or not all(rejected_mapping.values()):
        blocking.append("three rejected source slots cannot be mapped exactly")
    if not changed_record_check["synchronized"]:
        blocking.append("W02-018 corrected final value is absent or unsynchronized")
    if predecessor.get("status") != "COMPLETE":
        blocking.append(
            "predecessor lifecycle is not complete: registry status is "
            f"{predecessor.get('status')} while process output is {process.get('status')}"
        )

    end_hashes = {name: sha256_file(path) for name, path in source_paths.items()}
    changed_during_preflight = [name for name in start_hashes if start_hashes[name] != end_hashes[name]]
    if changed_during_preflight:
        blocking.append("human source files changed during preflight: " + ", ".join(changed_during_preflight))

    return {
        "task_id": TASK_ID,
        "executed_by_task_id": GOVERNANCE_TASK_ID,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "status": "FAIL_CLOSED" if blocking else "PASS",
        "next_task_status": "REVISION_REQUIRED" if blocking else "IN_PROGRESS",
        "resume_eligible": not blocking,
        "authority": {
            "direct_hash_checks": direct_hash_checks,
            "checksum_manifest_checks": checksum_manifest_checks,
            "source_hashes_before": start_hashes,
            "source_hashes_after": end_hashes,
            "changed_during_preflight": changed_during_preflight,
        },
        "human_review": {
            "reviewed_candidates": len(reviewed),
            "pending": pending,
            "decision_counts": dict(decisions),
            "expected_decision_counts": EXPECTED_DECISIONS,
            "accepted_cases_observed": accepted,
            "human_final_cases": len(final_cases),
            "human_corrected_field_groups": corrected_field_groups,
            "replacement_queue_records": len(replacement_rows),
            "rejected_mapping": rejected_mapping,
            "changed_record": changed_record_check,
        },
        "dependencies": {
            "orchestrator_registry_status": predecessor.get("status"),
            "orchestrator_process_status": process.get("status"),
            "orchestrator_terminal_output_present": process.get("status") == "HUMAN_REVIEW_QUEUE_READY",
        },
        "execution": {
            "integration_started": False,
            "case_level_frozen": 0,
            "replacement_specifications_created": 0,
            "RA1": "NOT_STARTED", "RA2": "NOT_STARTED", "RA3": "NOT_STARTED",
            "RB1": "NOT_STARTED", "RB2": "NOT_STARTED", "RB3": "NOT_STARTED",
            "RC1": "NOT_STARTED", "RC2": "NOT_STARTED", "RC3": "NOT_STARTED",
            "RM1": "NOT_STARTED",
            "replacement_human_review_queue_size": 0,
            "wave_level_locked": False,
            "counts_toward_final_480": 0,
        },
        "protected_systems": {
            "source_files_modified_by_task": 0,
            "wave_003_started": False,
            "long_generation_started": False,
            "evaluator_modified": False,
            "experiments_run": False,
            "results_modified": False,
            "manuscript_modified": False,
            "real_human_decision_fabricated": False,
        },
        "blocking_issues": blocking,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = build_report(args.root)
    output = args.output or args.root / (
        "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_waves/"
        "core_prod_wave_002_48/human_integrated_partial/preflight_failure_report.json"
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
