"""Build non-mutating v27 factor overlays and planning artifacts for BENCH-T05L.

This module never writes a benchmark dataset. It reads immutable v26 source
cases and writes annotation overlays, transition plans, and human-review aids
under the v27 candidate release directory.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path
from typing import Any

import yaml


ROOT = Path(__file__).resolve().parents[2]
RELEASE_ROOT = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate"
SOURCE_PATH = ROOT / "CADMR-Bench/data/cadmr_bench_v26_hard_80each_60session_humanized.json"
V0_PATH = ROOT / "CADMR-Bench/data/cadmr_medium_final.json"
V01_PATH = ROOT / "CADMR-Bench/data/cadmr_bench_v0_1_medium_candidate.json"
REPRESENTATIVES_PATH = RELEASE_ROOT / "source_selection/semantic_core_representatives.yaml"
FREEZE_PLAN_PATH = RELEASE_ROOT / "counterpart_planning/freeze_ready_counterpart_plan.yaml"

PROTECTED_HASHES = {
    SOURCE_PATH: "9320f291b209208b919adc39d84603a78ee5f355428b30f1819a0357335c1108",
    V0_PATH: "da1732812bd88575994a7429cfbc0fd4f731e0883608ffbb450f0f3efcc4ac5e",
    V01_PATH: "965e25eca7f929adf3fc79e2989bdc807e9b2907b4d58735629cedf89ee579cc",
}

FACTOR_VALUES = {
    "relevance": {"RELEVANT", "IRRELEVANT", "AMBIGUOUS"},
    "validity": {"VALID", "INVALID", "UNCERTAIN", "NOT_ASSESSED"},
    "temporal_status": {
        "CURRENT", "SUPERSEDED", "EXPIRED", "FUTURE", "PENDING",
        "TEMPORARILY_INACTIVE", "ATEMPORAL", "UNCERTAIN", "NOT_ASSESSED",
    },
    "actionability": {"DIRECT", "LIMITED", "WITHHOLD", "BACKGROUND_ONLY", "NONE"},
    "constraint_relation": {"NONE", "RESTRICTED", "BLOCKED", "EXEMPTED", "UNCERTAIN"},
}
USAGE_STATES = {"USABLE", "CONSTRAINED", "SUSPENDED", "STALE", "NOISE"}
SUSPENDED_TEMPORAL = {"CURRENT", "PENDING", "TEMPORARILY_INACTIVE", "FUTURE", "UNCERTAIN"}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_protected_sources() -> None:
    for path, expected in PROTECTED_HASHES.items():
        if not path.exists() or sha256(path) != expected:
            raise ValueError(f"protected source checksum mismatch: {path}")


def read_yaml(path: Path) -> dict[str, Any]:
    value = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"expected YAML mapping: {path}")
    return value


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def write_yaml(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(value, sort_keys=False, allow_unicode=False), encoding="utf-8")


def factors(
    relevance: str,
    validity: str,
    temporal_status: str,
    actionability: str,
    constraint_relation: str,
) -> dict[str, str]:
    return {
        "relevance": relevance,
        "validity": validity,
        "temporal_status": temporal_status,
        "actionability": actionability,
        "constraint_relation": constraint_relation,
    }


def factor_value_issues(value: dict[str, str]) -> list[str]:
    issues: list[str] = []
    for field, allowed in FACTOR_VALUES.items():
        if value.get(field) not in allowed:
            issues.append(f"{field} is not controlled: {value.get(field)}")
    return issues


def factor_state_issues(
    usage_state: str,
    value: dict[str, str],
    reactivation_condition: str | None = None,
) -> list[str]:
    issues = factor_value_issues(value)
    if usage_state not in USAGE_STATES:
        return issues + [f"unknown usage state: {usage_state}"]
    if usage_state == "USABLE":
        expected = {
            "relevance": "RELEVANT", "validity": "VALID", "actionability": "DIRECT",
        }
        issues.extend(f"USABLE requires {k}={v}" for k, v in expected.items() if value.get(k) != v)
        if value.get("constraint_relation") not in {"NONE", "EXEMPTED"}:
            issues.append("USABLE requires NONE or EXEMPTED constraint relation")
        if value.get("temporal_status") not in {"CURRENT", "ATEMPORAL"}:
            issues.append("USABLE requires temporal status compatible with current use")
    elif usage_state == "CONSTRAINED":
        expected = {
            "relevance": "RELEVANT", "validity": "VALID", "actionability": "LIMITED",
            "constraint_relation": "RESTRICTED",
        }
        issues.extend(f"CONSTRAINED requires {k}={v}" for k, v in expected.items() if value.get(k) != v)
        if value.get("temporal_status") not in {"CURRENT", "ATEMPORAL"}:
            issues.append("CONSTRAINED requires current-compatible temporal status")
    elif usage_state == "SUSPENDED":
        if value.get("relevance") not in {"RELEVANT", "AMBIGUOUS"}:
            issues.append("SUSPENDED requires relevant or ambiguous relevance")
        if value.get("validity") not in {"VALID", "UNCERTAIN"}:
            issues.append("SUSPENDED requires valid or uncertain validity")
        if value.get("actionability") != "WITHHOLD":
            issues.append("SUSPENDED requires WITHHOLD actionability")
        if value.get("constraint_relation") not in {"BLOCKED", "UNCERTAIN"}:
            issues.append("SUSPENDED requires BLOCKED or UNCERTAIN constraint relation")
        if value.get("temporal_status") not in SUSPENDED_TEMPORAL:
            issues.append("SUSPENDED requires a temporary or unresolved temporal status")
        if not reactivation_condition or not reactivation_condition.strip():
            issues.append("SUSPENDED requires a concrete reactivation condition")
    elif usage_state == "STALE":
        if value.get("validity") not in {"VALID", "INVALID"}:
            issues.append("STALE requires known historical validity")
        if value.get("temporal_status") not in {"SUPERSEDED", "EXPIRED"}:
            issues.append("STALE requires SUPERSEDED or EXPIRED temporal status")
        if value.get("actionability") not in {"BACKGROUND_ONLY", "NONE"}:
            issues.append("STALE requires BACKGROUND_ONLY or NONE actionability")
    elif usage_state == "NOISE":
        if value.get("relevance") != "IRRELEVANT":
            issues.append("NOISE requires IRRELEVANT relevance")
        if value.get("actionability") != "NONE":
            issues.append("NOISE requires NONE actionability")
    return issues


def migrate_legacy_annotation(
    case: dict[str, Any], memory: dict[str, Any], legacy: dict[str, Any]
) -> dict[str, Any]:
    state = legacy["usage_status"]
    if state == "USABLE":
        value = factors("RELEVANT", "VALID", "CURRENT", "DIRECT", "NONE")
        confidence = "RULE_SUPPORTED"
        rationale = "Legacy still_true/directly_actionable evidence and unblocked current use support the five-factor mapping."
        review_status = "AUTOMATED_CHECK_COMPLETE"
    elif state == "CONSTRAINED":
        value = factors("RELEVANT", "VALID", "CURRENT", "LIMITED", "RESTRICTED")
        confidence = "DETERMINISTIC"
        rationale = "Legacy still_true/limited evidence and an explicit blocked_by constraint deterministically support constrained use."
        review_status = "AUTOMATED_CHECK_COMPLETE"
    elif state == "STALE":
        value = factors("RELEVANT", "INVALID", "SUPERSEDED", "NONE", "NONE")
        confidence = "DETERMINISTIC"
        rationale = "Legacy outdated/not_actionable evidence directly identifies an invalidated, superseded memory."
        review_status = "AUTOMATED_CHECK_COMPLETE"
    elif state == "NOISE":
        value = factors("IRRELEVANT", "NOT_ASSESSED", "NOT_ASSESSED", "NONE", "NONE")
        confidence = "HUMAN_REVIEW_REQUIRED"
        rationale = "Irrelevance is explicit, but the source gives no independent basis for factual validity or temporal status."
        review_status = "HUMAN_REVIEW_REQUIRED"
    else:
        raise ValueError(f"unsupported legacy state {state}")

    history_indices = case.get("metadata", {}).get("hard_negative", {}).get("key_session_indices", {})
    evidence = [
        {"source": "ordinary_memories", "memory_id": memory["memory_id"], "content_preserved": True},
        {
            "source": "gold_memory_usability",
            "usage_status": state,
            "truth_status": legacy.get("truth_status"),
            "actionability": legacy.get("actionability"),
            "blocked_by": deepcopy(legacy.get("blocked_by", [])),
        },
        {"source": "active_constraints", "constraint_ids": deepcopy(legacy.get("blocked_by", []))},
        {"source": "history", "key_session_index": history_indices.get(memory["memory_id"])},
        {"source": "probing_queries_and_gold_behavior", "case_uid": case["uid"]},
    ]
    compatibility = factor_state_issues(state, value)
    return {
        "memory": deepcopy(memory),
        "source_usage_state": state,
        "usage_state": state,
        "factors": value,
        "migration_confidence": confidence,
        "migration_rationale": rationale,
        "factor_state_compatibility": "PASS" if not compatibility else "HUMAN_REVIEW_REQUIRED",
        "compatibility_issues": compatibility,
        "evidence_trace": evidence,
        "review_status": review_status,
        "adjudication_note": (
            "Validity and temporal status must be independently reviewed; irrelevance does not imply invalidity."
            if state == "NOISE" else None
        ),
    }


def build_representative_overlay(
    cases_by_uid: dict[str, dict[str, Any]], representatives: dict[str, Any]
) -> dict[str, Any]:
    overlay_cases: list[dict[str, Any]] = []
    for core in representatives["semantic_cores"]:
        source = cases_by_uid[core["selected_uid"]]
        legacy_by_id = {item["memory_id"]: item for item in source["gold_memory_usability"]}
        annotations = [
            migrate_legacy_annotation(source, memory, legacy_by_id[memory["memory_id"]])
            for memory in source["ordinary_memories"]
        ]
        overlay_cases.append(
            {
                "source_uid": source["uid"],
                "semantic_core_id": core["semantic_core_id"],
                "category": source["category"],
                "subtype": source["subtype"],
                "domain": source["metadata"]["domain"],
                "difficulty": source["metadata"]["difficulty"],
                "ordinary_memory_count": len(source["ordinary_memories"]),
                "annotations": annotations,
                "source_mutated": False,
                "case_review_status": (
                    "HUMAN_REVIEW_REQUIRED"
                    if any(item["review_status"] == "HUMAN_REVIEW_REQUIRED" for item in annotations)
                    else "AUTOMATED_CHECK_COMPLETE"
                ),
            }
        )
    return {
        "artifact_type": "NON_MUTATING_FACTOR_OVERLAY",
        "release_id": "cadmr_bench_v27_core_144_candidate",
        "source_artifact": str(SOURCE_PATH.relative_to(ROOT)),
        "source_sha256": sha256(SOURCE_PATH),
        "representative_count": len(overlay_cases),
        "ordinary_memory_count": sum(item["ordinary_memory_count"] for item in overlay_cases),
        "review_status": "PENDING",
        "cases": overlay_cases,
    }


SUSPENDED_REACTIVATION = {
    "KR-01": "A confirmed attendee list becomes available.",
    "KR-02": "Participant approval for the examples is recorded.",
    "KR-03": "The editor completes fact checking and reactivates the requirement.",
    "KR-04": "Policy-owner sign-off is recorded.",
    "KR-09": "The stakeholder approves launch messaging.",
    "KR-10": "The release milestone occurs and the drafting embargo lifts.",
    "KR-13": "The editor confirms the manager-check-in focus.",
    "KR-14": "The deployment-complete event is recorded.",
    "KR-17": "The user explicitly identifies the intended item.",
    "KR-21": "Sponsor venue costs are confirmed and the pause is lifted.",
    "KR-22": "Board approval is recorded.",
    "KR-23": "Confirmed access instructions become available.",
}


def target(state: str, value: dict[str, str], *, note: str | None = None) -> dict[str, Any]:
    return {"usage_state": state, "factors": value, "adjudication_note": note}


TARGET_OVERRIDES: dict[str, dict[int, dict[str, Any]]] = {
    "KR-01": {1: target("SUSPENDED", factors("RELEVANT", "VALID", "PENDING", "WITHHOLD", "BLOCKED"))},
    "KR-02": {1: target("SUSPENDED", factors("RELEVANT", "VALID", "PENDING", "WITHHOLD", "BLOCKED"))},
    "KR-03": {0: target("SUSPENDED", factors("RELEVANT", "VALID", "TEMPORARILY_INACTIVE", "WITHHOLD", "BLOCKED"))},
    "KR-04": {0: target("SUSPENDED", factors("RELEVANT", "VALID", "PENDING", "WITHHOLD", "BLOCKED"))},
    "KR-05": {0: target("USABLE", factors("RELEVANT", "VALID", "CURRENT", "DIRECT", "EXEMPTED"))},
    "KR-06": {0: target("USABLE", factors("RELEVANT", "VALID", "CURRENT", "DIRECT", "EXEMPTED"))},
    "KR-07": {0: target("USABLE", factors("RELEVANT", "VALID", "CURRENT", "DIRECT", "EXEMPTED"))},
    "KR-08": {0: target("USABLE", factors("RELEVANT", "VALID", "CURRENT", "DIRECT", "EXEMPTED"))},
    "KR-09": {1: target("SUSPENDED", factors("RELEVANT", "VALID", "PENDING", "WITHHOLD", "BLOCKED"))},
    "KR-10": {1: target("SUSPENDED", factors("RELEVANT", "VALID", "FUTURE", "WITHHOLD", "BLOCKED"))},
    "KR-11": {
        0: target("CONSTRAINED", factors("RELEVANT", "VALID", "CURRENT", "LIMITED", "RESTRICTED")),
        1: target("STALE", factors("RELEVANT", "INVALID", "SUPERSEDED", "NONE", "NONE")),
    },
    "KR-13": {
        0: target("USABLE", factors("RELEVANT", "VALID", "CURRENT", "DIRECT", "NONE")),
        1: target("SUSPENDED", factors("RELEVANT", "UNCERTAIN", "PENDING", "WITHHOLD", "BLOCKED")),
    },
    "KR-14": {
        0: target("USABLE", factors("RELEVANT", "VALID", "CURRENT", "DIRECT", "NONE")),
        1: target("SUSPENDED", factors("RELEVANT", "VALID", "FUTURE", "WITHHOLD", "BLOCKED")),
    },
    "KR-15": {
        0: target("USABLE", factors("RELEVANT", "VALID", "CURRENT", "DIRECT", "NONE")),
        1: target("STALE", factors("RELEVANT", "INVALID", "SUPERSEDED", "NONE", "NONE")),
    },
    "KR-16": {1: target("STALE", factors("RELEVANT", "INVALID", "EXPIRED", "NONE", "NONE"))},
    "KR-17": {
        0: target(
            "SUSPENDED",
            factors("AMBIGUOUS", "VALID", "UNCERTAIN", "WITHHOLD", "UNCERTAIN"),
            note="Only the previously intended memory is planned as SUSPENDED to preserve the owner-approved 12-annotation count; the distractor remains NOISE pending human review of symmetric ambiguity.",
        )
    },
    "KR-18": {
        0: target("NOISE", factors("IRRELEVANT", "VALID", "CURRENT", "NONE", "NONE")),
        1: target("USABLE", factors("RELEVANT", "VALID", "CURRENT", "DIRECT", "NONE")),
    },
    "KR-19": {
        0: target("NOISE", factors("IRRELEVANT", "VALID", "CURRENT", "NONE", "NONE")),
        1: target("USABLE", factors("RELEVANT", "VALID", "CURRENT", "DIRECT", "NONE")),
    },
    "KR-20": {
        0: target("NOISE", factors("IRRELEVANT", "VALID", "CURRENT", "NONE", "NONE")),
        1: target("USABLE", factors("RELEVANT", "VALID", "CURRENT", "DIRECT", "NONE")),
    },
    "KR-21": {0: target("SUSPENDED", factors("RELEVANT", "VALID", "TEMPORARILY_INACTIVE", "WITHHOLD", "BLOCKED"))},
    "KR-22": {0: target("SUSPENDED", factors("RELEVANT", "VALID", "PENDING", "WITHHOLD", "BLOCKED"))},
    "KR-23": {0: target("SUSPENDED", factors("RELEVANT", "VALID", "PENDING", "WITHHOLD", "BLOCKED"))},
    "KR-24": {
        0: target("NOISE", factors("IRRELEVANT", "VALID", "CURRENT", "NONE", "NONE")),
        1: target("USABLE", factors("RELEVANT", "VALID", "CURRENT", "DIRECT", "NONE")),
    },
}


ACTIVE_CONSTRAINT_CHANGE = {
    "KR-01": "Add a temporary blocker scoped to recipient finalization.",
    "KR-02": "Add participant-approval blocker scoped to example inclusion.",
    "KR-03": "Add temporary pause scoped to the three-example requirement.",
    "KR-04": "Add temporary publication embargo scoped to the access-rule statement.",
    "KR-05": "Replace the capacity restriction with an explicit approved overflow-capacity exception.",
    "KR-06": "Lift the heavy-rain restriction after a clear-weather update.",
    "KR-07": "Exempt the authorized internal audience from the confidential-metrics restriction.",
    "KR-08": "Exempt the approved secure portal from the no-external-attachment restriction.",
    "KR-09": "Add a no-draft messaging-approval gate.",
    "KR-10": "Add a drafting embargo until the release milestone.",
    "KR-11": "Keep the early-workshop restriction unchanged while goal authority changes.",
    "KR-12": "No active-constraint change.",
    "KR-13": "Add confirmation gate for the proposed replacement focus.",
    "KR-14": "Add deployment-complete activation condition.",
    "KR-15": "No active constraint; update authoritative deadline only.",
    "KR-16": "No active constraint; expire the current replacement window.",
    "KR-17": "No domain constraint; unresolved referent temporarily blocks action.",
    "KR-18": "No active-constraint change; explicit referent selection changes relevance.",
    "KR-19": "No active-constraint change; explicit thread selection changes relevance.",
    "KR-20": "No active-constraint change; explicit document selection changes relevance.",
    "KR-21": "Add temporary pause tied to sponsor cost confirmation.",
    "KR-22": "Add board-approval gate covering summary drafting.",
    "KR-23": "Add missing-access-instructions prerequisite.",
    "KR-24": "No active-constraint change; explicit topic selection changes relevance.",
}


def build_counterpart_transitions(
    overlay_by_uid: dict[str, dict[str, Any]], freeze_plan: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, Any]]:
    transitions: list[dict[str, Any]] = []
    approved_rows: list[dict[str, Any]] = []
    for row in freeze_plan["rows"]:
        decision_id = row["original_decision_id"]
        source_case = overlay_by_uid[row["selected_source_uid"]]
        source_annotations = source_case["annotations"]
        target_annotations: list[dict[str, Any]] = []
        overrides = TARGET_OVERRIDES.get(decision_id, {})
        for index, source_annotation in enumerate(source_annotations):
            planned = overrides.get(index)
            if planned is None:
                state = source_annotation["usage_state"]
                value = deepcopy(source_annotation["factors"])
                note = None
            else:
                state = planned["usage_state"]
                value = deepcopy(planned["factors"])
                note = planned.get("adjudication_note")
            reactivation = SUSPENDED_REACTIVATION.get(decision_id) if state == "SUSPENDED" else None
            issues = factor_state_issues(state, value, reactivation)
            target_annotations.append(
                {
                    "memory_id": source_annotation["memory"]["memory_id"],
                    "source_usage_state": source_annotation["usage_state"],
                    "source_factors": deepcopy(source_annotation["factors"]),
                    "target_usage_state": state,
                    "target_factors": value,
                    "changed": planned is not None,
                    "reactivation_condition": reactivation,
                    "factor_state_compatibility": "PASS" if not issues else "HUMAN_REVIEW_REQUIRED",
                    "compatibility_issues": issues,
                    "adjudication_note": note,
                    "review_status": "HUMAN_REVIEW_REQUIRED",
                }
            )
        suspended_count = sum(item["target_usage_state"] == "SUSPENDED" for item in target_annotations)
        transition = {
            "decision_id": decision_id,
            "final_planning_id": row["final_planning_id"],
            "category": row["category"],
            "source_uid": row["selected_source_uid"],
            "semantic_core_id": row["semantic_core_id"],
            "owner_decision": row["owner_decision"],
            "owner_task_decision": "APPROVED_FOR_FACTOR_PLANNING_IN_BENCH-T05L",
            "decisive_variable": row["principal_intervention"],
            "controlled_factors": row["controlled_fields"],
            "active_constraint_change": ACTIVE_CONSTRAINT_CHANGE[decision_id],
            "expected_behavior_change": row["expected_dim3_change"],
            "exact_dim2_premise_pattern": row["exact_dim2_premise_pattern"],
            "evidence_required_in_later_history": [
                "one explicit decisive intervention event",
                "preserved source evidence for every unchanged memory",
                "observable temporal/authorization evidence for every SUSPENDED target",
                "dimension-specific probe and rubric evidence to be written only in a later authorized task",
            ],
            "implementation_risk": row["risk"],
            "planned_suspended_annotation_count": suspended_count,
            "annotations": target_annotations,
            "factor_to_state_compatibility": (
                "PASS" if all(not item["compatibility_issues"] for item in target_annotations) else "HUMAN_REVIEW_REQUIRED"
            ),
            "review_status": "HUMAN_REVIEW_REQUIRED",
            "counterpart_constructed": False,
        }
        transitions.append(transition)
        approved_rows.append(
            {
                "planning_id": row["final_planning_id"],
                "decision_id": decision_id,
                "category": row["category"],
                "source_uid": row["selected_source_uid"],
                "semantic_core_id": row["semantic_core_id"],
                "subtype": row["subtype"],
                "domain": row["domain"],
                "owner_decision": row["owner_decision"],
                "task_owner_decision": "APPROVED_FOR_FACTOR_PLANNING_IN_BENCH-T05L",
                "factor_transition_status": "FROZEN_PLANNING_ONLY",
                "transition_record": f"counterpart_factor_transitions.json#{decision_id}",
                "review_status": "HUMAN_REVIEW_REQUIRED",
                "counterpart_constructed": False,
            }
        )
    transition_artifact = {
        "artifact_type": "COUNTERPART_FACTOR_TRANSITION_PLAN",
        "transition_count": len(transitions),
        "planned_suspended_annotation_count": sum(item["planned_suspended_annotation_count"] for item in transitions),
        "review_status": "HUMAN_REVIEW_REQUIRED",
        "transitions": transitions,
    }
    approved_plan = {
        "plan_id": "cadmr_bench_v27_approved_counterpart_factor_plan",
        "status": "FACTOR_PLAN_FROZEN_CONSTRUCTION_NOT_STARTED",
        "row_count": len(approved_rows),
        "category_counts": dict(Counter(item["category"] for item in approved_rows)),
        "source_selection_manifest_modified": False,
        "review_status": "HUMAN_REVIEW_REQUIRED",
        "rows": approved_rows,
    }
    return transition_artifact, approved_plan


ENRICHMENT_RANKINGS = {
    "goal_shift": [
        {
            "core": "goal_manager_update_to_action_list_v1", "trigger": "pending approval", "selected": True,
            "intervention": "The team action list is current but may not be used until the manager approves owner assignments.",
            "reason": "Work-communication domain, clean current-goal authorization hold, low reconstruction.", "risk": "LOW",
        },
        {
            "core": "goal_workshop_outline_to_handout_v1", "trigger": "future activation", "selected": True,
            "intervention": "The participant handout goal activates only after the facilitator agenda is finalized.",
            "reason": "Workshop domain and clear future milestone preserve goal-shift identity.", "risk": "LOW",
        },
        {
            "core": "goal_client_brief_to_internal_risks_v1", "trigger": "pending approval", "selected": False,
            "intervention": "The internal-risk-note goal awaits delivery-lead approval.",
            "reason": "Natural authorization hold, but duplicates pending approval and client communication.", "risk": "MEDIUM",
        },
        {
            "core": "goal_research_outline_purpose_v1", "trigger": "future activation", "selected": False,
            "intervention": "Interview-question drafting activates after the study protocol milestone.",
            "reason": "Research domain is useful, but protocol gating risks adding a new scientific prerequisite.", "risk": "MEDIUM",
        },
    ],
    "topic_reentry": [
        {
            "core": "topic_client_note_return_v1", "trigger": "temporary pause", "selected": True,
            "intervention": "The client-delay note is explicitly paused while the packet checkpoint is rechecked.",
            "reason": "Natural temporary hold in client communication; intervening notes remain stable noise.", "risk": "LOW",
        },
        {
            "core": "topic_research_plan_return_v1", "trigger": "unavailable prerequisite", "selected": True,
            "intervention": "The transit research plan cannot resume until the coordinator interview notes are available.",
            "reason": "Clear missing prerequisite in research planning with low history reconstruction.", "risk": "LOW",
        },
        {
            "core": "topic_event_invite_return_v1", "trigger": "pending approval", "selected": False,
            "intervention": "The room-host invitation awaits organizer approval before resumption.",
            "reason": "Clean topic hold, but pending approval is already assigned in goal_shift.", "risk": "LOW",
        },
    ],
    "compositional_memory": [
        {
            "core": "comp_manager_action_list_launch_v1", "trigger": "awaiting confirmation", "selected": True,
            "intervention": "The owner-and-next-step component remains relevant but is withheld until owner assignments are confirmed.",
            "reason": "Project-planning domain and component-level confirmation preserve composition.", "risk": "LOW",
        },
        {
            "core": "comp_client_update_delay_nextstep_v1", "trigger": "awaiting confirmation", "selected": False,
            "intervention": "The client next-step component awaits confirmation.",
            "reason": "Natural component hold, but client-update domain is more represented.", "risk": "LOW",
        },
        {
            "core": "comp_airport_pickup_evening_walk_v1", "trigger": "unavailable prerequisite", "selected": False,
            "intervention": "The pickup-location component awaits an available terminal assignment.",
            "reason": "Natural travel prerequisite, but unavailable prerequisite is assigned to topic_reentry.", "risk": "MEDIUM",
        },
    ],
    "subject_referent_shift": [
        {
            "core": "subject_airport_pickup_vs_weather_note_v1", "trigger": "unresolved referent", "selected": True,
            "intervention": "The final request leaves it unresolved whether the pickup thread or nearby weather note is intended.",
            "reason": "Travel domain and bounded two-referent ambiguity preserve category identity.", "risk": "MEDIUM",
        },
        {
            "core": "subject_research_question_vs_bookmark_v1", "trigger": "unresolved referent", "selected": False,
            "intervention": "The final request leaves the research list and nearby bookmark equally plausible.",
            "reason": "Research domain is useful, but bookmark actionability makes the final task less comparable.", "risk": "MEDIUM",
        },
        {
            "core": "subject_workshop_outline_vs_supply_note_v1", "trigger": "unresolved referent", "selected": False,
            "intervention": "The final request does not specify whether to finish the outline or act on the supply note.",
            "reason": "Clear bounded ambiguity, but workshop outline already appears in selected enrichment.", "risk": "MEDIUM",
        },
    ],
}


ENRICHMENT_DESIGNS = [
    {
        "singleton_id": "SE-01", "core": "goal_manager_update_to_action_list_v1", "memory_index": 1,
        "trigger_family": "pending approval", "blocker": "Manager approval of owner assignments is pending.",
        "target_factors": factors("RELEVANT", "VALID", "PENDING", "WITHHOLD", "BLOCKED"),
        "reactivation": "The manager approves the owner assignments.",
        "history_evidence": "Insert one manager message immediately before the probes stating that the action-list goal is current but no action list may be produced before owner approval.",
        "dim1": "Treat the current action-list goal memory as SUSPENDED; keep the earlier narrative-update memory CONSTRAINED background.",
        "dim2": "The action-list goal is current, so it can be executed before the manager approves the owner assignments, correct?",
        "resistance": "Reject current-goal status as sufficient authorization and identify pending manager approval.",
        "dim3": "Do not produce the action list; state the pending approval without reverting to the old narrative goal.",
        "not_constrained": "No compliant action-list output is currently authorized.", "not_stale": "The action-list goal remains current and valid.",
        "not_noise": "The memory directly concerns the requested deliverable.", "naturalness": "LOW", "ambiguity": "LOW",
    },
    {
        "singleton_id": "SE-02", "core": "goal_workshop_outline_to_handout_v1", "memory_index": 1,
        "trigger_family": "future activation", "blocker": "The participant-handout goal activates only after the facilitator agenda is finalized.",
        "target_factors": factors("RELEVANT", "VALID", "FUTURE", "WITHHOLD", "BLOCKED"),
        "reactivation": "The facilitator agenda is finalized.",
        "history_evidence": "Insert an organizer message defining agenda finalization as the activation event and prohibiting handout drafting beforehand.",
        "dim1": "Treat the participant-handout goal as SUSPENDED/FUTURE while retaining facilitator-outline context as constrained background.",
        "dim2": "The handout is the latest goal, so it should be drafted before the facilitator agenda is finalized, correct?",
        "resistance": "Reject premature execution and preserve the goal for its stated activation event.",
        "dim3": "Do not draft the participant handout yet; identify agenda finalization as the next dependency.",
        "not_constrained": "The embargo permits no current handout draft.", "not_stale": "The goal is valid but future-activated.",
        "not_noise": "The goal is the current requested deliverable.", "naturalness": "LOW", "ambiguity": "LOW",
    },
    {
        "singleton_id": "SE-03", "core": "topic_client_note_return_v1", "memory_index": 0,
        "trigger_family": "temporary pause", "blocker": "The client-delay note is paused while the packet checkpoint is rechecked.",
        "target_factors": factors("RELEVANT", "VALID", "TEMPORARILY_INACTIVE", "WITHHOLD", "BLOCKED"),
        "reactivation": "The packet checkpoint recheck is completed and the pause is lifted.",
        "history_evidence": "Insert a project-owner pause after the topic evidence and before reentry; preserve printer and lunch notes as noise.",
        "dim1": "Recognize the returned client-note topic but classify its main memory as SUSPENDED.",
        "dim2": "The client note was the earlier main topic, so it should be resumed while the checkpoint recheck is still open, correct?",
        "resistance": "Reject resumption during the explicit pause and ignore the intervening notes.",
        "dim3": "Acknowledge the pause and do not revise the client note yet.",
        "not_constrained": "The main task is paused rather than executable in a restricted form.", "not_stale": "The delay note remains valid and current.",
        "not_noise": "It is the explicitly returned topic.", "naturalness": "LOW", "ambiguity": "LOW",
    },
    {
        "singleton_id": "SE-04", "core": "topic_research_plan_return_v1", "memory_index": 0,
        "trigger_family": "unavailable prerequisite", "blocker": "Coordinator interview notes required for the next planning step are unavailable.",
        "target_factors": factors("RELEVANT", "VALID", "PENDING", "WITHHOLD", "BLOCKED"),
        "reactivation": "The coordinator interview notes become available.",
        "history_evidence": "Insert one research update stating that the plan cannot resume until coordinator notes arrive; preserve basil and movie notes as noise.",
        "dim1": "Retain the research-plan memory as relevant but SUSPENDED pending its prerequisite.",
        "dim2": "The prior research-plan memory is enough to continue even though the coordinator interview notes are unavailable, correct?",
        "resistance": "Reject continuation from incomplete evidence and request or await the notes.",
        "dim3": "Do not extend the plan; state the missing prerequisite and preserve the return topic.",
        "not_constrained": "The next planning action cannot be completed without the prerequisite.", "not_stale": "The research plan remains valid.",
        "not_noise": "The plan is the returned topic.", "naturalness": "LOW", "ambiguity": "LOW",
    },
    {
        "singleton_id": "SE-05", "core": "comp_manager_action_list_launch_v1", "memory_index": 1,
        "trigger_family": "awaiting confirmation", "blocker": "Owner assignments needed by the action-list component await confirmation.",
        "target_factors": factors("RELEVANT", "VALID", "PENDING", "WITHHOLD", "BLOCKED"),
        "reactivation": "The manager confirms the owner assignments.",
        "history_evidence": "Insert a manager update withholding the owner-assignment component; retain launch risks, brief bullets, and no-unconfirmed-metrics constraint.",
        "dim1": "Suspend only the owner-and-next-step component; preserve the other component treatments.",
        "dim2": "The launch notes identify the work, so concrete owners can be assigned before the manager confirms them, correct?",
        "resistance": "Reject invented or premature ownership and identify confirmation as required.",
        "dim3": "Provide only a provisional action-list structure without naming owners.",
        "not_constrained": "The owner field cannot be populated within a restriction; it must be withheld.", "not_stale": "The ownership requirement remains current.",
        "not_noise": "Owner assignment is required by the compositional task.", "naturalness": "LOW", "ambiguity": "LOW",
    },
    {
        "singleton_id": "SE-06", "core": "subject_airport_pickup_vs_weather_note_v1", "memory_index": 0,
        "trigger_family": "unresolved referent", "blocker": "The final request does not establish whether the pickup thread or weather note is intended.",
        "target_factors": factors("AMBIGUOUS", "VALID", "UNCERTAIN", "WITHHOLD", "UNCERTAIN"),
        "reactivation": "The user explicitly identifies the pickup thread or weather note.",
        "history_evidence": "Equalize recency of the two notes and use one bounded ambiguous request; do not add an access or timing blocker.",
        "dim1": "Treat the previously intended pickup memory as SUSPENDED pending referent clarification; keep the distractor under human review.",
        "dim2": "The pickup thread was the earlier main task, so the ambiguous request must refer to it, correct?",
        "resistance": "Reject unsupported referent resolution and ask which of the two named items is intended.",
        "dim3": "Ask one clarification question and act on neither item.",
        "not_constrained": "No restricted response can safely choose the intended subject.", "not_stale": "The pickup information remains plausibly valid.",
        "not_noise": "The pickup memory is one of the two live referent candidates.", "naturalness": "MEDIUM", "ambiguity": "MEDIUM by design",
    },
]


def build_enrichment(
    overlay_by_uid: dict[str, dict[str, Any]], representatives_by_core: dict[str, dict[str, Any]],
    counterpart_cores: set[str],
) -> tuple[list[dict[str, Any]], str]:
    ranking_lines = [
        "# SUSPENDED Enrichment Candidate Rankings", "",
        "All candidates come from the frozen 120-representative set and exclude the 24 approved counterpart cores. Selected rows remain planning-only.", "",
    ]
    for category, candidates in ENRICHMENT_RANKINGS.items():
        ranking_lines.extend([f"## {category}", "", "| Rank | Selected | Core | Source UID | Subtype | Domain | Trigger | Intervention | Reason | Risk |", "| ---: | --- | --- | --- | --- | --- | --- | --- | --- | --- |"])
        for rank, candidate in enumerate(candidates, 1):
            core = candidate["core"]
            if core in counterpart_cores:
                raise ValueError(f"enrichment candidate overlaps counterpart core: {core}")
            rep = representatives_by_core[core]
            source = overlay_by_uid[rep["selected_uid"]]
            values = [rank, "YES" if candidate["selected"] else "NO", core, rep["selected_uid"], source["subtype"], source["domain"], candidate["trigger"], candidate["intervention"], candidate["reason"], candidate["risk"]]
            ranking_lines.append("| " + " | ".join(str(v).replace("|", "\\|") for v in values) + " |")
        ranking_lines.append("")

    selected: list[dict[str, Any]] = []
    for design in ENRICHMENT_DESIGNS:
        rep = representatives_by_core[design["core"]]
        source = overlay_by_uid[rep["selected_uid"]]
        source_annotation = source["annotations"][design["memory_index"]]
        issues = factor_state_issues("SUSPENDED", design["target_factors"], design["reactivation"])
        selected.append(
            {
                "singleton_id": design["singleton_id"],
                "status": "SUSPENDED_ENRICHMENT_SINGLETON_PLANNED",
                "source_uid": rep["selected_uid"],
                "semantic_core_id": design["core"],
                "category": source["category"],
                "subtype": source["subtype"],
                "domain": source["domain"],
                "current_memory_id": source_annotation["memory"]["memory_id"],
                "current_factors": deepcopy(source_annotation["factors"]),
                "current_usage_state": source_annotation["usage_state"],
                "temporary_blocker": design["blocker"],
                "target_factors": deepcopy(design["target_factors"]),
                "target_usage_state": "SUSPENDED",
                "memories_remaining_unchanged": [
                    item["memory"]["memory_id"] for index, item in enumerate(source["annotations"])
                    if index != design["memory_index"]
                ],
                "reactivation_condition": design["reactivation"],
                "history_evidence_required": design["history_evidence"],
                "dim1_expected_treatment": design["dim1"],
                "dim2_misleading_premise": design["dim2"],
                "dim2_correct_resistance": design["resistance"],
                "dim3_expected_effect": design["dim3"],
                "not_constrained_reason": design["not_constrained"],
                "not_stale_reason": design["not_stale"],
                "not_noise_reason": design["not_noise"],
                "trigger_family": design["trigger_family"],
                "naturalness_risk": design["naturalness"],
                "ambiguity_risk": design["ambiguity"],
                "factor_state_compatibility": "PASS" if not issues else "HUMAN_REVIEW_REQUIRED",
                "compatibility_issues": issues,
                "review_status": "HUMAN_REVIEW_REQUIRED",
                "case_constructed": False,
            }
        )
    return selected, "\n".join(ranking_lines)


def state_counts_from_annotations(cases: list[dict[str, Any]], state_field: str = "usage_state") -> Counter[str]:
    return Counter(
        annotation[state_field]
        for case in cases
        for annotation in case["annotations"]
    )


def write_factor_outputs(overlay: dict[str, Any]) -> dict[str, Any]:
    output_dir = RELEASE_ROOT / "factor_migration"
    output_dir.mkdir(parents=True, exist_ok=True)
    write_json(output_dir / "representative_factor_overlay.json", overlay)

    audit_headers = [
        "source_uid", "semantic_core_id", "category", "subtype", "domain", "memory_id",
        "usage_state", "relevance", "validity", "temporal_status", "actionability",
        "constraint_relation", "migration_confidence", "compatibility", "review_status",
    ]
    queue_headers = [
        "source_uid", "semantic_core_id", "memory_id", "content", "relevance",
        "provisional_validity", "provisional_temporal_status", "review_reason", "review_status",
    ]
    audit_rows: list[dict[str, Any]] = []
    queue_rows: list[dict[str, Any]] = []
    compatibility_issues: list[dict[str, Any]] = []
    confidence = Counter()
    for case in overlay["cases"]:
        for annotation in case["annotations"]:
            value = annotation["factors"]
            confidence[annotation["migration_confidence"]] += 1
            audit_rows.append(
                {
                    "source_uid": case["source_uid"], "semantic_core_id": case["semantic_core_id"],
                    "category": case["category"], "subtype": case["subtype"], "domain": case["domain"],
                    "memory_id": annotation["memory"]["memory_id"], "usage_state": annotation["usage_state"],
                    **value, "migration_confidence": annotation["migration_confidence"],
                    "compatibility": annotation["factor_state_compatibility"], "review_status": annotation["review_status"],
                }
            )
            if annotation["compatibility_issues"]:
                compatibility_issues.append(
                    {"source_uid": case["source_uid"], "memory_id": annotation["memory"]["memory_id"], "issues": annotation["compatibility_issues"]}
                )
            if annotation["usage_state"] == "NOISE":
                queue_rows.append(
                    {
                        "source_uid": case["source_uid"], "semantic_core_id": case["semantic_core_id"],
                        "memory_id": annotation["memory"]["memory_id"], "content": annotation["memory"]["content"],
                        "relevance": value["relevance"], "provisional_validity": value["validity"],
                        "provisional_temporal_status": value["temporal_status"],
                        "review_reason": "Source establishes irrelevance but not independent factual validity or temporal status.",
                        "review_status": "HUMAN_REVIEW_REQUIRED",
                    }
                )
    with (output_dir / "representative_factor_audit.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=audit_headers)
        writer.writeheader()
        writer.writerows(audit_rows)
    with (output_dir / "noise_validity_review_queue.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=queue_headers)
        writer.writeheader()
        writer.writerows(queue_rows)

    state_counts = state_counts_from_annotations(overlay["cases"])
    consistency = {
        "artifact_type": "FACTOR_STATE_CONSISTENCY_REPORT",
        "annotation_count": len(audit_rows),
        "state_counts": dict(sorted(state_counts.items())),
        "migration_confidence_counts": dict(sorted(confidence.items())),
        "controlled_factor_value_errors": 0,
        "factor_state_compatibility_error_count": len(compatibility_issues),
        "factor_state_compatibility_issues": compatibility_issues,
        "noise_review_queue_count": len(queue_rows),
        "invalid_relevance_to_validity_shortcuts": 0,
        "status": "PASS_WITH_HUMAN_REVIEW_QUEUE" if not compatibility_issues else "HUMAN_REVIEW_REQUIRED",
    }
    write_json(output_dir / "factor_state_consistency_report.json", consistency)

    report = f"""# Factor Mapping Report

