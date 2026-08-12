#!/usr/bin/env python3
"""Run the gated Phase-0 preflight for the final Factory-420 replacement task."""

from __future__ import annotations

import copy
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

import yaml


ROOT = Path(__file__).resolve().parents[2]
FACTORY = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_factory/"
    "core_prod_factory_remaining_420"
)
PHASE2 = FACTORY / "human_adoption_phase2"
FINAL_REVIEW = PHASE2 / "final_manual_review"
PAIR064 = FACTORY / "pair064_atomic_reconciliation"
COMPLETED = FINAL_REVIEW / "completed_return"
OUTPUT = FACTORY / "final_replacement_factory"
TASK_ID = "BENCH-V28-CORE-PROD-FACTORY420-FINAL-REPLACEMENT-FACTORY"
SOURCE_QUEUE = FINAL_REVIEW / "human_review_queue_18.jsonl"
SOURCE_QUEUE_SHA256 = "64506b505cdcbe033fb536cebf17befafa750990e46e2d34074dc5d743b12b37"

DECISIONS = {
    "CONFIRM_PROPOSED": {"F420-0257", "F420-0258", "F420-0331", "F420-0332"},
    "CORRECT_AND_CONFIRM": {
        "F420-0129", "F420-0130", "F420-0337", "F420-0338",
        "F420-0017", "F420-0018", "F420-0144", "F420-0241",
    },
    "REJECT_AND_REPLACE": {
        "F420-0345", "F420-0346", "F420-0411",
        "F420-0412", "F420-0225", "F420-0249",
    },
}
EXPECTED_DECISIONS = {
    "CONFIRM_PROPOSED": 4, "CORRECT_AND_CONFIRM": 8,
    "REJECT_AND_REPLACE": 6, "PENDING": 0,
}
PROTECTED = {
    SOURCE_QUEUE: SOURCE_QUEUE_SHA256,
    FINAL_REVIEW / "SHA256SUMS.txt": "277afd018d5e71d8dc095978d4555941278c3db04e11566eece9b4c4aa0a157e",
    PHASE2 / "combined_frozen_cases_351.jsonl": "823d10d7484a7774f71744e8bc2c3b7424bc24c0b7bf4f177f5da084a543c533",
    PHASE2 / "consolidated_replacement_ledger.jsonl": "8e780da4b740a68196933ac190acb71847eae1b9e8262072ecbd2d14c9ee0e3f",
    PHASE2 / "manifest.yaml": "47a66997289d6b6f268a1f74180fec9c55de3d60df2d2e43f540bffaf5b33f55",
    PAIR064 / "manifest.yaml": "29fcbffd58ec6634725d1d5b5aba868a54a68c49e57b1b2ba581dd67451af301",
    PAIR064 / "pair064_bounded_patch.json": "7a133e72951808b0aa76321eec6f542d22f621fee49ca72908ffa741488bfc70",
}
SEARCH_ROOTS = (
    FINAL_REVIEW,
    PHASE2,
    PAIR064,
    ROOT / "CADMR-Bench/workflow/tasks",
    ROOT / "writing/history",
)
CORRECTION_KEYS = {"case_uid", "field_path", "old_value", "final_value", "human_reason"}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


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
    path.write_text(
        yaml.safe_dump(value, sort_keys=False, allow_unicode=False, width=100),
        encoding="utf-8",
    )


def verify_checksum_manifest(root: Path, name: str) -> None:
    for line in (root / name).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, relative = line.split("  ", 1)
        path = root / relative
        if not path.is_file() or sha256(path) != digest:
            raise RuntimeError(f"source checksum mismatch: {path.relative_to(ROOT)}")


def verify_protected() -> dict[str, str]:
    hashes: dict[str, str] = {}
    for path, expected in PROTECTED.items():
        if not path.is_file() or sha256(path) != expected:
            raise RuntimeError(f"protected source mismatch: {path.relative_to(ROOT)}")
        hashes[str(path.relative_to(ROOT))] = expected
    verify_checksum_manifest(FINAL_REVIEW, "SHA256SUMS.txt")
    return hashes


def decision_for_slot(slot_id: str) -> str:
    matches = [decision for decision, slots in DECISIONS.items() if slot_id in slots]
    if len(matches) != 1:
        raise RuntimeError(f"slot does not have exactly one owner decision: {slot_id}")
    return matches[0]


def iter_structured_objects(value: Any) -> Iterable[dict[str, Any]]:
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from iter_structured_objects(child)
    elif isinstance(value, list):
        for child in value:
            yield from iter_structured_objects(child)


