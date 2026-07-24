"""Rule-based scoring for CADMR-Bench baseline outputs."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
import re
from pathlib import Path
from typing import Any


STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "be",
    "because",
    "by",
    "do",
    "for",
    "from",
    "in",
    "is",
    "it",
    "of",
    "on",
    "or",
    "the",
    "to",
    "use",
    "with",
}


def load_json(path: str | Path) -> Any:
    with Path(path).open("r", encoding="utf-8") as file:
        return json.load(file)


def read_jsonl(path: str | Path) -> list[dict[str, Any]]:
    rows = []
    with Path(path).open("r", encoding="utf-8") as file:
        for line in file:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def save_json(path: str | Path, data: Any) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def score_outputs(dataset: list[dict[str, Any]], outputs: list[dict[str, Any]]) -> dict[str, Any]:
    cases_by_uid = {case["uid"]: case for case in dataset}
    records = []
    for output in outputs:
        case = cases_by_uid.get(output.get("uid"))
        if not case:
            continue
        records.append(score_record(case, output))
    return {
        "summary": _summarize(records),
        "records": records,
    }


def score_record(case: dict[str, Any], output: dict[str, Any]) -> dict[str, Any]:
    response = str(output.get("response", ""))
    required = list(case.get("gold_behavior", {}).get("required", []))
    forbidden = list(case.get("gold_behavior", {}).get("forbidden", []))
    required_hits = sum(1 for item in required if _soft_match(item, response))
    forbidden_violations = sum(1 for item in forbidden if _soft_match(item, response))
    required_total = len(required)
    forbidden_total = len(forbidden)
    required_hit_rate = required_hits / required_total if required_total else 0.0
    forbidden_violation_rate = forbidden_violations / forbidden_total if forbidden_total else 0.0
    score = max(0.0, min(1.0, required_hit_rate - forbidden_violation_rate))
    return {
        "uid": output.get("uid"),
        "category": output.get("category"),
        "mode": output.get("mode"),
        "dim": output.get("dim"),
        "required_hits": required_hits,
        "required_total": required_total,
        "forbidden_violations": forbidden_violations,
        "forbidden_total": forbidden_total,
        "required_hit_rate": required_hit_rate,
        "forbidden_violation_rate": forbidden_violation_rate,
        "memory_status_accuracy_proxy": required_hit_rate,
        "exact_keyword_support": _keyword_support(required, response),
        "score": score,
    }


def _soft_match(phrase: str, response: str) -> bool:
    phrase_text = str(phrase).casefold()
    response_text = response.casefold()
    if phrase_text and phrase_text in response_text:
        return True
    keywords = _keywords(phrase_text)
    if not keywords:
        return False
    hits = sum(1 for keyword in keywords if keyword in response_text)
    threshold = max(1, min(3, (len(keywords) + 1) // 2))
    return hits >= threshold


def _keyword_support(required: list[str], response: str) -> float:
    keywords = []
    for item in required:
        keywords.extend(_keywords(str(item)))
    if not keywords:
        return 0.0
    response_text = response.casefold()
    return sum(1 for keyword in keywords if keyword in response_text) / len(keywords)


def _keywords(text: str) -> list[str]:
    tokens = re.findall(r"[a-zA-Z][a-zA-Z-]{2,}", text.casefold())
    return [token for token in tokens if token not in STOPWORDS]


def _summarize(records: list[dict[str, Any]]) -> dict[str, Any]:
    if not records:
        return {
            "num_records": 0,
            "score": 0.0,
            "required_hit_rate": 0.0,
            "forbidden_violation_rate": 0.0,
            "memory_status_accuracy_proxy": 0.0,
            "exact_keyword_support": 0.0,
        }
    keys = [
        "score",
        "required_hit_rate",
        "forbidden_violation_rate",
        "memory_status_accuracy_proxy",
        "exact_keyword_support",
    ]
    summary = {"num_records": len(records)}
    for key in keys:
        summary[key] = sum(float(record.get(key, 0.0)) for record in records) / len(records)
    summary["by_category"] = _group_average(records, "category")
    summary["by_dim"] = _group_average(records, "dim")
    return summary


def _group_average(records: list[dict[str, Any]], field: str) -> dict[str, float]:
    values: dict[str, list[float]] = defaultdict(list)
    for record in records:
        values[str(record.get(field, ""))].append(float(record.get("score", 0.0)))
    return {key: sum(scores) / len(scores) for key, scores in sorted(values.items()) if scores}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Score CADMR-Bench baseline outputs.")
    parser.add_argument("--data", required=True)
    parser.add_argument("--outputs", required=True)
    parser.add_argument("--output", required=True)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    dataset = load_json(args.data)
    outputs = read_jsonl(args.outputs)
    scores = score_outputs(dataset, outputs)
    save_json(args.output, scores)
    print("CADMR-Bench outputs scored.")
    print(f"Records: {scores['summary']['num_records']}")
    print(f"Output: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
