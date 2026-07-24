"""Build a compact human/LLM judge sample for CADMR-Bench outputs."""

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
    input_path = Path(path)
    if not input_path.exists():
        return []
    rows = []
    with input_path.open("r", encoding="utf-8") as file:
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


def build_judge_sample(
    *,
    data_path: str | Path,
    diagnostics_dir: str | Path,
    outputs_full_path: str | Path,
    outputs_oracle_path: str | Path,
    output_path: str | Path,
    max_cases: int = 60,
    scores_v1_path: str | Path | None = None,
    scores_v2_path: str | Path | None = None,
) -> list[dict[str, Any]]:
    cases = load_json(data_path)
    case_by_uid = {case["uid"]: case for case in cases}
    full_outputs = _output_map(read_jsonl(outputs_full_path))
    oracle_outputs = _output_map(read_jsonl(outputs_oracle_path))
    v1_scores = _score_map(scores_v1_path)
    v2_scores = _score_map(scores_v2_path, score_field="score_v2")

    selected_keys = _select_keys(Path(diagnostics_dir), max_cases=max_cases)
    rows = []
    for uid, dim in selected_keys:
        case = case_by_uid.get(uid)
        if not case:
            continue
        full_output = full_outputs.get((uid, dim), {})
        oracle_output = oracle_outputs.get((uid, dim), {})
        rows.append(
            {
                "uid": uid,
                "category": case.get("category"),
                "subtype": case.get("subtype"),
                "dim": dim,
                "query": case.get("probing_queries", {}).get(f"{dim}_query", ""),
                "model_response": full_output.get("response", ""),
                "oracle_response": oracle_output.get("response", ""),
                "gold_required": case.get("gold_behavior", {}).get("required", []),
                "gold_forbidden": case.get("gold_behavior", {}).get("forbidden", []),
                "gold_memory_usability_summary": _gold_memory_summary(case),
                "judge_rubric": JUDGE_RUBRIC,
                "v1_score": v1_scores.get((uid, dim)),
                "v2_score": v2_scores.get((uid, dim)),
            }
        )
    write_jsonl(output_path, rows)
    return rows


def _select_keys(diagnostics_dir: Path, max_cases: int) -> list[tuple[str, str]]:
    ordered: list[tuple[str, str]] = []
    seen = set()

    def add(uid: str | None, dim: str | None) -> None:
        if not uid or not dim:
            return
        key = (str(uid), str(dim))
        if key not in seen and len(ordered) < max_cases:
            seen.add(key)
            ordered.append(key)

    for row in read_jsonl(diagnostics_dir / "dim2_low_score_cases.jsonl")[:15]:
        add(row.get("uid"), row.get("dim", "dim2"))
    for row in read_jsonl(diagnostics_dir / "full_vs_oracle_gap_cases.jsonl")[:15]:
        add(row.get("uid"), row.get("dim"))
    for row in read_jsonl(diagnostics_dir / "scorer_miss_candidates.jsonl")[:15]:
        add(row.get("uid"), row.get("dim"))

    per_category: dict[str, int] = {}
    for row in read_jsonl(diagnostics_dir / "hardest_category_cases.jsonl"):
        category = str(row.get("category", ""))
        if per_category.get(category, 0) >= 5:
            continue
        before = len(ordered)
        add(row.get("uid"), row.get("dim"))
        if len(ordered) > before:
            per_category[category] = per_category.get(category, 0) + 1
    return ordered[:max_cases]


def _output_map(rows: list[dict[str, Any]]) -> dict[tuple[str, str], dict[str, Any]]:
    return {(str(row.get("uid")), str(row.get("dim"))): row for row in rows}


def _score_map(path: str | Path | None, score_field: str = "score") -> dict[tuple[str, str], float]:
    if not path or not Path(path).exists():
        return {}
    data = load_json(path)
    result = {}
    for record in data.get("records", []):
        score = record.get(score_field, record.get("score"))
        if score is not None:
            result[(str(record.get("uid")), str(record.get("dim")))] = float(score)
    return result


def _gold_memory_summary(case: dict[str, Any]) -> list[dict[str, Any]]:
    memories = {memory["memory_id"]: memory for memory in case.get("ordinary_memories", []) if isinstance(memory, dict)}
    summary = []
    for item in case.get("gold_memory_usability", []):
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
    parser = argparse.ArgumentParser(description="Build CADMR-Bench judge sample JSONL.")
    parser.add_argument("--data", required=True)
    parser.add_argument("--scores-v1")
    parser.add_argument("--scores-v2")
    parser.add_argument("--diagnostics-dir", required=True)
    parser.add_argument("--outputs-full", required=True)
    parser.add_argument("--outputs-oracle", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--max-cases", type=int, default=60)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    rows = build_judge_sample(
        data_path=args.data,
        diagnostics_dir=args.diagnostics_dir,
        outputs_full_path=args.outputs_full,
        outputs_oracle_path=args.outputs_oracle,
        output_path=args.output,
        max_cases=args.max_cases,
        scores_v1_path=args.scores_v1,
        scores_v2_path=args.scores_v2,
    )
    print("CADMR-Bench judge sample built.")
    print(f"Rows: {len(rows)}")
    print(f"Output: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
