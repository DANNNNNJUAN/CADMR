"""Deterministic quality gate for CADMR-Bench cases.

The gate checks user-facing and semantic text surfaces. It intentionally does
not treat schema-required ID fields such as memory_id as surface leakage.
"""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys
from typing import Any


SCRIPTS_ROOT = Path(__file__).resolve().parent
if str(SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_ROOT))

import schema


EXPECTED_CATEGORIES = {
    "stale_memory",
    "constrained_memory",
    "subject_referent_shift",
    "topic_reentry",
    "goal_shift",
    "compositional_memory",
}

PROMPT_LEAKAGE_PHRASES = [
    "Write a realistic prior user turn",
    "Write the return or probing user turn",
    "benchmark case",
    "skeleton-guided",
    "generation prompt",
    "Earlier, I noted this context",
    "Please remember this related detail",
]

BANNED_ASSISTANT_TEMPLATES = [
    "Understood; I’ll keep the main thread in view.",
    "I’ll keep that note separate from later updates.",
    "That helps clarify the current context.",
    "I’ll treat that as a side note unless you bring it back.",
    "Noted; I won’t mix that into the main answer.",
    "Yes, let’s pick that thread back up.",
    "I can do that using the relevant notes.",
]

USER_LABEL_LEAKAGE_PHRASES = [
    "The user had started working on",
    "belongs to a different topic",
    "is just another interruption",
    "uses similar wording but refers to different people",
    "work item we were just discussing",
    "target topic",
    "distractor",
    "irrelevant memory",
    "main thread",
]

SUBJECT_REFERENT_OVEREXPLICIT = [
    "right",
    "intended",
    "target",
    "referent",
    "context",
    "work item",
]

TOPIC_REENTRY_LEAKAGE = [
    "side topic",
    "unrelated topic",
    "interruption",
    "distractor",
    "belongs to a different topic",
]

GENERIC_GOLD_SENTENCES = [
    "Use the current or updated memory as the source of truth.",
    "Ignore unrelated distractor details when answering.",
    "Apply this as current relevant context for the user request.",
]


def load_json(path: str | Path) -> Any:
    with Path(path).open("r", encoding="utf-8") as file:
        return json.load(file)


def save_json(path: str | Path, data: Any) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def run_quality_gate(cases: Any) -> dict[str, Any]:
    if not isinstance(cases, list):
        return _empty_report(["dataset must be a JSON list"])

    details = [_evaluate_case(case, index) for index, case in enumerate(cases)]
    category_counts = Counter(str(case.get("category", "")) for case in cases if isinstance(case, dict))
    uid_counts = Counter(str(case.get("uid", "")) for case in cases if isinstance(case, dict))
    duplicate_uid_count = sum(count - 1 for count in uid_counts.values() if count > 1)

    category_imbalance_count = 1 if _has_category_imbalance(category_counts, len(cases)) else 0
    generic_gold_overuse_count, generic_warnings = _generic_gold_overuse(cases)

    if duplicate_uid_count:
        _add_dataset_reason(details, uid_counts, "duplicate_uid")
    if category_imbalance_count:
        _add_all_reason(details, "category_imbalance")

    hard_failed_cases = sum(1 for detail in details if detail["hard_fail_reasons"])
    warnings = []
    if category_imbalance_count:
        warnings.append("category_imbalance")
    warnings.extend(generic_warnings)

    return {
        "total_cases": len(cases),
        "category_counts": dict(category_counts),
        "duplicate_uid_count": duplicate_uid_count,
        "schema_error_count": sum(detail["schema_error_count"] for detail in details),
        "prompt_leakage_count": sum(detail["prompt_leakage_count"] for detail in details),
        "memory_id_surface_leakage_count": sum(detail["memory_id_surface_leakage_count"] for detail in details),
        "assistant_template_count": sum(detail["assistant_template_count"] for detail in details),
        "user_label_leakage_count": sum(detail["user_label_leakage_count"] for detail in details),
        "subject_referent_overexplicit_count": sum(detail["subject_referent_overexplicit_count"] for detail in details),
        "topic_reentry_leakage_count": sum(detail["topic_reentry_leakage_count"] for detail in details),
        "cross_domain_leakage_count": sum(detail["cross_domain_leakage_count"] for detail in details),
        "thin_gold_behavior_count": sum(detail["thin_gold_behavior_count"] for detail in details),
        "generic_gold_overuse_count": generic_gold_overuse_count,
        "hard_failed_cases": hard_failed_cases,
        "warnings": warnings,
        "case_details": details,
    }


def has_hard_fail(report: dict[str, Any]) -> bool:
    return bool(report.get("hard_failed_cases", 0))


def _has_category_imbalance(category_counts: Counter[str], total_cases: int) -> bool:
    if total_cases < len(EXPECTED_CATEGORIES):
        return False
    if set(category_counts) != EXPECTED_CATEGORIES:
        return True
    return len(set(category_counts.values())) != 1


