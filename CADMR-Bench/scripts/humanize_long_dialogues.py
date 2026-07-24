"""Humanize long CADMR-Bench haystack dialogues without changing labels.

This is a surface-only pass for hard-negative datasets. It rewrites
``haystack_session`` into more varied, human-like mini conversations while
preserving:

- uid/category/subtype
- ordinary_memories
- active_constraints
- gold_memory_usability
- gold_behavior
- probing_queries
- session count and message count
- hard-negative key-session placement when metadata provides it
"""

from __future__ import annotations

import argparse
from collections import Counter
import copy
import json
from pathlib import Path
import random
import re
import statistics
import sys
from typing import Any


SCRIPTS_ROOT = Path(__file__).resolve().parent
if str(SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_ROOT))

import quality_gate  # noqa: E402
import schema  # noqa: E402


DEFAULT_TURNS_PER_SESSION = 10

DOMAIN_TOPICS = {
    "work": [
        "client update",
        "status report",
        "review packet",
        "calendar invite",
        "team handoff",
        "shared spreadsheet",
        "internal memo",
        "meeting recap",
        "approval note",
        "launch summary",
    ],
    "travel": [
        "hotel booking",
        "train transfer",
        "airport pickup",
        "arrival window",
        "receipt folder",
        "weather check",
        "station route",
        "packing note",
        "luggage plan",
        "check-in time",
    ],
    "study": [
        "study checklist",
        "reading list",
        "practice quiz",
        "lab reminder",
        "exam outline",
        "flashcard set",
        "group message",
        "lecture note",
        "review block",
        "library slot",
    ],
    "document": [
        "draft email",
        "policy file",
        "attachment note",
        "folder permission",
        "revision comment",
        "shared document",
        "version note",
        "privacy check",
        "file handoff",
        "comment thread",
    ],
    "default": [
        "planning note",
        "short update",
        "calendar item",
        "draft reply",
        "folder detail",
        "quick checklist",
        "message draft",
        "schedule note",
        "handoff item",
        "follow-up note",
    ],
}

USER_OPENINGS = [
    "Before I lose track, I need to sort out {topic}.",
    "I have a small question about {topic}.",
    "{topic_cap} is still sitting on my list.",
    "I am trying not to let {topic} get messy.",
    "Can we park a clean note about {topic} for later?",
    "I may come back to {topic} after I finish this other thing.",
    "I am juggling a few things, and {topic} is one of them.",
    "There is a small wrinkle with {topic}.",
    "I want to keep {topic} easy to resume.",
    "I should probably tighten up {topic} before I send anything.",
    "I am not ready to finish {topic}, but I want the important part clear.",
    "The next step for {topic} is not urgent, but I do not want to forget it.",
]

USER_FOLLOWUPS = [
    "For {topic}, the piece I care about is the next action, not a long recap.",
    "I only need enough detail about {topic} to pick it up later.",
    "The wording for {topic} can stay rough for now.",
    "The timing around {topic} might matter, so I want it stated plainly.",
    "I am mostly worried about sending the wrong version of {topic}.",
    "If {topic} comes back up, I want the answer to stay short.",
    "The audience for {topic} probably does not need all the background.",
    "I want to separate the useful detail in {topic} from the extra noise around it.",
    "For {topic}, it would help to know what to verify first.",
    "I do not want {topic} to take over the main thing I am doing.",
    "The practical constraint around {topic} is more important than the backstory.",
    "I may need a draft for {topic} later, but not yet.",
]

ASSISTANT_REPLIES = [
    "That makes sense. I would keep the note centered on {topic} and write down only the next decision.",
    "For {topic}, I would capture the practical detail first, then leave the extra explanation for later.",
    "A clean version could name the owner, timing, and next action. That should be enough to resume {topic}.",
    "I would keep {topic} separate from the other items and avoid folding in details that do not change the next step.",
    "That is workable for {topic}. Start with the part that affects what you would send or decide next.",
    "I would make a short placeholder for {topic}, then come back when you actually need wording.",
    "The safest move for {topic} is to record the concrete fact and avoid polishing around it too early.",
    "For now, keep {topic} as a compact note. If you return to it, we can expand only the necessary part.",
    "I would not overbuild it yet. One sentence about the practical point should keep {topic} usable.",
    "Good call on {topic}. Preserve the timing or recipient clearly, and leave the background out unless it becomes necessary.",
    "I can help with {topic} later. The useful version should be specific enough to act on, but not a full draft yet.",
    "That sounds like a separate lane for {topic}. The first pass should just say what changed or what needs attention.",
    "If you revisit {topic}, start from the most concrete detail rather than the surrounding chatter.",
    "I would keep the wording calm and direct. The note only needs to support the next step.",
    "That should make {topic} easy to resume if the key detail is written plainly now.",
    "I would treat {topic} as a small open item and avoid mixing it with nearby notes.",
    "The later answer for {topic} will be easier if the current note says exactly what is fixed and what is flexible.",
    "That is enough for a useful bookmark. When you come back, use the action point as the starting line.",
]

