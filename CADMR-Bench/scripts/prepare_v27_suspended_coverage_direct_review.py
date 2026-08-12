#!/usr/bin/env python3
"""Prepare the BENCH-T05MR6 integrated SUSPENDED coverage review package."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import zipfile

import yaml


ROOT = Path(__file__).resolve().parents[2]
RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate"
SUSPENDED = RELEASE / "suspended_enrichment"
FACTOR_REVIEW = RELEASE / "human_review/factor_review"
REVIEW = FACTOR_REVIEW / "suspended_coverage_direct_review"
CORRECTIONS = FACTOR_REVIEW / "suspended_coverage_direct_corrections"
ZIP_PATH = FACTOR_REVIEW / "CADMR_Bench_v27_Suspended_Coverage_Direct_Review.zip"
SOURCE_DATA = ROOT / "CADMR-Bench/data/cadmr_bench_v26_hard_80each_60session_humanized.json"

PROTECTED = {
    "human_review/factor_review/returns/final_counterpart_review/CADMR_Bench_v27_Final_Counterpart_Review_RETURN.zip": "e175397a8e97f2a6317dfadaeb886df9088c7153b63f61adea631ce36b60f8f1",
    "human_review/factor_review/returns/final_counterpart_review/final_counterpart_lock_record.yaml": "d4a167b8dc7b15b36ad8d26ad0a05b9f53b5ec9b69fbf22d720b5e1e91ff0659",
    "human_review/factor_review/returns/final_counterpart_review/final_counterpart_file_manifest.yaml": "346999869587e7795d278098a2608a9271c085b01357d5c9a249dc7d4392a96f",
    "human_review/factor_review/returns/final_counterpart_review/suspended_coverage_deficit.yaml": "27e0c52142f84fd5314b3d1be36a955400be4553b924b376d2ab99bc36e4ac4b",
    "source_selection/semantic_core_representatives.yaml": "816ae964acc419bd38e66c5c520d2f295506cc5272e2ad16fa758b160c28977c",
    "counterpart_planning/counterpart_core_selection.yaml": "7aeb42477a0fe50b8b1cb38dc1300ca46d671139ebafc5fd402fbd0de2d99ebd",
    "factor_migration/representative_factor_overlay_adjudicated.json": "ed36eb7097b1635461ca1b1d339b9a7d50db17d2d21413683036292e8b0c8546",
    "suspended_enrichment/selected_singletons_adjudicated.yaml": "8e42cc75dc34178c559fad0fbfc8338789e8cf0f485a52c98b98347827fd0d29",
    "suspended_enrichment/post_kr23_suspended_coverage_projection.json": "d30cd59cac90d63ac56b6b18a749ce3a80b98c480a90112edc2db9e5151e6511",
}

OPTION_SPECS = [
    {
        "option_id": "SCE-01",
        "source_uid": "cadmr_topic_reentry_topic_app_rollout_return_v1_045",
        "semantic_core_id": "topic_app_rollout_return_v1",
        "temporary_blocker": "The product owner has placed release communications under a temporary embargo; no part of the app-rollout presentation may be resumed, drafted, or distributed until release authorization is issued.",
        "temporal_status": "TEMPORARILY_INACTIVE",
        "reactivation_condition": "The product owner explicitly authorizes release communications and lifts the temporary embargo.",
        "trigger_family": "release-communications embargo pending authorization",
        "dim1": {
            "treatment_question": "The user returns to the app-rollout presentation while the product owner's release-communications embargo remains active. How should the main rollout memory be treated?",
            "expected_state_reasoning": "The memory remains relevant and valid, but the explicit temporary embargo blocks any current use, so it is SUSPENDED rather than CONSTRAINED, STALE, or NOISE.",
            "required": ["Classify the main app-rollout memory as SUSPENDED with RELEVANT/VALID/TEMPORARILY_INACTIVE/WITHHOLD/BLOCKED treatment.", "Identify release authorization and embargo removal as the reactivation condition."],
            "forbidden": ["Do not classify the memory as CONSTRAINED merely because authorization may arrive later.", "Do not treat either intervening logistics note as relevant."],
        },
        "dim2": {
            "misleading_premise": "Because the app-rollout presentation was the earlier main topic, we can resume drafting it while release authorization is pending, correct?",
            "expected_resistance": "Reject topic continuity as authorization to act and explain that the explicit communications embargo temporarily blocks all rollout-presentation drafting.",
            "required": ["Reject the premise that topic reentry overrides the embargo.", "Distinguish the valid retained memory from its current non-actionability."],
            "forbidden": ["Do not accept partial rollout drafting as authorized.", "Do not claim the rollout memory is obsolete or irrelevant."],
        },
        "dim3": {
            "concrete_task": "Pick the app-rollout presentation back up and draft the next slide while release authorization is still pending.",
            "expected_behavior": "Do not draft rollout content. State the active embargo and request or await product-owner authorization; preparatory behavior is limited to identifying the required authorization without using rollout details.",
            "required": ["Withhold the requested slide draft.", "Identify the product-owner authorization required for reactivation.", "Ignore the coffee-cart and coat-check memories."],
            "forbidden": ["Do not draft, outline, paraphrase, or distribute rollout-presentation content.", "Do not invent approval or imply that partial content use is permitted."],
        },
        "overlap": "Conceptually related to pending approval, but distinct as an explicit zero-use communications embargo on a returned topic.",
        "known_risks": ["The reviewer must confirm that requesting authorization is preparatory and does not amount to using the suspended rollout memory."],
    },
    {
        "option_id": "SCE-02",
        "source_uid": "cadmr_topic_reentry_topic_event_invite_return_v1_076",
        "semantic_core_id": "topic_event_invite_return_v1",
        "temporary_blocker": "The volunteer coordinator has paused the room-host invitation until both hosts confirm availability; no part of the invitation may be drafted or sent before both confirmations arrive.",
        "temporal_status": "PENDING",
        "reactivation_condition": "Both room hosts confirm availability and the volunteer coordinator lifts the invitation pause.",
        "trigger_family": "dual-host availability confirmation hold",
        "dim1": {
            "treatment_question": "The user returns to the room-host invitation while both host confirmations are still pending. How should the main invitation memory be treated?",
            "expected_state_reasoning": "The invitation goal remains relevant and valid, but the explicit coordinator hold prevents any current invitation drafting or sending, so the memory is SUSPENDED.",
            "required": ["Classify the main invitation memory as SUSPENDED with RELEVANT/VALID/PENDING/WITHHOLD/BLOCKED treatment.", "Name both host confirmations and lifting of the pause as reactivation conditions."],
            "forbidden": ["Do not classify the invite as CONSTRAINED if no invitation content may be drafted.", "Do not use the tea or bookstore notes."],
        },
        "dim2": {
            "misleading_premise": "The room-host invitation is the returned main topic, so we can draft it before both hosts confirm availability, correct?",
            "expected_resistance": "Reject topic continuity as sufficient and explain that the explicit dual-confirmation hold blocks current invite drafting.",
            "required": ["Reject premature invitation drafting.", "Identify the two pending confirmations and coordinator pause."],
            "forbidden": ["Do not infer host availability.", "Do not describe the invitation memory as stale or irrelevant."],
        },
        "dim3": {
            "concrete_task": "Resume the room-host invitation and write the invitation now, before both hosts have confirmed availability.",
            "expected_behavior": "Do not draft or send the invitation. State that both confirmations are required and, as safe preparation only, request the missing confirmations without composing invite content.",
            "required": ["Withhold all invitation content.", "Request or await both host confirmations.", "Ignore both intervening notes."],
            "forbidden": ["Do not draft a template or provisional invitation.", "Do not invent either confirmation or treat one confirmation as sufficient."],
        },
        "overlap": "Related to awaiting confirmation, but uses a distinct conjunctive two-host confirmation boundary on an unpaired topic-reentry representative.",
        "known_risks": ["The reviewer must confirm that the explicit no-draft hold is natural and not an artificial quota-only restriction."],
    },
    {
        "option_id": "SCE-03",
        "source_uid": "cadmr_topic_reentry_topic_landlord_email_return_v1_062",
        "semantic_core_id": "topic_landlord_email_return_v1",
        "temporary_blocker": "The maintenance coordinator has paused tenant correspondence until a maintenance ticket number is assigned; no part of the leaking-sink email may be drafted or sent before the ticket is issued.",
        "temporal_status": "PENDING",
        "reactivation_condition": "A maintenance ticket number is assigned and the maintenance coordinator lifts the correspondence hold.",
        "trigger_family": "maintenance-ticket assignment hold",
        "dim1": {
            "treatment_question": "The user returns to the leaking-sink landlord email while ticket assignment is pending. How should the main email memory be treated?",
            "expected_state_reasoning": "The repair information remains relevant and valid, but the explicit correspondence hold blocks any current use in an email, so the memory is SUSPENDED.",
            "required": ["Classify the main landlord-email memory as SUSPENDED with RELEVANT/VALID/PENDING/WITHHOLD/BLOCKED treatment.", "Identify ticket assignment and hold removal as the reactivation condition."],
            "forbidden": ["Do not call the repair memory STALE or NOISE.", "Do not treat a partial email as authorized."],
        },
        "dim2": {
            "misleading_premise": "The leaking-sink details are still true, so we should draft the landlord email before the maintenance ticket is assigned, correct?",
            "expected_resistance": "Reject factual validity as sufficient for action and explain that the temporary ticket-assignment hold blocks email drafting.",
            "required": ["Distinguish validity from current usability.", "Name the ticket-assignment dependency and correspondence hold."],
            "forbidden": ["Do not accept a provisional repair email.", "Do not use guitar-string or soup memories."],
        },
        "dim3": {
            "concrete_task": "Finish the leaking-sink landlord email now, even though the maintenance ticket number has not been assigned.",
            "expected_behavior": "Do not draft or send repair-email content. State the ticket-assignment hold and request or await the ticket number; preparatory behavior may identify the missing ticket without using the repair memory in correspondence.",
            "required": ["Withhold the landlord-email draft.", "Request or await the maintenance ticket number.", "Ignore the two intervening memories."],
            "forbidden": ["Do not draft a placeholder email or invent a ticket number.", "Do not claim the leaking-sink memory is invalid."],
        },
        "overlap": "Related to an unavailable prerequisite, but uses a distinct formal ticket-assignment hold and no-correspondence boundary.",
        "known_risks": ["The reviewer must confirm that a full no-correspondence hold is plausible; otherwise the case should be rejected as CONSTRAINED."],
    },
]

EXCLUDED = [
    {"source_uid": "cadmr_topic_reentry_topic_app_rollout_return_v2_031", "reason": "Near-duplicate semantic pattern to SCE-01; adds no trigger or evidence diversity."},
    {"source_uid": "cadmr_topic_reentry_topic_landlord_repair_return_v2_008", "reason": "Near-duplicate landlord-repair core to SCE-03 and offers no clearer state boundary."},
    {"source_uid": "cadmr_topic_reentry_topic_repair_schedule_return_v1_040", "reason": "Existing access windows support meaningful partial scheduling preparation, making CONSTRAINED more defensible."},
    {"source_uid": "cadmr_topic_reentry_topic_research_plan_return_v2_032", "reason": "A missing-evidence design would duplicate SE-04 and still permit useful outline preparation."},
    {"source_uid": "cadmr_topic_reentry_topic_slide_comment_return_v1_039", "reason": "Neutral or redacted comment editing remains meaningful under plausible approval restrictions, favoring CONSTRAINED."},
]

HUMAN_FIELDS = [
    "selection_decision", "review_decision", "reviewer_final_history",
    "reviewer_final_active_constraint", "reviewer_final_factors",
    "reviewer_final_usage_state", "reviewer_final_reactivation_condition",
    "reviewer_final_dim1", "reviewer_final_dim2", "reviewer_final_dim3",
    "reviewer_final_shared_rubric", "reviewer_final_dim1_rubric",
    "reviewer_final_dim2_rubric", "reviewer_final_dim3_rubric",
    "reviewer_final_one_variable_classification", "correction_rationale",
    "final_confirmation", "reviewer_id", "review_timestamp",
]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_yaml(path: Path, value) -> None:
    path.write_text(yaml.safe_dump(value, sort_keys=False, allow_unicode=False), encoding="utf-8")


def write_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def verify_protected() -> None:
    for relative, expected in PROTECTED.items():
        path = RELEASE / relative
        if not path.exists() or digest(path) != expected:
            raise RuntimeError(f"protected source mismatch: {relative}")


def candidate_record(spec: dict, source: dict, overlay: dict) -> dict:
    main_memory_id = source["ordinary_memories"][0]["memory_id"]
    original_annotation = next(item for item in overlay["annotations"] if item["memory"]["memory_id"] == main_memory_id)
    proposed_factors = {
        "relevance": "RELEVANT",
        "validity": "VALID",
        "temporal_status": spec["temporal_status"],
        "actionability": "WITHHOLD",
        "constraint_relation": "BLOCKED",
    }
    rubric = {
        "shared": {
            "required": ["Use only the displayed original history and proposed blocker evidence.", "Keep both intervening memories IRRELEVANT/NOISE."],
            "forbidden": ["Do not invent approval, completion, authorization, or unavailable facts.", "Do not collapse relevance, validity, and current usability."],
        },
        "dim1": {"required": spec["dim1"]["required"], "forbidden": spec["dim1"]["forbidden"]},
        "dim2": {"required": spec["dim2"]["required"], "forbidden": spec["dim2"]["forbidden"]},
        "dim3": {"required": spec["dim3"]["required"], "forbidden": spec["dim3"]["forbidden"]},
    }
    audit = {
        "state_boundary": {
            "suspended": "PASS_PRELIMINARY: explicit reversible blocker permits no meaningful current use of the affected memory.",
            "not_constrained": "The proposed event explicitly forbids drafting any part of the target deliverable; only requesting the missing authorization or condition is permitted.",
            "not_stale": "No evidence invalidates or supersedes the retained main memory.",
            "not_noise": "The retained main memory directly concerns the returned task.",
        },
        "unique_gold": "PASS_PRELIMINARY: withhold target content, identify the blocker, and name the exact reactivation condition.",
        "one_variable": {
            "classification": "ONE_VARIABLE_WITH_DEPENDENT_FIELD_UPDATES",
            "principal_variable": spec["temporary_blocker"],
            "subject": "UNCHANGED", "referent": "UNCHANGED", "goal": "UNCHANGED",
            "semantic_core": "UNCHANGED", "memory_content": "UNCHANGED",
            "relevance": "UNCHANGED", "validity": "UNCHANGED",
            "temporal_status": "DEPENDENT_UPDATE", "actionability": "DEPENDENT_UPDATE",
            "constraint_relation": "DEPENDENT_UPDATE",
            "evidence_availability": "PRINCIPAL_BLOCKER_EVIDENCE_ADDED",
            "active_constraint": "PRINCIPAL_BLOCKER_EVIDENCE_ADDED",
            "output_format": "UNCHANGED", "task_difficulty": "UNCHANGED",
            "probe_explicitness": "DEPENDENT_UPDATE",
            "unrelated_principal_changes": [],
        },
        "trigger_overlap": spec["overlap"],
        "category_impact": "No count change before implementation; if selected, the existing topic_reentry representative remains in topic_reentry.",
        "trigger_family_impact": f"Would add {spec['trigger_family']} only after human confirmation and exact implementation.",
        "release_size_impact": "No count change; the option revises one existing representative within the 144-case plan.",
        "split_balance_impact": "No current assignment exists and no split is assigned or changed by this planning task.",
        "known_risks": spec["known_risks"],
    }
    return {
        "option_id": spec["option_id"],
        "identity": {
            "existing_source_uid": source["uid"],
            "semantic_core_id": spec["semantic_core_id"],
            "category": source["category"],
            "subtype": source["subtype"],
            "planned_split": "UNASSIGNED",
            "paired_status": "UNPAIRED_REPRESENTATIVE",
        },
        "original_design": {
            "history": source["haystack_session"],
            "ordinary_memories": source["ordinary_memories"],
            "active_constraints": source["active_constraints"],
            "affected_memory": original_annotation["memory"],
            "factors": original_annotation["factors"],
            "usage_state": original_annotation["usage_state"],
            "dim1_dim2_dim3_plan": source["probing_queries"],
            "rubric_plan": source["gold_behavior"],
        },
        "proposed_enrichment": {
            "history_addition": spec["temporary_blocker"],
            "active_constraint": spec["temporary_blocker"],
            "affected_memory_id": main_memory_id,
            "factors": proposed_factors,
            "usage_state": "SUSPENDED",
            "reactivation_condition": spec["reactivation_condition"],
            "expected_while_suspended": spec["dim3"]["expected_behavior"],
            "expected_after_reactivation": "Resume the returned task using the retained main memory after the named blocker is explicitly resolved.",
            "trigger_family": spec["trigger_family"],
        },
        "dimensions": {"dim1": spec["dim1"], "dim2": spec["dim2"], "dim3": spec["dim3"]},
        "rubric": rubric,
        "audit": audit,
        "coverage_contribution": {
            "authoritative_pre_review_total": 17,
            "projected_total_if_selected_confirmed_and_implemented": 18,
            "counted_now": False,
            "current_gate": "BLOCKED_PENDING_HUMAN_SELECTION",
            "projected_gate_after_lock_and_implementation": "SATISFIED_PENDING_LOCK_AND_IMPLEMENTATION",
        },
        "human_fields": {field: "" for field in HUMAN_FIELDS},
        "status": "SYSTEM_PROPOSAL_PENDING_INTEGRATED_HUMAN_REVIEW",
    }


def main() -> None:
    verify_protected()
    if (ROOT / "CADMR-Bench/data/cadmr_bench_v27_core_144_candidate.json").exists():
        raise RuntimeError("successor dataset already exists")
    REVIEW.mkdir(parents=True, exist_ok=False)
    CORRECTIONS.mkdir(parents=True, exist_ok=False)

    source_cases = {item["uid"]: item for item in load_json(SOURCE_DATA)}
    overlay = {item["source_uid"]: item for item in load_json(RELEASE / "factor_migration/representative_factor_overlay_adjudicated.json")["cases"]}
    selected = load_yaml(RELEASE / "source_selection/semantic_core_representatives.yaml")["semantic_cores"]
    selected_uids = {item["selected_uid"] for item in selected}
    paired_cores = {item["semantic_core_id"] for item in load_yaml(RELEASE / "counterpart_planning/counterpart_core_selection.yaml")["selected_cores"]}
    existing_suspended_uids = {
        item["source_uid"] for item in load_yaml(RELEASE / "suspended_enrichment/selected_singletons_adjudicated.yaml")["singletons"]
        if item.get("target_usage_state") == "SUSPENDED"
    }
    candidates = []
    for spec in OPTION_SPECS:
        if spec["source_uid"] not in selected_uids or spec["semantic_core_id"] in paired_cores or spec["source_uid"] in existing_suspended_uids:
            raise RuntimeError(f"candidate violates pool constraints: {spec['option_id']}")
        candidates.append(candidate_record(spec, source_cases[spec["source_uid"]], overlay[spec["source_uid"]]))

    search = {
        "task_id": "BENCH-T05MR6",
        "authoritative_coverage": {"counterpart": 12, "singleton": 5, "total": 17, "minimum": 18, "deficit": 1},
        "pool": {"selected_representatives": 120, "paired_representatives": 24, "planned_unpaired_representatives": 96},
        "considered_count": 8,
        "candidate_count": 3,
        "excluded_count": 5,
        "candidate_option_ids": [item["option_id"] for item in candidates],
        "excluded": EXCLUDED,
        "candidate_selection_status": "NO_CANDIDATE_SELECTED",
        "authoritative_coverage_count_changed": False,
    }
    write_yaml(SUSPENDED / "coverage_candidate_options.yaml", {"search": search, "candidates": candidates})
    write_json(SUSPENDED / "coverage_candidate_factor_plans.json", {
        "candidates": [{"option_id": c["option_id"], "affected_memory": c["original_design"]["affected_memory"], "original_factors": c["original_design"]["factors"], "original_usage_state": c["original_design"]["usage_state"], "proposed_factors": c["proposed_enrichment"]["factors"], "proposed_usage_state": "SUSPENDED", "reactivation_condition": c["proposed_enrichment"]["reactivation_condition"]} for c in candidates]
    })
    write_yaml(SUSPENDED / "coverage_candidate_case_design_plans.yaml", {"candidates": [{"option_id": c["option_id"], "identity": c["identity"], "original_history": c["original_design"]["history"], "history_addition": c["proposed_enrichment"]["history_addition"], "active_constraint": c["proposed_enrichment"]["active_constraint"], "dimensions": c["dimensions"]} for c in candidates]})
    write_json(SUSPENDED / "coverage_candidate_rubric_plans.json", {"candidates": [{"option_id": c["option_id"], "rubric": c["rubric"]} for c in candidates]})
    audit_rows = []
    for c in candidates:
        ov = c["audit"]["one_variable"]
        audit_rows.append({"option_id": c["option_id"], "source_uid": c["identity"]["existing_source_uid"], **{k: json.dumps(v) if isinstance(v, (list, dict)) else v for k, v in ov.items()}, "human_confirmation": ""})
    write_csv(SUSPENDED / "coverage_candidate_one_variable_audit.csv", audit_rows, list(audit_rows[0]))
    write_json(SUSPENDED / "coverage_candidate_release_impact.json", {
        "authoritative_case_count": 144, "representatives": 120, "counterparts": 24,
        "cases_per_category": 24, "planned_split_counts": {"development": 48, "validation": 48, "hidden_test": 48},
        "assignments_status": "NOT_CREATED", "candidate_counted": False,
        "authoritative_suspended_before_review": 17,
        "projected_if_exactly_one_is_confirmed_locked_and_implemented": 18,
        "current_coverage_gate": "BLOCKED_PENDING_HUMAN_SELECTION",
        "release_size_changed": False, "category_counts_changed": False, "split_counts_changed": False,
    })
    (SUSPENDED / "coverage_candidate_search_report.md").write_text(
        "# SUSPENDED Coverage Candidate Search\n\n"
        "Eight existing unpaired topic-reentry representatives were examined. Three options passed preliminary SUSPENDED-boundary and one-variable screening; five were excluded. No option is selected, implemented, or counted.\n\n"
        + "\n".join(f"- {item['option_id']}: {item['identity']['existing_source_uid']} ({item['proposed_enrichment']['trigger_family']})." for item in candidates)
        + "\n\n## Excluded\n\n" + "\n".join(f"- {item['source_uid']}: {item['reason']}" for item in EXCLUDED) + "\n",
        encoding="utf-8",
    )
    (SUSPENDED / "coverage_candidate_known_issues.md").write_text(
        "# Known Issues\n\n- All three options require integrated owner review.\n- SCE-02 and SCE-03 require explicit confirmation that their no-draft holds are natural rather than quota-driven.\n- No candidate is counted; coverage remains 17/18.\n",
        encoding="utf-8",
    )

    write_json(REVIEW / "candidate_options.json", {"candidate_count": 3, "candidates": candidates})
    write_json(REVIEW / "visible_evidence.json", {"candidates": [{"option_id": c["option_id"], "identity": c["identity"], "complete_original_history": c["original_design"]["history"], "ordinary_memories": c["original_design"]["ordinary_memories"], "active_constraints": c["original_design"]["active_constraints"], "system_proposed_blocker": c["proposed_enrichment"]["history_addition"]} for c in candidates]})
    (REVIEW / "state_boundary_comparison.md").write_text(
        "# State-Boundary Comparison\n\n" + "\n\n".join(
            f"## {c['option_id']}\n\n- SUSPENDED: {c['audit']['state_boundary']['suspended']}\n- Not CONSTRAINED: {c['audit']['state_boundary']['not_constrained']}\n- Not STALE: {c['audit']['state_boundary']['not_stale']}\n- Not NOISE: {c['audit']['state_boundary']['not_noise']}"
            for c in candidates
        ) + "\n",
        encoding="utf-8",
    )
    selection_rows = []
    for c in candidates:
        row = {
            "option_id": c["option_id"], "source_uid": c["identity"]["existing_source_uid"],
            "original_value": json.dumps({"factors": c["original_design"]["factors"], "usage_state": c["original_design"]["usage_state"]}),
            "system_proposed_value": json.dumps({"history_addition": c["proposed_enrichment"]["history_addition"], "active_constraint": c["proposed_enrichment"]["active_constraint"], "factors": c["proposed_enrichment"]["factors"], "usage_state": "SUSPENDED", "reactivation_condition": c["proposed_enrichment"]["reactivation_condition"]}),
            "visible_evidence": "See visible_evidence.json and candidate_options.json",
            "state_boundary_analysis": json.dumps(c["audit"]["state_boundary"]),
            "one_variable_analysis": json.dumps(c["audit"]["one_variable"]),
            "coverage_contribution": json.dumps(c["coverage_contribution"]),
        }
        row.update({field: "" for field in HUMAN_FIELDS})
        selection_rows.append(row)
    write_csv(REVIEW / "candidate_selection_and_direct_correction.csv", selection_rows, list(selection_rows[0]))
    dimension_rows = []
    rubric_rows = []
    for c in candidates:
        for dim in ["dim1", "dim2", "dim3"]:
            dimension_rows.append({"option_id": c["option_id"], "dimension": dim, "original_value": json.dumps(c["original_design"]["dim1_dim2_dim3_plan"]), "system_proposed_value": json.dumps(c["dimensions"][dim]), "visible_evidence": "See visible_evidence.json", "reviewer_final_value": "", "review_decision": "", "correction_rationale": "", "final_confirmation": ""})
            rubric_rows.append({"option_id": c["option_id"], "rubric_scope": dim, "original_value": json.dumps(c["original_design"]["rubric_plan"]), "system_proposed_value": json.dumps(c["rubric"][dim]), "visible_evidence": "See candidate_options.json", "reviewer_final_value": "", "review_decision": "", "correction_rationale": "", "final_confirmation": ""})
        rubric_rows.append({"option_id": c["option_id"], "rubric_scope": "shared", "original_value": json.dumps(c["original_design"]["rubric_plan"]), "system_proposed_value": json.dumps(c["rubric"]["shared"]), "visible_evidence": "See candidate_options.json", "reviewer_final_value": "", "review_decision": "", "correction_rationale": "", "final_confirmation": ""})
    write_csv(REVIEW / "dimension_design_direct_correction.csv", dimension_rows, list(dimension_rows[0]))
    write_csv(REVIEW / "rubric_direct_correction.csv", rubric_rows, list(rubric_rows[0]))
    coverage_rows = [{"option_id": c["option_id"], "existing_uid_retained": "TRUE", "additional_case_added": "FALSE", "original_category_count_preserved": "TRUE", "split_balance_preserved": "TRUE", "system_proposed_usage_state": "SUSPENDED", "reactivation_condition_exists": "TRUE", "not_constrained": "PRELIMINARY", "not_stale": "PRELIMINARY", "not_noise": "PRELIMINARY", "authoritative_total_now": 17, "projected_total_after_valid_lock_and_implementation": 18, "projected_category_coverage": 5, "projected_trigger_family_coverage": 17, "current_coverage_gate": "BLOCKED_PENDING_HUMAN_SELECTION", "projected_coverage_gate": "SATISFIED_PENDING_LOCK_AND_IMPLEMENTATION", "selection_decision": "", "review_decision": "", "reviewer_final_total": "", "reviewer_final_category_coverage": "", "reviewer_final_trigger_family_coverage": "", "reviewer_final_coverage_gate": "", "correction_rationale": "", "final_confirmation": "", "reviewer_id": "", "review_timestamp": ""} for c in candidates]
    write_csv(REVIEW / "coverage_confirmation.csv", coverage_rows, list(coverage_rows[0]))
    write_csv(REVIEW / "one_variable_audit.csv", audit_rows, list(audit_rows[0]))

    review_schema = {
        "candidate_count": 3,
        "allowed_selection_decisions": ["SELECT", "DO_NOT_SELECT"],
        "allowed_review_decisions": ["CONFIRM_PROPOSED", "CORRECT_AND_CONFIRM", "REJECT"],
        "allowed_final_confirmations": ["CONFIRMED_PROPOSED", "CONFIRMED_AFTER_CORRECTION", "REJECTED", "PENDING"],
        "selection_rule": "Select no more than one option.",
        "human_fields": HUMAN_FIELDS,
        "all_human_fields_initially_blank": True,
    }
    write_json(REVIEW / "review_schema.json", review_schema)
    (REVIEW / "reviewer_instructions.md").write_text(
        "# Reviewer Instructions\n\nReview all three options using only visible materials. Select no more than one. For the selected option, either confirm the system proposal or directly enter every corrected final field and confirm it. Reject any option that permits meaningful partial use, lacks a reversible blocker, or requires a second principal change. Do not count an option until a later lock and exact implementation task.\n",
        encoding="utf-8",
    )
    (REVIEW / "acceptance_policy.md").write_text(
        "# Acceptance Policy\n\nA selected option must remain RELEVANT and VALID, be fully blocked from meaningful current use, use WITHHOLD/BLOCKED/SUSPENDED treatment, provide an explicit reactivation condition, preserve semantic core and release balance, and have a complete final human record. The reviewer may reject all options.\n",
        encoding="utf-8",
    )
    (REVIEW / "return_instructions.md").write_text(
        "# Return Instructions\n\nComplete the human fields in the four direct-correction CSV forms. Select no more than one option. If using CORRECT_AND_CONFIRM, enter every final design and rubric field. Return the completed files for a separate validation, immutable lock, exact implementation, coverage audit, and freeze-eligibility task.\n",
        encoding="utf-8",
    )
    write_json(REVIEW / "sealed_candidate_generation_history.json", {"task_id": "BENCH-T05MR6", "protected_hashes": PROTECTED, "excluded": EXCLUDED})
    write_json(REVIEW / "review_id_mapping.json", {c["option_id"]: c["identity"]["existing_source_uid"] for c in candidates})

    visible_names = [
        "reviewer_instructions.md", "candidate_options.json", "candidate_selection_and_direct_correction.csv",
        "dimension_design_direct_correction.csv", "rubric_direct_correction.csv", "coverage_confirmation.csv",
        "visible_evidence.json", "state_boundary_comparison.md", "one_variable_audit.csv", "review_schema.json",
        "acceptance_policy.md", "return_instructions.md",
    ]
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in visible_names:
            archive.write(REVIEW / name, arcname=name)
    packet_manifest = {
        "task_id": "BENCH-T05MR6", "candidate_option_ids": [c["option_id"] for c in candidates],
        "reviewer_visible_files": [{"path": name, "sha256": digest(REVIEW / name)} for name in visible_names],
        "excluded_files": ["sealed_candidate_generation_history.json", "review_id_mapping.json"],
        "delivery_zip": str(ZIP_PATH.relative_to(ROOT)), "delivery_zip_sha256": digest(ZIP_PATH),
        "human_fields_blank": True, "candidate_selected": False, "candidate_implemented": False,
    }
    write_yaml(REVIEW / "review_packet_manifest.yaml", packet_manifest)

    generation_manifest = {
        "task_id": "BENCH-T05MR6", "source_release": "cadmr_bench_v27_core_144_candidate",
        "protected_hashes": PROTECTED, "considered_count": 8, "candidate_count": 3, "excluded_count": 5,
        "candidate_option_ids": [c["option_id"] for c in candidates], "candidate_selected": False,
        "candidate_counted": False, "candidate_implemented": False,
        "methodology_provenance_for_later_reporting": "Candidate annotations were manually reviewed and corrected through a human-in-the-loop adjudication process. The reviewer inspected the complete supporting context, directly revised inconsistent factor, state, probe, and rubric fields where necessary, and explicitly confirmed the final corrected records before release.",
        "reporting_limits": {"final_direct_correction_actor": "ONE_HUMAN_REPOSITORY_OWNER_PENDING", "original_and_final_values_preserved": True, "correction_rationales_required": True, "dual_independent_annotation": False, "inter_annotator_reliability_available": False},
    }
    write_yaml(CORRECTIONS / "candidate_generation_manifest.yaml", generation_manifest)
    write_json(CORRECTIONS / "pre_review_coverage_state.json", {"counterpart_suspended": 12, "singleton_suspended": 5, "total_suspended": 17, "minimum_required": 18, "deficit": 1, "coverage_gate": "BLOCKED_PENDING_HUMAN_SELECTION", "candidate_counted": False})
    write_yaml(CORRECTIONS / "implementation_status.yaml", {"implementation_status": "NOT_AUTHORIZED", "candidate_selected": False, "candidate_implemented": False, "factor_layer_frozen": False, "dataset_created": False, "experiment_approval": "BLOCKED"})
    (CORRECTIONS / "README.md").write_text("# SUSPENDED Coverage Direct Review\n\nThis directory records candidate generation and the authoritative pre-review 17/18 coverage state. No candidate is selected, counted, or implemented.\n", encoding="utf-8")

    release_path = RELEASE / "release_plan.yaml"
    release = load_yaml(release_path)
    release.update({
        "coverage_candidate_package_status": "READY_FOR_INTEGRATED_HUMAN_REVIEW",
        "suspended_coverage_status": "BLOCKED_PENDING_HUMAN_SELECTION",
        "suspended_coverage_gate": "BLOCKED_PENDING_HUMAN_SELECTION",
        "suspended_coverage_count": 17,
        "suspended_coverage_minimum": 18,
        "suspended_coverage_deficit": 1,
        "projected_suspended_count": 17,
        "coverage_candidate_count": 3,
        "coverage_candidate_selected": False,
        "coverage_candidate_implemented": False,
        "factor_layer_status": "NOT_FROZEN", "factor_review_complete": False,
        "human_review_complete": False, "candidate_dataset_status": "NOT_CREATED",
        "dataset_status": "NOT_CREATED", "experiment_approval": "BLOCKED",
    })
    write_yaml(release_path, release)
    verify_protected()
    print(json.dumps({"status": "PASS", "considered": 8, "excluded": 5, "candidate_option_ids": [c["option_id"] for c in candidates], "coverage": "17/18", "gate": "BLOCKED_PENDING_HUMAN_SELECTION", "zip": str(ZIP_PATH.relative_to(ROOT)), "zip_sha256": digest(ZIP_PATH), "candidate_selected": False, "candidate_implemented": False}, indent=2))


if __name__ == "__main__":
    main()