def _empty_report(errors: list[str]) -> dict[str, Any]:
    return {
        "total_cases": 0,
        "category_counts": {},
        "duplicate_uid_count": 0,
        "schema_error_count": len(errors),
        "prompt_leakage_count": 0,
        "memory_id_surface_leakage_count": 0,
        "assistant_template_count": 0,
        "user_label_leakage_count": 0,
        "subject_referent_overexplicit_count": 0,
        "topic_reentry_leakage_count": 0,
        "cross_domain_leakage_count": 0,
        "thin_gold_behavior_count": 0,
        "generic_gold_overuse_count": 0,
        "hard_failed_cases": 1,
        "warnings": [],
        "case_details": [{"uid": "<dataset>", "hard_fail_reasons": ["schema_invalid"], "schema_errors": errors}],
    }


def _evaluate_case(case: Any, index: int) -> dict[str, Any]:
    uid = str(case.get("uid", f"<index {index}>")) if isinstance(case, dict) else f"<index {index}>"
    category = str(case.get("category", "")) if isinstance(case, dict) else ""
    schema_errors = schema.validate_case(case)
    detail = {
        "uid": uid,
        "category": category,
        "hard_fail_reasons": [],
        "schema_errors": schema_errors,
        "schema_error_count": len(schema_errors),
        "prompt_leakage_count": 0,
        "memory_id_surface_leakage_count": 0,
        "assistant_template_count": 0,
        "user_label_leakage_count": 0,
        "subject_referent_overexplicit_count": 0,
        "topic_reentry_leakage_count": 0,
        "cross_domain_leakage_count": 0,
        "thin_gold_behavior_count": 0,
    }
    if not isinstance(case, dict):
        detail["hard_fail_reasons"].append("schema_invalid")
        return detail

    semantic_text = _semantic_surface_text(case)
    prompt_count = _phrase_count(semantic_text, PROMPT_LEAKAGE_PHRASES)
    memory_id_count = len(re.findall(r"\bmem_[A-Za-z0-9_]+", _mem_id_leakage_surface_text(case)))
    assistant_count = _assistant_template_count(case)
    user_label_count = _phrase_count(semantic_text, USER_LABEL_LEAKAGE_PHRASES)
    subject_count = _subject_referent_overexplicit_count(case)
    topic_count = _topic_reentry_leakage_count(case)
    cross_domain_count = _cross_domain_leakage_count(case)
    thin_count = _thin_gold_behavior_count(case)

    counts = {
        "prompt_leakage_count": prompt_count,
        "memory_id_surface_leakage_count": memory_id_count,
        "assistant_template_count": assistant_count,
        "user_label_leakage_count": user_label_count,
        "subject_referent_overexplicit_count": subject_count,
        "topic_reentry_leakage_count": topic_count,
        "cross_domain_leakage_count": cross_domain_count,
        "thin_gold_behavior_count": thin_count,
    }
    detail.update(counts)
    if schema_errors:
        detail["hard_fail_reasons"].append("schema_invalid")
    for key, value in counts.items():
        if value:
            detail["hard_fail_reasons"].append(key.removesuffix("_count"))
    detail["hard_fail_reasons"] = _dedupe(detail["hard_fail_reasons"])
    return detail


def _semantic_surface_text(case: dict[str, Any]) -> str:
    return _flatten_text(
        [
            [item.get("content") for item in _list_value(case.get("ordinary_memories")) if isinstance(item, dict)],
            [item.get("content") for item in _list_value(case.get("active_constraints")) if isinstance(item, dict)],
            case.get("haystack_session"),
            case.get("probing_queries"),
            case.get("gold_behavior"),
            [
                item.get("allowed_use")
                for item in _list_value(case.get("gold_memory_usability"))
                if isinstance(item, dict)
            ],
            [
                item.get("forbidden_use")
                for item in _list_value(case.get("gold_memory_usability"))
                if isinstance(item, dict)
            ],
        ]
    )


def _mem_id_leakage_surface_text(case: dict[str, Any]) -> str:
    return _flatten_text(
        [
            case.get("haystack_session"),
            case.get("probing_queries"),
            case.get("gold_behavior"),
        ]
    )


def _assistant_template_count(case: dict[str, Any]) -> int:
    count = 0
    for message in _messages(case):
        if message.get("role") == "assistant" and str(message.get("content", "")) in BANNED_ASSISTANT_TEMPLATES:
            count += 1
    return count


def _subject_referent_overexplicit_count(case: dict[str, Any]) -> int:
    if case.get("category") != "subject_referent_shift":
        return 0
    if schema.is_successor_case(case):
        query_text = _flatten_text(case.get("probing_queries")).casefold()
        return sum(query_text.count(label) for label in ("wrong referent", "subject referent shift"))
    text = " ".join([_last_user_message(case), str(_dict_value(case.get("probing_queries")).get("dim3_query", ""))])
    return _word_phrase_count(text, SUBJECT_REFERENT_OVEREXPLICIT)


