"""Run and summarize the four factorized-usability theory ablations.

Example:
python CADMR-Bench/eval/run_usability_theory_ablation.py \
  --data CADMR-Bench/data/cadmr_bench_v0_medium.json \
  --output-dir CADMR-Bench/eval/results/usability_theory \
  --report CADMR-Bench/eval/results/usability_theory/summary.json \
  --model-name openai/gpt-5.4-mini --llm-components all --progress
"""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sys
from typing import Any

from pydantic import ValidationError


EVAL_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = EVAL_ROOT.parents[1]
for path in [EVAL_ROOT, PROJECT_ROOT]:
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import run_cadrm_ablation_eval as ablation_runner  # noqa: E402
import run_cadrm_eval as cadrm_runner  # noqa: E402
import judge_outputs_case_level as case_judge  # noqa: E402
from cadmr.config import get_env, get_int_env, load_dotenv  # noqa: E402
from cadmr.schemas import MemoryUsabilityAttributes  # noqa: E402
from cadmr.usability_state import (  # noqa: E402
    derive_usage_status,
    normalize_usability_attributes,
    validate_usability_attributes,
)


MODES = ["direct_5", "attr_raw", "attr_norm", "attr_norm_verify"]
STATUSES = ["USABLE", "CONSTRAINED", "SUSPENDED", "STALE", "NOISE"]
ATTRIBUTE_FIELDS = [
    "evidence_support",
    "validity",
    "relevance",
    "permission",
    "actionability",
    "temporal_status",
]


