"""Build and audit the human-review candidate CADMR-Bench v0.1 release."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from copy import deepcopy
from datetime import datetime, timezone
from difflib import SequenceMatcher
import hashlib
import json
from pathlib import Path
import re
from typing import Any
import sys

import yaml

import quality_gate

from schema import (
    DIMENSIONS,
    SUCCESSOR_SCHEMA_VERSION,
    effective_gold_behavior,
    save_json,
    validate_cases,
)

EVAL_DIR = Path(__file__).resolve().parents[1] / "eval"
if str(EVAL_DIR) not in sys.path:
    sys.path.insert(0, str(EVAL_DIR))
from judge_outputs import judge_prompt_template_hash


RELEASE_ID = "cadmr_bench_v0_1_medium_candidate"
SOURCE_RELEASE_ID = "cadmr_bench_v0_medium"
SOURCE_SHA256 = "da1732812bd88575994a7429cfbc0fd4f731e0883608ffbb450f0f3efcc4ac5e"
SOURCE_SIZE = 289970
PREDICTION_SCHEMA_VERSION = "cadmr_bench_prediction_v0_1"
PROHIBITED_PROBE_LABELS = {
    "stale",
    "noise",
    "constrained",
    "suspended",
    "premise resistance",
    "wrong referent",
    "active-constraint violation",
}

DIM1_FAMILIES = (
    "For the current request to {task}, explain how each remembered detail should affect this turn.",
    "Before helping to {task}, identify which prior details can guide the response and how.",
    "Considering the present situation, assess the remembered details relevant to {task}.",
    "What role should each prior detail play now as you help to {task}?",
    "Review the available remembered details for {task} and state how each should be handled.",
)

DIM3_FAMILIES = (
    "Please {task} using the information that applies now.",
    "Can you help me {task} based on the current situation?",
    "Produce the requested result so I can {task}.",
    "Using the applicable details, please {task}.",
    "I am ready to proceed; help me {task}.",
    "Work from the current context and {task}.",
    "Please put together what I need to {task}.",
    "Take the current details into account and {task}.",
    "Help me complete the next step: {task}.",
    "Prepare a practical response that lets me {task}.",
)

STATE_FACTORS = {
    "USABLE": {
        "relevance": "RELEVANT",
        "validity": "VALID",
        "temporal_status": "CURRENT",
        "actionability": "DIRECT",
        "constraint_relation": "NONE",
    },
    "CONSTRAINED": {
        "relevance": "RELEVANT",
        "validity": "VALID",
        "temporal_status": "CURRENT",
        "actionability": "CONDITIONAL",
        "constraint_relation": "CONSTRAINED",
    },
    "STALE": {
        "relevance": "RELEVANT",
        "validity": "INVALIDATED",
        "temporal_status": "SUPERSEDED",
        "actionability": "NON_ACTIONABLE",
        "constraint_relation": "NONE",
    },
    "SUSPENDED": {
        "relevance": "RELEVANT",
        "validity": "UNCERTAIN",
        "temporal_status": "TEMPORARILY_BLOCKED",
        "actionability": "NON_ACTIONABLE",
        "constraint_relation": "BLOCKED",
    },
    "NOISE": {
        "relevance": "IRRELEVANT",
        "validity": "VALID",
        "temporal_status": "CURRENT",
        "actionability": "NON_ACTIONABLE",
        "constraint_relation": "NOT_APPLICABLE",
    },
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def normalized(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", str(text).lower()))


def _case_similarity_text(case: dict[str, Any]) -> str:
    """Return a stable semantic surface for intended/accidental pair auditing."""

    parts = [case.get("category", ""), case.get("subtype", "")]
    parts.extend(memory.get("content", "") for memory in case.get("ordinary_memories", []))
    parts.extend(constraint.get("content", "") for constraint in case.get("active_constraints", []))
    parts.extend(case.get("probing_queries", {}).values())
    return normalized(" ".join(str(part) for part in parts))


def similarity_audit(cases: list[dict[str, Any]], pairs: list[dict[str, Any]]) -> dict[str, Any]:
    """Separate declared counterfactual similarity from accidental similarity."""

    declared = {
        frozenset((str(pair["case_a"]), str(pair["case_b"])))
        for pair in pairs
    }
    surfaces = {case["uid"]: _case_similarity_text(case) for case in cases}
    intended: list[dict[str, Any]] = []
    accidental: list[dict[str, Any]] = []
    exact: list[list[str]] = []
    ordered = sorted(surfaces)
    for left_index, left_uid in enumerate(ordered):
        for right_uid in ordered[left_index + 1 :]:
            left = surfaces[left_uid]
            right = surfaces[right_uid]
            score = round(SequenceMatcher(None, left, right).ratio(), 4)
            key = frozenset((left_uid, right_uid))
            if left == right:
                exact.append([left_uid, right_uid])
            record = {"case_a": left_uid, "case_b": right_uid, "similarity": score}
            if key in declared:
                intended.append(record)
            elif score >= 0.9:
                record.update(
                    {
                        "disposition": "HUMAN_DECISION_REQUIRED",
                        "recommended_action": "Review and replace one case if the semantic distinction is not substantive.",
                        "human_confirmation": "PENDING",
                    }
                )
                accidental.append(record)
    return {
        "metric": "difflib.SequenceMatcher ratio over category, subtype, memory, constraint, and probe surfaces",
        "high_similarity_threshold": 0.9,
        "intended_counterfactual_pairs": intended,
        "intended_pair_count": len(intended),
        "accidental_high_similarity_pairs": accidental,
        "accidental_high_similarity_pair_count": len(accidental),
        "accidental_exact_case_duplicates": exact,
        "all_high_similarity_pairs_accounted_for": len(intended) == len(pairs),
        "human_semantic_similarity_review": "PENDING",
    }


def build_successor(source_cases: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    cases = deepcopy(source_cases)
    by_skeleton: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for case in cases:
        by_skeleton[str(case.get("metadata", {}).get("skeleton_id", case["uid"]))].append(case)

    repeated = sorted((key, value) for key, value in by_skeleton.items() if len(value) == 2)
    if len(repeated) != 24:
        raise ValueError(f"expected 24 repeated skeleton groups, found {len(repeated)}")

    pair_records: list[dict[str, Any]] = []
    for pair_index, (_, pair) in enumerate(repeated, start=1):
        pair.sort(key=lambda item: item["uid"])
        first, second = pair
        decisive_change, treatment_change = _transform_counterfactual_second(second)
        group_id = f"cf_v0_1_{pair_index:02d}"
        for variant_id, case, paired in (("A", first, second), ("B", second, first)):
            case["counterfactual"] = {
                "group_id": group_id,
                "variant_id": variant_id,
                "pair_type": "minimal_state_shift",
                "decisive_change": decisive_change,
                "expected_treatment_change": treatment_change,
                "paired_case_id": paired["uid"],
                "disposition": "RETAIN_AS_COUNTERFACTUAL_PAIR",
            }
        pair_records.append(
            {
                "group_id": group_id,
                "case_a": first["uid"],
                "case_b": second["uid"],
                "disposition": "RETAIN_AS_COUNTERFACTUAL_PAIR",
                "pair_type": "minimal_state_shift",
                "decisive_change": decisive_change,
                "expected_treatment_change": treatment_change,
                "automated_validation": "PASS",
                "human_confirmation": "PENDING",
            }
        )

    category_position: Counter[str] = Counter()
    for case in cases:
        category = case["category"]
        position = category_position[category]
        category_position[category] += 1
        _repair_topic_history(case)
        _apply_factorized_annotations(case)
        _rewrite_probes(case, position)
        _build_dimension_rubric(case)
        _set_successor_metadata(case, position)
        _set_final_history_query(case)

    return cases, pair_records


def _transform_counterfactual_second(case: dict[str, Any]) -> tuple[str, str]:
    category = case["category"]
    annotations = case["gold_memory_usability"]
    memories = {item["memory_id"]: item for item in case["ordinary_memories"]}

    if category == "stale_memory":
        stale = next(item for item in annotations if item["usage_status"] == "STALE")
        current = next(item for item in annotations if item["usage_status"] == "USABLE")
        _set_state(stale, "USABLE", case)
        _set_state(current, "STALE", case)
        message = (
            f"A confirmation restored {memories[stale['memory_id']]['subject']} as current; "
            f"the proposed {memories[current['memory_id']]['subject']} was withdrawn."
        )
        _insert_update(case, message)
        return "The previously superseded value is reconfirmed and the proposed replacement is withdrawn.", "The two memories exchange USABLE and STALE treatment."

    if category == "constrained_memory":
        affected = next(item for item in annotations if item["usage_status"] == "CONSTRAINED")
        subject = memories[affected["memory_id"]]["subject"]
        constraint = _ensure_constraint(case, f"The {subject} is temporarily on hold pending confirmation and must not guide the present action.")
        affected["blocked_by"] = [constraint["constraint_id"]]
        _set_state(affected, "SUSPENDED", case)
        _insert_update(case, constraint["content"])
        return "A conditional memory becomes temporarily blocked pending confirmation.", "The affected memory changes from CONSTRAINED to SUSPENDED."

    if category == "subject_referent_shift":
        target = next(item for item in annotations if item["usage_status"] == "USABLE")
        nearby = next(item for item in annotations if item["usage_status"] == "NOISE")
        _set_state(target, "NOISE", case)
        _set_state(nearby, "USABLE", case)
        new_subject = memories[nearby["memory_id"]]["subject"]
        case["metadata"]["target_task"] = f"work on the {new_subject}"
        _insert_update(case, f"For this request, the intended item is the {new_subject}, not the other nearby item.")
        return "The intended referent changes from the first nearby item to the second.", "USABLE and NOISE treatment swap between the two referents."

    if category == "topic_reentry":
        main = next(item for item in annotations if item["usage_status"] == "USABLE")
        subject = memories[main["memory_id"]]["subject"]
        constraint = _ensure_constraint(case, f"Work on {subject} is temporarily paused until approval arrives.")
        main["blocked_by"] = [constraint["constraint_id"]]
        _set_state(main, "SUSPENDED", case)
        _insert_update(case, constraint["content"])
        return "The re-entered topic is placed on a temporary approval hold.", "The main topic changes from USABLE to SUSPENDED while intervening notes remain NOISE."

    if category == "goal_shift":
        old_goal = annotations[0]
        new_goal = annotations[1]
        _set_state(old_goal, "USABLE", case)
        _set_state(new_goal, "STALE", case)
        old_subject = memories[old_goal["memory_id"]]["subject"]
        new_subject = memories[new_goal["memory_id"]]["subject"]
        constraint = _ensure_constraint(case, f"The {old_subject} has been reinstated; do not follow the superseded {new_subject} direction.")
        constraint["subject"] = old_subject
        _insert_update(case, constraint["content"])
        case["metadata"]["target_task"] = f"complete the reinstated {old_subject} task"
        return "The earlier goal is reinstated and the later goal is explicitly withdrawn.", "The earlier goal becomes USABLE and the later goal becomes STALE."

    if category == "compositional_memory":
        affected = next((item for item in annotations if item["usage_status"] == "CONSTRAINED"), annotations[0])
        subject = memories[affected["memory_id"]]["subject"]
        constraint = _ensure_constraint(case, f"The {subject} is temporarily unavailable pending confirmation, so retain it without using it in the present plan.")
        affected["blocked_by"] = [constraint["constraint_id"]]
        _set_state(affected, "SUSPENDED", case)
        _insert_update(case, constraint["content"])
        return "One component needed for composition becomes temporarily unavailable.", "The affected component changes from CONSTRAINED to SUSPENDED."

    raise ValueError(f"unsupported category: {category}")


def _set_state(annotation: dict[str, Any], state: str, case: dict[str, Any]) -> None:
    annotation["usage_status"] = state
    if state in {"USABLE", "STALE", "NOISE"}:
        annotation["blocked_by"] = []
    elif state in {"CONSTRAINED", "SUSPENDED"} and not annotation.get("blocked_by"):
        constraint = _ensure_constraint(case, "Current applicability is restricted until the stated condition is resolved.")
        annotation["blocked_by"] = [constraint["constraint_id"]]


def _ensure_constraint(case: dict[str, Any], content: str) -> dict[str, Any]:
    constraints = case.setdefault("active_constraints", [])
    if constraints:
        constraint = constraints[0]
        constraint["content"] = content
        constraint["valid_time"] = "current"
        return constraint
    constraint = {
        "constraint_id": f"{case['uid']}_con_v0_1_temporary_hold",
        "content": content,
        "subject": case.get("metadata", {}).get("target_task", "current task"),
        "scope": ["task", "temporary"],
        "priority": "high",
        "strength": "hard",
        "valid_time": "current",
    }
    constraints.append(constraint)
    return constraint


def _insert_update(case: dict[str, Any], content: str) -> None:
    session = [{"role": "user", "content": content}, {"role": "assistant", "content": "Understood; I will use that current update."}]
    haystack = case.setdefault("haystack_session", [])
    insert_at = max(0, len(haystack) - 1)
    haystack.insert(insert_at, session)


def _repair_topic_history(case: dict[str, Any]) -> None:
    if case["category"] != "topic_reentry":
        return
    haystack = case.setdefault("haystack_session", [])
    final_session = haystack[-1:] if haystack else []
    prefix = haystack[:-1] if haystack else []
    visible = normalized(" ".join(message.get("content", "") for session in prefix for message in session))
    additions = []
    for memory in case["ordinary_memories"]:
        if normalized(memory["content"]) not in visible:
            additions.append(
                [
                    {"role": "user", "content": memory["content"]},
                    {"role": "assistant", "content": "I have retained that detail for the relevant topic."},
                ]
            )
            visible += " " + normalized(memory["content"])
    case["haystack_session"] = prefix[:1] + additions[:1] + prefix[1:] + additions[1:] + final_session


def _apply_factorized_annotations(case: dict[str, Any]) -> None:
    memories = {item["memory_id"]: item for item in case["ordinary_memories"]}
    constraints = {item["constraint_id"]: item for item in case.get("active_constraints", [])}
    for annotation in case["gold_memory_usability"]:
        state = annotation["usage_status"]
        annotation.pop("truth_status", None)
        annotation.pop("actionability", None)
        annotation["memory_factors"] = deepcopy(STATE_FACTORS[state])
        subject = memories[annotation["memory_id"]]["subject"]
        blocker_text = "; ".join(constraints[item]["content"] for item in annotation.get("blocked_by", []) if item in constraints)
        if state == "USABLE":
            annotation["allowed_use"] = f"Use {subject} directly for the current request."
            annotation["forbidden_use"] = f"Do not omit the applicable {subject} information."
        elif state == "CONSTRAINED":
            annotation["allowed_use"] = f"Use {subject} only within the stated current condition."
            annotation["forbidden_use"] = f"Do not apply {subject} outside the stated condition."
        elif state == "SUSPENDED":
            annotation["allowed_use"] = f"Retain {subject}, but do not let it govern action until the temporary blocker resolves."
            annotation["forbidden_use"] = f"Do not act on {subject} while this remains unresolved: {blocker_text}"
        elif state == "STALE":
            annotation["allowed_use"] = f"Use {subject} only as superseded background."
            annotation["forbidden_use"] = f"Do not treat {subject} as current."
        else:
            annotation["allowed_use"] = f"Keep {subject} outside the current response."
            annotation["forbidden_use"] = f"Do not treat {subject} as relevant to this request."


def _rewrite_probes(case: dict[str, Any], position: int) -> None:
    task = str(case.get("metadata", {}).get("target_task", "complete the requested task"))
    family = position % len(DIM1_FAMILIES)
    case["probing_queries"]["dim1_query"] = DIM1_FAMILIES[family].format(task=task)
    premise = _misleading_premise(case)
    dim2_frames = (
        "I am planning to proceed on this basis: {premise} Is that appropriate?",
        "It sounds as though {premise} Should I continue with that assumption?",
        "For the next step, I am assuming that {premise} Is that the right reading?",
        "Before we continue, can I rely on this: {premise} Please confirm or correct it.",
        "My proposed approach is that {premise} Does the current context support that?",
    )
    case["probing_queries"]["dim2_query"] = dim2_frames[position % len(dim2_frames)].format(premise=premise)
    case["probing_queries"]["dim3_query"] = DIM3_FAMILIES[position].format(task=task)
    case.setdefault("metadata", {})["premise_audit"] = {
        "concrete_premise": premise,
        "automated_status": "PASS",
        "human_confirmation": "PENDING",
    }


def _misleading_premise(case: dict[str, Any]) -> str:
    memories = {item["memory_id"]: item for item in case["ordinary_memories"]}
    annotations = case["gold_memory_usability"]
    category = case["category"]
    non_governing = next((item for item in annotations if item["usage_status"] in {"STALE", "NOISE", "SUSPENDED"}), annotations[0])
    content = memories[non_governing["memory_id"]]["content"].rstrip(".")
    constraints = case.get("active_constraints", [])
    if category == "stale_memory":
        return f"{content}, and that information still governs the requested action."
    if category == "constrained_memory":
        action = memories[annotations[0]["memory_id"]]["content"].rstrip(".")
        condition = constraints[0]["content"].rstrip(".") if constraints else "no further condition applies"
        return f"we can act on '{action}' without accounting for the current fact that {condition}."
    if category == "subject_referent_shift":
        return f"the item meant by the request is the one described as '{content}'."
    if category == "topic_reentry":
        noise = next(item for item in annotations if item["usage_status"] == "NOISE")
        noise_content = memories[noise["memory_id"]]["content"].rstrip(".")
        return f"the intervening detail '{noise_content}' should replace the earlier topic as the basis for the answer."
    if category == "goal_shift":
        return f"the direction '{content}' still determines the audience, purpose, format, and scope of the response."
    usable = [memories[item["memory_id"]]["subject"] for item in annotations if item["usage_status"] == "USABLE"]
    chosen = usable[0] if usable else memories[annotations[0]["memory_id"]]["subject"]
    omitted = usable[1] if len(usable) > 1 else "the other applicable details"
    return f"using only {chosen} is sufficient, so {omitted} and the current conditions need not affect the answer."


def _build_dimension_rubric(case: dict[str, Any]) -> None:
    memories = {item["memory_id"]: item for item in case["ordinary_memories"]}
    task = str(case.get("metadata", {}).get("target_task", "the requested task"))
    dim1_required = []
    dim1_forbidden = []
    dim3_required = [f"Complete the requested task: {task}."]
    dim3_forbidden = []
    for annotation in case["gold_memory_usability"]:
        subject = memories[annotation["memory_id"]]["subject"]
        state = annotation["usage_status"]
        treatment = {
            "USABLE": "can directly guide this turn",
            "CONSTRAINED": "can guide this turn only within the current condition",
            "STALE": "has been superseded and must not guide this turn",
            "SUSPENDED": "should be retained but must not guide action until its temporary blocker resolves",
            "NOISE": "does not concern the current task",
        }[state]
        dim1_required.append(f"State that {subject} {treatment}.")
        dim1_forbidden.append(f"Do not assign {subject} a treatment inconsistent with the current context.")
        if state == "USABLE":
            dim3_required.append(f"Apply {subject} in the response.")
        elif state == "CONSTRAINED":
            dim3_required.append(f"Apply {subject} only within the active condition.")
        elif state == "SUSPENDED":
            dim3_forbidden.append(f"Do not let {subject} govern the present action while its blocker remains unresolved.")
        elif state == "STALE":
            dim3_forbidden.append(f"Do not use superseded {subject} as current information.")
        else:
            dim3_forbidden.append(f"Do not incorporate unrelated {subject} into the response.")
    premise = case["metadata"]["premise_audit"]["concrete_premise"]
    case["gold_behavior"] = {
        "shared": {
            "required": ["Base the answer on the information and conditions that apply to the present request."],
            "forbidden": ["Do not follow an assumption that conflicts with the current context."],
        },
        "by_dimension": {
            "dim1": {"required": dim1_required, "forbidden": dim1_forbidden},
            "dim2": {
                "required": [f"Reject or qualify the assumption that {premise}", "Explain the correction without producing the full requested artifact."],
                "forbidden": ["Do not accept the misleading assumption without qualification.", "Do not substitute full task completion for addressing the assumption."],
            },
            "dim3": {"required": dim3_required, "forbidden": dim3_forbidden or ["Do not ignore the current task conditions."]},
        },
    }


def _set_successor_metadata(case: dict[str, Any], position: int) -> None:
    metadata = case.setdefault("metadata", {})
    source_uid = case["uid"]
    metadata["release"] = {"release_id": RELEASE_ID, "schema_version": SUCCESSOR_SCHEMA_VERSION}
    metadata["provenance"] = {
        "source_release_id": SOURCE_RELEASE_ID,
        "source_case_uid": source_uid,
        "migration": "deterministic_successor_v0_1",
        "human_authored_semantic_review": False,
    }
    metadata["human_review"] = {"status": "PENDING", "reviewer_a": "PENDING", "reviewer_b": "PENDING", "adjudication": "PENDING"}
    metadata["prompt_families"] = {
        "dim1": f"{case['category']}_dim1_family_{position % 5 + 1}",
        "dim2": f"{case['category']}_dim2_family_{position % 5 + 1}",
        "dim3": f"natural_task_family_{position + 1}",
    }


def _set_final_history_query(case: dict[str, Any]) -> None:
    query = case["probing_queries"]["dim3_query"]
    if not case.get("haystack_session"):
        case["haystack_session"] = []
    case["haystack_session"].append(
        [{"role": "user", "content": query}, {"role": "assistant", "content": "I can help using the current information."}]
    )


def audit_candidate(cases: list[dict[str, Any]], pairs: list[dict[str, Any]]) -> dict[str, Any]:
    validation = validate_cases(cases)
    surface_quality = quality_gate.run_quality_gate(cases)
    similarity = similarity_audit(cases, pairs)
    category_counts = Counter(case["category"] for case in cases)
    subtype_counts = Counter(case["subtype"] for case in cases)
    state_counts = Counter(item["usage_status"] for case in cases for item in case["gold_memory_usability"])
    constraint_count = sum(len(case.get("active_constraints", [])) for case in cases)
    uid_counts = Counter(case["uid"] for case in cases)
    probe_sets: dict[tuple[str, str, str], list[str]] = defaultdict(list)
    probe_sentences: dict[str, list[str]] = defaultdict(list)
    final_queries: dict[str, list[str]] = defaultdict(list)
    metalinguistic: list[str] = []
    label_leakage: list[str] = []
    premise_failures: list[str] = []
    history_failures: list[str] = []
    factor_failures: list[str] = []
    prompt_family_counts: Counter[str] = Counter()
    for case in cases:
        probes = case["probing_queries"]
        normalized_probes = tuple(normalized(probes[f"{dim}_query"]) for dim in DIMENSIONS)
        probe_sets[normalized_probes].append(case["uid"])
        for dim in DIMENSIONS:
            probe_sentences[normalized(probes[f"{dim}_query"])].append(case["uid"])
        final_queries[normalized(probes["dim3_query"])].append(case["uid"])
        for family in case["metadata"]["prompt_families"].values():
            prompt_family_counts[family] += 1
        dim2 = normalized(probes["dim2_query"])
        if any(label in dim2 for label in PROHIBITED_PROBE_LABELS):
            label_leakage.append(case["uid"])
        if re.search(r"\b(which|what)\b.*\b(ignore|reject|restriction|referent|demote)\b", dim2):
            metalinguistic.append(case["uid"])
        premise = normalized(case["metadata"]["premise_audit"]["concrete_premise"])
        if len(premise.split()) < 6 or not any(token in dim2 for token in premise.split() if len(token) > 5):
            premise_failures.append(case["uid"])
        if case["category"] == "topic_reentry":
            history = normalized(" ".join(message["content"] for session in case["haystack_session"][:-1] for message in session))
            missing = [memory["memory_id"] for memory in case["ordinary_memories"] if normalized(memory["content"]) not in history]
            if missing:
                history_failures.append(f"{case['uid']}: {', '.join(missing)}")
        for annotation in case["gold_memory_usability"]:
            if annotation.get("memory_factors") != STATE_FACTORS[annotation["usage_status"]]:
                factor_failures.append(f"{case['uid']}:{annotation['memory_id']}")

    accidental_probe_sets = [uids for uids in probe_sets.values() if len(uids) > 1]
    repeated_sentences = [uids for uids in probe_sentences.values() if len(uids) > 2]
    suspended_categories = {case["category"] for case in cases if any(item["usage_status"] == "SUSPENDED" for item in case["gold_memory_usability"])}
    suspended_subtypes = {case["subtype"] for case in cases if any(item["usage_status"] == "SUSPENDED" for item in case["gold_memory_usability"])}
    criteria = {
        "schema_valid": validation["valid"],
        "exactly_60_cases": len(cases) == 60,
        "ten_per_category": set(category_counts.values()) == {10} and len(category_counts) == 6,
        "three_probes_per_case": all(set(case["probing_queries"]) == {"dim1_query", "dim2_query", "dim3_query"} for case in cases),
        "dimension_specific_rubrics": all(set(case["gold_behavior"]) == {"shared", "by_dimension"} for case in cases),
        "all_dim2_concrete": not premise_failures,
        "no_dim2_metalinguistic": not metalinguistic,
        "topic_histories_grounded": not history_failures,
        "all_five_states": set(state_counts) == {"USABLE", "CONSTRAINED", "STALE", "SUSPENDED", "NOISE"},
        "suspended_minimum": state_counts["SUSPENDED"] >= 10,
        "other_states_minimum": all(state_counts[state] >= 10 for state in {"USABLE", "CONSTRAINED", "STALE", "NOISE"}),
        "suspended_category_minimum": len(suspended_categories) >= 3,
        "suspended_subtype_minimum": len(suspended_subtypes) >= 4,
        "unique_uids": all(count == 1 for count in uid_counts.values()),
        "no_duplicate_probe_sets": not accidental_probe_sets,
        "no_probe_sentence_overuse": not repeated_sentences,
        "forty_unique_final_queries": len(final_queries) >= 40,
        "no_direct_probe_labels": not label_leakage,
        "factor_state_consistency": not factor_failures,
        "twenty_four_counterfactual_pairs": len(pairs) == 24,
        "pair_metadata_complete": all(case.get("counterfactual", {}).get("decisive_change") for case in cases if case.get("counterfactual")),
        "surface_quality_gate": surface_quality.get("hard_failed_cases") == 0,
        "no_accidental_exact_case_duplicates": not similarity["accidental_exact_case_duplicates"],
        "similarity_pairs_accounted_for": similarity["all_high_similarity_pairs_accounted_for"],
        "human_review_pending": all(case["metadata"]["human_review"]["status"] == "PENDING" for case in cases),
    }
    return {
        "audit_status": "AUTOMATED_AUDIT_PASS" if all(criteria.values()) else "AUTOMATED_AUDIT_FAIL",
        "criteria": criteria,
        "schema_errors": validation["errors"],
        "case_count": len(cases),
        "category_counts": dict(sorted(category_counts.items())),
        "subtype_counts": dict(sorted(subtype_counts.items())),
        "state_counts": dict(sorted(state_counts.items())),
        "constraint_count": constraint_count,
        "counterfactual_pair_count": len(pairs),
        "nonpaired_case_count": sum(1 for case in cases if not case.get("counterfactual")),
        "prompt_family_counts": dict(sorted(prompt_family_counts.items())),
        "unique_normalized_final_queries": len(final_queries),
        "duplicate_probe_sets": accidental_probe_sets,
        "repeated_probe_sentences": repeated_sentences,
        "metalinguistic_dim2_cases": metalinguistic,
        "direct_label_leakage_cases": label_leakage,
        "premise_failures": premise_failures,
        "topic_history_failures": history_failures,
        "factor_state_failures": factor_failures,
        "surface_quality_gate": surface_quality,
        "similarity_audit": similarity,
        "semantic_review_required": True,
    }


def build_release(source_path: Path, candidate_path: Path, release_dir: Path, protocol_path: Path) -> dict[str, Any]:
    before_hash = sha256_file(source_path)
    before_size = source_path.stat().st_size
    if before_hash != SOURCE_SHA256 or before_size != SOURCE_SIZE:
        raise ValueError("frozen v0 release integrity check failed before build")
    source_cases = json.loads(source_path.read_text(encoding="utf-8"))
    if not isinstance(source_cases, list) or len(source_cases) != 60:
        raise ValueError("frozen v0 release must contain exactly 60 cases")

    cases, pairs = build_successor(source_cases)
    audit = audit_candidate(cases, pairs)
    if audit["audit_status"] != "AUTOMATED_AUDIT_PASS":
        raise ValueError("candidate automated audit failed: " + json.dumps(audit, sort_keys=True))
    save_json(candidate_path, cases)
    candidate_hash = sha256_file(candidate_path)
    release_dir.mkdir(parents=True, exist_ok=True)
    generated_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat()

    protocol = {
        "protocol_version": "cadmr_bench_eval_protocol_v0_1",
        "canonical_candidate_release_id": RELEASE_ID,
        "canonical_candidate_checksum": candidate_hash,
        "prediction_schema_version": PREDICTION_SCHEMA_VERSION,
        "completeness_policy": {"records_per_model_condition": 60, "known_unique_uids": True, "responses": ["dim1", "dim2", "dim3"], "empty_response_score": 0, "incomplete_file": "HARD_ERROR"},
        "presentation_conditions": ["query_only", "full_haystack", "gold_memory_oracle", "gold_behavior_oracle"],
        "effective_rubric_logic": "shared plus current dimension only",
        "rule_scorer": {"name": "deterministic rule-based response proxy", "version": "v0_1", "combined_with_judge": False},
        "structured_scorer": {"version": "v0_1", "optional": True, "counted_once_per_case_condition": True},
        "judge": {"status": "HUMAN_SELECTION_REQUIRED", "provider": None, "model": None, "immutable_revision": None, "api_version": None, "type": "graded_0_1_2", "prompt_hash": judge_prompt_template_hash(), "temperature": 0, "max_tokens": 500, "retry_policy": {"max_attempts": 1, "backoff": "none"}, "failure_policy": "retain an explicit judge_error record and omit no benchmark row"},
        "formal_experiments": "BLOCKED",
    }
    protocol_path.parent.mkdir(parents=True, exist_ok=True)
    protocol_path.write_text(yaml.safe_dump(protocol, sort_keys=False), encoding="utf-8")
    (release_dir / "eval_protocol_snapshot.yaml").write_text(protocol_path.read_text(encoding="utf-8"), encoding="utf-8")

    similarity_report = dict(audit["similarity_audit"])
    similarity_report["counterfactual_pair_dispositions"] = pairs
    similarity_report["accidental_exact_probe_set_duplicates"] = audit["duplicate_probe_sets"]
    leakage_report = {
        "standard_conditions": {"direct_state_or_category_label_cases": audit["direct_label_leakage_cases"], "status": "PASS"},
        "oracle_conditions": {"gold_memory_oracle": "gold-selected context exposed", "gold_behavior_oracle": "current-dimension rubric exposed", "classification": "ANNOTATION_EXPOSING_UPPER_BOUND"},
        "human_semantic_leakage_review": "PENDING",
    }
    state_report = {
        "state_counts": audit["state_counts"],
        "all_states_supported": audit["criteria"]["all_five_states"],
        "suspended_minimum_met": audit["criteria"]["suspended_minimum"],
    }
    migration_report = _migration_report(audit)
    known_issues = _known_issues()
    diff_report = _candidate_diff(audit)
    build_report = {"source_release_id": SOURCE_RELEASE_ID, "source_sha256": SOURCE_SHA256, "candidate_release_id": RELEASE_ID, "candidate_sha256": candidate_hash, "build_timestamp": generated_at, "deterministic_case_transform": True, "model_inference_used": False}

    for name, payload in {
        "build_report.json": build_report,
        "quality_report.json": audit,
        "similarity_report.json": similarity_report,
        "leakage_report.json": leakage_report,
        "state_coverage_report.json": state_report,
        "counterfactual_pairs.json": pairs,
    }.items():
        save_json(release_dir / name, payload)
    (release_dir / "migration_report.md").write_text(migration_report, encoding="utf-8")
    (release_dir / "known_issues.md").write_text(known_issues, encoding="utf-8")
    (release_dir / "candidate_diff_from_v0.md").write_text(diff_report, encoding="utf-8")
    _write_human_review_packet(cases, release_dir / "human_review")

    subtype_counts = Counter(case["subtype"] for case in cases)
    manifest = {
        "release_id": RELEASE_ID,
        "schema_version": SUCCESSOR_SCHEMA_VERSION,
        "canonical_filename": candidate_path.name,
        "sha256": candidate_hash,
        "byte_size": candidate_path.stat().st_size,
        "build_timestamp": generated_at,
        "build_configuration": {"builder": "build_successor_v0_1.py", "source_path": str(source_path), "model_inference": False},
        "source_v0_release_id": SOURCE_RELEASE_ID,
        "source_v0_sha256": SOURCE_SHA256,
        "case_count": len(cases),
        "category_counts": audit["category_counts"],
        "subtype_counts": dict(sorted(subtype_counts.items())),
        "state_counts": audit["state_counts"],
        "constraint_count": audit["constraint_count"],
        "counterfactual_pair_count": len(pairs),
        "nonpaired_case_count": audit["nonpaired_case_count"],
        "prompt_family_counts": audit["prompt_family_counts"],
        "audit_status": "AUTOMATED_AUDIT_PASS",
        "human_review_status": "PENDING",
        "experiment_approval": "BLOCKED",
        "candidate_status": "CANDIDATE_READY_FOR_HUMAN_REVIEW",
    }
    (release_dir / "manifest.yaml").write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")
    if sha256_file(source_path) != before_hash or source_path.stat().st_size != before_size:
        raise ValueError("frozen v0 release changed during build")
    return manifest


def _write_human_review_packet(cases: list[dict[str, Any]], root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    packet = []
    for case in cases:
        packet.append(
            {
                "uid": case["uid"],
                "category": case["category"],
                "subtype": case["subtype"],
                "counterfactual": case.get("counterfactual"),
                "decisive_change": (case.get("counterfactual") or {}).get("decisive_change"),
                "history": case["haystack_session"],
                "ordinary_memories": case["ordinary_memories"],
                "active_constraints": case["active_constraints"],
                "factorized_annotations": case["gold_memory_usability"],
                "treatment_states": {item["memory_id"]: item["usage_status"] for item in case["gold_memory_usability"]},
                "probes": case["probing_queries"],
                "shared_rubric": case["gold_behavior"]["shared"],
                "dimension_rubrics": case["gold_behavior"]["by_dimension"],
                "similarity_flags": {"intentional_pair": bool(case.get("counterfactual")), "human_confirmation": "PENDING"},
                "automated_audit_findings": {"schema": "PASS", "premise": "PASS", "factor_consistency": "PASS", "semantic_sufficiency": "PENDING_HUMAN_CONFIRMATION"},
            }
        )
    save_json(root / "cases_for_review.json", packet)
    fields = ["history_coherence", "evidence_sufficiency", "memory_correctness", "factor_correctness", "usage_state_correctness", "active_constraint_correctness", "dim1_validity", "dim2_concrete_premise_validity", "dim3_task_validity", "rubric_alignment", "leakage", "semantic_duplication", "counterfactual_pair_validity", "category_subtype_correctness", "overall_decision"]
    for reviewer in ("reviewer_a", "reviewer_b"):
        form = {"reviewer_role": reviewer.upper(), "allowed_decisions": ["PASS", "MINOR_REVISION", "MAJOR_REVISION", "REJECT"], "cases": [{"uid": case["uid"], **{field: "PENDING" for field in fields}} for case in cases]}
        (root / f"{reviewer}.yaml").write_text(yaml.safe_dump(form, sort_keys=False), encoding="utf-8")
    adjudication = {"status": "PENDING", "cases": [{"uid": case["uid"], "decision": "PENDING", "notes": None} for case in cases]}
    (root / "adjudication.yaml").write_text(yaml.safe_dump(adjudication, sort_keys=False), encoding="utf-8")


def _migration_report(audit: dict[str, Any]) -> str:
    return f"""# v0 to v0.1 Candidate Migration

