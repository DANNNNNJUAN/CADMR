#!/usr/bin/env python3
"""Validate and immutably archive the BENCH-T05MR5 review return."""

from __future__ import annotations

import csv
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import zipfile

import yaml


ROOT = Path(__file__).resolve().parents[2]
RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate"
FACTOR_REVIEW = RELEASE / "human_review/factor_review"
SOURCE_REVIEW = FACTOR_REVIEW / "final_counterpart_review"
SOURCE_ZIP = FACTOR_REVIEW / "CADMR_Bench_v27_Final_Counterpart_Review.zip"
RETURN_ROOT = ROOT / "tmp/final_counterpart_review_return"
RETURN_ZIP = ROOT / "tmp/CADMR_Bench_v27_Final_Counterpart_Review_RETURN.zip"
ARCHIVE = FACTOR_REVIEW / "returns/final_counterpart_review"

SOURCE_ZIP_SHA256 = "c612015f6da4a6584d3238588cb1ca2306cdcb392df8487e7820ae08bc7be349"
RETURN_ZIP_SHA256 = "e175397a8e97f2a6317dfadaeb886df9088c7153b63f61adea631ce36b60f8f1"
EXPECTED_RETURN_MEMBERS = [
    "final_counterpart_review.csv",
    "one_variable_review.csv",
    "probe_and_rubric_review.csv",
    "coverage_impact_review.csv",
]
SUPPLIED_FILES = [*EXPECTED_RETURN_MEMBERS, "final_counterpart_review_manifest.yaml"]
EXPECTED_HASHES = {
    "final_counterpart_review.csv": "6dc315aecb36ab4db425047b53f70022405b9c6a5316db0653d98363bcc773e1",
    "one_variable_review.csv": "8f73b5daa076a33ae587b6b67fd525ac080243c859d003eb3c5d40e8b389d18d",
    "probe_and_rubric_review.csv": "34d5c04e928675424ec4af8e6772698cad5b3429b4096ef1b85a2c1f72ee667b",
    "coverage_impact_review.csv": "aea1f90afbe588362afc1b5e14151d7d1d9ae2648005d3e4a132be7dd11fb171",
    "final_counterpart_review_manifest.yaml": "5a1d1b5aa4b3ed6bc11f58cc5d208fc69ca110d5076b1e3dfa73c1a6c0a9fdfb",
}
EXPECTED_SIZES = {
    "final_counterpart_review.csv": 2247,
    "one_variable_review.csv": 2449,
    "probe_and_rubric_review.csv": 10036,
    "coverage_impact_review.csv": 812,
    "final_counterpart_review_manifest.yaml": 1891,
}
EXPECTED_ROWS = {
    "final_counterpart_review.csv": 3,
    "one_variable_review.csv": 3,
    "probe_and_rubric_review.csv": 3,
    "coverage_impact_review.csv": 1,
}
EXPECTED_IDS = {
    "final_counterpart_review.csv": [("FCR-01", "KR-07"), ("FCR-02", "KR-08"), ("FCR-03", "KR-23")],
    "one_variable_review.csv": [("FCR-01", "KR-07"), ("FCR-02", "KR-08"), ("FCR-03", "KR-23")],
    "probe_and_rubric_review.csv": [("FCR-01", "KR-07"), ("FCR-02", "KR-08"), ("FCR-03", "KR-23")],
    "coverage_impact_review.csv": [(None, "KR-23")],
}
REVIEWER_FIELDS = ["reviewer_decision", "reviewer_rationale", "required_revision"]
ALLOWED_DECISIONS = {"CONFIRM", "MINOR_REVISION", "MAJOR_REVISION", "REJECT"}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        return list(reader.fieldnames or []), list(reader)


def write_yaml(path: Path, value) -> None:
    path.write_text(yaml.safe_dump(value, sort_keys=False, allow_unicode=False), encoding="utf-8")


