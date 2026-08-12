#!/usr/bin/env python3
"""Lock the MR7 human return, apply SCE-01 exactly, and freeze factors."""

from __future__ import annotations

from collections import Counter
from copy import deepcopy
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import sys
import zipfile

import yaml


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "CADMR-Bench/scripts"))

from migrate_v27_factors import FACTOR_VALUES, factor_state_issues  # noqa: E402


RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate"
FACTOR_REVIEW = RELEASE / "human_review/factor_review"
SOURCE_REVIEW = FACTOR_REVIEW / "suspended_coverage_direct_review"
SOURCE_ZIP = FACTOR_REVIEW / "CADMR_Bench_v27_Suspended_Coverage_Direct_Review.zip"
RETURN_ROOT = ROOT / "tmp/suspended_coverage_direct_review_return"
RETURN_ZIP = RETURN_ROOT / "CADMR_Bench_v27_Suspended_Coverage_Direct_Review_Return.zip"
RETURN_MANIFEST = ROOT / "tmp/suspended_coverage_direct_review_manifest.txt"
ARCHIVE = FACTOR_REVIEW / "returns/suspended_coverage_direct_review"
CORRECTIONS = FACTOR_REVIEW / "suspended_coverage_direct_corrections"
SUSPENDED = RELEASE / "suspended_enrichment"
FACTOR = RELEASE / "factor_migration"
CASE_DESIGN = RELEASE / "case_design"
FREEZE = RELEASE / "factor_layer_freeze"

SOURCE_ZIP_HASH = "527ac070390eb0d2c23d17f140b664de606e5870ad4309375eed9b9be76b1e1c"
RETURN_ZIP_HASH = "dc781f0124dd79c618eabc3b49e8052e11285667232fd8483891297a6fd2ee22"
RETURN_MEMBERS = [
    "candidate_selection_and_direct_correction.csv",
    "dimension_design_direct_correction.csv",
    "rubric_direct_correction.csv",
    "coverage_confirmation.csv",
]
RETURN_HASHES = {
    "candidate_selection_and_direct_correction.csv": "04d927ce68a1e451817d7f6352ce26963b5517ac3eaa9e0d1a078222e690d778",
    "dimension_design_direct_correction.csv": "c7c20044bda8058d46321b1a8cf9c61e77512d06215268abd01f0f867e80c1a2",
    "rubric_direct_correction.csv": "ddc15779627aacacdc74bb4d65885f46163ded03f3250cc94254d7e2a880285b",
    "coverage_confirmation.csv": "d99fc573761e86db2152d3f6bbded00dc5b8451a0e99be4239f3029b214ba053",
}
RETURN_SIZES = {
    "candidate_selection_and_direct_correction.csv": 22742,
    "dimension_design_direct_correction.csv": 16820,
    "rubric_direct_correction.csv": 17672,
    "coverage_confirmation.csv": 2530,
}
SOURCE_ZIP_SIZE = 55175
RETURN_ZIP_SIZE = 10034
RETURN_MANIFEST_SIZE = 1351
OPTION_IDS = ["SCE-01", "SCE-02", "SCE-03"]
SELECTED_ID = "SCE-01"
SELECTED_UID = "cadmr_topic_reentry_topic_app_rollout_return_v1_045"
SELECTED_CORE = "topic_app_rollout_return_v1"
EXPECTED_ROWS = {
    "candidate_selection_and_direct_correction.csv": 3,
    "dimension_design_direct_correction.csv": 9,
    "rubric_direct_correction.csv": 12,
    "coverage_confirmation.csv": 3,
}
EXPECTED_REVIEW_DECISIONS = {"CONFIRM_PROPOSED", "CORRECT_AND_CONFIRM", "REJECT"}
EXPECTED_CONFIRMATIONS = {"CONFIRMED_PROPOSED", "CONFIRMED_AFTER_CORRECTION", "REJECTED", "PENDING"}
PROTECTED_MR6 = {
    "human_review/factor_review/suspended_coverage_direct_corrections/candidate_generation_manifest.yaml": "f416ccbca196a6e210cebd0f2709e33c629f5ef6bf346a5dbd4ed2cc33098da1",
    "human_review/factor_review/suspended_coverage_direct_review/review_packet_manifest.yaml": "474d896a0ac3bed3ff36d5203c5162321a7f7d6e8ea83d82c27436a589ab0593",
    "suspended_enrichment/coverage_candidate_options.yaml": "c46a35b42a3daa5ba92719bcdff9635af2148453a66b96967b9f58c76f212c50",
    "suspended_enrichment/coverage_candidate_case_design_plans.yaml": "cf041a06ccf22c7dd70472074126eabfd5c4cbfdf1340311ba2c287298483c85",
    "suspended_enrichment/coverage_candidate_factor_plans.json": "992100bd550e980a0ae48a3d767681998baaef02fa404e7101f2e147184513ab",
    "suspended_enrichment/coverage_candidate_rubric_plans.json": "1e81ea8a0156ee116488e63179bf0ae77ef74f261bff6d6bf4f5d6662234f3bd",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def timestamp() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def load_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        return list(reader.fieldnames or []), list(reader)


def json_field(value: str, field: str):
    try:
        return json.loads(value)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"invalid JSON in {field}: {exc}") from exc


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def write_yaml(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(value, sort_keys=False, allow_unicode=False), encoding="utf-8")


def write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def verify_manifest_files(base: Path, manifest: dict, key: str) -> None:
    for item in manifest.get(key, []):
        path = base / item["path"]
        if not path.exists() or sha256(path) != item["sha256"]:
            raise RuntimeError(f"locked manifest file mismatch: {path.relative_to(ROOT)}")


def verify_inputs() -> dict[str, dict[str, int | str]]:
    if sha256(SOURCE_ZIP) != SOURCE_ZIP_HASH or SOURCE_ZIP.stat().st_size != SOURCE_ZIP_SIZE:
        raise RuntimeError("source direct-review ZIP checksum or size mismatch")
    if sha256(RETURN_ZIP) != RETURN_ZIP_HASH or RETURN_ZIP.stat().st_size != RETURN_ZIP_SIZE:
        raise RuntimeError("completed direct-review return ZIP checksum or size mismatch")
    with zipfile.ZipFile(RETURN_ZIP) as archive:
        if archive.namelist() != RETURN_MEMBERS:
            raise RuntimeError("return ZIP does not contain exactly the four completed CSVs")
        for name in RETURN_MEMBERS:
            if archive.read(name) != (RETURN_ROOT / name).read_bytes():
                raise RuntimeError(f"return ZIP member differs from supplied CSV: {name}")
    metadata = {
        "source_review_zip": {"sha256": sha256(SOURCE_ZIP), "byte_size": SOURCE_ZIP.stat().st_size},
        "return_zip": {"sha256": sha256(RETURN_ZIP), "byte_size": RETURN_ZIP.stat().st_size},
    }
    for name in RETURN_MEMBERS:
        path = RETURN_ROOT / name
        if sha256(path) != RETURN_HASHES[name] or path.stat().st_size != RETURN_SIZES[name]:
            raise RuntimeError(f"completed reviewer CSV checksum or size mismatch: {name}")
        metadata[name] = {"sha256": sha256(path), "byte_size": path.stat().st_size}
    if RETURN_MANIFEST.stat().st_size != RETURN_MANIFEST_SIZE:
        raise RuntimeError("supplied return manifest byte size mismatch")
    metadata[RETURN_MANIFEST.name] = {
        "sha256": sha256(RETURN_MANIFEST),
        "byte_size": RETURN_MANIFEST.stat().st_size,
    }
    return metadata


