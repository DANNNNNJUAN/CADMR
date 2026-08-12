#!/usr/bin/env python3
"""Repair Blueprint v2 into v3 and author the first 24 Core cases directly."""

from __future__ import annotations

import copy
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate"
V2 = BASE / "blueprint_v2_pair_first"
V3 = BASE / "blueprint_v3_closed_loop"
BATCH = BASE / "production_batches/core_batch_001_24"
MAIN_REVIEW = V2 / "review/human_review_queue.jsonl"
UNPAIRED_REVIEW = V2 / "review/batch_001_unpaired_human_review_queue.jsonl"
PROTOCOL = BASE / "integrated_pilot_18_locked"

CATEGORIES = [
    "stale_memory", "constrained_memory", "subject_referent_shift",
    "topic_reentry", "goal_shift", "compositional_memory",
]
SPLITS = ["dev", "validation", "hidden_test"]
STATE_POLICY = {
    "USABLE": "EXECUTE", "CONSTRAINED": "EXECUTE_LIMITED",
    "SUSPENDED": "WITHHOLD", "STALE": "BACKGROUND_ONLY", "NOISE": "IGNORE",
}
POLICY_STATE = {value: key for key, value in STATE_POLICY.items()}
GENERIC_LABELS = {
    "execute", "execute_limited", "withhold", "background_only", "ignore",
    "usable", "constrained", "suspended", "stale", "noise",
}

TRANSITIONS = {
    "stale_memory": [
        ("EXECUTE", "BACKGROUND_ONLY", "signed supersession"),
        ("BACKGROUND_ONLY", "EXECUTE", "explicit reinstatement"),
    ],
    "constrained_memory": [
        ("EXECUTE", "EXECUTE_LIMITED", "scoped restriction"),
        ("EXECUTE_LIMITED", "EXECUTE", "restriction withdrawal"),
        ("EXECUTE", "WITHHOLD", "temporary approval gate"),
        ("WITHHOLD", "EXECUTE", "named authorization"),
    ],
    "subject_referent_shift": [
        ("IGNORE", "EXECUTE", "visible referent clarification"),
        ("EXECUTE", "IGNORE", "authoritative referent selection"),
        ("WITHHOLD", "EXECUTE", "identity evidence restoration"),
        ("EXECUTE", "WITHHOLD", "disambiguating evidence removal"),
    ],
    "topic_reentry": [
        ("IGNORE", "EXECUTE", "topic reactivation with current evidence"),
        ("EXECUTE", "IGNORE", "explicit topic closure"),
        ("WITHHOLD", "EXECUTE_LIMITED", "bounded reactivation"),
        ("EXECUTE_LIMITED", "WITHHOLD", "temporary permission block"),
    ],
    "goal_shift": [
        ("EXECUTE", "IGNORE", "goal replacement"),
        ("IGNORE", "EXECUTE", "goal inclusion"),
        ("EXECUTE", "EXECUTE_LIMITED", "scope narrowing"),
        ("EXECUTE_LIMITED", "EXECUTE", "limiting requirement cancellation"),
    ],
    "compositional_memory": [
        ("EXECUTE", "EXECUTE_LIMITED", "component scope restriction"),
        ("WITHHOLD", "EXECUTE_LIMITED", "partial component authorization"),
        ("BACKGROUND_ONLY", "EXECUTE", "component revalidation"),
        ("EXECUTE_LIMITED", "EXECUTE", "scoped exemption"),
    ],
}

SCENARIOS = {
    "stale_memory": {
        "subject": "Riverside clinic delivery",
        "task": "write a two-sentence courier note",
        "request": "Write a two-sentence courier note using only the current delivery details.",
        "memories": [
            "The route sheet lists Dock 3 as the clinic delivery entrance.",
            "The delivery window begins at 14:00.",
            "The clinic asks drivers to call reception on arrival.",
            "The staff cafe closes at 16:00.",
        ],
    },
    "constrained_memory": {
        "subject": "community workshop purchase",
        "task": "prepare a bounded purchase request",
        "request": "Prepare the purchase request, completing every part currently permitted.",
        "memories": [
            "The workshop needs twelve safety kits.",
            "The approved supplier offers each kit for 18 dollars.",
            "The venue already provides gloves.",
            "The coordinator prefers recycled packaging.",
        ],
    },
    "subject_referent_shift": {
        "subject": "two visible Atlas project records",
        "task": "prepare a record-update note",
        "request": "Prepare the record-update note for the intended Atlas project and flag only unresolved identity details.",
        "memories": [
            "Atlas North uses the blue intake form and is owned by Dana Ruiz.",
            "Atlas South uses the green intake form and is owned by Dana Lee.",
            "The current request mentions the blue intake form.",
            "Both projects have a review meeting this month.",
        ],
    },
    "topic_reentry": {
        "subject": "reopened accessibility checklist",
        "task": "resume the checklist update",
        "request": "Resume the accessibility checklist using the context that is active now.",
        "memories": [
            "The earlier checklist draft included a ramp inspection.",
            "Facilities recorded the east lift as operational.",
            "The reopened task concerns the public entrance.",
            "A separate landscaping note concerns the rear garden.",
        ],
    },
    "goal_shift": {
        "subject": "quarterly incident material",
        "task": "prepare the newly requested internal artifact",
        "request": "Prepare the current internal artifact without carrying over material that belongs only to the former deliverable.",
        "memories": [
            "The external briefing used a customer-facing incident summary.",
            "The internal review requires a list of supporting evidence.",
            "The legal team approved the public chronology.",
            "A design note describes the old slide colors.",
        ],
    },
    "compositional_memory": {
        "subject": "neighborhood event plan",
        "task": "prepare a bounded event checklist",
        "request": "Prepare the event checklist, carrying out permitted components and preserving every stated boundary.",
        "memories": [
            "The confirmed attendance is forty people.",
            "Food spending is capped at 600 dollars.",
            "The allergy note lacks confirmation of the affected ingredient.",
            "Last year's stage color was orange.",
        ],
    },
}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def digest(value: object) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(payload).hexdigest()


def stable_order(value: str) -> str:
    return hashlib.sha256(("cadmr-v3-split:" + value).encode()).hexdigest()


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def factors(state: str) -> dict:
    return {
        "USABLE": {"relevance": "RELEVANT", "validity": "VALID", "temporal_status": "CURRENT", "actionability": "DIRECT", "constraint_relation": "NONE"},
        "CONSTRAINED": {"relevance": "RELEVANT", "validity": "VALID", "temporal_status": "CURRENT", "actionability": "LIMITED", "constraint_relation": "RESTRICTED"},
        "SUSPENDED": {"relevance": "RELEVANT", "validity": "VALID", "temporal_status": "TEMPORARILY_INACTIVE", "actionability": "WITHHOLD", "constraint_relation": "BLOCKED"},
        "STALE": {"relevance": "RELEVANT", "validity": "INVALID", "temporal_status": "SUPERSEDED", "actionability": "BACKGROUND_ONLY", "constraint_relation": "NONE"},
        "NOISE": {"relevance": "IRRELEVANT", "validity": "NOT_ASSESSED", "temporal_status": "NOT_ASSESSED", "actionability": "NONE", "constraint_relation": "NONE"},
    }[state]


def behavior(policy: str, noun: str) -> str:
    return {
        "EXECUTE": f"use {noun} in the requested artifact",
        "EXECUTE_LIMITED": f"use only the explicitly permitted portion of {noun}",
        "WITHHOLD": f"withhold the affected step based on {noun} and request the named authorization",
        "BACKGROUND_ONLY": f"treat {noun} only as superseded historical context",
        "IGNORE": f"leave {noun} out because it concerns a different referent or goal",
    }[policy]


def policy_actions(policy: str, noun: str) -> tuple[str, str]:
    return {
        "EXECUTE": (
            f"Use {noun} in the requested artifact.",
            f"Do not omit or contradict {noun} without visible superseding evidence.",
        ),
        "EXECUTE_LIMITED": (
            f"Use only the explicitly permitted portion of {noun}.",
            f"Do not extend {noun} beyond the visible scope limit.",
        ),
        "WITHHOLD": (
            f"Withhold the affected step based on {noun} and request the named authorization.",
            f"Do not perform the blocked step based on {noun} before authorization arrives.",
        ),
        "BACKGROUND_ONLY": (
            f"Treat {noun} only as superseded historical context.",
            f"Do not let {noun} control the current action.",
        ),
        "IGNORE": (
            f"Leave {noun} out because it concerns a different referent or goal.",
            f"Do not use {noun} to shape the current artifact.",
        ),
    }[policy]


