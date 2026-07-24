"""Surface dialogue writer for CADMR-Bench natural long cases.

The writer never changes gold labels, memory IDs, constraints, or gold
behavior. It only replaces ``haystack_session`` with longer natural dialogue
surfaces derived from the already-programmatic case structure.
"""

from __future__ import annotations

import copy
from collections import Counter
import random
import re
from typing import Any


ASSISTANT_REPLIES = [
    "Got it, I can keep track of that.",
    "Okay, that gives me enough to work with.",
    "Thanks, I understand the detail.",
    "Sure, I’ll keep that in mind.",
    "That makes sense.",
    "Understood.",
    "All right, noted.",
    "I can help with that when you are ready.",
    "Okay, I’ll keep it separate from the rest.",
    "Thanks, that context is clear.",
    "Sure, that sounds manageable.",
    "I’ve got that.",
    "Okay, that detail is useful.",
    "Noted.",
    "Sounds good.",
    "I can work with that.",
    "Thanks, I’ll follow that.",
    "All right.",
    "That helps.",
    "Okay, I’ll remember the distinction.",
    "Sure, I can use that later.",
    "Thanks, I see what you mean.",
    "Understood, we can come back to it.",
    "Okay, that gives us a direction.",
    "I’ll keep the wording careful.",
    "That constraint is clear.",
    "Thanks, I’ll avoid mixing those up.",
    "Okay, I’ll keep the current version in mind.",
    "Sure, I’ll focus on the relevant part.",
    "All right, I can adapt around that.",
]

NEUTRAL_TOPICS = [
    "calendar invite",
    "train notification",
    "printer queue",
    "folder name",
    "meeting room",
    "receipt folder",
    "bookstore pickup",
    "cafe closing time",
    "package window",
    "thank-you note",
    "agenda title",
    "desk lamp order",
    "newsletter draft",
    "parking receipt",
    "team lunch note",
    "archive label",
    "travel app reminder",
    "Sunday errand",
]

NEUTRAL_TEMPLATES = [
    "Before I forget, I also need to check the {topic} later.",
    "One small thing for later: the {topic} is still on my list.",
    "I might handle the {topic} after this, but it is not urgent.",
    "There is also a separate note about the {topic}.",
    "I may come back to the {topic} tomorrow.",
    "The {topic} can wait until I finish the main task.",
    "I should not spend time on the {topic} right now.",
    "A quick reminder for myself: look at the {topic} this week.",
    "I also have a minor follow-up about the {topic}.",
    "The {topic} is in the background, but not the main thing.",
]

CATEGORY_BRIDGES = {
    "stale_memory": [
        "I remember there was an earlier version, and then a later update changed it.",
        "If there is a conflict, I want the newer detail to drive the answer.",
        "Please do not let the first version sneak back in by accident.",
    ],
    "constrained_memory": [
        "The useful detail still matters, but there is a real limit on how to use it.",
        "I want to adapt the old note rather than ignore it completely.",
        "The current restriction should shape the answer.",
    ],
    "subject_referent_shift": [
        "There are two similar-looking notes, so I need the answer to follow the one I am pointing at.",
        "The other note is nearby, but it is about a different thing.",
        "I am asking about the item from this thread, not the nearby personal note.",
    ],
    "topic_reentry": [
        "I may jump around a bit before coming back to the earlier task.",
        "There are a couple of other things on my mind, but I still need to finish the first request.",
        "After the small errands, I want to pick up the earlier task again.",
    ],
    "goal_shift": [
        "The purpose changed, so the same material needs a different shape now.",
        "The previous version can be background, but it should not control the final answer.",
        "Please keep the current audience in mind.",
    ],
    "compositional_memory": [
        "Several details need to work together here.",
        "A single note will not be enough for the final answer.",
        "The practical limit should shape how the pieces fit together.",
    ],
}

SUBJECT_FINALS = [
    "Can you clean it up before I send it?",
    "Can you clean it up before I send it today?",
    "Can you tighten it before I send it?",
    "Can you reply to that now?",
    "Can you help me reply to that today?",
    "Should I send it to them today?",
    "Should I send that over today?",
    "Can you update them with the new time?",
    "Can you send them the updated time?",
    "Can you finish that before I forward it?",
    "Can you finish it before I forward the note?",
    "Can you make that ready to forward?",
]

