"""Build CADMR-Bench with programmatic labels plus LLM-filled dialogue surfaces.

Pipeline:
1. Programmatically build label-locked medium cases.
2. Expand them into long deterministic dialogue drafts.
3. Ask an LLM to rewrite only ``haystack_session``.
4. Run schema, quality, and naturalness gates.

The LLM never receives or changes gold labels, memory IDs, constraint IDs, or
memory usability statuses.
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

import build_final_bench
import llm_surface_fill
import natural_dialogue_writer
import naturalness_gate
import quality_gate
import schema


def build_llm_surface_cases(
    *,
    target_per_category: int = 10,
    max_per_skeleton: int = 2,
    max_attempts_per_category: int = 50,
    min_messages: int = 24,
    max_messages: int = 40,
    seed: int = 42,
    strict: bool = False,
    backend: str = "mock",
    model_name: str = "mock",
    base_url: str = "",
    api_key_env: str = "",
    temperature: float = 0.4,
    max_tokens: int = 2800,
    timeout: float = 90.0,
    sleep_seconds: float = 0.0,
    max_rewrite_attempts: int = 3,
    strict_assistant: bool = True,
    min_assistant_words: int = 8,
    max_global_assistant_repeats: int = 3,
    max_repeated_user_turns: int = 4,
    progress: bool = False,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    base_cases, base_report = build_final_bench.build_final_cases(
        target_per_category=target_per_category,
        difficulty="medium",
        max_per_skeleton=max_per_skeleton,
        max_attempts_per_category=max_attempts_per_category,
        seed=seed,
        strict=strict,
    )
    long_draft_cases = [
        natural_dialogue_writer.write_natural_dialogue(
            case,
            min_messages=min_messages,
            max_messages=max_messages,
            seed=seed + index,
        )
        for index, case in enumerate(base_cases)
    ]
    filled_cases, fill_report = llm_surface_fill.fill_cases_with_llm_surfaces(
        long_draft_cases,
        backend=backend,
        model_name=model_name,
        base_url=base_url,
        api_key_env=api_key_env,
        max_rewrite_attempts=max_rewrite_attempts,
        min_messages=min_messages,
        max_messages=max_messages,
        strict_assistant=strict_assistant,
        min_assistant_words=min_assistant_words,
        max_global_assistant_repeats=max_global_assistant_repeats,
        max_repeated_user_turns=max_repeated_user_turns,
        temperature=temperature,
        max_tokens=max_tokens,
        timeout=timeout,
        sleep_seconds=sleep_seconds,
        seed=seed,
        progress=progress,
    )
    schema_result = schema.validate_cases(filled_cases)
    quality_report = quality_gate.run_quality_gate(filled_cases)
    natural_report = naturalness_gate.run_naturalness_gate(
        filled_cases,
        min_messages=min_messages,
        max_messages=max_messages,
        strict_assistant=strict_assistant,
        min_assistant_words=min_assistant_words,
        max_global_assistant_repeats=max_global_assistant_repeats,
        max_repeated_user_turns=max_repeated_user_turns,
    )
    partial = (
        len(filled_cases) != target_per_category * len(build_final_bench.CATEGORY_ORDER)
        or not schema_result.get("valid")
        or quality_gate.has_hard_fail(quality_report)
        or naturalness_gate.has_hard_fail(natural_report)
        or fill_report.get("failed_cases", 0) > 0
    )
    report = {
        "version": "cadmr_bench_v3_llm_surface",
        "generation_mode": "programmatic_labels_llm_surface_fill",
        "target_per_category": target_per_category,
        "max_per_skeleton": max_per_skeleton,
        "max_attempts_per_category": max_attempts_per_category,
        "final_total": len(filled_cases),
        "final_category_counts": dict(Counter(case.get("category", "") for case in filled_cases)),
        "backend": backend,
        "model_name": model_name,
        "seed": seed,
        "strict": strict,
        "partial": partial,
        "strict_assistant": strict_assistant,
        "min_assistant_words": min_assistant_words,
        "max_global_assistant_repeats": max_global_assistant_repeats,
        "max_repeated_user_turns": max_repeated_user_turns,
        "base_builder_report": {
            "final_total": base_report.get("final_total"),
            "partial": base_report.get("partial"),
            "final_category_counts": base_report.get("final_category_counts"),
            "max_per_skeleton": base_report.get("max_per_skeleton"),
            "max_attempts_per_category": base_report.get("max_attempts_per_category"),
        },
        "surface_fill": fill_report,
        "schema": schema_result,
        "quality_gate": quality_report,
        "naturalness_gate": natural_report,
    }
    return filled_cases, report


def write_json(path: str | Path, data: Any) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build CADMR-Bench with label-locked LLM surface filling.")
    parser.add_argument("--output", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--target-per-category", type=int, default=10)
    parser.add_argument("--max-per-skeleton", type=int, default=2)
    parser.add_argument("--max-attempts-per-category", type=int, default=50)
    parser.add_argument("--min-messages", type=int, default=24)
    parser.add_argument("--max-messages", type=int, default=40)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--backend", choices=["mock", "openai_compatible"], default="mock")
    parser.add_argument("--model-name", default="openai/gpt-5.4-mini")
    parser.add_argument("--base-url", default="")
    parser.add_argument("--api-key-env", default="")
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--temperature", type=float, default=0.4)
    parser.add_argument("--max-tokens", type=int, default=2800)
    parser.add_argument("--timeout", type=float, default=90.0)
    parser.add_argument("--sleep-seconds", type=float, default=0.0)
    parser.add_argument("--max-rewrite-attempts", type=int, default=3)
    parser.add_argument("--no-strict-assistant", action="store_true")
    parser.add_argument("--min-assistant-words", type=int, default=8)
    parser.add_argument("--max-global-assistant-repeats", type=int, default=3)
    parser.add_argument("--max-repeated-user-turns", type=int, default=4)
    parser.add_argument("--progress", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    llm_surface_fill.load_env_file(args.env_file)
    if args.backend == "openai_compatible":
        import os

        if not args.model_name:
            args.model_name = os.environ.get("OPENROUTER_MODEL") or os.environ.get("OPENAI_MODEL") or args.model_name
        if not args.base_url:
            args.base_url = os.environ.get("OPENROUTER_BASE_URL") or os.environ.get("OPENAI_BASE_URL") or args.base_url
        if not args.api_key_env:
            args.api_key_env = "OPENROUTER_API_KEY" if os.environ.get("OPENROUTER_API_KEY") else "OPENAI_API_KEY"
    cases, report = build_llm_surface_cases(
        target_per_category=args.target_per_category,
        max_per_skeleton=args.max_per_skeleton,
        max_attempts_per_category=args.max_attempts_per_category,
        min_messages=args.min_messages,
        max_messages=args.max_messages,
        seed=args.seed,
        strict=args.strict,
        backend=args.backend,
        model_name=args.model_name,
        base_url=args.base_url,
        api_key_env=args.api_key_env,
        temperature=args.temperature,
        max_tokens=args.max_tokens,
        timeout=args.timeout,
        sleep_seconds=args.sleep_seconds,
        max_rewrite_attempts=args.max_rewrite_attempts,
        strict_assistant=not args.no_strict_assistant,
        min_assistant_words=args.min_assistant_words,
        max_global_assistant_repeats=args.max_global_assistant_repeats,
        max_repeated_user_turns=args.max_repeated_user_turns,
        progress=args.progress,
    )
    write_json(args.output, cases)
    write_json(args.report, report)
    print("CADMR-Bench v3 LLM-surface build completed.")
    print(f"Output: {args.output}")
    print(f"Report: {args.report}")
    print(f"Final total: {report['final_total']}")
    print(f"Surface fill failed cases: {report['surface_fill']['failed_cases']}")
    print(f"Partial: {report['partial']}")
    return 1 if args.strict and report["partial"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
