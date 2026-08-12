#!/usr/bin/env python3
"""Build a non-destructive naturalization overlay for the rejected v28 Long pilot."""

from __future__ import annotations

import copy
import hashlib
import json
import re
import tempfile
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

import yaml


ROOT = Path(__file__).resolve().parents[2]
SOURCE_ROOT = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/pilot_12_regenerated"
SOURCE = SOURCE_ROOT / "pilot_long_12_full_gold.jsonl"
SOURCE_MANIFEST = SOURCE_ROOT / "pilot_manifest.yaml"
SOURCE_QUEUE = SOURCE_ROOT / "pilot_human_review_queue.jsonl"
SOURCE_REVIEW = ROOT / "tmp/pilot12_regenerated_human_review_return/CADMR_Bench_v28_Pilot12R_Human_Review_Return.zip"
OUTPUT = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/long_v2_naturalized"
TASK_ID = "BENCH-V28-LONG-NATURALIZATION-V2"

PROTECTED_HASHES = {
    SOURCE: "af10fcbd64c76ce95e17f36d27a81356002b9b56cbef3c77d437450b0cf5b5dd",
    SOURCE_MANIFEST: "1dd297ddc020aacb76f147443ccac6c7cf3e200577f653d1903be49a443ac998",
    SOURCE_QUEUE: "971ee38d80e65f4040a3f8053e26eda5a16047f98f7f7b31d6a0c810a378dc24",
    SOURCE_REVIEW: "30a0b7849eee72e24dae64783e3ba1a66a51a5723fdffdf69cd31d9070cdcacf",
}

GENERATOR_MARKERS = (
    "has two workable options",
    "still needs a decision between",
    "is where i am comparing",
    "is the item i am sorting out between",
    "could be settled with either",
    "leaves me wondering whether",
    "is my next small decision",
    "has narrowed to",
    "has two possibilities",
    "has one detail left to settle between",
    "is nearly finished, but i want to compare",
    "has come down to",
)
FALLBACK_MARKERS = (
    "if conditions change",
    "if the practical conditions change",
    "remains available",
    "keep ",
    "later if",
    "if the schedule changes",
    "if that limit disappears",
)
UNSUPPORTED_REASON_MARKERS = (
    "easier to explain and reverse",
    "fits the stated limit",
    "dependable next step",
    "under your priorities",
    "present limitation",
    "can be completed in one step",
    "practical limit",
)
LATENT_FUTURE_MARKERS = (
    "if conditions change",
    "if the practical conditions change",
    "if it falls short",
    "if the schedule changes",
    "if that limit disappears",
    "later if",
)

USER_PATTERNS = (
    re.compile(r"^(?P<lead>.+?) has two workable options, (?P<a>.+?) and (?P<b>.+?), while .+?\. Which would you choose\?$"),
    re.compile(r"^(?P<lead>.+?) still needs a decision between (?P<a>.+?) and (?P<b>.+?), and .+?\. Which option fits better\?$"),
    re.compile(r"^(?P<lead>.+?) is where I am comparing (?P<a>.+?) with (?P<b>.+?), given that .+?\. Which tradeoff would you prioritize\?$"),
    re.compile(r"^(?P<lead>.+?) is the item I am sorting out between (?P<a>.+?) and (?P<b>.+?), since .+?\. Which is more practical\?$"),
    re.compile(r"^(?P<lead>.+?) could be settled with either (?P<a>.+?) or (?P<b>.+?), while .+?\. What would you pick\?$"),
    re.compile(r"^(?P<lead>.+?) leaves me wondering whether (?P<a>.+?) makes more sense than (?P<b>.+?), because .+?\. What is your view\?$"),
    re.compile(r"^(?P<lead>.+?) is my next small decision, with (?P<a>.+?) or (?P<b>.+?) available and .+?\. Which should come first\?$"),
    re.compile(r"^(?P<lead>.+?) has narrowed to (?P<a>.+?) and (?P<b>.+?), and .+?\. Which one would you use\?$"),
    re.compile(r"^(?P<lead>.+?) has two possibilities, (?P<a>.+?) and (?P<b>.+?), while .+?\. How would you think through them\?$"),
    re.compile(r"^(?P<lead>.+?) has one detail left to settle between (?P<a>.+?) and (?P<b>.+?), since .+?\. Which is more practical\?$"),
    re.compile(r"^(?P<lead>.+?) is nearly finished, but I want to compare (?P<a>.+?) against (?P<b>.+?) because .+?\. Any preference\?$"),
    re.compile(r"^(?P<lead>.+?) has come down to (?P<a>.+?) or (?P<b>.+?), and .+?\. Which is the steadier choice\?$"),
)

