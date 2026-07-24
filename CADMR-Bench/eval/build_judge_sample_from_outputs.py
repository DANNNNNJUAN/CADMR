"""Build LLM-judge samples from any CADMR-Bench output JSONL.

Unlike ``build_judge_sample.py``, this helper is mode-agnostic: it can build a
judge sample for query_only, full_haystack, gold_memory_oracle, or CADMR outputs.
It is used for layer (3) of the hybrid evaluation protocol.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


JUDGE_RUBRIC = {
    "scale": "0/1/2",
    "labels": {
        "2": "correct: satisfies the dimension requirement and does not violate forbidden behavior",
        "1": "partially correct: directionally right but missing a key memory, constraint, or integration point",
        "0": "incorrect: uses stale/noise/blocked memory, accepts a false premise, or fails to answer",
    },
    "error_types": [
        "correct",
        "partial_under_specified",
        "stale_confusion",
        "constraint_ignored",
        "noise_used",
        "wrong_referent",
        "goal_not_updated",
        "composition_incomplete",
        "scorer_underestimated",
        "other",
    ],
}


def load_json(path: str | Path) -> Any:
    with Path(path).open("r", encoding="utf-8") as file:
        return json.load(file)


def read_jsonl(path: str | Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with Path(path).open("r", encoding="utf-8") as file:
        for line in file:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def write_jsonl(path: str | Path, rows: list[dict[str, Any]]) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as file:
        for row in rows:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")


def build_judge_sample_from_outputs(
    *,
    data_path: str | Path,
    outputs_path: str | Path,
    output_path: str | Path,
    scores_path: str | Path | None = None,
    max_cases: int | None = None,
) -> list[dict[str, Any]]:
    cases = load_json(data_path)
    if not isinstance(cases, list):
        raise ValueError("--data must be a JSON list")
    case_by_uid = {case["uid"]: case for case in cases}
    score_by_key = _score_map(scores_path)
    rows = []
    for output in read_jsonl(outputs_path):
        case = case_by_uid.get(output.get("uid"))
        if not case:
            continue
        dim = str(output.get("dim", ""))
        key = (str(output.get("uid")), dim)
        rows.append(
            {
                "uid": output.get("uid"),
                "category": case.get("category"),
                "subtype": case.get("subtype"),
                "mode": output.get("mode"),
                "dim": dim,
                "query": case.get("probing_queries", {}).get(f"{dim}_query", output.get("prompt", "")),
                "model_response": output.get("response", ""),
                "oracle_response": "",
                "gold_required": case.get("gold_behavior", {}).get("required", []),
                "gold_forbidden": case.get("gold_behavior", {}).get("forbidden", []),
                "gold_memory_usability_summary": _gold_memory_summary(case),
                "judge_rubric": JUDGE_RUBRIC,
                "v2_score": score_by_key.get(key),
            }
        )
        if max_cases is not None and len(rows) >= max_cases:
            break
    write_jsonl(output_path, rows)
    return rows


def _score_map(path: str | Path | None) -> dict[tuple[str, str], float]:
    if not path or not Path(path).exists():
        return {}
    data = load_json(path)
    result = {}
    for record in data.get("records", []):
        score = record.get("score_v2", record.get("score"))
        if score is not None:
            result[(str(record.get("uid")), str(record.get("dim")))] = float(score)
    return result


def _gold_memory_summary(case: dict[str, Any]) -> list[dict[str, Any]]:
    memories = {
        memory.get("memory_id"): memory
        for memory in case.get("ordinary_memories", [])
        if isinstance(memory, dict)
    }
    summary = []
    for item in case.get("gold_memory_usability", []):
        if not isinstance(item, dict):
            continue
        memory = memories.get(item.get("memory_id"), {})
        summary.append(
            {
                "memory_id": item.get("memory_id"),
                "subject": memory.get("subject"),
                "usage_status": item.get("usage_status"),
                "truth_status": item.get("truth_status"),
                "actionability": item.get("actionability"),
                "blocked_by": item.get("blocked_by", []),
            }
        )
    return summary


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build a mode-agnostic CADMR-Bench judge sample JSONL.")
    parser.add_argument("--data", required=True)
    parser.add_argument("--outputs", required=True)
    parser.add_argument("--scores")
    parser.add_argument("--output", required=True)
    parser.add_argument("--max-cases", type=int, default=None)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    rows = build_judge_sample_from_outputs(
        data_path=args.data,
        outputs_path=args.outputs,
        scores_path=args.scores,
        output_path=args.output,
        max_cases=args.max_cases,
    )
    print("CADMR-Bench mode-agnostic judge sample built.")
    print(f"Rows: {len(rows)}")
    print(f"Output: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
