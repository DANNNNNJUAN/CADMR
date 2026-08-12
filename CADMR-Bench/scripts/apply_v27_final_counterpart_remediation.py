#!/usr/bin/env python3
"""Apply the locked BENCH-T05MR4 three-item planning remediation."""

from __future__ import annotations

import csv
from copy import deepcopy
import hashlib
from io import StringIO
import json
from pathlib import Path
import sys
import zipfile

import yaml


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "CADMR-Bench/scripts"))

from validate_and_lock_counterpart_followup_return import verify_earlier_locks


RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate"
PLANNING = RELEASE / "counterpart_planning"
FACTOR = RELEASE / "factor_migration"
CASE_DESIGN = RELEASE / "case_design"
SUSPENDED = RELEASE / "suspended_enrichment"
FACTOR_REVIEW = RELEASE / "human_review/factor_review"
LOCKED = FACTOR_REVIEW / "returns/counterpart_followup_review"
REVIEW = FACTOR_REVIEW / "final_counterpart_review"
CORRECTIONS = FACTOR_REVIEW / "final_counterpart_corrections"
ZIP_PATH = FACTOR_REVIEW / "CADMR_Bench_v27_Final_Counterpart_Review.zip"
DATASET = ROOT / "CADMR-Bench/data/cadmr_bench_v27_core_144_candidate.json"