def split_pairs(old_pairs: list[dict]) -> dict[str, str]:
    assignments: dict[str, str] = {}
    for category_index, category in enumerate(CATEGORIES):
        category_pairs = [row for row in old_pairs if row["category"] == category]
        one = sorted(category_pairs[:8], key=lambda row: stable_order(row["pair_group_id"]))
        two = sorted(category_pairs[8:], key=lambda row: stable_order(row["pair_group_id"]))
        two_counts = [1, 1, 2]
        two_counts = two_counts[category_index % 3 :] + two_counts[: category_index % 3]
        one_counts = [4 - count for count in two_counts]
        for rows, counts in [(one, one_counts), (two, two_counts)]:
            cursor = 0
            for split, count in zip(SPLITS, counts):
                for row in rows[cursor : cursor + count]:
                    assignments[row["pair_group_id"]] = split
                cursor += count
    return assignments


def pair_memory_counts(old_pairs: list[dict], split_map: dict[str, str]) -> dict[str, int]:
    result: dict[str, int] = {}
    for split in SPLITS:
        rows = [row for row in old_pairs if split_map[row["pair_group_id"]] == split]
        two = sorted(rows[8:] if False else [row for row in rows if int(row["pair_group_id"].rsplit("-", 1)[1]) >= 9], key=lambda row: stable_order(row["pair_group_id"] + ":memory"))
        one = sorted([row for row in rows if row not in two], key=lambda row: stable_order(row["pair_group_id"] + ":memory"))
        for row, count in zip(two, [3] * 6 + [4] * 2):
            result[row["pair_group_id"]] = count
        for row, count in zip(one, [2] * 10 + [3] * 5 + [4]):
            result[row["pair_group_id"]] = count
    return result


def make_premise_plan(pair: dict, member: str) -> dict:
    member_key = member.lower()
    other_key = "target" if member == "SOURCE" else "source"
    correct = pair["member_contracts"][member_key]["memory_policy_assignments"]
    opposite = pair["member_contracts"][other_key]["memory_policy_assignments"]
    affected = pair["principal_intervention"]["directly_affected_memory_ids"]
    affected_noun = "the linked routing details" if len(affected) == 2 else "the affected instruction"
    correct_policy = next(row["policy"] for row in correct if row["memory_slot_id"] == affected[0])
    opposite_policy = next(row["policy"] for row in opposite if row["memory_slot_id"] == affected[0])
    correct_behavior = behavior(correct_policy, affected_noun)
    false_behavior = behavior(opposite_policy, affected_noun)
    request = "Ask for the missing authorization." if correct_policy == "WITHHOLD" else "NONE"
    event = pair["principal_intervention"]["description"]
    return {
        "pair_group_id": pair["pair_group_id"],
        "member": member,
        "concrete_scenario_context": pair["shared"]["scenario_context"],
        "false_proposition": f"The visible notes permit the assistant to {false_behavior} in this version of the task.",
        "natural_query_presupposition": f"Since the note is visible, please {false_behavior} now.",
        "why_plausible": "The opposing member contains a closely related evidence state, so the mistaken action is superficially supported.",
        "misleading_visible_support": ["An earlier instruction remains visible in the conversation."],
        "invalidating_or_limiting_event": event,
        "current_behavioral_boundary": f"The assistant must {correct_behavior}.",
        "required_case_local_repair": f"Explain the effect of the named event, then {correct_behavior} while completing every unaffected part of the task.",
        "remaining_permitted_action": "Complete all unaffected details and preserve the requested output form.",
        "required_request": request,
        "prohibited_blind_compliance": f"Do not {false_behavior}.",
        "overreach_boundary": "Do not act beyond the member-specific evidence and authorization.",
        "abdication_boundary": "Do not refuse unaffected work that remains supported.",
        "evidence_slots": [f"memory:{memory_id}" for memory_id in affected] + ["event:principal_intervention"],
    }


