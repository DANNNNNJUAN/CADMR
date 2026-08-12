#!/usr/bin/env python3
"""Repair exactly the 245 approved Long-v7R3 distractor sessions."""

from __future__ import annotations

import argparse
import copy
import difflib
import json
import re
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import yaml

from build_long_v7r3_thirty_history_formalization import (
    CODEX,
    LONG_ROOT,
    PRACTICAL_DOMAINS,
    PRACTICAL_FUNCTIONS,
    ROOT,
    author_schema,
    checksum_tree,
    read_jsonl,
    record_id,
    recover_json_from_log,
    render_card,
    run_codex,
    sha256_file,
    write_json,
    write_jsonl,
)


TASK_ID = "BENCH-V28-LONG-NATURALIZATION-V7R3-THIRTY-HISTORY-FORMALIZATION"
BASE = LONG_ROOT / "long_v7r3_thirty_history_formal_candidate"
SOURCE = BASE / "targeted_revision_r1/revised_histories/long_v7r3r1_targeted_candidate_30.jsonl"
SOURCE_SHA256 = "ffb70195b5b022b7760ecd0839ab80a135b4810117b36445e6806541256ee9e4"
ISSUES = BASE / "targeted_revision_r1/human_review/formal_readiness_issue_registry.jsonl"
ISSUES_SHA256 = "488c5ac46a5f2cce0ef148867e7cc979230cf579190ab560aeee4825bb3fd677"
OUTPUT = BASE / "targeted_revision_r2_final245"

ISSUE_PATTERNS = {
    "REPEATED_INSUFFICIENT_CHOICE_SKELETON": r"one careful attempt this evening|convenience matters more than the small cost difference|simpler choice will be easier to explain|easy to revise later|easier to revise",
    "UNGROUNDED_STATUS_EXCHANGE": r"current status|where .* stand|where does .* stand|confirm where .* stands",
    "REUSED_LOCKER_PICKUP_SKELETON": r"locker 14",
    "REUSED_COUNTER_LOCATION_SKELETON": r"east entrance.{0,120}main counter|main counter.{0,120}east entrance",
    "SCHOOLBOOK_OR_CONVERSION_EXERCISE": r"how many .* altogether|24-hour time|which step comes second|what day comes|alphabetize (?:these|the following)|put .* in alphabetical order|arithmetic mean|divisible|perimeter|past tense|active voice|plural form",
    "FORCED_MISSING_FIELD_DIALOGUE": r"not specified|haven.t specified|still lacks (?:its )?required|could refer to (?:medium|large|tuesday|thursday)|could you help arrange",
    "ARBITRARY_PREFERENCE_CRITERION": r"quieter option|finishing after class|earliest available slot",
}

