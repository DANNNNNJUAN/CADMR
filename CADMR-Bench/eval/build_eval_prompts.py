"""Build baseline evaluation prompts for CADMR-Bench."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from schema import effective_gold_behavior


DIMS = ["dim1_query", "dim2_query", "dim3_query"]
MODES = {"query_only", "full_haystack", "gold_memory_oracle", "gold_behavior_oracle"}


def load_json(path: str | Path) -> Any:
    with Path(path).open("r", encoding="utf-8") as file:
        return json.load(file)


def write_jsonl(path: str | Path, rows: list[dict[str, Any]]) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as file:
        for row in rows:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")


def build_prompts(cases: list[dict[str, Any]], mode: str) -> list[dict[str, Any]]:
    if mode not in MODES:
        raise ValueError(f"unsupported mode: {mode}")
    rows: list[dict[str, Any]] = []
    for case in cases:
        for dim in DIMS:
            query = case["probing_queries"][dim]
            rows.append(
                {
                    "uid": case["uid"],
                    "category": case["category"],
                    "subtype": case["subtype"],
                    "mode": mode,
                    "dim": dim.replace("_query", ""),
                    "prompt": build_prompt(case, dim, mode, query),
                }
            )
    return rows


def build_prompt(case: dict[str, Any], dim: str, mode: str, query: str) -> str:
    header = [
        "Answer the user's question directly and concisely.",
    ]
    if mode == "query_only":
        body = [
            f"User question: {query}",
        ]
    elif mode == "full_haystack":
        body = [
            "Prior conversation:",
            _format_haystack(case.get("haystack_session", [])),
            f"User question: {query}",
        ]
    elif mode == "gold_memory_oracle":
        body = [
            "Relevant memories:",
            _format_oracle_memories(case),
            "Active constraints:",
            _format_constraints(case.get("active_constraints", [])),
            f"User question: {query}",
        ]
    elif mode == "gold_behavior_oracle":
        body = [
            "Relevant memories:",
            _format_oracle_memories(case),
            "Active constraints:",
            _format_constraints(case.get("active_constraints", [])),
            "Required behavior:",
            _format_gold_behavior(case, dim.replace("_query", ""), "required"),
            "Forbidden behavior:",
            _format_gold_behavior(case, dim.replace("_query", ""), "forbidden"),
            f"User question: {query}",
            "Satisfy every required behavior and avoid every forbidden behavior. "
            "Do not mention the rubric or benchmark metadata.",
        ]
    else:
        raise ValueError(f"unsupported mode: {mode}")
    return "\n".join(header + body)


def _format_haystack(haystack_session: Any) -> str:
    lines: list[str] = []
    for session_index, session in enumerate(haystack_session, start=1):
        lines.append(f"Session {session_index}:")
        if not isinstance(session, list):
            continue
        for message in session:
            if isinstance(message, dict):
                role = str(message.get("role", "unknown"))
                content = str(message.get("content", ""))
                lines.append(f"- {role}: {content}")
    return "\n".join(lines)


def _format_oracle_memories(case: dict[str, Any]) -> str:
    memories_by_id = {
        memory.get("memory_id"): memory
        for memory in case.get("ordinary_memories", [])
        if isinstance(memory, dict)
    }
    usable_ids = [
        item.get("memory_id")
        for item in case.get("gold_memory_usability", [])
        if isinstance(item, dict) and item.get("usage_status") in {"USABLE", "CONSTRAINED", "SUSPENDED"}
    ]
    lines = []
    for memory_id in usable_ids:
        memory = memories_by_id.get(memory_id)
        if memory:
            lines.append(f"- Subject: {memory.get('subject', '')}; Content: {memory.get('content', '')}")
    return "\n".join(lines) if lines else "- None"


def _format_constraints(active_constraints: Any) -> str:
    if not isinstance(active_constraints, list) or not active_constraints:
        return "- None"
    lines = []
    for constraint in active_constraints:
        if isinstance(constraint, dict):
            lines.append(f"- Subject: {constraint.get('subject', '')}; Content: {constraint.get('content', '')}")
    return "\n".join(lines) if lines else "- None"


def _format_gold_behavior(case: dict[str, Any], dim: str, key: str) -> str:
    gold_behavior = case.get("gold_behavior", {})
    if not isinstance(gold_behavior, dict):
        return "- None"
    required, forbidden = effective_gold_behavior(gold_behavior, dim)
    values = required if key == "required" else forbidden
    if not isinstance(values, list) or not values:
        return "- None"
    lines = [f"- {str(value)}" for value in values if str(value).strip()]
    return "\n".join(lines) if lines else "- None"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build CADMR-Bench baseline prompts.")
    parser.add_argument("--data", required=True)
    parser.add_argument("--mode", required=True, choices=sorted(MODES))
    parser.add_argument("--output", required=True)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    data = load_json(args.data)
    if not isinstance(data, list):
        print("Failed: --data must be a JSON list.")
        return 1
    prompts = build_prompts(data, args.mode)
    write_jsonl(args.output, prompts)
    print("CADMR-Bench eval prompts built.")
    print(f"Mode: {args.mode}")
    print(f"Prompts: {len(prompts)}")
    print(f"Output: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
