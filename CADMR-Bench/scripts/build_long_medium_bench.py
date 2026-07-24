"""Build CADMR-Bench v1 long-medium cases.

This builder keeps the frozen v0 data untouched. It reuses the deterministic
skeleton/gold-label pipeline, then expands each case's haystack into a longer
controlled context of 20-40 messages.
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

import build_final_bench
import quality_gate
import schema


NEUTRAL_USER_TURNS = [
    "I need to confirm the room booking after lunch.",
    "The invoice reminder can wait until tomorrow morning.",
    "I should also check whether the printer has paper.",
    "Please note that the cafe closes early on Fridays.",
    "I may need to move the calendar hold by fifteen minutes.",
    "The package pickup window is sometime this evening.",
    "I still need to rename the draft folder before archiving it.",
    "The desk lamp order can stay on my errands list.",
    "I want to keep the team lunch note separate for now.",
    "The train app notification is not urgent today.",
    "I should send a quick thank-you note after the meeting.",
    "The parking receipt needs to go into the monthly folder.",
    "I may need a shorter title for tomorrow's agenda.",
    "The bookstore pickup is probably easier on Sunday.",
    "I should double-check the conference room number.",
    "The neighborhood newsletter can wait until the weekend.",
]

CATEGORY_USER_TURNS = {
    "stale_memory": [
        "I found one more update after the earlier note.",
        "The later detail is the one I want to rely on today.",
        "Please help me avoid mixing the previous date with the current one.",
    ],
    "constrained_memory": [
        "There is still a useful note here, but I need to respect the current limit.",
        "I do not want to throw away the useful detail; I just need it adapted.",
        "The restriction matters more than making the answer longer.",
    ],
    "subject_referent_shift": [
        "Two notes sound similar, but I am asking about the file I just mentioned.",
        "Can you keep the nearby personal note separate from this request?",
        "I need the answer to follow the item I am pointing at now.",
    ],
    "topic_reentry": [
        "I also need to feed the sourdough starter tonight.",
        "The package pickup can wait until later.",
        "Anyway, I want to return to the earlier task soon.",
    ],
    "goal_shift": [
        "The audience changed, so the answer should change too.",
        "The earlier version is useful background, but the new purpose matters now.",
        "I need the current version to fit the new channel.",
    ],
    "compositional_memory": [
        "Several details matter at once here.",
        "Please keep the practical constraint in mind while combining the notes.",
        "I want the final answer to use the pieces together, not one at a time.",
    ],
}

ASSISTANT_REPLIES = [
    "Got it.",
    "Okay.",
    "That makes sense.",
    "Sure.",
    "Thanks, noted.",
    "I can work with that.",
    "Understood.",
    "All right.",
]


def build_long_medium_cases(
    *,
    target_per_category: int = 10,
    min_messages: int = 20,
    max_messages: int = 40,
    seed: int = 42,
    strict: bool = False,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if min_messages < 2 or max_messages < min_messages:
        raise ValueError("message length bounds must satisfy 2 <= min_messages <= max_messages")

    base_cases, base_report = build_final_bench.build_final_cases(
        target_per_category=target_per_category,
        difficulty="medium",
        max_per_skeleton=2,
        max_attempts_per_category=50,
        seed=seed,
        strict=strict,
    )
    long_cases = [
        expand_case_to_long_context(case, min_messages=min_messages, max_messages=max_messages, seed=seed + index)
        for index, case in enumerate(base_cases)
    ]
    schema_result = schema.validate_cases(long_cases)
    gate_report = quality_gate.run_quality_gate(long_cases)
    report = build_long_report(
        long_cases,
        base_report=base_report,
        schema_result=schema_result,
        gate_report=gate_report,
        target_per_category=target_per_category,
        min_messages=min_messages,
        max_messages=max_messages,
        seed=seed,
        strict=strict,
    )
    return long_cases, report


def expand_case_to_long_context(
    case: dict[str, Any],
    *,
    min_messages: int = 20,
    max_messages: int = 40,
    seed: int = 42,
) -> dict[str, Any]:
    output = copy.deepcopy(case)
    rng = random.Random(f"{seed}:{case.get('uid')}")
    original_sessions = _sessions(output)
    if not original_sessions:
        return output

    final_session = copy.deepcopy(original_sessions[-1])
    _set_final_session_user(final_session, output.get("probing_queries", {}).get("dim3_query"))
    prefix_sessions = copy.deepcopy(original_sessions[:-1])
    current_messages = _message_count(prefix_sessions) + _message_count([final_session])
    target_messages = rng.randrange(_even_at_least(min_messages), _even_at_most(max_messages) + 1, 2)
    needed_sessions = max(0, (target_messages - current_messages) // 2)
    fillers = _filler_sessions(output, needed_sessions, rng)
    expanded = _interleave_sessions(prefix_sessions, fillers, rng)
    expanded.append(final_session)
    output["haystack_session"] = expanded

    metadata = output.setdefault("metadata", {})
    metadata["generation_mode"] = "programmatic_skeleton_long_context"
    metadata["difficulty"] = "v1_long_medium"
    metadata["long_context"] = {
        "version": "v1_long_medium",
        "enabled": True,
        "original_message_count": current_messages,
        "final_message_count": _message_count(expanded),
        "inserted_sessions": needed_sessions,
        "min_messages": min_messages,
        "max_messages": max_messages,
        "seed": seed,
    }
    return output


def build_long_report(
    cases: list[dict[str, Any]],
    *,
    base_report: dict[str, Any],
    schema_result: dict[str, Any],
    gate_report: dict[str, Any],
    target_per_category: int,
    min_messages: int,
    max_messages: int,
    seed: int,
    strict: bool,
) -> dict[str, Any]:
    message_counts = [_message_count(_sessions(case)) for case in cases]
    session_counts = [len(_sessions(case)) for case in cases]
    category_counts = Counter(case.get("category", "") for case in cases)
    long_failures = [
        {"uid": case.get("uid"), "message_count": count}
        for case, count in zip(cases, message_counts)
        if count < min_messages or count > max_messages
    ]
    partial = (
        len(cases) != target_per_category * len(build_final_bench.CATEGORY_ORDER)
        or bool(long_failures)
        or not schema_result.get("valid")
        or quality_gate.has_hard_fail(gate_report)
    )
    return {
        "version": "cadmr_bench_v1_long_medium",
        "target_per_category": target_per_category,
        "final_total": len(cases),
        "final_category_counts": dict(category_counts),
        "message_count_summary": _numeric_summary(message_counts),
        "session_count_summary": _numeric_summary(session_counts),
        "long_context_requirements": {
            "min_messages": min_messages,
            "max_messages": max_messages,
            "violations": long_failures,
        },
        "seed": seed,
        "strict": strict,
        "partial": partial,
        "base_builder_report": {
            "final_total": base_report.get("final_total"),
            "partial": base_report.get("partial"),
            "final_category_counts": base_report.get("final_category_counts"),
        },
        "schema": schema_result,
        "quality_gate": gate_report,
    }


def write_json(path: str | Path, data: Any) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _filler_sessions(case: dict[str, Any], count: int, rng: random.Random) -> list[list[dict[str, str]]]:
    category = str(case.get("category", ""))
    pool = list(NEUTRAL_USER_TURNS)
    pool.extend(CATEGORY_USER_TURNS.get(category, []))
    rng.shuffle(pool)
    sessions = []
    for index in range(count):
        user_turn = pool[index % len(pool)]
        sessions.append(_session(user_turn, rng))
    return sessions


def _interleave_sessions(
    prefix_sessions: list[list[dict[str, str]]],
    filler_sessions: list[list[dict[str, str]]],
    rng: random.Random,
) -> list[list[dict[str, str]]]:
    if not prefix_sessions:
        return filler_sessions
    output: list[list[dict[str, str]]] = []
    fillers = list(filler_sessions)
    for session in prefix_sessions:
        output.append(session)
        if fillers and rng.random() < 0.75:
            output.append(fillers.pop(0))
    output.extend(fillers)
    return output


def _session(user_content: str, rng: random.Random) -> list[dict[str, str]]:
    return [
        {"role": "user", "content": user_content},
        {"role": "assistant", "content": rng.choice(ASSISTANT_REPLIES)},
    ]


def _set_final_session_user(session: list[dict[str, str]], content: Any) -> None:
    if not isinstance(content, str) or not content.strip():
        return
    for message in session:
        if isinstance(message, dict) and message.get("role") == "user":
            message["content"] = content
            return
    session.insert(0, {"role": "user", "content": content})


def _sessions(case: dict[str, Any]) -> list[list[dict[str, str]]]:
    return [session for session in case.get("haystack_session", []) if isinstance(session, list)]


def _message_count(sessions: list[list[dict[str, str]]]) -> int:
    return sum(len(session) for session in sessions)


def _even_at_least(value: int) -> int:
    return value if value % 2 == 0 else value + 1


def _even_at_most(value: int) -> int:
    return value if value % 2 == 0 else value - 1


def _numeric_summary(values: list[int]) -> dict[str, float | int]:
    if not values:
        return {"min": 0, "median": 0, "mean": 0, "max": 0}
    return {
        "min": min(values),
        "median": statistics.median(values),
        "mean": round(statistics.mean(values), 1),
        "max": max(values),
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build CADMR-Bench v1 long-medium dataset.")
    parser.add_argument("--output", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--target-per-category", type=int, default=10)
    parser.add_argument("--min-messages", type=int, default=20)
    parser.add_argument("--max-messages", type=int, default=40)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--strict", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    cases, report = build_long_medium_cases(
        target_per_category=args.target_per_category,
        min_messages=args.min_messages,
        max_messages=args.max_messages,
        seed=args.seed,
        strict=args.strict,
    )
    write_json(args.output, cases)
    write_json(args.report, report)
    print("CADMR-Bench v1 long-medium build completed.")
    print(f"Output: {args.output}")
    print(f"Report: {args.report}")
    print(f"Final total: {report['final_total']}")
    print(f"Message count summary: {report['message_count_summary']}")
    print(f"Partial: {report['partial']}")
    return 1 if args.strict and report["partial"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
