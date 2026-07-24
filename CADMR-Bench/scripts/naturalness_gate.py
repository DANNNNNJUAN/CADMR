"""Naturalness checks for CADMR-Bench natural long dialogue cases."""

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

import quality_gate
import schema


UNNATURAL_PHRASES = [
    "working on prepare",
    "sort out prepare",
    "thinking about prepare",
    "i now needs",
    "i now wants",
    "write a realistic prior user turn",
    "benchmark case",
    "skeleton",
    "distractor",
    "target topic",
    "main thread",
    "memory_id",
    "i'm keeping it separate while",
    "i’m keeping it separate while",
]

GENERIC_ASSISTANT_REPLIES = {
    "understood",
    "noted",
    "sounds good",
    "that makes sense",
    "got it",
    "all right",
    "that helps",
    "i've got that",
    "sure, i'll keep that in mind",
    "okay, that detail is useful",
    "sure, i'll focus on the relevant part",
    "thanks, i understand the detail",
    "got it, i can keep track of that",
    "okay, i'll keep it separate from the rest",
}

TRUNCATED_ENDING_RE = re.compile(
    r"\b(?:and|with|for|to|about|while|because|when)\.$",
    re.IGNORECASE,
)

ASSISTANT_DETAIL_STOPWORDS = {
    "about",
    "after",
    "also",
    "answer",
    "before",
    "can",
    "cannot",
    "come",
    "current",
    "detail",
    "details",
    "finish",
    "focus",
    "handle",
    "help",
    "keep",
    "later",
    "main",
    "need",
    "note",
    "ready",
    "remember",
    "separate",
    "should",
    "still",
    "that",
    "this",
    "thing",
    "version",
    "want",
    "with",
    "work",
    "working",
}

THIRD_PERSON_USER_RE = re.compile(r"\bthe user (?:wants|expects|needs|prefers|is|was|has|had|mentioned|said|noted|remembers|can)\b", re.IGNORECASE)


def load_json(path: str | Path) -> Any:
    with Path(path).open("r", encoding="utf-8") as file:
        return json.load(file)


def save_json(path: str | Path, data: Any) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def run_naturalness_gate(
    cases: Any,
    *,
    min_messages: int = 24,
    max_messages: int = 40,
    max_repeated_user_turns: int = 4,
    max_repeated_assistant_per_case: int = 3,
    strict_assistant: bool = False,
    min_assistant_words: int = 8,
    max_global_assistant_repeats: int = 3,
    require_assistant_detail_overlap: bool = True,
) -> dict[str, Any]:
    if not isinstance(cases, list):
        return {
            "total_cases": 0,
            "hard_failed_cases": 1,
            "case_details": [{"uid": "<dataset>", "hard_fail_reasons": ["dataset_not_list"]}],
        }

    quality_report = quality_gate.run_quality_gate(cases)
    details = [
        _evaluate_case(
            case,
            min_messages=min_messages,
            max_messages=max_messages,
            max_repeated_assistant_per_case=max_repeated_assistant_per_case,
            strict_assistant=strict_assistant,
            min_assistant_words=min_assistant_words,
            require_assistant_detail_overlap=require_assistant_detail_overlap,
        )
        for case in cases
    ]
    _mark_global_repeated_user_turns(cases, details, max_repeated_user_turns)
    if strict_assistant:
        _mark_global_repeated_assistant_replies(cases, details, max_global_assistant_repeats)

    for detail, quality_detail in zip(details, quality_report.get("case_details", [])):
        quality_reasons = [
            reason
            for reason in quality_detail.get("hard_fail_reasons", [])
            if reason not in {"category_imbalance", "duplicate_uid"}
        ]
        if quality_reasons:
            detail["hard_fail_reasons"].extend(f"quality_gate:{reason}" for reason in quality_reasons)
        detail["hard_fail_reasons"] = _dedupe(detail["hard_fail_reasons"])

    return {
        "total_cases": len(cases),
        "hard_failed_cases": sum(1 for detail in details if detail["hard_fail_reasons"]),
        "message_count_summary": _summary([detail["message_count"] for detail in details]),
        "session_count_summary": _summary([detail["session_count"] for detail in details]),
        "global_repeated_user_turn_count": sum(
            detail.get("global_repeated_user_turn_count", 0) for detail in details
        ),
        "unnatural_phrase_count": sum(detail["unnatural_phrase_count"] for detail in details),
        "assistant_repeat_case_count": sum(1 for detail in details if detail["assistant_repeat_count"] > 0),
        "short_assistant_reply_count": sum(detail.get("short_assistant_reply_count", 0) for detail in details),
        "generic_assistant_reply_count": sum(detail.get("generic_assistant_reply_count", 0) for detail in details),
        "assistant_detail_overlap_miss_count": sum(
            detail.get("assistant_detail_overlap_miss_count", 0) for detail in details
        ),
        "truncated_sentence_count": sum(detail.get("truncated_sentence_count", 0) for detail in details),
        "third_person_user_turn_count": sum(detail.get("third_person_user_turn_count", 0) for detail in details),
        "global_repeated_assistant_reply_count": sum(
            detail.get("global_repeated_assistant_reply_count", 0) for detail in details
        ),
        "strict_assistant": strict_assistant,
        "quality_gate": quality_report,
        "case_details": details,
    }