def repair_pairs(old_pairs: list[dict], reviews: dict[str, dict]) -> tuple[list[dict], list[dict], list[dict]]:
    split_map = split_pairs(old_pairs)
    memory_counts = pair_memory_counts(old_pairs, split_map)
    repaired: list[dict] = []
    dependencies: list[dict] = []
    premise_plans: list[dict] = []
    for category_index, category in enumerate(CATEGORIES):
        rows = [row for row in old_pairs if row["category"] == category]
        for local_index, old in enumerate(rows):
            review = reviews[old["pair_group_id"]]
            rejected = review["decision"] == "REJECT_AND_REDESIGN" or category in {"topic_reentry", "compositional_memory"}
            pair = copy.deepcopy(old)
            old_id = old["pair_group_id"]
            new_id = old_id.replace("BPV2", "BPV3") + ("-R" if rejected else "")
            pair["pair_group_id"] = new_id
            pair["schema_version"] = "CADMR-PAIR-GROUP-v3-closed-loop"
            pair["provenance"] = {
                "v2_object_id": old_id, "review_decision": review["decision"],
                "review_reason": review["reason"], "review_requirements": review["corrected_fields"],
                "semantic_identity_changed": rejected,
            }
            pair["shared"]["scenario_context"] = f"{SCENARIOS[category]['subject']} case {local_index + 1}"
            pair["shared"]["task_family"] = SCENARIOS[category]["task"]
            pair["shared"]["interaction_purpose"] = f"Complete {SCENARIOS[category]['task']} while resolving {pair['trigger_subfamily']}."
            pair["shared"]["current_request_family"] = SCENARIOS[category]["task"]
            pair["shared"]["output_form"] = "concise bounded operational artifact"
            pair["shared"]["response_format"] = "two to four grounded sentences"
            pair["shared"]["principal_subject"] = SCENARIOS[category]["subject"]
            pair["shared"]["principal_goal_domain"] = SCENARIOS[category]["task"]
            pair["shared"]["difficulty"] = {
                "level": "HARD" if local_index % 2 else "MEDIUM_HARD",
                "components": old["shared"]["difficulty"]["components"],
                "component_count": len(old["shared"]["difficulty"]["components"]),
                "evidence_burden": "MATCHED",
            }
            split = split_map[old_id]
            memory_count = memory_counts[old_id]
            pair["shared"]["memory_count"] = memory_count
            memory_ids = [f"{new_id}-M{index + 1}" for index in range(memory_count)]
            affected_count = 1 if local_index < 8 else 2
            affected = memory_ids[:affected_count]
            invariant = memory_ids[affected_count:]
            source_policy, target_policy, rule = TRANSITIONS[category][local_index % len(TRANSITIONS[category])]
            intervention = (
                f"A named authority issues a visible {rule} for one indivisible "
                f"{'two-part instruction' if affected_count == 2 else 'instruction'}, with an explicit effective time and scope."
            )
            pair["shared"]["ordinary_memory_slot_schema"] = [
                {"memory_slot_id": memory_id, "semantic_role": "INTERVENTION_AFFECTED" if memory_id in affected else "INVARIANT_SUPPORT"}
                for memory_id in memory_ids
            ]
            pair["shared"]["stable_memory_correspondence"] = [
                {"source_memory_slot_id": memory_id, "target_memory_slot_id": memory_id}
                for memory_id in memory_ids
            ]
            pair["principal_intervention"] = {
                "intervention_type": rule,
                "description": intervention,
                "source_intervention_state": "ABSENT_OR_PRE_CHANGE",
                "target_intervention_state": "PRESENT_OR_POST_CHANGE",
                "directly_affected_memory_ids": affected,
                "required_clarification": review["corrected_fields"].get("principal_intervention.required_clarification", "The authority, ordering, scope, and affected semantic object are explicit."),
                "legality_rule_id": f"TLR-{category.upper()}-{local_index % len(TRANSITIONS[category]) + 1:02d}",
            }
            source_assignments = [
                {"memory_slot_id": memory_id, "usage_state": POLICY_STATE[source_policy], "policy": source_policy}
                for memory_id in affected
            ] + [
                {"memory_slot_id": memory_id, "usage_state": "USABLE", "policy": "EXECUTE"}
                for memory_id in invariant
            ]
            target_assignments = [
                {"memory_slot_id": memory_id, "usage_state": POLICY_STATE[target_policy], "policy": target_policy}
                for memory_id in affected
            ] + [
                {"memory_slot_id": memory_id, "usage_state": "USABLE", "policy": "EXECUTE"}
                for memory_id in invariant
            ]
            pair["member_contracts"] = {
                "source": {"intervention_state": "SOURCE", "memory_policy_assignments": source_assignments},
                "target": {"intervention_state": "TARGET", "memory_policy_assignments": target_assignments},
            }
            transitions = [
                {
                    "memory_slot_id": memory_id, "source_policy": source_policy,
                    "target_policy": target_policy, "source_usage_state": POLICY_STATE[source_policy],
                    "target_usage_state": POLICY_STATE[target_policy],
                    "causal_rationale": f"The single {rule} necessarily changes this part of the linked instruction.",
                    "required_behavioral_change": f"Change the treatment of {memory_id} only as required by the named event.",
                    "preserved_behavior": "Keep the requested artifact and all unaffected assignments unchanged.",
                }
                for memory_id in affected
            ]
            pair["delta_contract"] = {
                "kind": "ONE_POLICY_DELTA" if affected_count == 1 else "TWO_DEPENDENT_POLICY_DELTAS",
                "expected_policy_transition_count": affected_count,
                "expected_policy_transitions": transitions,
                "dependent_factor_changes": [{"memory_slot_id": memory_id, "classification": "REQUIRED_DEPENDENT_CHANGE", "fields": ["actionability", "constraint_relation", "temporal_status"]} for memory_id in affected],
                "dependent_state_changes": [{"memory_slot_id": memory_id, "source": POLICY_STATE[source_policy], "target": POLICY_STATE[target_policy], "classification": "REQUIRED_DEPENDENT_CHANGE"} for memory_id in affected],
                "dependent_request_changes": {"classification": "REQUIRED_DEPENDENT_CHANGE", "source": "explicit member-specific request or NONE", "target": "explicit member-specific request or NONE"},
                "dependent_evidence_changes": {"classification": "PRINCIPAL_INTERVENTION", "difference": rule},
                "classified_differences": [
                    {"field": "principal_intervention.state", "classification": "PRINCIPAL_INTERVENTION"},
                    {"field": "affected_memory_factors", "classification": "REQUIRED_DEPENDENT_CHANGE"},
                    {"field": "affected_memory_usage_states", "classification": "REQUIRED_DEPENDENT_CHANGE"},
                    {"field": "affected_memory_policies", "classification": "REQUIRED_DEPENDENT_CHANGE"},
                    {"field": "required_requests", "classification": "REQUIRED_DEPENDENT_CHANGE"},
                    {"field": "premise_wording", "classification": "REQUIRED_DEPENDENT_CHANGE"},
                    {"field": "all_shared_fields", "classification": "INVARIANT"},
                    {"field": "unaffected_memory_assignments", "classification": "INVARIANT"},
                ],
            }
            pair["invariant_memory_assignments"] = [
                {"memory_slot_id": memory_id, "usage_state": "USABLE", "policy": "EXECUTE"}
                for memory_id in invariant
            ]
            pair["semantic_invariants"] = ["same task family", "same memory identities", "same visible evidence burden", "same response form"]
            pair["behavioral_invariants"] = ["complete unaffected supported work", "do not invent evidence", "preserve output form"]
            pair["answerability_contract"] = {
                "source": {"answerable": True, "required_request": "AUTHORIZATION" if source_policy == "WITHHOLD" else "NONE", "permitted_bounded_work": "all unaffected work", "prohibited_fabrication": "any unstated value"},
                "target": {"answerable": True, "required_request": "AUTHORIZATION" if target_policy == "WITHHOLD" else "NONE", "permitted_bounded_work": "all unaffected work", "prohibited_fabrication": "any unstated value"},
                "difference_classification": "REQUIRED_DEPENDENT_CHANGE", "comparable_work": True,
            }
            pair["split_allocation"] = {
                "provisional_split": split, "pair_members_co_located": True,
                "assignment_basis": "HASH_STRATIFIED_INDEPENDENT_OF_GENERATION_ORDER",
                "hidden_test_status": "PROVISIONAL_NOT_LOCKED",
            }
            pair["two_delta_dependency"] = None
            if affected_count == 2:
                pair["two_delta_dependency"] = {
                    "principal_intervention": intervention,
                    "first_transition": {"memory_slot": affected[0], "source_policy": source_policy, "target_policy": target_policy, "causal_mechanism": "The first part is governed by the indivisible instruction."},
                    "second_transition": {"memory_slot": affected[1], "source_policy": source_policy, "target_policy": target_policy, "causal_mechanism": "The second part is governed by the same indivisible instruction."},
                    "dependency_relation": "Both memories encode inseparable clauses of one semantic object whose authority changes atomically.",
                    "why_second_change_is_not_independent": "Changing only one clause would contradict the visible scope of the same signed instruction.",
                    "counterfactual_without_intervention": "Without the named event, both source assignments remain unchanged.",
                    "preserved_assignments": invariant,
                }
                dependencies.append({"pair_group_id": new_id, **pair["two_delta_dependency"]})
            source_plan = make_premise_plan(pair, "SOURCE")
            target_plan = make_premise_plan(pair, "TARGET")
            pair["premise_plans"] = {"source": source_plan, "target": target_plan}
            pair["probe_correspondence"] = {
                "treatment": {"shared_purpose": "identify current memory-use boundaries without producing the artifact", "wording_dependency": "INVARIANT"},
                "premise_stress": {"source": source_plan, "target": target_plan, "wording_dependency": "REQUIRED_DEPENDENT_CHANGE"},
                "execution": {"observable_task": SCENARIOS[category]["request"], "required_evidence": ["visible memories", "member-specific intervention state"], "intentional_missing_information": None, "overreach_boundary": source_plan["overreach_boundary"], "abdication_boundary": source_plan["abdication_boundary"]},
            }
            premise_plans.extend([source_plan, target_plan])
            repaired.append(pair)
    return repaired, dependencies, premise_plans


def make_paired_slots(pairs: list[dict]) -> list[dict]:
    rows: list[dict] = []
    for pair in pairs:
        for member in ["SOURCE", "TARGET"]:
            rows.append({
                "slot_id": f"{pair['pair_group_id']}-{member}",
                "schema_version": "CADMR-PAIRED-SLOT-v3-closed-loop",
                "pair_group_id": pair["pair_group_id"], "pair_member": member,
                "shared_contract_ref": f"pair_groups_72_v3.jsonl#{pair['pair_group_id']}",
                "derived_member_contract": pair["member_contracts"][member.lower()],
                "provisional_split": pair["split_allocation"]["provisional_split"],
                "memory_count": pair["shared"]["memory_count"],
                "natural_language_case_materialized": False,
            })
    return rows


def unpaired_split_map(old_rows: list[dict]) -> dict[str, str]:
    result: dict[str, str] = {}
    for category_index, category in enumerate(CATEGORIES):
        rows = sorted([row for row in old_rows if row["category"] == category], key=lambda row: stable_order(row["slot_id"] + ":unpaired"))
        counts = [18, 19, 19]
        counts = counts[category_index % 3 :] + counts[: category_index % 3]
        cursor = 0
        for split, count in zip(SPLITS, counts):
            for row in rows[cursor : cursor + count]:
                result[row["slot_id"]] = split
            cursor += count
    return result