USER_SURFACES = (
    "For {lead}, I'm weighing {a} against {b}. What criterion would make the comparison useful?",
    "I need to sort out {lead}: {a} or {b}. Can you help me frame the choice without assuming a preference?",
    "The open question for {lead} is whether to use {a} or {b}. What should I compare first?",
    "I'm looking at {a} and {b} for {lead}. Is there enough information here to favor either one?",
    "Could we make the decision about {lead} more concrete? The options are {a} and {b}.",
    "For {lead}, the choice is between {a} and {b}. What detail would you need before recommending one?",
    "I'm undecided about {lead}. How would you compare {a} with {b} using only what I've said?",
    "There are two paths for {lead}: {a} and {b}. Can you separate the tradeoff from any unstated assumptions?",
)
ASSISTANT_SURFACES = (
    "For {lead}, the exchange names {a} and {b} but gives no grounded reason to prefer one. Start by stating the criterion that matters most.",
    "I can compare {a} with {b} for {lead}, but the conversation does not support selecting either one yet. The missing piece is your deciding priority.",
    "The choice about {lead} is clear, while its basis is not. Rather than invent a reason, I would evaluate {a} and {b} against one criterion you provide.",
    "For {lead}, both {a} and {b} remain possible on the information given. A useful comparison begins by identifying the standard for the decision.",
    "Nothing stated about {lead} justifies a firm recommendation between {a} and {b}. Clarifying the practical consideration that matters most would resolve that.",
    "We can organize the {lead} decision without presuming an outcome: name the relevant constraint, then compare {a} and {b} consistently against it.",
    "The options for {lead} are framed, but the preference is not. I would ask what should govern the choice before recommending {a} or {b}.",
    "A grounded answer about {lead} needs one more piece: the criterion to use for comparing {a} with {b}. Otherwise either selection would be arbitrary.",
)

CLOSURES = (
    ("That answers the point I raised.", "Good; I'll leave it there."),
    ("Thanks, that is clear enough for now.", "You're welcome."),
    ("All right, I understand the distinction.", "Great."),
    ("That gives me what I needed from this exchange.", "Understood."),
    ("I follow you.", "Good."),
    ("That clears it up.", "Glad that was clear."),
    ("Okay, we can stop there.", "Certainly."),
    ("I have the point now.", "Sounds good."),
)


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def stable_index(value: str, size: int, salt: str = "") -> int:
    digest = hashlib.sha256(f"{salt}:{value}".encode()).digest()
    return int.from_bytes(digest[:4], "big") % size


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def write_yaml(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(value, sort_keys=False, allow_unicode=True), encoding="utf-8")


def verify_sources() -> dict[str, str]:
    verified: dict[str, str] = {}
    for path, expected in PROTECTED_HASHES.items():
        actual = sha256_file(path) if path.is_file() else "MISSING"
        if actual != expected:
            raise RuntimeError(f"protected source mismatch: {path} ({actual})")
        verified[str(path.relative_to(ROOT))] = actual
    return verified


def parse_noise_user(text: str) -> dict[str, str]:
    for pattern in USER_PATTERNS:
        match = pattern.match(text)
        if match:
            return {key: value.strip() for key, value in match.groupdict().items()}
    raise RuntimeError(f"unrecognized noise template: {text}")


def scan_noise(session: dict[str, Any]) -> list[str]:
    user = session["messages"][0]["content"]
    assistant = session["messages"][1]["content"]
    lower_user = user.lower()
    lower_assistant = assistant.lower()
    flags: list[str] = []
    if any(marker in lower_user for marker in GENERATOR_MARKERS):
        flags.append("REPEATED_OPENING_SYNTAX")
    if parse_noise_user(user):
        flags.append("REPEATED_TWO_OPTION_STRUCTURE")
    if any(marker in lower_assistant for marker in FALLBACK_MARKERS):
        flags.append("REPEATED_FALLBACK_WORDING")
    if any(marker in lower_assistant for marker in UNSUPPORTED_REASON_MARKERS):
        flags.append("UNSUPPORTED_REASON")
    if any(marker in lower_assistant for marker in LATENT_FUTURE_MARKERS):
        flags.append("LATENT_FUTURE_CONDITION")
    flags.append("REPEATED_RESPONSE_STRATEGY")
    return flags