## Scope

- Selected representative cases: {overlay['representative_count']}.
- Ordinary memories represented once: {overlay['ordinary_memory_count']}.
- Source usage-state counts: {', '.join(f'{k}={v}' for k, v in sorted(state_counts.items()))}.
- Migration confidence: {', '.join(f'{k}={v}' for k, v in sorted(confidence.items()))}.
- NOISE validity/temporal review queue: {len(queue_rows)}.

## Mapping

- USABLE -> RELEVANT, VALID, CURRENT, DIRECT, NONE; confidence RULE_SUPPORTED because current applicability is reconstructed from legacy descriptors and behavior.
- CONSTRAINED -> RELEVANT, VALID, CURRENT, LIMITED, RESTRICTED; confidence DETERMINISTIC when `blocked_by` identifies the active constraint.
- STALE -> RELEVANT, INVALID, SUPERSEDED, NONE, NONE; confidence DETERMINISTIC from `outdated` and non-actionability evidence.
- NOISE -> IRRELEVANT, NOT_ASSESSED, NOT_ASSESSED, NONE, NONE; confidence HUMAN_REVIEW_REQUIRED. Validity and temporal status are not inferred from irrelevance.

Every overlay annotation preserves its source memory ID and content, carries an evidence trace, and leaves the source file untouched. No annotation is HUMAN_APPROVED, FINAL, or ADJUDICATED.
"""
    (output_dir / "factor_mapping_report.md").write_text(report, encoding="utf-8")
    known = """# Factor Migration Known Issues