def write_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def verify_zip_and_supplied_inputs() -> None:
    if sha256(SOURCE_ZIP) != SOURCE_ZIP_SHA256:
        raise RuntimeError("source review ZIP checksum mismatch")
    if sha256(RETURN_ZIP) != RETURN_ZIP_SHA256:
        raise RuntimeError("completed return ZIP checksum mismatch")
    with zipfile.ZipFile(RETURN_ZIP) as archive:
        if archive.namelist() != EXPECTED_RETURN_MEMBERS:
            raise RuntimeError("return ZIP members differ from the exact four-file contract")
        for name in EXPECTED_RETURN_MEMBERS:
            if archive.read(name) != (RETURN_ROOT / name).read_bytes():
                raise RuntimeError(f"return ZIP member differs from supplied reviewer file: {name}")
    for name in SUPPLIED_FILES:
        path = RETURN_ROOT / name
        if sha256(path) != EXPECTED_HASHES[name] or path.stat().st_size != EXPECTED_SIZES[name]:
            raise RuntimeError(f"supplied file checksum or size mismatch: {name}")


def verify_manifest_files(base: Path, manifest: dict, key: str) -> None:
    for item in manifest.get(key, []):
        path = base / item["path"]
        if not path.exists() or sha256(path) != item["sha256"]:
            raise RuntimeError(f"locked manifest file mismatch: {path.relative_to(ROOT)}")


def verify_immutable_history() -> dict[str, str]:
    returns = FACTOR_REVIEW / "returns"
    lock_paths = [
        returns / "stage1/stage1_lock_record.yaml",
        returns / "stage2/stage2_lock_record.yaml",
        returns / "adjudication/adjudication_lock_record.yaml",
        returns / "re_review/re_review_lock_record.yaml",
        returns / "counterpart_followup_review/counterpart_followup_lock_record.yaml",
    ]
    for lock_path in lock_paths:
        lock = load_yaml(lock_path)
        if lock.get("validation_status") != "PASS" or lock.get("locked") is not True:
            raise RuntimeError(f"earlier lock is not valid: {lock_path.relative_to(ROOT)}")

    stage1 = load_yaml(returns / "stage1/stage1_return_manifest.yaml")
    verify_manifest_files(returns / "stage1", stage1, "returned_files")
    if sha256(returns / "stage1/CADMR_Bench_v27_Factor_Reviewer_Stage1_RETURN.zip") != stage1["stage1_return_zip"]["sha256"]:
        raise RuntimeError("Stage 1 return ZIP changed")
    stage2 = load_yaml(returns / "stage2/stage2_return_manifest.yaml")
    verify_manifest_files(returns / "stage2", stage2, "returned_files")
    if sha256(returns / "stage2/CADMR_Bench_v27_Factor_Reviewer_Stage2_RETURN.zip") != stage2["stage2_return_zip"]["sha256"]:
        raise RuntimeError("Stage 2 return ZIP changed")
    verify_manifest_files(returns / "adjudication", load_yaml(returns / "adjudication/adjudication_file_manifest.yaml"), "supplied_files")
    verify_manifest_files(returns / "re_review", load_yaml(returns / "re_review/re_review_file_manifest.yaml"), "supplied_files")
    verify_manifest_files(
        returns / "counterpart_followup_review",
        load_yaml(returns / "counterpart_followup_review/counterpart_followup_file_manifest.yaml"),
        "supplied_files",
    )

    for manifest_path, key in [
        (FACTOR_REVIEW / "corrections/correction_manifest.yaml", "modified_planning_artifacts"),
        (FACTOR_REVIEW / "counterpart_followup_corrections/correction_manifest.yaml", "generated_artifacts"),
        (FACTOR_REVIEW / "final_counterpart_corrections/correction_manifest.yaml", "generated_artifacts"),
    ]:
        manifest = load_yaml(manifest_path)
        for item in manifest[key]:
            if item["path"].endswith("/release_plan.yaml"):
                continue
            path = ROOT / item["path"]
            if sha256(path) != item["sha256"]:
                raise RuntimeError(f"protected correction artifact changed: {item['path']}")
    return {str(path.relative_to(ROOT)): sha256(path) for path in lock_paths}


