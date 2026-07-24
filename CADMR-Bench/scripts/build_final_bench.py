"""One-command builder for final CADMR-Bench datasets.

Pipeline:
1. Build deterministic raw candidates from skeletons.
2. Validate schema.
3. Naturalize surface text.
4. Run quality gate.
5. Keep only hard-pass cases and continue filling category quotas.
"""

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

import build_from_skeletons
import naturalize_surfaces
import quality_gate
import schema
import skeletons


CATEGORY_ORDER = build_from_skeletons.CATEGORY_ORDER


def build_final_cases(
    target_per_category: int = 10,
    difficulty: str = "medium",
    max_per_skeleton: int = 2,
    max_attempts_per_category: int = 50,
    seed: int = 42,
    strict: bool = False,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    accepted: list[dict[str, Any]] = []
    attempts_by_category: Counter[str] = Counter()
    accepted_by_category: Counter[str] = Counter()
    rejected_by_category: Counter[str] = Counter()
    rejected_reasons: Counter[str] = Counter()
    accepted_by_skeleton_id: Counter[str] = Counter()
    rejected_by_skeleton_id: Counter[str] = Counter()
    warning_summary: Counter[str] = Counter()
    candidate_index_by_category: Counter[str] = Counter()

    for category in CATEGORY_ORDER:
        category_skeletons = skeletons.get_skeletons(category)
        skeleton_cursor = 0
        while (
            accepted_by_category[category] < target_per_category
            and attempts_by_category[category] < max_attempts_per_category
        ):
            if not category_skeletons:
                rejected_reasons["missing_skeletons"] += 1
                break

            skeleton = category_skeletons[skeleton_cursor % len(category_skeletons)]
            skeleton_cursor += 1
            skeleton_id = skeleton["skeleton_id"]
            if accepted_by_skeleton_id[skeleton_id] >= max_per_skeleton:
                if _all_skeletons_at_limit(category_skeletons, accepted_by_skeleton_id, max_per_skeleton):
                    break
                continue

            attempts_by_category[category] += 1
            candidate_index_by_category[category] += 1
            raw_case = build_from_skeletons.build_case_from_skeleton(
                skeleton,
                candidate_index_by_category[category],
                difficulty=difficulty,
                seed=seed + attempts_by_category[category],
            )
            naturalized = naturalize_surfaces.naturalize_case(
                raw_case,
                max_rewrite_attempts=3,
                seed=seed + attempts_by_category[category],
            )
            accepted_case, reasons, warnings = _acceptance_result(naturalized)
            warning_summary.update(warnings)
            if accepted_case:
                accepted.append(naturalized)
                accepted_by_category[category] += 1
                accepted_by_skeleton_id[skeleton_id] += 1
                naturalized.setdefault("metadata", {})["final_builder"] = {
                    "accepted": True,
                    "attempt": attempts_by_category[category],
                    "category_quota_index": accepted_by_category[category],
                }
            else:
                rejected_by_category[category] += 1
                rejected_by_skeleton_id[skeleton_id] += 1
                rejected_reasons.update(reasons or ["unknown_rejection"])

    final_report = quality_gate.run_quality_gate(accepted)
    hard_fail_summary = Counter(
        reason
        for detail in final_report.get("case_details", [])
        for reason in detail.get("hard_fail_reasons", [])
    )
    final_category_counts = Counter(case["category"] for case in accepted)
    partial = any(final_category_counts.get(category, 0) < target_per_category for category in CATEGORY_ORDER)
    if quality_gate.has_hard_fail(final_report):
        partial = True
    report = {
        "target_per_category": target_per_category,
        "final_total": len(accepted),
        "final_category_counts": dict(final_category_counts),
        "attempts_by_category": dict(attempts_by_category),
        "accepted_by_category": dict(accepted_by_category),
        "rejected_by_category": dict(rejected_by_category),
        "rejected_reasons": dict(rejected_reasons),
        "accepted_by_skeleton_id": dict(accepted_by_skeleton_id),
        "rejected_by_skeleton_id": dict(rejected_by_skeleton_id),
        "hard_fail_summary": dict(hard_fail_summary),
        "warning_summary": dict(warning_summary),
        "partial": partial,
        "strict": strict,
        "max_per_skeleton": max_per_skeleton,
        "max_attempts_per_category": max_attempts_per_category,
        "quality_gate": final_report,
    }
    return accepted, report


def write_json(path: str | Path, data: Any) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _acceptance_result(case: dict[str, Any]) -> tuple[bool, list[str], list[str]]:
    schema_errors = schema.validate_case(case)
    reasons: list[str] = []
    warnings: list[str] = []
    if schema_errors:
        reasons.append("schema_invalid")
    per_case_reasons = _per_case_quality_reasons(case)
    reasons.extend(per_case_reasons)
    gate_meta = case.get("metadata", {}).get("quality_gate", {})
    if gate_meta.get("status") == "failed":
        reasons.extend(gate_meta.get("failed_rules", []))
    return not reasons, _dedupe(reasons), warnings


def _per_case_quality_reasons(case: dict[str, Any]) -> list[str]:
    report = quality_gate.run_quality_gate([case])
    details = report.get("case_details", [])
    if not details:
        return ["quality_gate_error"]
    dataset_level = {"category_imbalance", "duplicate_uid"}
    return [reason for reason in details[0].get("hard_fail_reasons", []) if reason not in dataset_level]


def _all_skeletons_at_limit(
    category_skeletons: list[dict[str, Any]],
    accepted_by_skeleton_id: Counter[str],
    max_per_skeleton: int,
) -> bool:
    return all(accepted_by_skeleton_id[item["skeleton_id"]] >= max_per_skeleton for item in category_skeletons)


def _dedupe(values: list[str]) -> list[str]:
    output = []
    seen = set()
    for value in values:
        if value not in seen:
            output.append(value)
            seen.add(value)
    return output


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build final CADMR-Bench dataset from skeletons.")
    parser.add_argument("--output", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--target-per-category", type=int, default=10)
    parser.add_argument("--difficulty", default="medium")
    parser.add_argument("--max-per-skeleton", type=int, default=2)
    parser.add_argument("--max-attempts-per-category", type=int, default=50)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--strict", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    cases, report = build_final_cases(
        target_per_category=args.target_per_category,
        difficulty=args.difficulty,
        max_per_skeleton=args.max_per_skeleton,
        max_attempts_per_category=args.max_attempts_per_category,
        seed=args.seed,
        strict=args.strict,
    )
    write_json(args.output, cases)
    write_json(args.report, report)
    print("CADMR-Bench final build completed.")
    print(f"Output: {args.output}")
    print(f"Report: {args.report}")
    print(f"Final total: {report['final_total']}")
    print(f"Partial: {report['partial']}")
    return 1 if args.strict and report["partial"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