def run_suite(
    data_path: str | Path,
    output_dir: str | Path,
    report_path: str | Path,
    *,
    modes: list[str] | None = None,
    model_name: str = "cadrm-rule",
    retrieval: str = "broad",
    subject_mode: str = "case",
    replay_mode: str = "raw_log",
    llm_components: str = "all",
    openrouter_base_url: str | None = None,
    api_key_env: str = "OPENROUTER_API_KEY",
    timeout: int | None = None,
    limit: int | None = None,
    resume: bool = False,
    progress: bool = False,
    judge_backend: str = "none",
    judge_model_name: str | None = None,
    judge_base_url: str | None = None,
    judge_api_key_env: str | None = None,
    judge_protocol: str = "hybrid_strict",
    judge_max_tokens: int = 700,
    judge_sleep_seconds: float = 0.0,
    judge_max_cases: int | None = None,
    judge_ignore_structured_evidence: bool = True,
) -> dict[str, Any]:
    requested_modes = modes or MODES
    invalid = [mode for mode in requested_modes if mode not in MODES]
    if invalid:
        raise ValueError(f"unsupported usability theory modes: {invalid}")
    if any(mode in requested_modes for mode in {"attr_norm", "attr_norm_verify"}) and "attr_raw" not in requested_modes:
        raise ValueError("Attr-Norm modes require attr_raw in --modes to build the shared cache.")
    selected_modes = [mode for mode in MODES if mode in requested_modes]

    cases = cadrm_runner.load_json(data_path)
    output_root = Path(output_dir)
    output_root.mkdir(parents=True, exist_ok=True)
    outputs: dict[str, str] = {}
    summaries: dict[str, dict[str, Any]] = {}
    shared_judgment_cache: dict[tuple[str, str], dict[str, dict[str, Any]]] = {}
    shared_initial_answer_cache: dict[tuple[str, str], str] = {}
    for mode in selected_modes:
        output_path = output_root / f"outputs_{mode}.jsonl"
        ablation_runner.run_ablation_eval(
            data_path,
            output_path,
            ablation=mode,
            mode_name=mode,
            model_name=model_name,
            retrieval=retrieval,
            subject_mode=subject_mode,
            replay_mode=replay_mode,
            llm_components=llm_components,
            openrouter_base_url=openrouter_base_url,
            api_key_env=api_key_env,
            timeout=timeout,
            limit=limit,
            resume=resume,
            progress=progress,
            judgment_cache=(
                shared_judgment_cache
                if mode in {"attr_norm", "attr_norm_verify"}
                else None
            ),
            initial_answer_cache=(
                shared_initial_answer_cache if mode == "attr_norm_verify" else None
            ),
        )
        rows = cadrm_runner.read_jsonl(output_path)
        if mode == "attr_raw":
            shared_judgment_cache = extract_shared_judgment_cache(rows)
        if mode == "attr_norm":
            shared_initial_answer_cache = extract_shared_answer_cache(rows)
        if mode in {"attr_norm", "attr_norm_verify"} and not shared_judgment_cache:
            raise ValueError("Attr-Norm modes require Attr-Raw shared attribute predictions.")
        if mode == "attr_norm_verify" and not shared_initial_answer_cache:
            raise ValueError("Attr-Norm-Verify requires Attr-Norm initial answers.")
        outputs[mode] = str(output_path)
        summaries[mode] = summarize_mode(cases, rows)

    judge_summaries: dict[str, dict[str, Any]] = {}
    if judge_backend != "none":
        for mode in selected_modes:
            summary_path = output_root / f"judge_summary_{mode}.json"
            judgments_path = output_root / f"judge_rows_{mode}.jsonl"
            seeded_judgments = 0
            if mode == "attr_norm_verify" and "attr_norm" in judge_summaries:
                seeded_judgments = seed_equivalent_case_judgments(
                    control_outputs_path=outputs["attr_norm"],
                    candidate_outputs_path=outputs[mode],
                    control_judgments_path=output_root / "judge_rows_attr_norm.jsonl",
                    candidate_judgments_path=judgments_path,
                    candidate_mode=mode,
                )
            judge_summary = case_judge.judge_case_level_outputs(
                data_path=data_path,
                outputs_path=outputs[mode],
                summary_output_path=summary_path,
                judgments_output_path=judgments_path,
                backend=judge_backend,
                model_name=judge_model_name or model_name,
                base_url=judge_base_url or openrouter_base_url or "",
                api_key_env=judge_api_key_env or api_key_env,
                temperature=0.0,
                max_tokens=judge_max_tokens,
                timeout=float(timeout or 120),
                sleep_seconds=judge_sleep_seconds,
                max_cases=judge_max_cases,
                judge_protocol=judge_protocol,
                ignore_structured_evidence=judge_ignore_structured_evidence,
                resume=resume or bool(seeded_judgments),
                progress=progress,
            )
            judge_summary["reused_equivalent_case_judgments"] = seeded_judgments
            judge_summaries[mode] = judge_summary
            summaries[mode]["external_judge"] = judge_summary
            summaries[mode]["answer_layer"]["answer_correctness"] = judge_summary.get(
                "accuracy"
            )
            summaries[mode]["answer_layer"]["answer_correctness_source"] = (
                "external_case_level_llm_judge"
            )

    report = {
        "data_path": str(data_path),
        "model_name": model_name,
        "temperature": 0,
        "retrieval": retrieval,
        "subject_mode": subject_mode,
        "replay_mode": replay_mode,
        "modes": selected_modes,
        "outputs": outputs,
        "shared_attribute_cache_records": len(shared_judgment_cache),
        "shared_initial_answer_cache_records": len(shared_initial_answer_cache),
        "external_judge": {
            "backend": judge_backend,
            "model_name": judge_model_name or model_name,
            "protocol": judge_protocol,
            "ignore_structured_evidence": judge_ignore_structured_evidence,
            "summaries": judge_summaries,
        },
        "results": summaries,
    }
    report_output = Path(report_path)
    report_output.parent.mkdir(parents=True, exist_ok=True)
    report_output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return report


