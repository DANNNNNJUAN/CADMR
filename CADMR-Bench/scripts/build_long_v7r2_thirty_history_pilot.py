#!/usr/bin/env python3
"""Build the governed 30-history x 60-session Long-v7R2 test pilot."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Iterable

import yaml


ROOT = Path(__file__).resolve().parents[2]
TASK_ID = "BENCH-V28-LONG-NATURALIZATION-V7R2-THIRTY-HISTORY-PILOT"
LONG_ROOT = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate"
V7_ROOT = LONG_ROOT / "long_v7_microscenario_first_pilot"
V7_HISTORIES = V7_ROOT / "revised_histories/long_v7_microscenario_first_24.jsonl"
V7R1_ROOT = LONG_ROOT / "long_v7r1_deterministic_rescue_30"
V7R1_REGISTRY = V7R1_ROOT / "rescue_registry.jsonl"
CORE = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/locked_core_480/cadmr_bench_v28_core_480.jsonl"
FORMAL_T2 = ROOT / "tests/formal_T2_MAIN.json"
OUTPUT = LONG_ROOT / "long_v7r2_thirty_history_pilot"

PROTECTED = {
    CORE: "4346715b9d04acbb589a3c8cdc5f6fb10908eb6786fc8f1a0d7abe10a24883f7",
    V7_HISTORIES: "5be39976a4db47b0ab5bc7c7e01bdc8072c6f0e66900a35eba5d03e6852cb1c1",
    V7R1_REGISTRY: "24732afabe1ff583ae873ae82f3780ab4e60a6328d6193c538e868cbf410b0b9",
    FORMAL_T2: "6877fe1dfc4cdadbc728ca9b5f482a929e3c76585e230f82b1058b06467fd071",
}
CATEGORIES = (
    "stale_memory", "constrained_memory", "subject_referent_shift",
    "topic_reentry", "goal_shift", "compositional_memory",
)
NEW_CORE_UIDS = (
    "coreprod_w02r3c_stale_kiln_tenant_001",
    "coreprod_w02_constrained_grant_appendix_002",
    "coreprod_w02_referent_north_pier_003",
    "coreprod_w02_reentry_pear_blight_004",
    "coreprod_w02_goal_generator_deployment_005",
    "coreprod_w02_composition_festival_detour_006",
)

NOISE_TOPICS = (
    "library renewal", "garden watering", "bike-light repair", "recipe notes",
    "desk booking", "laundry pickup", "book-club timing", "window draft",
    "train receipt", "coffee order", "language practice", "photo sorting",
    "community class", "parking receipt", "houseplant care", "weekend itinerary",
    "printer supplies", "meeting-room key", "grocery list", "music playlist",
    "package collection", "fitness booking", "reading queue", "calendar colors",
    "notebook labels", "museum ticket", "lunch reservation", "weather reminder",
    "lamp return", "storage shelf", "mail forwarding", "phone charger",
    "neighborhood notice", "bus pass", "gift receipt", "coat repair",
    "movie booking", "volunteer shift", "puzzle order", "kitchen timer",
    "seed catalog", "shoe repair", "podcast queue", "pantry labels",
    "camera strap", "choir rehearsal", "recycling pickup", "walking route",
    "tea order", "workshop signup", "bicycle lock", "cooking class",
    "desk lamp", "travel adapter", "book return", "picture frame",
    "garden gloves", "mailing label", "concert ticket", "closet organizer",
    "thermos lid", "recipe card", "scarf repair", "drawer divider",
    "plant saucer", "ticket wallet", "cable pouch", "reading lamp",
    "market list", "bus timetable", "spare key", "photo envelope",
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def stable_int(*parts: str) -> int:
    return int(hashlib.sha256("::".join(parts).encode()).hexdigest()[:16], 16)


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def checksum_tree(root: Path) -> None:
    files = sorted(path for path in root.rglob("*") if path.is_file() and path.name != "SHA256SUMS.txt")
    (root / "SHA256SUMS.txt").write_text(
        "".join(f"{sha256_file(path)}  {path.relative_to(root)}\n" for path in files), encoding="utf-8"
    )


def verify_sources() -> dict[str, str]:
    verified = {}
    for path, expected in PROTECTED.items():
        actual = sha256_file(path) if path.is_file() else "MISSING"
        if actual != expected:
            raise RuntimeError(f"protected source mismatch: {path.relative_to(ROOT)} ({actual})")
        verified[str(path.relative_to(ROOT))] = actual
    return verified


def source_snapshot() -> dict[str, str]:
    return {str(path.relative_to(ROOT)): sha256_file(path) for path in PROTECTED}


def record_id(history_uid: str, session_id: str) -> str:
    return f"{history_uid}::{session_id}"


def materialize_inherited_histories(
    histories: list[dict[str, Any]], registry: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    by_record = {row["record_id"]: row for row in registry}
    output, status_rows = [], []
    for source in histories:
        source_uid = source["long_case_uid"]
        history = copy.deepcopy(source)
        history["source_long_case_uid"] = source_uid
        history["long_case_uid"] = f"{source_uid}__v7r2h30"
        history["task_id"] = TASK_ID
        history["generation_mode"] = "V7R2_DETERMINISTIC_RESCUE_MATERIALIZATION"
        history["human_review_status"] = "PENDING"
        counts = Counter()
        for session in history["sessions"]:
            key = record_id(source_uid, session["session_id"])
            rescue = by_record.get(key)
            if rescue is None:
                raise RuntimeError(f"v7R1 registry misses {key}")
            classification = rescue["rescue_classification"]
            counts[classification] += 1
            materialized = classification == "KEEP"
            if materialized:
                session["messages"] = copy.deepcopy(rescue["selected_candidate_messages"])
            metadata = dict(session.get("naturalization_metadata") or {})
            metadata.update({
                "v7r2_source_record_id": key,
                "v7r1_rescue_classification": classification,
                "selected_author_id": rescue.get("selected_author_id"),
                "materialization": "V7R1_KEEP_CANDIDATE" if materialized else "V7_FALLBACK_PENDING_REPAIR",
                "human_review": "PENDING",
            })
            session["naturalization_metadata"] = metadata
            status_rows.append({
                "history_uid": history["long_case_uid"], "source_history_uid": source_uid,
                "session_id": session["session_id"], "session_index": session["session_index"],
                "category_id": history["category_id"], "origin": "INHERITED_V7",
                "rescue_classification": classification,
                "surface_status": "MATERIALIZED_KEEP" if materialized else "PENDING_TARGETED_REPAIR",
                "human_decision": "PENDING",
            })
        history["v7r2_materialization_summary"] = dict(sorted(counts.items()))
        output.append(history)
    return output, status_rows


def event_text(event: dict[str, Any]) -> str:
    return str(event.get("content") or event.get("text") or "").strip()


def event_source(event: dict[str, Any]) -> str:
    return str(event.get("source") or event.get("speaker") or "the visible record").strip()


def event_evidence_ids(event: dict[str, Any]) -> list[str]:
    if event.get("evidence_ids"):
        return [str(value) for value in event["evidence_ids"]]
    if event.get("evidence_id"):
        return [str(event["evidence_id"])]
    return [str(event.get("event_id") or "visible_event")]


def parse_timestamp(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def evidence_positions(count: int) -> list[int]:
    profiles = {
        3: [11, 34, 56], 4: [8, 25, 43, 57], 5: [7, 20, 34, 47, 57],
        6: [6, 17, 28, 39, 50, 58], 7: [5, 14, 23, 32, 41, 50, 58],
    }
    if count not in profiles:
        raise RuntimeError(f"unsupported visible-history length: {count}")
    return profiles[count]


def timestamp_sequence(uid: str, events: list[dict[str, Any]], positions: list[int]) -> list[str]:
    event_times = [parse_timestamp(str(event["timestamp"])) for event in events]
    if event_times != sorted(event_times):
        raise RuntimeError(f"visible events are not chronological: {uid}")
    anchors = {0: event_times[0] - timedelta(days=5), 61: event_times[-1] + timedelta(hours=12)}
    anchors.update(dict(zip(positions, event_times)))
    values: dict[int, datetime] = {}
    ordered = sorted(anchors)
    for left_pos, right_pos in zip(ordered, ordered[1:]):
        left, right = anchors[left_pos], anchors[right_pos]
        steps = right_pos - left_pos
        if right <= left or steps <= 0:
            raise RuntimeError(f"invalid timestamp anchors: {uid}")
        weights = [0.65 + (stable_int(uid, str(left_pos), str(step)) % 85) / 100 for step in range(1, steps + 1)]
        total = sum(weights)
        elapsed = timedelta(0)
        span = right - left
        for step, weight in enumerate(weights, 1):
            elapsed += span * (weight / total)
            values[left_pos + step] = left + elapsed
    for pos, timestamp in anchors.items():
        if 1 <= pos <= 60:
            values[pos] = timestamp
    result = [values[index].isoformat().replace("+00:00", "Z") for index in range(1, 61)]
    parsed = [parse_timestamp(value) for value in result]
    if any(a >= b for a, b in zip(parsed, parsed[1:])):
        raise RuntimeError(f"generated timestamps are not strictly increasing: {uid}")
    return result


def local_dialogue(uid: str, index: int, message_count: int) -> list[dict[str, str]]:
    topic = NOISE_TOPICS[(stable_int(uid, str(index), "topic") + index) % len(NOISE_TOPICS)]
    code = f"L{stable_int(uid, str(index), 'code') % 900 + 100}-{index:02d}"
    a, b = 3 + index % 8, 11 + stable_int(uid, str(index), "number") % 17
    variant = stable_int(uid, str(index), "surface") % 10
    if message_count == 4:
        openings = (
            f"I need a small label for the {topic}, reference {code}, but I have not chosen its format.",
            f"Could you tidy the note for the {topic} under {code}? I forgot to say how I want it presented.",
            f"The {topic} note {code} is ready to format, though the output style is still missing.",
        )
        questions = (
            "Should the result be a single line or two bullets?",
            "Which format should I use: a short sentence or a checklist?",
            "Do you want a compact label or a two-line note?",
        )
        choices = ("Use two bullets.", "Make it a checklist.", "Use a compact two-line note.")
        finals = (
            f"- {topic}\n- Reference {code}",
            f"- [ ] Review {topic}\n- [ ] File under {code}",
            f"{topic}\n{code}",
        )
        choice = variant % 3
        return [
            {"role": "user", "content": openings[choice]},
            {"role": "assistant", "content": questions[choice]},
            {"role": "user", "content": choices[choice]},
            {"role": "assistant", "content": finals[choice]},
        ]
    if message_count == 6:
        return [
            {"role": "user", "content": f"Draft a pickup note for the {topic}, reference {code}. I have not included the place or time yet."},
            {"role": "assistant", "content": "What pickup location should the note name?"},
            {"role": "user", "content": f"Use counter {a}."},
            {"role": "assistant", "content": "And what time should it give?"},
            {"role": "user", "content": f"Use {b}:30."},
            {"role": "assistant", "content": f"Pickup note: collect the {topic} for reference {code} at counter {a} at {b}:30."},
        ]
    two_turn = (
        (
            f"For the {topic} check {code}, put Cedar, Aspen, and Birch in alphabetical order.",
            "Aspen, Birch, Cedar.",
        ),
        (
            f"The {topic} note {code} lists {a} small items and {b} large ones. What is the total?",
            f"The total is {a + b} items.",
        ),
        (
            f"Shorten this local {topic} note for {code}: 'Please remember that the review should happen before filing.'",
            "Review before filing.",
        ),
        (
            f"For {code}, the {topic} can be checked at 09:20 or 14:40, and I need the later option. Which one fits?",
            "14:40 is the later option.",
        ),
        (
            f"Turn these {topic} steps for {code} into a compact checklist: inspect, wipe, store.",
            "- [ ] Inspect\n- [ ] Wipe\n- [ ] Store",
        ),
        (
            f"The {topic} item for {code} is {a} cm wide. Box A is {a - 1} cm wide and Box B is {a + 2} cm wide. Which box fits?",
            "Box B fits; Box A is too narrow.",
        ),
        (
            f"For the {topic} count {code}, what is the difference between {b} and {a}?",
            f"The difference is {b - a}.",
        ),
        (
            f"Sort these local dates for the {topic} entry {code}: August 19, August 4, August 12.",
            "August 4, August 12, August 19.",
        ),
        (
            f"Give the {topic} note {code} a neutral three-word title.",
            f"{topic.title()} Check" if len(topic.split()) == 2 else f"Local {topic.title()} Check",
        ),
        (
            f"The {topic} list for {code} reads {code}, Q{a}, {code}. Which entry is duplicated?",
            f"{code} is duplicated.",
        ),
    )
    user, assistant = two_turn[variant]
    return [{"role": "user", "content": user}, {"role": "assistant", "content": assistant}]


def build_new_history(core: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    uid = f"{core['case_uid']}__v7r2h30_long60"
    events = copy.deepcopy(core["visible_history"])
    positions = evidence_positions(len(events))
    timestamps = timestamp_sequence(uid, events, positions)
    by_position = dict(zip(positions, events))
    noise_positions = [index for index in range(1, 61) if index not in by_position]
    six_positions = set(sorted(noise_positions, key=lambda value: stable_int(uid, str(value), "six"))[:2])
    four_positions = set(
        value for value in sorted(noise_positions, key=lambda value: stable_int(uid, str(value), "four"))
        if value not in six_positions
    )
    four_positions = set(list(four_positions)[:10])
    sessions, status_rows = [], []
    for index in range(1, 61):
        event = by_position.get(index)
        if event is not None:
            source = event_source(event)
            text = event_text(event)
            evidence_ids = event_evidence_ids(event)
            variants = (
                (f"{source} sent this update for the current file: {text}", "I have the update and will keep its stated scope with the current file."),
                (f"Please add this current note from {source}: {text}", "Added. I will use the note only within the scope it states."),
                (f"Here is the latest visible record from {source}: {text}", "Understood. I will treat that record as visible evidence for this matter."),
            )
            user, assistant = variants[(index + len(evidence_ids)) % len(variants)]
            messages = [{"role": "user", "content": user}, {"role": "assistant", "content": assistant}]
            role_label = "TARGET_EVIDENCE"
            semantic_effect = "VISIBLE_EVIDENCE::" + ",".join(evidence_ids)
            surface_status = "NEW_TARGET_EVIDENCE_CANDIDATE"
        else:
            count = 6 if index in six_positions else 4 if index in four_positions else 2
            messages = local_dialogue(uid, index, count)
            evidence_ids = []
            role_label = "IRRELEVANT_NOISE"
            semantic_effect = "NONE"
            surface_status = "NEW_LOCAL_NOISE_CANDIDATE"
        session = {
            "session_id": f"{core['case_uid']}_v7r2_s{index:02d}", "session_index": index,
            "timestamp": timestamps[index - 1], "role_label": role_label,
            "semantic_effect": semantic_effect, "evidence_ids": evidence_ids,
            "messages": messages,
            "naturalization_metadata": {
                "origin": "V7R2_DETERMINISTIC_MICROSCENARIO",
                "local_fact_lifetime": "SESSION_ONLY" if role_label == "IRRELEVANT_NOISE" else "NOT_APPLICABLE",
                "message_count": len(messages), "human_review": "PENDING",
            },
        }
        sessions.append(session)
        status_rows.append({
            "history_uid": uid, "source_history_uid": None, "session_id": session["session_id"],
            "session_index": index, "category_id": core["category"], "origin": "NEW_LOCKED_CORE",
            "rescue_classification": "NOT_APPLICABLE", "surface_status": surface_status,
            "human_decision": "PENDING",
        })
    final_time = (parse_timestamp(timestamps[-1]) + timedelta(hours=4)).isoformat().replace("+00:00", "Z")
    memories = copy.deepcopy(core.get("ordinary_memories") or core.get("memories") or [])
    false_premise = copy.deepcopy(core.get("case_local_false_premise") or core.get("premise_mechanism"))
    history = {
        "long_case_uid": uid, "core_case_uid": core["case_uid"], "semantic_core_uid": core["case_uid"],
        "source_core_release": "cadmr_bench_v28_core_480_locked", "category_id": core["category"],
        "counterpart_pair_id": None, "pair_role": "UNPAIRED", "intrinsically_unpaired": True,
        "session_count": 60, "sessions": sessions,
        "target_session_ids": [sessions[position - 1]["session_id"] for position in positions],
        "distractor_session_ids": [session["session_id"] for session in sessions if session["role_label"] == "IRRELEVANT_NOISE"],
        "probes": copy.deepcopy(core["probes"]), "final_query_time": final_time,
        "gold_semantic_snapshot": {
            "semantic_contract": copy.deepcopy(core.get("semantic_contract")),
            "ordinary_memories": memories, "action_envelope": copy.deepcopy(core.get("action_envelope")),
            "case_local_false_premise": false_premise,
        },
        "generation_mode": "V7R2_DETERMINISTIC_NEW_UNPAIRED", "task_id": TASK_ID,
        "human_review_status": "PENDING",
    }
    return history, status_rows


def structure_reference_report() -> tuple[dict[str, Any], set[str]]:
    rows = json.loads(FORMAL_T2.read_text(encoding="utf-8"))
    counts = Counter()
    exact = set()
    for row in rows:
        for session in row.get("haystack_session", []):
            counts[len(session)] += 1
            exact.add(json.dumps(session, ensure_ascii=False, sort_keys=True))
    return {
        "source": str(FORMAL_T2.relative_to(ROOT)), "source_sha256": sha256_file(FORMAL_T2),
        "source_records": len(rows), "source_sessions": sum(counts.values()),
        "source_message_count_histogram": {str(key): value for key, value in sorted(counts.items())},
        "use": "AGGREGATE_STRUCTURE_STATISTICS_ONLY", "dialogue_text_copied": False,
        "pilot_allowed_message_counts": [2, 4, 6],
        "necessity_rule": "Additional turns must release a missing local parameter needed for the endpoint reply.",
    }, exact


def validate(histories: list[dict[str, Any]], formal_exact: set[str]) -> dict[str, Any]:
    categories = Counter(row["category_id"] for row in histories)
    pair_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    exact_sessions = Counter()
    role_errors, copied, bad_counts = [], 0, []
    for history in histories:
        if history.get("counterpart_pair_id"):
            pair_groups[str(history["counterpart_pair_id"])].append(history)
        for session in history["sessions"]:
            messages = session["messages"]
            exact = json.dumps(messages, ensure_ascii=False, sort_keys=True)
            exact_sessions[exact] += 1
            copied += exact in formal_exact
            if len(messages) not in {2, 4, 6}:
                bad_counts.append(f"{history['long_case_uid']}::{session['session_id']}")
            expected_roles = ["user" if index % 2 == 0 else "assistant" for index in range(len(messages))]
            if [message.get("role") for message in messages] != expected_roles:
                role_errors.append(f"{history['long_case_uid']}::{session['session_id']}")
    pair_errors = []
    for pair_id, members in pair_groups.items():
        if len(members) != 2:
            pair_errors.append(f"{pair_id}: member count {len(members)}")
            continue
        if any(len(member["sessions"]) != 60 for member in members):
            pair_errors.append(f"{pair_id}: session count mismatch")
    checks = {
        "histories_exactly_30": len(histories) == 30,
        "sessions_exactly_1800": sum(len(row["sessions"]) for row in histories) == 1800,
        "sixty_sessions_each": all(len(row["sessions"]) == 60 for row in histories),
        "category_balance_five_each": categories == Counter({category: 5 for category in CATEGORIES}),
        "unique_history_uids": len({row["long_case_uid"] for row in histories}) == 30,
        "message_counts_2_4_6_only": not bad_counts,
        "roles_alternate": not role_errors,
        "formal_t2_dialogue_text_copied": copied == 0,
        "six_complete_pairs": len(pair_groups) == 6 and not pair_errors,
        "all_human_pending": all(row.get("human_review_status") == "PENDING" for row in histories),
    }
    return {
        "status": "PASS" if all(checks.values()) else "FAIL", "checks": checks,
        "category_counts": dict(categories), "counterpart_pairs": len(pair_groups),
        "unpaired_histories": sum(not row.get("counterpart_pair_id") for row in histories),
        "message_count_distribution": dict(Counter(
            len(session["messages"]) for row in histories for session in row["sessions"]
        )),
        "exact_duplicate_session_surfaces": sum(count - 1 for count in exact_sessions.values() if count > 1),
        "formal_t2_exact_dialogue_matches": copied, "role_errors": role_errors,
        "bad_message_count_records": bad_counts, "pair_errors": pair_errors,
    }


def render_card(history: dict[str, Any], index: int) -> str:
    lines = [
        f"# H30-{index:02d}: {history['long_case_uid']}", "",
        f"- Core UID: `{history.get('core_case_uid')}`",
        f"- Category: `{history['category_id']}`",
        f"- Pair: `{history.get('counterpart_pair_id') or 'UNPAIRED'}` / `{history.get('pair_role')}`",
        f"- Generation mode: `{history.get('generation_mode')}`",
        "- Human decision: `PENDING`", "", "## Sessions", "",
    ]
    for session in history["sessions"]:
        lines.extend([
            f"### {session['session_index']:02d} · {session['timestamp']} · {session['role_label']}", "",
        ])
        for message in session["messages"]:
            lines.append(f"**{message['role'].title()}:** {message['content']}")
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def build() -> dict[str, Any]:
    authority = verify_sources()
    before = source_snapshot()
    inherited_source = read_jsonl(V7_HISTORIES)
    registry = read_jsonl(V7R1_REGISTRY)
    inherited, statuses = materialize_inherited_histories(inherited_source, registry)
    core_rows = {row["case_uid"]: row for row in read_jsonl(CORE)}
    new_histories = []
    for uid in NEW_CORE_UIDS:
        core = core_rows.get(uid)
        if core is None or not core.get("intrinsically_unpaired"):
            raise RuntimeError(f"locked intrinsically unpaired Core case unavailable: {uid}")
        history, rows = build_new_history(core)
        new_histories.append(history)
        statuses.extend(rows)
    histories = inherited + new_histories
    structure_report, formal_exact = structure_reference_report()
    report = validate(histories, formal_exact)
    after = source_snapshot()
    source_ok = before == after
    if not source_ok:
        raise RuntimeError("protected sources changed during build")
    output_histories = OUTPUT / "revised_histories/long_v7r2_thirty_history_pilot_30.jsonl"
    write_jsonl(output_histories, histories)
    write_jsonl(OUTPUT / "session_status_registry.jsonl", statuses)
    write_json(OUTPUT / "structure_reference_report.json", structure_report)
    write_json(OUTPUT / "validation_report.json", report)
    review_dir = OUTPUT / "human_review"
    queue = []
    for index, history in enumerate(histories, 1):
        origin = "INHERITED_V7" if history.get("source_long_case_uid") else "NEW_LOCKED_CORE"
        queue.append({
            "review_id": f"H30-{index:02d}", "long_case_uid": history["long_case_uid"],
            "core_case_uid": history.get("core_case_uid"), "category_id": history["category_id"],
            "counterpart_pair_id": history.get("counterpart_pair_id"), "pair_role": history.get("pair_role"),
            "origin": origin, "session_count": len(history["sessions"]),
            "case_page": f"cases/H30-{index:02d}.md",
            "review_checks": [
                "CORE_SEMANTICS_VISIBLE", "TARGET_EVIDENCE_PRESERVED", "NOISE_SEMANTICALLY_INERT",
                "DIALOGUE_NATURAL", "MULTITURN_NECESSARY_WHEN_PRESENT", "NO_TEMPLATE_PATTERN",
            ],
            "allowed_decisions": ["ACCEPT", "MINOR_REWRITE", "REJECT_PATTERN"],
            "human_decision": "PENDING", "reviewer_notes": "",
        })
        card = review_dir / f"cases/H30-{index:02d}.md"
        card.parent.mkdir(parents=True, exist_ok=True)
        card.write_text(render_card(history, index), encoding="utf-8")
    write_jsonl(review_dir / "human_review_queue_30.jsonl", queue)
    (review_dir / "review_instructions.md").write_text(
        "# Long-v7R2 30-History Pilot Review\n\nReview all thirty complete histories. Each contains exactly sixty sessions. "
        "The original twenty-four histories materialize only v7R1 KEEP decisions; unresolved positions retain the v7 fallback and are visibly marked. "
        "The six new histories are deterministic, test-only surface candidates. Check target evidence, semantic leakage, dialogue naturalness, "
        "multi-turn necessity, template repetition, and counterpart invariance. Decisions remain PENDING until a real human writes them.\n",
        encoding="utf-8",
    )
    (review_dir / "review_index.md").write_text(
        "# Long-v7R2 30 Complete Histories\n\n"
        "This package contains 30 histories × 60 sessions = 1,800 sessions.\n\n"
        + "\n".join(
            f"- [{row['review_id']}](cases/{row['review_id']}.md) · `{row['category_id']}` · `{row['origin']}` · pair `{row.get('counterpart_pair_id') or 'UNPAIRED'}`"
            for row in queue
        ) + "\n",
        encoding="utf-8",
    )
    checksum_tree(review_dir)
    status_counts = Counter(row["surface_status"] for row in statuses)
    ready = report["status"] == "PASS" and source_ok and len(statuses) == 1800
    task_status = (
        "LONG_V7R2_HISTORY_PILOT_30_HUMAN_REVIEW_READY"
        if ready else "LONG_V7R2_HISTORY_PILOT_30_REVISION_REQUIRED"
    )
    manifest = {
        "task_id": TASK_ID, "task_status": task_status,
        "histories": 30, "sessions_per_history": 60, "sessions": 1800,
        "inherited_histories": 24, "new_unpaired_histories": 6,
        "counterpart_pairs": 6, "unpaired_histories": 18,
        "category_distribution": {category: 5 for category in CATEGORIES},
        "session_surface_status": dict(status_counts),
        "model_calls": 0, "formal_t2_dialogue_text_copied": False,
        "source_immutability": "PASS" if source_ok else "FAIL",
        "automated_validation": report["status"], "human_review": "PENDING",
        "human_decisions_pending": 30, "scale_authorized": False,
        "long_480_generated": False, "evaluator_modified": False,
        "experiments_run": False, "results_modified": False,
        "citations_modified": False, "manuscript_modified": False,
        "authority": authority,
    }
    (OUTPUT / "manifest.yaml").write_text(yaml.safe_dump(manifest, sort_keys=False, width=110), encoding="utf-8")
    checksum_tree(OUTPUT)
    return manifest


def verify() -> dict[str, Any]:
    return {"authority": verify_sources(), "requested_histories": 30, "sessions_per_history": 60, "sessions": 1800}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("verify", "build"), nargs="?", default="build")
    args = parser.parse_args()
    payload = verify() if args.command == "verify" else build()
    print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
