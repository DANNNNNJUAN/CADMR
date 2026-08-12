"""Run the general CADMR-Bench open-ended response evaluation protocol.

This evaluator is intentionally model-agnostic. It does not require CADMR
internal memory judgments. The protocol is:

1. rule-based behavioral answer scoring as a deterministic first screen
2. LLM-judge calibration for low-score or sampled open-ended responses

Structured CADMR memory-decision accuracy remains available separately through
``score_memory_decisions.py`` for CADMR-specific diagnostics, but it is not part
of this general baseline protocol.
"""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sys
from typing import Any


EVAL_DIR = Path(__file__).resolve().parent
if str(EVAL_DIR) not in sys.path:
    sys.path.insert(0, str(EVAL_DIR))

from build_judge_sample_from_outputs import JUDGE_RUBRIC, _gold_memory_summary
from judge_outputs import judge_outputs, load_env_file
from protocol import assert_formal_experiment_ready
from score_outputs_v2 import read_jsonl, save_json, score_outputs_v2

SCRIPTS_DIR = EVAL_DIR.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
from schema import effective_gold_behavior


PROTOCOL_NAME = "rule_behavior_first_screen_plus_llm_judge_calibration"


def load_json(path: str | Path) -> Any:
    with Path(path).open("r", encoding="utf-8") as file:
        return json.load(file)


def write_jsonl(path: str | Path, rows: list[dict[str, Any]]) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as file:
        for row in rows:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")


def run_hybrid_behavior_eval(
    *,
    data_path: str | Path,
    outputs_path: str | Path,
    score_output_path: str | Path,
    judge_sample_output_path: str | Path,
    summary_output_path: str | Path,
    mode_name: str | None = None,
    judge_backend: str = "none",
    judge_summary_output_path: str | Path | None = None,
    rule_low_threshold: float = 0.6,
    max_judge_cases: int = 80,
    judge_model_name: str = "mock",
    judge_base_url: str = "",
    judge_api_key_env: str = "OPENROUTER_API_KEY",
    judge_temperature: float = 0.0,
    judge_max_tokens: int = 500,
    judge_timeout: float = 120.0,
    judge_sleep_seconds: float = 0.0,
    judge_resume: bool = False,
    progress: bool = False,
) -> dict[str, Any]:
    dataset = load_json(data_path)
    if not isinstance(dataset, list):
        raise ValueError("--data must be a JSON list")
    outputs = read_jsonl(outputs_path)
    score_data = score_outputs_v2(dataset, outputs, mode_name=mode_name)
    save_json(score_output_path, score_data)

    judge_sample = build_first_screen_judge_sample(
        dataset=dataset,
        outputs=outputs,
        score_records=score_data.get("records", []),
        max_cases=max_judge_cases,
        low_threshold=rule_low_threshold,
    )
    write_jsonl(judge_sample_output_path, judge_sample)

    judge_summary = None
    if judge_backend != "none":
        if judge_summary_output_path is None:
            judge_summary_output_path = Path(summary_output_path).with_name(
                f"{Path(summary_output_path).stem}_judge_summary.json"
            )
        judge_summary = judge_outputs(
            input_sample_path=judge_sample_output_path,
            output_path=judge_summary_output_path,
            backend=judge_backend,
            model_name=judge_model_name,
            base_url=judge_base_url,
            api_key_env=judge_api_key_env,
            temperature=judge_temperature,
            max_tokens=judge_max_tokens,
            timeout=judge_timeout,
            sleep_seconds=judge_sleep_seconds,
            resume=judge_resume,
            progress=progress,
        )

    summary = build_hybrid_summary(
        score_data=score_data,
        judge_sample=judge_sample,
        judge_summary=judge_summary,
        data_path=data_path,
        outputs_path=outputs_path,
        score_output_path=score_output_path,
        judge_sample_output_path=judge_sample_output_path,
        judge_summary_output_path=judge_summary_output_path,
        rule_low_threshold=rule_low_threshold,
    )
    save_json(summary_output_path, summary)
    return summary


def build_first_screen_judge_sample(
    *,
    dataset: list[dict[str, Any]],
    outputs: list[dict[str, Any]],
    score_records: list[dict[str, Any]],
    max_cases: int,
    low_threshold: float,
) -> list[dict[str, Any]]:
    case_by_uid = {case["uid"]: case for case in dataset}
    output_by_key = {(str(row.get("uid")), str(row.get("dim"))): row for row in outputs}
    selected_records = _select_judge_records(score_records, max_cases=max_cases, low_threshold=low_threshold)
    rows = []
    for record in selected_records:
        uid = str(record.get("uid"))
        dim = str(record.get("dim"))
        case = case_by_uid.get(uid)
        output = output_by_key.get((uid, dim), {})
        if not case:
            continue
        required, forbidden = effective_gold_behavior(case.get("gold_behavior", {}), dim)
        rows.append(
            {
                "uid": uid,
                "category": case.get("category"),
                "subtype": case.get("subtype"),
                "mode": record.get("mode"),
                "dim": dim,
                "query": case.get("probing_queries", {}).get(f"{dim}_query", output.get("prompt", "")),
                "model_response": output.get("response", record.get("response", "")),
                "oracle_response": "",
                "gold_required": required,
                "gold_forbidden": forbidden,
                "gold_memory_usability_summary": _gold_memory_summary(case),
                "judge_rubric": JUDGE_RUBRIC,
                "v2_score": record.get("score_v2", record.get("score")),
                "first_screen_reason": _first_screen_reason(record, low_threshold),
            }
        )
    return rows