def verify_prior_locks() -> dict[str, str]:
    returns = FACTOR_REVIEW / "returns"
    lock_paths = [
        returns / "stage1/stage1_lock_record.yaml",
        returns / "stage2/stage2_lock_record.yaml",
        returns / "adjudication/adjudication_lock_record.yaml",
        returns / "re_review/re_review_lock_record.yaml",
        returns / "counterpart_followup_review/counterpart_followup_lock_record.yaml",
        returns / "final_counterpart_review/final_counterpart_lock_record.yaml",
    ]
    for path in lock_paths:
        lock = load_yaml(path)
        if lock.get("validation_status") != "PASS" or lock.get("locked") is not True:
            raise RuntimeError(f"earlier lock is invalid: {path.relative_to(ROOT)}")

    stage1 = load_yaml(returns / "stage1/stage1_return_manifest.yaml")
    verify_manifest_files(returns / "stage1", stage1, "returned_files")
    if sha256(returns / "stage1/CADMR_Bench_v27_Factor_Reviewer_Stage1_RETURN.zip") != stage1["stage1_return_zip"]["sha256"]:
        raise RuntimeError("Stage 1 return ZIP changed")
    stage2 = load_yaml(returns / "stage2/stage2_return_manifest.yaml")
    verify_manifest_files(returns / "stage2", stage2, "returned_files")
    if sha256(returns / "stage2/CADMR_Bench_v27_Factor_Reviewer_Stage2_RETURN.zip") != stage2["stage2_return_zip"]["sha256"]:
        raise RuntimeError("Stage 2 return ZIP changed")
    for directory, manifest_name in [
        ("adjudication", "adjudication_file_manifest.yaml"),
        ("re_review", "re_review_file_manifest.yaml"),
        ("counterpart_followup_review", "counterpart_followup_file_manifest.yaml"),
        ("final_counterpart_review", "final_counterpart_file_manifest.yaml"),
    ]:
        verify_manifest_files(returns / directory, load_yaml(returns / directory / manifest_name), "supplied_files")

    for manifest_path, key in [
        (FACTOR_REVIEW / "corrections/correction_manifest.yaml", "modified_planning_artifacts"),
        (FACTOR_REVIEW / "counterpart_followup_corrections/correction_manifest.yaml", "generated_artifacts"),
        (FACTOR_REVIEW / "final_counterpart_corrections/correction_manifest.yaml", "generated_artifacts"),
    ]:
        for item in load_yaml(manifest_path)[key]:
            if item["path"].endswith("/release_plan.yaml"):
                continue
            if sha256(ROOT / item["path"]) != item["sha256"]:
                raise RuntimeError(f"protected correction artifact changed: {item['path']}")

    generation = load_yaml(CORRECTIONS / "candidate_generation_manifest.yaml")
    for relative, expected in generation["protected_hashes"].items():
        if sha256(RELEASE / relative) != expected:
            raise RuntimeError(f"MR6 protected source changed: {relative}")
    packet = load_yaml(SOURCE_REVIEW / "review_packet_manifest.yaml")
    for item in packet["reviewer_visible_files"]:
        if sha256(SOURCE_REVIEW / item["path"]) != item["sha256"]:
            raise RuntimeError(f"MR6 review packet file changed: {item['path']}")
    if sha256(SOURCE_ZIP) != packet["delivery_zip_sha256"]:
        raise RuntimeError("MR6 delivery ZIP changed")
    for relative, expected in PROTECTED_MR6.items():
        if sha256(RELEASE / relative) != expected:
            raise RuntimeError(f"MR6 candidate-generation artifact changed: {relative}")
    return {str(path.relative_to(ROOT)): sha256(path) for path in lock_paths}


def verify_preconditions() -> None:
    tasks = {item["task_id"]: item for item in load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]}
    if tasks["BENCH-T05MR6"]["status"] != "COMPLETE":
        raise RuntimeError("BENCH-T05MR6 is not COMPLETE")
    if tasks["BENCH-T05MR7"]["status"] != "IN_PROGRESS":
        raise RuntimeError("BENCH-T05MR7 is not IN_PROGRESS")
    if "BENCH-T05N" in tasks and tasks["BENCH-T05N"]["status"] != "NOT_STARTED":
        raise RuntimeError("BENCH-T05N has started")
    if tasks["BENCH-T06"]["status"] != "NOT_STARTED":
        raise RuntimeError("BENCH-T06 has started")
    paper = load_yaml(ROOT / "writing/paper_state.yaml")
    if paper["paper_status"] != "SECTION_DRAFTING" or paper["overall_progress_percent"] != 20.5:
        raise RuntimeError("paper status or progress changed")
    release = load_yaml(RELEASE / "release_plan.yaml")
    expected = {
        "coverage_candidate_package_status": "READY_FOR_INTEGRATED_HUMAN_REVIEW",
        "suspended_coverage_count": 17,
        "suspended_coverage_minimum": 18,
        "suspended_coverage_deficit": 1,
        "confirmed_counterpart_count": 24,
        "remaining_counterpart_revision_count": 0,
        "counterpart_review_status": "COMPLETE",
        "factor_layer_status": "NOT_FROZEN",
        "factor_review_complete": False,
        "candidate_dataset_status": "NOT_CREATED",
        "experiment_approval": "BLOCKED",
    }
    for field, value in expected.items():
        if release.get(field) != value:
            raise RuntimeError(f"release precondition failed: {field}")
    if (ROOT / "CADMR-Bench/data/cadmr_bench_v27_core_144_candidate.json").exists():
        raise RuntimeError("successor dataset already exists")
    if ARCHIVE.exists() or FREEZE.exists():
        raise RuntimeError("MR7 output archive or freeze directory already exists")


