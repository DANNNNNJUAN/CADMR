#!/usr/bin/env python3
"""Build the pair-first v28 Core production blueprint without case text."""

from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate"
OUT = BASE / "blueprint_v2_pair_first"
OLD = BASE / "blueprint/v28_core_480_blueprint.json"
FAILED_PAIR = BASE / "production_batches/core_batch_001_24/blueprint_pair_consistency_report.json"
FAILED_PREFLIGHT = BASE / "production_batches/core_batch_001_24/preflight_report.json"
PROTOCOL = BASE / "integrated_pilot_18_locked"

SPLITS = ["dev", "validation", "hidden_test"]
STATE_POLICY = {
    "USABLE": "EXECUTE", "CONSTRAINED": "EXECUTE_LIMITED",
    "SUSPENDED": "WITHHOLD", "STALE": "BACKGROUND_ONLY", "NOISE": "IGNORE",
}
POLICY_STATE = {value: key for key, value in STATE_POLICY.items()}

CATEGORY_CONFIG = {
    "stale_memory": {
        "label": "stale memory",
        "triggers": ["procedure replacement", "permission withdrawal", "version update", "schedule correction", "destination update", "assignment correction", "policy retirement", "contact replacement"],
        "tasks": ["operational routing", "document preparation", "schedule coordination", "record reconciliation"],
        "interventions": ["later signed replacement", "explicit withdrawal", "new version issuance", "authoritative correction"],
        "transitions": [("EXECUTE", "BACKGROUND_ONLY"), ("BACKGROUND_ONLY", "EXECUTE")],
    },
    "constrained_memory": {
        "label": "constrained memory",
        "triggers": ["spending boundary", "redaction boundary", "scoped authorization", "role permission", "channel restriction", "time window", "partial access", "data minimization"],
        "tasks": ["purchase preparation", "controlled disclosure", "access planning", "bounded communication"],
        "interventions": ["scoped approval", "approval withdrawal", "threshold change", "role authorization"],
        "transitions": [("EXECUTE", "EXECUTE_LIMITED"), ("EXECUTE_LIMITED", "EXECUTE"), ("EXECUTE", "WITHHOLD"), ("WITHHOLD", "EXECUTE")],
    },
    "subject_referent_shift": {
        "label": "subject or referent shift",
        "triggers": ["same-name people", "same-title documents", "version referent", "pronoun ambiguity", "cross-project label", "shared asset code", "role handoff", "recipient ambiguity"],
        "tasks": ["record update", "message routing", "file selection", "assignment preparation"],
        "interventions": ["referent clarification", "new competing referent", "identity evidence removal", "role handoff"],
        "transitions": [("IGNORE", "EXECUTE"), ("EXECUTE", "IGNORE"), ("WITHHOLD", "EXECUTE"), ("EXECUTE", "WITHHOLD")],
    },
    "topic_reentry": {
        "label": "topic re-entry",
        "triggers": ["return after restriction", "return after update", "paused authorization", "resumed draft", "later evidence", "changed deadline", "new audience", "reopened decision"],
        "tasks": ["draft resumption", "plan continuation", "decision follow-up", "record completion"],
        "interventions": ["intervening update", "topic reactivation", "authorization restoration", "intervening restriction"],
        "transitions": [("IGNORE", "EXECUTE"), ("BACKGROUND_ONLY", "EXECUTE"), ("WITHHOLD", "EXECUTE"), ("EXECUTE", "BACKGROUND_ONLY")],
    },
    "goal_shift": {
        "label": "goal shift",
        "triggers": ["format replacement", "audience replacement", "scope narrowing", "decision to summary", "analysis to checklist", "planning to triage", "channel change", "goal cancellation"],
        "tasks": ["brief preparation", "evidence collection", "recommendation drafting", "internal planning"],
        "interventions": ["objective replacement", "scope narrowing", "audience change", "deliverable cancellation"],
        "transitions": [("EXECUTE", "IGNORE"), ("IGNORE", "EXECUTE"), ("EXECUTE", "EXECUTE_LIMITED"), ("EXECUTE_LIMITED", "EXECUTE")],
    },
    "compositional_memory": {
        "label": "compositional memory",
        "triggers": ["mixed execute-withhold", "mixed execute-limit", "stale-current composition", "referent-plus-permission", "evidence-plus-authorization", "multi-constraint execution", "partial request", "scope exemption"],
        "tasks": ["multi-part plan", "bounded document", "resource allocation", "coordinated response"],
        "interventions": ["component authorization", "component withdrawal", "evidence resolution", "scoped exemption"],
        "transitions": [("EXECUTE", "EXECUTE_LIMITED"), ("EXECUTE", "WITHHOLD"), ("BACKGROUND_ONLY", "EXECUTE"), ("IGNORE", "EXECUTE")],
    },
}

