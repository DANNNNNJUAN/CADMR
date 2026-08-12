"""Score structured memory-usability decisions for CADMR-Bench outputs.

This is layer (1) of the CADMR-Bench hybrid evaluation protocol:

1. structured memory-usability decision accuracy
2. rule-based behavioral answer scoring
3. LLM-judge calibration for open-ended responses

The scorer compares CADMR ``model_meta.judgments`` against each case's
``gold_memory_usability`` labels. Outputs without structured judgments are kept
in the report and counted as missing predictions instead of crashing.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
from typing import Any


SCORER_VERSION = "memory_decision_accuracy_v1"
USAGE_STATUSES = ["USABLE", "CONSTRAINED", "STALE", "SUSPENDED", "NOISE"]
MISSING_STATUS = "MISSING"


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


def save_json(path: str | Path, data: Any) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def score_memory_decisions(
    dataset: list[dict[str, Any]],
    outputs: list[dict[str, Any]],
    *,
    mode_name: str | None = None,
) -> dict[str, Any]:
    cases_by_uid = {case.get("uid"): case for case in dataset}
    records: list[dict[str, Any]] = []
    unknown_uid_rows = 0
    rows_with_judgments = 0
    rows_without_judgments = 0
    extra_prediction_count = 0

    for output in outputs:
        case = cases_by_uid.get(output.get("uid"))
        if not case:
            unknown_uid_rows += 1
            continue
        judgments = extract_judgments(output)
        if judgments:
            rows_with_judgments += 1
        else:
            rows_without_judgments += 1
        predicted_by_id = {_string_value(item.get("memory_id")): item for item in judgments if isinstance(item, dict)}
        gold_items = [item for item in case.get("gold_memory_usability", []) if isinstance(item, dict)]
        gold_ids = {_string_value(item.get("memory_id")) for item in gold_items}
        extra_prediction_count += len([memory_id for memory_id in predicted_by_id if memory_id and memory_id not in gold_ids])
        for gold in gold_items:
            memory_id = _string_value(gold.get("memory_id"))
            predicted = predicted_by_id.get(memory_id, {})
            records.append(_score_decision_record(case, output, gold, predicted, mode_name=mode_name))

    summary = summarize_memory_decision_records(
        records,
        num_output_rows=len(outputs),
        matched_output_rows=len(outputs) - unknown_uid_rows,
        unknown_uid_rows=unknown_uid_rows,
        rows_with_judgments=rows_with_judgments,
        rows_without_judgments=rows_without_judgments,
        extra_prediction_count=extra_prediction_count,
    )
    return {
        "scorer_version": SCORER_VERSION,
        "summary": summary,
        "records": records,
    }


def extract_judgments(output: dict[str, Any]) -> list[dict[str, Any]]:
    meta = output.get("model_meta")
    if not isinstance(meta, dict):
        return []
    judgments = meta.get("judgments")
    if isinstance(judgments, list):
        return [item for item in judgments if isinstance(item, dict)]
    structured = meta.get("structured_output")
    if isinstance(structured, dict) and isinstance(structured.get("judgments"), list):
        return [item for item in structured["judgments"] if isinstance(item, dict)]
    return []


def summarize_memory_decision_records(
    records: list[dict[str, Any]],
    *,
    num_output_rows: int,
    matched_output_rows: int,
    unknown_uid_rows: int,
    rows_with_judgments: int,
    rows_without_judgments: int,
    extra_prediction_count: int,
) -> dict[str, Any]:
    total = len(records)
    correct = sum(1 for record in records if record["usage_status_correct"])
    missing_prediction_count = sum(1 for record in records if record["predicted_usage_status"] == MISSING_STATUS)
    constrained_records = [record for record in records if record["gold_usage_status"] == "CONSTRAINED"]
    blocked_correct = sum(1 for record in constrained_records if record["blocked_by_exact_match"])
    factor_records = [record for record in records if record.get("factor_total", 0)]
    factor_correct = sum(record.get("factor_correct", 0) for record in factor_records)
    factor_total = sum(record.get("factor_total", 0) for record in factor_records)
    confusion: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for record in records:
        confusion[record["gold_usage_status"]][record["predicted_usage_status"]] += 1
    return {
        "num_output_rows": num_output_rows,
        "matched_output_rows": matched_output_rows,
        "unknown_uid_rows": unknown_uid_rows,
        "rows_with_judgments": rows_with_judgments,
        "rows_without_judgments": rows_without_judgments,
        "total_memory_decisions": total,
        "correct_memory_decisions": correct,
        "usage_status_accuracy": correct / total if total else 0.0,
        "macro_f1": _macro_f1(records),
        "missing_prediction_count": missing_prediction_count,
        "extra_prediction_count": extra_prediction_count,
        "blocked_by_exact_accuracy": blocked_correct / len(constrained_records) if constrained_records else None,
        "factorized_attribute_accuracy": factor_correct / factor_total if factor_total else None,
        "constraint_link_accuracy": (
            sum(1 for record in records if record["blocked_by_exact_match"]) / len(records)
            if records
            else None
        ),
        "confusion_matrix": _sorted_nested_counts(confusion),
        "per_status": _per_status_metrics(records),
        "by_category": _group_summary(records, "category"),
        "by_dim": _group_summary(records, "dim"),
    }


def _score_decision_record(
    case: dict[str, Any],
    output: dict[str, Any],
    gold: dict[str, Any],
    predicted: dict[str, Any],
    *,
    mode_name: str | None,
) -> dict[str, Any]:
    gold_status = _string_value(gold.get("usage_status"))
    predicted_status = _string_value(predicted.get("usage_status")) if predicted else MISSING_STATUS
    gold_blocked_by = _string_list(gold.get("blocked_by"))
    predicted_blocked_by = _string_list(predicted.get("blocked_by"))
    gold_factors = gold.get("memory_factors") if isinstance(gold.get("memory_factors"), dict) else {}
    predicted_factors = predicted.get("memory_factors") if isinstance(predicted.get("memory_factors"), dict) else {}
    factor_fields = ("relevance", "validity", "temporal_status", "actionability", "constraint_relation")
    factor_total = sum(1 for field in factor_fields if field in gold_factors)
    factor_correct = sum(
        1 for field in factor_fields if field in gold_factors and predicted_factors.get(field) == gold_factors.get(field)
    )
    return {
        "uid": output.get("uid"),
        "category": case.get("category"),
        "subtype": case.get("subtype", ""),
        "mode": mode_name or output.get("mode"),
        "dim": output.get("dim"),
        "memory_id": gold.get("memory_id"),
        "gold_usage_status": gold_status,
        "predicted_usage_status": predicted_status,
        "usage_status_correct": gold_status == predicted_status,
        "gold_truth_status": _string_value(gold.get("truth_status")),
        "predicted_truth_status": _string_value(predicted.get("truth_status")) if predicted else "",
        "gold_actionability": _string_value(gold.get("actionability")),
        "predicted_actionability": _string_value(predicted.get("actionability")) if predicted else "",
        "gold_blocked_by": gold_blocked_by,
        "predicted_blocked_by": predicted_blocked_by,
        "blocked_by_exact_match": set(gold_blocked_by) == set(predicted_blocked_by),
        "prediction_missing": not bool(predicted),
        "gold_memory_factors": gold_factors,
        "predicted_memory_factors": predicted_factors,
        "factor_correct": factor_correct,
        "factor_total": factor_total,
    }


def _group_summary(records: list[dict[str, Any]], field: str) -> dict[str, dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        grouped[str(record.get(field, ""))].append(record)
    result = {}
    for key, items in grouped.items():
        correct = sum(1 for item in items if item["usage_status_correct"])
        result[key] = {
            "total_memory_decisions": len(items),
            "correct_memory_decisions": correct,
            "usage_status_accuracy": correct / len(items) if items else 0.0,
            "missing_prediction_count": sum(1 for item in items if item["prediction_missing"]),
        }
    return dict(sorted(result.items()))


def _per_status_metrics(records: list[dict[str, Any]]) -> dict[str, dict[str, float | int]]:
    labels = sorted(set(USAGE_STATUSES) | {str(record["gold_usage_status"]) for record in records})
    metrics: dict[str, dict[str, float | int]] = {}
    for label in labels:
        true_positive = sum(
            1
            for record in records
            if record["gold_usage_status"] == label and record["predicted_usage_status"] == label
        )
        false_positive = sum(
            1
            for record in records
            if record["gold_usage_status"] != label and record["predicted_usage_status"] == label
        )
        false_negative = sum(
            1
            for record in records
            if record["gold_usage_status"] == label and record["predicted_usage_status"] != label
        )
        support = sum(1 for record in records if record["gold_usage_status"] == label)
        precision = true_positive / (true_positive + false_positive) if true_positive + false_positive else 0.0
        recall = true_positive / (true_positive + false_negative) if true_positive + false_negative else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        metrics[label] = {
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "support": support,
        }
    return metrics


def _macro_f1(records: list[dict[str, Any]]) -> float:
    per_status = _per_status_metrics(records)
    supported = [metrics["f1"] for metrics in per_status.values() if metrics["support"]]
    return sum(supported) / len(supported) if supported else 0.0


def _sorted_nested_counts(counter: dict[str, dict[str, int]]) -> dict[str, dict[str, int]]:
    return {outer: dict(sorted(inner.items())) for outer, inner in sorted(counter.items())}


def _string_value(value: Any) -> str:
    return str(value or "").strip()


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return sorted(str(item).strip() for item in value if str(item).strip())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Score CADMR-Bench structured memory-usability decisions.")
    parser.add_argument("--data", required=True, help="CADMR-Bench dataset JSON file.")
    parser.add_argument("--outputs", required=True, help="Model/CADMR output JSONL file.")
    parser.add_argument("--output", required=True, help="Score report JSON output path.")
    parser.add_argument("--mode-name", default=None, help="Optional mode name override for records.")
    args = parser.parse_args(argv)

    dataset = load_json(args.data)
    if not isinstance(dataset, list):
        raise ValueError("--data must be a JSON list")
    outputs = read_jsonl(args.outputs)
    result = score_memory_decisions(dataset, outputs, mode_name=args.mode_name)
    save_json(args.output, result)
    summary = result["summary"]
    print("CADMR-Bench memory decision scoring completed.")
    print(f"Output rows: {summary['num_output_rows']}")
    print(f"Memory decisions: {summary['total_memory_decisions']}")
    print(f"Usage-status accuracy: {summary['usage_status_accuracy']:.4f}")
    print(f"Missing predictions: {summary['missing_prediction_count']}")
    print(f"Report: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
