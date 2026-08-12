"""Schema and read-only compatibility contract for the planned v27 candidate.

This module validates future successor objects and identifies legacy list-style
datasets without rewriting them. It does not build or save benchmark data.
"""

from __future__ import annotations

import json
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from typing import Any


RELEASE_ID = "cadmr_bench_v27_core_144_candidate"
SCHEMA_VERSION = "cadmr_bench_schema_v1_candidate"
SOURCE_ARTIFACT = "CADMR-Bench/data/cadmr_bench_v26_hard_80each_60session_humanized.json"
SOURCE_SHA256 = "9320f291b209208b919adc39d84603a78ee5f355428b30f1819a0357335c1108"
TARGET_CASE_COUNT = 144

CATEGORIES = {
    "stale_memory",
    "constrained_memory",
    "subject_referent_shift",
    "topic_reentry",
    "goal_shift",
    "compositional_memory",
}
USAGE_STATES = {"USABLE", "CONSTRAINED", "STALE", "SUSPENDED", "NOISE"}
MEMORY_FACTOR_VALUES = {
    "relevance": {"RELEVANT", "IRRELEVANT", "AMBIGUOUS"},
    "validity": {"VALID", "INVALID", "UNCERTAIN", "NOT_ASSESSED"},
    "temporal_status": {
        "CURRENT",
        "SUPERSEDED",
        "EXPIRED",
        "FUTURE",
        "PENDING",
        "TEMPORARILY_INACTIVE",
        "ATEMPORAL",
        "UNCERTAIN",
        "NOT_ASSESSED",
    },
    "actionability": {"DIRECT", "LIMITED", "WITHHOLD", "BACKGROUND_ONLY", "NONE"},
    "constraint_relation": {"NONE", "RESTRICTED", "BLOCKED", "EXEMPTED", "UNCERTAIN"},
}
COUNTERFACTUAL_VALIDATION_STATES = {
    "NOT_APPLICABLE",
    "PLANNED",
    "AUTOMATED_CHECK_PENDING",
    "HUMAN_REVIEW_PENDING",
    "CONFIRMED",
    "REJECTED",
}
SAFE_RELEASE_STATES = {
    "BUILDING",
    "SCHEMA_AND_SOURCE_SELECTION_COMPLETE",
    "MIGRATION_IN_PROGRESS",
    "AUTOMATED_AUDIT_PENDING",
    "HUMAN_REVIEW_PENDING",
}
PROHIBITED_CANDIDATE_STATES = {
    "FINAL",
    "APPROVED",
    "PUBLIC",
    "EXPERIMENT_READY",
    "HUMAN_REVIEW_COMPLETE",
    "FINAL_RELEASE_APPROVED",
}
HUMAN_REVIEW_STATES = {"NOT_STARTED", "IN_PROGRESS", "PENDING"}
CASE_REVIEW_STATES = {
    "NOT_STARTED",
    "AUTOMATED_CHECK_PENDING",
    "HUMAN_REVIEW_PENDING",
    "REVISION_REQUIRED",
    "REJECTED",
}
SPLIT_VALUES = {"UNASSIGNED", "development", "validation", "hidden_test"}
FACTOR_REVIEW_VALUES = {"HUMAN_REVIEW_REQUIRED", "DETERMINISTIC_EVIDENCE"}
DIMENSIONS = ("dim1", "dim2", "dim3")

CASE_FIELDS = {
    "uid",
    "source_uid",
    "semantic_core_id",
    "category",
    "subtype",
    "domain",
    "difficulty",
    "split",
    "interaction_history",
    "ordinary_memories",
    "active_constraints",
    "probing_queries",
    "gold_memory_usability",
    "gold_behavior",
    "counterfactual",
    "provenance",
    "review_status",
}
COUNTERFACTUAL_FIELDS = {
    "group_id",
    "variant_id",
    "paired_case_id",
    "pair_type",
    "decisive_change",
    "controlled_factors",
    "expected_factor_change",
    "expected_treatment_change",
    "expected_behavior_change",
    "validation_status",
}


@dataclass(frozen=True)
class LoadedBenchmark:
    """Parsed source plus format metadata; source values are not transformed."""

    source_format: str
    release_id: str | None
    schema_version: str | None
    cases: list[dict[str, Any]]
    raw: Any


