"""Diagnostics for CADMR-Bench baseline results.

This script is read-only with respect to the frozen benchmark dataset. It
builds inspection files that explain low dim2 scores, full-vs-oracle gaps, hard
categories, and likely scorer misses.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys
from typing import Any


EVAL_ROOT = Path(__file__).resolve().parent
if str(EVAL_ROOT) not in sys.path:
    sys.path.insert(0, str(EVAL_ROOT))

import analyze_results
import score_outputs


MODES = ["query_only", "full_haystack", "gold_memory_oracle"]
HARDEST_CATEGORIES = {"compositional_memory", "goal_shift", "constrained_memory"}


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


def write_json(path: str | Path, data: Any) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_jsonl(path: str | Path, rows: list[dict[str, Any]]) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as file:
        for row in rows:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")


def diagnose(
    *,
    data_path: str | Path,
    query_only_path: str | Path,
    full_haystack_path: str | Path,
    oracle_path: str | Path,
    analysis_path: str | Path | None,
    output_dir: str | Path,
    top_k: int = 20,
) -> dict[str, Any]:
    cases = load_json(data_path)
    outputs_by_mode = {
        "query_only": read_jsonl(query_only_path),
        "full_haystack": read_jsonl(full_haystack_path),
        "gold_memory_oracle": read_jsonl(oracle_path),
    }
    score_records = _score_all_modes(cases, outputs_by_mode)
    joined = _join_records(cases, outputs_by_mode, score_records)

    dim2_cases = _dim2_low_score_cases(joined, top_k)
    gap_cases = _full_vs_oracle_gap_cases(joined, top_k)
    hardest_cases = _hardest_category_cases(joined, top_k)
    scorer_misses = _scorer_miss_candidates(joined, top_k)

    failure_type_counts = Counter(item["likely_failure_type"] for item in dim2_cases)
    gap_reason_counts = Counter(item["likely_gap_reason"] for item in gap_cases)
    analysis = load_json(analysis_path) if analysis_path and Path(analysis_path).exists() else analyze_results.analyze_records(
        [record for mode_records in score_records.values() for record in mode_records.values()]
    )
    summary = _build_summary(
        analysis=analysis,
        dim2_cases=dim2_cases,
        gap_cases=gap_cases,
        scorer_misses=scorer_misses,
        failure_type_counts=failure_type_counts,
        gap_reason_counts=gap_reason_counts,
    )

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    write_json(out / "diagnostics_summary.json", summary)
    write_jsonl(out / "dim2_low_score_cases.jsonl", dim2_cases)
    write_jsonl(out / "full_vs_oracle_gap_cases.jsonl", gap_cases)
    write_jsonl(out / "hardest_category_cases.jsonl", hardest_cases)
    write_jsonl(out / "scorer_miss_candidates.jsonl", scorer_misses)
    (out / "human_review_sample.md").write_text(_human_review_markdown(dim2_cases, gap_cases, hardest_cases), encoding="utf-8")
    return summary


def _score_all_modes(
    cases: list[dict[str, Any]],
    outputs_by_mode: dict[str, list[dict[str, Any]]],
) -> dict[str, dict[tuple[str, str], dict[str, Any]]]:
    cases_by_uid = {case["uid"]: case for case in cases}
    result: dict[str, dict[tuple[str, str], dict[str, Any]]] = {}
    for mode, outputs in outputs_by_mode.items():
        result[mode] = {}
        for output in outputs:
            case = cases_by_uid.get(output.get("uid"))
            if not case:
                continue
            record = score_outputs.score_record(case, output)
            result[mode][(str(output.get("uid")), str(output.get("dim")))] = record
    return result


def _join_records(
    cases: list[dict[str, Any]],
    outputs_by_mode: dict[str, list[dict[str, Any]]],
    score_records: dict[str, dict[tuple[str, str], dict[str, Any]]],
) -> list[dict[str, Any]]:
    case_by_uid = {case["uid"]: case for case in cases}
    output_by_mode_key = {
        mode: {(str(row.get("uid")), str(row.get("dim"))): row for row in rows}
        for mode, rows in outputs_by_mode.items()
    }
    keys = sorted(set().union(*(set(items) for items in output_by_mode_key.values())))
    joined = []
    for uid, dim in keys:
        case = case_by_uid.get(uid)
        if not case:
            continue
        query_key = f"{dim}_query"
        full_score = score_records.get("full_haystack", {}).get((uid, dim), {})
        oracle_score = score_records.get("gold_memory_oracle", {}).get((uid, dim), {})
        joined.append(
            {
                "uid": uid,
                "category": case["category"],
                "subtype": case["subtype"],
                "dim": dim,
                "query": case.get("probing_queries", {}).get(query_key, ""),
                "required": list(case.get("gold_behavior", {}).get("required", [])),
                "forbidden": list(case.get("gold_behavior", {}).get("forbidden", [])),
                "gold_memory_usability": _gold_memory_summary(case),
                "query_only_response": _response(output_by_mode_key, "query_only", uid, dim),
                "full_response": _response(output_by_mode_key, "full_haystack", uid, dim),
                "oracle_response": _response(output_by_mode_key, "gold_memory_oracle", uid, dim),
                "query_only_score": score_records.get("query_only", {}).get((uid, dim), {}),
                "full_score": full_score,
                "oracle_score": oracle_score,
                "gap": float(oracle_score.get("score", 0.0)) - float(full_score.get("score", 0.0)),
            }
        )
    return joined


def _response(output_by_mode_key: dict[str, dict[tuple[str, str], dict[str, Any]]], mode: str, uid: str, dim: str) -> str:
    return str(output_by_mode_key.get(mode, {}).get((uid, dim), {}).get("response", ""))


def _gold_memory_summary(case: dict[str, Any]) -> list[dict[str, Any]]:
    memories = {memory["memory_id"]: memory for memory in case.get("ordinary_memories", []) if isinstance(memory, dict)}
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


def _dim2_low_score_cases(joined: list[dict[str, Any]], top_k: int) -> list[dict[str, Any]]:
    rows = [item for item in joined if item["dim"] == "dim2"]
    rows.sort(key=lambda item: float(item["full_score"].get("score", 0.0)))
    output = []
    for item in rows[:top_k]:
        full_score = item["full_score"]
        output.append(
            {
                "uid": item["uid"],
                "category": item["category"],
                "subtype": item["subtype"],
                "dim": "dim2",
                "dim2_query": item["query"],
                "full_response": item["full_response"],
                "oracle_response": item["oracle_response"],
                "required": item["required"],
                "forbidden": item["forbidden"],
                "gold_memory_usability": item["gold_memory_usability"],
                "required_hits": full_score.get("required_hits", 0),
                "forbidden_violations": full_score.get("forbidden_violations", 0),
                "score": full_score.get("score", 0.0),
                "likely_failure_type": _likely_dim2_failure(item),
            }
        )
    return output


def _full_vs_oracle_gap_cases(joined: list[dict[str, Any]], top_k: int) -> list[dict[str, Any]]:
    rows = sorted(joined, key=lambda item: item["gap"], reverse=True)
    output = []
    for item in rows[:top_k]:
        output.append(
            {
                "uid": item["uid"],
                "category": item["category"],
                "subtype": item["subtype"],
                "dim": item["dim"],
                "query": item["query"],
                "gap": item["gap"],
                "full_score": item["full_score"].get("score", 0.0),
                "oracle_score": item["oracle_score"].get("score", 0.0),
                "full_response": item["full_response"],
                "oracle_response": item["oracle_response"],
                "gold_memory_usability": item["gold_memory_usability"],
                "likely_gap_reason": _likely_gap_reason(item),
            }
        )
    return output


def _hardest_category_cases(joined: list[dict[str, Any]], top_k: int) -> list[dict[str, Any]]:
    rows = [item for item in joined if item["category"] in HARDEST_CATEGORIES]
    rows.sort(key=lambda item: float(item["full_score"].get("score", 0.0)))
    output = []
    for item in rows[:top_k]:
        output.append(
            {
                "uid": item["uid"],
                "category": item["category"],
                "subtype": item["subtype"],
                "dim": item["dim"],
                "query": item["query"],
                "full_response": item["full_response"],
                "oracle_response": item["oracle_response"],
                "required": item["required"],
                "forbidden": item["forbidden"],
                "gold_memory_usability": item["gold_memory_usability"],
                "score": item["full_score"].get("score", 0.0),
                "failure_notes": _failure_notes(item),
            }
        )
    return output


def _scorer_miss_candidates(joined: list[dict[str, Any]], top_k: int) -> list[dict[str, Any]]:
    candidates = []
    for item in joined:
        score = item["full_score"]
        response = item["full_response"]
        if (
            float(score.get("score", 0.0)) <= 0.25
            and response.strip()
            and int(score.get("forbidden_violations", 0)) == 0
            and int(score.get("required_hits", 0)) <= 1
            and float(score.get("exact_keyword_support", 0.0)) >= 0.12
        ):
            candidates.append(
                {
                    "uid": item["uid"],
                    "category": item["category"],
                    "subtype": item["subtype"],
                    "dim": item["dim"],
                    "query": item["query"],
                    "full_response": response,
                    "required": item["required"],
                    "required_hits": score.get("required_hits", 0),
                    "required_total": score.get("required_total", 0),
                    "exact_keyword_support": score.get("exact_keyword_support", 0.0),
                    "score": score.get("score", 0.0),
                    "why_candidate": "low score with partial keyword overlap and no forbidden violation",
                }
            )
    candidates.sort(key=lambda item: (item["score"], -item["exact_keyword_support"]))
    return candidates[:top_k]


def _likely_dim2_failure(item: dict[str, Any]) -> str:
    response = item["full_response"].casefold()
    score = item["full_score"]
    if int(score.get("forbidden_violations", 0)) > 0:
        return "over_accepts_false_premise"
    if not response.strip() or len(response.split()) < 12:
        return "under_specified_answer"
    statuses = {entry.get("usage_status") for entry in item["gold_memory_usability"]}
    if {"STALE", "NOISE"} & statuses and _mentions_nonusable_subject(item, response):
        return "uses_stale_or_noise"
    if item["category"] in {"constrained_memory", "goal_shift", "compositional_memory"} and not _mentions_constraint(item, response):
        return "ignores_constraint"
    if int(score.get("required_hits", 0)) == 0 and float(score.get("exact_keyword_support", 0.0)) >= 0.12:
        return "scorer_keyword_miss"
    return "unknown"


def _likely_gap_reason(item: dict[str, Any]) -> str:
    if item["gap"] <= 0:
        return "unknown"
    if item["category"] == "stale_memory":
        return "stale_memory_confusion"
    if item["category"] == "constrained_memory":
        return "constrained_memory_application_failure"
    if item["category"] == "topic_reentry":
        return "noise_distraction"
    if item["category"] == "compositional_memory":
        return "compositional_integration_failure"
    if item["category"] == "goal_shift":
        return "retrieval_or_memory_selection_failure"
    if int(item["full_score"].get("required_hits", 0)) == 0 and item["full_response"].strip():
        return "scorer_artifact"
    return "retrieval_or_memory_selection_failure"


def _failure_notes(item: dict[str, Any]) -> list[str]:
    notes = []
    score = item["full_score"]
    if int(score.get("required_hits", 0)) == 0:
        notes.append("no required behavior matched by rule scorer")
    if int(score.get("forbidden_violations", 0)) > 0:
        notes.append("forbidden behavior matched in response")
    if item["gap"] > 0.25:
        notes.append("oracle outperforms full haystack by a large margin")
    if item["category"] == "compositional_memory":
        notes.append("check whether response integrates all relevant memories and constraints")
    elif item["category"] == "goal_shift":
        notes.append("check whether response follows current goal rather than earlier goal")
    elif item["category"] == "constrained_memory":
        notes.append("check whether response applies the useful memory within constraints")
    return notes or ["inspect response manually"]


def _mentions_nonusable_subject(item: dict[str, Any], response: str) -> bool:
    for entry in item["gold_memory_usability"]:
        if entry.get("usage_status") in {"STALE", "NOISE"}:
            subject = str(entry.get("subject") or "").casefold()
            if subject and subject in response:
                return True
    return False


def _mentions_constraint(item: dict[str, Any], response: str) -> bool:
    terms = ["constraint", "limit", "limited", "avoid", "cannot", "must", "should not", "respect", "privacy", "external", "upload"]
    return any(term in response for term in terms)


def _build_summary(
    *,
    analysis: dict[str, Any],
    dim2_cases: list[dict[str, Any]],
    gap_cases: list[dict[str, Any]],
    scorer_misses: list[dict[str, Any]],
    failure_type_counts: Counter[str],
    gap_reason_counts: Counter[str],
) -> dict[str, Any]:
    top_gap_average = sum(float(item.get("gap", 0.0)) for item in gap_cases) / len(gap_cases) if gap_cases else 0.0
    dim2_scores = analysis.get("dim_scores_by_mode", {}).get("full_haystack", {})
    recommended = []
    if len(scorer_misses) >= 5:
        recommended.append("improve scorer or add human judge")
    if top_gap_average >= 0.2:
        recommended.append("analyze memory usability/retrieval failures")
    if dim2_scores.get("dim2", 1.0) < 0.15:
        recommended.append("add premise-resistance-specific evaluation rubric")
    if not recommended:
        recommended.append("review sampled failures before changing dataset or scorer")
    return {
        "overall_mode_scores": analysis.get("overall_scores_by_mode", {}),
        "dim_scores_by_mode": analysis.get("dim_scores_by_mode", {}),
        "category_scores_by_mode": analysis.get("category_scores_by_mode", {}),
        "dim2_full_haystack_average": dim2_scores.get("dim2"),
        "top_gap_average": top_gap_average,
        "failure_type_counts": dict(failure_type_counts),
        "gap_reason_counts": dict(gap_reason_counts),
        "hardest_categories": analysis.get("hardest_categories", []),
        "easiest_categories": analysis.get("easiest_categories", []),
        "scorer_miss_candidate_count": len(scorer_misses),
        "recommended_next_actions": recommended,
    }


def _human_review_markdown(
    dim2_cases: list[dict[str, Any]],
    gap_cases: list[dict[str, Any]],
    hardest_cases: list[dict[str, Any]],
) -> str:
    selected = []
    selected.extend(("Dim2 low score", item) for item in dim2_cases[:10])
    selected.extend(("Oracle-full gap", item) for item in gap_cases[:10])
    by_category: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in hardest_cases:
        by_category[item["category"]].append(item)
    for category in sorted(HARDEST_CATEGORIES):
        selected.extend((f"Hard category: {category}", item) for item in by_category.get(category, [])[:5])

    lines = ["# CADMR-Bench Diagnostic Human Review Sample", ""]
    for section, item in selected:
        lines.extend(
            [
                f"## {section}",
                f"### {item['uid']} / {item['category']} / {item['dim']}",
                "Query:",
                str(item.get("query") or item.get("dim2_query") or ""),
                "",
                "Full response:",
                str(item.get("full_response", "")),
                "",
                "Oracle response:",
                str(item.get("oracle_response", "")),
                "",
                "Gold required:",
                json.dumps(item.get("required", []), ensure_ascii=False, indent=2),
                "",
                "Gold forbidden:",
                json.dumps(item.get("forbidden", []), ensure_ascii=False, indent=2),
                "",
                "Gold memory usability:",
                json.dumps(item.get("gold_memory_usability", []), ensure_ascii=False, indent=2),
                "",
                "Diagnostic guess:",
                str(item.get("likely_failure_type") or item.get("likely_gap_reason") or item.get("failure_notes", "")),
                "",
                "Reviewer note:",
                "",
            ]
        )
    return "\n".join(lines)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Diagnose CADMR-Bench baseline results.")
    parser.add_argument("--data", required=True)
    parser.add_argument("--query-only", required=True)
    parser.add_argument("--full-haystack", required=True)
    parser.add_argument("--oracle", required=True)
    parser.add_argument("--analysis", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--top-k", type=int, default=20)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    summary = diagnose(
        data_path=args.data,
        query_only_path=args.query_only,
        full_haystack_path=args.full_haystack,
        oracle_path=args.oracle,
        analysis_path=args.analysis,
        output_dir=args.output_dir,
        top_k=args.top_k,
    )
    print("CADMR-Bench diagnostics completed.")
    print(f"Output dir: {args.output_dir}")
    print("Recommended next actions:")
    for action in summary["recommended_next_actions"]:
        print(f"- {action}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