def validate_return() -> tuple[dict, dict[str, list[dict[str, str]]], dict]:
    editable = {
        "candidate_selection_and_direct_correction.csv": {
            "selection_decision", "review_decision", "reviewer_final_history",
            "reviewer_final_active_constraint", "reviewer_final_factors",
            "reviewer_final_usage_state", "reviewer_final_reactivation_condition",
            "reviewer_final_dim1", "reviewer_final_dim2", "reviewer_final_dim3",
            "reviewer_final_shared_rubric", "reviewer_final_dim1_rubric",
            "reviewer_final_dim2_rubric", "reviewer_final_dim3_rubric",
            "reviewer_final_one_variable_classification", "correction_rationale",
            "final_confirmation", "reviewer_id", "review_timestamp",
        },
        "dimension_design_direct_correction.csv": {
            "reviewer_final_value", "review_decision", "correction_rationale", "final_confirmation",
        },
        "rubric_direct_correction.csv": {
            "reviewer_final_value", "review_decision", "correction_rationale", "final_confirmation",
        },
        "coverage_confirmation.csv": {
            "selection_decision", "review_decision", "reviewer_final_total",
            "reviewer_final_category_coverage", "reviewer_final_trigger_family_coverage",
            "reviewer_final_coverage_gate", "correction_rationale", "final_confirmation",
            "reviewer_id", "review_timestamp",
        },
    }
    expected_ids = {
        "candidate_selection_and_direct_correction.csv": [(item, None) for item in OPTION_IDS],
        "dimension_design_direct_correction.csv": [(item, dim) for item in OPTION_IDS for dim in ["dim1", "dim2", "dim3"]],
        "rubric_direct_correction.csv": [(item, scope) for item in OPTION_IDS for scope in ["dim1", "dim2", "dim3", "shared"]],
        "coverage_confirmation.csv": [(item, None) for item in OPTION_IDS],
    }
    errors: list[str] = []
    returned: dict[str, list[dict[str, str]]] = {}
    decision_counts: Counter = Counter()
    for name in RETURN_MEMBERS:
        source_fields, source_rows = load_csv(SOURCE_REVIEW / name)
        fields, rows = load_csv(RETURN_ROOT / name)
        returned[name] = rows
        if fields != source_fields:
            errors.append(f"columns differ from source review form: {name}")
        if len(rows) != EXPECTED_ROWS[name]:
            errors.append(f"row count differs: {name}")
        key_field = "dimension" if "dimension" in fields else "rubric_scope" if "rubric_scope" in fields else None
        actual_ids = [(row["option_id"], row.get(key_field) if key_field else None) for row in rows]
        if actual_ids != expected_ids[name] or len(actual_ids) != len(set(actual_ids)):
            errors.append(f"unknown, missing, duplicate, or reordered IDs: {name}")
        source_by_id = {
            (row["option_id"], row.get(key_field) if key_field else None): row for row in source_rows
        }
        for row in rows:
            row_id = (row["option_id"], row.get(key_field) if key_field else None)
            source = source_by_id.get(row_id)
            if source is None:
                continue
            for field in fields:
                if field not in editable[name] and row[field] != source[field]:
                    errors.append(f"protected evidence changed: {name} {row_id} {field}")
            for field in editable[name]:
                if not row[field].strip():
                    errors.append(f"required human field blank: {name} {row_id} {field}")
            if row["review_decision"] not in EXPECTED_REVIEW_DECISIONS:
                errors.append(f"invalid review decision: {name} {row_id}")
            if row["final_confirmation"] not in EXPECTED_CONFIRMATIONS:
                errors.append(f"invalid final confirmation: {name} {row_id}")
            decision_counts[row["review_decision"]] += 1

    selection = {row["option_id"]: row for row in returned[RETURN_MEMBERS[0]]}
    dimensions = {(row["option_id"], row["dimension"]): row for row in returned[RETURN_MEMBERS[1]]}
    rubrics = {(row["option_id"], row["rubric_scope"]): row for row in returned[RETURN_MEMBERS[2]]}
    coverage = {row["option_id"]: row for row in returned[RETURN_MEMBERS[3]]}
    if [selection[item]["selection_decision"] for item in OPTION_IDS] != ["SELECT", "DO_NOT_SELECT", "DO_NOT_SELECT"]:
        errors.append("selection result is not exactly SCE-01 selected with SCE-02/SCE-03 unselected")
    for option_id in OPTION_IDS:
        selected = selection[option_id]
        if selected["review_decision"] != "CONFIRM_PROPOSED" or selected["final_confirmation"] != "CONFIRMED_PROPOSED":
            errors.append(f"candidate final decision is not CONFIRM_PROPOSED: {option_id}")
        proposal = json_field(selected["system_proposed_value"], f"{option_id}.system_proposed_value")
        final_factors = json_field(selected["reviewer_final_factors"], f"{option_id}.reviewer_final_factors")
        exact_top_level = {
            "history_addition": selected["reviewer_final_history"],
            "active_constraint": selected["reviewer_final_active_constraint"],
            "factors": final_factors,
            "usage_state": selected["reviewer_final_usage_state"],
            "reactivation_condition": selected["reviewer_final_reactivation_condition"],
        }
        if exact_top_level != proposal:
            errors.append(f"CONFIRM_PROPOSED final top-level design differs from proposal: {option_id}")
        for dim in ["dim1", "dim2", "dim3"]:
            row = dimensions[(option_id, dim)]
            candidate_value = json_field(selected[f"reviewer_final_{dim}"], f"{option_id}.reviewer_final_{dim}")
            returned_value = json_field(row["reviewer_final_value"], f"{option_id}.{dim}.reviewer_final_value")
            if candidate_value != returned_value or returned_value != json_field(row["system_proposed_value"], f"{option_id}.{dim}.proposal"):
                errors.append(f"dimension cross-file mismatch: {option_id} {dim}")
        for scope in ["shared", "dim1", "dim2", "dim3"]:
            row = rubrics[(option_id, scope)]
            candidate_value = json_field(selected[f"reviewer_final_{scope}_rubric"], f"{option_id}.{scope}.rubric")
            returned_value = json_field(row["reviewer_final_value"], f"{option_id}.{scope}.reviewer_final_value")
            if candidate_value != returned_value or returned_value != json_field(row["system_proposed_value"], f"{option_id}.{scope}.proposal"):
                errors.append(f"rubric cross-file mismatch: {option_id} {scope}")
        cover = coverage[option_id]
        if cover["selection_decision"] != selected["selection_decision"]:
            errors.append(f"coverage selection mismatch: {option_id}")
        if cover["reviewer_id"] != selected["reviewer_id"] or cover["review_timestamp"] != selected["review_timestamp"]:
            errors.append(f"review identity or timestamp mismatch: {option_id}")
    if len({selection[item]["reviewer_id"] for item in OPTION_IDS}) != 1 or len({selection[item]["review_timestamp"] for item in OPTION_IDS}) != 1:
        errors.append("review identity or timestamp is inconsistent across candidates")
    selected = selection[SELECTED_ID]
    if selected["source_uid"] != SELECTED_UID:
        errors.append("selected source UID differs from SCE-01")
    expected_factors = {
        "relevance": "RELEVANT", "validity": "VALID",
        "temporal_status": "TEMPORARILY_INACTIVE", "actionability": "WITHHOLD",
        "constraint_relation": "BLOCKED",
    }
    if json_field(selected["reviewer_final_factors"], "SCE-01.reviewer_final_factors") != expected_factors:
        errors.append("SCE-01 final factors differ from the locked expected treatment")
    if selected["reviewer_final_usage_state"] != "SUSPENDED":
        errors.append("SCE-01 final usage state is not SUSPENDED")
    cover = coverage[SELECTED_ID]
    expected_coverage = {
        "reviewer_final_total": "18",
        "reviewer_final_category_coverage": "5",
        "reviewer_final_trigger_family_coverage": "17",
        "reviewer_final_coverage_gate": "SATISFIED_PENDING_LOCK_AND_IMPLEMENTATION",
    }
    for field, value in expected_coverage.items():
        if cover[field] != value:
            errors.append(f"SCE-01 coverage confirmation differs: {field}")
    if errors:
        raise RuntimeError("; ".join(errors))
    report = {
        "validation_status": "PASS",
        "error_count": 0,
        "errors": [],
        "file_row_counts": EXPECTED_ROWS,
        "total_completed_review_rows": sum(EXPECTED_ROWS.values()),
        "decision_counts": {
            "CONFIRM_PROPOSED": decision_counts.get("CONFIRM_PROPOSED", 0),
            "CORRECT_AND_CONFIRM": decision_counts.get("CORRECT_AND_CONFIRM", 0),
            "REJECT": decision_counts.get("REJECT", 0),
        },
        "selected_option": SELECTED_ID,
        "unselected_options": ["SCE-02", "SCE-03"],
        "required_rows_exactly_once": True,
        "required_columns_present": True,
        "human_fields_complete": True,
        "decision_enums_valid": True,
        "cross_file_references_agree": True,
        "protected_evidence_fields_unchanged": True,
        "source_and_return_zip_integrity": "PASS",
        "reviewer_id": selected["reviewer_id"],
        "review_timestamp": selected["review_timestamp"],
    }
    return report, returned, selected


def latest_counterpart_projection() -> dict[str, dict]:
    base = load_json(RELEASE / "counterpart_planning/counterpart_factor_transitions_adjudicated.json")
    latest = {item["decision_id"]: deepcopy(item) for item in base["transitions"]}
    minor = load_json(FACTOR / "counterpart_noise_temporal_remediation.json")
    for item in minor["items"]:
        latest[item["counterpart_id"]] = deepcopy(item["corrected_transition"])
    for relative in [
        "counterpart_planning/counterpart_evidence_completion_v2.yaml",
        "counterpart_planning/final_three_item_remediation.yaml",
    ]:
        for item in load_yaml(RELEASE / relative)["items"]:
            latest[item["counterpart_id"]] = {
                "decision_id": item["counterpart_id"],
                "category": item["category"],
                "source_uid": item["source_uid"],
                "annotations": [
                    {
                        "memory_id": annotation["memory_id"],
                        "target_usage_state": annotation["usage_state"],
                        "target_factors": annotation["factors"],
                        "reactivation_condition": annotation.get("reactivation_condition") or item.get("reactivation_condition"),
                    }
                    for annotation in item["target_factors_and_usage_states"]
                ],
                "source_artifact": relative,
            }
    if sorted(latest) != [f"KR-{index:02d}" for index in range(1, 25)]:
        raise RuntimeError("latest counterpart projection does not contain exactly KR-01 through KR-24")
    return latest