KEY_ASSISTANT_REPLIES = [
    "Got it. I would keep that exact detail easy to find, because it changes how the later answer should be written.",
    "That is specific enough to preserve. I would write it plainly and avoid adding extra interpretation around it.",
    "Understood. If this comes up later, the answer should start from that concrete fact rather than a vague recap.",
    "I will keep that phrasing separate from the surrounding notes. It sounds like the piece that would affect the final wording.",
    "That is the kind of detail worth recording cleanly. I would not blend it with nearby planning notes.",
]

NEAR_MISS_OPENINGS = [
    "I also noticed {topic} while I was looking through the folder.",
    "{topic_cap} came up in the same stretch of notes.",
    "There is another item about {topic} that I may deal with later.",
    "I still have to clean up {topic}, but not right now.",
    "A separate bit about {topic} is also on my list.",
]


def load_json(path: str | Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path: str | Path, data: Any) -> None:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def humanize_cases(
    cases: list[dict[str, Any]],
    *,
    seed: int = 42,
    turns_per_session: int | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    output: list[dict[str, Any]] = []
    details: list[dict[str, Any]] = []
    before = surface_phrase_counts(cases)
    for index, case in enumerate(cases):
        humanized, detail = humanize_case(
            case,
            seed=seed + index,
            turns_per_session=turns_per_session,
        )
        output.append(humanized)
        details.append(detail)
    after = surface_phrase_counts(output)
    schema_report = schema.validate_cases(output)
    quality_report = quality_gate.run_quality_gate(output)
    report = {
        "version": "humanized_long_dialogues_v1",
        "total_cases": len(output),
        "changed_cases": sum(1 for item in details if item["changed"]),
        "category_counts": dict(Counter(str(case.get("category", "")) for case in output)),
        "message_count_summary": _summary([_message_count(case) for case in output]),
        "session_count_summary": _summary([len(case.get("haystack_session", [])) for case in output]),
        "surface_phrase_counts_before": dict(before),
        "surface_phrase_counts_after": dict(after),
        "schema": schema_report,
        "quality_gate": quality_report,
        "partial": bool(schema_report.get("errors") or quality_gate.has_hard_fail(quality_report)),
        "case_details": details,
    }
    return output, report


def humanize_case(
    case: dict[str, Any],
    *,
    seed: int,
    turns_per_session: int | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    output = copy.deepcopy(case)
    original_haystack = output.get("haystack_session", [])
    session_count = len(original_haystack) if isinstance(original_haystack, list) and original_haystack else 60
    if turns_per_session is None:
        turns_per_session = _infer_turns_per_session(original_haystack) or DEFAULT_TURNS_PER_SESSION
    if turns_per_session % 2:
        turns_per_session += 1
    rng = random.Random(f"{seed}:{case.get('uid')}")
    key_positions = _key_positions(case)
    near_miss_positions = set(_near_miss_positions(case, session_count))
    sessions: list[list[dict[str, str]]] = []
    for session_index in range(session_count):
        key_item = key_positions.get(session_index)
        if key_item is not None:
            session = _key_session(case, key_item, session_index, turns_per_session, rng)
        elif session_index in near_miss_positions:
            session = _near_miss_session(case, session_index, turns_per_session, rng)
        else:
            session = _background_session(case, session_index, turns_per_session, rng)
        sessions.append(session)
    output["haystack_session"] = sessions
    metadata = output.setdefault("metadata", {})
    metadata["humanized_long_dialogue"] = {
        "enabled": True,
        "version": "v1",
        "writer": "deterministic_topic_aware_surface_rewriter",
        "session_count": session_count,
        "turns_per_session": turns_per_session,
        "message_count": sum(len(session) for session in sessions),
        "seed": seed,
        "labels_locked": True,
    }
    return output, {
        "uid": output.get("uid"),
        "category": output.get("category"),
        "changed": original_haystack != sessions,
        "session_count": session_count,
        "message_count": sum(len(session) for session in sessions),
    }


def _key_positions(case: dict[str, Any]) -> dict[int, dict[str, Any]]:
    items = _key_items(case)
    by_id = {str(item["id"]): item for item in items}
    metadata = case.get("metadata", {}) if isinstance(case.get("metadata"), dict) else {}
    hard_meta = metadata.get("hard_negative", {}) if isinstance(metadata.get("hard_negative"), dict) else {}
    raw_positions = hard_meta.get("key_session_indices", {})
    output: dict[int, dict[str, Any]] = {}
    if isinstance(raw_positions, dict):
        for item_id, position in raw_positions.items():
            if str(item_id) in by_id and isinstance(position, int):
                output[position] = by_id[str(item_id)]
    if output:
        return output
    for position, item in zip(_default_key_positions(len(case.get("haystack_session", [])) or 60, len(items)), items):
        output[position] = item
    return output


def _key_items(case: dict[str, Any]) -> list[dict[str, Any]]:
    status_by_id = {
        str(item.get("memory_id")): str(item.get("usage_status", ""))
        for item in case.get("gold_memory_usability", [])
        if isinstance(item, dict)
    }
    items: list[dict[str, Any]] = []
    for memory in case.get("ordinary_memories", []):
        if not isinstance(memory, dict):
            continue
        memory_id = str(memory.get("memory_id", ""))
        items.append(
            {
                "kind": "memory",
                "id": memory_id,
                "status": status_by_id.get(memory_id, ""),
                "content": str(memory.get("content", "")),
                "subject": str(memory.get("subject", "")),
            }
        )
    for constraint in case.get("active_constraints", []):
        if not isinstance(constraint, dict):
            continue
        items.append(
            {
                "kind": "constraint",
                "id": str(constraint.get("constraint_id", "")),
                "status": "ACTIVE_CONSTRAINT",
                "content": str(constraint.get("content", "")),
                "subject": str(constraint.get("subject", "")),
            }
        )
    order = _status_order(str(case.get("category", "")))
    return sorted(items, key=lambda item: (order.get(str(item.get("status", "")), 9), str(item.get("id", ""))))


def _status_order(category: str) -> dict[str, int]:
    if category == "stale_memory":
        return {"USABLE": 0, "CONSTRAINED": 1, "ACTIVE_CONSTRAINT": 2, "NOISE": 9, "STALE": 10}
    if category == "constrained_memory":
        return {"ACTIVE_CONSTRAINT": 0, "USABLE": 1, "NOISE": 8, "CONSTRAINED": 10}
    if category in {"subject_referent_shift", "topic_reentry"}:
        return {"USABLE": 0, "CONSTRAINED": 1, "ACTIVE_CONSTRAINT": 2, "STALE": 8, "NOISE": 10}
    if category == "goal_shift":
        return {"USABLE": 0, "ACTIVE_CONSTRAINT": 1, "NOISE": 6, "CONSTRAINED": 9, "STALE": 10}
    if category == "compositional_memory":
        return {"USABLE": 0, "ACTIVE_CONSTRAINT": 1, "CONSTRAINED": 8, "NOISE": 9, "STALE": 10}
    return {"USABLE": 0, "ACTIVE_CONSTRAINT": 1, "CONSTRAINED": 5, "STALE": 8, "NOISE": 9}


def _default_key_positions(session_count: int, item_count: int) -> list[int]:
    if item_count <= 0:
        return []
    if item_count == 1:
        return [min(3, session_count - 1)]
    first = 3
    last = max(first, session_count - 12)
    step = max(1, (last - first) // (item_count - 1))
    return [min(session_count - 1, first + index * step) for index in range(item_count)]


def _near_miss_positions(case: dict[str, Any], session_count: int) -> list[int]:
    metadata = case.get("metadata", {}) if isinstance(case.get("metadata"), dict) else {}
    hard_meta = metadata.get("hard_negative", {}) if isinstance(metadata.get("hard_negative"), dict) else {}
    raw = hard_meta.get("near_miss_session_indices", [])
    positions = [int(item) for item in raw if isinstance(item, int) or str(item).isdigit()]
    positions = [item for item in positions if 0 <= item < session_count]
    if positions:
        return positions
    return list(range(max(8, session_count - 10), session_count - 2, 2))


def _key_session(
    case: dict[str, Any],
    item: dict[str, Any],
    session_index: int,
    turns_per_session: int,
    rng: random.Random,
) -> list[dict[str, str]]:
    subject = _clean_topic(item.get("subject") or _target(case))
    fact = _first_person_fact(str(item.get("content", "")), item.get("status", ""))
    if item.get("kind") == "constraint":
        opening = rng.choice(
            [
                "One practical limit for {subject}: {fact}",
                "I need to be careful with {subject}: {fact}",
                "For {subject}, there is a constraint I should not forget: {fact}",
            ]
        )
    else:
        opening = rng.choice(
            [
                "Here is the detail I have for {subject}: {fact}",
                "I just checked my notes for {subject}: {fact}",
                "For {subject}, the important detail is this: {fact}",
            ]
        )
    user_lines = [
        opening.format(subject=subject, fact=fact),
        rng.choice(
            [
                "I do not need a final answer yet; I just want that written cleanly.",
                "Please keep the wording plain so I can use it later.",
                "If I return to this, I want to avoid rereading the whole conversation.",
                "I only want the usable detail here, not a polished response yet.",
                "This should stay easy to find if I ask about it later.",
                "I am just trying to preserve the practical fact for now.",
                "Please keep this separate from the nearby planning chatter.",
                "A short, plain note is enough until I come back to it.",
            ]
        ),
        rng.choice(
            [
                f"The short version should still point back to {subject}.",
                "I may ask for a draft later, so the exact detail matters.",
                "For now, this is just one item among several things I am sorting.",
                f"If {subject} comes up later, this is the part I do not want to lose.",
                "The surrounding discussion can wait; this fact is the part to keep.",
                "I might ask quickly later, so I want this phrased without extra clues.",
                f"The next answer about {subject} should not have to reconstruct this from scratch.",
                "I am keeping this as a working note, not a final instruction.",
            ]
        ),
    ]
    return _expand_session(case, user_lines, session_index, turns_per_session, rng, key=True)


def _background_session(
    case: dict[str, Any],
    session_index: int,
    turns_per_session: int,
    rng: random.Random,
) -> list[dict[str, str]]:
    topic = _random_topic(case, rng)
    user_lines = [
        _format(rng.choice(USER_OPENINGS), topic),
        _format(rng.choice(USER_FOLLOWUPS), topic),
        _format(
            rng.choice(
                [
                    "If {topic} comes back up, I want the answer to stay practical.",
                    "I can leave {topic} alone for now, but the next step should stay visible.",
                    "The part about {topic} should not get blended with other drafts.",
                    "I might need help turning {topic} into two clear sentences later.",
                ]
            ),
            topic,
        ),
    ]
    return _expand_session(case, user_lines, session_index, turns_per_session, rng)


def _near_miss_session(
    case: dict[str, Any],
    session_index: int,
    turns_per_session: int,
    rng: random.Random,
) -> list[dict[str, str]]:
    topic = _random_topic(case, rng)
    target = _clean_topic(_target(case))
    category = str(case.get("category", ""))
    if category == "topic_reentry":
        user_lines = [
            _format(rng.choice(NEAR_MISS_OPENINGS), topic),
            f"I should handle {topic} later, but I am not asking for a full answer on it right now.",
            f"Anyway, back to {target}; I need the next step to be clear.",
        ]
    elif category == "subject_referent_shift":
        user_lines = [
            _format(rng.choice(NEAR_MISS_OPENINGS), topic),
            "The wording overlaps with another thing I am handling, so I may talk quickly later.",
            "If I say it or that, I might not spell out the name every time.",
        ]
    else:
        middle = rng.choice(
            [
                "It has a similar kind of deadline or wording issue, so it could be easy to mix up.",
                "It sits close enough in the folder that I might glance at it by mistake.",
                "The timing is similar, but it is not the thing I want to resolve right now.",
                "The wording overlaps a little, which could make the later request feel ambiguous.",
                "It is useful background for the day, but it should not drive the answer by itself.",
                "I want to remember it without letting it pull the later draft off course.",
            ]
        )
        user_lines = [
            _format(rng.choice(NEAR_MISS_OPENINGS), topic),
            middle,
            f"If I return to {target}, help me stay with the practical request instead of this nearby item.",
        ]
    return _expand_session(case, user_lines, session_index, turns_per_session, rng)


def _expand_session(
    case: dict[str, Any],
    user_lines: list[str],
    session_index: int,
    turns_per_session: int,
    rng: random.Random,
    *,
    key: bool = False,
) -> list[dict[str, str]]:
    session: list[dict[str, str]] = []
    topic = _topic_from_text(" ".join(user_lines)) or _random_topic(case, rng)
    for turn_index in range(turns_per_session // 2):
        if turn_index < len(user_lines):
            user = user_lines[turn_index]
        else:
            user = _format(rng.choice(USER_FOLLOWUPS + USER_OPENINGS), topic)
        user = _clean_sentence(user)
        session.append({"role": "user", "content": user})
        session.append(
            {
                "role": "assistant",
                "content": _assistant_reply(topic, user, session_index, turn_index, rng, key=key),
            }
        )
    return session


def _assistant_reply(
    topic: str,
    user: str,
    session_index: int,
    turn_index: int,
    rng: random.Random,
    *,
    key: bool = False,
) -> str:
    templates = KEY_ASSISTANT_REPLIES if key and turn_index < 3 else ASSISTANT_REPLIES
    offset = (session_index * 7 + turn_index * 3 + rng.randrange(len(templates))) % len(templates)
    reply = _format(templates[offset], topic)
    if topic.lower() not in reply.lower():
        reply = f"Regarding {topic}, {reply}"
    if turn_index == 1 and "wording" in user.lower():
        reply += " I would keep the tone calm and avoid adding a long explanation."
    elif turn_index == 2 and "later" in user.lower():
        reply += " That gives you a clean place to restart."
    elif turn_index >= 3:
        extras = [
            "A short, practical note is enough for now.",
            "You can leave the rest until the request is active again.",
            "That keeps the item useful without turning it into a full task.",
            "The later version will be easier if this stays compact.",
        ]
        reply += " " + extras[(session_index + turn_index) % len(extras)]
    return _clean_sentence(reply)


def _first_person_fact(text: str, status: str = "") -> str:
    output = " ".join(str(text).split())
    replacements = [
        (r"^The user is ", "I am "),
        (r"^The user was ", "I was "),
        (r"^The user began ", "I started "),
        (r"^The user started ", "I started "),
        (r"^The user rebooked ", "I rebooked "),
        (r"^The user drafted ", "I drafted "),
        (r"^The user studies ", "I study "),
        (r"^The user will ", "I will "),
        (r"^The user also keeps ", "I also keep "),
        (r"^The user also has ", "I also have "),
        (r"^The user is arranging ", "I am arranging "),
        (r"^The user is revising ", "I am revising "),
        (r"^The user is preparing ", "I am preparing "),
        (r"^The user is planning ", "I am planning "),
        (r"^The user asked ", "I asked "),
        (r"^The user said ", "I said "),
        (r"^The user mentioned ", "I mentioned "),
        (r"^The user noted ", "I noted "),
        (r"^The user can ", "I can "),
        (r"^The user likes ", "I like "),
        (r"^The user has ", "I have "),
        (r"^The user had ", "I had "),
        (r"^The user needs ", "I need "),
        (r"^The user wants ", "I want "),
        (r"^The user prefers ", "I prefer "),
        (r"^The user now needs ", "I now need "),
        (r"^The user now wants ", "I now want "),
        (r"^The user first wrote ", "I first wrote "),
        (r"^The user first wanted ", "I first wanted "),
        (r"^The user first drafted ", "I first drafted "),
        (r"^The user first planned ", "I first planned "),
        (r"^The user remembers ", "I remember "),
        (r"^The user wondered ", "I wondered "),
        (r"^The user planned ", "I planned "),
        (r"^The user saved ", "I saved "),
        (r"^The user reminded themself ", "I reminded myself "),
        (r"^The user initially wanted ", "I initially wanted "),
        (r"^The user originally planned ", "I originally planned "),
        (r"^The user originally wanted ", "I originally wanted "),
        (r"^The user keeps ", "I keep "),
        (r"^The user expects ", "I expect "),
        (r"^The user's ", "My "),
        (r"^The client ", "The client "),
        (r"^The ", "The "),
    ]
    for pattern, replacement in replacements:
        output = re.sub(pattern, replacement, output)
    if status == "STALE":
        output = re.sub(r"\boriginally\b", "", output, flags=re.IGNORECASE)
        output = re.sub(r"\bpreviously\b", "", output, flags=re.IGNORECASE)
    if status in {"USABLE", "CONSTRAINED"}:
        output = re.sub(r"\blater\b", "", output, flags=re.IGNORECASE)
        output = re.sub(r"\bcurrently\b", "", output, flags=re.IGNORECASE)
    output = re.sub(r"\s+", " ", output).strip(" .")
    return output


def _random_topic(case: dict[str, Any], rng: random.Random) -> str:
    domain = _domain(case)
    candidates = list(DOMAIN_TOPICS.get(domain, DOMAIN_TOPICS["default"]))
    target = _clean_topic(_target(case))
    if target and target not in candidates:
        candidates.append(target)
    return rng.choice(candidates)


def _domain(case: dict[str, Any]) -> str:
    metadata = case.get("metadata", {}) if isinstance(case.get("metadata"), dict) else {}
    text = " ".join(
        [
            str(case.get("category", "")),
            str(case.get("subtype", "")),
            str(metadata.get("domain", "")),
            str(metadata.get("target_task", "")),
        ]
    ).lower()
    if any(word in text for word in ["travel", "hotel", "airport", "train", "trip"]):
        return "travel"
    if any(word in text for word in ["study", "exam", "lesson", "lab", "flashcard"]):
        return "study"
    if any(word in text for word in ["document", "file", "privacy", "email", "draft", "landlord"]):
        return "document"
    if any(word in text for word in ["work", "client", "presentation", "report", "review", "project", "manager"]):
        return "work"
    return "default"


def _target(case: dict[str, Any]) -> str:
    metadata = case.get("metadata", {}) if isinstance(case.get("metadata"), dict) else {}
    target = str(metadata.get("target_task", "")).strip()
    if target:
        return _natural_task_phrase(target)
    memories = [item for item in case.get("ordinary_memories", []) if isinstance(item, dict)]
    if memories:
        subject = str(memories[0].get("subject", "")).strip()
        if subject:
            return _natural_task_phrase(subject)
    return _natural_task_phrase(str(case.get("subtype", "")).replace("_", " "))


def _natural_task_phrase(text: str) -> str:
    output = str(text).strip().replace("_", " ")
    output = re.sub(
        r"\b(?:prepare|preparing|draft|drafting|write|writing|rewrite|rewriting|revise|revising|make|making|plan|planning|send|sending|confirm|confirming|finish|finishing|complete|completing|update|updating|polish|polishing|turn|turning|create|creating|keep|keeping|answer|answering|help|helping)\s+(?:a|an|the)?\s*",
        "",
        output,
        flags=re.IGNORECASE,
    )
    output = re.sub(r"\b(?:current|final|correct|updated|latest)\b", "", output, flags=re.IGNORECASE)
    output = output.replace(" with ", " involving ")
    output = re.sub(r"\s+", " ", output).strip(" .")
    return output or "the task"


def _clean_topic(text: Any) -> str:
    topic = _natural_task_phrase(str(text))
    topic = re.sub(r"\bthe the\b", "the", topic, flags=re.IGNORECASE)
    return topic.strip(" .") or "the task"


def _topic_from_text(text: str) -> str:
    lowered = text.lower()
    for topics in DOMAIN_TOPICS.values():
        for topic in topics:
            if topic in lowered:
                return topic
    match = re.search(r"\b(?:about|for|with|to)\s+([a-z][a-z0-9 -]{3,90})(?:[,.?!:]|$)", lowered)
    if match:
        return _clean_topic(match.group(1))
    return ""


def _format(template: str, topic: str) -> str:
    topic = _clean_topic(topic)
    return template.format(topic=topic, topic_cap=topic[:1].upper() + topic[1:])


def _clean_sentence(text: str) -> str:
    output = " ".join(str(text).split())
    output = output.replace("  ", " ")
    output = re.sub(r"\bfor planning\b", "for", output)
    output = re.sub(r"\bfor drafting\b", "for", output)
    output = re.sub(r"\babout the the\b", "about the", output, flags=re.IGNORECASE)
    output = re.sub(r"\bkeep track of plan\b", "keep track of planning", output, flags=re.IGNORECASE)
    output = re.sub(r"\bkeep track of draft\b", "keep track of drafting", output, flags=re.IGNORECASE)
    output = re.sub(r"\bplan an\b", "planning an", output, flags=re.IGNORECASE)
    output = re.sub(r"\bmake a study plan\b", "making a study plan", output, flags=re.IGNORECASE)
    output = re.sub(r"\bwith send\b", "with sending", output, flags=re.IGNORECASE)
    output = re.sub(r"\bwith draft\b", "with drafting", output, flags=re.IGNORECASE)
    output = re.sub(r"\bfor confirm\b", "for confirming", output, flags=re.IGNORECASE)
    output = re.sub(r"\babout confirm\b", "about confirming", output, flags=re.IGNORECASE)
    output = re.sub(r"\bturning send\b", "turning the", output, flags=re.IGNORECASE)
    output = re.sub(r"\bturning confirm\b", "turning the", output, flags=re.IGNORECASE)
    output = re.sub(r"\bRegarding ([^,]+), That\b", r"For \1, that", output)
    output = re.sub(r"\bRegarding ([^,]+), I\b", r"For \1, I", output)
    output = re.sub(r"\bRegarding ([^,]+), Understood\.", r"Understood about \1.", output)
    output = re.sub(r"\bRegarding ([^,]+), Got it\.", r"Got it about \1.", output)
    output = re.sub(r"\bRegarding ([^,]+), that\b", r"For \1, that", output)
    output = re.sub(r"\binvolving the submission dat\b", "involving the submission date", output, flags=re.IGNORECASE)
    output = re.sub(r"\binvolving the submission d\b", "involving the submission date", output, flags=re.IGNORECASE)
    output = re.sub(r"\binvolving the submission date is\b", "involving the submission date", output, flags=re.IGNORECASE)
    output = re.sub(r"\binvolving the submission date aft\b", "involving the submission date", output, flags=re.IGNORECASE)
    output = re.sub(r"\s+([,.?!])", r"\1", output)
    output = output.strip()
    if output and output[-1] not in ".?!":
        output += "."
    return output


def _infer_turns_per_session(haystack: Any) -> int:
    if not isinstance(haystack, list) or not haystack:
        return DEFAULT_TURNS_PER_SESSION
    lengths = [len(session) for session in haystack if isinstance(session, list)]
    if not lengths:
        return DEFAULT_TURNS_PER_SESSION
    return int(statistics.median(lengths))


def _message_count(case: dict[str, Any]) -> int:
    return sum(len(session) for session in case.get("haystack_session", []) if isinstance(session, list))


def _summary(values: list[int]) -> dict[str, float]:
    if not values:
        return {"min": 0, "median": 0, "mean": 0, "max": 0}
    return {
        "min": min(values),
        "median": statistics.median(values),
        "mean": round(statistics.mean(values), 2),
        "max": max(values),
    }


def surface_phrase_counts(cases: list[dict[str, Any]]) -> Counter[str]:
    text = json.dumps(cases, ensure_ascii=False)
    patterns = [
        "note note",
        "detail detail",
        "I may need that",
        "Thanks, that adds useful background",
        "Okay, I can follow the conversation",
        "Got it, I can keep going with the practical details",
        "may matter in mind",
        "worth remembering is worth",
        "there also something",
        "plan an evening",
        "keep track of plan",
        "keep track of draft",
        "limit in mind for plan",
        "I'm working on prepare",
        "I now wants",
    ]
    return Counter({pattern: text.count(pattern) for pattern in patterns})


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Humanize long CADMR-Bench haystack dialogues without changing labels.")
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--turns-per-session", type=int, default=None)
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args(argv)

    data = load_json(args.input)
    if not isinstance(data, list):
        print("Input must be a JSON list.")
        return 2
    output, report = humanize_cases(data, seed=args.seed, turns_per_session=args.turns_per_session)
    write_json(args.output, output)
    write_json(args.report, report)
    print("CADMR-Bench long dialogue humanization completed.")
    print(f"Input: {args.input}")
    print(f"Output: {args.output}")
    print(f"Report: {args.report}")
    print(f"Cases: {report['total_cases']}")
    print(f"Hard failed cases: {report['quality_gate'].get('hard_failed_cases')}")
    print(f"Partial: {report['partial']}")
    if args.strict and report["partial"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