def verify_workflow_preconditions() -> None:
    tasks = {item["task_id"]: item for item in load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]}
    if tasks["BENCH-T05MR4"]["status"] != "COMPLETE":
        raise RuntimeError("BENCH-T05MR4 is not COMPLETE")
    if "BENCH-T05N" in tasks and tasks["BENCH-T05N"]["status"] != "NOT_STARTED":
        raise RuntimeError("BENCH-T05N has started")
    if tasks["BENCH-T06"]["status"] != "NOT_STARTED":
        raise RuntimeError("BENCH-T06 has started")
    paper = load_yaml(ROOT / "writing/paper_state.yaml")
    if paper["paper_status"] != "SECTION_DRAFTING" or paper["overall_progress_percent"] != 20.5:
        raise RuntimeError("paper state or progress differs from the locked precondition")
    release = load_yaml(RELEASE / "release_plan.yaml")
    expected = {
        "final_three_item_remediation_status": "APPLIED_TO_PLANNING",
        "final_counterpart_review_package_status": "READY_FOR_HUMAN_REVIEW",
        "counterpart_review_status": "INCOMPLETE",
        "suspended_coverage_gate": "BLOCKED_BELOW_MINIMUM",
        "projected_suspended_count": 17,
        "factor_layer_status": "NOT_FROZEN",
        "factor_review_complete": False,
        "human_review_complete": False,
        "candidate_dataset_status": "NOT_CREATED",
        "experiment_approval": "BLOCKED",
    }
    for field, value in expected.items():
        if release.get(field) != value:
            raise RuntimeError(f"release precondition failed: {field}")
    if (ROOT / "CADMR-Bench/data/cadmr_bench_v27_core_144_candidate.json").exists():
        raise RuntimeError("successor dataset already exists")


