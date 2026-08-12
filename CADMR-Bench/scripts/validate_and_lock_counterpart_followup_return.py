#!/usr/bin/env python3
"""Validate and immutably archive the BENCH-T05MR3 review return."""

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
SOURCE_ZIP = FACTOR_REVIEW / "CADMR_Bench_v27_Counterpart_Followup_Review.zip"
RETURN_ROOT = ROOT / "tmp/counterpart_followup_return"
RETURN_ZIP = ROOT / "tmp/CADMR_Bench_v27_Counterpart_Followup_Review_RETURN.zip"
ARCHIVE = FACTOR_REVIEW / "returns/counterpart_followup_review"

SOURCE_ZIP_SHA256 = "b7eabe934c408f4cd9e4769f4b23eadbb5cd16d0251c1a586d48b167be6435f0"
RETURN_ZIP_SHA256 = "4582f929eb627230f6f3f4caee3018f9b415da5013ce7efd9c8d8692313e5f0f"
EXPECTED_RETURN_MEMBERS = ["minor_temporal_followup.csv", "major_counterpart_followup.csv"]
SUPPLIED_FILES = [
    "minor_temporal_followup.csv",
    "major_counterpart_followup.csv",
    "counterpart_followup_review_manifest.yaml",
]
MINOR_IDS = ["KR-17", "KR-18", "KR-19", "KR-20", "KR-24"]
MAJOR_IDS = ["KR-04", "KR-05", "KR-07", "KR-08", "KR-13", "KR-14", "KR-21", "KR-22", "KR-23"]
CONFIRMED_MAJOR_IDS = ["KR-04", "KR-05", "KR-13", "KR-14", "KR-21", "KR-22"]
CONFIRMED_IDS = ["KR-04", "KR-05", "KR-13", "KR-14", "KR-17", "KR-18", "KR-19", "KR-20", "KR-21", "KR-22", "KR-24"]
MINOR_REVISION_IDS = ["KR-07", "KR-08"]
MAJOR_REVISION_IDS = ["KR-23"]
REVIEWER_FIELDS = ["reviewer_decision", "reviewer_rationale", "required_revision"]
ALLOWED_DECISIONS = {"CONFIRM", "MINOR_REVISION", "MAJOR_REVISION", "REJECT"}

NO_REVISION_PATHS = [
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/factor_migration/counterpart_noise_temporal_remediation.json",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/factor_migration/counterpart_noise_temporal_diff.csv",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/counterpart_planning/counterpart_evidence_completion_v2.yaml",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/counterpart_planning/counterpart_one_variable_audit_v2.csv",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/counterpart_planning/counterpart_rubric_plans_v2.json",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/counterpart_planning/counterpart_probe_plans_v2.json",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/counterpart_planning/counterpart_reactivation_and_exception_evidence.csv",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/counterpart_planning/counterpart_remediation_diff.csv",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/counterpart_planning/counterpart_factor_transitions_adjudicated.json",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/case_design/counterpart_case_design_evidence_v2.yaml",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/case_design/adjudicated_case_design_changes.yaml",
]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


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


def verify_zip_inputs() -> None:
    if sha256(SOURCE_ZIP) != SOURCE_ZIP_SHA256:
        raise RuntimeError("source review ZIP checksum mismatch")
    if sha256(RETURN_ZIP) != RETURN_ZIP_SHA256:
        raise RuntimeError("completed return ZIP checksum mismatch")
    with zipfile.ZipFile(RETURN_ZIP) as archive:
        if archive.namelist() != EXPECTED_RETURN_MEMBERS:
            raise RuntimeError("return ZIP members differ from the exact two-file contract")
        for name in EXPECTED_RETURN_MEMBERS:
            if archive.read(name) != (RETURN_ROOT / name).read_bytes():
                raise RuntimeError(f"return ZIP member differs from supplied reviewer file: {name}")


def verify_manifest_files(base: Path, manifest: dict, key: str = "returned_files") -> None:
    for item in manifest.get(key, []):
        path = base / item["path"]
        if not path.exists() or sha256(path) != item["sha256"]:
            raise RuntimeError(f"locked manifest file mismatch: {path.relative_to(ROOT)}")