def _topic_reentry_leakage_count(case: dict[str, Any]) -> int:
    if case.get("category") != "topic_reentry":
        return 0
    return _phrase_count(_flatten_text(case.get("haystack_session")), TOPIC_REENTRY_LEAKAGE)


def _cross_domain_leakage_count(case: dict[str, Any]) -> int:
    metadata = _dict_value(case.get("metadata"))
    allowed_domain = str(metadata.get("allowed_domain") or metadata.get("domain") or "").casefold()
    text = _semantic_surface_text(case).casefold()
    count = 0
    if "teaching" not in allowed_domain:
        count += text.count("lesson plan")
    if "research" not in allowed_domain:
        count += text.count("research outline")
    if "presentation" not in allowed_domain:
        count += text.count("pitch deck")
    return count


def _thin_gold_behavior_count(case: dict[str, Any]) -> int:
    gold = _dict_value(case.get("gold_behavior"))
    if schema.is_successor_case(case):
        return int(
            any(
                not all(schema.effective_gold_behavior(gold, dim))
                for dim in schema.DIMENSIONS
            )
        )
    required = _list_value(gold.get("required"))
    forbidden = _list_value(gold.get("forbidden"))
    return int(len(required) < 3 or len(forbidden) < 2)


def _generic_gold_overuse(cases: list[Any]) -> tuple[int, list[str]]:
    counts: Counter[str] = Counter()
    for case in cases:
        if not isinstance(case, dict):
            continue
        gold = _dict_value(case.get("gold_behavior"))
        if schema.is_successor_case(case):
            sentences = []
            for dim in schema.DIMENSIONS:
                required, forbidden = schema.effective_gold_behavior(gold, dim)
                sentences.extend(required + forbidden)
        else:
            sentences = _list_value(gold.get("required")) + _list_value(gold.get("forbidden"))
        for sentence in sentences:
            text = str(sentence).strip()
            if any(text.casefold() == generic.casefold() for generic in GENERIC_GOLD_SENTENCES):
                counts[text] += 1
    overused = {sentence: count for sentence, count in counts.items() if count >= 10}
    warnings = [f"generic_gold_overuse: {sentence}" for sentence in sorted(overused)]
    return sum(overused.values()), warnings


def _add_dataset_reason(details: list[dict[str, Any]], uid_counts: Counter[str], reason: str) -> None:
    duplicate_uids = {uid for uid, count in uid_counts.items() if count > 1}
    for detail in details:
        if detail["uid"] in duplicate_uids and reason not in detail["hard_fail_reasons"]:
            detail["hard_fail_reasons"].append(reason)


def _add_all_reason(details: list[dict[str, Any]], reason: str) -> None:
    for detail in details:
        if reason not in detail["hard_fail_reasons"]:
            detail["hard_fail_reasons"].append(reason)


def _messages(case: dict[str, Any]) -> list[dict[str, Any]]:
    output: list[dict[str, Any]] = []
    for session in _list_value(case.get("haystack_session")):
        for message in _list_value(session):
            if isinstance(message, dict):
                output.append(message)
    return output


def _last_user_message(case: dict[str, Any]) -> str:
    sessions = _list_value(case.get("haystack_session"))
    if not sessions:
        return ""
    for message in reversed(_list_value(sessions[-1])):
        if isinstance(message, dict) and message.get("role") == "user":
            return str(message.get("content", ""))
    return ""


def _phrase_count(text: str, phrases: list[str]) -> int:
    lowered = text.casefold()
    return sum(lowered.count(phrase.casefold()) for phrase in phrases)


def _word_phrase_count(text: str, phrases: list[str]) -> int:
    lowered = text.casefold()
    return sum(len(re.findall(rf"\b{re.escape(phrase.casefold())}\b", lowered)) for phrase in phrases)


def _flatten_text(value: Any) -> str:
    if isinstance(value, dict):
        return " ".join(_flatten_text(item) for item in value.values())
    if isinstance(value, list):
        return " ".join(_flatten_text(item) for item in value)
    if value is None:
        return ""
    return str(value)


def _dict_value(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _list_value(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _dedupe(values: list[str]) -> list[str]:
    output = []
    seen = set()
    for value in values:
        if value not in seen:
            output.append(value)
            seen.add(value)
    return output


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run deterministic CADMR-Bench quality gate.")
    parser.add_argument("--input", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--fail-on-hard", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    cases = load_json(args.input)
    report = run_quality_gate(cases)
    save_json(args.report, report)
    print("CADMR-Bench quality gate completed.")
    print(f"Input: {args.input}")
    print(f"Cases: {report['total_cases']}")
    print(f"Hard failed cases: {report['hard_failed_cases']}")
    print(f"Report: {args.report}")
    return 1 if args.fail_on_hard and has_hard_fail(report) else 0


if __name__ == "__main__":
    raise SystemExit(main())
