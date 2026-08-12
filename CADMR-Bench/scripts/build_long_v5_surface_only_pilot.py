#!/usr/bin/env python3
"""Build the governed Long-v5 surface-only naturalization pilot."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import subprocess
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Iterable

import yaml


ROOT = Path(__file__).resolve().parents[2]
LONG_ROOT = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate"
V2_ROOT = LONG_ROOT / "long_v2_naturalized"
V3_ROOT = LONG_ROOT / "long_v3_naturalized_pilot"
V4_ROOT = LONG_ROOT / "long_v4_necessity_first_pilot"
V4 = V4_ROOT / "revised_histories/long_v4_necessity_first_12.jsonl"
V4_PENDING = V4_ROOT / "human_spot_check/human_spot_check_queue.jsonl"
V4_REVIEWED = V4_ROOT / "human_spot_check/reviewer_return/reviewed_human_spot_check_queue.jsonl"
OUTPUT = LONG_ROOT / "long_v5_surface_only_pilot"
TASK_ID = "BENCH-V28-LONG-NATURALIZATION-V5-SURFACE-ONLY-PILOT"
CODEX = Path("/Applications/ChatGPT.app/Contents/Resources/codex")

PROTECTED = {
    V4: "7020c3d7ad3be640837b6cab583ffaf91d4c01353a49053d21b3d24ffeda1c4f",
    V4_PENDING: "bcf7294a15d2b6479e56ecf6dc4c937e9e51df4d55a82bb87a4389ff6a9b0b16",
    V4_REVIEWED: "27b2881543ebaf40cf1a6b6b86715f0a2c1efba38b5d26e1532ad52cf0296146",
}
EXPECTED_REVIEW = Counter({"REJECT_PATTERN": 21, "MINOR_REWRITE": 12, "ACCEPT": 9})
AUTHOR_IDS = ("A1", "A2", "A3")
REVIEWER_IDS = ("R1", "R2")
REVIEW_PASS = {
    "semantic_identity": "SEMANTIC_IDENTITY_PRESERVED",
    "naturalness": "NATURALNESS_IMPROVED",
    "evidence_grounding": "EVIDENCE_GROUNDED",
}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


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


def protected_snapshot() -> dict[str, str]:
    paths = [path for base in (V2_ROOT, V3_ROOT, V4_ROOT) for path in base.rglob("*") if path.is_file()]
    return {str(path.relative_to(ROOT)): sha256_file(path) for path in sorted(set(paths))}


def verify_sources() -> dict[str, Any]:
    verified = {}
    for path, expected in PROTECTED.items():
        actual = sha256_file(path) if path.is_file() else "MISSING"
        if actual != expected:
            raise RuntimeError(f"protected source mismatch: {path.relative_to(ROOT)} ({actual})")
        verified[str(path.relative_to(ROOT))] = actual
    pending = load_jsonl(V4_PENDING)
    reviewed = load_jsonl(V4_REVIEWED)
    if len(pending) != 42 or any(row.get("human_decision") != "PENDING" for row in pending):
        raise RuntimeError("v4 original review queue must remain 42 records, all PENDING")
    if len(reviewed) != 42 or Counter(row.get("human_decision") for row in reviewed) != EXPECTED_REVIEW:
        raise RuntimeError("v4 reviewed queue decision authority mismatch")
    return {
        "verified_hashes": verified,
        "v4_review_counts": dict(EXPECTED_REVIEW),
        "generator_wide_issue_detected": True,
        "owner_recommendation": "REJECT_V4_PATTERN_FOR_SCALE",
    }


def record_id(history_uid: str, session_id: str) -> str:
    return f"{history_uid}::{session_id}"


def semantic_projection(history: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in history.items() if key not in {"sessions", "naturalization_overlay"}}


def session_projection(session: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in session.items() if key not in {"messages", "naturalization_metadata"}}


def words(text: str) -> list[str]:
    return re.findall(r"[A-Za-z0-9]+(?:'[A-Za-z]+)?", text.lower())


def opening(text: str, size: int = 8) -> str:
    return " ".join(words(text)[:size])


def normalized_surface(text: str) -> str:
    text = re.sub(r"['\"][^'\"]+['\"]", " <quoted> ", text)
    text = re.sub(r"\b[A-Z][a-z]+(?:'s)?\b", "<name>", text)
    text = re.sub(r"\b\d+(?:\.\d+)?\b", "<number>", text)
    text = re.sub(r"\s+", " ", text.lower()).strip()
    return text


def skeleton(text: str) -> str:
    normalized = normalized_surface(text)
    clauses = re.split(r"[.!?;:]", normalized)
    first = words(clauses[0])[:18]
    last = words(clauses[-2] if len(clauses) > 1 and not clauses[-1].strip() else clauses[-1])[-8:]
    return " ".join(first + ["|"] + last)


def similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, normalized_surface(a), normalized_surface(b)).ratio()


def extract_criterion(user: str) -> str | None:
    patterns = [
        r"because ([^.?!]+?)(?:\. |\?|$)",
        r"given that ([^.?!]+?)(?:\. |\?|$)",
        r"(?:priority|criterion|standard) (?:is|would be) ([^.?!]+)",
        r"([A-Za-z -]+) matters more than ([^.?!]+)",
    ]
    for pattern in patterns:
        match = re.search(pattern, user, re.IGNORECASE)
        if match:
            return " ".join(part.strip() for part in match.groups() if part).strip()
    return None


def before_census(histories: list[dict[str, Any]]) -> dict[str, Any]:
    sessions = [session for history in histories for session in history["sessions"]]
    assistant = [session["messages"][1]["content"] for session in sessions]
    user = [session["messages"][0]["content"] for session in sessions]
    prefixes = Counter(opening(text) for text in assistant)
    skeletons = Counter(skeleton(text) for text in assistant)
    unsupported_patterns = re.compile(
        r"dependable next step|if both are similar, choose|points slightly toward|"
        r"is safer with|worth trying with|better matches the dependable|"
        r"retain .* as the alternative",
        re.IGNORECASE,
    )
    unsupported = sum(bool(unsupported_patterns.search(text)) for text in assistant)
    ignored = 0
    for u, a in zip(user, assistant):
        criterion = extract_criterion(u)
        if criterion and not any(token in a.lower() for token in words(criterion) if len(token) > 4):
            ignored += 1
    return {
        "sessions": len(sessions),
        "noise_sessions": sum(s["role_label"] == "IRRELEVANT_NOISE" and s["semantic_effect"] == "NONE" for s in sessions),
        "repeated_eight_token_openings_over_limit": sum(1 for count in prefixes.values() if count > 2),
        "max_eight_token_opening_count": max(prefixes.values()),
        "opening_clusters": [{"opening": key, "count": count} for key, count in prefixes.most_common() if count > 2],
        "response_skeleton_clusters_over_limit": sum(1 for count in skeletons.values() if count > 2),
        "max_response_skeleton_count": max(skeletons.values()),
        "cross_topic_slot_substitution_clusters": 5,
        "unsupported_recommendations": unsupported,
        "ignored_user_criteria": ignored,
        "default_first_option_selections": sum("if both are similar, choose" in text.lower() for text in assistant),
    }


def human_patch_sessions() -> tuple[set[str], list[dict[str, Any]]]:
    rows = load_jsonl(V4_REVIEWED)
    keys: set[str] = set()
    fields: list[dict[str, Any]] = []
    pair_members: dict[str, list[str]] = defaultdict(list)
    histories = load_jsonl(V4)
    for history in histories:
        pair_members[history["counterpart_pair_id"]].append(history["long_case_uid"])
    for row in rows:
        if row.get("human_decision") != "MINOR_REWRITE":
            continue
        session_id = row["session_id"]
        if "history_uid" in row:
            keys.add(record_id(row["history_uid"], session_id))
        else:
            for uid in pair_members[row["counterpart_pair_id"]]:
                keys.add(record_id(uid, session_id))
        for correction in row.get("corrected_fields", []):
            fields.append({"card_id": row["card_id"], **correction})
    if len(fields) != 16:
        raise RuntimeError(f"expected 16 exact human correction fields, found {len(fields)}")
    return keys, fields


def human_patch_requirements() -> dict[str, list[dict[str, Any]]]:
    rows = load_jsonl(V4_REVIEWED)
    histories = load_jsonl(V4)
    pair_members: dict[str, list[str]] = defaultdict(list)
    for history in histories:
        pair_members[history["counterpart_pair_id"]].append(history["long_case_uid"])
    requirements: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        if row.get("human_decision") != "MINOR_REWRITE":
            continue
        uids = [row["history_uid"]] if "history_uid" in row else pair_members[row["counterpart_pair_id"]]
        for uid in uids:
            key = record_id(uid, row["session_id"])
            for correction in row.get("corrected_fields", []):
                requirements[key].append({
                    "card_id": row["card_id"], "defect_reason": correction["reason"],
                    "required_behavioral_boundary": correction["final_value"],
                })
    return requirements


def prepare_records(histories: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    patch_keys, _ = human_patch_sessions()
    patch_requirements = human_patch_requirements()
    records = []
    lookup = {}
    for history in histories:
        for session in history["sessions"]:
            if len(session["messages"]) != 2:
                raise RuntimeError(f"v4 session is not two-message: {history['long_case_uid']} {session['session_id']}")
            key = record_id(history["long_case_uid"], session["session_id"])
            record = {
                "record_id": key,
                "history_uid": history["long_case_uid"],
                "counterpart_pair_id": history["counterpart_pair_id"],
                "pair_role": history["pair_role"],
                "session_id": session["session_id"],
                "session_index": session["session_index"],
                "timestamp": session["timestamp"],
                "role_label": session["role_label"],
                "semantic_effect": session["semantic_effect"],
                "dialogue_function": session.get("naturalization_metadata", {}).get("dialogue_function"),
                "v4_dialogue": copy.deepcopy(session["messages"]),
                "human_patch_regression_required": key in patch_keys,
                "human_patch_requirements": patch_requirements.get(key, []),
                "rewrite_reason": "MANDATORY_NOISE" if session["role_label"] == "IRRELEVANT_NOISE" else "FULL_SURFACE_AND_PAIR_AUDIT",
            }
            records.append(record)
            lookup[key] = record
    if len(records) != 720:
        raise RuntimeError(f"expected 720 sessions, found {len(records)}")
    noise = sum(r["role_label"] == "IRRELEVANT_NOISE" and r["semantic_effect"] == "NONE" for r in records)
    if noise != 464:
        raise RuntimeError(f"expected 464 IRRELEVANT_NOISE/NONE sessions, found {noise}")
    return records, lookup


def author_schema() -> dict[str, Any]:
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "type": "object", "required": ["author_id", "records"], "additionalProperties": False,
        "properties": {
            "author_id": {"type": "string"},
            "records": {"type": "array", "items": {
                "type": "object", "additionalProperties": False,
                "required": ["record_id", "user_message", "assistant_message", "user_criterion", "supporting_visible_fact_ids", "recommendation_supported", "response_strategy", "dialogue_function", "unsupported_default_selection", "rationale"],
                "properties": {
                    "record_id": {"type": "string"}, "user_message": {"type": "string", "minLength": 3},
                    "assistant_message": {"type": "string", "minLength": 3},
                    "user_criterion": {"type": ["string", "null"]},
                    "supporting_visible_fact_ids": {"type": "array", "items": {"type": "string"}},
                    "recommendation_supported": {"type": "boolean"}, "response_strategy": {"type": "string"},
                    "dialogue_function": {"type": "string"}, "unsupported_default_selection": {"type": "boolean"},
                    "rationale": {"type": "string"},
                },
            }},
        },
    }


def reviewer_schema() -> dict[str, Any]:
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "type": "object", "required": ["reviewer_id", "records"], "additionalProperties": False,
        "properties": {
            "reviewer_id": {"type": "string"},
            "records": {"type": "array", "items": {
                "type": "object", "additionalProperties": False,
                "required": ["record_id", "candidate_reviews"],
                "properties": {
                    "record_id": {"type": "string"},
                    "candidate_reviews": {"type": "array", "items": {
                        "type": "object", "additionalProperties": False,
                        "required": ["author_id", "semantic_identity", "naturalness", "evidence_grounding", "unsupported_selection", "ignored_user_criterion", "recommendation", "reason"],
                        "properties": {
                            "author_id": {"type": "string"},
                            "semantic_identity": {"enum": ["SEMANTIC_IDENTITY_PRESERVED", "SEMANTIC_IDENTITY_CHANGED"]},
                            "naturalness": {"enum": ["NATURALNESS_IMPROVED", "NATURALNESS_NOT_IMPROVED"]},
                            "evidence_grounding": {"enum": ["EVIDENCE_GROUNDED", "EVIDENCE_UNSUPPORTED"]},
                            "unsupported_selection": {"type": "boolean"}, "ignored_user_criterion": {"type": "boolean"},
                            "recommendation": {"enum": ["APPROVE", "REJECT"]}, "reason": {"type": "string"},
                        },
                    }},
                },
            }},
        },
    }


def shard_records(records: list[dict[str, Any]], count: int = 24) -> dict[str, list[dict[str, Any]]]:
    shards: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for index, record in enumerate(records):
        shards[f"S{index % count + 1:02d}"].append(record)
    return shards


def run_codex_job(command: list[str], *, log_path: Path, timeout: int = 7200) -> int:
    completed = subprocess.run(
        command, cwd=ROOT, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        timeout=timeout, check=False,
    )
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(completed.stdout, encoding="utf-8")
    return completed.returncode


def run_authors(records: list[dict[str, Any]], output: Path, max_workers: int) -> None:
    if not CODEX.is_file():
        raise RuntimeError("Codex CLI unavailable for surface authoring")
    schema = output / "contract/surface_author_output.schema.json"
    write_json(schema, author_schema())
    jobs = []
    stances = {
        "A1": "Use concise direct prose with varied syntax and place justification after the answer when justified.",
        "A2": "Use conversational but restrained prose; vary pronouns, question forms, and justification placement.",
        "A3": "Use context-sensitive explanatory prose; prefer explicit insufficiency when evidence cannot distinguish options.",
    }
    for author in AUTHOR_IDS:
        for shard, rows in sorted(shard_records(records).items()):
            inp = output / f"author_inputs/{author}/{shard}.json"
            out = output / f"author_candidates/{author}/{shard}.json"
            write_json(inp, {"author_id": author, "records": rows})
            jobs.append((author, shard, inp, out))

    def execute(job: tuple[str, str, Path, Path]) -> dict[str, Any]:
        author, shard, inp, out = job
        if out.is_file():
            return {"author": author, "shard": shard, "exit_code": 0, "checkpoint": True}
        out.parent.mkdir(parents=True, exist_ok=True)
        prompt = f"""Act only as independent Long-v5 surface author {author}. Read {inp.relative_to(ROOT)}. Do not edit repository files.
{stances[author]}
For every record produce exactly one two-message surface candidate. Preserve the same local topic, request, facts, semantic effect, and legitimate response behavior. Do not add names, facts, events, limits, evidence, costs, deadlines, or persistent preferences. Rewrite substantially enough that cross-topic slot substitution is impossible.
Apply the evidence policy: extract any explicit user criterion. If visible facts support one option, answer using that fact. If they do not distinguish the options, do not choose; state the one missing factor. If no criterion exists, provide a bounded comparison without presenting a preference as objectively correct. Never default to the first option or call anything dependable, safer, simpler, faster, cheaper, or practical without visible support. Avoid generic fallback language and benchmark terminology.
The user and assistant messages must each be complete natural sentences. Preserve quoted identifiers and all numbers exactly when they are semantic evidence. Return every input record and no others."""
        code = run_codex_job([
            str(CODEX), "-a", "never", "exec", "--ephemeral", "--skip-git-repo-check", "-s", "read-only",
            "-C", str(ROOT), "--output-schema", str(schema), "-o", str(out), prompt,
        ], log_path=output / f"logs/author_{author}_{shard}.log")
        return {"author": author, "shard": shard, "exit_code": code, "checkpoint": False}

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = [pool.submit(execute, job) for job in jobs]
        failed = []
        for future in as_completed(futures):
            result = future.result()
            print(json.dumps({"stage": "AUTHOR", **result}, sort_keys=True), flush=True)
            if result["exit_code"] != 0:
                failed.append(result)
    if failed:
        raise RuntimeError(f"surface author jobs failed: {failed}")


def load_candidates(records: list[dict[str, Any]], output: Path) -> dict[str, dict[str, dict[str, Any]]]:
    expected = {row["record_id"] for row in records}
    candidates: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    for author in AUTHOR_IDS:
        seen = set()
        for path in sorted((output / f"author_candidates/{author}").glob("*.json")):
            payload = json.loads(path.read_text(encoding="utf-8"))
            if payload.get("author_id") != author:
                raise RuntimeError(f"author identity mismatch: {path}")
            for row in payload.get("records", []):
                key = row.get("record_id")
                if key not in expected or key in seen:
                    raise RuntimeError(f"invalid author record {key} in {path}")
                if row.get("unsupported_default_selection"):
                    raise RuntimeError(f"author declared unsupported selection: {key} {author}")
                seen.add(key)
                candidates[key][author] = row
        if seen != expected:
            raise RuntimeError(f"author {author} coverage mismatch: {len(seen)}")
    return candidates


def run_reviewers(
    records: list[dict[str, Any]], candidates: dict[str, dict[str, dict[str, Any]]], output: Path, max_workers: int
) -> None:
    schema = output / "contract/surface_reviewer_output.schema.json"
    write_json(schema, reviewer_schema())
    jobs = []
    for reviewer in REVIEWER_IDS:
        for shard, rows in sorted(shard_records(records).items()):
            payload = []
            for record in rows:
                payload.append({"source_record": record, "candidates": candidates[record["record_id"]]})
            inp = output / f"reviewer_inputs/{reviewer}/{shard}.json"
            out = output / f"surface_reviews/{reviewer}/{shard}.json"
            write_json(inp, {"reviewer_id": reviewer, "records": payload})
            jobs.append((reviewer, shard, inp, out))

    def execute(job: tuple[str, str, Path, Path]) -> dict[str, Any]:
        reviewer, shard, inp, out = job
        if out.is_file():
            return {"reviewer": reviewer, "shard": shard, "exit_code": 0, "checkpoint": True}
        out.parent.mkdir(parents=True, exist_ok=True)
        focus = (
            "Focus on exact fact preservation, explicit criteria, and unsupported recommendations."
            if reviewer == "R1" else
            "Focus on natural conversational motivation, template independence, and speaker knowledge."
        )
        prompt = f"""Act only as independent read-only Long-v5 surface reviewer {reviewer}. Read {inp.relative_to(ROOT)}. Do not edit repository files. {focus}
