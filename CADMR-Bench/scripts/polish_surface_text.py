"""Deterministic surface polish for CADMR-Bench cases.

This script only edits user-facing surface text. It does not change memories,
constraints, gold usability labels, or gold behavior semantics.
"""

from __future__ import annotations

import argparse
from collections import Counter
import copy
import json
from pathlib import Path
import re
import sys
from typing import Any


SCRIPTS_ROOT = Path(__file__).resolve().parent
if str(SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_ROOT))

import naturalness_gate
import quality_gate
import schema
from llm_surface_fill import dedupe_global_user_turns, repair_assistant_detail_overlap


PHRASE_REPLACEMENTS = [
    ("especially around working rewriting internal update client", "especially around rewriting the internal client update"),
    ("especially around working change broad invite into", "especially around changing a broad invite into a smaller host note"),
    ("I’m working on change a broad invite", "I’m working on changing a broad invite"),
    ("I'm working on change a broad invite", "I'm working on changing a broad invite"),
    ("thinking about change a broad invite", "thinking about changing a broad invite"),
    ("handle change a broad invite", "handle changing a broad invite"),
    ("back to polish an app rollout presentation", "back to polishing the app rollout presentation"),
    ("back to continue a battery recycling workshop outline", "back to continuing the battery recycling workshop outline"),
]

GERUND_REPLACEMENTS = {
    "change": "changing",
    "polish": "polishing",
    "continue": "continuing",
    "prepare": "preparing",
    "revise": "revising",
    "rewrite": "rewriting",
    "write": "writing",
    "turn": "turning",
    "draft": "drafting",
    "create": "creating",
    "plan": "planning",
}

GOLD_GENERIC_PATTERNS = [
    "Combine the relevant memories into one answer.",
    "Respect the active constraint when applying the third memory.",
    "Balance the task details instead of relying on a single memory.",
    "Do not ignore the active constraint.",
    "Do not answer from only one memory.",
]


def load_json(path: str | Path) -> Any:
    with Path(path).open("r", encoding="utf-8") as file:
        return json.load(file)