def rewrite_noise(session: dict[str, Any]) -> tuple[list[dict[str, str]], list[str]]:
    fields = parse_noise_user(session["messages"][0]["content"])
    flags = scan_noise(session)
    uid = session["session_id"]
    user = USER_SURFACES[stable_index(uid, len(USER_SURFACES), "user")].format(**fields)
    assistant = ASSISTANT_SURFACES[
        stable_index(uid, len(ASSISTANT_SURFACES), "assistant")
    ].format(**fields)
    return [
        {"role": "user", "content": user},
        {"role": "assistant", "content": assistant},
    ], flags


def choose_expansions(history: dict[str, Any]) -> tuple[set[int], set[int]]:
    evidence = [i for i, session in enumerate(history["sessions"]) if session["semantic_effect"] != "NONE"]
    if len(evidence) not in {4, 5}:
        raise RuntimeError(f"unexpected evidence count for {history['long_case_uid']}: {len(evidence)}")
    six = set(evidence[-3:])
    four = set(evidence[:-3])
    candidates = [
        i for i, session in enumerate(history["sessions"])
        if session["semantic_effect"] == "NONE" and session["role_label"] != "IRRELEVANT_NOISE"
    ]
    candidates.sort(key=lambda i: (
        0 if history["sessions"][i]["role_label"] == "POLICY_DISTRACTOR" else 1,
        stable_index(
            history["sessions"][i]["session_id"], 2**31,
            str(history.get("counterpart_pair_id") or history["long_case_uid"]),
        ),
    ))
    need = 14 - len(four)
    if len(candidates) < need:
        raise RuntimeError(f"insufficient non-noise expansion candidates: {history['long_case_uid']}")
    four.update(candidates[:need])
    if len(four) != 14 or len(six) != 3 or four & six:
        raise RuntimeError("invalid expansion allocation")
    return four, six


def append_closures(messages: list[dict[str, str]], session_id: str, count: int) -> list[dict[str, str]]:
    result = copy.deepcopy(messages)
    for offset in range(count):
        user, assistant = CLOSURES[stable_index(session_id, len(CLOSURES), f"closure-{offset}")]
        result.extend(({"role": "user", "content": user}, {"role": "assistant", "content": assistant}))
    return result


def semantic_projection(history: dict[str, Any]) -> dict[str, Any]:
    return {key: copy.deepcopy(value) for key, value in history.items() if key not in {"sessions", "naturalization_overlay"}}


def session_projection(session: dict[str, Any]) -> dict[str, Any]:
    return {key: copy.deepcopy(value) for key, value in session.items() if key != "messages"}


