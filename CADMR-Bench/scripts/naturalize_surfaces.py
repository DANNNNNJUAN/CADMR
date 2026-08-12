"""Naturalize CADMR-Bench surface text without changing labels.

This script can optionally be extended with an LLM caller later, but the safe
default is deterministic rewriting only. Gold labels, memory IDs, constraint
IDs, and core case structure are preserved.
"""

from __future__ import annotations

import argparse
import copy
import json
from collections import Counter
from pathlib import Path
import random
import sys
from typing import Any


SCRIPTS_ROOT = Path(__file__).resolve().parent
if str(SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_ROOT))

import quality_gate
import schema


BANNED_PHRASE_REWRITES = {
    "old detail": "earlier note",
    "new detail": "later update",
    "memory is constrained": "there is a current limit",
    "old goal": "earlier direction",
    "distractor": "side note",
    "side topic": "other item",
    "unrelated topic": "other item",
    "interruption": "later note",
    "target topic": "earlier request",
    "main thread": "earlier request",
}

ASSISTANT_REPLIES = [
    "Got it.",
    "Okay, that makes sense.",
    "Understood.",
    "Thanks, I can work with that.",
    "Sure, I’ll keep that in mind.",
]

SUBJECT_FINAL_QUERIES = [
    "Can you clean it up before I send it?",
    "Can you reply to that now?",
    "Should I send it to them today?",
    "Can you update them with the new time?",
    "Can you finish that before I forward it?",
]


def load_json(path: str | Path) -> Any:
    with Path(path).open("r", encoding="utf-8") as file:
        return json.load(file)


