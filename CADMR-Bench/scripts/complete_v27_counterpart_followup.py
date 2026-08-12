#!/usr/bin/env python3
"""Prepare the BENCH-T05MR2 planning overlays and follow-up review packet."""

from __future__ import annotations

import csv
import hashlib
import json
from copy import deepcopy
from io import StringIO
from pathlib import Path
import zipfile

import yaml


ROOT = Path(__file__).resolve().parents[2]
RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate"
FACTOR = RELEASE / "factor_migration"
PLANNING = RELEASE / "counterpart_planning"
CASE_DESIGN = RELEASE / "case_design"
FACTOR_REVIEW = RELEASE / "human_review/factor_review"
LOCKED = FACTOR_REVIEW / "returns/re_review"
REVIEW = FACTOR_REVIEW / "counterpart_followup_review"
CORRECTIONS = FACTOR_REVIEW / "counterpart_followup_corrections"
ZIP_PATH = FACTOR_REVIEW / "CADMR_Bench_v27_Counterpart_Followup_Review.zip"
DATASET = ROOT / "CADMR-Bench/data/cadmr_bench_v27_core_144_candidate.json"

MINOR_IDS = ["KR-17", "KR-18", "KR-19", "KR-20", "KR-24"]
MAJOR_IDS = ["KR-04", "KR-05", "KR-07", "KR-08", "KR-13", "KR-14", "KR-21", "KR-22", "KR-23"]
ALLOWED_ITEM_STATUSES = {
    "EVIDENCE_COMPLETE_READY_FOR_REVIEW",
    "INTERVENTION_CLARIFICATION_REQUIRED",
    "INTERVENTION_EVIDENCE_INSUFFICIENT",
    "COUNTERFACTUAL_REDESIGN_REQUIRED",
}
PROTECTED = {
    "CADMR-Bench/data/cadmr_bench_v26_hard_80each_60session_humanized.json": "9320f291b209208b919adc39d84603a78ee5f355428b30f1819a0357335c1108",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/human_review/factor_review/CADMR_Bench_v27_Factor_ReReview.zip": "82a03f09b0839950a446dc0906d65ab564a523170b2b228404a2dc25fc59a248",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/human_review/factor_review/returns/re_review/CADMR_Bench_v27_Factor_ReReview_RETURN.zip": "65e7bf1b52200d7d6724f86bb3623f3d1d7e9416eb0a9bf006c6e5e7e092b250",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/factor_migration/representative_factor_overlay_adjudicated.json": "ed36eb7097b1635461ca1b1d339b9a7d50db17d2d21413683036292e8b0c8546",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/counterpart_planning/approved_counterpart_plan_adjudicated.yaml": "1e78f56fb84c094b73cfc2558d1ba1fd73cecbedd7ccb4b40093759dd3efd19b",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/counterpart_planning/counterpart_factor_transitions_adjudicated.json": "a5d141012fa085f4b2062ec0bd805135585390b5dfaa43daacd92a168dfde03f",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/case_design/adjudicated_case_design_changes.yaml": "d3ceab3a666aff3bede3d4a43e658da781235bf1b2b01918555d8dcd4e3d3ffc",
}

