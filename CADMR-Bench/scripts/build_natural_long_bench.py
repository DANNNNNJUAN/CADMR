"""Build CADMR-Bench v2 natural-long dataset."""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sys
from typing import Any


SCRIPTS_ROOT = Path(__file__).resolve().parent
if str(SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_ROOT))

import build_final_bench
import natural_dialogue_writer
import naturalness_gate
import quality_gate
import schema


def build_natural_long_cases(
    *,
    target_per_category: int = 10,
    min_messages: int = 24,
    max_messages: int = 40,
    seed: int = 42,
    strict: bool = False,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    base_cases, base_report = build_final_bench.build_final_cases(
        target_per_category=target_per_category,
        difficulty="medium",
        max_per_skeleton=2,
        max_attempts_per_category=50,
        seed=seed,
        strict=strict,
    )
    cases = [
        natural_dialogue_writer.write_natural_dialogue(
            case,
            min_messages=min_messages,
            max_messages=max_messages,
            seed=seed + index,
        )
        for index, case in enumerate(base_cases)
    ]
    schema_result = schema.validate_cases(cases)
    quality_report = quality_gate.run_quality_gate(cases)
    natural_report = naturalness_gate.run_naturalness_gate(
        cases,
        min_messages=min_messages,
        max_messages=max_messages,
    )
    report = {
        "version": "cadmr_bench_v2_natural_long",
        "target_per_category": target_per_category,
        "final_total": len(cases),
        "final_category_counts": dict(Counter(case.get("category", "") for case in cases)),
        "message_count_summary": natural_report.get("message_count_summary", {}),
        "session_count_summary": natural_report.get("session_count_summary", {}),
        "seed": seed,
        "strict": strict,
        "partial": (
            len(cases) != target_per_category * len(build_final_bench.CATEGORY_ORDER)
            or not schema_result.get("valid")
            or quality_gate.has_hard_fail(quality_report)
            or naturalness_gate.has_hard_fail(natural_report)
        ),
        "base_builder_report": {
            "final_total": base_report.get("final_total"),
            "partial": base_report.get("partial"),
            "final_category_counts": base_report.get("final_category_counts"),
        },
        "schema": schema_result,
        "quality_gate": quality_report,
        "naturalness_gate": natural_report,
    }
    return cases, report


def write_json(path: str | Path, data: Any) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build CADMR-Bench v2 natural-long dataset.")
    parser.add_argument("--output", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--target-per-category", type=int, default=10)
    parser.add_argument("--min-messages", type=int, default=24)
    parser.add_argument("--max-messages", type=int, default=40)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--strict", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    cases, report = build_natural_long_cases(
        target_per_category=args.target_per_category,
        min_messages=args.min_messages,
        max_messages=args.max_messages,
        seed=args.seed,
        strict=args.strict,
    )
    write_json(args.output, cases)
    write_json(args.report, report)
    print("CADMR-Bench v2 natural-long build completed.")
    print(f"Output: {args.output}")
    print(f"Report: {args.report}")
    print(f"Final total: {report['final_total']}")
    print(f"Message count summary: {report['message_count_summary']}")
    print(f"Partial: {report['partial']}")
    return 1 if args.strict and report["partial"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
