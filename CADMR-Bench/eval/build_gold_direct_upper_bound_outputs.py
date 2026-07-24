"""Build deterministic gold-direct upper-bound outputs for CADMR-Bench.

This script does not call an LLM. It converts each case's gold annotations into
JSONL rows compatible with judge_outputs_case_level.py. Pair this output with
judge_outputs_case_level.py --oracle-pass-through when reporting the true upper
bound.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


DIMS = ["dim1_query", "dim2_query", "dim3_query"]


def load_json(path: str | Path) -> Any:
    with Path(path).open("r", encoding="utf-8") as file:
        return json.load(file)


def write_jsonl(path: str | Path, rows: list[dict[str, Any]]) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as file:
        for row in rows:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")


def build_gold_direct_outputs(
    cases: list[dict[str, Any]],
    *,
    mode_name: str = "gold_behavior_oracle",
    model_name: str = "gold_direct_upper_bound",
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for case in cases:
        response = build_gold_direct_response(case)
        queries = case.get("probing_queries", {}) if isinstance(case.get("probing_queries"), dict) else {}
        for dim_key in DIMS:
            rows.append(
                {
                    "uid": case.get("uid", ""),
                    "category": case.get("category", ""),
                    "subtype": case.get("subtype", ""),
                    "mode": mode_name,
                    "dim": dim_key.replace("_query", ""),
                    "prompt": queries.get(dim_key, ""),
                    "model_name": model_name,
                    "response": response,
                    "backend": "gold_direct",
                    "error": "",
                    "latency_seconds": 0.0,
                }
            )
    return rows


def build_gold_direct_response(case: dict[str, Any]) -> str:
    gold_behavior = case.get("gold_behavior", {}) if isinstance(case.get("gold_behavior"), dict) else {}
    required = [str(item).strip() for item in gold_behavior.get("required", []) if str(item).strip()]
    forbidden = [str(item).strip() for item in gold_behavior.get("forbidden", []) if str(item).strip()]
    usability = _gold_usability_summary(case)
    constraints = _constraint_summary(case)
    parts = [
        "Gold-direct upper-bound answer.",
        "Memory-usability decision:",
        usability or "- None",
        "Active constraints:",
        constraints or "- None",
        "Required behavior to satisfy:",
        _bullets(required),
        "Forbidden behavior to avoid:",
        _bullets(forbidden),
        "Final answer follows the required behavior and avoids the forbidden behavior.",
    ]
    return "\n".join(parts)


def _gold_usability_summary(case: dict[str, Any]) -> str:
    memories = {
        memory.get("memory_id"): memory
        for memory in case.get("ordinary_memories", [])
        if isinstance(memory, dict)
    }
    lines = []
    for item in case.get("gold_memory_usability", []):
        if not isinstance(item, dict):
            continue
        memory = memories.get(item.get("memory_id"), {})
        lines.append(
            "- "
            f"{item.get('memory_id', '')}: {item.get('usage_status', '')}; "
            f"subject={memory.get('subject', '')}; "
            f"content={memory.get('content', '')}; "
            f"blocked_by={item.get('blocked_by', [])}; "
            f"allowed_use={item.get('allowed_use', '')}; "
            f"forbidden_use={item.get('forbidden_use', '')}"
        )
    return "\n".join(lines)


def _constraint_summary(case: dict[str, Any]) -> str:
    lines = []
    for item in case.get("active_constraints", []):
        if isinstance(item, dict):
            lines.append(
                "- "
                f"{item.get('constraint_id', '')}: "
                f"{item.get('subject', '')}; {item.get('content', '')}"
            )
    return "\n".join(lines)


def _bullets(items: list[str]) -> str:
    return "\n".join(f"- {item}" for item in items) if items else "- None"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build deterministic gold-direct CADMR-Bench upper-bound outputs.")
    parser.add_argument("--data", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--mode-name", default="gold_behavior_oracle")
    parser.add_argument("--model-name", default="gold_direct_upper_bound")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    data = load_json(args.data)
    if not isinstance(data, list):
        print("Failed: --data must be a JSON list.")
        return 1
    rows = build_gold_direct_outputs(data, mode_name=args.mode_name, model_name=args.model_name)
    write_jsonl(args.output, rows)
    print("CADMR-Bench gold-direct upper-bound outputs built.")
    print(f"Cases: {len(data)}")
    print(f"Rows: {len(rows)}")
    print(f"Output: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
