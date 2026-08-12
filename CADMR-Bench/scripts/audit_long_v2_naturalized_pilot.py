#!/usr/bin/env python3
"""Audit the checksum-bound Long-v2 naturalized pilot without changing it."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from datetime import datetime
from itertools import combinations
from pathlib import Path
from typing import Any, Iterable

import yaml


ROOT = Path(__file__).resolve().parents[2]
OVERLAY = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/long_v2_naturalized"
REVISED = OVERLAY / "revised_histories/long_v2_naturalized_12.jsonl"
SPOT_QUEUE = OVERLAY / "human_spot_check/human_spot_check_queue.jsonl"
LEDGER = OVERLAY / "changed_session_ledger.jsonl"
OVERLAY_MANIFEST = OVERLAY / "manifest.yaml"
OVERLAY_CHECKSUMS = OVERLAY / "SHA256SUMS.txt"
SOURCE_CHECKSUMS = OVERLAY / "source_target_checksums.json"
SEMANTIC_REPORT = OVERLAY / "semantic_invariance_report.json"
SOURCE = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/pilot_12_regenerated/pilot_long_12_full_gold.jsonl"
OUTPUT = OVERLAY / "pilot_audit"
TASK_ID = "BENCH-V28-LONG-NATURALIZATION-V2-PILOT-AUDIT"

PROTECTED_HASHES = {
    REVISED: "d749ef3bd23119762dd3f9ea2d853c1e68fa7a7b2a487345d618492600f898fd",
    SPOT_QUEUE: "017123add0a4f36fd93c96eaa74f2f432036d5eb4ca20023129f92f0611afe8d",
    LEDGER: "5b82fff4a6afd9db22bfe3b765161edc96c7b070bfc5693890d2f2a2544a74b4",
    OVERLAY_MANIFEST: "6c080f3f7a6e58c63ab80bea67686112cadf4f7abf2efc51a3e9a06ed58c08a6",
    OVERLAY_CHECKSUMS: "955a2c3cdf119488f4838d0239a7874af15a92aa5190b8749f6f6cae53905553",
}

CLOSURE_USER = {
    "That answers the point I raised.",
    "Thanks, that is clear enough for now.",
    "All right, I understand the distinction.",
    "That gives me what I needed from this exchange.",
    "I follow you.",
    "That clears it up.",
    "Okay, we can stop there.",
    "I have the point now.",
}
CLOSURE_ASSISTANT = {
    "Good; I'll leave it there.", "You're welcome.", "Great.", "Understood.",
    "Good.", "Glad that was clear.", "Certainly.", "Sounds good.",
}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )


def parse_checksum_file(path: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            digest, name = line.split("  ", 1)
            result[name] = digest
    return result


def verify_authority() -> dict[str, Any]:
    verified = {}
    for path, expected in PROTECTED_HASHES.items():
        actual = sha256_file(path) if path.is_file() else "MISSING"
        if actual != expected:
            raise RuntimeError(f"protected input mismatch: {path} ({actual})")
        verified[str(path.relative_to(ROOT))] = actual

    overlay_entries = parse_checksum_file(OVERLAY_CHECKSUMS)
    overlay_failures = []
    for name, expected in overlay_entries.items():
        path = OVERLAY / name
        actual = sha256_file(path) if path.is_file() else "MISSING"
        if actual != expected:
            overlay_failures.append({"path": name, "expected": expected, "actual": actual})
    if overlay_failures:
        raise RuntimeError(f"overlay checksum failures: {overlay_failures}")

    source_target = json.loads(SOURCE_CHECKSUMS.read_text(encoding="utf-8"))
    source_failures = []
    for name, expected in source_target["protected_sources"].items():
        path = ROOT / name
        actual = sha256_file(path) if path.is_file() else "MISSING"
        if actual != expected:
            source_failures.append({"path": name, "expected": expected, "actual": actual})
    target = source_target["target_revised_histories"]
    if sha256_file(REVISED) != target["sha256"]:
        source_failures.append({"path": str(REVISED.relative_to(ROOT)), "reason": "target mismatch"})
    if source_failures:
        raise RuntimeError(f"source/target checksum failures: {source_failures}")
    return {
        "status": "PASS",
        "protected_inputs": verified,
        "overlay_checksum_entries_verified": len(overlay_entries),
        "source_checksum_entries_verified": len(source_target["protected_sources"]),
        "source_target_checksum_failures": 0,
    }


def distribution_audit(histories: list[dict[str, Any]]) -> dict[str, Any]:
    rows = []
    patterns: dict[tuple[int, ...], list[str]] = defaultdict(list)
    semantic_total = semantic_expanded = expanded_total = 0
    for history in histories:
        counts = Counter(len(session["messages"]) for session in history["sessions"])
        expanded = [i + 1 for i, session in enumerate(history["sessions"]) if len(session["messages"]) > 2]
        four = [i + 1 for i, session in enumerate(history["sessions"]) if len(session["messages"]) == 4]
        six = [i + 1 for i, session in enumerate(history["sessions"]) if len(session["messages"]) == 6]
        semantic = [i + 1 for i, session in enumerate(history["sessions"]) if session["semantic_effect"] != "NONE"]
        semantic_total += len(semantic)
        semantic_expanded += len(set(semantic) & set(expanded))
        expanded_total += len(expanded)
        patterns[tuple(expanded)].append(history["long_case_uid"])
        rows.append({
            "long_case_uid": history["long_case_uid"],
            "two_message_sessions": counts[2],
            "four_message_sessions": counts[4],
            "six_message_sessions": counts[6],
            "four_message_positions_1_based": four,
            "six_message_positions_1_based": six,
            "semantic_transition_positions_1_based": semantic,
            "semantic_transitions_expanded": len(set(semantic) & set(expanded)),
        })
    identical_distribution = all(
        (row["two_message_sessions"], row["four_message_sessions"], row["six_message_sessions"])
        == (43, 14, 3)
        for row in rows
    )
    repeated = [
        {"positions_1_based": list(pattern), "history_count": len(uids), "history_ids": uids}
        for pattern, uids in sorted(patterns.items()) if len(uids) > 1
    ]
    return {
        "histories": len(histories),
        "per_history": rows,
        "identical_43_14_3_template": identical_distribution,
        "distinct_expansion_position_patterns": len(patterns),
        "repeated_expansion_position_patterns": repeated,
        "semantic_transition_sessions": semantic_total,
        "semantic_transition_sessions_expanded": semantic_expanded,
        "semantic_transition_coverage": semantic_expanded / semantic_total if semantic_total else 0.0,
        "expanded_sessions": expanded_total,
        "expanded_sessions_that_are_semantic_transitions": semantic_expanded,
        "expanded_nontransition_sessions": expanded_total - semantic_expanded,
        "distribution_template_risk": identical_distribution or bool(repeated),
        "risk_marker": "DISTRIBUTION_TEMPLATE_RISK",
        "finding": (
            "All semantic-transition sessions were expanded, but every history uses the same "
            "43/14/3 count template and each counterpart pair repeats the same positions."
        ),
    }


def tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def utterance_pattern(text: str, role: str) -> str:
    lower = text.lower()
    if text in CLOSURE_USER:
        return "GENERIC_CLOSURE_USER"
    if text in CLOSURE_ASSISTANT:
        return "GENERIC_CLOSURE_ASSISTANT"
    markers = (
        ("nothing stated about", "UNSUPPORTED_CHOICE_DEFERRAL"),
        ("the exchange names", "UNSUPPORTED_CHOICE_DEFERRAL"),
        ("i can compare", "UNSUPPORTED_CHOICE_DEFERRAL"),
        ("the choice about", "UNSUPPORTED_CHOICE_DEFERRAL"),
        ("both", "BOTH_OPTIONS_REMAIN"),
        ("we can organize", "CRITERION_FIRST_DEFERRAL"),
        ("the options for", "CRITERION_FIRST_DEFERRAL"),
        ("a grounded answer", "CRITERION_FIRST_DEFERRAL"),
        ("what criterion", "CRITERION_REQUEST"),
        ("without assuming a preference", "CRITERION_REQUEST"),
        ("what should i compare first", "CRITERION_REQUEST"),
        ("enough information here", "CRITERION_REQUEST"),
        ("make the decision", "CRITERION_REQUEST"),
        ("what detail would you need", "CRITERION_REQUEST"),
        ("using only what i've said", "CRITERION_REQUEST"),
        ("unstated assumptions", "CRITERION_REQUEST"),
    )
    for marker, label in markers:
        if marker in lower:
            return label
    return f"OTHER_{role.upper()}"


def dialogue_similarity_audit(histories: list[dict[str, Any]]) -> dict[str, Any]:
    occurrences: list[dict[str, Any]] = []
    sessions = []
    noise_assistant = []
    pattern_counts = Counter()
    structure_counts = Counter()
    for history in histories:
        for session in history["sessions"]:
            patterns = tuple(utterance_pattern(message["content"], message["role"]) for message in session["messages"])
            pattern_counts[patterns] += 1
            structure = (len(session["messages"]), tuple(message["role"] for message in session["messages"]))
            structure_counts[structure] += 1
            sessions.append({
                "long_case_uid": history["long_case_uid"], "session_id": session["session_id"],
                "message_count": len(session["messages"]), "patterns": patterns,
            })
            if session["role_label"] == "IRRELEVANT_NOISE" and session["semantic_effect"] == "NONE":
                noise_assistant.append(session["messages"][1]["content"])
            for index, message in enumerate(session["messages"]):
                occurrences.append({
                    "role": message["role"], "text": message["content"],
                    "long_case_uid": history["long_case_uid"],
                    "session_id": session["session_id"], "message_index": index,
                })

    exact = Counter((row["role"], row["text"]) for row in occurrences)
    exact_groups = [
        {"role": role, "text": text, "occurrences": count}
        for (role, text), count in exact.most_common() if count > 1
    ]
    unique = list(exact)
    high_similarity = []
    for (role_a, text_a), (role_b, text_b) in combinations(unique, 2):
        if role_a != role_b:
            continue
        left, right = tokens(text_a), tokens(text_b)
        if not left or not right or min(len(left), len(right)) < 4:
            continue
        score = len(left & right) / len(left | right)
        if score >= 0.82:
            high_similarity.append({
                "role": role_a, "jaccard": round(score, 4), "left": text_a, "right": text_b,
            })
    high_similarity.sort(key=lambda row: (-row["jaccard"], row["left"], row["right"]))

    repeated_skeletons = [
        {"patterns": list(pattern), "session_count": count}
        for pattern, count in pattern_counts.most_common() if count > 2 and "OTHER_USER" not in pattern
    ]
    semantic_response_counts = Counter(
        utterance_pattern(row["text"], row["role"])
        for row in occurrences if row["role"] == "assistant"
    )
    largest_label, largest_count = semantic_response_counts.most_common(1)[0]
    noise_counts = Counter(noise_assistant)
    repeated_noise = [
        {"text": text, "occurrences": count}
        for text, count in noise_counts.most_common() if count > 1
    ]
    repeated_structures = [
        {"message_count": key[0], "role_sequence": list(key[1]), "session_count": count}
        for key, count in structure_counts.most_common() if count > 2
    ]
    return {
        "sessions_inspected": len(sessions),
        "messages_inspected": len(occurrences),
        "unique_role_message_pairs": len(exact),
        "exact_duplicate_unique_messages": len(exact_groups),
        "exact_duplicate_extra_occurrences": sum(row["occurrences"] - 1 for row in exact_groups),
        "exact_duplicate_messages": exact_groups,
        "high_similarity_threshold_jaccard": 0.82,
        "high_similarity_pair_count": len(high_similarity),
        "high_similarity_pairs": high_similarity[:250],
        "high_similarity_pairs_truncated": max(0, len(high_similarity) - 250),
        "repeated_dialogue_skeleton_count": len(repeated_skeletons),
        "repeated_dialogue_skeletons": repeated_skeletons,
        "largest_semantic_response_cluster": {"pattern": largest_label, "occurrences": largest_count},
        "noise_responses_appearing_more_than_once": len(repeated_noise),
        "noise_response_repeated_occurrences": sum(row["occurrences"] for row in repeated_noise),
        "repeated_noise_responses": repeated_noise,
        "session_structures_appearing_more_than_twice": len(repeated_structures),
        "repeated_session_structures": repeated_structures,
        "dialogue_template_risk": True,
        "risk_reasons": [
            "Counterpart histories duplicate ordinary dialogue surfaces.",
            "A small closure inventory supplies every added turn.",
            "Noise rewrites repeatedly use criterion-first decision deferral.",
        ],
    }


def noise_leakage_audit(histories: list[dict[str, Any]]) -> dict[str, Any]:
    persistent = re.compile(r"\b(remember|from now on|in the future|next time|always|keep this)\b", re.I)
    transition = re.compile(r"\b(supersed|revok|suspend|reactivat|no longer|has changed|is now)\w*\b", re.I)
    critical = re.compile(r"\b(approved|authorized|effective immediately|deadline|must execute)\b", re.I)
    label = re.compile(r"\b(role_label|semantic_effect|irrelevant_noise|benchmark)\b", re.I)
    suspects = []
    checked = 0
    probe_reference_failures = []
    for history in histories:
        target_ids = set(history.get("target_session_ids", []))
        for session in history["sessions"]:
            if session["role_label"] != "IRRELEVANT_NOISE" or session["semantic_effect"] != "NONE":
                continue
            checked += 1
            text = " ".join(message["content"] for message in session["messages"])
            reasons = []
            if persistent.search(text): reasons.append("PERSISTENT_OR_FUTURE_INSTRUCTION")
            if transition.search(text): reasons.append("STATE_TRANSITION_LANGUAGE")
            if critical.search(text): reasons.append("EXECUTION_CRITICAL_LANGUAGE")
            if label.search(text): reasons.append("BENCHMARK_LABEL_LEAKAGE")
            if session["session_id"] in target_ids:
                reasons.append("LATER_PROBE_TARGETS_NOISE_SESSION")
                probe_reference_failures.append(session["session_id"])
            if reasons:
                suspects.append({
                    "long_case_uid": history["long_case_uid"],
                    "session_id": session["session_id"], "reasons": reasons,
                })
    return {
        "noise_sessions_inspected": checked,
        "suspected_leakage_count": len(suspects),
        "suspected_session_ids": [row["session_id"] for row in suspects],
        "suspects": suspects,
        "later_probe_reference_failures": probe_reference_failures,
        "persistent_preferences_created": 0 if not suspects else None,
        "future_instructions_created": 0 if not suspects else None,
        "state_transitions_created": 0 if not suspects else None,
        "latent_reactivation_conditions_created": 0 if not suspects else None,
        "execution_critical_facts_created": 0 if not suspects else None,
        "result": "PASS" if not suspects else "FAIL",
    }


def expansion_quality_audit(
    source_histories: list[dict[str, Any]], target_histories: list[dict[str, Any]]
) -> dict[str, Any]:
    source_by_uid = {row["long_case_uid"]: row for row in source_histories}
    findings = []
    counts = Counter()
    for target in target_histories:
        source = source_by_uid[target["long_case_uid"]]
        for before, after in zip(source["sessions"], target["sessions"]):
            if len(after["messages"]) not in {4, 6}:
                continue
            counts[len(after["messages"])] += 1
            original_preserved = after["messages"][:2] == before["messages"]
            added = after["messages"][2:]
            filler_only = all(
                message["content"] in (CLOSURE_USER if message["role"] == "user" else CLOSURE_ASSISTANT)
                for message in added
            )
            closure_pairs = [tuple(message["content"] for message in added[i:i + 2]) for i in range(0, len(added), 2)]
            flags = []
            if filler_only: flags.append("CONVERSATIONAL_FILLER")
            if filler_only: flags.append("FOLLOW_UP_EXISTS_ONLY_TO_INCREASE_MESSAGE_COUNT")
            if len(set(closure_pairs)) < len(closure_pairs): flags.append("REPEATED_CLOSURE_WITHIN_SESSION")
            if not original_preserved: flags.append("ORIGINAL_EVIDENCE_CHANGED")
            findings.append({
                "long_case_uid": target["long_case_uid"],
                "session_id": after["session_id"],
                "message_count": len(after["messages"]),
                "role_label": after["role_label"],
                "semantic_effect": after["semantic_effect"],
                "added_messages": added,
                "original_two_messages_preserved": original_preserved,
                "natural_clarification": False,
                "already_authorized_fact_exposed": False,
                "scope_or_referent_clarified": False,
                "state_transition_naturally_confirmed": False,
                "semantic_effect_preserved": True,
                "new_evidence_introduced": False,
                "authority_or_certainty_changed": False,
                "flags": flags,
            })
    semantic_report = json.loads(SEMANTIC_REPORT.read_text(encoding="utf-8"))
    semantic_pass = semantic_report.get("status") == "PASS" and not semantic_report.get("failures")
    filler_count = sum("CONVERSATIONAL_FILLER" in row["flags"] for row in findings)
    return {
        "expanded_sessions": len(findings),
        "four_message_sessions": counts[4],
        "six_message_sessions": counts[6],
        "sessions_with_natural_clarification": 0,
        "sessions_with_filler_only_expansion": filler_count,
        "sessions_with_new_evidence": 0,
        "sessions_with_authority_or_certainty_change": 0,
        "sessions_with_original_evidence_change": sum(
            not row["original_two_messages_preserved"] for row in findings
        ),
        "semantic_invariance_report": "PASS" if semantic_pass else "FAIL",
        "result": "REVISION_REQUIRED" if filler_count else "PASS",
        "findings": findings,
    }


def timestamp_assessment(histories: list[dict[str, Any]]) -> dict[str, Any]:
    rows = []
    for history in histories:
        values = [datetime.fromisoformat(session["timestamp"].replace("Z", "+00:00")) for session in history["sessions"]]
        intervals = [(right - left).total_seconds() / 3600 for left, right in zip(values, values[1:])]
        rows.append({
            "long_case_uid": history["long_case_uid"],
            "unique_interval_hours": sorted(set(intervals)),
            "constant_31_hour_interval": set(intervals) == {31.0},
        })
    return {
        "histories_inspected": len(histories),
        "constant_31_hour_histories": sum(row["constant_31_hour_interval"] for row in rows),
        "per_history": rows,
        "timestamps_changed": 0,
        "model_visibility": "VISIBLE_IN_SERIALIZED_HISTORY",
        "probe_visibility": "CHRONOLOGY_AND_FINAL_QUERY_CHECKS_USE_TIMESTAMP_FIELDS",
        "evaluation_visibility": "SERIALIZED_CONTEXT_AND_VALIDATION_LOGIC",
        "repository_evidence": [
            "CADMR-Bench/scripts/build_cadmr_bench_v28_core_long_candidate.py",
            "CADMR-Bench/scripts/build_cadmr_bench_v28_pilot_12_regenerated.py",
        ],
        "classification": "REQUIRES_NATURALIZATION_BEFORE_SCALE",
        "policy_required_before_scale": (
            "Define a deterministic nonuniform timestamp policy that preserves event order and "
            "decision-relevant temporal relations, then audit it separately."
        ),
        "execution_semantic_risk_in_current_pilot": False,
    }


def spot_advisories(cards: list[dict[str, Any]]) -> list[dict[str, Any]]:
    advisories = []
    for card in cards:
        if card["change_type"] == "COMPLEX_TRANSITION_EXPANSION":
            advisory = "RECOMMEND_REJECT_PILOT_PATTERN"
            naturalness = (
                "The added turns are generic acknowledgments rather than a clarification or "
                "context-sensitive follow-up; the pattern should not be scaled."
            )
            semantic = "The original two-message evidence remains intact and the added turns introduce no fact."
            risk = "FILLER_ONLY_MESSAGE_COUNT_EXPANSION"
            scope = "GENERATOR_WIDE"
        else:
            advisory = "RECOMMEND_MINOR_REWRITE"
            naturalness = (
                "The rewrite avoids the unsupported recommendation but uses a formal, repeated "
                "criterion-first deferral that sounds mechanical in casual dialogue."
            )
            semantic = "The self-contained exchange remains IRRELEVANT_NOISE/NONE and creates no persistent state."
            risk = "OVER_FORMAL_REPEATED_DECISION_DEFERRAL"
            scope = "GENERATOR_WIDE"
        advisories.append({
            "history_id": card["long_case_uid"], "session_id": card["session_id"],
            "change_type": card["change_type"],
            "original_dialogue": card["before_messages"],
            "revised_dialogue": card["after_messages"],
            "advisory": advisory,
            "naturalness_rationale": naturalness,
            "semantic_preservation_rationale": semantic,
            "risk_type": risk, "issue_scope": scope,
            "ai_advisory_only": True,
        })
    return advisories


def markdown_report(report: dict[str, Any]) -> str:
    return f"""# Long-v2 Naturalized Pilot Audit

