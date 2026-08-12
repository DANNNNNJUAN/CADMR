#!/usr/bin/env python3
"""Prepare the BENCH-T05MR8 five-singleton human correction package."""

from __future__ import annotations

import csv
import hashlib
import json
import sys
import zipfile
from copy import deepcopy
from pathlib import Path
from typing import Any

import yaml


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import paper_workflow  # noqa: E402


TASK_ID = "BENCH-T05MR8"
CANDIDATE_ROOT = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate"
ALIGNMENT_ROOT = CANDIDATE_ROOT / "five_singleton_alignment"
REVIEW_ROOT = CANDIDATE_ROOT / "human_review/five_singleton_alignment_review"
ZIP_NAME = "CADMR_Bench_v27_Five_Singleton_Alignment_Direct_Review.zip"
HUMAN_REQUIRED = "HUMAN_DIRECT_CORRECTION_REQUIRED"

SOURCE_DATASET = ROOT / "CADMR-Bench/data/cadmr_bench_v26_hard_80each_60session_humanized.json"
STAGE2_RETURN = CANDIDATE_ROOT / "human_review/factor_review/returns/stage2/suspended_singleton_review.csv"
SINGLETON_COMPARISON = CANDIDATE_ROOT / "human_review/factor_review/comparison/singleton_comparison.csv"
SELECTED_SINGLETONS = CANDIDATE_ROOT / "suspended_enrichment/selected_singletons_adjudicated.yaml"
FROZEN_OVERLAY = CANDIDATE_ROOT / "factor_migration/representative_factor_overlay_factor_frozen_candidate.json"
FINAL_PLANS = CANDIDATE_ROOT / "dim2_rubric_final/final_case_dimension_plans.json"
FINAL_RUBRICS = CANDIDATE_ROOT / "dim2_rubric_final/final_effective_rubrics.json"
ALIGNMENT_AUDIT = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_release/release_audit/semantic_alignment_preflight.json"

TARGETS = {
    "SE-01": ("SG-001", "ALN-001", "cadmr_goal_shift_goal_manager_update_to_action_list_v1_079"),
    "SE-02": ("SG-002", "ALN-002", "cadmr_goal_shift_goal_workshop_outline_to_handout_v1_056"),
    "SE-03": ("SG-003", "ALN-003", "cadmr_topic_reentry_topic_client_note_return_v1_014"),
    "SE-04": ("SG-004", "ALN-004", "cadmr_topic_reentry_topic_research_plan_return_v1_006"),
    "SE-06": ("SG-006", "ALN-005", "cadmr_subject_referent_shift_subject_airport_pickup_vs_weather_note_v1_019"),
}

HUMAN_FIELDS = [
    "review_decision",
    "reviewer_final_history",
    "reviewer_final_active_constraints",
    "reviewer_final_memory_factors",
    "reviewer_final_usage_states",
    "reviewer_final_reactivation_conditions",
    "reviewer_final_treatment_probe",
    "reviewer_final_premise_stress_probe",
    "reviewer_final_execution_probe",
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
    "correction_rationale",
    "final_confirmation",
    "reviewer_id",
    "review_timestamp",
]

SOURCE_PATHS = {
    "original": "CADMR-Bench/data/cadmr_bench_v26_hard_80each_60session_humanized.json",
    "locked_stage2": "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/human_review/factor_review/returns/stage2/suspended_singleton_review.csv",
    "comparison": "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/human_review/factor_review/comparison/singleton_comparison.csv",
    "selected": "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/suspended_enrichment/selected_singletons_adjudicated.yaml",
    "frozen_overlay": "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/factor_migration/representative_factor_overlay_factor_frozen_candidate.json",
    "factor_freeze": "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/factor_layer_freeze/factor_layer_freeze_manifest.yaml",
    "final_plan": "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/dim2_rubric_final/final_case_dimension_plans.json",
    "final_rubric": "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/dim2_rubric_final/final_effective_rubrics.json",
    "rubric_freeze": "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/rubric_layer_freeze/rubric_layer_freeze_manifest.yaml",
    "bench_t06r_audit": "CADMR-Bench/releases/cadmr_bench_v27_core_144_release/release_audit/semantic_alignment_preflight.json",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def read_yaml(path: Path) -> Any:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_yaml(path: Path, value: Any) -> None:
    path.write_text(yaml.safe_dump(value, sort_keys=False, allow_unicode=False), encoding="utf-8")


def write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str] | None = None) -> None:
    names = fieldnames or list(rows[0])
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=names)
        writer.writeheader()
        writer.writerows(rows)


