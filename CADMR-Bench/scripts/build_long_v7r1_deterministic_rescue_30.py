#!/usr/bin/env python3
"""Deterministically rescore Long-v7 and build a 30-session diagnostic set."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import yaml


ROOT = Path(__file__).resolve().parents[2]
TASK_ID = "BENCH-V28-LONG-NATURALIZATION-V7R1-DETERMINISTIC-RESCUE-30"
SOURCE = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/long_v7_microscenario_first_pilot"
OUTPUT = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/long_v7r1_deterministic_rescue_30"
AUTHORS = ("A1", "A2", "A3")
REVIEWERS = ("R1", "R2")
SOURCE_HASHES = {
    "SHA256SUMS.txt": "cc45430dcfb64787df50f857f23b2653d34cfcb065e03c3d0cbad7c770c9a9e7",
    "manifest.yaml": "f0e34e1360ad1310cdecbc9fe1d8d9c0698954ab15208d5c6da5c2037376b0c3",
    "reviewer_reports.jsonl": "0aff7afbfc295e4de5790b5f79dcd0afa09b7b6e52a06c2daed54a57df3c6459",
    "global_microscenario_plan.jsonl": "eec786695eae2051199820943c7d24fa47de4d8048fb378c14a94f9a1f32b640",
    "semantic_contracts.jsonl": "61ef53190160432eeea23cf3aec2f88312f03519193d0edf3ddba196891772aa",
}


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
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def checksum_tree(root: Path) -> None:
    rows = []
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.name != "SHA256SUMS.txt":
            rows.append(f"{sha256_file(path)}  {path.relative_to(root)}")
    (root / "SHA256SUMS.txt").write_text("\n".join(rows) + "\n", encoding="utf-8")


def verify_source() -> dict[str, str]:
    verified = {}
    for relative, expected in SOURCE_HASHES.items():
        path = SOURCE / relative
        actual = sha256_file(path) if path.is_file() else "MISSING"
        if actual != expected:
            raise RuntimeError(f"protected Long-v7 source mismatch: {relative}: {actual}")
        verified[relative] = actual
    listed = {}
    for line in (SOURCE / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        digest, relative = line.split("  ", 1)
        listed[relative] = digest
    non_authoritative_mismatches = []
    for relative, expected in listed.items():
        path = SOURCE / relative
        actual = sha256_file(path) if path.is_file() else "MISSING"
        if actual == expected:
            continue
        if relative.startswith("logs/") or relative.startswith("reviewer_outputs/"):
            non_authoritative_mismatches.append(relative)
            continue
        if actual != expected:
            raise RuntimeError(f"Long-v7 checksum inventory mismatch: {relative}")
    if non_authoritative_mismatches:
        verified["non_authoritative_post_manifest_mismatches"] = ",".join(
            sorted(non_authoritative_mismatches)
        )
    return verified


def normalize(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))


def opening(text: str) -> str:
    return " ".join(normalize(text).split()[:7])


def skeleton(text: str) -> str:
    value = normalize(text)
    value = re.sub(r"\b\d+(?:\.\d+)?\b", "<num>", value)
    value = re.sub(r"\b[a-z]+[-_][a-z0-9-]+\b", "<id>", value)
    return " ".join(value.split()[:18])


def record_id(history_uid: str, session_id: str) -> str:
    return f"{history_uid}::{session_id}"


def load_inputs() -> dict[str, Any]:
    plans = read_jsonl(SOURCE / "global_microscenario_plan.jsonl")
    contracts = read_jsonl(SOURCE / "semantic_contracts.jsonl")
    histories = read_jsonl(SOURCE / "revised_histories/long_v7_microscenario_first_24.jsonl")
    candidates: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    for author in AUTHORS:
        files = sorted((SOURCE / f"author_candidates/{author}").glob("*.json"))
        if len(files) != 24:
            raise RuntimeError(f"candidate history coverage mismatch for {author}")
        for path in files:
            payload = json.loads(path.read_text(encoding="utf-8"))
            uid = payload["history_uid"]
            for session in payload["sessions"]:
                candidates[record_id(uid, session["session_id"])][author] = session
    reviews: dict[str, dict[str, dict[str, dict[str, Any]]]] = defaultdict(lambda: defaultdict(dict))
    review_rows = read_jsonl(SOURCE / "reviewer_reports.jsonl")
    for row in review_rows:
        for assessment in row["candidate_reviews"]:
            reviews[row["record_id"]][row["reviewer_id"]][assessment["author_id"]] = assessment
    old_selected = {
        row["record_id"]: row for row in read_jsonl(SOURCE / "candidate_selection_ledger.jsonl")
    }
    if len(plans) != 1440 or len(contracts) != 1440 or len(candidates) != 1440:
        raise RuntimeError("Long-v7 session coverage is incomplete")
    if len(review_rows) != 2880:
        raise RuntimeError("Long-v7 reviewer coverage is incomplete")
    return {
        "plans": plans, "contracts": contracts, "histories": histories,
        "candidates": candidates, "reviews": reviews, "old_selected": old_selected,
    }


def hard_pass(assessment: dict[str, Any]) -> bool:
    return (
        assessment["endpoint_semantics"] == "PRESERVED"
        and assessment["evidence_grounding"] == "GROUNDED"
        and assessment["no_new_evidence"]
        and assessment["criterion_handled"]
        and assessment["local_scope_compliance"]
    )


def repairable(assessment: dict[str, Any]) -> bool:
    return assessment["endpoint_semantics"] == "PRESERVED" and assessment["local_scope_compliance"]


def build_surface_census(
    plans: dict[str, dict[str, Any]], candidates: dict[str, dict[str, dict[str, Any]]]
) -> tuple[dict[tuple[str, str], dict[str, Any]], dict[str, Any]]:
    scenario_openings: dict[str, set[str]] = defaultdict(set)
    scenario_skeletons: dict[str, set[str]] = defaultdict(set)
    scenario_exact: dict[str, set[str]] = defaultdict(set)
    surfaces = {}
    for key, by_author in candidates.items():
        scenario = plans[key]["scenario_id"]
        for author, candidate in by_author.items():
            assistant = " ".join(
                message["content"] for message in candidate["messages"] if message["role"] == "assistant"
            )
            whole = json.dumps(candidate["messages"], ensure_ascii=False, sort_keys=True)
            op, sk = opening(assistant), skeleton(assistant)
            scenario_openings[op].add(scenario)
            scenario_skeletons[sk].add(scenario)
            scenario_exact[whole].add(scenario)
            surfaces[(key, author)] = {"opening": op, "skeleton": sk, "exact": whole}
    for (key, author), row in surfaces.items():
        row["opening_distinct_scenarios"] = len(scenario_openings[row["opening"]])
        row["skeleton_distinct_scenarios"] = len(scenario_skeletons[row["skeleton"]])
        row["exact_distinct_scenarios"] = len(scenario_exact[row["exact"]])
        row["template_risk"] = (
            row["opening_distinct_scenarios"] > 2
            or row["skeleton_distinct_scenarios"] > 2
            or row["exact_distinct_scenarios"] > 1
        )
    report = {
        "method": "COUNT_DISTINCT_SCENARIO_IDS_EXCLUDING_SIBLING_CANDIDATE_MULTIPLICITY",
        "unique_openings": len(scenario_openings),
        "unique_skeletons": len(scenario_skeletons),
        "unique_exact_surfaces": len(scenario_exact),
        "opening_patterns_over_two_scenarios": sum(len(v) > 2 for v in scenario_openings.values()),
        "skeleton_patterns_over_two_scenarios": sum(len(v) > 2 for v in scenario_skeletons.values()),
        "exact_surfaces_over_one_scenario": sum(len(v) > 1 for v in scenario_exact.values()),
    }
    return surfaces, report


def candidate_evaluation(
    key: str,
    author: str,
    plan: dict[str, Any],
    reviews: dict[str, dict[str, dict[str, Any]]],
    surface: dict[str, Any],
) -> dict[str, Any]:
    assessments = [reviews[key][reviewer][author] for reviewer in REVIEWERS]
    hard = all(hard_pass(row) for row in assessments)
    necessity = plan["message_count"] == 2 or all(row["necessity"] == "PASS" for row in assessments)
    natural_votes = sum(row["naturalness"] == "PASS" for row in assessments)
    approve_votes = sum(row["recommendation"] == "APPROVE" for row in assessments)
    repair_votes = sum(repairable(row) for row in assessments)
    disagreements = []
    fields = (
        "endpoint_semantics", "evidence_grounding", "necessity", "naturalness",
        "no_new_evidence", "criterion_handled", "local_scope_compliance",
    )
    for field in fields:
        values = [row[field] for row in assessments]
        if values[0] != values[1]:
            disagreements.append({"field": field, "R1": values[0], "R2": values[1]})
    score = (
        (1000 if hard else 0) + (150 if necessity else 0) + natural_votes * 30
        + approve_votes * 15 + repair_votes * 10 - (80 if surface["template_risk"] else 0)
        - len(disagreements) * 3
    )
    return {
        "author_id": author, "hard_pass": hard, "necessity_pass": necessity,
        "naturalness_pass_votes": natural_votes, "approve_votes": approve_votes,
        "repairable_votes": repair_votes, "reviewer_disagreements": disagreements,
        "corrected_surface": {key: value for key, value in surface.items() if key != "exact"},
        "score": score,
        "reviewer_assessments": {reviewer: reviews[key][reviewer][author] for reviewer in REVIEWERS},
    }


def classify(
    plans: list[dict[str, Any]], histories: list[dict[str, Any]],
    candidates: dict[str, dict[str, dict[str, Any]]],
    reviews: dict[str, dict[str, dict[str, dict[str, Any]]]],
    surfaces: dict[tuple[str, str], dict[str, Any]], old_selected: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    plan_by = {row["record_id"]: row for row in plans}
    history_meta = {
        row["long_case_uid"]: {
            "category_id": row.get("category_id"), "pair_id": row.get("counterpart_pair_id"),
            "pair_role": row.get("pair_role"),
        }
        for row in histories
    }
    evals = {
        key: {
            author: candidate_evaluation(key, author, plan_by[key], reviews, surfaces[(key, author)])
            for author in AUTHORS
        }
        for key in plan_by
    }
    units: list[tuple[str, list[str]]] = []
    paired: dict[str, dict[int, list[str]]] = defaultdict(lambda: defaultdict(list))
    for history in histories:
        uid = history["long_case_uid"]
        pair_id = history.get("counterpart_pair_id")
        for session in history["sessions"]:
            key = record_id(uid, session["session_id"])
            if pair_id:
                paired[str(pair_id)][int(session["session_index"])].append(key)
            else:
                units.append((key, [key]))
    for pair_id, positions in paired.items():
        for index, keys in positions.items():
            if len(keys) != 2:
                raise RuntimeError(f"incomplete pair unit {pair_id}:{index}")
            units.append((f"PAIR::{pair_id}::{index:02d}", sorted(keys)))

    registry = []
    for unit_id, keys in sorted(units):
        author_states = []
        for author in AUTHORS:
            rows = [evals[key][author] for key in keys]
            all_hard = all(row["hard_pass"] for row in rows)
            all_necessary = all(row["necessity_pass"] for row in rows)
            all_natural = all(row["naturalness_pass_votes"] >= 1 for row in rows)
            all_repairable = all(row["repairable_votes"] == 2 for row in rows)
            author_states.append({
                "author_id": author, "all_hard": all_hard, "all_necessary": all_necessary,
                "all_natural": all_natural, "all_repairable": all_repairable,
                "score": sum(row["score"] for row in rows),
            })
        keep = [row for row in author_states if row["all_hard"] and row["all_necessary"] and row["all_natural"]]
        collapse = [
            row for row in author_states
            if row["all_hard"] and not row["all_necessary"]
            and any(plan_by[key]["message_count"] > 2 for key in keys)
        ]
        repair = [row for row in author_states if row["all_repairable"]]
        if keep:
            classification, pool = "KEEP", keep
        elif collapse:
            classification, pool = "COLLAPSE", collapse
        elif repair:
            classification, pool = "LOCAL_REPAIR", repair
        else:
            classification, pool = "REGENERATE", author_states
        chosen = max(pool, key=lambda row: (row["score"], row["author_id"]))
        for key in keys:
            uid, session_id = key.split("::", 1)
            evaluation = evals[key][chosen["author_id"]]
            plan = plan_by[key]
            registry.append({
                "record_id": key, "history_uid": uid, "session_id": session_id,
                "atomic_unit": unit_id, "atomic_unit_size": len(keys),
                "category_id": history_meta[uid]["category_id"],
                "counterpart_pair_id": history_meta[uid]["pair_id"],
                "pair_role": history_meta[uid]["pair_role"],
                "rescue_classification": classification,
                "planned_message_count": plan["message_count"],
                "recommended_message_count": (
                    plan["message_count"] if classification == "KEEP"
                    else 2 if classification == "COLLAPSE" else None
                ),
                "selected_author_id": chosen["author_id"],
                "selected_candidate_evaluation": evaluation,
                "selected_candidate_messages": candidates[key][chosen["author_id"]]["messages"],
                "v7_originally_selected": key in old_selected,
                "rescued_from_v7_blocker": classification == "KEEP" and key not in old_selected,
                "required_next_action": {
                    "KEEP": "MATERIALIZE_EXISTING_CANDIDATE_PENDING_HUMAN_REVIEW",
                    "COLLAPSE": "BUILD_NEW_TWO_MESSAGE_CANDIDATE_FROM_REGISTERED_FACTS",
                    "LOCAL_REPAIR": "PATCH_EXISTING_CANDIDATE_WITHOUT_NEW_FACTS",
                    "REGENERATE": "GENERATE_NEW_CANDIDATE_UNDER_EXISTING_CONTRACT",
                }[classification],
                "human_decision": "PENDING",
            })
    if len(registry) != 1440 or len({row["record_id"] for row in registry}) != 1440:
        raise RuntimeError("rescue registry coverage mismatch")
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in registry:
        grouped[row["atomic_unit"]].append(row)
    for rows in grouped.values():
        if len({row["rescue_classification"] for row in rows}) != 1 or len({row["selected_author_id"] for row in rows}) != 1:
            raise RuntimeError("pair-atomic classification mismatch")
    return sorted(registry, key=lambda row: row["record_id"])


def select_diagnostic_30(registry: list[dict[str, Any]], histories: list[dict[str, Any]]) -> list[dict[str, Any]]:
    source_sessions = {
        record_id(history["long_case_uid"], session["session_id"]): session
        for history in histories for session in history["sessions"]
    }
    keep = [row for row in registry if row["rescue_classification"] == "KEEP"]
    pair_units: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in keep:
        if row["atomic_unit_size"] == 2:
            pair_units[row["atomic_unit"]].append(row)
    eligible_pairs = [rows for rows in pair_units.values() if len(rows) == 2]
    eligible_pairs.sort(key=lambda rows: (
        not any(row["rescued_from_v7_blocker"] for row in rows),
        stable_int(rows[0]["atomic_unit"], "diagnostic-pair"),
    ))
    selected: list[dict[str, Any]] = []
    used = set()
    used_pairs = set()
    for rows in eligible_pairs:
        pair_id = rows[0]["counterpart_pair_id"]
        if pair_id in used_pairs:
            continue
        selected.extend(rows)
        used.update(row["record_id"] for row in rows)
        used_pairs.add(pair_id)
        if len(selected) >= 10:
            break
    unpaired = [row for row in keep if row["atomic_unit_size"] == 1]
    profiles = {
        "compositional_memory": [(2, False), (4, False), (6, True)],
        "goal_shift": [(2, False), (4, False), (6, True)],
        "topic_reentry": [(2, False), (4, False), (6, False), (2, True), (4, True)],
        "constrained_memory": [(2, False), (4, True), (6, True)],
        "stale_memory": [(2, False), (4, True), (6, True)],
        "subject_referent_shift": [(2, False), (4, True), (6, True)],
    }
    category_counts = Counter(row["category_id"] for row in selected)
    for category, profile in profiles.items():
        needed = 5 - category_counts[category]
        if needed < 0 or len(profile) != needed:
            raise RuntimeError(f"diagnostic category profile mismatch: {category}")
        for message_count, rescued_flag in profile:
            pool = [
                row for row in unpaired
                if row["category_id"] == category
                and row["planned_message_count"] == message_count
                and row["rescued_from_v7_blocker"] is rescued_flag
                and row["record_id"] not in used
            ]
            if not pool:
                raise RuntimeError(
                    f"missing diagnostic stratum: {category}/{message_count}/rescued={rescued_flag}"
                )
            candidate = min(pool, key=lambda row: stable_int(row["record_id"], "diagnostic-stratum"))
            selected.append(candidate)
            used.add(candidate["record_id"])
    if Counter(row["category_id"] for row in selected) != Counter({category: 5 for category in profiles}):
        raise RuntimeError("diagnostic category balance mismatch")
    cards = []
    for index, row in enumerate(selected, 1):
        card = {
            "diagnostic_id": f"V7R1-30-{index:02d}",
            **row,
            "source_v7_session": source_sessions[row["record_id"]],
            "proposed_session": {
                **{key: value for key, value in source_sessions[row["record_id"]].items() if key != "messages"},
                "messages": row["selected_candidate_messages"],
            },
            "change_scope": "SELECT_EXISTING_AUTHOR_CANDIDATE_ONLY",
            "new_dialogue_generated": False,
            "human_decision": "PENDING",
            "allowed_human_decisions": ["ACCEPT", "MINOR_REWRITE", "REJECT_PATTERN"],
        }
        cards.append(card)
    if len(cards) != 30 or any(row["human_decision"] != "PENDING" for row in cards):
        raise RuntimeError("diagnostic package coverage mismatch")
    return cards


def build() -> dict[str, Any]:
    authority = verify_source()
    snapshot = sha256_file(SOURCE / "SHA256SUMS.txt")
    inputs = load_inputs()
    plan_by = {row["record_id"]: row for row in inputs["plans"]}
    surfaces, census = build_surface_census(plan_by, inputs["candidates"])
    registry = classify(
        inputs["plans"], inputs["histories"], inputs["candidates"], inputs["reviews"],
        surfaces, inputs["old_selected"],
    )
    cards = select_diagnostic_30(registry, inputs["histories"])
    counts = Counter(row["rescue_classification"] for row in registry)
    pair_errors = []
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in registry:
        grouped[row["atomic_unit"]].append(row)
    for unit, rows in grouped.items():
        if len({row["rescue_classification"] for row in rows}) != 1:
            pair_errors.append({"atomic_unit": unit, "reason": "classification mismatch"})
        if len({row["selected_author_id"] for row in rows}) != 1:
            pair_errors.append({"atomic_unit": unit, "reason": "author mismatch"})
    OUTPUT.mkdir(parents=True, exist_ok=True)
    write_jsonl(OUTPUT / "rescue_registry.jsonl", registry)
    write_json(OUTPUT / "corrected_surface_census.json", census)
    write_jsonl(OUTPUT / "diagnostic_test_30.jsonl", cards)
    write_jsonl(OUTPUT / "human_review/human_review_queue.jsonl", cards)
    write_json(OUTPUT / "rescue_summary.json", {
        "sessions_rescored": len(registry), "classification_counts": dict(counts),
        "v7_originally_selected": sum(row["v7_originally_selected"] for row in registry),
        "rescued_keep_sessions": sum(row["rescued_from_v7_blocker"] for row in registry),
        "pair_atomic_errors": pair_errors, "diagnostic_sessions": len(cards),
        "diagnostic_rescued": sum(row["rescued_from_v7_blocker"] for row in cards),
        "diagnostic_originally_selected": sum(row["v7_originally_selected"] for row in cards),
        "model_calls": 0,
    })
    instructions = (
        "# Long-v7R1 30-Session Diagnostic Review\n\n"
        "Review only the proposed selection of existing v7 Author candidates. Confirm evidence grounding, "
        "endpoint semantics, naturalness, message necessity, and pair-atomic equivalence. Every decision "
        "starts PENDING. Use ACCEPT, MINOR_REWRITE, or REJECT_PATTERN. This package does not approve v7, "
        "apply LOCAL_REPAIR/REGENERATE actions, or authorize Long-480.\n"
    )
    (OUTPUT / "human_review/review_instructions.md").write_text(instructions, encoding="utf-8")
    (OUTPUT / "human_review/review_index.md").write_text(
        "# Long-v7R1 30-Session Diagnostic Review\n\n"
        + "\n".join(
            f"- `{row['diagnostic_id']}` `{row['rescue_classification']}` "
            f"`{row['record_id']}` pair=`{row.get('counterpart_pair_id')}`"
            for row in cards
        ) + "\n",
        encoding="utf-8",
    )
    checksum_tree(OUTPUT / "human_review")
    source_ok = sha256_file(SOURCE / "SHA256SUMS.txt") == snapshot
    ready = (
        source_ok and len(registry) == 1440 and len(cards) == 30 and not pair_errors
        and all(row["rescue_classification"] == "KEEP" for row in cards)
    )
    status = "LONG_V7R1_RESCUE_30_HUMAN_REVIEW_READY" if ready else "LONG_V7R1_RESCUE_30_REVISION_REQUIRED"
    manifest = {
        "task_id": TASK_ID, "task_status": status,
        "sessions_rescored": len(registry), "diagnostic_sessions": len(cards),
        "classification_counts": dict(counts),
        "existing_candidates_consumed": len(inputs["candidates"]) * len(AUTHORS),
        "reviewer_candidate_assessments_consumed": 1440 * len(AUTHORS) * len(REVIEWERS),
        "model_calls": 0, "new_dialogue_generated": False,
        "source_immutability": "PASS" if source_ok else "FAIL",
        "authority": authority, "corrected_surface_census": "PASS",
        "pair_atomic_classification": "PASS" if not pair_errors else "FAIL",
        "human_review": "PENDING", "human_decisions_pending": len(cards),
        "long_480_generated": False, "scale_authorized": False,
        "evaluator_modified": False, "experiments_run": False,
        "results_modified": False, "citations_modified": False,
        "manuscript_modified": False,
    }
    (OUTPUT / "manifest.yaml").write_text(yaml.safe_dump(manifest, sort_keys=False, width=110), encoding="utf-8")
    checksum_tree(OUTPUT)
    if not source_ok:
        raise RuntimeError("Long-v7 source changed during deterministic rescue")
    return manifest


def verify() -> dict[str, Any]:
    authority = verify_source()
    inputs = load_inputs()
    return {
        "authority": authority, "sessions": len(inputs["plans"]),
        "candidate_records": len(inputs["candidates"]), "authors": len(AUTHORS),
        "reviewer_session_records": 2880, "reviewers": len(REVIEWERS),
        "model_calls": 0,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("verify", "build"), nargs="?", default="build")
    args = parser.parse_args()
    payload = verify() if args.command == "verify" else build()
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