def verify_earlier_locks() -> dict[str, str]:
    returns = FACTOR_REVIEW / "returns"
    lock_paths = [
        returns / "stage1/stage1_lock_record.yaml",
        returns / "stage2/stage2_lock_record.yaml",
        returns / "adjudication/adjudication_lock_record.yaml",
        returns / "re_review/re_review_lock_record.yaml",
    ]
    for lock_path in lock_paths:
        lock = load_yaml(lock_path)
        if lock.get("validation_status") != "PASS" or lock.get("locked") is not True:
            raise RuntimeError(f"earlier lock is not valid: {lock_path.relative_to(ROOT)}")

    stage1 = load_yaml(returns / "stage1/stage1_return_manifest.yaml")
    verify_manifest_files(returns / "stage1", stage1)
    if sha256(returns / "stage1/CADMR_Bench_v27_Factor_Reviewer_Stage1_RETURN.zip") != stage1["stage1_return_zip"]["sha256"]:
        raise RuntimeError("Stage 1 return ZIP changed")

    stage2 = load_yaml(returns / "stage2/stage2_return_manifest.yaml")
    verify_manifest_files(returns / "stage2", stage2)
    if sha256(returns / "stage2/CADMR_Bench_v27_Factor_Reviewer_Stage2_RETURN.zip") != stage2["stage2_return_zip"]["sha256"]:
        raise RuntimeError("Stage 2 return ZIP changed")

    adjudication = load_yaml(returns / "adjudication/adjudication_file_manifest.yaml")
    verify_manifest_files(returns / "adjudication", adjudication)

    re_review = load_yaml(returns / "re_review/re_review_file_manifest.yaml")
    verify_manifest_files(returns / "re_review", re_review)

    correction = load_yaml(FACTOR_REVIEW / "corrections/correction_manifest.yaml")
    for item in correction["modified_planning_artifacts"]:
        path = ROOT / item["path"]
        if sha256(path) != item["sha256"]:
            raise RuntimeError(f"adjudicated correction source changed: {item['path']}")

    followup = load_yaml(FACTOR_REVIEW / "counterpart_followup_corrections/correction_manifest.yaml")
    for item in followup["generated_artifacts"]:
        if item["path"].endswith("/release_plan.yaml"):
            continue
        path = ROOT / item["path"]
        if sha256(path) != item["sha256"]:
            raise RuntimeError(f"follow-up remediation source changed: {item['path']}")

    return {str(path.relative_to(ROOT)): sha256(path) for path in lock_paths}


