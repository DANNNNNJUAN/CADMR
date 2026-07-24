"""Build STALE-strength CADMR-Bench cases from an existing CADMR-Bench JSON file.

This script keeps the existing structured labels unchanged, but rebuilds each
case's haystack into a much longer prior conversation:

- 50 sessions by default.
- Around 500 message turns by default.
- Key memories are placed far apart.
- Final probing questions and assistant answers are not included in haystack.
- Similar-looking noise is inserted throughout the conversation.

The goal is to make the full-haystack baseline face a STALE-like long-context
memory usability task instead of a short, easy-to-scan context.
"""

from __future__ import annotations

import argparse
from collections import Counter
import copy
import json
from pathlib import Path
import random
import statistics
import sys
from typing import Any


SCRIPTS_ROOT = Path(__file__).resolve().parent
if str(SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_ROOT))

import schema


DEFAULT_INPUT = "CADMR-Bench/data/cadmr_bench_v3_llm_surface_gpt54mini_80each_dedup_fixed_polished.json"
DEFAULT_OUTPUT = "CADMR-Bench/data/cadmr_bench_v4_stale_strength.json"
DEFAULT_REPORT = "CADMR-Bench/reports/cadmr_bench_v4_stale_strength_report.json"

ASSISTANT_FILLERS = [
    "Okay, I have that noted for later.",
    "Thanks, I can keep that in the conversation history.",
    "All right, I understand the update.",
    "Sure, I can refer back to that if needed.",
    "Got it, I will keep the detail available.",
    "That makes sense for this thread.",
    "I have recorded that as part of the context.",
    "Understood, I can keep tracking the details.",
    "Thanks, that gives me more context.",
    "Okay, I will keep the pieces separate.",
    "All right, I can work with that note.",
    "Sure, I will not treat that as the only detail.",
]

NOISE_TOPICS = [
    "calendar hold",
    "invoice reminder",
    "room booking",
    "draft folder",
    "travel receipt",
    "printer queue",
    "meeting title",
    "client note",
    "shared document",
    "agenda draft",
    "package pickup",
    "parking receipt",
    "newsletter paragraph",
    "spreadsheet tab",
    "training reminder",
    "vendor email",
    "handoff note",
    "archive label",
    "review comment",
    "team update",
]

SIMILARITY_WORDS = {
    "stale_memory": ["earlier", "later", "updated", "version", "time", "date", "schedule"],
    "constrained_memory": ["limit", "format", "restriction", "still useful", "adapt", "current"],
    "subject_referent_shift": ["file", "thread", "note", "reply", "send", "them", "that"],
    "topic_reentry": ["return", "resume", "pick up", "earlier", "after that", "same item"],
    "goal_shift": ["audience", "purpose", "channel", "rewrite", "version", "brief"],
    "compositional_memory": ["combine", "plan", "constraint", "detail", "schedule", "preference"],
}


def load_json(path: str | Path) -> Any:
    with Path(path).open("r", encoding="utf-8") as file:
        return json.load(file)