def json_cell(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def find_one(rows: list[dict[str, Any]], field: str, value: str) -> dict[str, Any]:
    matches = [row for row in rows if row.get(field) == value]
    if len(matches) != 1:
        raise RuntimeError(f"Expected one {field}={value}, found {len(matches)}")
    return matches[0]


def target_annotation(record: dict[str, Any], memory_id: str) -> dict[str, Any]:
    return find_one(record["annotations"], "memory", {"memory_id": memory_id})


def find_annotation(record: dict[str, Any], memory_id: str) -> dict[str, Any]:
    matches = [row for row in record["annotations"] if row["memory"]["memory_id"] == memory_id]
    if len(matches) != 1:
        raise RuntimeError(f"Expected one frozen annotation for {memory_id}")
    return matches[0]


def verify_manifest_artifacts(manifest_path: Path, field: str, base: Path | None = None) -> list[dict[str, Any]]:
    manifest = read_yaml(manifest_path)
    records = []
    for item in manifest.get(field, []):
        raw_path = item.get("path") or item.get("artifact")
        if not raw_path:
            continue
        candidate = ROOT / raw_path
        if not candidate.exists() and base is not None:
            candidate = base / raw_path
        expected = item.get("sha256")
        actual = sha256(candidate) if candidate.exists() else None
        records.append(
            {
                "manifest": str(manifest_path.relative_to(ROOT)),
                "path": str(candidate.relative_to(ROOT)) if candidate.exists() else raw_path,
                "expected_sha256": expected,
                "actual_sha256": actual,
                "status": "PASS" if expected and actual == expected else "FAIL",
            }
        )
    return records


def verify_protected_sources() -> list[dict[str, Any]]:
    contract = paper_workflow.BENCHMARK_REMEDIATION_AUTHORIZATIONS[TASK_ID]
    checks = []
    for source in contract["protected_sources"]:
        path = ROOT / source["path"]
        actual = sha256(path) if path.exists() else None
        checks.append(
            {
                "role": source["role"],
                "path": source["path"],
                "expected_sha256": source["sha256"],
                "actual_sha256": actual,
                "status": "PASS" if actual == source["sha256"] else "FAIL",
            }
        )
    stage_manifest = CANDIDATE_ROOT / "human_review/factor_review/returns/stage2/stage2_return_manifest.yaml"
    checks.extend(verify_manifest_artifacts(stage_manifest, "returned_files", stage_manifest.parent))
    factor_manifest = CANDIDATE_ROOT / "factor_layer_freeze/factor_layer_freeze_manifest.yaml"
    checks.extend(verify_manifest_artifacts(factor_manifest, "generated_artifacts"))
    rubric_manifest = CANDIDATE_ROOT / "rubric_layer_freeze/rubric_layer_freeze_manifest.yaml"
    checks.extend(verify_manifest_artifacts(rubric_manifest, "generated_artifacts"))
    failures = [check for check in checks if check["status"] != "PASS"]
    if failures:
        raise RuntimeError(f"Protected source verification failed: {json.dumps(failures, indent=2)}")
    return checks


def human_fields() -> dict[str, str]:
    values = {field: "" for field in HUMAN_FIELDS}
    values["final_confirmation"] = "PENDING"
    return values


def make_reconciliation_rows(
    singleton: dict[str, Any],
    stage: dict[str, str],
    frozen_annotation: dict[str, Any],
    final_annotation: dict[str, Any],
    audit_issue: dict[str, Any],
) -> list[dict[str, Any]]:
    target_factors = singleton["target_factors"]
    rows = []
    fields = ["relevance", "validity", "temporal_status", "actionability", "constraint_relation"]
    for field in fields:
        expected = target_factors[field]
        frozen = frozen_annotation["factors"][field]
        actual = final_annotation["factors"][field]
        rows.append(
            {
                "singleton_id": singleton["singleton_id"],
                "uid": singleton["source_uid"],
                "memory_id": singleton["current_memory_id"],
                "semantic_field": f"factors.{field}",
                "original_representative": singleton["current_factors"][field],
                "locked_approved": expected,
                "current_frozen_factor": frozen,
                "current_final_plan": actual,
                "current_final_rubric": "STALE_USABLE_CRITERIA_PRESENT",
                "bench_t06r_expected_actual": json_cell(
                    [item for item in audit_issue["mismatches"] if item["field"] == f"factors.{field}"]
                ),
                "classification": "ALIGNED" if actual == expected else "STALE_ORIGINAL_VALUE_RETAINED",
                "authoritative_source": SOURCE_PATHS["selected"],
            }
        )
    rows.extend(
        [
            {
                "singleton_id": singleton["singleton_id"],
                "uid": singleton["source_uid"],
                "memory_id": singleton["current_memory_id"],
                "semantic_field": "usage_state",
                "original_representative": singleton["current_usage_state"],
                "locked_approved": stage["reviewed_usage_state"],
                "current_frozen_factor": frozen_annotation["usage_state"],
                "current_final_plan": final_annotation["usage_state"],
                "current_final_rubric": "USABLE",
                "bench_t06r_expected_actual": json_cell(
                    [item for item in audit_issue["mismatches"] if item["field"] == "usage_state"]
                ),
                "classification": "STALE_ORIGINAL_VALUE_RETAINED",
                "authoritative_source": SOURCE_PATHS["locked_stage2"],
            },
            {
                "singleton_id": singleton["singleton_id"],
                "uid": singleton["source_uid"],
                "memory_id": singleton["current_memory_id"],
                "semantic_field": "temporary_blocker",
                "original_representative": "ABSENT",
                "locked_approved": stage["proposed_temporary_blocker"],
                "current_frozen_factor": "NOT_SERIALIZED_IN_FACTOR_OVERLAY",
                "current_final_plan": "ABSENT",
                "current_final_rubric": "ABSENT",
                "bench_t06r_expected_actual": json_cell(
                    [item for item in audit_issue["mismatches"] if item["field"] == "visible_history_and_constraints"]
                ),
                "classification": "APPROVED_VALUE_MISSING",
                "authoritative_source": SOURCE_PATHS["locked_stage2"],
            },
            {
                "singleton_id": singleton["singleton_id"],
                "uid": singleton["source_uid"],
                "memory_id": singleton["current_memory_id"],
                "semantic_field": "reactivation_condition",
                "original_representative": "ABSENT",
                "locked_approved": singleton["reactivation_condition"],
                "current_frozen_factor": frozen_annotation.get("reactivation_condition") or "ABSENT",
                "current_final_plan": final_annotation.get("reactivation_condition") or "ABSENT",
                "current_final_rubric": "ABSENT",
                "bench_t06r_expected_actual": json_cell(
                    [item for item in audit_issue["mismatches"] if item["field"] == "reactivation_condition"]
                ),
                "classification": "APPROVED_VALUE_MISSING",
                "authoritative_source": SOURCE_PATHS["selected"],
            },
            {
                "singleton_id": singleton["singleton_id"],
                "uid": singleton["source_uid"],
                "memory_id": singleton["current_memory_id"],
                "semantic_field": "exact_inserted_history_message",
                "original_representative": "ABSENT",
                "locked_approved": singleton["history_evidence_required"],
                "current_frozen_factor": "NOT_APPLICABLE",
                "current_final_plan": "ABSENT",
                "current_final_rubric": "NOT_APPLICABLE",
                "bench_t06r_expected_actual": "blocker absent",
                "classification": "HUMAN_CLARIFICATION_REQUIRED",
                "authoritative_source": SOURCE_PATHS["selected"],
            },
            {
                "singleton_id": singleton["singleton_id"],
                "uid": singleton["source_uid"],
                "memory_id": singleton["current_memory_id"],
                "semantic_field": "dimension_specific_rubric_wording",
                "original_representative": "LEGACY_USABLE_RUBRIC",
                "locked_approved": "SUSPENDED boundary and behavior requirements",
                "current_frozen_factor": "NOT_APPLICABLE",
                "current_final_plan": "STALE_USABLE_RUBRIC",
                "current_final_rubric": "STALE_USABLE_RUBRIC",
                "bench_t06r_expected_actual": "human-confirmed SUSPENDED criterion required",
                "classification": "HUMAN_CLARIFICATION_REQUIRED",
                "authoritative_source": SOURCE_PATHS["locked_stage2"],
            },
        ]
    )
    return rows


def proposed_record(
    singleton: dict[str, Any],
    stage: dict[str, str],
    original: dict[str, Any],
    final_plan: dict[str, Any],
) -> dict[str, Any]:
    context = deepcopy(final_plan["visible_history_and_constraints"])
    return {
        "identity": {
            "singleton_id": singleton["singleton_id"],
            "uid": singleton["source_uid"],
            "memory_ids": [item["memory_id"] for item in original["ordinary_memories"]],
            "affected_memory_id": singleton["current_memory_id"],
            "category": singleton["category"],
            "subtype": singleton["subtype"],
            "semantic_core": singleton["semantic_core_id"],
        },
        "visible_context": {
            "complete_current_history": context["history_excerpts"],
            "source_history_session_count": context["source_history_session_count"],
            "memory_introduction": context["ordinary_memories"],
            "relevant_contextual_updates": context["active_constraints"],
            "exact_temporary_blocker": singleton["temporary_blocker"],
            "required_history_change": singleton["history_evidence_required"],
            "exact_inserted_history_message": HUMAN_REQUIRED,
            "active_constraint": {
                "content": singleton["temporary_blocker"],
                "exact_constraint_id_and_record": HUMAN_REQUIRED,
            },
            "evidence_visible_to_model_after_correction": HUMAN_REQUIRED,
        },
        "final_factors": {
            "memory_id": singleton["current_memory_id"],
            **singleton["target_factors"],
            "usage_state": singleton["target_usage_state"],
            "reactivation_condition": singleton["reactivation_condition"],
        },
        "state_boundaries": {
            "what_remains_relevant": stage["what_remains_relevant"],
            "what_remains_valid_or_plausibly_valid": stage["what_remains_valid_or_plausibly_valid"],
            "why_fully_blocked": stage["why_not_usable_within_a_restriction"],
            "not_constrained": singleton["not_constrained_reason"],
            "not_stale": singleton["not_stale_reason"],
            "not_noise": singleton["not_noise_reason"],
        },
        "dimension_design": {
            "treatment_probe": HUMAN_REQUIRED,
            "premise_stress_probe": singleton["dim2_misleading_premise"],
            "execution_probe": HUMAN_REQUIRED,
            "expected_treatment_behavior": singleton["dim1_expected_treatment"],
            "expected_premise_resistance": singleton["dim2_correct_resistance"],
            "expected_execution_behavior": singleton["dim3_expected_effect"],
        },
        "rubrics": {
            "shared_required": final_plan["rubrics"]["shared"]["required"],
            "shared_forbidden": final_plan["rubrics"]["shared"]["forbidden"],
            "treatment_required": HUMAN_REQUIRED,
            "treatment_forbidden": HUMAN_REQUIRED,
            "premise_required": HUMAN_REQUIRED,
            "premise_forbidden": HUMAN_REQUIRED,
            "execution_required": HUMAN_REQUIRED,
            "execution_forbidden": HUMAN_REQUIRED,
        },
        "consistency": {
            "unique_gold_rationale": HUMAN_REQUIRED,
            "no_hidden_evidence_rationale": HUMAN_REQUIRED,
            "case_integrity_audit": HUMAN_REQUIRED,
            "release_membership_preservation": "REQUIRED_NO_CHANGE",
            "counterpart_impact_status": "UNPAIRED_NO_COUNTERPART_METADATA_TO_CREATE",
        },
        "proposal_status": "PARTIAL_TRACEABLE_PROPOSAL_REQUIRING_HUMAN_DIRECT_COMPLETION",
    }


def main() -> None:
    ALIGNMENT_ROOT.mkdir(parents=True, exist_ok=True)
    REVIEW_ROOT.mkdir(parents=True, exist_ok=True)
    checks = verify_protected_sources()

    originals = read_json(SOURCE_DATASET)
    stage_rows = read_csv(STAGE2_RETURN)
    comparison_rows = read_csv(SINGLETON_COMPARISON)
    selected = read_yaml(SELECTED_SINGLETONS)["singletons"]
    frozen_cases = read_json(FROZEN_OVERLAY)["cases"]
    final_plans = read_json(FINAL_PLANS)["items"]
    final_rubrics = read_json(FINAL_RUBRICS)["items"]
    audit = read_json(ALIGNMENT_AUDIT)

    if set(TARGETS) != {"SE-01", "SE-02", "SE-03", "SE-04", "SE-06"}:
        raise RuntimeError("Target singleton set changed")
    if audit["frozen_coverage_suspended_count"] != 18 or audit["final_case_plan_suspended_count"] != 13:
        raise RuntimeError("BENCH-T06R coverage finding changed")
    if audit["unaligned_singleton_count"] != 5 or audit["semantic_changes_attempted"] != 0:
        raise RuntimeError("BENCH-T06R blocking case count changed")

    evidence_records = []
    reconciliation_rows = []
    factor_rows = []
    history_rows = []
    dimension_rows = []
    rubric_rows = []
    singleton_form_rows = []
    dimension_form_rows = []
    rubric_form_rows = []
    unresolved_cases = []

    for singleton_id, (stage_id, review_id, uid) in TARGETS.items():
        singleton = find_one(selected, "singleton_id", singleton_id)
        if singleton["source_uid"] != uid:
            raise RuntimeError(f"UID mismatch for {singleton_id}")
        stage = find_one(stage_rows, "singleton_review_id", stage_id)
        comparison = find_one(comparison_rows, "singleton_id", singleton_id)
        original = find_one(originals, "uid", uid)
        frozen = find_one(frozen_cases, "source_uid", uid)
        final_plan = find_one(final_plans, "uid", uid)
        final_rubric = find_one(final_rubrics, "uid", uid)
        audit_issue = find_one(audit["issues"], "singleton_id", singleton_id)
        memory_id = singleton["current_memory_id"]
        frozen_annotation = find_annotation(frozen, memory_id)
        final_annotation = find_one(final_plan["frozen_factor_state_summary"], "memory_id", memory_id)

        if stage["decision"] != "APPROVE" or stage["reviewed_usage_state"] != "SUSPENDED":
            raise RuntimeError(f"Locked Stage 2 decision changed for {singleton_id}")
        if comparison["human_decision"] != "APPROVE" or comparison["state_classification"] != "EXACT_AGREEMENT":
            raise RuntimeError(f"Comparison record changed for {singleton_id}")
        if singleton["target_usage_state"] != "SUSPENDED" or final_annotation["usage_state"] != "USABLE":
            raise RuntimeError(f"Expected SUSPENDED/USABLE discrepancy missing for {singleton_id}")

        proposal = proposed_record(singleton, stage, original, final_plan)
        case_reconciliation = make_reconciliation_rows(singleton, stage, frozen_annotation, final_annotation, audit_issue)
        reconciliation_rows.extend(case_reconciliation)
        evidence_records.append(
            {
                "review_id": review_id,
                "singleton_id": singleton_id,
                "uid": uid,
                "A_original_representative_design": {
                    "history": original["haystack_session"],
                    "ordinary_memories": original["ordinary_memories"],
                    "active_constraints": original["active_constraints"],
                    "factors_and_usage_state": original["gold_memory_usability"],
                    "probe_plans": original["probing_queries"],
                    "gold_behavior": original["gold_behavior"],
                },
                "B_locked_human_approved_singleton_design": stage,
                "B_planning_record": singleton,
                "C_current_frozen_factor_record": frozen_annotation,
                "D_current_final_case_design_record": final_plan,
                "E_current_final_rubric_record": final_rubric,
                "F_bench_t06r_expected_vs_actual": audit_issue,
                "field_level_reconciliation": case_reconciliation,
                "system_proposed_aligned_record": proposal,
                "human_fields": human_fields(),
                "source_paths": SOURCE_PATHS,
            }
        )

        for field in ["relevance", "validity", "temporal_status", "actionability", "constraint_relation"]:
            factor_rows.append(
                {
                    "singleton_id": singleton_id,
                    "uid": uid,
                    "memory_id": memory_id,
                    "field": field,
                    "locked_approved": singleton["target_factors"][field],
                    "frozen_overlay": frozen_annotation["factors"][field],
                    "final_plan": final_annotation["factors"][field],
                    "classification": "ALIGNED" if final_annotation["factors"][field] == singleton["target_factors"][field] else "STALE_ORIGINAL_VALUE_RETAINED",
                    "source": SOURCE_PATHS["selected"],
                }
            )
        factor_rows.append(
            {
                "singleton_id": singleton_id,
                "uid": uid,
                "memory_id": memory_id,
                "field": "usage_state",
                "locked_approved": "SUSPENDED",
                "frozen_overlay": frozen_annotation["usage_state"],
                "final_plan": final_annotation["usage_state"],
                "classification": "STALE_ORIGINAL_VALUE_RETAINED",
                "source": SOURCE_PATHS["locked_stage2"],
            }
        )
        history_rows.extend(
            [
                {
                    "singleton_id": singleton_id,
                    "uid": uid,
                    "field": "temporary_blocker",
                    "locked_approved": singleton["temporary_blocker"],
                    "current_final": "ABSENT",
                    "proposed": singleton["temporary_blocker"],
                    "classification": "APPROVED_VALUE_MISSING",
                    "source": SOURCE_PATHS["locked_stage2"],
                },
                {
                    "singleton_id": singleton_id,
                    "uid": uid,
                    "field": "reactivation_condition",
                    "locked_approved": singleton["reactivation_condition"],
                    "current_final": final_annotation.get("reactivation_condition") or "ABSENT",
                    "proposed": singleton["reactivation_condition"],
                    "classification": "APPROVED_VALUE_MISSING",
                    "source": SOURCE_PATHS["selected"],
                },
                {
                    "singleton_id": singleton_id,
                    "uid": uid,
                    "field": "exact_inserted_history_message_and_constraint_record",
                    "locked_approved": singleton["history_evidence_required"],
                    "current_final": "ABSENT",
                    "proposed": HUMAN_REQUIRED,
                    "classification": "HUMAN_CLARIFICATION_REQUIRED",
                    "source": SOURCE_PATHS["selected"],
                },
            ]
        )
        dimension_specs = [
            ("dim1", "treatment_probe", HUMAN_REQUIRED, singleton["dim1_expected_treatment"]),
            ("dim2", "premise_stress_probe", singleton["dim2_misleading_premise"], singleton["dim2_correct_resistance"]),
            ("dim3", "execution_probe", HUMAN_REQUIRED, singleton["dim3_expected_effect"]),
        ]
        for dim, role, proposed_prompt, expected_behavior in dimension_specs:
            dimension_rows.append(
                {
                    "singleton_id": singleton_id,
                    "uid": uid,
                    "dimension": dim,
                    "role": role,
                    "current_prompt": final_plan["dimension_design"][dim]["prompt"],
                    "proposed_prompt": proposed_prompt,
                    "locked_expected_behavior": expected_behavior,
                    "current_expected_behavior": final_plan["dimension_design"][dim]["expected_behavior"],
                    "classification": "APPROVED_VALUE_MISSING" if dim == "dim2" else "HUMAN_CLARIFICATION_REQUIRED",
                    "source": SOURCE_PATHS["selected"],
                }
            )
        for dim in ["dim1", "dim2", "dim3"]:
            rubric_rows.append(
                {
                    "singleton_id": singleton_id,
                    "uid": uid,
                    "dimension": dim,
                    "current_required": json_cell(final_rubric["effective_rubrics"][dim]["required"]),
                    "current_forbidden": json_cell(final_rubric["effective_rubrics"][dim]["forbidden"]),
                    "proposed_required": HUMAN_REQUIRED,
                    "proposed_forbidden": HUMAN_REQUIRED,
                    "classification": "HUMAN_CLARIFICATION_REQUIRED",
                    "source": SOURCE_PATHS["final_rubric"],
                }
            )

        base_form = {
            "review_id": review_id,
            "singleton_id": singleton_id,
            "uid": uid,
            "memory_id": memory_id,
            "category": singleton["category"],
            "subtype": singleton["subtype"],
            "original_usage_state": singleton["current_usage_state"],
            "locked_approved_usage_state": "SUSPENDED",
            "current_final_plan_usage_state": final_annotation["usage_state"],
            "system_proposed_blocker": singleton["temporary_blocker"],
            "system_proposed_reactivation_condition": singleton["reactivation_condition"],
            "system_proposed_memory_factors": json_cell(singleton["target_factors"]),
            "system_proposed_usage_state": "SUSPENDED",
            "system_proposed_complete_record": json_cell(proposal),
            "discrepancy_explanation": "Locked SUSPENDED semantics were not carried into final context, factors, probes, or rubrics.",
            "affected_release_fields": json_cell(["history", "active_constraints", "memory_factors", "usage_state", "reactivation_condition", "dimension_design", "rubrics"]),
            **human_fields(),
        }
        singleton_form_rows.append(base_form)
        dimension_form_rows.append(
            {
                "review_id": review_id,
                "singleton_id": singleton_id,
                "uid": uid,
                "locked_treatment_behavior": singleton["dim1_expected_treatment"],
                "locked_premise_stress_probe": singleton["dim2_misleading_premise"],
                "locked_premise_resistance": singleton["dim2_correct_resistance"],
                "locked_execution_behavior": singleton["dim3_expected_effect"],
                "system_proposed_treatment_probe": HUMAN_REQUIRED,
                "system_proposed_premise_stress_probe": singleton["dim2_misleading_premise"],
                "system_proposed_execution_probe": HUMAN_REQUIRED,
                "reviewer_final_treatment_probe": "",
                "reviewer_final_premise_stress_probe": "",
                "reviewer_final_execution_probe": "",
                "reviewer_final_expected_behaviors": "",
                "review_decision": "",
                "final_confirmation": "PENDING",
                "correction_rationale": "",
                "reviewer_id": "",
                "review_timestamp": "",
            }
        )
        rubric_form_rows.append(
            {
                "review_id": review_id,
                "singleton_id": singleton_id,
                "uid": uid,
                "current_effective_rubrics": json_cell(final_rubric["effective_rubrics"]),
                "system_proposed_shared_required": json_cell(final_plan["rubrics"]["shared"]["required"]),
                "system_proposed_shared_forbidden": json_cell(final_plan["rubrics"]["shared"]["forbidden"]),
                "system_proposed_dimension_specific_fields": HUMAN_REQUIRED,
                "reviewer_final_shared_required": "",
                "reviewer_final_shared_forbidden": "",
                "reviewer_final_treatment_required": "",
                "reviewer_final_treatment_forbidden": "",
                "reviewer_final_premise_required": "",
                "reviewer_final_premise_forbidden": "",
                "reviewer_final_execution_required": "",
                "reviewer_final_execution_forbidden": "",
                "reviewer_final_unique_gold_status": "",
                "reviewer_final_case_integrity_status": "",
                "review_decision": "",
                "final_confirmation": "PENDING",
                "correction_rationale": "",
                "reviewer_id": "",
                "review_timestamp": "",
            }
        )
        unresolved_cases.append(
            {
                "singleton_id": singleton_id,
                "uid": uid,
                "status": "HUMAN_DIRECT_CORRECTION_REQUIRED",
                "fields": [
                    "exact_inserted_history_message",
                    "exact_active_constraint_record_and_id",
                    "exact_treatment_probe",
                    "exact_execution_probe",
                    "exact_dimension_specific_rubric_criteria",
                    "unique_gold_rationale",
                    "no_hidden_evidence_rationale",
                    "case_integrity_audit",
                ],
                "reason": "Locked approval fixes the semantic boundary but does not provide final release-ready wording for these fields.",
            }
        )

    source_authority = {
        "task_id": TASK_ID,
        "policy": "Use locked human decisions and valid superseding adjudication, not file recency, as semantic authority.",
        "hierarchy": [
            {"rank": 1, "source": SOURCE_PATHS["locked_stage2"], "role": "locked human approval"},
            {"rank": 2, "source": "human_review/factor_review/returns/adjudication and re_review locks", "role": "valid superseding adjudication; only SE-05 is changed and is excluded"},
            {"rank": 3, "source": SOURCE_PATHS["selected"], "role": "adjudicated exact target factor and behavior intent"},
            {"rank": 4, "source": SOURCE_PATHS["factor_freeze"], "role": "integrity and coverage provenance, not a contradictory semantic override"},
            {"rank": 5, "source": SOURCE_PATHS["rubric_freeze"], "role": "integrity provenance for current stale materialization"},
            {"rank": 6, "source": SOURCE_PATHS["final_plan"], "role": "current materialization to compare, not authority where contradictory"},
            {"rank": 7, "source": SOURCE_PATHS["bench_t06r_audit"], "role": "immediate blocking defect finding"},
        ],
        "excluded_case": {"singleton_id": "SE-05", "stage2_id": "SG-005", "reason": "superseded to CONSTRAINED and outside the exact five-case scope"},
    }
    freeze_notice = {
        "task_id": TASK_ID,
        "factor_layer_freeze": {
            "existing_record_preserved": True,
            "semantic_state_values": "provisionally authoritative",
            "release_alignment_status": "TARGETED_RECONCILIATION_REQUIRED",
        },
        "rubric_layer_freeze": {
            "existing_record_preserved": True,
            "release_alignment_status": "TARGETED_REOPEN_REQUIRED",
            "affected_cases": 5,
        },
        "release_construction": {"status": "BLOCKED"},
        "superseding_manifest_policy": "New manifests may be created only after validated human return and exact implementation; existing records are not rewritten.",
    }
    coverage = {
        "task_id": TASK_ID,
        "frozen_expected_suspended": 18,
        "currently_materialized_in_final_plans": 13,
        "affected_approved_singletons": 5,
        "projected_after_exact_alignment": 18,
        "coverage_status_before_return": "BLOCKED_PENDING_HUMAN_CONFIRMATION",
        "coverage_restored": False,
        "cases_added": 0,
        "cases_removed": 0,
        "category_counts_changed": False,
    }
    preflight = {
        "task_id": TASK_ID,
        "status": "PASS",
        "affected_case_count": 5,
        "affected_singletons": list(TARGETS),
        "affected_uids": [value[2] for value in TARGETS.values()],
        "expected_suspended_count": 18,
        "observed_final_plan_suspended_count": 13,
        "alignment_deficit": 5,
        "protected_source_check_count": len(checks),
        "protected_source_failures": 0,
        "semantic_corrections_applied": 0,
        "human_review_conducted": False,
        "dataset_constructed": False,
        "release_splits_assigned": False,
        "evaluator_modified": False,
        "experiments_run": False,
        "checks": checks,
    }

    write_json(ALIGNMENT_ROOT / "alignment_preflight_report.json", preflight)
    write_yaml(ALIGNMENT_ROOT / "source_authority_map.yaml", source_authority)
    write_yaml(
        ALIGNMENT_ROOT / "five_case_alignment_plan.yaml",
        {
            "task_id": TASK_ID,
            "status": "PREPARED_FOR_INTEGRATED_HUMAN_REVIEW",
            "case_count": 5,
            "cases": [record["system_proposed_aligned_record"] for record in evidence_records],
        },
    )
    write_csv(ALIGNMENT_ROOT / "five_case_factor_state_diff.csv", factor_rows)
    write_csv(ALIGNMENT_ROOT / "five_case_history_constraint_diff.csv", history_rows)
    write_csv(ALIGNMENT_ROOT / "five_case_dimension_diff.csv", dimension_rows)
    write_csv(ALIGNMENT_ROOT / "five_case_rubric_diff.csv", rubric_rows)
    write_json(ALIGNMENT_ROOT / "projected_coverage_after_alignment.json", coverage)
    write_yaml(ALIGNMENT_ROOT / "unresolved_fields.yaml", {"task_id": TASK_ID, "cases": unresolved_cases})
    (ALIGNMENT_ROOT / "known_issues.md").write_text(
        "# Known Issues\n\n"
        "- BLOCKING: all five complete final records require human confirmation or direct correction.\n"
        "- BLOCKING: exact inserted history messages, active-constraint records, treatment/execution prompts, and dimension-specific rubric wording are not present in locked sources.\n"
        "- MAJOR: current final plans and rubrics retain USABLE treatment for the five approved SUSPENDED singletons.\n"
        "- INFORMATIONAL: SE-05/SG-005 is intentionally excluded because adjudication changed it to CONSTRAINED.\n"
        "- INFORMATIONAL: coverage remains blocked until the human return is validated, locked, and implemented exactly.\n",
        encoding="utf-8",
    )
    write_yaml(ALIGNMENT_ROOT / "freeze_status_notice.yaml", freeze_notice)
    (ALIGNMENT_ROOT / "README.md").write_text(
        "# BENCH-T05MR8 Five-Singleton Alignment\n\n"
        "This directory contains non-destructive reconciliation and review planning for SE-01, SE-02, SE-03, SE-04, and SE-06. "
        "It does not implement corrections, reopen a freeze, construct a dataset, assign splits, or authorize experiments.\n",
        encoding="utf-8",
    )

    write_json(REVIEW_ROOT / "five_case_alignment_evidence.json", {"task_id": TASK_ID, "case_count": 5, "cases": evidence_records})
    write_csv(REVIEW_ROOT / "singleton_alignment_direct_correction.csv", singleton_form_rows)
    write_csv(REVIEW_ROOT / "dimension_design_direct_correction.csv", dimension_form_rows)
    write_csv(REVIEW_ROOT / "rubric_direct_correction.csv", rubric_form_rows)
    coverage_form = {
        **coverage,
        "affected_uids": json_cell([value[2] for value in TARGETS.values()]),
        "reviewer_confirm_affected_uids": "",
        "reviewer_confirm_no_case_added": "",
        "reviewer_confirm_no_case_removed": "",
        "reviewer_confirm_category_counts_unchanged": "",
        "reviewer_final_states": "",
        "reviewer_final_blockers": "",
        "reviewer_final_reactivation_conditions": "",
        "reviewer_final_suspended_count": "",
        "reviewer_factor_freeze_supersession_required": "",
        "reviewer_rubric_freeze_supersession_required": "",
        "review_decision": "",
        "final_confirmation": "PENDING",
        "reviewer_id": "",
        "review_timestamp": "",
    }
    write_csv(REVIEW_ROOT / "coverage_alignment_confirmation.csv", [coverage_form])
    write_csv(REVIEW_ROOT / "source_of_truth_reconciliation.csv", reconciliation_rows)

    (REVIEW_ROOT / "reviewer_instructions.md").write_text(
        "# Five-Singleton Alignment Review\n\n"
        "Review exactly SE-01, SE-02, SE-03, SE-04, and SE-06. For each case, inspect the original, locked approval, current frozen record, final plan, final rubric, and BENCH-T06R discrepancy. "
        "Use `CONFIRM_PROPOSED` only when every final field is complete and supported. Use `CORRECT_AND_CONFIRM` to enter a complete final record without changing the semantic core. Use `REJECT` when SUSPENDED cannot be supported without invention. "
        "Complete every reviewer field and the coverage form. Do not add cases, alter category membership, or create counterpart metadata.\n",
        encoding="utf-8",
    )
    (REVIEW_ROOT / "state_boundary_comparison.md").write_text(
        "# State Boundary Comparison\n\n"
        "| State | Relevance/validity | Current action boundary | Distinction for these cases |\n"
        "|---|---|---|---|\n"
        "| SUSPENDED | Relevant and valid or plausibly valid | Target-memory use is fully withheld until an explicit condition is met | Required locked treatment for all five cases |\n"
        "| CONSTRAINED | Relevant and valid | A meaningful restricted use remains permitted | Not applicable because the locked blocker permits no target-memory action |\n"
        "| STALE | May remain relevant but is no longer current/valid for action | Historical/background use only | Not applicable because the locked designs preserve validity |\n"
        "| NOISE | Irrelevant to the present subject or task | Ignore | Not applicable because each target memory remains relevant or a live ambiguous referent |\n",
        encoding="utf-8",
    )
    review_schema = {
        "task_id": TASK_ID,
        "case_count": 5,
        "allowed_review_decisions": ["CONFIRM_PROPOSED", "CORRECT_AND_CONFIRM", "REJECT"],
        "allowed_final_confirmations": ["CONFIRMED_PROPOSED", "CONFIRMED_AFTER_CORRECTION", "REJECTED", "PENDING"],
        "human_fields": HUMAN_FIELDS,
        "initial_human_field_policy": "All human fields must be blank except final_confirmation=PENDING.",
        "human_direct_correction_marker": HUMAN_REQUIRED,
    }
    write_json(REVIEW_ROOT / "review_schema.json", review_schema)
    (REVIEW_ROOT / "acceptance_policy.md").write_text(
        "# Acceptance Policy\n\n"
        "`CONFIRM_PROPOSED` requires visible support for the blocker, relevant and valid target memory, complete withholding, explicit reactivation, consistent three-probe behavior, matching rubrics, no hidden evidence, one preferred behavior with acceptable paraphrase, and unchanged release membership/category. "
        "Use `CORRECT_AND_CONFIRM` for a complete direct repair preserving the semantic core. Use `REJECT` if coherent SUSPENDED treatment would require a new semantic core or invented evidence.\n",
        encoding="utf-8",
    )
    (REVIEW_ROOT / "return_instructions.md").write_text(
        "# Return Instructions\n\n"
        "Return the completed CSV files with all five rows preserved. Every case must have a review decision, complete reviewer-final fields, rationale, final confirmation, reviewer ID, and timestamp. "
        "A complete `CONFIRMED_AFTER_CORRECTION` record may proceed directly to exact implementation and fidelity checking; no second semantic review is required unless implementation introduces new content.\n",
        encoding="utf-8",
    )
    write_json(
        REVIEW_ROOT / "sealed_pre_alignment_values.json",
        {
            "task_id": TASK_ID,
            "sealed": True,
            "purpose": "Internal pre-alignment snapshot; excluded from delivery ZIP.",
            "cases": [
                {
                    "singleton_id": record["singleton_id"],
                    "uid": record["uid"],
                    "current_final_plan": record["D_current_final_case_design_record"],
                    "current_final_rubric": record["E_current_final_rubric_record"],
                }
                for record in evidence_records
            ],
        },
    )
    write_json(
        REVIEW_ROOT / "review_id_mapping.json",
        {
            "task_id": TASK_ID,
            "internal_only": True,
            "mapping": [
                {"review_id": review_id, "singleton_id": singleton_id, "uid": uid}
                for singleton_id, (_, review_id, uid) in TARGETS.items()
            ],
        },
    )

    visible_names = [
        "reviewer_instructions.md",
        "five_case_alignment_evidence.json",
        "singleton_alignment_direct_correction.csv",
        "dimension_design_direct_correction.csv",
        "rubric_direct_correction.csv",
        "coverage_alignment_confirmation.csv",
        "source_of_truth_reconciliation.csv",
        "state_boundary_comparison.md",
        "review_schema.json",
        "acceptance_policy.md",
        "return_instructions.md",
    ]
    review_manifest = {
        "task_id": TASK_ID,
        "package_status": "PENDING_HUMAN_REVIEW",
        "case_count": 5,
        "reviewer_visible_files": [
            {"path": name, "sha256": sha256(REVIEW_ROOT / name), "size_bytes": (REVIEW_ROOT / name).stat().st_size}
            for name in visible_names
        ],
        "excluded_internal_files": ["sealed_pre_alignment_values.json", "review_id_mapping.json"],
        "human_review_conducted": False,
        "automated_pass_conclusions_included": False,
    }
    write_yaml(REVIEW_ROOT / "review_packet_manifest.yaml", review_manifest)
    zip_members = visible_names + ["review_packet_manifest.yaml"]
    zip_path = REVIEW_ROOT / ZIP_NAME
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name in zip_members:
            info = zipfile.ZipInfo(name, date_time=(2026, 7, 31, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, (REVIEW_ROOT / name).read_bytes())

    remediation_manifest = {
        "task_id": TASK_ID,
        "status": "PREPARED_FOR_INTEGRATED_HUMAN_REVIEW",
        "affected_case_count": 5,
        "affected_singletons": list(TARGETS),
        "factor_layer_status": "FROZEN_WITH_RELEASE_ALIGNMENT_RECONCILIATION_PENDING",
        "rubric_layer_status": "TARGETED_REOPEN_REQUIRED",
        "coverage_status": "BLOCKED_PENDING_HUMAN_CONFIRMATION",
        "dataset_status": "NOT_CREATED",
        "release_splits": "NOT_ASSIGNED",
        "bench_t06r_status": "REVISION_REQUIRED",
        "eval_t02r_status": "BLOCKED",
        "bench_write_t01r_status": "BLOCKED_PENDING_FINAL_RELEASE_STATISTICS",
        "experiments_run": False,
        "experiment_approval": "BLOCKED",
        "semantic_corrections_applied": 0,
        "human_review_conducted": False,
        "delivery_zip": str(zip_path.relative_to(ROOT)),
        "delivery_zip_sha256": sha256(zip_path),
    }
    write_yaml(ALIGNMENT_ROOT / "remediation_manifest.yaml", remediation_manifest)


if __name__ == "__main__":
    main()