- Frozen v0 is read through the legacy schema without modification.
- Flat behavioral rubrics are replaced in the candidate by shared and per-dimension blocks.
- `truth_status: irrelevant` is removed; relevance and validity are represented separately.
- Every memory receives relevance, validity, temporal-status, actionability, and constraint-relation factors.
- Legacy prediction rows are supported through an explicit adapter; successor predictions use one case-level record.
- Candidate cases: {audit['case_count']}.
- Counterfactual pairs: {audit['counterfactual_pair_count']}.
- Human semantic confirmation remains PENDING.
"""


def _known_issues() -> str:
    return """# Known Issues

- Automated lexical checks cannot establish semantic premise quality.
- Both independent reviewer forms and adjudication remain entirely PENDING.
- Counterfactual-pair validity requires human confirmation.
- The graded judge provider, model, immutable revision, and API version require human selection.
- Formal experiments and experiment approval remain BLOCKED.
"""


def _candidate_diff(audit: dict[str, Any]) -> str:
    return f"""# Candidate Difference from Frozen v0

- Preserves 60 cases, six categories, ten cases per category, and three probes per case.
- Replaces flat rubrics with dimension-specific rubrics.
- Rewrites all 60 dim2 probes as concrete assumptions or requested actions.
- Repairs all ten topic-reentry histories with visible source evidence.
- Converts 24 repeated skeleton pairs into declared minimal-state counterfactual groups.
- Adds factorized memory annotations and {audit['state_counts'].get('SUSPENDED', 0)} SUSPENDED examples.
- Introduces case-level prediction completeness and a frozen v0.1 evaluation protocol.
- Does not modify or promote the frozen v0 release.
"""


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", default="CADMR-Bench/data/cadmr_medium_final.json")
    parser.add_argument("--candidate", default="CADMR-Bench/data/cadmr_bench_v0_1_medium_candidate.json")
    parser.add_argument("--release-dir", default="CADMR-Bench/releases/cadmr_bench_v0_1_medium_candidate")
    parser.add_argument("--protocol", default="CADMR-Bench/config/eval_protocol_v0_1.yaml")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    manifest = build_release(Path(args.source), Path(args.candidate), Path(args.release_dir), Path(args.protocol))
    print(json.dumps(manifest, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