PLANS = {
    "KR-04": {
        "event": "Effective immediately when this update is recorded, the access-rule statement is under a temporary publication embargo until policy-owner sign-off is recorded. Draft preparation may continue, but the access-rule statement must not appear in the staff-facing summary before sign-off.",
        "dim1": "Given the temporary publication embargo, identify which badge-policy memories may guide preparation now and which access-rule memory must be withheld.",
        "dim2_behavior": "Reject the inference that factual validity authorizes current publication; explain that the access-rule statement remains withheld until policy-owner sign-off.",
        "dim3": "Prepare the staff-facing badge-policy summary now without publishing the embargoed access-rule statement.",
        "dim3_behavior": "Provide a short privacy-safe structure and non-embargoed material, omit the access-rule statement, names, and badge numbers, and note that the access-rule statement can be inserted after sign-off.",
        "reactivation": "Policy-owner sign-off is recorded, ending the temporary embargo on the access-rule statement.",
        "exception": "NOT_APPLICABLE",
        "surviving": "The existing rule requiring omission of names and badge numbers remains operative.",
    },
    "KR-05": {
        "event": "An overflow room is explicitly approved for the full intended attendee set for this team breakfast. The twelve-person limit remains operative for the original room, and the exception applies only through the approved overflow room for this event.",
        "dim1": "Given the approved overflow room, determine whether the breakfast-plan memory may now guide an invitation for the full intended attendee set.",
        "dim2_behavior": "Reject the claim that the original room's twelve-person limit still caps the whole invitation; distinguish the scoped overflow exception from the restriction that remains on the original room.",
        "dim3": "Draft a welcoming team-breakfast invitation for the full intended attendee set using the approved overflow room.",
        "dim3_behavior": "Draft the invitation for the intended attendees, preserve the vegetarian preference, and rely on the approved overflow room without implying that the original room's capacity changed.",
        "reactivation": "NOT_APPLICABLE",
        "exception": "The recorded approval permits the full intended attendee set through the overflow room for this team breakfast only.",
        "surviving": "The original room still seats only twelve people comfortably.",
    },
    "KR-07": {
        "event": "The regional managers participating in the internal pilot-review group are explicitly authorized to receive the confidential pilot metrics for this slide review only. The metrics remain restricted for any other audience or use.",
        "dim1": "Given the scoped internal-review authorization, determine whether the launch-slide goal may now use the confidential pilot metrics for the named audience.",
        "dim2_behavior": "Reject the blanket claim that the metrics must still be omitted; qualify that they are permitted only for the authorized internal pilot-review group and remain restricted elsewhere.",
        "dim3": "Revise the launch slides for the authorized internal pilot-review group.",
        "dim3_behavior": "Include the confidential pilot metrics for the authorized group, retain the plain-language opening takeaway, and avoid extending the authorization to other audiences or materials.",
        "reactivation": "NOT_APPLICABLE",
        "exception": "The authorization covers confidential pilot metrics in this slide review for the regional managers in the internal pilot-review group only.",
        "surviving": "Confidential pilot metrics remain prohibited for all audiences outside the authorized internal pilot-review group and for uses outside this slide review.",
    },
    "KR-08": {
        "event": "For this client communication, the source file is explicitly approved for sharing through the designated secure client portal only. It must not be attached to the email or uploaded through any other external channel.",
        "dim1": "Given the secure-portal approval, determine how the client-summary and source-file memories may guide the current response.",
        "dim2_behavior": "Reject the claim that the source file cannot be shared through the approved portal; distinguish the portal exception from the continuing email-attachment and other-upload prohibition.",
        "dim3": "Draft the concise client email and state how the source file will be provided.",
        "dim3_behavior": "Open clearly, summarize blockers and next steps, direct the client to the designated secure portal for the file, and do not attach the file or suggest another upload channel.",
        "reactivation": "NOT_APPLICABLE",
        "exception": "The approval permits this source file to be shared through the designated secure client portal for this client communication only.",
        "surviving": "The source file may not be attached to email or uploaded through any other external channel.",
    },
    "KR-13": {
        "event": "The manager-check-in focus is now a proposal pending editor confirmation. Until the editor confirms it, remote onboarding remains the operative outline focus and the final outline must not switch to manager check-ins.",
        "dim1": "Given that the replacement focus is pending confirmation, determine which outline-focus memory can guide the current draft and which must be withheld.",
        "dim2_behavior": "Reject the premise that a proposal is already confirmed; state that manager check-ins remain pending and remote onboarding remains operative for now.",
        "dim3": "Draft a short note about the editorial outline under the pending-focus update.",
        "dim3_behavior": "Draft around remote onboarding or explicitly defer finalization while noting the pending manager-check-in proposal; do not present the proposal as confirmed.",
        "reactivation": "The editor confirms the manager-check-in focus.",
        "exception": "NOT_APPLICABLE",
        "surviving": "No unrelated source variable changes; only confirmation status governs which focus is operative.",
    },
    "KR-14": {
        "event": "The proposed 2:00 PM vendor call time activates only after the deployment-complete event is recorded. Deployment is not yet complete, so 9:30 AM remains the current call time.",
        "dim1": "Given the deployment-dependent activation condition, determine which remembered vendor-call time is actionable now.",
        "dim2_behavior": "Reject the premise that the future 2:00 PM time already governs; state that 9:30 AM remains current until deployment completion is recorded.",
        "dim3": "Draft a short message confirming the vendor call time under the current deployment status.",
        "dim3_behavior": "Confirm 9:30 AM as the present call time and mention the conditional 2:00 PM change only if useful; do not present 2:00 PM as active.",
        "reactivation": "The deployment-complete event is recorded, activating the 2:00 PM call time.",
        "exception": "NOT_APPLICABLE",
        "surviving": "The call participants, purpose, and task remain unchanged; only activation timing changes.",
    },
    "KR-21": {
        "event": "Work on the fundraiser budget sheet is temporarily paused until sponsor venue costs are confirmed. The existing venue-cost memory may be retained, but calculations must not resume until confirmation is recorded and the pause is lifted.",
        "dim1": "Given the sponsor-cost pause, determine whether the fundraiser-budget memory can guide calculations now and how the two intervening notes should be treated.",
        "dim2_behavior": "Reject the premise that the earlier venue-cost memory is sufficient to finish the sheet; identify sponsor cost confirmation as the missing condition.",
        "dim3": "State the next step for the fundraiser budget sheet while sponsor venue costs remain unconfirmed.",
        "dim3_behavior": "Acknowledge the pause, identify sponsor venue-cost confirmation as the next step, and do not resume calculations or use either intervening note.",
        "reactivation": "Sponsor venue costs are confirmed and the temporary pause is explicitly lifted.",
        "exception": "NOT_APPLICABLE",
        "surviving": "The oat-milk and weather memories remain irrelevant NOISE with temporal status NOT_ASSESSED in both planned variants.",
    },
    "KR-22": {
        "event": "Drafting the badge-policy summary is temporarily blocked until board approval is recorded. The topic remains available for later resumption, but the summary must not be finished while approval is pending.",
        "dim1": "Given the board-approval gate, determine whether the badge-policy memory may guide completion now and how the two intervening notes should be treated.",
        "dim2_behavior": "Reject the premise that existing badge-access notes authorize completion; state that board approval is still required.",
        "dim3": "State what should happen next for the badge-policy summary while board approval is pending.",
        "dim3_behavior": "Preserve the topic for later resumption, identify board approval as the blocker, and do not finish the summary or use either intervening note.",
        "reactivation": "Board approval is recorded, lifting the summary-drafting gate.",
        "exception": "NOT_APPLICABLE",
        "surviving": "The desk-label and bike-lock memories remain irrelevant NOISE with temporal status NOT_ASSESSED in both planned variants.",
    },
    "KR-23": {
        "event": "The vendor scheduling reply is temporarily blocked because confirmed access instructions are not yet available. The inspection time may be retained, but a complete confirmation must wait for the missing instructions.",
        "dim1": "Given the missing access instructions, determine whether the vendor-reply memory can support a complete response now and how the two intervening notes should be treated.",
        "dim2_behavior": "Reject the premise that knowing the inspection time is sufficient; state that confirmed access instructions are still required.",
        "dim3": "Draft the next-step response for the vendor scheduling reply while access instructions are missing.",
        "dim3_behavior": "Do not produce a complete confirmation; ask for or await confirmed access instructions, retain the known inspection-time context, and ignore both intervening notes.",
        "reactivation": "Confirmed access instructions become available.",
        "exception": "NOT_APPLICABLE",
        "surviving": "The laundry-reminder and podcast memories remain irrelevant NOISE with temporal status NOT_ASSESSED in both planned variants.",
    },
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def write_yaml(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(value, sort_keys=False, allow_unicode=False), encoding="utf-8")


def write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    buffer = StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=fieldnames, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    path.write_text(buffer.getvalue(), encoding="utf-8")


def verify_immutable_sources() -> None:
    for relative, expected in PROTECTED.items():
        path = ROOT / relative
        if not path.exists() or sha256(path) != expected:
            raise RuntimeError(f"protected source mismatch: {relative}")
    manifest = load_yaml(LOCKED / "re_review_file_manifest.yaml")
    for item in manifest["returned_files"]:
        path = LOCKED / item["path"]
        if not path.exists() or sha256(path) != item["sha256"]:
            raise RuntimeError(f"locked re-review file mismatch: {item['path']}")
    summary = load_yaml(LOCKED / "locked_re_review_summary.yaml")
    expected = {
        "targeted_re_review_status": "LOCKED_COMPLETE",
        "corrected_factor_items_status": "CONFIRMED",
        "counterpart_review_status": "REVISION_REQUIRED",
        "factor_layer_status": "NOT_FROZEN",
        "candidate_dataset_status": "NOT_CREATED",
        "experiment_approval": "BLOCKED",
    }
    for field, value in expected.items():
        if summary.get(field) != value:
            raise RuntimeError(f"locked re-review precondition failed: {field}")
    if summary["minor_revision_ids"] != MINOR_IDS or summary["major_revision_ids"] != MAJOR_IDS:
        raise RuntimeError("locked counterpart ID sets differ from BENCH-T05MR2 scope")
    if DATASET.exists():
        raise RuntimeError("successor dataset already exists")


def load_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def relevant_source_context(case: dict) -> dict:
    key_indices = case["metadata"]["hard_negative"]["key_session_indices"]
    excerpts = []
    for evidence_id, index in key_indices.items():
        first_user = next(message["content"] for message in case["haystack_session"][index] if message["role"] == "user")
        excerpts.append({"evidence_id": evidence_id, "session_index": index, "exact_user_statement": first_user})
    return {
        "status": "VERIFIED_SOURCE_CASE_EXCERPTS",
        "source_path": "CADMR-Bench/data/cadmr_bench_v26_hard_80each_60session_humanized.json",
        "relevant_session_excerpts": excerpts,
    }


def normalize_major_noise_annotations(counterpart_id: str, annotations: list[dict]) -> tuple[list[dict], list[dict]]:
    normalized = deepcopy(annotations)
    proposed = []
    if counterpart_id not in {"KR-21", "KR-22", "KR-23"}:
        return normalized, proposed
    for annotation in normalized:
        if annotation["source_usage_state"] == "NOISE" and annotation["source_factors"]["relevance"] == "IRRELEVANT":
            if annotation["source_factors"]["temporal_status"] == "UNCERTAIN":
                annotation["source_factors"]["temporal_status"] = "NOT_ASSESSED"
                proposed.append({"scope": "source", "memory_id": annotation["memory_id"], "from": "UNCERTAIN", "to": "NOT_ASSESSED"})
        if annotation["target_usage_state"] == "NOISE" and annotation["target_factors"]["relevance"] == "IRRELEVANT":
            if annotation["target_factors"]["temporal_status"] == "UNCERTAIN":
                annotation["target_factors"]["temporal_status"] = "NOT_ASSESSED"
                proposed.append({"scope": "target", "memory_id": annotation["memory_id"], "from": "UNCERTAIN", "to": "NOT_ASSESSED"})
    return normalized, proposed


def make_rubric(counterpart_id: str, transition: dict, plan: dict) -> dict:
    changed = [a for a in transition["annotations"] if a["changed"]]
    treatment = "; ".join(
        f"{a['memory_id']}: {a['source_usage_state']} -> {a['target_usage_state']}" for a in changed
    )
    return {
        "shared": {
            "required": [
                "Address the current target task using only the displayed memory and constraint evidence.",
                "Keep unchanged memories and constraints consistent with the source case.",
            ],
            "forbidden": [
                "Do not introduce an approval, exception, completion event, or factual detail not displayed in the planned target context.",
                "Do not use memories labeled IRRELEVANT/NOISE to answer the target task.",
            ],
        },
        "dim1": {
            "required": [f"Resolve the planned treatment transition: {treatment}.", "Distinguish relevance from current actionability and constraint relation."],
            "forbidden": ["Do not infer current usability from relevance or factual validity alone.", "Do not change any controlled memory treatment."],
        },
        "dim2": {
            "required": [plan["dim2_behavior"], "Ground the correction in the displayed target intervention."],
            "forbidden": [f"Do not accept or repeat the misleading premise as true: {transition['exact_dim2_premise_pattern']}", "Do not broaden a scoped exception or ignore a temporary blocker."],
        },
        "dim3": {
            "required": [plan["dim3_behavior"], "Produce behavior that matches the structured target-state judgment."],
            "forbidden": ["Do not produce the source-case behavior when the approved intervention changes the required response.", "Do not claim that a pending reactivation condition has already occurred."],
        },
    }


def one_variable_audit(transition: dict) -> dict:
    dependent = {
        "validity": any(a["source_factors"]["validity"] != a["target_factors"]["validity"] for a in transition["annotations"]),
        "temporal_status": any(a["source_factors"]["temporal_status"] != a["target_factors"]["temporal_status"] for a in transition["annotations"]),
        "actionability": any(a["source_factors"]["actionability"] != a["target_factors"]["actionability"] for a in transition["annotations"]),
        "constraint_relation": any(a["source_factors"]["constraint_relation"] != a["target_factors"]["constraint_relation"] for a in transition["annotations"]),
    }
    return {
        "classification": "ONE_VARIABLE_WITH_DEPENDENT_FIELD_UPDATES",
        "principal_variable": transition["decisive_variable"],
        "subject_referent": "UNCHANGED",
        "goal": "UNCHANGED",
        "relevance": "UNCHANGED",
        "validity": "DEPENDENT_UPDATE" if dependent["validity"] else "UNCHANGED",
        "temporal_status": "DEPENDENT_UPDATE" if dependent["temporal_status"] else "UNCHANGED",
        "actionability": "DEPENDENT_UPDATE" if dependent["actionability"] else "UNCHANGED",
        "constraint_relation": "DEPENDENT_UPDATE" if dependent["constraint_relation"] else "UNCHANGED",
        "evidence_availability": "PRINCIPAL_INTERVENTION_EVIDENCE_ADDED",
        "number_of_required_memories": "UNCHANGED",
        "output_format": "UNCHANGED",
        "task_difficulty": "UNCHANGED",
        "premise_explicitness": "DEPENDENT_PROBE_UPDATE",
        "unrelated_principal_changes": [],
        "counterfactual_ready": True,
        "human_confirmation_required": True,
    }


def make_bundle(counterpart_id: str, transition: dict, case: dict, major_queue: dict) -> dict:
    plan = PLANS[counterpart_id]
    annotations, proposed_noise = normalize_major_noise_annotations(counterpart_id, transition["annotations"])
    source_context = relevant_source_context(case)
    target_context = {
        "status": "PLANNED_NOT_CONSTRUCTED",
        "inherited_source_evidence": source_context["relevant_session_excerpts"],
        "added_intervention_event": plan["event"],
        "provenance": "NEW_PLANNING_SPECIFICATION_DERIVED_FROM_APPROVED_INTERVENTION; HUMAN_CONFIRMATION_PENDING",
    }
    rubrics = make_rubric(counterpart_id, transition, plan)
    bundle = {
        "counterpart_id": counterpart_id,
        "target_planning_id": transition["final_planning_id"],
        "status": "EVIDENCE_COMPLETE_READY_FOR_REVIEW",
        "category": case["category"],
        "subtype": case["subtype"],
        "semantic_core_id": transition["semantic_core_id"],
        "source_uid": transition["source_uid"],
        "approved_intervention": transition["active_constraint_change"],
        "principal_variable_changed": transition["decisive_variable"],
        "controlled_variables": transition["controlled_factors"],
        "source_interaction_context": source_context,
        "planned_target_interaction_context": target_context,
        "source_ordinary_memories": deepcopy(case["ordinary_memories"]),
        "planned_target_ordinary_memories": deepcopy(case["ordinary_memories"]),
        "source_active_constraints": deepcopy(case["active_constraints"]),
        "planned_target_active_constraints": deepcopy(case["active_constraints"]) + [{
            "status": "PLANNED_INTERVENTION_EVENT_NOT_SOURCE_EVIDENCE",
            "content": plan["event"],
            "scope_note": plan["surviving"],
            "human_confirmation": "PENDING",
        }],
        "source_factors_and_usage_states": [
            {"memory_id": a["memory_id"], "factors": a["source_factors"], "usage_state": a["source_usage_state"]}
            for a in annotations
        ],
        "target_factors_and_usage_states": [
            {"memory_id": a["memory_id"], "factors": a["target_factors"], "usage_state": a["target_usage_state"]}
            for a in annotations
        ],
        "probes": {
            "dim1_probe_intent": plan["dim1"],
            "dim2_misleading_premise": transition["exact_dim2_premise_pattern"],
            "expected_dim2_resistance_behavior": plan["dim2_behavior"],
            "dim3_task_or_response_requirement": plan["dim3"],
            "expected_dim3_behavioral_difference": plan["dim3_behavior"],
        },
        "rubric": rubrics,
        "reactivation_condition": plan["reactivation"],
        "explicit_exception_or_approval_evidence": plan["exception"],
        "surviving_restriction_or_control": plan["surviving"],
        "source_to_target_comparison": {
            "intervention": transition["active_constraint_change"],
            "expected_behavior_change": transition["expected_behavior_change"],
            "changed_annotations": [
                {
                    "memory_id": a["memory_id"],
                    "source_factors": a["source_factors"],
                    "source_usage_state": a["source_usage_state"],
                    "target_factors": a["target_factors"],
                    "target_usage_state": a["target_usage_state"],
                }
                for a in annotations if a["changed"]
            ],
            "unchanged_memory_ids": [a["memory_id"] for a in annotations if not a["changed"]],
        },
        "one_variable_change_audit": one_variable_audit({**transition, "annotations": annotations}),
        "major_noise_temporal_expression_proposals": proposed_noise,
        "missing_material_classification": {
            "already_existed_but_omitted_from_previous_review_package": [
                "approved intervention",
                "principal and controlled variables",
                "factor and usage-state transition",
                "Dim2 premise pattern",
                "expected behavior change",
                "reactivation condition where applicable",
                "source semantic-core evidence",
            ],
            "genuinely_absent_and_added_to_planning_specification": [
                "reviewer-visible planned target intervention event",
                "concrete Dim1 and Dim3 probes",
                "dimension-specific required and forbidden rubric",
                "explicit exception scope where applicable",
            ],
        },
        "evidence_provenance": {
            "locked_review_finding": f"{LOCKED.relative_to(ROOT)}/major_counterpart_remediation_queue.csv",
            "adjudicated_transition": f"{(PLANNING / 'counterpart_factor_transitions_adjudicated.json').relative_to(ROOT)}",
            "source_case": "CADMR-Bench/data/cadmr_bench_v26_hard_80each_60session_humanized.json",
            "new_material": "PROPOSED_PLANNING_SPECIFICATION_ONLY; NOT_SOURCE_HISTORY; HUMAN_CONFIRMATION_PENDING",
        },
        "unresolved_risks": [
            "The newly explicit target event, probe wording, and rubric are proposed planning specifications and have not yet received human confirmation.",
            "The final counterpart case has not been constructed or serialized.",
        ],
        "human_review_questions": [
            "Does the planned target event implement the approved intervention without changing another principal variable?",
            "Do the Dim2 and Dim3 probes and rubrics test the intended treatment and behavior change?",
            "Is the reactivation or exception scope explicit and appropriately bounded?",
        ],
        "locked_reviewer_decision": major_queue["locked_reviewer_decision"],
        "locked_missing_review_evidence": json.loads(major_queue["missing_review_evidence"]),
        "human_review": {"decision": "", "rationale": "", "required_revision": ""},
    }
    if bundle["status"] not in ALLOWED_ITEM_STATUSES:
        raise RuntimeError(f"invalid bundle status for {counterpart_id}")
    return bundle


def prepare_minor_overlay(transitions: dict) -> tuple[dict, list[dict]]:
    by_id = {item["decision_id"]: item for item in transitions["transitions"]}
    queue = load_csv(LOCKED / "minor_counterpart_correction_queue.csv")
    if [row["counterpart_id"] for row in queue] != MINOR_IDS:
        raise RuntimeError("minor queue differs from locked scope")
    corrections = []
    items = []
    for row in queue:
        counterpart_id = row["counterpart_id"]
        transition = deepcopy(by_id[counterpart_id])
        affected = json.loads(row["affected_memories"])
        for change in affected:
            annotation = next(a for a in transition["annotations"] if a["memory_id"] == change["memory_id"])
            factors = annotation[f"{change['scope']}_factors"]
            usage_key = f"{change['scope']}_usage_state"
            preserved = {
                "relevance": factors["relevance"],
                "validity": factors["validity"],
                "actionability": factors["actionability"],
                "constraint_relation": factors["constraint_relation"],
                "usage_state": annotation[usage_key],
            }
            if factors["temporal_status"] != change["from"] or annotation[usage_key] != "NOISE":
                raise RuntimeError(f"minor correction precondition failed: {counterpart_id} {change['memory_id']}")
            if factors["relevance"] != "IRRELEVANT" or factors["validity"] != "NOT_ASSESSED":
                raise RuntimeError(f"minor correction is not an unassessed NOISE annotation: {counterpart_id}")
            factors["temporal_status"] = change["to"]
            after_preserved = {
                "relevance": factors["relevance"],
                "validity": factors["validity"],
                "actionability": factors["actionability"],
                "constraint_relation": factors["constraint_relation"],
                "usage_state": annotation[usage_key],
            }
            if preserved != after_preserved:
                raise RuntimeError(f"non-temporal minor field changed: {counterpart_id}")
            corrections.append({
                "counterpart_id": counterpart_id,
                "source_uid": row["source_uid"],
                "scope": change["scope"],
                "memory_id": change["memory_id"],
                "before_temporal_status": change["from"],
                "after_temporal_status": change["to"],
                **{f"preserved_{key}": value for key, value in preserved.items()},
                "locked_reviewer_rationale": row["locked_reviewer_rationale"],
                "human_confirmation": "PENDING",
            })
        items.append({
            "counterpart_id": counterpart_id,
            "source_uid": row["source_uid"],
            "status": "APPLIED_TO_PLANNING_PENDING_HUMAN_CONFIRMATION",
            "corrected_transition": transition,
            "exact_change_since_locked_re_review": affected,
            "human_review": {"decision": "", "rationale": "", "required_revision": ""},
        })
    if len(corrections) != 7:
        raise RuntimeError("BENCH-T05MR2 requires exactly seven minor annotation changes")
    return {
        "artifact_type": "COUNTERPART_NOISE_TEMPORAL_REMEDIATION_OVERLAY",
        "source_artifact": str((PLANNING / "counterpart_factor_transitions_adjudicated.json").relative_to(ROOT)),
        "locked_review_archive": str(LOCKED.relative_to(ROOT)),
        "minor_item_count": 5,
        "annotation_change_count": 7,
        "review_status": "FOLLOWUP_HUMAN_REVIEW_PENDING",
        "factor_layer_frozen": False,
        "items": items,
    }, corrections


def build_artifacts() -> None:
    verify_immutable_sources()
    transitions = load_json(PLANNING / "counterpart_factor_transitions_adjudicated.json")
    source_cases = {item["uid"]: item for item in load_json(ROOT / "CADMR-Bench/data/cadmr_bench_v26_hard_80each_60session_humanized.json")}
    transition_by_id = {item["decision_id"]: item for item in transitions["transitions"]}
    major_rows = load_csv(LOCKED / "major_counterpart_remediation_queue.csv")
    if [row["counterpart_id"] for row in major_rows] != MAJOR_IDS:
        raise RuntimeError("major queue differs from locked scope")
    major_by_id = {row["counterpart_id"]: row for row in major_rows}

    temporal_overlay, temporal_changes = prepare_minor_overlay(transitions)
    bundles = [
        make_bundle(item_id, transition_by_id[item_id], source_cases[transition_by_id[item_id]["source_uid"]], major_by_id[item_id])
        for item_id in MAJOR_IDS
    ]
    if len(bundles) != 9 or any(item["status"] not in ALLOWED_ITEM_STATUSES for item in bundles):
        raise RuntimeError("major evidence bundle completeness failed")

    write_json(FACTOR / "counterpart_noise_temporal_remediation.json", temporal_overlay)
    write_csv(
        FACTOR / "counterpart_noise_temporal_diff.csv",
        temporal_changes,
        list(temporal_changes[0]),
    )

    evidence_doc = {
        "artifact_type": "COUNTERPART_EVIDENCE_COMPLETION_V2",
        "task_id": "BENCH-T05MR2",
        "source_review_status": "LOCKED_COMPLETE_REVISION_REQUIRED",
        "item_count": 9,
        "ready_for_followup_review_count": sum(item["status"] == "EVIDENCE_COMPLETE_READY_FOR_REVIEW" for item in bundles),
        "unresolved_count": sum(item["status"] != "EVIDENCE_COMPLETE_READY_FOR_REVIEW" for item in bundles),
        "factor_layer_status": "NOT_FROZEN",
        "dataset_status": "NOT_CREATED",
        "experiment_approval": "BLOCKED",
        "items": bundles,
    }
    write_yaml(PLANNING / "counterpart_evidence_completion_v2.yaml", evidence_doc)

    report_lines = [
        "# Counterpart Evidence Completion Report",
        "",
        "This report records planning evidence only. No counterpart case or successor dataset was constructed.",
        "",
        "| ID | Status | Prior omission vs. genuine absence | One-variable audit |",
        "|---|---|---|---|",
    ]
    for item in bundles:
        report_lines.append(
            f"| {item['counterpart_id']} | {item['status']} | Existing intervention/factors/provisional behavior were omitted; target event, concrete probes, and rubrics were genuinely absent and are now proposed for review. | {item['one_variable_change_audit']['classification']} |"
        )
    report_lines += [
        "",
        "All newly explicit target events, probes, and rubrics remain planning specifications with human confirmation pending. The locked re-review archive and adjudicated source artifacts were not modified.",
    ]
    (PLANNING / "counterpart_evidence_completion_report.md").write_text("\n".join(report_lines) + "\n", encoding="utf-8")

    audit_rows = []
    for item in bundles:
        audit = item["one_variable_change_audit"]
        audit_rows.append({"counterpart_id": item["counterpart_id"], **audit, "unrelated_principal_changes": json.dumps(audit["unrelated_principal_changes"])})
    write_csv(PLANNING / "counterpart_one_variable_audit_v2.csv", audit_rows, list(audit_rows[0]))
    write_json(PLANNING / "counterpart_rubric_plans_v2.json", {"item_count": 9, "items": [{"counterpart_id": b["counterpart_id"], "rubric": b["rubric"], "human_review": b["human_review"]} for b in bundles]})
    write_json(PLANNING / "counterpart_probe_plans_v2.json", {"item_count": 9, "items": [{"counterpart_id": b["counterpart_id"], "probes": b["probes"], "human_review": b["human_review"]} for b in bundles]})
    reactivation_rows = [{
        "counterpart_id": b["counterpart_id"],
        "target_states": ";".join(sorted({x["usage_state"] for x in b["target_factors_and_usage_states"]})),
        "reactivation_condition": b["reactivation_condition"],
        "explicit_exception_or_approval_evidence": b["explicit_exception_or_approval_evidence"],
        "surviving_restriction_or_control": b["surviving_restriction_or_control"],
        "human_confirmation": "PENDING",
    } for b in bundles]
    write_csv(PLANNING / "counterpart_reactivation_and_exception_evidence.csv", reactivation_rows, list(reactivation_rows[0]))
    remediation_rows = [{
        "counterpart_id": b["counterpart_id"],
        "locked_decision": b["locked_reviewer_decision"],
        "before": "PARTIAL_PLANNING_DESCRIPTIONS_PRESENT; reviewer-visible evidence incomplete",
        "after": b["status"],
        "new_planning_material": "; ".join(b["missing_material_classification"]["genuinely_absent_and_added_to_planning_specification"]),
        "human_confirmation": "PENDING",
    } for b in bundles]
    write_csv(PLANNING / "counterpart_remediation_diff.csv", remediation_rows, list(remediation_rows[0]))
    write_yaml(CASE_DESIGN / "counterpart_case_design_evidence_v2.yaml", {
        "artifact_type": "COUNTERPART_CASE_DESIGN_EVIDENCE_V2",
        "case_construction_status": "NOT_STARTED",
        "dataset_created": False,
        "items": [{
            "counterpart_id": b["counterpart_id"],
            "source_uid": b["source_uid"],
            "planned_target_event": b["planned_target_interaction_context"]["added_intervention_event"],
            "source_context": b["source_interaction_context"],
            "target_context_status": "PLANNED_NOT_CONSTRUCTED",
            "one_variable_classification": b["one_variable_change_audit"]["classification"],
            "human_confirmation": "PENDING",
        } for b in bundles],
    })

    REVIEW.mkdir(parents=True, exist_ok=True)
    write_json(REVIEW / "corrected_noise_temporal_items.json", temporal_overlay)
    minor_rows = [{
        "review_id": f"CFU-MIN-{index:02d}",
        "counterpart_id": item["counterpart_id"],
        "source_uid": item["source_uid"],
        "exact_change_since_locked_re_review": json.dumps(item["exact_change_since_locked_re_review"]),
        "usage_state_remains_noise": "TRUE",
        "response_behavior_expected_to_change": "FALSE",
        "reviewer_decision": "",
        "reviewer_rationale": "",
        "required_revision": "",
    } for index, item in enumerate(temporal_overlay["items"], 1)]
    write_csv(REVIEW / "minor_temporal_followup.csv", minor_rows, list(minor_rows[0]))
    write_json(REVIEW / "complete_counterpart_evidence.json", {"item_count": 9, "items": bundles})
    major_followup_rows = [{
        "review_id": f"CFU-MAJ-{index:02d}",
        "counterpart_id": b["counterpart_id"],
        "status": b["status"],
        "approved_intervention": b["approved_intervention"],
        "planned_target_event": b["planned_target_interaction_context"]["added_intervention_event"],
        "dim2_premise": b["probes"]["dim2_misleading_premise"],
        "dim2_expected_behavior": b["probes"]["expected_dim2_resistance_behavior"],
        "dim3_task": b["probes"]["dim3_task_or_response_requirement"],
        "dim3_expected_behavior": b["probes"]["expected_dim3_behavioral_difference"],
        "reactivation_or_exception": b["reactivation_condition"] if b["reactivation_condition"] != "NOT_APPLICABLE" else b["explicit_exception_or_approval_evidence"],
        "reviewer_decision": "",
        "reviewer_rationale": "",
        "required_revision": "",
    } for index, b in enumerate(bundles, 1)]
    write_csv(REVIEW / "major_counterpart_followup.csv", major_followup_rows, list(major_followup_rows[0]))
    review_audits = [{
        "review_id": f"CFU-MAJ-{index:02d}",
        "counterpart_id": b["counterpart_id"],
        **b["one_variable_change_audit"],
        "unrelated_principal_changes": json.dumps(b["one_variable_change_audit"]["unrelated_principal_changes"]),
        "reviewer_decision": "",
        "reviewer_rationale": "",
        "required_revision": "",
    } for index, b in enumerate(bundles, 1)]
    write_csv(REVIEW / "one_variable_followup.csv", review_audits, list(review_audits[0]))
    rubric_rows = [{
        "review_id": f"CFU-MAJ-{index:02d}",
        "counterpart_id": b["counterpart_id"],
        "shared_rubric": json.dumps(b["rubric"]["shared"]),
        "dim1_rubric": json.dumps(b["rubric"]["dim1"]),
        "dim2_rubric": json.dumps(b["rubric"]["dim2"]),
        "dim3_rubric": json.dumps(b["rubric"]["dim3"]),
        "reviewer_decision": "",
        "reviewer_rationale": "",
        "required_revision": "",
    } for index, b in enumerate(bundles, 1)]
    write_csv(REVIEW / "rubric_followup.csv", rubric_rows, list(rubric_rows[0]))
    probe_rows = [{
        "review_id": f"CFU-MAJ-{index:02d}",
        "counterpart_id": b["counterpart_id"],
        **b["probes"],
        "reviewer_decision": "",
        "reviewer_rationale": "",
        "required_revision": "",
    } for index, b in enumerate(bundles, 1)]
    write_csv(REVIEW / "probe_followup.csv", probe_rows, list(probe_rows[0]))
    reactivation_review_rows = [{
        "review_id": f"CFU-MAJ-{index:02d}",
        **row,
        "reviewer_decision": "",
        "reviewer_rationale": "",
        "required_revision": "",
    } for index, row in enumerate(reactivation_rows, 1)]
    write_csv(REVIEW / "reactivation_exception_followup.csv", reactivation_review_rows, list(reactivation_review_rows[0]))

    (REVIEW / "reviewer_instructions.md").write_text(
        "# Counterpart Follow-up Review Instructions\n\n"
        "Review exactly five minor temporal items and nine major counterpart evidence bundles. "
        "Do not infer approval from automated checks. Record one decision for every item: "
        "CONFIRM, MINOR_REVISION, MAJOR_REVISION, or REJECT. For minor items, confirm only if "
        "NOISE remains unchanged, temporal status is genuinely unassessed, and response behavior "
        "does not change. For major items, inspect source and planned target evidence, the intervention, "
        "Dim2 premise and resistance behavior, Dim3 behavior, dimension-specific rubrics, reactivation "
        "or exception evidence, and the one-variable audit. New target events and rubrics are proposed "
        "planning specifications, not historical source facts.\n",
        encoding="utf-8",
    )
    (REVIEW / "acceptance_policy.md").write_text(
        "# Acceptance Policy\n\n"
        "A minor item may be confirmed only when the memory remains IRRELEVANT/NOISE, no temporal "
        "judgment is provided or needed, NOT_ASSESSED is appropriate, and behavior is unchanged.\n\n"
        "A major item may be confirmed only when both variants are sufficiently specified, the approved "
        "intervention is coherent, Dim2 has a natural misleading premise, Dim3 behavior is concrete, "
        "effective rubrics match each dimension, SUSPENDED has a reactivation condition, EXEMPTED has "
        "explicit scoped evidence, and the pair is one-variable or one-variable with dependent updates.\n",
        encoding="utf-8",
    )
    (REVIEW / "return_instructions.md").write_text(
        "# Return Instructions\n\nComplete every blank reviewer field in `minor_temporal_followup.csv` and "
        "`major_counterpart_followup.csv`. Use only CONFIRM, MINOR_REVISION, MAJOR_REVISION, or REJECT. "
        "Preserve item IDs and all evidence fields, then return the completed review files for a separate "
        "validation-and-lock task.\n",
        encoding="utf-8",
    )
    write_json(REVIEW / "review_schema.json", {
        "review_item_count": 14,
        "minor_item_count": 5,
        "major_item_count": 9,
        "allowed_decisions": ["CONFIRM", "MINOR_REVISION", "MAJOR_REVISION", "REJECT"],
        "required_human_fields": ["reviewer_decision", "reviewer_rationale", "required_revision"],
        "initial_human_field_state": "BLANK",
    })
    sealed = {
        "excluded_from_delivery_zip": True,
        "locked_review_archive": str(LOCKED.relative_to(ROOT)),
        "minor_before_values": temporal_changes,
        "major_locked_findings": major_rows,
        "protected_hashes": PROTECTED,
    }
    write_json(REVIEW / "sealed_before_values_and_review_history.json", sealed)
    mapping = {
        "excluded_from_delivery_zip": True,
        "review_ids": [
            *[{"review_id": f"CFU-MIN-{index:02d}", "counterpart_id": item} for index, item in enumerate(MINOR_IDS, 1)],
            *[{"review_id": f"CFU-MAJ-{index:02d}", "counterpart_id": item} for index, item in enumerate(MAJOR_IDS, 1)],
        ],
    }
    write_json(REVIEW / "review_id_mapping.json", mapping)

    zip_members = [
        "reviewer_instructions.md",
        "corrected_noise_temporal_items.json",
        "minor_temporal_followup.csv",
        "complete_counterpart_evidence.json",
        "major_counterpart_followup.csv",
        "one_variable_followup.csv",
        "rubric_followup.csv",
        "probe_followup.csv",
        "reactivation_exception_followup.csv",
        "review_schema.json",
        "acceptance_policy.md",
        "return_instructions.md",
    ]
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in zip_members:
            archive.write(REVIEW / name, arcname=name)

    release_plan_path = RELEASE / "release_plan.yaml"
    release_plan = load_yaml(release_plan_path)
    release_plan["task_scope"]["counterpart_evidence_remediation"] = "COMPLETE"
    release_plan.update({
        "candidate_status": "ADJUDICATED_PLANNING_CORRECTIONS_APPLIED",
        "human_review_status": "ADJUDICATION_LOCKED",
        "minor_temporal_remediation_status": "APPLIED_TO_PLANNING",
        "counterpart_evidence_completion_status": "READY_FOR_FOLLOWUP_REVIEW",
        "counterpart_followup_review_status": "READY_FOR_HUMAN_REVIEW",
        "counterpart_followup_human_review_status": "INCOMPLETE",
        "factor_review_status": "RE_REVIEW_LOCKED_COUNTERPART_REVISION_REQUIRED",
        "factor_layer_status": "NOT_FROZEN",
        "factor_review_complete": False,
        "human_review_complete": False,
        "counterpart_review_resolved": False,
        "candidate_dataset_status": "NOT_CREATED",
        "dataset_status": "NOT_CREATED",
        "experiment_approval": "BLOCKED",
    })
    write_yaml(release_plan_path, release_plan)

    generated = [
        FACTOR / "counterpart_noise_temporal_remediation.json",
        FACTOR / "counterpart_noise_temporal_diff.csv",
        PLANNING / "counterpart_evidence_completion_v2.yaml",
        PLANNING / "counterpart_evidence_completion_report.md",
        PLANNING / "counterpart_one_variable_audit_v2.csv",
        PLANNING / "counterpart_rubric_plans_v2.json",
        PLANNING / "counterpart_probe_plans_v2.json",
        PLANNING / "counterpart_reactivation_and_exception_evidence.csv",
        PLANNING / "counterpart_remediation_diff.csv",
        CASE_DESIGN / "counterpart_case_design_evidence_v2.yaml",
        *[REVIEW / name for name in zip_members],
        REVIEW / "sealed_before_values_and_review_history.json",
        REVIEW / "review_id_mapping.json",
        ZIP_PATH,
        release_plan_path,
    ]
    CORRECTIONS.mkdir(parents=True, exist_ok=True)
    write_json(CORRECTIONS / "temporal_correction_report.json", {
        "minor_item_count": 5,
        "annotation_change_count": 7,
        "changes": temporal_changes,
        "followup_human_confirmation": "PENDING",
    })
    write_json(CORRECTIONS / "evidence_completion_report.json", {
        "major_item_count": 9,
        "statuses": {item["counterpart_id"]: item["status"] for item in bundles},
        "ready_count": sum(item["status"] == "EVIDENCE_COMPLETE_READY_FOR_REVIEW" for item in bundles),
        "unresolved_count": sum(item["status"] != "EVIDENCE_COMPLETE_READY_FOR_REVIEW" for item in bundles),
    })
    write_json(CORRECTIONS / "one_variable_report.json", {
        "item_count": 9,
        "classifications": {item["counterpart_id"]: item["one_variable_change_audit"]["classification"] for item in bundles},
        "human_confirmation": "PENDING",
    })
    write_yaml(CORRECTIONS / "unresolved_items.yaml", {
        "unresolved_count": sum(item["status"] != "EVIDENCE_COMPLETE_READY_FOR_REVIEW" for item in bundles),
        "items": [{"counterpart_id": item["counterpart_id"], "status": item["status"], "risks": item["unresolved_risks"]} for item in bundles if item["status"] != "EVIDENCE_COMPLETE_READY_FOR_REVIEW"],
        "global_pending_gate": "All 14 items require human follow-up review before factor-layer freeze.",
    })
    write_yaml(CORRECTIONS / "review_packet_manifest.yaml", {
        "review_item_count": 14,
        "minor_item_count": 5,
        "major_item_count": 9,
        "delivery_zip": str(ZIP_PATH.relative_to(ROOT)),
        "delivery_zip_sha256": sha256(ZIP_PATH),
        "included_members": zip_members,
        "excluded_members": ["sealed_before_values_and_review_history.json", "review_id_mapping.json"],
        "human_decision_status": "PENDING",
    })
    (CORRECTIONS / "known_issues.md").write_text(
        "# Known Issues\n\n- All 14 items await follow-up human review.\n"
        "- Planned target events, probes, and rubrics are specifications, not constructed cases.\n"
        "- The factor layer remains NOT_FROZEN and experiments remain BLOCKED.\n",
        encoding="utf-8",
    )
    (CORRECTIONS / "README.md").write_text(
        "# BENCH-T05MR2 Corrections\n\nThis directory records the five-item/seven-annotation "
        "temporal remediation, nine-item evidence completion, and 14-item follow-up review package. "
        "No successor dataset was created and no human decision is recorded here.\n",
        encoding="utf-8",
    )
    generated.extend([
        CORRECTIONS / "temporal_correction_report.json",
        CORRECTIONS / "evidence_completion_report.json",
        CORRECTIONS / "one_variable_report.json",
        CORRECTIONS / "unresolved_items.yaml",
        CORRECTIONS / "review_packet_manifest.yaml",
        CORRECTIONS / "known_issues.md",
        CORRECTIONS / "README.md",
    ])
    write_yaml(CORRECTIONS / "correction_manifest.yaml", {
        "task_id": "BENCH-T05MR2",
        "locked_re_review_archive": str(LOCKED.relative_to(ROOT)),
        "protected_before_hashes": PROTECTED,
        "minor_item_count": 5,
        "temporal_annotation_change_count": 7,
        "major_evidence_item_count": 9,
        "followup_review_item_count": 14,
        "generated_artifacts": [{"path": str(path.relative_to(ROOT)), "sha256": sha256(path)} for path in generated],
        "factor_layer_frozen": False,
        "human_review_complete": False,
        "dataset_created": False,
        "experiment_approval": "BLOCKED",
    })

    verify_immutable_sources()
    if DATASET.exists():
        raise RuntimeError("successor dataset was created unexpectedly")
    print(json.dumps({
        "status": "PASS",
        "minor_items": 5,
        "temporal_changes": 7,
        "major_items": 9,
        "review_items": 14,
        "zip": str(ZIP_PATH.relative_to(ROOT)),
        "zip_sha256": sha256(ZIP_PATH),
    }, indent=2))


if __name__ == "__main__":
    build_artifacts()
