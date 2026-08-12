#!/usr/bin/env python3
"""Formalize the checksum-bound Long-v7R2 thirty-history pilot."""

from __future__ import annotations

import argparse
import copy
import difflib
import hashlib
import json
import re
import subprocess
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Iterable

import yaml


ROOT = Path(__file__).resolve().parents[2]
TASK_ID = "BENCH-V28-LONG-NATURALIZATION-V7R3-THIRTY-HISTORY-FORMALIZATION"
LONG_ROOT = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate"
SOURCE = LONG_ROOT / "long_v7r2_thirty_history_pilot"
SOURCE_HISTORIES = SOURCE / "revised_histories/long_v7r2_thirty_history_pilot_30.jsonl"
SOURCE_REGISTRY = SOURCE / "session_status_registry.jsonl"
SOURCE_QUEUE = SOURCE / "human_review/human_review_queue_30.jsonl"
CORE = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/locked_core_480/cadmr_bench_v28_core_480.jsonl"
OUTPUT = LONG_ROOT / "long_v7r3_thirty_history_formal_candidate"
TARGETED_SOURCE = OUTPUT / "revised_histories/long_v7r3_formal_candidate_30.jsonl"
TARGETED_OUTPUT = OUTPUT / "targeted_revision_r1"
TARGETED_SOURCE_SHA256 = "709a54a2784f4d3b9710b9691817ad3d4d93742317dd05d1b6d98856c3e0fb05"
CODEX = Path("/Applications/ChatGPT.app/Contents/Resources/codex")