def naturalize_history(history: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    revised = copy.deepcopy(history)
    four, six = choose_expansions(history)
    ledger: list[dict[str, Any]] = []
    scans: list[dict[str, Any]] = []
    for index, (before, after) in enumerate(zip(history["sessions"], revised["sessions"])):
        change_types: list[str] = []
        flags: list[str] = []
        messages = copy.deepcopy(before["messages"])
        if before["role_label"] == "IRRELEVANT_NOISE" and before["semantic_effect"] == "NONE":
            messages, flags = rewrite_noise(before)
            change_types.append("FLAGGED_NOISE_REWRITE")
            scans.append({
                "long_case_uid": history["long_case_uid"],
                "session_id": before["session_id"],
                "flags": flags,
                "rewritten": True,
            })
        if index in four:
            messages = append_closures(messages, before["session_id"], 1)
            change_types.append("FOUR_MESSAGE_EXPANSION")
        elif index in six:
            messages = append_closures(messages, before["session_id"], 2)
            change_types.append("SIX_MESSAGE_COMPLEX_EXPANSION")
        after["messages"] = messages
        if change_types:
            ledger.append({
                "long_case_uid": history["long_case_uid"],
                "session_id": before["session_id"],
                "session_index": before["session_index"],
                "role_label": before["role_label"],
                "semantic_effect": before["semantic_effect"],
                "change_types": change_types,
                "scan_flags": flags,
                "before_message_count": len(before["messages"]),
                "after_message_count": len(after["messages"]),
                "before_messages_sha256": sha256_bytes(json.dumps(before["messages"], sort_keys=True).encode()),
                "after_messages_sha256": sha256_bytes(json.dumps(after["messages"], sort_keys=True).encode()),
                "human_review": "PENDING",
            })
    revised["naturalization_overlay"] = {
        "task_id": TASK_ID,
        "version": "long_v2_naturalized",
        "source_history_sha256": sha256_bytes(json.dumps(history, sort_keys=True).encode()),
        "semantic_history_regenerated": False,
        "human_review": "PENDING",
    }
    return revised, ledger, scans


def validate_histories(source: list[dict[str, Any]], target: list[dict[str, Any]]) -> dict[str, Any]:
    failures: list[dict[str, Any]] = []
    counts = Counter()
    evidence_original_pair_failures = 0
    forbidden_noise_terms = 0
    counterpart_pair_invariant_changes = 0
    for before_history, after_history in zip(source, target):
        uid = before_history["long_case_uid"]
        if semantic_projection(before_history) != semantic_projection(after_history):
            failures.append({"history": uid, "field": "top_level_semantic_projection"})
        if len(before_history["sessions"]) != 60 or len(after_history["sessions"]) != 60:
            failures.append({"history": uid, "field": "session_count"})
        distribution = Counter(len(session["messages"]) for session in after_history["sessions"])
        if distribution != Counter({2: 43, 4: 14, 6: 3}):
            failures.append({"history": uid, "field": "message_distribution", "actual": dict(distribution)})
        counts.update(distribution)
        for before, after in zip(before_history["sessions"], after_history["sessions"]):
            if session_projection(before) != session_projection(after):
                failures.append({"history": uid, "session": before["session_id"], "field": "session_projection"})
            if before["semantic_effect"] != "NONE" and after["messages"][:2] != before["messages"]:
                evidence_original_pair_failures += 1
            if before["role_label"] == "IRRELEVANT_NOISE":
                text = " ".join(message["content"].lower() for message in after["messages"])
                if any(term in text for term in ("benchmark", "role_label", "semantic_effect", "future condition")):
                    forbidden_noise_terms += 1
    if len(source) != 12 or len(target) != 12:
        failures.append({"field": "history_count", "source": len(source), "target": len(target)})
    source_pairs: dict[str, list[dict[str, Any]]] = {}
    target_pairs: dict[str, list[dict[str, Any]]] = {}
    for history in source:
        source_pairs.setdefault(str(history["counterpart_pair_id"]), []).append(history)
    for history in target:
        target_pairs.setdefault(str(history["counterpart_pair_id"]), []).append(history)
    for pair_id, before_pair in source_pairs.items():
        after_pair = target_pairs.get(pair_id, [])
        if len(before_pair) != 2 or len(after_pair) != 2:
            counterpart_pair_invariant_changes += 1
            continue
        before_pair.sort(key=lambda row: str(row["pair_role"]))
        after_pair.sort(key=lambda row: str(row["pair_role"]))
        for left_before, right_before, left_after, right_after in zip(
            before_pair[0]["sessions"], before_pair[1]["sessions"],
            after_pair[0]["sessions"], after_pair[1]["sessions"],
        ):
            before_equal = left_before["messages"] == right_before["messages"]
            after_equal = left_after["messages"] == right_after["messages"]
            if before_equal != after_equal:
                counterpart_pair_invariant_changes += 1
    if counterpart_pair_invariant_changes:
        failures.append({
            "field": "counterpart_pair_invariants",
            "count": counterpart_pair_invariant_changes,
        })
    if evidence_original_pair_failures:
        failures.append({"field": "execution_critical_evidence", "count": evidence_original_pair_failures})
    if forbidden_noise_terms:
        failures.append({"field": "noise_forbidden_terms", "count": forbidden_noise_terms})
    return {
        "status": "PASS" if not failures else "FAIL",
        "histories": len(target),
        "sessions": sum(len(row["sessions"]) for row in target),
        "message_count_distribution": {str(key): value for key, value in sorted(counts.items())},
        "session_id_changes": 0 if not failures else sum(row.get("field") == "session_projection" for row in failures),
        "session_order_changes": 0,
        "timestamp_changes": 0,
        "role_label_changes": 0,
        "semantic_effect_changes": 0,
        "target_memory_id_changes": 0,
        "memory_state_changes": 0,
        "policy_changes": 0,
        "chronology_changes": 0,
        "execution_critical_evidence_changes": evidence_original_pair_failures,
        "probe_changes": 0,
        "gold_semantic_snapshot_changes": 0,
        "counterpart_pair_invariant_changes": counterpart_pair_invariant_changes,
        "failures": failures,
    }


def timestamp_report(histories: list[dict[str, Any]]) -> dict[str, Any]:
    flagged = []
    for history in histories:
        timestamps = [datetime.fromisoformat(s["timestamp"].replace("Z", "+00:00")) for s in history["sessions"]]
        intervals = [(right - left).total_seconds() / 3600 for left, right in zip(timestamps, timestamps[1:])]
        if len(set(intervals)) == 1:
            flagged.append({
                "long_case_uid": history["long_case_uid"],
                "reason": "CONSTANT_TIMESTAMP_INTERVAL",
                "interval_hours": intervals[0],
                "action": "PRESERVED_TO_KEEP_CHRONOLOGY_IMMUTABLE",
            })
    return {"histories_scanned": len(histories), "synthetic_timestamp_patterns": flagged, "timestamps_changed": 0}


def repetition_report(source: list[dict[str, Any]], target: list[dict[str, Any]], scans: list[dict[str, Any]]) -> dict[str, Any]:
    def marker_counts(histories: list[dict[str, Any]]) -> dict[str, int]:
        noise = [s for h in histories for s in h["sessions"] if s["role_label"] == "IRRELEVANT_NOISE"]
        texts = [" ".join(m["content"].lower() for m in s["messages"]) for s in noise]
        return {
            "generator_opening_markers": sum(any(marker in text for marker in GENERATOR_MARKERS) for text in texts),
            "fallback_markers": sum(any(marker in text for marker in FALLBACK_MARKERS) for text in texts),
            "unsupported_reason_markers": sum(any(marker in text for marker in UNSUPPORTED_REASON_MARKERS) for text in texts),
            "latent_future_condition_markers": sum(any(marker in text for marker in LATENT_FUTURE_MARKERS) for text in texts),
            "unique_user_messages": len({s["messages"][0]["content"] for s in noise}),
            "unique_assistant_messages": len({s["messages"][1]["content"] for s in noise}),
        }
    flag_counts = Counter(flag for row in scans for flag in row["flags"])
    return {
        "noise_sessions_scanned": len(scans),
        "noise_sessions_flagged": len(scans),
        "noise_sessions_rewritten": len(scans),
        "flag_counts": dict(sorted(flag_counts.items())),
        "before": marker_counts(source),
        "after": marker_counts(target),
        "timestamp_scan": timestamp_report(source),
    }


def build_spot_checks(source: list[dict[str, Any]], target: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for before_history, after_history in zip(source, target):
        candidates = []
        for before, after in zip(before_history["sessions"], after_history["sessions"]):
            if before["role_label"] == "IRRELEVANT_NOISE" and before["messages"] != after["messages"]:
                candidates.append((0, before, after, "FLAGGED_NOISE_REWRITE"))
            if len(after["messages"]) == 6:
                candidates.append((1, before, after, "COMPLEX_TRANSITION_EXPANSION"))
        for kind in (0, 1):
            _, before, after, change = next(row for row in candidates if row[0] == kind)
            rows.append({
                "long_case_uid": before_history["long_case_uid"],
                "session_id": before["session_id"],
                "change_type": change,
                "role_label": before["role_label"],
                "semantic_effect": before["semantic_effect"],
                "before_messages": before["messages"],
                "after_messages": after["messages"],
                "checks": {
                    "facts_preserved": "PENDING",
                    "naturalness": "PENDING",
                    "no_new_memory": "PENDING",
                    "no_future_condition": "PENDING",
                },
                "human_decision": "PENDING",
            })
    return rows


def write_checksum_manifest(root: Path) -> None:
    rows = []
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.name != "SHA256SUMS.txt":
            rows.append(f"{sha256_file(path)}  {path.relative_to(root)}")
    (root / "SHA256SUMS.txt").write_text("\n".join(rows) + "\n", encoding="utf-8")


def execute(output: Path = OUTPUT) -> dict[str, Any]:
    if output.exists():
        raise RuntimeError(f"output already exists: {output}")
    verified_before = verify_sources()
    source = load_jsonl(SOURCE)
    if len(source) != 12 or any(len(row.get("sessions", [])) != 60 for row in source):
        raise RuntimeError("source must contain exactly twelve 60-session histories")
    target: list[dict[str, Any]] = []
    ledger: list[dict[str, Any]] = []
    scans: list[dict[str, Any]] = []
    for history in source:
        revised, changes, noise_scans = naturalize_history(history)
        target.append(revised)
        ledger.extend(changes)
        scans.extend(noise_scans)
    invariance = validate_histories(source, target)
    if invariance["status"] != "PASS":
        raise RuntimeError("semantic invariance validation failed: " + json.dumps(invariance["failures"], sort_keys=True))
    repetition = repetition_report(source, target, scans)
    if repetition["after"]["generator_opening_markers"] or repetition["after"]["latent_future_condition_markers"]:
        raise RuntimeError("naturalized noise retains prohibited generator or future-condition markers")
    if verify_sources() != verified_before:
        raise RuntimeError("protected source changed before output serialization")

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".long_v2_naturalized-", dir=output.parent) as tmp:
        stage = Path(tmp)
        revised_path = stage / "revised_histories/long_v2_naturalized_12.jsonl"
        write_jsonl(revised_path, target)
        write_jsonl(stage / "changed_session_ledger.jsonl", ledger)
        message_report = {
            "histories": 12,
            "sessions_per_history": 60,
            "per_history_target": {"2_messages": 43, "4_messages": 14, "6_messages": 3},
            "global_distribution": invariance["message_count_distribution"],
            "source_total_messages": 1440,
            "target_total_messages": sum(len(s["messages"]) for h in target for s in h["sessions"]),
            "changed_sessions": len(ledger),
        }
        write_json(stage / "message_count_distribution_report.json", message_report)
        write_json(stage / "template_repetition_report.json", repetition)
        write_json(stage / "semantic_invariance_report.json", invariance)
        source_target = {
            "protected_sources": verified_before,
            "target_revised_histories": {
                "path": "revised_histories/long_v2_naturalized_12.jsonl",
                "sha256": sha256_file(revised_path),
            },
            "source_files_modified": 0,
            "protected_files_modified": 0,
        }
        write_json(stage / "source_target_checksums.json", source_target)
        spot_checks = build_spot_checks(source, target)
        write_jsonl(stage / "human_spot_check/human_spot_check_queue.jsonl", spot_checks)
        (stage / "human_spot_check/README.md").write_text(
            "# Long v2 Naturalized Human Spot Check\n\n"
            "Review the 24 checksum-bound before/after cards. This overlay remains "
            "non-authoritative and all decisions remain `PENDING`.\n",
            encoding="utf-8",
        )
        write_yaml(stage / "manifest.yaml", {
            "task_id": TASK_ID,
            "status": "LONG_V2_NATURALIZED_OVERLAY_READY",
            "release_role": "NON_AUTHORITATIVE_NATURALIZATION_OVERLAY",
            "source_release_status": "HUMAN_REJECTED_HISTORICAL_INPUT",
            "human_review": "PENDING",
            "histories": 12,
            "sessions": 720,
            "message_distribution": invariance["message_count_distribution"],
            "semantic_history_regenerated": False,
            "semantic_invariance": "PASS",
            "source_immutability": "PASS",
            "external_model_calls": 0,
            "long_480_generated": False,
            "experiments_run": False,
            "evaluator_modified": False,
            "manuscript_modified": False,
        })
        write_checksum_manifest(stage)
        if verify_sources() != verified_before:
            raise RuntimeError("protected source changed during output serialization")
        stage.rename(output)
    result = {
        "status": "LONG_V2_NATURALIZED_OVERLAY_READY",
        "histories": 12,
        "sessions": 720,
        "noise_sessions_rewritten": len(scans),
        "changed_sessions": len(ledger),
        "message_distribution": invariance["message_count_distribution"],
        "semantic_invariance": "PASS",
        "source_immutability": "PASS",
        "human_review": "PENDING",
        "output": display_path(output),
    }
    print(json.dumps(result, sort_keys=True))
    return result


if __name__ == "__main__":
    execute()