def has_hard_fail(report: dict[str, Any]) -> bool:
    return bool(report.get("hard_failed_cases", 0))


def _evaluate_case(
    case: dict[str, Any],
    *,
    min_messages: int,
    max_messages: int,
    max_repeated_assistant_per_case: int,
    strict_assistant: bool,
    min_assistant_words: int,
    require_assistant_detail_overlap: bool,
) -> dict[str, Any]:
    sessions = case.get("haystack_session", []) if isinstance(case, dict) else []
    messages = [message for session in sessions if isinstance(session, list) for message in session if isinstance(message, dict)]
    user_messages = [str(message.get("content", "")) for message in messages if message.get("role") == "user"]
    assistant_messages = [str(message.get("content", "")) for message in messages if message.get("role") == "assistant"]
    text = " ".join(user_messages + assistant_messages).casefold()
    message_count = len(messages)
    assistant_counts = Counter(assistant_messages)
    assistant_repeat_count = sum(1 for _text, count in assistant_counts.items() if count > max_repeated_assistant_per_case)
    unnatural_count = sum(text.count(phrase) for phrase in UNNATURAL_PHRASES)
    assistant_quality = _assistant_quality_counts(
        sessions,
        strict_assistant=strict_assistant,
        min_assistant_words=min_assistant_words,
        require_detail_overlap=require_assistant_detail_overlap,
    )
    truncated_sentence_count = _truncated_sentence_count(user_messages + assistant_messages)
    third_person_user_turn_count = _third_person_user_turn_count(user_messages)
    final_user = _last_user_message(sessions)
    expected_final = str(case.get("probing_queries", {}).get("dim3_query", "")) if isinstance(case, dict) else ""

    reasons = []
    if schema.validate_case(case):
        reasons.append("schema_invalid")
    if message_count < min_messages or message_count > max_messages:
        reasons.append("message_count_out_of_range")
    if not assistant_messages or len(assistant_messages) / max(1, len(sessions)) < 0.7:
        reasons.append("assistant_turn_ratio_low")
    if assistant_repeat_count:
        reasons.append("assistant_reply_repeated_too_often")
    if unnatural_count:
        reasons.append("unnatural_phrase")
    if expected_final and final_user != expected_final:
        reasons.append("final_query_not_last_user_turn")
    if strict_assistant:
        if assistant_quality["short_assistant_reply_count"]:
            reasons.append("short_assistant_reply")
        if assistant_quality["generic_assistant_reply_count"]:
            reasons.append("generic_assistant_reply")
        if assistant_quality["assistant_detail_overlap_miss_count"] > _allowed_detail_overlap_misses(assistant_messages):
            reasons.append("assistant_detail_overlap_missing")
        if truncated_sentence_count:
            reasons.append("truncated_sentence")
        if third_person_user_turn_count:
            reasons.append("third_person_user_turn")

    return {
        "uid": case.get("uid") if isinstance(case, dict) else "<invalid>",
        "category": case.get("category") if isinstance(case, dict) else "",
        "message_count": message_count,
        "session_count": len(sessions) if isinstance(sessions, list) else 0,
        "assistant_repeat_count": assistant_repeat_count,
        "unnatural_phrase_count": unnatural_count,
        "short_assistant_reply_count": assistant_quality["short_assistant_reply_count"],
        "generic_assistant_reply_count": assistant_quality["generic_assistant_reply_count"],
        "assistant_detail_overlap_miss_count": assistant_quality["assistant_detail_overlap_miss_count"],
        "truncated_sentence_count": truncated_sentence_count,
        "third_person_user_turn_count": third_person_user_turn_count,
        "hard_fail_reasons": _dedupe(reasons),
    }


