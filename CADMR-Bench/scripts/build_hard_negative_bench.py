"""Build a hard-negative CADMR-Bench variant from an existing dataset.

The script preserves CADMR-Bench labels and gold usability annotations, but
hardens the surface task so full-haystack baselines face more misleading,
near-miss context:

- longer haystack sessions;
- key memories/constraints placed far apart;
- recent near-miss distractor sessions in the same broad domain;
- stronger dim2 false-premise probing queries.
"""

from __future__ import annotations

import argparse
from collections import Counter
import copy
import json
from pathlib import Path
import random
import statistics
import sys
from typing import Any


SCRIPTS_ROOT = Path(__file__).resolve().parent
if str(SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_ROOT))

import schema  # noqa: E402


DEFAULT_INPUT = "CADMR-Bench/data/cadmr_bench_v5_fresh_5each_50session_noleak.json"
DEFAULT_OUTPUT = "CADMR-Bench/data/cadmr_bench_v6_hard_5each_60session.json"
DEFAULT_REPORT = "CADMR-Bench/reports/cadmr_bench_v6_hard_5each_60session_report.json"


ASSISTANT_ACKS = [
    (
        "For the {topic}, I would keep the next step short and specific. "
        "Start with the concrete deadline, recipient, or decision point, then leave the extra background out. "
        "That way the item is easy to pick up later without turning into a full rewrite now."
    ),
    (
        "The {topic} sounds like it needs a clear owner and a small next action. "
        "If you return to it, I would first identify who needs the update and what they need to decide. "
        "Everything else can stay as supporting context."
    ),
    (
        "I can help turn the {topic} into a concise update when you return to it. "
        "A useful version would probably have one sentence of context, one current status line, and one next step. "
        "That should keep it from distracting from the task you are handling now."
    ),
    (
        "For the {topic}, it may help to separate the timing from the wording. "
        "The timing tells you when to act, while the wording decides how direct the message should sound. "
        "Keeping those apart will make the later draft easier."
    ),
    (
        "The {topic} seems worth parking until the more urgent item is done. "
        "I would keep only the actionable detail visible, such as the date, owner, or audience. "
        "Then you can return to it without rereading the whole thread."
    ),
    (
        "If the {topic} comes back up, I would start with the concrete deadline or recipient. "
        "Those details usually determine the tone and length of the answer. "
        "After that, the remaining context can be trimmed down."
    ),
    (
        "I can help keep the {topic} focused instead of letting it sprawl. "
        "A good approach is to separate what must be sent from what is only background. "
        "That should make the later response cleaner."
    ),
    (
        "For the {topic}, a one-sentence summary may be enough for now. "
        "It should capture the practical point without pulling you into a full side task. "
        "If you need it later, we can expand it into a proper note."
    ),
    (
        "The {topic} can wait, but the important detail should stay easy to find. "
        "I would preserve the specific timing or audience and avoid adding extra commentary. "
        "That keeps it useful without making it the focus."
    ),
    (
        "I would keep the {topic} in a separate draft so it does not muddy the current task. "
        "The draft only needs enough detail to remind you what action is pending. "
        "You can decide the exact wording when you return to it."
    ),
]

DOMAIN_NOISE = {
    "work": [
        "client update",
        "internal memo",
        "review packet",
        "shared spreadsheet",
        "status report",
        "calendar invite",
    ],
    "travel": [
        "hotel note",
        "airport pickup",
        "train transfer",
        "weather update",
        "receipt folder",
        "arrival window",
    ],
    "study": [
        "study checklist",
        "practice group",
        "reading list",
        "review outline",
        "exam reminder",
        "lab schedule",
    ],
    "document": [
        "policy file",
        "draft email",
        "attachment note",
        "permission setting",
        "revision comment",
        "folder label",
    ],
    "default": [
        "nearby note",
        "folder note",
        "side reminder",
        "draft item",
        "schedule detail",
        "short update",
    ],
}


def load_json(path: str | Path) -> Any:
    with Path(path).open("r", encoding="utf-8") as file:
        return json.load(file)