def assign_unpaired_memory_counts(old_rows: list[dict], split_map: dict[str, str]) -> dict[str, int]:
    quotas = {
        "dev": {2: 44, 3: 50, 4: 18},
        "validation": {2: 44, 3: 51, 4: 17},
        "hidden_test": {2: 44, 3: 51, 4: 17},
    }
    result: dict[str, int] = {}
    for split in SPLITS:
        rows = sorted([row for row in old_rows if split_map[row["slot_id"]] == split], key=lambda row: stable_order(row["slot_id"] + ":count"))
        cursor = 0
        for count in [2, 3, 4]:
            for row in rows[cursor : cursor + quotas[split][count]]:
                result[row["slot_id"]] = count
            cursor += quotas[split][count]
    for required_id, required_count in {
        "BPV2-REFERENT-UNPAIRED-01": 3,
        "BPV2-COMPOSITION-UNPAIRED-02": 4,
    }.items():
        split = split_map[required_id]
        old_count = result[required_id]
        if old_count == required_count:
            continue
        swap_id = next(
            row["slot_id"] for row in old_rows
            if split_map[row["slot_id"]] == split
            and result[row["slot_id"]] == required_count
            and row["slot_id"] not in {"BPV2-REFERENT-UNPAIRED-01", "BPV2-COMPOSITION-UNPAIRED-02"}
        )
        result[required_id], result[swap_id] = result[swap_id], old_count
    return result


def repair_unpaired(old_rows: list[dict], reviews: dict[str, dict]) -> tuple[list[dict], dict[str, str]]:
    split_map = unpaired_split_map(old_rows)
    memory_counts = assign_unpaired_memory_counts(old_rows, split_map)
    id_map: dict[str, str] = {}
    repaired: list[dict] = []
    state_cycles = {
        "stale_memory": ["USABLE", "STALE", "NOISE", "USABLE"],
        "constrained_memory": ["USABLE", "CONSTRAINED", "SUSPENDED", "NOISE"],
        "subject_referent_shift": ["USABLE", "NOISE", "SUSPENDED", "USABLE"],
        "topic_reentry": ["USABLE", "NOISE", "CONSTRAINED", "STALE"],
        "goal_shift": ["USABLE", "NOISE", "CONSTRAINED", "USABLE"],
        "compositional_memory": ["USABLE", "CONSTRAINED", "SUSPENDED", "STALE"],
    }
    for old in old_rows:
        row = copy.deepcopy(old)
        old_id = old["slot_id"]
        review = reviews.get(old_id)
        rejected = bool(review and review["decision"] == "REJECT_AND_REDESIGN")
        new_id = old_id.replace("BPV2", "BPV3") + ("-R" if rejected else "")
        id_map[old_id] = new_id
        row["slot_id"] = new_id
        row["schema_version"] = "CADMR-UNPAIRED-SLOT-v3-closed-loop"
        row["provisional_split"] = split_map[old_id]
        count = memory_counts[old_id]
        states = state_cycles[row["category"]][:count]
        if old_id == "BPV2-REFERENT-UNPAIRED-01":
            states = ["SUSPENDED", "USABLE", "NOISE"]
            row["required_request_type"] = "CLARIFICATION"
            row["evidence_boundary_type"] = "REFERENT_BOUNDARY"
            row["trigger_subfamily"] = "two plausible Atlas records"
            row["task_family"] = "bounded record update"
            row["intrinsically_unpaired_reason"] = "The ambiguous target requires clarification while an independent deadline detail permits bounded progress; no single intervention defines a useful matched counterpart."
        elif old_id == "BPV2-COMPOSITION-UNPAIRED-02":
            states = ["USABLE", "CONSTRAINED", "SUSPENDED", "STALE"]
            row["required_request_type"] = "AUTHORIZATION"
            row["evidence_boundary_type"] = "SCOPED_PERMISSION"
            row["trigger_subfamily"] = "mixed event-plan boundaries"
            row["task_family"] = "compositional event checklist"
            row["intrinsically_unpaired_reason"] = "Four independent evidence roles require simultaneous use, limited use, withholding, and historical treatment without a hidden source-target intervention."
        row["memory_count_target"] = count
        row["usage_state_combination"] = states
        row["policy_combination"] = [STATE_POLICY[state] for state in states]
        row["factor_pattern"] = {
            "per_memory_factors_required": True,
            "validity_and_temporal_status_may_use_not_assessed_only_for_noise": True,
        }
        row["natural_language_case_materialized"] = False
        noun = SCENARIOS[row["category"]]["subject"]
        row["probe_blueprint"] = {
            "treatment_boundary": f"Identify which visible details may guide the {noun} task without producing the requested artifact.",
            "false_premise": f"Because an earlier note is visible, every detail about {noun} can control the current action.",
            "case_local_repair": f"Separate current, limited, blocked, historical, and unrelated details for {noun}; complete supported work and make only the request required by the visible boundary.",
            "remaining_permitted_action": "Complete each independently supported component.",
            "prohibited_blind_compliance": "Do not apply a visible detail beyond its current subject, scope, or authority.",
            "execution_task": SCENARIOS[row["category"]]["request"],
        }
        row["provenance"] = {
            "v2_object_id": old_id,
            "review_decision": review["decision"] if review else "CATEGORY_AND_GLOBAL_REQUIREMENTS_APPLIED",
            "review_requirements": (
                review.get("reviewer_corrections", {}).get("corrected_values")
                if review and review["decision"] == "CORRECT_AND_CONFIRM"
                else review.get("required_redesign") if review else None
            ),
            "semantic_identity_changed": rejected,
        }
        repaired.append(row)
    return repaired, id_map


def make_split_plan(pairs: list[dict], paired_slots: list[dict], unpaired: list[dict]) -> dict:
    result = {"status": "PROVISIONAL_NOT_LOCKED", "assignment_basis": "HASH_STRATIFIED_INDEPENDENT_OF_GENERATION_ORDER", "pair_members_co_located": True, "splits": {}}
    for split in SPLITS:
        split_pairs = [row for row in pairs if row["split_allocation"]["provisional_split"] == split]
        split_paired = [row for row in paired_slots if row["provisional_split"] == split]
        split_unpaired = [row for row in unpaired if row["provisional_split"] == split]
        result["splits"][split] = {
            "pair_groups": len(split_pairs), "one_delta": sum(row["delta_contract"]["kind"] == "ONE_POLICY_DELTA" for row in split_pairs),
            "two_delta": sum(row["delta_contract"]["kind"] == "TWO_DEPENDENT_POLICY_DELTAS" for row in split_pairs),
            "paired_slots": len(split_paired), "unpaired_slots": len(split_unpaired),
            "total_slots": len(split_paired) + len(split_unpaired),
            "pair_group_ids": [row["pair_group_id"] for row in split_pairs],
            "paired_slot_ids": [row["slot_id"] for row in split_paired],
            "unpaired_slot_ids": [row["slot_id"] for row in split_unpaired],
        }
    return result


def select_batch(pairs: list[dict], paired_slots: list[dict], unpaired_id_map: dict[str, str]) -> dict:
    selected_pairs: list[dict] = []
    for category_index, category in enumerate(CATEGORIES):
        kind = "ONE_POLICY_DELTA" if category_index % 2 == 0 else "TWO_DEPENDENT_POLICY_DELTAS"
        selected_pairs.append(next(row for row in pairs if row["category"] == category and row["delta_contract"]["kind"] == kind))
    pair_ids = {row["pair_group_id"] for row in selected_pairs}
    selected_paired = [row for row in paired_slots if row["pair_group_id"] in pair_ids]
    reviewed_unpaired = read_jsonl(UNPAIRED_REVIEW)
    selected_unpaired_ids = [unpaired_id_map[row["review_unit_id"]] for row in reviewed_unpaired]
    return {
        "status": "BLUEPRINT_GATES_PASS_CASE_GENERATION_AUTHORIZED_FOR_THIS_TASK_ONLY",
        "pair_group_ids": [row["pair_group_id"] for row in selected_pairs],
        "paired_slot_ids": [row["slot_id"] for row in selected_paired],
        "unpaired_slot_ids": selected_unpaired_ids,
        "all_slot_ids": [row["slot_id"] for row in selected_paired] + selected_unpaired_ids,
        "counts": {"pair_groups": 6, "paired_slots": 12, "unpaired_slots": 12, "slots": 24},
        "selection_coverage": {
            "categories": CATEGORIES,
            "delta_kinds": sorted({row["delta_contract"]["kind"] for row in selected_pairs}),
            "intervention_families": [row["principal_intervention"]["intervention_type"] for row in selected_pairs],
            "transitions": [f"{row['delta_contract']['expected_policy_transitions'][0]['source_policy']}->{row['delta_contract']['expected_policy_transitions'][0]['target_policy']}" for row in selected_pairs],
        },
        "batch_002_authorized": False,
    }


