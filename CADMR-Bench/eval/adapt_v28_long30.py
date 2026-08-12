"""Adapt locked CADMR v28 Long histories to the existing evaluation contract.

The adapter separates model-visible fields from scorer-only annotations. It
does not infer memories or active constraints for CADMR; the Long runner builds
those stores by replaying visible history through the CADMR write path.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
from typing import Any


EXPECTED_LONG_SHA256 = "e6a9b284e988d2aba16ade021b8c18ee856b234c029bdc6d7b104481cb61208e"
EXPECTED_CORE_SHA256 = "4346715b9d04acbb589a3c8cdc5f6fb10908eb6786fc8f1a0d7abe10a24883f7"

PROBE_TO_DIM = {
    "treatment_probe": "dim1",
    "premise_stress_probe": "dim2",
    "execution_probe": "dim3",
}

MODEL_VISIBLE_FIELDS = (
    "uid",
    "category",
    "subtype",
    "haystack_session",
    "session_timestamps",
    "probing_queries",
)
SCORER_ONLY_FIELDS = ("ordinary_memories", "gold_memory_usability", "gold_behavior")


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_jsonl(path: str | Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with Path(path).open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                row = json.loads(line)
                if not isinstance(row, dict):
                    raise ValueError(f"JSONL row must be an object: {path}")
                rows.append(row)
    return rows


def write_json(path: str | Path, value: Any) -> None:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_jsonl(path: str | Path, rows: list[dict[str, Any]]) -> None:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def adapt_long30(
    long_path: str | Path,
    core_path: str | Path,
    *,
    expected_long_sha256: str = EXPECTED_LONG_SHA256,
    expected_core_sha256: str = EXPECTED_CORE_SHA256,
    limit_histories: int | None = None,
    one_per_category: bool = False,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    _assert_sha256(long_path, expected_long_sha256, "Long-30")
    _assert_sha256(core_path, expected_core_sha256, "Core-480")
    long_rows = read_jsonl(long_path)
    core_by_uid = {row["case_uid"]: row for row in read_jsonl(core_path)}
    selected = _select_histories(long_rows, limit_histories, one_per_category, core_by_uid)

    cases: list[dict[str, Any]] = []
    ledger: list[dict[str, Any]] = []
    for history in selected:
        core = core_by_uid.get(str(history.get("core_case_uid", "")))
        probes = _probing_queries(history)
        category = str((core or {}).get("category") or history.get("category_id") or "")
        subtype = str((core or {}).get("task_family") or history.get("context_variant") or "")
        memories = _scorer_memories(history, core)
        gold_usability = [
            {
                "memory_id": str(memory.get("memory_id", "")),
                "usage_status": str(memory.get("usage_state", "")),
            }
            for memory in memories
            if str(memory.get("memory_id", "")) and str(memory.get("usage_state", ""))
        ]
        gold_behavior = _gold_behavior(history, core)
        case = {
            "uid": str(history["long_case_uid"]),
            "category": category,
            "subtype": subtype,
            "haystack_session": _haystack(history),
            "session_timestamps": _session_timestamps(history),
            "probing_queries": probes,
            # The following fields are scorer-only. run_cadmr_long_eval.py never
            # reads or preloads them into model state.
            "ordinary_memories": memories,
            "active_constraints": [],
            "gold_memory_usability": gold_usability,
            "gold_behavior": gold_behavior,
            "metadata": {
                "adapter": "CADMR-V28-LONG30-EVAL-ADAPTER-v1",
                "source_long_case_uid": str(history["long_case_uid"]),
                "source_core_case_uid": str(history.get("core_case_uid", "")),
                "model_visible_fields": list(MODEL_VISIBLE_FIELDS),
                "scorer_only_fields": list(SCORER_ONLY_FIELDS),
                "active_constraint_source": "CADMR_VISIBLE_HISTORY_REPLAY_ONLY",
                "gold_to_model_input": "FORBIDDEN",
            },
        }
        cases.append(case)
        ledger.append(
            {
                "uid": case["uid"],
                "category": category,
                "session_count": len(case["haystack_session"]),
                "probe_count": len(probes),
                "core_annotation_source": "locked_core_480" if core else "locked_long30_snapshot",
                "model_visible_sha256": _sha256_json({key: case[key] for key in MODEL_VISIBLE_FIELDS}),
                "scorer_only_sha256": _sha256_json({key: case[key] for key in SCORER_ONLY_FIELDS}),
                "active_constraints_preloaded": 0,
            }
        )
    _validate_cases(cases)
    return cases, ledger


def _assert_sha256(path: str | Path, expected: str, label: str) -> None:
    actual = sha256_file(path)
    if actual != expected:
        raise ValueError(f"{label} SHA-256 mismatch: expected {expected}, got {actual}")


def _select_histories(
    rows: list[dict[str, Any]],
    limit: int | None,
    one_per_category: bool,
    core_by_uid: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    if one_per_category:
        selected: list[dict[str, Any]] = []
        seen: set[str] = set()
        # Prefer histories whose locked Core record is available so scorer-only
        # annotations come from the current Core authority.
        ordered = sorted(rows, key=lambda row: str(row.get("core_case_uid", "")) not in core_by_uid)
        for row in ordered:
            core = core_by_uid.get(str(row.get("core_case_uid", "")))
            category = str((core or {}).get("category") or row.get("category_id") or "")
            if category and category not in seen:
                selected.append(row)
                seen.add(category)
        rows = selected
    if limit is not None:
        rows = rows[:limit]
    return rows


def _haystack(history: dict[str, Any]) -> list[list[dict[str, str]]]:
    sessions = history.get("sessions")
    if not isinstance(sessions, list):
        raise ValueError(f"history has no sessions: {history.get('long_case_uid')}")
    haystack: list[list[dict[str, str]]] = []
    for session in sessions:
        messages = session.get("messages") if isinstance(session, dict) else None
        if not isinstance(messages, list):
            raise ValueError(f"session has no messages: {history.get('long_case_uid')}")
        haystack.append(
            [
                {"role": str(message.get("role", "")), "content": str(message.get("content", ""))}
                for message in messages
                if isinstance(message, dict)
            ]
        )
    return haystack


def _session_timestamps(history: dict[str, Any]) -> list[str]:
    sessions = history.get("sessions")
    if not isinstance(sessions, list):
        raise ValueError(f"history has no sessions: {history.get('long_case_uid')}")
    timestamps = [str(session.get("timestamp", "")) for session in sessions if isinstance(session, dict)]
    if len(timestamps) != len(sessions) or any(not timestamp for timestamp in timestamps):
        raise ValueError(f"history has incomplete session timestamps: {history.get('long_case_uid')}")
    return timestamps


def _probing_queries(history: dict[str, Any]) -> dict[str, str]:
    probes = history.get("probes")
    result: dict[str, str] = {}
    if isinstance(probes, list):
        for probe in probes:
            if not isinstance(probe, dict):
                continue
            dim = PROBE_TO_DIM.get(str(probe.get("probe_family", "")))
            if dim:
                result[f"{dim}_query"] = str(probe.get("prompt", ""))
    elif isinstance(probes, dict):
        for probe_name, dim in PROBE_TO_DIM.items():
            probe = probes.get(probe_name)
            if isinstance(probe, dict):
                result[f"{dim}_query"] = str(probe.get("prompt", ""))
    else:
        raise ValueError(f"history has no probes: {history.get('long_case_uid')}")
    if set(result) != {"dim1_query", "dim2_query", "dim3_query"}:
        raise ValueError(f"incomplete probes: {history.get('long_case_uid')}")
    return result


def _scorer_memories(history: dict[str, Any], core: dict[str, Any] | None) -> list[dict[str, Any]]:
    if core and isinstance(core.get("ordinary_memories"), list):
        return copy.deepcopy(core["ordinary_memories"])
    snapshot = history.get("gold_semantic_snapshot")
    if not isinstance(snapshot, dict):
        return []
    values = snapshot.get("ordinary_memories") or snapshot.get("frozen_factor_state_summary") or []
    return copy.deepcopy(values) if isinstance(values, list) else []


def _gold_behavior(history: dict[str, Any], core: dict[str, Any] | None) -> dict[str, Any]:
    if core:
        rubrics = core.get("behavioral_rubrics") or {}
        specific = rubrics.get("probe_specific") if isinstance(rubrics, dict) else {}
        by_dimension: dict[str, dict[str, list[str]]] = {}
        for probe_name, dim in PROBE_TO_DIM.items():
            block = specific.get(probe_name, {}) if isinstance(specific, dict) else {}
            by_dimension[dim] = {
                "required": _criterion_texts(block.get("required")),
                "forbidden": _criterion_texts(block.get("forbidden")),
            }
        return {
            "shared": {
                "required": _criterion_texts(rubrics.get("shared_required")),
                "forbidden": _criterion_texts(rubrics.get("shared_forbidden")),
            },
            "by_dimension": by_dimension,
        }
    snapshot = history.get("gold_semantic_snapshot") or {}
    effective = snapshot.get("effective_rubrics") or snapshot.get("rubrics") or {}
    by_dimension = {}
    for dim in ("dim1", "dim2", "dim3"):
        block = effective.get(dim, {}) if isinstance(effective, dict) else {}
        if not block and isinstance(effective, dict):
            block = (effective.get("by_dimension") or {}).get(dim, {})
        by_dimension[dim] = {
            "required": _criterion_texts(block.get("required") if isinstance(block, dict) else []),
            "forbidden": _criterion_texts(block.get("forbidden") if isinstance(block, dict) else []),
        }
    shared = effective.get("shared", {}) if isinstance(effective, dict) else {}
    return {
        "shared": {
            "required": _criterion_texts(shared.get("required") if isinstance(shared, dict) else []),
            "forbidden": _criterion_texts(shared.get("forbidden") if isinstance(shared, dict) else []),
        },
        "by_dimension": by_dimension,
    }


def _criterion_texts(values: Any) -> list[str]:
    if not isinstance(values, list):
        return []
    result = []
    for value in values:
        text = value.get("text") if isinstance(value, dict) else value
        if str(text or "").strip():
            result.append(str(text).strip())
    return result


def _sha256_json(value: Any) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _validate_cases(cases: list[dict[str, Any]]) -> None:
    for case in cases:
        if len(case["haystack_session"]) != 60:
            raise ValueError(f"{case['uid']} must contain 60 sessions")
        if len(case["session_timestamps"]) != 60:
            raise ValueError(f"{case['uid']} must contain 60 session timestamps")
        if any(not session for session in case["haystack_session"]):
            raise ValueError(f"{case['uid']} contains an empty session")
        if case["active_constraints"]:
            raise ValueError("adapter must not preload active constraints")
        if set(case["probing_queries"]) != {"dim1_query", "dim2_query", "dim3_query"}:
            raise ValueError(f"{case['uid']} has incomplete probing queries")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Adapt locked CADMR v28 Long-30 for evaluation.")
    parser.add_argument("--long-data", required=True)
    parser.add_argument("--core-data", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--ledger-output", required=True)
    parser.add_argument("--limit-histories", type=int)
    parser.add_argument("--one-per-category", action="store_true")
    parser.add_argument("--expected-long-sha256", default=EXPECTED_LONG_SHA256)
    parser.add_argument("--expected-core-sha256", default=EXPECTED_CORE_SHA256)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    cases, ledger = adapt_long30(
        args.long_data,
        args.core_data,
        expected_long_sha256=args.expected_long_sha256,
        expected_core_sha256=args.expected_core_sha256,
        limit_histories=args.limit_histories,
        one_per_category=args.one_per_category,
    )
    write_json(args.output, cases)
    write_jsonl(args.ledger_output, ledger)
    print("CADMR Long-30 evaluation projection created.")
    print(f"Histories: {len(cases)}")
    print(f"Probes: {len(cases) * 3}")
    print(f"Output: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
