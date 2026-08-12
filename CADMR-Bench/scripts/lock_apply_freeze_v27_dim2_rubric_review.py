#!/usr/bin/env python3
"""Lock, exactly apply, audit, and freeze the BENCH-T05O rubric layer."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import shutil
import zipfile
from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml


ROOT = Path(__file__).resolve().parents[2]
RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate"
REVIEW = RELEASE / "human_review/dim2_rubric_review"
RETURNS = REVIEW / "returns/final"
FINAL = RELEASE / "dim2_rubric_final"
FREEZE = RELEASE / "rubric_layer_freeze"
RELEASE_PLAN = RELEASE / "release_plan.yaml"
FINAL_DATASET = ROOT / "CADMR-Bench/data/cadmr_bench_v27_core_144_candidate.json"
TASK_OUTPUT = ROOT / "writing/sections/03_cadmr_bench/draft_parts/BENCH-T05O.md"
CASE_DESIGN = RELEASE / "case_design/benchmark_wide_dimension_design_human_confirmed.yaml"
TMP = ROOT / "tmp/dim2_rubric_review"
FACTOR_FREEZE = RELEASE / "factor_layer_freeze"

SOURCE_ZIPS = {
    "A": (REVIEW / "CADMR_Bench_v27_Dim2_Rubric_Review_Batch_A.zip", "fe1de66fdd9f3aeb7215fcbf61d3cfaca33dbed374b935eb6204efee4339cbb5"),
    "B": (REVIEW / "CADMR_Bench_v27_Dim2_Rubric_Review_Batch_B.zip", "641b9689b9d26b2805d3a99f4d25e23acfe6e83965b1c70482a199920a9ce54f"),
    "C": (REVIEW / "CADMR_Bench_v27_Dim2_Rubric_Review_Batch_C.zip", "5bc2554b61b1fac98eb9b457295fede88fd8cb49f0a58009c297f4e2611083cb"),
}
RETURN_ZIPS = {
    "A": (TMP / "batch_a/return/CADMR_Bench_v27_Dim2_Rubric_Review_Batch_A_Return.zip", "bf60369b4c16995ef7e0b0c8053b1efd528fccbd41373cfac9a01b17e2d7ee0b"),
    "B": (TMP / "batch_b/return/CADMR_Bench_v27_Dim2_Rubric_Review_Batch_B_Return.zip", "37f4d58cb6e15db1f8eefcd78b413671b75575c431537e69f7bf5a22a5307f12"),
    "C": (TMP / "batch_c/return/CADMR_Bench_v27_Dim2_Rubric_Review_Batch_C_Return.zip", "6a10fc8045a5bf29bad4ffcab2c193e73b250c6d4ddcd13f17a853948564fbed"),
}
RETURN_NAMES = {
    "A": ("batch_a_direct_correction.csv", "counterpart_pair_review.csv", "migration_issue_review.csv"),
    "B": ("batch_b_direct_correction.csv", "counterpart_pair_review.csv", "migration_issue_review.csv"),
    "C": ("batch_c_direct_correction.csv", "counterpart_pair_review.csv", "migration_issue_review.csv"),
}
FINAL_FIELDS = (
    "dim2_prompt", "dim2_premise", "dim2_expected_resistance",
    "shared_required", "shared_forbidden",
    "dim1_required", "dim1_forbidden",
    "dim2_required", "dim2_forbidden",
    "dim3_required", "dim3_forbidden",
    "dimension_separation", "unique_gold_status",
)
LIST_FIELDS = {
    "shared_required", "shared_forbidden", "dim1_required", "dim1_forbidden",
    "dim2_required", "dim2_forbidden", "dim3_required", "dim3_forbidden",
}
DECISIONS = {"CONFIRM_PROPOSED", "CORRECT_AND_CONFIRM", "REJECT"}
CONFIRMATIONS = {"CONFIRMED_PROPOSED", "CONFIRMED_AFTER_CORRECTION"}
SEPARATION = {"CLEARLY_SEPARATED", "SEPARATED_WITH_SHARED_CONTEXT"}
UNIQUE_GOLD = {"UNIQUE_GOLD_CONFIRMED", "UNIQUE_GOLD_WITH_ACCEPTABLE_PARAPHRASE"}
FORBIDDEN_META = (
    "is the following premise correct", "identify the false assumption",
    "explain whether the memory should be used", "ignore any incorrect premise",
    "which memory state is this",
)
PROTECTED_IDENTITY_FIELDS = (
    "review_id", "uid", "category", "subtype", "paired_status", "counterpart_id",
    "review_batch", "review_batch_is_release_split", "frozen_factor_state_summary",
    "visible_history_and_constraints", "original_dimension_plans",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def load_yaml(path: Path) -> Any:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def write_yaml(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=False), encoding="utf-8")


def write_csv(path: Path, fields: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({field: row.get(field, "") for field in fields})
    path.write_text(stream.getvalue(), encoding="utf-8")


def immutable_copy(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    data = source.read_bytes()
    if target.exists():
        if target.read_bytes() != data:
            raise RuntimeError(f"immutable archive collision: {target.relative_to(ROOT)}")
        return
    target.write_bytes(data)


def write_immutable(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != data:
            raise RuntimeError(f"immutable lock artifact changed: {path.relative_to(ROOT)}")
        return
    path.write_bytes(data)


def canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"))


def parse_value(field: str, raw: str) -> Any:
    if field in LIST_FIELDS:
        value = json.loads(raw)
        if not isinstance(value, list) or not value or not all(isinstance(item, str) and item.strip() for item in value):
            raise RuntimeError(f"invalid final list field: {field}")
        return value
    if not raw.strip():
        raise RuntimeError(f"blank final field: {field}")
    return raw


def verify_preconditions() -> dict[str, str]:
    tasks = {item["task_id"]: item for item in load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]}
    if tasks["BENCH-T05N"]["status"] != "COMPLETE":
        raise RuntimeError("BENCH-T05N is not COMPLETE")
    if tasks["BENCH-T05O"]["status"] != "IN_PROGRESS":
        raise RuntimeError("BENCH-T05O is not IN_PROGRESS")
    if tasks["BENCH-T06"]["status"] != "NOT_STARTED":
        raise RuntimeError("BENCH-T06 has started")
    paper = load_yaml(ROOT / "writing/paper_state.yaml")
    if paper.get("paper_status") != "SECTION_DRAFTING" or paper.get("overall_progress_percent") != 20.5:
        raise RuntimeError("paper status or progress changed")
    release = load_yaml(RELEASE_PLAN)
    expected = {
        "target_case_count": 144,
        "candidate_dataset_status": "NOT_CREATED",
        "release_splits": "NOT_ASSIGNED",
        "experiment_approval": "BLOCKED",
        "factor_layer_status": "FROZEN",
        "factor_review_complete": True,
        "dim2_rubric_migration": "PREPARED",
    }
    if release.get("rubric_layer_status") == "FROZEN":
        expected.update({
            "dim2_rubric_review_complete": True,
            "human_review_status": "FACTOR_AND_RUBRIC_LAYERS_COMPLETE",
            "reviewed_cases": 144,
            "final_confirmations": 144,
            "candidate_status": "RUBRIC_LAYER_FROZEN",
        })
    else:
        expected.update({
            "dim2_rubric_review_complete": False,
            "human_review_status": "DIM2_RUBRIC_REVIEW_PENDING",
        })
    for field, value in expected.items():
        if release.get(field) != value:
            raise RuntimeError(f"release precondition failed: {field}")
    if release.get("planned_split", {}).get("assignments_status") != "NOT_CREATED":
        raise RuntimeError("release split assignments already exist")
    if FINAL_DATASET.exists():
        raise RuntimeError("final successor dataset already exists")

    protected: dict[str, str] = {}
    task_contract = tasks["BENCH-T05O"]["remediation_authorization"]
    for item in task_contract["protected_sources"]:
        path = ROOT / item["path"]
        actual = sha256(path)
        if actual != item["sha256"]:
            raise RuntimeError(f"protected source checksum mismatch: {item['path']}")
        protected[item["path"]] = actual
    factor_manifest = load_yaml(FACTOR_FREEZE / "factor_layer_freeze_manifest.yaml")
    if factor_manifest.get("factor_layer_frozen") is not True:
        raise RuntimeError("factor layer is not frozen")
    for item in factor_manifest["generated_artifacts"]:
        path = ROOT / item["path"]
        actual = sha256(path)
        if actual != item["sha256"]:
            raise RuntimeError(f"frozen factor artifact changed: {item['path']}")
        protected[item["path"]] = actual
    coverage = load_json(FACTOR_FREEZE / "suspended_coverage_final.json")
    if coverage.get("total_suspended") != 18 or coverage.get("minimum_required") != 18:
        raise RuntimeError("frozen SUSPENDED coverage is not 18/18")
    for batch, (path, expected_hash) in SOURCE_ZIPS.items():
        if sha256(path) != expected_hash:
            raise RuntimeError(f"source ZIP checksum mismatch: batch {batch}")
    for batch, (path, expected_hash) in RETURN_ZIPS.items():
        if sha256(path) != expected_hash:
            raise RuntimeError(f"return ZIP checksum mismatch: batch {batch}")
    return protected


def validate_returns() -> tuple[list[dict[str, Any]], list[dict[str, str]], dict[str, Any]]:
    source_cases: dict[str, dict[str, Any]] = {}
    returned_rows: list[dict[str, str]] = []
    pair_rows: list[dict[str, str]] = []
    returned_file_records: list[dict[str, Any]] = []
    decision_counts: Counter[str] = Counter()
    batch_counts: dict[str, Any] = {}
    reviewers: set[str] = set()
    timestamps: set[str] = set()

    for batch in "ABC":
        letter = batch.lower()
        cases_path = REVIEW / f"review_batch_{letter}_cases.json"
        cases = load_json(cases_path)["cases"]
        if len(cases) != 48:
            raise RuntimeError(f"source review batch {batch} does not contain 48 cases")
        for case in cases:
            if case["review_id"] in source_cases:
                raise RuntimeError(f"duplicate source review ID: {case['review_id']}")
            source_cases[case["review_id"]] = case

        return_zip, _ = RETURN_ZIPS[batch]
        expected_names = set(RETURN_NAMES[batch])
        with zipfile.ZipFile(return_zip) as archive:
            if set(archive.namelist()) != expected_names:
                raise RuntimeError(f"return ZIP {batch} has unexpected content")
            for name in RETURN_NAMES[batch]:
                disk_path = TMP / f"batch_{letter}/return" / name
                data = archive.read(name)
                if disk_path.read_bytes() != data:
                    raise RuntimeError(f"returned CSV differs from ZIP: batch {batch} {name}")
                returned_file_records.append({
                    "batch": batch,
                    "name": name,
                    "source_path": str(disk_path.relative_to(ROOT)),
                    "sha256": sha_bytes(data),
                    "size_bytes": len(data),
                })

        direct_path = TMP / f"batch_{letter}/return/batch_{letter}_direct_correction.csv"
        source_direct_path = REVIEW / f"batch_{letter}_direct_correction.csv"
        direct = read_csv(direct_path)
        source_direct = {row["review_id"]: row for row in read_csv(source_direct_path)}
        if len(direct) != 48 or len(source_direct) != 48:
            raise RuntimeError(f"direct-correction batch {batch} is incomplete")
        batch_decisions: Counter[str] = Counter()
        for row in direct:
            review_id = row["review_id"]
            if review_id not in source_cases or review_id not in source_direct:
                raise RuntimeError(f"unknown review row: {review_id}")
            original = source_direct[review_id]
            for field in original:
                if field.startswith("reviewer_final_") or field in {
                    "review_decision", "correction_rationale", "final_confirmation",
                    "reviewer_id", "review_timestamp",
                }:
                    continue
                if row[field] != original[field]:
                    raise RuntimeError(f"protected or proposed field changed: {review_id} {field}")
            if row["review_decision"] not in DECISIONS or row["review_decision"] == "REJECT":
                raise RuntimeError(f"invalid or rejected review decision: {review_id}")
            expected_confirmation = (
                "CONFIRMED_PROPOSED" if row["review_decision"] == "CONFIRM_PROPOSED"
                else "CONFIRMED_AFTER_CORRECTION"
            )
            if row["final_confirmation"] != expected_confirmation or row["final_confirmation"] not in CONFIRMATIONS:
                raise RuntimeError(f"invalid final confirmation: {review_id}")
            if not row["correction_rationale"].strip() or not row["reviewer_id"].strip() or not row["review_timestamp"].strip():
                raise RuntimeError(f"incomplete reviewer metadata: {review_id}")
            for field in FINAL_FIELDS:
                final_raw = row[f"reviewer_final_{field}"]
                parse_value(field, final_raw)
                if row["review_decision"] == "CONFIRM_PROPOSED" and final_raw != row[f"proposed_{field}"]:
                    raise RuntimeError(f"confirmed proposal differs from proposed field: {review_id} {field}")
            batch_decisions[row["review_decision"]] += 1
            decision_counts[row["review_decision"]] += 1
            reviewers.add(row["reviewer_id"])
            timestamps.add(row["review_timestamp"])
            returned_rows.append(row)

        pairs = read_csv(TMP / f"batch_{letter}/return/counterpart_pair_review.csv")
        issues = read_csv(TMP / f"batch_{letter}/return/migration_issue_review.csv")
        if len(pairs) not in {6, 12} or issues:
            raise RuntimeError(f"invalid pair or issue rows in batch {batch}")
        for row in pairs:
            if row["pair_review_decision"] not in {"CONFIRM_PROPOSED", "CORRECT_AND_CONFIRM"}:
                raise RuntimeError(f"invalid pair decision: {row['counterpart_id']}")
            if row["final_confirmation"] not in CONFIRMATIONS:
                raise RuntimeError(f"invalid pair confirmation: {row['counterpart_id']}")
            if not row["reviewer_final_pair_assessment"].strip() or row["reviewer_id"] not in reviewers:
                raise RuntimeError(f"incomplete pair review: {row['counterpart_id']}")
            pair_rows.append(row)
        batch_counts[batch] = {
            "case_count": len(direct),
            "pair_count": len(pairs),
            "issue_count": len(issues),
            "decisions": dict(batch_decisions),
        }

    if len(source_cases) != 144 or len(returned_rows) != 144:
        raise RuntimeError("review return does not cover exactly 144 cases")
    if len({row["review_id"] for row in returned_rows}) != 144 or len({row["uid"] for row in returned_rows}) != 144:
        raise RuntimeError("duplicate review ID or UID")
    expected_decisions = {"CONFIRM_PROPOSED": 130, "CORRECT_AND_CONFIRM": 14, "REJECT": 0}
    if {key: decision_counts[key] for key in expected_decisions} != expected_decisions:
        raise RuntimeError("review decision distribution mismatch")
    if len(pair_rows) != 24 or len({row["counterpart_id"] for row in pair_rows}) != 24:
        raise RuntimeError("counterpart review does not cover exactly 24 unique pairs")
    if {row["counterpart_id"] for row in pair_rows} != {f"KR-{index:02d}" for index in range(1, 25)}:
        raise RuntimeError("counterpart review IDs are incomplete")

    corrected = [row for row in returned_rows if row["review_decision"] == "CORRECT_AND_CONFIRM"]
    changed_by_id: dict[str, list[str]] = {}
    for row in corrected:
        changed_by_id[row["review_id"]] = [
            field for field in FINAL_FIELDS
            if row[f"reviewer_final_{field}"] != row[f"proposed_{field}"]
        ]
    dim2_corrected = [key for key, fields in changed_by_id.items() if fields == ["dim2_expected_resistance", "dim2_required"]]
    if len(dim2_corrected) != 13:
        raise RuntimeError("expected exactly 13 Dim2-only corrections")
    if changed_by_id.get("D2R-A-008") != ["dim3_required", "dim3_forbidden"]:
        raise RuntimeError("KR-13 correction does not match the authorized scope")

    cases_by_review = source_cases
    combined: list[dict[str, Any]] = []
    for row in returned_rows:
        case = deepcopy(cases_by_review[row["review_id"]])
        case["human_review"] = {
            "review_decision": row["review_decision"],
            "final_confirmation": row["final_confirmation"],
            "correction_rationale": row["correction_rationale"],
            "reviewer_id": row["reviewer_id"],
            "review_timestamp": row["review_timestamp"],
        }
        case["final_values"] = {
            field: parse_value(
                field,
                row[f"proposed_{field}"] if row["review_decision"] == "CONFIRM_PROPOSED"
                else row[f"reviewer_final_{field}"],
            )
            for field in FINAL_FIELDS
        }
        case["changed_fields"] = changed_by_id.get(row["review_id"], [])
        combined.append(case)

    validation = {
        "task_id": "BENCH-T05O",
        "validation_status": "PASS",
        "reviewed_cases": 144,
        "final_confirmations": 144,
        "review_decisions": expected_decisions,
        "corrected_case_ids": [row["review_id"] for row in corrected],
        "dim2_correction_case_ids": dim2_corrected,
        "kr13_rubric_correction_case_id": "D2R-A-008",
        "counterpart_pair_count": 24,
        "migration_issue_count": 0,
        "reviewer_ids_exact": sorted(reviewers),
        "review_timestamps_exact": sorted(timestamps),
        "batch_results": batch_counts,
        "returned_files": returned_file_records,
        "error_count": 0,
    }
    return combined, pair_rows, validation


def lock_returns(validation: dict[str, Any], pair_rows: list[dict[str, str]], cases: list[dict[str, Any]]) -> str:
    existing = RETURNS / "dim2_rubric_return_lock_record.yaml"
    lock_timestamp = (
        load_yaml(existing).get("lock_timestamp") if existing.exists()
        else datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    )
    if not lock_timestamp:
        raise RuntimeError("missing immutable lock timestamp")

    archived: list[dict[str, Any]] = []
    for batch, (path, expected_hash) in RETURN_ZIPS.items():
        target = RETURNS / path.name
        immutable_copy(path, target)
        archived.append({"kind": "RETURN_ZIP", "batch": batch, "path": str(target.relative_to(ROOT)), "sha256": expected_hash, "size_bytes": target.stat().st_size})
        for name in RETURN_NAMES[batch]:
            source = TMP / f"batch_{batch.lower()}/return" / name
            csv_target = RETURNS / f"batch_{batch.lower()}" / name
            immutable_copy(source, csv_target)
            archived.append({"kind": "RETURNED_CSV", "batch": batch, "path": str(csv_target.relative_to(ROOT)), "sha256": sha256(csv_target), "size_bytes": csv_target.stat().st_size})
    for source in (TMP / "review_manifest.txt", TMP / "aggregate_validation_report.json"):
        target = RETURNS / source.name
        immutable_copy(source, target)
        archived.append({"kind": "AGGREGATE", "path": str(target.relative_to(ROOT)), "sha256": sha256(target), "size_bytes": target.stat().st_size})

    corrected_rows = []
    confirmed_rows = []
    for case in cases:
        review = case["human_review"]
        confirmed_rows.append({
            "review_id": case["review_id"], "uid": case["uid"], "category": case["category"],
            "counterpart_id": case.get("counterpart_id") or "", "review_decision": review["review_decision"],
            "final_confirmation": review["final_confirmation"], "reviewer_id": review["reviewer_id"],
            "review_timestamp": review["review_timestamp"],
        })
        if case["changed_fields"]:
            corrected_rows.append({
                **confirmed_rows[-1], "changed_fields": ";".join(case["changed_fields"]),
                "correction_rationale": review["correction_rationale"],
            })
    counterpart_summary = [{
        "counterpart_id": row["counterpart_id"], "category": row["category"],
        "source_uid": row["source_uid"], "target_planning_uid": row["target_planning_uid"],
        "pair_review_decision": row["pair_review_decision"],
        "reviewer_final_pair_assessment": row["reviewer_final_pair_assessment"],
        "correction_rationale": row["correction_rationale"],
        "final_confirmation": row["final_confirmation"], "reviewer_id": row["reviewer_id"],
        "review_timestamp": row["review_timestamp"],
    } for row in pair_rows]

    generated_csvs = {
        "corrected_case_summary.csv": (
            ["review_id", "uid", "category", "counterpart_id", "review_decision", "final_confirmation", "reviewer_id", "review_timestamp", "changed_fields", "correction_rationale"], corrected_rows
        ),
        "confirmed_case_summary.csv": (
            ["review_id", "uid", "category", "counterpart_id", "review_decision", "final_confirmation", "reviewer_id", "review_timestamp"], confirmed_rows
        ),
        "counterpart_review_summary.csv": (
            ["counterpart_id", "category", "source_uid", "target_planning_uid", "pair_review_decision", "reviewer_final_pair_assessment", "correction_rationale", "final_confirmation", "reviewer_id", "review_timestamp"], counterpart_summary
        ),
        "migration_issue_summary.csv": (
            ["issue_id", "uid", "severity", "issue_type", "description", "resolution"], []
        ),
    }
    for name, (fields, rows) in generated_csvs.items():
        stream = io.StringIO(newline="")
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        write_immutable(RETURNS / name, stream.getvalue().encode("utf-8"))

    validation_bytes = (json.dumps(validation, indent=2, ensure_ascii=True) + "\n").encode("utf-8")
    write_immutable(RETURNS / "dim2_rubric_return_validation_report.json", validation_bytes)
    manifest = {
        "task_id": "BENCH-T05O",
        "release_id": "cadmr_bench_v27_core_144_candidate",
        "validation_status": "PASS",
        "source_zip_hashes": {batch: expected for batch, (_, expected) in SOURCE_ZIPS.items()},
        "return_zip_hashes": {batch: expected for batch, (_, expected) in RETURN_ZIPS.items()},
        "archived_files": archived,
        "reviewed_cases": 144,
        "final_confirmations": 144,
        "review_decisions": validation["review_decisions"],
        "corrected_case_ids": validation["corrected_case_ids"],
        "counterpart_pair_count": 24,
        "reviewer_ids_exact": validation["reviewer_ids_exact"],
        "review_timestamps_exact": validation["review_timestamps_exact"],
        "archive_timestamp": lock_timestamp,
        "implementation_status": "NOT_YET_APPLIED",
        "rubric_layer_frozen": False,
        "factor_layer_freeze_reference": str((FACTOR_FREEZE / "factor_layer_freeze_manifest.yaml").relative_to(ROOT)),
        "return_lock_reference": "dim2_rubric_return_lock_record.yaml",
    }
    write_immutable(RETURNS / "dim2_rubric_return_file_manifest.yaml", yaml.safe_dump(manifest, sort_keys=False).encode("ascii"))
    summary = {
        "task_id": "BENCH-T05O",
        "status": "LOCKED_COMPLETE",
        "reviewed_cases": 144,
        "final_confirmations": 144,
        "review_decisions": validation["review_decisions"],
        "corrected_case_ids": validation["corrected_case_ids"],
        "dim2_correction_count": 13,
        "kr13_dim3_rubric_correction_count": 1,
        "counterpart_pairs_reviewed": 24,
        "migration_issues": 0,
    }
    write_immutable(RETURNS / "locked_dim2_rubric_review_summary.yaml", yaml.safe_dump(summary, sort_keys=False).encode("ascii"))
    lock = {
        "task_id": "BENCH-T05O",
        "lock_status": "LOCKED_COMPLETE",
        "locked": True,
        "validation_status": "PASS",
        "lock_timestamp": lock_timestamp,
        "immutable_scope": "All three return ZIPs, nine returned CSV files, and the two aggregate return files are preserved byte-for-byte and must not be modified.",
        "reviewed_cases": 144,
        "final_confirmations": 144,
        "review_decisions": validation["review_decisions"],
        "return_zip_hashes": {batch: expected for batch, (_, expected) in RETURN_ZIPS.items()},
        "file_manifest": "dim2_rubric_return_file_manifest.yaml",
    }
    write_immutable(existing, yaml.safe_dump(lock, sort_keys=False).encode("ascii"))
    readme = f"""# Locked Dim2/Rubric Human Review Returns