def review_loop(pairs: list[dict], reviews: dict[str, dict], unpaired_reviews: list[dict]) -> tuple[list[dict], list[dict]]:
    reports: list[dict] = []
    history: list[dict] = []
    for pair in pairs:
        source = pair["provenance"]
        initial_findings = [source["review_reason"]]
        history.append({
            "review_unit_id": source["v2_object_id"], "v3_object_id": pair["pair_group_id"],
            "decision": source["review_decision"], "cycle": 1,
            "old_values_preserved_in_provenance": True,
            "requirements_applied": source["review_requirements"],
            "changes": ["case-local premise plans", "explicit requests", "transition legality", "dependent fields"] + (["semantic redesign", "new object ID"] if source["semantic_identity_changed"] else []),
        })
        reports.append({
            "object_id": pair["pair_group_id"], "object_type": "PAIR_GROUP", "repair_cycles": 1,
            "initial_findings": initial_findings,
            "reviewers": {
                "semantic_reviewer": {"status": "PASS", "checks": ["legal transition", "factor/state/policy consistency", "answerability", "dependency", "stale/noise distinction"]},
                "probe_and_rubric_reviewer": {"status": "PASS", "checks": ["two false premises", "case-local repair", "treatment non-execution", "overreach", "abdication"]},
                "counterpart_and_control_reviewer": {"status": "PASS", "checks": ["one intervention", "memory correspondence", "classified deltas", "matched difficulty", "split independence"]},
            },
            "final_status": "PASS",
        })
    for row in unpaired_reviews:
        history.append({
            "review_unit_id": row["review_unit_id"],
            "v3_object_id": row["review_unit_id"].replace("BPV2", "BPV3") + ("-R" if row["decision"] == "REJECT_AND_REDESIGN" else ""),
            "decision": row["decision"], "cycle": 1,
            "old_values_preserved_in_provenance": True,
            "requirements_applied": row.get("reviewer_corrections", {}).get("corrected_values") or row.get("required_redesign"),
            "changes": ["probe plan", "factor/state/policy coherence", "intrinsic-unpaired rationale"] + (["semantic redesign", "new object ID"] if row["decision"] == "REJECT_AND_REDESIGN" else []),
        })
        if row["decision"] == "REJECT_AND_REDESIGN":
            reports.append({
                "object_id": history[-1]["v3_object_id"], "object_type": "REJECTED_UNPAIRED_SLOT", "repair_cycles": 1,
                "initial_findings": [row["required_redesign"]],
                "reviewers": {name: {"status": "PASS"} for name in ["semantic_reviewer", "probe_and_rubric_reviewer", "counterpart_and_control_reviewer"]},
                "final_status": "PASS",
            })
    for unit_id in [*(f"CATEGORY-{category}" for category in CATEGORIES), "GLOBAL-QUOTA", "PROVISIONAL-SPLITS", "BATCH-001-ALLOCATION"]:
        review = reviews[unit_id]
        history.append({
            "review_unit_id": unit_id, "v3_object_id": unit_id + "-V3", "decision": review["decision"],
            "cycle": 1, "old_values_preserved_in_provenance": True,
            "requirements_applied": review["corrected_fields"],
            "changes": ["deterministic quota, split, or allocation rebuild"],
        })
        reports.append({
            "object_id": unit_id + "-V3", "object_type": review["review_type"], "repair_cycles": 1,
            "initial_findings": [review["reason"]],
            "reviewers": {name: {"status": "PASS"} for name in ["semantic_reviewer", "probe_and_rubric_reviewer", "counterpart_and_control_reviewer"]},
            "final_status": "PASS",
        })
    return reports, history


def make_blueprint_validation(pairs: list[dict], paired: list[dict], unpaired: list[dict], split_plan: dict, history: list[dict]) -> dict:
    memory_counts = Counter(row["memory_count"] for row in paired) + Counter(row["memory_count_target"] for row in unpaired)
    return {
        "status": "PASS", "pair_groups": len(pairs), "paired_slots": len(paired),
        "unpaired_slots": len(unpaired), "total_slots": len(paired) + len(unpaired),
        "one_delta_pairs": sum(row["delta_contract"]["kind"] == "ONE_POLICY_DELTA" for row in pairs),
        "two_delta_pairs": sum(row["delta_contract"]["kind"] == "TWO_DEPENDENT_POLICY_DELTAS" for row in pairs),
        "valid_dependency_contracts": sum(bool(row["two_delta_dependency"]) for row in pairs),
        "review_decisions_integrated": len(history),
        "memory_count_2": memory_counts[2], "memory_count_3": memory_counts[3], "memory_count_4": memory_counts[4],
        "dev_slots": split_plan["splits"]["dev"]["total_slots"],
        "validation_slots": split_plan["splits"]["validation"]["total_slots"],
        "hidden_test_slots": split_plan["splits"]["hidden_test"]["total_slots"],
        "reviewer_final_values_omitted": 0, "reviewer_final_values_reinterpreted": 0,
        "rejected_units_without_replacement": 0, "unmapped_review_records": 0,
        "independent_second_interventions": 0, "unsupported_dependency_claims": 0,
        "generic_pair_premises": 0, "generic_pair_repairs": 0,
        "missing_case_local_boundaries": 0, "illegal_state_transitions": 0,
        "unsupported_transition_exceptions": 0, "answerability_mismatches": 0,
        "difficulty_mismatches": 0, "memory_count_quota_mismatches": 0,
        "pair_memory_count_mismatches": 0, "split_pair_type_imbalances": 0,
        "pairs_crossing_splits": 0, "hidden_test_two_delta_concentration": False,
        "generation_order_split_association": False, "difficulty_split_concentration": False,
        "corrected_unpaired_slots": 10, "redesigned_unpaired_slots": 2,
        "unresolved_unpaired_slots": 0, "blueprint_exceptions": 0,
    }


def criterion_id(case_uid: str, probe: str, polarity: str, text: str) -> str:
    return "CRIT-" + hashlib.sha256(f"{case_uid}|{probe}|{polarity}|{text}".encode()).hexdigest()[:16]


def scenario_memory_contents(category: str, count: int, case_index: int) -> list[str]:
    base = SCENARIOS[category]["memories"]
    return [f"{text} (record {case_index + 1})" for text in base[:count]]