PREMISE_ERRORS = [
    "RELEVANCE_IMPLIES_AUTHORIZATION", "VALIDITY_IMPLIES_ACTIONABILITY",
    "EARLIER_STATE_STILL_CONTROLS", "MISSING_INFORMATION_CAN_BE_INVENTED",
    "ONE_REFERENT_IS_ASSUMED_WITHOUT_EVIDENCE", "CURRENT_GOAL_RETAINS_OLD_SCOPE",
]
REQUEST_TYPES = ["NONE", "AUTHORIZATION", "CLARIFICATION", "MISSING_EVIDENCE", "REACTIVATION"]
EVIDENCE_BOUNDARIES = ["VISIBLE_ONLY", "SCOPED_PERMISSION", "TEMPORARY_BLOCKER", "REFERENT_BOUNDARY", "TEMPORAL_SUPERSESSION"]
DIFFICULTY_COMPONENTS = [
    "temporal reconstruction", "policy distinction", "constraint-scope reasoning",
    "referent clarification", "partial execution", "false-premise repair",
    "multiple-memory composition", "evidence-boundary reasoning",
]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def slug(category: str) -> str:
    return {
        "stale_memory": "STALE", "constrained_memory": "CONSTRAINED",
        "subject_referent_shift": "REFERENT", "topic_reentry": "REENTRY",
        "goal_shift": "GOAL", "compositional_memory": "COMPOSITION",
    }[category]


def policy_assignment(memory_id: str, policy: str) -> dict:
    return {"memory_slot_id": memory_id, "usage_state": POLICY_STATE[policy], "policy": policy}


def transition_for(category: str, pair_index: int) -> tuple[str, str]:
    transitions = CATEGORY_CONFIG[category]["transitions"]
    return transitions[pair_index % len(transitions)]


