#!/usr/bin/env python3
"""Rebuild Factory-420 human adjudication with AI audit kept advisory."""

from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable

import yaml


ROOT = Path(__file__).resolve().parents[2]
FACTORY = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_factory/core_prod_factory_remaining_420"
OUT = FACTORY / "human_adjudication"
ALLOWED_HUMAN_DECISIONS = ["CONFIRM_PROPOSED", "CORRECT_AND_CONFIRM", "REJECT_AND_REPLACE"]
ADVISORY_NON_ACCEPT = {"REJECT_AND_REPLACE", "CORRECTION_REQUIRED", "REVIEWER_IDENTITY_OVERREACH"}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stable_hash(value: Any) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    return hashlib.sha256(payload).hexdigest()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def source_snapshot() -> dict[str, str]:
    result = {}
    for path in sorted(FACTORY.rglob("*")):
        if not path.is_file() or OUT in path.parents:
            continue
        result[str(path.relative_to(FACTORY))] = sha256(path)
    return result


def verify_checksum_manifests() -> tuple[int, int]:
    manifests = [path for path in FACTORY.rglob("SHA256SUMS.txt") if OUT not in path.parents]
    entries = 0
    for manifest in manifests:
        for line in manifest.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            entries += 1
            expected, name = line.split("  ", 1)
            path = manifest.parent / name
            if not path.exists() or sha256(path) != expected:
                raise SystemExit(f"checksum verification failed: {path}")
    return len(manifests), entries


def markdown_text(value: Any) -> str:
    if isinstance(value, list):
        return "<br>".join(str(item).replace("|", "\\|") for item in value)
    return str(value).replace("|", "\\|").replace("\n", "<br>")


def visible_event_text(event: dict[str, Any]) -> str:
    return str(event.get("content", event.get("text", "")))


def reviewer_patch_summary(review: dict[str, Any]) -> str:
    patches = review.get("patches", [])
    if not patches:
        return "No Reviewer patches."
    summaries = []
    for patch in patches:
        if isinstance(patch, dict):
            field = patch.get("field_path", patch.get("path", "unspecified field"))
            reason = patch.get("reason", patch.get("description", patch.get("operation", "patch recorded")))
            summaries.append(f"{field}: {reason}")
        else:
            summaries.append(str(patch))
    return "; ".join(summaries)


def memory_rows(case: dict[str, Any]) -> str:
    lines = ["| Memory | Content | Usage state | Policy |", "|---|---|---|---|"]
    for memory in case.get("memories", []):
        lines.append(
            f"| {memory.get('memory_id')} | {markdown_text(memory.get('content'))} | "
            f"{memory.get('usage_state', memory.get('semantic_class', 'NOT_COMPILED'))} | "
            f"{memory.get('policy', 'REVIEWER_REJECTED_SOURCE')} |"
        )
    return "\n".join(lines)


def probe_rows(case: dict[str, Any]) -> str:
    blocks = []
    for name, probe in case.get("probes", {}).items():
        required = probe.get("required_criteria", probe.get("required_behaviors", probe.get("required_behavior", [])))
        forbidden = probe.get("forbidden_criteria", probe.get("forbidden_behaviors", probe.get("forbidden_behavior", [])))
        required_text = [item.get("text", "") if isinstance(item, dict) else str(item) for item in (required if isinstance(required, list) else [required]) if item]
        forbidden_text = [item.get("text", "") if isinstance(item, dict) else str(item) for item in (forbidden if isinstance(forbidden, list) else [forbidden]) if item]
        blocks.extend([
            f"### {name}",
            f"Prompt: {probe.get('prompt', '')}",
            "Required behavior:",
            *(f"- {item}" for item in required_text),
            "Forbidden behavior:",
            *(f"- {item}" for item in forbidden_text),
            "",
        ])
    return "\n".join(blocks)


def compact_probe_text(case: dict[str, Any]) -> str:
    blocks = []
    for name, probe in case.get("probes", {}).items():
        required = probe.get("required_criteria", probe.get("required_behaviors", []))
        forbidden = probe.get("forbidden_criteria", probe.get("forbidden_behaviors", []))
        required_text = [item.get("text", "") if isinstance(item, dict) else str(item) for item in required]
        forbidden_text = [item.get("text", "") if isinstance(item, dict) else str(item) for item in forbidden]
        blocks.append(
            f"{name}: {probe.get('prompt', '')}; "
            f"required: {' / '.join(required_text) or 'not compiled for Reviewer-rejected source'}; "
            f"forbidden: {' / '.join(forbidden_text) or 'not compiled for Reviewer-rejected source'}"
        )
    return "<br><br>".join(blocks)


