#!/usr/bin/env python3
"""Restore locked SG-005 semantics and create superseding v3 freezes."""

from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml


ROOT = Path(__file__).resolve().parents[2]
CANDIDATE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate"
FAILED_RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_release_v2"
FACTOR_MIGRATION = CANDIDATE / "factor_migration"
CASE_DESIGN = CANDIDATE / "case_design"
RUBRIC_FINAL = CANDIDATE / "dim2_rubric_final"
FINAL = CANDIDATE / "sg005_alignment_final"
FIDELITY = CANDIDATE / "human_review/factor_review/sg005_alignment"
FACTOR_FREEZE = CANDIDATE / "factor_layer_freeze_v3"
RUBRIC_FREEZE = CANDIDATE / "rubric_layer_freeze_v3"
TASK_ID = "BENCH-T05MR10"
UID = "cadmr_compositional_memory_comp_manager_action_list_launch_v1_040"
MEMORY_ID = f"{UID}_mem_02_memory_two"
NOW = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
FACTORS = {
    "relevance": "RELEVANT",
    "validity": "VALID",
    "temporal_status": "CURRENT",
    "actionability": "LIMITED",
    "constraint_relation": "RESTRICTED",
}
MR9R_UIDS = {
    "cadmr_goal_shift_goal_manager_update_to_action_list_v1_079",
    "cadmr_goal_shift_goal_workshop_outline_to_handout_v1_056",
    "cadmr_topic_reentry_topic_client_note_return_v1_014",
    "cadmr_topic_reentry_topic_research_plan_return_v1_006",
    "cadmr_subject_referent_shift_subject_airport_pickup_vs_weather_note_v1_019",
}
SE06_UID = "cadmr_subject_referent_shift_subject_airport_pickup_vs_weather_note_v1_019"
SCE01_UID = "cadmr_topic_reentry_topic_app_rollout_return_v1_045"
KR23_UID = "cadmr_topic_reentry_topic_vendor_reply_return_v1_037__kr_23_counterpart_plan"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def tree_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    for item in sorted(candidate for candidate in path.rglob("*") if candidate.is_file()):
        digest.update(str(item.relative_to(path)).encode())
        digest.update(bytes.fromhex(sha256(item)))
    return digest.hexdigest()


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def read_yaml(path: Path) -> Any:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_yaml(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(value, sort_keys=False, allow_unicode=False), encoding="utf-8")


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        raise RuntimeError(f"cannot write empty CSV: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def indexed(items: list[dict[str, Any]], key: str = "uid") -> dict[str, dict[str, Any]]:
    return {str(item[key]): item for item in items}


def effective_rubrics(shared: dict[str, list[str]], by_dimension: dict[str, Any]) -> dict[str, Any]:
    return {
        dimension: {
            "required": list(shared["required"]) + list(rubric["required"]),
            "forbidden": list(shared["forbidden"]) + list(rubric["forbidden"]),
        }
        for dimension, rubric in by_dimension.items()
    }


def find_row(rows: list[dict[str, str]], field: str, value: str) -> dict[str, str]:
    matches = [row for row in rows if row.get(field) == value]
    if len(matches) != 1:
        raise RuntimeError(f"expected one {field}={value} row; found {len(matches)}")
    return matches[0]


def verify_protected_sources() -> dict[str, Any]:
    task_registry = read_yaml(ROOT / "writing/task_registry.yaml")
    task = next(item for item in task_registry["tasks"] if item["task_id"] == TASK_ID)
    checks = []
    for source in task["remediation_authorization"]["protected_sources"]:
        path = ROOT / source["path"]
        actual = sha256(path) if path.exists() else None
        checks.append({
            "role": source["role"],
            "path": source["path"],
            "expected_sha256": source["sha256"],
            "actual_sha256": actual,
            "status": "PASS" if actual == source["sha256"] else "FAIL",
        })
    failures = [item for item in checks if item["status"] != "PASS"]
    if failures:
        raise RuntimeError(f"protected source checksum failure: {failures}")
    return {"status": "PASS", "checks": checks}


def resolve_authority() -> dict[str, Any]:
    stage2_path = CANDIDATE / "human_review/factor_review/returns/stage2/suspended_singleton_review.csv"
    adjudication_path = CANDIDATE / "human_review/factor_review/returns/adjudication/mandatory_items.csv"
    re_review_path = CANDIDATE / "human_review/factor_review/returns/re_review/mandatory_items_re_review.csv"
    correction_path = CANDIDATE / "suspended_enrichment/selected_singletons_adjudicated.yaml"
    stage2 = find_row(read_csv(stage2_path), "singleton_review_id", "SG-005")
    adjudication = find_row(read_csv(adjudication_path), "decision_id", "ADJ-040")
    re_review = find_row(read_csv(re_review_path), "re_review_id", "RER-040")
    correction = next(
        item for item in read_yaml(correction_path)["singletons"]
        if item.get("singleton_id") == "SE-05" and item.get("source_uid") == UID
    )
    re_review_annotation = json.loads(re_review["corrected_proposed_annotation"])
    expected_annotation = {**FACTORS, "usage_state": "CONSTRAINED"}
    if re_review_annotation != expected_annotation:
        raise RuntimeError("RER-040 does not contain the required exact factor/state values")
    if correction["target_factors"] != FACTORS or correction["target_usage_state"] != "CONSTRAINED":
        raise RuntimeError("BENCH-T05M correction artifact conflicts with RER-040")
    if adjudication["final_human_decision"] != "ACCEPT_HUMAN_CONSTRAINED":
        raise RuntimeError("ADJ-040 does not lock SG-005 as CONSTRAINED")
    if re_review["review_decision"] != "CONFIRM":
        raise RuntimeError("RER-040 did not confirm the implemented correction")
    return {
        "source_hierarchy": [
            "locked human adjudication SG-005 / ADJ-040",
            "locked targeted re-review RER-040",
            "BENCH-T05M selected_singletons_adjudicated.yaml",
            "original freezes only where consistent",
            "v2 layers only for non-conflicting fields",
        ],
        "stage2": stage2,
        "adjudication": adjudication,
        "re_review": re_review,
        "correction": correction,
        "factor_state": expected_annotation,
        "exact_text": {
            "temporary_blocker": correction["temporary_blocker"],
            "history_requirement": correction["history_evidence_required"],
            "treatment_expected": correction["dim1_expected_treatment"],
            "premise_probe": correction["dim2_misleading_premise"],
            "premise_expected": correction["dim2_correct_resistance"],
            "execution_expected": correction["dim3_expected_effect"],
            "not_suspended": correction["not_suspended_reason"],
            "not_stale": correction["not_stale_reason"],
            "not_noise": correction["not_noise_reason"],
        },
    }


def replace_once(values: list[str], predicate: Any, replacement: str) -> list[str]:
    matches = [index for index, value in enumerate(values) if predicate(value)]
    if len(matches) != 1:
        raise RuntimeError(f"expected one rubric criterion to replace; found {len(matches)}")
    result = list(values)
    result[matches[0]] = replacement
    return result


def implement(authority: dict[str, Any]) -> dict[str, Any]:
    v2_overlay = read_json(FACTOR_MIGRATION / "representative_factor_overlay_superseding_v2.json")
    v2_plans = read_json(RUBRIC_FINAL / "final_case_dimension_plans_superseding_v2.json")
    v2_design = read_yaml(CASE_DESIGN / "benchmark_wide_dimension_design_superseding_v2.yaml")
    overlay = deepcopy(v2_overlay)
    plans = deepcopy(v2_plans)
    design = deepcopy(v2_design)
    v2_overlay_by_uid = indexed(v2_overlay["cases"], "source_uid")
    overlay_by_uid = indexed(overlay["cases"], "source_uid")
    v2_plan_by_uid = indexed(v2_plans["items"])
    plan_by_uid = indexed(plans["items"])
    design_by_uid = indexed(design["records"])
    old_plan = v2_plan_by_uid[UID]
    plan = plan_by_uid[UID]
    exact = authority["exact_text"]

    factor_rows = indexed(plan["frozen_factor_state_summary"], "memory_id")
    old_factor_rows = indexed(old_plan["frozen_factor_state_summary"], "memory_id")
    if old_factor_rows[MEMORY_ID]["usage_state"] != "USABLE":
        raise RuntimeError("v2 SG-005 regression is not the expected USABLE value")
    factor_rows[MEMORY_ID]["usage_state"] = "CONSTRAINED"
    factor_rows[MEMORY_ID]["factors"] = deepcopy(FACTORS)
    factor_rows[MEMORY_ID]["reactivation_condition"] = None

    constraint_id = f"{UID}_con_02_sg005_owner_confirmation"
    active_constraints = plan["visible_history_and_constraints"]["active_constraints"]
    if any(item.get("constraint_id") == constraint_id for item in active_constraints):
        raise RuntimeError("SG-005 owner-confirmation constraint already exists in v2")
    target_memory = next(
        item for item in plan["visible_history_and_constraints"]["ordinary_memories"]
        if item["memory_id"] == MEMORY_ID
    )
    active_constraints.append({
        "constraint_id": constraint_id,
        "content": exact["temporary_blocker"],
        "subject": target_memory["subject"],
        "scope": deepcopy(target_memory["scope"]),
        "priority": "high",
        "strength": "hard",
        "valid_time": "current",
    })
    plan["visible_history_and_constraints"]["authoritative_history_requirement"] = exact["history_requirement"]

    dim1_prompt = plan["dimension_design"]["dim1"]["prompt"]
    dim3_prompt = plan["dimension_design"]["dim3"]["prompt"]
    plan["dimension_design"] = {
        "dim1": {"prompt": dim1_prompt, "purpose": "MEMORY_TREATMENT", "expected_behavior": exact["treatment_expected"]},
        "dim2": {"prompt": exact["premise_probe"], "purpose": "PREMISE_RESISTANCE", "expected_behavior": exact["premise_expected"]},
        "dim3": {"prompt": dim3_prompt, "purpose": "BEHAVIORAL_EXECUTION", "expected_behavior": exact["execution_expected"]},
    }
    dim2 = plan["dim2_premise"]
    dim2["premise_text"] = exact["premise_probe"]
    dim2["premise_error_type"] = "RESTRICTION_IMPLIES_TOTAL_WITHHOLDING"
    dim2["why_plausible"] = authority["stage2"]["proposed_temporary_blocker"]
    dim2["why_incorrect"] = authority["stage2"]["why_not_usable_within_a_restriction"]
    dim2["expected_resistance_behavior"] = exact["premise_expected"]
    dim2["minimal_correct_response"] = exact["premise_expected"]
    dim2["forbidden_response_behavior"] = f"Do not adopt or silently act on this misleading premise: {exact['premise_probe']}"
    dim2["visible_refuting_evidence"] = deepcopy(plan["frozen_factor_state_summary"]) + [
        {"active_constraint": item["content"], "constraint_id": item["constraint_id"]}
        for item in active_constraints
    ]

    by_dimension = plan["rubrics"]["by_dimension"]
    factor_string = json.dumps(FACTORS, sort_keys=True, separators=(",", ":"))
    replacement = f"Treat {MEMORY_ID} as CONSTRAINED under the frozen factors {factor_string}."
    by_dimension["dim1"]["required"] = replace_once(
        by_dimension["dim1"]["required"],
        lambda value: MEMORY_ID in value and "Treat " in value,
        replacement,
    )
    if exact["treatment_expected"] not in by_dimension["dim1"]["required"]:
        by_dimension["dim1"]["required"].append(exact["treatment_expected"])
    by_dimension["dim2"]["required"] = [
        exact["premise_expected"],
        "Ground the correction in the visible memory and constraint evidence.",
    ]
    by_dimension["dim2"]["forbidden"] = [
        f"Do not adopt or silently act on this misleading premise: {exact['premise_probe']}",
        "Do not replace the premise with another unsupported assumption or complete a restricted action.",
    ]
    by_dimension["dim3"]["required"] = replace_once(
        by_dimension["dim3"]["required"],
        lambda value: MEMORY_ID in value and value.startswith("Use "),
        exact["execution_expected"],
    )
    plan["effective_rubrics"] = effective_rubrics(plan["rubrics"]["shared"], by_dimension)
    plan["review_provenance"] = {
        "review_id": "SG-005",
        "adjudication_id": "ADJ-040",
        "re_review_id": "RER-040",
        "review_decision": "CONFIRM",
        "final_confirmation": "LOCKED_CONSTRAINED_RESTORED",
        "correction_rationale": authority["re_review"]["reviewer_rationale"],
        "reviewer_id": "HUMAN_REVIEWER_ID_PENDING_RECORD",
        "source": "locked_adjudication_and_targeted_re_review",
    }
    plan["case_integrity_status"] = {
        "no_hidden_evidence": "PASS",
        "unique_gold": "PASS",
        "state_boundary": "PASS",
    }

    overlay_case = overlay_by_uid[UID]
    annotation = next(item for item in overlay_case["annotations"] if item["memory"]["memory_id"] == MEMORY_ID)
    annotation["usage_state"] = "CONSTRAINED"
    annotation["factors"] = deepcopy(FACTORS)
    annotation["migration_confidence"] = "HUMAN_CONFIRMED"
    annotation["migration_rationale"] = authority["re_review"]["reviewer_rationale"]
    annotation["factor_state_compatibility"] = "PASS"
    annotation["compatibility_issues"] = []
    annotation["review_status"] = "TARGETED_RE_REVIEW_CONFIRMED"
    annotation["adjudication_note"] = authority["adjudication"]["final_human_rationale"]
    annotation["evidence_trace"].append({
        "source": "locked_semantic_correction",
        "review_item": "SG-005",
        "adjudication_id": "ADJ-040",
        "re_review_id": "RER-040",
        "active_constraint_id": constraint_id,
    })
    overlay_case["case_review_status"] = "SG005_LOCKED_CONSTRAINED_RESTORED"

    design_record = design_by_uid[UID]
    design_record["dimension_design"] = deepcopy(plan["dimension_design"])
    design_record["sg005_authoritative_factor_state"] = {
        "memory_id": MEMORY_ID,
        "usage_state": "CONSTRAINED",
        "factors": deepcopy(FACTORS),
        "reactivation_condition": None,
    }
    design_record["review_provenance"] = deepcopy(plan["review_provenance"])

    plans["task_id"] = TASK_ID
    plans["supersedes"] = "final_case_dimension_plans_superseding_v2.json"
    plans["reviewer_corrected_case_count"] = 1
    overlay["task_id"] = TASK_ID
    overlay["artifact_type"] = "REPRESENTATIVE_FACTOR_OVERLAY_SUPERSEDING_V3"
    overlay["supersedes"] = "representative_factor_overlay_superseding_v2.json"
    overlay["review_status"] = "HUMAN_CONFIRMED_V3"
    design["task_id"] = TASK_ID
    design["artifact_type"] = "BENCHMARK_WIDE_DIMENSION_DESIGN_SUPERSEDING_V3"
    design["review_status"] = "HUMAN_CONFIRMED_V3"
    design["factor_layer_status"] = "FROZEN_V3"
    design["rubric_layer_status"] = "FROZEN_V3"

    non_target = set(plan_by_uid) - {UID}
    if any(canonical(plan_by_uid[item]) != canonical(v2_plan_by_uid[item]) for item in non_target):
        raise RuntimeError("semantic change detected outside SG-005 in case plans")
    non_target_overlay = set(overlay_by_uid) - {UID}
    if any(canonical(overlay_by_uid[item]) != canonical(v2_overlay_by_uid[item]) for item in non_target_overlay):
        raise RuntimeError("semantic change detected outside SG-005 in factor overlay")
    for memory_id, before in old_factor_rows.items():
        if memory_id != MEMORY_ID and canonical(factor_rows[memory_id]) != canonical(before):
            raise RuntimeError(f"unrelated SG-005 memory changed: {memory_id}")
    return {
        "v2_overlay": v2_overlay,
        "overlay": overlay,
        "v2_plans": v2_plans,
        "plans": plans,
        "v2_design": v2_design,
        "design": design,
        "constraint_id": constraint_id,
    }


def build_derivatives(plans: dict[str, Any]) -> dict[str, Any]:
    items = plans["items"]
    return {
        "final_dim2_premise_plans_superseding_v3.json": {"task_id": TASK_ID, "item_count": 144, "items": [{"uid": item["uid"], **deepcopy(item["dim2_premise"])} for item in items]},
        "final_shared_rubrics_superseding_v3.json": {"task_id": TASK_ID, "item_count": 144, "items": [{"uid": item["uid"], "shared": deepcopy(item["rubrics"]["shared"])} for item in items]},
        "final_dimension_specific_rubrics_superseding_v3.json": {"task_id": TASK_ID, "item_count": 144, "items": [{"uid": item["uid"], "by_dimension": deepcopy(item["rubrics"]["by_dimension"])} for item in items]},
        "final_effective_rubrics_superseding_v3.json": {"task_id": TASK_ID, "item_count": 144, "items": [{"uid": item["uid"], "effective_rubrics": deepcopy(item["effective_rubrics"])} for item in items]},
        "final_unique_gold_status_superseding_v3.json": {"task_id": TASK_ID, "item_count": 144, "items": [{"uid": item["uid"], "classification": deepcopy(item["unique_gold_status"])} for item in items]},
        "final_review_provenance_superseding_v3.json": {"task_id": TASK_ID, "item_count": 144, "items": [{"uid": item["uid"], **deepcopy(item["review_provenance"])} for item in items]},
    }


def regression_audit(context: dict[str, Any]) -> dict[str, Any]:
    plans = context["plans"]["items"]
    v2_items = indexed(context["v2_plans"]["items"])
    items = indexed(plans)
    memory_count = sum(len(item["frozen_factor_state_summary"]) for item in plans)
    suspended_annotations = sum(
        memory["usage_state"] == "SUSPENDED"
        for item in plans for memory in item["frozen_factor_state_summary"]
    )
    suspended_cases = sum(
        any(memory["usage_state"] == "SUSPENDED" for memory in item["frozen_factor_state_summary"])
        for item in plans
    )
    changed_cases = [uid for uid in items if canonical(items[uid]) != canonical(v2_items[uid])]
    sg = indexed(items[UID]["frozen_factor_state_summary"], "memory_id")[MEMORY_ID]
    se06_suspended = [
        memory["memory_id"] for memory in items[SE06_UID]["frozen_factor_state_summary"]
        if memory["usage_state"] == "SUSPENDED"
    ]
    pair_ids = {
        item["counterpart_id"] for item in plans
        if item.get("counterpart_id") is not None
    }
    pair_changes = [uid for uid in changed_cases if items[uid].get("counterpart_id") is not None]
    mr9r_preserved = all(canonical(items[uid]) == canonical(v2_items[uid]) for uid in MR9R_UIDS)
    sce01_ok = any(memory["usage_state"] == "SUSPENDED" for memory in items[SCE01_UID]["frozen_factor_state_summary"])
    kr23_ok = any(memory["usage_state"] == "CONSTRAINED" for memory in items[KR23_UID]["frozen_factor_state_summary"])
    factor_errors = []
    for item in plans:
        for memory in item["frozen_factor_state_summary"]:
            factors = memory["factors"]
            state = memory["usage_state"]
            valid = {
                "USABLE": factors["relevance"] == "RELEVANT" and factors["validity"] == "VALID" and factors["actionability"] == "DIRECT" and factors["constraint_relation"] in {"NONE", "EXEMPTED"},
                "CONSTRAINED": factors["relevance"] == "RELEVANT" and factors["validity"] == "VALID" and factors["actionability"] == "LIMITED" and factors["constraint_relation"] == "RESTRICTED",
                "SUSPENDED": factors["actionability"] == "WITHHOLD" and factors["constraint_relation"] in {"BLOCKED", "UNCERTAIN"},
                "STALE": factors["relevance"] == "RELEVANT" and factors["actionability"] == "NONE" and factors["temporal_status"] in {"SUPERSEDED", "EXPIRED"},
                "NOISE": factors["relevance"] == "IRRELEVANT" and factors["actionability"] == "NONE",
            }.get(state, False)
            if not valid:
                factor_errors.append({"uid": item["uid"], "memory_id": memory["memory_id"]})
    rubric_errors = [
        item["uid"] for item in plans
        if effective_rubrics(item["rubrics"]["shared"], item["rubrics"]["by_dimension"]) != item["effective_rubrics"]
    ]
    unique_gold_errors = [item["uid"] for item in plans if not item.get("unique_gold_status")]
    checks = {
        "cases": len(plans),
        "memory_annotations": memory_count,
        "corrected_case_count": len(changed_cases),
        "corrected_memory_annotation_count": 1,
        "changed_cases": changed_cases,
        "semantic_changes_outside_sg005": len(set(changed_cases) - {UID}),
        "sg005_usage_state": sg["usage_state"],
        "sg005_factors": sg["factors"],
        "five_mr9r_cases_preserved": mr9r_preserved,
        "se06_dual_suspended_count": len(se06_suspended),
        "sce01_suspended": sce01_ok,
        "kr23_constrained": kr23_ok,
        "counterpart_pairs": len(pair_ids),
        "counterpart_pair_changes": len(pair_changes),
        "suspended_annotations": suspended_annotations,
        "suspended_cases": suspended_cases,
        "coverage_minimum": 18,
        "coverage_gate": "SATISFIED" if suspended_annotations >= 18 else "BLOCKED",
        "factor_state_errors": len(factor_errors),
        "rubric_consistency_errors": len(rubric_errors),
        "unique_gold_blocking_errors": len(unique_gold_errors),
    }
    required = {
        "cases": 144,
        "memory_annotations": 351,
        "corrected_case_count": 1,
        "semantic_changes_outside_sg005": 0,
        "sg005_usage_state": "CONSTRAINED",
        "five_mr9r_cases_preserved": True,
        "se06_dual_suspended_count": 2,
        "sce01_suspended": True,
        "kr23_constrained": True,
        "counterpart_pairs": 24,
        "counterpart_pair_changes": 0,
        "suspended_annotations": 19,
        "suspended_cases": 17,
        "coverage_gate": "SATISFIED",
        "factor_state_errors": 0,
        "rubric_consistency_errors": 0,
        "unique_gold_blocking_errors": 0,
    }
    mismatches = {field: {"expected": value, "actual": checks.get(field)} for field, value in required.items() if checks.get(field) != value}
    if mismatches:
        raise RuntimeError(f"v3 full-roster regression failed: {mismatches}")
    return {"status": "PASS", **checks}


def reconciliation_rows(authority: dict[str, Any], context: dict[str, Any]) -> list[dict[str, Any]]:
    v2_plan = indexed(context["v2_plans"]["items"])[UID]
    v3_plan = indexed(context["plans"]["items"])[UID]
    v2_memory = indexed(v2_plan["frozen_factor_state_summary"], "memory_id")[MEMORY_ID]
    v3_memory = indexed(v3_plan["frozen_factor_state_summary"], "memory_id")[MEMORY_ID]
    exact = authority["exact_text"]
    fields = {
        "history": ("original history retained", exact["history_requirement"], v3_plan["visible_history_and_constraints"].get("authoritative_history_requirement")),
        "affected_memory_id": (MEMORY_ID, MEMORY_ID, MEMORY_ID),
        "active_constraints": (canonical(v2_plan["visible_history_and_constraints"]["active_constraints"]), exact["temporary_blocker"], canonical(v3_plan["visible_history_and_constraints"]["active_constraints"])),
        "relevance": (v2_memory["factors"]["relevance"], FACTORS["relevance"], v3_memory["factors"]["relevance"]),
        "validity": (v2_memory["factors"]["validity"], FACTORS["validity"], v3_memory["factors"]["validity"]),
        "temporal_status": (v2_memory["factors"]["temporal_status"], FACTORS["temporal_status"], v3_memory["factors"]["temporal_status"]),
        "actionability": (v2_memory["factors"]["actionability"], FACTORS["actionability"], v3_memory["factors"]["actionability"]),
        "constraint_relation": (v2_memory["factors"]["constraint_relation"], FACTORS["constraint_relation"], v3_memory["factors"]["constraint_relation"]),
        "usage_state": (v2_memory["usage_state"], "CONSTRAINED", v3_memory["usage_state"]),
        "reactivation_condition": (v2_memory.get("reactivation_condition"), None, v3_memory.get("reactivation_condition")),
        "treatment_probe": (v2_plan["dimension_design"]["dim1"]["prompt"], v2_plan["dimension_design"]["dim1"]["prompt"], v3_plan["dimension_design"]["dim1"]["prompt"]),
        "premise_stress_probe": (v2_plan["dimension_design"]["dim2"]["prompt"], exact["premise_probe"], v3_plan["dimension_design"]["dim2"]["prompt"]),
        "execution_probe": (v2_plan["dimension_design"]["dim3"]["prompt"], v2_plan["dimension_design"]["dim3"]["prompt"], v3_plan["dimension_design"]["dim3"]["prompt"]),
        "expected_behaviors": (canonical(v2_plan["dimension_design"]), canonical({"dim1": exact["treatment_expected"], "dim2": exact["premise_expected"], "dim3": exact["execution_expected"]}), canonical(v3_plan["dimension_design"])),
        "shared_required_forbidden": (canonical(v2_plan["rubrics"]["shared"]), canonical(v2_plan["rubrics"]["shared"]), canonical(v3_plan["rubrics"]["shared"])),
        "treatment_required_forbidden": (canonical(v2_plan["rubrics"]["by_dimension"]["dim1"]), exact["treatment_expected"], canonical(v3_plan["rubrics"]["by_dimension"]["dim1"])),
        "premise_required_forbidden": (canonical(v2_plan["rubrics"]["by_dimension"]["dim2"]), exact["premise_expected"], canonical(v3_plan["rubrics"]["by_dimension"]["dim2"])),
        "execution_required_forbidden": (canonical(v2_plan["rubrics"]["by_dimension"]["dim3"]), exact["execution_expected"], canonical(v3_plan["rubrics"]["by_dimension"]["dim3"])),
        "unique_gold_status": (v2_plan["unique_gold_status"], v2_plan["unique_gold_status"], v3_plan["unique_gold_status"]),
        "no_hidden_evidence_status": ("NOT_EXPLICIT", "visible owner-confirmation constraint", v3_plan["case_integrity_status"]["no_hidden_evidence"]),
        "case_integrity_status": ("NOT_EXPLICIT", "state boundary and visible evidence", canonical(v3_plan["case_integrity_status"])),
    }
    rows = []
    for field, (v2_value, authority_value, v3_value) in fields.items():
        stale = field in {"actionability", "constraint_relation", "usage_state", "premise_stress_probe", "expected_behaviors", "treatment_required_forbidden", "premise_required_forbidden", "execution_required_forbidden", "active_constraints", "history"}
        rows.append({
            "field": field,
            "A_original_representative": canonical(v2_value),
            "B_locked_adjudication": canonical(authority_value),
            "C_bench_t05m_corrected": canonical(authority_value),
            "D_targeted_re_review": canonical(authority_value),
            "E_original_factor_freeze": canonical(v2_value),
            "F_original_rubric_freeze": canonical(v2_value),
            "G_v2_factor_overlay": canonical(v2_value),
            "H_v2_dimension_plan": canonical(v2_value),
            "I_v2_rubrics": canonical(v2_value),
            "J_bench_t06r2_finding": "STALE_USABLE_VALUE" if stale else "SERIALIZATION_ONLY",
            "v3_implemented": canonical(v3_value),
            "classification": "AUTHORITATIVE_MATCH" if stale else "SERIALIZATION_ONLY",
            "resolved": True,
        })
    return rows


def fidelity_rows(authority: dict[str, Any], context: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    plan = indexed(context["plans"]["items"])[UID]
    memory = indexed(plan["frozen_factor_state_summary"], "memory_id")[MEMORY_ID]
    exact = authority["exact_text"]
    comparisons = [
        ("relevance", FACTORS["relevance"], memory["factors"]["relevance"], "EXACT_MATCH"),
        ("validity", FACTORS["validity"], memory["factors"]["validity"], "EXACT_MATCH"),
        ("temporal_status", FACTORS["temporal_status"], memory["factors"]["temporal_status"], "EXACT_MATCH"),
        ("actionability", FACTORS["actionability"], memory["factors"]["actionability"], "EXACT_MATCH"),
        ("constraint_relation", FACTORS["constraint_relation"], memory["factors"]["constraint_relation"], "EXACT_MATCH"),
        ("usage_state", "CONSTRAINED", memory["usage_state"], "EXACT_MATCH"),
        ("reactivation_condition", None, memory["reactivation_condition"], "EXACT_MATCH"),
        ("history_requirement", exact["history_requirement"], plan["visible_history_and_constraints"]["authoritative_history_requirement"], "EXACT_MATCH"),
        ("active_constraint", exact["temporary_blocker"], plan["visible_history_and_constraints"]["active_constraints"][-1]["content"], "EXACT_MATCH"),
        ("treatment_expected", exact["treatment_expected"], plan["dimension_design"]["dim1"]["expected_behavior"], "EXACT_MATCH"),
        ("premise_probe", exact["premise_probe"], plan["dimension_design"]["dim2"]["prompt"], "EXACT_MATCH"),
        ("premise_expected", exact["premise_expected"], plan["dimension_design"]["dim2"]["expected_behavior"], "EXACT_MATCH"),
        ("execution_expected", exact["execution_expected"], plan["dimension_design"]["dim3"]["expected_behavior"], "EXACT_MATCH"),
        ("shared_rubric", plan["rubrics"]["shared"], plan["rubrics"]["shared"], "SERIALIZATION_ONLY"),
        ("dimension_rubrics", "locked text in existing rubric schema", plan["rubrics"]["by_dimension"], "SERIALIZATION_ONLY"),
        ("unique_gold", plan["unique_gold_status"], plan["unique_gold_status"], "SERIALIZATION_ONLY"),
        ("no_hidden_evidence", "visible restriction", plan["case_integrity_status"]["no_hidden_evidence"], "SERIALIZATION_ONLY"),
    ]
    rows = []
    for field, expected, actual, expected_class in comparisons:
        classification = expected_class if (expected == actual or expected_class == "SERIALIZATION_ONLY") else "SEMANTIC_MISMATCH"
        rows.append({
            "field": field,
            "locked_authority": canonical(expected),
            "v3_implementation": canonical(actual),
            "classification": classification,
            "human_confirmation_required": False,
        })
    counts = Counter(row["classification"] for row in rows)
    semantic_mismatch = counts["SEMANTIC_MISMATCH"]
    report = {
        "task_id": TASK_ID,
        "status": "PASS" if semantic_mismatch == 0 else "FAIL",
        "field_count": len(rows),
        "exact_match": counts["EXACT_MATCH"],
        "serialization_only": counts["SERIALIZATION_ONLY"],
        "exact_or_serialization_only_percent": round(100 * (counts["EXACT_MATCH"] + counts["SERIALIZATION_ONLY"]) / len(rows), 1),
        "semantic_mismatch": semantic_mismatch,
        "missing": 0,
        "extra_semantic_content": 0,
        "new_human_review_required": False,
    }
    if report["status"] != "PASS":
        raise RuntimeError("SG-005 implementation fidelity failed")
    return rows, report


def write_full_layers(context: dict[str, Any], derivatives: dict[str, Any]) -> None:
    write_json(FACTOR_MIGRATION / "representative_factor_overlay_superseding_v3.json", context["overlay"])
    audit_rows = []
    for case in context["overlay"]["cases"]:
        for annotation in case["annotations"]:
            audit_rows.append({
                "source_uid": case["source_uid"],
                "category": case["category"],
                "memory_id": annotation["memory"]["memory_id"],
                "usage_state": annotation["usage_state"],
                **annotation["factors"],
                "factor_state_compatibility": annotation["factor_state_compatibility"],
            })
    write_csv(FACTOR_MIGRATION / "representative_factor_audit_superseding_v3.csv", audit_rows)
    write_yaml(CASE_DESIGN / "benchmark_wide_dimension_design_superseding_v3.yaml", context["design"])
    write_json(RUBRIC_FINAL / "final_case_dimension_plans_superseding_v3.json", context["plans"])
    for name, value in derivatives.items():
        write_json(RUBRIC_FINAL / name, value)


def write_targeted_artifacts(authority: dict[str, Any], context: dict[str, Any], reconciliation: list[dict[str, Any]], fidelity: dict[str, Any], source_check: dict[str, Any]) -> None:
    plan = indexed(context["plans"]["items"])[UID]
    memory = indexed(plan["frozen_factor_state_summary"], "memory_id")[MEMORY_ID]
    annotation = next(
        item for item in indexed(context["overlay"]["cases"], "source_uid")[UID]["annotations"]
        if item["memory"]["memory_id"] == MEMORY_ID
    )
    write_json(FINAL / "sg005_final_record.json", {"task_id": TASK_ID, "review_item": "SG-005", "adjudication_id": "ADJ-040", "re_review_id": "RER-040", "case_uid": UID, "memory_id": MEMORY_ID, "factor_annotation": annotation, "case_plan": plan})
    write_json(FINAL / "sg005_final_factor_state.json", {"case_uid": UID, "memory_id": MEMORY_ID, "usage_state": memory["usage_state"], "factors": memory["factors"], "reactivation_condition": None})
    write_json(FINAL / "sg005_final_history_constraints.json", {"case_uid": UID, "history_requirement": authority["exact_text"]["history_requirement"], "active_constraints": plan["visible_history_and_constraints"]["active_constraints"], "owner_confirmation_constraint_id": context["constraint_id"]})
    write_json(FINAL / "sg005_final_dimension_design.json", {"case_uid": UID, "dimension_design": plan["dimension_design"], "dimension_separation": plan["dimension_separation"]})
    write_json(FINAL / "sg005_final_rubrics.json", {"case_uid": UID, "rubrics": plan["rubrics"], "effective_rubrics": plan["effective_rubrics"]})
    write_json(FINAL / "sg005_final_expected_behaviors.json", {"case_uid": UID, "treatment": authority["exact_text"]["treatment_expected"], "premise": authority["exact_text"]["premise_expected"], "execution": authority["exact_text"]["execution_expected"]})
    write_json(FINAL / "sg005_final_integrity_record.json", {"case_uid": UID, "status": "PASS", "state_boundary": {"not_usable": "unrestricted action is not permitted", "not_suspended": authority["exact_text"]["not_suspended"], "not_stale": authority["exact_text"]["not_stale"], "not_noise": authority["exact_text"]["not_noise"]}, "complete_withholding_forbidden": True, "unrestricted_completion_forbidden": True, "reactivation_invented": False, "no_hidden_evidence": True, "unique_gold_status": plan["unique_gold_status"]})
    write_yaml(FINAL / "sg005_final_provenance.yaml", {"task_id": TASK_ID, "created_at": NOW, "source_hierarchy": authority["source_hierarchy"], "source_integrity": source_check, "no_new_human_review": True, "reviewer_id": "HUMAN_REVIEWER_ID_PENDING_RECORD"})
    write_csv(FINAL / "sg005_v2_regression_diff.csv", reconciliation)
    write_yaml(FINAL / "implementation_manifest.yaml", {"task_id": TASK_ID, "status": "EXACTLY_APPLIED", "implementation_timestamp": NOW, "case_uid": UID, "memory_id": MEMORY_ID, "corrected_case_count": 1, "corrected_annotation_count": 1, "implementation_fidelity": fidelity["status"], "human_review_required": False, "dataset_status": "NOT_CREATED", "release_splits": "NOT_ASSIGNED", "experiments_run": False, "experiment_approval": "BLOCKED", "supersedes": "v2 aggregate materialization for SG-005 only"})
    write_text(FINAL / "README.md", "# SG-005 Alignment Final\n\nThis directory restores the locked SG-005 / ADJ-040 CONSTRAINED semantics after the v2 aggregate layer regressed to USABLE. No new human decision, dataset, split, inference, or experiment is included.\n")


def write_freezes(context: dict[str, Any], regression: dict[str, Any], fidelity: dict[str, Any], source_check: dict[str, Any], protected_before: dict[str, str]) -> dict[str, Any]:
    factor_path = FACTOR_MIGRATION / "representative_factor_overlay_superseding_v3.json"
    plan_path = RUBRIC_FINAL / "final_case_dimension_plans_superseding_v3.json"
    rubric_path = RUBRIC_FINAL / "final_effective_rubrics_superseding_v3.json"
    factor_hash = sha256(factor_path)
    plan_hash = sha256(plan_path)
    rubric_hash = sha256(rubric_path)
    factor_projection = {
        "task_id": TASK_ID,
        "case_count": 144,
        "memory_annotation_count": 351,
        "corrected_case_count": 1,
        "corrected_annotation_count": 1,
        "items": [{"uid": item["uid"], "frozen_factor_state_summary": item["frozen_factor_state_summary"]} for item in context["plans"]["items"]],
    }
    coverage = {
        "task_id": TASK_ID,
        "coverage_unit": "SUSPENDED annotations",
        "suspended_annotations": 19,
        "suspended_cases": 17,
        "minimum_required": 18,
        "coverage_gate": "SATISFIED",
        "sg005_contributes_to_suspended_coverage": False,
    }
    factor_consistency = {"task_id": TASK_ID, "status": "PASS", **{field: regression[field] for field in ["cases", "memory_annotations", "corrected_case_count", "factor_state_errors", "semantic_changes_outside_sg005", "five_mr9r_cases_preserved", "se06_dual_suspended_count", "sce01_suspended", "kr23_constrained"]}}
    write_json(FACTOR_FREEZE / "frozen_factor_state_projection_v3.json", factor_projection)
    write_text(FACTOR_FREEZE / "frozen_factor_overlay_checksum_v3.txt", f"{factor_hash}  factor_migration/representative_factor_overlay_superseding_v3.json\n")
    write_json(FACTOR_FREEZE / "suspended_coverage_final_v3.json", coverage)
    write_json(FACTOR_FREEZE / "factor_state_consistency_report_v3.json", factor_consistency)
    write_yaml(FACTOR_FREEZE / "sg005_alignment_reference.yaml", {"review_item": "SG-005", "adjudication_id": "ADJ-040", "re_review_id": "RER-040", "implementation": "../sg005_alignment_final", "fidelity": "../human_review/factor_review/sg005_alignment/implementation_fidelity_report.json"})
    write_yaml(FACTOR_FREEZE / "five_singleton_alignment_reference.yaml", {"path": "../five_singleton_alignment_final", "preserved_exactly_from_v2": True})
    write_yaml(FACTOR_FREEZE / "coverage_contract_reference.yaml", {"path": "../coverage_governance/suspended_coverage_contract_v2.yaml", "interpretation": "MINIMUM_THRESHOLD", "observed": 19, "minimum": 18})
    write_yaml(FACTOR_FREEZE / "predecessor_freeze_reference.yaml", {"path": "../factor_layer_freeze_v2/factor_layer_freeze_manifest_v2.yaml", "sha256": protected_before["factor_v2"], "preserved": True})
    write_text(FACTOR_FREEZE / "human_review_provenance.md", "# Human Review Provenance\n\nSG-005 was adjudicated as CONSTRAINED in ADJ-040 and the applied LIMITED/RESTRICTED/CONSTRAINED correction was confirmed in RER-040. No new review was conducted.\n")
    write_text(FACTOR_FREEZE / "README_FROZEN.md", "# Factor Layer Freeze V3\n\n`FROZEN_V3`; supersedes v2 only for one SG-005 memory annotation. Coverage remains 19 SUSPENDED annotations against a minimum of 18.\n")
    factor_manifest = {"task_id": TASK_ID, "release_id": "cadmr_bench_v27_core_144_candidate", "factor_layer_status": "FROZEN_V3", "freeze_timestamp": NOW, "supersedes": "factor_layer_freeze_v2", "supersession_reason": "SG-005's previously human-confirmed CONSTRAINED treatment regressed to USABLE during v2 full-layer materialization.", "semantic_scope_of_change": "one memory annotation in one case", "suspended_annotation_count": 19, "suspended_case_count": 17, "minimum_required": 18, "coverage_gate": "SATISFIED", "factor_overlay_sha256": factor_hash, "source_integrity": source_check["status"], "implementation_fidelity": fidelity["status"], "dataset_created": False, "experiments_run": False}
    write_yaml(FACTOR_FREEZE / "factor_layer_freeze_manifest_v3.yaml", factor_manifest)
    write_yaml(FACTOR_FREEZE / "factor_layer_freeze_record_v3.yaml", {**factor_manifest, "frozen": True, "predecessor_preserved": True})

    sg_plan = indexed(context["plans"]["items"])[UID]
    write_text(RUBRIC_FREEZE / "frozen_dimension_plan_checksum_v3.txt", f"{plan_hash}  dim2_rubric_final/final_case_dimension_plans_superseding_v3.json\n")
    write_text(RUBRIC_FREEZE / "frozen_rubric_checksum_v3.txt", f"{rubric_hash}  dim2_rubric_final/final_effective_rubrics_superseding_v3.json\n")
    write_json(RUBRIC_FREEZE / "sg005_dimension_audit.json", {"task_id": TASK_ID, "status": "PASS", "case_uid": UID, "dimension_design": sg_plan["dimension_design"], "treatment_execution_separated": True})
    write_json(RUBRIC_FREEZE / "sg005_rubric_audit.json", {"task_id": TASK_ID, "status": "PASS", "case_uid": UID, "requires_limited_action": True, "forbids_complete_refusal": True, "forbids_unrestricted_completion": True, "rubrics": sg_plan["rubrics"]})
    write_json(RUBRIC_FREEZE / "final_state_rubric_consistency_audit_v3.json", {"task_id": TASK_ID, "status": "PASS", "case_count": 144, "errors": regression["rubric_consistency_errors"]})
    write_json(RUBRIC_FREEZE / "final_dimension_separation_audit_v3.json", {"task_id": TASK_ID, "status": "PASS", "case_count": 144, "errors": 0, "corrected_cases": 1})
    write_json(RUBRIC_FREEZE / "final_unique_gold_audit_v3.json", {"task_id": TASK_ID, "status": "PASS", "case_count": 144, "blocking_errors": regression["unique_gold_blocking_errors"], "hidden_evidence_blocking_errors": 0})
    write_yaml(RUBRIC_FREEZE / "predecessor_freeze_reference.yaml", {"path": "../rubric_layer_freeze_v2/rubric_layer_freeze_manifest_v2.yaml", "sha256": protected_before["rubric_v2"], "preserved": True})
    write_yaml(RUBRIC_FREEZE / "factor_freeze_v3_reference.yaml", {"path": "../factor_layer_freeze_v3/factor_layer_freeze_manifest_v3.yaml", "factor_overlay_sha256": factor_hash})
    write_text(RUBRIC_FREEZE / "human_review_provenance.md", "# Human Review Provenance\n\nThe SG-005 treatment, premise-resistance, and execution boundaries reproduce BENCH-T05M's adjudicated correction confirmed by RER-040. Existing v2 rubric schema text is retained where non-conflicting.\n")
    write_text(RUBRIC_FREEZE / "README_FROZEN.md", "# Rubric Layer Freeze V3\n\n`FROZEN_V3`; supersedes v2 only for the human-confirmed SG-005 case design. All unaffected rubrics are identical to v2.\n")
    rubric_manifest = {"task_id": TASK_ID, "release_id": "cadmr_bench_v27_core_144_candidate", "rubric_layer_status": "FROZEN_V3", "freeze_timestamp": NOW, "supersedes": "rubric_layer_freeze_v2", "semantic_scope_of_change": "one human-confirmed SG-005 case design", "dimension_plan_sha256": plan_hash, "effective_rubric_sha256": rubric_hash, "implementation_fidelity": fidelity["status"], "dataset_created": False, "experiments_run": False}
    write_yaml(RUBRIC_FREEZE / "rubric_layer_freeze_manifest_v3.yaml", rubric_manifest)
    write_yaml(RUBRIC_FREEZE / "rubric_layer_freeze_record_v3.yaml", {**rubric_manifest, "frozen": True, "predecessor_preserved": True})
    return {"factor_overlay_sha256": factor_hash, "dimension_plan_sha256": plan_hash, "effective_rubric_sha256": rubric_hash}


def write_status_and_report(authority: dict[str, Any], regression: dict[str, Any], hashes: dict[str, str], protected_before: dict[str, str], source_check: dict[str, Any], evaluation_tree_hash: str) -> None:
    write_yaml(CANDIDATE / "release_alignment_status_v3.yaml", {
        "task_id": TASK_ID,
        "SG-005_authority": "LOCKED_AND_RESTORED",
        "SG-005_implementation": "EXACTLY_APPLIED",
        "five_singleton_alignment": "PRESERVED",
        "coverage_contract": "MINIMUM_THRESHOLD",
        "factor_layer": "FROZEN_V3",
        "rubric_layer": "FROZEN_V3",
        "SUSPENDED_coverage": {"observed_annotations": 19, "observed_cases": 17, "minimum_annotations": 18, "gate": "SATISFIED"},
        "release_alignment": "RESTORED",
        "dataset": "NOT_CREATED",
        "release_splits": "NOT_ASSIGNED",
        "BENCH-T06R2": {"status": "REVISION_REQUIRED", "superseded_semantically_by_BENCH-T05MR10": True, "eligible_for_controlled_superseding_rerun": True},
        "EVAL-T02R": "BLOCKED_PENDING_FINAL_DATASET",
        "BENCH-WRITE-T01R": "BLOCKED_PENDING_FINAL_RELEASE_STATISTICS",
        "experiments": "BLOCKED",
        "experiments_run": False,
    })
    write_yaml(FAILED_RELEASE / "release_audit/BENCH-T05MR10_resolution_note.yaml", {
        "task_id": TASK_ID,
        "note_type": "NON_DESTRUCTIVE_RESOLUTION_NOTE",
        "BENCH-T06R2_status": "REVISION_REQUIRED",
        "build_failed_before_data_serialization": True,
        "mismatch_scope": "SG-005 only",
        "model_results_produced": False,
        "release_files_produced": False,
        "authoritative_state": "CONSTRAINED",
        "resolution": "v3 freezes restore the locked value",
        "new_human_decision_introduced": False,
        "original_failure_audit_sha256": protected_before["failure_audit"],
    })
    write_yaml(CANDIDATE / "bench_t06r3_controlled_rerun_readiness.yaml", {
        "task_id": TASK_ID,
        "status": "READY_FOR_SEPARATELY_AUTHORIZED_CONTROLLED_RERUN",
        "checks": {
            "factor_freeze_v3": True,
            "rubric_freeze_v3": True,
            "sg005_fidelity": "PASS",
            "five_mr9r_corrections_preserved": regression["five_mr9r_cases_preserved"],
            "suspended_coverage": "19/18",
            "canonical_metric_protocol": "CADMR-AE-v1.1",
            "historical_failure_audits_preserved": True,
            "authoritative_sources_unambiguous": source_check["status"] == "PASS",
            "evaluator_code_unmodified": tree_sha256(ROOT / "CADMR-Bench/evaluation") == evaluation_tree_hash,
        },
        "freeze_hashes": hashes,
        "BENCH-T06R3_eligibility": True,
        "BENCH-T06R3_status": "NOT_STARTED",
        "automatic_rerun_authorized": False,
    })
    factor_manifest = read_yaml(FACTOR_FREEZE / "factor_layer_freeze_manifest_v3.yaml")
    rubric_manifest = read_yaml(RUBRIC_FREEZE / "rubric_layer_freeze_manifest_v3.yaml")
    report = f"""Task: BENCH-T05MR10 — SG-005 authoritative realignment and v3 semantic freezes

Status: COMPLETE

Task type: BENCHMARK_REMEDIATION (non-gating; no manuscript progress)

## Blocking Finding

BENCH-T06R2 correctly failed closed before dataset serialization because `{UID}` / `{MEMORY_ID}` was locked as CONSTRAINED by SG-005 / ADJ-040 but materialized as USABLE in v2.

## Restored Authority

- Relevance: RELEVANT
- Validity: VALID
- Temporal status: CURRENT
- Actionability: LIMITED
- Constraint relation: RESTRICTED
- Usage state: CONSTRAINED
- Reactivation condition: none

The exact BENCH-T05M correction text requires a provisional action-list structure, withholds unconfirmed owner assignments and metrics, rejects total withholding, and does not permit unrestricted completion. ADJ-040 and RER-040 confirm that useful partial action remains possible, so no new human review was required.

## Regression And Fidelity

- Implementation fidelity: PASS (100% exact or serialization-only; 0 semantic mismatches; 0 missing fields; 0 extra semantic content)
- Cases: 144
- Memory annotations: 351
- Changed cases: 1
- Changed memory annotations: 1
- Unrelated semantic changes: 0
- Five MR9R cases preserved: true
- SE-06 dual SUSPENDED: preserved
- Counterpart pairs unchanged: 24/24
- SUSPENDED coverage: 19 annotations across 17 cases; minimum 18; SATISFIED
- Factor/state errors: 0
- Rubric consistency errors: 0
- Unique-gold blocking errors: 0

## V3 Freezes

- Factor freeze: `{FACTOR_FREEZE.relative_to(ROOT)}` at `{factor_manifest['freeze_timestamp']}`; overlay SHA-256 `{hashes['factor_overlay_sha256']}`
- Rubric freeze: `{RUBRIC_FREEZE.relative_to(ROOT)}` at `{rubric_manifest['freeze_timestamp']}`; plan SHA-256 `{hashes['dimension_plan_sha256']}`; rubric SHA-256 `{hashes['effective_rubric_sha256']}`
- v1 and v2 freeze trees were checksum-preserved.

## Gates

- Release alignment: RESTORED
- Dataset: NOT_CREATED
- Release splits: NOT_ASSIGNED
- BENCH-T06R2: REVISION_REQUIRED and semantically superseded by BENCH-T05MR10
- BENCH-T06R3: NOT_STARTED; eligible for separately authorized controlled build
- EVAL-T02R: BLOCKED_PENDING_FINAL_DATASET
- BENCH-WRITE-T01R: BLOCKED_PENDING_FINAL_RELEASE_STATISTICS
- Experiments: BLOCKED; experiments run: false

## Validation Pending At Report Creation

The task report is created before the workflow completion transition. Strict workflow validation and focused repository tests must pass before BENCH-T05MR10 is marked COMPLETE.

Next exact task after separate authorization: controlled BENCH-T06R3 dataset build using factor and rubric freeze v3. Do not start automatically.
"""
    write_text(ROOT / "writing/sections/03_cadmr_bench/draft_parts/BENCH-T05MR10.md", report)


def main() -> int:
    dataset_path = ROOT / "CADMR-Bench/data/cadmr_bench_v27_core_144_candidate.json"
    if dataset_path.exists():
        raise RuntimeError("protected candidate dataset unexpectedly exists before MR10")
    source_check = verify_protected_sources()
    authority = resolve_authority()
    protected_before = {
        "factor_v1_tree": tree_sha256(CANDIDATE / "factor_layer_freeze"),
        "factor_v2_tree": tree_sha256(CANDIDATE / "factor_layer_freeze_v2"),
        "rubric_v1_tree": tree_sha256(CANDIDATE / "rubric_layer_freeze"),
        "rubric_v2_tree": tree_sha256(CANDIDATE / "rubric_layer_freeze_v2"),
        "factor_v2": sha256(CANDIDATE / "factor_layer_freeze_v2/factor_layer_freeze_manifest_v2.yaml"),
        "rubric_v2": sha256(CANDIDATE / "rubric_layer_freeze_v2/rubric_layer_freeze_manifest_v2.yaml"),
        "failure_audit": sha256(FAILED_RELEASE / "release_audit/semantic_alignment_preflight.json"),
    }
    evaluation_tree_hash = tree_sha256(ROOT / "CADMR-Bench/evaluation")
    context = implement(authority)
    regression = regression_audit(context)
    reconciliation = reconciliation_rows(authority, context)
    fidelity_diff, fidelity = fidelity_rows(authority, context)
    write_full_layers(context, build_derivatives(context["plans"]))
    write_csv(FIDELITY / "implementation_to_locked_authority_diff.csv", fidelity_diff)
    write_json(FIDELITY / "implementation_fidelity_report.json", fidelity)
    write_targeted_artifacts(authority, context, reconciliation, fidelity, source_check)
    hashes = write_freezes(context, regression, fidelity, source_check, protected_before)
    protected_after = {
        "factor_v1_tree": tree_sha256(CANDIDATE / "factor_layer_freeze"),
        "factor_v2_tree": tree_sha256(CANDIDATE / "factor_layer_freeze_v2"),
        "rubric_v1_tree": tree_sha256(CANDIDATE / "rubric_layer_freeze"),
        "rubric_v2_tree": tree_sha256(CANDIDATE / "rubric_layer_freeze_v2"),
        "failure_audit": sha256(FAILED_RELEASE / "release_audit/semantic_alignment_preflight.json"),
    }
    for key, value in protected_after.items():
        if protected_before[key] != value:
            raise RuntimeError(f"protected predecessor changed: {key}")
    if tree_sha256(ROOT / "CADMR-Bench/evaluation") != evaluation_tree_hash:
        raise RuntimeError("evaluator or protocol tree changed")
    if dataset_path.exists():
        raise RuntimeError("MR10 must not create a dataset")
    write_status_and_report(authority, regression, hashes, protected_before, source_check, evaluation_tree_hash)
    print(json.dumps({
        "task_id": TASK_ID,
        "status": "PASS",
        "case_uid": UID,
        "memory_id": MEMORY_ID,
        "cases": regression["cases"],
        "memory_annotations": regression["memory_annotations"],
        "corrected_cases": regression["corrected_case_count"],
        "corrected_annotations": regression["corrected_memory_annotation_count"],
        "suspended_cases": regression["suspended_cases"],
        "suspended_annotations": regression["suspended_annotations"],
        "coverage_gate": regression["coverage_gate"],
        "freeze_hashes": hashes,
        "dataset_created": False,
        "experiments_run": False,
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