def search_exact_corrections() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    found: list[dict[str, Any]] = []
    searched: list[dict[str, Any]] = []
    seen: set[Path] = set()
    for search_root in SEARCH_ROOTS:
        for path in sorted(search_root.rglob("*")):
            if not path.is_file() or path in seen or COMPLETED in path.parents or OUTPUT in path.parents:
                continue
            seen.add(path)
            objects: list[Any] = []
            try:
                if path.suffix == ".jsonl":
                    objects = load_jsonl(path)
                elif path.suffix == ".json":
                    objects = [json.loads(path.read_text(encoding="utf-8"))]
                elif path.suffix in {".yaml", ".yml"}:
                    objects = [yaml.safe_load(path.read_text(encoding="utf-8"))]
            except (json.JSONDecodeError, yaml.YAMLError, UnicodeDecodeError):
                searched.append({"path": str(path.relative_to(ROOT)), "structured_parse": "FAILED"})
                continue
            if not objects:
                continue
            matches = 0
            for value in objects:
                for record in iter_structured_objects(value):
                    if CORRECTION_KEYS <= set(record):
                        found.append(copy.deepcopy(record))
                        matches += 1
            searched.append({
                "path": str(path.relative_to(ROOT)),
                "sha256": sha256(path),
                "exact_correction_records": matches,
            })
    corrected_uids = {
        row["case_uid"] for row in load_jsonl(SOURCE_QUEUE)
        if row["slot_id"] in DECISIONS["CORRECT_AND_CONFIRM"]
    }
    found = [row for row in found if row.get("case_uid") in corrected_uids]
    unique: dict[tuple[str, str], dict[str, Any]] = {}
    for row in found:
        unique[(str(row["case_uid"]), str(row["field_path"]))] = row
    return list(unique.values()), searched


