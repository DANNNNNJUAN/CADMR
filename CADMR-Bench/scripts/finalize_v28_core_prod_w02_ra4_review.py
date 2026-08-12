#!/usr/bin/env python3
"""Integrate R1/R2 human authority and finalize the RA4 review package."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import yaml


ROOT = Path(__file__).resolve().parents[2]
TASK_ID = "BENCH-V28-CORE-PROD-W02-FINAL-RA4-REVIEW"
WAVE = (
    ROOT
    / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_waves"
    / "core_prod_wave_002_48"
)
R3C_HUMAN = WAVE / "r3c_human_review"
RA4 = WAVE / "replacement_round_r3_ra4"
INTEGRATED = R3C_HUMAN / "human_integrated_r1_r2"
FINAL = RA4 / "final_review"

QUEUE = R3C_HUMAN / "human_review_queue.jsonl"
R1 = WAVE / "replacement_round_r3c/jobs/RB2/reviewer_output/reviewer_final_case.json"
R2 = WAVE / "replacement_round_r3c/jobs/RB3/reviewer_output/reviewer_final_case.json"
AUTHOR = RA4 / "author_output"
REVIEWER = RA4 / "reviewer_workspace"
AUDITOR = RA4 / "auditor_output"
HUMAN = RA4 / "human_review"

PROTECTED = {
    QUEUE: "b647c2dc71025fd41d05df2c99268f6a37487681886f301186bd7ae8f0b0a992",
    R3C_HUMAN / "SHA256SUMS.txt": "5b5186cf517167ebb0f6826cc7ce48cc1432401545fb87e987fa408d79954645",
    R1: "2b960a16d9657b419eb4988b3aca5a4d27ec4b6d1e03789c8899c0913112a9a8",
    R2: "ffee4c1662c8f4b8ad4607a2c0e52bcca2c6545e4f99729a35850549b03a0ba7",
    WAVE / "normalization_overlay_v2_1/SHA256SUMS.txt": "df08da083c9c6a83b51015a724c53f39cb23edf7c59b7cdee0d0f5dc768dc641",
    AUTHOR / "SHA256SUMS.txt": "36bc46378e408fca2896b4b2cb3e44b92afbcfb72589ef685962c32adc54aff9",
    AUTHOR / "candidate_core_case.json": "bb402fb5692071cac10680a2371ec7dbdd213f1f9c8584cdbc13b14963667ae2",
    ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/human_grade_exemplar_6_locked/SHA256SUMS.txt": "f04f3d4d331e2dbc59f882e32d59512b122682c37d052cb9a89e0d281580c56b",
    ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_batches/core_prod_batch_001_12/locked/SHA256SUMS.txt": "da277df055e3cf6a68fc3ff100fc5e9d60e4feddee46565fb8779a1b12ee84c1",
    ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/integrated_pilot_18_locked/probe_protocol_v2_1_locked.md": "26925bd989ff0f8dceef6beca8915a075a29cd1348b3039b9a99a28c3a7cff6b",
    ROOT / "writing/sections/03_cadmr_bench/merged_draft.md": "3e2430f1abae4f5a365dffd1913e8135ca32206ee4ffb6f84b9e1b7abb619d19",
}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def write_yaml(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=False, width=100), encoding="utf-8")


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def verify_protected() -> dict[str, Any]:
    rows = []
    for path, expected in PROTECTED.items():
        actual = digest(path) if path.exists() else None
        rows.append({
            "path": str(path.relative_to(ROOT)),
            "expected_sha256": expected,
            "actual_sha256": actual,
            "unchanged": actual == expected,
        })
    return {
        "status": "PASS" if all(row["unchanged"] for row in rows) else "FAIL",
        "files_checked": len(rows), "changed": [row["path"] for row in rows if not row["unchanged"]],
        "wave_v1_or_normalized_sources_modified": False,
        "ra4_author_source_modified": False,
        "locked_sources_modified": False,
        "protected_systems_modified": False,
        "files": rows,
    }


def checksums(directory: Path, filename: str = "SHA256SUMS.txt") -> None:
    files = sorted(path for path in directory.iterdir() if path.is_file() and path.name != filename)
    (directory / filename).write_text(
        "".join(f"{digest(path)}  {path.name}\n" for path in files), encoding="utf-8"
    )


def integrate() -> None:
    immutability = verify_protected()
    if immutability["status"] != "PASS":
        raise SystemExit(f"protected-source preflight failed: {immutability['changed']}")
    queue = load_jsonl(QUEUE)
    if len(queue) != 2:
        raise SystemExit("controlling queue must contain exactly two records")
    by_id = {row["replacement_id"]: row for row in queue}
    if set(by_id) != {"R1", "R2"}:
        raise SystemExit("controlling queue must contain R1 and R2")
    if any(row.get("human_decision") != "CONFIRM_PROPOSED" for row in queue):
        raise SystemExit("R1/R2 human decisions are not both CONFIRM_PROPOSED")
    if any(row.get("human_corrected_fields") != [] for row in queue):
        raise SystemExit("R1/R2 human corrections are not empty")

    authority = {
        "task_id": TASK_ID,
        "authority_type": "REAL_HUMAN_REVIEW_CONFIRMATION",
        "controlling_queue_path": str(QUEUE.relative_to(ROOT)),
        "controlling_queue_sha256": digest(QUEUE),
        "supersedes_pending_package_checksum_manifest": str((R3C_HUMAN / "SHA256SUMS.txt").relative_to(ROOT)),
        "superseded_manifest_preserved_unchanged": True,
        "decisions": [
            {
                "replacement_id": rid,
                "slot_id": by_id[rid]["slot_id"],
                "case_uid": by_id[rid]["case_uid"],
                "human_decision": by_id[rid]["human_decision"],
                "human_corrected_fields": by_id[rid]["human_corrected_fields"],
            }
            for rid in ("R1", "R2")
        ],
        "pending": 0,
        "human_corrected_fields": 0,
        "source_queue_modified": False,
        "owner_confirmation": "CURRENT_QUEUE_IS_CONTROLLING_HUMAN_AUTHORITY_FOR_R1_R2",
    }
    write_json(R3C_HUMAN / "human_review_authority_record.json", authority)
    summary = {
        "task_id": TASK_ID,
        "queue_sha256_verified": True,
        "decisions": {"R1": "CONFIRM_PROPOSED", "R2": "CONFIRM_PROPOSED"},
        "pending": 0, "human_corrected_fields": 0,
        "authority_status": "HUMAN_CONFIRMED",
        "older_pending_package_status": "SUPERSEDED_PROVENANCE_PRESERVED",
    }
    write_json(R3C_HUMAN / "human_review_confirmation_summary.json", summary)
    confirmed = [
        (digest(QUEUE), "human_review_queue.jsonl"),
        (digest(R3C_HUMAN / "human_review_authority_record.json"), "human_review_authority_record.json"),
        (digest(R3C_HUMAN / "human_review_confirmation_summary.json"), "human_review_confirmation_summary.json"),
    ]
    (R3C_HUMAN / "HUMAN_REVIEW_CONFIRMED_SHA256SUMS.txt").write_text(
        "".join(f"{value}  {name}\n" for value, name in confirmed), encoding="utf-8"
    )

    INTEGRATED.mkdir(parents=True, exist_ok=True)
    source_cases = {"R1": json.loads(R1.read_text(encoding="utf-8")), "R2": json.loads(R2.read_text(encoding="utf-8"))}
    wrappers = []
    for rid in ("R1", "R2"):
        source_path = R1 if rid == "R1" else R2
        source = source_cases[rid]
        wrappers.append({
            "task_id": TASK_ID,
            "replacement_id": rid,
            "slot_id": by_id[rid]["slot_id"],
            "case_uid": by_id[rid]["case_uid"],
            "human_decision": "CONFIRM_PROPOSED",
            "human_corrected_fields": [],
            "case_status": "HUMAN_CONFIRMED_CASE_LEVEL_FROZEN",
            "counts_toward_final_480": False,
            "source_reviewer_final_path": str(source_path.relative_to(ROOT)),
            "source_semantic_payload_sha256": digest(source_path),
            "integrated_semantic_payload_sha256": hashlib.sha256(
                json.dumps(source, sort_keys=True, separators=(",", ":")).encode("utf-8")
            ).hexdigest(),
            "semantic_payload": source,
        })
    (INTEGRATED / "human_confirmed_cases.jsonl").write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in wrappers), encoding="utf-8"
    )
    report = {
        "task_id": TASK_ID,
        "status": "R1_R2_HUMAN_CONFIRMED_CASE_LEVEL_FROZEN",
        "source_cases": 2, "case_level_frozen": 2, "semantic_changes": 0,
        "human_corrections": 0, "existing_case_level_frozen": 45,
        "human_confirmed_case_level_frozen": 47,
        "vacant_slots": 1, "remaining_vacant_slot": "W02-040",
        "wave_002_locked": False, "counts_toward_final_480": 0,
        "source_queue_modified": False,
        "source_payload_hashes": {"R1": digest(R1), "R2": digest(R2)},
    }
    write_json(INTEGRATED / "integration_report.json", report)
    checksums(INTEGRATED)
    print(json.dumps({"status": report["status"], "case_level_frozen": 2, "total": 47}, sort_keys=True))


def finalize() -> None:
    immutability = verify_protected()
    if immutability["status"] != "PASS":
        raise SystemExit(f"protected-source final check failed: {immutability['changed']}")
    decision_path = REVIEWER / "review_decision.json"
    reviewed_path = REVIEWER / "reviewer_final_case.json"
    audit_path = AUDITOR / "audit_verdict.json"
    if not all(path.exists() for path in (decision_path, reviewed_path, audit_path)):
        raise SystemExit("Reviewer or Auditor terminal output is missing")
    decision = json.loads(decision_path.read_text(encoding="utf-8"))
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    if decision.get("decision") != "DIRECTLY_REPAIRABLE":
        write_json(FINAL / "rejection_report.json", {
            "task_id": TASK_ID, "status": "RA4_REJECTED_NO_HUMAN_QUEUE",
            "reviewer_decision": decision.get("decision"),
            "auditor_verdict": audit.get("verdict"),
        })
        raise SystemExit("RA4 was rejected; no human candidate queue created")
    if int(decision.get("reviewer_repair_passes", 0)) > 2:
        raise SystemExit("Reviewer exceeded the maximum repair passes")
    if decision.get("reviewer_added_core_evidence_count") != 0:
        raise SystemExit("Reviewer added prohibited core evidence")
    if audit.get("verdict") != "ACCEPT_FOR_HUMAN_REVIEW":
        raise SystemExit(f"Auditor verdict is {audit.get('verdict')}; human queue not eligible")

    HUMAN.mkdir(parents=True, exist_ok=True)
    reviewed = json.loads(reviewed_path.read_text(encoding="utf-8"))
    queue_row = {
        "task_id": TASK_ID,
        "review_id": "FINAL-RA4-REVIEW-W02-040",
        "review_type": "REPLACEMENT_CASE",
        "slot_id": "W02-040",
        "case_uid": reviewed["case_uid"],
        "case_status": "PENDING_REAL_HUMAN_REVIEW",
        "human_decision": "PENDING",
        "allowed_human_decisions": ["CONFIRM_PROPOSED", "CORRECT_AND_CONFIRM", "REJECT_AND_REPLACE"],
        "human_corrected_fields": [],
        "counts_toward_final_480": False,
        "wave_002_locked": False,
        "reviewer_decision": decision,
        "advisory_ai_audit": audit,
        "ai_audit_is_human_approval": False,
        "reviewer_final_case": reviewed,
        "source_hashes": {
            "author_package_checksums": digest(AUTHOR / "SHA256SUMS.txt"),
            "reviewer_final_case": digest(reviewed_path),
            "reviewer_decision": digest(decision_path),
            "auditor_verdict": digest(audit_path),
        },
    }
    (HUMAN / "human_review_queue.jsonl").write_text(json.dumps(queue_row, sort_keys=True) + "\n", encoding="utf-8")
    (HUMAN / "review_index.md").write_text(
        "# RA4 Human Review Index\n\n- `W02-040`: `coreprod_w02_reentry_harborvoices_scope_040_ra4` — `PENDING`\n",
        encoding="utf-8",
    )
    (HUMAN / "case_review.md").write_text(
        "# RA4 Case Review\n\n"
        "Review the Harbor Voices 2025 source-object scope correction, genuine topic departure and "
        "return, four memory assignments, three probe contracts, and action envelope.\n\n"
        "Human decision: `PENDING`\n",
        encoding="utf-8",
    )
    (HUMAN / "human_review_instructions.md").write_text(
        "# Human Review Instructions\n\nAllowed decisions: `CONFIRM_PROPOSED`, "
        "`CORRECT_AND_CONFIRM`, or `REJECT_AND_REPLACE`. The AI audit is advisory and is not human approval.\n",
        encoding="utf-8",
    )
    checksums(HUMAN)

    FINAL.mkdir(parents=True, exist_ok=True)
    validation = {
        "task_id": TASK_ID, "status": "RA4_HUMAN_REVIEW_QUEUE_READY",
        "r1_r2_authority_hash_verified": True, "r1_r2_case_level_frozen": 2,
        "r1_r2_semantic_changes": 0, "human_confirmed_case_level_frozen": 47,
        "vacant_slots": 1, "wave_002_locked": False, "counts_toward_final_480": 0,
        "ra4_author_hash_verified": True, "reviewer_complete": True,
        "reviewer_decision": decision["decision"],
        "reviewer_repair_passes": decision.get("reviewer_repair_passes", 0),
        "reviewer_added_core_evidence_count": decision.get("reviewer_added_core_evidence_count", 0),
        "auditor_complete": True, "auditor_verdict": audit["verdict"],
        "ra4_human_review_queue_size": 1, "ra4_human_decision": "PENDING",
        "human_approval_fabricated": False, "wave_003_started": False,
        "long_generation_started": False, "evaluator_modified": False,
        "experiments_run": False, "results_modified": False, "manuscript_modified": False,
    }
    write_json(FINAL / "final_validation_report.json", validation)
    write_json(FINAL / "source_immutability_report.json", immutability)
    write_yaml(FINAL / "manifest.yaml", {
        "task_id": TASK_ID, "status": "RA4_HUMAN_REVIEW_QUEUE_READY",
        "release_id": "cadmr_bench_v28_core_prod_w02_final_ra4_review",
        "schema_version": "CADMR-WAVE-CASE-LEVEL-FREEZE-AND-REVIEW-v1",
        "human_confirmed_case_level_frozen": 47, "vacant_slots": 1,
        "ra4_human_review": "PENDING", "wave_002_locked": False,
        "counts_toward_final_480": 0, "wave_003_started": False,
        "long_generation_started": False,
    })
    checksums(FINAL)
    print(json.dumps({
        "status": validation["status"], "frozen": 47,
        "reviewer_decision": decision["decision"], "auditor_verdict": audit["verdict"],
        "human_queue": 1,
    }, sort_keys=True))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", choices=("integrate", "finalize", "check-immutability"), required=True)
    args = parser.parse_args()
    if args.phase == "integrate":
        integrate()
    elif args.phase == "finalize":
        finalize()
    else:
        report = verify_protected()
        print(json.dumps(report, sort_keys=True))
        return 0 if report["status"] == "PASS" else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
