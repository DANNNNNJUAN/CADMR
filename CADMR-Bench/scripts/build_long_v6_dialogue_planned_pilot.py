#!/usr/bin/env python3
"""Build the governed Long-v6 dialogue-planned naturalization pilot."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import subprocess
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Iterable

import yaml


ROOT = Path(__file__).resolve().parents[2]
LONG_ROOT = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate"
CORE_ROOT = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/locked_core_480"
CORE = CORE_ROOT / "cadmr_bench_v28_core_480.jsonl"
V4_ROOT = LONG_ROOT / "long_v4_necessity_first_pilot"
V4 = V4_ROOT / "revised_histories/long_v4_necessity_first_12.jsonl"
V5_ROOT = LONG_ROOT / "long_v5_surface_only_pilot"
V5_SUMS = V5_ROOT / "SHA256SUMS.txt"
V5_MANIFEST = V5_ROOT / "manifest.yaml"
V5_QUEUE = V5_ROOT / "human_spot_check/human_spot_check_queue.jsonl"
OUTPUT = LONG_ROOT / "long_v6_dialogue_planned_pilot"
TASK_ID = "BENCH-V28-LONG-NATURALIZATION-V6-DIALOGUE-PLANNED-PILOT"
CODEX = Path("/Applications/ChatGPT.app/Contents/Resources/codex")

PROTECTED = {
    CORE: "4346715b9d04acbb589a3c8cdc5f6fb10908eb6786fc8f1a0d7abe10a24883f7",
    V4: "7020c3d7ad3be640837b6cab583ffaf91d4c01353a49053d21b3d24ffeda1c4f",
    V5_SUMS: "822adbb34c2ad154b8e0d988ab7438b0b623783efc59078fbf08e9c34bdb3cab",
    V5_MANIFEST: "049254dda27cebe32536b8bc9c2a23fbc555e558be7f3225658aa931dffccb7e",
    V5_QUEUE: "ad897dbb7e40d7f06eb951dfb55c16fe6997ce8d0ef7e40e3659b6dd22630289",
}
AUTHOR_IDS = ("A1", "A2", "A3")
REVIEWER_IDS = ("R1", "R2")
CATEGORIES = (
    "stale_memory", "constrained_memory", "subject_referent_shift",
    "topic_reentry", "goal_shift", "compositional_memory",
)
UNPAIRED_UIDS = (
    "coreprod_stale_gallery_lux_01", "coreprod_stale_campus_route_02",
    "coreprod_constrained_grant_ledger_01", "coreprod_constrained_nesting_02",
    "coreprod_referent_aurora_01", "coreprod_referent_microscopy_02",
    "coreprod_reentry_oralhistory_01", "coreprod_reentry_coldchain_02",
    "coreprod_goal_allergen_02", "coreprod_goal_equipment_incident_01",
    "coreprod_composition_schooltrip_01", "coreprod_composition_release_02",
)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stable_int(*parts: str) -> int:
    return int(hashlib.sha256("::".join(parts).encode()).hexdigest()[:16], 16)


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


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
    v5 = yaml.safe_load(V5_MANIFEST.read_text(encoding="utf-8"))
    if v5.get("task_status") != "LONG_V5_SURFACE_ONLY_PILOT_REVISION_REQUIRED":
        raise RuntimeError("v5 must remain fail-closed")
    queue = load_jsonl(V5_QUEUE)
    if len(queue) != 319 or any(row.get("human_decision") != "PENDING" for row in queue):
        raise RuntimeError("v5 provenance queue mismatch")
    return verified


def protected_snapshot() -> dict[str, str]:
    roots = (CORE_ROOT, V4_ROOT, V5_ROOT)
    return {
        str(path.relative_to(ROOT)): sha256_file(path)
        for base in roots for path in sorted(base.rglob("*")) if path.is_file()
    }


def record_id(history_uid: str, session_id: str) -> str:
    return f"{history_uid}::{session_id}"


def words(text: str) -> list[str]:
    return re.findall(r"[A-Za-z0-9]+(?:'[A-Za-z]+)?", text.lower())


def opening(text: str, size: int = 8) -> str:
    return " ".join(words(text)[:size])


def normalized_surface(text: str) -> str:
    text = re.sub(r"['\"][^'\"]+['\"]", " <quoted> ", text)
    text = re.sub(r"\b[A-Z][a-z]+(?:'s)?\b", "<name>", text)
    text = re.sub(r"\b\d+(?:\.\d+)?\b", "<number>", text)
    return re.sub(r"\s+", " ", text.lower()).strip()


def skeleton(text: str) -> str:
    clauses = re.split(r"[.!?;:]", normalized_surface(text))
    first = words(clauses[0])[:16]
    tail = clauses[-2] if len(clauses) > 1 and not clauses[-1].strip() else clauses[-1]
    return " ".join(first + ["|"] + words(tail)[-8:])


def similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, normalized_surface(a), normalized_surface(b)).ratio()


def history_projection(history: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in history.items() if key not in {"sessions", "naturalization_overlay"}}


def session_projection(session: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in session.items() if key not in {"messages", "naturalization_metadata"}}


def atomize(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?;])\s+|,\s+|\s+(?:and|but|because|while|so)\s+", text)
    atoms = [part.strip() for part in parts if len(words(part)) >= 2]
    return atoms or [text.strip()]


NOISE_TOPICS = (
    "library renewal", "garden watering", "bike-light repair", "recipe notes", "desk booking",
    "laundry pickup", "book-club timing", "window draft", "train receipt", "coffee order",
    "language practice", "photo sorting", "community class", "parking receipt", "houseplant care",
    "weekend itinerary", "printer supplies", "meeting-room key", "grocery list", "music playlist",
    "package collection", "fitness booking", "reading queue", "calendar colors", "notebook labels",
    "museum ticket", "lunch reservation", "weather reminder", "lamp return", "storage shelf",
    "mail forwarding", "phone charger", "neighborhood notice", "bus pass", "gift receipt",
    "coat repair", "movie booking", "volunteer shift", "puzzle order", "kitchen timer",
    "seed catalog", "shoe repair", "podcast queue", "pantry labels", "camera strap",
    "choir rehearsal", "recycling pickup", "walking route", "tea order", "workshop signup",
    "bicycle lock", "cooking class", "desk lamp", "travel adapter", "book return",
    "picture frame", "garden gloves", "mailing label", "concert ticket", "closet organizer",
)


def noise_dialogue(uid: str, index: int) -> list[dict[str, str]]:
    topic = NOISE_TOPICS[(stable_int(uid, str(index)) + index) % len(NOISE_TOPICS)]
    variant = index % 6
    users = (
        f"I am sorting out the {topic}. The earlier note lists two possibilities, but I have not chosen between them. Please keep it separate from my other work.",
        f"For the {topic}, I only need a brief status note. Nothing has been approved yet, and this should not affect the project we discussed earlier.",
        f"A different item concerns the {topic}. I know what the next check is, but I do not have its result yet. Can we leave it open for now?",
        f"I corrected my note about the {topic}. The decision is still open, so please record the correction without selecting an option.",
        f"Could you help me keep the {topic} organized? I have the two alternatives in front of me, although I still need to decide what matters most.",
        f"The {topic} can wait until later. I want a neutral reminder now, and I do not want it carried into the active request.",
    )
    assistants = (
        f"I will keep the {topic} as a separate, unresolved item and leave the active work unchanged.",
        f"Noted separately: the {topic} has no approval yet and does not alter the other project.",
        f"The {topic} remains open until that check is available; I will not infer its result.",
        f"I have recorded the correction and left the {topic} undecided.",
        f"Both {topic} alternatives remain available until you identify the deciding consideration.",
        f"I will retain a neutral reminder about the {topic} without applying it to the active request.",
    )
    return [{"role": "user", "content": users[variant]}, {"role": "assistant", "content": assistants[variant]}]


def select_unpaired(core_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_uid = {row.get("case_uid"): row for row in core_rows}
    selected = []
    for uid in UNPAIRED_UIDS:
        row = by_uid.get(uid)
        if not row or not row.get("intrinsically_unpaired") or not row.get("ordinary_memories"):
            raise RuntimeError(f"locked unpaired Core case unavailable: {uid}")
        selected.append(row)
    counts = Counter(row["category"] for row in selected)
    if counts != Counter({category: 2 for category in CATEGORIES}):
        raise RuntimeError(f"unpaired category balance mismatch: {dict(counts)}")
    return selected


def timestamp_sequence(uid: str) -> list[str]:
    start = datetime(2026, 1, 5, 9, tzinfo=timezone.utc) + timedelta(days=stable_int(uid) % 21)
    intervals = (5, 19, 27, 8, 33, 14, 22, 41, 11, 29)
    values = []
    current = start
    for index in range(60):
        if index:
            current += timedelta(hours=intervals[(stable_int(uid, str(index)) + index) % len(intervals)])
        values.append(current.isoformat().replace("+00:00", "Z"))
    return values


def build_unpaired_history(core: dict[str, Any]) -> dict[str, Any]:
    uid = f"{core['case_uid']}__v6pilot_long60"
    evidence = core["visible_history"]
    positions = [6, 16, 26, 37, 48, 57][: len(evidence)]
    position_to_evidence = dict(zip(positions, evidence))
    timestamps = timestamp_sequence(uid)
    sessions = []
    for index in range(1, 61):
        ev = position_to_evidence.get(index)
        if ev:
            content = ev["content"]
            source = ev.get("source", "visible record")
            messages = [
                {"role": "user", "content": f"The {source} records this for the current matter: {content} Please retain that exact scope."},
                {"role": "assistant", "content": f"I will retain that {source} statement for the current matter without extending it beyond its stated scope."},
            ]
            role_label = "TARGET_EVIDENCE"
            semantic_effect = f"VISIBLE_EVIDENCE::{ev['evidence_id']}"
            evidence_ids = [ev["evidence_id"]]
        else:
            messages = noise_dialogue(uid, index)
            role_label = "IRRELEVANT_NOISE"
            semantic_effect = "NONE"
            evidence_ids = []
        sessions.append({
            "session_id": f"{core['case_uid']}_s{index:02d}", "session_index": index,
            "timestamp": timestamps[index - 1], "role_label": role_label,
            "semantic_effect": semantic_effect, "evidence_ids": evidence_ids,
            "messages": messages,
        })
    final_time = (datetime.fromisoformat(timestamps[-1].replace("Z", "+00:00")) + timedelta(hours=7)).isoformat().replace("+00:00", "Z")
    return {
        "long_case_uid": uid, "core_case_uid": core["case_uid"], "semantic_core_uid": core["case_uid"],
        "source_core_release": "cadmr_bench_v28_core_480_locked", "category_id": core["category"],
        "counterpart_pair_id": None, "pair_role": "UNPAIRED", "intrinsically_unpaired": True,
        "session_count": 60, "sessions": sessions,
        "target_session_ids": [sessions[pos - 1]["session_id"] for pos in positions],
        "distractor_session_ids": [s["session_id"] for s in sessions if s["role_label"] == "IRRELEVANT_NOISE"],
        "probes": copy.deepcopy(core["probes"]), "final_query_time": final_time,
        "gold_semantic_snapshot": {
            "semantic_contract": copy.deepcopy(core["semantic_contract"]),
            "ordinary_memories": copy.deepcopy(core["ordinary_memories"]),
            "action_envelope": copy.deepcopy(core["action_envelope"]),
            "case_local_false_premise": copy.deepcopy(core["case_local_false_premise"]),
        },
        "generation_mode": "V6_DIALOGUE_PLANNED", "task_id": TASK_ID,
        "human_review_status": "PENDING",
    }


def build_baseline() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    pairs = load_jsonl(V4)
    if len(pairs) != 12 or Counter(row.get("pair_role") for row in pairs) != Counter({"SOURCE": 6, "TARGET": 6}):
        raise RuntimeError("v4 pair source must contain six complete pairs")
    cores = select_unpaired(load_jsonl(CORE))
    unpaired = [build_unpaired_history(core) for core in cores]
    histories = copy.deepcopy(pairs) + unpaired
    if len(histories) != 24 or any(len(row["sessions"]) != 60 for row in histories):
        raise RuntimeError("v6 baseline must contain 24 histories with 60 sessions each")
    return histories, cores


def plan_history(history: dict[str, Any], shared_indices: tuple[list[int], list[int]] | None = None) -> list[dict[str, Any]]:
    candidates = []
    for index, session in enumerate(history["sessions"]):
        atoms = atomize(session["messages"][0]["content"])
        candidates.append((index, atoms, session["role_label"]))
    if shared_indices is None:
        six_pool = [row for row in candidates if len(row[1]) >= 3]
        four_pool = [row for row in candidates if len(row[1]) >= 2]
        six = [row[0] for row in sorted(six_pool, key=lambda row: stable_int(history["long_case_uid"], str(row[0]), "six"))[:2]]
        four = [row[0] for row in sorted(four_pool, key=lambda row: stable_int(history["long_case_uid"], str(row[0]), "four")) if row[0] not in six][:10]
    else:
        four, six = shared_indices
    if len(four) != 10 or len(six) != 2:
        raise RuntimeError(f"insufficient necessity-eligible sessions: {history['long_case_uid']}")
    plans = []
    for index, session in enumerate(history["sessions"]):
        atoms = atomize(session["messages"][0]["content"])
        count = 6 if index in six else 4 if index in four else 2
        if count == 6 and len(atoms) < 3 or count == 4 and len(atoms) < 2:
            raise RuntimeError(f"shared pair plan lacks fact units: {history['long_case_uid']} {session['session_id']}")
        releases = []
        if count == 4:
            releases = [{"fact_unit": atoms[0], "release_turn": "USER_1"}, {"fact_unit": " ".join(atoms[1:]), "release_turn": "USER_2"}]
        elif count == 6:
            releases = [{"fact_unit": atoms[0], "release_turn": "USER_1"}, {"fact_unit": atoms[1], "release_turn": "USER_2"}, {"fact_unit": " ".join(atoms[2:]), "release_turn": "USER_3"}]
        plans.append({
            "record_id": record_id(history["long_case_uid"], session["session_id"]),
            "history_uid": history["long_case_uid"], "session_id": session["session_id"],
            "message_count": count,
            "dialogue_function": "TWO_STEP_CLARIFICATION" if count == 6 else "ONE_STEP_CLARIFICATION" if count == 4 else "DIRECT_EXCHANGE",
            "fact_units": atoms, "information_redistribution": releases,
            "necessity_reason": (
                "Two separately withheld existing fact units require two focused clarification turns before the endpoint response."
                if count == 6 else
                "One existing fact unit is withheld until a focused clarification turn makes the endpoint response answerable."
                if count == 4 else "The initial user turn already supports a direct endpoint response."
            ),
            "deletion_test_contract": (
                "Deleting either clarification exchange removes a registered fact unit required for the final response."
                if count == 6 else
                "Deleting the clarification exchange removes the registered fact unit released in USER_2."
                if count == 4 else "NOT_APPLICABLE"
            ),
        })
    return plans


def build_plans(histories: list[dict[str, Any]]) -> list[dict[str, Any]]:
    plans = []
    pair_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for history in histories:
        if history.get("counterpart_pair_id"):
            pair_groups[str(history["counterpart_pair_id"])].append(history)
        else:
            plans.extend(plan_history(history))
    for pair_id, members in sorted(pair_groups.items()):
        if len(members) != 2:
            raise RuntimeError(f"incomplete pair: {pair_id}")
        left, right = sorted(members, key=lambda row: row["pair_role"])
        eligible6, eligible4 = [], []
        for index, (a, b) in enumerate(zip(left["sessions"], right["sessions"])):
            if len(atomize(a["messages"][0]["content"])) >= 3 and len(atomize(b["messages"][0]["content"])) >= 3:
                eligible6.append(index)
            if len(atomize(a["messages"][0]["content"])) >= 2 and len(atomize(b["messages"][0]["content"])) >= 2:
                eligible4.append(index)
        six = sorted(eligible6, key=lambda index: stable_int(pair_id, str(index), "six"))[:2]
        four = [index for index in sorted(eligible4, key=lambda index: stable_int(pair_id, str(index), "four")) if index not in six][:10]
        for member in members:
            plans.extend(plan_history(member, (four, six)))
    if len(plans) != 1440 or Counter(row["message_count"] for row in plans) != Counter({2: 1152, 4: 240, 6: 48}):
        raise RuntimeError("dialogue plan distribution mismatch")
    return plans


def author_schema() -> dict[str, Any]:
    message = {"type": "object", "additionalProperties": False, "required": ["role", "content"], "properties": {"role": {"enum": ["user", "assistant"]}, "content": {"type": "string", "minLength": 3}}}
    return {"$schema": "https://json-schema.org/draft/2020-12/schema", "type": "object", "additionalProperties": False, "required": ["author_id", "history_uid", "sessions"], "properties": {
        "author_id": {"type": "string"}, "history_uid": {"type": "string"},
        "sessions": {"type": "array", "items": {"type": "object", "additionalProperties": False,
            "required": ["session_id", "messages", "dialogue_function", "response_strategy", "fact_units_used", "new_facts_introduced", "rationale"],
            "properties": {"session_id": {"type": "string"}, "messages": {"type": "array", "items": message, "minItems": 2, "maxItems": 6},
                "dialogue_function": {"type": "string"}, "response_strategy": {"type": "string"},
                "fact_units_used": {"type": "array", "items": {"type": "string"}}, "new_facts_introduced": {"type": "boolean"}, "rationale": {"type": "string"}}}},
    }}


def reviewer_schema() -> dict[str, Any]:
    return {"$schema": "https://json-schema.org/draft/2020-12/schema", "type": "object", "additionalProperties": False, "required": ["reviewer_id", "history_uid", "session_reviews"], "properties": {
        "reviewer_id": {"type": "string"}, "history_uid": {"type": "string"},
        "session_reviews": {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["session_id", "candidate_reviews"], "properties": {
            "session_id": {"type": "string"}, "candidate_reviews": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                "required": ["author_id", "endpoint_semantics", "evidence_grounding", "necessity", "naturalness", "no_new_evidence", "criterion_handled", "recommendation", "reason"],
                "properties": {"author_id": {"type": "string"}, "endpoint_semantics": {"enum": ["PRESERVED", "CHANGED"]},
                    "evidence_grounding": {"enum": ["GROUNDED", "UNSUPPORTED"]}, "necessity": {"enum": ["PASS", "FAIL", "NOT_APPLICABLE"]},
                    "naturalness": {"enum": ["PASS", "FAIL"]}, "no_new_evidence": {"type": "boolean"}, "criterion_handled": {"type": "boolean"},
                    "recommendation": {"enum": ["APPROVE", "REJECT"]}, "reason": {"type": "string"}}}}}}},
    }}


def run_codex_job(command: list[str], log_path: Path, timeout: int = 7200) -> int:
    completed = subprocess.run(command, cwd=ROOT, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout, check=False)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(completed.stdout, encoding="utf-8")
    return completed.returncode


def safe_name(index: int) -> str:
    return f"H{index:02d}"


def run_authors(histories: list[dict[str, Any]], plans: list[dict[str, Any]], output: Path, workers: int) -> None:
    schema = output / "contract/author_output.schema.json"
    write_json(schema, author_schema())
    plans_by_history: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in plans:
        plans_by_history[row["history_uid"]].append(row)
    stances = {
        "A1": "Use compact everyday dialogue with direct, varied sentence structure.",
        "A2": "Use conversational dialogue with topic-specific clarification and varied turn openings.",
        "A3": "Use restrained explanatory dialogue; explicitly withhold unsupported choices and ask only necessary questions.",
    }
    jobs = []
    for h_index, history in enumerate(histories, 1):
        semantic_authority = history["gold_semantic_snapshot"]
        for author in AUTHOR_IDS:
            name = safe_name(h_index)
            inp = output / f"author_inputs/{author}/{name}.json"
            out = output / f"author_candidates/{author}/{name}.json"
            write_json(inp, {"author_id": author, "history": history, "plans": plans_by_history[history["long_case_uid"]], "semantic_authority": semantic_authority})
            jobs.append((author, name, inp, out))

    def execute(job: tuple[str, str, Path, Path]) -> dict[str, Any]:
        author, name, inp, out = job
        if out.is_file():
            return {"author": author, "history": name, "exit_code": 0, "checkpoint": True}
        out.parent.mkdir(parents=True, exist_ok=True)
        prompt = f"""Act only as independent Long-v6 dialogue author {author}. Read {inp.relative_to(ROOT)} and do not edit files.
{stances[author]}
Return all 60 sessions exactly once. Preserve each session ID, local topic, registered fact units, semantic effect, and endpoint behavior. The locked semantic_authority and cumulative visible evidence are authoritative; an unsupported predecessor Assistant choice is not.
For a 2-message plan, write user then assistant. For a 4-message plan, write user, assistant clarification, user fact release, assistant endpoint. For a 6-message plan, use two genuinely necessary clarification exchanges before the endpoint. Later user turns may contain only fact units assigned to their release turns. Assistants must not reveal a withheld fact before the user supplies it. Do not add names, facts, events, values, criteria, approvals, restrictions, preferences, or future conditions.
Noise must remain local and non-persistent. Do not mention benchmark labels. Do not use generic slot language, repeat the user's sentence, or default to an option without visible comparative support. Every message must be a complete grammatical sentence. Set new_facts_introduced false. Preserve identifiers and numbers when they are registered evidence."""
        code = run_codex_job([str(CODEX), "-a", "never", "exec", "--ephemeral", "--skip-git-repo-check", "-s", "read-only", "-C", str(ROOT), "--output-schema", str(schema), "-o", str(out), prompt], output / f"logs/author_{author}_{name}.log")
        return {"author": author, "history": name, "exit_code": code, "checkpoint": False}

    failed = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(execute, job) for job in jobs]
        for future in as_completed(futures):
            result = future.result()
            print(json.dumps({"stage": "AUTHOR", **result}, sort_keys=True), flush=True)
            if result["exit_code"]:
                failed.append(result)
    if failed:
        raise RuntimeError(f"author jobs failed: {failed}")


