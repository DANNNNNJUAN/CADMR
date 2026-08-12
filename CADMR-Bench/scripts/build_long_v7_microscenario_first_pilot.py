#!/usr/bin/env python3
"""Build the governed Long-v7 micro-scenario-first naturalization pilot."""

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
V2_ROOT = LONG_ROOT / "long_v2_naturalized"
V3_ROOT = LONG_ROOT / "long_v3_naturalized_pilot"
V4_ROOT = LONG_ROOT / "long_v4_necessity_first_pilot"
V5_ROOT = LONG_ROOT / "long_v5_surface_only_pilot"
V6_ROOT = LONG_ROOT / "long_v6_dialogue_planned_pilot"
V6_SUMS = V6_ROOT / "SHA256SUMS.txt"
V6_MANIFEST = V6_ROOT / "manifest.yaml"
V6_HISTORIES = V6_ROOT / "revised_histories/long_v6_dialogue_planned_24.jsonl"
V6_QUEUE = V6_ROOT / "human_review/human_review_queue.jsonl"
OUTPUT = LONG_ROOT / "long_v7_microscenario_first_pilot"
TASK_ID = "BENCH-V28-LONG-NATURALIZATION-V7-MICROSCENARIO-FIRST-PILOT"
CODEX = Path("/Applications/ChatGPT.app/Contents/Resources/codex")