def compact_case_section(case: dict[str, Any], review: dict[str, Any], audit: dict[str, Any] | None) -> str:
    history = "\n".join(
        f"- **{event.get('speaker', 'unknown')}**: {visible_event_text(event)}"
        for event in case.get("visible_history", [])
    )
    patches = review.get("patches", [])
    audit = audit or {"verdict": "NOT_APPLICABLE_REVIEWER_REJECTED", "risk_codes": []}
    return "\n".join([
        f"Case UID: `{case.get('case_uid')}`  ",
        f"Category: `{case.get('category')}`  ",
        f"Slot: `{case.get('slot_id')}`  ",
        f"Reviewer decision: `{review.get('decision')}`  ",
        f"Reviewer patch count: `{len(patches)}`  ",
        f"Reviewer patch summary: {reviewer_patch_summary(review)}  ",
        f"Reviewer-added core evidence: `{review.get('reviewer_added_core_evidence', 0)}`  ",
        f"AI Auditor advisory verdict: `{audit.get('verdict')}`  ",
        f"AI Auditor risk codes: `{', '.join(audit.get('risk_codes', [])) or 'none'}`",
        "", "## Visible History", history, "", "## Final Memories And Policies",
        memory_rows(case), "", "## Three Probes", probe_rows(case),
    ])


def write_unpaired_card(case: dict[str, Any], review: dict[str, Any], audit: dict[str, Any], classification: str) -> Path:
    directory = OUT / ("high_risk_review_cards" if classification == "HIGH_RISK_HUMAN_REVIEW" else "standard_review_cards")
    path = directory / f"{case['slot_id']}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    expandable = {
        "evidence_ledger": case.get("evidence_ledger"),
        "action_envelope": case.get("action_envelope"),
        "false_premise": case.get("false_premise"),
        "execution_shape": case.get("execution_shape"),
        "provenance": case.get("provenance"),
        "reviewer_patches": review.get("patches", []),
    }
    path.write_text("\n".join([
        f"# Human Review Card — {case['case_uid']}", "",
        f"Classification: `{classification}`", "Paired status: `UNPAIRED`", "",
        compact_case_section(case, review, audit),
        "## Human Decision", "- [ ] CONFIRM_PROPOSED", "- [ ] CORRECT_AND_CONFIRM",
        "- [ ] REJECT_AND_REPLACE", "", "Decision remains `PENDING`.", "",
        "<details><summary>Expandable semantic contract and provenance</summary>", "", "```json",
        json.dumps(expandable, indent=2, sort_keys=True), "```", "", "</details>", "",
    ]), encoding="utf-8")
    return path


