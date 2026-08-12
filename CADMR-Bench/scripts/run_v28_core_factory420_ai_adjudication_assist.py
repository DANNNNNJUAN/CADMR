#!/usr/bin/env python3
"""Fail-closed authority preflight for Factory-420 AI adjudication assistance."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[2]
FACTORY = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_factory/"
    "core_prod_factory_remaining_420"
)
HUMAN = FACTORY / "human_adjudication"
QUEUE = HUMAN / "human_review_queue_416.jsonl"
HARD_REPLACEMENTS = FACTORY / "hard_pair_replacements"
LOCKED = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_waves/"
    "core_prod_wave_002_48/locked"
)
OUT = FACTORY / "ai_adjudication_assist"
TASK_ID = "BENCH-V28-CORE-PROD-FACTORY420-AI-ADJUDICATION-ASSIST"

PROTECTED_HASHES = {
    QUEUE: "1d20280f5eceb503c0b5b81747f2bb442fa68b61aadb57e83c196eea0a5e4033",
    HUMAN / "SHA256SUMS.txt": "8e93a6aab8027946d095a54b5a93e83ec2dbf1fb7f47cd09037557589f61db82",
    HARD_REPLACEMENTS / "SHA256SUMS.txt": "a267fb7a4071be25ab2042cf8ba93218794a4cd27859f20058d1cb23751054c4",
    LOCKED / "SHA256SUMS.txt": "ed58cea82f580923f37a5dff17a3edb22931a4cea4d5f9662069abb7dc345833",
    FACTORY / "compiler/SHA256SUMS.txt": "52eb84c9170b9dbf240cf6871f67fed25e4f376b664cdaed11ee2bb187303468",
    FACTORY / "contracts/SHA256SUMS.txt": "f2b86c729bef795cd33f3aa100eaf3ad679b96c38349cef42524aa4bca9b257f",
}

SOURCE_ROOTS = (
    FACTORY / "authors",
    FACTORY / "reviewers",
    FACTORY / "auditors",
    FACTORY / "compiler",
    FACTORY / "contracts",
    FACTORY / "merge",
    FACTORY / "slot_ledger",
    HUMAN,
    HARD_REPLACEMENTS,
    LOCKED,
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def source_snapshot() -> dict[str, str]:
    snapshot: dict[str, str] = {}
    for source_root in SOURCE_ROOTS:
        if not source_root.exists():
            continue
        for path in sorted(source_root.rglob("*")):
            if not path.is_file() or OUT in path.parents:
                continue
            snapshot[str(path.relative_to(ROOT))] = sha256(path)
    return snapshot


def verify_manifest(path: Path) -> tuple[int, list[str]]:
    checked = 0
    errors: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            expected, name = line.split("  ", 1)
        except ValueError:
            errors.append(f"malformed checksum line in {path.relative_to(ROOT)}")
            continue
        target = path.parent / name
        if not target.exists() or sha256(target) != expected:
            errors.append(f"checksum mismatch: {target.relative_to(ROOT)}")
        checked += 1
    return checked, errors


def checksum_tree(root: Path) -> None:
    rows = []
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.name != "SHA256SUMS.txt":
            rows.append(f"{sha256(path)}  {path.relative_to(root)}")
    (root / "SHA256SUMS.txt").write_text("\n".join(rows) + "\n", encoding="utf-8")


def run_preflight() -> int:
    for path, expected in PROTECTED_HASHES.items():
        if not path.exists() or sha256(path) != expected:
            raise SystemExit(f"protected source hash mismatch: {path.relative_to(ROOT)}")

    before = source_snapshot()
    queue = load_jsonl(QUEUE)
    pair_groups: dict[str, list[dict]] = {}
    for row in queue:
        if row.get("pair_group"):
            pair_groups.setdefault(str(row["pair_group"]), []).append(row)
    complete_pairs = {key: rows for key, rows in pair_groups.items() if len(rows) == 2}
    orphaned = {key: rows for key, rows in pair_groups.items() if len(rows) != 2}
    classifications = Counter(str(row.get("classification")) for row in queue)

    manifest_count = 0
    checksum_entries = 0
    checksum_errors: list[str] = []
    for source_root in SOURCE_ROOTS:
        if not source_root.exists():
            continue
        for manifest in sorted(source_root.rglob("SHA256SUMS.txt")):
            if OUT in manifest.parents:
                continue
            checked, errors = verify_manifest(manifest)
            manifest_count += 1
            checksum_entries += checked
            checksum_errors.extend(errors)

    actual = {
        "reviewer_final_candidates": len(queue),
        "pending_human_decisions": sum(row.get("human_decision") == "PENDING" for row in queue),
        "standard_candidates": classifications["STANDARD_HUMAN_REVIEW"],
        "high_risk_candidates": classifications["HIGH_RISK_HUMAN_REVIEW"],
        "complete_pair_units": len(complete_pairs),
        "orphaned_pair_members": sum(len(rows) for rows in orphaned.values()),
    }
    expected = {
        "reviewer_final_candidates": 416,
        "pending_human_decisions": 416,
        "standard_candidates": 246,
        "high_risk_candidates": 170,
        "complete_pair_units": 70,
        "orphaned_pair_members": 0,
    }
    mismatches = [
        {"field": field, "expected": expected[field], "actual": actual[field]}
        for field in expected
        if actual[field] != expected[field]
    ]
    if checksum_errors:
        mismatches.append({"field": "referenced_artifact_checksums", "expected": "PASS", "actual": "FAIL"})

    orphan_details = []
    for pair_group, rows in sorted(orphaned.items()):
        orphan_details.append({
            "pair_group": pair_group,
            "member_count": len(rows),
            "members": [
                {
                    "slot_id": row.get("slot_id"),
                    "case_uid": row.get("case_uid"),
                    "pair_role": row.get("pair_role"),
                    "reviewer_decision": row.get("reviewer_decision"),
                    "human_decision": row.get("human_decision"),
                }
                for row in rows
            ],
        })

    status = "REVISION_REQUIRED" if mismatches else "AUTHORITY_PREFLIGHT_PASSED"
    OUT.mkdir(parents=True, exist_ok=True)
    write_json(OUT / "authority_preflight_report.json", {
        "task_id": TASK_ID,
        "status": status,
        "queue_path": str(QUEUE.relative_to(ROOT)),
        "queue_sha256": sha256(QUEUE),
        "expected": expected,
        "actual": actual,
        "mismatches": mismatches,
        "orphan_details": orphan_details,
        "checksum_manifests_verified": manifest_count,
        "checksum_entries_verified": checksum_entries,
        "checksum_errors": checksum_errors,
        "adjudicator_shards_started": 0,
        "consensus_merger_started": False,
    })
    write_json(OUT / "source_snapshot_before.json", before)
    after = source_snapshot()
    write_json(OUT / "source_immutability_report.json", {
        "status": "PASS" if before == after else "FAIL",
        "source_files": len(before),
        "changed_files": [key for key in sorted(set(before) | set(after)) if before.get(key) != after.get(key)],
        "queue_sha256_before": before[str(QUEUE.relative_to(ROOT))],
        "queue_sha256_after": after[str(QUEUE.relative_to(ROOT))],
        "human_decisions_modified": 0,
        "pending_human_decisions": actual["pending_human_decisions"],
    })
    (OUT / "manifest.yaml").write_text(yaml.safe_dump({
        "schema_version": "CADMR-FACTORY420-AI-ADJUDICATION-ASSIST-v1",
        "task_id": TASK_ID,
        "status": status,
        "authority_preflight": "FAIL" if mismatches else "PASS",
        "blocking_issue": (
            "PAIR-037 has one orphaned BASE member (F420-0257) in the immutable 416-case queue."
            if orphaned else None
        ),
        "ai_recommendations_created": 0,
        "adjudicator_shards_started": 0,
        "consensus_merger_started": False,
        "human_queue_records": len(queue),
        "human_decisions_modified": 0,
        "pending_human_decisions": actual["pending_human_decisions"],
        "human_approval_inferred": False,
        "human_approval_fabricated": False,
        "replacements_generated": 0,
        "cases_frozen": 0,
        "long_generation_started": False,
        "evaluator_modified": False,
        "experiments_run": False,
        "results_modified": False,
        "citations_modified": False,
        "manuscript_modified": False,
    }, sort_keys=False), encoding="utf-8")
    checksum_tree(OUT)
    print(json.dumps({"status": status, "actual": actual, "mismatches": mismatches}, sort_keys=True))
    return 2 if mismatches else 0


if __name__ == "__main__":
    raise SystemExit(run_preflight())