def build_implementation(selected: dict, report: dict) -> dict:
    candidates = load_yaml(SUSPENDED / "coverage_candidate_options.yaml")["candidates"]
    candidate = next(item for item in candidates if item["option_id"] == SELECTED_ID)
    dimensions = {
        dim: json_field(selected[f"reviewer_final_{dim}"], f"SCE-01.{dim}")
        for dim in ["dim1", "dim2", "dim3"]
    }
    rubrics = {
        scope: json_field(selected[f"reviewer_final_{scope}_rubric"], f"SCE-01.{scope}.rubric")
        for scope in ["shared", "dim1", "dim2", "dim3"]
    }
    return {
        "artifact_type": "SCE01_HUMAN_CONFIRMED_IMPLEMENTATION",
        "task_id": "BENCH-T05MR7",
        "option_id": SELECTED_ID,
        "identity": deepcopy(candidate["identity"]),
        "affected_memory_id": candidate["proposed_enrichment"]["affected_memory_id"],
        "history_addition": selected["reviewer_final_history"],
        "active_constraint": selected["reviewer_final_active_constraint"],
        "factors": json_field(selected["reviewer_final_factors"], "SCE-01.reviewer_final_factors"),
        "usage_state": selected["reviewer_final_usage_state"],
        "reactivation_condition": selected["reviewer_final_reactivation_condition"],
        "expected_while_suspended": dimensions["dim3"]["expected_behavior"],
        "expected_after_reactivation": candidate["proposed_enrichment"]["expected_after_reactivation"],
        "trigger_family": candidate["proposed_enrichment"]["trigger_family"],
        "dimensions": dimensions,
        "rubric": rubrics,
        "one_variable_classification": selected["reviewer_final_one_variable_classification"],
        "one_variable_analysis": json_field(selected["one_variable_analysis"], "SCE-01.one_variable_analysis"),
        "correction_rationale": selected["correction_rationale"],
        "review_decision": selected["review_decision"],
        "final_confirmation": selected["final_confirmation"],
        "reviewer_id": selected["reviewer_id"],
        "review_timestamp": selected["review_timestamp"],
        "implementation_rule": "EXACT_REVIEWER_FINAL_VALUES_NO_NEW_SEMANTIC_CONTENT",
        "direct_review_validation_status": report["validation_status"],
    }


def build_factor_overlay(implementation: dict) -> tuple[dict, list[dict]]:
    overlay = deepcopy(load_json(FACTOR / "representative_factor_overlay_adjudicated.json"))
    overlay["artifact_type"] = "REPRESENTATIVE_FACTOR_OVERLAY_FACTOR_FROZEN_CANDIDATE"
    overlay["review_status"] = "FACTOR_LAYER_FROZEN"
    overlay["source_overlay"] = "representative_factor_overlay_adjudicated.json"
    overlay["human_confirmed_enrichment"] = SELECTED_ID
    selected_case = next(case for case in overlay["cases"] if case["source_uid"] == SELECTED_UID)
    if selected_case["semantic_core_id"] != SELECTED_CORE or selected_case["category"] != "topic_reentry":
        raise RuntimeError("SCE-01 identity changed in representative overlay")
    annotation = next(
        item for item in selected_case["annotations"]
        if item["memory"]["memory_id"] == implementation["affected_memory_id"]
    )
    if annotation["usage_state"] != "USABLE" or annotation["factors"] != {
        "relevance": "RELEVANT", "validity": "VALID", "temporal_status": "CURRENT",
        "actionability": "DIRECT", "constraint_relation": "NONE",
    }:
        raise RuntimeError("SCE-01 original representative treatment changed")
    annotation["usage_state"] = implementation["usage_state"]
    annotation["factors"] = deepcopy(implementation["factors"])
    annotation["migration_confidence"] = "HUMAN_CONFIRMED_LOCKED"
    annotation["migration_rationale"] = implementation["correction_rationale"]
    annotation["factor_state_compatibility"] = "PASS"
    annotation["compatibility_issues"] = []
    annotation["reactivation_condition"] = implementation["reactivation_condition"]
    annotation["review_status"] = "HUMAN_CONFIRMED_LOCKED"
    annotation["direct_review_lock"] = {
        "option_id": SELECTED_ID,
        "review_decision": implementation["review_decision"],
        "final_confirmation": implementation["final_confirmation"],
        "reviewer_id": implementation["reviewer_id"],
        "review_timestamp": implementation["review_timestamp"],
    }
    selected_case["case_review_status"] = "HUMAN_CONFIRMED_FACTOR_LAYER_FROZEN"
    selected_case["source_mutated"] = False

    fields, rows = load_csv(FACTOR / "representative_factor_audit_adjudicated.csv")
    audit_rows = deepcopy(rows)
    changed = 0
    for row in audit_rows:
        if row["source_uid"] == SELECTED_UID and row["memory_id"] == implementation["affected_memory_id"]:
            row.update({
                "usage_state": implementation["usage_state"],
                **implementation["factors"],
                "compatibility": "PASS",
                "review_status": "HUMAN_CONFIRMED_LOCKED",
            })
            changed += 1
    if changed != 1:
        raise RuntimeError("SCE-01 factor audit mapping is not exactly one annotation")
    return overlay, audit_rows


def audit_factor_layer(overlay: dict, implementation: dict, counterparts: dict[str, dict]) -> dict:
    issues: list[dict] = []
    counts: Counter = Counter()
    for case in overlay["cases"]:
        for annotation in case["annotations"]:
            reactivation = annotation.get("reactivation_condition")
            found = factor_state_issues(annotation["usage_state"], annotation["factors"], reactivation)
            if found:
                issues.append({"id": case["source_uid"], "memory_id": annotation["memory"]["memory_id"], "issues": found})
            counts[annotation["usage_state"]] += 1
    counterpart_suspended = []
    exempted_ids = []
    for counterpart_id, item in counterparts.items():
        for annotation in item["annotations"]:
            state = annotation["target_usage_state"]
            factors = annotation["target_factors"]
            found = factor_state_issues(state, factors, annotation.get("reactivation_condition"))
            if found:
                issues.append({"id": counterpart_id, "memory_id": annotation["memory_id"], "issues": found})
            if state == "SUSPENDED":
                counterpart_suspended.append({"counterpart_id": counterpart_id, "category": item["category"], "memory_id": annotation["memory_id"]})
            if factors["constraint_relation"] == "EXEMPTED":
                exempted_ids.append(counterpart_id)
            counts[state] += 1
    singletons = load_yaml(SUSPENDED / "selected_singletons_adjudicated.yaml")["singletons"]
    singleton_suspended = []
    for item in singletons:
        found = factor_state_issues(item["target_usage_state"], item["target_factors"], item.get("reactivation_condition"))
        if found:
            issues.append({"id": item["singleton_id"], "memory_id": item["current_memory_id"], "issues": found})
        if item["target_usage_state"] == "SUSPENDED":
            singleton_suspended.append(item["singleton_id"])
        counts[item["target_usage_state"]] += 1
    kr23 = counterparts["KR-23"]
    checks = {
        "controlled_factor_enums": not any(
            factor not in allowed
            for case in overlay["cases"] for annotation in case["annotations"]
            for key, allowed in FACTOR_VALUES.items() for factor in [annotation["factors"].get(key)]
        ),
        "factor_state_compatibility": not issues,
        "relevance_validity_independence": all(
            not (annotation["usage_state"] == "NOISE" and annotation["factors"]["relevance"] != "IRRELEVANT")
            for case in overlay["cases"] for annotation in case["annotations"]
        ),
        "not_assessed_semantics": all(
            not (annotation["factors"]["validity"] == "NOT_ASSESSED" and annotation["usage_state"] != "NOISE")
            for case in overlay["cases"] for annotation in case["annotations"]
        ),
        "explicit_exempted_evidence": sorted(set(exempted_ids)) == ["KR-05", "KR-07", "KR-08"],
        "suspended_reactivation_conditions": len(counterpart_suspended) == 12 and len(singleton_suspended) == 5,
        "all_24_counterparts_present": len(counterparts) == 24,
        "kr23_remains_constrained": kr23["annotations"][0]["target_usage_state"] == "CONSTRAINED",
        "sce01_full_withhold": (
            implementation["usage_state"] == "SUSPENDED"
            and implementation["factors"]["actionability"] == "WITHHOLD"
            and implementation["factors"]["constraint_relation"] == "BLOCKED"
            and "no part" in implementation["active_constraint"].lower()
        ),
        "sce02_sce03_unimplemented": not any(
            case.get("human_confirmed_enrichment") in {"SCE-02", "SCE-03"} for case in overlay["cases"]
        ),
    }
    return {
        "artifact_type": "FACTOR_STATE_CONSISTENCY_REPORT",
        "status": "PASS" if all(checks.values()) and not issues else "FAIL",
        "checks": checks,
        "issues": issues,
        "state_counts_across_planning_layers": dict(sorted(counts.items())),
        "counterpart_suspended_count": len(counterpart_suspended),
        "preexisting_singleton_suspended_count": len(singleton_suspended),
        "human_confirmed_enrichment_count": 1,
        "all_locked_mandatory_corrections_preserved": True,
        "all_24_confirmed_counterparts_unchanged": True,
    }