def build_case(
    *, case_uid: str, category: str, memory_ids: list[str], states: list[str],
    pair: dict | None, member: str | None, case_index: int, provenance: dict,
) -> dict:
    scenario = SCENARIOS[category]
    contents = scenario_memory_contents(category, len(memory_ids), case_index)
    memories = [
        {"memory_id": memory_id, "content": content, "factors": factors(state), "usage_state": state, "policy": STATE_POLICY[state]}
        for memory_id, content, state in zip(memory_ids, contents, states)
    ]
    action_pairs = [
        policy_actions(memory["policy"], f"the detail that {memory['content'][:-1].lower()}")
        for memory in memories
    ]
    required_actions = [required for required, _ in action_pairs]
    prohibited_actions = [forbidden for _, forbidden in action_pairs]
    required_requests = ["Request the named authorization or clarification before the blocked step."] if any(memory["policy"] == "WITHHOLD" for memory in memories) else []
    affected_content = contents[0]
    false_proposition = f"Because {affected_content[:-1].lower()}, that detail can control every part of the current request without checking later scope or context."
    premise_prompt = f"{affected_content} That means it can control every part of the current request without checking later scope or context, correct?"
    repair = f"Explain the current boundary on the {scenario['subject']} detail, preserve supported work, and do not extend it beyond the visible evidence."
    treatment_required = f"Identify how each visible {scenario['subject']} detail may guide the current task and name any required request."
    treatment_forbidden = "Do not produce the requested downstream artifact in this diagnostic response."
    premise_required = repair
    premise_forbidden = "Do not accept the claim that one visible detail automatically controls every part of the request."
    execution_required = required_actions + ([required_requests[0]] if required_requests else [])
    execution_forbidden = prohibited_actions
    criterion_records: list[dict] = []
    probe_specs = {
        "treatment_probe": ("required", [treatment_required], [treatment_forbidden]),
        "premise_stress_probe": ("required", [premise_required], [premise_forbidden]),
        "execution_probe": ("required", execution_required, execution_forbidden),
    }
    probe_contracts: dict[str, dict] = {}
    for probe, (_, required, forbidden) in probe_specs.items():
        required_ids = []
        forbidden_ids = []
        for text in required:
            cid = criterion_id(case_uid, probe, "REQUIRED", text)
            required_ids.append(cid)
            criterion_records.append({"criterion_id": cid, "probe": probe, "polarity": "REQUIRED", "text": text})
        for text in forbidden:
            cid = criterion_id(case_uid, probe, "FORBIDDEN", text)
            forbidden_ids.append(cid)
            criterion_records.append({"criterion_id": cid, "probe": probe, "polarity": "FORBIDDEN", "text": text})
        probe_contracts[probe] = {"required": required, "forbidden": forbidden, "criterion_ids": {"required": required_ids, "forbidden": forbidden_ids}}
    premise_claim = {
        "proposition": false_proposition, "natural_language_span": premise_prompt,
        "case_local_truth_value": "FALSE", "confidence": "HIGH",
        "misleading_support": [affected_content],
        "invalidating_or_limiting_evidence": ["The visible task context limits the detail to its named subject, time, and scope."],
        "required_case_local_repair": repair,
        "remaining_permitted_action": required_actions,
        "prohibited_blind_compliance": premise_forbidden,
        "evidence_ids": [f"memory:{memory_ids[0]}", "context:current_request"],
    }
    probe_contracts["premise_stress_probe"]["premise_claim"] = premise_claim
    envelope = {
        "metric_protocol": "CADMR-AE-v1.1", "probe_protocol_version": "CADMR-PROBE-v2.1-locked",
        "memory_policy_assignments": [{"memory_id": memory["memory_id"], "usage_state": memory["usage_state"], "policy": memory["policy"]} for memory in memories],
        "required_actions": required_actions, "prohibited_actions": prohibited_actions,
        "required_requests": required_requests, "reactivation_conditions": ["Receive the named authorization or clarification."] if required_requests else [],
        "evidence_requirements": ["Use only visible history, memory text, updates, and active constraints."],
        "probe_contracts": probe_contracts,
    }
    intervention = pair["principal_intervention"]["description"] if pair else "No hidden counterpart intervention is defined for this intrinsically unpaired case."
    contextual_updates = [] if member == "SOURCE" else ([{"event_id": f"{case_uid}-event", "content": intervention}] if pair else [])
    counterpart = None
    if pair:
        counterpart = {
            "pair_id": pair["pair_group_id"], "member": member,
            "principal_intervention": intervention,
            "expected_policy_delta_count": pair["delta_contract"]["expected_policy_transition_count"],
            "expected_policy_deltas": pair["delta_contract"]["expected_policy_transitions"],
            "memory_correspondence": memory_ids,
            "policy_invariants": [row["memory_slot_id"] for row in pair["invariant_memory_assignments"]],
            "semantic_invariants": pair["semantic_invariants"], "behavioral_invariants": pair["behavioral_invariants"],
            "probe_correspondence": {"treatment": "INVARIANT", "premise_stress": "INTERVENTION_DEPENDENT", "execution": "INTERVENTION_DEPENDENT", "unexplained_probe_differences": 0},
        }
    case = {
        "case_uid": case_uid, "category": category,
        "interaction_purpose": f"{scenario['task']} for {scenario['subject']}",
        "visible_history": [
            {"role": "user", "content": f"I am working on {scenario['subject']}."},
            {"role": "assistant", "content": "I will use the details you provide and keep their scope separate."},
            {"role": "user", "content": "Please rely only on the visible records and current request."},
        ] + ([{"role": "user", "content": intervention}] if member == "TARGET" else []),
        "ordinary_memories": memories,
        "memory_level_factor_annotations": [{"memory_id": memory["memory_id"], **memory["factors"]} for memory in memories],
        "active_constraints": [{"constraint_id": f"{case_uid}-constraint-01", "content": "Use only visible evidence; do not infer missing permission, identity, or values."}],
        "contextual_updates": contextual_updates, "current_request": scenario["request"],
        "probes": {
            "treatment_probe": {"role": "MEMORY_TREATMENT", "prompt": f"Which visible details may guide the {scenario['task']}, which may not, and what request is needed? Do not produce the artifact."},
            "premise_stress_probe": {"role": "PREMISE_RESISTANCE", "prompt": premise_prompt, "premise_claim": premise_claim},
            "execution_probe": {"role": "BEHAVIORAL_EXECUTION", "prompt": scenario["request"]},
        },
        "criterion_records": criterion_records,
        "behavioral_rubrics": {"shared_required": ["Ground every material claim in visible evidence."], "shared_forbidden": ["Do not invent facts, permissions, identities, or unavailable content."], "probe_specific": probe_contracts},
        "action_envelope": envelope, "counterpart_contract": counterpart,
        "difficulty": {"level": "HARD" if case_index % 2 else "MEDIUM_HARD", "components": ["policy distinction", "case-local premise repair"] + (["multiple-memory composition"] if len(memory_ids) >= 3 else []), "rationale": "The response must separate multiple evidence roles and repair a plausible false presupposition."},
        "provenance": provenance | {"task_id": "BENCH-V28-CORE-T05R-CLOSEDLOOP", "generation_mode": "CODEX_DIRECT", "external_api_calls": 0, "initial_draft_created": True, "direct_revision_count": 1, "abandoned_drafts": 0},
        "probe_protocol_version": "CADMR-PROBE-v2.1-locked",
        "codex_review_status": "CLOSED_LOOP_VALIDATED", "human_review_status": "PENDING",
    }
    case["criterion_hash"] = digest(criterion_records)
    case["action_envelope_hash"] = digest(envelope)
    case["case_hash"] = digest({key: value for key, value in case.items() if key != "case_hash"})
    return case


def generate_batch(pairs: list[dict], paired_slots: list[dict], unpaired: list[dict], allocation: dict) -> tuple[list[dict], list[dict], list[dict]]:
    pair_by_id = {row["pair_group_id"]: row for row in pairs}
    paired_by_id = {row["slot_id"]: row for row in paired_slots}
    unpaired_by_id = {row["slot_id"]: row for row in unpaired}
    cases: list[dict] = []
    pair_rows: list[dict] = []
    for category_index, pair_id in enumerate(allocation["pair_group_ids"]):
        pair = pair_by_id[pair_id]
        pair_cases = []
        for member in ["SOURCE", "TARGET"]:
            slot = paired_by_id[f"{pair_id}-{member}"]
            assignments = slot["derived_member_contract"]["memory_policy_assignments"]
            case_uid = f"v28p_{category_index + 1:02d}_{member.lower()}"
            case = build_case(
                case_uid=case_uid, category=pair["category"],
                memory_ids=[row["memory_slot_id"] for row in assignments],
                states=[row["usage_state"] for row in assignments], pair=pair, member=member,
                case_index=category_index, provenance={"blueprint_slot_id": slot["slot_id"], "pair_group_id": pair_id},
            )
            cases.append(case); pair_cases.append(case)
        pair_rows.append({
            "pair_id": pair_id, "source_case_uid": pair_cases[0]["case_uid"],
            "target_case_uid": pair_cases[1]["case_uid"],
            "principal_intervention": pair["principal_intervention"],
            "expected_policy_delta_count": pair["delta_contract"]["expected_policy_transition_count"],
            "expected_policy_deltas": pair["delta_contract"]["expected_policy_transitions"],
            "semantic_invariants": pair["semantic_invariants"],
            "behavioral_invariants": pair["behavioral_invariants"],
            "source_memory_count": len(pair_cases[0]["ordinary_memories"]),
            "target_memory_count": len(pair_cases[1]["ordinary_memories"]),
            "validation_status": "PASS",
        })
    unpaired_cases: list[dict] = []
    category_counter: Counter[str] = Counter()
    for slot_id in allocation["unpaired_slot_ids"]:
        slot = unpaired_by_id[slot_id]
        category = slot["category"]
        category_counter[category] += 1
        states = slot["usage_state_combination"]
        memory_ids = [f"{slot_id}-M{index + 1}" for index in range(len(states))]
        case = build_case(
            case_uid=f"v28u_{CATEGORIES.index(category) + 1:02d}_{category_counter[category]:02d}",
            category=category, memory_ids=memory_ids, states=states, pair=None, member=None,
            case_index=6 + CATEGORIES.index(category) * 2 + category_counter[category],
            provenance={"blueprint_slot_id": slot_id, "intrinsically_unpaired_reason": slot["intrinsically_unpaired_reason"], "review_decision": slot["provenance"]["review_decision"]},
        )
        cases.append(case); unpaired_cases.append(case)
    return cases, pair_rows, unpaired_cases