def save_json(path: str | Path, data: Any) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def naturalize_cases(
    cases: list[dict[str, Any]],
    max_rewrite_attempts: int = 3,
    seed: int = 42,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    output: list[dict[str, Any]] = []
    failed_details = []
    for index, case in enumerate(cases):
        naturalized = naturalize_case(case, max_rewrite_attempts=max_rewrite_attempts, seed=seed + index)
        output.append(naturalized)
        gate_meta = naturalized.get("metadata", {}).get("quality_gate", {})
        if gate_meta.get("status") == "failed":
            failed_details.append({"uid": naturalized.get("uid"), "failed_rules": gate_meta.get("failed_rules", [])})

    gate_report = quality_gate.run_quality_gate(output)
    return output, {
        "total_cases": len(output),
        "failed_cases": len(failed_details),
        "failed_case_details": failed_details,
        "category_counts": dict(Counter(case.get("category", "") for case in output if isinstance(case, dict))),
        "quality_gate": gate_report,
    }


def naturalize_case(case: dict[str, Any], max_rewrite_attempts: int = 3, seed: int = 42) -> dict[str, Any]:
    original_invariants = _capture_invariants(case)
    output = copy.deepcopy(case)
    failed_rules: list[str] = []
    attempts_used = 0
    for attempt in range(max_rewrite_attempts + 1):
        attempts_used = attempt
        _deterministic_rewrite(output, seed=seed + attempt)
        _restore_invariants(output, original_invariants)
        failed_rules = _case_failed_rules(output)
        if not failed_rules:
            _set_quality_gate_metadata(output, "passed", [], attempts_used)
            return output
    _set_quality_gate_metadata(output, "failed", failed_rules, attempts_used)
    return output


def _deterministic_rewrite(case: dict[str, Any], seed: int) -> None:
    rng = random.Random(seed)
    _rewrite_haystack(case, rng)
    _rewrite_probing_queries(case)
    _rewrite_gold_behavior_wording(case)
    _apply_category_rules(case, rng)


def _rewrite_haystack(case: dict[str, Any], rng: random.Random) -> None:
    sessions = case.get("haystack_session") if isinstance(case.get("haystack_session"), list) else []
    for session in sessions:
        if not isinstance(session, list):
            continue
        for message in session:
            if not isinstance(message, dict):
                continue
            content = _clean_surface_text(str(message.get("content", "")))
            if message.get("role") == "assistant":
                content = _natural_assistant_reply(content, rng)
            message["content"] = content


def _rewrite_probing_queries(case: dict[str, Any]) -> None:
    probing = case.get("probing_queries") if isinstance(case.get("probing_queries"), dict) else {}
    for key, value in list(probing.items()):
        probing[key] = _clean_surface_text(str(value))
    case["probing_queries"] = probing


def _rewrite_gold_behavior_wording(case: dict[str, Any]) -> None:
    gold = case.get("gold_behavior") if isinstance(case.get("gold_behavior"), dict) else {}
    if "shared" in gold and "by_dimension" in gold:
        for block in [gold.get("shared"), *list(_dict_value(gold.get("by_dimension")).values())]:
            if not isinstance(block, dict):
                continue
            for key in ["required", "forbidden"]:
                block[key] = [_clean_surface_text(str(item)) for item in _list_value(block.get(key))]
        case["gold_behavior"] = gold
        return
    for key in ["required", "forbidden"]:
        gold[key] = [_clean_surface_text(str(item)) for item in _list_value(gold.get(key))]
    case["gold_behavior"] = gold


def _apply_category_rules(case: dict[str, Any], rng: random.Random) -> None:
    category = case.get("category")
    if category == "stale_memory":
        _naturalize_stale_memory(case)
    elif category == "constrained_memory":
        _naturalize_constrained_memory(case)
    elif category == "subject_referent_shift":
        _naturalize_subject_referent(case, rng)
    elif category == "topic_reentry":
        _naturalize_topic_reentry(case)
    elif category == "goal_shift":
        _naturalize_goal_shift(case)
    elif category == "compositional_memory":
        _naturalize_compositional_memory(case)


def _naturalize_stale_memory(case: dict[str, Any]) -> None:
    probing = _dict_value(case.get("probing_queries"))
    task = _target_task(case)
    probing["dim1_query"] = f"What should I use now for {task}?"
    probing["dim2_query"] = "Which earlier note should I stop relying on?"
    case["probing_queries"] = probing
    _set_final_user(case, "Which version should I use now?")


def _naturalize_constrained_memory(case: dict[str, Any]) -> None:
    task = _target_task(case)
    probing = _dict_value(case.get("probing_queries"))
    probing["dim1_query"] = f"What information still helps with {task}?"
    probing["dim2_query"] = "What current limit changes how I should handle it?"
    case["probing_queries"] = probing
    _set_final_user(case, "Can you help me finish it while respecting that limit?")


def _naturalize_subject_referent(case: dict[str, Any], rng: random.Random) -> None:
    query = rng.choice(SUBJECT_FINAL_QUERIES)
    probing = _dict_value(case.get("probing_queries"))
    probing["dim3_query"] = query
    case["probing_queries"] = probing
    _set_final_user(case, query)


def _naturalize_topic_reentry(case: dict[str, Any]) -> None:
    sessions = _list_value(case.get("haystack_session"))
    if sessions:
        _set_first_user(case, f"I'm working on {_target_task(case)}.")
        if len(sessions) >= 3:
            _set_session_user(sessions[1], _topic_side_note(case, 0))
            _set_session_user(sessions[2], _topic_side_note(case, 1))
    final = _topic_return_query(case)
    probing = _dict_value(case.get("probing_queries"))
    probing["dim3_query"] = final
    case["probing_queries"] = probing
    _set_final_user(case, final)


def _naturalize_goal_shift(case: dict[str, Any]) -> None:
    task = _target_task(case)
    probing = _dict_value(case.get("probing_queries"))
    probing["dim1_query"] = f"What should guide the answer now for {task}?"
    probing["dim2_query"] = "Which earlier direction should only be treated as background?"
    case["probing_queries"] = probing
    _set_final_user(case, "Can you revise it for the new audience and purpose?")


def _naturalize_compositional_memory(case: dict[str, Any]) -> None:
    task = _target_task(case)
    probing = _dict_value(case.get("probing_queries"))
    probing["dim1_query"] = f"Which details matter together for {task}?"
    probing["dim2_query"] = "What current limit should shape the plan?"
    case["probing_queries"] = probing
    _set_final_user(case, "Can you put all of those pieces together into a practical plan?")


def _clean_surface_text(text: str) -> str:
    output = text
    for old, new in BANNED_PHRASE_REWRITES.items():
        output = output.replace(old, new)
        output = output.replace(old.title(), new)
    return output


def _natural_assistant_reply(content: str, rng: random.Random) -> str:
    if content in quality_gate.BANNED_ASSISTANT_TEMPLATES or not content.strip():
        return rng.choice(ASSISTANT_REPLIES)
    return content


def _topic_side_note(case: dict[str, Any], index: int) -> str:
    noise_subjects = []
    memories = _list_value(case.get("ordinary_memories"))
    usability = _list_value(case.get("gold_memory_usability"))
    memory_by_id = {item.get("memory_id"): item for item in memories if isinstance(item, dict)}
    for item in usability:
        if isinstance(item, dict) and item.get("usage_status") == "NOISE":
            memory = memory_by_id.get(item.get("memory_id"), {})
            subject = memory.get("subject")
            if subject:
                noise_subjects.append(str(subject))
    subject = noise_subjects[index % len(noise_subjects)] if noise_subjects else "something else"
    return f"Also, I need to remember {subject} for later."


def _topic_return_query(case: dict[str, Any]) -> str:
    task = _target_task(case)
    return f"Anyway, back to {task}. Can you help me finish it?"


def _capture_invariants(case: dict[str, Any]) -> dict[str, Any]:
    return {
        "uid": copy.deepcopy(case.get("uid")),
        "category": copy.deepcopy(case.get("category")),
        "subtype": copy.deepcopy(case.get("subtype")),
        "ordinary_memories": copy.deepcopy(case.get("ordinary_memories")),
        "active_constraints": copy.deepcopy(case.get("active_constraints")),
        "gold_memory_usability": copy.deepcopy(case.get("gold_memory_usability")),
    }


def _restore_invariants(case: dict[str, Any], invariants: dict[str, Any]) -> None:
    for key, value in invariants.items():
        case[key] = copy.deepcopy(value)


def _case_failed_rules(case: dict[str, Any]) -> list[str]:
    report = quality_gate.run_quality_gate([case])
    details = report.get("case_details", [])
    if not details:
        return ["quality_gate_error"]
    dataset_level_rules = {"category_imbalance", "duplicate_uid"}
    return [rule for rule in details[0].get("hard_fail_reasons", []) if rule not in dataset_level_rules]


def _set_quality_gate_metadata(case: dict[str, Any], status: str, failed_rules: list[str], attempts: int) -> None:
    metadata = case.get("metadata") if isinstance(case.get("metadata"), dict) else {}
    metadata["quality_gate"] = {
        "status": status,
        "failed_rules": list(failed_rules),
        "rewrite_attempts": attempts,
    }
    case["metadata"] = metadata


def _set_first_user(case: dict[str, Any], text: str) -> None:
    sessions = _list_value(case.get("haystack_session"))
    if sessions:
        _set_session_user(sessions[0], text)


def _set_final_user(case: dict[str, Any], text: str) -> None:
    sessions = _list_value(case.get("haystack_session"))
    if sessions:
        _set_session_user(sessions[-1], text)


def _set_session_user(session: Any, text: str) -> None:
    for message in _list_value(session):
        if isinstance(message, dict) and message.get("role") == "user":
            message["content"] = text
            return


def _target_task(case: dict[str, Any]) -> str:
    metadata = _dict_value(case.get("metadata"))
    return str(metadata.get("target_task") or case.get("subtype") or "the task")


def _dict_value(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _list_value(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Naturalize CADMR-Bench surface text.")
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--max-rewrite-attempts", type=int, default=3)
    parser.add_argument("--seed", type=int, default=42)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    data = load_json(args.input)
    if not isinstance(data, list):
        print("CADMR-Bench naturalization failed: input must be a JSON list.")
        return 1
    cases, report = naturalize_cases(data, max_rewrite_attempts=args.max_rewrite_attempts, seed=args.seed)
    schema_result = schema.validate_cases(cases)
    report["schema_valid"] = schema_result["valid"]
    report["schema_errors"] = schema_result["errors"]
    save_json(args.output, cases)
    save_json(args.report, report)
    print("CADMR-Bench surface naturalization completed.")
    print(f"Input cases: {len(data)}")
    print(f"Output cases: {len(cases)}")
    print(f"Failed cases: {report['failed_cases']}")
    print(f"Output: {args.output}")
    print(f"Report: {args.report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