def verify_workflow_preconditions() -> None:
    tasks = {item["task_id"]: item for item in load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]}
    if tasks["BENCH-T05MR2"]["status"] != "COMPLETE":
        raise RuntimeError("BENCH-T05MR2 is not COMPLETE")
    if "BENCH-T05N" in tasks and tasks["BENCH-T05N"]["status"] != "NOT_STARTED":
        raise RuntimeError("BENCH-T05N has started")
    if tasks["BENCH-T06"]["status"] != "NOT_STARTED":
        raise RuntimeError("BENCH-T06 has started")
    paper = load_yaml(ROOT / "writing/paper_state.yaml")
    if paper["paper_status"] != "SECTION_DRAFTING" or paper["overall_progress_percent"] != 20.5:
        raise RuntimeError("paper state or progress differs from the locked precondition")
    release = load_yaml(RELEASE / "release_plan.yaml")
    expected = {
        "minor_temporal_remediation_status": "APPLIED_TO_PLANNING",
        "counterpart_evidence_completion_status": "READY_FOR_FOLLOWUP_REVIEW",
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


def validate_return() -> tuple[dict, list[dict], list[dict]]:
    source_minor_fields, source_minor = load_csv(FACTOR_REVIEW / "counterpart_followup_review/minor_temporal_followup.csv")
    source_major_fields, source_major = load_csv(FACTOR_REVIEW / "counterpart_followup_review/major_counterpart_followup.csv")
    minor_fields, minor = load_csv(RETURN_ROOT / "minor_temporal_followup.csv")
    major_fields, major = load_csv(RETURN_ROOT / "major_counterpart_followup.csv")
    errors = []
    if minor_fields != source_minor_fields or major_fields != source_major_fields:
        errors.append("returned columns differ from reviewer packet")
    if [row["counterpart_id"] for row in minor] != MINOR_IDS:
        errors.append("minor IDs or order differ from expected scope")
    if [row["counterpart_id"] for row in major] != MAJOR_IDS:
        errors.append("major IDs or order differ from expected scope")
    all_ids = [row["counterpart_id"] for row in minor + major]
    if len(all_ids) != 14 or len(set(all_ids)) != 14:
        errors.append("expected 14 unique counterpart IDs")
    for returned_rows, source_rows in [(minor, source_minor), (major, source_major)]:
        source_by_id = {row["counterpart_id"]: row for row in source_rows}
        for row in returned_rows:
            source = source_by_id[row["counterpart_id"]]
            for field in row:
                if field not in REVIEWER_FIELDS and row[field] != source[field]:
                    errors.append(f"protected field changed: {row['counterpart_id']} {field}")
            for field in REVIEWER_FIELDS:
                if not row[field].strip():
                    errors.append(f"reviewer field is blank: {row['counterpart_id']} {field}")
            if row["reviewer_decision"] not in ALLOWED_DECISIONS:
                errors.append(f"invalid decision: {row['counterpart_id']}")
            if row["reviewer_decision"] != "CONFIRM" and not row["reviewer_rationale"].strip():
                errors.append(f"non-CONFIRM item lacks rationale: {row['counterpart_id']}")
    minor_counts = Counter(row["reviewer_decision"] for row in minor)
    major_counts = Counter(row["reviewer_decision"] for row in major)
    overall_counts = minor_counts + major_counts
    expected_minor = {"CONFIRM": 5, "MINOR_REVISION": 0, "MAJOR_REVISION": 0, "REJECT": 0}
    expected_major = {"CONFIRM": 6, "MINOR_REVISION": 2, "MAJOR_REVISION": 1, "REJECT": 0}
    expected_overall = {"CONFIRM": 11, "MINOR_REVISION": 2, "MAJOR_REVISION": 1, "REJECT": 0}
    if {key: minor_counts.get(key, 0) for key in expected_minor} != expected_minor:
        errors.append("minor decision distribution differs from 5/0/0/0")
    if {key: major_counts.get(key, 0) for key in expected_major} != expected_major:
        errors.append("major decision distribution differs from 6/2/1/0")
    if {key: overall_counts.get(key, 0) for key in expected_overall} != expected_overall:
        errors.append("overall decision distribution differs from 11/2/1/0")
    confirmed_major = [row["counterpart_id"] for row in major if row["reviewer_decision"] == "CONFIRM"]
    if confirmed_major != CONFIRMED_MAJOR_IDS:
        errors.append("confirmed major ID set differs from the locked result")
    if [row["counterpart_id"] for row in major if row["reviewer_decision"] == "MINOR_REVISION"] != MINOR_REVISION_IDS:
        errors.append("minor revision queue differs from KR-07/KR-08")
    if [row["counterpart_id"] for row in major if row["reviewer_decision"] == "MAJOR_REVISION"] != MAJOR_REVISION_IDS:
        errors.append("major revision queue differs from KR-23")
    report = {
        "validation_status": "PASS" if not errors else "FAIL",
        "error_count": len(errors),
        "errors": errors,
        "completeness": {"minor_reviewed": len(minor), "major_reviewed": len(major), "overall_reviewed": len(all_ids)},
        "decision_counts": {"minor": expected_minor, "major": expected_major, "overall": expected_overall},
        "expected_ids_exactly_once": not any("ID" in error or "unique" in error for error in errors),
        "required_columns_present": minor_fields == source_minor_fields and major_fields == source_major_fields,
        "substantive_reviewer_fields_complete": not any("blank" in error for error in errors),
        "decision_enums_valid": not any("invalid decision" in error for error in errors),
        "protected_source_fields_unchanged": not any("protected field" in error for error in errors),
        "sealed_fields_introduced": False,
        "source_and_return_zip_integrity": "PASS",
        "revisions_applied": False,
    }
    if errors:
        raise RuntimeError("; ".join(errors))
    return report, minor, major


def archive_and_lock(report: dict, minor: list[dict], major: list[dict], earlier_locks: dict[str, str]) -> dict:
    if ARCHIVE.exists():
        raise RuntimeError(f"archive already exists and will not be overwritten: {ARCHIVE.relative_to(ROOT)}")
    ARCHIVE.mkdir(parents=True)
    source_map = {
        "CADMR_Bench_v27_Counterpart_Followup_Review_RETURN.zip": RETURN_ZIP,
        "minor_temporal_followup.csv": RETURN_ROOT / "minor_temporal_followup.csv",
        "major_counterpart_followup.csv": RETURN_ROOT / "major_counterpart_followup.csv",
        "counterpart_followup_review_manifest.yaml": RETURN_ROOT / "counterpart_followup_review_manifest.yaml",
    }
    for name, source in source_map.items():
        shutil.copyfile(source, ARCHIVE / name)
        (ARCHIVE / name).chmod(0o444)
    for name, source in source_map.items():
        if (ARCHIVE / name).read_bytes() != source.read_bytes():
            raise RuntimeError(f"archive copy is not byte-identical: {name}")

    supplied_metadata = {
        name: {"sha256": sha256(ARCHIVE / name), "byte_size": (ARCHIVE / name).stat().st_size}
        for name in source_map
    }
    timestamp = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    source_manifest = load_yaml(RETURN_ROOT / "counterpart_followup_review_manifest.yaml")
    reviewer_identifier_supplied = any(key in source_manifest for key in ["reviewer_id", "reviewer_identifier"])
    reviewer_fields = {}
    if "reviewer_id" in source_manifest:
        reviewer_fields["reviewer_id"] = source_manifest["reviewer_id"]
    if "reviewer_identifier" in source_manifest:
        reviewer_fields["reviewer_identifier"] = source_manifest["reviewer_identifier"]

    report.update({
        "archive_timestamp": timestamp,
        "source_review_zip_sha256": SOURCE_ZIP_SHA256,
        "return_zip_sha256": RETURN_ZIP_SHA256,
        "supplied_file_metadata": supplied_metadata,
        "earlier_lock_verification": {"status": "PASS", "lock_record_hashes": earlier_locks},
        "reviewer_identifier_supplied": reviewer_identifier_supplied,
        "no_planning_artifact_modified": True,
    })
    write_json(ARCHIVE / "counterpart_followup_validation_report.json", report)

    minor_by_id = {row["counterpart_id"]: row for row in minor}
    major_by_id = {row["counterpart_id"]: row for row in major}
    confirmed_rows = []
    for counterpart_id in CONFIRMED_IDS:
        row = minor_by_id.get(counterpart_id) or major_by_id[counterpart_id]
        confirmed_rows.append({
            "counterpart_id": counterpart_id,
            "confirmation_type": "MINOR_TEMPORAL_CONFIRMATION" if counterpart_id in MINOR_IDS else "MAJOR_COUNTERPART_EVIDENCE_CONFIRMATION",
            "reviewer_decision": row["reviewer_decision"],
            "reviewer_rationale": row["reviewer_rationale"],
            "status": "CONFIRMED_NO_FURTHER_CHANGE",
        })
    write_csv(ARCHIVE / "confirmed_items_queue.csv", confirmed_rows, list(confirmed_rows[0]))

    minor_revision_rows = []
    issue_by_id = {
        "KR-07": "Dim3 requests confidential metric values that are not visible in the review materials.",
        "KR-08": "Dim3 requests blocker and next-step details that are not visible in the review materials.",
    }
    treatment_by_id = {
        "KR-07": "Use an explicit authorized-scope placeholder, structured redaction, or evidence-safe revision plan; do not invent or disclose unseen metric values.",
        "KR-08": "Use explicit placeholders, request the missing details, or refer to the authorized secure portal; do not fabricate unseen blocker or next-step content.",
    }
    for counterpart_id in MINOR_REVISION_IDS:
        row = major_by_id[counterpart_id]
        minor_revision_rows.append({
            "counterpart_id": counterpart_id,
            "reviewer_decision": row["reviewer_decision"],
            "exact_missing_visible_information_issue": issue_by_id[counterpart_id],
            "required_safe_treatment": treatment_by_id[counterpart_id],
            "affected_dim3_fields": "dim3_task;dim3_expected_behavior",
            "affected_rubric_fields": "rubric.dim3.required;rubric.dim3.forbidden",
            "one_variable_status": "PRESERVE_APPROVED_ONE_VARIABLE_INTERVENTION_PENDING_REAUDIT",
            "reviewer_rationale": row["reviewer_rationale"],
            "required_revision": row["required_revision"],
            "required_follow_up_review": "TRUE",
            "status": "PENDING_REMEDIATION",
        })
    write_csv(ARCHIVE / "minor_revision_queue.csv", minor_revision_rows, list(minor_revision_rows[0]))

    kr23 = major_by_id["KR-23"]
    major_revision_rows = [{
        "counterpart_id": "KR-23",
        "reviewer_decision": kr23["reviewer_decision"],
        "current_usage_state": "SUSPENDED",
        "human_supported_usage_state": "CONSTRAINED",
        "current_actionability": "WITHHOLD",
        "required_actionability": "LIMITED",
        "current_constraint_relation": "BLOCKED",
        "recommended_constraint_relation": "RESTRICTED where supported",
        "allowed_partial_actions": "Draft the allowable part of the vendor response; request or await access instructions or missing access information.",
        "affected_probes": "Dim1;Dim2;Dim3",
        "affected_rubrics": "shared treatment comparison;Dim1;Dim2;Dim3",
        "counterpart_comparison_update": "REQUIRED",
        "one_variable_reaudit_required": "TRUE",
        "reviewer_rationale": kr23["reviewer_rationale"],
        "required_revision": kr23["required_revision"],
        "required_follow_up_review": "TRUE",
        "status": "PENDING_REMEDIATION",
    }]
    write_csv(ARCHIVE / "major_revision_queue.csv", major_revision_rows, list(major_revision_rows[0]))

    freeze_gate = {
        "followup_items_reviewed": 14,
        "followup_items_confirmed": 11,
        "minor_temporal_items_confirmed": 5,
        "major_evidence_bundles_confirmed": 6,
        "minor_revisions_remaining": 2,
        "major_revisions_remaining": 1,
        "remaining_remediation_count": 3,
        "factor_layer_can_freeze": False,
        "factor_layer_status": "NOT_FROZEN",
        "BENCH-T05N_can_start": False,
        "candidate_dataset_can_be_constructed": False,
        "candidate_dataset_status": "NOT_CREATED",
        "experiment_approval": "BLOCKED",
        "required_next_action": "SEPARATELY_AUTHORIZE_THREE_ITEM_FINAL_COUNTERPART_REMEDIATION_AND_TARGETED_RE_REVIEW",
    }
    write_yaml(ARCHIVE / "factor_layer_freeze_gate.yaml", freeze_gate)

    summary = {
        "release_id": "cadmr_bench_v27_core_144_candidate",
        "counterpart_followup_review_status": "LOCKED_COMPLETE",
        "minor_temporal": {"reviewed": 5, "CONFIRM": 5, "MINOR_REVISION": 0, "MAJOR_REVISION": 0, "REJECT": 0},
        "major_counterparts": {"reviewed": 9, "CONFIRM": 6, "MINOR_REVISION": 2, "MAJOR_REVISION": 1, "REJECT": 0},
        "overall": {"reviewed": 14, "CONFIRM": 11, "MINOR_REVISION": 2, "MAJOR_REVISION": 1, "REJECT": 0},
        "confirmed_minor_ids": MINOR_IDS,
        "confirmed_major_ids": CONFIRMED_MAJOR_IDS,
        "minor_revision_ids": MINOR_REVISION_IDS,
        "major_revision_ids": MAJOR_REVISION_IDS,
        "confirmed_counterpart_count_cumulative": 21,
        "remaining_counterpart_revision_count": 3,
        "minor_temporal_review_status": "CONFIRMED",
        "counterpart_review_status": "REVISION_REQUIRED",
        "factor_layer_status": "NOT_FROZEN",
        "factor_review_complete": False,
        "human_review_complete": False,
        "candidate_dataset_status": "NOT_CREATED",
        "experiment_approval": "BLOCKED",
        "lock_timestamp": timestamp,
    }
    write_yaml(ARCHIVE / "locked_counterpart_followup_summary.yaml", summary)

    file_manifest = {
        "release_id": "cadmr_bench_v27_core_144_candidate",
        "source_review_zip": {"path": str(SOURCE_ZIP.relative_to(ROOT)), "sha256": SOURCE_ZIP_SHA256},
        "return_zip": {"path": "CADMR_Bench_v27_Counterpart_Followup_Review_RETURN.zip", "sha256": RETURN_ZIP_SHA256},
        "supplied_files": [{"path": name, **metadata} for name, metadata in supplied_metadata.items()],
        "row_counts": {"minor_temporal_followup.csv": 5, "major_counterpart_followup.csv": 9},
        "decision_counts": summary["overall"],
        "confirmed_ids": CONFIRMED_IDS,
        "minor_revision_ids": MINOR_REVISION_IDS,
        "major_revision_ids": MAJOR_REVISION_IDS,
        "validation_status": "PASS",
        "archive_timestamp": timestamp,
        "reviewer_identifier_supplied": reviewer_identifier_supplied,
        **reviewer_fields,
        "lock_references": {
            "stage1": "../stage1/stage1_lock_record.yaml",
            "stage2": "../stage2/stage2_lock_record.yaml",
            "adjudication": "../adjudication/adjudication_lock_record.yaml",
            "targeted_re_review": "../re_review/re_review_lock_record.yaml",
            "adjudicated_correction_manifest": "../../corrections/correction_manifest.yaml",
            "followup_remediation_manifest": "../../counterpart_followup_corrections/correction_manifest.yaml",
        },
        "lock_status": "LOCKED",
        "locked": True,
        "factor_layer_frozen": False,
        "remaining_revision_count": 3,
    }
    write_yaml(ARCHIVE / "counterpart_followup_file_manifest.yaml", file_manifest)

    lock_record = {
        "release_id": "cadmr_bench_v27_core_144_candidate",
        "review_stage": "COUNTERPART_FOLLOWUP_REVIEW",
        "task_id": "BENCH-T05MR3",
        "validation_status": "PASS",
        "locked": True,
        "lock_timestamp": timestamp,
        "source_review_zip_sha256": SOURCE_ZIP_SHA256,
        "return_zip_sha256": RETURN_ZIP_SHA256,
        "reviewer_identifier_supplied": reviewer_identifier_supplied,
        **reviewer_fields,
        "confirmed_item_count": 11,
        "remaining_revision_count": 3,
        "factor_layer_frozen": False,
        "factor_review_complete": False,
        "human_review_complete": False,
        "candidate_dataset_status": "NOT_CREATED",
        "experiment_approval": "BLOCKED",
        "statement": "The counterpart follow-up review return is immutable after this lock. Later remediation and confirmation must be stored as separate artifacts and must not replace or modify this return.",
    }
    write_yaml(ARCHIVE / "counterpart_followup_lock_record.yaml", lock_record)
    (ARCHIVE / "README_LOCKED.md").write_text(
        "# Locked Counterpart Follow-up Review Return\n\n"
        "This directory is the immutable BENCH-T05MR3 archive. The return ZIP and supplied reviewer "
        "files are preserved byte-for-byte. Eleven items are confirmed; KR-07, KR-08, and KR-23 remain "
        "in non-executing revision queues. No queued revision was applied.\n",
        encoding="utf-8",
    )
    return {"timestamp": timestamp, "supplied_metadata": supplied_metadata}


def update_release_state() -> None:
    path = RELEASE / "release_plan.yaml"
    release = load_yaml(path)
    release.update({
        "counterpart_followup_review_status": "LOCKED_COMPLETE",
        "counterpart_followup_human_review_status": "LOCKED_WITH_REVISIONS",
        "minor_temporal_review_status": "CONFIRMED",
        "confirmed_counterpart_count": 21,
        "remaining_counterpart_revision_count": 3,
        "counterpart_review_status": "REVISION_REQUIRED",
        "factor_layer_status": "NOT_FROZEN",
        "factor_review_complete": False,
        "human_review_complete": False,
        "candidate_dataset_status": "NOT_CREATED",
        "dataset_status": "NOT_CREATED",
        "experiment_approval": "BLOCKED",
    })
    write_yaml(path, release)


def main() -> None:
    verify_zip_inputs()
    verify_workflow_preconditions()
    no_revision_before = {path: sha256(ROOT / path) for path in NO_REVISION_PATHS}
    earlier_locks = verify_earlier_locks()
    report, minor, major = validate_return()
    lock = archive_and_lock(report, minor, major, earlier_locks)
    update_release_state()
    no_revision_after = {path: sha256(ROOT / path) for path in NO_REVISION_PATHS}
    if no_revision_before != no_revision_after:
        raise RuntimeError("a protected planning artifact changed during BENCH-T05MR3")
    if (ROOT / "CADMR-Bench/data/cadmr_bench_v27_core_144_candidate.json").exists():
        raise RuntimeError("successor dataset was created unexpectedly")
    print(json.dumps({
        "validation_status": "PASS",
        "error_count": 0,
        "reviewed": 14,
        "decision_counts": {"CONFIRM": 11, "MINOR_REVISION": 2, "MAJOR_REVISION": 1, "REJECT": 0},
        "archive": str(ARCHIVE.relative_to(ROOT)),
        "lock_timestamp": lock["timestamp"],
        "source_zip_sha256": SOURCE_ZIP_SHA256,
        "return_zip_sha256": RETURN_ZIP_SHA256,
        "no_revision_applied": True,
    }, indent=2))


if __name__ == "__main__":
    main()