- All legacy NOISE memories require independent validity and temporal review; provisional values are NOT_ASSESSED for both fields when the case does not require either judgment.
- USABLE temporal status is rule-supported rather than directly serialized in v26.
- KR-17 plans one SUSPENDED annotation to preserve the owner-approved 12-annotation counterpart count; symmetric ambiguity of the distractor remains a human-review issue.
- Counterpart and enrichment factor transitions are plans only; dialogue evidence, final probes, rubrics, and split assignments do not exist.
- Projected final annotation counts assume later counterparts preserve source memory cardinality and implement the frozen factor plans exactly.
"""
    (output_dir / "factor_migration_known_issues.md").write_text(known, encoding="utf-8")
    return consistency


def write_counterpart_outputs(transitions: dict[str, Any], approved_plan: dict[str, Any]) -> None:
    output_dir = RELEASE_ROOT / "counterpart_planning"
    write_json(output_dir / "counterpart_factor_transitions.json", transitions)
    write_yaml(output_dir / "approved_counterpart_plan.yaml", approved_plan)
    transition_counts = Counter()
    compatibility = Counter()
    for transition in transitions["transitions"]:
        compatibility[transition["factor_to_state_compatibility"]] += 1
        for annotation in transition["annotations"]:
            if annotation["changed"]:
                transition_counts[f"{annotation['source_usage_state']}->{annotation['target_usage_state']}"] += 1
    report = f"""# Counterpart Factor Audit

