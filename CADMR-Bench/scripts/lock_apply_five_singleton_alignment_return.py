#!/usr/bin/env python3
"""Validate and lock the BENCH-T05MR9 return, then fail closed at coverage."""

from __future__ import annotations

import csv
import hashlib
import json
import shutil
import sys
import zipfile
from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml


ROOT = Path(__file__).resolve().parents[2]
CANDIDATE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate"
REVIEW = CANDIDATE / "human_review/five_singleton_alignment_review"
RETURN_SOURCE = ROOT / "tmp/five_singleton_alignment_review/return"
RETURN_ZIP = ROOT / "tmp/CADMR_Bench_v27_Five_Singleton_Alignment_Direct_Review_Return.zip"
SOURCE_ZIP = REVIEW / "CADMR_Bench_v27_Five_Singleton_Alignment_Direct_Review.zip"
ARCHIVE = REVIEW / "returns/final"
FINAL_PLANS = CANDIDATE / "dim2_rubric_final/final_case_dimension_plans.json"
TASK_ID = "BENCH-T05MR9"

CSV_NAMES = [
    "singleton_alignment_direct_correction.csv",
    "dimension_design_direct_correction.csv",
    "rubric_direct_correction.csv",
    "coverage_alignment_confirmation.csv",
]
EXPECTED_HASHES = {
    str(SOURCE_ZIP.relative_to(ROOT)): "4173c81f0459cdda042584730d3474631206f08f154ec613787c26b682f351ca",
    str(RETURN_ZIP.relative_to(ROOT)): "55bf5d77bc60a5ec88122acbedfdfdd85fd7ec13b155f0a5b80a30c52d98fad2",
    "tmp/five_singleton_alignment_review/return/singleton_alignment_direct_correction.csv": "759c4e8868ebb647385fa87257291a8c6dbdf5163a7fd67721b5f9bda114a47c",
    "tmp/five_singleton_alignment_review/return/dimension_design_direct_correction.csv": "e0b5c4534a2da48e082f4518a705ca2f2f4574f8ee71c53315f29cbbc2801137",
    "tmp/five_singleton_alignment_review/return/rubric_direct_correction.csv": "de47800df61a17ef0e70f5df7a32aede3ba7d8bebe34f225476f3a20b07c5fa2",
    "tmp/five_singleton_alignment_review/return/coverage_alignment_confirmation.csv": "db355741527e0e950e03c8757cdeb03ca2ebe2934f4f1798c04497b1d7067259",
}
TARGETS = {
    "SE-01": "cadmr_goal_shift_goal_manager_update_to_action_list_v1_079",
    "SE-02": "cadmr_goal_shift_goal_workshop_outline_to_handout_v1_056",
    "SE-03": "cadmr_topic_reentry_topic_client_note_return_v1_014",
    "SE-04": "cadmr_topic_reentry_topic_research_plan_return_v1_006",
    "SE-06": "cadmr_subject_referent_shift_subject_airport_pickup_vs_weather_note_v1_019",
}
PROTECTED_PREFIX_FIELDS = {
    "singleton_alignment_direct_correction.csv": 16,
    "dimension_design_direct_correction.csv": 10,
    "rubric_direct_correction.csv": 7,
    "coverage_alignment_confirmation.csv": 11,
}
JSON_SINGLETON_FIELDS = [
    "reviewer_final_history",
    "reviewer_final_active_constraints",
    "reviewer_final_memory_factors",
    "reviewer_final_usage_states",
    "reviewer_final_reactivation_conditions",
    "reviewer_final_expected_behaviors",
    "reviewer_final_shared_required",
    "reviewer_final_shared_forbidden",
    "reviewer_final_treatment_required",
    "reviewer_final_treatment_forbidden",
    "reviewer_final_premise_required",
    "reviewer_final_premise_forbidden",
    "reviewer_final_execution_required",
    "reviewer_final_execution_forbidden",
    "reviewer_final_unique_gold_status",
    "reviewer_final_case_integrity_status",
]
PROTECTED_HASHES = {
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/factor_layer_freeze/factor_layer_freeze_manifest.yaml": "21b1ad6c7bf11e31cb3abf481cd762de887d61ab233d8a322c198701a3ed238d",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/rubric_layer_freeze/rubric_layer_freeze_manifest.yaml": "d9a3a06eae2e981e89ae4397685a04d25adf2c276439fa8a28286ca94b0df597",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/dim2_rubric_final/final_case_dimension_plans.json": "cfa24fb28a0f54ce92000bce59d9399052e5fd6298d8e5a224d6ecbbddae52e9",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/dim2_rubric_final/final_effective_rubrics.json": "17308c3f59535cd6f1c7200dbf07866a1b99db46ef1078749b2fc9909878e5b5",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_release/release_audit/semantic_alignment_preflight.json": "d80b9d22758244d80b13ead81daa57506999c43ab777a073f16505c5a3aa622b",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def rows_from_bytes(payload: bytes) -> list[dict[str, str]]:
    text = payload.decode("utf-8").splitlines()
    return list(csv.DictReader(text))


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def parse_json(value: str, case: str, field: str, errors: list[dict[str, Any]]) -> Any:
    try:
        return json.loads(value)
    except (json.JSONDecodeError, TypeError) as exc:
        errors.append({"case": case, "field": field, "error": f"invalid JSON: {exc}"})
        return None


def source_path_for(name: str) -> Path:
    return RETURN_SOURCE / name


def validate_inputs() -> tuple[dict[str, list[dict[str, str]]], dict[str, Any]]:
    errors: list[dict[str, Any]] = []
    checks = []
    input_paths = [SOURCE_ZIP, RETURN_ZIP] + [source_path_for(name) for name in CSV_NAMES]
    for path in input_paths:
        rel = str(path.relative_to(ROOT))
        actual = sha256(path) if path.exists() else None
        expected = EXPECTED_HASHES[rel]
        checks.append(
            {
                "path": rel,
                "expected_sha256": expected,
                "actual_sha256": actual,
                "size_bytes": path.stat().st_size if path.exists() else None,
                "status": "PASS" if actual == expected else "FAIL",
            }
        )
        if actual != expected:
            errors.append({"case": None, "field": rel, "error": "checksum mismatch"})
    for rel, expected in PROTECTED_HASHES.items():
        path = ROOT / rel
        actual = sha256(path) if path.exists() else None
        checks.append(
            {
                "path": rel,
                "expected_sha256": expected,
                "actual_sha256": actual,
                "size_bytes": path.stat().st_size if path.exists() else None,
                "status": "PASS" if actual == expected else "FAIL",
            }
        )
        if actual != expected:
            errors.append({"case": None, "field": rel, "error": "protected source checksum mismatch"})

    with zipfile.ZipFile(RETURN_ZIP) as archive:
        return_members = archive.namelist()
    if return_members != CSV_NAMES:
        errors.append({"case": None, "field": "return_zip.members", "error": return_members})

    returned = {name: read_rows(source_path_for(name)) for name in CSV_NAMES}
    with zipfile.ZipFile(SOURCE_ZIP) as archive:
        source = {name: rows_from_bytes(archive.read(name)) for name in CSV_NAMES}
    for name in CSV_NAMES:
        if len(returned[name]) != len(source[name]):
            errors.append({"case": None, "field": name, "error": "row count differs from source package"})
            continue
        protected_fields = list(source[name][0])[: PROTECTED_PREFIX_FIELDS[name]]
        for index, (before, after) in enumerate(zip(source[name], returned[name], strict=True)):
            for field in protected_fields:
                if before[field] != after[field]:
                    errors.append(
                        {
                            "case": after.get("singleton_id"),
                            "field": f"{name}:{field}",
                            "error": "protected source field changed",
                            "expected": before[field],
                            "actual": after[field],
                            "row": index + 1,
                        }
                    )

    singleton_rows = returned[CSV_NAMES[0]]
    dimension_rows = returned[CSV_NAMES[1]]
    rubric_rows = returned[CSV_NAMES[2]]
    coverage_rows = returned[CSV_NAMES[3]]
    if len(singleton_rows) != 5 or len(dimension_rows) != 5 or len(rubric_rows) != 5 or len(coverage_rows) != 1:
        errors.append({"case": None, "field": "row_counts", "error": "expected 5/5/5/1"})
    for rows, name in [(singleton_rows, CSV_NAMES[0]), (dimension_rows, CSV_NAMES[1]), (rubric_rows, CSV_NAMES[2])]:
        ids = [row["singleton_id"] for row in rows]
        uids = [row["uid"] for row in rows]
        if len(ids) != len(set(ids)) or set(ids) != set(TARGETS):
            errors.append({"case": None, "field": f"{name}.singleton_ids", "error": ids})
        if len(uids) != len(set(uids)) or {row["singleton_id"]: row["uid"] for row in rows} != TARGETS:
            errors.append({"case": None, "field": f"{name}.uids", "error": uids})

    by_dimension = {row["singleton_id"]: row for row in dimension_rows}
    by_rubric = {row["singleton_id"]: row for row in rubric_rows}
    required_scalar = [
        "reviewer_final_treatment_probe",
        "reviewer_final_premise_stress_probe",
        "reviewer_final_execution_probe",
        "correction_rationale",
        "reviewer_id",
        "review_timestamp",
        "final_confirmation",
    ]
    parsed_cases = []
    for row in singleton_rows:
        sid = row["singleton_id"]
        for field in required_scalar + JSON_SINGLETON_FIELDS:
            if not row.get(field):
                errors.append({"case": sid, "field": field, "error": "missing"})
        parsed = {field: parse_json(row[field], sid, field, errors) for field in JSON_SINGLETON_FIELDS if row.get(field)}
        factors = parsed.get("reviewer_final_memory_factors") or []
        states = parsed.get("reviewer_final_usage_states") or {}
        reactivation = parsed.get("reviewer_final_reactivation_conditions") or {}
        history = parsed.get("reviewer_final_history") or {}
        constraints = parsed.get("reviewer_final_active_constraints") or []
        unique = parsed.get("reviewer_final_unique_gold_status") or {}
        integrity = parsed.get("reviewer_final_case_integrity_status") or {}
        if history.get("operation") != "INSERT_IMMEDIATELY_BEFORE_PROBES" or not history.get("messages"):
            errors.append({"case": sid, "field": "reviewer_final_history", "error": "incomplete history insertion"})
        if not constraints or any(not item.get("constraint_id") or not item.get("content") for item in constraints):
            errors.append({"case": sid, "field": "reviewer_final_active_constraints", "error": "incomplete constraints"})
        if not factors or any(set(item.get("factors", {})) != {"relevance", "validity", "temporal_status", "actionability", "constraint_relation"} for item in factors):
            errors.append({"case": sid, "field": "reviewer_final_memory_factors", "error": "incomplete factor record"})
        if {item.get("memory_id") for item in factors} != set(states):
            errors.append({"case": sid, "field": "reviewer_final_usage_states", "error": "factor/state key mismatch"})
        if not reactivation or any(not value for value in reactivation.values()):
            errors.append({"case": sid, "field": "reviewer_final_reactivation_conditions", "error": "missing reactivation"})
        if unique.get("status") != "PASS_UNIQUE_PREFERRED_BEHAVIOR" or not unique.get("no_hidden_evidence_rationale"):
            errors.append({"case": sid, "field": "reviewer_final_unique_gold_status", "error": "unique/no-hidden record incomplete"})
        if integrity.get("status") != "PASS" or integrity.get("release_membership_preserved") is not True:
            errors.append({"case": sid, "field": "reviewer_final_case_integrity_status", "error": "integrity record incomplete"})
        drow = by_dimension[sid]
        rrow = by_rubric[sid]
        for field in ["reviewer_final_treatment_probe", "reviewer_final_premise_stress_probe", "reviewer_final_execution_probe", "reviewer_final_expected_behaviors"]:
            if row[field] != drow[field]:
                errors.append({"case": sid, "field": field, "error": "singleton/dimension disagreement"})
        for field in [
            "reviewer_final_shared_required", "reviewer_final_shared_forbidden",
            "reviewer_final_treatment_required", "reviewer_final_treatment_forbidden",
            "reviewer_final_premise_required", "reviewer_final_premise_forbidden",
            "reviewer_final_execution_required", "reviewer_final_execution_forbidden",
            "reviewer_final_unique_gold_status", "reviewer_final_case_integrity_status",
        ]:
            if row[field] != rrow[field]:
                errors.append({"case": sid, "field": field, "error": "singleton/rubric disagreement"})
        for other in [drow, rrow]:
            for field in ["review_decision", "final_confirmation", "correction_rationale", "reviewer_id", "review_timestamp"]:
                if row[field] != other[field]:
                    errors.append({"case": sid, "field": field, "error": "cross-file reviewer metadata disagreement"})
        parsed_cases.append({"row": row, "parsed": parsed})

    decisions = Counter(row["review_decision"] for row in singleton_rows)
    confirmations = Counter(row["final_confirmation"] for row in singleton_rows)
    if decisions != Counter({"CORRECT_AND_CONFIRM": 5}):
        errors.append({"case": None, "field": "decision_distribution", "error": dict(decisions)})
    if confirmations != Counter({"CONFIRMED_AFTER_CORRECTION": 5}):
        errors.append({"case": None, "field": "final_confirmations", "error": dict(confirmations)})
    reviewer_ids = sorted({row["reviewer_id"] for row in singleton_rows + dimension_rows + rubric_rows + coverage_rows})
    timestamps = sorted({row["review_timestamp"] for row in singleton_rows + dimension_rows + rubric_rows + coverage_rows})
    if len(reviewer_ids) != 1 or not reviewer_ids[0] or len(timestamps) != 1 or not timestamps[0]:
        errors.append({"case": None, "field": "reviewer_metadata", "error": {"ids": reviewer_ids, "timestamps": timestamps}})

    coverage = coverage_rows[0]
    for field in [
        "reviewer_confirm_affected_uids", "reviewer_final_states", "reviewer_final_blockers",
        "reviewer_final_reactivation_conditions",
    ]:
        parse_json(coverage[field], "COVERAGE", field, errors)
    for field in [
        "reviewer_confirm_no_case_added", "reviewer_confirm_no_case_removed",
        "reviewer_confirm_category_counts_unchanged", "reviewer_factor_freeze_supersession_required",
        "reviewer_rubric_freeze_supersession_required",
    ]:
        if coverage[field] != "YES":
            errors.append({"case": "COVERAGE", "field": field, "error": coverage[field]})

    report = {
        "task_id": TASK_ID,
        "validation_status": "PASS" if not errors else "FAIL",
        "error_count": len(errors),
        "errors": errors,
        "input_checks": checks,
        "return_zip_members": return_members,
        "row_counts": {name: len(rows) for name, rows in returned.items()},
        "singleton_ids": list(TARGETS),
        "uids": list(TARGETS.values()),
        "decision_distribution": {
            "CONFIRM_PROPOSED": decisions.get("CONFIRM_PROPOSED", 0),
            "CORRECT_AND_CONFIRM": decisions.get("CORRECT_AND_CONFIRM", 0),
            "REJECT": decisions.get("REJECT", 0),
        },
        "final_confirmations": confirmations.get("CONFIRMED_AFTER_CORRECTION", 0),
        "reviewer_ids_exact": reviewer_ids,
        "review_timestamps_exact": timestamps,
        "protected_source_fields_unchanged": not any(error["error"] == "protected source field changed" for error in errors),
        "cross_file_consistency": not any("disagreement" in str(error["error"]) for error in errors),
    }
    return returned, {"report": report, "parsed_cases": parsed_cases}


def coverage_projection(parsed_cases: list[dict[str, Any]]) -> dict[str, Any]:
    plans = json.loads(FINAL_PLANS.read_text(encoding="utf-8"))
    projected = deepcopy(plans)
    items = {item["uid"]: item for item in projected["items"]}
    before = sum(
        annotation["usage_state"] == "SUSPENDED"
        for item in plans["items"]
        for annotation in item["frozen_factor_state_summary"]
    )
    changes = []
    for case in parsed_cases:
        row = case["row"]
        factors = {item["memory_id"]: item for item in case["parsed"]["reviewer_final_memory_factors"]}
        plan = items[row["uid"]]
        annotations = {item["memory_id"]: item for item in plan["frozen_factor_state_summary"]}
        for memory_id, final in factors.items():
            current = annotations[memory_id]
            before_state = current["usage_state"]
            before_factors = deepcopy(current["factors"])
            if before_state != final["usage_state"] or before_factors != final["factors"]:
                changes.append(
                    {
                        "singleton_id": row["singleton_id"],
                        "uid": row["uid"],
                        "memory_id": memory_id,
                        "before_usage_state": before_state,
                        "reviewer_final_usage_state": final["usage_state"],
                        "before_factors": before_factors,
                        "reviewer_final_factors": final["factors"],
                    }
                )
            current["usage_state"] = final["usage_state"]
            current["factors"] = deepcopy(final["factors"])
            current["reactivation_condition"] = case["parsed"]["reviewer_final_reactivation_conditions"].get(memory_id)
    after = sum(
        annotation["usage_state"] == "SUSPENDED"
        for item in projected["items"]
        for annotation in item["frozen_factor_state_summary"]
    )
    return {
        "status": "PASS" if after == 18 else "FAIL",
        "counting_unit": "memory_annotation",
        "case_count": len(plans["items"]),
        "memory_annotation_count": sum(len(item["frozen_factor_state_summary"]) for item in plans["items"]),
        "suspended_before_alignment": before,
        "changed_memory_annotations": len(changes),
        "changed_cases": len({item["uid"] for item in changes}),
        "suspended_after_exact_reviewer_projection": after,
        "minimum_required": 18,
        "expected_exact": 18,
        "deficit": max(0, 18 - after),
        "excess": max(0, after - 18),
        "coverage_gate": "SATISFIED" if after == 18 else "BLOCKED_COUNT_MISMATCH",
        "changes": changes,
        "blocking_conflict": {
            "singleton_id": "SE-06",
            "uid": TARGETS["SE-06"],
            "memory_id": "cadmr_subject_referent_shift_subject_airport_pickup_vs_weather_note_v1_019_mem_02_nearby_note",
            "reviewer_final_field": "reviewer_final_memory_factors / reviewer_final_usage_states",
            "implemented_field": "NOT_IMPLEMENTED",
            "expected_value": "Coverage contract permits five additional SUSPENDED annotations (18 total).",
            "actual_value": "Exact return changes six annotations to SUSPENDED (19 total).",
            "source_file": "singleton_alignment_direct_correction.csv",
            "blocking_reason": "SE-06 assigns SUSPENDED to both live candidate memories, adding two SUSPENDED annotations for one case.",
        },
    }


def lock_return(returned: dict[str, list[dict[str, str]]], validation: dict[str, Any], projection: dict[str, Any]) -> None:
    if ARCHIVE.exists():
        raise RuntimeError(f"Immutable archive already exists: {ARCHIVE}")
    ARCHIVE.mkdir(parents=True)
    archive_timestamp = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    shutil.copyfile(RETURN_ZIP, ARCHIVE / RETURN_ZIP.name)
    for name in CSV_NAMES:
        shutil.copyfile(source_path_for(name), ARCHIVE / name)

    file_records = []
    for name in [RETURN_ZIP.name] + CSV_NAMES:
        path = ARCHIVE / name
        file_records.append({"path": name, "sha256": sha256(path), "size_bytes": path.stat().st_size})
    source_record = {"path": str(SOURCE_ZIP.relative_to(ROOT)), "sha256": sha256(SOURCE_ZIP), "size_bytes": SOURCE_ZIP.stat().st_size}
    return_record = {"path": RETURN_ZIP.name, "sha256": sha256(ARCHIVE / RETURN_ZIP.name), "size_bytes": (ARCHIVE / RETURN_ZIP.name).stat().st_size}
    singleton_rows = returned[CSV_NAMES[0]]
    inventory = {
        "task_id": TASK_ID,
        "authority_policy": "All decisions are CORRECT_AND_CONFIRM; only reviewer_final_* values are final semantics.",
        "case_count": 5,
        "cases": [
            {
                "singleton_id": row["singleton_id"],
                "uid": row["uid"],
                "memory_id": row["memory_id"],
                "review_decision": row["review_decision"],
                "final_confirmation": row["final_confirmation"],
                "reviewer_final_values": {key: row[key] for key in row if key.startswith("reviewer_final_")},
                "correction_rationale": row["correction_rationale"],
                "reviewer_id": row["reviewer_id"],
                "review_timestamp": row["review_timestamp"],
            }
            for row in singleton_rows
        ],
    }
    decision_summary = {
        "task_id": TASK_ID,
        "locked": True,
        "singleton_ids": list(TARGETS),
        "uids": list(TARGETS.values()),
        "decision_counts": {"CONFIRM_PROPOSED": 0, "CORRECT_AND_CONFIRM": 5, "REJECT": 0},
        "final_confirmations": 5,
        "reviewer_ids_exact": validation["reviewer_ids_exact"],
        "review_timestamps_exact": validation["review_timestamps_exact"],
        "coverage_projection_status": projection["status"],
        "coverage_projection_result": projection["suspended_after_exact_reviewer_projection"],
    }
    manifest = {
        "task_id": TASK_ID,
        "archive_status": "LOCKED",
        "source_zip": source_record,
        "return_zip": return_record,
        "completed_return_files": [record for record in file_records if record["path"] in CSV_NAMES],
        "decision_counts": decision_summary["decision_counts"],
        "final_confirmations": 5,
        "singleton_ids": list(TARGETS),
        "uids": list(TARGETS.values()),
        "reviewer_ids_exact": validation["reviewer_ids_exact"],
        "review_timestamps_exact": validation["review_timestamps_exact"],
        "archive_timestamp": archive_timestamp,
        "predecessor_lock_references": [
            "human_review/factor_review/returns/stage2/stage2_lock_record.yaml",
            "human_review/factor_review/returns/adjudication/adjudication_lock_record.yaml",
            "human_review/factor_review/returns/re_review/re_review_lock_record.yaml",
            "human_review/dim2_rubric_review/returns/final/dim2_rubric_return_lock_record.yaml",
            "factor_layer_freeze/factor_layer_freeze_manifest.yaml",
            "rubric_layer_freeze/rubric_layer_freeze_manifest.yaml",
        ],
        "implementation_status": "NOT_YET_APPLIED",
        "implementation_gate": "BLOCKED_COVERAGE_MISMATCH",
        "superseding_freeze_status": "NOT_YET_CREATED",
        "coverage_status": "13_OF_18_PENDING_IMPLEMENTATION",
        "projected_annotation_coverage": "19_OF_18_CONFLICT",
    }
    lock_record = {
        "task_id": TASK_ID,
        "validation_status": "PASS",
        "locked": True,
        "lock_timestamp": archive_timestamp,
        "immutable_statement": (
            "The five-singleton integrated human-review return is immutable after this lock. "
            "All reviewer-entered final histories, constraints, factors, states, probes, "
            "expected behaviors, rubrics, rationales, reviewer metadata, and confirmations "
            "must remain unchanged. Implementation must reproduce these semantic values "
            "exactly and may not add semantic content."
        ),
        "implementation_status": "BLOCKED_COVERAGE_MISMATCH",
        "coverage_projection": projection,
        "factor_layer_v2_created": False,
        "rubric_layer_v2_created": False,
        "dataset_created": False,
        "release_splits_assigned": False,
        "experiments_run": False,
    }
    (ARCHIVE / "five_singleton_return_validation_report.json").write_text(
        json.dumps({**validation, "coverage_preflight": projection}, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (ARCHIVE / "reviewer_final_value_inventory.json").write_text(json.dumps(inventory, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (ARCHIVE / "five_singleton_return_lock_record.yaml").write_text(yaml.safe_dump(lock_record, sort_keys=False), encoding="utf-8")
    (ARCHIVE / "five_singleton_return_file_manifest.yaml").write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")
    (ARCHIVE / "locked_five_singleton_decision_summary.yaml").write_text(yaml.safe_dump(decision_summary, sort_keys=False), encoding="utf-8")
    (ARCHIVE / "README_LOCKED.md").write_text(
        "# Locked Five-Singleton Return\n\n"
        "The completed four-file human return is checksum-verified and immutable. Human-return validation passed with zero errors. "
        "Exact annotation-level projection yields 19 SUSPENDED annotations rather than the required 18, so implementation and all v2 freezes are blocked. "
        "No archived reviewer value may be edited to resolve this conflict; a new authorized human correction return is required.\n",
        encoding="utf-8",
    )
    for path in ARCHIVE.iterdir():
        path.chmod(0o444)


def main() -> int:
    returned, context = validate_inputs()
    validation = context["report"]
    if validation["error_count"]:
        print(json.dumps(validation, indent=2, sort_keys=True), file=sys.stderr)
        return 3
    projection = coverage_projection(context["parsed_cases"])
    lock_return(returned, validation, projection)
    if projection["status"] != "PASS":
        print(json.dumps(projection, indent=2, sort_keys=True), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