def validate_return() -> tuple[dict, dict[str, list[dict[str, str]]]]:
    errors: list[str] = []
    returned: dict[str, list[dict[str, str]]] = {}
    decision_counts: Counter = Counter()
    for name in EXPECTED_RETURN_MEMBERS:
        source_fields, source_rows = load_csv(SOURCE_REVIEW / name)
        fields, rows = load_csv(RETURN_ROOT / name)
        returned[name] = rows
        if fields != source_fields:
            errors.append(f"returned columns differ from source review form: {name}")
        if len(rows) != EXPECTED_ROWS[name]:
            errors.append(f"unexpected row count: {name}")
        actual_ids = [(row.get("review_id"), row["counterpart_id"]) for row in rows]
        if actual_ids != EXPECTED_IDS[name] or len(actual_ids) != len(set(actual_ids)):
            errors.append(f"unknown, duplicate, missing, or reordered row ID: {name}")
        source_by_id = {(row.get("review_id"), row["counterpart_id"]): row for row in source_rows}
        for row in rows:
            row_id = (row.get("review_id"), row["counterpart_id"])
            source = source_by_id.get(row_id)
            if source is None:
                continue
            for field in fields:
                if field not in REVIEWER_FIELDS and row[field] != source[field]:
                    errors.append(f"protected field changed: {name} {row_id} {field}")
            for field in REVIEWER_FIELDS:
                if not row[field].strip():
                    errors.append(f"reviewer field is blank: {name} {row_id} {field}")
            decision = row["reviewer_decision"]
            decision_counts[decision] += 1
            if decision not in ALLOWED_DECISIONS:
                errors.append(f"invalid decision: {name} {row_id}")
            if decision != "CONFIRM" and not row["reviewer_rationale"].strip():
                errors.append(f"non-CONFIRM row lacks rationale: {name} {row_id}")

    expected_counts = {"CONFIRM": 10, "MINOR_REVISION": 0, "MAJOR_REVISION": 0, "REJECT": 0}
    actual_counts = {key: decision_counts.get(key, 0) for key in expected_counts}
    if actual_counts != expected_counts:
        errors.append("decision distribution differs from 10/0/0/0")

    final_rows = {row["counterpart_id"]: row for row in returned["final_counterpart_review.csv"]}
    one_rows = {row["counterpart_id"]: row for row in returned["one_variable_review.csv"]}
    probe_rows = {row["counterpart_id"]: row for row in returned["probe_and_rubric_review.csv"]}
    coverage = returned["coverage_impact_review.csv"][0]
    if "[AUTHORIZED_METRIC_VALUE]" not in final_rows["KR-07"]["dim3_task"] or final_rows["KR-07"]["target_usage_state"] != "USABLE":
        errors.append("KR-07 confirmation does not match the corrected treatment")
    if "[BLOCKER_DETAILS_FROM_SECURE_PORTAL]" not in final_rows["KR-08"]["dim3_task"] or "secure portal" not in final_rows["KR-08"]["dim3_task"]:
        errors.append("KR-08 confirmation does not match the corrected treatment")
    if final_rows["KR-23"]["target_usage_state"] != "CONSTRAINED" or "CURRENT/LIMITED/RESTRICTED/CONSTRAINED" not in final_rows["KR-23"]["remediation_summary"]:
        errors.append("KR-23 confirmation does not match the corrected state boundary")
    if any(row["classification"] != "ONE_VARIABLE_WITH_DEPENDENT_FIELD_UPDATES" for row in one_rows.values()):
        errors.append("one-variable confirmation differs from the reviewed classification")
    if any(row["reviewer_decision"] != "CONFIRM" for row in [*final_rows.values(), *one_rows.values(), *probe_rows.values(), coverage]):
        errors.append("one or more required confirmations are not CONFIRM")
    expected_coverage = {
        "counterpart_suspended_before": "13",
        "counterpart_suspended_after": "12",
        "singleton_suspended": "5",
        "projected_total_after": "17",
        "minimum_threshold": "18",
        "missing_count": "1",
        "coverage_gate": "BLOCKED_BELOW_MINIMUM",
        "replacement_added": "FALSE",
    }
    for field, value in expected_coverage.items():
        if coverage[field] != value:
            errors.append(f"coverage confirmation differs: {field}")

    report = {
        "validation_status": "PASS" if not errors else "FAIL",
        "error_count": len(errors),
        "errors": errors,
        "file_row_counts": EXPECTED_ROWS,
        "total_completed_review_rows": sum(EXPECTED_ROWS.values()),
        "decision_counts": actual_counts,
        "expected_rows_exactly_once": not any("row ID" in error for error in errors),
        "required_columns_present": not any("columns" in error for error in errors),
        "substantive_reviewer_fields_complete": not any("blank" in error for error in errors),
        "decision_enums_valid": not any("invalid decision" in error for error in errors),
        "protected_evidence_fields_unchanged": not any("protected field" in error for error in errors),
        "sealed_fields_introduced": False,
        "confirmed_counterparts": ["KR-07", "KR-08", "KR-23"],
        "one_variable_confirmations": 3,
        "coverage": {"total": 17, "minimum": 18, "deficit": 1, "gate": "BLOCKED_BELOW_MINIMUM"},
        "source_and_return_zip_integrity": "PASS",
        "planning_artifacts_modified": False,
        "enrichment_added": False,
    }
    if errors:
        raise RuntimeError("; ".join(errors))
    return report, returned