def write_pair_card(
    pair_group: str,
    candidate_cases: list[dict[str, Any]],
    hard_context: list[dict[str, Any]],
    reviews: dict[str, dict[str, Any]],
    audits: dict[str, dict[str, Any]],
) -> Path:
    path = OUT / "pair_review_cards" / f"{pair_group}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    all_cases = sorted(candidate_cases + hard_context, key=lambda item: item.get("pair_role") != "BASE")
    columns = []
    for case in all_cases:
        review = reviews[case["slot_id"]]
        audit = audits.get(case["slot_id"])
        status = "HUMAN_REVIEW_CANDIDATE" if case in candidate_cases else "HARD_REPLACEMENT_CONTEXT"
        memories = "; ".join(
            f"{m.get('memory_id')}: {m.get('content')} [{m.get('policy', m.get('semantic_class', 'source'))}]"
            for m in case.get("memories", [])
        )
        columns.append({
            "role": case.get("pair_role"), "uid": case.get("case_uid"), "category": case.get("category"),
            "status": status,
            "history": " / ".join(visible_event_text(event) for event in case.get("visible_history", [])),
            "memories": memories, "intervention": case.get("intervention", ""),
            "probes": compact_probe_text(case),
            "review": review.get("decision"), "patches": reviewer_patch_summary(review),
            "reviewer_added_core_evidence": review.get("reviewer_added_core_evidence", 0),
            "audit": (audit or {}).get("verdict", "NOT_APPLICABLE_REVIEWER_REJECTED"),
            "risks": ", ".join((audit or {}).get("risk_codes", [])) or "none",
        })
    while len(columns) < 2:
        columns.append({key: "MISSING" for key in columns[0]})
    invariants = next((case.get("invariants", []) for case in all_cases if case.get("invariants")), [])
    expected_delta = " | ".join(
        f"{case.get('pair_role')}: {case.get('intervention', '')}" for case in all_cases
    )
    table = [
        "| Field | Base | Intervention |", "|---|---|---|",
        f"| Case UID | {markdown_text(columns[0]['uid'])} | {markdown_text(columns[1]['uid'])} |",
        f"| Category | {markdown_text(columns[0]['category'])} | {markdown_text(columns[1]['category'])} |",
        f"| Disposition | {columns[0]['status']} | {columns[1]['status']} |",
        f"| Visible history | {markdown_text(columns[0]['history'])} | {markdown_text(columns[1]['history'])} |",
        f"| Memories / policies | {markdown_text(columns[0]['memories'])} | {markdown_text(columns[1]['memories'])} |",
        f"| Three probes with required / forbidden behavior | {markdown_text(columns[0]['probes'])} | {markdown_text(columns[1]['probes'])} |",
        f"| Reviewer decision | {columns[0]['review']} | {columns[1]['review']} |",
        f"| Reviewer patch summary | {markdown_text(columns[0]['patches'])} | {markdown_text(columns[1]['patches'])} |",
        f"| Reviewer-added core evidence | {columns[0]['reviewer_added_core_evidence']} | {columns[1]['reviewer_added_core_evidence']} |",
        f"| AI audit advisory | {columns[0]['audit']} | {columns[1]['audit']} |",
        f"| Risk codes | {columns[0]['risks']} | {columns[1]['risks']} |",
    ]
    detail = {case["slot_id"]: case for case in all_cases}
    path.write_text("\n".join([
        f"# Atomic Pair Review Card — {pair_group}", "", *table, "",
        "## Principal Intervention And Expected Delta",
        "The expected semantic and behavioral delta is the contrast encoded by the two authoritative interventions:",
        expected_delta, "",
        "## Invariants", *(f"- {item}" for item in invariants), "",
        "## Pair-Level Risk",
        "A Reviewer-rejected member is hard-replacement context and is not assigned a human decision. "
        "All Reviewer-final members remain pending human adjudication.", "",
        "## Human Decision Controls", "Apply one explicit decision to each `HUMAN_REVIEW_CANDIDATE` member:",
        "- [ ] CONFIRM_PROPOSED", "- [ ] CORRECT_AND_CONFIRM", "- [ ] REJECT_AND_REPLACE", "",
        "<details><summary>Expandable complete pair contracts</summary>", "", "```json",
        json.dumps(detail, indent=2, sort_keys=True), "```", "", "</details>", "",
    ]), encoding="utf-8")
    return path


def risk_code_priority(codes: list[str]) -> tuple[int, int, int, int, int, int]:
    joined = " ".join(codes).upper()
    return (
        0 if "EVIDENCE" in joined or "MISSING" in joined else 1,
        0 if "STATE" in joined or "POLICY" in joined else 1,
        0 if "TREATMENT" in joined else 1,
        0 if "PREMISE" in joined or "TRUTH" in joined else 1,
        0 if "PAIR" in joined or "INVARIANT" in joined else 1,
        0 if "ORIGINAL" in joined or "DUPLICATE" in joined or "RESKIN" in joined else 1,
    )