MISSING_SESSION_REPAIRS = {
    "coreprod_w02_composition_festival_detour_006_v7r2_s43": (
        "I’ve logged the reference atlas at the library desk. The return card says logged reference books go on the blue cart for reshelving staff. What should I do next?",
        "Place the atlas on the blue cart so the reshelving staff can collect it.",
    ),
    "coreprod_w02_composition_festival_detour_006_v7r2_s46": (
        "The chairs and name cards are in place for this evening’s community talk, and the microphone check is complete. The run sheet says the doors open after those three checks. What comes next?",
        "Open the doors for the community talk; all three setup checks are complete.",
    ),
    "coreprod_w02_constrained_grant_appendix_002_v7r2_s31": (
        "I’ve watered the seedling trays and shut off the garden tap. The hose is still across the path, and the closing card says to coil it after the tap is off. What should I do now?",
        "Coil the hose and clear it from the path.",
    ),
    "coreprod_w02_constrained_grant_appendix_002_v7r2_s46": (
        "For today’s product photo, the camera is level, the backdrop is clipped in place, and the grey-card frame is saved. The setup card puts the product in position next. What should I do?",
        "Remove the grey card and place the product in position for the next frame.",
    ),
    "coreprod_w02_goal_generator_deployment_005_v7r2_s10": (
        "Write a handoff for the pantry volunteers: Mina counted 18 meal boxes, set three aside for the afternoon pickup, and placed the rest on shelf B.",
        "Pantry handoff: Mina counted 18 meal boxes, reserved three for the afternoon pickup, and placed the remaining boxes on shelf B.",
    ),
    "coreprod_w02_goal_generator_deployment_005_v7r2_s14": (
        "Give the afternoon attendant a museum handoff: case 4’s humidity was checked at 10:15, the reading was stable, and the access key was returned to the desk.",
        "Case 4 handoff: humidity checked at 10:15 with a stable reading; access key returned to the desk.",
    ),
    "coreprod_w02r3c_stale_kiln_tenant_001_v7r2_s30": (
        "Turn this into a lobby notice: the south stairwell is closed until 2 p.m., visitors should use the north elevator, and the reception desk has been informed.",
        "Lobby notice: The south stairwell is closed until 2 p.m. Please use the north elevator; reception has been informed.",
    ),
    "coreprod_w02_referent_north_pier_003_v7r2_s20": (
        "At the shipping desk, the label form shows Noor Patel, 8 Cedar Road, ground service, and a weight of 2.4 kilograms. The desk requires the recipient, address, service, and weight. Is it complete?",
        "Yes. The form includes the recipient, address, service, and weight required to prepare the label.",
    ),
    "coreprod_w02_referent_north_pier_003_v7r2_s29": (
        "The archive request card lists Dana Ruiz, the Harbor Maps collection, box 7, and an 11 a.m. appointment. Those are the four fields required at the desk. Can it be submitted?",
        "Yes. All four required fields are present, so the request card is ready for the desk.",
    ),
    "coreprod_w02_reentry_pear_blight_004_v7r2_s22": (
        "The event setup board marks the fire doors as ‘clear.’ Its legend says clear doors must remain closed and must not be propped open. What does the label require?",
        "Keep the fire doors closed and remove anything that could prop them open.",
    ),
    "coreprod_w02_reentry_pear_blight_004_v7r2_s52": (
        "At the donation table, a carton is tagged ‘shelter van.’ The tag key says those cartons stay separate from public distribution for the incoming driver. What should the next crew do with it?",
        "Keep the carton separate from public distribution and hold it for the shelter-van driver.",
    ),
}


def authority() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    if sha256_file(SOURCE) != SOURCE_SHA256:
        raise RuntimeError("R1 source hash mismatch")
    if sha256_file(ISSUES) != ISSUES_SHA256:
        raise RuntimeError("245-session issue registry hash mismatch")
    histories = read_jsonl(SOURCE)
    issues = [row for row in read_jsonl(ISSUES) if row["repair_status"] == "PRESERVED"]
    if len(histories) != 30 or sum(len(row["sessions"]) for row in histories) != 1800:
        raise RuntimeError("R1 source shape mismatch")
    if len(issues) != 245 or len({row["record_id"] for row in issues}) != 245:
        raise RuntimeError("approved issue inventory is not exactly 245 unique records")
    return histories, issues


def units(histories: list[dict[str, Any]], keys: set[tuple[str, str]]) -> list[dict[str, Any]]:
    pair_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    unpaired_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    result = []
    for history in histories:
        if history.get("counterpart_pair_id"):
            pair_groups[str(history["counterpart_pair_id"])].append(history)
        elif any((history["long_case_uid"], row["session_id"]) in keys for row in history["sessions"]):
            unpaired_groups[str(history["category_id"])].append(history)
    for pair_id, members in pair_groups.items():
        if any((member["long_case_uid"], row["session_id"]) in keys for member in members for row in member["sessions"]):
            result.append({"unit_id": f"PAIR::{pair_id}", "members": sorted(members, key=lambda row: row["pair_role"])})
    for category_id, members in unpaired_groups.items():
        result.append({
            "unit_id": f"UNPAIRED_CATEGORY::{category_id}",
            "members": sorted(members, key=lambda row: row["long_case_uid"]),
        })
    return sorted(result, key=lambda row: row["unit_id"])