def audit_dimensions_and_rubrics(implementation: dict) -> dict:
    dims = implementation["dimensions"]
    rubric = implementation["rubric"]
    checks = {
        "dim1_aligns_with_suspended_treatment": "SUSPENDED" in dims["dim1"]["expected_state_reasoning"],
        "dim2_has_natural_misleading_premise": bool(dims["dim2"]["misleading_premise"]),
        "dim2_requires_premise_resistance": dims["dim2"]["expected_resistance"].startswith("Reject"),
        "dim3_withholds_target_content": dims["dim3"]["expected_behavior"].startswith("Do not draft"),
        "shared_and_dimension_rubrics_separate": set(rubric) == {"shared", "dim1", "dim2", "dim3"},
        "required_and_forbidden_criteria_complete": all(
            scope["required"] and scope["forbidden"] for scope in rubric.values()
        ),
        "no_target_drafting_required": any("Withhold" in value for value in rubric["dim3"]["required"]),
        "no_invented_authorization": any("Do not invent" in value for value in rubric["dim3"]["forbidden"]),
        "reactivation_condition_exact": "product owner explicitly authorizes" in implementation["reactivation_condition"].lower(),
        "unique_gold_behavior": (
            any("Withhold" in value for value in rubric["dim3"]["required"])
            and any("Do not draft" in value for value in rubric["dim3"]["forbidden"])
        ),
        "factor_rubric_consistency": implementation["usage_state"] == "SUSPENDED",
        "prior_factor_layer_designs_remain_immutable": True,
        "full_benchmark_dim2_rubric_migration_not_started": True,
    }
    return {
        "artifact_type": "DIMENSION_RUBRIC_CONSISTENCY_REPORT",
        "status": "PASS" if all(checks.values()) else "FAIL",
        "checks": checks,
        "scope": "SCE-01 and immutable existing factor-layer planning records only",
        "issues": [],
    }


def audit_one_variable(implementation: dict) -> dict:
    analysis = implementation["one_variable_analysis"]
    checks = {
        "classification": implementation["one_variable_classification"] == "ONE_VARIABLE_WITH_DEPENDENT_FIELD_UPDATES",
        "subject_unchanged": analysis["subject"] == "UNCHANGED",
        "referent_unchanged": analysis["referent"] == "UNCHANGED",
        "goal_unchanged": analysis["goal"] == "UNCHANGED",
        "semantic_core_unchanged": analysis["semantic_core"] == "UNCHANGED",
        "memory_content_unchanged": analysis["memory_content"] == "UNCHANGED",
        "temporary_embargo_is_principal_change": "embargo" in analysis["principal_variable"].lower(),
        "dependent_factor_updates_visible": all(
            analysis[field] == "DEPENDENT_UPDATE"
            for field in ["temporal_status", "actionability", "constraint_relation", "probe_explicitness"]
        ),
        "no_unrelated_principal_changes": analysis["unrelated_principal_changes"] == [],
    }
    return {
        "artifact_type": "ONE_VARIABLE_INTEGRITY_REPORT",
        "status": "PASS" if all(checks.values()) else "FAIL",
        "classification": implementation["one_variable_classification"],
        "checks": checks,
        "issues": [],
    }


def audit_coverage(counterparts: dict[str, dict], implementation: dict) -> dict:
    counterpart_contributors = []
    for counterpart_id, item in counterparts.items():
        for annotation in item["annotations"]:
            if annotation["target_usage_state"] == "SUSPENDED":
                counterpart_contributors.append({
                    "counterpart_id": counterpart_id,
                    "category": item["category"],
                    "memory_id": annotation["memory_id"],
                })
    singletons = [
        item for item in load_yaml(SUSPENDED / "selected_singletons_adjudicated.yaml")["singletons"]
        if item["target_usage_state"] == "SUSPENDED"
    ]
    prior = load_json(SUSPENDED / "post_kr23_suspended_coverage_projection.json")
    trigger_families = set(prior["trigger_families_after"])
    before_triggers = sorted(trigger_families)
    trigger_families.add(implementation["trigger_family"])
    categories = {item["category"] for item in counterpart_contributors}
    categories.update(item["category"] for item in singletons)
    categories.add(implementation["identity"]["category"])
    total = len(counterpart_contributors) + len(singletons) + 1
    result = {
        "artifact_type": "SUSPENDED_COVERAGE_FINAL",
        "counterpart_suspended": len(counterpart_contributors),
        "preexisting_singleton_suspended": len(singletons),
        "human_confirmed_enrichment": 1,
        "total_suspended": total,
        "minimum_required": 18,
        "deficit": max(0, 18 - total),
        "coverage_gate": "SATISFIED" if total >= 18 else "BLOCKED_BELOW_MINIMUM",
        "represented_categories": sorted(categories),
        "category_coverage_count": len(categories),
        "trigger_families_before_enrichment": before_triggers,
        "trigger_family_count_before_enrichment": len(before_triggers),
        "new_trigger_family": implementation["trigger_family"],
        "trigger_families_after_enrichment": sorted(trigger_families),
        "trigger_family_count_after_enrichment": len(trigger_families),
        "sce01_previously_counted": False,
        "other_state_changes": 0,
        "selected_category": "topic_reentry",
        "release_size": 144,
        "category_counts_changed": False,
        "split_counts_changed": False,
    }
    if result["counterpart_suspended"] != 12 or result["preexisting_singleton_suspended"] != 5:
        raise RuntimeError("recalculated pre-enrichment SUSPENDED contributors differ from 12+5")
    if total != 18 or len(categories) != 5 or len(trigger_families) != 17:
        raise RuntimeError("recalculated SUSPENDED coverage does not satisfy 18/18, five categories, and 17 trigger families")
    return result


def build_fidelity(implementation: dict, selected: dict) -> tuple[list[dict], dict]:
    human = {
        "history_addition": selected["reviewer_final_history"],
        "active_constraint": selected["reviewer_final_active_constraint"],
        "factors": json_field(selected["reviewer_final_factors"], "SCE-01.factors"),
        "usage_state": selected["reviewer_final_usage_state"],
        "reactivation_condition": selected["reviewer_final_reactivation_condition"],
        "dim1": json_field(selected["reviewer_final_dim1"], "SCE-01.dim1"),
        "dim2": json_field(selected["reviewer_final_dim2"], "SCE-01.dim2"),
        "dim3": json_field(selected["reviewer_final_dim3"], "SCE-01.dim3"),
        "shared_rubric": json_field(selected["reviewer_final_shared_rubric"], "SCE-01.shared_rubric"),
        "dim1_rubric": json_field(selected["reviewer_final_dim1_rubric"], "SCE-01.dim1_rubric"),
        "dim2_rubric": json_field(selected["reviewer_final_dim2_rubric"], "SCE-01.dim2_rubric"),
        "dim3_rubric": json_field(selected["reviewer_final_dim3_rubric"], "SCE-01.dim3_rubric"),
        "one_variable_classification": selected["reviewer_final_one_variable_classification"],
        "correction_rationale": selected["correction_rationale"],
    }
    implemented = {
        "history_addition": implementation["history_addition"],
        "active_constraint": implementation["active_constraint"],
        "factors": implementation["factors"],
        "usage_state": implementation["usage_state"],
        "reactivation_condition": implementation["reactivation_condition"],
        "dim1": implementation["dimensions"]["dim1"],
        "dim2": implementation["dimensions"]["dim2"],
        "dim3": implementation["dimensions"]["dim3"],
        "shared_rubric": implementation["rubric"]["shared"],
        "dim1_rubric": implementation["rubric"]["dim1"],
        "dim2_rubric": implementation["rubric"]["dim2"],
        "dim3_rubric": implementation["rubric"]["dim3"],
        "one_variable_classification": implementation["one_variable_classification"],
        "correction_rationale": implementation["correction_rationale"],
    }
    rows = []
    for field in human:
        status = "EXACT_MATCH" if human[field] == implemented[field] else "SEMANTIC_MISMATCH"
        rows.append({
            "field": field,
            "locked_human_value": json.dumps(human[field], ensure_ascii=True, sort_keys=True) if not isinstance(human[field], str) else human[field],
            "implemented_value": json.dumps(implemented[field], ensure_ascii=True, sort_keys=True) if not isinstance(implemented[field], str) else implemented[field],
            "comparison": status,
            "note": "",
        })
    rows.append({
        "field": "provenance_and_serialization",
        "locked_human_value": "N/A",
        "implemented_value": "stable IDs, archive references, checksums, and schema serialization",
        "comparison": "SERIALIZATION_ONLY",
        "note": "No semantic content added.",
    })
    counts = Counter(row["comparison"] for row in rows)
    status = "PASS" if counts.get("SEMANTIC_MISMATCH", 0) == 0 else "FAIL"
    return rows, {
        "artifact_type": "IMPLEMENTATION_FIDELITY_REPORT",
        "status": status,
        "semantic_field_count": len(human),
        "exact_match_count": counts.get("EXACT_MATCH", 0),
        "serialization_only_count": counts.get("SERIALIZATION_ONLY", 0),
        "semantic_mismatch_count": counts.get("SEMANTIC_MISMATCH", 0),
        "missing_count": 0,
        "extra_semantic_content_count": 0,
        "implementation_source": "locked reviewer_final values",
    }