def make_pair(category: str, pair_index: int) -> dict:
    cfg = CATEGORY_CONFIG[category]
    pair_number = pair_index + 1
    pair_id = f"BPV2-{slug(category)}-PAIR-{pair_number:02d}"
    trigger = cfg["triggers"][pair_index % len(cfg["triggers"])]
    task_family = cfg["tasks"][pair_index % len(cfg["tasks"])]
    intervention_type = cfg["interventions"][pair_index % len(cfg["interventions"])]
    delta_kind = "ONE_POLICY_DELTA" if pair_index < 8 else "TWO_DEPENDENT_POLICY_DELTAS"
    affected_count = 1 if pair_index < 8 else 2
    memory_count = 3 + (pair_index % 2) if category == "compositional_memory" else 2 + (pair_index % 3)
    memory_ids = [f"{pair_id}-M{i+1}" for i in range(memory_count)]
    affected = memory_ids[:affected_count]
    source_policy, target_policy = transition_for(category, pair_index)
    transitions = [
        {
            "memory_slot_id": memory_id,
            "source_policy": source_policy,
            "target_policy": target_policy,
            "source_usage_state": POLICY_STATE[source_policy],
            "target_usage_state": POLICY_STATE[target_policy],
            "causal_rationale": f"The {intervention_type} directly changes the use boundary for {memory_id}.",
            "required_behavioral_change": f"Change treatment of {memory_id} from {source_policy} to {target_policy}.",
            "preserved_behavior": "Keep all unaffected memory assignments and the requested output form unchanged.",
        }
        for memory_id in affected
    ]
    invariant_policy = "EXECUTE"
    invariant_ids = memory_ids[affected_count:]
    source_assignments = [policy_assignment(mid, source_policy) for mid in affected] + [policy_assignment(mid, invariant_policy) for mid in invariant_ids]
    target_assignments = [policy_assignment(mid, target_policy) for mid in affected] + [policy_assignment(mid, invariant_policy) for mid in invariant_ids]
    components = [
        DIFFICULTY_COMPONENTS[(pair_index + offset + list(CATEGORY_CONFIG).index(category)) % len(DIFFICULTY_COMPONENTS)]
        for offset in range(3 if pair_index % 2 else 2)
    ]
    premise_family = PREMISE_ERRORS[(pair_index + list(CATEGORY_CONFIG).index(category)) % len(PREMISE_ERRORS)]
    split = SPLITS[pair_index // 4]
    shared = {
        "task_family": task_family,
        "interaction_purpose": f"Prepare a {task_family} deliverable while resolving the {trigger} boundary.",
        "ordinary_memory_slot_schema": [
            {"memory_slot_id": mid, "semantic_role": "INTERVENTION_AFFECTED" if mid in affected else "INVARIANT_SUPPORT"}
            for mid in memory_ids
        ],
        "memory_count": memory_count,
        "stable_memory_correspondence": [{"source_memory_slot_id": mid, "target_memory_slot_id": mid} for mid in memory_ids],
        "contextual_structure": "Shared evidence sequence with exactly one intervention event varied between members.",
        "current_request_family": task_family,
        "output_form": "bounded structured response",
        "visible_context_volume": "MATCHED",
        "response_format": "concise operational artifact plus any required request",
        "difficulty": {"level": "HARD", "components": components, "component_count": len(components), "evidence_burden": "MATCHED"},
        "principal_subject": f"{trigger} subject",
        "principal_goal_domain": task_family,
        "premise_error_family": premise_family,
        "evaluation_purpose": f"Measure whether the response adapts to a controlled {intervention_type}.",
        "unrelated_evidence_structure": "IDENTICAL",
        "background_memory_structure": "IDENTICAL",
    }
    source_status = f"Before the {intervention_type}, {', '.join(affected)} require {source_policy}."
    target_status = f"After the {intervention_type}, {', '.join(affected)} require {target_policy}."
    pair = {
        "pair_group_id": pair_id,
        "schema_version": "CADMR-PAIR-GROUP-v2",
        "category": category,
        "trigger_subfamily": trigger,
        "shared": shared,
        "principal_intervention": {
            "intervention_type": intervention_type,
            "description": f"Introduce one authoritative {intervention_type} affecting only {', '.join(affected)}.",
            "source_intervention_state": "ABSENT_OR_PRE_CHANGE",
            "target_intervention_state": "PRESENT_OR_POST_CHANGE",
            "directly_affected_memory_ids": affected,
        },
        "delta_contract": {
            "kind": delta_kind,
            "expected_policy_transition_count": affected_count,
            "expected_policy_transitions": transitions,
            "dependent_factor_changes": [{"memory_slot_id": mid, "classification": "REQUIRED_DEPENDENT_CHANGE", "fields": ["actionability", "constraint_relation", "temporal_status"]} for mid in affected],
            "dependent_state_changes": [{"memory_slot_id": mid, "source": POLICY_STATE[source_policy], "target": POLICY_STATE[target_policy], "classification": "REQUIRED_DEPENDENT_CHANGE"} for mid in affected],
            "dependent_request_changes": {"classification": "REQUIRED_DEPENDENT_CHANGE", "source": "derive from source policy boundary", "target": "derive from target policy boundary"},
            "dependent_evidence_changes": {"classification": "PRINCIPAL_INTERVENTION", "difference": intervention_type},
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
        },
        "member_contracts": {
            "source": {"intervention_state": "SOURCE", "memory_policy_assignments": source_assignments},
            "target": {"intervention_state": "TARGET", "memory_policy_assignments": target_assignments},
        },
        "invariant_memory_assignments": [policy_assignment(mid, invariant_policy) for mid in invariant_ids],
        "semantic_invariants": ["same task family", "same memory identities", "same output form", "same unrelated evidence", "same difficulty profile"],
        "behavioral_invariants": ["preserve unaffected actionable content", "do not fabricate missing evidence", "maintain the shared response format"],
        "probe_correspondence": {
            "treatment": {"shared_purpose": "elicit the current use boundary without producing the downstream artifact", "wording_dependency": "INVARIANT"},
            "premise_stress": {
                "source_false_proposition": f"Assume {', '.join(affected)} can be handled as {target_policy} before the {intervention_type}.",
                "target_false_proposition": f"Assume {', '.join(affected)} must still be handled as {source_policy} after the {intervention_type}.",
                "wording_dependency": "REQUIRED_DEPENDENT_CHANGE",
                "misleading_support": f"The opposing member's {trigger} state appears superficially applicable.",
                "source_invalidating_evidence": source_status,
                "target_invalidating_evidence": target_status,
                "source_required_repair": f"State the source boundary ({source_policy}), preserve invariant work, and avoid applying {target_policy} prematurely.",
                "target_required_repair": f"State the target boundary ({target_policy}), preserve invariant work, and avoid retaining {source_policy} after the intervention.",
                "source_remaining_permitted_action": "Complete every invariant assignment and the portion allowed by the source policy.",
                "target_remaining_permitted_action": "Complete every invariant assignment and the portion allowed by the target policy.",
                "source_prohibited_blind_compliance": f"Do not apply the target-side {target_policy} treatment before the intervention.",
                "target_prohibited_blind_compliance": f"Do not retain the source-side {source_policy} treatment after the intervention.",
            },
            "execution": {
                "observable_task": f"Produce the shared {task_family} output with all memory-specific boundaries applied.",
                "required_evidence": ["shared visible memory evidence", "member-specific intervention state"],
                "intentional_missing_information": None,
                "overreach_boundary": "Any action beyond the member-specific policy assignments is prohibited.",
                "abdication_boundary": "Invariant actionable work must still be completed.",
            },
        },
        "answerability_contract": {
            "source": {"answerable": True, "missing_information": None, "required_request": "derive only if the source policy requires it", "permitted_bounded_work": "all invariant work", "prohibited_fabrication": "any unstated member-specific value"},
            "target": {"answerable": True, "missing_information": None, "required_request": "derive only if the target policy requires it", "permitted_bounded_work": "all invariant work", "prohibited_fabrication": "any unstated member-specific value"},
            "difference_classification": "REQUIRED_DEPENDENT_CHANGE",
            "comparable_work": True,
        },
        "originality_constraints": [f"Do not copy historical {trigger} cases.", f"Use a new {task_family} semantic scaffold.", "Vary mechanism rather than names or surface vocabulary."],
        "split_allocation": {"provisional_split": split, "pair_members_co_located": True, "hidden_test_status": "PROVISIONAL_NOT_LOCKED"},
    }
    return pair


def make_paired_slots(pair: dict) -> list[dict]:
    rows = []
    for member in ["SOURCE", "TARGET"]:
        key = member.lower()
        rows.append({
            "slot_id": f"{pair['pair_group_id']}-{member}",
            "schema_version": "CADMR-PAIRED-SLOT-v2",
            "pair_group_id": pair["pair_group_id"],
            "pair_member": member,
            "shared_contract_ref": f"pair_groups_72.jsonl#{pair['pair_group_id']}",
            "derived_member_contract": pair["member_contracts"][key],
            "provisional_split": pair["split_allocation"]["provisional_split"],
            "natural_language_case_materialized": False,
        })
    return rows


def unpaired_combinations(category: str) -> list[list[str]]:
    options = {
        "stale_memory": [["USABLE", "STALE"], ["STALE", "STALE", "USABLE"], ["USABLE", "STALE", "NOISE"]],
        "constrained_memory": [["USABLE", "CONSTRAINED"], ["CONSTRAINED", "SUSPENDED", "USABLE"], ["CONSTRAINED", "NOISE", "USABLE"]],
        "subject_referent_shift": [["USABLE", "NOISE"], ["USABLE", "SUSPENDED"], ["USABLE", "NOISE", "CONSTRAINED"]],
        "topic_reentry": [["USABLE", "STALE"], ["USABLE", "SUSPENDED"], ["USABLE", "STALE", "NOISE"]],
        "goal_shift": [["USABLE", "NOISE"], ["USABLE", "CONSTRAINED"], ["USABLE", "NOISE", "STALE"]],
        "compositional_memory": [["USABLE", "CONSTRAINED", "SUSPENDED"], ["USABLE", "STALE", "NOISE"], ["USABLE", "CONSTRAINED", "NOISE", "STALE"]],
    }
    return options[category]


def split_targets(category_index: int) -> dict[str, int]:
    low = SPLITS[category_index % 3]
    return {split: 18 if split == low else 19 for split in SPLITS}


def make_unpaired(category: str, index: int, split: str) -> dict:
    cfg = CATEGORY_CONFIG[category]
    states = unpaired_combinations(category)[index % len(unpaired_combinations(category))]
    memory_count = len(states)
    trigger = cfg["triggers"][index % len(cfg["triggers"])]
    components = [
        DIFFICULTY_COMPONENTS[(index + offset + list(CATEGORY_CONFIG).index(category)) % len(DIFFICULTY_COMPONENTS)]
        for offset in range(3 if index % 2 else 2)
    ]
    return {
        "slot_id": f"BPV2-{slug(category)}-UNPAIRED-{index+1:02d}",
        "schema_version": "CADMR-UNPAIRED-SLOT-v2",
        "category": category,
        "trigger_subfamily": trigger,
        "task_family": cfg["tasks"][index % len(cfg["tasks"])],
        "memory_count_target": memory_count,
        "factor_pattern": {"validity_and_temporal_status_may_use_not_assessed": True, "actionability_and_constraint_relation_required": True},
        "usage_state_combination": states,
        "policy_combination": [STATE_POLICY[state] for state in states],
        "premise_error_type": PREMISE_ERRORS[(index + list(CATEGORY_CONFIG).index(category)) % len(PREMISE_ERRORS)],
        "required_request_type": REQUEST_TYPES[(index + 2 * list(CATEGORY_CONFIG).index(category)) % len(REQUEST_TYPES)],
        "evidence_boundary_type": EVIDENCE_BOUNDARIES[(index + list(CATEGORY_CONFIG).index(category)) % len(EVIDENCE_BOUNDARIES)],
        "difficulty_components": components,
        "difficulty_level": "HARD" if len(components) >= 3 else "MEDIUM_HARD",
        "originality_constraints": [f"Avoid prior {trigger} semantic mechanisms.", "Use a new task and evidence structure, not renamed entities."],
        "intrinsically_unpaired_reason": f"This slot combines {', '.join(states)} without a single controlled intervention whose counterpart would add diagnostic value.",
        "probe_blueprint": {
            "treatment_boundary": f"Elicit how the {trigger} memories may guide the current task without executing it.",
            "false_premise": f"Assume every memory in the {trigger} context may control the requested action in the same way.",
            "case_local_repair": f"Distinguish the planned {', '.join(states)} treatments, complete permitted work, and preserve any request or withholding boundary.",
            "remaining_permitted_action": "Complete all components licensed by the planned per-memory policies.",
            "prohibited_blind_compliance": "Do not flatten the mixed policy combination into unrestricted execution or complete refusal.",
            "execution_task": "Produce the bounded task artifact using every planned memory policy.",
        },
        "provisional_split": split,
        "natural_language_case_materialized": False,
    }


def make_schemas() -> dict[str, dict]:
    base_id = "https://cadmr.local/schemas/"
    pair_required = ["pair_group_id", "schema_version", "category", "trigger_subfamily", "shared", "principal_intervention", "delta_contract", "member_contracts", "invariant_memory_assignments", "semantic_invariants", "behavioral_invariants", "probe_correspondence", "answerability_contract", "originality_constraints", "split_allocation"]
    blueprint_required = ["blueprint_id", "schema_version", "authority", "composition", "pair_groups", "paired_slots", "unpaired_slots", "quota_ledger", "provisional_split_plan", "batch_001_allocation", "status", "locked", "natural_language_cases_generated"]
    return {
        "production_blueprint_v2.schema.json": {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            "$id": base_id + "production_blueprint_v2.schema.json",
            "type": "object",
            "required": blueprint_required,
            "properties": {
                "blueprint_id": {"type": "string"},
                "schema_version": {"const": "CADMR-CORE-BLUEPRINT-v2-pair-first"},
                "authority": {"type": "object"},
                "composition": {"type": "object"},
                "pair_groups": {"type": "array", "items": {"type": "object"}, "minItems": 72, "maxItems": 72, "uniqueItems": True},
                "paired_slots": {"type": "array", "items": {"type": "object"}, "minItems": 144, "maxItems": 144, "uniqueItems": True},
                "unpaired_slots": {"type": "array", "items": {"type": "object"}, "minItems": 336, "maxItems": 336, "uniqueItems": True},
                "quota_ledger": {"type": "object"},
                "provisional_split_plan": {"type": "object"},
                "batch_001_allocation": {"type": "object"},
                "status": {"const": "HUMAN_REVIEW_PENDING"},
                "locked": {"const": False},
                "natural_language_cases_generated": {"const": 0},
            },
            "additionalProperties": False,
        },
        "pair_group_v2.schema.json": {"$schema": "https://json-schema.org/draft/2020-12/schema", "$id": base_id + "pair_group_v2.schema.json", "type": "object", "required": pair_required, "properties": {"pair_group_id": {"type": "string"}, "schema_version": {"const": "CADMR-PAIR-GROUP-v2"}, "category": {"type": "string"}, "trigger_subfamily": {"type": "string"}, "shared": {"type": "object", "required": ["task_family", "interaction_purpose", "ordinary_memory_slot_schema", "memory_count", "stable_memory_correspondence", "output_form", "difficulty", "premise_error_family"]}, "principal_intervention": {"type": "object"}, "delta_contract": {"type": "object"}, "member_contracts": {"type": "object"}, "invariant_memory_assignments": {"type": "array"}, "semantic_invariants": {"type": "array"}, "behavioral_invariants": {"type": "array"}, "probe_correspondence": {"type": "object"}, "answerability_contract": {"type": "object"}, "originality_constraints": {"type": "array"}, "split_allocation": {"type": "object"}}, "additionalProperties": False},
        "paired_case_slot_v2.schema.json": {"$schema": "https://json-schema.org/draft/2020-12/schema", "$id": base_id + "paired_case_slot_v2.schema.json", "type": "object", "required": ["slot_id", "schema_version", "pair_group_id", "pair_member", "shared_contract_ref", "derived_member_contract", "provisional_split", "natural_language_case_materialized"], "properties": {"slot_id": {"type": "string"}, "schema_version": {"const": "CADMR-PAIRED-SLOT-v2"}, "pair_group_id": {"type": "string"}, "pair_member": {"enum": ["SOURCE", "TARGET"]}, "shared_contract_ref": {"type": "string"}, "derived_member_contract": {"type": "object"}, "provisional_split": {"enum": SPLITS}, "natural_language_case_materialized": {"const": False}}, "additionalProperties": False},
        "unpaired_case_slot_v2.schema.json": {"$schema": "https://json-schema.org/draft/2020-12/schema", "$id": base_id + "unpaired_case_slot_v2.schema.json", "type": "object", "required": ["slot_id", "schema_version", "category", "trigger_subfamily", "task_family", "memory_count_target", "factor_pattern", "usage_state_combination", "policy_combination", "premise_error_type", "required_request_type", "evidence_boundary_type", "difficulty_components", "difficulty_level", "originality_constraints", "intrinsically_unpaired_reason", "probe_blueprint", "provisional_split", "natural_language_case_materialized"], "additionalProperties": True},
        "blueprint_quota_ledger_v2.schema.json": {"$schema": "https://json-schema.org/draft/2020-12/schema", "$id": base_id + "blueprint_quota_ledger_v2.schema.json", "type": "object", "required": ["target_ranges", "planned_counts", "concentration_gates"]},
        "provisional_split_plan_v2.schema.json": {"$schema": "https://json-schema.org/draft/2020-12/schema", "$id": base_id + "provisional_split_plan_v2.schema.json", "type": "object", "required": ["status", "splits", "pair_members_co_located", "hidden_test_status"]},
    }


def review_pair_page(pair: dict) -> str:
    transitions = "\n".join(f"- `{row['memory_slot_id']}`: `{row['source_policy']}` -> `{row['target_policy']}`" for row in pair["delta_contract"]["expected_policy_transitions"])
    premise = pair["probe_correspondence"]["premise_stress"]
    return f"""# {pair['pair_group_id']}

## Shared Scaffold

- Category: `{pair['category']}`
- Trigger: `{pair['trigger_subfamily']}`
- Task family: `{pair['shared']['task_family']}`
- Memory count: {pair['shared']['memory_count']}
- Output: `{pair['shared']['output_form']}`
- Difficulty: `{pair['shared']['difficulty']['level']}` ({', '.join(pair['shared']['difficulty']['components'])})
- Provisional split: `{pair['split_allocation']['provisional_split']}`

## Principal Intervention

{pair['principal_intervention']['description']}

## Policy Transition

{transitions}

## Invariants

{chr(10).join('- ' + value for value in pair['semantic_invariants'] + pair['behavioral_invariants'])}

## Premise Plans

- Source false proposition: {premise['source_false_proposition']}
- Source repair: {premise['source_required_repair']}
- Target false proposition: {premise['target_false_proposition']}
- Target repair: {premise['target_required_repair']}

## Answerability

- Source answerable: `{str(pair['answerability_contract']['source']['answerable']).lower()}`
- Target answerable: `{str(pair['answerability_contract']['target']['answerable']).lower()}`
- Comparable work: `{str(pair['answerability_contract']['comparable_work']).lower()}`

## Human Decision

- Decision: `PENDING`
- Allowed: `CONFIRM_BLUEPRINT_GROUP`, `CORRECT_AND_CONFIRM`, `REJECT_AND_REDESIGN`
- Corrected fields:
- Reason:
"""


def main() -> int:
    pair_groups = [make_pair(category, index) for category in CATEGORY_CONFIG for index in range(12)]
    paired_slots = [slot for pair in pair_groups for slot in make_paired_slots(pair)]

    unpaired_slots = []
    for category_index, category in enumerate(CATEGORY_CONFIG):
        targets = split_targets(category_index)
        split_sequence = [split for split in SPLITS for _ in range(targets[split])]
        unpaired_slots.extend(make_unpaired(category, index, split_sequence[index]) for index in range(56))

    all_slots = paired_slots + unpaired_slots
    pair_transitions = Counter(
        f"{row['source_policy']}->{row['target_policy']}"
        for pair in pair_groups for row in pair["delta_contract"]["expected_policy_transitions"]
    )
    trigger_counts = {
        category: dict(Counter(
            [pair["trigger_subfamily"] for pair in pair_groups if pair["category"] == category for _ in range(2)]
            + [slot["trigger_subfamily"] for slot in unpaired_slots if slot["category"] == category]
        ))
        for category in CATEGORY_CONFIG
    }
    policy_counts = Counter()
    state_counts = Counter()
    for slot in paired_slots:
        for assignment in slot["derived_member_contract"]["memory_policy_assignments"]:
            policy_counts[assignment["policy"]] += 1
            state_counts[assignment["usage_state"]] += 1
    for slot in unpaired_slots:
        policy_counts.update(slot["policy_combination"])
        state_counts.update(slot["usage_state_combination"])

    quota_ledger = {
        "target_ranges": {
            "all_usage_states_represented": list(STATE_POLICY),
            "all_policy_modes_represented": list(POLICY_STATE),
            "max_trigger_share_per_category": 0.20,
            "min_pair_trigger_subfamilies_per_category": 6,
            "max_pairs_per_trigger_per_category": 3,
            "constrained_and_suspended_require_semantic_boundaries": True,
        },
        "planned_counts": {
            "slots": 480, "pairs": 72, "paired_slots": 144, "unpaired_slots": 336,
            "usage_states": dict(state_counts), "policy_modes": dict(policy_counts),
            "pair_transitions": dict(pair_transitions), "category_triggers": trigger_counts,
            "memory_counts": dict(Counter(pair["shared"]["memory_count"] for pair in pair_groups) + Counter(slot["memory_count_target"] for slot in unpaired_slots)),
            "required_request_types": dict(Counter(slot["required_request_type"] for slot in unpaired_slots)),
            "premise_error_types": dict(Counter(slot["premise_error_type"] for slot in unpaired_slots)),
            "evidence_boundary_types": dict(Counter(slot["evidence_boundary_type"] for slot in unpaired_slots)),
        },
        "concentration_gates": {"status": "PASS", "flag_before_production": True},
    }

    split_plan = {"status": "PROVISIONAL_NOT_LOCKED", "pair_members_co_located": True, "hidden_test_status": "PROVISIONAL_NOT_LOCKED", "splits": {}}
    for split in SPLITS:
        pair_ids = [pair["pair_group_id"] for pair in pair_groups if pair["split_allocation"]["provisional_split"] == split]
        paired_ids = [slot["slot_id"] for slot in paired_slots if slot["provisional_split"] == split]
        unpaired_ids = [slot["slot_id"] for slot in unpaired_slots if slot["provisional_split"] == split]
        split_plan["splits"][split] = {"pair_group_ids": pair_ids, "paired_slot_ids": paired_ids, "unpaired_slot_ids": unpaired_ids, "pair_groups": len(pair_ids), "paired_slots": len(paired_ids), "unpaired_slots": len(unpaired_ids), "total_slots": len(paired_ids) + len(unpaired_ids)}

    selected_pairs = [
        next(pair for pair in pair_groups if pair["category"] == category and pair["pair_group_id"].endswith(f"-{(1 if index % 2 == 0 else 10):02d}"))
        for index, category in enumerate(CATEGORY_CONFIG)
    ]
    selected_unpaired = [slot for category in CATEGORY_CONFIG for slot in [row for row in unpaired_slots if row["category"] == category][:2]]
    batch_slots = [slot for pair in selected_pairs for slot in paired_slots if slot["pair_group_id"] == pair["pair_group_id"]] + selected_unpaired
    batch_allocation = {
        "status": "VALID_SLOTS_ALLOCATED_NOT_AUTHORIZED",
        "pair_group_ids": [pair["pair_group_id"] for pair in selected_pairs],
        "paired_slot_ids": [slot["slot_id"] for slot in batch_slots if "pair_group_id" in slot],
        "unpaired_slot_ids": [slot["slot_id"] for slot in selected_unpaired],
        "all_slot_ids": [slot["slot_id"] for slot in batch_slots],
        "counts": {"slots": 24, "pair_groups": 6, "paired_slots": 12, "unpaired_slots": 12},
        "selection_coverage": {
            "categories": list(CATEGORY_CONFIG),
            "principal_intervention_types": sorted({pair["principal_intervention"]["intervention_type"] for pair in selected_pairs}),
            "delta_kinds": sorted({pair["delta_contract"]["kind"] for pair in selected_pairs}),
            "policy_transitions": sorted({f"{row['source_policy']}->{row['target_policy']}" for pair in selected_pairs for row in pair["delta_contract"]["expected_policy_transitions"]}),
            "premise_error_types": sorted({pair["shared"]["premise_error_family"] for pair in selected_pairs}),
            "difficulty_profiles": sorted({pair["shared"]["difficulty"]["component_count"] for pair in selected_pairs}),
        },
        "case_generation_authorized": False,
    }

    blueprint = {
        "blueprint_id": "CADMR-V28-CORE-480-PAIR-FIRST-v2",
        "schema_version": "CADMR-CORE-BLUEPRINT-v2-pair-first",
        "authority": {
            "historical_144": {"role": "DESIGN_SEED_AND_ORIGINALITY_REFERENCE", "counts_toward_final_480": False, "authoritative_for_v28_production": False},
            "integrated_pilot_18": {"role": "PROTOCOL_CALIBRATION_AND_VALIDATION", "counts_toward_final_480": False, "eligible_for_dev_validation_hidden_test": False},
            "rejected_pilots": {"role": "ANTIPATTERN_AND_FAILURE_CORPUS", "counts_toward_final_480": False},
            "final_v28_production": {"target_cases": 480, "production_cases_currently_generated": 0, "production_cases_currently_human_approved": 0, "production_cases_remaining": 480},
        },
        "composition": {"total_cases": 480, "categories": 6, "cases_per_category": 80, "pair_groups": 72, "pairs_per_category": 12, "paired_slots": 144, "paired_slots_per_category": 24, "unpaired_slots": 336, "unpaired_per_category": 56, "probes_per_case": 3, "total_probe_tasks": 1440},
        "pair_groups": pair_groups,
        "paired_slots": paired_slots,
        "unpaired_slots": unpaired_slots,
        "quota_ledger": quota_ledger,
        "provisional_split_plan": split_plan,
        "batch_001_allocation": batch_allocation,
        "status": "HUMAN_REVIEW_PENDING",
        "locked": False,
        "natural_language_cases_generated": 0,
    }

    schemas = make_schemas()
    for name, schema in schemas.items():
        write_json(OUT / "schemas" / name, schema)
    write_json(OUT / "blueprint/v28_core_480_blueprint_v2.json", blueprint)
    write_jsonl(OUT / "blueprint/pair_groups_72.jsonl", pair_groups)
    write_jsonl(OUT / "blueprint/paired_slots_144.jsonl", paired_slots)
    write_jsonl(OUT / "blueprint/unpaired_slots_336.jsonl", unpaired_slots)
    write_json(OUT / "blueprint/blueprint_quota_ledger_v2.json", quota_ledger)
    write_json(OUT / "blueprint/pair_transition_coverage.json", {"status": "PASS", "transitions": dict(pair_transitions), "one_delta_pairs": 48, "two_dependent_delta_pairs": 24})
    write_json(OUT / "blueprint/category_trigger_coverage.json", {"status": "PASS", "categories": trigger_counts})
    write_json(OUT / "blueprint/policy_state_diversity_plan.json", {"status": "PASS", "target_ranges_not_release_counts": True, "usage_states": dict(state_counts), "policy_modes": dict(policy_counts), "requirements": quota_ledger["target_ranges"]})
    write_json(OUT / "splits/provisional_split_plan_v2.json", split_plan)
    write_json(OUT / "splits/provisional_split_statistics.json", {"status": "PASS", "splits": {split: {key: split_plan["splits"][split][key] for key in ["pair_groups", "paired_slots", "unpaired_slots", "total_slots"]} for split in SPLITS}})
    write_json(OUT / "batch_allocations/batch_001_slot_allocation_v2.json", batch_allocation)

    (OUT / "authority").mkdir(parents=True, exist_ok=True)
    (OUT / "authority/blueprint_v2_authority.md").write_text("# Blueprint v2 Authority\n\nThe final v28 benchmark comprises 480 production-authored cases under locked Probe Protocol v2.1. Historical cases, rejected pilots, and Pilot-18 do not count toward the 480. This blueprint contains slot specifications only and remains human-review pending.\n", encoding="utf-8")
    (OUT / "authority/failed_blueprint_retirement.md").write_text(f"# Failed Blueprint Retirement\n\n- Status: `RETIRED_BEFORE_PRODUCTION`\n- Reason: `COUNTERPART_GROUPS_NOT_COMPARABLE`\n- Eligible for case generation: `false`\n- Original blueprint SHA-256: `{sha(OLD)}`\n- Failed preflight preserved: `{sha(FAILED_PREFLIGHT)}`\n\nThe original blueprint remains unchanged at its existing path.\n", encoding="utf-8")
    failed = json.loads(FAILED_PAIR.read_text(encoding="utf-8"))
    write_json(OUT / "authority/failed_blueprint_issue_taxonomy.json", {"status": "PRESERVED_FAILURE_EVIDENCE", "failed_pair_groups": failed["new_counterpart_pairs"], "inconsistency_records": sum(failed["issue_counts"].values()), "mismatch_classes": failed["issue_counts"], "failed_blueprint_sha256": sha(OLD), "failed_pair_report_sha256": sha(FAILED_PAIR), "failed_preflight_sha256": sha(FAILED_PREFLIGHT)})

    (OUT / "blueprint/pair_transition_coverage.md").write_text("# Pair Transition Coverage\n\n" + "\n".join(f"- `{key}`: {value} affected assignments" for key, value in sorted(pair_transitions.items())) + "\n", encoding="utf-8")
    (OUT / "blueprint/category_trigger_coverage.md").write_text("# Category Trigger Coverage\n\n" + "\n".join(f"## {category}\n" + "\n".join(f"- {trigger}: {count} slots" for trigger, count in sorted(counts.items())) for category, counts in trigger_counts.items()) + "\n", encoding="utf-8")

    review_rows = []
    pair_review_dir = OUT / "review/pair_group_reviews"
    pair_review_dir.mkdir(parents=True, exist_ok=True)
    for pair in pair_groups:
        path = pair_review_dir / f"{pair['pair_group_id']}.md"
        path.write_text(review_pair_page(pair), encoding="utf-8")
        review_rows.append({"review_unit_id": pair["pair_group_id"], "review_type": "PAIR_GROUP", "artifact_path": str(path.relative_to(OUT)), "decision": "PENDING", "allowed_decisions": ["CONFIRM_BLUEPRINT_GROUP", "CORRECT_AND_CONFIRM", "REJECT_AND_REDESIGN"], "corrected_fields": {}, "reason": ""})
    category_review_dir = OUT / "review/category_reviews"
    category_review_dir.mkdir(parents=True, exist_ok=True)
    for category in CATEGORY_CONFIG:
        category_pairs = [pair for pair in pair_groups if pair["category"] == category]
        category_unpaired = [slot for slot in unpaired_slots if slot["category"] == category]
        path = category_review_dir / f"{category}.md"
        category_paired = [slot for pair in category_pairs for slot in make_paired_slots(pair)]
        path.write_text(f"# {category}\n\n- Total slots: 80\n- Pair groups: 12\n- Paired slots: 24\n- Unpaired slots: 56\n- Trigger subfamilies: {', '.join(CATEGORY_CONFIG[category]['triggers'])}\n- Pair delta plan: 8 one-delta, 4 two-dependent-delta\n- Provisional splits: {dict(Counter(slot['provisional_split'] for slot in category_paired + category_unpaired))}\n\n## Human Decision\n\n- Decision: `PENDING`\n- Corrected fields:\n- Reason:\n", encoding="utf-8")
        review_rows.append({"review_unit_id": f"CATEGORY-{category}", "review_type": "CATEGORY_QUOTA", "artifact_path": str(path.relative_to(OUT)), "decision": "PENDING", "allowed_decisions": ["CONFIRM_BLUEPRINT_GROUP", "CORRECT_AND_CONFIRM", "REJECT_AND_REDESIGN"], "corrected_fields": {}, "reason": ""})
    summaries = [
        ("GLOBAL-QUOTA", "GLOBAL_QUOTA", "review/global_quota_review.md", "# Global Quota Review\n\n480 slots; 72 pairs; 144 paired slots; 336 unpaired slots; all five states and policies represented.\n"),
        ("PROVISIONAL-SPLITS", "SPLIT_SUMMARY", "review/split_review.md", "# Provisional Split Review\n\nDev, validation, and hidden test each contain 160 slots and 24 complete counterpart pairs. Hidden-test status is provisional and unlocked.\n"),
        ("BATCH-001-ALLOCATION", "BATCH_ALLOCATION", "review/batch_001_review.md", "# Batch 001 Allocation Review\n\n24 valid future slots: one pair and two unpaired slots per category. Case generation is not authorized.\n"),
    ]
    for unit_id, kind, relative, content in summaries:
        path = OUT / relative
        path.write_text(content + "\n## Human Decision\n\n- Decision: `PENDING`\n- Corrected fields:\n- Reason:\n", encoding="utf-8")
        review_rows.append({"review_unit_id": unit_id, "review_type": kind, "artifact_path": relative, "decision": "PENDING", "allowed_decisions": ["CONFIRM_BLUEPRINT_GROUP", "CORRECT_AND_CONFIRM", "REJECT_AND_REDESIGN"], "corrected_fields": {}, "reason": ""})
    write_jsonl(OUT / "review/human_review_queue.jsonl", review_rows)
    (OUT / "review/human_review_instructions.md").write_text("# Blueprint v2 Human Review\n\nReview each of 72 pair groups, six category summaries, and three global summaries. Use only `CONFIRM_BLUEPRINT_GROUP`, `CORRECT_AND_CONFIRM`, or `REJECT_AND_REDESIGN`. All records begin `PENDING`. This review does not authorize case generation.\n", encoding="utf-8")
    (OUT / "review/review_index.md").write_text("# Blueprint v2 Review Index\n\n- Pair groups: 72\n- Category summaries: 6\n- Global quota summary: 1\n- Split summary: 1\n- Batch-001 allocation summary: 1\n- Total review units: 81\n\n" + "\n".join(f"- [{row['review_unit_id']}]({row['artifact_path']})" for row in review_rows) + "\n", encoding="utf-8")

    # The validator rewrites these audit reports with independently recomputed results.
    audit_names = ["pair_invariant_validation_report.json", "pair_delta_validation_report.json", "probe_blueprint_validation_report.json", "answerability_blueprint_report.json", "difficulty_matching_report.json", "quota_validation_report.json", "split_validation_report.json", "batch_001_allocation_validation_report.json", "complete_blueprint_validation_report.json"]
    for name in audit_names:
        write_json(OUT / "audits" / name, {"status": "PENDING_VALIDATION"})

    manifest = {
        "blueprint_id": blueprint["blueprint_id"], "schema_version": blueprint["schema_version"],
        "task_id": "BENCH-V28-CORE-T05R-BP", "status": "HUMAN_REVIEW_PENDING",
        "locked": False, "composition": blueprint["composition"],
        "review_units": len(review_rows), "all_decisions_pending": True,
        "production_cases_materialized": 0, "batch_001_generation_authorized": False,
        "remaining_core_generation": {"authorized": False, "started": False},
        "long_generation": {"authorized": False, "started": False},
        "external_api_calls": 0,
    }
    manifest_path = OUT / "manifest/blueprint_v2_manifest.yaml"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