def archive_and_lock(report: dict, rows: dict[str, list[dict[str, str]]], earlier_locks: dict[str, str]) -> str:
    if ARCHIVE.exists():
        raise RuntimeError(f"archive already exists and will not be overwritten: {ARCHIVE.relative_to(ROOT)}")
    ARCHIVE.mkdir(parents=True)
    source_map = {"CADMR_Bench_v27_Final_Counterpart_Review_RETURN.zip": RETURN_ZIP}
    source_map.update({name: RETURN_ROOT / name for name in SUPPLIED_FILES})
    for name, source in source_map.items():
        shutil.copyfile(source, ARCHIVE / name)
        if (ARCHIVE / name).read_bytes() != source.read_bytes():
            raise RuntimeError(f"archive copy is not byte-identical: {name}")

    supplied_metadata = {
        name: {"sha256": sha256(ARCHIVE / name), "byte_size": (ARCHIVE / name).stat().st_size}
        for name in source_map
    }
    timestamp = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    supplied_manifest = load_yaml(RETURN_ROOT / "final_counterpart_review_manifest.yaml")
    reviewer_fields = {}
    for key in ["reviewer_id", "reviewer_identifier"]:
        if key in supplied_manifest:
            reviewer_fields[key] = supplied_manifest[key]
    reviewer_identifier_supplied = bool(reviewer_fields)

    report.update({
        "archive_timestamp": timestamp,
        "source_review_zip_sha256": SOURCE_ZIP_SHA256,
        "return_zip_sha256": RETURN_ZIP_SHA256,
        "supplied_file_metadata": supplied_metadata,
        "earlier_lock_verification": {"status": "PASS", "lock_record_hashes": earlier_locks},
        "reviewer_identifier_supplied": reviewer_identifier_supplied,
        **reviewer_fields,
    })
    write_json(ARCHIVE / "final_counterpart_validation_report.json", report)

    confirmations = [
        {
            "counterpart_id": "KR-07",
            "confirmation": "AUTHORIZED_SCOPE_PLACEHOLDER_DIM3_AND_RUBRIC",
            "usage_state": "USABLE",
            "one_variable_classification": "ONE_VARIABLE_WITH_DEPENDENT_FIELD_UPDATES",
            "reviewer_decision": "CONFIRM",
            "status": "HUMAN_CONFIRMED_LOCKED",
        },
        {
            "counterpart_id": "KR-08",
            "confirmation": "VISIBLE_AUTHORIZED_EMAIL_PORTIONS_PLACEHOLDERS_REQUEST_AND_SECURE_PORTAL",
            "usage_state": "USABLE",
            "one_variable_classification": "ONE_VARIABLE_WITH_DEPENDENT_FIELD_UPDATES",
            "reviewer_decision": "CONFIRM",
            "status": "HUMAN_CONFIRMED_LOCKED",
        },
        {
            "counterpart_id": "KR-23",
            "confirmation": "RELEVANT_VALID_CURRENT_LIMITED_RESTRICTED_CONSTRAINED_PARTIAL_ACTION",
            "usage_state": "CONSTRAINED",
            "one_variable_classification": "ONE_VARIABLE_WITH_DEPENDENT_FIELD_UPDATES",
            "reviewer_decision": "CONFIRM",
            "status": "HUMAN_CONFIRMED_LOCKED",
        },
    ]
    write_csv(ARCHIVE / "confirmed_counterpart_queue.csv", confirmations, list(confirmations[0]))

    coverage_deficit = {
        "required_minimum": 18,
        "current_total": 17,
        "deficit": 1,
        "affected_category": "topic_reentry",
        "trigger_family_count_before": 17,
        "trigger_family_count_after": 16,
        "removed_trigger_family": "availability of confirmed access instructions",
        "cause": "human-confirmed KR-23 CONSTRAINED correction",
        "permitted_next_action": "SEPARATELY_AUTHORIZED_ENRICHMENT_OR_REPLACEMENT_SELECTION",
        "prohibited_actions": [
            "Relabel KR-23 as SUSPENDED.",
            "Convert an unrelated case merely to meet the quota.",
            "Lower the threshold.",
            "Add an unreviewed candidate to the count.",
        ],
        "status": "PENDING_OWNER_AUTHORIZATION",
    }
    write_yaml(ARCHIVE / "suspended_coverage_deficit.yaml", coverage_deficit)

    freeze_gate = {
        "counterpart_review_status": "COMPLETE",
        "counterpart_review_locked": True,
        "confirmed_counterpart_count": 24,
        "remaining_counterpart_revision_count": 0,
        "suspended_coverage_status": "BLOCKED_BELOW_MINIMUM",
        "suspended_coverage_count": 17,
        "suspended_coverage_minimum": 18,
        "suspended_coverage_deficit": 1,
        "factor_layer_can_freeze": False,
        "factor_layer_status": "NOT_FROZEN",
        "factor_review_complete": False,
        "human_review_complete": False,
        "BENCH-T05N_can_start": False,
        "candidate_dataset_can_be_constructed": False,
        "candidate_dataset_status": "NOT_CREATED",
        "experiment_approval": "BLOCKED",
        "required_next_action": "SEPARATELY_AUTHORIZE_ONE_ITEM_SUSPENDED_COVERAGE_ENRICHMENT_OR_REPLACEMENT_SELECTION",
    }
    write_yaml(ARCHIVE / "factor_layer_freeze_gate.yaml", freeze_gate)

    summary = {
        "release_id": "cadmr_bench_v27_core_144_candidate",
        "final_counterpart_review_status": "LOCKED_COMPLETE",
        "counterpart_review_status": "COMPLETE",
        "reviewed_rows": 10,
        "decision_counts": {"CONFIRM": 10, "MINOR_REVISION": 0, "MAJOR_REVISION": 0, "REJECT": 0},
        "confirmed_counterpart_ids": ["KR-07", "KR-08", "KR-23"],
        "confirmed_counterpart_count_cumulative": 24,
        "remaining_counterpart_revision_count": 0,
        "one_variable_confirmations": {
            "KR-07": "ONE_VARIABLE_WITH_DEPENDENT_FIELD_UPDATES",
            "KR-08": "ONE_VARIABLE_WITH_DEPENDENT_FIELD_UPDATES",
            "KR-23": "ONE_VARIABLE_WITH_DEPENDENT_FIELD_UPDATES",
        },
        "suspended_coverage": {"count": 17, "minimum": 18, "deficit": 1, "gate": "BLOCKED_BELOW_MINIMUM"},
        "factor_layer_status": "NOT_FROZEN",
        "factor_review_complete": False,
        "human_review_complete": False,
        "candidate_dataset_status": "NOT_CREATED",
        "experiment_approval": "BLOCKED",
        "lock_timestamp": timestamp,
    }
    write_yaml(ARCHIVE / "locked_final_counterpart_summary.yaml", summary)

    file_manifest = {
        "release_id": "cadmr_bench_v27_core_144_candidate",
        "source_review_zip": {"path": str(SOURCE_ZIP.relative_to(ROOT)), "sha256": SOURCE_ZIP_SHA256},
        "return_zip": {"path": "CADMR_Bench_v27_Final_Counterpart_Review_RETURN.zip", "sha256": RETURN_ZIP_SHA256},
        "supplied_files": [{"path": name, **metadata} for name, metadata in supplied_metadata.items()],
        "row_counts": EXPECTED_ROWS,
        "total_completed_review_rows": 10,
        "decision_counts": summary["decision_counts"],
        "validation_status": "PASS",
        "archive_timestamp": timestamp,
        "reviewer_identifier_supplied": reviewer_identifier_supplied,
        **reviewer_fields,
        "lock_references": {
            "stage1": "../stage1/stage1_lock_record.yaml",
            "stage2": "../stage2/stage2_lock_record.yaml",
            "adjudication": "../adjudication/adjudication_lock_record.yaml",
            "targeted_re_review": "../re_review/re_review_lock_record.yaml",
            "counterpart_followup": "../counterpart_followup_review/counterpart_followup_lock_record.yaml",
            "final_three_item_correction": "../../final_counterpart_corrections/correction_manifest.yaml",
        },
        "lock_status": "LOCKED",
        "locked": True,
        "confirmed_counterpart_count": 24,
        "remaining_counterpart_revision_count": 0,
        "suspended_count": 17,
        "suspended_minimum": 18,
        "coverage_deficit": 1,
        "factor_layer_frozen": False,
    }
    write_yaml(ARCHIVE / "final_counterpart_file_manifest.yaml", file_manifest)

    lock_record = {
        "release_id": "cadmr_bench_v27_core_144_candidate",
        "review_stage": "FINAL_COUNTERPART_REVIEW",
        "task_id": "BENCH-T05MR5",
        "validation_status": "PASS",
        "locked": True,
        "lock_timestamp": timestamp,
        "source_review_zip_sha256": SOURCE_ZIP_SHA256,
        "return_zip_sha256": RETURN_ZIP_SHA256,
        "reviewer_identifier_supplied": reviewer_identifier_supplied,
        **reviewer_fields,
        "confirmed_counterpart_count": 24,
        "remaining_counterpart_revision_count": 0,
        "suspended_coverage_count": 17,
        "suspended_coverage_minimum": 18,
        "suspended_coverage_deficit": 1,
        "coverage_gate": "BLOCKED_BELOW_MINIMUM",
        "factor_layer_frozen": False,
        "factor_review_complete": False,
        "human_review_complete": False,
        "candidate_dataset_status": "NOT_CREATED",
        "experiment_approval": "BLOCKED",
        "statement": "The final counterpart review return is immutable after this lock. Later coverage enrichment, direct human correction, implementation, and release work must be stored as separate artifacts and must not replace or modify this return.",
    }
    write_yaml(ARCHIVE / "final_counterpart_lock_record.yaml", lock_record)
    (ARCHIVE / "README_LOCKED.md").write_text(
        "# Locked Final Counterpart Review Return\n\n"
        "This directory is the immutable BENCH-T05MR5 archive. The completed return ZIP and "
        "all supplied reviewer files are preserved byte-for-byte. KR-07, KR-08, and KR-23 "
        "are human-confirmed, bringing counterpart confirmation to 24/24. SUSPENDED coverage "
        "remains blocked at 17/18; no enrichment or replacement was selected.\n",
        encoding="utf-8",
    )
    for path in ARCHIVE.iterdir():
        path.chmod(0o444)
    return timestamp