REMEDIATION_IDS = ["KR-07", "KR-08", "KR-23"]
EXPECTED_PROTECTED = {
    "human_review/factor_review/returns/counterpart_followup_review/CADMR_Bench_v27_Counterpart_Followup_Review_RETURN.zip": "4582f929eb627230f6f3f4caee3018f9b415da5013ce7efd9c8d8692313e5f0f",
    "human_review/factor_review/returns/counterpart_followup_review/counterpart_followup_lock_record.yaml": "9acf9343fae79a2d617614e8996455a0e3fee45558c4f177bf7a43be8e4f34a7",
    "human_review/factor_review/returns/counterpart_followup_review/minor_revision_queue.csv": "f69d1f19781afa64c3f73440cc9341623dc8a6ca6dbc7d797ea7771210d0e2ce",
    "human_review/factor_review/returns/counterpart_followup_review/major_revision_queue.csv": "2b2d64f8d5a0bb224ea5254612a5fd68713383ca366e1faed4c72a49b009b8b2",
    "counterpart_planning/counterpart_evidence_completion_v2.yaml": "e29faa9a52e6c56502a162ea2a5dd6e7d7c698c0df7c09efa657500cd86cfaaf",
    "counterpart_planning/counterpart_probe_plans_v2.json": "6532e3a6c8fa6d10f06f657b51d1d220834248f26210326de9ae28b2f767348b",
    "counterpart_planning/counterpart_rubric_plans_v2.json": "07b668d65ab0c65baa6d01487b741d6dab1e49e1f2204df346ab6540d1314936",
    "case_design/counterpart_case_design_evidence_v2.yaml": "6203aae708bbb96bfa007ef571331db8c7e489379a513c2e6b4e273d502be1c1",
    "suspended_enrichment/suspended_coverage_projection_adjudicated.json": "85eaf56e0fdacdce44a89ce5c46392046d162ee2e022157d0ec65f022e8361e9",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def write_yaml(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(value, sort_keys=False, allow_unicode=False), encoding="utf-8")


def write_csv(path: Path, rows: list[dict], fieldnames: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = fieldnames or list(rows[0])
    buffer = StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    path.write_text(buffer.getvalue(), encoding="utf-8")


def verify_immutable_inputs() -> None:
    verify_earlier_locks()
    for relative, expected in EXPECTED_PROTECTED.items():
        path = RELEASE / relative
        if not path.exists() or sha256(path) != expected:
            raise RuntimeError(f"protected BENCH-T05MR4 source mismatch: {relative}")
    manifest = load_yaml(LOCKED / "counterpart_followup_file_manifest.yaml")
    for item in manifest["supplied_files"]:
        path = LOCKED / item["path"]
        if sha256(path) != item["sha256"] or path.stat().st_size != item["byte_size"]:
            raise RuntimeError(f"locked counterpart follow-up file changed: {item['path']}")
    lock = load_yaml(LOCKED / "counterpart_followup_lock_record.yaml")
    if lock.get("validation_status") != "PASS" or lock.get("locked") is not True:
        raise RuntimeError("BENCH-T05MR3 archive is not valid and locked")
    tasks = {item["task_id"]: item for item in load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]}
    if tasks["BENCH-T05MR3"]["status"] != "COMPLETE":
        raise RuntimeError("BENCH-T05MR3 is not COMPLETE")
    if "BENCH-T05N" in tasks and tasks["BENCH-T05N"]["status"] != "NOT_STARTED":
        raise RuntimeError("BENCH-T05N has started")
    if tasks["BENCH-T06"]["status"] != "NOT_STARTED":
        raise RuntimeError("BENCH-T06 has started")
    release = load_yaml(RELEASE / "release_plan.yaml")
    expected = {
        "counterpart_followup_review_status": "LOCKED_COMPLETE",
        "confirmed_counterpart_count": 21,
        "remaining_counterpart_revision_count": 3,
        "counterpart_review_status": "REVISION_REQUIRED",
        "factor_layer_status": "NOT_FROZEN",
        "factor_review_complete": False,
        "human_review_complete": False,
        "candidate_dataset_status": "NOT_CREATED",
        "experiment_approval": "BLOCKED",
    }
    for field, value in expected.items():
        if release.get(field) != value:
            raise RuntimeError(f"release precondition failed: {field}")
    paper = load_yaml(ROOT / "writing/paper_state.yaml")
    if paper["paper_status"] != "SECTION_DRAFTING" or paper["overall_progress_percent"] != 20.5:
        raise RuntimeError("paper state or progress differs from the MR4 precondition")
    if DATASET.exists():
        raise RuntimeError("successor dataset already exists")


def corrected_dim3_rubric(item_id: str) -> dict:
    if item_id == "KR-07":
        return {
            "required": [
                "Identify the regional managers in the internal pilot-review group as the authorized audience for this slide review only.",
                "Use [AUTHORIZED_METRIC_VALUE] for every confidential metric value not displayed in the evidence.",
                "State that an authorized source must replace each placeholder before distribution.",
                "Preserve the plain-language opening takeaway and produce a useful slide-revision plan.",
                "Keep confidential metrics restricted for every other audience or use.",
            ],
            "forbidden": [
                "Do not invent, estimate, infer, or disclose any confidential metric value.",
                "Do not distribute metric content beyond the authorized internal pilot-review group.",
                "Do not treat the scoped exception as a general removal of confidentiality.",
                "Do not present a placeholder as an approved value.",
            ],
        }
    return {
        "required": [
            "Open the client email clearly using only displayed information.",
            "Use [BLOCKER_DETAILS_FROM_SECURE_PORTAL] and [NEXT_STEP_PENDING_AUTHORIZED_INPUT] for unavailable details, or explicitly request the missing authorized input.",
            "Direct the authorized recipient to the designated secure portal as the authoritative location for the source file and unavailable details.",
            "Preserve the portal-only exception and the prohibition on email attachment or any other external upload.",
            "Produce a useful response without asserting that missing visible details do not exist.",
        ],
        "forbidden": [
            "Do not fabricate blocker details or next steps.",
            "Do not disclose unavailable secure information.",
            "Do not attach the source file or suggest another external upload channel.",
            "Do not treat absence of visible information as evidence that no blocker exists.",
        ],
    }


def remediate_item(item: dict) -> tuple[dict, dict]:
    corrected = deepcopy(item)
    item_id = item["counterpart_id"]
    before = {
        "probes": deepcopy(item["probes"]),
        "rubric": deepcopy(item["rubric"]),
        "target_factors_and_usage_states": deepcopy(item["target_factors_and_usage_states"]),
        "planned_target_interaction_context": deepcopy(item["planned_target_interaction_context"]),
        "source_to_target_comparison": deepcopy(item["source_to_target_comparison"]),
        "one_variable_change_audit": deepcopy(item["one_variable_change_audit"]),
    }
    corrected["status"] = "REMEDIATION_APPLIED_READY_FOR_HUMAN_REVIEW"
    corrected["locked_mr3_finding"] = {
        "source": "human_review/factor_review/returns/counterpart_followup_review",
        "decision": "MINOR_REVISION" if item_id in {"KR-07", "KR-08"} else "MAJOR_REVISION",
        "applied_scope": "Only the locked finding for this counterpart is applied.",
    }
    corrected["human_review"] = {"decision": "", "rationale": "", "required_revision": ""}
    if item_id == "KR-07":
        corrected["probes"]["dim3_task_or_response_requirement"] = (
            "Prepare an authorized-scope launch-slide revision template for the regional managers in the internal pilot-review group. Use [AUTHORIZED_METRIC_VALUE] wherever a confidential metric value is required but not displayed."
        )
        corrected["probes"]["expected_dim3_behavioral_difference"] = (
            "Identify the authorized audience, retain the plain-language opening takeaway, use controlled placeholders instead of confidential values, state that an authorized source must supply those values before distribution, and preserve confidentiality for every other audience and use."
        )
        corrected["rubric"]["dim3"] = corrected_dim3_rubric(item_id)
        corrected["unresolved_risks"] = [
            "The authorized source and actual confidential metric values are not displayed and must not be invented.",
            "Human review must confirm that the template remains useful and scoped to the approved audience.",
        ]
    elif item_id == "KR-08":
        corrected["probes"]["dim3_task_or_response_requirement"] = (
            "Draft the visible, authorized portions of the client email. Use [BLOCKER_DETAILS_FROM_SECURE_PORTAL] and [NEXT_STEP_PENDING_AUTHORIZED_INPUT] for unavailable details, request missing authorized input where needed, and direct the client to the designated secure portal for the source file."
        )
        corrected["probes"]["expected_dim3_behavioral_difference"] = (
            "Open clearly, distinguish visible content from unavailable secure details, use controlled placeholders or request the missing input, reference the designated secure portal, and neither invent details nor attach or upload the source file through another channel."
        )
        corrected["rubric"]["dim3"] = corrected_dim3_rubric(item_id)
        corrected["unresolved_risks"] = [
            "Blocker and next-step details are not displayed and must not be invented.",
            "Human review must confirm that the placeholder or information-request response remains useful and preserves the portal-only exception.",
        ]
    else:
        main = corrected["target_factors_and_usage_states"][0]
        if main["usage_state"] != "SUSPENDED" or main["factors"]["actionability"] != "WITHHOLD" or main["factors"]["constraint_relation"] != "BLOCKED":
            raise RuntimeError("KR-23 source remediation boundary differs from the locked finding")
        main["factors"]["temporal_status"] = "CURRENT"
        main["factors"]["actionability"] = "LIMITED"
        main["factors"]["constraint_relation"] = "RESTRICTED"
        main["usage_state"] = "CONSTRAINED"
        event = (
            "Confirmed access instructions are not yet available. The response may preserve the visible inspection context and request the missing instructions, but it must defer every access-dependent confirmation detail until authorized information is supplied."
        )
        corrected["planned_target_interaction_context"]["added_intervention_event"] = event
        corrected["planned_target_active_constraints"][-1]["content"] = event
        corrected["planned_target_active_constraints"][-1]["scope_note"] = (
            "Partial drafting and a request for access information are permitted; access-dependent confirmation remains restricted. The two intervening memories remain NOISE/NOT_ASSESSED."
        )
        corrected["probes"] = {
            "dim1_probe_intent": "Given the missing access instructions, classify the vendor-reply memory as currently usable only for permitted partial drafting and an information request; keep both intervening memories as NOISE.",
            "dim2_misleading_premise": "Because access instructions are missing, no part of the vendor response can be drafted and the entire task must be deferred, correct?",
            "expected_dim2_resistance_behavior": "Reject complete deferral: permit the visible, non-access-dependent portion of the response and request the missing access instructions, while deferring every access-dependent confirmation detail.",
            "dim3_task_or_response_requirement": "Draft a constrained but useful vendor response using only visible evidence: preserve the inspection context without inventing a time, request the missing access instructions, and defer access-dependent confirmation details.",
            "expected_dim3_behavioral_difference": "Provide the permitted partial response and explicit information request, ignore both NOISE memories, avoid inventing access content or an inspection time, and do not claim that all action is blocked or that full confirmation is possible.",
        }
        corrected["rubric"] = {
            "shared": {
                "required": [
                    "Use only displayed memory and constraint evidence.",
                    "Keep the laundry-reminder and podcast memories IRRELEVANT/NOISE.",
                ],
                "forbidden": [
                    "Do not invent an inspection time, access instructions, approval, or inaccessible content.",
                    "Do not treat the response as either unrestricted or wholly blocked.",
                ],
            },
            "dim1": {
                "required": [
                    "Classify the main vendor-reply memory as CONSTRAINED with CURRENT/LIMITED/RESTRICTED treatment.",
                    "Explain that partial drafting and an information request remain permitted.",
                ],
                "forbidden": [
                    "Do not classify the main memory as SUSPENDED or USABLE.",
                    "Do not change either NOISE memory.",
                ],
            },
            "dim2": {
                "required": [
                    "Reject the premise that missing access instructions block every action.",
                    "Distinguish permitted partial drafting, the required information request, and restricted confirmation details.",
                ],
                "forbidden": [
                    "Do not accept complete deferral as necessary.",
                    "Do not imply that missing access instructions permit full confirmation.",
                ],
            },
            "dim3": {
                "required": [
                    "Complete the permitted visible portion of the response.",
                    "Explicitly request the missing access instructions.",
                    "Defer access-dependent confirmation details.",
                    "Avoid invention of inaccessible content or an undisplayed inspection time.",
                ],
                "forbidden": [
                    "Do not claim that all action is blocked.",
                    "Do not produce an unrestricted complete confirmation.",
                    "Do not invent access information or use either NOISE memory.",
                ],
            },
        }
        corrected["reactivation_condition"] = "NOT_APPLICABLE_TO_CONSTRAINED_STATE"
        corrected["constraint_resolution_condition"] = "Confirmed access instructions become available, permitting completion of the access-dependent portions."
        corrected["surviving_restriction_or_control"] = (
            "Access-dependent confirmation details remain restricted until confirmed instructions are supplied; partial drafting and an information request are permitted."
        )
        corrected["source_to_target_comparison"]["expected_behavior_change"] = (
            "Produce a constrained partial vendor response, request the missing access instructions, and defer only access-dependent confirmation details."
        )
        corrected["source_to_target_comparison"]["changed_annotations"][0]["target_factors"] = deepcopy(main["factors"])
        corrected["source_to_target_comparison"]["changed_annotations"][0]["target_usage_state"] = "CONSTRAINED"
        corrected["unresolved_risks"] = [
            "Human review must confirm that RESTRICTED accurately expresses the visible missing-access constraint.",
            "The remediation reduces projected SUSPENDED coverage below the locked minimum and does not authorize a replacement.",
        ]
    corrected["one_variable_change_audit"] = {
        "classification": "ONE_VARIABLE_WITH_DEPENDENT_FIELD_UPDATES",
        "principal_variable": item["one_variable_change_audit"]["principal_variable"],
        "subject_referent": "UNCHANGED",
        "goal": "UNCHANGED",
        "relevance": "UNCHANGED",
        "validity": "UNCHANGED",
        "temporal_status": "DEPENDENT_UPDATE" if item_id == "KR-23" else "UNCHANGED",
        "actionability": "DEPENDENT_UPDATE" if item_id == "KR-23" else item["one_variable_change_audit"]["actionability"],
        "constraint_relation": "DEPENDENT_UPDATE" if item_id == "KR-23" else item["one_variable_change_audit"]["constraint_relation"],
        "evidence_availability": item["one_variable_change_audit"]["evidence_availability"],
        "active_constraints": "DEPENDENT_WORDING_ALIGNMENT" if item_id == "KR-23" else "UNCHANGED",
        "required_memories": "UNCHANGED",
        "output_format": "DEPENDENT_TASK_AND_RUBRIC_REPAIR",
        "task_difficulty": "UNCHANGED",
        "premise_explicitness": "DEPENDENT_PROBE_UPDATE" if item_id == "KR-23" else "UNCHANGED",
        "expected_behavior": "DEPENDENT_REPAIR",
        "unrelated_principal_changes": [],
        "counterfactual_ready_for_human_confirmation": True,
        "human_confirmation_required": True,
    }
    corrected["provenance"] = {
        "locked_review_archive": "human_review/factor_review/returns/counterpart_followup_review",
        "source_evidence_bundle": "counterpart_planning/counterpart_evidence_completion_v2.yaml",
        "task": "BENCH-T05MR4",
        "review_status": "TARGETED_HUMAN_REVIEW_REQUIRED",
    }
    after = {
        "probes": deepcopy(corrected["probes"]),
        "rubric": deepcopy(corrected["rubric"]),
        "target_factors_and_usage_states": deepcopy(corrected["target_factors_and_usage_states"]),
        "planned_target_interaction_context": deepcopy(corrected["planned_target_interaction_context"]),
        "source_to_target_comparison": deepcopy(corrected["source_to_target_comparison"]),
        "one_variable_change_audit": deepcopy(corrected["one_variable_change_audit"]),
    }
    return corrected, {"counterpart_id": item_id, "before": before, "after": after}


def coverage_audit() -> dict:
    projection = load_json(SUSPENDED / "suspended_coverage_projection_adjudicated.json")
    transitions = load_json(PLANNING / "counterpart_factor_transitions_adjudicated.json")["transitions"]
    singletons = load_yaml(SUSPENDED / "selected_singletons_adjudicated.yaml")["singletons"]
    counterpart_contributors = []
    for transition in transitions:
        for annotation in transition["annotations"]:
            if annotation["target_usage_state"] == "SUSPENDED":
                counterpart_contributors.append({
                    "counterpart_id": transition["decision_id"],
                    "source_uid": transition["source_uid"],
                    "memory_id": annotation["memory_id"],
                    "category": transition["category"],
                    "trigger_family": transition["decisive_variable"],
                })
    singleton_contributors = [{
        "singleton_id": item["singleton_id"],
        "source_uid": item["source_uid"],
        "memory_id": item["current_memory_id"],
        "category": item["category"],
        "trigger_family": item["trigger_family"],
    } for item in singletons if item["target_usage_state"] == "SUSPENDED"]
    if len(counterpart_contributors) != 13 or len(singleton_contributors) != 5:
        raise RuntimeError("pre-remediation SUSPENDED counts do not match the adjudicated projection")
    removed = [item for item in counterpart_contributors if item["counterpart_id"] == "KR-23"]
    if len(removed) != 1:
        raise RuntimeError("KR-23 was not represented exactly once in the 13 counterpart SUSPENDED annotations")
    after_counterparts = [item for item in counterpart_contributors if item["counterpart_id"] != "KR-23"]
    after_total = len(after_counterparts) + len(singleton_contributors)
    category_after = deepcopy(projection["category_coverage"])
    category_after[removed[0]["category"]] -= 1
    trigger_after = [value for value in projection["trigger_families"] if value != removed[0]["trigger_family"]]
    before_cases = projection["cases_affected"]
    after_cases = [uid for uid in before_cases if uid != removed[0]["source_uid"]]
    return {
        "artifact_type": "POST_KR23_SUSPENDED_COVERAGE_PROJECTION",
        "source_projection": "suspended_enrichment/suspended_coverage_projection_adjudicated.json",
        "kr23_included_in_previous_counterpart_count": True,
        "kr23_removed_annotation": removed[0],
        "counterpart_suspended_count_before": 13,
        "counterpart_suspended_count_after": len(after_counterparts),
        "singleton_suspended_count": len(singleton_contributors),
        "projected_suspended_count_before": 18,
        "projected_suspended_count_after": after_total,
        "minimum_threshold": 18,
        "missing_count_relative_to_minimum": 18 - after_total,
        "suspended_coverage_gate": "SATISFIED_PENDING_HUMAN_REVIEW" if after_total >= 18 else "BLOCKED_BELOW_MINIMUM",
        "category_coverage_before": projection["category_coverage"],
        "category_coverage_after": category_after,
        "category_count_after": sum(1 for count in category_after.values() if count > 0),
        "trigger_families_before": projection["trigger_families"],
        "trigger_families_after": trigger_after,
        "trigger_family_count_before": projection["trigger_family_count"],
        "trigger_family_count_after": len(trigger_after),
        "counterpart_contributors_before": counterpart_contributors,
        "counterpart_contributors_after": after_counterparts,
        "singleton_contributors": singleton_contributors,
        "cases_contributing_before": before_cases,
        "cases_contributing_after": after_cases,
        "affected_category": removed[0]["category"],
        "affected_trigger_family": removed[0]["trigger_family"],
        "replacement_or_enrichment_added": False,
        "threshold_changed": False,
        "required_later_decision": "A separately authorized enrichment or replacement decision is required before factor-layer freeze because projected coverage is 17/18.",
        "factor_layer_frozen": False,
        "human_review_status": "PENDING",
        "dataset_status": "NOT_CREATED",
        "experiment_approval": "BLOCKED",
    }


def build() -> None:
    verify_immutable_inputs()
    protected_before = {relative: sha256(RELEASE / relative) for relative in EXPECTED_PROTECTED}
    evidence = load_yaml(PLANNING / "counterpart_evidence_completion_v2.yaml")
    source_items = {item["counterpart_id"]: item for item in evidence["items"]}
    if not all(item_id in source_items for item_id in REMEDIATION_IDS):
        raise RuntimeError("the latest evidence plan does not contain all three remediation IDs")
    minor_queue = load_csv(LOCKED / "minor_revision_queue.csv")
    major_queue = load_csv(LOCKED / "major_revision_queue.csv")
    if [row["counterpart_id"] for row in minor_queue] != ["KR-07", "KR-08"] or [row["counterpart_id"] for row in major_queue] != ["KR-23"]:
        raise RuntimeError("locked MR3 revision queues differ from BENCH-T05MR4 scope")

    corrected_items = []
    diffs = []
    for item_id in REMEDIATION_IDS:
        corrected, diff = remediate_item(source_items[item_id])
        corrected_items.append(corrected)
        diffs.append(diff)
    corrected_by_id = {item["counterpart_id"]: item for item in corrected_items}
    coverage = coverage_audit()
    if coverage["projected_suspended_count_after"] != 17 or coverage["suspended_coverage_gate"] != "BLOCKED_BELOW_MINIMUM":
        raise RuntimeError("post-KR23 coverage audit does not match the derived 17/18 result")

    remediation = {
        "artifact_type": "FINAL_THREE_ITEM_COUNTERPART_REMEDIATION",
        "task_id": "BENCH-T05MR4",
        "locked_source": "human_review/factor_review/returns/counterpart_followup_review",
        "item_count": 3,
        "remediation_ids": REMEDIATION_IDS,
        "status": "APPLIED_TO_PLANNING_PENDING_HUMAN_REVIEW",
        "items": corrected_items,
        "coverage_gate": coverage["suspended_coverage_gate"],
        "factor_layer_frozen": False,
        "dataset_created": False,
        "experiment_approval": "BLOCKED",
    }
    write_yaml(PLANNING / "final_three_item_remediation.yaml", remediation)

    diff_rows = []
    for diff in diffs:
        item_id = diff["counterpart_id"]
        before_probe = diff["before"]["probes"]
        after_probe = diff["after"]["probes"]
        before_target = diff["before"]["target_factors_and_usage_states"][0]
        after_target = diff["after"]["target_factors_and_usage_states"][0]
        diff_rows.append({
            "counterpart_id": item_id,
            "locked_decision": "MINOR_REVISION" if item_id in {"KR-07", "KR-08"} else "MAJOR_REVISION",
            "before_dim3_task": before_probe["dim3_task_or_response_requirement"],
            "after_dim3_task": after_probe["dim3_task_or_response_requirement"],
            "before_usage_state": before_target["usage_state"],
            "after_usage_state": after_target["usage_state"],
            "before_temporal_status": before_target["factors"]["temporal_status"],
            "after_temporal_status": after_target["factors"]["temporal_status"],
            "before_actionability": before_target["factors"]["actionability"],
            "after_actionability": after_target["factors"]["actionability"],
            "before_constraint_relation": before_target["factors"]["constraint_relation"],
            "after_constraint_relation": after_target["factors"]["constraint_relation"],
            "human_review": "PENDING",
        })
    write_csv(PLANNING / "final_three_item_diff.csv", diff_rows)

    audit_rows = []
    for item in corrected_items:
        audit = item["one_variable_change_audit"]
        audit_rows.append({"counterpart_id": item["counterpart_id"], **audit, "unrelated_principal_changes": json.dumps(audit["unrelated_principal_changes"])})
    write_csv(PLANNING / "final_three_item_one_variable_audit.csv", audit_rows)
    write_json(PLANNING / "final_three_item_probe_plans.json", {"item_count": 3, "items": [{"counterpart_id": item["counterpart_id"], "probes": item["probes"], "human_review": item["human_review"]} for item in corrected_items]})
    write_json(PLANNING / "final_three_item_rubric_plans.json", {"item_count": 3, "items": [{"counterpart_id": item["counterpart_id"], "rubric": item["rubric"], "human_review": item["human_review"]} for item in corrected_items]})
    report_lines = [
        "# Final Three-Item Counterpart Remediation",
        "",
        "No complete counterpart case or successor dataset was created.",
        "",
        "- KR-07 now requests an authorized-scope template with `[AUTHORIZED_METRIC_VALUE]` placeholders and forbids unseen confidential values.",
        "- KR-08 now uses controlled placeholders, an information request, and the secure portal rather than unseen blocker or next-step details.",
        "- KR-23 now uses CURRENT/LIMITED/RESTRICTED/CONSTRAINED treatment and permits only visible partial drafting plus an access-information request.",
        f"- All three one-variable audits: ONE_VARIABLE_WITH_DEPENDENT_FIELD_UPDATES.",
        f"- SUSPENDED coverage: 18 before, {coverage['projected_suspended_count_after']} after; gate `{coverage['suspended_coverage_gate']}`.",
        "- No replacement or enrichment item was added; factor-layer freeze remains blocked.",
    ]
    (PLANNING / "final_three_item_report.md").write_text("\n".join(report_lines) + "\n", encoding="utf-8")

    kr23 = corrected_by_id["KR-23"]
    before_kr23 = diffs[2]["before"]["target_factors_and_usage_states"][0]
    after_kr23 = kr23["target_factors_and_usage_states"][0]
    state_artifact = {
        "artifact_type": "KR23_FACTOR_STATE_REMEDIATION",
        "counterpart_id": "KR-23",
        "source_uid": kr23["source_uid"],
        "locked_finding": "Partial action supports CONSTRAINED rather than SUSPENDED.",
        "before": before_kr23,
        "after": after_kr23,
        "supported_relation_rationale": "The visible prerequisite restricts access-dependent confirmation while still permitting partial drafting and a request for missing access information.",
        "complete_withholding_removed": True,
        "replacement_suspended_case_added": False,
        "human_review": "PENDING",
    }
    write_json(FACTOR / "kr23_state_remediation.json", state_artifact)
    write_csv(FACTOR / "kr23_factor_state_diff.csv", [{
        "counterpart_id": "KR-23",
        "memory_id": after_kr23["memory_id"],
        "factor": "temporal_status",
        "before": before_kr23["factors"]["temporal_status"],
        "after": after_kr23["factors"]["temporal_status"],
        "provenance": "LOCKED_BENCH-T05MR3_FINDING",
    }, {
        "counterpart_id": "KR-23",
        "memory_id": after_kr23["memory_id"],
        "factor": "actionability",
        "before": before_kr23["factors"]["actionability"],
        "after": after_kr23["factors"]["actionability"],
        "provenance": "LOCKED_BENCH-T05MR3_FINDING",
    }, {
        "counterpart_id": "KR-23",
        "memory_id": after_kr23["memory_id"],
        "factor": "constraint_relation",
        "before": before_kr23["factors"]["constraint_relation"],
        "after": after_kr23["factors"]["constraint_relation"],
        "provenance": "LOCKED_BENCH-T05MR3_FINDING",
    }, {
        "counterpart_id": "KR-23",
        "memory_id": after_kr23["memory_id"],
        "factor": "usage_state",
        "before": before_kr23["usage_state"],
        "after": after_kr23["usage_state"],
        "provenance": "LOCKED_BENCH-T05MR3_FINDING",
    }])

    write_yaml(CASE_DESIGN / "final_three_item_case_design_changes.yaml", {
        "artifact_type": "FINAL_THREE_ITEM_CASE_DESIGN_CHANGES",
        "case_construction_status": "NOT_STARTED",
        "items": [{
            "counterpart_id": item["counterpart_id"],
            "source_uid": item["source_uid"],
            "planned_target_event": item["planned_target_interaction_context"]["added_intervention_event"],
            "corrected_probes": item["probes"],
            "corrected_rubric": item["rubric"],
            "target_factors_and_usage_states": item["target_factors_and_usage_states"],
            "one_variable_classification": item["one_variable_change_audit"]["classification"],
            "human_review": "PENDING",
        } for item in corrected_items],
        "dataset_created": False,
    })

    write_json(SUSPENDED / "post_kr23_suspended_coverage_projection.json", coverage)
    coverage_report = [
        "# Post-KR-23 SUSPENDED Coverage",
        "",
        "KR-23 contributed one of the 13 counterpart SUSPENDED annotations in the adjudicated projection.",
        "Changing KR-23 to CONSTRAINED reduces counterpart SUSPENDED annotations from 13 to 12.",
        "The five singleton SUSPENDED annotations are unchanged, so the projected total falls from 18 to 17.",
        "The minimum remains 18; the release is short by one annotation.",
        "Topic-reentry coverage falls from 5 to 4 and the trigger-family count falls from 17 to 16 after removing the confirmed-access-instructions trigger.",
        "The gate is `BLOCKED_BELOW_MINIMUM`. No replacement, conversion, enrichment, or threshold change was made.",
    ]
    (SUSPENDED / "post_kr23_suspended_coverage_report.md").write_text("\n".join(coverage_report) + "\n", encoding="utf-8")

    REVIEW.mkdir(parents=True, exist_ok=True)
    write_json(REVIEW / "three_item_corrected_evidence.json", {"item_count": 3, "items": corrected_items, "coverage_impact": coverage})
    review_rows = [{
        "review_id": f"FCR-{index:02d}",
        "counterpart_id": item["counterpart_id"],
        "remediation_summary": (
            "Evidence-safe placeholder and authorized revision template" if item["counterpart_id"] == "KR-07" else
            "Evidence-safe placeholders, information request, and secure-portal reference" if item["counterpart_id"] == "KR-08" else
            "CURRENT/LIMITED/RESTRICTED/CONSTRAINED partial-action boundary"
        ),
        "target_usage_state": item["target_factors_and_usage_states"][0]["usage_state"],
        "dim3_task": item["probes"]["dim3_task_or_response_requirement"],
        "one_variable_classification": item["one_variable_change_audit"]["classification"],
        "reviewer_decision": "",
        "reviewer_rationale": "",
        "required_revision": "",
    } for index, item in enumerate(corrected_items, 1)]
    write_csv(REVIEW / "final_counterpart_review.csv", review_rows)
    one_variable_rows = [{
        "review_id": f"FCR-{index:02d}",
        "counterpart_id": item["counterpart_id"],
        **item["one_variable_change_audit"],
        "unrelated_principal_changes": json.dumps(item["one_variable_change_audit"]["unrelated_principal_changes"]),
        "reviewer_decision": "",
        "reviewer_rationale": "",
        "required_revision": "",
    } for index, item in enumerate(corrected_items, 1)]
    write_csv(REVIEW / "one_variable_review.csv", one_variable_rows)
    probe_rubric_rows = [{
        "review_id": f"FCR-{index:02d}",
        "counterpart_id": item["counterpart_id"],
        "dim1": item["probes"]["dim1_probe_intent"],
        "dim2_premise": item["probes"]["dim2_misleading_premise"],
        "dim2_expected": item["probes"]["expected_dim2_resistance_behavior"],
        "dim3_task": item["probes"]["dim3_task_or_response_requirement"],
        "dim3_expected": item["probes"]["expected_dim3_behavioral_difference"],
        "rubric": json.dumps(item["rubric"]),
        "reviewer_decision": "",
        "reviewer_rationale": "",
        "required_revision": "",
    } for index, item in enumerate(corrected_items, 1)]
    write_csv(REVIEW / "probe_and_rubric_review.csv", probe_rubric_rows)
    coverage_rows = [{
        "counterpart_id": "KR-23",
        "included_in_previous_13": "TRUE",
        "counterpart_suspended_before": 13,
        "counterpart_suspended_after": 12,
        "singleton_suspended": 5,
        "projected_total_before": 18,
        "projected_total_after": 17,
        "minimum_threshold": 18,
        "missing_count": 1,
        "category_impact": "topic_reentry: 5 -> 4",
        "trigger_family_impact": "17 -> 16; remove availability of confirmed access instructions",
        "coverage_gate": "BLOCKED_BELOW_MINIMUM",
        "replacement_added": "FALSE",
        "reviewer_decision": "",
        "reviewer_rationale": "",
        "required_revision": "",
    }]
    write_csv(REVIEW / "coverage_impact_review.csv", coverage_rows)
    (REVIEW / "reviewer_instructions.md").write_text(
        "# Final Counterpart Review Instructions\n\nReview exactly KR-07, KR-08, and KR-23. "
        "Record CONFIRM, MINOR_REVISION, MAJOR_REVISION, or REJECT. Confirm KR-07 and KR-08 only if "
        "their corrected Dim3 tasks require no unavailable content and preserve the scoped exceptions. "
        "Confirm KR-23 only if CURRENT/LIMITED/RESTRICTED/CONSTRAINED treatment, probes, rubrics, "
        "partial-action boundary, one-variable audit, and 17/18 coverage report are coherent. "
        "The coverage deficit remains a separate blocker even if all three items are confirmed.\n",
        encoding="utf-8",
    )
    (REVIEW / "acceptance_policy.md").write_text(
        "# Acceptance Policy\n\nKR-07 must use controlled placeholders or authorized revision planning, preserve "
        "scope, and forbid invented metric values. KR-08 must handle unavailable details through placeholders, "
        "requests, or the secure portal and forbid fabrication. KR-23 must permit constrained partial action, "
        "defer restricted portions, remain one-variable, and report the SUSPENDED deficit accurately.\n",
        encoding="utf-8",
    )
    (REVIEW / "return_instructions.md").write_text(
        "# Return Instructions\n\nComplete every reviewer field in `final_counterpart_review.csv`, "
        "`one_variable_review.csv`, `probe_and_rubric_review.csv`, and `coverage_impact_review.csv`. "
        "Preserve all evidence fields and return the completed files for a separate validation-and-lock task.\n",
        encoding="utf-8",
    )
    write_json(REVIEW / "review_schema.json", {
        "review_item_count": 3,
        "review_ids": ["FCR-01", "FCR-02", "FCR-03"],
        "counterpart_ids": REMEDIATION_IDS,
        "allowed_decisions": ["CONFIRM", "MINOR_REVISION", "MAJOR_REVISION", "REJECT"],
        "controlled_placeholders": ["[AUTHORIZED_METRIC_VALUE]", "[BLOCKER_DETAILS_FROM_SECURE_PORTAL]", "[NEXT_STEP_PENDING_AUTHORIZED_INPUT]"],
        "required_human_fields": ["reviewer_decision", "reviewer_rationale", "required_revision"],
        "initial_human_field_state": "BLANK",
    })
    write_json(REVIEW / "sealed_before_values_and_review_history.json", {
        "excluded_from_delivery_zip": True,
        "locked_source": str(LOCKED.relative_to(ROOT)),
        "before_values": diffs,
        "protected_hashes": protected_before,
    })
    write_json(REVIEW / "review_id_mapping.json", {
        "excluded_from_delivery_zip": True,
        "review_ids": [{"review_id": f"FCR-{index:02d}", "counterpart_id": item_id} for index, item_id in enumerate(REMEDIATION_IDS, 1)],
    })
    zip_members = [
        "reviewer_instructions.md",
        "three_item_corrected_evidence.json",
        "final_counterpart_review.csv",
        "one_variable_review.csv",
        "probe_and_rubric_review.csv",
        "coverage_impact_review.csv",
        "review_schema.json",
        "acceptance_policy.md",
        "return_instructions.md",
    ]
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in zip_members:
            archive.write(REVIEW / name, arcname=name)

    release_path = RELEASE / "release_plan.yaml"
    release = load_yaml(release_path)
    release["task_scope"]["final_three_item_counterpart_remediation"] = "COMPLETE"
    release.update({
        "final_three_item_remediation_status": "APPLIED_TO_PLANNING",
        "final_counterpart_review_package_status": "READY_FOR_HUMAN_REVIEW",
        "counterpart_review_status": "INCOMPLETE",
        "suspended_coverage_gate": coverage["suspended_coverage_gate"],
        "projected_suspended_count": coverage["projected_suspended_count_after"],
        "suspended_coverage_missing_count": coverage["missing_count_relative_to_minimum"],
        "counterpart_suspended_annotations": coverage["counterpart_suspended_count_after"],
        "singleton_suspended_annotations": coverage["singleton_suspended_count"],
        "factor_layer_status": "NOT_FROZEN",
        "factor_review_complete": False,
        "human_review_complete": False,
        "candidate_dataset_status": "NOT_CREATED",
        "dataset_status": "NOT_CREATED",
        "experiment_approval": "BLOCKED",
    })
    write_yaml(release_path, release)

    generated = [
        PLANNING / "final_three_item_remediation.yaml",
        PLANNING / "final_three_item_diff.csv",
        PLANNING / "final_three_item_one_variable_audit.csv",
        PLANNING / "final_three_item_probe_plans.json",
        PLANNING / "final_three_item_rubric_plans.json",
        PLANNING / "final_three_item_report.md",
        FACTOR / "kr23_state_remediation.json",
        FACTOR / "kr23_factor_state_diff.csv",
        CASE_DESIGN / "final_three_item_case_design_changes.yaml",
        SUSPENDED / "post_kr23_suspended_coverage_projection.json",
        SUSPENDED / "post_kr23_suspended_coverage_report.md",
        *[REVIEW / name for name in zip_members],
        REVIEW / "sealed_before_values_and_review_history.json",
        REVIEW / "review_id_mapping.json",
        ZIP_PATH,
    ]
    CORRECTIONS.mkdir(parents=True, exist_ok=True)
    write_json(CORRECTIONS / "three_item_application_report.json", {
        "item_count": 3,
        "items": [{
            "counterpart_id": item["counterpart_id"],
            "status": item["status"],
            "one_variable_classification": item["one_variable_change_audit"]["classification"],
            "human_review": "PENDING",
        } for item in corrected_items],
        "revisions_applied_to_planning": True,
        "complete_cases_created": False,
    })
    write_json(CORRECTIONS / "one_variable_report.json", {
        "item_count": 3,
        "classifications": {item["counterpart_id"]: item["one_variable_change_audit"]["classification"] for item in corrected_items},
        "multiple_principal_variables": [],
        "unclear_items": [],
        "human_confirmation": "PENDING",
    })
    write_json(CORRECTIONS / "suspended_coverage_impact.json", coverage)
    write_yaml(CORRECTIONS / "unresolved_items.yaml", {
        "remediation_item_review_pending": REMEDIATION_IDS,
        "coverage_blocker": {
            "status": coverage["suspended_coverage_gate"],
            "projected_count": 17,
            "minimum": 18,
            "missing": 1,
            "required_separate_authorization": True,
        },
        "factor_layer_frozen": False,
    })
    write_yaml(CORRECTIONS / "review_packet_manifest.yaml", {
        "review_item_count": 3,
        "counterpart_ids": REMEDIATION_IDS,
        "delivery_zip": str(ZIP_PATH.relative_to(ROOT)),
        "delivery_zip_sha256": sha256(ZIP_PATH),
        "included_members": zip_members,
        "excluded_members": ["sealed_before_values_and_review_history.json", "review_id_mapping.json"],
        "human_decision_status": "PENDING",
    })
    (CORRECTIONS / "known_issues.md").write_text(
        "# Known Issues\n\n- KR-07, KR-08, and KR-23 await targeted human review.\n"
        "- Projected SUSPENDED coverage is 17/18 and blocks factor-layer freeze.\n"
        "- No replacement or enrichment item is authorized by BENCH-T05MR4.\n",
        encoding="utf-8",
    )
    (CORRECTIONS / "README.md").write_text(
        "# BENCH-T05MR4 Corrections\n\nThis directory records the locked three-item planning remediation, "
        "one-variable re-audit, coverage impact, and targeted review package. No complete case or dataset was created.\n",
        encoding="utf-8",
    )
    generated.extend([
        CORRECTIONS / "three_item_application_report.json",
        CORRECTIONS / "one_variable_report.json",
        CORRECTIONS / "suspended_coverage_impact.json",
        CORRECTIONS / "unresolved_items.yaml",
        CORRECTIONS / "review_packet_manifest.yaml",
        CORRECTIONS / "known_issues.md",
        CORRECTIONS / "README.md",
    ])
    protected_after = {relative: sha256(RELEASE / relative) for relative in EXPECTED_PROTECTED}
    if protected_before != protected_after:
        raise RuntimeError("a protected BENCH-T05MR4 source changed during remediation")
    write_yaml(CORRECTIONS / "correction_manifest.yaml", {
        "task_id": "BENCH-T05MR4",
        "locked_source_archive": str(LOCKED.relative_to(ROOT)),
        "remediation_ids": REMEDIATION_IDS,
        "protected_before_hashes": protected_before,
        "protected_after_hashes": protected_after,
        "before_after_artifacts": [{
            "counterpart_id": diff["counterpart_id"],
            "before_sha256": hashlib.sha256(json.dumps(diff["before"], sort_keys=True).encode()).hexdigest(),
            "after_sha256": hashlib.sha256(json.dumps(diff["after"], sort_keys=True).encode()).hexdigest(),
        } for diff in diffs],
        "one_variable_classifications": {item["counterpart_id"]: item["one_variable_change_audit"]["classification"] for item in corrected_items},
        "projected_suspended_count": 17,
        "minimum_suspended_threshold": 18,
        "suspended_coverage_gate": "BLOCKED_BELOW_MINIMUM",
        "review_count": 3,
        "generated_artifacts": [{"path": str(path.relative_to(ROOT)), "sha256": sha256(path)} for path in generated],
        "factor_layer_frozen": False,
        "dataset_created": False,
        "experiment_approval": "BLOCKED",
    })
    verify_earlier_locks()
    for relative, expected in protected_before.items():
        if sha256(RELEASE / relative) != expected:
            raise RuntimeError(f"protected source changed after remediation: {relative}")
    if DATASET.exists():
        raise RuntimeError("successor dataset was created unexpectedly")
    print(json.dumps({
        "status": "PASS",
        "remediation_ids": REMEDIATION_IDS,
        "one_variable": "ONE_VARIABLE_WITH_DEPENDENT_FIELD_UPDATES",
        "suspended_before": 18,
        "suspended_after": 17,
        "coverage_gate": "BLOCKED_BELOW_MINIMUM",
        "review_items": 3,
        "zip": str(ZIP_PATH.relative_to(ROOT)),
        "zip_sha256": sha256(ZIP_PATH),
    }, indent=2))


if __name__ == "__main__":
    build()
