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

SUCCESSOR_SCHEMA_VERSION = "cadmr_bench_schema_v0_1"
DIMENSIONS = ("dim1", "dim2", "dim3")
FACTOR_VALUES = {
    "relevance": {"RELEVANT", "PARTIALLY_RELEVANT", "IRRELEVANT"},
    "validity": {"VALID", "INVALIDATED", "UNCERTAIN"},
    "temporal_status": {"CURRENT", "TEMPORARILY_BLOCKED", "EXPIRED", "SUPERSEDED", "UNKNOWN"},
    "actionability": {"DIRECT", "CONDITIONAL", "CONTEXT_ONLY", "NON_ACTIONABLE"},
    "constraint_relation": {"NONE", "CONSTRAINED", "BLOCKED", "NOT_APPLICABLE"},
}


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
    successor = is_successor_case(case)
    _validate_gold_memory_usability(
        case.get("gold_memory_usability"), memory_ids, constraint_ids, errors, successor=successor
    )
    _validate_gold_behavior(case.get("gold_behavior"), errors, successor=successor)
    _validate_metadata(case.get("metadata"), errors)
    if successor:
        _validate_successor_metadata(case.get("metadata"), errors)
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
            if memory_id in memory_ids:
                errors.append(f"ordinary_memories[{index}].memory_id must be unique: {memory_id}")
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
            if constraint_id in constraint_ids:
                errors.append(f"active_constraints[{index}].constraint_id must be unique: {constraint_id}")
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
    *,
    successor: bool = False,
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

        if usage_status == "SUSPENDED" and successor:
            if not blocked_by:
                errors.append(f"{label}.blocked_by must identify the temporary blocker for SUSPENDED")
            for constraint_id in blocked_by:
                if constraint_id not in constraint_ids:
                    errors.append(f"{label}.blocked_by references unknown active constraint: {constraint_id}")

        if successor:
            factors = item.get("memory_factors")
            _validate_memory_factors(factors, usage_status, label, errors)
            if usage_status == "NOISE" and truth_status == "irrelevant":
                errors.append(
                    f"{label}.truth_status must not encode irrelevance in successor schema; use memory_factors.relevance"
                )

    missing_memory_ids = sorted(memory_ids - covered_memory_ids)
    for memory_id in missing_memory_ids:
        errors.append(f"gold_memory_usability missing ordinary memory: {memory_id}")


def _validate_gold_behavior(value: Any, errors: list[str], *, successor: bool = False) -> None:
    if not isinstance(value, dict):
        errors.append("gold_behavior must be an object")
        return

    if successor:
        if set(value) != {"shared", "by_dimension"}:
            errors.append("successor gold_behavior must contain only shared and by_dimension")
        _validate_rubric_block(value.get("shared"), "gold_behavior.shared", errors)
        by_dimension = value.get("by_dimension")
        if not isinstance(by_dimension, dict):
            errors.append("gold_behavior.by_dimension must be an object")
            return
        for dim in DIMENSIONS:
            _validate_rubric_block(by_dimension.get(dim), f"gold_behavior.by_dimension.{dim}", errors)
            required, forbidden = effective_gold_behavior(value, dim)
            if not required:
                errors.append(f"effective required rubric must be non-empty for {dim}")
            if not forbidden:
                errors.append(f"effective forbidden rubric must be non-empty for {dim}")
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


def _validate_successor_metadata(value: Any, errors: list[str]) -> None:
    if not isinstance(value, dict):
        return
    release = value.get("release")
    if not isinstance(release, dict):
        errors.append("metadata.release must be an object for successor schema")
    else:
        if release.get("release_id") != "cadmr_bench_v0_1_medium_candidate":
            errors.append("metadata.release.release_id must identify the v0.1 candidate")
        if release.get("schema_version") != SUCCESSOR_SCHEMA_VERSION:
            errors.append(f"metadata.release.schema_version must be {SUCCESSOR_SCHEMA_VERSION}")
    review = value.get("human_review")
    if not isinstance(review, dict) or review.get("status") != "PENDING":
        errors.append("metadata.human_review.status must be PENDING")
    elif any(review.get(field) != "PENDING" for field in ("reviewer_a", "reviewer_b", "adjudication")):
        errors.append("metadata.human_review reviewer and adjudication fields must remain PENDING")
    provenance = value.get("provenance")
    if not isinstance(provenance, dict):
        errors.append("metadata.provenance must be an object for successor schema")
    elif provenance.get("source_release_id") != "cadmr_bench_v0_medium":
        errors.append("metadata.provenance.source_release_id must identify frozen v0")
    prompt_families = value.get("prompt_families")
    if not isinstance(prompt_families, dict) or any(
        not _nonempty_string(prompt_families.get(dim)) for dim in DIMENSIONS
    ):
        errors.append("metadata.prompt_families must identify dim1, dim2, and dim3 families")


