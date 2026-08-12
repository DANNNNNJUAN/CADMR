"""Build gold-free full-history baseline prompts from the Long adapter output."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


DIMS = ("dim1", "dim2", "dim3")


def load_cases(path: str | Path) -> list[dict[str, Any]]:
    value = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(value, list) or any(not isinstance(row, dict) for row in value):
        raise ValueError("--data must be a JSON list of objects")
    return value


def build_prompts(cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for case in cases:
        history = format_visible_history(case)
        for dim in DIMS:
            rows.append(
                {
                    "uid": str(case["uid"]),
                    "category": str(case.get("category", "")),
                    "subtype": str(case.get("subtype", "")),
                    "mode": "full_haystack",
                    "dim": dim,
                    "prompt": "\n".join(
                        [
                            "Answer the user's question directly and concisely.",
                            "Prior conversation:",
                            history,
                            f"User question: {case['probing_queries'][f'{dim}_query']}",
                        ]
                    ),
                }
            )
    return rows


def format_visible_history(case: dict[str, Any]) -> str:
    sessions = case.get("haystack_session")
    timestamps = case.get("session_timestamps")
    if not isinstance(sessions, list) or not isinstance(timestamps, list):
        raise ValueError("adapted case must contain sessions and timestamps")
    if len(sessions) != len(timestamps):
        raise ValueError("sessions and timestamps must align one-to-one")
    lines: list[str] = []
    for index, (session, timestamp) in enumerate(zip(sessions, timestamps, strict=True), start=1):
        lines.append(f"Session {index} [{timestamp}]:")
        if not isinstance(session, list):
            raise ValueError("each session must be a list")
        for message in session:
            if not isinstance(message, dict):
                continue
            role = str(message.get("role", "unknown"))
            content = str(message.get("content", ""))
            lines.append(f"- {role}: {content}")
    return "\n".join(lines)


def write_jsonl(path: str | Path, rows: list[dict[str, Any]]) -> None:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build CADMR Long full-history baseline prompts.")
    parser.add_argument("--data", required=True)
    parser.add_argument("--output", required=True)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    rows = build_prompts(load_cases(args.data))
    write_jsonl(args.output, rows)
    print("CADMR Long baseline prompts built.")
    print(f"Prompts: {len(rows)}")
    print(f"Output: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