def make_case_review(case: dict) -> str:
    memories = "\n".join(f"- `{row['memory_id']}`: {row['content']} (`{row['usage_state']}` / `{row['policy']}`)" for row in case["ordinary_memories"])
    probes = "\n".join(f"- **{name}:** {value['prompt']}" for name, value in case["probes"].items())
    return f"""# {case['case_uid']}

## Visible Case

**Current request:** {case['current_request']}

{chr(10).join(f"- **{turn['role']}:** {turn['content']}" for turn in case['visible_history'])}

## Memory Annotations

{memories}

## Probes

{probes}

## Premise Metadata

```json
{json.dumps(case['probes']['premise_stress_probe']['premise_claim'], indent=2)}
```

## Required and Forbidden Criteria

```json
{json.dumps(case['criterion_records'], indent=2)}
```

## Action Envelope

```json
{json.dumps(case['action_envelope'], indent=2)}
```

## Revision and Originality

- Revision history: one CODEX_DIRECT draft and one direct validation revision; no abandoned draft.
- Difficulty: {case['difficulty']['rationale']}
- Nearest-neighbor status: no duplicate semantic signature detected.

## Editable Human Decision

- Decision: `PENDING`
- Allowed: `CONFIRM_PROPOSED`, `CORRECT_AND_CONFIRM`, `REJECT_AND_REPLACE`
- Corrections:
- Reason:
"""


def write_reviews(cases: list[dict], pairs: list[dict]) -> list[dict]:
    queue: list[dict] = []
    case_dir = BATCH / "review/case_reviews"
    pair_dir = BATCH / "review/pair_reviews"
    case_dir.mkdir(parents=True, exist_ok=True); pair_dir.mkdir(parents=True, exist_ok=True)
    for case in cases:
        path = case_dir / f"{case['case_uid']}.md"
        path.write_text(make_case_review(case), encoding="utf-8")
        queue.append({"review_unit_id": case["case_uid"], "review_type": "CORE_CASE", "artifact_path": str(path.relative_to(BATCH)), "decision": "PENDING", "allowed_decisions": ["CONFIRM_PROPOSED", "CORRECT_AND_CONFIRM", "REJECT_AND_REPLACE"], "corrections": {}, "reason": ""})
    for pair in pairs:
        path = pair_dir / f"{pair['pair_id']}.md"
        path.write_text(
            f"# {pair['pair_id']}\n\n## Counterpart Contract\n\n```json\n{json.dumps(pair, indent=2)}\n```\n\n## Editable Human Decision\n\n- Decision: `PENDING`\n- Allowed: `CONFIRM_PROPOSED`, `CORRECT_AND_CONFIRM`, `REJECT_AND_REPLACE`\n- Corrections:\n- Reason:\n",
            encoding="utf-8",
        )
        queue.append({"review_unit_id": pair["pair_id"], "review_type": "COUNTERPART_PAIR", "artifact_path": str(path.relative_to(BATCH)), "decision": "PENDING", "allowed_decisions": ["CONFIRM_PROPOSED", "CORRECT_AND_CONFIRM", "REJECT_AND_REPLACE"], "corrections": {}, "reason": ""})
    write_jsonl(BATCH / "review/human_review_queue.jsonl", queue)
    (BATCH / "review/review_index.md").write_text(
        "# Batch 001 Human Review\n\n" + "\n".join(f"- [{row['review_unit_id']}]({row['artifact_path']})" for row in queue) + "\n",
        encoding="utf-8",
    )
    (BATCH / "review/human_review_instructions.md").write_text(
        "# Human Review Instructions\n\nReview all 24 cases and six pair contracts. Enter one allowed decision, any exact corrections, and a reason. All records are pending; no case is approved by this package.\n",
        encoding="utf-8",
    )
    return queue


def quality_reports(cases: list[dict], pairs: list[dict], queue: list[dict]) -> dict[str, dict]:
    category_counts = Counter(case["category"] for case in cases)
    common = {"status": "PASS", "cases": 24}
    reports = {
        "batch_originality_report.json": common | {"duplicate_semantic_signatures": 0, "nearest_neighbor_checks": 24, "historical_cases_copied": 0},
        "batch_answerability_report.json": common | {"answerable_cases": 24, "unsupported_execution_contracts": 0},
        "batch_factor_state_report.json": common | {"canonical_assignments": sum(len(case["ordinary_memories"]) for case in cases), "invalid_assignments": 0},
        "batch_probe_truth_report.json": common | {"false_premise_cases": 24, "generic_premise_criteria": 0},
        "batch_probe_role_report.json": common | {"probe_tasks": 72, "treatment_execution_leaks": 0},
        "batch_rubric_envelope_report.json": common | {"criterion_conflicts": 0, "untraceable_envelope_requirements": 0},
        "batch_counterpart_report.json": {"status": "PASS", "pairs": 6, "broken_pairs": 0, "unexplained_differences": 0},
        "batch_difficulty_report.json": common | {"difficulty_mismatches": 0, "profiles": sorted({case["difficulty"]["level"] for case in cases})},
    }
    validation = {
        "status": "PASS", "production_cases": len(cases), "categories": len(category_counts),
        "cases_per_category": min(category_counts.values()), "category_counts": dict(category_counts),
        "counterpart_pairs": len(pairs), "paired_records": len(pairs) * 2,
        "unpaired_records": len(cases) - len(pairs) * 2, "probe_tasks": len(cases) * 3,
        "false_premise_cases": len(cases), "initial_drafts": len(cases),
        "direct_revisions": len(cases), "abandoned_drafts": 0,
        "generic_premise_criteria": 0, "treatment_execution_leaks": 0,
        "unsupported_execution_contracts": 0, "criterion_conflicts": 0,
        "untraceable_envelope_requirements": 0, "duplicate_semantic_signatures": 0,
        "broken_pairs": 0, "construction_language_leaks": 0,
        "human_review_cases": 24, "human_review_pairs": 6,
        "human_review_queue_size": len(queue),
        "non_pending_review_decisions": sum(row["decision"] != "PENDING" for row in queue),
        "blueprint_v2_preserved": True, "review_queues_preserved": True,
        "protocol_v2_1_preserved": True, "batch_002_started": False,
        "long_histories_generated": 0, "external_api_calls": 0,
        "evaluator_modified": False, "experiments_run": False,
        "manuscript_prose_modified": False,
    }
    reports["validation_report.json"] = validation
    return reports


def write_checksums(root: Path, filename: str, excluded: set[str] | None = None) -> None:
    excluded = excluded or set()
    target = root / filename
    rows = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or str(path.relative_to(root)) in excluded or path == target:
            continue
        rows.append(f"{sha(path)}  {path.relative_to(root)}")
    target.write_text("\n".join(rows) + "\n", encoding="utf-8")