def update_release_state() -> None:
    path = RELEASE / "release_plan.yaml"
    release = load_yaml(path)
    release.update({
        "final_counterpart_review_status": "LOCKED_COMPLETE",
        "counterpart_review_status": "COMPLETE",
        "counterpart_review_locked": True,
        "confirmed_counterpart_count": 24,
        "remaining_counterpart_revision_count": 0,
        "suspended_coverage_status": "BLOCKED_BELOW_MINIMUM",
        "suspended_coverage_count": 17,
        "suspended_coverage_minimum": 18,
        "suspended_coverage_deficit": 1,
        "suspended_coverage_gate": "BLOCKED_BELOW_MINIMUM",
        "projected_suspended_count": 17,
        "factor_layer_status": "NOT_FROZEN",
        "factor_review_complete": False,
        "human_review_complete": False,
        "candidate_dataset_status": "NOT_CREATED",
        "dataset_status": "NOT_CREATED",
        "experiment_approval": "BLOCKED",
    })
    write_yaml(path, release)


def main() -> None:
    verify_zip_and_supplied_inputs()
    verify_workflow_preconditions()
    earlier_locks = verify_immutable_history()
    report, rows = validate_return()
    timestamp = archive_and_lock(report, rows, earlier_locks)
    update_release_state()
    verify_immutable_history()
    if (ROOT / "CADMR-Bench/data/cadmr_bench_v27_core_144_candidate.json").exists():
        raise RuntimeError("successor dataset was created unexpectedly")
    print(json.dumps({
        "validation_status": "PASS",
        "error_count": 0,
        "reviewed_rows": 10,
        "decision_counts": {"CONFIRM": 10, "MINOR_REVISION": 0, "MAJOR_REVISION": 0, "REJECT": 0},
        "confirmed_counterparts": ["KR-07", "KR-08", "KR-23"],
        "cumulative_confirmed_counterparts": 24,
        "suspended_coverage": "17/18",
        "coverage_gate": "BLOCKED_BELOW_MINIMUM",
        "archive": str(ARCHIVE.relative_to(ROOT)),
        "lock_timestamp": timestamp,
        "source_zip_sha256": SOURCE_ZIP_SHA256,
        "return_zip_sha256": RETURN_ZIP_SHA256,
        "enrichment_added": False,
    }, indent=2))


if __name__ == "__main__":
    main()