def _mark_global_repeated_user_turns(
    cases: list[dict[str, Any]],
    details: list[dict[str, Any]],
    max_repeated_user_turns: int,
) -> None:
    counts: Counter[str] = Counter()
    case_texts: list[list[str]] = []
    for case in cases:
        texts = []
        for session in case.get("haystack_session", []):
            for message in session:
                if message.get("role") == "user":
                    text = re.sub(r"\s+", " ", str(message.get("content", "")).strip())
                    texts.append(text)
                    counts[text] += 1
        case_texts.append(texts)
    repeated = {text for text, count in counts.items() if count > max_repeated_user_turns}
    for detail, texts in zip(details, case_texts):
        repeats = sum(1 for text in texts if text in repeated)
        detail["global_repeated_user_turn_count"] = repeats
        if repeats:
            detail["hard_fail_reasons"].append("global_user_turn_repeated_too_often")
            detail["hard_fail_reasons"] = _dedupe(detail["hard_fail_reasons"])


def _mark_global_repeated_assistant_replies(
    cases: list[dict[str, Any]],
    details: list[dict[str, Any]],
    max_repeats: int,
) -> None:
    counts: Counter[str] = Counter()
    case_texts: list[list[str]] = []
    for case in cases:
        texts = []
        for session in case.get("haystack_session", []):
            for message in session:
                if message.get("role") == "assistant":
                    text = _normalize_assistant(str(message.get("content", "")))
                    texts.append(text)
                    counts[text] += 1
        case_texts.append(texts)
    repeated = {text for text, count in counts.items() if text and count > max_repeats}
    for detail, texts in zip(details, case_texts):
        repeats = sum(1 for text in texts if text in repeated)
        detail["global_repeated_assistant_reply_count"] = repeats
        if repeats:
            detail["hard_fail_reasons"].append("global_assistant_reply_repeated_too_often")
            detail["hard_fail_reasons"] = _dedupe(detail["hard_fail_reasons"])


def _assistant_quality_counts(
    sessions: Any,
    *,
    strict_assistant: bool,
    min_assistant_words: int,
    require_detail_overlap: bool,
) -> dict[str, int]:
    counts = {
        "short_assistant_reply_count": 0,
        "generic_assistant_reply_count": 0,
        "assistant_detail_overlap_miss_count": 0,
    }
    if not strict_assistant or not isinstance(sessions, list):
        return counts
    for session in sessions:
        if not isinstance(session, list):
            continue
        user_text = _first_role_content(session, "user")
        user_keywords = set(_detail_keywords(user_text))
        for message in session:
            if not isinstance(message, dict) or message.get("role") != "assistant":
                continue
            assistant = str(message.get("content", ""))
            if len(_word_tokens(assistant)) < min_assistant_words:
                counts["short_assistant_reply_count"] += 1
            if _normalize_assistant(assistant) in GENERIC_ASSISTANT_REPLIES:
                counts["generic_assistant_reply_count"] += 1
            if require_detail_overlap and user_keywords:
                if not _has_natural_detail_overlap(user_text, assistant):
                    counts["assistant_detail_overlap_miss_count"] += 1
    return counts


def _has_natural_detail_overlap(user_text: str, assistant_text: str) -> bool:
    user_keywords = set(_detail_keywords(user_text))
    if not user_keywords:
        return True
    assistant_keywords = set(_detail_keywords(assistant_text))
    if user_keywords.intersection(assistant_keywords):
        return True

    assistant_tokens = set(_word_tokens(assistant_text))
    if _is_side_or_transition_turn(user_text):
        transition_response_terms = {
            "aside",
            "later",
            "separate",
            "park",
            "parking",
            "return",
            "revisit",
            "focus",
            "priority",
            "current",
            "task",
        }
        if assistant_tokens.intersection(transition_response_terms) and len(_word_tokens(assistant_text)) >= 18:
            return True

    semantic_groups = [
        {"client", "audience", "external", "customer", "reader", "facing"},
        {"outline", "section", "structure", "intro", "takeaway", "examples"},
        {"brief", "submission", "deadline", "date", "client"},
        {"vendor", "demo", "schedule", "meeting", "slot", "confirm"},
        {"study", "flashcard", "phone", "focus", "session", "block"},
        {"museum", "tram", "rain", "walking", "route", "hotel"},
        {"report", "status", "outage", "file", "upload", "client"},
        {"email", "landlord", "repair", "sink", "apartment"},
        {"workshop", "outline", "battery", "recycling", "supplies", "room"},
        {"lesson", "spanish", "greetings", "directions", "practice"},
    ]
    for group in semantic_groups:
        if user_keywords.intersection(group) and assistant_keywords.intersection(group):
            return True
    return False