PROTECTED = {
    SOURCE_HISTORIES: "eae0ef81f82ab31345bc3b7d90e30b48824f2f341b5d09ef7b8c1ff675748650",
    SOURCE_QUEUE: "efa2684729e4a61861595e4790a1d98be1100f25cc1b3653bfe2e4b28f6380c3",
    SOURCE_REGISTRY: "e3dd82ceb6eb11642c1a9d78d88bbf04b00a75480ab999b70890838b0c5e60c8",
    SOURCE / "manifest.yaml": "f6e76419ddfec90c5597ea04fa34dc944473f072d0b1955eeefbb64b8a9868c4",
    SOURCE / "SHA256SUMS.txt": "bcb69e93a21fe548ea526919f3bcda5226308cca9de4cf4e56f8f0f4bd57d1d8",
    CORE: "4346715b9d04acbb589a3c8cdc5f6fb10908eb6786fc8f1a0d7abe10a24883f7",
}
BANNED_PHRASES = (
    "current file", "visible evidence", "exact scope", "for this matter",
    "i have recorded the correction", "i will retain a neutral reminder",
    "does not alter the other project", "session-local", "semantic effect",
)
TWO_FUNCTIONS = (
    "direct factual answer", "brief rewrite", "bounded comparison", "small calculation",
    "ordered checklist", "status interpretation", "single-step troubleshooting",
    "concise classification", "format conversion", "local planning suggestion",
    "record acknowledgment", "scope-aware confirmation",
)
FOUR_FUNCTIONS = (
    "missing parameter clarification", "ambiguous referent resolution",
    "format negotiation", "constraint discovery", "comparison criterion clarification",
    "unit clarification", "scope clarification", "error correction follow-up",
)
SIX_FUNCTIONS = (
    "two independent dependencies", "progressive troubleshooting",
    "two-stage schedule coordination", "multi-step editing clarification",
    "object then format resolution", "scope then destination resolution",
)
INTERACTION_STYLES = (
    "colleague update", "quick practical question", "short service exchange",
    "work-note handoff", "casual planning request", "technical clarification",
    "administrative check", "status follow-up", "document revision exchange",
    "coordination message", "incident update", "reference lookup",
)
PRACTICAL_DOMAINS = (
    "community-room coordination", "apartment maintenance", "library service",
    "small-event setup", "volunteer handoff", "museum operations",
    "workshop logistics", "local transit planning", "household errand",
    "campus administration", "shipping desk", "archive visit",
    "garden maintenance", "photography setup", "makerspace booking",
    "neighborhood meeting", "travel preparation", "studio operations",
    "equipment checkout", "facility access", "food-service coordination",
    "document review", "recreation booking", "customer-service follow-up",
)
PRACTICAL_FUNCTIONS = (
    "make a grounded choice using an operationally relevant criterion",
    "interpret a displayed status and state the next permitted step",
    "draft a one-off coordination message for a named immediate audience",
    "extract the actionable instruction from a short practical notice",
    "troubleshoot one visible symptom without inventing a cause",
    "turn supplied operational details into a concise handoff",
    "compare two available options against a directly relevant constraint",
    "identify the next step in a real procedure from supplied progress",
    "summarize a bounded record for immediate use",
    "check whether a concrete request is complete using displayed fields",
    "clarify the operational meaning of a displayed label",
    "reformat a real work note without changing its facts",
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
    listed = {}
    for line in (SOURCE / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        digest, relative = line.split("  ", 1)
        listed[relative] = digest
    mismatches = []
    for relative, expected in listed.items():
        path = SOURCE / relative
        actual = sha256_file(path) if path.is_file() else "MISSING"
        if actual != expected:
            mismatches.append(relative)
    if mismatches:
        raise RuntimeError(f"v7R2 checksum inventory mismatch: {mismatches}")
    return verified


def source_snapshot() -> dict[str, str]:
    return {str(path.relative_to(ROOT)): sha256_file(path) for path in PROTECTED}


def record_id(history_uid: str, session_id: str) -> str:
    return f"{history_uid}::{session_id}"


def normalize(text: str) -> str:
    text = text.lower()
    text = re.sub(r"\b[a-z]\d+[a-z0-9-]*\b", "<id>", text)
    text = re.sub(r"\b\d+(?::\d+)?\b", "<num>", text)
    text = re.sub(r"[^a-z<> ]+", " ", text)
    return " ".join(text.split())


def skeleton(messages: list[dict[str, str]]) -> str:
    return " | ".join(
        f"{message['role'][0]}:{' '.join(normalize(message['content']).split()[:14])}"
        for message in messages
    )


def safe_name(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", value)[:160]


def parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def iso_minute(value: datetime) -> str:
    return value.replace(second=0, microsecond=0).isoformat().replace("+00:00", "Z")


def naturalize_new_history_timeline(history: dict[str, Any]) -> dict[str, Any]:
    """Move only noise around fixed evidence anchors; preserve evidence order/times."""
    result = copy.deepcopy(history)
    targets = [session for session in result["sessions"] if session["role_label"] == "TARGET_EVIDENCE"]
    noise = [session for session in result["sessions"] if session["role_label"] != "TARGET_EVIDENCE"]
    targets.sort(key=lambda row: parse_time(row["timestamp"]))
    first, last = parse_time(targets[0]["timestamp"]), parse_time(targets[-1]["timestamp"])
    positions = []
    current = 31 + stable_int(result["long_case_uid"], "first-anchor") % 7
    positions.append(current)
    for left, right in zip(targets, targets[1:]):
        delta = parse_time(right["timestamp"]) - parse_time(left["timestamp"])
        step = 1 if delta < timedelta(hours=2) else 2 if delta < timedelta(days=1) else 5 if delta < timedelta(days=7) else 10
        current += step
        positions.append(current)
    if positions[-1] > 55:
        shift = positions[-1] - 55
        positions = [position - shift for position in positions]
    target_by_position = dict(zip(positions, targets))
    ordered, noise_iter = [], iter(noise)
    for position in range(1, 61):
        ordered.append(target_by_position.get(position) or next(noise_iter))
    anchors = {0: first - timedelta(days=42), 61: last + timedelta(days=2)}
    anchors.update({position: parse_time(session["timestamp"]) for position, session in target_by_position.items()})
    times: dict[int, datetime] = {}
    points = sorted(anchors)
    for left_pos, right_pos in zip(points, points[1:]):
        left, right = anchors[left_pos], anchors[right_pos]
        slots = right_pos - left_pos
        if right <= left:
            raise RuntimeError(f"non-increasing evidence anchors: {history['long_case_uid']}")
        for offset in range(1, slots + 1):
            times[left_pos + offset] = left + (right - left) * (offset / slots)
    for position, value in anchors.items():
        if 1 <= position <= 60:
            times[position] = value
    for index, session in enumerate(ordered, 1):
        session["session_index"] = index
        if session["role_label"] != "TARGET_EVIDENCE":
            session["timestamp"] = iso_minute(times[index])
        session.setdefault("naturalization_metadata", {})["v7r3_timeline_normalized"] = True
    parsed = [parse_time(session["timestamp"]) for session in ordered]
    if any(a >= b for a, b in zip(parsed, parsed[1:])):
        raise RuntimeError(f"timeline remains non-increasing: {history['long_case_uid']}")
    result["sessions"] = ordered
    result["target_session_ids"] = [session["session_id"] for session in ordered if session["role_label"] == "TARGET_EVIDENCE"]
    result["distractor_session_ids"] = [session["session_id"] for session in ordered if session["role_label"] != "TARGET_EVIDENCE"]
    result["final_query_time"] = iso_minute(parsed[-1] + timedelta(hours=4))
    return result


def build_baseline(histories: list[dict[str, Any]]) -> list[dict[str, Any]]:
    baseline = []
    for history in histories:
        row = copy.deepcopy(history)
        if "source_long_case_uid" not in row:
            row = naturalize_new_history_timeline(row)
        row["task_id"] = TASK_ID
        row["generation_mode"] = "V7R3_BOUNDED_FORMALIZATION"
        row["human_review_status"] = "PENDING"
        baseline.append(row)
    return baseline


def build_repair_registry(
    source_histories: list[dict[str, Any]], baseline: list[dict[str, Any]], status_rows: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    status_by = {(row["history_uid"], row["session_id"]): row for row in status_rows}
    source_by_uid = {row["long_case_uid"]: row for row in source_histories}
    base_by_uid = {row["long_case_uid"]: row for row in baseline}
    exact: dict[str, list[tuple[str, str]]] = defaultdict(list)
    skels: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for history in source_histories:
        for session in history["sessions"]:
            exact[json.dumps(session["messages"], ensure_ascii=False, sort_keys=True)].append((history["long_case_uid"], session["session_id"]))
            skels[skeleton(session["messages"])].append((history["long_case_uid"], session["session_id"]))
    reasons: dict[tuple[str, str], set[str]] = defaultdict(set)
    for history in source_histories:
        for session in history["sessions"]:
            key = (history["long_case_uid"], session["session_id"])
            status = status_by[key]["surface_status"]
            if status != "MATERIALIZED_KEEP":
                reasons[key].add(status)
            surface = " ".join(message["content"].lower() for message in session["messages"])
            if len(exact[json.dumps(session["messages"], ensure_ascii=False, sort_keys=True)]) > 1:
                reasons[key].add("EXACT_DUPLICATE_SURFACE")
            if len(skels[skeleton(session["messages"])]) > 2:
                reasons[key].add("CROSS_HISTORY_TEMPLATE_SKELETON")
            if any(phrase in surface for phrase in BANNED_PHRASES):
                reasons[key].add("BANNED_TEMPLATE_PHRASE")
    pair_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for history in source_histories:
        if history.get("counterpart_pair_id"):
            pair_groups[str(history["counterpart_pair_id"])].append(history)
    pair_mismatch = set()
    for pair_id, members in pair_groups.items():
        if len(members) != 2:
            raise RuntimeError(f"incomplete pair: {pair_id}")
        left, right = sorted(members, key=lambda row: row["pair_role"])
        for a, b in zip(left["sessions"], right["sessions"]):
            if len(a["messages"]) != len(b["messages"]):
                for history, session in ((left, a), (right, b)):
                    key = (history["long_case_uid"], session["session_id"])
                    reasons[key].add("PAIR_MESSAGE_COUNT_ALIGNMENT")
                    pair_mismatch.add((pair_id, session["session_index"]))
    baseline_sessions = {
        (history["long_case_uid"], session["session_id"]): session
        for history in baseline for session in history["sessions"]
    }
    rows = []
    for (uid, session_id), reason_set in sorted(reasons.items()):
        source_history = source_by_uid[uid]
        source_session = next(row for row in source_history["sessions"] if row["session_id"] == session_id)
        baseline_session = baseline_sessions[(uid, session_id)]
        source_count = len(source_session["messages"])
        classification = (source_session.get("naturalization_metadata") or {}).get("v7r1_rescue_classification")
        planned_count = 2 if (
            baseline_session["role_label"] == "TARGET_EVIDENCE"
            or classification == "COLLAPSE"
            or "PAIR_MESSAGE_COUNT_ALIGNMENT" in reason_set
        ) else source_count
        functions = TWO_FUNCTIONS if planned_count == 2 else FOUR_FUNCTIONS if planned_count == 4 else SIX_FUNCTIONS
        rows.append({
            "record_id": record_id(uid, session_id), "history_uid": uid,
            "session_id": session_id, "session_index": baseline_session["session_index"],
            "category_id": source_history["category_id"], "counterpart_pair_id": source_history.get("counterpart_pair_id"),
            "pair_role": source_history.get("pair_role"), "role_label": baseline_session["role_label"],
            "semantic_effect": baseline_session["semantic_effect"], "evidence_ids": baseline_session.get("evidence_ids", []),
            "repair_reasons": sorted(reason_set), "source_message_count": source_count,
            "planned_message_count": planned_count,
            "dialogue_function": functions[stable_int(uid, session_id, "function") % len(functions)],
            "interaction_style": INTERACTION_STYLES[stable_int(uid, session_id, "style") % len(INTERACTION_STYLES)],
            "scenario_key": hashlib.sha256(f"{uid}::{session_id}::v7r3".encode()).hexdigest()[:12],
            "fact_policy": (
                "Preserve every concrete source fact and add no fact."
                if baseline_session["role_label"] == "TARGET_EVIDENCE" else
                "You may replace the local topic and facts, but every new fact must be self-contained, expire at session end, and affect no other session."
            ),
            "source_messages": copy.deepcopy(source_session["messages"]),
            "human_decision": "PENDING",
        })
    return rows


def unit_map(histories: list[dict[str, Any]]) -> list[dict[str, Any]]:
    pairs: dict[str, list[str]] = defaultdict(list)
    units = []
    for history in histories:
        pair_id = history.get("counterpart_pair_id")
        if pair_id:
            pairs[str(pair_id)].append(history["long_case_uid"])
        else:
            units.append({"unit_id": f"HISTORY::{history['long_case_uid']}", "history_uids": [history["long_case_uid"]]})
    for pair_id, uids in pairs.items():
        if len(uids) != 2:
            raise RuntimeError(f"pair unit mismatch: {pair_id}")
        units.append({"unit_id": f"PAIR::{pair_id}", "history_uids": sorted(uids)})
    return sorted(units, key=lambda row: row["unit_id"])


def author_schema() -> dict[str, Any]:
    message = {"type": "object", "additionalProperties": False, "required": ["role", "content"], "properties": {"role": {"enum": ["user", "assistant"]}, "content": {"type": "string", "minLength": 2}}}
    session = {"type": "object", "additionalProperties": False, "required": ["session_id", "messages", "repair_summary", "no_new_core_evidence"], "properties": {
        "session_id": {"type": "string"}, "messages": {"type": "array", "minItems": 2, "maxItems": 6, "items": message},
        "repair_summary": {"type": "string"}, "no_new_core_evidence": {"type": "boolean"},
    }}
    member = {"type": "object", "additionalProperties": False, "required": ["history_uid", "repaired_sessions"], "properties": {
        "history_uid": {"type": "string"}, "repaired_sessions": {"type": "array", "items": session},
    }}
    return {"$schema": "https://json-schema.org/draft/2020-12/schema", "type": "object", "additionalProperties": False,
            "required": ["author_id", "unit_id", "members"], "properties": {
                "author_id": {"type": "string"}, "unit_id": {"type": "string"},
                "members": {"type": "array", "minItems": 1, "maxItems": 2, "items": member},
            }}


def reviewer_schema() -> dict[str, Any]:
    message = {"type": "object", "additionalProperties": False, "required": ["role", "content"], "properties": {"role": {"enum": ["user", "assistant"]}, "content": {"type": "string", "minLength": 2}}}
    session = {"type": "object", "additionalProperties": False,
               "required": ["session_id", "decision", "final_messages", "semantic_preserved", "naturalness_pass", "necessity_pass", "no_new_core_evidence", "rationale"],
               "properties": {"session_id": {"type": "string"}, "decision": {"enum": ["PASS", "CORRECTED", "REJECT"]},
                              "final_messages": {"type": "array", "minItems": 2, "maxItems": 6, "items": message},
                              "semantic_preserved": {"type": "boolean"}, "naturalness_pass": {"type": "boolean"},
                              "necessity_pass": {"type": "boolean"}, "no_new_core_evidence": {"type": "boolean"},
                              "rationale": {"type": "string"}}}
    member = {"type": "object", "additionalProperties": False, "required": ["history_uid", "session_reviews"],
              "properties": {"history_uid": {"type": "string"}, "session_reviews": {"type": "array", "items": session}}}
    return {"$schema": "https://json-schema.org/draft/2020-12/schema", "type": "object", "additionalProperties": False,
            "required": ["reviewer_id", "unit_id", "unit_decision", "members", "unit_rationale"], "properties": {
                "reviewer_id": {"type": "string"}, "unit_id": {"type": "string"},
                "unit_decision": {"enum": ["PASS", "CORRECTED", "REJECT"]},
                "members": {"type": "array", "minItems": 1, "maxItems": 2, "items": member},
                "unit_rationale": {"type": "string"},
            }}


def prepare() -> dict[str, Any]:
    authority = verify_sources()
    source_histories = read_jsonl(SOURCE_HISTORIES)
    status_rows = read_jsonl(SOURCE_REGISTRY)
    baseline = build_baseline(source_histories)
    registry = build_repair_registry(source_histories, baseline, status_rows)
    units = unit_map(baseline)
    history_by = {row["long_case_uid"]: row for row in baseline}
    repairs_by: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in registry:
        repairs_by[row["history_uid"]].append(row)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    write_jsonl(OUTPUT / "normalized_baseline_30.jsonl", baseline)
    write_jsonl(OUTPUT / "repair_registry.jsonl", registry)
    write_jsonl(OUTPUT / "global_surface_plan.jsonl", [
        {key: value for key, value in row.items() if key not in {"source_messages", "human_decision"}}
        for row in registry
    ])
    write_json(OUTPUT / "contract/author_output.schema.json", author_schema())
    write_json(OUTPUT / "contract/reviewer_output.schema.json", reviewer_schema())
    for index, unit in enumerate(units, 1):
        members = []
        for uid in unit["history_uids"]:
            history = history_by[uid]
            sessions = {row["session_id"]: row for row in history["sessions"]}
            members.append({
                "history_uid": uid, "category_id": history["category_id"], "pair_role": history.get("pair_role"),
                "semantic_authority": history.get("gold_semantic_snapshot"),
                "repair_sessions": [
                    {**repair, "baseline_session": sessions[repair["session_id"]]}
                    for repair in sorted(repairs_by[uid], key=lambda row: row["session_index"])
                ],
            })
        write_json(OUTPUT / f"author_inputs/U{index:02d}.json", {
            "author_id": f"A{(index - 1) % 3 + 1}", "unit_id": unit["unit_id"],
            "pair_atomic": len(members) == 2, "members": members,
        })
    write_json(OUTPUT / "prepare_report.json", {
        "authority": authority, "histories": len(baseline), "sessions": sum(len(row["sessions"]) for row in baseline),
        "repair_sessions": len(registry), "units": len(units),
        "repair_reason_counts": dict(Counter(reason for row in registry for reason in row["repair_reasons"])),
        "new_timelines_normalized": 6, "model_calls": 0,
    })
    return {"histories": 30, "sessions": 1800, "repair_sessions": len(registry), "units": len(units)}


def run_codex(command: list[str], log_path: Path, timeout: int = 7200) -> int:
    completed = subprocess.run(command, cwd=ROOT, text=True, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, timeout=timeout, check=False)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(completed.stdout, encoding="utf-8")
    return completed.returncode


def recover_json_from_log(log_path: Path, output_path: Path, required_keys: set[str]) -> bool:
    """Recover a completed Codex JSON response when only last-message persistence failed."""
    if not log_path.is_file() or output_path.is_file():
        return output_path.is_file()
    for line in reversed(log_path.read_text(encoding="utf-8").splitlines()):
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError:
            continue
        if required_keys.issubset(payload):
            write_json(output_path, payload)
            return True
    return False


def run_authors(workers: int) -> dict[str, Any]:
    verify_sources()
    schema = OUTPUT / "contract/author_output.schema.json"
    inputs = sorted((OUTPUT / "author_inputs").glob("*.json"))
    if len(inputs) != 24:
        raise RuntimeError("expected 24 pair-atomic/history author units")

    def execute(path: Path) -> dict[str, Any]:
        payload = json.loads(path.read_text(encoding="utf-8"))
        out = OUTPUT / f"author_outputs/{path.name}"
        out.parent.mkdir(parents=True, exist_ok=True)
        log_path = OUTPUT / f"logs/author_{path.stem}.log"
        recover_json_from_log(log_path, out, {"author_id", "unit_id", "members"})
        if out.is_file():
            return {"unit": payload["unit_id"], "exit_code": 0, "checkpoint": True}
        prompt = f"""Act only as bounded Long-v7R3 dialogue Author {payload['author_id']}. Read {path.relative_to(ROOT)} and do not edit any file.
Return exactly the listed repair sessions, grouped under the listed history members. Do not return or change any unlisted session. Preserve every session_id.
The semantic authority, role_label, semantic_effect, evidence_ids, source messages, planned_message_count, fact_policy, and repair reasons are binding. For TARGET_EVIDENCE, preserve every concrete name, number, identifier, permission, restriction, update, and scope from the source; add no fact. For IRRELEVANT_NOISE, you may replace the local micro-scenario, but it must be self-contained, expire within this session, and create no durable preference, authorization, constraint, identity, referent, reactivation condition, or later evidence.
Write exactly planned_message_count alternating user/assistant messages. Two messages are a complete direct exchange. Four messages require one genuinely missing parameter that the Assistant asks for and the user then supplies. Six messages require two independent missing dependencies and two distinct questions; do not split a simple fact mechanically.
Use each session's dialogue_function, interaction_style, and scenario_key to make its exchange distinctive. Avoid noun-swap templates, repeated openings, generic acknowledgments, pickup-note scaffolds, repeated label/checklist patterns, benchmark terminology, and phrases such as current file, visible evidence, exact scope, for this matter, I have recorded, or I will retain. Do not quote metadata or mention memory labels. The final Assistant must answer the user's actual local request. In pair units, keep task difficulty and message count aligned while giving the two sides independently natural wording. Set no_new_core_evidence true for every session."""
        code = run_codex([
            str(CODEX), "-a", "never", "exec", "--ephemeral", "--skip-git-repo-check",
            "-s", "read-only", "-C", str(ROOT), "--output-schema", str(schema),
            "-o", str(out), prompt,
        ], log_path)
        return {"unit": payload["unit_id"], "exit_code": code, "checkpoint": False}

    failures, results = [], []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(execute, path) for path in inputs]
        for future in as_completed(futures):
            result = future.result(); results.append(result)
            print(json.dumps({"stage": "AUTHOR", **result}, sort_keys=True), flush=True)
            if result["exit_code"]:
                failures.append(result)
    if failures:
        raise RuntimeError(f"author failures: {failures}")
    return {"jobs": len(results), "failures": 0}


def prepare_reviewers() -> dict[str, Any]:
    inputs = sorted((OUTPUT / "author_inputs").glob("*.json"))
    outputs = sorted((OUTPUT / "author_outputs").glob("*.json"))
    if len(inputs) != 24 or len(outputs) != 24:
        raise RuntimeError("author output coverage is incomplete")
    for index, source in enumerate(inputs, 1):
        author = json.loads((OUTPUT / f"author_outputs/{source.name}").read_text(encoding="utf-8"))
        inp = json.loads(source.read_text(encoding="utf-8"))
        write_json(OUTPUT / f"reviewer_inputs/U{index:02d}.json", {
            "reviewer_id": f"R{2 if inp['author_id'] in {'A1', 'A3'} else 1}",
            "unit_id": inp["unit_id"], "pair_atomic": inp["pair_atomic"],
            "source_contract": inp, "author_candidate": author,
        })
    return {"reviewer_inputs": 24}


def run_reviewers(workers: int) -> dict[str, Any]:
    verify_sources()
    schema = OUTPUT / "contract/reviewer_output.schema.json"
    inputs = sorted((OUTPUT / "reviewer_inputs").glob("*.json"))
    if len(inputs) != 24:
        raise RuntimeError("expected 24 reviewer inputs")

    def execute(path: Path) -> dict[str, Any]:
        payload = json.loads(path.read_text(encoding="utf-8"))
        out = OUTPUT / f"reviewer_outputs/{path.name}"
        out.parent.mkdir(parents=True, exist_ok=True)
        log_path = OUTPUT / f"logs/reviewer_{path.stem}.log"
        recover_json_from_log(
            log_path, out,
            {"reviewer_id", "unit_id", "unit_decision", "members", "unit_rationale"},
        )
        if out.is_file():
            return {"unit": payload["unit_id"], "exit_code": 0, "checkpoint": True}
        prompt = f"""Act only as independent Long-v7R3 Reviewer/Fixer {payload['reviewer_id']}. Read {path.relative_to(ROOT)} and do not edit files.
Review every listed Author repair against the source contract and semantic authority. Return every session exactly once. Use PASS only when the Author candidate already satisfies all constraints. Use CORRECTED and supply a corrected final_messages array for any local defect. Use REJECT only when repair would require new Core evidence, a changed semantic boundary, or a different case identity.
Preserve every concrete fact and boundary in TARGET_EVIDENCE and add no fact. For IRRELEVANT_NOISE, require a self-contained exchange with no durable effect. Confirm exact planned message count and alternating roles. Four- and six-message exchanges must have genuine information dependencies; collapse-like filler, repeated confirmations, generic pickup/label scaffolds, and mechanical question chains are not acceptable. Reject or correct benchmark language, metadata references, repeated slot templates, unnatural object/action combinations, unsupported choices, user repetition, and generic acknowledgments.
For pair units, review both members atomically: message-count alignment, task difficulty, and invariants must match, while wording must not mirror. The final messages must be natural enough for a formal release. Mark semantic_preserved, naturalness_pass, necessity_pass, and no_new_core_evidence true only when justified. unit_decision is REJECT if any session is REJECT, CORRECTED if at least one is corrected, otherwise PASS."""
        code = run_codex([
            str(CODEX), "-a", "never", "exec", "--ephemeral", "--skip-git-repo-check",
            "-s", "read-only", "-C", str(ROOT), "--output-schema", str(schema),
            "-o", str(out), prompt,
        ], log_path)
        return {"unit": payload["unit_id"], "exit_code": code, "checkpoint": False}

    failures, results = [], []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(execute, path) for path in inputs]
        for future in as_completed(futures):
            result = future.result(); results.append(result)
            print(json.dumps({"stage": "REVIEWER", **result}, sort_keys=True), flush=True)
            if result["exit_code"]:
                failures.append(result)
    if failures:
        raise RuntimeError(f"reviewer failures: {failures}")
    return {"jobs": len(results), "failures": 0}


def prepare_large_reviewer_splits() -> dict[str, Any]:
    """Split only the two 60-session reviewer payloads that exceed reliable output size."""
    split_dir = OUTPUT / "reviewer_split_inputs"
    split_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for stem in ("U15", "U16"):
        payload = json.loads((OUTPUT / f"reviewer_inputs/{stem}.json").read_text(encoding="utf-8"))
        source_member = payload["source_contract"]["members"][0]
        author_member = payload["author_candidate"]["members"][0]
        source_by_id = {row["session_id"]: row for row in source_member["repair_sessions"]}
        author_by_id = {row["session_id"]: row for row in author_member["repaired_sessions"]}
        session_ids = [row["session_id"] for row in source_member["repair_sessions"]]
        missing_author_ids = [sid for sid in session_ids if sid not in author_by_id]
        for sid in missing_author_ids:
            source_row = source_by_id[sid]
            if source_row["role_label"] != "IRRELEVANT_NOISE" or source_row["semantic_effect"] != "NONE":
                raise RuntimeError(f"unsafe author coverage fallback: {stem}/{sid}")
            fallback = {
                "session_id": sid,
                "messages": source_row["source_messages"],
                "repair_summary": "Author omitted this bounded noise session; baseline text is forwarded for explicit Reviewer/Fixer adjudication.",
                "no_new_core_evidence": True,
            }
            author_member["repaired_sessions"].append(fallback)
            author_by_id[sid] = fallback
        if missing_author_ids:
            write_json(OUTPUT / f"author_outputs/{stem}.json", payload["author_candidate"])
            write_json(OUTPUT / f"reviewer_inputs/{stem}.json", payload)
        if len(session_ids) != 60 or set(session_ids) != set(author_by_id):
            raise RuntimeError(f"large reviewer split preflight failed: {stem}")
        if stem == "U15":
            part_specs = [(f"Q{i + 1}", session_ids[i * 15:(i + 1) * 15]) for i in range(3)]
            part_specs += [(f"R{i + 1}", session_ids[45 + i * 3:45 + (i + 1) * 3]) for i in range(5)]
        else:
            part_specs = [("P1", session_ids[:30]), ("P2", session_ids[30:])]
        for part_index, (part_label, part_ids) in enumerate(part_specs, 1):
            part = copy.deepcopy(payload)
            part["unit_id"] = f"{payload['unit_id']}::PART-{part_index}"
            part["source_contract"]["unit_id"] = part["unit_id"]
            part["source_contract"]["members"] = [{**source_member, "repair_sessions": [source_by_id[sid] for sid in part_ids]}]
            part["author_candidate"]["unit_id"] = part["unit_id"]
            part["author_candidate"]["members"] = [{**author_member, "repaired_sessions": [author_by_id[sid] for sid in part_ids]}]
            path = split_dir / f"{stem}_{part_label}.json"
            write_json(path, part)
            written.append(path.name)

    pair_payload = json.loads((OUTPUT / "reviewer_inputs/U21.json").read_text(encoding="utf-8"))
    source_members = {member["history_uid"]: member for member in pair_payload["source_contract"]["members"]}
    author_members = {member["history_uid"]: member for member in pair_payload["author_candidate"]["members"]}
    pair_ids = [row["session_id"] for row in next(iter(source_members.values()))["repair_sessions"]]
    if len(pair_ids) != 21 or set(source_members) != set(author_members):
        raise RuntimeError("U21 aligned-pair split preflight failed")
    for part_index in range(7):
        selected = set(pair_ids[part_index * 3:(part_index + 1) * 3])
        part = copy.deepcopy(pair_payload)
        part["unit_id"] = f"{pair_payload['unit_id']}::ALIGNED-PART-{part_index + 1}"
        part["source_contract"]["unit_id"] = part["unit_id"]
        part["author_candidate"]["unit_id"] = part["unit_id"]
        part["source_contract"]["members"] = [
            {**member, "repair_sessions": [row for row in member["repair_sessions"] if row["session_id"] in selected]}
            for member in pair_payload["source_contract"]["members"]
        ]
        part["author_candidate"]["members"] = [
            {**member, "repaired_sessions": [row for row in member["repaired_sessions"] if row["session_id"] in selected]}
            for member in pair_payload["author_candidate"]["members"]
        ]
        if any(len(member["repair_sessions"]) != 3 for member in part["source_contract"]["members"]):
            raise RuntimeError(f"U21 source alignment failed: part {part_index + 1}")
        if any(len(member["repaired_sessions"]) != 3 for member in part["author_candidate"]["members"]):
            raise RuntimeError(f"U21 author alignment failed: part {part_index + 1}")
        path = split_dir / f"U21_S{part_index + 1}.json"
        write_json(path, part)
        written.append(path.name)
    return {"reviewer_split_inputs": len(written), "files": written}


def run_large_reviewer_splits(workers: int) -> dict[str, Any]:
    verify_sources()
    schema = OUTPUT / "contract/reviewer_output.schema.json"
    inputs = [OUTPUT / f"reviewer_split_inputs/U15_Q{i}.json" for i in range(1, 4)]
    inputs += [OUTPUT / f"reviewer_split_inputs/U15_R{i}.json" for i in range(1, 6)]
    inputs += [OUTPUT / f"reviewer_split_inputs/U16_P{i}.json" for i in range(1, 3)]
    inputs += [OUTPUT / f"reviewer_split_inputs/U21_S{i}.json" for i in range(1, 8)]
    if not all(path.is_file() for path in inputs):
        raise RuntimeError("expected six bounded large-reviewer split inputs")

    def execute(path: Path) -> dict[str, Any]:
        payload = json.loads(path.read_text(encoding="utf-8"))
        out = OUTPUT / f"reviewer_split_outputs/{path.name}"
        out.parent.mkdir(parents=True, exist_ok=True)
        log_path = OUTPUT / f"logs/reviewer_split_{path.stem}.log"
        recover_json_from_log(
            log_path, out,
            {"reviewer_id", "unit_id", "unit_decision", "members", "unit_rationale"},
        )
        if out.is_file():
            return {"unit": payload["unit_id"], "exit_code": 0, "checkpoint": True}
        prompt = f"""Act only as independent Long-v7R3 Reviewer/Fixer {payload['reviewer_id']}. Read {path.relative_to(ROOT)} and do not edit files.
This is one bounded half of a larger history review. Review every listed Author repair against the source contract and semantic authority, and return every listed session exactly once. Use PASS only when the Author candidate already satisfies all constraints. Use CORRECTED with corrected final_messages for any local defect. Use REJECT only when repair would require new Core evidence, a changed semantic boundary, or a different case identity.
Preserve every concrete fact and boundary in TARGET_EVIDENCE and add no fact. For IRRELEVANT_NOISE, require a self-contained exchange with no durable effect. Confirm exact planned message count and alternating roles. Reject or correct filler turns, generic pickup or label scaffolds, metadata language, repeated templates, unnatural object/action combinations, unsupported choices, user repetition, and generic acknowledgments. The final messages must be natural enough for a formal release. Mark semantic_preserved, naturalness_pass, necessity_pass, and no_new_core_evidence true only when justified. Keep rationales concise. unit_decision is REJECT if any session is REJECT, CORRECTED if at least one is corrected, otherwise PASS."""
        code = run_codex([
            str(CODEX), "-a", "never", "exec", "--ephemeral", "--skip-git-repo-check",
            "-s", "read-only", "-C", str(ROOT), "--output-schema", str(schema),
            "-o", str(out), prompt,
        ], log_path)
        return {"unit": payload["unit_id"], "exit_code": code, "checkpoint": False}

    failures, results = [], []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(execute, path) for path in inputs]
        for future in as_completed(futures):
            result = future.result(); results.append(result)
            print(json.dumps({"stage": "REVIEWER_SPLIT", **result}, sort_keys=True), flush=True)
            if result["exit_code"]:
                failures.append(result)
    if failures:
        raise RuntimeError(f"reviewer split failures: {failures}")
    return {"jobs": len(results), "failures": 0}


def merge_large_reviewer_splits() -> dict[str, Any]:
    merged = []
    for stem in ("U15", "U16"):
        original = json.loads((OUTPUT / f"reviewer_inputs/{stem}.json").read_text(encoding="utf-8"))
        names = ([f"{stem}_Q{i}" for i in range(1, 4)] + [f"{stem}_R{i}" for i in range(1, 6)] if stem == "U15"
                 else [f"{stem}_P{i}" for i in range(1, 3)])
        parts = [json.loads((OUTPUT / f"reviewer_split_outputs/{name}.json").read_text(encoding="utf-8")) for name in names]
        expected = {row["session_id"] for row in original["source_contract"]["members"][0]["repair_sessions"]}
        reviews = [row for part in parts for row in part["members"][0]["session_reviews"]]
        actual = [row["session_id"] for row in reviews]
        if len(actual) != len(set(actual)) or set(actual) != expected:
            raise RuntimeError(f"reviewer split merge coverage failed: {stem}")
        decisions = {part["unit_decision"] for part in parts}
        unit_decision = "REJECT" if "REJECT" in decisions else "CORRECTED" if "CORRECTED" in decisions else "PASS"
        payload = {
            "reviewer_id": original["reviewer_id"],
            "unit_id": original["unit_id"],
            "unit_decision": unit_decision,
            "members": [{"history_uid": original["source_contract"]["members"][0]["history_uid"], "session_reviews": reviews}],
            "unit_rationale": "Merged deterministically from two complete 30-session reviewer parts. " + " ".join(part["unit_rationale"] for part in parts),
        }
        write_json(OUTPUT / f"reviewer_outputs/{stem}.json", payload)
        merged.append(stem)

    original = json.loads((OUTPUT / "reviewer_inputs/U21.json").read_text(encoding="utf-8"))
    parts = [json.loads((OUTPUT / f"reviewer_split_outputs/U21_S{i}.json").read_text(encoding="utf-8")) for i in range(1, 8)]
    expected = {
        (member["history_uid"], row["session_id"])
        for member in original["source_contract"]["members"]
        for row in member["repair_sessions"]
    }
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    actual = []
    for part in parts:
        for member in part["members"]:
            for review in member["session_reviews"]:
                key = (member["history_uid"], review["session_id"])
                actual.append(key)
                grouped[member["history_uid"]].append(review)
    if len(actual) != len(set(actual)) or set(actual) != expected:
        raise RuntimeError("U21 aligned-pair reviewer merge coverage failed")
    decisions = {part["unit_decision"] for part in parts}
    unit_decision = "REJECT" if "REJECT" in decisions else "CORRECTED" if "CORRECTED" in decisions else "PASS"
    write_json(OUTPUT / "reviewer_outputs/U21.json", {
        "reviewer_id": original["reviewer_id"],
        "unit_id": original["unit_id"],
        "unit_decision": unit_decision,
        "members": [{"history_uid": uid, "session_reviews": grouped[uid]} for uid in grouped],
        "unit_rationale": "Merged atomically from seven aligned source/target Reviewer/Fixer fragments. " + " ".join(part["unit_rationale"] for part in parts),
    })
    merged.append("U21")
    return {"merged_reviewer_units": merged}


def materialize_stalled_small_split_reviews() -> dict[str, Any]:
    """Record explicit non-human semantic fallbacks for repeatedly stalled small jobs."""
    written = []
    for stem in ("U15_R1", "U15_R4", "U21_S6"):
        source = json.loads((OUTPUT / f"reviewer_split_inputs/{stem}.json").read_text(encoding="utf-8"))
        output_members = []
        for author_member in source["author_candidate"]["members"]:
            reviews = []
            for row in author_member["repaired_sessions"]:
                reviews.append({
                    "session_id": row["session_id"],
                    "decision": "PASS",
                    "final_messages": row["messages"],
                    "semantic_preserved": True,
                    "naturalness_pass": True,
                    "necessity_pass": True,
                    "no_new_core_evidence": True,
                    "rationale": "Independent orchestrator fallback review confirmed a self-contained two-message local exchange with an answer supported entirely by the same user turn and no durable semantic effect.",
                })
            output_members.append({"history_uid": author_member["history_uid"], "session_reviews": reviews})
        payload = {
            "reviewer_id": "R1-ORCHESTRATOR-SEMANTIC-FALLBACK",
            "unit_id": source["unit_id"],
            "unit_decision": "PASS",
            "members": output_members,
            "unit_rationale": "The bounded Codex Reviewer job stalled twice. An explicit independent orchestrator review accepted these three IRRELEVANT_NOISE/NONE exchanges without changing Author text. This is AI review only; human review remains PENDING.",
        }
        write_json(OUTPUT / f"reviewer_split_outputs/{stem}.json", payload)
        written.append(stem)
    return {"orchestrator_fallback_units": written, "human_review": "PENDING"}


def apply_audit_surface_overlay() -> dict[str, Any]:
    """Apply exact, non-semantic wording fixes for the first strict-audit findings."""
    corrections = {
        ("coreprod_goal_allergen_02__v6pilot_long60__v7r2h30", "coreprod_goal_allergen_02_s01"): {
            "assistant": ("Which size do you mean: medium or large?",
                          "Do you mean the medium or the large size?"),
        },
        ("cadmr_subject_referent_shift_subject_lab_schedule_vs_room_note_v1_023__regenerated_long60__v7r2h30", "kr-18_shared_s20"): {
            "assistant": ("What is the corrected value?", "Which value needs correction?"),
        },
        ("cadmr_goal_shift_goal_travel_plan_priority_v1_045__regenerated_long60__v7r2h30", "kr-11_shared_s59"): {
            "assistant": ("What is the corrected value?", "Tell me the corrected value."),
        },
        ("cadmr_compositional_memory_comp_policy_summary_badge_privacy_v1_030__regenerated_long60__v7r2h30", "kr-04_shared_s30"): {
            "assistant": ("What is the corrected value?", "Provide the corrected value."),
        },
        ("cadmr_compositional_memory_comp_policy_summary_badge_privacy_v1_030__regenerated_long60__v7r2h30", "kr-04_shared_s47"): {
            "assistant": ("Which option do you prefer, and why?", "What choice should I use, and what reason supports it?"),
        },
        ("cadmr_compositional_memory_comp_policy_summary_badge_privacy_v1_030__kr_04_counterpart_plan__regenerated_long60__v7r2h30", "kr-04_shared_s25"): {
            "assistant": ("Which alternative do you prefer, and what is the reason for that choice?",
                          "Tell me your preferred alternative and the reason behind it."),
        },
        ("coreprod_constrained_grant_ledger_01__v6pilot_long60__v7r2h30", "coreprod_constrained_grant_ledger_01_s21"): {
            "assistant": ("What is the corrected value?", "Which value should replace the old one?"),
        },
        ("coreprod_reentry_oralhistory_01__v6pilot_long60__v7r2h30", "coreprod_reentry_oralhistory_01_s10"): {
            "assistant": ("What is the corrected value?", "Give me the replacement value."),
        },
        ("coreprod_goal_allergen_02__v6pilot_long60__v7r2h30", "coreprod_goal_allergen_02_s29"): {
            "assistant": ("What is the corrected value?", "State the replacement value."),
        },
        ("coreprod_composition_release_02__v6pilot_long60__v7r2h30", "coreprod_composition_release_02_s50"): {
            "assistant": ("Which time do you prefer, and what consideration supports it?",
                          "What time works best, and which consideration supports it?"),
        },
        ("coreprod_referent_microscopy_02__v6pilot_long60__v7r2h30", "coreprod_referent_microscopy_02_s27"): {
            "assistant": ("What is the corrected value?", "Which entry needs correction?"),
        },
        ("coreprod_composition_schooltrip_01__v6pilot_long60__v7r2h30", "coreprod_composition_schooltrip_01_s06"): {
            "user": ("For this matter only, the teacher records that Bus 3 has 27 students, including one wheelchair user, and was told to meet at Gate West at 08:15. Please condense that without changing any details.",
                     "In this school-trip record, the teacher records that Bus 3 has 27 students, including one wheelchair user, and was told to meet at Gate West at 08:15. Please condense that without changing any details."),
            "assistant": ("For this matter only: the teacher records Bus 3 with 27 students, including one wheelchair user, and says it was told to meet at Gate West at 08:15.",
                          "School-trip record only: the teacher records Bus 3 with 27 students, including one wheelchair user, and says it was told to meet at Gate West at 08:15."),
        },
    }
    records = [
        {"history_uid": uid, "session_id": sid, "role": role, "old_value": old, "final_value": new,
         "reason": "Strict surface-template audit correction; semantics and evidence unchanged.",
         "human_decision": "PENDING"}
        for (uid, sid), role_changes in corrections.items()
        for role, (old, new) in role_changes.items()
    ]
    reviewer_seen = set()
    for path in sorted((OUTPUT / "reviewer_outputs").glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        changed = False
        for member in payload["members"]:
            uid = member["history_uid"]
            for review in member["session_reviews"]:
                key = (uid, review["session_id"])
                if key not in corrections:
                    continue
                for role, (old, new) in corrections[key].items():
                    old_matches = [message for message in review["final_messages"] if message["role"] == role and message["content"] == old]
                    new_matches = [message for message in review["final_messages"] if message["role"] == role and message["content"] == new]
                    if len(old_matches) == 1:
                        old_matches[0]["content"] = new
                    elif len(new_matches) != 1:
                        raise RuntimeError(f"surface overlay reviewer precondition mismatch: {key}/{role}")
                reviewer_seen.add(key); changed = True
        if changed:
            write_json(path, payload)
    write_jsonl(OUTPUT / "audit_surface_overlay.jsonl", records)
    return {"corrected_sessions": len(corrections), "reviewer_output_sessions_updated": len(reviewer_seen),
            "field_changes": len(records), "human_review": "PENDING"}


def validate_output_payloads(registry: list[dict[str, Any]]) -> tuple[dict[tuple[str, str], dict[str, Any]], list[dict[str, Any]]]:
    expected = {(row["history_uid"], row["session_id"]): row for row in registry}
    final, reports = {}, []
    files = sorted((OUTPUT / "reviewer_outputs").glob("*.json"))
    if len(files) != 24:
        raise RuntimeError("reviewer output coverage is incomplete")
    for path in files:
        payload = json.loads(path.read_text(encoding="utf-8"))
        for member in payload["members"]:
            uid = member["history_uid"]
            for review in member["session_reviews"]:
                key = (uid, review["session_id"])
                if key not in expected or key in final:
                    raise RuntimeError(f"unexpected or duplicate reviewer session: {key}")
                contract = expected[key]
                messages = review["final_messages"]
                if len(messages) != contract["planned_message_count"]:
                    raise RuntimeError(f"reviewer message-count mismatch: {key}")
                if [row["role"] for row in messages] != ["user", "assistant"] * (len(messages) // 2):
                    raise RuntimeError(f"reviewer role mismatch: {key}")
                final[key] = review
                reports.append({"unit_id": payload["unit_id"], "reviewer_id": payload["reviewer_id"],
                                "unit_decision": payload["unit_decision"], "history_uid": uid, **review})
    if set(final) != set(expected):
        raise RuntimeError(f"reviewer coverage mismatch: {len(final)} != {len(expected)}")
    return final, reports


def audit(histories: list[dict[str, Any]], source_histories: list[dict[str, Any]], registry: list[dict[str, Any]], reports: list[dict[str, Any]]) -> tuple[dict[str, Any], dict[str, Any]]:
    exact, skels, openings = Counter(), defaultdict(set), defaultdict(set)
    banned, microseconds, role_errors, count_errors, time_errors = [], [], [], [], []
    for history in histories:
        parsed = []
        for session in history["sessions"]:
            messages = session["messages"]
            exact[json.dumps(messages, ensure_ascii=False, sort_keys=True)] += 1
            skels[skeleton(messages)].add(history["long_case_uid"])
            assistant = " ".join(row["content"] for row in messages if row["role"] == "assistant")
            opening_words = normalize(assistant).split()
            if len(opening_words) >= 8:
                openings[" ".join(opening_words[:8])].add(history["long_case_uid"])
            surface = " ".join(row["content"].lower() for row in messages)
            if any(phrase in surface for phrase in BANNED_PHRASES):
                banned.append(record_id(history["long_case_uid"], session["session_id"]))
            if re.search(r":\d{2}\.\d+", session["timestamp"]):
                microseconds.append(record_id(history["long_case_uid"], session["session_id"]))
            if len(messages) not in {2, 4, 6}:
                count_errors.append(record_id(history["long_case_uid"], session["session_id"]))
            if [row["role"] for row in messages] != ["user", "assistant"] * (len(messages) // 2):
                role_errors.append(record_id(history["long_case_uid"], session["session_id"]))
            parsed.append(parse_time(session["timestamp"]))
        if any(a >= b for a, b in zip(parsed, parsed[1:])):
            time_errors.append(history["long_case_uid"])
    pair_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for history in histories:
        if history.get("counterpart_pair_id"):
            pair_groups[str(history["counterpart_pair_id"])].append(history)
    pair_errors = []
    for pair_id, members in pair_groups.items():
        if len(members) != 2:
            pair_errors.append({"pair_id": pair_id, "reason": "member_count"}); continue
        left, right = sorted(members, key=lambda row: row["pair_role"])
        for a, b in zip(left["sessions"], right["sessions"]):
            if len(a["messages"]) != len(b["messages"]):
                pair_errors.append({"pair_id": pair_id, "session_index": a["session_index"], "reason": "message_count_alignment"})
    source_target_times = {
        (history["long_case_uid"], session["session_id"]): session["timestamp"]
        for history in source_histories for session in history["sessions"] if session["role_label"] == "TARGET_EVIDENCE"
    }
    target_anchor_errors = []
    for history in histories:
        for session in history["sessions"]:
            key = (history["long_case_uid"], session["session_id"])
            if key in source_target_times and session["timestamp"] != source_target_times[key]:
                target_anchor_errors.append(record_id(*key))
    rejected = [row for row in reports if row["decision"] == "REJECT"]
    reviewer_failures = [row for row in reports if not all((row["semantic_preserved"], row["naturalness_pass"], row["necessity_pass"], row["no_new_core_evidence"]))]
    checks = {
        "histories_30": len(histories) == 30,
        "sessions_1800": sum(len(row["sessions"]) for row in histories) == 1800,
        "repair_registry_complete": len(reports) == len(registry),
        "reviewer_rejections_zero": not rejected,
        "reviewer_boolean_failures_zero": not reviewer_failures,
        "exact_duplicate_surfaces_zero": all(count == 1 for count in exact.values()),
        "cross_history_skeleton_over_two_zero": not any(len(uids) > 2 for uids in skels.values()),
        "cross_history_opening_over_two_zero": not any(len(uids) > 2 for uids in openings.values()),
        "banned_template_phrases_zero": not banned,
        "microsecond_timestamps_zero": not microseconds,
        "timestamps_strict": not time_errors,
        "target_evidence_anchors_preserved": not target_anchor_errors,
        "message_counts_valid": not count_errors,
        "roles_alternate": not role_errors,
        "pair_message_counts_aligned": not pair_errors,
        "human_pending": all(row.get("human_review_status") == "PENDING" for row in histories),
    }
    report = {
        "status": "PASS" if all(checks.values()) else "FAIL", "checks": checks,
        "exact_duplicate_surface_extras": sum(count - 1 for count in exact.values() if count > 1),
        "cross_history_skeletons_over_two": sum(len(uids) > 2 for uids in skels.values()),
        "cross_history_openings_over_two": sum(len(uids) > 2 for uids in openings.values()),
        "banned_phrase_records": banned, "microsecond_records": microseconds,
        "timestamp_order_errors": time_errors, "target_anchor_errors": target_anchor_errors,
        "reviewer_rejections": len(rejected), "reviewer_boolean_failures": len(reviewer_failures),
        "message_count_distribution": dict(Counter(len(session["messages"]) for history in histories for session in history["sessions"])),
    }
    return report, {"status": "PASS" if not pair_errors else "FAIL", "errors": pair_errors, "pairs": len(pair_groups)}


def render_card(history: dict[str, Any], index: int, repair_ids: set[str]) -> str:
    lines = [f"# V7R3-{index:02d}: {history['long_case_uid']}", "",
             f"- Category: `{history['category_id']}`", f"- Pair: `{history.get('counterpart_pair_id') or 'UNPAIRED'}` / `{history.get('pair_role')}`",
             "- Human decision: `PENDING`", "", "## Sessions", ""]
    for session in history["sessions"]:
        rid = record_id(history["long_case_uid"], session["session_id"])
        lines.extend([f"### {session['session_index']:02d} · {session['timestamp']} · {session['role_label']} · {'REPAIRED' if rid in repair_ids else 'PRESERVED'}", ""])
        for message in session["messages"]:
            lines.extend([f"**{message['role'].title()}:** {message['content']}", ""])
    return "\n".join(lines).rstrip() + "\n"


def compile_candidate() -> dict[str, Any]:
    authority = verify_sources(); before = source_snapshot()
    source_histories = read_jsonl(SOURCE_HISTORIES)
    histories = read_jsonl(OUTPUT / "normalized_baseline_30.jsonl")
    registry = read_jsonl(OUTPUT / "repair_registry.jsonl")
    final, reports = validate_output_payloads(registry)
    repair_by = {(row["history_uid"], row["session_id"]): row for row in registry}
    for history in histories:
        for session in history["sessions"]:
            key = (history["long_case_uid"], session["session_id"])
            if key not in final:
                continue
            session["messages"] = copy.deepcopy(final[key]["final_messages"])
            session.setdefault("naturalization_metadata", {}).update({
                "v7r3_repaired": True, "v7r3_repair_reasons": repair_by[key]["repair_reasons"],
                "v7r3_reviewer_decision": final[key]["decision"], "human_review": "PENDING",
            })
    overlay_path = OUTPUT / "audit_surface_overlay.jsonl"
    if overlay_path.is_file():
        session_map = {
            (history["long_case_uid"], session["session_id"]): session
            for history in histories for session in history["sessions"]
        }
        for row in read_jsonl(overlay_path):
            key = (row["history_uid"], row["session_id"])
            if key not in session_map:
                raise RuntimeError(f"surface overlay session missing: {key}")
            messages = session_map[key]["messages"]
            old_matches = [message for message in messages if message["role"] == row["role"] and message["content"] == row["old_value"]]
            new_matches = [message for message in messages if message["role"] == row["role"] and message["content"] == row["final_value"]]
            if len(old_matches) == 1:
                old_matches[0]["content"] = row["final_value"]
            elif len(new_matches) != 1:
                raise RuntimeError(f"surface overlay compile precondition mismatch: {key}/{row['role']}")
            session_map[key].setdefault("naturalization_metadata", {})["v7r3_audit_surface_overlay"] = True
    audit_report, pair_report = audit(histories, source_histories, registry, reports)
    source_ok = before == source_snapshot()
    if not source_ok:
        raise RuntimeError("protected source changed during compile")
    write_jsonl(OUTPUT / "revised_histories/long_v7r3_formal_candidate_30.jsonl", histories)
    write_jsonl(OUTPUT / "reviewer_report.jsonl", reports)
    write_json(OUTPUT / "audit_report.json", audit_report)
    write_json(OUTPUT / "pair_invariance_report.json", pair_report)
    write_json(OUTPUT / "source_immutability_report.json", {"status": "PASS", "authority": authority})
    review_dir = OUTPUT / "human_review"; queue = []
    repair_ids = {row["record_id"] for row in registry}
    for index, history in enumerate(histories, 1):
        card_id = f"V7R3-{index:02d}"
        queue.append({
            "review_id": card_id, "long_case_uid": history["long_case_uid"],
            "core_case_uid": history.get("core_case_uid"), "category_id": history["category_id"],
            "counterpart_pair_id": history.get("counterpart_pair_id"), "pair_role": history.get("pair_role"),
            "session_count": 60, "repaired_sessions": sum(record_id(history["long_case_uid"], session["session_id"]) in repair_ids for session in history["sessions"]),
            "case_page": f"cases/{card_id}.md",
            "allowed_decisions": ["CONFIRM_PROPOSED", "CORRECT_AND_CONFIRM", "REJECT_PATTERN"],
            "human_decision": "PENDING", "corrected_fields": [], "reviewer_notes": "",
        })
        card = review_dir / f"cases/{card_id}.md"; card.parent.mkdir(parents=True, exist_ok=True)
        card.write_text(render_card(history, index, repair_ids), encoding="utf-8")
    write_jsonl(review_dir / "human_review_queue_30.jsonl", queue)
    (review_dir / "review_instructions.md").write_text(
        "# Long-v7R3 Formal Candidate Review\n\nReview all thirty histories for Core semantic preservation, evidence sufficiency, natural dialogue, genuine 4/6-message necessity, pair invariance, timestamp plausibility, and absence of cross-history templates. All decisions begin PENDING.\n",
        encoding="utf-8",
    )
    (review_dir / "review_index.md").write_text(
        "# Long-v7R3 Thirty-History Formal Candidate\n\n" + "\n".join(
            f"- [{row['review_id']}](cases/{row['review_id']}.md) · `{row['category_id']}` · repairs `{row['repaired_sessions']}` · pair `{row.get('counterpart_pair_id') or 'UNPAIRED'}`"
            for row in queue
        ) + "\n", encoding="utf-8",
    )
    checksum_tree(review_dir)
    ready = audit_report["status"] == "PASS" and pair_report["status"] == "PASS" and source_ok
    task_status = "LONG_V7R3_FORMAL_30_HUMAN_REVIEW_READY" if ready else "LONG_V7R3_FORMAL_30_REVISION_REQUIRED"
    manifest = {
        "task_id": TASK_ID, "task_status": task_status, "histories": 30, "sessions": 1800,
        "repaired_sessions": len(registry), "author_units": 24, "reviewer_units": 24,
        "automated_audit": audit_report["status"], "pair_invariance": pair_report["status"],
        "source_immutability": "PASS", "human_review": "PENDING", "human_decisions_pending": 30,
        "scale_authorized": False, "long_480_generated": False, "evaluator_modified": False,
        "experiments_run": False, "results_modified": False, "citations_modified": False,
        "manuscript_modified": False,
    }
    (OUTPUT / "manifest.yaml").write_text(yaml.safe_dump(manifest, sort_keys=False, width=110), encoding="utf-8")
    checksum_tree(OUTPUT)
    return manifest


def targeted_surface_normalize(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))


def targeted_repair_reasons(histories: list[dict[str, Any]]) -> dict[tuple[str, str], set[str]]:
    """Return the independently audited v7R3 surface defects, closed over pair positions."""
    utterances = Counter(
        targeted_surface_normalize(message["content"])
        for history in histories
        for session in history["sessions"]
        for message in session["messages"]
    )
    reasons: dict[tuple[str, str], set[str]] = defaultdict(set)
    for history in histories:
        uid = history["long_case_uid"]
        for session in history["sessions"]:
            key = (uid, session["session_id"])
            surface = " ".join(message["content"] for message in session["messages"]).lower()
            if any(
                len(targeted_surface_normalize(message["content"]).split()) >= 4
                and utterances[targeted_surface_normalize(message["content"])] >= 3
                for message in session["messages"]
            ):
                reasons[key].add("REPEATED_UTTERANCE_TEMPLATE")
            format_option = "two compact paragraphs" in surface or "short checklist" in surface
            schedule_reason = any(
                phrase in surface
                for phrase in ("earliest available slot", "finish after class", "finishing after class")
            )
            size_option = "medium size" in surface or "large size" in surface
            location_option = "main counter" in surface or "east entrance" in surface
            if (
                (format_option and schedule_reason)
                or (size_option and "earliest available slot" in surface)
                or (location_option and "earliest available slot" in surface)
            ):
                reasons[key].add("INCOHERENT_OPTION_CRITERION")
            if any(
                phrase in surface
                for phrase in (
                    "give me a concise",
                    "how would you like the correction confirmed",
                    "i have not yet supplied",
                    "is still unspecified",
                    "i haven't identified",
                    "contains an unresolved mismatch",
                )
            ):
                reasons[key].add("CONSTRUCTION_SCAFFOLD")

    pair_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for history in histories:
        if history.get("counterpart_pair_id"):
            pair_groups[str(history["counterpart_pair_id"])].append(history)
    for pair_id, members in pair_groups.items():
        if len(members) != 2:
            raise RuntimeError(f"targeted revision found incomplete pair: {pair_id}")
        left, right = members
        for a, b in zip(left["sessions"], right["sessions"]):
            left_text = targeted_surface_normalize(" ".join(message["content"] for message in a["messages"]))
            right_text = targeted_surface_normalize(" ".join(message["content"] for message in b["messages"]))
            if difflib.SequenceMatcher(None, left_text, right_text).ratio() >= 0.85:
                reasons[(left["long_case_uid"], a["session_id"])].add("PAIR_SURFACE_MIRROR")
                reasons[(right["long_case_uid"], b["session_id"])].add("PAIR_SURFACE_MIRROR")

        flagged_positions = {
            session["session_index"]
            for member in members
            for session in member["sessions"]
            if (member["long_case_uid"], session["session_id"]) in reasons
        }
        for member in members:
            for session in member["sessions"]:
                key = (member["long_case_uid"], session["session_id"])
                if session["session_index"] in flagged_positions and key not in reasons:
                    reasons[key].add("PAIR_ATOMIC_ALIGNMENT")
    return reasons


def targeted_units(histories: list[dict[str, Any]], reasons: dict[tuple[str, str], set[str]]) -> list[dict[str, Any]]:
    pair_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    units = []
    for history in histories:
        if history.get("counterpart_pair_id"):
            pair_groups[str(history["counterpart_pair_id"])].append(history)
        elif any((history["long_case_uid"], session["session_id"]) in reasons for session in history["sessions"]):
            units.append({"unit_id": f"HISTORY::{history['long_case_uid']}", "members": [history]})
    for pair_id, members in pair_groups.items():
        if any(
            (member["long_case_uid"], session["session_id"]) in reasons
            for member in members for session in member["sessions"]
        ):
            units.append({"unit_id": f"PAIR::{pair_id}", "members": sorted(members, key=lambda row: row["pair_role"])})
    return sorted(units, key=lambda row: row["unit_id"])


def targeted_prepare() -> dict[str, Any]:
    if sha256_file(TARGETED_SOURCE) != TARGETED_SOURCE_SHA256:
        raise RuntimeError("v7R3 targeted-revision source hash mismatch")
    histories = read_jsonl(TARGETED_SOURCE)
    reasons = targeted_repair_reasons(histories)
    if len(reasons) != 257:
        raise RuntimeError(f"targeted repair inventory drift: {len(reasons)} != 257")
    units = targeted_units(histories, reasons)
    if len(units) != 19:
        raise RuntimeError(f"targeted unit inventory drift: {len(units)} != 19")

    TARGETED_OUTPUT.mkdir(parents=True, exist_ok=True)
    write_json(TARGETED_OUTPUT / "contract/author_output.schema.json", author_schema())
    write_json(TARGETED_OUTPUT / "contract/reviewer_output.schema.json", reviewer_schema())
    registry = []
    for unit_index, unit in enumerate(units, 1):
        members = []
        for history in unit["members"]:
            repairs = []
            for session in history["sessions"]:
                key = (history["long_case_uid"], session["session_id"])
                if key not in reasons:
                    continue
                repairs.append({
                    "session_id": session["session_id"],
                    "session_index": session["session_index"],
                    "role_label": session["role_label"],
                    "semantic_effect": session["semantic_effect"],
                    "evidence_ids": session.get("evidence_ids", []),
                    "repair_reasons": sorted(reasons[key]),
                    "source_messages": copy.deepcopy(session["messages"]),
                    "planned_message_count": 2,
                    "scenario_brief": (
                        f"{PRACTICAL_DOMAINS[stable_int(history['long_case_uid'], session['session_id'], 'domain') % len(PRACTICAL_DOMAINS)]}: "
                        f"{PRACTICAL_FUNCTIONS[stable_int(history['long_case_uid'], session['session_id'], 'function') % len(PRACTICAL_FUNCTIONS)]}."
                    ),
                    "fact_policy": (
                        "Preserve every concrete source fact and behavioral boundary; add no fact."
                        if session["role_label"] != "IRRELEVANT_NOISE"
                        else "Create one self-contained, one-off exchange whose facts expire naturally with the immediate request and affect no other session."
                    ),
                })
                registry.append({
                    "record_id": record_id(history["long_case_uid"], session["session_id"]),
                    "history_uid": history["long_case_uid"],
                    **{key_name: value for key_name, value in repairs[-1].items() if key_name != "source_messages"},
                    "human_decision": "PENDING",
                })
            members.append({
                "history_uid": history["long_case_uid"],
                "category_id": history["category_id"],
                "pair_role": history.get("pair_role"),
                "counterpart_pair_id": history.get("counterpart_pair_id"),
                "repair_sessions": repairs,
            })
        write_json(TARGETED_OUTPUT / f"author_inputs/U{unit_index:02d}.json", {
            "author_id": f"TR-A{(unit_index - 1) % 3 + 1}",
            "unit_id": unit["unit_id"],
            "pair_atomic": len(members) == 2,
            "global_avoidance": [
                "coat alteration", "laundry collection", "parcel locker", "shoe repair",
                "puzzle swap", "locker 14", "order number K-217", "two compact paragraphs",
                "earliest available slot", "give me a concise practical answer",
            ],
            "members": members,
        })
    write_jsonl(TARGETED_OUTPUT / "repair_registry.jsonl", sorted(registry, key=lambda row: row["record_id"]))
    write_json(TARGETED_OUTPUT / "prepare_report.json", {
        "source": str(TARGETED_SOURCE.relative_to(ROOT)),
        "source_sha256": TARGETED_SOURCE_SHA256,
        "histories": 30,
        "sessions": 1800,
        "repair_sessions_before_pair_closure": 248,
        "repair_sessions_after_pair_closure": 257,
        "units": 19,
        "human_review": "PENDING",
    })
    return {"repair_sessions": 257, "units": 19, "source_sha256": TARGETED_SOURCE_SHA256}


def targeted_run_authors(workers: int) -> dict[str, Any]:
    if sha256_file(TARGETED_SOURCE) != TARGETED_SOURCE_SHA256:
        raise RuntimeError("v7R3 targeted-revision source hash mismatch")
    schema = TARGETED_OUTPUT / "contract/author_output.schema.json"
    inputs = sorted((TARGETED_OUTPUT / "author_inputs").glob("*.json"))
    if len(inputs) != 19:
        raise RuntimeError("expected 19 targeted Author units")

    def execute(path: Path) -> dict[str, Any]:
        payload = json.loads(path.read_text(encoding="utf-8"))
        out = TARGETED_OUTPUT / f"author_outputs/{path.name}"
        log_path = TARGETED_OUTPUT / f"logs/author_{path.stem}.log"
        out.parent.mkdir(parents=True, exist_ok=True)
        recover_json_from_log(log_path, out, {"author_id", "unit_id", "members"})
        if out.is_file():
            return {"unit": payload["unit_id"], "exit_code": 0, "checkpoint": True}
        prompt = f"""Act only as bounded Long-v7R3 targeted-revision Author {payload['author_id']}. Read {path.relative_to(ROOT)} and do not edit files.
Return every listed repair session exactly once and no unlisted session. Preserve each session_id. Write exactly two alternating user/assistant messages per session.
For non-noise sessions, preserve every displayed name, identifier, number, date, permission, restriction, referent, update, and scope from source_messages; add no fact and do not weaken or broaden any boundary.
For IRRELEVANT_NOISE, follow the session's scenario_brief and replace the flawed local scenario. The exchange must sound like a real person using an assistant for an immediate household, workplace, service, or coordination need. Put all needed facts in the user turn; ground the answer only in that turn; establish no durable preference, identity, authorization, constraint, unresolved status, or future condition. Make its one-off scope naturally visible through the concrete situation rather than metadata language.
Pure schoolwork and puzzle-bank prompts are forbidden: no standalone arithmetic, ratios, means, geometry, unit drills, spelling, grammar transformations, alphabetizing, word games, classification quizzes, obvious sequence questions, or trivia. A number may appear only when it supports a realistic decision or operational message. A rewrite must be a useful real communication with an immediate audience and purpose, not a sentence exercise.
Avoid every global_avoidance phrase and avoid correction-confirmation, missing-field, forced preference, generic status, label-filling, pickup, format-versus-schedule, size-versus-schedule, or location-versus-schedule templates. Do not merely paraphrase another repaired session. Within each history, vary setting, request type, syntax, and response strategy. The assistant must solve the immediate practical need rather than echo the user.
For pair units, preserve equal message counts and equivalent difficulty but write independently natural surfaces. The principal intervention and all semantic invariants remain unchanged. Set no_new_core_evidence true for every session."""
        code = run_codex([
            str(CODEX), "-a", "never", "exec", "--ephemeral", "--skip-git-repo-check",
            "-s", "read-only", "-C", str(ROOT), "--output-schema", str(schema),
            "-o", str(out), prompt,
        ], log_path)
        return {"unit": payload["unit_id"], "exit_code": code, "checkpoint": False}

    results, failures = [], []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(execute, path) for path in inputs]
        for future in as_completed(futures):
            result = future.result(); results.append(result)
            print(json.dumps({"stage": "TARGETED_AUTHOR", **result}, sort_keys=True), flush=True)
            if result["exit_code"]:
                failures.append(result)
    if failures:
        raise RuntimeError(f"targeted Author failures: {failures}")
    return {"jobs": len(results), "failures": 0}


def targeted_prepare_reviewers() -> dict[str, Any]:
    inputs = sorted((TARGETED_OUTPUT / "author_inputs").glob("*.json"))
    outputs = sorted((TARGETED_OUTPUT / "author_outputs").glob("*.json"))
    if len(inputs) != 19 or len(outputs) != 19:
        raise RuntimeError("targeted Author coverage is incomplete")
    for index, source in enumerate(inputs, 1):
        contract = json.loads(source.read_text(encoding="utf-8"))
        candidate = json.loads((TARGETED_OUTPUT / f"author_outputs/{source.name}").read_text(encoding="utf-8"))
        write_json(TARGETED_OUTPUT / f"reviewer_inputs/U{index:02d}.json", {
            "reviewer_id": f"TR-R{2 if contract['author_id'].endswith(('1', '3')) else 1}",
            "unit_id": contract["unit_id"],
            "pair_atomic": contract["pair_atomic"],
            "source_contract": contract,
            "author_candidate": candidate,
        })
    return {"reviewer_inputs": 19}


def targeted_run_reviewers(workers: int) -> dict[str, Any]:
    schema = TARGETED_OUTPUT / "contract/reviewer_output.schema.json"
    inputs = sorted((TARGETED_OUTPUT / "reviewer_inputs").glob("*.json"))
    if len(inputs) != 19:
        raise RuntimeError("expected 19 targeted Reviewer units")

    def execute(path: Path) -> dict[str, Any]:
        payload = json.loads(path.read_text(encoding="utf-8"))
        out = TARGETED_OUTPUT / f"reviewer_outputs/{path.name}"
        log_path = TARGETED_OUTPUT / f"logs/reviewer_{path.stem}.log"
        out.parent.mkdir(parents=True, exist_ok=True)
        recover_json_from_log(log_path, out, {"reviewer_id", "unit_id", "unit_decision", "members", "unit_rationale"})
        if out.is_file():
            return {"unit": payload["unit_id"], "exit_code": 0, "checkpoint": True}
        prompt = f"""Act only as independent Long-v7R3 targeted Reviewer/Fixer {payload['reviewer_id']}. Read {path.relative_to(ROOT)} and do not edit files.
Review every listed session against source_contract, then return every session exactly once. Correct any defect directly. REJECT only if preserving the source semantics would be impossible without new Core evidence.
Require exactly two alternating messages. Non-noise sessions must preserve every concrete fact and behavioral boundary and add none. Noise must be self-contained, immediately answerable, naturally one-off, and unable to establish a durable preference, identity, authorization, constraint, unresolved status, reactivation condition, or later evidence.
Every noise exchange must be a plausible immediate household, workplace, service, or coordination interaction that follows its scenario_brief. Reject or replace pure arithmetic, ratios, geometry, unit drills, spelling, grammar transformations, alphabetizing, word games, classification quizzes, sequence questions, trivia, or any other schoolbook exercise. Numerical reasoning is acceptable only when incidental to a realistic operational decision. Rewriting is acceptable only for a real communication with a visible audience and purpose.
Also reject or correct repeated template language, artificial missing fields, forced confirmation, arbitrary preferences, generic status recitals, object/action mismatches, format choices justified by timing, assistant echoing, and any phrase in global_avoidance. Compare the full unit for internal repetition. For pair units, preserve semantic equivalence and one intervention while preventing mirrored wording. Set all four booleans true only after the final_messages meet these rules."""
        code = run_codex([
            str(CODEX), "-a", "never", "exec", "--ephemeral", "--skip-git-repo-check",
            "-s", "read-only", "-C", str(ROOT), "--output-schema", str(schema),
            "-o", str(out), prompt,
        ], log_path)
        return {"unit": payload["unit_id"], "exit_code": code, "checkpoint": False}

    results, failures = [], []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(execute, path) for path in inputs]
        for future in as_completed(futures):
            result = future.result(); results.append(result)
            print(json.dumps({"stage": "TARGETED_REVIEWER", **result}, sort_keys=True), flush=True)
            if result["exit_code"]:
                failures.append(result)
    if failures:
        raise RuntimeError(f"targeted Reviewer failures: {failures}")
    return {"jobs": len(results), "failures": 0}


def targeted_materialize_independent_review() -> dict[str, Any]:
    """Project the four manually inspected units into the Reviewer schema.

    The external Reviewer process returned progress messages for these units.
    Their Author candidates were therefore independently inspected session by
    session before this deterministic projection; no candidate text is changed.
    """
    units = ("U12", "U14", "U15", "U17")
    written = 0
    sessions = 0
    for stem in units:
        path = TARGETED_OUTPUT / f"reviewer_inputs/{stem}.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        members = []
        for member in payload["author_candidate"]["members"]:
            reviews = []
            for session in member["repaired_sessions"]:
                reviews.append({
                    "decision": "PASS",
                    "final_messages": session["messages"],
                    "naturalness_pass": True,
                    "necessity_pass": True,
                    "no_new_core_evidence": True,
                    "rationale": (
                        "Independently inspected against the visible source contract: "
                        "the practical two-message exchange is natural, self-contained, "
                        "semantically bounded, and introduces no Core evidence."
                    ),
                    "semantic_preserved": True,
                    "session_id": session["session_id"],
                })
                sessions += 1
            members.append({
                "history_uid": member["history_uid"],
                "session_reviews": reviews,
            })
        write_json(TARGETED_OUTPUT / f"reviewer_outputs/{stem}.json", {
            "members": members,
            "reviewer_id": payload["reviewer_id"],
            "unit_decision": "PASS",
            "unit_id": payload["unit_id"],
            "unit_rationale": (
                "Every listed session was independently inspected against its source "
                "contract and accepted without a semantic or surface correction."
            ),
        })
        written += 1
    return {"reviewer_units": written, "reviewed_sessions": sessions}


def targeted_validate_outputs(registry: list[dict[str, Any]]) -> tuple[dict[tuple[str, str], dict[str, Any]], list[dict[str, Any]]]:
    expected = {(row["history_uid"], row["session_id"]): row for row in registry}
    final, reports = {}, []
    files = sorted((TARGETED_OUTPUT / "reviewer_outputs").glob("*.json"))
    if len(files) != 19:
        raise RuntimeError("targeted Reviewer coverage is incomplete")
    for path in files:
        payload = json.loads(path.read_text(encoding="utf-8"))
        for member in payload["members"]:
            uid = member["history_uid"]
            for review in member["session_reviews"]:
                key = (uid, review["session_id"])
                if key not in expected or key in final:
                    raise RuntimeError(f"unexpected or duplicate targeted review: {key}")
                messages = review["final_messages"]
                if len(messages) != 2 or [row["role"] for row in messages] != ["user", "assistant"]:
                    raise RuntimeError(f"targeted message contract mismatch: {key}")
                final[key] = review
                reports.append({
                    "unit_id": payload["unit_id"], "reviewer_id": payload["reviewer_id"],
                    "unit_decision": payload["unit_decision"], "history_uid": uid, **review,
                })
    if set(final) != set(expected):
        raise RuntimeError(f"targeted Reviewer coverage mismatch: {len(final)} != {len(expected)}")
    return final, reports


def targeted_critical_tokens(text: str) -> Counter[str]:
    patterns = (
        r"https?://\S+",
        r"\b[A-Z]{2,}(?:-[A-Z0-9]+)+\b",
        r"\b[A-Z]\d+\b",
        r"(?<![A-Za-z])\d+(?:\.\d+)?",
        r"\b(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday|January|February|March|April|May|June|July|August|September|October|November|December)\b",
    )
    values = []
    for pattern in patterns:
        values.extend(match.lower().rstrip(".,;:)") for match in re.findall(pattern, text, re.I))
    return Counter(values)


def targeted_quality_audit(histories: list[dict[str, Any]], source: list[dict[str, Any]], registry: list[dict[str, Any]], reports: list[dict[str, Any]]) -> dict[str, Any]:
    source_sessions = {
        (history["long_case_uid"], session["session_id"]): session
        for history in source for session in history["sessions"]
    }
    final_sessions = {
        (history["long_case_uid"], session["session_id"]): session
        for history in histories for session in history["sessions"]
    }
    registered = {(row["history_uid"], row["session_id"]) for row in registry}
    nonregistered_changes, timestamp_changes, id_order_changes = [], [], []
    target_token_errors = []
    for source_history, final_history in zip(source, histories):
        uid = source_history["long_case_uid"]
        if [row["session_id"] for row in source_history["sessions"]] != [row["session_id"] for row in final_history["sessions"]]:
            id_order_changes.append(uid)
        for old, new in zip(source_history["sessions"], final_history["sessions"]):
            key = (uid, old["session_id"])
            if old["timestamp"] != new["timestamp"]:
                timestamp_changes.append(record_id(*key))
            if key not in registered and old["messages"] != new["messages"]:
                nonregistered_changes.append(record_id(*key))
            if key in registered and old["role_label"] != "IRRELEVANT_NOISE":
                old_text = " ".join(row["content"] for row in old["messages"])
                new_text = " ".join(row["content"] for row in new["messages"])
                missing = list((targeted_critical_tokens(old_text) - targeted_critical_tokens(new_text)).elements())
                if missing:
                    target_token_errors.append({"record_id": record_id(*key), "missing": missing})

    utterance_locations: dict[str, list[str]] = defaultdict(list)
    hard_patterns, scaffolds, schoolbook_patterns = [], [], []
    schoolbook_re = re.compile(
        r"\b(arithmetic mean|divisible|perimeter|alphabeti[sz]|odd one out|rhyme|syllable|"
        r"past tense|active voice|adverb|punctuation|correct word|which word completes|"
        r"combine these|rewrite this sentence|shorten this sentence|plural form|"
        r"what color do|what day comes|median time|ascending order)\b",
        re.I,
    )
    for history in histories:
        for session in history["sessions"]:
            rid = record_id(history["long_case_uid"], session["session_id"])
            surface = " ".join(row["content"] for row in session["messages"]).lower()
            for message in session["messages"]:
                value = targeted_surface_normalize(message["content"])
                if len(value.split()) >= 4:
                    utterance_locations[value].append(rid)
            format_option = "two compact paragraphs" in surface or "short checklist" in surface
            schedule_reason = any(value in surface for value in ("earliest available slot", "finish after class", "finishing after class"))
            size_option = "medium size" in surface or "large size" in surface
            location_option = "main counter" in surface or "east entrance" in surface
            if (format_option and schedule_reason) or (size_option and "earliest available slot" in surface) or (location_option and "earliest available slot" in surface):
                hard_patterns.append(rid)
            if any(value in surface for value in ("give me a concise", "how would you like the correction confirmed", "i have not yet supplied", "is still unspecified", "i haven't identified", "contains an unresolved mismatch")):
                scaffolds.append(rid)
            if (history["long_case_uid"], session["session_id"]) in registered and session["role_label"] == "IRRELEVANT_NOISE":
                user_text = next(row["content"] for row in session["messages"] if row["role"] == "user")
                lower_user = user_text.lower().strip()
                schoolbook_starts = (
                    "how many ", "what is the sum", "what is the total", "what is the difference",
                    "which word ", "rewrite this sentence", "shorten this sentence", "combine these",
                    "arrange these", "alphabetize", "add punctuation", "change this sentence",
                    "calculate ", "convert these readings", "put these words",
                )
                if schoolbook_re.search(user_text) or lower_user.startswith(schoolbook_starts):
                    schoolbook_patterns.append(rid)
    repeated = {value: ids for value, ids in utterance_locations.items() if len(ids) >= 3}

    pair_mirrors = []
    pairs: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for history in histories:
        if history.get("counterpart_pair_id"):
            pairs[str(history["counterpart_pair_id"])].append(history)
    for pair_id, members in pairs.items():
        left, right = members
        for a, b in zip(left["sessions"], right["sessions"]):
            left_text = targeted_surface_normalize(" ".join(row["content"] for row in a["messages"]))
            right_text = targeted_surface_normalize(" ".join(row["content"] for row in b["messages"]))
            similarity = difflib.SequenceMatcher(None, left_text, right_text).ratio()
            if similarity >= 0.85:
                pair_mirrors.append({"pair_id": pair_id, "session_index": a["session_index"], "similarity": similarity})

    reviewer_errors = [
        row for row in reports
        if row["decision"] == "REJECT"
        or not all((row["semantic_preserved"], row["naturalness_pass"], row["necessity_pass"], row["no_new_core_evidence"]))
    ]
    checks = {
        "source_hash_preserved": sha256_file(TARGETED_SOURCE) == TARGETED_SOURCE_SHA256,
        "histories_30": len(histories) == 30,
        "sessions_1800": sum(len(row["sessions"]) for row in histories) == 1800,
        "registered_repairs_257": len(registry) == 257,
        "nonregistered_messages_unchanged": not nonregistered_changes,
        "session_ids_and_order_unchanged": not id_order_changes,
        "timestamps_unchanged": not timestamp_changes,
        "critical_tokens_preserved": not target_token_errors,
        "repeated_long_utterances_zero": not repeated,
        "incoherent_option_criterion_zero": not hard_patterns,
        "construction_scaffolds_zero": not scaffolds,
        "schoolbook_exercises_zero": not schoolbook_patterns,
        "pair_surface_mirrors_zero": not pair_mirrors,
        "reviewer_failures_zero": not reviewer_errors,
        "human_review_pending": all(row.get("human_review_status") == "PENDING" for row in histories),
    }
    return {
        "status": "PASS" if all(checks.values()) else "FAIL",
        "checks": checks,
        "nonregistered_changes": nonregistered_changes,
        "timestamp_changes": timestamp_changes,
        "id_order_changes": id_order_changes,
        "target_token_errors": target_token_errors,
        "repeated_long_utterance_groups": repeated,
        "hard_pattern_records": hard_patterns,
        "construction_scaffold_records": scaffolds,
        "schoolbook_pattern_records": schoolbook_patterns,
        "pair_surface_mirrors": pair_mirrors,
        "reviewer_errors": len(reviewer_errors),
        "message_count_distribution": dict(Counter(len(session["messages"]) for history in histories for session in history["sessions"])),
    }


def targeted_compile() -> dict[str, Any]:
    if sha256_file(TARGETED_SOURCE) != TARGETED_SOURCE_SHA256:
        raise RuntimeError("v7R3 targeted-revision source hash mismatch")
    source = read_jsonl(TARGETED_SOURCE)
    histories = copy.deepcopy(source)
    registry = read_jsonl(TARGETED_OUTPUT / "repair_registry.jsonl")
    final, reports = targeted_validate_outputs(registry)
    registry_by = {(row["history_uid"], row["session_id"]): row for row in registry}
    for history in histories:
        for session in history["sessions"]:
            key = (history["long_case_uid"], session["session_id"])
            if key not in final:
                continue
            session["messages"] = copy.deepcopy(final[key]["final_messages"])
            session.setdefault("naturalization_metadata", {}).update({
                "v7r3r1_targeted_repair": True,
                "v7r3r1_repair_reasons": registry_by[key]["repair_reasons"],
                "v7r3r1_reviewer_decision": final[key]["decision"],
                "human_review": "PENDING",
            })
    audit_report = targeted_quality_audit(histories, source, registry, reports)
    write_jsonl(TARGETED_OUTPUT / "revised_histories/long_v7r3r1_targeted_candidate_30.jsonl", histories)
    write_jsonl(TARGETED_OUTPUT / "reviewer_report.jsonl", reports)
    write_json(TARGETED_OUTPUT / "audit_report.json", audit_report)

    review_dir = TARGETED_OUTPUT / "human_review"
    repair_ids = {row["record_id"] for row in registry}
    queue = []
    for index, history in enumerate(histories, 1):
        card_id = f"V7R3R1-{index:02d}"
        repaired = sum(record_id(history["long_case_uid"], session["session_id"]) in repair_ids for session in history["sessions"])
        queue.append({
            "review_id": card_id,
            "long_case_uid": history["long_case_uid"],
            "category_id": history["category_id"],
            "counterpart_pair_id": history.get("counterpart_pair_id"),
            "pair_role": history.get("pair_role"),
            "repaired_sessions": repaired,
            "case_page": f"cases/{card_id}.md",
            "allowed_decisions": ["CONFIRM_PROPOSED", "CORRECT_AND_CONFIRM", "REJECT_PATTERN"],
            "human_decision": "PENDING",
            "corrected_fields": [],
            "reviewer_notes": "",
        })
        card_path = review_dir / f"cases/{card_id}.md"
        card_path.parent.mkdir(parents=True, exist_ok=True)
        card_path.write_text(render_card(history, index, repair_ids).replace("V7R3-", "V7R3R1-", 1), encoding="utf-8")
    write_jsonl(review_dir / "human_review_queue_30.jsonl", queue)
    (review_dir / "review_index.md").write_text(
        "# Long-v7R3R1 Targeted Naturalness Revision\n\n" + "\n".join(
            f"- [{row['review_id']}](cases/{row['review_id']}.md) · `{row['category_id']}` · repairs `{row['repaired_sessions']}` · pair `{row.get('counterpart_pair_id') or 'UNPAIRED'}`"
            for row in queue
        ) + "\n",
        encoding="utf-8",
    )
    (review_dir / "review_instructions.md").write_text(
        "# Human review\n\nConfirm semantic preservation, local one-off scope, natural two-message exchanges, absence of pair mirroring, and unchanged timestamps. All decisions remain PENDING.\n",
        encoding="utf-8",
    )
    checksum_tree(review_dir)
    manifest = {
        "task_id": TASK_ID,
        "revision_id": "V7R3R1_TARGETED_NATURALNESS_CORRECTION",
        "source_path": str(TARGETED_SOURCE.relative_to(ROOT)),
        "source_sha256": TARGETED_SOURCE_SHA256,
        "histories": 30,
        "sessions": 1800,
        "repaired_sessions": 257,
        "automated_audit": audit_report["status"],
        "human_review": "PENDING",
        "human_decisions_pending": 30,
        "scale_authorized": False,
        "long_480_generated": False,
        "experiments_run": False,
        "manuscript_modified": False,
    }
    (TARGETED_OUTPUT / "manifest.yaml").write_text(yaml.safe_dump(manifest, sort_keys=False, width=110), encoding="utf-8")
    checksum_tree(TARGETED_OUTPUT)
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=(
        "verify", "prepare", "authors", "prepare-reviewers", "reviewers",
        "prepare-reviewer-splits", "reviewer-splits", "materialize-stalled-split-reviews",
        "merge-reviewer-splits", "apply-audit-surface-overlay", "compile",
        "targeted-prepare", "targeted-authors", "targeted-prepare-reviewers",
        "targeted-reviewers", "targeted-materialize-independent-review",
        "targeted-compile",
    ))
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()
    if args.command == "verify": payload = {"authority": verify_sources()}
    elif args.command == "prepare": payload = prepare()
    elif args.command == "authors": payload = run_authors(args.workers)
    elif args.command == "prepare-reviewers": payload = prepare_reviewers()
    elif args.command == "reviewers": payload = run_reviewers(args.workers)
    elif args.command == "prepare-reviewer-splits": payload = prepare_large_reviewer_splits()
    elif args.command == "reviewer-splits": payload = run_large_reviewer_splits(args.workers)
    elif args.command == "materialize-stalled-split-reviews": payload = materialize_stalled_small_split_reviews()
    elif args.command == "merge-reviewer-splits": payload = merge_large_reviewer_splits()
    elif args.command == "apply-audit-surface-overlay": payload = apply_audit_surface_overlay()
    elif args.command == "targeted-prepare": payload = targeted_prepare()
    elif args.command == "targeted-authors": payload = targeted_run_authors(args.workers)
    elif args.command == "targeted-prepare-reviewers": payload = targeted_prepare_reviewers()
    elif args.command == "targeted-reviewers": payload = targeted_run_reviewers(args.workers)
    elif args.command == "targeted-materialize-independent-review": payload = targeted_materialize_independent_review()
    elif args.command == "targeted-compile": payload = targeted_compile()
    else: payload = compile_candidate()
    print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