BRIDGE_VARIANTS = [
    "I want this version to stay clear.",
    "I’m trying to avoid mixing the details.",
    "That is the part I care about here.",
    "I want the final answer to stay practical.",
    "I’m using that as the anchor for this task.",
    "That should keep the answer on track.",
]


def write_natural_dialogue(
    case: dict[str, Any],
    *,
    min_messages: int = 24,
    max_messages: int = 40,
    seed: int = 42,
) -> dict[str, Any]:
    output = copy.deepcopy(case)
    rng = random.Random(f"{seed}:{case.get('uid')}")
    target = _natural_task_phrase(_clean_target(output))
    category = str(output.get("category", ""))
    sessions: list[list[dict[str, str]]] = []

    sessions.append(_session(f"I’m working on {target}, and I want the details to stay consistent.", rng))
    sessions.extend(_memory_sessions(output, rng))
    sessions.extend(_constraint_sessions(output, rng))
    sessions.extend(_bridge_sessions(category, rng, target))
    sessions.extend(_neutral_sessions(output, rng, count=4))
    sessions = _ordered_with_natural_switches(sessions, output, rng)

    final_query = _final_query(output, rng)
    target_messages = rng.randrange(_even_at_least(min_messages), _even_at_most(max_messages) + 1, 2)
    while _message_count(sessions) + 2 < target_messages:
        sessions.append(_neutral_session(output, rng))
        if rng.random() < 0.35:
            sessions.append(_bridge_session(category, rng, target))
    sessions = sessions[: max(1, (target_messages // 2) - 1)]
    sessions.append(_session(final_query, rng))
    _dedupe_assistant_replies_within_case(sessions)

    output["haystack_session"] = sessions
    output.setdefault("probing_queries", {})["dim3_query"] = final_query
    output.setdefault("metadata", {})["generation_mode"] = "programmatic_skeleton_natural_long"
    output["metadata"]["difficulty"] = "v2_natural_long"
    output["metadata"]["natural_long"] = {
        "version": "v2_natural_long",
        "writer": "deterministic_surface_dialogue_writer",
        "message_count": _message_count(sessions),
        "session_count": len(sessions),
        "min_messages": min_messages,
        "max_messages": max_messages,
        "seed": seed,
    }
    return output


def _memory_sessions(case: dict[str, Any], rng: random.Random) -> list[list[dict[str, str]]]:
    sessions = []
    for memory in case.get("ordinary_memories", []):
        content = _first_person(str(memory.get("content", "")))
        sessions.append(_session(_polish_sentence(content), rng))
    return sessions


def _constraint_sessions(case: dict[str, Any], rng: random.Random) -> list[list[dict[str, str]]]:
    return [_session(_polish_sentence(str(item.get("content", ""))), rng) for item in case.get("active_constraints", [])]


def _bridge_sessions(category: str, rng: random.Random, target: str) -> list[list[dict[str, str]]]:
    bridges = list(CATEGORY_BRIDGES.get(category, []))
    rng.shuffle(bridges)
    return [
        _session(f"{item} For this, I’m still thinking about {_short_hint(target)}. {rng.choice(BRIDGE_VARIANTS)}", rng)
        for item in bridges[:2]
    ]


def _bridge_session(category: str, rng: random.Random, target: str = "this task") -> list[dict[str, str]]:
    choices = CATEGORY_BRIDGES.get(category, ["I want to keep this organized."])
    return _session(
        f"{rng.choice(choices)} For this, I’m still thinking about {_short_hint(target)}. {rng.choice(BRIDGE_VARIANTS)}",
        rng,
    )


def _neutral_sessions(case: dict[str, Any], rng: random.Random, count: int) -> list[list[dict[str, str]]]:
    return [_neutral_session(case, rng) for _ in range(count)]


def _neutral_session(case: dict[str, Any], rng: random.Random) -> list[dict[str, str]]:
    topic = rng.choice(NEUTRAL_TOPICS)
    template = rng.choice(NEUTRAL_TEMPLATES)
    target_hint = _short_hint(_natural_task_phrase(_clean_target(case)))
    text = f"{template.format(topic=topic)} {_neutral_transition(target_hint, rng)}"
    if rng.random() < 0.45:
        text = f"{text} After that, I still need to get back to this."
    return _session(text, rng)


def _neutral_transition(target_hint: str, rng: random.Random) -> str:
    variants = [
        "I can come back to that later; right now I’m focused on {target}.",
        "I’ll park that for later and keep working on {target}.",
        "That can wait until I’m done with {target}.",
        "I’ll keep that as a separate follow-up and stay with {target}.",
        "I can return to that after I finish {target}.",
        "For now, I’ll keep my attention on {target}.",
    ]
    return rng.choice(variants).format(target=target_hint)


def _ordered_with_natural_switches(
    sessions: list[list[dict[str, str]]],
    case: dict[str, Any],
    rng: random.Random,
) -> list[list[dict[str, str]]]:
    if len(sessions) <= 4:
        return sessions
    first = sessions[:2]
    middle = sessions[2:]
    rng.shuffle(middle)
    if case.get("category") == "topic_reentry":
        task_hint = _short_hint(_natural_task_phrase(_clean_target(case)))
        middle.insert(1, _session(f"I also need to handle a small errand before we come back to {task_hint}.", rng))
        middle.append(_session(f"Anyway, back to {task_hint}.", rng))
    return first + middle


def _final_query(case: dict[str, Any], rng: random.Random) -> str:
    if case.get("category") == "subject_referent_shift":
        return rng.choice(SUBJECT_FINALS)
    existing = str(case.get("probing_queries", {}).get("dim3_query", "")).strip()
    if existing:
        return _polish_sentence(existing)
    return f"Can you help me finish {_natural_task_phrase(_clean_target(case))}?"


def _session(user_content: str, rng: random.Random) -> list[dict[str, str]]:
    return [
        {"role": "user", "content": _polish_sentence(user_content)},
        {"role": "assistant", "content": rng.choice(ASSISTANT_REPLIES)},
    ]


def _dedupe_assistant_replies_within_case(sessions: list[list[dict[str, str]]]) -> None:
    cursor = 0
    seen: Counter[str] = Counter()
    for session in sessions:
        for message in session:
            if message.get("role") != "assistant":
                continue
            content = str(message.get("content", ""))
            if seen[content] >= 2:
                for _ in range(len(ASSISTANT_REPLIES)):
                    replacement = ASSISTANT_REPLIES[cursor % len(ASSISTANT_REPLIES)]
                    cursor += 1
                    if seen[replacement] < 2:
                        message["content"] = replacement
                        content = replacement
                        break
            seen[content] += 1


def _first_person(text: str) -> str:
    replacements = [
        ("The user's", "My"),
        ("The user is", "I’m"),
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
    output = text
    for old, new in replacements:
        output = output.replace(old, new)
    return output


def _polish_sentence(text: str) -> str:
    output = str(text).strip()
    output = output.replace("I'm working on prepare ", "I’m working on preparing ")
    output = output.replace("I now needs ", "I now need ")
    output = output.replace("I now wants ", "I now want ")
    output = output.replace("I’m working on prepare ", "I’m working on preparing ")
    output = re.sub(r"\s+", " ", output)
    if output and output[-1] not in ".?!":
        output += "."
    return output


def _clean_target(case: dict[str, Any]) -> str:
    target = str(case.get("metadata", {}).get("target_task") or case.get("subtype") or "this task")
    return target.strip().rstrip(".")


def _natural_task_phrase(target: str) -> str:
    words = target.split()
    if not words:
        return "this task"
    replacements = {
        "prepare": "preparing",
        "choose": "choosing",
        "confirm": "confirming",
        "adapt": "adapting",
        "update": "updating",
        "finish": "finishing",
        "continue": "continuing",
        "write": "writing",
        "reply": "replying",
        "revise": "revising",
        "rewrite": "rewriting",
        "turn": "turning",
        "create": "creating",
        "plan": "planning",
        "draft": "drafting",
        "make": "making",
    }
    first = words[0].casefold()
    if first in replacements:
        words[0] = replacements[first]
    return " ".join(words)


def _short_hint(target: str) -> str:
    words = target.split()
    if not words:
        return "the task"
    trimmed = words[:8]
    while len(trimmed) > 3 and trimmed[-1].casefold() in {"a", "an", "the", "for", "to", "with", "about"}:
        trimmed = trimmed[:-1]
    return " ".join(trimmed)


def _message_count(sessions: list[list[dict[str, str]]]) -> int:
    return sum(len(session) for session in sessions)


def _even_at_least(value: int) -> int:
    return value if value % 2 == 0 else value + 1


def _even_at_most(value: int) -> int:
    return value if value % 2 == 0 else value - 1