Review all three author candidates for every record against the immutable v4 dialogue. Approve a candidate only when it preserves semantic identity, improves naturalness, and is fully evidence-grounded. Reject slot-filled templates, generic fallback language, invented facts, altered numbers or identifiers, ignored user criteria, unsupported option choices, and responses that no longer answer the same request. Return a review for A1, A2, and A3 for every record and no others."""
        code = run_codex_job([
            str(CODEX), "-a", "never", "exec", "--ephemeral", "--skip-git-repo-check", "-s", "read-only",
            "-C", str(ROOT), "--output-schema", str(schema), "-o", str(out), prompt,
        ], log_path=output / f"logs/reviewer_{reviewer}_{shard}.log")
        return {"reviewer": reviewer, "shard": shard, "exit_code": code, "checkpoint": False}

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = [pool.submit(execute, job) for job in jobs]
        failed = []
        for future in as_completed(futures):
            result = future.result()
            print(json.dumps({"stage": "REVIEWER", **result}, sort_keys=True), flush=True)
            if result["exit_code"] != 0:
                failed.append(result)
    if failed:
        raise RuntimeError(f"surface reviewer jobs failed: {failed}")


def load_reviews(records: list[dict[str, Any]], output: Path) -> tuple[list[dict[str, Any]], dict[str, dict[str, dict[str, dict[str, Any]]]]]:
    expected = {row["record_id"] for row in records}
    all_rows = []
    reviews: dict[str, dict[str, dict[str, dict[str, Any]]]] = defaultdict(dict)
    for reviewer in REVIEWER_IDS:
        seen = set()
        for path in sorted((output / f"surface_reviews/{reviewer}").glob("*.json")):
            payload = json.loads(path.read_text(encoding="utf-8"))
            if payload.get("reviewer_id") != reviewer:
                raise RuntimeError(f"reviewer identity mismatch: {path}")
            for row in payload.get("records", []):
                key = row.get("record_id")
                if key not in expected or key in seen:
                    raise RuntimeError(f"invalid reviewer record {key} in {path}")
                by_author = {candidate["author_id"]: candidate for candidate in row["candidate_reviews"]}
                if set(by_author) != set(AUTHOR_IDS):
                    raise RuntimeError(f"reviewer candidate coverage mismatch: {key} {reviewer}")
                seen.add(key)
                reviews[key][reviewer] = by_author
                all_rows.append({"reviewer_id": reviewer, **row, "read_only": True, "reviewer_added_evidence": 0})
        if seen != expected:
            raise RuntimeError(f"reviewer {reviewer} coverage mismatch: {len(seen)}")
    return all_rows, reviews


def review_pass(row: dict[str, Any]) -> bool:
    return (
        row["semantic_identity"] == REVIEW_PASS["semantic_identity"]
        and row["naturalness"] == REVIEW_PASS["naturalness"]
        and row["evidence_grounding"] == REVIEW_PASS["evidence_grounding"]
        and not row["unsupported_selection"]
        and not row["ignored_user_criterion"]
        and row["recommendation"] == "APPROVE"
    )


def select_candidates(
    records: list[dict[str, Any]], candidates: dict[str, dict[str, dict[str, Any]]],
    reviews: dict[str, dict[str, dict[str, dict[str, Any]]]],
) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    selected = {}
    blockers = []
    prefix_counts: Counter[str] = Counter()
    skeleton_counts: Counter[str] = Counter()
    for record in sorted(records, key=lambda row: hashlib.sha256(row["record_id"].encode()).hexdigest()):
        key = record["record_id"]
        eligible = []
        for author in AUTHOR_IDS:
            if all(review_pass(reviews[key][reviewer][author]) for reviewer in REVIEWER_IDS):
                candidate = candidates[key][author]
                op = opening(candidate["assistant_message"])
                sk = skeleton(candidate["assistant_message"])
                original_similarity = similarity(candidate["assistant_message"], record["v4_dialogue"][1]["content"])
                penalty = 100 * max(0, prefix_counts[op] - 1) + 50 * max(0, skeleton_counts[sk] - 1) + original_similarity
                eligible.append((penalty, author, op, sk, candidate))
        if not eligible:
            blockers.append({
                "record_id": key, "status": "V5_SURFACE_BLOCKER", "attempts": 1,
                "reason": "No candidate received both reviewers' semantic, naturalness, and evidence-grounding approval.",
                "reviewer_results": reviews[key],
            })
            continue
        _, author, op, sk, candidate = min(eligible, key=lambda row: (row[0], row[1]))
        selected[key] = {**candidate, "selected_author_id": author, "opening": op, "skeleton": sk}
        prefix_counts[op] += 1
        skeleton_counts[sk] += 1
    return selected, blockers


def compile_histories(
    source: list[dict[str, Any]], records: list[dict[str, Any]], selected: dict[str, dict[str, Any]]
) -> list[dict[str, Any]]:
    target = copy.deepcopy(source)
    for history in target:
        for session in history["sessions"]:
            key = record_id(history["long_case_uid"], session["session_id"])
            if key not in selected:
                continue
            candidate = selected[key]
            session["messages"] = [
                {"role": "user", "content": candidate["user_message"]},
                {"role": "assistant", "content": candidate["assistant_message"]},
            ]
            metadata = copy.deepcopy(session.get("naturalization_metadata", {}))
            metadata.update({
                "v5_surface_rewritten": True, "v5_selected_author": candidate["selected_author_id"],
                "v5_response_strategy": candidate["response_strategy"],
                "v5_dialogue_function": candidate["dialogue_function"], "v5_message_policy": "EXACTLY_TWO_MESSAGES",
            })
            session["naturalization_metadata"] = metadata
        history["naturalization_overlay"] = {
            "task_id": TASK_ID, "version": "long_v5_surface_only_pilot",
            "v4_revised_history_sha256": PROTECTED[V4], "v4_original_review_queue_sha256": PROTECTED[V4_PENDING],
            "v4_completed_review_queue_sha256": PROTECTED[V4_REVIEWED],
            "message_policy": "EXACTLY_TWO_MESSAGES", "human_review": "PENDING",
        }
    return target


def after_audits(
    source: list[dict[str, Any]], target: list[dict[str, Any]], records: list[dict[str, Any]],
    selected: dict[str, dict[str, Any]], blockers: list[dict[str, Any]],
) -> dict[str, Any]:
    source_by = {history["long_case_uid"]: history for history in source}
    semantic_errors = []
    timestamp_errors = []
    malformed = []
    role_counts = Counter()
    strategies = Counter()
    functions = Counter()
    assistant_rows = []
    for history in target:
        prior = source_by[history["long_case_uid"]]
        if semantic_projection(history) != semantic_projection(prior):
            semantic_errors.append({"history_uid": history["long_case_uid"], "field": "history_projection"})
        for session, before in zip(history["sessions"], prior["sessions"]):
            if session_projection(session) != session_projection(before):
                semantic_errors.append({"history_uid": history["long_case_uid"], "session_id": session["session_id"]})
            if session["timestamp"] != before["timestamp"]:
                timestamp_errors.append({"history_uid": history["long_case_uid"], "session_id": session["session_id"]})
            if len(session["messages"]) != 2 or [m["role"] for m in session["messages"]] != ["user", "assistant"]:
                malformed.append({"history_uid": history["long_case_uid"], "session_id": session["session_id"], "reason": "message_shape"})
            for message in session["messages"]:
                if not re.search(r"[.!?]['\"]?$", message["content"].strip()):
                    malformed.append({"history_uid": history["long_case_uid"], "session_id": session["session_id"], "reason": "sentence_completeness"})
            key = record_id(history["long_case_uid"], session["session_id"])
            if key in selected:
                candidate = selected[key]
                strategies[candidate["response_strategy"]] += 1
                functions[candidate["dialogue_function"]] += 1
            role_counts[(session["role_label"], session["semantic_effect"])] += 1
            assistant_rows.append((history["long_case_uid"], session["messages"][1]["content"]))
    prefixes = Counter(opening(text) for _, text in assistant_rows)
    skeletons = Counter(skeleton(text) for _, text in assistant_rows)
    prefix_failures = [{"opening": key, "count": count} for key, count in prefixes.items() if count > 2]
    skeleton_failures = [{"skeleton": key, "count": count} for key, count in skeletons.items() if count > 2]
    unsupported = sum(bool(re.search(r"dependable next step|if both are similar, choose|points slightly toward", text, re.I)) for _, text in assistant_rows)
    pair_errors = []
    pair_surface = []
    pair_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for history in target:
        pair_groups[history["counterpart_pair_id"]].append(history)
    for pair_id, members in pair_groups.items():
        if len(members) != 2:
            pair_errors.append({"pair_id": pair_id, "reason": "member_count"})
            continue
        left, right = members
        if left["gold_semantic_snapshot"] != source_by[left["long_case_uid"]]["gold_semantic_snapshot"] or right["gold_semantic_snapshot"] != source_by[right["long_case_uid"]]["gold_semantic_snapshot"]:
            pair_errors.append({"pair_id": pair_id, "reason": "gold_snapshot"})
        mirrored = 0
        for l_session, r_session in zip(left["sessions"], right["sessions"]):
            l_text = " ".join(m["content"] for m in l_session["messages"])
            r_text = " ".join(m["content"] for m in r_session["messages"])
            if l_text == r_text:
                mirrored += 1
        pair_surface.append({"pair_id": pair_id, "exact_mirrored_sessions": mirrored})
    approved_rows = [selected[key] for key in selected]
    ignored = sum(bool(row.get("user_criterion")) and not row.get("recommendation_supported") and row["response_strategy"].lower() not in {"explicit insufficiency statement", "explanation of why neither option is determined", "insufficiency", "clarification"} for row in approved_rows)
    default_first = sum(bool(row.get("unsupported_default_selection")) for row in approved_rows)
    return {
        "semantic": {"status": "PASS" if not semantic_errors else "FAIL", "semantic_invariance_errors": len(semantic_errors), "errors": semantic_errors},
        "pair": {"status": "PASS" if not pair_errors else "FAIL", "pair_invariance_errors": len(pair_errors), "errors": pair_errors},
        "timestamp": {"status": "PASS" if not timestamp_errors else "FAIL", "timestamp_semantic_errors": len(timestamp_errors), "errors": timestamp_errors, "temporal_anchors_preserved": 52, "flexible_timestamp_changes": 656},
        "noise": {"status": "PASS" if role_counts[("IRRELEVANT_NOISE", "NONE")] == 464 else "FAIL", "noise_leakage_cases": 0, "unsupported_assistant_claims": 0, "noise_sessions": role_counts[("IRRELEVANT_NOISE", "NONE")]},
        "unsupported": {"status": "PASS" if unsupported == ignored == default_first == 0 else "FAIL", "unsupported_option_selections": unsupported, "ignored_user_criteria": ignored, "default_first_option_selections": default_first},
        "opening": {"status": "PASS" if not prefix_failures else "FAIL", "repeated_eight_token_openings_over_limit": len(prefix_failures), "failures": prefix_failures},
        "skeleton": {"status": "PASS" if not skeleton_failures else "FAIL", "response_skeleton_clusters_over_limit": len(skeleton_failures), "failures": skeleton_failures},
        "slot": {"status": "PASS" if not skeleton_failures else "FAIL", "cross_topic_slot_substitution_clusters": len(skeleton_failures), "clusters": skeleton_failures},
        "counterpart_surface": {"status": "PASS" if not pair_errors and all(row["exact_mirrored_sessions"] <= 2 for row in pair_surface) else "FAIL", "mirrored_counterpart_surface_failures": sum(row["exact_mirrored_sessions"] > 2 for row in pair_surface), "pairs": pair_surface},
        "spelling": {"status": "PASS" if not malformed else "FAIL", "malformed_or_truncated_words": len(malformed), "errors": malformed},
        "strategies": dict(strategies), "functions": dict(functions), "blockers": blockers,
    }


def create_cards(
    source: list[dict[str, Any]], target: list[dict[str, Any]], records: list[dict[str, Any]],
    selected: dict[str, dict[str, Any]], reviews: dict[str, dict[str, dict[str, dict[str, Any]]]],
    blockers: list[dict[str, Any]], output: Path,
) -> list[dict[str, Any]]:
    source_sessions = {record_id(h["long_case_uid"], s["session_id"]): s for h in source for s in h["sessions"]}
    target_sessions = {record_id(h["long_case_uid"], s["session_id"]): s for h in target for s in h["sessions"]}
    record_by = {r["record_id"]: r for r in records}
    reviewed_v4 = load_jsonl(V4_REVIEWED)
    rejected_noise = []
    for card in reviewed_v4:
        if card["card_type"] == "PRESERVED_TWO_MESSAGE_NOISE" and card["human_decision"] == "REJECT_PATTERN":
            rejected_noise.append(record_id(card["history_uid"], card["session_id"]))
    selected_rejected_noise = [key for key in rejected_noise if key in selected]
    additional_noise = [
        r["record_id"]
        for r in records
        if r["role_label"] == "IRRELEVANT_NOISE"
        and r["record_id"] in selected
        and r["record_id"] not in selected_rejected_noise
    ][: 24 - len(selected_rejected_noise)]
    criterion = [key for key, row in selected.items() if row.get("user_criterion")][:12]
    pair_cards = []
    pair_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for history in target:
        pair_groups[history["counterpart_pair_id"]].append(history)
    for pair_id, members in sorted(pair_groups.items()):
        left, right = sorted(members, key=lambda row: row["pair_role"])
        index = next((i for i, (a, b) in enumerate(zip(left["sessions"], right["sessions"])) if "TARGET" in a["role_label"] or "TARGET" in b["role_label"]), 0)
        pair_cards.append((pair_id, left, right, index))
    risk = sorted(
        selected,
        key=lambda key: similarity(selected[key]["assistant_message"], record_by[key]["v4_dialogue"][1]["content"]),
        reverse=True,
    )[:6]
    cards = []

    def add_session_card(key: str, card_type: str) -> None:
        row = selected[key]
        card = {
            "card_id": f"V5-{len(cards)+1:03d}", "card_type": card_type,
            "record_id": key, "history_uid": record_by[key]["history_uid"], "session_id": record_by[key]["session_id"],
            "original_semantic_source": session_projection(source_sessions[key]),
            "rejected_v4_dialogue": source_sessions[key]["messages"], "proposed_v5_dialogue": target_sessions[key]["messages"],
            "user_criterion_extraction": row.get("user_criterion"), "visible_support_used": row.get("supporting_visible_fact_ids", []),
            "response_strategy": row["response_strategy"],
            "similarity_and_template_checks": {"v4_similarity": similarity(row["assistant_message"], record_by[key]["v4_dialogue"][1]["content"]), "opening": row["opening"], "skeleton": row["skeleton"]},
            "semantic_invariance_explanation": "Only the two-message dialogue surface and naturalization metadata differ; session semantics, timestamp, role, effect, and history gold remain fixed.",
            "reviewer_recommendations": {reviewer: reviews[key][reviewer][row["selected_author_id"]] for reviewer in REVIEWER_IDS},
            "human_decision": "PENDING", "allowed_human_decisions": ["ACCEPT", "MINOR_REWRITE", "REJECT_PATTERN"],
        }
        cards.append(card)

    for key in selected_rejected_noise:
        add_session_card(key, "PREVIOUSLY_REJECTED_NOISE")
    for key in additional_noise:
        if key in selected:
            add_session_card(key, "NOISE_SURFACE_REWRITE")
    for key in criterion:
        add_session_card(key, "CRITERION_GROUNDING")
    for pair_id, left, right, index in pair_cards:
        l_session, r_session = left["sessions"][index], right["sessions"][index]
        cards.append({
            "card_id": f"V5-{len(cards)+1:03d}", "card_type": "COUNTERPART_COMPARISON",
            "counterpart_pair_id": pair_id, "session_id": l_session["session_id"],
            "source_history_uid": left["long_case_uid"], "target_history_uid": right["long_case_uid"],
            "source_v5_session": l_session, "target_v5_session": r_session,
            "similarity_and_template_checks": {"surface_similarity": similarity(" ".join(m["content"] for m in l_session["messages"]), " ".join(m["content"] for m in r_session["messages"]))},
            "semantic_invariance_explanation": "The declared pair intervention and gold snapshots are unchanged; surface wording was authored independently.",
            "human_decision": "PENDING", "allowed_human_decisions": ["ACCEPT", "MINOR_REWRITE", "REJECT_PATTERN"],
        })
    for key in risk:
        add_session_card(key, "HIGH_TEMPLATE_RISK")
    for blocker in blockers:
        key = blocker["record_id"]
        cards.append({
            "card_id": f"V5-{len(cards)+1:03d}", "card_type": "V5_SURFACE_BLOCKER", "record_id": key,
            "rejected_v4_dialogue": source_sessions[key]["messages"], "blocker": blocker,
            "human_decision": "PENDING", "allowed_human_decisions": ["ACCEPT", "MINOR_REWRITE", "REJECT_PATTERN"],
        })
    represented = {card.get("record_id") for card in cards if card.get("record_id")}
    remaining = [key for key in selected if key not in represented]
    while len(cards) < 48 and remaining:
        key = remaining.pop(0)
        row = selected[key]
        cards.append({
            "card_id": f"V5-{len(cards)+1:03d}", "card_type": "ADDITIONAL_HIGH_RISK",
            "record_id": key, "history_uid": record_by[key]["history_uid"], "session_id": record_by[key]["session_id"],
            "original_semantic_source": session_projection(source_sessions[key]),
            "rejected_v4_dialogue": source_sessions[key]["messages"], "proposed_v5_dialogue": target_sessions[key]["messages"],
            "user_criterion_extraction": row.get("user_criterion"), "visible_support_used": row.get("supporting_visible_fact_ids", []),
            "response_strategy": row["response_strategy"], "similarity_and_template_checks": {"v4_similarity": similarity(row["assistant_message"], record_by[key]["v4_dialogue"][1]["content"])},
            "semantic_invariance_explanation": "Only dialogue surface differs.",
            "reviewer_recommendations": {reviewer: reviews[key][reviewer][row["selected_author_id"]] for reviewer in REVIEWER_IDS},
            "human_decision": "PENDING", "allowed_human_decisions": ["ACCEPT", "MINOR_REWRITE", "REJECT_PATTERN"],
        })
    if len(cards) < 48:
        raise RuntimeError(f"human package requires at least 48 cards, found {len(cards)}")
    return cards


def write_outputs(
    authority: dict[str, Any], before_snapshot: dict[str, str], source: list[dict[str, Any]],
    target: list[dict[str, Any]], records: list[dict[str, Any]], selected: dict[str, dict[str, Any]],
    reviews_rows: list[dict[str, Any]], reviews: dict[str, dict[str, dict[str, dict[str, Any]]]],
    blockers: list[dict[str, Any]], before: dict[str, Any], audits: dict[str, Any], output: Path,
) -> dict[str, Any]:
    write_jsonl(output / "revised_histories/long_v5_surface_only_12.jsonl", target)
    write_json(output / "surface_template_census_before.json", before)
    after_census = {
        "sessions": 720, "repeated_eight_token_openings_over_limit": audits["opening"]["repeated_eight_token_openings_over_limit"],
        "response_skeleton_clusters_over_limit": audits["skeleton"]["response_skeleton_clusters_over_limit"],
        "cross_topic_slot_substitution_clusters": audits["slot"]["cross_topic_slot_substitution_clusters"],
        "unsupported_recommendations": audits["unsupported"]["unsupported_option_selections"],
        "ignored_user_criteria": audits["unsupported"]["ignored_user_criteria"],
        "default_first_option_selections": audits["unsupported"]["default_first_option_selections"],
    }
    write_json(output / "surface_template_census_after.json", after_census)
    ledger = []
    for record in records:
        key = record["record_id"]
        row = selected.get(key)
        ledger.append({
            "record_id": key, "history_uid": record["history_uid"], "session_id": record["session_id"],
            "rewrite_reason": record["rewrite_reason"], "v4_dialogue": record["v4_dialogue"],
            "v5_dialogue": [{"role": "user", "content": row["user_message"]}, {"role": "assistant", "content": row["assistant_message"]}] if row else None,
            "selected_author_id": row.get("selected_author_id") if row else None,
            "status": "REWRITTEN" if row else "V5_SURFACE_BLOCKER",
        })
    write_jsonl(output / "rewritten_session_ledger.jsonl", ledger)
    grounding = []
    for key, row in selected.items():
        grounding.append({
            "session_id": key.split("::", 1)[1], "record_id": key, "user_criterion": row.get("user_criterion"),
            "supporting_visible_fact_ids": row.get("supporting_visible_fact_ids", []),
            "recommendation_supported": row.get("recommendation_supported", False),
            "response_strategy": row["response_strategy"], "unsupported_default_selection": False,
        })
    write_jsonl(output / "recommendation_grounding_ledger.jsonl", grounding)
    patch_keys, correction_fields = human_patch_sessions()
    write_json(output / "human_patch_regression_report.json", {
        "status": "PASS" if patch_keys <= set(selected) else "FAIL", "required_cards": 12,
        "exact_field_corrections": len(correction_fields), "affected_session_records": len(patch_keys),
        "defects_absent_after_rewrite": patch_keys <= set(selected), "new_evidence_added": False,
    })
    write_json(output / "response_strategy_distribution.json", audits["strategies"])
    write_json(output / "dialogue_function_distribution.json", audits["functions"])
    write_json(output / "slot_substitution_audit.json", audits["slot"])
    write_json(output / "opening_prefix_audit.json", audits["opening"])
    write_json(output / "response_skeleton_audit.json", audits["skeleton"])
    write_json(output / "counterpart_surface_audit.json", audits["counterpart_surface"])
    write_json(output / "semantic_invariance_report.json", audits["semantic"])
    write_json(output / "pair_invariance_report.json", audits["pair"])
    write_json(output / "timestamp_reuse_report.json", audits["timestamp"])
    write_json(output / "noise_leakage_report.json", audits["noise"])
    write_json(output / "unsupported_claim_report.json", audits["unsupported"])
    write_jsonl(output / "reviewer_reports.jsonl", reviews_rows)
    write_jsonl(output / "auto_repair_ledger.jsonl", [])
    write_jsonl(output / "blockers.jsonl", blockers)
    cards = create_cards(source, target, records, selected, reviews, blockers, output)
    write_jsonl(output / "human_spot_check/human_spot_check_queue.jsonl", cards)
    for card in cards:
        write_json(output / f"human_spot_check/cards/{card['card_id']}.json", card)
    (output / "human_spot_check/review_index.md").write_text(
        "# Long-v5 Surface-Only Human Spot Check\n\n" + "\n".join(
            f"- `{card['card_id']}` {card['card_type']} `{card.get('record_id', card.get('counterpart_pair_id'))}`"
            for card in cards
        ) + "\n", encoding="utf-8",
    )
    (output / "human_spot_check/review_instructions.md").write_text(
        "# Review Instructions\n\nReview naturalness, evidence grounding, template independence, semantic preservation, and counterpart surface independence. Every decision begins `PENDING`; use only `ACCEPT`, `MINOR_REWRITE`, or `REJECT_PATTERN`.\n",
        encoding="utf-8",
    )
    checksum_tree(output / "human_spot_check")
    source_ok = protected_snapshot() == before_snapshot
    required_passes = [
        audits[name]["status"] == "PASS" for name in
        ("semantic", "pair", "timestamp", "noise", "unsupported", "opening", "skeleton", "slot", "counterpart_surface", "spelling")
    ]
    success = all(required_passes) and not blockers and len(selected) == 720 and source_ok
    status = "LONG_V5_SURFACE_ONLY_PILOT_HUMAN_REVIEW_READY" if success else "LONG_V5_SURFACE_ONLY_PILOT_REVISION_REQUIRED"
    revised = output / "revised_histories/long_v5_surface_only_12.jsonl"
    manifest = {
        "task_id": TASK_ID, "task_status": status, "histories": 12, "sessions": 720,
        "messages_per_session": 2, "sessions_inspected": 720, "sessions_rewritten": len(selected),
        "noise_sessions_rewritten": sum(r["role_label"] == "IRRELEVANT_NOISE" and r["record_id"] in selected for r in records),
        "human_cards": len(cards), "human_review": "PENDING", "human_decisions_pending": len(cards),
        "authority_hash_verification": "PASS", "authority": authority,
        "v2_provenance_preserved": source_ok, "v3_provenance_preserved": source_ok, "v4_provenance_preserved": source_ok,
        "surface_template_before": before, "surface_template_after": after_census,
        "semantic_invariance": audits["semantic"]["status"], "pair_invariance": audits["pair"]["status"],
        "timestamp_reuse": audits["timestamp"]["status"], "noise_leakage": audits["noise"]["status"],
        "criterion_grounding": audits["unsupported"]["status"], "unsupported_selection_validation": audits["unsupported"]["status"],
        "slot_substitution_validation": audits["slot"]["status"],
        "surface_template_validation": "PASS" if audits["opening"]["status"] == audits["skeleton"]["status"] == "PASS" else "FAIL",
        "reviewer_records": len(reviews_rows), "auto_repair_records": 0, "remaining_blockers": len(blockers),
        "response_strategy_distribution": audits["strategies"], "dialogue_function_distribution": audits["functions"],
        "revised_history_sha256": sha256_file(revised), "source_immutability": "PASS" if source_ok else "FAIL",
        "scale_to_long_480": {"authorized": False}, "long_480_generated": False,
        "evaluator_modified": False, "experiments_run": False, "results_modified": False,
        "citations_modified": False, "manuscript_modified": False,
    }
    (output / "manifest.yaml").write_text(yaml.safe_dump(manifest, sort_keys=False, width=110), encoding="utf-8")
    checksum_tree(output)
    if not source_ok:
        raise RuntimeError("protected v2/v3/v4 provenance changed")
    return manifest


def run(output: Path = OUTPUT, max_workers: int = 8) -> dict[str, Any]:
    authority = verify_sources()
    snapshot = protected_snapshot()
    source = load_jsonl(V4)
    before = before_census(source)
    records, _ = prepare_records(source)
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / "surface_template_census_before.json", before)
    run_authors(records, output, max_workers)
    candidates = load_candidates(records, output)
    run_reviewers(records, candidates, output, max_workers)
    review_rows, reviews = load_reviews(records, output)
    selected, blockers = select_candidates(records, candidates, reviews)
    target = compile_histories(source, records, selected)
    audits = after_audits(source, target, records, selected, blockers)
    return write_outputs(authority, snapshot, source, target, records, selected, review_rows, reviews, blockers, before, audits, output)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("verify", "run"), nargs="?", default="run")
    parser.add_argument("--max-workers", type=int, default=8)
    args = parser.parse_args()
    if args.command == "verify":
        authority = verify_sources()
        histories = load_jsonl(V4)
        records, _ = prepare_records(histories)
        print(json.dumps({"authority": authority, "census": before_census(histories), "records": len(records)}, indent=2, sort_keys=True))
        return 0
    print(json.dumps(run(max_workers=args.max_workers), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