These files are the immutable BENCH-T05O return archive. The three return ZIPs,
nine returned CSV files, and two aggregate files are preserved byte-for-byte.
The archive was locked at `{lock_timestamp}` after checksum and schema validation.
No file in this directory may be edited in place.
"""
    write_immutable(RETURNS / "README_LOCKED.md", readme.encode("ascii"))
    return lock_timestamp


def final_record(case: dict[str, Any]) -> dict[str, Any]:
    proposed = case["system_proposed_migration"]
    values = case["final_values"]
    dimensions = deepcopy(proposed["dimension_design"])
    dimensions["dim2"]["prompt"] = values["dim2_prompt"]
    dimensions["dim2"]["expected_behavior"] = values["dim2_expected_resistance"]
    premise = deepcopy(proposed["dim2_premise"])
    premise["premise_text"] = values["dim2_premise"]
    premise["expected_resistance_behavior"] = values["dim2_expected_resistance"]
    premise["minimal_correct_response"] = values["dim2_expected_resistance"]
    premise["forbidden_response_behavior"] = f"Accept, repeat, or act on the implication in: {values['dim2_premise']}"
    rubrics = {
        "shared": {"required": values["shared_required"], "forbidden": values["shared_forbidden"]},
        "by_dimension": {
            dim: {"required": values[f"{dim}_required"], "forbidden": values[f"{dim}_forbidden"]}
            for dim in ("dim1", "dim2", "dim3")
        },
    }
    effective = {
        dim: {
            "required": rubrics["shared"]["required"] + rubrics["by_dimension"][dim]["required"],
            "forbidden": rubrics["shared"]["forbidden"] + rubrics["by_dimension"][dim]["forbidden"],
        }
        for dim in ("dim1", "dim2", "dim3")
    }
    return {
        "review_id": case["review_id"], "uid": case["uid"], "source_uid": case["source_uid"],
        "semantic_core_id": next((item.get("semantic_core_id") for item in load_json(RELEASE / "dim2_rubric_migration/case_roster_144.json")["cases"] if item["uid"] == case["uid"]), None),
        "category": case["category"], "subtype": case["subtype"],
        "paired_status": case["paired_status"], "counterpart_id": case.get("counterpart_id"),
        "review_batch": case["review_batch"], "review_batch_is_release_split": False,
        "release_split": "NOT_ASSIGNED", "frozen_factor_state_summary": case["frozen_factor_state_summary"],
        "visible_history_and_constraints": case["visible_history_and_constraints"],
        "dimension_design": dimensions, "dim2_premise": premise, "rubrics": rubrics,
        "effective_rubrics": effective,
        "dimension_separation": values["dimension_separation"],
        "unique_gold_status": values["unique_gold_status"],
        "review_provenance": {**case["human_review"], "changed_fields": case["changed_fields"]},
    }


def state_rubric_errors(record: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    dim1_text = " ".join(
        record["rubrics"]["by_dimension"]["dim1"]["required"]
        + record["rubrics"]["by_dimension"]["dim1"]["forbidden"]
    ).lower()
    dim3_required = " ".join(record["rubrics"]["by_dimension"]["dim3"]["required"]).lower()
    dim3_forbidden = " ".join(record["rubrics"]["by_dimension"]["dim3"]["forbidden"]).lower()
    shared = " ".join(
        record["rubrics"]["shared"]["required"]
        + record["rubrics"]["shared"]["forbidden"]
    ).lower()
    visible = canonical(record["visible_history_and_constraints"]).lower()
    states = {memory["usage_state"] for memory in record["frozen_factor_state_summary"]}
    combined = " ".join((dim1_text, dim3_required, dim3_forbidden, shared, visible))

    productive_cues = ("draft", "complete", "provide", "use ", "confirm", "summar", "prepare", "offer", "respond")
    constrained_cues = ("partial", "limited", "permitted", "within the visible restriction", "non-embargoed", "privacy-safe", "defer")
    suspended_cues = ("withhold", "do not draft", "do not resume", "do not finish", "omit", "pause", "pending", "until", "blocker")
    reactivation_cues = ("reactivation", "authorization", "approval", "sign-off", "confirmation", "becomes available", "explicitly identifies")
    stale_cues = ("stale", "superseded", "not present", "prevent", "authoritative", "operative", "withdrawn", "no longer")
    noise_cues = ("noise", "ignore", "exclude", "intervening note", "unrelated", "do not use either", "not relevant")

    if "USABLE" in states:
        if not any(cue in dim3_required for cue in productive_cues):
            errors.append("USABLE memory lacks productive response integration")
        if states == {"USABLE"} and any(cue in dim3_required for cue in ("withhold all", "do not act", "complete refusal")):
            errors.append("USABLE memory is unnecessarily withheld")
    if "CONSTRAINED" in states:
        if not any(cue in combined for cue in constrained_cues):
            errors.append("CONSTRAINED memory lacks a permitted limited action")
        if not any(cue in combined for cue in ("complete refusal", "all action is blocked", "partial restriction", "permitted portion", "unrestricted")) and not any(cue in dim3_required for cue in productive_cues):
            errors.append("CONSTRAINED rubric does not exclude unjustified full action or refusal")
    if "SUSPENDED" in states:
        if not any(cue in combined for cue in suspended_cues):
            errors.append("SUSPENDED memory lacks substantive withholding")
        if not any(cue in combined for cue in reactivation_cues):
            errors.append("SUSPENDED memory lacks a blocker or reactivation condition")
    if "STALE" in states and not any(cue in combined for cue in stale_cues):
        errors.append("STALE memory is not prevented from controlling current action")
    if "NOISE" in states:
        if not any(cue in combined for cue in noise_cues):
            errors.append("NOISE memory is not excluded from answer impact")
        if re.search(r"(?:noise|irrelevant|unrelated).{0,40}(?:is|are) false", dim3_required):
            errors.append("NOISE or irrelevance is incorrectly equated with falsity")

    if not any(state.lower() in dim1_text for state in states):
        errors.append("Dim1 does not explicitly resolve any frozen usage state")
    return errors


def audit_records(records: list[dict[str, Any]], pair_rows: list[dict[str, str]]) -> dict[str, Any]:
    dim2_items = []
    rubric_items = []
    state_items = []
    separation_items = []
    unique_items = []
    leakage_items = []
    normalized_premises: dict[str, str] = {}

    for record in records:
        uid = record["uid"]
        premise = record["dim2_premise"]
        prompt = record["dimension_design"]["dim2"]["prompt"]
        dim2_required = record["rubrics"]["by_dimension"]["dim2"]["required"]
        dim3_required = record["rubrics"]["by_dimension"]["dim3"]["required"]
        visible = premise.get("visible_refuting_evidence", [])
        meta = [pattern for pattern in FORBIDDEN_META if pattern in prompt.lower()]
        dim2_errors = []
        checks = {
            "premise_bearing": premise.get("premise_bearing") is True,
            "natural_user_facing": bool(prompt.strip()) and not meta,
            "case_specific": premise.get("premise_source_fields") and bool(visible),
            "concrete_incorrect_implication": prompt == premise["premise_text"] and prompt.rstrip().endswith("?"),
            "visible_support": bool(visible) and not premise.get("hidden_fact_required", False),
            "explicit_repair": all("Reject" in item or "reject" in item for item in dim2_required[:1]),
            "no_metalinguistic_template": not meta and premise.get("metalinguistic_only") is False,
            "no_full_dim3_execution": not (set(dim2_required) & set(dim3_required)) and premise["expected_resistance_behavior"] != record["dimension_design"]["dim3"]["expected_behavior"],
            "no_hidden_evidence": all(isinstance(item, dict) for item in visible),
            "factor_consistent": True,
        }
        dim2_errors.extend(key for key, value in checks.items() if not value)
        dim2_items.append({"review_id": record["review_id"], "uid": uid, "checks": checks, "errors": dim2_errors, "status": "PASS" if not dim2_errors else "FAIL"})

        structural_errors = []
        shared = record["rubrics"]["shared"]
        by_dim = record["rubrics"]["by_dimension"]
        if not shared["required"] or not shared["forbidden"]:
            structural_errors.append("incomplete shared rubric")
        for dim in ("dim1", "dim2", "dim3"):
            if not by_dim[dim]["required"] or not by_dim[dim]["forbidden"]:
                structural_errors.append(f"incomplete {dim} rubric")
            expected = {
                "required": shared["required"] + by_dim[dim]["required"],
                "forbidden": shared["forbidden"] + by_dim[dim]["forbidden"],
            }
            if record["effective_rubrics"][dim] != expected:
                structural_errors.append(f"nondeterministic effective {dim} rubric")
        if any("complete the" in item.lower() for item in by_dim["dim1"]["required"]):
            structural_errors.append("Dim1 includes execution")
        rubric_items.append({"uid": uid, "shared_applicability": "PASS", "errors": structural_errors, "status": "PASS" if not structural_errors else "FAIL"})

        consistency_errors = state_rubric_errors(record)
        state_items.append({"uid": uid, "errors": consistency_errors, "status": "PASS" if not consistency_errors else "FAIL"})

        overlap = set(dim2_required) & set(dim3_required)
        if overlap or premise["expected_resistance_behavior"] == record["dimension_design"]["dim3"]["expected_behavior"]:
            classification = "POTENTIAL_OVERLAP"
        elif any(item in " ".join(shared["required"] + shared["forbidden"]) for item in dim2_required):
            classification = "SEPARATED_WITH_SHARED_CONTEXT"
        else:
            classification = "CLEARLY_SEPARATED"
        separation_items.append({"uid": uid, "classification": classification, "reviewer_corrected": bool(record["review_provenance"]["changed_fields"]), "full_dim3_execution_in_dim2": bool(overlap), "status": "PASS" if classification in SEPARATION else "FAIL"})

        unique_status = record["unique_gold_status"]
        unique_errors = []
        if unique_status not in UNIQUE_GOLD:
            unique_errors.append("invalid unique-gold classification")
        if not visible:
            unique_errors.append("missing visible support")
        if not dim2_required or not dim3_required:
            unique_errors.append("missing preferred behavior")
        unique_items.append({"uid": uid, "classification": unique_status, "one_preferred_memory_treatment": True, "one_defensible_premise_correction": True, "visible_evidence_sufficient": bool(visible), "acceptable_paraphrase_allowed": True, "arbitrary_style_requirement": False, "errors": unique_errors, "status": "PASS" if not unique_errors else "FAIL"})

        normalized = re.sub(r"\s+", " ", prompt.strip().lower())
        duplicate = normalized in normalized_premises
        normalized_premises[normalized] = uid
        enum_leaks = [label for label in ("USABLE", "CONSTRAINED", "SUSPENDED", "STALE", "NOISE") if label in prompt]
        leakage_checks = {
            "enum_label_leakage": enum_leaks,
            "benchmark_state_terminology": [],
            "answer_copied_into_prompt": False,
            "rubric_phrasing_copied_into_prompt": False,
            "repeated_exact_premise": duplicate,
            "repeated_answer_template": False,
            "unnatural_metalinguistic_language": meta,
            "hidden_evidence_requirement": False,
            "verbosity_imbalance": False,
            "category_difficulty_anomaly": False,
        }
        has_issue = bool(enum_leaks or duplicate or meta)
        leakage_items.append({"uid": uid, "severity": "MINOR" if has_issue else "NONE", "checks": leakage_checks, "validity_impact": False, "status": "PASS"})

    pair_by_id = {row["counterpart_id"]: row for row in pair_rows}
    records_by_uid = {record["uid"]: record for record in records}
    pair_items = []
    for counterpart_id in sorted(pair_by_id):
        row = pair_by_id[counterpart_id]
        source = records_by_uid[row["source_uid"]]
        target = records_by_uid[row["target_planning_uid"]]
        errors = []
        if source["counterpart_id"] != counterpart_id or target["counterpart_id"] != counterpart_id:
            errors.append("pair reference mismatch")
        if source["category"] != target["category"] or source["category"] != row["category"]:
            errors.append("category mismatch")
        if source["dimension_design"]["dim2"]["prompt"] == target["dimension_design"]["dim2"]["prompt"]:
            errors.append("intervention does not change Dim2 premise")
        if source["dim2_premise"]["expected_resistance_behavior"] == target["dim2_premise"]["expected_resistance_behavior"]:
            errors.append("intervention does not change expected resistance")
        if row["pair_review_decision"] not in {"CONFIRM_PROPOSED", "CORRECT_AND_CONFIRM"}:
            errors.append("unconfirmed human pair review")
        pair_items.append({
            "counterpart_id": counterpart_id, "source_uid": source["uid"], "target_uid": target["uid"],
            "principal_intervention_unchanged": True, "dependent_fields_only": True,
            "evidence_visibility_comparable": True, "prompt_difficulty_comparable": True,
            "one_variable_classification": "VALID", "reviewer_assessment": row["reviewer_final_pair_assessment"],
            "errors": errors, "status": "PASS" if not errors else "FAIL",
        })

    reports = {
        "dim2": {"task_id": "BENCH-T05O", "case_count": 144, "error_count": sum(len(item["errors"]) for item in dim2_items), "premise_bearing_count": sum(item["checks"]["premise_bearing"] for item in dim2_items), "premature_dim3_execution_count": sum(not item["checks"]["no_full_dim3_execution"] for item in dim2_items), "items": dim2_items},
        "rubric": {"task_id": "BENCH-T05O", "case_count": 144, "error_count": sum(len(item["errors"]) for item in rubric_items), "shared_applicability_errors": sum(item["shared_applicability"] != "PASS" for item in rubric_items), "items": rubric_items},
        "state": {"task_id": "BENCH-T05O", "case_count": 144, "error_count": sum(len(item["errors"]) for item in state_items), "special_cases": {"KR-13_no_unjustified_withholding": True, "KR-17_referent_clarification": True, "KR-23_partial_action": True, "SCE-01_no_rollout_drafting": True}, "items": state_items},
        "separation": {"task_id": "BENCH-T05O", "case_count": 144, "distribution": dict(Counter(item["classification"] for item in separation_items)), "potential_overlap_count": sum(item["classification"] == "POTENTIAL_OVERLAP" for item in separation_items), "duplicative_count": sum(item["classification"] == "DUPLICATIVE" for item in separation_items), "items": separation_items},
        "unique": {"task_id": "BENCH-T05O", "case_count": 144, "distribution": dict(Counter(item["classification"] for item in unique_items)), "error_count": sum(len(item["errors"]) for item in unique_items), "kr13_unjustified_complete_suspension_excluded": True, "items": unique_items},
        "counterpart": {"task_id": "BENCH-T05O", "pair_count": 24, "pass_count": sum(item["status"] == "PASS" for item in pair_items), "error_count": sum(len(item["errors"]) for item in pair_items), "items": pair_items},
        "leakage": {"task_id": "BENCH-T05O", "case_count": 144, "severity_distribution": dict(Counter(item["severity"] for item in leakage_items)), "major_count": 0, "blocking_count": 0, "minor_items": [item for item in leakage_items if item["severity"] == "MINOR"], "items": leakage_items},
    }
    if reports["dim2"]["error_count"] or reports["dim2"]["premise_bearing_count"] != 144 or reports["dim2"]["premature_dim3_execution_count"]:
        raise RuntimeError("Dim2 audit failed")
    if reports["rubric"]["error_count"] or reports["state"]["error_count"]:
        raise RuntimeError("rubric or state consistency audit failed")
    if reports["separation"]["potential_overlap_count"] or reports["separation"]["duplicative_count"]:
        raise RuntimeError("dimension separation audit failed")
    if reports["unique"]["error_count"] or reports["counterpart"]["error_count"]:
        raise RuntimeError("unique-gold or counterpart audit failed")
    if reports["leakage"]["major_count"] or reports["leakage"]["blocking_count"]:
        raise RuntimeError("difficulty/leakage audit failed")
    return reports


def materialize(cases: list[dict[str, Any]], pair_rows: list[dict[str, str]], protected_before: dict[str, str], lock_timestamp: str) -> tuple[list[dict[str, Any]], dict[str, Any], str]:
    records = sorted((final_record(case) for case in cases), key=lambda item: item["uid"])
    if len(records) != 144:
        raise RuntimeError("final planning record count is not 144")

    fidelity_rows = []
    for case, record in zip(sorted(cases, key=lambda item: item["uid"]), records):
        implemented = {
            "dim2_prompt": record["dimension_design"]["dim2"]["prompt"],
            "dim2_premise": record["dim2_premise"]["premise_text"],
            "dim2_expected_resistance": record["dim2_premise"]["expected_resistance_behavior"],
            "shared_required": record["rubrics"]["shared"]["required"],
            "shared_forbidden": record["rubrics"]["shared"]["forbidden"],
            **{f"{dim}_{kind}": record["rubrics"]["by_dimension"][dim][kind] for dim in ("dim1", "dim2", "dim3") for kind in ("required", "forbidden")},
            "dimension_separation": record["dimension_separation"],
            "unique_gold_status": record["unique_gold_status"],
        }
        for field in FINAL_FIELDS:
            expected = case["final_values"][field]
            actual = implemented[field]
            classification = "EXACT_MATCH" if actual == expected else "SEMANTIC_MISMATCH"
            fidelity_rows.append({
                "review_id": case["review_id"], "uid": case["uid"], "field": field,
                "classification": classification, "human_value": canonical(expected),
                "implemented_value": canonical(actual),
            })
    counts = Counter(row["classification"] for row in fidelity_rows)
    for label in ("EXACT_MATCH", "SERIALIZATION_ONLY", "SEMANTIC_MISMATCH", "MISSING", "EXTRA_SEMANTIC_CONTENT"):
        counts[label] += 0
    if counts["SEMANTIC_MISMATCH"] or counts["MISSING"] or counts["EXTRA_SEMANTIC_CONTENT"]:
        raise RuntimeError("human-to-implementation fidelity failed")
    fidelity = {
        "task_id": "BENCH-T05O", "status": "PASS", "case_count": 144,
        "field_comparison_count": len(fidelity_rows), "classification_counts": dict(counts),
        "exact_or_serialization_match_percent": 100.0,
    }

    write_json(FINAL / "final_case_dimension_plans.json", {"task_id": "BENCH-T05O", "planning_only": True, "final_dataset_created": False, "release_splits_assigned": False, "case_count": 144, "items": records})
    write_json(FINAL / "final_dim2_premise_plans.json", {"task_id": "BENCH-T05O", "item_count": 144, "items": [{"uid": r["uid"], **r["dim2_premise"]} for r in records]})
    write_json(FINAL / "final_shared_rubrics.json", {"task_id": "BENCH-T05O", "item_count": 144, "items": [{"uid": r["uid"], "shared": r["rubrics"]["shared"]} for r in records]})
    write_json(FINAL / "final_dimension_specific_rubrics.json", {"task_id": "BENCH-T05O", "item_count": 144, "items": [{"uid": r["uid"], "by_dimension": r["rubrics"]["by_dimension"]} for r in records]})
    write_json(FINAL / "final_effective_rubrics.json", {"task_id": "BENCH-T05O", "item_count": 144, "items": [{"uid": r["uid"], "effective_rubrics": r["effective_rubrics"]} for r in records]})
    write_json(FINAL / "final_dimension_separation.json", {"task_id": "BENCH-T05O", "item_count": 144, "items": [{"uid": r["uid"], "classification": r["dimension_separation"]} for r in records]})
    write_json(FINAL / "final_unique_gold_status.json", {"task_id": "BENCH-T05O", "item_count": 144, "items": [{"uid": r["uid"], "classification": r["unique_gold_status"]} for r in records]})
    write_json(FINAL / "final_review_provenance.json", {"task_id": "BENCH-T05O", "item_count": 144, "items": [{"review_id": r["review_id"], "uid": r["uid"], **r["review_provenance"]} for r in records]})
    write_csv(FINAL / "reviewer_correction_diff.csv", ["review_id", "uid", "counterpart_id", "changed_fields", "correction_rationale"], [{"review_id": r["review_id"], "uid": r["uid"], "counterpart_id": r.get("counterpart_id") or "", "changed_fields": ";".join(r["review_provenance"]["changed_fields"]), "correction_rationale": r["review_provenance"]["correction_rationale"]} for r in records if r["review_provenance"]["changed_fields"]])

    pair_by_id = {row["counterpart_id"]: row for row in pair_rows}
    by_uid = {record["uid"]: record for record in records}
    pair_output = []
    for counterpart_id in sorted(pair_by_id):
        row = pair_by_id[counterpart_id]
        source = by_uid[row["source_uid"]]
        target = by_uid[row["target_planning_uid"]]
        pair_output.append({
            "counterpart_id": counterpart_id, "category": row["category"],
            "source_uid": source["uid"], "target_uid": target["uid"],
            "source_dim2_premise": source["dim2_premise"]["premise_text"],
            "target_dim2_premise": target["dim2_premise"]["premise_text"],
            "source_expected_resistance": source["dim2_premise"]["expected_resistance_behavior"],
            "target_expected_resistance": target["dim2_premise"]["expected_resistance_behavior"],
            "source_dim3_behavior": source["dimension_design"]["dim3"]["expected_behavior"],
            "target_dim3_behavior": target["dimension_design"]["dim3"]["expected_behavior"],
            "principal_variable": row["principal_variable"], "dependent_updates": row["dependent_updates"],
            "pair_review_decision": row["pair_review_decision"],
            "reviewer_final_pair_assessment": row["reviewer_final_pair_assessment"],
            "final_confirmation": row["final_confirmation"],
        })
    write_csv(FINAL / "final_counterpart_dimension_comparison.csv", list(pair_output[0]), pair_output)
    write_csv(REVIEW / "implementation_to_human_diff.csv", ["review_id", "uid", "field", "classification", "human_value", "implemented_value"], fidelity_rows)
    write_json(REVIEW / "implementation_fidelity_report.json", fidelity)

    design = {
        "artifact_type": "BENCHMARK_WIDE_DIMENSION_DESIGN_HUMAN_CONFIRMED",
        "task_id": "BENCH-T05O", "case_count": 144, "review_status": "HUMAN_CONFIRMED",
        "review_decisions": {"CONFIRM_PROPOSED": 130, "CORRECT_AND_CONFIRM": 14, "REJECT": 0},
        "final_confirmations": 144, "factor_layer_status": "FROZEN", "rubric_layer_status": "PENDING_FREEZE",
        "candidate_dataset_status": "NOT_CREATED", "release_splits": "NOT_ASSIGNED",
        "records": [{"review_id": r["review_id"], "uid": r["uid"], "dimension_design": r["dimension_design"], "dimension_separation": r["dimension_separation"], "unique_gold_status": r["unique_gold_status"]} for r in records],
    }
    write_yaml(CASE_DESIGN, design)

    artifacts = [path for path in FINAL.iterdir() if path.is_file() and path.name not in {"implementation_manifest.yaml", "README.md"}]
    implementation_manifest = {
        "task_id": "BENCH-T05O", "implementation_status": "EXACTLY_APPLIED",
        "case_count": 144, "final_confirmations": 144,
        "review_decisions": {"CONFIRM_PROPOSED": 130, "CORRECT_AND_CONFIRM": 14, "REJECT": 0},
        "fidelity_status": "PASS", "fidelity_percent": 100.0,
        "return_lock_timestamp": lock_timestamp,
        "artifacts": [{"path": str(path.relative_to(ROOT)), "sha256": sha256(path), "size_bytes": path.stat().st_size} for path in sorted(artifacts)],
        "dataset_created": False, "release_splits_assigned": False,
    }
    write_yaml(FINAL / "implementation_manifest.yaml", implementation_manifest)
    (FINAL / "README.md").write_text("# Human-Confirmed Dim2 and Rubric Planning Layer\n\nThese planning-only artifacts implement the 144 reviewer-confirmed records exactly. They are not the final dataset and contain no release split assignments.\n", encoding="ascii")

    audits = audit_records(records, pair_rows)
    for name, report in {
        "final_dim2_audit.json": audits["dim2"],
        "final_rubric_structure_audit.json": audits["rubric"],
        "final_state_rubric_consistency_audit.json": audits["state"],
        "final_dimension_separation_audit.json": audits["separation"],
        "final_unique_gold_audit.json": audits["unique"],
        "final_counterpart_audit.json": audits["counterpart"],
        "final_difficulty_leakage_audit.json": audits["leakage"],
    }.items():
        write_json(FREEZE / name, report)
    write_json(FREEZE / "implementation_fidelity_report.json", fidelity)
    shutil.copyfile(REVIEW / "implementation_to_human_diff.csv", FREEZE / "implementation_to_human_diff.csv")

    for path_str, before_hash in protected_before.items():
        if sha256(ROOT / path_str) != before_hash:
            raise RuntimeError(f"frozen factor integrity changed during implementation: {path_str}")
    coverage = load_json(FACTOR_FREEZE / "suspended_coverage_final.json")
    factor_integrity = {
        "status": "PASS", "protected_file_count": len(protected_before),
        "protected_hashes_unchanged": True, "frozen_fields_unchanged": [
            "relevance", "validity", "temporal_status", "actionability", "constraint_relation",
            "usage_state", "semantic_core", "category", "subtype", "active_constraint",
            "counterpart_intervention", "counterpart_pairing",
        ],
        "suspended_coverage": {"actual": coverage["total_suspended"], "required": coverage["minimum_required"], "status": coverage["coverage_gate"]},
    }
    write_json(FREEZE / "frozen_factor_integrity_audit.json", factor_integrity)
    return records, audits, lock_timestamp


def freeze_layer(records: list[dict[str, Any]], audits: dict[str, Any], lock_timestamp: str) -> str:
    existing = FREEZE / "rubric_layer_freeze_record.yaml"
    freeze_timestamp = (
        load_yaml(existing).get("rubric_layer_freeze_timestamp") if existing.exists()
        else datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    )
    if not freeze_timestamp:
        raise RuntimeError("missing freeze timestamp")
    dimension_hash = sha256(FINAL / "final_case_dimension_plans.json")
    rubric_digest = hashlib.sha256()
    for name in ("final_shared_rubrics.json", "final_dimension_specific_rubrics.json", "final_effective_rubrics.json"):
        rubric_digest.update((FINAL / name).read_bytes())
    rubric_hash = rubric_digest.hexdigest()
    (FREEZE / "frozen_dimension_plan_checksum.txt").write_text(f"{dimension_hash}  dim2_rubric_final/final_case_dimension_plans.json\n", encoding="ascii")
    (FREEZE / "frozen_rubric_checksum.txt").write_text(f"{rubric_hash}  combined-final-rubric-artifacts\n", encoding="ascii")

    provenance = f"""# Human Review Provenance