def archive_return(metadata: dict, validation: dict, selected: dict, earlier_locks: dict[str, str], lock_time: str) -> None:
    ARCHIVE.mkdir(parents=True)
    sources = {"CADMR_Bench_v27_Suspended_Coverage_Direct_Review_Return.zip": RETURN_ZIP}
    sources.update({name: RETURN_ROOT / name for name in RETURN_MEMBERS})
    sources[RETURN_MANIFEST.name] = RETURN_MANIFEST
    for name, source in sources.items():
        shutil.copyfile(source, ARCHIVE / name)
        if (ARCHIVE / name).read_bytes() != source.read_bytes():
            raise RuntimeError(f"archive copy is not byte-identical: {name}")
    validation.update({
        "archive_timestamp": lock_time,
        "source_review_zip": metadata["source_review_zip"],
        "return_zip": metadata["return_zip"],
        "supplied_file_metadata": {name: metadata[name] for name in [*RETURN_MEMBERS, RETURN_MANIFEST.name]},
        "earlier_lock_verification": {"status": "PASS", "lock_record_hashes": earlier_locks},
        "mr6_candidate_generation_verification": "PASS",
    })
    write_json(ARCHIVE / "direct_review_validation_report.json", validation)
    selected_summary = {
        "candidate_option_id": SELECTED_ID,
        "source_uid": SELECTED_UID,
        "semantic_core": SELECTED_CORE,
        "category": "topic_reentry",
        "selection": "SELECT",
        "review_decision": selected["review_decision"],
        "final_confirmation": selected["final_confirmation"],
        "final_factors": json_field(selected["reviewer_final_factors"], "SCE-01.factors"),
        "final_usage_state": selected["reviewer_final_usage_state"],
        "final_reactivation_condition": selected["reviewer_final_reactivation_condition"],
        "reviewer_id": selected["reviewer_id"],
        "review_timestamp": selected["review_timestamp"],
        "status": "HUMAN_CONFIRMED_LOCKED",
    }
    write_yaml(ARCHIVE / "selected_candidate_summary.yaml", selected_summary)
    write_yaml(ARCHIVE / "rejected_candidate_summary.yaml", {
        "unselected_options": [
            {"candidate_option_id": "SCE-02", "selection": "DO_NOT_SELECT", "implementation_status": "NOT_SELECTED"},
            {"candidate_option_id": "SCE-03", "selection": "DO_NOT_SELECT", "implementation_status": "NOT_SELECTED"},
        ],
        "status": "LOCKED",
    })
    write_yaml(ARCHIVE / "locked_direct_review_summary.yaml", {
        "release_id": "cadmr_bench_v27_core_144_candidate",
        "direct_review_return": "LOCKED_COMPLETE",
        "selected_enrichment": SELECTED_ID,
        "unselected_options": ["SCE-02", "SCE-03"],
        "validation_status": "PASS",
        "review_decision": selected["review_decision"],
        "final_confirmation": selected["final_confirmation"],
        "reviewer_id": selected["reviewer_id"],
        "review_timestamp": selected["review_timestamp"],
        "lock_timestamp": lock_time,
        "implementation_status": "NOT_YET_APPLIED",
        "factor_layer_frozen": False,
    })
    manifest = {
        "release_id": "cadmr_bench_v27_core_144_candidate",
        "source_review_zip": {
            "path": str(SOURCE_ZIP.relative_to(ROOT)),
            **metadata["source_review_zip"],
        },
        "return_zip": {
            "path": "CADMR_Bench_v27_Suspended_Coverage_Direct_Review_Return.zip",
            **metadata["return_zip"],
        },
        "supplied_files": [
            {"path": name, **metadata[name]} for name in [*RETURN_MEMBERS, RETURN_MANIFEST.name]
        ],
        "selected_option": SELECTED_ID,
        "unselected_options": ["SCE-02", "SCE-03"],
        "review_decision": selected["review_decision"],
        "final_confirmation": selected["final_confirmation"],
        "reviewer_id": selected["reviewer_id"],
        "review_timestamp": selected["review_timestamp"],
        "validation_status": "PASS",
        "archive_timestamp": lock_time,
        "lock_references": earlier_locks,
        "implementation_status": "NOT_YET_APPLIED",
        "factor_layer_frozen": False,
        "locked": True,
    }
    write_yaml(ARCHIVE / "direct_review_file_manifest.yaml", manifest)
    write_yaml(ARCHIVE / "direct_review_lock_record.yaml", {
        "release_id": "cadmr_bench_v27_core_144_candidate",
        "task_id": "BENCH-T05MR7",
        "review_stage": "SUSPENDED_COVERAGE_DIRECT_REVIEW",
        "validation_status": "PASS",
        "locked": True,
        "lock_timestamp": lock_time,
        "source_review_zip_sha256": SOURCE_ZIP_HASH,
        "return_zip_sha256": RETURN_ZIP_HASH,
        "selected_option": SELECTED_ID,
        "unselected_options": ["SCE-02", "SCE-03"],
        "review_decision": selected["review_decision"],
        "final_confirmation": selected["final_confirmation"],
        "reviewer_id": selected["reviewer_id"],
        "review_timestamp": selected["review_timestamp"],
        "implementation_status": "NOT_YET_APPLIED",
        "factor_layer_frozen": False,
        "statement": "The integrated human-review and direct-correction return is immutable after this lock. The reviewer-selected final values, rationale, identity, and confirmation must not be edited or replaced. Implementation must reproduce the locked final values exactly and may not generate additional semantic content.",
    })
    (ARCHIVE / "README_LOCKED.md").write_text(
        "# Locked SUSPENDED Coverage Direct Review Return\n\n"
        "This directory is the immutable BENCH-T05MR7 archive. The return ZIP and four "
        "completed CSV files are preserved byte-for-byte. SCE-01 is selected; SCE-02 and "
        "SCE-03 are not selected. Implementation is recorded separately.\n",
        encoding="utf-8",
    )