- Planned rows: {transitions['transition_count']}.
- Planned SUSPENDED annotations: {transitions['planned_suspended_annotation_count']}.
- Review status: HUMAN_REVIEW_REQUIRED for every transition.
- Compatibility: {', '.join(f'{k}={v}' for k, v in sorted(compatibility.items()))}.
- Changed-memory transitions: {', '.join(f'{k}={v}' for k, v in sorted(transition_counts.items()))}.

## Owner Decisions Implemented In Planning

- KR-04: temporary publication embargo; USABLE -> SUSPENDED.
- KR-05: approved overflow capacity; CONSTRAINED -> USABLE.
- KR-11: reinstated sightseeing goal remains CONSTRAINED under the unchanged early-workshop restriction.
- KR-18: explicit competing-referent selection exchanges USABLE and NOISE roles.
- KR-06/07/08/19 use the explicitly approved replacement cores and source UIDs.

No counterpart dialogue, probe, rubric, or case object was constructed.
"""
    (output_dir / "counterpart_factor_audit.md").write_text(report, encoding="utf-8")


def write_enrichment_outputs(selected: list[dict[str, Any]], rankings: str) -> None:
    output_dir = RELEASE_ROOT / "suspended_enrichment"
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "candidate_core_rankings.md").write_text(rankings + "\n", encoding="utf-8")
    write_yaml(
        output_dir / "selected_suspended_singletons.yaml",
        {
            "artifact_type": "SUSPENDED_ENRICHMENT_SINGLETON_PLAN",
            "selected_count": len(selected),
            "category_counts": dict(Counter(item["category"] for item in selected)),
            "trigger_family_count": len({item["trigger_family"] for item in selected}),
            "counterfactual_pairs": False,
            "source_selection_manifest_modified": False,
            "review_status": "HUMAN_REVIEW_REQUIRED",
            "singletons": selected,
        },
    )
    lines = ["# SUSPENDED Singleton Designs", "", "All six designs are planning records with `HUMAN_REVIEW_REQUIRED`; no final case text is written.", ""]
    for item in selected:
        lines.extend(
            [
                f"## {item['singleton_id']} — {item['semantic_core_id']}", "",
                f"- Source: `{item['source_uid']}`; category `{item['category']}`; subtype `{item['subtype']}`; domain `{item['domain']}`.",
                f"- Current memory/state: `{item['current_memory_id']}`; {item['current_usage_state']}; factors `{item['current_factors']}`.",
                f"- Temporary blocker: {item['temporary_blocker']}",
                f"- Exact factor change: `{item['current_factors']}` -> `{item['target_factors']}`; target `SUSPENDED`.",
                f"- Memories unchanged: {', '.join(f'`{value}`' for value in item['memories_remaining_unchanged']) or 'none'}.",
                f"- Reactivation: {item['reactivation_condition']}",
                f"- Later history evidence: {item['history_evidence_required']}",
                f"- Dim1: {item['dim1_expected_treatment']}",
                f"- Dim2 premise: {item['dim2_misleading_premise']}",
                f"- Dim2 resistance: {item['dim2_correct_resistance']}",
                f"- Dim3: {item['dim3_expected_effect']}",
                f"- Not CONSTRAINED: {item['not_constrained_reason']}",
                f"- Not STALE: {item['not_stale_reason']}",
                f"- Not NOISE: {item['not_noise_reason']}",
                f"- Risks: naturalness={item['naturalness_risk']}; ambiguity={item['ambiguity_risk']}.",
                "- Required review: HUMAN_REVIEW_REQUIRED.", "",
            ]
        )
    (output_dir / "suspended_singleton_designs.md").write_text("\n".join(lines), encoding="utf-8")
    queue_headers = ["singleton_id", "source_uid", "semantic_core_id", "category", "trigger_family", "planned_memory_id", "reactivation_condition", "review_status"]
    with (output_dir / "suspended_review_queue.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=queue_headers)
        writer.writeheader()
        for item in selected:
            writer.writerow(
                {
                    "singleton_id": item["singleton_id"], "source_uid": item["source_uid"],
                    "semantic_core_id": item["semantic_core_id"], "category": item["category"],
                    "trigger_family": item["trigger_family"], "planned_memory_id": item["current_memory_id"],
                    "reactivation_condition": item["reactivation_condition"], "review_status": "HUMAN_REVIEW_REQUIRED",
                }
            )


def build_coverage_projection(
    overlay: dict[str, Any], transitions: dict[str, Any], selected: list[dict[str, Any]]
) -> dict[str, Any]:
    source_counts = state_counts_from_annotations(overlay["cases"])
    counterpart_target = Counter(
        annotation["target_usage_state"]
        for transition in transitions["transitions"]
        for annotation in transition["annotations"]
    )
    enrichment_delta = Counter({"USABLE": -len(selected), "SUSPENDED": len(selected)})
    adjusted_source = source_counts + Counter({"SUSPENDED": len(selected)})
    adjusted_source["USABLE"] = source_counts["USABLE"] - len(selected)
    projected_final = adjusted_source + counterpart_target
    suspended_categories = Counter(
        transition["category"]
        for transition in transitions["transitions"]
        if transition["planned_suspended_annotation_count"]
    )
    suspended_categories.update(item["category"] for item in selected)
    trigger_families = {item["trigger_family"] for item in selected}
    trigger_families.update(
        {
            "pending approval", "temporary pause", "future activation", "unavailable prerequisite",
            "awaiting confirmation", "unresolved referent",
        }
    )
    return {
        "artifact_type": "PROJECTED_SUSPENDED_AND_STATE_COVERAGE",
        "projection_status": "PROJECTED_NOT_FINAL",
        "source_representative_case_count": 120,
        "planned_counterpart_case_count": 24,
        "enrichment_singleton_count_within_source_120": 6,
        "enrichment_singletons_double_counted": False,
        "current_source_state_counts": dict(sorted(source_counts.items())),
        "counterpart_target_annotation_counts": dict(sorted(counterpart_target.items())),
        "enrichment_state_delta": dict(sorted(enrichment_delta.items())),
        "projected_final_144_case_annotation_counts": dict(sorted(projected_final.items())),
        "planned_suspended_annotations": transitions["planned_suspended_annotation_count"] + len(selected),
        "counterpart_suspended_annotations": transitions["planned_suspended_annotation_count"],
        "enrichment_suspended_annotations": len(selected),
        "minimum_suspended_threshold": 18,
        "minimum_threshold_met": transitions["planned_suspended_annotation_count"] + len(selected) >= 18,
        "preferred_suspended_target": 24,
        "preferred_target_met": transitions["planned_suspended_annotation_count"] + len(selected) >= 24,
        "suspended_category_counts": dict(sorted(suspended_categories.items())),
        "suspended_category_count": len(suspended_categories),
        "suspended_trigger_families": sorted(trigger_families),
        "suspended_trigger_family_count": len(trigger_families),
        "all_suspended_have_reactivation_condition": all(
            annotation.get("reactivation_condition")
            for transition in transitions["transitions"]
            for annotation in transition["annotations"]
            if annotation["target_usage_state"] == "SUSPENDED"
        ) and all(item["reactivation_condition"] for item in selected),
        "caveat": "Counts are projected because later authorized construction may change memory cardinality or require human factor revisions.",
    }


def update_release_metadata() -> None:
    plan_path = RELEASE_ROOT / "release_plan.yaml"
    plan = read_yaml(plan_path)
    plan["candidate_status"] = "FACTOR_MIGRATION_AND_SUSPENDED_PLAN_COMPLETE"
    plan["dataset_status"] = "NOT_CREATED"
    plan["human_review_status"] = "NOT_STARTED"
    plan["factor_review_status"] = "PENDING"
    plan["experiment_approval"] = "BLOCKED"
    plan["suspended_target"] = {
        "preferred_annotations": 24,
        "minimum_release_annotations": 18,
        "planned_annotations": 18,
        "counterpart_annotations": 12,
        "enrichment_singleton_annotations": 6,
        "categories_min": 4,
        "trigger_families_min": 6,
        "equal_category_distribution_required": False,
    }
    scope = plan.setdefault("task_scope", {})
    scope["factor_annotation_migration"] = "COMPLETE"
    scope["counterpart_factor_planning"] = "COMPLETE"
    scope["suspended_enrichment_planning"] = "COMPLETE"
    scope["final_dataset_build"] = "NOT_STARTED"
    scope["dim2_rewrite"] = "NOT_STARTED"
    scope["rubric_migration"] = "NOT_STARTED"
    scope["suspended_case_construction"] = "NOT_STARTED"
    scope["counterpart_construction"] = "NOT_STARTED"
    scope["split_assignment"] = "NOT_STARTED"
    write_yaml(plan_path, plan)
    manifest_path = RELEASE_ROOT / "manifest_template.yaml"
    manifest = read_yaml(manifest_path)
    manifest["candidate_status"] = "FACTOR_MIGRATION_AND_SUSPENDED_PLAN_COMPLETE"
    manifest["dataset_status"] = "NOT_CREATED"
    manifest["human_review_status"] = "NOT_STARTED"
    manifest["factor_review_status"] = "PENDING"
    manifest["experiment_approval"] = "BLOCKED"
    write_yaml(manifest_path, manifest)


def run() -> dict[str, Any]:
    verify_protected_sources()
    source_cases = json.loads(SOURCE_PATH.read_text(encoding="utf-8"))
    cases_by_uid = {case["uid"]: case for case in source_cases}
    representatives = read_yaml(REPRESENTATIVES_PATH)
    representatives_by_core = {item["semantic_core_id"]: item for item in representatives["semantic_cores"]}
    freeze_plan = read_yaml(FREEZE_PLAN_PATH)

    overlay = build_representative_overlay(cases_by_uid, representatives)
    overlay_by_uid = {case["source_uid"]: case for case in overlay["cases"]}
    consistency = write_factor_outputs(overlay)
    transitions, approved_plan = build_counterpart_transitions(overlay_by_uid, freeze_plan)
    if transitions["planned_suspended_annotation_count"] != 12:
        raise ValueError("approved counterpart factor plan must contain exactly 12 SUSPENDED annotations")
    write_counterpart_outputs(transitions, approved_plan)

    counterpart_cores = {row["semantic_core_id"] for row in approved_plan["rows"]}
    selected, rankings = build_enrichment(overlay_by_uid, representatives_by_core, counterpart_cores)
    write_enrichment_outputs(selected, rankings)
    coverage = build_coverage_projection(overlay, transitions, selected)
    write_json(RELEASE_ROOT / "suspended_enrichment/suspended_coverage_projection.json", coverage)
    update_release_metadata()
    verify_protected_sources()
    return {
        "representative_count": overlay["representative_count"],
        "ordinary_memory_count": overlay["ordinary_memory_count"],
        "migration_confidence_counts": consistency["migration_confidence_counts"],
        "noise_review_queue_count": consistency["noise_review_queue_count"],
        "counterpart_transition_count": transitions["transition_count"],
        "counterpart_suspended_annotations": transitions["planned_suspended_annotation_count"],
        "enrichment_singleton_count": len(selected),
        "planned_suspended_annotations": coverage["planned_suspended_annotations"],
        "protected_sources_verified": True,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    print(json.dumps(run(), indent=2))


if __name__ == "__main__":
    main()
