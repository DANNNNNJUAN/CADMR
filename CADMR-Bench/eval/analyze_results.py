"""Analyze CADMR-Bench baseline score files."""

from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path
from typing import Any


def load_json(path: str | Path) -> Any:
    with Path(path).open("r", encoding="utf-8") as file:
        return json.load(file)


def save_json(path: str | Path, data: Any) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def analyze_score_files(score_paths: list[str | Path]) -> dict[str, Any]:
    all_records: list[dict[str, Any]] = []
    for path in score_paths:
        score_data = load_json(path)
        all_records.extend(score_data.get("records", []))
    return analyze_records(all_records)


def analyze_records(records: list[dict[str, Any]]) -> dict[str, Any]:
    overall_by_mode = _mode_average(records)
    category_by_mode = _nested_average(records, "category")
    dim_by_mode = _nested_average(records, "dim")
    return {
        "overall_scores_by_mode": overall_by_mode,
        "category_scores_by_mode": category_by_mode,
        "dim_scores_by_mode": dim_by_mode,
        "delta_full_vs_query_only": _delta(overall_by_mode, "full_haystack", "query_only"),
        "delta_oracle_vs_full": _delta(overall_by_mode, "gold_memory_oracle", "full_haystack"),
        "hardest_categories": _rank_categories(category_by_mode, reverse=False),
        "easiest_categories": _rank_categories(category_by_mode, reverse=True),
    }


def _mode_average(records: list[dict[str, Any]]) -> dict[str, float]:
    values: dict[str, list[float]] = defaultdict(list)
    for record in records:
        values[str(record.get("mode", ""))].append(float(record.get("score", 0.0)))
    return {mode: sum(scores) / len(scores) for mode, scores in sorted(values.items()) if scores}


def _nested_average(records: list[dict[str, Any]], field: str) -> dict[str, dict[str, float]]:
    values: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for record in records:
        mode = str(record.get("mode", ""))
        key = str(record.get(field, ""))
        values[mode][key].append(float(record.get("score", 0.0)))
    return {
        mode: {key: sum(scores) / len(scores) for key, scores in sorted(group.items()) if scores}
        for mode, group in sorted(values.items())
    }


def _delta(overall_by_mode: dict[str, float], left: str, right: str) -> float | None:
    if left not in overall_by_mode or right not in overall_by_mode:
        return None
    return overall_by_mode[left] - overall_by_mode[right]


def _rank_categories(category_by_mode: dict[str, dict[str, float]], reverse: bool) -> list[dict[str, float | str]]:
    category_values: dict[str, list[float]] = defaultdict(list)
    for category_scores in category_by_mode.values():
        for category, score in category_scores.items():
            category_values[category].append(score)
    ranked = [
        {"category": category, "score": sum(scores) / len(scores)}
        for category, scores in category_values.items()
        if scores
    ]
    return sorted(ranked, key=lambda item: item["score"], reverse=reverse)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Analyze CADMR-Bench score files.")
    parser.add_argument("--scores", nargs="+", required=True)
    parser.add_argument("--output", required=True)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    summary = analyze_score_files(args.scores)
    save_json(args.output, summary)
    print("CADMR-Bench analysis completed.")
    print(f"Score files: {len(args.scores)}")
    print(f"Output: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
