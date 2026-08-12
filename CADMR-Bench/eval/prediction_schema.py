"""Canonical case-level prediction records for CADMR-Bench v0.1."""

from __future__ import annotations

from copy import deepcopy
from typing import Any


PREDICTION_SCHEMA_VERSION = "cadmr_bench_prediction_v0_1"
DIMS = ("dim1", "dim2", "dim3")


def validate_prediction_records(
    records: Any,
    expected_uids: set[str],
    *,
    expected_conditions: set[str] | None = None,
) -> dict[str, Any]:
    """Validate complete one-record-per-case-and-condition predictions.

    Empty response strings are valid records and remain available to receive a
    zero score. Missing, duplicate, and unknown case IDs are hard errors.
    """

    errors: list[str] = []
    if not isinstance(records, list):
        return {"valid": False, "errors": ["predictions must be a list"], "record_count": 0}

    grouped_seen: dict[tuple[str, str], set[str]] = {}
    for index, record in enumerate(records):
        label = f"records[{index}]"
        if not isinstance(record, dict):
            errors.append(f"{label} must be an object")
            continue
        uid = record.get("uid")
        if not isinstance(uid, str) or not uid:
            errors.append(f"{label}.uid must be a non-empty string")
            continue
        if uid not in expected_uids:
            errors.append(f"{label}.uid is unknown: {uid}")
        condition = record.get("condition")
        if not isinstance(condition, str) or not condition:
            errors.append(f"{label}.condition must be a non-empty string")
            condition = "<missing>"
        model_meta = record.get("model_meta", {})
        if not isinstance(model_meta, dict):
            errors.append(f"{label}.model_meta must be an object")
            model_meta = {}
        model_id = str(model_meta.get("model_id") or "<unspecified-model>")
        group = (model_id, str(condition))
        seen = grouped_seen.setdefault(group, set())
        if uid in seen:
            errors.append(f"duplicate uid for {model_id}/{condition}: {uid}")
        seen.add(uid)
        responses = record.get("responses")
        if not isinstance(responses, dict) or set(responses) != set(DIMS):
            errors.append(f"{label}.responses must contain exactly dim1, dim2, and dim3")
        else:
            for dim in DIMS:
                if not isinstance(responses.get(dim), str):
                    errors.append(f"{label}.responses.{dim} must be a string")
        judgments = record.get("structured_judgments", [])
        if judgments is not None and not isinstance(judgments, list):
            errors.append(f"{label}.structured_judgments must be a list when present")
        elif isinstance(judgments, list):
            memory_ids: set[str] = set()
            for judgment_index, judgment in enumerate(judgments):
                judgment_label = f"{label}.structured_judgments[{judgment_index}]"
                if not isinstance(judgment, dict):
                    errors.append(f"{judgment_label} must be an object")
                    continue
                memory_id = judgment.get("memory_id")
                if not isinstance(memory_id, str) or not memory_id:
                    errors.append(f"{judgment_label}.memory_id must be a non-empty string")
                elif memory_id in memory_ids:
                    errors.append(f"{judgment_label}.memory_id is duplicated: {memory_id}")
                memory_ids.add(str(memory_id))
                if judgment.get("usage_status") not in {"USABLE", "CONSTRAINED", "STALE", "SUSPENDED", "NOISE"}:
                    errors.append(f"{judgment_label}.usage_status is invalid")

    if expected_conditions:
        present_conditions = {condition for _, condition in grouped_seen}
        for condition in sorted(expected_conditions - present_conditions):
            errors.append(f"missing prediction condition: {condition}")
    if not grouped_seen:
        errors.append("prediction file contains no model-condition group")
    for (model_id, condition), seen in sorted(grouped_seen.items()):
        for uid in sorted(expected_uids - seen):
            errors.append(f"missing prediction record for {model_id}/{condition}: {uid}")
        if len(seen) != len(expected_uids):
            errors.append(
                f"incomplete prediction group {model_id}/{condition}: expected {len(expected_uids)}, found {len(seen)}"
            )
    return {
        "valid": not errors,
        "errors": errors,
        "record_count": len(records),
        "group_count": len(grouped_seen),
    }


def adapt_legacy_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Group legacy one-row-per-probe outputs and reject inconsistent judgments."""

    grouped: dict[tuple[str, str], dict[str, Any]] = {}
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ValueError(f"legacy row {index} must be an object")
        uid = str(row.get("uid", ""))
        condition = str(row.get("mode") or row.get("condition") or "")
        dim = str(row.get("dim", ""))
        if not uid or not condition or dim not in DIMS:
            raise ValueError(f"legacy row {index} must include uid, condition/mode, and dim1/dim2/dim3")
        key = (uid, condition)
        record = grouped.setdefault(
            key,
            {
                "uid": uid,
                "condition": condition,
                "responses": {},
                "structured_judgments": None,
                "model_meta": {},
            },
        )
        if dim in record["responses"]:
            raise ValueError(f"duplicate legacy response for {uid}/{condition}/{dim}")
        record["responses"][dim] = str(row.get("response", ""))
        judgments = _extract_judgments(row)
        if judgments is not None:
            if record["structured_judgments"] is None:
                record["structured_judgments"] = deepcopy(judgments)
            elif record["structured_judgments"] != judgments:
                raise ValueError(f"inconsistent repeated judgments for {uid}/{condition}")
        row_meta = row.get("model_meta")
        if isinstance(row_meta, dict):
            stable_meta = {key: value for key, value in row_meta.items() if key not in {"judgments", "structured_output"}}
            if record["model_meta"] and record["model_meta"] != stable_meta:
                raise ValueError(f"inconsistent repeated model metadata for {uid}/{condition}")
            record["model_meta"] = deepcopy(stable_meta)

    output = []
    for record in grouped.values():
        missing = [dim for dim in DIMS if dim not in record["responses"]]
        if missing:
            raise ValueError(f"missing legacy responses for {record['uid']}/{record['condition']}: {', '.join(missing)}")
        if record["structured_judgments"] is None:
            record["structured_judgments"] = []
        output.append(record)
    return sorted(output, key=lambda item: (item["condition"], item["uid"]))


def _extract_judgments(row: dict[str, Any]) -> list[dict[str, Any]] | None:
    direct = row.get("structured_judgments")
    if isinstance(direct, list):
        return direct
    meta = row.get("model_meta")
    if isinstance(meta, dict) and isinstance(meta.get("judgments"), list):
        return meta["judgments"]
    return None