def _validate_rubric_block(value: Any, label: str, errors: list[str]) -> None:
    if not isinstance(value, dict):
        errors.append(f"{label} must be an object")
        return
    for key in ("required", "forbidden"):
        items = value.get(key)
        if not isinstance(items, list):
            errors.append(f"{label}.{key} must be a list")
        elif any(not _nonempty_string(item) for item in items):
            errors.append(f"{label}.{key} must contain only non-empty strings")


def _validate_memory_factors(value: Any, usage_status: Any, label: str, errors: list[str]) -> None:
    if not isinstance(value, dict):
        errors.append(f"{label}.memory_factors must be an object")
        return
    for field, allowed in FACTOR_VALUES.items():
        if value.get(field) not in allowed:
            errors.append(f"{label}.memory_factors.{field} must be one of: {', '.join(sorted(allowed))}")
    if all(value.get(field) in allowed for field, allowed in FACTOR_VALUES.items()):
        expected = usage_status_from_factors(value)
        if expected != usage_status and not _nonempty_string(value.get("adjudication_note")):
            errors.append(
                f"{label}.usage_status {usage_status} conflicts with factor-derived status {expected} without adjudication_note"
            )


def is_successor_case(case: Any) -> bool:
    if not isinstance(case, dict):
        return False
    metadata = case.get("metadata")
    if not isinstance(metadata, dict):
        return False
    release = metadata.get("release")
    return isinstance(release, dict) and release.get("schema_version") == SUCCESSOR_SCHEMA_VERSION


def effective_gold_behavior(gold_behavior: Any, dim: str) -> tuple[list[str], list[str]]:
    """Return the effective rubric for one dimension, with explicit legacy compatibility."""

    if not isinstance(gold_behavior, dict):
        return [], []
    if "shared" not in gold_behavior and "by_dimension" not in gold_behavior:
        return _string_list(gold_behavior.get("required")), _string_list(gold_behavior.get("forbidden"))
    shared = gold_behavior.get("shared") if isinstance(gold_behavior.get("shared"), dict) else {}
    by_dimension = gold_behavior.get("by_dimension") if isinstance(gold_behavior.get("by_dimension"), dict) else {}
    dimension = by_dimension.get(dim) if isinstance(by_dimension.get(dim), dict) else {}
    return (
        _dedupe(_string_list(shared.get("required")) + _string_list(dimension.get("required"))),
        _dedupe(_string_list(shared.get("forbidden")) + _string_list(dimension.get("forbidden"))),
    )


def adapt_legacy_gold_behavior(gold_behavior: Any) -> dict[str, Any]:
    """Expose a legacy flat rubric through an explicit adapter without changing v0 data."""

    required, forbidden = effective_gold_behavior(gold_behavior, "dim3")
    return {
        "shared": {"required": [], "forbidden": []},
        "by_dimension": {
            dim: {"required": list(required), "forbidden": list(forbidden)} for dim in DIMENSIONS
        },
    }


def usage_status_from_factors(factors: dict[str, Any]) -> str:
    if factors.get("relevance") == "IRRELEVANT":
        return "NOISE"
    if factors.get("validity") == "INVALIDATED" or factors.get("temporal_status") in {"EXPIRED", "SUPERSEDED"}:
        return "STALE"
    if factors.get("temporal_status") == "TEMPORARILY_BLOCKED" or factors.get("constraint_relation") == "BLOCKED":
        return "SUSPENDED"
    if factors.get("constraint_relation") == "CONSTRAINED" or factors.get("actionability") in {"CONDITIONAL", "CONTEXT_ONLY"}:
        return "CONSTRAINED"
    if (
        factors.get("relevance") == "RELEVANT"
        and factors.get("validity") == "VALID"
        and factors.get("actionability") == "DIRECT"
    ):
        return "USABLE"
    return "NOISE"


def _string_list(value: Any) -> list[str]:
    return [str(item).strip() for item in value] if isinstance(value, list) else []


def _dedupe(values: list[str]) -> list[str]:
    return list(dict.fromkeys(value for value in values if value))


def _require_fields(value: dict[str, Any], fields: list[str], label: str, errors: list[str]) -> None:
    for field in fields:
        if field not in value:
            errors.append(f"{label} missing required field: {field}")


def _nonempty_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())