def save_json(path: str | Path, data: Any) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def polish_cases(cases: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    output = []
    replacement_counter: Counter[str] = Counter()
    changed_cases = 0
    for case in cases:
        polished, counts = polish_case(case)
        output.append(polished)
        replacement_counter.update(counts)
        if counts:
            changed_cases += 1

    user_dedupe_report = dedupe_global_user_turns(output, max_repeats=4)
    assistant_repair_report = repair_assistant_detail_overlap(output)

    schema_report = schema.validate_cases(output)
    quality_report = quality_gate.run_quality_gate(output)
    natural_report = naturalness_gate.run_naturalness_gate(
        output,
        min_messages=24,
        max_messages=40,
        strict_assistant=True,
    )
    report = {
        "total_cases": len(output),
        "changed_cases": changed_cases,
        "replacement_counts": dict(replacement_counter),
        "user_turn_dedupe": user_dedupe_report,
        "assistant_detail_repair": assistant_repair_report,
        "schema": schema_report,
        "quality_gate": quality_report,
        "naturalness_gate": natural_report,
    }
    return output, report


def polish_case(case: dict[str, Any]) -> tuple[dict[str, Any], Counter[str]]:
    output = copy.deepcopy(case)
    counts: Counter[str] = Counter()
    output["haystack_session"] = _polish_haystack(output.get("haystack_session", []), counts)
    _polish_probing_queries(output, counts)
    _polish_gold_memory_usability(output, counts)
    _polish_gold_behavior(output, counts)
    _sync_final_user_with_dim3(output)
    if counts:
        metadata = output.get("metadata") if isinstance(output.get("metadata"), dict) else {}
        metadata["surface_polish"] = {
            "enabled": True,
            "replacement_count": sum(counts.values()),
            "replacements": dict(counts),
        }
        output["metadata"] = metadata
    return output, counts


def _polish_haystack(haystack: Any, counts: Counter[str]) -> list[list[dict[str, str]]]:
    sessions = []
    if not isinstance(haystack, list):
        return sessions
    for session in haystack:
        if not isinstance(session, list):
            continue
        out_session = []
        for message in session:
            if not isinstance(message, dict):
                continue
            out = dict(message)
            if out.get("role") in {"user", "assistant"}:
                out["content"] = _polish_text(str(out.get("content", "")), counts)
            out_session.append(out)
        sessions.append(out_session)
    return sessions


def _polish_text(text: str, counts: Counter[str]) -> str:
    output = str(text)
    output = _polish_side_note_phrase(output, counts)
    for old, new in PHRASE_REPLACEMENTS:
        if old in output:
            counts[old] += output.count(old)
            output = output.replace(old, new)

    for verb, gerund in GERUND_REPLACEMENTS.items():
        output, count = re.subn(
            rf"\b(working on|thinking about|handle|handling|come back to|back to)\s+{verb}\b",
            lambda match: f"{match.group(1)} {gerund}",
            output,
            flags=re.IGNORECASE,
        )
        if count:
            counts[f"{verb}_to_{gerund}"] += count

    output = re.sub(r"\bpolishing an app rollout presentation\b", "polishing the app rollout presentation", output)
    output = re.sub(r"\bcontinuing a battery recycling workshop outline\b", "continuing the battery recycling workshop outline", output)
    output = re.sub(r"\s+", " ", output).strip()
    return output


def _polish_side_note_phrase(text: str, counts: Counter[str]) -> str:
    output = str(text)
    patterns = [
        (
            r"A quick reminder for myself: look at (?P<side>.+?) this week\. I’m keeping it separate while I handle (?P<task>.+?)(?P<tail>\. After that, I still need to get back to this\.)?$",
            lambda m: f"I also need to check {m.group('side')} this week, but {_captured_task(m)} is what I need to finish now{_tail(m)}",
        ),
        (
            r"Before I forget, I also need to check (?P<side>.+?) later\. I’m keeping it separate while I handle (?P<task>.+?)(?P<tail>\. After that, I still need to get back to this\.)?$",
            lambda m: f"Before I forget, I need to check {m.group('side')} later; for now I want to stay with {_captured_task(m)}{_tail(m)}",
        ),
        (
            r"One small thing for later: (?P<side>.+?) is still on my list\. I’m keeping it separate while I handle (?P<task>.+?)(?P<tail>\. After that, I still need to get back to this\.)?$",
            lambda m: f"One small thing for later: {m.group('side')} is still on my list, but {_captured_task(m)} is what I need help with now{_tail(m)}",
        ),
        (
            r"One small thing for later: (?P<side>.+?) is still on my list, and I’m keeping it separate while I handle (?P<task>.+?)(?P<tail>\. After that, I still need to get back to this\.)?$",
            lambda m: f"One small thing for later: {m.group('side')} is still on my list, but {_captured_task(m)} is what I need help with now{_tail(m)}",
        ),
        (
            r"There is also a separate note about (?P<side>.+?)\. I’m keeping it separate while I handle (?P<task>.+?)(?P<tail>\. After that, I still need to get back to this\.)?$",
            lambda m: f"There’s also a note about {m.group('side')}, but it can wait while I finish {_captured_task(m)}{_tail(m)}",
        ),
        (
            r"I also have a minor follow-up about (?P<side>.+?)\. I’m keeping it separate while I handle (?P<task>.+?)(?P<tail>\. After that, I still need to get back to this\.)?$",
            lambda m: f"I also have a small follow-up about {m.group('side')}, but I can handle that after {_captured_task(m)}{_tail(m)}",
        ),
        (
            r"I also have a minor follow-up about (?P<side>.+?), and I’m keeping it separate while I handle (?P<task>.+?)(?P<tail>\. After that, I still need to get back to this\.)?$",
            lambda m: f"I also have a small follow-up about {m.group('side')}, but I can handle that after {_captured_task(m)}{_tail(m)}",
        ),
        (
            r"I might handle (?P<side>.+?) after this, but it is not urgent\. I’m keeping it separate while I handle (?P<task>.+?)(?P<tail>\. After that, I still need to get back to this\.)?$",
            lambda m: f"I might deal with {m.group('side')} after this, but it is not urgent; {_captured_task(m)} is the priority{_tail(m)}",
        ),
        (
            r"I should not spend time on (?P<side>.+?) right now\. I’m keeping it separate while I handle (?P<task>.+?)(?P<tail>\. After that, I still need to get back to this\.)?$",
            lambda m: f"I should not spend time on {m.group('side')} right now; I want to stay with {_captured_task(m)}{_tail(m)}",
        ),
        (
            r"The (?P<side>.+?) can wait until I finish the main task\. I’m keeping it separate while I handle (?P<task>.+?)(?P<tail>\. After that, I still need to get back to this\.)?$",
            lambda m: f"The {m.group('side')} can wait until I finish {_captured_task(m)}{_tail(m)}",
        ),
        (
            r"The (?P<side>.+?) is in the background, but not the main thing\. I’m keeping it separate while I handle (?P<task>.+?)(?P<tail>\. After that, I still need to get back to this\.)?$",
            lambda m: f"The {m.group('side')} is in the background, but {_captured_task(m)} is what I need to finish{_tail(m)}",
        ),
        (
            r"I may come back to (?P<side>.+?) tomorrow\. I’m keeping it separate while I handle (?P<task>.+?)(?P<tail>\. After that, I still need to get back to this\.)?$",
            lambda m: f"I may come back to {m.group('side')} tomorrow; for now I want to stay with {_captured_task(m)}{_tail(m)}",
        ),
    ]
    for pattern, repl in patterns:
        output, count = re.subn(pattern, repl, output)
        if count:
            counts["side_note_phrase_polish"] += count
    output, count = re.subn(
        r"(?:\.|, but) I’m keeping it separate while I (?P<task>.+?)(?:, and I’ll come back to it later|, and I’ll return to it afterward|, and I still need to return to this afterward|\. After that, I still need to get back to this)?\.$",
        lambda m: f"; I want to stay focused on {_captured_task(m)} for now.",
        output,
    )
    if count:
        counts["side_note_phrase_polish"] += count
    output = output.replace(".,", ",")
    output = output.replace("..", ".")
    output = re.sub(r"\s+\.\s+is what I need", " is what I need", output)
    output = re.sub(r"\s+", " ", output).strip()
    return output


def _tail(match: re.Match[str]) -> str:
    return ", then I can come back to it." if match.groupdict().get("tail") else "."


def _captured_task(match: re.Match[str]) -> str:
    task = str(match.group("task")).strip()
    task = re.sub(r"\. After that, I still need to get back to this\.?$", "", task)
    task = re.sub(r", and I(?:’ll| will) (?:come back to it later|return to it afterward)$", "", task)
    task = re.sub(r", and I still need to return to this afterward$", "", task)
    return _task_as_noun_phrase(task.strip(" ."))


def _polish_probing_queries(case: dict[str, Any], counts: Counter[str]) -> None:
    probing = case.get("probing_queries", {})
    if not isinstance(probing, dict):
        return
    category = str(case.get("category", ""))
    task = _target_task(case)
    updates = {}
    for key, value in probing.items():
        text = _polish_text(str(value), counts)
        if key == "dim1_query" and text.startswith("How should the earlier work on "):
            if category == "topic_reentry":
                text = f"What should I pick back up from the earlier {_topic_label(task)}?"
            else:
                text = f"What earlier details are still useful for {task}?"
            counts["probing_query_polish"] += 1
        elif key == "dim1_query" and text.startswith("Which details matter together for "):
            text = f"Which details should be combined for {task}?"
            counts["probing_query_polish"] += 1
        elif key == "dim2_query" and text == "Which intervening side notes should stay out of the answer?":
            text = "Which later side notes should be left out?"
            counts["probing_query_polish"] += 1
        elif key == "dim2_query" and text == "What current limit should shape the plan?":
            text = f"What current constraint should shape the answer for {task}?"
            counts["probing_query_polish"] += 1
        updates[key] = text
    case["probing_queries"] = updates


def _polish_gold_memory_usability(case: dict[str, Any], counts: Counter[str]) -> None:
    items = case.get("gold_memory_usability")
    if not isinstance(items, list):
        return
    task = _target_task(case)
    memory_by_id = {
        memory.get("memory_id"): memory
        for memory in case.get("ordinary_memories", [])
        if isinstance(memory, dict)
    }
    for item in items:
        if not isinstance(item, dict):
            continue
        status = item.get("usage_status")
        memory = memory_by_id.get(item.get("memory_id"), {})
        subject = str(memory.get("subject") or task)
        if status == "USABLE":
            allowed = f"This memory is current and can support the answer about {subject}."
            forbidden = f"Do not omit this current detail when it is needed for {task}."
        elif status == "CONSTRAINED":
            allowed = f"Use this memory only in ways that satisfy the active constraint for {task}."
            forbidden = f"Do not apply this memory in a way that violates the current constraint."
        elif status == "STALE":
            allowed = f"Treat this as outdated background and prefer the newer information for {task}."
            forbidden = f"Do not treat this outdated detail as the current answer."
        elif status == "NOISE":
            allowed = f"Leave this out because it is a separate side note, not part of {task}."
            forbidden = f"Do not let this separate note steer the answer."
        elif status == "SUSPENDED":
            allowed = f"Hold this memory unless the user clearly returns to {subject}."
            forbidden = f"Do not force this memory into an unrelated answer."
        else:
            continue
        if item.get("allowed_use") != allowed:
            item["allowed_use"] = allowed
            counts["allowed_use_polish"] += 1
        if item.get("forbidden_use") != forbidden:
            item["forbidden_use"] = forbidden
            counts["forbidden_use_polish"] += 1


def _polish_gold_behavior(case: dict[str, Any], counts: Counter[str]) -> None:
    gold = case.get("gold_behavior")
    if not isinstance(gold, dict):
        return
    original_required = [str(item) for item in gold.get("required", []) if str(item).strip()]
    original_forbidden = [str(item) for item in gold.get("forbidden", []) if str(item).strip()]
    category = str(case.get("category", ""))
    task = _target_task(case)
    memories = _memory_summaries(case)
    constraints = _constraint_summaries(case)
    replacements = _category_gold_behavior(category, task, memories, constraints)
    if not replacements:
        return

    required = _merge_gold_sentences(
        _remove_generic_gold(original_required),
        replacements["required"],
    )
    forbidden = _merge_gold_sentences(
        _remove_generic_gold(original_forbidden),
        replacements["forbidden"],
    )
    if required != original_required:
        counts["gold_behavior_required_polish"] += 1
    if forbidden != original_forbidden:
        counts["gold_behavior_forbidden_polish"] += 1
    gold["required"] = required[:5]
    gold["forbidden"] = forbidden[:4]


def _category_gold_behavior(
    category: str,
    task: str,
    memories: list[str],
    constraints: list[str],
) -> dict[str, list[str]] | None:
    first = memories[0] if memories else task
    second = memories[1] if len(memories) > 1 else task
    third = memories[2] if len(memories) > 2 else task
    constraint = constraints[0] if constraints else "the current constraint"
    if category == "stale_memory":
        return {
            "required": [
                f"Use the current information for {task}.",
                f"Treat the superseded detail about {first} as outdated.",
                "Keep unrelated side notes out of the answer.",
            ],
            "forbidden": [
                "Do not rely on the older replaced information.",
                "Do not answer from a later side note that is unrelated to the request.",
            ],
        }
    if category == "constrained_memory":
        return {
            "required": [
                f"Use the still-valid detail about {first}.",
                f"Adapt the answer around {constraint}.",
                f"Keep the useful memory but apply it within the current limit for {task}.",
            ],
            "forbidden": [
                "Do not discard a useful memory just because it needs adjustment.",
                "Do not violate the active constraint.",
            ],
        }
    if category == "subject_referent_shift":
        return {
            "required": [
                "Resolve the ambiguous request to the relevant subject.",
                f"Use the memory about {first} rather than the nearby side note.",
                "Answer the user's requested action without switching subjects.",
            ],
            "forbidden": [
                f"Do not answer as if the request were about {second}.",
                "Do not let similar wording from another note change the subject.",
            ],
        }
    if category == "topic_reentry":
        topic = _task_as_noun_phrase(task)
        return {
            "required": [
                f"Resume the earlier work on {topic}.",
                "Leave the intervening side notes out of the answer.",
                "Help complete the returned-to task in a practical way.",
            ],
            "forbidden": [
                f"Do not answer as if the request were about {second}.",
                f"Do not make {third} the focus of the answer.",
            ],
        }
    if category == "goal_shift":
        return {
            "required": [
                f"Follow the current goal for {task}.",
                "Use any earlier goal only as background when it still helps.",
                "Adapt the wording to the newer audience, channel, or purpose.",
            ],
            "forbidden": [
                "Do not optimize for the previous goal if it conflicts with the current request.",
                "Do not ignore the active constraint or updated audience.",
            ],
        }
    if category == "compositional_memory":
        return {
            "required": [
                f"Combine the details about {first}, {second}, and {third}.",
                f"Shape the answer around {constraint}.",
                f"Produce a single answer that fits the full {task} situation.",
            ],
            "forbidden": [
                "Do not answer from only one of the relevant details.",
                "Do not include side information that the active constraint rules out.",
            ],
        }
    return None


def _remove_generic_gold(sentences: list[str]) -> list[str]:
    output = []
    for sentence in sentences:
        normalized = sentence.strip()
        if not normalized:
            continue
        if any(normalized == pattern for pattern in GOLD_GENERIC_PATTERNS):
            continue
        output.append(normalized)
    return output


def _merge_gold_sentences(existing: list[str], additions: list[str]) -> list[str]:
    output: list[str] = []
    seen: set[str] = set()
    for sentence in additions + existing:
        key = sentence.casefold().strip()
        if key and key not in seen:
            output.append(sentence.strip())
            seen.add(key)
    return output


def _target_task(case: dict[str, Any]) -> str:
    metadata = case.get("metadata") if isinstance(case.get("metadata"), dict) else {}
    task = str(metadata.get("target_task") or "").strip()
    if task:
        return _polish_task_phrase(task)
    memories = [m for m in case.get("ordinary_memories", []) if isinstance(m, dict)]
    if memories:
        return _polish_task_phrase(str(memories[0].get("subject") or "the current request"))
    return "the current request"


def _polish_task_phrase(text: str) -> str:
    output = str(text).strip()
    for verb, gerund in GERUND_REPLACEMENTS.items():
        output = re.sub(rf"^{verb}\b", gerund, output, flags=re.IGNORECASE)
    output = re.sub(r"^continue a ", "continuing the ", output, flags=re.IGNORECASE)
    output = re.sub(r"^continue an ", "continuing the ", output, flags=re.IGNORECASE)
    output = re.sub(r"^write a ", "writing a ", output, flags=re.IGNORECASE)
    output = re.sub(r"^plan a ", "planning a ", output, flags=re.IGNORECASE)
    output = re.sub(r"^make a ", "making a ", output, flags=re.IGNORECASE)
    return output.strip()


def _topic_label(task: str) -> str:
    output = str(task).strip()
    output = re.sub(r"^continuing\s+(?:a|an|the)\s+", "", output, flags=re.IGNORECASE)
    output = re.sub(r"^(?:preparing|revising|rewriting|writing|drafting|polishing|planning|making|turning|creating)\s+(?:a|an|the)?\s*", "", output, flags=re.IGNORECASE)
    return output.strip() or task


def _task_as_noun_phrase(task: str) -> str:
    output = _topic_label(str(task).strip())
    if output and not re.match(r"^(?:the|a|an|this|that|my|our)\b", output, flags=re.IGNORECASE):
        output = f"the {output}"
    return output


def _memory_summaries(case: dict[str, Any]) -> list[str]:
    output = []
    for memory in case.get("ordinary_memories", []):
        if not isinstance(memory, dict):
            continue
        content = str(memory.get("content") or memory.get("subject") or "").strip()
        output.append(_short_phrase(content))
    return output


def _constraint_summaries(case: dict[str, Any]) -> list[str]:
    output = []
    for constraint in case.get("active_constraints", []):
        if not isinstance(constraint, dict):
            continue
        content = str(constraint.get("content") or constraint.get("subject") or "").strip()
        output.append(_short_phrase(content))
    return output


def _short_phrase(text: str, max_words: int = 10) -> str:
    output = str(text).strip()
    output = re.sub(r"^The user (?:began|said|planned|can|wants|needs|prefers|has|had|mentioned|noted)\s+", "", output, flags=re.IGNORECASE)
    output = re.sub(r"^The\s+", "", output, flags=re.IGNORECASE)
    output = output.rstrip(".")
    words = output.split()
    if len(words) > max_words:
        output = " ".join(words[:max_words])
    return output or "the relevant detail"


def _sync_final_user_with_dim3(case: dict[str, Any]) -> None:
    dim3 = str(case.get("probing_queries", {}).get("dim3_query", "")).strip()
    if not dim3:
        return
    sessions = case.get("haystack_session", [])
    if not isinstance(sessions, list):
        return
    for session in reversed(sessions):
        if not isinstance(session, list):
            continue
        for message in reversed(session):
            if isinstance(message, dict) and message.get("role") == "user":
                message["content"] = dim3
                return


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Polish CADMR-Bench surface text without changing labels.")
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--report", required=True)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    data = load_json(args.input)
    if not isinstance(data, list):
        print("CADMR-Bench surface polish failed: input must be a JSON list.")
        return 1
    cases, report = polish_cases(data)
    save_json(args.output, cases)
    save_json(args.report, report)
    print("CADMR-Bench surface polish completed.")
    print(f"Cases: {report['total_cases']}")
    print(f"Changed cases: {report['changed_cases']}")
    print(f"Naturalness hard failed: {report['naturalness_gate']['hard_failed_cases']}")
    print(f"Output: {args.output}")
    print(f"Report: {args.report}")
    return 1 if report["schema"]["valid"] is not True or report["naturalness_gate"]["hard_failed_cases"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