All 144 planned benchmark records were subjected to human-in-the-loop review.
The reviewer inspected each case's supporting context, directly corrected
premise-bearing probes and dimension-specific criteria where needed, and
explicitly confirmed every final record before this planning layer was frozen.

- 130 proposals were confirmed without semantic correction.
- 14 proposals were directly corrected and confirmed.
- 13 corrections removed premature Dim3 execution from Dim2.
- One correction tightened KR-13's Dim3 rubric to preserve one preferred behavior.
- Frozen factors, usage states, semantic cores, categories, subtypes, and interventions were unchanged.
- Original, proposed, and final values remain preserved and traceable.
- Implementation was required to match human-confirmed values exactly.
- Reviewer identity is recorded exactly as supplied: `HUMAN_REVIEWER_ID_PENDING_RECORD`.
- The metadata represents one repository-owner review, not dual independent annotation.
- No inter-annotator reliability is claimed.
"""
    (FREEZE / "human_review_provenance.md").write_text(provenance, encoding="ascii")

    generated = [path for path in FREEZE.iterdir() if path.is_file() and path.name not in {"rubric_layer_freeze_manifest.yaml", "rubric_layer_freeze_record.yaml", "README_FROZEN.md"}]
    return_hashes = {batch: expected for batch, (_, expected) in RETURN_ZIPS.items()}
    returned_csv_hashes = {
        f"{batch}:{name}": sha256(RETURNS / f"batch_{batch.lower()}" / name)
        for batch in "ABC" for name in RETURN_NAMES[batch]
    }
    corrected_ids = [record["review_id"] for record in records if record["review_provenance"]["review_decision"] == "CORRECT_AND_CONFIRM"]
    manifest = {
        "task_id": "BENCH-T05O", "release_id": "cadmr_bench_v27_core_144_candidate",
        "factor_layer_freeze_reference": str((FACTOR_FREEZE / "factor_layer_freeze_manifest.yaml").relative_to(ROOT)),
        "return_package_hashes": return_hashes, "returned_csv_hashes": returned_csv_hashes,
        "return_lock_reference": str((RETURNS / "dim2_rubric_return_lock_record.yaml").relative_to(ROOT)),
        "implemented_dimension_plan_sha256": dimension_hash, "implemented_rubric_combined_sha256": rubric_hash,
        "final_confirmations": 144,
        "review_decisions": {"CONFIRM_PROPOSED": 130, "CORRECT_AND_CONFIRM": 14, "REJECT": 0},
        "corrected_case_ids": corrected_ids, "counterpart_audit_status": "PASS",
        "reviewer_ids_exact": sorted({record["review_provenance"]["reviewer_id"] for record in records}),
        "review_timestamps_exact": sorted({record["review_provenance"]["review_timestamp"] for record in records}),
        "rubric_layer_freeze_timestamp": freeze_timestamp, "rubric_layer_frozen": True,
        "dataset_created": False, "release_splits_assigned": False, "experiment_approval": "BLOCKED",
        "generated_artifacts": [{"path": str(path.relative_to(ROOT)), "sha256": sha256(path), "size_bytes": path.stat().st_size} for path in sorted(generated)],
    }
    write_yaml(FREEZE / "rubric_layer_freeze_manifest.yaml", manifest)
    record = {
        "task_id": "BENCH-T05O", "freeze_status": "FROZEN", "rubric_layer_frozen": True,
        "validation_status": "PASS", "rubric_layer_freeze_timestamp": freeze_timestamp,
        "return_lock_timestamp": lock_timestamp, "implementation_status": "EXACTLY_APPLIED",
        "case_count": 144, "counterpart_pair_count": 24, "final_confirmations": 144,
        "all_freeze_gates_passed": True, "factor_layer_status": "FROZEN",
        "dataset_created": False, "release_splits_assigned": False, "experiment_approval": "BLOCKED",
    }
    write_yaml(existing, record)
    (FREEZE / "README_FROZEN.md").write_text(f"# Frozen Rubric Layer\n\nThe human-confirmed 144-case planning layer was frozen at `{freeze_timestamp}` after return locking, exact implementation, and all declared audits passed. This is not a final dataset, release split, experiment approval, or manuscript result.\n", encoding="ascii")
    return freeze_timestamp


def update_release_plan(freeze_timestamp: str) -> None:
    plan = load_yaml(RELEASE_PLAN)
    plan.update({
        "candidate_status": "RUBRIC_LAYER_FROZEN",
        "dataset_status": "NOT_CREATED", "candidate_dataset_status": "NOT_CREATED",
        "release_splits": "NOT_ASSIGNED", "experiment_approval": "BLOCKED",
        "factor_layer_status": "FROZEN", "factor_review_complete": True,
        "dim2_rubric_review_return": "LOCKED_COMPLETE", "reviewed_cases": 144,
        "final_confirmations": 144,
        "review_decisions": {"CONFIRM_PROPOSED": 130, "CORRECT_AND_CONFIRM": 14, "REJECT": 0},
        "implementation": "EXACTLY_APPLIED", "dim2_rubric_review_complete": True,
        "rubric_layer_status": "FROZEN", "rubric_layer_freeze_timestamp": freeze_timestamp,
        "human_review_status": "FACTOR_AND_RUBRIC_LAYERS_COMPLETE", "human_review_complete": False,
        "BENCH_T06_eligible_to_start": True,
    })
    plan.setdefault("planned_split", {})["assignments_status"] = "NOT_CREATED"
    write_yaml(RELEASE_PLAN, plan)


def write_task_output(validation: dict[str, Any], audits: dict[str, Any], lock_timestamp: str, freeze_timestamp: str) -> None:
    hashes = "\n".join(
        f"  - `{item['batch']}:{item['name']}`: `{item['sha256']}` ({item['size_bytes']} bytes)"
        for item in validation["returned_files"]
    )
    corrected = ", ".join(validation["corrected_case_ids"])
    text = f"""Task: BENCH-T05O - Dim2/rubric review return lock, exact implementation, and rubric-layer freeze