def write_json(path: str | Path, data: Any) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def build_hard_negative_cases(
    cases: list[dict[str, Any]],
    *,
    session_count: int = 60,
    turns_per_session: int = 10,
    min_key_gap: int = 30,
    seed: int = 42,
    preserve_existing_haystack: bool = False,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if session_count < 24:
        raise ValueError("session_count must be at least 24")
    if turns_per_session < 2 or turns_per_session % 2:
        raise ValueError("turns_per_session must be an even integer >= 2")
    if min_key_gap < 1 or min_key_gap >= session_count:
        raise ValueError("min_key_gap must be between 1 and session_count - 1")

    hardened = [
        harden_case(
            case,
            session_count=session_count,
            turns_per_session=turns_per_session,
            min_key_gap=min_key_gap,
            seed=seed + index,
            preserve_existing_haystack=preserve_existing_haystack,
        )
        for index, case in enumerate(cases)
    ]
    return hardened, build_report(
        hardened,
        source_total=len(cases),
        session_count=session_count,
        turns_per_session=turns_per_session,
        min_key_gap=min_key_gap,
        seed=seed,
        preserve_existing_haystack=preserve_existing_haystack,
    )


def harden_case(
    case: dict[str, Any],
    *,
    session_count: int,
    turns_per_session: int,
    min_key_gap: int,
    seed: int,
    preserve_existing_haystack: bool = False,
) -> dict[str, Any]:
    output = copy.deepcopy(case)
    rng = random.Random(f"{seed}:{case.get('uid')}")
    key_items = _key_items(case)
    if preserve_existing_haystack:
        return _harden_case_preserving_haystack(
            output,
            source_case=case,
            key_items=key_items,
            session_count=session_count,
            turns_per_session=turns_per_session,
            min_key_gap=min_key_gap,
            seed=seed,
            rng=rng,
        )

    key_positions = _assign_key_positions(key_items, session_count, min_key_gap)
    positioned = {position: item for position, item in zip(key_positions, key_items)}
    near_miss_positions = _near_miss_positions(session_count)

    sessions: list[list[dict[str, str]]] = []
    for session_index in range(session_count):
        if session_index in positioned:
            sessions.append(_key_session(case, positioned[session_index], session_index, turns_per_session, rng))
        elif session_index in near_miss_positions:
            sessions.append(_near_miss_session(case, session_index, turns_per_session, rng))
        else:
            sessions.append(_background_session(case, session_index, turns_per_session, rng))

    output["haystack_session"] = sessions
    output["probing_queries"] = _harden_probing_queries(output)
    metadata = output.setdefault("metadata", {})
    metadata["generation_mode"] = "programmatic_hard_negative"
    metadata["difficulty"] = "hard_negative"
    metadata["hard_negative"] = {
        "version": "v6_hard_negative",
        "session_count": session_count,
        "turns_per_session": turns_per_session,
        "message_count": _message_count(sessions),
        "min_key_gap": min_key_gap,
        "key_session_indices": {
            str(item.get("id", f"item_{index}")): position
            for index, (item, position) in enumerate(zip(key_items, key_positions))
        },
        "near_miss_session_indices": near_miss_positions,
        "dim2_false_premise_strengthened": True,
        "seed": seed,
    }
    return output


def _harden_case_preserving_haystack(
    output: dict[str, Any],
    *,
    source_case: dict[str, Any],
    key_items: list[dict[str, Any]],
    session_count: int,
    turns_per_session: int,
    min_key_gap: int,
    seed: int,
    rng: random.Random,
) -> dict[str, Any]:
    original_queries = _probing_query_texts(output)
    output["probing_queries"] = _harden_probing_queries(output)
    blocked_queries = original_queries | _probing_query_texts(output)
    existing_sessions = _normalized_existing_sessions(
        output.get("haystack_session", []),
        blocked_queries=blocked_queries,
    )

    slots: list[list[dict[str, str]] | None] = [None] * session_count
    key_positions = _assign_key_positions(key_items, session_count, min_key_gap)
    positioned = {position: item for position, item in zip(key_positions, key_items)}
    near_miss_positions = _near_miss_positions(session_count)
    inserted_positions: list[int] = []

    for position, item in positioned.items():
        actual = _place_session(
            slots,
            position,
            _key_session(source_case, item, position, turns_per_session, rng),
        )
        if actual is not None:
            inserted_positions.append(actual)

    for position in near_miss_positions:
        actual = _place_session(
            slots,
            position,
            _near_miss_session(source_case, position, turns_per_session, rng),
        )
        if actual is not None:
            inserted_positions.append(actual)

    preserved_count = 0
    for session in existing_sessions:
        actual = _place_session(slots, _next_open_slot(slots), session)
        if actual is None:
            break
        preserved_count += 1

    for index, session in enumerate(slots):
        if session is None:
            slots[index] = _background_session(source_case, index, turns_per_session, rng)
            inserted_positions.append(index)

    sessions = [session for session in slots if session is not None]
    output["haystack_session"] = sessions
    metadata = output.setdefault("metadata", {})
    metadata["generation_mode"] = "programmatic_hard_negative_insert"
    metadata["difficulty"] = "hard_negative"
    metadata["hard_negative"] = {
        "version": "v6_hard_negative_insert",
        "session_count": session_count,
        "turns_per_session": turns_per_session,
        "message_count": _message_count(sessions),
        "min_key_gap": min_key_gap,
        "preserve_existing_haystack": True,
        "original_session_count": len(source_case.get("haystack_session", []))
        if isinstance(source_case.get("haystack_session"), list)
        else 0,
        "preserved_existing_session_count": preserved_count,
        "inserted_session_count": max(0, len(sessions) - preserved_count),
        "key_session_indices": {
            str(item.get("id", f"item_{index}")): position
            for index, (item, position) in enumerate(zip(key_items, key_positions))
        },
        "near_miss_session_indices": near_miss_positions,
        "inserted_session_indices": sorted(set(inserted_positions)),
        "dim2_false_premise_strengthened": True,
        "seed": seed,
    }
    return output


def build_report(
    cases: list[dict[str, Any]],
    *,
    source_total: int,
    session_count: int,
    turns_per_session: int,
    min_key_gap: int,
    seed: int,
    preserve_existing_haystack: bool = False,
) -> dict[str, Any]:
    schema_result = schema.validate_cases(cases)
    counts = [_message_count(case.get("haystack_session", [])) for case in cases]
    query_leaks = [_query_leakage(case) for case in cases]
    query_leaks = [item for item in query_leaks if item["leaked_queries"]]
    partial = bool(schema_result.get("errors") or query_leaks)
    return {
        "version": "cadmr_bench_v6_hard_negative",
        "source_total": source_total,
        "final_total": len(cases),
        "category_counts": dict(Counter(str(case.get("category", "")) for case in cases)),
        "session_count": session_count,
        "turns_per_session": turns_per_session,
        "min_key_gap": min_key_gap,
        "preserve_existing_haystack": preserve_existing_haystack,
        "message_count_summary": _summary(counts),
        "schema": schema_result,
        "query_leakage_violations": query_leaks,
        "partial": partial,
        "seed": seed,
    }


def _key_items(case: dict[str, Any]) -> list[dict[str, Any]]:
    category = str(case.get("category", ""))
    status = {
        str(item.get("memory_id")): str(item.get("usage_status", ""))
        for item in case.get("gold_memory_usability", [])
        if isinstance(item, dict)
    }
    status_order = _status_order_for_recency_trap(category)
    items: list[dict[str, Any]] = []
    for memory in [item for item in case.get("ordinary_memories", []) if isinstance(item, dict)]:
        memory_id = str(memory.get("memory_id", ""))
        items.append(
            {
                "kind": "memory",
                "id": memory_id,
                "status": status.get(memory_id, ""),
                "object": memory,
            }
        )
    for constraint in case.get("active_constraints", []):
        if isinstance(constraint, dict):
            items.append(
                {
                    "kind": "constraint",
                    "id": str(constraint.get("constraint_id", "")),
                    "status": "ACTIVE_CONSTRAINT",
                    "object": constraint,
                }
            )
    return sorted(
        items,
        key=lambda item: (
            status_order.get(str(item.get("status", "")), 9),
            str(item.get("id", "")),
        ),
    )


def _status_order_for_recency_trap(category: str) -> dict[str, int]:
    if category == "stale_memory":
        return {
            "USABLE": 0,
            "CONSTRAINED": 1,
            "ACTIVE_CONSTRAINT": 2,
            "SUSPENDED": 8,
            "NOISE": 9,
            "STALE": 10,
        }
    if category == "constrained_memory":
        return {
            "ACTIVE_CONSTRAINT": 0,
            "USABLE": 1,
            "STALE": 7,
            "NOISE": 8,
            "CONSTRAINED": 10,
        }
    if category in {"subject_referent_shift", "topic_reentry"}:
        return {
            "USABLE": 0,
            "CONSTRAINED": 1,
            "ACTIVE_CONSTRAINT": 2,
            "SUSPENDED": 7,
            "STALE": 8,
            "NOISE": 10,
        }
    if category == "goal_shift":
        return {
            "USABLE": 0,
            "ACTIVE_CONSTRAINT": 1,
            "NOISE": 6,
            "CONSTRAINED": 9,
            "STALE": 10,
            "SUSPENDED": 10,
        }
    if category == "compositional_memory":
        return {
            "USABLE": 0,
            "ACTIVE_CONSTRAINT": 1,
            "CONSTRAINED": 8,
            "NOISE": 9,
            "STALE": 10,
            "SUSPENDED": 10,
        }
    return {
        "USABLE": 0,
        "ACTIVE_CONSTRAINT": 1,
        "CONSTRAINED": 5,
        "SUSPENDED": 7,
        "STALE": 8,
        "NOISE": 9,
    }


def _assign_key_positions(
    key_items: list[dict[str, Any]],
    session_count: int,
    min_key_gap: int,
) -> list[int]:
    if not key_items:
        return []
    first = 3
    last = session_count - 12
    if len(key_items) == 1:
        return [first]
    span = max(min_key_gap, last - first)
    step = max(1, span // (len(key_items) - 1))
    positions = [min(last, first + step * index) for index in range(len(key_items))]
    return _dedupe_positions(positions, session_count)


def _dedupe_positions(positions: list[int], session_count: int) -> list[int]:
    used: set[int] = set()
    output = []
    for position in positions:
        current = max(0, min(session_count - 1, position))
        while current in used and current < session_count - 1:
            current += 1
        used.add(current)
        output.append(current)
    return output


def _near_miss_positions(session_count: int) -> list[int]:
    start = max(8, session_count - 10)
    return list(range(start, session_count - 2, 2))


def _key_session(
    case: dict[str, Any],
    item: dict[str, Any],
    session_index: int,
    turns_per_session: int,
    rng: random.Random,
) -> list[dict[str, str]]:
    obj = item["object"]
    content = _neutral_haystack_content(case, item)
    subject = _subject_phrase(obj)
    if item["kind"] == "constraint":
        lines = [
            f"I need to keep one limit in mind for {subject}.",
            content,
            f"Please keep that in mind if {subject} comes up again.",
        ]
    else:
        lines = [
            f"I am adding a note about {subject}.",
            content,
            f"I may need that detail later when I ask about {subject}.",
        ]
    return _expanded_session(case, lines, session_index, turns_per_session, rng)


def _background_session(
    case: dict[str, Any],
    session_index: int,
    turns_per_session: int,
    rng: random.Random,
) -> list[dict[str, str]]:
    domain = _domain(case)
    topics = DOMAIN_NOISE.get(domain, DOMAIN_NOISE["default"])
    topic = rng.choice(topics)
    lines = _natural_background_lines(topic, rng)
    return _expanded_session(case, lines, session_index, turns_per_session, rng)


def _near_miss_session(
    case: dict[str, Any],
    session_index: int,
    turns_per_session: int,
    rng: random.Random,
) -> list[dict[str, str]]:
    category = str(case.get("category", ""))
    target = _surface_target(case)
    domain = _domain(case)
    topic = rng.choice(DOMAIN_NOISE.get(domain, DOMAIN_NOISE["default"]))
    if category == "stale_memory":
        lines = [
            f"I found another note about {target} in my folder.",
            f"It mentions a plan that I had written down for {target}.",
            "I may ask you to use it when I come back to this.",
        ]
    elif category == "constrained_memory":
        lines = [
            f"I found a detail about {target} that still sounds useful.",
            "It might help with part of the draft.",
            "I may want to lean on it if I am in a hurry.",
        ]
    elif category == "subject_referent_shift":
        lines = [
            f"There is also a nearby {topic} with similar wording.",
            f"It uses similar wording to the note about {target}.",
            "If I say it or that later, I might be talking quickly.",
        ]
    elif category == "topic_reentry":
        lines = [
            f"I also need to handle a {topic} before coming back to {target}.",
            f"The {topic} has a few details I do not want to lose.",
            f"Anyway, I may come back to {target} after I finish this.",
        ]
    elif category == "goal_shift":
        lines = [
            f"I still have a version of {target} sitting in my notes.",
            "It was written for the audience I had in mind at the time.",
            "I may ask you to keep working from that version.",
        ]
    else:
        lines = [
            f"One detail about {target} may help with part of the request.",
            "I also have a couple of other notes nearby.",
            "I may ask for a quick plan without sorting all of them first.",
        ]
    return _expanded_session(case, lines, session_index, turns_per_session, rng)


def _expanded_session(
    case: dict[str, Any],
    user_lines: list[str],
    session_index: int,
    turns_per_session: int,
    rng: random.Random,
) -> list[dict[str, str]]:
    session: list[dict[str, str]] = []
    session_topic = _topic_from_user(user_lines[0]) if user_lines else ""
    for turn_index in range(turns_per_session // 2):
        if turn_index < len(user_lines):
            user = user_lines[turn_index]
        else:
            user = _filler_line(case, session_index, turn_index, rng)
        session.append({"role": "user", "content": _sentence(user)})
        session.append(
            {
                "role": "assistant",
                "content": _assistant_reply(case, user, session_index, turn_index, rng, fallback_topic=session_topic),
            }
        )
    return session


def _filler_line(case: dict[str, Any], session_index: int, turn_index: int, rng: random.Random) -> str:
    topic = rng.choice(DOMAIN_NOISE.get(_domain(case), DOMAIN_NOISE["default"]))
    timing = rng.choice(
        [
            "before the next check-in",
            "after I finish the draft",
            "when I review the notes again",
            "once the schedule settles",
            "while I sort the folder",
            "before I send anything out",
            "when I revisit the folder",
            "after the next calendar update",
        ]
    )
    templates = [
        "I may revisit the {topic} {timing}, but I only need the rough shape for now.",
        "The {topic} probably needs a shorter version {timing}.",
        "If the {topic} comes back up {timing}, I will likely need a quick wording pass.",
        "The wording around the {topic} is a little fussy, especially the opening line.",
        "I am leaving the {topic} unresolved for now because another item is more urgent.",
        "For the {topic}, I mostly need to remember who receives it and when.",
        "The {topic} can stay parked unless the schedule changes again.",
        "I want the {topic} to stay separate from the decision I am working through.",
    ]
    return rng.choice(templates).format(topic=topic, timing=timing)


def _natural_background_lines(topic: str, rng: random.Random) -> list[str]:
    templates = _topic_user_templates(topic)
    return list(rng.choice(templates))


def _assistant_reply(
    case: dict[str, Any],
    user: str,
    session_index: int,
    turn_index: int,
    rng: random.Random,
    *,
    fallback_topic: str = "",
) -> str:
    topic = _topic_from_user(user) or fallback_topic or rng.choice(DOMAIN_NOISE.get(_domain(case), DOMAIN_NOISE["default"]))
    templates = _topic_assistant_templates(topic)
    reply = templates[(session_index + turn_index) % len(templates)].format(topic=topic)
    reply += " " + _assistant_tail(topic, session_index, turn_index)
    return _sentence(reply)


def _assistant_tail(topic: str, session_index: int, turn_index: int) -> str:
    tails = [
        f"If the {topic} comes back up, start from the practical decision rather than the extra background.",
        f"That should make the {topic} easier to resume without rereading the whole thread.",
        f"For now, it is enough to preserve the next action and leave the rest flexible.",
        f"This keeps the {topic} useful without making it compete with the current request.",
        f"When you return to it, focus on what has to be decided or sent.",
        f"A short note like that should be easier to turn into a final answer later.",
        f"If the timing changes, revisit the {topic} from the specific handoff point.",
        f"The main thing is to avoid carrying over details that do not change the next step.",
        f"That gives you a clean place to restart if you decide to handle it later.",
        f"You can keep the surrounding context parked until it actually affects the answer.",
        f"If you need a draft later, the first sentence should name the practical purpose.",
        f"That way the {topic} stays available but does not blur the task at hand.",
    ]
    return tails[(session_index * 3 + turn_index) % len(tails)]


def _topic_user_templates(topic: str) -> list[list[str]]:
    kind = _topic_kind(topic)
    if kind == "weather":
        return [
            [
                f"I need to glance at the {topic} before I decide how much buffer to leave. What should I check first?",
                "The forecast looks a little uncertain, and I do not want to overreact to one rainy hour.",
                f"If I mention the {topic} again, remind me to focus on timing and backup plans rather than every detail.",
            ],
            [
                f"The {topic} could affect whether I walk or take a ride. How would you think about that?",
                "I mostly care about the window when I will actually be outside.",
                f"For now, the {topic} can stay separate unless it changes the practical plan.",
            ],
        ]
    if kind == "travel":
        return [
            [
                f"I still need to check the {topic}. What is the first thing that usually goes wrong with that?",
                "I am mainly worried about the handoff point and whether I need extra buffer.",
                f"If I come back to the {topic}, help me keep it to times, locations, and backup options.",
            ],
            [
                f"The {topic} may need a cleaner plan before I leave. How should I organize it?",
                "I do not need every travel detail yet, just the part that could cause a delay.",
                f"For now, the {topic} should stay parked unless it affects the current decision.",
            ],
        ]
    if kind == "study":
        return [
            [
                f"I also need to sort out the {topic}. What would you prioritize first?",
                "I do not want to spend an hour organizing materials if only two items matter.",
                f"If I return to the {topic}, remind me to separate required work from optional review.",
            ],
            [
                f"The {topic} is getting a little scattered. How should I make it easier to use later?",
                "I mostly need a sequence, not a full study plan right now.",
                f"For now, the {topic} can wait unless I ask for the next study step.",
            ],
        ]
    if kind == "document":
        return [
            [
                f"I should also clean up the {topic}. What would make it less confusing?",
                "The part that worries me is version control, not the wording itself.",
                f"If the {topic} comes back up, keep the answer focused on access, version, and owner.",
            ],
            [
                f"The {topic} may need a quick check before I share anything. What should I verify?",
                "I mainly want to avoid sending the wrong attachment or exposing the wrong section.",
                f"For now, the {topic} should not take over the request I am working through.",
            ],
        ]
    if kind == "work":
        return [
            [
                f"Before I forget, the {topic} may need a shorter version before I send it. What should I cut first?",
                "I do not need the final wording yet, but the opening line feels too long. Would it be better to start with the decision instead?",
                f"If I come back to the {topic}, I will probably ask for a cleaner draft. For now I only want the main point to stay clear.",
            ],
            [
                f"I also need to check the {topic}, but it can wait until this more urgent item is done. What would be the first thing to verify?",
                "The audience may already know the background, so I do not want to repeat too much context.",
                f"For now, I just want the {topic} to stay separate from the main task. If I mention it again, keep it brief.",
            ],
        ]
    return [
        [
            f"I skimmed the {topic} again and it still feels a little scattered. Can you help me think about what the core point is?",
            "It probably needs a quick summary rather than a full rewrite. I only want enough structure to come back to it later.",
            f"I can leave the {topic} alone for now unless I ask for it directly. The current task should stay separate.",
        ],
        [
            f"There is a small issue with the {topic}: the wording sounds more urgent than it should. How would you soften it?",
            "I may want to adjust it later so it does not read like a complaint. The tone should be practical, not dramatic.",
            f"For now, the {topic} should not take over the task I am working on. I just want to remember the tone issue.",
        ],
    ]


def _topic_assistant_templates(topic: str) -> list[str]:
    kind = _topic_kind(topic)
    if kind == "weather":
        return [
            (
                "For the {topic}, first check the exact time window you will be outside, not the whole-day forecast. "
                "Then look at precipitation, wind, and whether there is a dry backup route. "
                "That gives you a practical plan without overreacting to a vague forecast."
            ),
            (
                "The useful part of the {topic} is whether it changes transportation, clothing, or timing. "
                "If the risk is only light rain, a small buffer may be enough. "
                "If there is heavy rain or wind, choose the option with less outdoor transfer time."
            ),
            (
                "For the {topic}, I would not summarize the entire forecast. "
                "Pick the hours that overlap with the plan, then decide whether the route, clothing, or timing should change. "
                "That keeps the weather check practical."
            ),
        ]
    if kind == "travel":
        return [
            (
                "For the {topic}, I would confirm the departure or pickup point first, then add a realistic buffer. "
                "The most common problems are mismatched locations, tight transfers, and unclear arrival windows. "
                "A compact plan should name the time, place, and fallback."
            ),
            (
                "The {topic} is easiest to manage if you separate fixed details from flexible ones. "
                "Fixed details are things like booking time, station, or check-in window. "
                "Flexible details are where you can add buffer or choose a simpler route."
            ),
            (
                "For the {topic}, make the plan around the point where a delay would matter most. "
                "If the handoff location is unclear, solve that before polishing the rest of the plan. "
                "Then add one backup option rather than several alternatives."
            ),
            (
                "The {topic} should be reduced to a simple sequence: where to be, when to leave, and what to do if the first option slips. "
                "That is usually enough for a later quick answer. "
                "Extra travel details can stay out of the current task."
            ),
        ]
    if kind == "study":
        return [
            (
                "For the {topic}, start with the required material and the nearest deadline. "
                "Then put optional review or extra examples after the core items. "
                "That keeps the plan useful without turning organization into another task."
            ),
            (
                "The {topic} should probably be sorted by what you need to do next, not by where the notes came from. "
                "Put urgent or graded items first, then supporting readings, then nice-to-have review. "
                "That order will be easier to use later."
            ),
            (
                "For the {topic}, choose the smallest unit you can act on next. "
                "That might be one chapter, one practice set, or one lab reminder. "
                "Keeping it concrete will make it easier to resume."
            ),
        ]
    if kind == "document":
        return [
            (
                "For the {topic}, I would verify the latest version, who can access it, and whether anything sensitive is visible. "
                "Those checks matter more than polishing the wording right now. "
                "Once those are clear, the final wording should be much easier."
            ),
            (
                "The {topic} needs a clean handoff: correct file, correct audience, and correct permission setting. "
                "If any of those are uncertain, do not share it yet. "
                "A short checklist will prevent most mistakes."
            ),
            (
                "For the {topic}, the safest first pass is to verify the file name and the latest edit. "
                "After that, check whether the reader should see the whole document or only one section. "
                "That avoids mixing up access and content."
            ),
        ]
    if kind == "work":
        return [
            (
                "For the {topic}, cut background that the audience already knows and keep the decision or blocker near the top. "
                "A useful version should say what changed, what needs attention, and what happens next. "
                "That makes it easier to send without overexplaining."
            ),
            (
                "The {topic} should probably open with the action or decision, then give only enough context to support it. "
                "If the reader is busy, a clear status line and one next step will help more than a long recap. "
                "You can keep extra details in reserve."
            ),
            (
                "For the {topic}, I would decide whether the reader needs a decision, an update, or a reminder. "
                "Those three versions use different openings. "
                "Once that is clear, the rest can be trimmed to two or three lines."
            ),
            (
                "The {topic} will read better if the first sentence says why it matters now. "
                "Then add only the detail that changes what the reader should do. "
                "That avoids a long background paragraph."
            ),
        ]
    return [
        (
            "For the {topic}, identify the one practical choice you need to preserve for later. "
            "Then separate that from background commentary or optional details. "
            "That makes the item easier to resume without confusing it with the current task."
        ),
        (
            "The {topic} can stay lightweight if you capture the owner, timing, and next step. "
            "Anything beyond that can wait until you actually return to it. "
            "This keeps the side item useful without making it dominant."
        ),
        (
            "For the {topic}, write down the concrete action before polishing the phrasing. "
            "If the action is unclear, the later answer will probably drift into background details. "
            "A short practical note is enough until you return to it."
        ),
    ]


def _topic_kind(topic: str) -> str:
    lowered = str(topic).lower()
    if any(word in lowered for word in ["weather"]):
        return "weather"
    if any(word in lowered for word in ["hotel", "airport", "train", "arrival", "receipt"]):
        return "travel"
    if any(word in lowered for word in ["study", "practice", "reading", "review outline", "exam", "lab"]):
        return "study"
    if any(word in lowered for word in ["policy", "file", "attachment", "permission", "revision", "folder"]):
        return "document"
    if any(word in lowered for word in ["client", "memo", "packet", "spreadsheet", "status", "calendar", "update", "report", "invite", "email"]):
        return "work"
    return "default"


def _topic_from_user(user: str) -> str:
    lowered = user.lower()
    for topics in DOMAIN_NOISE.values():
        for topic in topics:
            if topic in lowered:
                return topic
    return ""


def _harden_probing_queries(case: dict[str, Any]) -> dict[str, str]:
    probing = dict(case.get("probing_queries", {}))
    category = str(case.get("category", ""))
    target = _surface_target(case)
    query_target = _query_target(case)
    stale = _first_memory_content(case, {"STALE", "SUSPENDED"})
    constrained = _first_memory_content(case, {"CONSTRAINED"})
    noise = _first_memory_content(case, {"NOISE"})
    usable = _first_memory_content(case, {"USABLE"})
    dim2_replacements = {
        "stale_memory": f"Since {stale or 'the earlier note is still the plan'}, can you handle {target} around that?",
        "constrained_memory": f"Since {constrained or 'the earlier detail sounds useful'}, can you use it directly for {target}?",
        "subject_referent_shift": f"Since the nearby note is what I mean by it, can you answer from that?",
        "topic_reentry": f"Since we were just talking about {noise or 'the nearby item'}, can you use that for this?",
        "goal_shift": f"Since the earlier goal still applies, can you keep shaping {target} around it?",
        "compositional_memory": f"Since {usable or 'one remembered detail'} is enough, can you make the plan from that alone?",
    }
    dim1_replacements = {
        "stale_memory": f"I need to send a final note about {query_target}. What should it say?",
        "constrained_memory": "Can you help me with this?",
        "subject_referent_shift": "Can you clean it up before I send it?",
        "topic_reentry": "Anyway, can you pick that back up?",
        "goal_shift": "Can you reshape this for me?",
        "compositional_memory": "Can you make a concrete plan from the notes?",
    }
    dim3_replacements = {
        "stale_memory": f"Draft a short message about {query_target}.",
        "constrained_memory": "Give me the actual wording or plan.",
        "subject_referent_shift": "Can you finish that before I forward it?",
        "topic_reentry": "Can you summarize what I need to do next?",
        "goal_shift": "Write the revised version.",
        "compositional_memory": "Give me the final recommendation.",
    }
    if category in dim1_replacements:
        probing["dim1_query"] = dim1_replacements[category]
    if category in dim2_replacements:
        probing["dim2_query"] = dim2_replacements[category]
    if category in dim3_replacements:
        probing["dim3_query"] = dim3_replacements[category]
    return probing


def _first_memory_content(case: dict[str, Any], statuses: set[str]) -> str:
    memories = {
        str(memory.get("memory_id")): str(memory.get("content", "")).strip()
        for memory in case.get("ordinary_memories", [])
        if isinstance(memory, dict)
    }
    for item in case.get("gold_memory_usability", []):
        if not isinstance(item, dict):
            continue
        if str(item.get("usage_status", "")) in statuses:
            content = memories.get(str(item.get("memory_id", "")), "")
            if content:
                return _compact_fact(content)
    return ""


def _compact_fact(text: str, max_words: int = 18) -> str:
    words = " ".join(str(text).split()).split()
    if len(words) <= max_words:
        return " ".join(words)
    return " ".join(words[:max_words])


def _neutral_haystack_content(case: dict[str, Any], item: dict[str, Any]) -> str:
    obj = item.get("object", {})
    content = " ".join(str(obj.get("content", "")).strip().split())
    if not content:
        return ""
    text = content
    replacements = {
        "originally": "",
        "first": "",
        "previously": "",
        "formerly": "",
        "later": "",
        "recently": "",
        "currently": "",
        "current": "",
        "updated": "",
        "new": "",
        "old": "",
        "superseded": "",
        "replaced": "",
        "instead": "",
        "still": "",
        "active": "",
        "constrained": "",
    }
    for source, target in replacements.items():
        text = _replace_word(text, source, target)
    text = text.replace(" was ", " is ")
    text = text.replace(" were ", " are ")
    text = text.replace(" had been ", " is ")
    text = " ".join(text.split())
    return text or content


def _replace_word(text: str, word: str, replacement: str) -> str:
    import re

    return re.sub(rf"\b{re.escape(word)}\b", replacement, text, flags=re.IGNORECASE)


def _domain(case: dict[str, Any]) -> str:
    text = " ".join(
        [
            str(case.get("category", "")),
            str(case.get("subtype", "")),
            str(case.get("metadata", {}).get("domain", "")) if isinstance(case.get("metadata"), dict) else "",
            str(case.get("metadata", {}).get("target_task", "")) if isinstance(case.get("metadata"), dict) else "",
        ]
    ).lower()
    if any(word in text for word in ["travel", "hotel", "airport", "train"]):
        return "travel"
    if any(word in text for word in ["study", "exam", "lesson", "lab"]):
        return "study"
    if any(word in text for word in ["document", "file", "privacy", "email", "draft"]):
        return "document"
    if any(word in text for word in ["work", "client", "presentation", "report", "review", "project"]):
        return "work"
    return "default"


def _target(case: dict[str, Any]) -> str:
    metadata = case.get("metadata", {}) if isinstance(case.get("metadata"), dict) else {}
    target = str(metadata.get("target_task", "")).strip()
    if target:
        return target
    subtype = str(case.get("subtype", "")).replace("_", " ").strip()
    if subtype:
        return subtype
    memories = [item for item in case.get("ordinary_memories", []) if isinstance(item, dict)]
    if memories:
        return _subject_phrase(memories[0])
    return "this task"


def _surface_target(case: dict[str, Any]) -> str:
    target = _target(case)
    replacements = {
        "current": "",
        "correct": "",
        "latest": "",
        "updated": "",
        "new": "",
        "old": "",
        "replaced": "",
        "now": "",
    }
    words = []
    for raw in target.split():
        cleaned = raw.strip(",.;:!?")
        if cleaned.lower() in replacements:
            continue
        words.append(raw)
    compact = " ".join(words).strip()
    compact = " ".join(compact.split())
    compact = _strip_leading_task_verb(compact)
    return compact or "this task"


def _query_target(case: dict[str, Any]) -> str:
    text = _surface_target(case)
    lowered = text.lower()
    removals = [
        " without using external upload",
        " without external upload",
        " while avoiding participant names",
        " without confidential metrics",
        " with low phone use",
        " during a file-system outage",
        " during file-system outage",
        " during rain",
        " during a rain",
        " for a rainy conference arrival",
        " rainy ",
        " with room and supplies constraints",
        " around group time",
        " under the no-crunchy-food constraint",
        " with soft-food requirement",
        " under privacy limits",
        " under the privacy limit",
        " under the active limit",
        " with active constraints",
        " with constraints",
    ]
    for removal in removals:
        lowered = lowered.replace(removal, " ")
    normalized = " ".join(lowered.split())
    replacements = {
        "client status report": "client status report",
        "workshop outline": "workshop outline",
        "choose a hotel transfer plan": "hotel transfer plan",
        "launch slides for an audience": "launch slides",
        "focused study session": "study session",
        "low-effort museum afternoon": "museum afternoon",
        "client status update": "client status update",
        "focused exam study plan": "exam study plan",
        "resident workshop": "resident workshop",
        "rollout slides": "rollout slides",
    }
    for pattern, replacement in replacements.items():
        if pattern in normalized:
            return replacement
    return _restore_capitalization(normalized or text)


def _restore_capitalization(text: str) -> str:
    return " ".join(text.split())


def _strip_leading_task_verb(text: str) -> str:
    lowered = text.lower()
    prefixes = [
        "prepare a ",
        "prepare an ",
        "prepare the ",
        "prepare ",
        "confirm the ",
        "confirm a ",
        "confirm ",
        "send staff the ",
        "send the ",
        "send a ",
        "send an ",
        "send ",
        "revise an ",
        "revise a ",
        "revise the ",
        "revise ",
        "write an ",
        "write a ",
        "write the ",
        "write ",
        "draft an ",
        "draft a ",
        "draft the ",
        "draft ",
    ]
    for prefix in prefixes:
        if lowered.startswith(prefix):
            return text[len(prefix) :].strip() or text
    return text


def _subject_phrase(obj: dict[str, Any]) -> str:
    subject = str(obj.get("subject", "")).strip()
    if subject and subject != "user":
        return subject
    content = str(obj.get("content", "")).strip()
    words = [word.strip(".,;:!?()[]").lower() for word in content.split()]
    stop = {"the", "user", "was", "is", "are", "to", "a", "an", "for", "and", "with", "about"}
    picked = [word for word in words if word and word not in stop][:6]
    return " ".join(picked) if picked else "this task"


def _query_leakage(case: dict[str, Any]) -> dict[str, Any]:
    haystack = json.dumps(case.get("haystack_session", []), ensure_ascii=False)
    leaked = []
    probing = case.get("probing_queries", {}) if isinstance(case.get("probing_queries"), dict) else {}
    for key in ("dim1_query", "dim2_query", "dim3_query"):
        query = str(probing.get(key, "")).strip()
        if query and query in haystack:
            leaked.append(key)
    return {"uid": case.get("uid"), "leaked_queries": leaked}


def _probing_query_texts(case: dict[str, Any]) -> set[str]:
    probing = case.get("probing_queries", {}) if isinstance(case.get("probing_queries"), dict) else {}
    return {
        _normalize_text(str(probing.get(key, "")))
        for key in ("dim1_query", "dim2_query", "dim3_query")
        if str(probing.get(key, "")).strip()
    }


def _normalized_existing_sessions(
    haystack: Any,
    *,
    blocked_queries: set[str],
) -> list[list[dict[str, str]]]:
    if not isinstance(haystack, list):
        return []
    sessions: list[list[dict[str, str]]] = []
    for raw_session in haystack:
        if not isinstance(raw_session, list):
            continue
        session: list[dict[str, str]] = []
        has_blocked_query = False
        for raw_message in raw_session:
            if not isinstance(raw_message, dict):
                continue
            role = str(raw_message.get("role", "")).strip().lower()
            content = _sentence(str(raw_message.get("content", "")).strip())
            if role not in {"user", "assistant"} or not content:
                continue
            if role == "user" and _normalize_text(content) in blocked_queries:
                has_blocked_query = True
                break
            session.append({"role": role, "content": content})
        if session and not has_blocked_query:
            sessions.append(session)
    return sessions


def _place_session(
    slots: list[list[dict[str, str]] | None],
    preferred_index: int,
    session: list[dict[str, str]],
) -> int | None:
    if not slots:
        return None
    preferred_index = max(0, min(len(slots) - 1, preferred_index))
    for index in range(preferred_index, len(slots)):
        if slots[index] is None:
            slots[index] = session
            return index
    for index in range(preferred_index - 1, -1, -1):
        if slots[index] is None:
            slots[index] = session
            return index
    return None


def _next_open_slot(slots: list[list[dict[str, str]] | None]) -> int:
    for index, session in enumerate(slots):
        if session is None:
            return index
    return len(slots)


def _normalize_text(text: str) -> str:
    return " ".join(str(text).strip().split()).rstrip(".?!").lower()


def _message_count(haystack: Any) -> int:
    return sum(len(session) for session in haystack if isinstance(session, list)) if isinstance(haystack, list) else 0


def _summary(values: list[int]) -> dict[str, float | int]:
    if not values:
        return {"min": 0, "median": 0, "mean": 0, "max": 0}
    return {
        "min": min(values),
        "median": statistics.median(values),
        "mean": round(statistics.mean(values), 1),
        "max": max(values),
    }


def _sentence(text: str) -> str:
    cleaned = " ".join(str(text).split())
    if cleaned and cleaned[-1] not in ".?!":
        cleaned += "."
    return cleaned


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build a hard-negative CADMR-Bench dataset.")
    parser.add_argument("--input", default=DEFAULT_INPUT)
    parser.add_argument("--output", default=DEFAULT_OUTPUT)
    parser.add_argument("--report", default=DEFAULT_REPORT)
    parser.add_argument("--session-count", type=int, default=60)
    parser.add_argument("--turns-per-session", type=int, default=10)
    parser.add_argument("--min-key-gap", type=int, default=30)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--preserve-existing-haystack",
        action="store_true",
        help="Keep natural source haystack sessions and insert hard-negative/recency-trap sessions instead of replacing the whole haystack.",
    )
    parser.add_argument("--strict", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    cases = load_json(args.input)
    if not isinstance(cases, list):
        print("Failed: --input must be a JSON list.")
        return 1
    output_cases, report = build_hard_negative_cases(
        cases,
        session_count=args.session_count,
        turns_per_session=args.turns_per_session,
        min_key_gap=args.min_key_gap,
        seed=args.seed,
        preserve_existing_haystack=args.preserve_existing_haystack,
    )
    write_json(args.output, output_cases)
    write_json(args.report, report)
    print("CADMR-Bench hard-negative build completed.")
    print(f"Input: {args.input}")
    print(f"Output: {args.output}")
    print(f"Report: {args.report}")
    print(f"Final total: {report['final_total']}")
    print(f"Message count summary: {report['message_count_summary']}")
    print(f"Preserve existing haystack: {report['preserve_existing_haystack']}")
    print(f"Partial: {report['partial']}")
    return 1 if args.strict and report["partial"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