PROTECTED = {
    CORE: "4346715b9d04acbb589a3c8cdc5f6fb10908eb6786fc8f1a0d7abe10a24883f7",
    V6_SUMS: "33326d903c2af4d7141cad870a6c925d2588c3a2ac43de9cb70799ea0f2ac1ed",
    V6_MANIFEST: "a5665beebdd95c56a5664578b69b2738a382339b68564b341063b15ac3cfb0f5",
    V6_HISTORIES: "e8d8c236577f90760754a622be755003c02349bfb003b530cd26a3f806f8e04c",
    V6_QUEUE: "0eee375dcaa632ac44327d301e190d4c3042dfb97ea3ca3949af6d5aad751e5c",
}
AUTHOR_IDS = ("A1", "A2", "A3")
REVIEWER_IDS = ("R1", "R2")
CATEGORIES = (
    "stale_memory", "constrained_memory", "subject_referent_shift",
    "topic_reentry", "goal_shift", "compositional_memory",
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
    v6 = yaml.safe_load(V6_MANIFEST.read_text(encoding="utf-8"))
    if v6.get("task_status") != "LONG_V6_DIALOGUE_PLANNED_PILOT_REVISION_REQUIRED":
        raise RuntimeError("v6 must remain fail-closed")
    queue = load_jsonl(V6_QUEUE)
    if len(queue) != 1106 or any(row.get("human_decision") != "PENDING" for row in queue):
        raise RuntimeError("v6 provenance queue mismatch")
    return verified


def protected_snapshot() -> dict[str, str]:
    roots = (CORE_ROOT, V2_ROOT, V3_ROOT, V4_ROOT, V5_ROOT, V6_ROOT)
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


MICRO_DOMAINS = (
    "library hold", "bicycle repair", "community class", "garden delivery", "photo print order",
    "kitchen shelf", "train ticket", "neighborhood notice", "book-club meeting", "desk reservation",
    "coat alteration", "museum visit", "grocery pickup", "music rehearsal", "parcel locker",
    "running route", "language lesson", "camera strap", "plant-watering visit", "lunch booking",
    "volunteer shift", "recipe card", "shoe repair", "calendar cleanup", "printer setup",
    "gift receipt", "travel adapter", "window shade", "film screening", "workshop signup",
    "mail forwarding", "storage bin", "coffee pickup", "concert seat", "notebook binding",
    "bus pass", "picture frame", "laundry collection", "tea order", "walking tour",
    "craft supply order", "phone charger", "reading list", "fitness class", "lamp return",
    "seed exchange", "choir practice", "recycling collection", "puzzle swap", "bakery pickup",
    "locker rental", "picnic table", "pet-supply delivery", "kayak booking", "farmers-market order",
    "board-game night", "ceramics pickup", "tailor appointment", "archive visit", "flower delivery",
)
LOCAL_TIMES = ("Tuesday morning", "Wednesday after lunch", "Thursday evening", "Friday before noon", "before 4 p.m.", "after the class ends", "the Saturday session")
LOCAL_PLACES = ("the east entrance", "the side desk", "locker 14", "counter three", "the lower shelf", "the window seat")
LOCAL_FORMATS = ("email", "a printed card", "a short checklist", "two compact paragraphs", "a one-line confirmation", "a small table")
LOCAL_IDENTIFIERS = ("pickup code R-14", "order number K-217", "recipient name Sam Lee", "room 204", "return date 12 May", "locker number 14")
LOCAL_SCOPES = ("one guest", "both guests", "the Saturday session", "the east entrance only", "the medium size", "the unscented version")
LOCAL_CRITERIA = ("avoiding an extra trip", "keeping the cost under twenty dollars", "leaving room to revise later", "finishing after class", "using the quieter option", "getting the earliest available slot")
LOCAL_OPTION_PAIRS = (
    ("pickup at the side desk", "collection from locker 14"),
    ("an email copy", "a printed card"),
    ("Tuesday morning", "Thursday evening"),
    ("the east entrance", "the main counter"),
    ("the medium size", "the large size"),
    ("a short checklist", "two compact paragraphs"),
)
LOCAL_STATUSES = ("ready for pickup", "waiting for the order number", "moved to Friday morning", "held at the side desk", "confirmed for one guest", "available after class")
DIALOGUE_FUNCTIONS = (
    ("COMPLETE_REQUEST", 2),
    ("OPTION_WITH_VISIBLE_CRITERION", 2),
    ("STATUS_CONFIRMATION", 2),
    ("PROCEDURE_REQUEST", 2),
    ("COMPLETE_REQUEST", 2),
    ("OPTION_WITH_VISIBLE_CRITERION", 2),
    ("STATUS_CONFIRMATION", 2),
    ("PROCEDURE_REQUEST", 2),
    ("COMPLETE_REQUEST", 2),
    ("STATUS_CONFIRMATION", 2),
    ("REFERENT_CLARIFICATION", 4),
    ("PREFERENCE_ELICITATION", 4),
    ("SCOPE_CONFIRMATION", 4),
    ("MISSING_FIELD_REQUEST", 4),
    ("FORMAT_CONFIRMATION", 4),
    ("REFERENT_CLARIFICATION", 4),
    ("PREFERENCE_ELICITATION", 4),
    ("SCOPE_CONFIRMATION", 4),
    ("MISSING_FIELD_REQUEST", 4),
    ("FORMAT_CONFIRMATION", 4),
    ("SCOPE_CONFIRMATION", 4),
    ("TWO_STAGE_SCOPE", 6),
    ("CONSTRAINT_AND_TIMING", 6),
    ("CORRECTION_AND_CONFIRMATION", 6),
)


def build_baseline() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    histories = copy.deepcopy(load_jsonl(V6_HISTORIES))
    if len(histories) != 24 or any(len(row.get("sessions", [])) != 60 for row in histories):
        raise RuntimeError("v7 baseline must contain the same 24 v6 histories with 60 sessions each")
    if Counter(bool(row.get("counterpart_pair_id")) for row in histories) != Counter({True: 12, False: 12}):
        raise RuntimeError("v7 pair/unpaired composition mismatch")
    if Counter(row.get("pair_role") for row in histories if row.get("counterpart_pair_id")) != Counter({"SOURCE": 6, "TARGET": 6}):
        raise RuntimeError("v7 requires six complete counterpart pairs")
    core_by_uid = {row.get("case_uid"): row for row in load_jsonl(CORE)}
    unpaired_cores = [core_by_uid[row["core_case_uid"]] for row in histories if not row.get("counterpart_pair_id")]
    if Counter(row["category"] for row in unpaired_cores) != Counter({category: 2 for category in CATEGORIES}):
        raise RuntimeError("v7 unpaired category balance mismatch")
    return histories, unpaired_cores


def source_fact_units(session: dict[str, Any]) -> list[dict[str, str]]:
    text = " ".join(message["content"] for message in session["messages"] if message["role"] == "user")
    return [
        {"fact_id": f"SOURCE_F{index}", "text": value, "release_turn": "USER_1", "scope": "VISIBLE_SOURCE"}
        for index, value in enumerate(atomize(text), 1)
    ]


def micro_seed(planning_key: str, session_index: int) -> tuple[str, str, int]:
    seed = stable_int(planning_key, str(session_index), "v7-micro")
    domain = MICRO_DOMAINS[seed % len(MICRO_DOMAINS)]
    function, count = DIALOGUE_FUNCTIONS[(seed // len(MICRO_DOMAINS)) % len(DIALOGUE_FUNCTIONS)]
    return domain, function, count


def local_fact_units(record_key: str, domain: str, function: str, message_count: int) -> list[dict[str, str]]:
    seed = stable_int(record_key, function)
    option_a, option_b = LOCAL_OPTION_PAIRS[seed % len(LOCAL_OPTION_PAIRS)]
    criterion = LOCAL_CRITERIA[(seed // 3) % len(LOCAL_CRITERIA)]
    local_time = LOCAL_TIMES[(seed // 5) % len(LOCAL_TIMES)]
    place = LOCAL_PLACES[(seed // 7) % len(LOCAL_PLACES)]
    output_format = LOCAL_FORMATS[(seed // 11) % len(LOCAL_FORMATS)]
    identifier = LOCAL_IDENTIFIERS[(seed // 13) % len(LOCAL_IDENTIFIERS)]
    scope = LOCAL_SCOPES[(seed // 17) % len(LOCAL_SCOPES)]
    status = LOCAL_STATUSES[(seed // 19) % len(LOCAL_STATUSES)]
    facts = [{"text": f"The temporary topic is the {domain}.", "release_turn": "USER_1"}]
    if function == "COMPLETE_REQUEST":
        facts += [{"text": f"The user wants a concise practical answer for {local_time}.", "release_turn": "USER_1"}]
    elif function == "OPTION_WITH_VISIBLE_CRITERION":
        facts += [
            {"text": f"The two local options are {option_a} and {option_b}.", "release_turn": "USER_1"},
            {"text": f"The user states that {option_b} better satisfies {criterion}.", "release_turn": "USER_1"},
        ]
    elif function == "STATUS_CONFIRMATION":
        facts += [{"text": f"The current local status is {status}.", "release_turn": "USER_1"}]
    elif function == "PROCEDURE_REQUEST":
        facts += [{"text": f"The user asks for a short procedure that ends at {place}.", "release_turn": "USER_1"}]
    elif function == "REFERENT_CLARIFICATION":
        facts += [
            {"text": f"Two plausible local referents are {option_a} and {option_b}.", "release_turn": "USER_1"},
            {"text": f"The intended referent is {option_b}.", "release_turn": "USER_2"},
        ]
    elif function == "PREFERENCE_ELICITATION":
        facts += [
            {"text": f"The local alternatives are {option_a} and {option_b}.", "release_turn": "USER_1"},
            {"text": f"The user prefers {option_b} because of {criterion}.", "release_turn": "USER_2"},
        ]
    elif function == "SCOPE_CONFIRMATION":
        facts += [
            {"text": f"A local action is requested for the {domain}.", "release_turn": "USER_1"},
            {"text": f"The action applies only to {scope}.", "release_turn": "USER_2"},
        ]
    elif function == "MISSING_FIELD_REQUEST":
        facts += [
            {"text": f"The {domain} request lacks one required identifying field.", "release_turn": "USER_1"},
            {"text": f"The missing field value is {identifier}.", "release_turn": "USER_2"},
        ]
    elif function == "FORMAT_CONFIRMATION":
        facts += [
            {"text": f"The user wants a summary of the {domain}.", "release_turn": "USER_1"},
            {"text": f"The requested output form is {output_format}.", "release_turn": "USER_2"},
        ]
    elif function == "TWO_STAGE_SCOPE":
        facts += [
            {"text": f"The {domain} request initially omits its object and scope.", "release_turn": "USER_1"},
            {"text": f"The object is {option_a}.", "release_turn": "USER_2"},
            {"text": f"The scope is limited to {scope}.", "release_turn": "USER_3"},
        ]
    elif function == "CONSTRAINT_AND_TIMING":
        facts += [
            {"text": f"The user wants help arranging the {domain}.", "release_turn": "USER_1"},
            {"text": f"The local constraint is {criterion}.", "release_turn": "USER_2"},
            {"text": f"The relevant timing is {local_time}.", "release_turn": "USER_3"},
        ]
    elif function == "CORRECTION_AND_CONFIRMATION":
        facts += [
            {"text": f"The first local note about the {domain} contains an unresolved mismatch.", "release_turn": "USER_1"},
            {"text": f"The corrected value is {identifier}.", "release_turn": "USER_2"},
            {"text": f"The user wants the correction confirmed in {output_format}.", "release_turn": "USER_3"},
        ]
    result = []
    for index, fact in enumerate(facts, 1):
        result.append({
            "fact_id": f"LOCAL_F{index}", "text": fact["text"],
            "release_turn": fact["release_turn"], "scope": "SESSION_LOCAL",
            "persistence": "FORBIDDEN", "expires_at": "SESSION_END",
        })
    expected_turn = f"USER_{message_count // 2}"
    if message_count > 2 and expected_turn not in {fact["release_turn"] for fact in result}:
        raise RuntimeError(f"local plan lacks a terminal fact release: {record_key}")
    return result


def build_semantic_contracts(histories: list[dict[str, Any]]) -> list[dict[str, Any]]:
    pair_seed = {
        history["long_case_uid"]: str(history.get("counterpart_pair_id") or history["long_case_uid"])
        for history in histories
    }
    contracts = []
    for history in histories:
        for session in history["sessions"]:
            key = record_id(history["long_case_uid"], session["session_id"])
            local_noise = session.get("role_label") == "IRRELEVANT_NOISE" and session.get("semantic_effect") == "NONE"
            contracts.append({
                "record_id": key, "history_uid": history["long_case_uid"],
                "session_id": session["session_id"], "session_index": session["session_index"],
                "planning_key": pair_seed[history["long_case_uid"]],
                "session_class": "SESSION_LOCAL_NOISE" if local_noise else "PRESERVED_SOURCE_SEMANTICS",
                "role_label": session.get("role_label"), "semantic_effect": session.get("semantic_effect"),
                "evidence_ids": copy.deepcopy(session.get("evidence_ids", session.get("target_memory_ids", []))),
                "timestamp": session["timestamp"], "new_local_facts_allowed": local_noise,
                "authority_boundary": (
                    "New facts may be used only inside this session, expire at session end, and cannot affect any later evidence, permission, constraint, referent, reactivation, or gold."
                    if local_noise else
                    "No new fact is allowed; use only the visible source user facts and locked endpoint authority."
                ),
                "source_fact_units": [] if local_noise else source_fact_units(session),
                "endpoint_contract": (
                    "Complete the local request once all registered local facts have been supplied, without creating a persistent preference or memory."
                    if local_noise else
                    "Respond to the visible source request using only registered source facts and the locked semantic authority; do not infer any missing value or broaden scope."
                ),
            })
    if len(contracts) != 1440 or len({row["record_id"] for row in contracts}) != 1440:
        raise RuntimeError("semantic contract coverage mismatch")
    return contracts


def build_global_plans(contracts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    plans = []
    pair_cache: dict[tuple[str, int], tuple[str, str, int, list[dict[str, str]]]] = {}
    for contract in contracts:
        key = contract["record_id"]
        if contract["new_local_facts_allowed"]:
            cache_key = (contract["planning_key"], contract["session_index"])
            if cache_key not in pair_cache:
                domain, function, count = micro_seed(*cache_key)
                facts = local_fact_units(f"{cache_key[0]}::{cache_key[1]}", domain, function, count)
                pair_cache[cache_key] = (domain, function, count, facts)
            domain, function, count, facts = pair_cache[cache_key]
            facts = copy.deepcopy(facts)
            scenario_id = f"LOCAL::{contract['planning_key']}::{contract['session_index']:02d}"
        else:
            domain, function, count = "SOURCE_AUTHORITY", "DIRECT_EVIDENCE_EXCHANGE", 2
            facts = copy.deepcopy(contract["source_fact_units"])
            scenario_id = f"SOURCE::{key}"
        releases = [{"fact_id": fact["fact_id"], "release_turn": fact["release_turn"]} for fact in facts]
        plans.append({
            "record_id": key, "history_uid": contract["history_uid"], "session_id": contract["session_id"],
            "scenario_id": scenario_id, "scenario_domain": domain, "dialogue_function": function,
            "message_count": count, "fact_units": facts, "information_release_map": releases,
            "necessity_reason": (
                "The complete request is available in USER_1, so an immediate endpoint response is appropriate."
                if count == 2 else
                "One answer-critical local fact is intentionally unavailable until USER_2, so one clarification exchange is necessary."
                if count == 4 else
                "Two distinct answer-critical local facts are released in USER_2 and USER_3, so two clarification exchanges are necessary."
            ),
            "deletion_test_contract": (
                "NOT_APPLICABLE" if count == 2 else
                "Deleting the USER_2 exchange removes an answer-critical registered fact."
                if count == 4 else
                "Deleting either the USER_2 or USER_3 exchange removes a distinct answer-critical registered fact."
            ),
            "local_fact_policy": (
                {"scope": "SESSION_LOCAL", "expires_at": "SESSION_END", "persistence": "FORBIDDEN", "semantic_effect": "NONE"}
                if contract["new_local_facts_allowed"] else {"scope": "VISIBLE_SOURCE", "new_facts": "FORBIDDEN"}
            ),
        })
    if len(plans) != 1440 or any(row["message_count"] not in {2, 4, 6} for row in plans):
        raise RuntimeError("global micro-scenario plan coverage mismatch")
    if len({row["scenario_id"] for row in plans if row["scenario_id"].startswith("LOCAL::")}) < 500:
        raise RuntimeError("global micro-scenario plan lacks local diversity")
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
                "required": ["author_id", "endpoint_semantics", "evidence_grounding", "necessity", "naturalness", "no_new_evidence", "criterion_handled", "local_scope_compliance", "template_independence", "recommendation", "reason"],
                "properties": {"author_id": {"type": "string"}, "endpoint_semantics": {"enum": ["PRESERVED", "CHANGED"]},
                    "evidence_grounding": {"enum": ["GROUNDED", "UNSUPPORTED"]}, "necessity": {"enum": ["PASS", "FAIL", "NOT_APPLICABLE"]},
                    "naturalness": {"enum": ["PASS", "FAIL"]}, "no_new_evidence": {"type": "boolean"}, "criterion_handled": {"type": "boolean"},
                    "local_scope_compliance": {"type": "boolean"}, "template_independence": {"type": "boolean"},
                    "recommendation": {"enum": ["APPROVE", "REJECT"]}, "reason": {"type": "string"}}}}}}},
    }}


def run_codex_job(command: list[str], log_path: Path, timeout: int = 7200) -> int:
    completed = subprocess.run(command, cwd=ROOT, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout, check=False)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(completed.stdout, encoding="utf-8")
    return completed.returncode


def safe_name(index: int) -> str:
    return f"H{index:02d}"


def run_authors(histories: list[dict[str, Any]], contracts: list[dict[str, Any]], plans: list[dict[str, Any]], output: Path, workers: int) -> None:
    schema = output / "contract/author_output.schema.json"
    write_json(schema, author_schema())
    plans_by_history: dict[str, list[dict[str, Any]]] = defaultdict(list)
    contracts_by_history: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in plans:
        plans_by_history[row["history_uid"]].append(row)
    for row in contracts:
        contracts_by_history[row["history_uid"]].append(row)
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
            source_sessions = {row["session_id"]: row for row in history["sessions"]}
            contract_by_session = {row["session_id"]: row for row in contracts_by_history[history["long_case_uid"]]}
            plan_by_session = {row["session_id"]: row for row in plans_by_history[history["long_case_uid"]]}
            write_json(inp, {
                "author_id": author, "history_uid": history["long_case_uid"],
                "pair_context": {"pair_id": history.get("counterpart_pair_id"), "pair_role": history.get("pair_role")},
                "semantic_authority": semantic_authority,
                "sessions": [
                    {"source_session": source_sessions[session_id], "semantic_contract": contract_by_session[session_id], "micro_scenario_plan": plan_by_session[session_id]}
                    for session_id in source_sessions
                ],
            })
            jobs.append((author, name, inp, out))

    def execute(job: tuple[str, str, Path, Path]) -> dict[str, Any]:
        author, name, inp, out = job
        if out.is_file():
            return {"author": author, "history": name, "exit_code": 0, "checkpoint": True}
        out.parent.mkdir(parents=True, exist_ok=True)
        prompt = f"""Act only as independent Long-v7 micro-scenario dialogue author {author}. Read {inp.relative_to(ROOT)} and do not edit files.
{stances[author]}
Return all 60 sessions exactly once. The semantic_contract and micro_scenario_plan are authoritative. Preserve every session ID, registered fact, release turn, semantic boundary, and endpoint behavior. Unsupported predecessor Assistant wording is not authority.
For 2 messages, write one complete user request and one direct answer. For 4 messages, the first user turn must lack the fact assigned to USER_2; the Assistant asks naturally for exactly that missing fact; USER_2 supplies it; the final Assistant answers. For 6 messages, two distinct missing facts must motivate two different clarification exchanges. Never reveal a withheld fact before its registered release turn.
In SESSION_LOCAL_NOISE only, the plan's LOCAL facts are authorized but expire at session end. Do not turn them into durable preferences, permissions, restrictions, identities, future conditions, or later evidence. In every other session, add no fact and use only SOURCE facts plus locked semantic authority.
Write topic-specific dialogue rather than a reusable slot template. Vary openings, syntax, response length, and interaction strategy. If pair_context is present, preserve the shared function and difficulty but make this member's wording independently natural rather than a sentence-level mirror. Do not mention benchmark labels, memory handling, semantic effects, fact IDs, or session expiry in dialogue text. In fact_units_used, list every exact fact_id from the plan once. Do not repeat the user's wording or default to an option without visible support. Every message must be grammatical. Set new_facts_introduced false because all allowed facts are registered in the input plan."""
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
                if set(row.get("fact_units_used", [])) != {fact["fact_id"] for fact in plan["fact_units"]}:
                    raise RuntimeError(f"author fact-unit coverage mismatch: {key} {author}")
                roles = [m["role"] for m in row["messages"]]
                if roles != (["user", "assistant"] * (plan["message_count"] // 2)):
                    raise RuntimeError(f"author role sequence mismatch: {key} {author}")
                candidates[key][author] = row
    if len(candidates) != 1440 or any(set(rows) != set(AUTHOR_IDS) for rows in candidates.values()):
        raise RuntimeError("candidate matrix is incomplete")
    return candidates


def run_reviewers(histories: list[dict[str, Any]], contracts: list[dict[str, Any]], plans: list[dict[str, Any]], candidates: dict[str, dict[str, dict[str, Any]]], output: Path, workers: int) -> None:
    schema = output / "contract/reviewer_output.schema.json"
    write_json(schema, reviewer_schema())
    plan_by_record = {row["record_id"]: row for row in plans}
    contract_by_record = {row["record_id"]: row for row in contracts}
    opening_counts: Counter[str] = Counter()
    skeleton_counts: Counter[str] = Counter()
    candidate_surface = {}
    for key, by_author in candidates.items():
        for author, candidate in by_author.items():
            assistant_text = " ".join(message["content"] for message in candidate["messages"] if message["role"] == "assistant")
            op, sk = opening(assistant_text), skeleton(assistant_text)
            opening_counts[op] += 1
            skeleton_counts[sk] += 1
            candidate_surface[(key, author)] = {"opening": op, "skeleton": sk}
    jobs = []
    for h_index, history in enumerate(histories, 1):
        name = safe_name(h_index)
        session_payload = []
        for session in history["sessions"]:
            key = record_id(history["long_case_uid"], session["session_id"])
            annotated = {}
            for author, candidate in candidates[key].items():
                surface = candidate_surface[(key, author)]
                annotated[author] = {
                    **candidate,
                    "global_surface_census": {
                        "opening_count": opening_counts[surface["opening"]],
                        "skeleton_count": skeleton_counts[surface["skeleton"]],
                    },
                }
            session_payload.append({
                "source_session": session, "semantic_contract": contract_by_record[key],
                "micro_scenario_plan": plan_by_record[key], "candidates": annotated,
            })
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
        prompt = f"""Act only as independent read-only Long-v7 reviewer {reviewer}. Read {inp.relative_to(ROOT)} and do not edit files. {emphasis}
Review every candidate for every session. The semantic contract, micro-scenario plan, registered release map, locked semantic authority, and cumulative endpoint are authoritative. Unsupported predecessor Assistant wording is not authority.
Approve only when endpoint behavior is preserved, all claims are grounded in registered facts, the dialogue is natural and topic-specific, and every expansion passes its deletion test. For 4/6 messages, each Assistant question must target the exact missing fact released next, and deleting that exchange must make the final response unsupported or under-specified.
For SESSION_LOCAL_NOISE, verify that every local fact stays inside this session, expires conceptually at the endpoint, creates no durable preference or identity, and has no effect on permission, constraint, referent, reactivation, later evidence, or benchmark gold. For preserved-source sessions, reject any fact outside SOURCE facts and locked authority.
Use global_surface_census as evidence of corpus-level repetition. Reject generic slot filling, noun-swap templates, unnecessary confirmations, mirrored boilerplate, premature disclosure, unsupported selection, benchmark language, or ignored criteria. Set template_independence false when the candidate belongs to a repeated cross-topic skeleton rather than merely sharing ordinary grammar. Necessity is NOT_APPLICABLE only for two messages. Return exactly 60 session reviews and three candidate reviews per session."""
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
        and review["local_scope_compliance"] and review["template_independence"]
        and review["necessity"] == ("PASS" if expanded else "NOT_APPLICABLE")
    )


def select_candidates(histories: list[dict[str, Any]], plans: list[dict[str, Any]], candidates: dict[str, dict[str, dict[str, Any]]], reviews: dict[str, dict[str, dict[str, dict[str, Any]]]]) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    selected = {}
    blockers = []
    prefixes: Counter[str] = Counter()
    skeletons: Counter[str] = Counter()
    plan_by = {row["record_id"]: row for row in plans}
    history_by_uid = {row["long_case_uid"]: row for row in histories}
    paired: dict[str, dict[int, list[str]]] = defaultdict(lambda: defaultdict(list))
    units: list[tuple[str, list[str]]] = []
    for history in histories:
        if history.get("counterpart_pair_id"):
            for session in history["sessions"]:
                paired[str(history["counterpart_pair_id"])][session["session_index"]].append(
                    record_id(history["long_case_uid"], session["session_id"])
                )
        else:
            for session in history["sessions"]:
                key = record_id(history["long_case_uid"], session["session_id"])
                units.append((key, [key]))
    for pair_id, by_index in paired.items():
        for index, keys in by_index.items():
            if len(keys) != 2:
                raise RuntimeError(f"pair-atomic unit is incomplete: {pair_id} session {index}")
            units.append((f"PAIR::{pair_id}::{index:02d}", sorted(keys)))

    for unit_id, keys in sorted(units, key=lambda row: stable_int(row[0], "selection")):
        if len({plan_by[key]["message_count"] for key in keys}) != 1:
            for key in keys:
                blockers.append({"record_id": key, "atomic_unit": unit_id, "status": "V7_DIALOGUE_BLOCKER", "reason": "Pair members do not share one message-count contract."})
            continue
        eligible = []
        for author in AUTHOR_IDS:
            if all(
                candidate_passes(reviews[key][reviewer][author], plan_by[key]["message_count"] > 2)
                for key in keys for reviewer in REVIEWER_IDS
            ):
                surfaces = []
                penalty = 0
                for key in keys:
                    candidate = candidates[key][author]
                    assistant_text = " ".join(m["content"] for m in candidate["messages"] if m["role"] == "assistant")
                    op, sk = opening(assistant_text), skeleton(assistant_text)
                    penalty += 200 * max(0, prefixes[op] - 1) + 100 * max(0, skeletons[sk] - 1)
                    surfaces.append((key, op, sk, candidate))
                eligible.append((penalty, author, surfaces))
        if not eligible:
            for key in keys:
                blockers.append({
                    "record_id": key, "atomic_unit": unit_id, "status": "V7_DIALOGUE_BLOCKER",
                    "reason": "No pair-atomic Author candidate received both semantic, evidence, scope, necessity, naturalness, and template-independence approvals.",
                    "reviewer_results": reviews[key],
                })
            continue
        _, author, surfaces = min(eligible, key=lambda row: (row[0], row[1]))
        for key, op, sk, candidate in surfaces:
            selected[key] = {
                **candidate, "selected_author_id": author, "opening": op, "skeleton": sk,
                "atomic_selection_unit": unit_id,
            }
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
                "protocol": "V7_MICROSCENARIO_FIRST", "planned_message_count": plan["message_count"],
                "dialogue_function": row["dialogue_function"] if row else plan["dialogue_function"],
                "response_strategy": row["response_strategy"] if row else "BLOCKED_SOURCE_PRESERVED",
                "information_release_map": plan["information_release_map"],
                "necessity_reason": plan["necessity_reason"], "deletion_test_contract": plan["deletion_test_contract"],
                "selected_author_id": row.get("selected_author_id") if row else None,
                "atomic_selection_unit": row.get("atomic_selection_unit") if row else None,
                "local_fact_policy": plan["local_fact_policy"],
                "status": "SELECTED" if row else "V7_DIALOGUE_BLOCKER",
            }
        history["naturalization_overlay"] = {
            "task_id": TASK_ID, "protocol": "V7_MICROSCENARIO_FIRST",
            "human_review": "PENDING", "long_480_authorized": False,
        }
    return target


def audit(baseline: list[dict[str, Any]], target: list[dict[str, Any]], plans: list[dict[str, Any]], selected: dict[str, dict[str, Any]], blockers: list[dict[str, Any]]) -> dict[str, Any]:
    source_by = {h["long_case_uid"]: h for h in baseline}
    semantic_errors, timestamp_errors, noise_errors, malformed = [], [], [], []
    all_assistant = []
    session_surfaces = []
    distributions = []
    deletion_errors = []
    plan_by = {row["record_id"]: row for row in plans}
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
            plan = plan_by[key]
            if plan["message_count"] > 2 and (key not in selected or len(after["messages"]) != plan["message_count"]):
                deletion_errors.append({"record_id": key, "reason": "planned expansion not dual-approved"})
            for message in after["messages"]:
                if not message["content"].strip() or message["content"].strip()[-1] not in ".?!'\"":
                    malformed.append({"record_id": key, "text": message["content"]})
            all_assistant.append(" ".join(m["content"] for m in after["messages"] if m["role"] == "assistant"))
            session_surfaces.append((key, json.dumps(after["messages"], ensure_ascii=False, sort_keys=True)))
        distributions.append({
            "history_uid": history["long_case_uid"], "two_message": count[2],
            "four_message": count[4], "six_message": count[6],
            "status": "PASS" if sum(count.values()) == 60 and not (set(count) - {2, 4, 6}) else "FAIL",
        })
    prefix_counts = Counter(opening(text) for text in all_assistant)
    skeleton_counts = Counter(skeleton(text) for text in all_assistant)
    prefix_failures = [{"opening": key, "count": value} for key, value in prefix_counts.items() if value > 2]
    skeleton_failures = [{"skeleton": key, "count": value} for key, value in skeleton_counts.items() if value > 2]
    exact_counts = Counter(text for _, text in session_surfaces)
    exact_failures = [
        {"sha256": hashlib.sha256(text.encode()).hexdigest(), "count": count}
        for text, count in exact_counts.items() if count > 1
    ]
    banned_phrases = (
        "as an ai language model", "i have recorded the correction", "i will retain a neutral reminder",
        "keep it separate from my other work", "does not alter the other project",
    )
    boilerplate_failures = [
        {"phrase": phrase, "count": sum(phrase in text.lower() for text in all_assistant)}
        for phrase in banned_phrases
        if sum(phrase in text.lower() for text in all_assistant) > 2
    ]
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
        atomic_author_equal = [
            a.get("naturalization_metadata", {}).get("selected_author_id")
            == b.get("naturalization_metadata", {}).get("selected_author_id")
            for a, b in zip(left["sessions"], right["sessions"])
        ]
        if not all(atomic_author_equal):
            pair_errors.append({"pair_id": pair_id, "reason": "non_atomic_author_selection"})
        mirrored = sum(a["messages"] == b["messages"] for a, b in zip(left["sessions"], right["sessions"]))
        pair_surface.append({"pair_id": pair_id, "exact_mirrored_sessions": mirrored, "atomic_selection": all(atomic_author_equal)})
    criterion_errors = []
    for key, row in selected.items():
        if row.get("new_facts_introduced"):
            criterion_errors.append({"record_id": key, "reason": "author_new_fact"})
    return {
        "semantic": {"status": "PASS" if not semantic_errors else "FAIL", "errors": semantic_errors},
        "pair": {"status": "PASS" if not pair_errors else "FAIL", "errors": pair_errors, "surface": pair_surface},
        "timestamp": {"status": "PASS" if not timestamp_errors else "FAIL", "errors": timestamp_errors},
        "noise": {"status": "PASS" if not noise_errors else "FAIL", "errors": noise_errors},
        "distribution": {
            "status": "PASS" if all(row["status"] == "PASS" for row in distributions) and sum(row["four_message"] + row["six_message"] for row in distributions) > 0 else "FAIL",
            "histories": distributions,
        },
        "deletion": {"status": "PASS" if not deletion_errors else "FAIL", "errors": deletion_errors},
        "surface": {
            "status": "PASS" if not prefix_failures and not skeleton_failures and not exact_failures and not boilerplate_failures and not malformed else "FAIL",
            "opening_failures": prefix_failures, "skeleton_failures": skeleton_failures,
            "exact_session_failures": exact_failures, "boilerplate_failures": boilerplate_failures,
            "malformed": malformed,
        },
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
        cards.append({"card_id": f"V7-{len(cards)+1:03d}", "card_type": card_type, "record_id": key,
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
            cards.append({"card_id": f"V7-{len(cards)+1:03d}", "card_type": "COUNTERPART_COMPARISON", "counterpart_pair_id": pair_id,
                "session_id": left["sessions"][index]["session_id"], "source_member_session": left["sessions"][index], "target_member_session": right["sessions"][index],
                "human_decision": "PENDING", "allowed_human_decisions": ["ACCEPT", "MINOR_REWRITE", "REJECT_PATTERN"]})
    risk = sorted(selected, key=lambda key: similarity(" ".join(m["content"] for m in selected[key]["messages"]), " ".join(m["content"] for m in source_sessions[key]["messages"])), reverse=True)
    for key in risk:
        if len([c for c in cards if c["card_type"] == "HIGH_RISK_SURFACE"]) >= 12:
            break
        add_session(key, "HIGH_RISK_SURFACE")
    for blocker in blockers[:12]:
        cards.append({"card_id": f"V7-{len(cards)+1:03d}", "card_type": "V7_DIALOGUE_BLOCKER", "record_id": blocker["record_id"], "blocker": blocker,
            "human_decision": "PENDING", "allowed_human_decisions": ["ACCEPT", "MINOR_REWRITE", "REJECT_PATTERN"]})
    if len(cards) < 72:
        for key in selected:
            add_session(key, "ADDITIONAL_SPOT_CHECK")
            if len(cards) >= 72:
                break
    if len(cards) < 72 or any(card["human_decision"] != "PENDING" for card in cards):
        raise RuntimeError("v7 human package is incomplete")
    return cards


def write_outputs(authority: dict[str, str], snapshot: dict[str, str], baseline: list[dict[str, Any]], target: list[dict[str, Any]], cores: list[dict[str, Any]], contracts: list[dict[str, Any]], plans: list[dict[str, Any]], selected: dict[str, dict[str, Any]], review_rows: list[dict[str, Any]], reviews: dict[str, dict[str, dict[str, dict[str, Any]]]], blockers: list[dict[str, Any]], audits: dict[str, Any], output: Path) -> dict[str, Any]:
    write_jsonl(output / "revised_histories/long_v7_microscenario_first_24.jsonl", target)
    write_json(output / "pilot_selection.json", {"pair_histories": [h["long_case_uid"] for h in baseline if h.get("counterpart_pair_id")], "unpaired_core_uids": [c["case_uid"] for c in cores], "category_counts": dict(Counter(c["category"] for c in cores))})
    write_jsonl(output / "semantic_contracts.jsonl", contracts)
    write_jsonl(output / "global_microscenario_plan.jsonl", plans)
    write_jsonl(output / "candidate_selection_ledger.jsonl", [
        {
            "record_id": key, "status": "SELECTED", "selected_author_id": row["selected_author_id"],
            "atomic_selection_unit": row["atomic_selection_unit"], "opening": row["opening"], "skeleton": row["skeleton"],
        }
        for key, row in sorted(selected.items())
    ])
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
    (output / "human_review/review_index.md").write_text("# Long-v7 Micro-Scenario-First Human Review\n\n" + "\n".join(f"- `{card['card_id']}` {card['card_type']} `{card.get('record_id', card.get('counterpart_pair_id'))}`" for card in cards) + "\n", encoding="utf-8")
    (output / "human_review/review_instructions.md").write_text("# Review Instructions\n\nCheck local micro-scenario naturalness, necessity, endpoint semantics, session-local fact expiry, evidence grounding, corpus-level template independence, and pair-atomic invariance. Every decision begins PENDING; use ACCEPT, MINOR_REWRITE, or REJECT_PATTERN.\n", encoding="utf-8")
    checksum_tree(output / "human_review")
    source_ok = protected_snapshot() == snapshot
    passes = all(audits[name]["status"] == "PASS" for name in ("semantic", "pair", "timestamp", "noise", "distribution", "deletion", "surface", "criterion"))
    success = passes and not blockers and len(selected) == 1440 and source_ok
    status = "LONG_V7_MICROSCENARIO_FIRST_PILOT_HUMAN_REVIEW_READY" if success else "LONG_V7_MICROSCENARIO_FIRST_PILOT_REVISION_REQUIRED"
    revised = output / "revised_histories/long_v7_microscenario_first_24.jsonl"
    expanded = sum(len(s["messages"]) > 2 for h in target for s in h["sessions"])
    planned_expanded = sum(row["message_count"] > 2 for row in plans)
    manifest = {"task_id": TASK_ID, "task_status": status, "histories": 24, "sessions": 1440, "counterpart_pairs": 6, "unpaired_histories": 12,
        "expanded_sessions": expanded, "planned_expanded_sessions": planned_expanded, "candidates_per_session": 3, "reviewers": 2,
        "human_cards": len(cards), "human_review": "PENDING", "human_decisions_pending": len(cards),
        "authority_hash_verification": "PASS", "authority": authority, "source_immutability": "PASS" if source_ok else "FAIL",
        "semantic_invariance": audits["semantic"]["status"], "pair_invariance": audits["pair"]["status"], "timestamp_invariance": audits["timestamp"]["status"],
        "noise_leakage": audits["noise"]["status"], "message_distribution": audits["distribution"]["status"], "deletion_tests": audits["deletion"]["status"],
        "surface_diversity": audits["surface"]["status"], "criterion_grounding": audits["criterion"]["status"], "remaining_blockers": len(blockers),
        "semantic_contracts": len(contracts), "micro_scenario_plans": len(plans), "reviewer_records": len(review_rows), "revised_history_sha256": sha256_file(revised), "long_480_generated": False, "evaluator_modified": False,
        "experiments_run": False, "results_modified": False, "citations_modified": False, "manuscript_modified": False, "scale_authorized": False}
    (output / "manifest.yaml").write_text(yaml.safe_dump(manifest, sort_keys=False, width=110), encoding="utf-8")
    checksum_tree(output)
    if not source_ok:
        raise RuntimeError("protected Core/v2-v6 provenance changed")
    return manifest


def run(output: Path = OUTPUT, workers: int = 8) -> dict[str, Any]:
    authority = verify_sources()
    snapshot = protected_snapshot()
    baseline, cores = build_baseline()
    contracts = build_semantic_contracts(baseline)
    plans = build_global_plans(contracts)
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / "pilot_selection.json", {"status": "PLANNED"})
    run_authors(baseline, contracts, plans, output, workers)
    candidates = load_candidates(baseline, plans, output)
    run_reviewers(baseline, contracts, plans, candidates, output, workers)
    review_rows, reviews = load_reviews(baseline, output)
    selected, blockers = select_candidates(baseline, plans, candidates, reviews)
    target = compile_histories(baseline, selected, plans)
    audits = audit(baseline, target, plans, selected, blockers)
    return write_outputs(authority, snapshot, baseline, target, cores, contracts, plans, selected, review_rows, reviews, blockers, audits, output)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("verify", "run"), nargs="?", default="run")
    parser.add_argument("--max-workers", type=int, default=8)
    args = parser.parse_args()
    if args.command == "verify":
        authority = verify_sources()
        baseline, cores = build_baseline()
        contracts = build_semantic_contracts(baseline)
        plans = build_global_plans(contracts)
        print(json.dumps({"authority": authority, "histories": len(baseline), "unpaired": len(cores), "sessions": sum(len(h["sessions"]) for h in baseline), "semantic_contracts": len(contracts), "plan_distribution": dict(Counter(row["message_count"] for row in plans)), "dialogue_functions": dict(Counter(row["dialogue_function"] for row in plans))}, indent=2, sort_keys=True))
        return 0
    print(json.dumps(run(workers=args.max_workers), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