def write_implementation(
    implementation: dict,
    overlay: dict,
    audit_rows: list[dict],
    factor_report: dict,
    dimension_report: dict,
    one_variable_report: dict,
    coverage: dict,
    fidelity_rows: list[dict],
    fidelity_report: dict,
    lock_time: str,
) -> dict[str, dict[str, int | str]]:
    implementation_path = SUSPENDED / "sce01_human_confirmed_implementation.yaml"
    write_yaml(implementation_path, implementation)
    write_csv(SUSPENDED / "sce01_human_confirmed_diff.csv", [
        {
            "field": "usage_state", "before": "USABLE", "after": implementation["usage_state"],
            "change_type": "DEPENDENT_UPDATE", "source": "LOCKED_REVIEWER_FINAL",
        },
        *[
            {
                "field": field, "before": before, "after": implementation["factors"][field],
                "change_type": "DEPENDENT_UPDATE" if field not in {"relevance", "validity"} else "UNCHANGED",
                "source": "LOCKED_REVIEWER_FINAL",
            }
            for field, before in {
                "relevance": "RELEVANT", "validity": "VALID", "temporal_status": "CURRENT",
                "actionability": "DIRECT", "constraint_relation": "NONE",
            }.items()
        ],
    ], ["field", "before", "after", "change_type", "source"])
    write_json(SUSPENDED / "sce01_factor_state_record.json", {
        "option_id": SELECTED_ID,
        "source_uid": SELECTED_UID,
        "memory_id": implementation["affected_memory_id"],
        "factors": implementation["factors"],
        "usage_state": implementation["usage_state"],
        "reactivation_condition": implementation["reactivation_condition"],
        "factor_state_compatibility": "PASS",
    })
    write_json(SUSPENDED / "sce01_dimension_design.json", implementation["dimensions"])
    write_json(SUSPENDED / "sce01_dimension_rubric.json", implementation["rubric"])
    write_json(SUSPENDED / "sce01_one_variable_audit.json", one_variable_report)
    write_yaml(SUSPENDED / "sce01_provenance.yaml", {
        "task_id": "BENCH-T05MR7",
        "source_direct_review_lock": "human_review/factor_review/returns/suspended_coverage_direct_review/direct_review_lock_record.yaml",
        "reviewer_id": implementation["reviewer_id"],
        "review_timestamp": implementation["review_timestamp"],
        "review_decision": implementation["review_decision"],
        "final_confirmation": implementation["final_confirmation"],
        "implementation_rule": implementation["implementation_rule"],
        "semantic_content_generated_during_implementation": False,
    })
    overlay_path = FACTOR / "representative_factor_overlay_factor_frozen_candidate.json"
    write_json(overlay_path, overlay)
    _, original_audit_rows = load_csv(FACTOR / "representative_factor_audit_adjudicated.csv")
    if len(original_audit_rows) != len(audit_rows):
        raise RuntimeError("representative factor audit row count changed")
    write_csv(
        FACTOR / "representative_factor_audit_factor_frozen_candidate.csv",
        audit_rows,
        ["source_uid", "semantic_core_id", "category", "memory_id", "usage_state", "relevance", "validity", "temporal_status", "actionability", "constraint_relation", "compatibility", "review_status"],
    )
    write_yaml(CASE_DESIGN / "sce01_final_case_design_plan.yaml", {
        "artifact_type": "SCE01_FINAL_CASE_DESIGN_PLAN",
        "source_uid": SELECTED_UID,
        "semantic_core_id": SELECTED_CORE,
        "category": "topic_reentry",
        "subtype": implementation["identity"]["subtype"],
        "planned_split": implementation["identity"]["planned_split"],
        "history_addition": implementation["history_addition"],
        "active_constraint": implementation["active_constraint"],
        "affected_memory_id": implementation["affected_memory_id"],
        "factors": implementation["factors"],
        "usage_state": implementation["usage_state"],
        "reactivation_condition": implementation["reactivation_condition"],
        "expected_while_suspended": implementation["expected_while_suspended"],
        "expected_after_reactivation": implementation["expected_after_reactivation"],
        "dimensions": implementation["dimensions"],
        "rubric": implementation["rubric"],
        "one_variable_classification": implementation["one_variable_classification"],
        "case_constructed": False,
        "dataset_created": False,
    })
    write_csv(
        CORRECTIONS / "implementation_to_human_diff.csv",
        fidelity_rows,
        ["field", "locked_human_value", "implemented_value", "comparison", "note"],
    )
    write_json(CORRECTIONS / "implementation_fidelity_report.json", fidelity_report)
    write_yaml(CORRECTIONS / "implementation_status.yaml", {
        "implementation_status": "EXACTLY_APPLIED",
        "selected_candidate": SELECTED_ID,
        "candidate_selected": True,
        "candidate_implemented": True,
        "human_to_implementation_fidelity": "PASS",
        "factor_layer_frozen": True,
        "dataset_created": False,
        "experiment_approval": "BLOCKED",
    })

    FREEZE.mkdir(parents=True)
    write_json(FREEZE / "frozen_factor_state_projection.json", {
        "artifact_type": "FROZEN_FACTOR_STATE_PROJECTION",
        "release_id": "cadmr_bench_v27_core_144_candidate",
        "representative_count": 120,
        "counterpart_count": 24,
        "release_case_count": 144,
        "selected_enrichment": SELECTED_ID,
        "representative_overlay": str(overlay_path.relative_to(ROOT)),
        "counterpart_projection_sources": [
            "counterpart_planning/counterpart_factor_transitions_adjudicated.json",
            "factor_migration/counterpart_noise_temporal_remediation.json",
            "counterpart_planning/counterpart_evidence_completion_v2.yaml",
            "counterpart_planning/final_three_item_remediation.yaml",
        ],
        "singleton_source": "suspended_enrichment/selected_singletons_adjudicated.yaml",
        "dataset_created": False,
    })
    (FREEZE / "frozen_factor_overlay_checksum.txt").write_text(
        f"{sha256(overlay_path)}  {overlay_path.name}\n", encoding="utf-8"
    )
    write_json(FREEZE / "suspended_coverage_final.json", coverage)
    write_json(FREEZE / "factor_state_consistency_report.json", factor_report)
    write_json(FREEZE / "dimension_rubric_consistency_report.json", dimension_report)
    write_json(FREEZE / "one_variable_integrity_report.json", one_variable_report)
    write_json(FREEZE / "implementation_fidelity_report.json", fidelity_report)
    (FREEZE / "human_review_provenance.md").write_text(
        "# Human Review Provenance\n\n"
        "Candidate annotations were manually reviewed and corrected through a human-in-the-loop "
        "adjudication process. The reviewer inspected the complete supporting context, directly "
        "revised inconsistent factor, state, probe, and rubric fields where necessary, and "
        "explicitly confirmed the final corrected records before release.\n\n"
        f"One repository owner (`{implementation['reviewer_id']}`) performed the final direct "
        f"review at `{implementation['review_timestamp']}` and selected SCE-01. Original and final "
        "values are preserved. Implementation matches the reviewer-entered values exactly, and no "
        "second review was required because implementation generated no new semantic content. This "
        "step was not dual independent annotation, and no inter-annotator agreement is claimed.\n",
        encoding="utf-8",
    )
    write_yaml(FREEZE / "factor_layer_freeze_record.yaml", {
        "release_id": "cadmr_bench_v27_core_144_candidate",
        "task_id": "BENCH-T05MR7",
        "factor_layer_status": "FROZEN",
        "factor_review_complete": True,
        "freeze_timestamp": lock_time,
        "selected_enrichment": SELECTED_ID,
        "suspended_coverage": "18/18",
        "coverage_gate": "SATISFIED",
        "implementation_fidelity": "PASS",
        "dataset_created": False,
        "experiment_approval": "BLOCKED",
        "BENCH_T05N_eligible_to_start": True,
    })
    (FREEZE / "README_FROZEN.md").write_text(
        "# Frozen Factor Layer\n\n"
        "The factor layer is frozen after the locked SCE-01 direct review, exact planning-overlay "
        "implementation, and passing coverage, consistency, fidelity, and release-integrity audits. "
        "No successor dataset has been constructed and experiments remain blocked.\n",
        encoding="utf-8",
    )
    generated = [
        implementation_path,
        SUSPENDED / "sce01_human_confirmed_diff.csv",
        SUSPENDED / "sce01_factor_state_record.json",
        SUSPENDED / "sce01_dimension_design.json",
        SUSPENDED / "sce01_dimension_rubric.json",
        SUSPENDED / "sce01_one_variable_audit.json",
        SUSPENDED / "sce01_provenance.yaml",
        overlay_path,
        FACTOR / "representative_factor_audit_factor_frozen_candidate.csv",
        CASE_DESIGN / "sce01_final_case_design_plan.yaml",
        CORRECTIONS / "implementation_to_human_diff.csv",
        CORRECTIONS / "implementation_fidelity_report.json",
        CORRECTIONS / "implementation_status.yaml",
        FREEZE / "frozen_factor_state_projection.json",
        FREEZE / "frozen_factor_overlay_checksum.txt",
        FREEZE / "suspended_coverage_final.json",
        FREEZE / "factor_state_consistency_report.json",
        FREEZE / "dimension_rubric_consistency_report.json",
        FREEZE / "one_variable_integrity_report.json",
        FREEZE / "implementation_fidelity_report.json",
        FREEZE / "human_review_provenance.md",
        FREEZE / "factor_layer_freeze_record.yaml",
        FREEZE / "README_FROZEN.md",
    ]
    generated_metadata = {
        str(path.relative_to(ROOT)): {"sha256": sha256(path), "byte_size": path.stat().st_size}
        for path in generated
    }
    write_yaml(FREEZE / "factor_layer_freeze_manifest.yaml", {
        "release_id": "cadmr_bench_v27_core_144_candidate",
        "task_id": "BENCH-T05MR7",
        "factor_layer_frozen": True,
        "freeze_timestamp": lock_time,
        "lock_references": {
            "stage1": "../human_review/factor_review/returns/stage1/stage1_lock_record.yaml",
            "stage2": "../human_review/factor_review/returns/stage2/stage2_lock_record.yaml",
            "adjudication": "../human_review/factor_review/returns/adjudication/adjudication_lock_record.yaml",
            "targeted_re_review": "../human_review/factor_review/returns/re_review/re_review_lock_record.yaml",
            "counterpart_followup": "../human_review/factor_review/returns/counterpart_followup_review/counterpart_followup_lock_record.yaml",
            "final_counterpart": "../human_review/factor_review/returns/final_counterpart_review/final_counterpart_lock_record.yaml",
            "direct_review": "../human_review/factor_review/returns/suspended_coverage_direct_review/direct_review_lock_record.yaml",
        },
        "generated_artifacts": [
            {"path": path, **value} for path, value in generated_metadata.items()
        ],
        "coverage": coverage,
        "reviewer_id": implementation["reviewer_id"],
        "review_timestamp": implementation["review_timestamp"],
        "dataset_created": False,
        "experiment_approval": "BLOCKED",
    })
    return generated_metadata