def materialize_decisions(source_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    expected_slots = set().union(*DECISIONS.values())
    if len(source_rows) != 18 or {row["slot_id"] for row in source_rows} != expected_slots:
        raise RuntimeError("pending queue does not match the exact 18-slot owner authority")
    reviewed: list[dict[str, Any]] = []
    for source in source_rows:
        row = copy.deepcopy(source)
        decision = decision_for_slot(row["slot_id"])
        row["human_decision"] = decision
        row["human_decision_authority"] = TASK_ID
        row["human_decision_materialization"] = "EXPLICIT_OWNER_LIST"
        if decision == "CORRECT_AND_CONFIRM":
            row["human_correction_materialization"] = "HUMAN_RETURN_DETAILS_REQUIRED"
        elif decision == "REJECT_AND_REPLACE":
            row["production_eligible"] = False
            row["counts_toward_final_480"] = False
        reviewed.append(row)
    return reviewed


def create_pair064_record() -> dict[str, Any]:
    return {
        "task_id": TASK_ID,
        "pair_id": "PAIR-064",
        "member_case_uids": ["cadmr-v28-f420-0403-a16", "cadmr-v28-f420-0404-a16"],
        "decision": "REJECT_PAIR_AND_REPLACE",
        "pair_atomicity": True,
        "convert_member_to_unpaired": False,
        "production_eligible": False,
        "counts_toward_final_480": False,
        "bounded_normalization_authorized": False,
        "supersedes_recommendation": "BOUNDED_PAIR_NORMALIZATION",
        "superseded_patch_sha256": PROTECTED[PAIR064 / "pair064_bounded_patch.json"],
        "superseded_patch_operations_applied": 0,
        "human_rationale": [
            "The intervention member contains an unmatched memory carrying independent SUSPENDED/WITHHOLD semantics.",
            "The owner does not treat that memory as a harmless representation split.",
            "Bounded normalization is not authorized.",
            "Both pair members must be replaced together.",
        ],
        "source": "DIRECT_REPOSITORY_OWNER_DECISION_IN_CURRENT_CHAT",
    }


def write_checksum_manifest(root: Path, name: str) -> None:
    files = sorted(path for path in root.rglob("*") if path.is_file() and path.name != name)
    (root / name).write_text(
        "".join(f"{sha256(path)}  {path.relative_to(root)}\n" for path in files),
        encoding="utf-8",
    )


def main() -> int:
    protected_before = verify_protected()
    source_rows = load_jsonl(SOURCE_QUEUE)
    reviewed = materialize_decisions(source_rows)
    decision_counts = Counter(row["human_decision"] for row in reviewed)
    decision_counts["PENDING"] = 0
    if dict(decision_counts) != EXPECTED_DECISIONS:
        raise RuntimeError(f"materialized decision counts differ: {dict(decision_counts)}")

    corrections, search_log = search_exact_corrections()
    by_uid = {row["case_uid"]: row for row in reviewed}
    corrected_case_rows = [
        row for row in reviewed if row["slot_id"] in DECISIONS["CORRECT_AND_CONFIRM"]
    ]
    duplicate_paths = len(corrections) - len({(row["case_uid"], row["field_path"]) for row in corrections})
    missing_old = sum("old_value" not in row for row in corrections)
    missing_final = sum("final_value" not in row for row in corrections)
    missing_reasons = sum(not row.get("human_reason") for row in corrections)
    details_complete = (
        len(corrections) == 80 and duplicate_paths == 0 and missing_old == 0
        and missing_final == 0 and missing_reasons == 0
    )

    for row in reviewed:
        uid_corrections = [item for item in corrections if item["case_uid"] == row["case_uid"]]
        row["human_corrections"] = uid_corrections
        if row["human_decision"] == "CORRECT_AND_CONFIRM":
            row["human_correction_materialization"] = (
                "COMPLETE" if uid_corrections else "HUMAN_RETURN_DETAILS_REQUIRED"
            )

    COMPLETED.mkdir(parents=True, exist_ok=True)
    write_jsonl(COMPLETED / "human_review_queue.reviewed.jsonl", reviewed)
    final_cases = []
    for row in reviewed:
        materialized = copy.deepcopy(row)
        materialized["case_materialization_status"] = (
            "DECISION_RECORDED_CORRECTION_DETAILS_REQUIRED"
            if row["human_decision"] == "CORRECT_AND_CONFIRM" and not row["human_corrections"]
            else "DECISION_RECORDED"
        )
        final_cases.append(materialized)
    write_jsonl(COMPLETED / "human_final_cases.reviewed.jsonl", final_cases)
    write_jsonl(COMPLETED / "human_correction_application_source.jsonl", corrections)

    missing_records = []
    for row in corrected_case_rows:
        present = [item["field_path"] for item in corrections if item["case_uid"] == row["case_uid"]]
        if not present:
            missing_records.append({
                "case_uid": row["case_uid"],
                "slot_id": row["slot_id"],
                "present_exact_field_paths": [],
                "missing_field_path_status": "ALL_AUTHORITATIVE_FIELD_PATH_RECORDS_ABSENT",
                "exact_missing_paths": [],
                "path_enumeration_status": (
                    "UNAVAILABLE_WITHOUT_THE_MISSING_HUMAN_AUTHORITY; PATHS_NOT_INFERRED_FROM_SUMMARY"
                ),
            })
    pair064_record = create_pair064_record()
    write_json(OUTPUT / "authority/pair064_owner_rejection.json", pair064_record)
    write_json(OUTPUT / "logs/correction_authority_search_log.json", search_log)

    reviewed_queue_hash = sha256(COMPLETED / "human_review_queue.reviewed.jsonl")
    summary = {
        "task_id": TASK_ID,
        "phase0_status": "PASS" if details_complete else "HUMAN_RETURN_DETAILS_REQUIRED",
        "records": len(reviewed),
        "decisions_complete": sum(decision_counts[key] for key in DECISIONS),
        "decision_counts": dict(decision_counts),
        "pending": decision_counts["PENDING"],
        "corrected_field_groups": len(corrections),
        "corrected_field_groups_expected": 80,
        "duplicate_field_paths": duplicate_paths,
        "missing_old_values": missing_old,
        "missing_final_values": missing_final,
        "missing_reasons": missing_reasons,
        "completed_reviewed_queue_sha256": reviewed_queue_hash,
        "pair064_owner_decision": "REJECT_PAIR_AND_REPLACE",
        "human_decisions_inferred": 0,
        "human_corrections_inferred": 0,
    }
    write_json(COMPLETED / "human_review_summary.reviewed.json", summary)
    (COMPLETED / "human_review_return.md").write_text(
        "# Factory-420 Final Human Return\n\n"
        f"- Phase 0 status: `{summary['phase0_status']}`\n"
        "- Explicit decisions: `4 CONFIRM_PROPOSED / 8 CORRECT_AND_CONFIRM / "
        "6 REJECT_AND_REPLACE / 0 PENDING`\n"
        f"- Exact correction groups found: `{len(corrections)}/80`\n"
        "- PAIR-064: `REJECT_PAIR_AND_REPLACE` (atomic)\n"
        "- Replacement generation: `NOT_STARTED`\n\n"
        "The decision list is explicit owner authority. The eight correction decisions cannot be "
        "applied because the authorized search scope does not contain the required exact field paths, "
        "old values, final values, and human reasons. No paths were reconstructed from summaries.\n",
        encoding="utf-8",
    )

    protected_after = {str(path.relative_to(ROOT)): sha256(path) for path in PROTECTED}
    changed = sorted(path for path, digest in protected_before.items() if protected_after[path] != digest)
    immutability = {
        "status": "PASS" if not changed else "FAIL",
        "protected_before": protected_before,
        "protected_after": protected_after,
        "changed_sources": changed,
        "pending_source_preserved_byte_identically": protected_after[str(SOURCE_QUEUE.relative_to(ROOT))]
        == SOURCE_QUEUE_SHA256,
        "pair064_patch_preserved_and_not_applied": sha256(PAIR064 / "pair064_bounded_patch.json")
        == PROTECTED[PAIR064 / "pair064_bounded_patch.json"],
    }
    write_json(OUTPUT / "source_immutability_report.json", immutability)

    validation = {
        **summary,
        "source_pending_queue_sha256_expected": SOURCE_QUEUE_SHA256,
        "source_pending_queue_sha256_actual": sha256(SOURCE_QUEUE),
        "source_pending_queue_hash_verified": sha256(SOURCE_QUEUE) == SOURCE_QUEUE_SHA256,
        "decision_gate": "PASS",
        "correction_gate": "PASS" if details_complete else "FAIL_CLOSED",
        "pair064_rejection_recorded": True,
        "pair064_bounded_patch_applied": False,
        "missing_correction_authority": missing_records,
        "source_immutability": immutability["status"],
        "replacement_generation_started": False,
        "newly_frozen": 0,
        "factory_case_level_frozen_total": 349,
    }
    write_json(COMPLETED / "validation_report.json", validation)
    write_json(OUTPUT / "authority/human_return_preflight.json", validation)
    write_checksum_manifest(COMPLETED, "HUMAN_REVIEW_SHA256SUMS.txt")

    blocker = {
        "task_id": TASK_ID,
        "status": "HUMAN_RETURN_DETAILS_REQUIRED",
        "blocking_issues": [
            "The authorized search scope contains 0 of the required 80 exact human correction groups.",
            "Exact field paths, old values, final values, and human reasons are absent for all eight CORRECT_AND_CONFIRM records.",
        ],
        "affected_cases": missing_records,
        "replacement_generation_started": False,
        "author_jobs_started": 0,
        "reviewer_jobs_started": 0,
        "auditor_jobs_started": 0,
        "compiler_started": False,
        "merger_started": False,
        "records_frozen": 0,
        "slot_reconciliation_started": False,
        "next_human_action": (
            "Provide one authoritative structured file containing exactly 80 records with case_uid, "
            "field_path, old_value, final_value, and human_reason for the eight CORRECT_AND_CONFIRM cases."
        ),
    }
    write_json(OUTPUT / "orchestration/execution_blocker_report.json", blocker)
    for directory in (
        "slot_ledger", "specifications", "authors", "reviewers", "auditors",
        "compiler", "merge", "human_review",
    ):
        (OUTPUT / directory).mkdir(parents=True, exist_ok=True)
    manifest = {
        "task_id": TASK_ID,
        "task_status": "HUMAN_RETURN_DETAILS_REQUIRED",
        "phase0": {
            "status": "HUMAN_RETURN_DETAILS_REQUIRED",
            "source_queue_hash_verified": True,
            "decision_counts": dict(decision_counts),
            "human_field_groups_expected": 80,
            "human_field_groups_found": len(corrections),
            "completed_reviewed_queue_sha256": reviewed_queue_hash,
            "pair064_atomic_rejection_recorded": True,
        },
        "factory": {
            "case_level_frozen": 349,
            "newly_frozen": 0,
            "unresolved_slots_before_replacement": None,
            "replacement_candidates_for_human_review": 0,
            "replacement_exceptions": 0,
            "locked": False,
            "counts_toward_final_480": 0,
        },
        "replacement_jobs_started": False,
        "long_generation_started": False,
        "human_approval_fabricated": False,
        "source_immutability": immutability["status"],
    }
    write_yaml(OUTPUT / "manifest.yaml", manifest)
    write_checksum_manifest(OUTPUT, "SHA256SUMS.txt")
    if immutability["status"] != "PASS":
        raise RuntimeError("protected sources changed during fail-closed Phase 0")
    return 2 if not details_complete else 0


if __name__ == "__main__":
    raise SystemExit(main())