def extract_shared_judgment_cache(
    rows: list[dict[str, Any]],
) -> dict[tuple[str, str], dict[str, dict[str, Any]]]:
    cache: dict[tuple[str, str], dict[str, dict[str, Any]]] = {}
    for row in rows:
        key = (str(row.get("uid", "")), str(row.get("dim", "")))
        judgments = (row.get("model_meta", {}) or {}).get("judgments", []) or []
        cache[key] = {
            str(item.get("memory_id", "")): item
            for item in judgments
            if isinstance(item, dict) and str(item.get("memory_id", ""))
        }
    return cache


def extract_shared_answer_cache(
    rows: list[dict[str, Any]],
) -> dict[tuple[str, str], str]:
    return {
        (str(row.get("uid", "")), str(row.get("dim", ""))): str(
            row.get("response", "") or ""
        )
        for row in rows
        if str(row.get("uid", "")) and str(row.get("dim", ""))
    }


def seed_equivalent_case_judgments(
    *,
    control_outputs_path: str | Path,
    candidate_outputs_path: str | Path,
    control_judgments_path: str | Path,
    candidate_judgments_path: str | Path,
    candidate_mode: str,
) -> int:
    """Reuse judge labels when every response in a case is byte-for-byte equal."""

    def responses_by_uid(path: str | Path) -> dict[str, dict[str, str]]:
        grouped: dict[str, dict[str, str]] = {}
        for row in cadrm_runner.read_jsonl(path):
            grouped.setdefault(str(row.get("uid", "")), {})[
                str(row.get("dim", ""))
            ] = str(row.get("response", "") or "")
        return grouped

    control = responses_by_uid(control_outputs_path)
    candidate = responses_by_uid(candidate_outputs_path)
    equivalent_uids = {
        uid
        for uid, responses in control.items()
        if responses and candidate.get(uid) == responses
    }
    seeded = []
    for row in cadrm_runner.read_jsonl(control_judgments_path):
        if str(row.get("uid", "")) not in equivalent_uids:
            continue
        copied = dict(row)
        copied["mode"] = candidate_mode
        seeded.append(copied)
    cadrm_runner.write_jsonl(candidate_judgments_path, seeded)
    return len(seeded)