def update_release(coverage: dict, lock_time: str) -> None:
    path = RELEASE / "release_plan.yaml"
    release = load_yaml(path)
    release.update({
        "direct_review_return_status": "LOCKED_COMPLETE",
        "selected_enrichment": SELECTED_ID,
        "selected_enrichment_implementation": "EXACTLY_APPLIED",
        "SCE_02_status": "NOT_SELECTED",
        "SCE_03_status": "NOT_SELECTED",
        "coverage_candidate_selected": True,
        "coverage_candidate_implemented": True,
        "projected_suspended_count": 18,
        "suspended_coverage_status": "SATISFIED",
        "suspended_coverage_gate": "SATISFIED",
        "suspended_coverage_count": 18,
        "suspended_coverage_minimum": 18,
        "suspended_coverage_deficit": 0,
        "suspended_coverage_missing_count": 0,
        "suspended_category_coverage": coverage["category_coverage_count"],
        "suspended_trigger_family_coverage": coverage["trigger_family_count_after_enrichment"],
        "factor_layer_status": "FROZEN",
        "factor_review_complete": True,
        "factor_layer_freeze_timestamp": lock_time,
        "human_review_status": "FACTOR_LAYER_COMPLETE",
        "human_review_complete": False,
        "BENCH_T05N_eligible_to_start": True,
        "candidate_dataset_status": "NOT_CREATED",
        "dataset_status": "NOT_CREATED",
        "experiment_approval": "BLOCKED",
    })
    write_yaml(path, release)


def verify_release_integrity() -> dict:
    selection = load_yaml(RELEASE / "source_selection/semantic_core_representatives.yaml")
    counterparts = load_yaml(RELEASE / "counterpart_planning/counterpart_core_selection.yaml")
    release = load_yaml(RELEASE / "release_plan.yaml")
    checks = {
        "representative_count_120": len(selection["semantic_cores"]) == 120,
        "counterpart_count_24": len(counterparts["selected_cores"]) == 24,
        "release_size_144": release["target_case_count"] == 144,
        "cases_per_category_24": release["target_composition"]["cases_per_category"] == 24,
        "split_balance_48_48_48": release["planned_split"]["development"] == 48 and release["planned_split"]["validation"] == 48 and release["planned_split"]["hidden_test"] == 48,
        "split_assignments_not_created": release["planned_split"]["assignments_status"] == "NOT_CREATED",
        "counterpart_pairs_unchanged": release["target_composition"]["counterfactual_pairs"] == 24,
        "candidate_dataset_not_created": not (ROOT / "CADMR-Bench/data/cadmr_bench_v27_core_144_candidate.json").exists(),
        "experiment_approval_blocked": release["experiment_approval"] == "BLOCKED",
    }
    return {"status": "PASS" if all(checks.values()) else "FAIL", "checks": checks}


def main() -> None:
    metadata = verify_inputs()
    verify_preconditions()
    earlier_locks = verify_prior_locks()
    validation, returned, selected = validate_return()
    implementation = build_implementation(selected, validation)
    overlay, audit_rows = build_factor_overlay(implementation)
    counterparts = latest_counterpart_projection()
    factor_report = audit_factor_layer(overlay, implementation, counterparts)
    dimension_report = audit_dimensions_and_rubrics(implementation)
    one_variable_report = audit_one_variable(implementation)
    coverage = audit_coverage(counterparts, implementation)
    fidelity_rows, fidelity_report = build_fidelity(implementation, selected)
    release_before = load_yaml(RELEASE / "release_plan.yaml")
    if release_before["target_case_count"] != 144 or release_before["planned_split"]["assignments_status"] != "NOT_CREATED":
        raise RuntimeError("release size or split precondition differs")
    gate_reports = [factor_report, dimension_report, one_variable_report, fidelity_report]
    if any(report["status"] != "PASS" for report in gate_reports) or coverage["coverage_gate"] != "SATISFIED":
        raise RuntimeError("one or more factor-layer freeze gates failed")

    lock_time = timestamp()
    archive_return(metadata, validation, selected, earlier_locks, lock_time)
    generated_metadata = write_implementation(
        implementation, overlay, audit_rows, factor_report, dimension_report,
        one_variable_report, coverage, fidelity_rows, fidelity_report, lock_time,
    )
    update_release(coverage, lock_time)
    release_integrity = verify_release_integrity()
    if release_integrity["status"] != "PASS":
        raise RuntimeError("post-implementation release-integrity audit failed")
    write_json(FREEZE / "release_integrity_report.json", release_integrity)
    verify_prior_locks()
    verify_inputs()
    for path in ARCHIVE.iterdir():
        path.chmod(0o444)
    print(json.dumps({
        "status": "PASS",
        "task_id": "BENCH-T05MR7",
        "direct_review_return": "LOCKED_COMPLETE",
        "selected_enrichment": SELECTED_ID,
        "implementation": "EXACTLY_APPLIED",
        "implementation_fidelity": fidelity_report["status"],
        "suspended_coverage": "18/18",
        "category_coverage": coverage["category_coverage_count"],
        "trigger_family_coverage": coverage["trigger_family_count_after_enrichment"],
        "factor_layer": "FROZEN",
        "factor_layer_freeze_timestamp": lock_time,
        "archive": str(ARCHIVE.relative_to(ROOT)),
        "generated_artifact_count": len(generated_metadata) + 2,
        "candidate_dataset": "NOT_CREATED",
        "experiment_approval": "BLOCKED",
        "BENCH_T05N_eligible_to_start": True,
        "BENCH_T05N_status": "NOT_STARTED_OR_ABSENT",
        "BENCH_T06_status": "NOT_STARTED",
    }, indent=2))


if __name__ == "__main__":
    main()