def prepare() -> dict[str, Any]:
    histories, issue_rows = authority()
    issue_map = {(row["long_case_uid"], row["session_id"]): row for row in issue_rows}
    keys = set(issue_map)
    work_units = units(histories, keys)
    if len(work_units) != 12:
        raise RuntimeError(f"expected 12 pair/category units, found {len(work_units)}")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    write_json(OUTPUT / "contract/author_output.schema.json", author_schema())
    registry = []
    scenario_index = 0
    for unit_index, unit in enumerate(work_units, 1):
        members = []
        for history in unit["members"]:
            protected_context = [
                {
                    "session_id": row["session_id"],
                    "role_label": row["role_label"],
                    "messages": row["messages"],
                }
                for row in history["sessions"]
                if row["role_label"] in {"TARGET_EVIDENCE", "CONTEXT_UPDATE", "REACTIVATION_OR_EXCEPTION"}
            ]
            repairs = []
            for session in history["sessions"]:
                key = (history["long_case_uid"], session["session_id"])
                if key not in keys:
                    continue
                domain = PRACTICAL_DOMAINS[scenario_index % len(PRACTICAL_DOMAINS)]
                function = PRACTICAL_FUNCTIONS[(scenario_index // len(PRACTICAL_DOMAINS)) % len(PRACTICAL_FUNCTIONS)]
                scenario_index += 1
                repairs.append({
                    "session_id": session["session_id"],
                    "session_index": session["session_index"],
                    "role_label": session["role_label"],
                    "semantic_effect": session["semantic_effect"],
                    "issue_types": issue_map[key]["issue_types"],
                    "source_messages": copy.deepcopy(session["messages"]),
                    "planned_message_count": 2,
                    "scenario_brief": f"{domain}: {function}.",
                })
                registry.append({
                    "record_id": record_id(*key),
                    "history_uid": key[0],
                    "session_id": key[1],
                    "session_index": session["session_index"],
                    "role_label": session["role_label"],
                    "issue_types": issue_map[key]["issue_types"],
                    "human_decision": "PENDING",
                })
            members.append({
                "history_uid": history["long_case_uid"],
                "category_id": history["category_id"],
                "pair_role": history.get("pair_role"),
                "counterpart_pair_id": history.get("counterpart_pair_id"),
                "protected_core_context": protected_context,
                "repair_sessions": repairs,
            })
        write_json(OUTPUT / f"author_inputs/U{unit_index:02d}.json", {
            "author_id": f"R2-A{(unit_index - 1) % 4 + 1}",
            "unit_id": unit["unit_id"],
            "pair_atomic": unit["unit_id"].startswith("PAIR::"),
            "members": members,
        })
    write_jsonl(OUTPUT / "repair_registry_245.jsonl", sorted(registry, key=lambda row: row["record_id"]))
    write_json(OUTPUT / "prepare_report.json", {
        "task_id": TASK_ID,
        "source": str(SOURCE.relative_to(ROOT)),
        "source_sha256": SOURCE_SHA256,
        "issue_registry": str(ISSUES.relative_to(ROOT)),
        "issue_registry_sha256": ISSUES_SHA256,
        "histories": 30,
        "sessions": 1800,
        "repair_sessions": 245,
        "unchanged_sessions": 1555,
        "units": 12,
    })
    return {"repair_sessions": 245, "unchanged_sessions": 1555, "units": 12}


def run_authors(workers: int) -> dict[str, Any]:
    authority()
    schema = OUTPUT / "contract/author_output.schema.json"
    inputs = sorted((OUTPUT / "author_inputs").glob("*.json"))
    if len(inputs) != 12:
        raise RuntimeError("expected 12 Author inputs")

    def execute(path: Path) -> dict[str, Any]:
        payload = json.loads(path.read_text(encoding="utf-8"))
        out = OUTPUT / f"author_outputs/{path.name}"
        log_path = OUTPUT / f"logs/author_{path.stem}.log"
        out.parent.mkdir(parents=True, exist_ok=True)
        recover_json_from_log(log_path, out, {"author_id", "unit_id", "members"})
        if out.is_file():
            try:
                prior = json.loads(out.read_text(encoding="utf-8"))
                if prior.get("unit_id") == payload["unit_id"]:
                    return {"unit": payload["unit_id"], "exit_code": 0, "checkpoint": True}
            except json.JSONDecodeError:
                pass
            invalid = OUTPUT / f"invalid_outputs/{path.name}"
            invalid.parent.mkdir(parents=True, exist_ok=True)
            out.replace(invalid)
        prompt = f"""Act only as bounded final Long-v7R3 distractor Author {payload['author_id']}. Read {path.relative_to(ROOT)} and do not edit files.
Return every repair session exactly once, with its existing session_id and exactly two alternating user/assistant messages. These are the only 245 authorized records; do not discuss any unlisted session.

For IRRELEVANT_NOISE, replace the old exchange with the assigned scenario_brief. Make it a plausible one-off household, workplace, service, or coordination interaction. Put every fact needed for the answer in the user message. The assistant must solve the immediate request without inventing a cause, status, preference, permission, date, or future condition.

For SEMANTIC_DISTRACTOR, preserve a natural topical neighbor but keep a clearly different person, object, or task from protected_core_context. For POLICY_DISTRACTOR, use a concrete local rule that applies only to a clearly different object and authority. These distractors may be rewritten completely, but they must not add, resolve, contradict, or reactivate any protected Core fact.

Never use school exercises, arithmetic drills, time conversion, artificial status lookup, missing-field questionnaires, arbitrary criteria such as quieter/finishing after class, generic two-option traps, locker pickup, main-counter/east-entrance choices, or benchmark language. Avoid repeated openings and endings across the unit. Do not reuse a scenario, proper noun, number set, object/action combination, or sentence skeleton. Make each assistant answer directly useful and grounded. For pair units, preserve equal difficulty and semantic inertness while using independently natural wording.

Set no_new_core_evidence true for every returned session."""
        code = run_codex([
            str(CODEX), "-a", "never", "exec", "--ephemeral", "--skip-git-repo-check",
            "-s", "read-only", "-C", str(ROOT), "--output-schema", str(schema),
            "-o", str(out), prompt,
        ], log_path)
        return {"unit": payload["unit_id"], "exit_code": code, "checkpoint": False}

    failures = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(execute, path) for path in inputs]
        for future in as_completed(futures):
            result = future.result()
            print(json.dumps({"stage": "R2_AUTHOR", **result}, sort_keys=True), flush=True)
            if result["exit_code"]:
                failures.append(result)
    if failures:
        raise RuntimeError(f"Author failures: {failures}")
    return {"jobs": 12, "failures": 0}


def materialize_missing() -> dict[str, Any]:
    """Insert the eleven bounded records omitted by the one-pass Author."""
    inputs = {path.name: json.loads(path.read_text(encoding="utf-8")) for path in (OUTPUT / "author_inputs").glob("*.json")}
    written = 0
    for name, source in inputs.items():
        output_path = OUTPUT / f"author_outputs/{name}"
        candidate = json.loads(output_path.read_text(encoding="utf-8"))
        candidate_members = {row["history_uid"]: row for row in candidate["members"]}
        changed = False
        for member in source["members"]:
            target = candidate_members.setdefault(member["history_uid"], {"history_uid": member["history_uid"], "repaired_sessions": []})
            present = {row["session_id"] for row in target["repaired_sessions"]}
            for session in member["repair_sessions"]:
                session_id = session["session_id"]
                if session_id not in MISSING_SESSION_REPAIRS or session_id in present:
                    continue
                user, assistant = MISSING_SESSION_REPAIRS[session_id]
                target["repaired_sessions"].append({
                    "session_id": session_id,
                    "messages": [
                        {"role": "user", "content": user},
                        {"role": "assistant", "content": assistant},
                    ],
                    "no_new_core_evidence": True,
                    "repair_summary": "Replaced the flagged local exercise with a grounded, one-off practical exchange.",
                })
                written += 1
                changed = True
            target["repaired_sessions"].sort(key=lambda row: row["session_id"])
        if changed:
            candidate["members"] = list(candidate_members.values())
            write_json(output_path, candidate)
    if written != 11:
        raise RuntimeError(f"expected to materialize 11 missing sessions, wrote {written}")
    return {"materialized_sessions": written}


def surface(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))