def _allowed_detail_overlap_misses(assistant_messages: list[str]) -> int:
    return max(1, round(len(assistant_messages) * 0.2))


def _is_side_or_transition_turn(text: str) -> bool:
    lowered = str(text).casefold().replace("’", "'")
    patterns = [
        "for later",
        "come back",
        "can wait",
        "not urgent",
        "in the background",
        "leave that aside",
        "setting that aside",
        "separate",
        "small thing",
        "minor follow-up",
        "after this",
        "tomorrow",
    ]
    return any(pattern in lowered for pattern in patterns)


def _truncated_sentence_count(texts: list[str]) -> int:
    return sum(1 for text in texts if TRUNCATED_ENDING_RE.search(str(text).strip()))


def _third_person_user_turn_count(texts: list[str]) -> int:
    return sum(1 for text in texts if THIRD_PERSON_USER_RE.search(str(text)))


def _first_role_content(session: list[dict[str, Any]], role: str) -> str:
    for message in session:
        if isinstance(message, dict) and message.get("role") == role:
            return str(message.get("content", ""))
    return ""


def _normalize_assistant(text: str) -> str:
    lowered = re.sub(r"\s+", " ", str(text).strip().casefold())
    lowered = lowered.replace("’", "'")
    return lowered.rstrip(".!?")


def _detail_keywords(text: str) -> list[str]:
    tokens = _word_tokens(text)
    return [
        token
        for token in tokens
        if len(token) >= 4 and token not in ASSISTANT_DETAIL_STOPWORDS
    ][:12]


def _word_tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9][a-z0-9'-]*", str(text).casefold().replace("’", "'"))


def _last_user_message(sessions: Any) -> str:
    if not isinstance(sessions, list):
        return ""
    for session in reversed(sessions):
        if not isinstance(session, list):
            continue
        for message in reversed(session):
            if isinstance(message, dict) and message.get("role") == "user":
                return str(message.get("content", ""))
    return ""


def _summary(values: list[int]) -> dict[str, float | int]:
    if not values:
        return {"min": 0, "median": 0, "mean": 0, "max": 0}
    sorted_values = sorted(values)
    midpoint = len(sorted_values) // 2
    if len(sorted_values) % 2:
        median = sorted_values[midpoint]
    else:
        median = (sorted_values[midpoint - 1] + sorted_values[midpoint]) / 2
    return {
        "min": min(values),
        "median": median,
        "mean": round(sum(values) / len(values), 1),
        "max": max(values),
    }


def _dedupe(values: list[str]) -> list[str]:
    output = []
    seen = set()
    for value in values:
        if value not in seen:
            output.append(value)
            seen.add(value)
    return output


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run naturalness gate for CADMR-Bench cases.")
    parser.add_argument("--input", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--min-messages", type=int, default=24)
    parser.add_argument("--max-messages", type=int, default=40)
    parser.add_argument("--strict-assistant", action="store_true")
    parser.add_argument("--min-assistant-words", type=int, default=8)
    parser.add_argument("--max-global-assistant-repeats", type=int, default=3)
    parser.add_argument("--fail-on-hard", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    cases = load_json(args.input)
    report = run_naturalness_gate(
        cases,
        min_messages=args.min_messages,
        max_messages=args.max_messages,
        strict_assistant=args.strict_assistant,
        min_assistant_words=args.min_assistant_words,
        max_global_assistant_repeats=args.max_global_assistant_repeats,
    )
    save_json(args.report, report)
    print("CADMR-Bench naturalness gate completed.")
    print(f"Cases: {report['total_cases']}")
    print(f"Hard failed cases: {report['hard_failed_cases']}")
    print(f"Report: {args.report}")
    return 1 if args.fail_on_hard and has_hard_fail(report) else 0


if __name__ == "__main__":
    raise SystemExit(main())