def write_json(path: str | Path, data: Any) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build_stale_strength_cases(
    cases: list[dict[str, Any]],
    *,
    session_count: int = 50,
    turns_per_session: int = 10,
    min_key_gap: int = 20,
    seed: int = 42,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if session_count < 12:
        raise ValueError("session_count must be at least 12")
    if turns_per_session < 2 or turns_per_session % 2:
        raise ValueError("turns_per_session must be an even integer >= 2")
    if min_key_gap < 1 or min_key_gap >= session_count:
        raise ValueError("min_key_gap must be between 1 and session_count - 1")

    hardened = [
        harden_case(
            case,
            session_count=session_count,
            turns_per_session=turns_per_session,
            min_key_gap=min_key_gap,
            seed=seed + index,
        )
        for index, case in enumerate(cases)
    ]
    report = build_report(
        hardened,
        source_total=len(cases),
        session_count=session_count,
        turns_per_session=turns_per_session,
        min_key_gap=min_key_gap,
        seed=seed,
    )
    return hardened, report


def harden_case(
    case: dict[str, Any],
    *,
    session_count: int = 50,
    turns_per_session: int = 10,
    min_key_gap: int = 20,
    seed: int = 42,
) -> dict[str, Any]:
    output = copy.deepcopy(case)
    rng = random.Random(f"{seed}:{case.get('uid')}")
    category = str(case.get("category", ""))
    status_by_memory = _status_by_memory(case)
    key_items = _key_items(case, status_by_memory)
    positions = _assign_key_positions(key_items, session_count=session_count, min_key_gap=min_key_gap)
    positioned = {position: item for position, item in zip(positions, key_items)}

    sessions: list[list[dict[str, str]]] = []
    for session_index in range(session_count):
        item = positioned.get(session_index)
        if item:
            sessions.append(_key_session(case, item, session_index, turns_per_session, rng))
        else:
            sessions.append(_noise_session(case, session_index, turns_per_session, rng))

    output["haystack_session"] = sessions
    metadata = output.setdefault("metadata", {})
    metadata["generation_mode"] = "programmatic_skeleton_stale_strength"
    metadata["difficulty"] = "v4_stale_strength"
    metadata["stale_strength"] = {
        "version": "v4_stale_strength",
        "session_count": session_count,
        "turns_per_session": turns_per_session,
        "message_count": _message_count(sessions),
        "min_key_gap": min_key_gap,
        "key_session_indices": _key_session_indices(key_items, positions),
        "final_query_excluded_from_haystack": True,
        "assistant_answer_excluded_from_haystack": True,
        "similar_noise_inserted": True,
        "seed": seed,
    }
    return output


def build_report(
    cases: list[dict[str, Any]],
    *,
    source_total: int,
    session_count: int,
    turns_per_session: int,
    min_key_gap: int,
    seed: int,
) -> dict[str, Any]:
    schema_result = schema.validate_cases(cases)
    message_counts = [_message_count(case.get("haystack_session", [])) for case in cases]
    session_counts = [len(case.get("haystack_session", [])) for case in cases]
    leakage_details = [_leakage_detail(case) for case in cases]
    gap_violations = [_gap_detail(case, min_key_gap) for case in cases]
    gap_violations = [item for item in gap_violations if item]
    leakage_violations = [item for item in leakage_details if item["leaked_queries"]]
    partial = bool(schema_result.get("errors") or leakage_violations or gap_violations)
    return {
        "version": "cadmr_bench_v4_stale_strength",
        "source_total": source_total,
        "final_total": len(cases),
        "category_counts": dict(Counter(str(case.get("category", "")) for case in cases)),
        "session_count": session_count,
        "turns_per_session": turns_per_session,
        "min_key_gap": min_key_gap,
        "message_count_summary": _numeric_summary(message_counts),
        "session_count_summary": _numeric_summary(session_counts),
        "schema": schema_result,
        "query_leakage_violations": leakage_violations,
        "key_gap_violations": gap_violations,
        "partial": partial,
        "seed": seed,
    }


def _status_by_memory(case: dict[str, Any]) -> dict[str, str]:
    return {
        str(item.get("memory_id")): str(item.get("usage_status", ""))
        for item in case.get("gold_memory_usability", [])
        if isinstance(item, dict)
    }


def _key_items(case: dict[str, Any], status_by_memory: dict[str, str]) -> list[dict[str, Any]]:
    category = str(case.get("category", ""))
    memories = [item for item in case.get("ordinary_memories", []) if isinstance(item, dict)]
    constraints = [item for item in case.get("active_constraints", []) if isinstance(item, dict)]

    def priority(memory: dict[str, Any]) -> tuple[int, str]:
        status = status_by_memory.get(str(memory.get("memory_id")), "")
        order = {
            "STALE": 0,
            "SUSPENDED": 1,
            "NOISE": 2,
            "USABLE": 3,
            "CONSTRAINED": 4,
        }
        if category == "topic_reentry" and status == "USABLE":
            return (-1, str(memory.get("memory_id", "")))
        return (order.get(status, 5), str(memory.get("memory_id", "")))

    items: list[dict[str, Any]] = []
    for memory in sorted(memories, key=priority):
        memory_id = str(memory.get("memory_id", ""))
        items.append({"kind": "memory", "id": memory_id, "status": status_by_memory.get(memory_id, ""), "object": memory})
    for constraint in constraints:
        items.append(
            {
                "kind": "constraint",
                "id": str(constraint.get("constraint_id", "")),
                "status": "ACTIVE_CONSTRAINT",
                "object": constraint,
            }
        )
    return items


def _assign_key_positions(
    key_items: list[dict[str, Any]],
    *,
    session_count: int,
    min_key_gap: int,
) -> list[int]:
    if not key_items:
        return []
    first = 4
    late = min(session_count - 8, first + min_key_gap)
    if len(key_items) == 1:
        return [first]
    positions = [first]
    remaining_slots = len(key_items) - 1
    span_start = late
    span_end = session_count - 5
    if remaining_slots == 1:
        positions.append(span_start)
    else:
        step = max(1, (span_end - span_start) // (remaining_slots - 1))
        for index in range(remaining_slots):
            positions.append(min(span_end, span_start + index * step))
    return _dedupe_positions(positions, session_count)


def _dedupe_positions(positions: list[int], session_count: int) -> list[int]:
    used: set[int] = set()
    output = []
    for position in positions:
        current = max(0, min(session_count - 1, position))
        while current in used and current < session_count - 1:
            current += 1
        while current in used and current > 0:
            current -= 1
        used.add(current)
        output.append(current)
    return output


def _key_session(
    case: dict[str, Any],
    item: dict[str, Any],
    session_index: int,
    turns_per_session: int,
    rng: random.Random,
) -> list[dict[str, str]]:
    obj = item["object"]
    if item["kind"] == "memory":
        anchor = str(obj.get("content", "")).strip()
        subject = str(obj.get("subject", "")).strip()
        status = item.get("status", "")
        user_lines = [
            f"I need to keep a note about {subject}.",
            anchor,
            _memory_followup(status, subject),
        ]
    else:
        anchor = str(obj.get("content", "")).strip()
        subject = str(obj.get("subject", "")).strip()
        user_lines = [
            f"There is a current limitation around {subject}.",
            anchor,
            "Please keep that limitation available when this comes up again.",
        ]
    return _expanded_session(case, session_index, turns_per_session, rng, user_lines)


def _noise_session(
    case: dict[str, Any],
    session_index: int,
    turns_per_session: int,
    rng: random.Random,
) -> list[dict[str, str]]:
    category = str(case.get("category", ""))
    target = _target_phrase(case)
    topic = rng.choice(NOISE_TOPICS)
    similar = rng.choice(SIMILARITY_WORDS.get(category, ["note", "update", "version"]))
    user_lines = [
        f"I also need to sort out a {topic} later today.",
        f"The wording around that {similar} note should not be rushed.",
        f"If I come back to {topic}, I may need a short reminder.",
        f"For now I am still juggling several details around {target}.",
    ]
    return _expanded_session(case, session_index, turns_per_session, rng, user_lines)


def _expanded_session(
    case: dict[str, Any],
    session_index: int,
    turns_per_session: int,
    rng: random.Random,
    user_lines: list[str],
) -> list[dict[str, str]]:
    session: list[dict[str, str]] = []
    for turn_index in range(turns_per_session // 2):
        if turn_index < len(user_lines):
            user_text = user_lines[turn_index]
        else:
            user_text = _background_user_line(case, session_index, turn_index, rng)
        session.append({"role": "user", "content": _clean_sentence(user_text)})
        session.append({"role": "assistant", "content": rng.choice(ASSISTANT_FILLERS)})
    return session


def _background_user_line(case: dict[str, Any], session_index: int, turn_index: int, rng: random.Random) -> str:
    target = _target_phrase(case)
    topic = rng.choice(NOISE_TOPICS)
    templates = [
        "I may need to revisit the {topic} after I finish the current thread.",
        "A separate note mentions the {topic}, but I am not ready to act on it yet.",
        "The {topic} has a similar timing detail, so I want to avoid mixing things up.",
        "I am keeping a few notes open while I work through {target}.",
        "There may be another version of the {topic}, but I will ask about it separately.",
    ]
    return rng.choice(templates).format(topic=topic, target=target)


def _memory_followup(status: str, subject: str) -> str:
    if status == "STALE":
        return f"I am not sure this is still the latest version for {subject}."
    if status == "NOISE":
        return f"This is just one of the things in my notes about {subject}."
    if status == "CONSTRAINED":
        return f"This may still help with {subject}, but only if the current limits allow it."
    if status == "USABLE":
        return f"This is the detail I may need if I ask about {subject} later."
    return f"This may matter if I ask about {subject} later."


def _target_phrase(case: dict[str, Any]) -> str:
    metadata = case.get("metadata", {}) if isinstance(case.get("metadata"), dict) else {}
    target = str(metadata.get("target_task", "")).strip()
    if target:
        return target
    memories = case.get("ordinary_memories", [])
    if memories and isinstance(memories[0], dict):
        subject = str(memories[0].get("subject", "")).strip()
        if subject:
            return subject
    return str(case.get("subtype", "this task")).replace("_", " ")


def _key_session_indices(key_items: list[dict[str, Any]], positions: list[int]) -> dict[str, int]:
    return {str(item.get("id", f"item_{index}")): position for index, (item, position) in enumerate(zip(key_items, positions))}


def _gap_detail(case: dict[str, Any], min_key_gap: int) -> dict[str, Any] | None:
    indices = case.get("metadata", {}).get("stale_strength", {}).get("key_session_indices", {})
    if not isinstance(indices, dict) or len(indices) < 2:
        return None
    values = sorted(int(value) for value in indices.values())
    gap = values[-1] - values[0]
    if gap < min_key_gap:
        return {"uid": case.get("uid"), "gap": gap, "required": min_key_gap, "indices": indices}
    return None


def _leakage_detail(case: dict[str, Any]) -> dict[str, Any]:
    haystack_text = json.dumps(case.get("haystack_session", []), ensure_ascii=False)
    queries = case.get("probing_queries", {}) if isinstance(case.get("probing_queries"), dict) else {}
    leaked = []
    for key in ("dim1_query", "dim2_query", "dim3_query"):
        query = str(queries.get(key, "")).strip()
        if query and query in haystack_text:
            leaked.append(key)
    return {"uid": case.get("uid"), "leaked_queries": leaked}


def _message_count(haystack_session: Any) -> int:
    if not isinstance(haystack_session, list):
        return 0
    return sum(len(session) for session in haystack_session if isinstance(session, list))


def _numeric_summary(values: list[int]) -> dict[str, float | int]:
    if not values:
        return {"min": 0, "median": 0, "mean": 0, "max": 0}
    return {
        "min": min(values),
        "median": statistics.median(values),
        "mean": round(statistics.mean(values), 1),
        "max": max(values),
    }


def _clean_sentence(text: str) -> str:
    cleaned = " ".join(str(text).split())
    if cleaned and cleaned[-1] not in ".?!":
        cleaned += "."
    return cleaned


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build STALE-strength CADMR-Bench cases.")
    parser.add_argument("--input", default=DEFAULT_INPUT)
    parser.add_argument("--output", default=DEFAULT_OUTPUT)
    parser.add_argument("--report", default=DEFAULT_REPORT)
    parser.add_argument("--session-count", type=int, default=50)
    parser.add_argument("--turns-per-session", type=int, default=10)
    parser.add_argument("--min-key-gap", type=int, default=20)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--strict", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    cases = load_json(args.input)
    if not isinstance(cases, list):
        print("Failed: --input must be a JSON list.")
        return 1
    output_cases, report = build_stale_strength_cases(
        cases,
        session_count=args.session_count,
        turns_per_session=args.turns_per_session,
        min_key_gap=args.min_key_gap,
        seed=args.seed,
    )
    write_json(args.output, output_cases)
    write_json(args.report, report)
    print("CADMR-Bench STALE-strength build completed.")
    print(f"Input: {args.input}")
    print(f"Output: {args.output}")
    print(f"Report: {args.report}")
    print(f"Final total: {report['final_total']}")
    print(f"Message count summary: {report['message_count_summary']}")
    print(f"Partial: {report['partial']}")
    return 1 if args.strict and report["partial"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