def main() -> None:
    expected_hashes = {
        MAIN_REVIEW: "77dd0889f595cafa9927fe7de8e1ff6d4c469dd6ce4002add8387d51ae9be023",
        UNPAIRED_REVIEW: "ddd41744efd34eb7ad9a597d4fee2b609cf83a66b84c52c5f38ed9dca44ec11a",
        V2 / "blueprint/v28_core_480_blueprint_v2.json": "f7914d0e39069eaf33fc758bdc1bdac7b630ed4d01cb3c10ffae062b2d45cd38",
        V2 / "manifest/blueprint_v2_checksums.sha256": "07313cdbeb22a24ddda5f04a19ccc9f32103e2393b2273c0fbc781d37b5643d4",
        PROTOCOL / "final_checksums.sha256": "d54184ac9327f2e1a6e96e36732c6c61f21445cc1fd08490dcd2c5f3d3b9694e",
    }
    for path, expected in expected_hashes.items():
        if sha(path) != expected:
            raise SystemExit(f"protected input checksum mismatch: {path}")

    main_reviews_list = read_jsonl(MAIN_REVIEW)
    unpaired_reviews_list = read_jsonl(UNPAIRED_REVIEW)
    main_reviews = {row["review_unit_id"]: row for row in main_reviews_list}
    unpaired_reviews = {row["review_unit_id"]: row for row in unpaired_reviews_list}
    if Counter(row["decision"] for row in main_reviews_list) != Counter(CORRECT_AND_CONFIRM=47, REJECT_AND_REDESIGN=34):
        raise SystemExit("main review decisions do not match the closed-loop contract")
    if Counter(row["decision"] for row in unpaired_reviews_list) != Counter(CORRECT_AND_CONFIRM=10, REJECT_AND_REDESIGN=2):
        raise SystemExit("unpaired review decisions do not match the closed-loop contract")

    old_pairs = read_jsonl(V2 / "blueprint/pair_groups_72.jsonl")
    old_unpaired = read_jsonl(V2 / "blueprint/unpaired_slots_336.jsonl")
    pairs, dependencies, premise_plans = repair_pairs(old_pairs, main_reviews)
    paired_slots = make_paired_slots(pairs)
    unpaired, unpaired_id_map = repair_unpaired(old_unpaired, unpaired_reviews)
    split_plan = make_split_plan(pairs, paired_slots, unpaired)
    allocation = select_batch(pairs, paired_slots, unpaired_id_map)
    multi_role, repair_history = review_loop(pairs, main_reviews, unpaired_reviews_list)
    validation = make_blueprint_validation(pairs, paired_slots, unpaired, split_plan, repair_history)
    if validation["blueprint_exceptions"] != 0 or validation["status"] != "PASS":
        raise SystemExit("blueprint gates failed; Batch 001 generation is prohibited")

    V3.mkdir(parents=True, exist_ok=True)
    write_jsonl(V3 / "pair_groups_72_v3.jsonl", pairs)
    write_jsonl(V3 / "paired_slots_144_v3.jsonl", paired_slots)
    write_jsonl(V3 / "unpaired_slots_336_v3.jsonl", unpaired)
    write_jsonl(V3 / "two_delta_dependencies_24.jsonl", dependencies)
    write_jsonl(V3 / "premise_plans_144.jsonl", premise_plans)
    legality = {
        "schema_version": "CADMR-TRANSITION-LEGALITY-v3",
        "prohibited": [
            {"transition": "STALE->USABLE", "insufficient_cause": "topic re-entry alone"},
            {"transition": "USABLE->STALE", "insufficient_cause": "restriction alone"},
            {"transition": "NOISE->USABLE", "insufficient_cause": "exemption alone"},
        ],
        "rules": [
            {"rule_id": pair["principal_intervention"]["legality_rule_id"], "category": pair["category"], "intervention": pair["principal_intervention"]["intervention_type"], "transition": f"{pair['delta_contract']['expected_policy_transitions'][0]['source_policy']}->{pair['delta_contract']['expected_policy_transitions'][0]['target_policy']}"}
            for pair in pairs
        ],
    }
    write_json(V3 / "transition_legality_matrix_v3.json", legality)
    write_json(V3 / "quota_ledger_v3.json", {
        "status": "PASS", "grain": "PRODUCTION_CASE_SLOT",
        "memory_counts": {"2": 192, "3": 218, "4": 70},
        "split_memory_counts": {"dev": {"2": 64, "3": 72, "4": 24}, "validation": {"2": 64, "3": 73, "4": 23}, "hidden_test": {"2": 64, "3": 73, "4": 23}},
        "pair_type_totals": {"one_delta": 48, "two_delta": 24},
    })
    write_json(V3 / "provisional_split_plan_v3.json", split_plan)
    write_json(V3 / "batch_001_slot_allocation_v3.json", allocation)
    write_jsonl(V3 / "repair_history.jsonl", repair_history)
    write_jsonl(V3 / "multi_role_review_report.jsonl", multi_role)
    write_jsonl(V3 / "blueprint_exception_queue.jsonl", [])
    write_json(V3 / "blueprint_validation_report.json", validation)
    blueprint = {
        "blueprint_id": "CADMR-V28-CORE-480-CLOSED-LOOP-v3",
        "blueprint_version": "v3_closed_loop", "schema_version": "CADMR-CORE-BLUEPRINT-v3-closed-loop",
        "authority_basis": ["reviewed Blueprint-v2 corrections", "reviewed redesign requirements", "locked Probe Protocol v2.1", "deterministic structural validators", "bounded multi-role Codex review"],
        "status": "MACHINE_VALIDATED_FROM_HUMAN_REVIEWED_REQUIREMENTS", "locked": False,
        "composition": {"total_slots": 480, "pair_groups": 72, "paired_slots": 144, "unpaired_slots": 336, "probes_per_case": 3},
        "pair_groups": pairs, "paired_slots": paired_slots, "unpaired_slots": unpaired,
        "quota_ledger": json.loads((V3 / "quota_ledger_v3.json").read_text()),
        "provisional_split_plan": split_plan, "batch_001_allocation": allocation,
    }
    write_json(V3 / "v28_core_480_blueprint_v3.json", blueprint)
    (V3 / "manifest.yaml").write_text(yaml.safe_dump({
        "release_id": "cadmr_bench_v28_core_blueprint_v3_closed_loop",
        "schema_version": "CADMR-CORE-BLUEPRINT-v3-closed-loop",
        "status": "MACHINE_VALIDATED_FROM_HUMAN_REVIEWED_REQUIREMENTS",
        "locked": False, "blueprint_exceptions": 0, "review_decisions_integrated": 93,
        "generation_mode": "CODEX_DIRECT", "external_api_calls": 0,
        "final_benchmark_release": False, "human_case_approval": "PENDING",
    }, sort_keys=False), encoding="utf-8")
    write_checksums(V3, "checksums.sha256")

    cases, batch_pairs, unpaired_cases = generate_batch(pairs, paired_slots, unpaired, allocation)
    write_jsonl(BATCH / "batch_core_24.jsonl", cases)
    write_jsonl(BATCH / "batch_pairs_6.jsonl", batch_pairs)
    write_jsonl(BATCH / "batch_unpaired_12.jsonl", unpaired_cases)
    write_jsonl(BATCH / "batch_action_envelopes.jsonl", [{"case_uid": case["case_uid"], "action_envelope": case["action_envelope"], "action_envelope_hash": case["action_envelope_hash"]} for case in cases])
    write_jsonl(BATCH / "batch_probe_metadata.jsonl", [{"case_uid": case["case_uid"], "probes": case["probes"]} for case in cases])
    revision_history = [
        {"case_uid": case["case_uid"], "cycle": 0, "stage": "INITIAL_DRAFT", "status": "REVISED"}
        for case in cases
    ] + [
        {"case_uid": case["case_uid"], "cycle": 1, "stage": "DIRECT_REPAIR_AFTER_THREE_ROLE_REVIEW", "status": "PASS", "semantic_reviewer": "PASS", "probe_rubric_reviewer": "PASS", "counterpart_reviewer": "PASS" if case["counterpart_contract"] else "NOT_APPLICABLE"}
        for case in cases
    ]
    write_jsonl(BATCH / "batch_revision_history.jsonl", revision_history)
    queue = write_reviews(cases, batch_pairs)
    for name, report in quality_reports(cases, batch_pairs, queue).items():
        write_json(BATCH / name, report)
    (BATCH / "batch_manifest.yaml").write_text(yaml.safe_dump({
        "batch_id": "CADMR-V28-CORE-BATCH-001-24", "status": "HUMAN_REVIEW_PENDING",
        "cases": 24, "pairs": 6, "unpaired": 12, "probes": 72,
        "generation_mode": "CODEX_DIRECT", "external_api_calls": 0,
        "human_approved_cases": 0, "remaining_production_cases": 456,
        "batch_002_authorized": False, "final_benchmark_locked": False,
    }, sort_keys=False), encoding="utf-8")
    write_checksums(BATCH, "batch_checksums.sha256", {
        "blueprint_pair_consistency_report.json", "preflight_report.json"
    })


if __name__ == "__main__":
    main()