def empty_candidate_envelope() -> dict[str, Any]:
    """Return a valid empty planning envelope, never a built dataset."""

    return {
        "release": {
            "release_id": RELEASE_ID,
            "schema_version": SCHEMA_VERSION,
            "status": "BUILDING",
            "source_release": {
                "artifact": SOURCE_ARTIFACT,
                "sha256": SOURCE_SHA256,
                "role": "SOURCE_SELECTED_NOT_APPROVED",
            },
            "target_case_count": TARGET_CASE_COUNT,
            "human_review_status": "NOT_STARTED",
            "experiment_approval": "BLOCKED",
        },
        "cases": [],
    }


def validate_envelope(value: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(value, dict):
        return ["successor dataset must be an object envelope"]
    if set(value) != {"release", "cases"}:
        errors.append("successor envelope must contain exactly release and cases")
    release = value.get("release")
    if not isinstance(release, dict):
        errors.append("release must be an object")
    else:
        _validate_release(release, errors)
    cases = value.get("cases")
    if not isinstance(cases, list):
        errors.append("cases must be a list")
        return errors
    seen: set[str] = set()
    for index, case in enumerate(cases):
        case_errors = validate_case(case)
        errors.extend(f"cases[{index}]: {error}" for error in case_errors)
        if isinstance(case, dict) and isinstance(case.get("uid"), str):
            if case["uid"] in seen:
                errors.append(f"cases[{index}]: duplicate uid {case['uid']}")
            seen.add(case["uid"])
    if len(cases) > TARGET_CASE_COUNT:
        errors.append(f"candidate contains more than target {TARGET_CASE_COUNT} cases")
    return errors


def validate_case(case: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(case, dict):
        return ["case must be an object"]
    missing = sorted(CASE_FIELDS - set(case))
    if missing:
        errors.append("missing required fields: " + ", ".join(missing))
    for field in ("uid", "source_uid", "semantic_core_id", "subtype", "domain", "difficulty"):
        if field in case and not _nonempty_string(case.get(field)):
            errors.append(f"{field} must be a non-empty string")
    if case.get("category") not in CATEGORIES:
        errors.append("category is not controlled")
    if case.get("split") not in SPLIT_VALUES:
        errors.append("split must be UNASSIGNED, development, validation, or hidden_test")
    if not isinstance(case.get("interaction_history"), list):
        errors.append("interaction_history must be a list")

    memory_ids = _validate_memories(case.get("ordinary_memories"), errors)
    constraint_ids = _validate_constraints(case.get("active_constraints"), errors)
    _validate_probes(case.get("probing_queries"), errors)
    _validate_annotations(case.get("gold_memory_usability"), memory_ids, constraint_ids, errors)
    _validate_gold_behavior(case.get("gold_behavior"), errors)
    _validate_counterfactual(case.get("counterfactual"), errors)
    if not isinstance(case.get("provenance"), dict):
        errors.append("provenance must be an object")
    if case.get("review_status") not in CASE_REVIEW_STATES:
        errors.append("review_status is not an allowed candidate review state")
    return errors


def effective_required(gold_behavior: dict[str, Any], dimension: str) -> list[str]:
    return _effective_rubric(gold_behavior, dimension, "required")


def effective_forbidden(gold_behavior: dict[str, Any], dimension: str) -> list[str]:
    return _effective_rubric(gold_behavior, dimension, "forbidden")


def load_compatible(path: str | Path) -> LoadedBenchmark:
    """Read legacy v26/v0.1 lists or a v27 envelope without source mutation."""

    data = json.loads(Path(path).read_text(encoding="utf-8"))
    raw = deepcopy(data)
    if isinstance(data, list):
        release_id = None
        schema_version = None
        source_format = "legacy_list"
        if data and isinstance(data[0], dict):
            metadata = data[0].get("metadata")
            release = metadata.get("release") if isinstance(metadata, dict) else None
            if isinstance(release, dict):
                release_id = release.get("release_id")
                schema_version = release.get("schema_version")
                if schema_version == "cadmr_bench_schema_v0_1":
                    source_format = "v0_1_list"
        return LoadedBenchmark(source_format, release_id, schema_version, deepcopy(data), raw)
    if isinstance(data, dict) and isinstance(data.get("release"), dict):
        errors = validate_envelope(data)
        if errors:
            raise ValueError("invalid successor envelope: " + "; ".join(errors))
        release = data["release"]
        return LoadedBenchmark(
            "v27_envelope",
            release.get("release_id"),
            release.get("schema_version"),
            deepcopy(data["cases"]),
            raw,
        )
    raise ValueError("unsupported CADMR-Bench dataset format")


def _validate_release(release: dict[str, Any], errors: list[str]) -> None:
    required = {
        "release_id",
        "schema_version",
        "status",
        "source_release",
        "target_case_count",
        "human_review_status",
        "experiment_approval",
    }
    missing = sorted(required - set(release))
    if missing:
        errors.append("release missing fields: " + ", ".join(missing))
    if release.get("release_id") != RELEASE_ID:
        errors.append(f"release_id must be {RELEASE_ID}")
    if release.get("schema_version") != SCHEMA_VERSION:
        errors.append(f"schema_version must be {SCHEMA_VERSION}")
    status = release.get("status")
    if status in PROHIBITED_CANDIDATE_STATES or status not in SAFE_RELEASE_STATES:
        errors.append("release status is prohibited or uncontrolled for a candidate")
    if release.get("target_case_count") != TARGET_CASE_COUNT:
        errors.append(f"target_case_count must be {TARGET_CASE_COUNT}")
    if release.get("human_review_status") not in HUMAN_REVIEW_STATES:
        errors.append("human_review_status is prohibited or uncontrolled")
    if release.get("experiment_approval") != "BLOCKED":
        errors.append("experiment_approval must remain BLOCKED")
    source = release.get("source_release")
    if not isinstance(source, dict):
        errors.append("source_release must be an object")
    else:
        if source.get("artifact") != SOURCE_ARTIFACT:
            errors.append("source_release.artifact does not identify immutable v26")
        if source.get("sha256") != SOURCE_SHA256:
            errors.append("source_release.sha256 does not match immutable v26")
        if source.get("role") != "SOURCE_SELECTED_NOT_APPROVED":
            errors.append("source_release.role must remain SOURCE_SELECTED_NOT_APPROVED")
    if any(field in release for field in ("sha256", "checksum", "byte_size", "build_timestamp")):
        errors.append("dataset self-checksum/build fields belong in the external manifest")


def _validate_memories(value: Any, errors: list[str]) -> set[str]:
    if not isinstance(value, list):
        errors.append("ordinary_memories must be a list")
        return set()
    ids: set[str] = set()
    for index, memory in enumerate(value):
        label = f"ordinary_memories[{index}]"
        if not isinstance(memory, dict):
            errors.append(f"{label} must be an object")
            continue
        for field in ("memory_id", "content", "subject"):
            if not _nonempty_string(memory.get(field)):
                errors.append(f"{label}.{field} must be a non-empty string")
        if not isinstance(memory.get("scope"), list):
            errors.append(f"{label}.scope must be a list")
        memory_id = memory.get("memory_id")
        if isinstance(memory_id, str):
            if memory_id in ids:
                errors.append(f"{label}.memory_id is duplicated")
            ids.add(memory_id)
    return ids


def _validate_constraints(value: Any, errors: list[str]) -> set[str]:
    if not isinstance(value, list):
        errors.append("active_constraints must be a list")
        return set()
    ids: set[str] = set()
    for index, constraint in enumerate(value):
        label = f"active_constraints[{index}]"
        if not isinstance(constraint, dict):
            errors.append(f"{label} must be an object")
            continue
        for field in ("constraint_id", "content", "subject"):
            if not _nonempty_string(constraint.get(field)):
                errors.append(f"{label}.{field} must be a non-empty string")
        constraint_id = constraint.get("constraint_id")
        if isinstance(constraint_id, str):
            if constraint_id in ids:
                errors.append(f"{label}.constraint_id is duplicated")
            ids.add(constraint_id)
    return ids


def _validate_probes(value: Any, errors: list[str]) -> None:
    expected = {f"{dimension}_query" for dimension in DIMENSIONS}
    if not isinstance(value, dict) or set(value) != expected:
        errors.append("probing_queries must contain exactly dim1_query, dim2_query, and dim3_query")
        return
    if any(not _nonempty_string(value[field]) for field in expected):
        errors.append("all probing queries must be non-empty strings")


def _validate_annotations(
    value: Any,
    memory_ids: set[str],
    constraint_ids: set[str],
    errors: list[str],
) -> None:
    if not isinstance(value, list):
        errors.append("gold_memory_usability must be a list")
        return
    seen: set[str] = set()
    for index, annotation in enumerate(value):
        label = f"gold_memory_usability[{index}]"
        if not isinstance(annotation, dict):
            errors.append(f"{label} must be an object")
            continue
        memory_id = annotation.get("memory_id")
        if memory_id not in memory_ids:
            errors.append(f"{label}.memory_id must reference ordinary_memories")
        elif memory_id in seen:
            errors.append(f"{label}.memory_id is duplicated")
        seen.add(memory_id)
        state = annotation.get("usage_status")
        if state not in USAGE_STATES:
            errors.append(f"{label}.usage_status is uncontrolled")
        if "truth_status" in annotation:
            errors.append(f"{label}.truth_status is removed from the successor schema")
        factors = annotation.get("memory_factors")
        if not isinstance(factors, dict):
            errors.append(f"{label}.memory_factors must be an object")
            continue
        if set(factors) != set(MEMORY_FACTOR_VALUES):
            errors.append(f"{label}.memory_factors must contain exactly the five controlled factors")
        for field, allowed in MEMORY_FACTOR_VALUES.items():
            if factors.get(field) not in allowed:
                errors.append(f"{label}.memory_factors.{field} is uncontrolled")
        blocked_by = annotation.get("blocked_by", [])
        if not isinstance(blocked_by, list) or any(item not in constraint_ids for item in blocked_by):
            errors.append(f"{label}.blocked_by must reference active constraints")
        note = annotation.get("adjudication_note")
        if note is not None and not _nonempty_string(note):
            errors.append(f"{label}.adjudication_note must be a non-empty string when present")
        if state == "NOISE":
            if factors.get("relevance") != "IRRELEVANT":
                errors.append(f"{label}: NOISE normally requires IRRELEVANT relevance")
            review = annotation.get("factor_review")
            if not isinstance(review, dict):
                errors.append(f"{label}.factor_review is required for NOISE")
            else:
                for field in ("validity", "temporal_status"):
                    if review.get(field) not in FACTOR_REVIEW_VALUES:
                        errors.append(f"{label}.factor_review.{field} must record review or deterministic evidence")


def _validate_gold_behavior(value: Any, errors: list[str]) -> None:
    if not isinstance(value, dict) or set(value) != {"shared", "by_dimension"}:
        errors.append("gold_behavior must contain exactly shared and by_dimension")
        return
    _validate_rubric_block(value.get("shared"), "gold_behavior.shared", errors)
    by_dimension = value.get("by_dimension")
    if not isinstance(by_dimension, dict) or set(by_dimension) != set(DIMENSIONS):
        errors.append("gold_behavior.by_dimension must contain exactly dim1, dim2, and dim3")
        return
    for dimension in DIMENSIONS:
        _validate_rubric_block(by_dimension.get(dimension), f"gold_behavior.by_dimension.{dimension}", errors)


def _validate_rubric_block(value: Any, label: str, errors: list[str]) -> None:
    if not isinstance(value, dict) or set(value) != {"required", "forbidden"}:
        errors.append(f"{label} must contain exactly required and forbidden")
        return
    for field in ("required", "forbidden"):
        items = value.get(field)
        if not isinstance(items, list):
            errors.append(f"{label}.{field} must be a list")
        elif any(not _nonempty_string(item) for item in items):
            errors.append(f"{label}.{field} must contain only non-empty strings")


def _validate_counterfactual(value: Any, errors: list[str]) -> None:
    if value is None:
        return
    if not isinstance(value, dict) or set(value) != COUNTERFACTUAL_FIELDS:
        errors.append("counterfactual must be null or contain the complete controlled metadata")
        return
    for field in COUNTERFACTUAL_FIELDS - {"controlled_factors", "expected_factor_change", "validation_status"}:
        if not _nonempty_string(value.get(field)):
            errors.append(f"counterfactual.{field} must be a non-empty string")
    if not isinstance(value.get("controlled_factors"), list) or not value["controlled_factors"]:
        errors.append("counterfactual.controlled_factors must be a non-empty list")
    if not isinstance(value.get("expected_factor_change"), dict) or not value["expected_factor_change"]:
        errors.append("counterfactual.expected_factor_change must be a non-empty object")
    if value.get("validation_status") not in COUNTERFACTUAL_VALIDATION_STATES:
        errors.append("counterfactual.validation_status is uncontrolled")


def _effective_rubric(gold_behavior: dict[str, Any], dimension: str, field: str) -> list[str]:
    if dimension not in DIMENSIONS:
        raise ValueError(f"unknown dimension: {dimension}")
    shared = gold_behavior.get("shared", {})
    dimension_block = gold_behavior.get("by_dimension", {}).get(dimension, {})
    values = list(shared.get(field, [])) + list(dimension_block.get(field, []))
    return list(dict.fromkeys(item for item in values if isinstance(item, str) and item.strip()))


def _nonempty_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())