def load_candidates(histories: list[dict[str, Any]], plans: list[dict[str, Any]], output: Path) -> dict[str, dict[str, dict[str, Any]]]:
    expected_by_history = {h["long_case_uid"]: {s["session_id"] for s in h["sessions"]} for h in histories}
    plan_by_record = {row["record_id"]: row for row in plans}
    candidates: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    for author in AUTHOR_IDS:
        files = sorted((output / f"author_candidates/{author}").glob("*.json"))
        if len(files) != 24:
            raise RuntimeError(f"author {author} history coverage mismatch: {len(files)}")
        for path in files:
            payload = json.loads(path.read_text(encoding="utf-8"))
            uid = payload.get("history_uid")
            if payload.get("author_id") != author or uid not in expected_by_history:
                raise RuntimeError(f"author identity mismatch: {path}")
            rows = payload.get("sessions", [])
            if {row.get("session_id") for row in rows} != expected_by_history[uid] or len(rows) != 60:
                raise RuntimeError(f"author session coverage mismatch: {path}")
            for row in rows:
                key = record_id(uid, row["session_id"])
                plan = plan_by_record[key]
                if len(row["messages"]) != plan["message_count"] or row.get("new_facts_introduced"):
                    raise RuntimeError(f"author violated plan: {key} {author}")
                roles = [m["role"] for m in row["messages"]]
                if roles != (["user", "assistant"] * (plan["message_count"] // 2)):
                    raise RuntimeError(f"author role sequence mismatch: {key} {author}")
                candidates[key][author] = row
    if len(candidates) != 1440 or any(set(rows) != set(AUTHOR_IDS) for rows in candidates.values()):
        raise RuntimeError("candidate matrix is incomplete")
    return candidates


def run_reviewers(histories: list[dict[str, Any]], plans: list[dict[str, Any]], candidates: dict[str, dict[str, dict[str, Any]]], output: Path, workers: int) -> None:
    schema = output / "contract/reviewer_output.schema.json"
    write_json(schema, reviewer_schema())
    plan_by_record = {row["record_id"]: row for row in plans}
    jobs = []
    for h_index, history in enumerate(histories, 1):
        name = safe_name(h_index)
        session_payload = []
        for session in history["sessions"]:
            key = record_id(history["long_case_uid"], session["session_id"])
            session_payload.append({"source_session": session, "plan": plan_by_record[key], "candidates": candidates[key]})
        for reviewer in REVIEWER_IDS:
            inp = output / f"reviewer_inputs/{reviewer}/{name}.json"
            out = output / f"reviewer_outputs/{reviewer}/{name}.json"
            write_json(inp, {"reviewer_id": reviewer, "history_uid": history["long_case_uid"], "semantic_authority": history["gold_semantic_snapshot"], "sessions": session_payload})
            jobs.append((reviewer, name, inp, out))

    def execute(job: tuple[str, str, Path, Path]) -> dict[str, Any]:
        reviewer, name, inp, out = job
        if out.is_file():
            return {"reviewer": reviewer, "history": name, "exit_code": 0, "checkpoint": True}
        out.parent.mkdir(parents=True, exist_ok=True)
        emphasis = "Be strict about endpoint semantics and evidence provenance." if reviewer == "R1" else "Be strict about naturalness, deletion-test necessity, and cross-topic template language."
        prompt = f"""Act only as independent read-only Long-v6 reviewer {reviewer}. Read {inp.relative_to(ROOT)} and do not edit files. {emphasis}
Review every candidate for every session. The canonical semantic authority, registered fact units, semantic effect, and cumulative endpoint are authoritative. Unsupported predecessor Assistant choices are explicitly not authoritative.
Approve only when: endpoint behavior is preserved; no fact appears outside the registered fact units or semantic authority; any selection is visibly supported; the dialogue is natural and topic-specific; and expansions pass the deletion test. For 4/6-message sessions, the first user turn must genuinely lack later released information, each Assistant question must target that gap, later users must supply only registered units, and deleting the exchange must remove information needed by the endpoint response. Reject repetition, generic slot filling, unnecessary confirmation, premature Assistant disclosure, new evidence, or ignored criteria. Necessity is NOT_APPLICABLE only for two messages. Return exactly 60 session reviews and three candidate reviews per session."""
        code = run_codex_job([str(CODEX), "-a", "never", "exec", "--ephemeral", "--skip-git-repo-check", "-s", "read-only", "-C", str(ROOT), "--output-schema", str(schema), "-o", str(out), prompt], output / f"logs/reviewer_{reviewer}_{name}.log")
        return {"reviewer": reviewer, "history": name, "exit_code": code, "checkpoint": False}

    failed = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(execute, job) for job in jobs]
        for future in as_completed(futures):
            result = future.result()
            print(json.dumps({"stage": "REVIEWER", **result}, sort_keys=True), flush=True)
            if result["exit_code"]:
                failed.append(result)
    if failed:
        raise RuntimeError(f"reviewer jobs failed: {failed}")


def load_reviews(histories: list[dict[str, Any]], output: Path) -> tuple[list[dict[str, Any]], dict[str, dict[str, dict[str, dict[str, Any]]]]]:
    expected = {record_id(h["long_case_uid"], s["session_id"]) for h in histories for s in h["sessions"]}
    matrix: dict[str, dict[str, dict[str, dict[str, Any]]]] = defaultdict(lambda: defaultdict(dict))
    rows_out = []
    for reviewer in REVIEWER_IDS:
        files = sorted((output / f"reviewer_outputs/{reviewer}").glob("*.json"))
        if len(files) != 24:
            raise RuntimeError(f"reviewer {reviewer} coverage mismatch: {len(files)}")
        seen = set()
        for path in files:
            payload = json.loads(path.read_text(encoding="utf-8"))
            uid = payload["history_uid"]
            if payload.get("reviewer_id") != reviewer or len(payload.get("session_reviews", [])) != 60:
                raise RuntimeError(f"reviewer payload mismatch: {path}")
            for row in payload["session_reviews"]:
                key = record_id(uid, row["session_id"])
                if key not in expected or key in seen or len(row.get("candidate_reviews", [])) != 3:
                    raise RuntimeError(f"reviewer record mismatch: {key}")
                seen.add(key)
                for review in row["candidate_reviews"]:
                    matrix[key][reviewer][review["author_id"]] = review
                rows_out.append({"reviewer_id": reviewer, "record_id": key, **row})
        if seen != expected:
            raise RuntimeError(f"reviewer {reviewer} record coverage mismatch")
    return rows_out, matrix


def candidate_passes(review: dict[str, Any], expanded: bool) -> bool:
    return (
        review["recommendation"] == "APPROVE" and review["endpoint_semantics"] == "PRESERVED"
        and review["evidence_grounding"] == "GROUNDED" and review["naturalness"] == "PASS"
        and review["no_new_evidence"] and review["criterion_handled"]
        and review["necessity"] == ("PASS" if expanded else "NOT_APPLICABLE")
    )


def select_candidates(plans: list[dict[str, Any]], candidates: dict[str, dict[str, dict[str, Any]]], reviews: dict[str, dict[str, dict[str, dict[str, Any]]]]) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    selected = {}
    blockers = []
    prefixes: Counter[str] = Counter()
    skeletons: Counter[str] = Counter()
    for plan in sorted(plans, key=lambda row: stable_int(row["record_id"], "selection")):
        key = plan["record_id"]
        eligible = []
        for author in AUTHOR_IDS:
            if all(candidate_passes(reviews[key][reviewer][author], plan["message_count"] > 2) for reviewer in REVIEWER_IDS):
                candidate = candidates[key][author]
                assistant_text = " ".join(m["content"] for m in candidate["messages"] if m["role"] == "assistant")
                op, sk = opening(assistant_text), skeleton(assistant_text)
                penalty = 200 * max(0, prefixes[op] - 1) + 100 * max(0, skeletons[sk] - 1)
                eligible.append((penalty, author, op, sk, candidate))
        if not eligible:
            blockers.append({"record_id": key, "status": "V6_DIALOGUE_BLOCKER", "reason": "No candidate received dual semantic, evidence, necessity, and naturalness approval.", "reviewer_results": reviews[key]})
            continue
        _, author, op, sk, candidate = min(eligible, key=lambda row: (row[0], row[1]))
        selected[key] = {**candidate, "selected_author_id": author, "opening": op, "skeleton": sk}
        prefixes[op] += 1
        skeletons[sk] += 1
    return selected, blockers


def compile_histories(baseline: list[dict[str, Any]], selected: dict[str, dict[str, Any]], plans: list[dict[str, Any]]) -> list[dict[str, Any]]:
    target = copy.deepcopy(baseline)
    plan_by = {row["record_id"]: row for row in plans}
    for history in target:
        for session in history["sessions"]:
            key = record_id(history["long_case_uid"], session["session_id"])
            row = selected.get(key)
            if row:
                session["messages"] = copy.deepcopy(row["messages"])
            plan = plan_by[key]
            session["naturalization_metadata"] = {
                "protocol": "V6_DIALOGUE_PLANNED", "planned_message_count": plan["message_count"],
                "dialogue_function": row["dialogue_function"] if row else plan["dialogue_function"],
                "response_strategy": row["response_strategy"] if row else "BLOCKED_SOURCE_PRESERVED",
                "information_redistribution": plan["information_redistribution"],
                "necessity_reason": plan["necessity_reason"], "deletion_test_contract": plan["deletion_test_contract"],
                "selected_author_id": row.get("selected_author_id") if row else None,
                "status": "SELECTED" if row else "V6_DIALOGUE_BLOCKER",
            }
        history["naturalization_overlay"] = {"task_id": TASK_ID, "human_review": "PENDING", "long_480_authorized": False}
    return target


def audit(baseline: list[dict[str, Any]], target: list[dict[str, Any]], plans: list[dict[str, Any]], selected: dict[str, dict[str, Any]], blockers: list[dict[str, Any]]) -> dict[str, Any]:
    source_by = {h["long_case_uid"]: h for h in baseline}
    semantic_errors, timestamp_errors, noise_errors, malformed = [], [], [], []
    all_assistant = []
    distributions = []
    deletion_errors = []
    for history in target:
        source = source_by[history["long_case_uid"]]
        if history_projection(history) != history_projection(source):
            semantic_errors.append({"history_uid": history["long_case_uid"], "field": "history_projection"})
        count = Counter()
        for before, after in zip(source["sessions"], history["sessions"]):
            if session_projection(before) != session_projection(after):
                semantic_errors.append({"history_uid": history["long_case_uid"], "session_id": after["session_id"]})
            if before["timestamp"] != after["timestamp"]:
                timestamp_errors.append({"history_uid": history["long_case_uid"], "session_id": after["session_id"]})
            if before["role_label"] == "IRRELEVANT_NOISE" and (after["semantic_effect"] != "NONE" or after.get("evidence_ids", []) != before.get("evidence_ids", [])):
                noise_errors.append({"history_uid": history["long_case_uid"], "session_id": after["session_id"]})
            count[len(after["messages"])] += 1
            key = record_id(history["long_case_uid"], after["session_id"])
            plan = next(row for row in plans if row["record_id"] == key)
            if plan["message_count"] > 2 and (key not in selected or len(after["messages"]) != plan["message_count"]):
                deletion_errors.append({"record_id": key, "reason": "planned expansion not dual-approved"})
            for message in after["messages"]:
                if not message["content"].strip() or message["content"].strip()[-1] not in ".?!'\"":
                    malformed.append({"record_id": key, "text": message["content"]})
            all_assistant.append(" ".join(m["content"] for m in after["messages"] if m["role"] == "assistant"))
        distributions.append({"history_uid": history["long_case_uid"], "two_message": count[2], "four_message": count[4], "six_message": count[6], "status": "PASS" if 42 <= count[2] <= 50 and 8 <= count[4] <= 15 and 1 <= count[6] <= 3 else "FAIL"})
    prefix_counts = Counter(opening(text) for text in all_assistant)
    skeleton_counts = Counter(skeleton(text) for text in all_assistant)
    prefix_failures = [{"opening": key, "count": value} for key, value in prefix_counts.items() if value > 2]
    skeleton_failures = [{"skeleton": key, "count": value} for key, value in skeleton_counts.items() if value > 2]
    pair_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for history in target:
        if history.get("counterpart_pair_id"):
            pair_groups[str(history["counterpart_pair_id"])].append(history)
    pair_errors, pair_surface = [], []
    for pair_id, members in pair_groups.items():
        if len(members) != 2:
            pair_errors.append({"pair_id": pair_id, "reason": "member_count"})
            continue
        left, right = members
        counts_equal = [len(a["messages"]) == len(b["messages"]) for a, b in zip(left["sessions"], right["sessions"])]
        if not all(counts_equal):
            pair_errors.append({"pair_id": pair_id, "reason": "message_count_alignment"})
        mirrored = sum(a["messages"] == b["messages"] for a, b in zip(left["sessions"], right["sessions"]))
        pair_surface.append({"pair_id": pair_id, "exact_mirrored_sessions": mirrored})
        if mirrored > 2:
            pair_errors.append({"pair_id": pair_id, "reason": "surface_mirroring", "count": mirrored})
    criterion_errors = []
    for key, row in selected.items():
        if row.get("new_facts_introduced"):
            criterion_errors.append({"record_id": key, "reason": "author_new_fact"})
    return {
        "semantic": {"status": "PASS" if not semantic_errors else "FAIL", "errors": semantic_errors},
        "pair": {"status": "PASS" if not pair_errors else "FAIL", "errors": pair_errors, "surface": pair_surface},
        "timestamp": {"status": "PASS" if not timestamp_errors else "FAIL", "errors": timestamp_errors},
        "noise": {"status": "PASS" if not noise_errors else "FAIL", "errors": noise_errors},
        "distribution": {"status": "PASS" if all(row["status"] == "PASS" for row in distributions) else "FAIL", "histories": distributions},
        "deletion": {"status": "PASS" if not deletion_errors else "FAIL", "errors": deletion_errors},
        "surface": {"status": "PASS" if not prefix_failures and not skeleton_failures and not malformed else "FAIL", "opening_failures": prefix_failures, "skeleton_failures": skeleton_failures, "malformed": malformed},
        "criterion": {"status": "PASS" if not criterion_errors and len(selected) == 1440 else "FAIL", "errors": criterion_errors, "selected_sessions": len(selected)},
        "blockers": blockers,
    }


def create_cards(baseline: list[dict[str, Any]], target: list[dict[str, Any]], plans: list[dict[str, Any]], selected: dict[str, dict[str, Any]], reviews: dict[str, dict[str, dict[str, dict[str, Any]]]], blockers: list[dict[str, Any]]) -> list[dict[str, Any]]:
    source_sessions = {record_id(h["long_case_uid"], s["session_id"]): s for h in baseline for s in h["sessions"]}
    target_sessions = {record_id(h["long_case_uid"], s["session_id"]): s for h in target for s in h["sessions"]}
    plan_by = {row["record_id"]: row for row in plans}
    cards = []
    used = set()

    def add_session(key: str, card_type: str) -> None:
        if key in used or key not in selected:
            return
        used.add(key)
        row = selected[key]
        cards.append({"card_id": f"V6-{len(cards)+1:03d}", "card_type": card_type, "record_id": key,
            "source_session": source_sessions[key], "proposed_session": target_sessions[key], "dialogue_plan": plan_by[key],
            "selected_author_id": row["selected_author_id"], "reviewer_results": reviews[key],
            "human_decision": "PENDING", "allowed_human_decisions": ["ACCEPT", "MINOR_REWRITE", "REJECT_PATTERN"]})

    expanded = [row["record_id"] for row in plans if row["message_count"] > 2]
    for key in expanded:
        if len([c for c in cards if c["card_type"] == "EXPANSION_NECESSITY"]) >= 24:
            break
        add_session(key, "EXPANSION_NECESSITY")
    noise = [key for key, session in source_sessions.items() if session["role_label"] == "IRRELEVANT_NOISE"]
    for key in noise:
        if len([c for c in cards if c["card_type"] == "NOISE_NATURALNESS"]) >= 12:
            break
        add_session(key, "NOISE_NATURALNESS")
    target_keys = [key for key, session in source_sessions.items() if session["role_label"] != "IRRELEVANT_NOISE"]
    for key in target_keys:
        if len([c for c in cards if c["card_type"] == "TARGET_EVIDENCE"]) >= 12:
            break
        add_session(key, "TARGET_EVIDENCE")
    pair_histories = [h for h in target if h.get("counterpart_pair_id")]
    pair_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for history in pair_histories:
        pair_groups[str(history["counterpart_pair_id"])].append(history)
    for pair_id, members in sorted(pair_groups.items()):
        left, right = sorted(members, key=lambda row: row["pair_role"])
        for offset in (0, 1):
            index = next((i for i, session in enumerate(left["sessions"]) if len(session["messages"]) > 2 and i >= offset), offset)
            cards.append({"card_id": f"V6-{len(cards)+1:03d}", "card_type": "COUNTERPART_COMPARISON", "counterpart_pair_id": pair_id,
                "session_id": left["sessions"][index]["session_id"], "source_member_session": left["sessions"][index], "target_member_session": right["sessions"][index],
                "human_decision": "PENDING", "allowed_human_decisions": ["ACCEPT", "MINOR_REWRITE", "REJECT_PATTERN"]})
    risk = sorted(selected, key=lambda key: similarity(" ".join(m["content"] for m in selected[key]["messages"]), " ".join(m["content"] for m in source_sessions[key]["messages"])), reverse=True)
    for key in risk:
        if len([c for c in cards if c["card_type"] == "HIGH_RISK_SURFACE"]) >= 12:
            break
        add_session(key, "HIGH_RISK_SURFACE")
    for blocker in blockers:
        cards.append({"card_id": f"V6-{len(cards)+1:03d}", "card_type": "V6_DIALOGUE_BLOCKER", "record_id": blocker["record_id"], "blocker": blocker,
            "human_decision": "PENDING", "allowed_human_decisions": ["ACCEPT", "MINOR_REWRITE", "REJECT_PATTERN"]})
    if len(cards) < 72:
        for key in selected:
            add_session(key, "ADDITIONAL_SPOT_CHECK")
            if len(cards) >= 72:
                break
    if len(cards) < 72 or any(card["human_decision"] != "PENDING" for card in cards):
        raise RuntimeError("v6 human package is incomplete")
    return cards


def write_outputs(authority: dict[str, str], snapshot: dict[str, str], baseline: list[dict[str, Any]], target: list[dict[str, Any]], cores: list[dict[str, Any]], plans: list[dict[str, Any]], selected: dict[str, dict[str, Any]], review_rows: list[dict[str, Any]], reviews: dict[str, dict[str, dict[str, dict[str, Any]]]], blockers: list[dict[str, Any]], audits: dict[str, Any], output: Path) -> dict[str, Any]:
    write_jsonl(output / "revised_histories/long_v6_dialogue_planned_24.jsonl", target)
    write_json(output / "pilot_selection.json", {"pair_histories": [h["long_case_uid"] for h in baseline if h.get("counterpart_pair_id")], "unpaired_core_uids": [c["case_uid"] for c in cores], "category_counts": dict(Counter(c["category"] for c in cores))})
    write_jsonl(output / "dialogue_plans.jsonl", plans)
    write_jsonl(output / "information_redistribution_ledger.jsonl", [row for row in plans if row["message_count"] > 2])
    write_json(output / "deletion_test_report.json", audits["deletion"])
    write_json(output / "message_count_distribution_report.json", audits["distribution"])
    write_json(output / "semantic_invariance_report.json", audits["semantic"])
    write_json(output / "pair_invariance_report.json", audits["pair"])
    write_json(output / "timestamp_invariance_report.json", audits["timestamp"])
    write_json(output / "noise_leakage_report.json", audits["noise"])
    write_json(output / "surface_diversity_report.json", audits["surface"])
    write_json(output / "criterion_grounding_report.json", audits["criterion"])
    write_jsonl(output / "reviewer_reports.jsonl", review_rows)
    write_jsonl(output / "blockers.jsonl", blockers)
    cards = create_cards(baseline, target, plans, selected, reviews, blockers)
    write_jsonl(output / "human_review/human_review_queue.jsonl", cards)
    for card in cards:
        write_json(output / f"human_review/cards/{card['card_id']}.json", card)
    (output / "human_review/review_index.md").write_text("# Long-v6 Dialogue-Planned Human Review\n\n" + "\n".join(f"- `{card['card_id']}` {card['card_type']} `{card.get('record_id', card.get('counterpart_pair_id'))}`" for card in cards) + "\n", encoding="utf-8")
    (output / "human_review/review_instructions.md").write_text("# Review Instructions\n\nCheck necessity, fact redistribution, endpoint semantics, naturalness, evidence grounding, and pair independence. Every decision begins PENDING; use ACCEPT, MINOR_REWRITE, or REJECT_PATTERN.\n", encoding="utf-8")
    checksum_tree(output / "human_review")
    source_ok = protected_snapshot() == snapshot
    passes = all(audits[name]["status"] == "PASS" for name in ("semantic", "pair", "timestamp", "noise", "distribution", "deletion", "surface", "criterion"))
    success = passes and not blockers and len(selected) == 1440 and source_ok
    status = "LONG_V6_DIALOGUE_PLANNED_PILOT_HUMAN_REVIEW_READY" if success else "LONG_V6_DIALOGUE_PLANNED_PILOT_REVISION_REQUIRED"
    revised = output / "revised_histories/long_v6_dialogue_planned_24.jsonl"
    expanded = sum(len(s["messages"]) > 2 for h in target for s in h["sessions"])
    manifest = {"task_id": TASK_ID, "task_status": status, "histories": 24, "sessions": 1440, "counterpart_pairs": 6, "unpaired_histories": 12,
        "expanded_sessions": expanded, "planned_expanded_sessions": 288, "human_cards": len(cards), "human_review": "PENDING", "human_decisions_pending": len(cards),
        "authority_hash_verification": "PASS", "authority": authority, "source_immutability": "PASS" if source_ok else "FAIL",
        "semantic_invariance": audits["semantic"]["status"], "pair_invariance": audits["pair"]["status"], "timestamp_invariance": audits["timestamp"]["status"],
        "noise_leakage": audits["noise"]["status"], "message_distribution": audits["distribution"]["status"], "deletion_tests": audits["deletion"]["status"],
        "surface_diversity": audits["surface"]["status"], "criterion_grounding": audits["criterion"]["status"], "remaining_blockers": len(blockers),
        "reviewer_records": len(review_rows), "revised_history_sha256": sha256_file(revised), "long_480_generated": False, "evaluator_modified": False,
        "experiments_run": False, "results_modified": False, "citations_modified": False, "manuscript_modified": False, "scale_authorized": False}
    (output / "manifest.yaml").write_text(yaml.safe_dump(manifest, sort_keys=False, width=110), encoding="utf-8")
    checksum_tree(output)
    if not source_ok:
        raise RuntimeError("protected Core/v4/v5 provenance changed")
    return manifest


def run(output: Path = OUTPUT, workers: int = 8) -> dict[str, Any]:
    authority = verify_sources()
    snapshot = protected_snapshot()
    baseline, cores = build_baseline()
    plans = build_plans(baseline)
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / "pilot_selection.json", {"status": "PLANNED"})
    run_authors(baseline, plans, output, workers)
    candidates = load_candidates(baseline, plans, output)
    run_reviewers(baseline, plans, candidates, output, workers)
    review_rows, reviews = load_reviews(baseline, output)
    selected, blockers = select_candidates(plans, candidates, reviews)
    target = compile_histories(baseline, selected, plans)
    audits = audit(baseline, target, plans, selected, blockers)
    return write_outputs(authority, snapshot, baseline, target, cores, plans, selected, review_rows, reviews, blockers, audits, output)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("verify", "run"), nargs="?", default="run")
    parser.add_argument("--max-workers", type=int, default=8)
    args = parser.parse_args()
    if args.command == "verify":
        authority = verify_sources()
        baseline, cores = build_baseline()
        plans = build_plans(baseline)
        print(json.dumps({"authority": authority, "histories": len(baseline), "unpaired": len(cores), "sessions": sum(len(h["sessions"]) for h in baseline), "plan_distribution": dict(Counter(row["message_count"] for row in plans))}, indent=2, sort_keys=True))
        return 0
    print(json.dumps(run(workers=args.max_workers), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