def summarize_mode(cases: list[dict[str, Any]], rows: list[dict[str, Any]]) -> dict[str, Any]:
    gold_by_uid = {
        str(case.get("uid", "")): {
            str(item.get("memory_id", "")): str(item.get("usage_status", ""))
            for item in case.get("gold_memory_usability", [])
            if isinstance(item, dict)
        }
        for case in cases
    }
    confusion = {gold: {pred: 0 for pred in STATUSES} for gold in STATUSES}
    matched = 0
    correct = 0
    false_usable = 0
    nonusable_gold = 0
    attribute_total = 0
    valid_attribute_total = 0
    conflicts_after = 0
    derived_matches = 0
    combinations: dict[str, Counter[str]] = {status: Counter() for status in STATUSES}
    diagnostics_totals = Counter()
    verifier_rows = 0
    verifier_passes = 0
    stale_violations = 0
    constraint_violations = 0
    revision_triggers = 0
    revision_successes = 0

    for row in rows:
        uid = str(row.get("uid", ""))
        meta = row.get("model_meta", {}) or {}
        diagnostics = meta.get("judge_diagnostics", {}) or {}
        for key in [
            "logical_conflict_count",
            "attribute_fallback_count",
            "attribute_parse_failures",
            "llm_reported_status_mismatch_count",
        ]:
            diagnostics_totals[key] += int(diagnostics.get(key, 0) or 0)

        for judgment in meta.get("judgments", []) or []:
            if not isinstance(judgment, dict):
                continue
            memory_id = str(judgment.get("memory_id", ""))
            predicted = str(judgment.get("usage_status", ""))
            gold = gold_by_uid.get(uid, {}).get(memory_id)
            if gold in STATUSES and predicted in STATUSES:
                confusion[gold][predicted] += 1
                matched += 1
                correct += gold == predicted
                if gold != "USABLE":
                    nonusable_gold += 1
                    false_usable += predicted == "USABLE"

            raw_attributes = judgment.get("attributes")
            if not isinstance(raw_attributes, dict):
                continue
            attribute_total += 1
            try:
                attributes = MemoryUsabilityAttributes(**raw_attributes)
            except ValidationError:
                continue
            conflicts = validate_usability_attributes(attributes)
            normalized_conflicts = validate_usability_attributes(
                normalize_usability_attributes(attributes)
            )
            conflicts_after += bool(normalized_conflicts)
            if not conflicts:
                valid_attribute_total += 1
            derived_matches += derive_usage_status(
                attributes,
                normalize=row.get("mode") != "attr_raw",
            ) == predicted
            if predicted in combinations:
                combination = "|".join(str(getattr(attributes, field)) for field in ATTRIBUTE_FIELDS)
                combinations[predicted][combination] += 1

        verify_result = meta.get("verify_result", {}) or {}
        verifier_type = str(verify_result.get("verifier_type", ""))
        if verifier_type and verifier_type != "noop":
            verifier_rows += 1
            passed = bool(verify_result.get("pass")) and not verify_result.get("violations")
            verifier_passes += passed
            violations = verify_result.get("violations", []) or []
            types = {
                str(item.get("type", ""))
                for item in violations
                if isinstance(item, dict)
            }
            stale_violations += "stale_memory_use" in types
            constraint_violations += "constraint_violation" in types
            attempted = bool(verify_result.get("revision_attempted"))
            revision_triggers += attempted
            revision_successes += attempted and passed

    per_status = _per_status_metrics(confusion)
    macro_f1 = sum(item["f1"] for item in per_status.values()) / len(STATUSES)
    return {
        "rows": len(rows),
        "errors": sum(bool(row.get("error")) for row in rows),
        "five_state": {
            "matched_judgments": matched,
            "accuracy": _rate(correct, matched),
            "macro_f1": macro_f1,
            "per_status": per_status,
            "confusion_matrix": confusion,
            "false_usable_rate": _rate(false_usable, nonusable_gold),
            "false_usable_count": false_usable,
        },
        "attributes": {
            "gold_available": False,
            "logical_conflict_rate_before_normalization": _rate(
                diagnostics_totals["logical_conflict_count"], attribute_total
            ),
            "logical_conflict_rate_after_normalization": _rate(
                conflicts_after, attribute_total
            ),
            "derived_status_consistency_rate": _rate(derived_matches, attribute_total),
            "attribute_fallback_rate": _rate(
                diagnostics_totals["attribute_fallback_count"], attribute_total
            ),
            "complete_attribute_exact_valid_rate": _rate(
                valid_attribute_total, attribute_total
            ),
            "llm_reported_status_disagreement_rate": _rate(
                diagnostics_totals["llm_reported_status_mismatch_count"], attribute_total
            ),
            "attribute_parse_failures": diagnostics_totals["attribute_parse_failures"],
            "total_attribute_judgments": attribute_total,
            "combinations_by_final_status": {
                status: [
                    {"attributes": combo, "count": count}
                    for combo, count in counts.most_common()
                ]
                for status, counts in combinations.items()
            },
        },
        "answer_layer": {
            "scored_rows": verifier_rows,
            "answer_correctness_source": (
                "internal_verifier_proxy" if verifier_rows else "not_available"
            ),
            "answer_correctness": (
                _rate(verifier_passes, verifier_rows) if verifier_rows else None
            ),
            "stale_memory_use_rate": (
                _rate(stale_violations, verifier_rows) if verifier_rows else None
            ),
            "constraint_violation_rate": (
                _rate(constraint_violations, verifier_rows) if verifier_rows else None
            ),
            "revision_trigger_rate": (
                _rate(revision_triggers, verifier_rows) if verifier_rows else None
            ),
            "revision_success_rate": (
                _rate(revision_successes, revision_triggers)
                if revision_triggers
                else None
            ),
        },
    }


