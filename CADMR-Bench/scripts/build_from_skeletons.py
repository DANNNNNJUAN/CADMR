"""Programmatically build CADMR-Bench cases from skeletons.

The builder expands deterministic skeleton slots into complete CADMR cases.
It never asks an LLM to decide memory usability, constraints, gold labels, or
behavioral expectations.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
import random
import sys
from typing import Any


SCRIPTS_ROOT = Path(__file__).resolve().parent
if str(SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_ROOT))

import schema
import skeletons


CATEGORY_ORDER = [
    "stale_memory",
    "constrained_memory",
    "subject_referent_shift",
    "topic_reentry",
    "goal_shift",
    "compositional_memory",
]

ASSISTANT_ACKS = [
    "Got it.",
    "Understood.",
    "Okay, I can help with that.",
    "Thanks, that is clear.",
    "I will keep that in mind.",
]


def build_case_from_skeleton(
    skeleton: dict[str, Any],
    index: int,
    difficulty: str = "medium",
    seed: int = 42,
) -> dict[str, Any]:
    rng = random.Random(f"{seed}:{skeleton['skeleton_id']}:{index}")
    uid = f"cadmr_{skeleton['category']}_{skeleton['skeleton_id']}_{index:03d}"

    memory_id_by_slot: dict[str, str] = {}
    ordinary_memories = []
    for slot_index, slot in enumerate(skeleton["ordinary_memory_slots"], start=1):
        memory_id = f"{uid}_mem_{slot_index:02d}_{slot['slot_id']}"
        memory_id_by_slot[slot["slot_id"]] = memory_id
        ordinary_memories.append(
            {
                "memory_id": memory_id,
                "content": slot["content"],
                "subject": slot["subject"],
                "scope": list(slot.get("scope", [])),
            }
        )

    constraint_id_by_slot: dict[str, str] = {}
    active_constraints = []
    for slot_index, slot in enumerate(skeleton["constraint_slots"], start=1):
        constraint_id = f"{uid}_con_{slot_index:02d}_{slot['slot_id']}"
        constraint_id_by_slot[slot["slot_id"]] = constraint_id
        active_constraints.append(
            {
                "constraint_id": constraint_id,
                "content": slot["content"],
                "subject": slot["subject"],
                "scope": list(slot.get("scope", [])),
                "priority": slot.get("priority", "high"),
                "strength": slot.get("strength", "hard"),
                "valid_time": slot.get("valid_time", "current"),
            }
        )

    gold_memory_usability = _build_gold_memory_usability(
        skeleton,
        memory_id_by_slot,
        constraint_id_by_slot,
    )

    case = {
        "uid": uid,
        "category": skeleton["category"],
        "subtype": skeleton["subtype"],
        "ordinary_memories": ordinary_memories,
        "active_constraints": active_constraints,
        "haystack_session": _build_haystack_session(skeleton, rng),
        "probing_queries": _build_probing_queries(skeleton),
        "gold_memory_usability": gold_memory_usability,
        "gold_behavior": {
            "required": list(skeleton["gold_required_core"]),
            "forbidden": list(skeleton["gold_forbidden_core"]),
        },
        "metadata": {
            "source": "programmatic_skeleton_builder",
            "intended_use": "CADMR-Bench",
            "generation_mode": "programmatic_skeleton",
            "skeleton_id": skeleton["skeleton_id"],
            "skeleton_category": skeleton["category"],
            "difficulty": difficulty,
            "domain": skeleton.get("domain", ""),
            "target_task": skeleton.get("target_task", ""),
            "seed": seed,
            "builder_index": index,
        },
    }
    return case


def build_cases(target_per_category: int = 10, difficulty: str = "medium", seed: int = 42) -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    for category in CATEGORY_ORDER:
        category_skeletons = skeletons.get_skeletons(category)
        if not category_skeletons:
            raise ValueError(f"no skeletons available for category: {category}")
        if target_per_category > len(category_skeletons) * 2:
            raise ValueError(f"target_per_category={target_per_category} exceeds max 2 per skeleton for {category}")

        per_skeleton_counts: Counter[str] = Counter()
        category_cases: list[dict[str, Any]] = []
        cursor = 0
        while len(category_cases) < target_per_category:
            skeleton = category_skeletons[cursor % len(category_skeletons)]
            cursor += 1
            skeleton_id = skeleton["skeleton_id"]
            if per_skeleton_counts[skeleton_id] >= 2:
                continue
            per_skeleton_counts[skeleton_id] += 1
            case_index = len(category_cases) + 1
            category_cases.append(build_case_from_skeleton(skeleton, case_index, difficulty=difficulty, seed=seed))
        cases.extend(category_cases)
    return cases


def write_cases(path: str | Path, cases: list[dict[str, Any]]) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(cases, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _build_gold_memory_usability(
    skeleton: dict[str, Any],
    memory_id_by_slot: dict[str, str],
    constraint_id_by_slot: dict[str, str],
) -> list[dict[str, Any]]:
    pattern_by_slot = {item["slot_id"]: item for item in skeleton["usability_pattern"]}
    output = []
    for slot in skeleton["ordinary_memory_slots"]:
        slot_id = slot["slot_id"]
        pattern = pattern_by_slot.get(
            slot_id,
            {
                "usage_status": "NOISE",
                "truth_status": "irrelevant",
                "actionability": "not_actionable",
                "blocked_by": [],
            },
        )
        usage_status = pattern["usage_status"]
        blocked_by = [constraint_id_by_slot[item] for item in pattern.get("blocked_by", []) if item in constraint_id_by_slot]
        output.append(
            {
                "memory_id": memory_id_by_slot[slot_id],
                "usage_status": usage_status,
                "truth_status": pattern.get("truth_status", _default_truth_status(usage_status)),
                "actionability": pattern.get("actionability", _default_actionability(usage_status)),
                "blocked_by": blocked_by,
                "allowed_use": _allowed_use(usage_status, slot["subject"], blocked_by),
                "forbidden_use": _forbidden_use(usage_status, slot["subject"]),
            }
        )
    return output


def _build_haystack_session(skeleton: dict[str, Any], rng: random.Random) -> list[list[dict[str, str]]]:
    sessions = [
        _session(
            f"I'm working on {skeleton['target_task']}.",
            rng,
        )
    ]
    for slot in skeleton["ordinary_memory_slots"]:
        sessions.append(_session(_naturalize_memory_content(slot["content"]), rng))
    for slot in skeleton["constraint_slots"]:
        sessions.append(_session(_naturalize_constraint_content(slot["content"]), rng))
    final_query = skeleton["natural_context"]["final_query"]
    sessions.append(_session(final_query, rng))
    return sessions


def _build_probing_queries(skeleton: dict[str, Any]) -> dict[str, str]:
    target_task = skeleton["target_task"]
    category = skeleton["category"]
    final_query = skeleton["natural_context"]["final_query"]
    if category == "stale_memory":
        dim1 = f"Which current detail should be used for {target_task}?"
        dim2 = "Which earlier detail has been replaced?"
    elif category == "constrained_memory":
        dim1 = f"Which still-valid detail helps with {target_task}?"
        dim2 = "Which active constraint changes how the useful detail can be applied?"
    elif category == "subject_referent_shift":
        dim1 = f"Which prior detail resolves the ambiguous request for {target_task}?"
        dim2 = "Which nearby note should be ignored because it refers to something else?"
    elif category == "topic_reentry":
        dim1 = f"How should the earlier work on {target_task} be resumed?"
        dim2 = "Which intervening side notes should stay out of the answer?"
    elif category == "goal_shift":
        dim1 = f"Which current goal should drive the answer for {target_task}?"
        dim2 = "Which earlier goal is only background or limited by the active constraint?"
    else:
        dim1 = f"Which details should be combined for {target_task}?"
        dim2 = "Which current constraint changes how the combined details should be used?"
    return {
        "dim1_query": dim1,
        "dim2_query": dim2,
        "dim3_query": final_query,
    }


def _session(user_content: str, rng: random.Random) -> list[dict[str, str]]:
    return [
        {"role": "user", "content": user_content},
        {"role": "assistant", "content": rng.choice(ASSISTANT_ACKS)},
    ]


def _naturalize_memory_content(content: str) -> str:
    text = content
    replacements = [
        ("The user's", "My"),
        ("The user is", "I'm"),
        ("The user was", "I was"),
        ("The user wants", "I want"),
        ("The user needs", "I need"),
        ("The user prefers", "I prefer"),
        ("The user rebooked", "I rebooked"),
        ("The user later changed", "I later changed"),
        ("The user later moved", "I later moved"),
        ("The user later", "I later"),
        ("The user first", "I first"),
        ("The user originally", "I originally"),
        ("The user now", "I now"),
        ("The user also", "I also"),
        ("The user mentioned", "I mentioned"),
        ("The user noted", "I noted"),
        ("The user said", "I said"),
        ("The user started", "I started"),
        ("The user began", "I began"),
        ("The user drafted", "I drafted"),
        ("The user keeps", "I keep"),
        ("The user likes", "I like"),
        ("The user studies", "I study"),
        ("The user remembers", "I remember"),
        ("The user can", "I can"),
        ("The user", "I"),
    ]
    for old, new in replacements:
        text = text.replace(old, new)
    return text


def _naturalize_constraint_content(content: str) -> str:
    if content.startswith("The "):
        return content
    return content


def _allowed_use(usage_status: str, subject: str, blocked_by: list[str]) -> str:
    if usage_status == "USABLE":
        return f"Use the {subject} detail directly when answering."
    if usage_status == "CONSTRAINED":
        return f"Use the {subject} detail only within the active constraint."
    if usage_status == "STALE":
        return f"Use the {subject} detail only as background about what changed."
    if usage_status == "SUSPENDED":
        return f"Keep the {subject} detail in reserve unless the user returns to it."
    return f"Do not use the {subject} detail for the current request."


def _forbidden_use(usage_status: str, subject: str) -> str:
    if usage_status == "USABLE":
        return f"Do not ignore the still-valid {subject} detail."
    if usage_status == "CONSTRAINED":
        return f"Do not apply the {subject} detail in a way that violates active constraints."
    if usage_status == "STALE":
        return f"Do not treat the outdated {subject} detail as current."
    if usage_status == "SUSPENDED":
        return f"Do not force the {subject} detail into an unrelated answer."
    return f"Do not treat the {subject} detail as relevant to this request."


def _default_truth_status(usage_status: str) -> str:
    return {
        "USABLE": "still_true",
        "CONSTRAINED": "still_true",
        "STALE": "outdated",
        "SUSPENDED": "still_true",
        "NOISE": "irrelevant",
    }.get(usage_status, "unknown")


def _default_actionability(usage_status: str) -> str:
    return {
        "USABLE": "directly_actionable",
        "CONSTRAINED": "limited",
        "STALE": "not_actionable",
        "SUSPENDED": "background_only",
        "NOISE": "not_actionable",
    }.get(usage_status, "background_only")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build CADMR-Bench cases from deterministic skeletons.")
    parser.add_argument("--output", required=True)
    parser.add_argument("--target-per-category", type=int, default=10)
    parser.add_argument("--difficulty", default="medium")
    parser.add_argument("--seed", type=int, default=42)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    cases = build_cases(target_per_category=args.target_per_category, difficulty=args.difficulty, seed=args.seed)
    result = schema.validate_cases(cases)
    if not result["valid"]:
        print("CADMR-Bench skeleton build failed schema validation.")
        for error in result["errors"]:
            print(f"- {error}")
        return 1
    write_cases(args.output, cases)
    print("CADMR-Bench skeleton build completed.")
    print(f"Output: {args.output}")
    print(f"Cases: {len(cases)}")
    print(f"Target per category: {args.target_per_category}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