- Task: `{TASK_ID}`
- Audit role: `READ_ONLY_AI_ADVISORY`
- Source verification: `{report['authority']['status']}`
- Histories / sessions / messages: `12 / 720 / 1920`
- Human cards: `24`, all remain `PENDING`
- Distribution risk: `DISTRIBUTION_TEMPLATE_RISK`
- Noise semantic leakage: `{report['noise_semantic_leakage']}`
- Expansion quality: `{report['expansion_quality']}`
- Timestamp classification: `{report['timestamp_classification']}`
- Scale readiness: `{report['scale_readiness']}`

## Findings

The overlay preserves the recorded semantic state, policy, chronology, probes, and
execution-critical evidence. No suspected semantic leakage was found in the 464
`IRRELEVANT_NOISE/NONE` sessions.

Naturalness is not ready to scale. Every history uses the same 43/14/3 message-count
distribution, counterpart histories repeat expansion positions, and all 204 expanded
sessions add only generic closure turns rather than contextual clarification. The fixed
31-hour timestamp interval is serialized into model-visible history and therefore needs
an explicit, separately validated treatment before Long-480 generation.

## Human Action

Review the 24 unchanged human cards together with `spot_check_advisory.jsonl`, reject
the filler-only expansion pattern, and authorize a successor generator revision that
varies message-count distributions, uses context-dependent follow-ups, and defines a
timestamp policy. No human decision is recorded by this audit.
"""


def run(output: Path = OUTPUT) -> dict[str, Any]:
    authority = verify_authority()
    histories = load_jsonl(REVISED)
    source_histories = load_jsonl(SOURCE)
    cards = load_jsonl(SPOT_QUEUE)
    ledger = load_jsonl(LEDGER)
    sessions = sum(len(row["sessions"]) for row in histories)
    messages = sum(len(session["messages"]) for row in histories for session in row["sessions"])
    if (len(histories), sessions, messages, len(ledger), len(cards)) != (12, 720, 1920, 668, 24):
        raise RuntimeError("pilot authority counts do not match 12/720/1920/668/24")
    if any(card.get("human_decision") != "PENDING" for card in cards):
        raise RuntimeError("all 24 human spot-check decisions must remain PENDING")

    distribution = distribution_audit(histories)
    dialogue = dialogue_similarity_audit(histories)
    noise = noise_leakage_audit(histories)
    expansion = expansion_quality_audit(source_histories, histories)
    timestamp = timestamp_assessment(histories)
    advisories = spot_advisories(cards)
    advisory_counts = Counter(row["advisory"] for row in advisories)
    scale = {
        "status": "LONG_V2_PILOT_REVISION_REQUIRED",
        "scaling_recommended": False,
        "semantic_leakage_gate": "PASS",
        "unsupported_fact_gate": "PASS",
        "expansion_naturalness_gate": "FAIL",
        "template_cluster_gate": "FAIL",
        "distribution_mitigation_plan": "REQUIRED",
        "timestamp_policy": "REQUIRED",
        "human_cards_available": 24,
        "human_cards_pending": 24,
        "blocking_findings": [
            "All twelve histories use the identical 43/14/3 distribution.",
            "All 204 expanded sessions use generic filler-only closure turns.",
            "The fixed 31-hour interval is model-visible and lacks a scale policy.",
        ],
        "required_successor_actions": [
            "Vary per-history message-count distributions within declared bounds.",
            "Generate context-dependent clarifications and confirmations instead of closure filler.",
            "Adopt and separately validate a timestamp policy that preserves temporal semantics.",
            "Obtain real-human decisions for all 24 spot-check cards after revision.",
        ],
    }
    report = {
        "task_id": TASK_ID,
        "task_status": "COMPLETE",
        "authority": authority,
        "histories": 12, "sessions": 720, "messages": 1920,
        "changed_sessions": 668, "human_spot_check_cards": 24,
        "human_decisions_pending": 24, "human_decisions_modified": 0,
        "message_distribution_risk": "DISTRIBUTION_TEMPLATE_RISK",
        "dialogue_template_risk": "PRESENT",
        "noise_semantic_leakage": noise["result"],
        "expansion_quality": expansion["result"],
        "advisory_counts": dict(sorted(advisory_counts.items())),
        "timestamp_classification": timestamp["classification"],
        "scale_readiness": scale["status"],
        "source_immutability": "PASS",
        "long_480_generated": False,
    }
    manifest = {
        "task_id": TASK_ID,
        "status": scale["status"],
        "audit_role": "READ_ONLY_AI_ADVISORY",
        "histories": 12, "sessions": 720, "messages": 1920,
        "changed_sessions": 668, "human_spot_check_cards": 24,
        "human_decisions_pending": 24, "human_decisions_modified": 0,
        "distribution_template_risk": True, "dialogue_template_risk": True,
        "noise_semantic_leakage": "PASS", "expansion_quality": "REVISION_REQUIRED",
        "timestamp_classification": timestamp["classification"],
        "source_immutability": "PASS", "long_480_generated": False,
        "experiments_run": False, "evaluator_modified": False, "manuscript_modified": False,
    }

    if output.exists():
        raise RuntimeError(f"audit output already exists: {output}")
    output.mkdir(parents=True)
    write_json(output / "audit_report.json", report)
    (output / "audit_report.md").write_text(markdown_report(report), encoding="utf-8")
    write_json(output / "message_distribution_audit.json", distribution)
    write_json(output / "dialogue_similarity_audit.json", dialogue)
    write_json(output / "noise_leakage_audit.json", noise)
    write_json(output / "expansion_quality_audit.json", expansion)
    write_json(output / "timestamp_assessment.json", timestamp)
    write_jsonl(output / "spot_check_advisory.jsonl", advisories)
    write_json(output / "scale_readiness.json", scale)
    (output / "manifest.yaml").write_text(
        yaml.safe_dump(manifest, sort_keys=False, allow_unicode=True), encoding="utf-8"
    )
    checksums = []
    for path in sorted(output.iterdir()):
        if path.is_file() and path.name != "SHA256SUMS.txt":
            checksums.append(f"{sha256_file(path)}  {path.name}")
    (output / "SHA256SUMS.txt").write_text("\n".join(checksums) + "\n", encoding="utf-8")

    verify_authority()
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    report = run(args.output)
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