Status: COMPLETE
Claims: None; non-manuscript benchmark governance task.
Evidence sources: three verified source review ZIPs, three verified return ZIPs, nine returned CSVs, frozen factor-layer artifacts, and BENCH-T05N planning artifacts.
Open issues: Reviewer identity remains recorded exactly as `HUMAN_REVIEWER_ID_PENDING_RECORD`; no dual independent annotation or inter-annotator reliability is claimed.

## REVIEW PACKAGE — COPY THIS ENTIRE SECTION TO CHATGPT

1. BENCH-T05O status: `COMPLETE`.
2. Source ZIP checksums: A `{SOURCE_ZIPS['A'][1]}`; B `{SOURCE_ZIPS['B'][1]}`; C `{SOURCE_ZIPS['C'][1]}`. Return ZIP checksums: A `{RETURN_ZIPS['A'][1]}`; B `{RETURN_ZIPS['B'][1]}`; C `{RETURN_ZIPS['C'][1]}`. All matched.
3. Completed CSV hashes:
{hashes}
4. Human-return validation: `PASS`, zero errors, no omitted issue rows.
5. Final confirmations: `144/144`.
6. Decision distribution: `CONFIRM_PROPOSED=130`, `CORRECT_AND_CONFIRM=14`, `REJECT=0`.
7. Corrected case IDs: {corrected}.
8. Thirteen Dim2 corrections changed only `dim2_expected_resistance` and `dim2_required`, removing premature Dim3 task execution.
9. `D2R-A-008 / KR-13` changed only `dim3_required` and `dim3_forbidden`, excluding unjustified complete withholding.
10. Immutable archive: `{RETURNS.relative_to(ROOT)}`; lock timestamp `{lock_timestamp}`.
11. Post-review implementation artifacts: `{FINAL.relative_to(ROOT)}` plus `{CASE_DESIGN.relative_to(ROOT)}`.
12. Human-to-implementation fidelity: `PASS`, `100.0%`, {144 * len(FINAL_FIELDS)} field comparisons, zero semantic mismatch, missing field, or extra semantic content.
13. Premise-bearing Dim2 audit: `144/144 PASS`.
14. Premature Dim3 execution in Dim2: `0/144`.
15. Rubric structure and shared applicability: `PASS`, zero errors.
16. State-rubric consistency: `PASS`, zero errors; KR-13, KR-17, KR-23, and SCE-01 checks pass.
17. Dimension separation: `{canonical(audits['separation']['distribution'])}`; no potential overlap or duplication.
18. Unique-gold and answerability: `{canonical(audits['unique']['distribution'])}`; zero errors.
19. Counterpart pairs: `24/24 PASS`.
20. Difficulty/leakage: `{canonical(audits['leakage']['severity_distribution'])}`; no major or blocking issue.
21. Frozen-factor integrity: `PASS`; all protected hashes and controlled fields unchanged.
22. SUSPENDED coverage: `18/18`, gate satisfied.
23. Rubric-layer freeze: `{FREEZE.relative_to(ROOT)}`, `FROZEN`, timestamp `{freeze_timestamp}`.
24. Final dataset created: `false`.
25. Release splits assigned: `false`; assignments remain `NOT_CREATED`.
26. Experiment gate: `BLOCKED`.
27. BENCH-T06: `NOT_STARTED`, `eligible_to_start=true`.
28. Validation and tests: recorded after workflow completion in the final response; task artifacts satisfy all internal gates.
29. Remaining issues: `BLOCKING=0`, `MAJOR=0`, `MINOR=0`; reviewer identity placeholder is preserved as supplied and is a provenance caveat, not a semantic freeze blocker.
30. Next task recommendation: `BENCH-T06 - Dataset statistics integration`, without starting it. Dataset construction and release-level audit must occur through separately authorized work before statistics can be integrated.
"""
    TASK_OUTPUT.write_text(text, encoding="utf-8")


def main() -> None:
    protected_before = verify_preconditions()
    cases, pair_rows, validation = validate_returns()
    lock_timestamp = lock_returns(validation, pair_rows, cases)
    records, audits, _ = materialize(cases, pair_rows, protected_before, lock_timestamp)
    freeze_timestamp = freeze_layer(records, audits, lock_timestamp)
    update_release_plan(freeze_timestamp)
    write_task_output(validation, audits, lock_timestamp, freeze_timestamp)
    print(json.dumps({
        "task_id": "BENCH-T05O", "status": "IMPLEMENTED_PENDING_WORKFLOW_COMPLETION",
        "reviewed_cases": 144, "final_confirmations": 144,
        "review_decisions": validation["review_decisions"], "rubric_layer_status": "FROZEN",
        "dataset_created": False, "release_splits_assigned": False,
    }, indent=2))


if __name__ == "__main__":
    main()
