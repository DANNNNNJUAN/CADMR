"""Create a Markdown report from CADMR-Bench diagnostic artifacts."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
from typing import Any


HARDEST_CATEGORIES = ["compositional_memory", "goal_shift", "constrained_memory"]


def load_json(path: str | Path) -> Any:
    with Path(path).open("r", encoding="utf-8") as file:
        return json.load(file)


def read_jsonl(path: str | Path) -> list[dict[str, Any]]:
    rows = []
    input_path = Path(path)
    if not input_path.exists():
        return rows
    with input_path.open("r", encoding="utf-8") as file:
        for line in file:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def write_text(path: str | Path, text: str) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(text, encoding="utf-8")


def summarize_diagnostics(diagnostics_dir: str | Path, output_path: str | Path) -> str:
    diagnostics_path = Path(diagnostics_dir)
    summary = load_json(diagnostics_path / "diagnostics_summary.json")
    dim2_cases = read_jsonl(diagnostics_path / "dim2_low_score_cases.jsonl")
    gap_cases = read_jsonl(diagnostics_path / "full_vs_oracle_gap_cases.jsonl")
    hardest_cases = read_jsonl(diagnostics_path / "hardest_category_cases.jsonl")
    scorer_misses = read_jsonl(diagnostics_path / "scorer_miss_candidates.jsonl")
    human_review_path = diagnostics_path / "human_review_sample.md"
    human_review_text = human_review_path.read_text(encoding="utf-8") if human_review_path.exists() else ""

    report = build_report(
        summary=summary,
        dim2_cases=dim2_cases,
        gap_cases=gap_cases,
        hardest_cases=hardest_cases,
        scorer_misses=scorer_misses,
        human_review_text=human_review_text,
    )
    write_text(output_path, report)
    return report


def build_report(
    *,
    summary: dict[str, Any],
    dim2_cases: list[dict[str, Any]],
    gap_cases: list[dict[str, Any]],
    hardest_cases: list[dict[str, Any]],
    scorer_misses: list[dict[str, Any]],
    human_review_text: str,
) -> str:
    overall = summary.get("overall_mode_scores", {})
    full = float(overall.get("full_haystack", 0.0))
    query = float(overall.get("query_only", 0.0))
    oracle = float(overall.get("gold_memory_oracle", 0.0))
    full_query_delta = full - query
    oracle_full_delta = oracle - full
    scorer_miss_count = len(scorer_misses) if scorer_misses else int(summary.get("scorer_miss_candidate_count", 0) or 0)

    lines = [
        "# CADMR-Bench Diagnostics Report",
        "",
        "## Executive Summary",
        _executive_summary(full_query_delta, oracle_full_delta, scorer_miss_count),
        "",
        f"- Benchmark signal valid: {'yes' if full_query_delta > 0 else 'unclear'}; full haystack improves over query-only by {_fmt(full_query_delta)}.",
        f"- Memory-usability gap remains: {'yes' if oracle_full_delta > 0 else 'no'}; oracle improves over full haystack by {_fmt(oracle_full_delta)}.",
        f"- Scorer may underestimate performance: {'yes' if scorer_miss_count > 0 else 'not indicated'}; scorer miss candidates = {scorer_miss_count}.",
        "",
        "## Score Pattern",
        "",
        "| Mode | Score |",
        "| --- | ---: |",
        f"| query_only | {_fmt(query)} |",
        f"| full_haystack | {_fmt(full)} |",
        f"| gold_memory_oracle | {_fmt(oracle)} |",
        "",
        f"- full_haystack - query_only: {_fmt(full_query_delta)}",
        f"- gold_memory_oracle - full_haystack: {_fmt(oracle_full_delta)}",
        "",
        "## Dim2 Premise Resistance Diagnosis",
        "",
        f"- dim2 low-score case count: {len(dim2_cases)}",
        f"- dim2 full_haystack average: {_fmt(summary.get('dim2_full_haystack_average'))}",
        "- failure type counts:",
        *_counter_lines(summary.get("failure_type_counts", {})),
        "- top categories in dim2 low-score cases:",
        *_counter_lines(Counter(str(item.get("category", "")) for item in dim2_cases)),
        "",
        *(_case_lines("Representative dim2 cases", dim2_cases, limit=5, query_key="dim2_query", guess_key="likely_failure_type")),
        "",
        "## Full vs Oracle Gap Diagnosis",
        "",
        f"- largest inspected gap average: {_fmt(summary.get('top_gap_average'))}",
        "- gap reason counts:",
        *_counter_lines(summary.get("gap_reason_counts", {})),
        f"- Interpretation: {'the positive oracle-full gap suggests memory usability selection failures remain in the full haystack setting.' if oracle_full_delta > 0 else 'the inspected outputs do not show a positive oracle-full gap.'}",
        "",
        *(_case_lines("Largest full-vs-oracle gaps", gap_cases, limit=5, query_key="query", guess_key="likely_gap_reason", include_gap=True)),
        "",
        "## Hardest Categories",
        "",
        *(_hardest_category_lines(hardest_cases)),
        "",
        "## Scorer Reliability",
        "",
        f"- scorer_miss_candidates: {scorer_miss_count}",
        f"- Keyword proxy too strict: {'likely' if scorer_miss_count > 0 else 'not strongly indicated'}",
        "- Recommendation: keep the current proxy as a rough score, but add a human or LLM judge before using final paper numbers.",
        f"- Human review sample included in diagnostics source: {'yes' if human_review_text.strip() else 'no'}",
        "",
        "## Recommended Next Steps",
        "",
        *_recommendation_lines(scorer_miss_count, oracle_full_delta, len(dim2_cases)),
        "",
    ]
    return "\n".join(lines)


def _executive_summary(full_query_delta: float, oracle_full_delta: float, scorer_miss_count: int) -> str:
    parts = []
    if full_query_delta > 0:
        parts.append("The benchmark shows useful signal because full haystack access beats query-only.")
    else:
        parts.append("The benchmark signal is not yet clear because full haystack does not beat query-only.")
    if oracle_full_delta > 0:
        parts.append("The oracle gap indicates remaining memory-usability or selection errors.")
    if scorer_miss_count > 0:
        parts.append("The keyword proxy is probably underestimating some valid concise answers.")
    return " ".join(parts)


def _case_lines(
    title: str,
    rows: list[dict[str, Any]],
    *,
    limit: int,
    query_key: str,
    guess_key: str,
    include_gap: bool = False,
) -> list[str]:
    lines = [f"### {title}", ""]
    for row in rows[:limit]:
        full = _truncate(str(row.get("full_response", "")), 280)
        oracle = _truncate(str(row.get("oracle_response", "")), 280)
        lines.extend(
            [
                f"- `{row.get('uid')}` / `{row.get('category')}`",
                f"  - Query: {row.get(query_key, '')}",
                f"  - Full response: {full}",
                f"  - Oracle response: {oracle}",
                f"  - Diagnostic guess: {row.get(guess_key, 'unknown')}",
            ]
        )
        if include_gap:
            lines.append(f"  - Gap: {_fmt(row.get('gap'))}")
    return lines


def _hardest_category_lines(rows: list[dict[str, Any]]) -> list[str]:
    by_category: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        by_category[str(row.get("category", ""))].append(row)
    lines: list[str] = []
    for category in HARDEST_CATEGORIES:
        cases = by_category.get(category, [])
        notes = Counter()
        for case in cases:
            for note in case.get("failure_notes", []):
                notes[str(note)] += 1
        likely_issue = notes.most_common(1)[0][0] if notes else "inspect low-scoring examples manually"
        lines.extend(
            [
                f"### {category}",
                f"- likely issue: {likely_issue}",
                f"- representative examples: {min(3, len(cases))}",
            ]
        )
        for case in cases[:3]:
            lines.extend(
                [
                    f"  - `{case.get('uid')}` / `{case.get('dim')}` score {_fmt(case.get('score'))}",
                    f"    - Query: {case.get('query', '')}",
                    f"    - Full response: {_truncate(str(case.get('full_response', '')), 220)}",
                ]
            )
    return lines


def _recommendation_lines(scorer_miss_count: int, oracle_full_delta: float, dim2_count: int) -> list[str]:
    recommendations = []
    if scorer_miss_count > 0:
        recommendations.append("- Add scorer v2 or human judge because scorer miss candidates are present.")
    if oracle_full_delta > 0:
        recommendations.append("- Run memory-usability error analysis because oracle is better than full haystack.")
    if dim2_count > 0:
        recommendations.append("- Add a premise-resistance-specific rubric because dim2 failures are frequent.")
    return recommendations or ["- Review sampled failures before changing scorer or benchmark data."]


def _counter_lines(counter: dict[str, Any] | Counter[str]) -> list[str]:
    if not counter:
        return ["  - none"]
    items = counter.items() if isinstance(counter, dict) else counter.items()
    return [f"  - {key}: {value}" for key, value in sorted(items, key=lambda item: str(item[0]))]


def _fmt(value: Any) -> str:
    try:
        return f"{float(value):.4f}"
    except (TypeError, ValueError):
        return "n/a"


def _truncate(text: str, limit: int) -> str:
    clean = " ".join(text.split())
    if len(clean) <= limit:
        return clean
    return clean[: limit - 3].rstrip() + "..."


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Summarize CADMR-Bench diagnostic artifacts into Markdown.")
    parser.add_argument("--diagnostics-dir", required=True)
    parser.add_argument("--output", required=True)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    summarize_diagnostics(args.diagnostics_dir, args.output)
    print("CADMR-Bench diagnostics report written.")
    print(f"Output: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