def _select_judge_records(
    score_records: list[dict[str, Any]],
    *,
    max_cases: int,
    low_threshold: float,
) -> list[dict[str, Any]]:
    low_records = [
        record
        for record in score_records
        if float(record.get("score_v2", record.get("score", 0.0))) <= low_threshold
    ]
    low_records = sorted(low_records, key=lambda record: float(record.get("score_v2", record.get("score", 0.0))))
    if len(low_records) >= max_cases:
        return low_records[:max_cases]

    selected = list(low_records)
    seen = {(record.get("uid"), record.get("dim")) for record in selected}
    by_category: dict[str, list[dict[str, Any]]] = {}
    for record in sorted(score_records, key=lambda item: float(item.get("score_v2", item.get("score", 0.0)))):
        by_category.setdefault(str(record.get("category", "")), []).append(record)
    while len(selected) < max_cases:
        added = False
        for records in by_category.values():
            if not records:
                continue
            record = records.pop(0)
            key = (record.get("uid"), record.get("dim"))
            if key in seen:
                continue
            selected.append(record)
            seen.add(key)
            added = True
            if len(selected) >= max_cases:
                break
        if not added:
            break
    return selected


def _first_screen_reason(record: dict[str, Any], low_threshold: float) -> str:
    score = float(record.get("score_v2", record.get("score", 0.0)))
    if score <= low_threshold:
        return "low_rule_score"
    return "category_balancing_sample"


def build_hybrid_summary(
    *,
    score_data: dict[str, Any],
    judge_sample: list[dict[str, Any]],
    judge_summary: dict[str, Any] | None,
    data_path: str | Path,
    outputs_path: str | Path,
    score_output_path: str | Path,
    judge_sample_output_path: str | Path,
    judge_summary_output_path: str | Path | None,
    rule_low_threshold: float,
) -> dict[str, Any]:
    sample_reasons = Counter(row.get("first_screen_reason", "unknown") for row in judge_sample)
    return {
        "evaluation_protocol": PROTOCOL_NAME,
        "data_path": str(data_path),
        "outputs_path": str(outputs_path),
        "score_output_path": str(score_output_path),
        "judge_sample_output_path": str(judge_sample_output_path),
        "judge_summary_output_path": str(judge_summary_output_path) if judge_summary_output_path else None,
        "rule_low_threshold": rule_low_threshold,
        "rule_score_summary": score_data.get("summary", {}),
        "judge_sample_size": len(judge_sample),
        "judge_sample_reasons": dict(sorted(sample_reasons.items())),
        "judge_summary": judge_summary,
        "notes": [
            "General benchmark evaluation uses rule-based behavioral scoring as the first screen.",
            "LLM judge calibration evaluates sampled open-ended responses.",
            "Structured CADMR memory-decision accuracy is CADMR-specific diagnostics and is not required for general baselines.",
        ],
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run generic CADMR-Bench behavioral + LLM-judge evaluation.")
    parser.add_argument("--data", required=True)
    parser.add_argument("--outputs", required=True)
    parser.add_argument("--score-output", required=True)
    parser.add_argument("--judge-sample-output", required=True)
    parser.add_argument("--summary-output", required=True)
    parser.add_argument("--mode-name")
    parser.add_argument("--rule-low-threshold", type=float, default=0.6)
    parser.add_argument("--max-judge-cases", type=int, default=80)
    parser.add_argument("--judge-backend", choices=["none", "mock", "openai_compatible"], default="none")
    parser.add_argument("--judge-summary-output")
    parser.add_argument("--judge-model-name", default="mock")
    parser.add_argument("--judge-base-url", default="")
    parser.add_argument("--judge-api-key-env", default="OPENROUTER_API_KEY")
    parser.add_argument("--judge-temperature", type=float, default=0.0)
    parser.add_argument("--judge-max-tokens", type=int, default=500)
    parser.add_argument("--judge-timeout", type=float, default=120.0)
    parser.add_argument("--judge-sleep-seconds", type=float, default=0.0)
    parser.add_argument("--judge-resume", action="store_true")
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--protocol", default="CADMR-Bench/config/eval_protocol_v0_1.yaml")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    load_env_file(args.env_file)
    if args.judge_backend == "openai_compatible":
        assert_formal_experiment_ready(args.protocol)
    summary = run_hybrid_behavior_eval(
        data_path=args.data,
        outputs_path=args.outputs,
        score_output_path=args.score_output,
        judge_sample_output_path=args.judge_sample_output,
        summary_output_path=args.summary_output,
        mode_name=args.mode_name,
        judge_backend=args.judge_backend,
        judge_summary_output_path=args.judge_summary_output,
        rule_low_threshold=args.rule_low_threshold,
        max_judge_cases=args.max_judge_cases,
        judge_model_name=args.judge_model_name,
        judge_base_url=args.judge_base_url,
        judge_api_key_env=args.judge_api_key_env,
        judge_temperature=args.judge_temperature,
        judge_max_tokens=args.judge_max_tokens,
        judge_timeout=args.judge_timeout,
        judge_sleep_seconds=args.judge_sleep_seconds,
        judge_resume=args.judge_resume,
        progress=args.progress,
    )
    rule_summary = summary.get("rule_score_summary", {})
    print("CADMR-Bench hybrid behavioral evaluation completed.")
    print(f"Protocol: {PROTOCOL_NAME}")
    print(f"Rule score: {float(rule_summary.get('overall_score_v2', rule_summary.get('score', 0.0))):.4f}")
    print(f"Judge sample rows: {summary['judge_sample_size']}")
    print(f"Summary: {args.summary_output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