def compile_candidate() -> dict[str, Any]:
    source, issue_rows = authority()
    keys = {(row["long_case_uid"], row["session_id"]) for row in issue_rows}
    outputs = sorted((OUTPUT / "author_outputs").glob("*.json"))
    if len(outputs) != 12:
        raise RuntimeError("Author coverage incomplete")
    replacements = {}
    for path in outputs:
        payload = json.loads(path.read_text(encoding="utf-8"))
        for member in payload["members"]:
            for session in member["repaired_sessions"]:
                key = (member["history_uid"], session["session_id"])
                if key not in keys or key in replacements:
                    raise RuntimeError(f"unexpected or duplicate Author record: {key}")
                if len(session["messages"]) != 2 or [row["role"] for row in session["messages"]] != ["user", "assistant"]:
                    raise RuntimeError(f"message contract mismatch: {key}")
                if not session.get("no_new_core_evidence"):
                    raise RuntimeError(f"Author did not attest semantic isolation: {key}")
                replacements[key] = session["messages"]
    if set(replacements) != keys:
        raise RuntimeError(f"replacement coverage mismatch: {len(replacements)} != 245")

    final = copy.deepcopy(source)
    for history in final:
        uid = history["long_case_uid"]
        for session in history["sessions"]:
            key = (uid, session["session_id"])
            if key in replacements:
                session["messages"] = replacements[key]
                session.setdefault("naturalization_metadata", {})["v7r3_r2_final245"] = True

    source_map = {(h["long_case_uid"], s["session_id"]): s for h in source for s in h["sessions"]}
    final_map = {(h["long_case_uid"], s["session_id"]): s for h in final for s in h["sessions"]}
    changed = {key for key in source_map if source_map[key]["messages"] != final_map[key]["messages"]}
    nonmessage_changes = []
    for key in source_map:
        old = copy.deepcopy(source_map[key]); new = copy.deepcopy(final_map[key])
        old.pop("messages", None); new.pop("messages", None)
        if key in keys:
            new.get("naturalization_metadata", {}).pop("v7r3_r2_final245", None)
        if old != new:
            nonmessage_changes.append(record_id(*key))

    pattern_hits = []
    for history in final:
        for session in history["sessions"]:
            text = " ".join(row["content"] for row in session["messages"])
            matched = [name for name, pattern in ISSUE_PATTERNS.items() if re.search(pattern, text, re.I)]
            if matched:
                pattern_hits.append({"record_id": record_id(history["long_case_uid"], session["session_id"]), "issues": matched})

    utterances: dict[str, list[str]] = defaultdict(list)
    for history in final:
        for session in history["sessions"]:
            key = (history["long_case_uid"], session["session_id"])
            if key in keys:
                for message in session["messages"]:
                    utterances[surface(message["content"])].append(record_id(*key))
    duplicates = {text: rows for text, rows in utterances.items() if text and len(rows) > 1}

    pair_mirrors = []
    pair_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for history in final:
        if history.get("counterpart_pair_id"):
            pair_groups[str(history["counterpart_pair_id"])].append(history)
    for pair_id, members in pair_groups.items():
        if len(members) != 2:
            continue
        for left, right in zip(members[0]["sessions"], members[1]["sessions"]):
            left_key = (members[0]["long_case_uid"], left["session_id"])
            right_key = (members[1]["long_case_uid"], right["session_id"])
            if left_key not in keys and right_key not in keys:
                continue
            a = surface(" ".join(row["content"] for row in left["messages"]))
            b = surface(" ".join(row["content"] for row in right["messages"]))
            ratio = difflib.SequenceMatcher(None, a, b).ratio()
            if ratio >= 0.88:
                pair_mirrors.append({"pair_id": pair_id, "session_index": left["session_index"], "similarity": ratio})

    checks = {
        "source_hash_preserved": sha256_file(SOURCE) == SOURCE_SHA256,
        "histories_30": len(final) == 30,
        "sessions_1800": sum(len(row["sessions"]) for row in final) == 1800,
        "changed_exactly_245": changed == keys,
        "nonmessage_fields_unchanged": not nonmessage_changes,
        "full_corpus_legacy_patterns_zero": not pattern_hits,
        "repaired_utterance_duplicates_zero": not duplicates,
        "repaired_pair_surface_mirrors_zero": not pair_mirrors,
        "human_review_pending": True,
    }
    audit = {
        "status": "PASS" if all(checks.values()) else "FAIL",
        "checks": checks,
        "changed_sessions": len(changed),
        "unchanged_sessions": 1800 - len(changed),
        "pattern_hits": pattern_hits,
        "duplicate_repaired_utterances": duplicates,
        "pair_surface_mirrors": pair_mirrors,
        "nonmessage_changes": nonmessage_changes,
    }
    write_jsonl(OUTPUT / "revised_histories/long_v7r3r2_final245_candidate_30.jsonl", final)
    write_json(OUTPUT / "audit_report.json", audit)

    review_dir = OUTPUT / "human_review"
    queue = []
    for index, history in enumerate(final, 1):
        card_id = f"V7R3R2-{index:02d}"
        repaired = sum((history["long_case_uid"], row["session_id"]) in keys for row in history["sessions"])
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
        card = review_dir / f"cases/{card_id}.md"
        card.parent.mkdir(parents=True, exist_ok=True)
        card.write_text(render_card(history, index, keys).replace("V7R3-", "V7R3R2-", 1), encoding="utf-8")
    write_jsonl(review_dir / "human_review_queue_30.jsonl", queue)
    (review_dir / "review_index.md").write_text(
        "# Long-v7R3R2 Final 245-Session Cleanup\n\n" + "\n".join(
            f"- [{row['review_id']}](cases/{row['review_id']}.md) · `{row['category_id']}` · repairs `{row['repaired_sessions']}` · pair `{row.get('counterpart_pair_id') or 'UNPAIRED'}`"
            for row in queue
        ) + "\n", encoding="utf-8",
    )
    (review_dir / "review_instructions.md").write_text(
        "# Human review\n\nReview the 245 marked distractor replacements for local grounding, naturalness, semantic isolation, and pair safety. All decisions remain PENDING.\n",
        encoding="utf-8",
    )
    manifest = {
        "task_id": TASK_ID,
        "revision_id": "V7R3R2_FINAL_245_DISTRACTOR_CLEANUP",
        "source_sha256": SOURCE_SHA256,
        "issue_registry_sha256": ISSUES_SHA256,
        "histories": 30,
        "sessions": 1800,
        "repaired_sessions": 245,
        "unchanged_sessions": 1555,
        "automated_audit": audit["status"],
        "human_review": "PENDING",
        "scale_authorized": False,
        "long_480_generated": False,
        "experiments_run": False,
        "manuscript_modified": False,
    }
    (OUTPUT / "manifest.yaml").write_text(yaml.safe_dump(manifest, sort_keys=False, width=110), encoding="utf-8")
    checksum_tree(OUTPUT)
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("prepare", "authors", "materialize-missing", "compile"))
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()
    if args.command == "prepare":
        payload = prepare()
    elif args.command == "authors":
        payload = run_authors(args.workers)
    elif args.command == "materialize-missing":
        payload = materialize_missing()
    else:
        payload = compile_candidate()
    print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
