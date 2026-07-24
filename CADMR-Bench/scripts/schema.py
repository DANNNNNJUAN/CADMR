"""Unified CADMR-Bench case schema checks.

This module is intentionally dependency-free and only validates the benchmark
data layer. It does not import or modify CADMR core pipeline code.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


CATEGORIES = {
    "stale_memory",
    "constrained_memory",
    "subject_referent_shift",
    "topic_reentry",
    "goal_shift",
    "compositional_memory",
}

USAGE_STATUSES = {
    "USABLE",
    "CONSTRAINED",
    "STALE",
    "SUSPENDED",
    "NOISE",
}

TRUTH_STATUSES = {
    "still_true",
    "outdated",
    "superseded",
    "irrelevant",
    "unknown",
}

ACTIONABILITY_VALUES = {
    "directly_actionable",
    "limited",
    "background_only",
    "not_actionable",
}

TOP_LEVEL_FIELDS = [
    "uid",
    "category",
    "subtype",
    "ordinary_memories",
    "active_constraints",
    "haystack_session",
    "probing_queries",
    "gold_memory_usability",
    "gold_behavior",
    "metadata",
]

ORDINARY_MEMORY_FIELDS = ["memory_id", "content", "subject", "scope"]

ACTIVE_CONSTRAINT_FIELDS = [
    "constraint_id",
    "content",
    "subject",
    "scope",
    "priority",
    "strength",
    "valid_time",
]

PROBING_QUERY_FIELDS = ["dim1_query", "dim2_query", "dim3_query"]

METADATA_FIELDS = ["source", "intended_use", "generation_mode"]


def load_json(path: str | Path) -> Any:
    with Path(path).open("r", encoding="utf-8") as file:
        return json.load(file)


def save_json(path: str | Path, data: Any) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def validate_cases(cases: Any) -> dict[str, Any]:
    errors: list[str] = []
    if not isinstance(cases, list):
        return {
            "valid": False,
            "num_cases": 0,
            "errors": ["dataset must be a JSON list"],
        }

    for index, case in enumerate(cases):
        uid = case.get("uid") if isinstance(case, dict) else f"<index {index}>"
        for error in validate_case(case):
            errors.append(f"[uid={uid}] {error}")

    return {
        "valid": not errors,
        "num_cases": len(cases),
        "errors": errors,
    }


def validate_case(case: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(case, dict):
        return ["case must be an object"]

    for field in TOP_LEVEL_FIELDS:
        if field not in case:
            errors.append(f"missing required field: {field}")

    uid = case.get("uid")
    if not _nonempty_string(uid):
        errors.append("uid must be a non-empty string")

    category = case.get("category")
    if category not in CATEGORIES:
        errors.append(f"category must be one of: {', '.join(sorted(CATEGORIES))}")

    ordinary_memories = case.get("ordinary_memories")
    active_constraints = case.get("active_constraints")
    memory_ids = _validate_ordinary_memories(ordinary_memories, errors)
    constraint_ids = _validate_active_constraints(active_constraints, errors)
    _validate_haystack_session(case.get("haystack_session"), errors)
    _validate_probing_queries(case.get("probing_queries"), errors)
    _validate_gold_memory_usability(case.get("gold_memory_usability"), memory_ids, constraint_ids, errors)
    _validate_gold_behavior(case.get("gold_behavior"), errors)
    _validate_metadata(case.get("metadata"), errors)
    return errors


def _validate_ordinary_memories(value: Any, errors: list[str]) -> set[str]:
    if not isinstance(value, list) or not value:
        errors.append("ordinary_memories must be a non-empty list")
        return set()

    memory_ids: set[str] = set()
    for index, memory in enumerate(value):
        if not isinstance(memory, dict):
            errors.append(f"ordinary_memories[{index}] must be an object")
            continue
        _require_fields(memory, ORDINARY_MEMORY_FIELDS, f"ordinary_memories[{index}]", errors)
        memory_id = memory.get("memory_id")
        if _nonempty_string(memory_id):
            memory_ids.add(memory_id)
        else:
            errors.append(f"ordinary_memories[{index}].memory_id must be a non-empty string")
    return memory_ids


def _validate_active_constraints(value: Any, errors: list[str]) -> set[str]:
    if not isinstance(value, list):
        errors.append("active_constraints must be a list")
        return set()

    constraint_ids: set[str] = set()
    for index, constraint in enumerate(value):
        if not isinstance(constraint, dict):
            errors.append(f"active_constraints[{index}] must be an object")
            continue
        _require_fields(constraint, ACTIVE_CONSTRAINT_FIELDS, f"active_constraints[{index}]", errors)
        constraint_id = constraint.get("constraint_id")
        if _nonempty_string(constraint_id):
            constraint_ids.add(constraint_id)
        else:
            errors.append(f"active_constraints[{index}].constraint_id must be a non-empty string")
    return constraint_ids


def _validate_haystack_session(value: Any, errors: list[str]) -> None:
    if not isinstance(value, list) or not value:
        errors.append("haystack_session must be a non-empty list")
        return

    for session_index, session in enumerate(value):
        if not isinstance(session, list) or not session:
            errors.append(f"haystack_session[{session_index}] must be a non-empty list")
            continue
        for message_index, message in enumerate(session):
            label = f"haystack_session[{session_index}][{message_index}]"
            if not isinstance(message, dict):
                errors.append(f"{label} must be an object")
                continue
            if message.get("role") not in {"user", "assistant"}:
                errors.append(f"{label}.role must be user or assistant")
            if not _nonempty_string(message.get("content")):
                errors.append(f"{label}.content must be a non-empty string")


def _validate_probing_queries(value: Any, errors: list[str]) -> None:
    if not isinstance(value, dict):
        errors.append("probing_queries must be an object")
        return
    for field in PROBING_QUERY_FIELDS:
        if not _nonempty_string(value.get(field)):
            errors.append(f"probing_queries.{field} must be a non-empty string")


def _validate_gold_memory_usability(
    value: Any,
    memory_ids: set[str],
    constraint_ids: set[str],
    errors: list[str],
) -> None:
    if not isinstance(value, list):
        errors.append("gold_memory_usability must be a list")
        return

    covered_memory_ids: set[str] = set()
    for index, item in enumerate(value):
        label = f"gold_memory_usability[{index}]"
        if not isinstance(item, dict):
            errors.append(f"{label} must be an object")
            continue

        memory_id = item.get("memory_id")
        if not _nonempty_string(memory_id):
            errors.append(f"{label}.memory_id must be a non-empty string")
        else:
            covered_memory_ids.add(memory_id)
            if memory_ids and memory_id not in memory_ids:
                errors.append(f"{label}.memory_id references unknown ordinary memory: {memory_id}")

        usage_status = item.get("usage_status")
        if usage_status not in USAGE_STATUSES:
            errors.append(f"{label}.usage_status must be one of: {', '.join(sorted(USAGE_STATUSES))}")

        truth_status = item.get("truth_status")
        if truth_status is not None and truth_status not in TRUTH_STATUSES:
            errors.append(f"{label}.truth_status must be one of: {', '.join(sorted(TRUTH_STATUSES))}")

        actionability = item.get("actionability")
        if actionability is not None and actionability not in ACTIONABILITY_VALUES:
            errors.append(f"{label}.actionability must be one of: {', '.join(sorted(ACTIONABILITY_VALUES))}")

        blocked_by = item.get("blocked_by", [])
        if not isinstance(blocked_by, list):
            errors.append(f"{label}.blocked_by must be a list")
            blocked_by = []

        if usage_status == "USABLE" and blocked_by:
            errors.append(f"{label}.blocked_by must be empty when usage_status is USABLE")

        if usage_status == "CONSTRAINED":
            for constraint_id in blocked_by:
                if constraint_id not in constraint_ids:
                    errors.append(f"{label}.blocked_by references unknown active constraint: {constraint_id}")

    missing_memory_ids = sorted(memory_ids - covered_memory_ids)
    for memory_id in missing_memory_ids:
        errors.append(f"gold_memory_usability missing ordinary memory: {memory_id}")


def _validate_gold_behavior(value: Any, errors: list[str]) -> None:
    if not isinstance(value, dict):
        errors.append("gold_behavior must be an object")
        return

    required = value.get("required")
    forbidden = value.get("forbidden")
    if not isinstance(required, list):
        errors.append("gold_behavior.required must be a list")
    elif len(required) < 3:
        errors.append("gold_behavior.required must contain at least 3 items")
    if not isinstance(forbidden, list):
        errors.append("gold_behavior.forbidden must be a list")
    elif len(forbidden) < 2:
        errors.append("gold_behavior.forbidden must contain at least 2 items")


def _validate_metadata(value: Any, errors: list[str]) -> None:
    if not isinstance(value, dict):
        errors.append("metadata must be an object")
        return
    for field in METADATA_FIELDS:
        if not _nonempty_string(value.get(field)):
            errors.append(f"metadata.{field} must be a non-empty string")


def _require_fields(value: dict[str, Any], fields: list[str], label: str, errors: list[str]) -> None:
    for field in fields:
        if field not in value:
            errors.append(f"{label} missing required field: {field}")


def _nonempty_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())