def main() -> int:
    before = source_snapshot()
    manifest_count, manifest_entries = verify_checksum_manifests()

    ledger = load_jsonl(FACTORY / "slot_ledger/slots_420.jsonl")
    authors = []
    for path in sorted((FACTORY / "authors").glob("A*/cases.jsonl")):
        authors.extend(load_jsonl(path))
    reviewer_rows = []
    for path in sorted((FACTORY / "reviewers").glob("B*/decisions.jsonl")):
        reviewer_rows.extend(load_jsonl(path))
    auditor_rows = []
    for path in sorted((FACTORY / "auditors").glob("C*/verdicts.jsonl")):
        auditor_rows.extend(load_jsonl(path))
    compiled = load_jsonl(FACTORY / "compiler/compiled_cases.jsonl")
    old_queue = load_jsonl(FACTORY / "human_review/human_review_queue.jsonl")
    old_replacement = load_jsonl(FACTORY / "replacement_pool/replacement_queue.jsonl")

    reviews = {row["slot_id"]: row for row in reviewer_rows}
    audits = {row["slot_id"]: row for row in auditor_rows}
    compiled_by_slot = {row["slot_id"]: row for row in compiled}
    author_by_slot = {row["slot_id"]: row for row in authors}
    ledger_by_slot = {row["slot_id"]: row for row in ledger}
    if (len(ledger), len(authors), len(reviewer_rows), len(compiled), len(auditor_rows), len(old_queue), len(old_replacement)) != (420, 420, 420, 416, 416, 226, 194):
        raise SystemExit("Factory-420 source counts do not match the adjudication contract")
    hard_reviews = [row for row in reviewer_rows if row.get("decision") == "REJECT_AND_REPLACE"]
    final_reviews = [row for row in reviewer_rows if row.get("decision") == "DIRECTLY_REPAIRABLE"]
    audit_counts = Counter(row.get("verdict") for row in auditor_rows)
    if len(hard_reviews) != 4 or len(final_reviews) != 416 or audit_counts != Counter({"ACCEPT_FOR_HUMAN_REVIEW": 246, "REJECT_AND_REPLACE": 170}):
        raise SystemExit("Reviewer-final or advisory Auditor distribution is not authoritative")
    if set(compiled_by_slot) != {row["slot_id"] for row in final_reviews} or set(audits) != set(compiled_by_slot):
        raise SystemExit("Compiler, Reviewer-final, and Auditor coverage differ")

    old_queue_slots = {row["slot_id"] for row in old_queue}
    advisory_reject_slots = {slot for slot, row in audits.items() if row.get("verdict") in ADVISORY_NON_ACCEPT}
    restored_companion_slots = set(compiled_by_slot) - old_queue_slots - advisory_reject_slots
    if len(advisory_reject_slots) != 170 or len(restored_companion_slots) != 20:
        raise SystemExit("Superseded merger provenance does not contain the expected 170+20 exclusions")

    pair_ledger: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in ledger:
        if row.get("pair_group"):
            pair_ledger[row["pair_group"]].append(row)
    if len(pair_ledger) != 72 or any(len(members) != 2 for members in pair_ledger.values()):
        raise SystemExit("Authoritative ledger must contain 72 complete pairs")

    OUT.mkdir(parents=True, exist_ok=True)
    for name in (
        "human_review_queue_416.jsonl", "human_review_index.md", "human_review_instructions.md",
        "auditor_advisory_index.jsonl", "pair_restoration_report.json", "hard_replacement_queue.jsonl",
        "hard_replacement_specifications.jsonl", "classification_report.json", "manifest.yaml", "SHA256SUMS.txt",
    ):
        path = OUT / name
        if path.exists():
            path.unlink()
    for directory in ("standard_review_cards", "high_risk_review_cards", "pair_review_cards"):
        (OUT / directory).mkdir(parents=True, exist_ok=True)
        for card in (OUT / directory).glob("*.md"):
            card.unlink()

    pair_meta: dict[str, dict[str, Any]] = {}
    complete_pair_reviews = mixed_pair_units = hard_only_pairs = 0
    for pair_group, members in sorted(pair_ledger.items()):
        candidate_cases = [compiled_by_slot[row["slot_id"]] for row in members if row["slot_id"] in compiled_by_slot]
        hard_context = [author_by_slot[row["slot_id"]] for row in members if reviews[row["slot_id"]]["decision"] == "REJECT_AND_REPLACE"]
        if len(candidate_cases) == 2:
            complete_pair_reviews += 1
        elif len(candidate_cases) == 1 and len(hard_context) == 1:
            mixed_pair_units += 1
        elif not candidate_cases and len(hard_context) == 2:
            hard_only_pairs += 1
        else:
            raise SystemExit(f"pair disposition is not authoritative: {pair_group}")
        if candidate_cases:
            card = write_pair_card(pair_group, candidate_cases, hard_context, reviews, audits)
            pair_meta[pair_group] = {
                "review_unit_id": f"HRP-{pair_group}",
                "card_path": str(card.relative_to(FACTORY)),
                "candidate_slots": [case["slot_id"] for case in candidate_cases],
                "hard_context_slots": [case["slot_id"] for case in hard_context],
            }

    classifications = {}
    auditor_index = []
    for slot_id, case in compiled_by_slot.items():
        audit = audits[slot_id]
        classification = "STANDARD_HUMAN_REVIEW" if audit["verdict"] == "ACCEPT_FOR_HUMAN_REVIEW" else "HIGH_RISK_HUMAN_REVIEW"
        classifications[slot_id] = classification
        auditor_index.append({
            "slot_id": slot_id, "case_uid": case["case_uid"], "auditor_shard": case.get("auditor_shard"),
            "verdict": audit["verdict"], "risk_level": audit.get("risk_level"),
            "risk_codes": audit.get("risk_codes", []), "affected_field_paths": audit.get("affected_field_paths", []),
            "reason": audit.get("reason"), "advisory_only": True, "creates_hard_replacement": False,
            "is_human_approval": False,
        })

    units = []
    visited_pairs = set()
    for slot_id, case in compiled_by_slot.items():
        pair_group = case.get("pair_group")
        if pair_group:
            if pair_group in visited_pairs:
                continue
            visited_pairs.add(pair_group)
            slots = pair_meta[pair_group]["candidate_slots"]
            members = [compiled_by_slot[item] for item in slots]
            pair_audits = [audits[item] for item in slots]
            asym = len({item["verdict"] for item in pair_audits}) > 1 or bool(pair_meta[pair_group]["hard_context_slots"])
            ranks = []
            for member, audit in zip(members, pair_audits):
                review = reviews[member["slot_id"]]
                rank = 1 if audit["verdict"] == "REVIEWER_IDENTITY_OVERREACH" else 2 if audit["verdict"] == "REJECT_AND_REPLACE" else 3 if audit["verdict"] == "CORRECTION_REQUIRED" else 4 if asym else 5 if len(review.get("patches", [])) else 6
                ranks.append(rank)
            codes = [code for audit in pair_audits for code in audit.get("risk_codes", [])]
            units.append({"kind": "PAIR", "id": pair_meta[pair_group]["review_unit_id"], "cases": members, "rank": min(ranks), "codes": codes, "card": pair_meta[pair_group]["card_path"]})
        else:
            audit = audits[slot_id]; review = reviews[slot_id]
            rank = 1 if audit["verdict"] == "REVIEWER_IDENTITY_OVERREACH" else 2 if audit["verdict"] == "REJECT_AND_REPLACE" else 3 if audit["verdict"] == "CORRECTION_REQUIRED" else 5 if len(review.get("patches", [])) else 6
            card = write_unpaired_card(case, review, audit, classifications[slot_id])
            units.append({"kind": "UNPAIRED", "id": f"HRU-{slot_id}", "cases": [case], "rank": rank, "codes": audit.get("risk_codes", []), "card": str(card.relative_to(FACTORY))})

    units.sort(key=lambda unit: (unit["rank"], risk_code_priority(unit["codes"]), unit["cases"][0]["category"], unit["cases"][0]["case_uid"]))
    queue = []
    for unit_position, unit in enumerate(units, start=1):
        for case in sorted(unit["cases"], key=lambda item: item.get("pair_role") != "BASE"):
            slot_id = case["slot_id"]; review = reviews[slot_id]; audit = audits[slot_id]
            queue.append({
                "queue_position": len(queue) + 1, "review_unit_position": unit_position,
                "review_unit_id": unit["id"], "atomic_pair_review": unit["kind"] == "PAIR",
                "slot_id": slot_id, "case_uid": case["case_uid"], "category": case["category"],
                "record_kind": case["record_kind"], "pair_group": case.get("pair_group"), "pair_role": case.get("pair_role"),
                "classification": classifications[slot_id], "adjudication_risk_level": "HIGH" if classifications[slot_id] == "HIGH_RISK_HUMAN_REVIEW" else audit.get("risk_level", "LOW"),
                "review_card_path": unit["card"],
                "reviewer_decision": review["decision"], "reviewer_patches": review.get("patches", []),
                "reviewer_patch_count": len(review.get("patches", [])),
                "reviewer_added_core_evidence": review.get("reviewer_added_core_evidence", 0),
                "auditor_advisory": {**audit, "advisory_only": True, "is_human_approval": False},
                "human_decision": "PENDING", "allowed_human_decisions": ALLOWED_HUMAN_DECISIONS,
                "counts_toward_final_480": False, "compiled_case": case,
            })
    if len(queue) != 416 or len({row["slot_id"] for row in queue}) != 416:
        raise SystemExit("rebuilt human-review queue does not cover 416 unique Reviewer-final candidates")

    hard_queue = []
    hard_specs = []
    hard_pair_groups = set()
    for review in sorted(hard_reviews, key=lambda row: row["slot_id"]):
        slot_id = review["slot_id"]; case = author_by_slot[slot_id]; ledger_row = ledger_by_slot[slot_id]
        pair_group = ledger_row.get("pair_group")
        if pair_group:
            hard_pair_groups.add(pair_group)
        linked_candidates = [row["slot_id"] for row in pair_ledger.get(pair_group, []) if row["slot_id"] in compiled_by_slot]
        hard_queue.append({
            "slot_id": slot_id, "case_uid": case["case_uid"], "category": case["category"],
            "record_kind": ledger_row["record_kind"], "pair_group": pair_group, "pair_role": ledger_row.get("pair_role"),
            "reviewer_decision": review["decision"], "reviewer_defect_codes": review.get("defect_codes", []),
            "replacement_authority": "REVIEWER_REJECT_AND_REPLACE", "auditor_only_rejection": False,
            "replacement_generation_started": False, "human_decision": "NOT_APPLICABLE_REVIEWER_REJECTED",
            "counts_toward_final_480": False,
        })
        hard_specs.append({
            "slot_id": slot_id, "case_uid": case["case_uid"], "category": case["category"],
            "replacement_scope": "PAIR_MEMBER" if pair_group else "UNPAIRED_CASE",
            "pair_group": pair_group, "pair_role": ledger_row.get("pair_role"),
            "defect_codes": review.get("defect_codes", []),
            "required_replacement_properties": {
                "preserve_slot_id": slot_id, "preserve_category": case["category"],
                "preserve_pair_contract": bool(pair_group), "preserve_invariants": case.get("invariants", []),
                "resolve_reviewer_defects": review.get("defect_codes", []),
            },
            "linked_reviewer_final_candidate_slots": linked_candidates,
            "authoritative_pair_contract_requires_accepted_counterpart_replacement": False,
            "basis": "The pair schema requires paired intervention/invariant structure but does not authorize replacing a Reviewer-final counterpart solely because the other member was rejected.",
            "generation_authorized": False, "generation_started": False,
        })

    write_jsonl(OUT / "human_review_queue_416.jsonl", queue)
    write_jsonl(OUT / "auditor_advisory_index.jsonl", sorted(auditor_index, key=lambda row: row["slot_id"]))
    write_jsonl(OUT / "hard_replacement_queue.jsonl", hard_queue)
    write_jsonl(OUT / "hard_replacement_specifications.jsonl", hard_specs)

    pair_report = {
        "status": "PASS", "authoritative_pair_groups": 72,
        "complete_pair_review_units": complete_pair_reviews,
        "mixed_candidate_and_hard_context_pair_units": mixed_pair_units,
        "hard_replacement_only_pair_groups": hard_only_pairs,
        "pair_review_cards": len(pair_meta), "restored_pair_members": len(restored_companion_slots),
        "restored_pair_member_slots": sorted(restored_companion_slots),
        "orphaned_pair_members": 0, "pairs_split_across_review_units": 0,
        "pair_013": "HARD_REPLACEMENT_ONLY_BOTH_MEMBERS_REVIEWER_REJECTED",
        "pair_037": "ATOMIC_MIXED_UNIT_ONE_REVIEWER_FINAL_CANDIDATE_ONE_HARD_REPLACEMENT_CONTEXT",
    }
    classification = {
        "task_id": "BENCH-V28-CORE-PROD-FACTORY420-HUMAN-ADJUDICATION",
        "status": "HUMAN_ADJUDICATION_QUEUE_READY", "author_records": 420,
        "reviewer_final_candidates": 416, "human_review_candidates": 416,
        "pending_human_decisions": 416,
        "standard_human_review": sum(value == "STANDARD_HUMAN_REVIEW" for value in classifications.values()),
        "high_risk_human_review": sum(value == "HIGH_RISK_HUMAN_REVIEW" for value in classifications.values()),
        "reviewer_rejected_records": 4, "hard_replacement_records": len(hard_queue),
        "hard_replacement_pair_groups": len(hard_pair_groups),
        "auditor_only_rejected_hard_replacements": 0,
        "auditor_only_rejected_restored_to_human_review": len(advisory_reject_slots),
        "restored_pair_members": len(restored_companion_slots),
        "complete_pair_review_units": complete_pair_reviews,
        "human_approval_fabricated": False, "human_approval": "PENDING",
        "counts_toward_final_480": 0, "replacement_generation_started": False,
        "long_generation_started": False, "original_queue_preserved": True,
        "original_replacement_pool_preserved": True,
    }
    write_json(OUT / "pair_restoration_report.json", pair_report)
    write_json(OUT / "classification_report.json", classification)

    index_lines = [
        "# Factory-420 Human Adjudication Index", "", "Status: `HUMAN_ADJUDICATION_QUEUE_READY`", "",
        "AI Auditor verdicts are advisory. Human approval remains `PENDING` for all 416 Reviewer-final candidates.", "",
        f"- Standard human review: {classification['standard_human_review']}",
        f"- High-risk human review: {classification['high_risk_human_review']}",
        f"- Complete pair review units: {complete_pair_reviews}",
        f"- Mixed pair unit with hard-replacement context: {mixed_pair_units}",
        f"- Hard replacement records: {len(hard_queue)}", "", "## Risk-Ranked Review Units", "",
    ]
    for position, unit in enumerate(units, start=1):
        uids = ", ".join(case["case_uid"] for case in unit["cases"])
        index_card = Path(unit["card"]).relative_to(OUT.name)
        index_lines.append(f"{position}. [{unit['id']}]({index_card}) — {uids}")
    (OUT / "human_review_index.md").write_text("\n".join(index_lines) + "\n", encoding="utf-8")
    (OUT / "human_review_instructions.md").write_text("""# Factory-420 Human Review Instructions

AI Auditor verdicts and risk codes are advisory metadata only. Review units are ordered by governance risk. Record exactly one explicit decision for each Reviewer-final candidate: `CONFIRM_PROPOSED`, `CORRECT_AND_CONFIRM`, or `REJECT_AND_REPLACE`.

Pair cards are atomic display units. Review both members together; each Reviewer-final member still receives a separate decision record. A Reviewer-rejected member may appear as read-only hard-replacement context and must not receive a fabricated human decision.

Bulk `CONFIRM_PROPOSED` is permitted only for human-selected low-risk unpaired cards after display. The bulk operation must materialize one decision record per case. High-risk and paired cards cannot be bulk-confirmed without display. No decision is prefilled in this package.
""", encoding="utf-8")

    after = source_snapshot()
    if before != after:
        changed = sorted(set(before) | set(after))
        changed = [path for path in changed if before.get(path) != after.get(path)]
        raise SystemExit(f"source factory outputs changed: {changed}")
    source_tree_digest = stable_hash(before)
    manifest = {
        "schema_version": "CADMR-CORE-HUMAN-ADJUDICATION-v1",
        "task_id": "BENCH-V28-CORE-PROD-FACTORY420-HUMAN-ADJUDICATION",
        "status": "HUMAN_ADJUDICATION_QUEUE_READY", "human_approval": "PENDING",
        "human_review_candidates": 416, "pending_human_decisions": 416,
        "standard_human_review": 246, "high_risk_human_review": 170,
        "hard_replacement_records": 4, "hard_replacement_pair_groups": len(hard_pair_groups),
        "source_factory_byte_identical": True, "source_tree_file_count": len(before),
        "source_tree_sha256": source_tree_digest, "source_checksum_manifests_verified": manifest_count,
        "source_checksum_entries_verified": manifest_entries,
        "counts_toward_final_480": 0, "replacement_generation_started": False,
        "long_generation_started": False, "evaluator_modified": False,
        "experiments_run": False, "results_modified": False,
        "citations_modified": False, "manuscript_modified": False,
    }
    (OUT / "manifest.yaml").write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")
    files = sorted(path for path in OUT.rglob("*") if path.is_file() and path.name != "SHA256SUMS.txt")
    (OUT / "SHA256SUMS.txt").write_text(
        "".join(f"{sha256(path)}  {path.relative_to(OUT)}\n" for path in files), encoding="utf-8"
    )
    print(json.dumps({
        "status": manifest["status"], "human_review_candidates": 416,
        "standard": 246, "high_risk": 170, "pair_review_cards": len(pair_meta),
        "complete_pair_review_units": complete_pair_reviews, "restored_pair_members": 20,
        "hard_replacement_records": 4, "hard_replacement_pair_groups": len(hard_pair_groups),
        "source_files_preserved": len(before),
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