def _per_status_metrics(confusion: dict[str, dict[str, int]]) -> dict[str, dict[str, float]]:
    output = {}
    for status in STATUSES:
        true_positive = confusion[status][status]
        actual = sum(confusion[status].values())
        predicted = sum(confusion[gold][status] for gold in STATUSES)
        precision = _rate(true_positive, predicted)
        recall = _rate(true_positive, actual)
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        output[status] = {"precision": precision, "recall": recall, "f1": f1}
    return output


def _rate(numerator: int, denominator: int) -> float:
    return numerator / denominator if denominator else 0.0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--modes", default=",".join(MODES))
    parser.add_argument("--model-name", default="cadrm-rule")
    parser.add_argument("--retrieval", choices=["broad", "scoped"], default="broad")
    parser.add_argument("--subject-mode", choices=["user", "case"], default="case")
    parser.add_argument("--replay-mode", choices=["raw_log", "pipeline"], default="raw_log")
    parser.add_argument("--llm-components", choices=["none", "all"], default="all")
    parser.add_argument("--openrouter-base-url")
    parser.add_argument("--api-key-env", default="OPENROUTER_API_KEY")
    parser.add_argument("--timeout", type=int)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument(
        "--judge-backend",
        choices=["none", "mock", "openai_compatible"],
        default="none",
    )
    parser.add_argument("--judge-model-name")
    parser.add_argument("--judge-base-url")
    parser.add_argument("--judge-api-key-env")
    parser.add_argument("--judge-protocol", choices=["standard", "hybrid_strict"], default="hybrid_strict")
    parser.add_argument("--judge-max-tokens", type=int, default=700)
    parser.add_argument("--judge-sleep-seconds", type=float, default=0.0)
    parser.add_argument("--judge-max-cases", type=int)
    parser.add_argument(
        "--judge-with-structured-evidence",
        action="store_true",
        help="Expose method-internal structured evidence to the external judge.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    load_dotenv()
    if args.model_name == "cadrm-rule" and args.llm_components == "all":
        args.model_name = (
            get_env("CADMR_MODEL")
            or get_env("OPENROUTER_MODEL")
            or get_env("OPENAI_MODEL")
            or args.model_name
        )
    if not args.openrouter_base_url:
        args.openrouter_base_url = get_env("OPENROUTER_BASE_URL")
    if args.timeout is None:
        args.timeout = get_int_env("OPENROUTER_TIMEOUT")
    modes = [mode.strip() for mode in args.modes.split(",") if mode.strip()]
    report = run_suite(
        args.data,
        args.output_dir,
        args.report,
        modes=modes,
        model_name=args.model_name,
        retrieval=args.retrieval,
        subject_mode=args.subject_mode,
        replay_mode=args.replay_mode,
        llm_components=args.llm_components,
        openrouter_base_url=args.openrouter_base_url,
        api_key_env=args.api_key_env,
        timeout=args.timeout,
        limit=args.limit,
        resume=args.resume,
        progress=args.progress,
        judge_backend=args.judge_backend,
        judge_model_name=args.judge_model_name,
        judge_base_url=args.judge_base_url,
        judge_api_key_env=args.judge_api_key_env,
        judge_protocol=args.judge_protocol,
        judge_max_tokens=args.judge_max_tokens,
        judge_sleep_seconds=args.judge_sleep_seconds,
        judge_max_cases=args.judge_max_cases,
        judge_ignore_structured_evidence=not args.judge_with_structured_evidence,
    )
    print("CADMR usability theory ablation completed.")
    for mode, result in report["results"].items():
        state = result["five_state"]
        print(
            f"- {mode}: accuracy={state['accuracy']:.4f}, "
            f"macro_f1={state['macro_f1']:.4f}, "
            f"false_usable={state['false_usable_rate']:.4f}"
        )
    print(f"Report: {args.report}")
    return 0 if all(not item["errors"] for item in report["results"].values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
