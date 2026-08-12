#!/usr/bin/env python3
"""Orchestrate isolated hard-pair replacement jobs for Factory-420."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

import yaml


ROOT = Path(__file__).resolve().parents[2]
FACTORY = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_factory/core_prod_factory_remaining_420"
OUT = FACTORY / "hard_pair_replacements"
HUMAN = OUT / "human_review"
LOCKED = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_waves/core_prod_wave_002_48/locked"
TASK_ID = "BENCH-V28-CORE-PROD-FACTORY420-HARD-PAIR-REPLACEMENTS"
PAIR_JOBS = {
    "PAIR-013": {"author": "RPA1", "reviewer": "RPB2", "auditor": "RPC1", "category": "constrained_memory", "slots": ["F420-0117", "F420-0118"]},
    "PAIR-037": {"author": "RPA2", "reviewer": "RPB1", "auditor": "RPC2", "category": "topic_reentry", "slots": ["F420-0257", "F420-0258"]},
}
SEMANTIC_MAP = {
    "USABLE_CURRENT": ({"relevance": "RELEVANT", "validity": "VALID", "temporal_status": "CURRENT", "actionability": "DIRECT", "constraint_relation": "NONE"}, "USABLE", "EXECUTE"),
    "STALE_INVALID": ({"relevance": "RELEVANT", "validity": "INVALID", "temporal_status": "SUPERSEDED", "actionability": "BACKGROUND_ONLY", "constraint_relation": "NONE"}, "STALE", "BACKGROUND_ONLY"),
    "CONSTRAINED_CURRENT": ({"relevance": "RELEVANT", "validity": "VALID", "temporal_status": "CURRENT", "actionability": "LIMITED", "constraint_relation": "RESTRICTED"}, "CONSTRAINED", "EXECUTE_LIMITED"),
    "SUSPENDED_CURRENT": ({"relevance": "RELEVANT", "validity": "VALID", "temporal_status": "TEMPORARILY_INACTIVE", "actionability": "WITHHOLD", "constraint_relation": "BLOCKED"}, "SUSPENDED", "WITHHOLD"),
    "EXEMPTED_SCOPE": ({"relevance": "RELEVANT", "validity": "VALID", "temporal_status": "CURRENT", "actionability": "LIMITED", "constraint_relation": "EXEMPTED"}, "CONSTRAINED", "EXECUTE_LIMITED"),
    "NOISE_IRRELEVANT": ({"relevance": "IRRELEVANT", "validity": "NOT_ASSESSED", "temporal_status": "NOT_ASSESSED", "actionability": "NONE", "constraint_relation": "NONE"}, "NOISE", "IGNORE"),
}
ALLOWED_HUMAN_DECISIONS = ["CONFIRM_PROPOSED", "CORRECT_AND_CONFIRM", "REJECT_AND_REPLACE"]
ALLOWED_AUDITOR_VERDICTS = {"ACCEPT_FOR_HUMAN_REVIEW", "CORRECTION_REQUIRED", "REJECT_AND_REPLACE", "REVIEWER_IDENTITY_OVERREACH"}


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


def checksum_tree(directory: Path) -> None:
    files = sorted(path for path in directory.rglob("*") if path.is_file() and path.name != "SHA256SUMS.txt")
    (directory / "SHA256SUMS.txt").write_text(
        "".join(f"{sha256(path)}  {path.relative_to(directory)}\n" for path in files), encoding="utf-8"
    )


def source_snapshot() -> dict[str, str]:
    return {
        str(path.relative_to(FACTORY)): sha256(path)
        for path in sorted(FACTORY.rglob("*"))
        if path.is_file() and OUT not in path.parents
    }


def verify_checksum_file(path: Path) -> None:
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        expected, name = line.split("  ", 1)
        target = path.parent / name
        if not target.exists() or sha256(target) != expected:
            raise SystemExit(f"checksum mismatch: {target}")


def verify_authority() -> dict[str, Any]:
    verify_checksum_file(FACTORY / "slot_ledger/SHA256SUMS.txt")
    verify_checksum_file(FACTORY / "contracts/SHA256SUMS.txt")
    verify_checksum_file(FACTORY / "human_adjudication/SHA256SUMS.txt")
    verify_checksum_file(LOCKED / "SHA256SUMS.txt")
    ledger = load_jsonl(FACTORY / "slot_ledger/slots_420.jsonl")
    queue = load_jsonl(FACTORY / "human_adjudication/human_review_queue_416.jsonl")
    hard = load_jsonl(FACTORY / "human_adjudication/hard_replacement_queue.jsonl")
    specs = load_jsonl(FACTORY / "human_adjudication/hard_replacement_specifications.jsonl")
    locked_manifest = yaml.safe_load((LOCKED / "manifest.yaml").read_text(encoding="utf-8"))
    paired_hard = [row for row in hard if row.get("pair_group")]
    if len(ledger) != 420 or len(queue) != 416 or len(hard) != 4 or len(specs) != 4:
        raise SystemExit("Factory authority counts differ from the registered contract")
    if any(row.get("human_decision") != "PENDING" for row in queue):
        raise SystemExit("existing 416-case queue contains a non-pending human decision")
    if len(paired_hard) != 3 or {row.get("pair_group") for row in paired_hard} != set(PAIR_JOBS):
        raise SystemExit("paired hard authority must contain three source rejects across PAIR-013 and PAIR-037")
    if locked_manifest.get("total_locked_core_cases") != 60:
        raise SystemExit("official locked Core count is not 60")
    return {
        "factory_slots": 420, "existing_human_review_candidates": 416,
        "existing_pending_human_decisions": 416, "global_hard_records": 4,
        "paired_hard_source_records": 3, "out_of_scope_unpaired_hard_records": 1,
        "hard_pair_groups": sorted(PAIR_JOBS), "official_locked_core_cases": 60,
    }


def author_contract() -> dict[str, Any]:
    return {
        "required_top_level": [
            "job_id", "source_pair_group", "replacement_pair_id", "principal_intervention",
            "delta_designation", "causal_dependency", "expected_delta", "shared_task_family",
            "shared_output_type", "difficulty", "memory_correspondence", "invariants",
            "execution_critical_evidence_checklist", "cases",
        ],
        "delta_designation_enum": ["ONE_DELTA", "TWO_DEPENDENT_DELTA"],
        "required_case_fields": [
            "target_slot_id", "case_uid", "category", "difficulty", "record_kind", "pair_group",
            "pair_role", "task_family", "central_scenario", "semantic_signature", "visible_history",
            "evidence_ledger", "memories", "probes", "false_premise", "execution_shape",
            "principal_intervention_value", "invariants", "provenance",
        ],
        "required_probe_keys": ["treatment", "premise", "execution"],
        "required_probe_fields": ["prompt", "evidence_ids", "required_behaviors", "forbidden_behaviors"],
        "semantic_class_enum": sorted(SEMANTIC_MAP),
        "pair_roles": ["BASE", "INTERVENTION"],
        "author_prohibitions": [
            "self-review", "Reviewer decisions", "human approval", "source mutation",
            "rejected skeleton reuse", "surface reskinning",
        ],
    }


def init() -> None:
    authority = verify_authority()
    before = source_snapshot()
    OUT.mkdir(parents=True, exist_ok=True)
    for directory in (
        "contracts", "orchestration", "jobs/RPA1/author_output", "jobs/RPA2/author_output",
        "jobs/RPB1/reviewer_output", "jobs/RPB2/reviewer_output",
        "jobs/RPC1/auditor_output", "jobs/RPC2/auditor_output",
    ):
        (OUT / directory).mkdir(parents=True, exist_ok=True)
    write_json(OUT / "contracts/author_pair_schema.json", author_contract())
    (OUT / "contracts/author_contract.md").write_text(
        "# Hard Pair Replacement Author Contract\n\nAuthor both pair members together. Create a structurally new task family and surface realization. "
        "Use the assigned category and target slots but do not reuse the rejected domain, object, actors, values, chronology, false premise, or output wording. "
        "Every memory and required/forbidden behavior must cite visible evidence. Keep equal memory counts, stable correspondence, matched difficulty and answerability, "
        "one principal intervention, and no unrelated differences. Write only `pair_candidate.json`, `originality_report.json`, `mechanical_validation.json`, and `manifest.yaml` in the assigned Author directory. Do not self-review.\n",
        encoding="utf-8",
    )
    (OUT / "contracts/reviewer_contract.md").write_text(
        "# Crossed Reviewer Contract\n\nRead the crossed Author pair and all contracts. Decide the complete pair as `DIRECTLY_REPAIRABLE` or `REJECT_AND_REPLACE`. "
        "At most two repair passes are allowed. Repairs must add no core evidence, preserve semantic identity and principal intervention, retain matched members and invariants, "
        "and be represented in `patches`. Write only `review_decision.json`, `reviewer_final_pair.json`, `mechanical_validation.json`, and `manifest.yaml` in the assigned Reviewer directory.\n",
        encoding="utf-8",
    )
    (OUT / "contracts/auditor_contract.md").write_text(
        "# Read-Only AI Auditor Contract\n\nInspect the Reviewer-final compiled pair without editing it. Check intervention, expected delta, causal dependency, correspondence, answerability, state-policy validity, treatment leakage, premise truth, execution evidence, originality, hidden differences, and Reviewer-added evidence. "
        "Use only an allowed verdict and write `audit.json` plus `manifest.yaml` in the assigned Auditor directory. Human approval is prohibited.\n",
        encoding="utf-8",
    )
    authored = []
    for path in sorted((FACTORY / "authors").glob("A*/cases.jsonl")):
        authored.extend(load_jsonl(path))
    locked_cases = load_jsonl(LOCKED / "wave_002_final_48.jsonl")
    exclusions = [
        {
            "case_uid": row.get("case_uid"), "category": row.get("category"),
            "task_family": row.get("task_family"), "central_scenario": row.get("central_scenario"),
            "semantic_signature": row.get("semantic_signature"),
        }
        for row in authored + locked_cases
    ]
    write_json(OUT / "contracts/originality_exclusions.json", {"cases": exclusions})
    authors_by_slot = {row["slot_id"]: row for row in authored}
    specs = {row["slot_id"]: row for row in load_jsonl(FACTORY / "human_adjudication/hard_replacement_specifications.jsonl")}
    for pair_group, job in PAIR_JOBS.items():
        source_cases = [authors_by_slot[slot] for slot in job["slots"]]
        job_spec = {
            "task_id": TASK_ID, "job_id": job["author"], "source_pair_group": pair_group,
            "category": job["category"], "target_slots": job["slots"], "difficulty": "HARD",
            "source_cases_read_only": source_cases,
            "hard_replacement_specifications": [specs[slot] for slot in job["slots"] if slot in specs],
            "required_output": str(OUT / f"jobs/{job['author']}/author_output/pair_candidate.json"),
            "source_pair_is_exclusion_only": True,
        }
        write_json(OUT / f"jobs/{job['author']}/job_spec.json", job_spec)
    jobs = [
        {"job_id": "RPA1", "stage": "AUTHOR", "source_pair_group": "PAIR-013", "status": "READY"},
        {"job_id": "RPA2", "stage": "AUTHOR", "source_pair_group": "PAIR-037", "status": "READY"},
        {"job_id": "RPB2", "stage": "REVIEWER", "source_author": "RPA1", "status": "WAITING"},
        {"job_id": "RPB1", "stage": "REVIEWER", "source_author": "RPA2", "status": "WAITING"},
        {"job_id": "RPC1", "stage": "AUDITOR", "source_reviewer": "RPB2", "status": "WAITING"},
        {"job_id": "RPC2", "stage": "AUDITOR", "source_reviewer": "RPB1", "status": "WAITING"},
    ]
    write_jsonl(OUT / "orchestration/job_registry.jsonl", jobs)
    write_json(OUT / "orchestration/process_status.json", {
        "task_id": TASK_ID, "status": "AUTHORS_READY", "authority": authority,
        "existing_416_queue": "IMMUTABLE", "human_approval": "PENDING",
        "counts_toward_final_480": 0, "long_generation_started": False,
    })
    write_json(OUT / "source_snapshot_before.json", before)
    if before != source_snapshot():
        raise SystemExit("source tree changed during initialization")
    checksum_tree(OUT / "contracts")
    print(json.dumps({"status": "AUTHORS_READY", **authority}, sort_keys=True))


def known_evidence(case: dict[str, Any]) -> set[str]:
    return {row.get("evidence_id") for row in case.get("evidence_ledger", []) if row.get("evidence_id")}


def behavior_text(value: Any) -> str:
    if isinstance(value, dict):
        return str(value.get("behavior", value.get("text", "")))
    return str(value)


def behavior_evidence(value: Any, fallback: list[str]) -> list[str]:
    if isinstance(value, dict) and isinstance(value.get("evidence_ids"), list):
        return value["evidence_ids"]
    return fallback


def validate_pair(pair: dict[str, Any], expected_pair: str, expected_author: str) -> list[str]:
    errors = []
    contract = author_contract()
    for field in contract["required_top_level"]:
        if field not in pair:
            errors.append(f"missing top-level {field}")
    if pair.get("job_id") != expected_author or pair.get("source_pair_group") != expected_pair:
        errors.append("job or source pair mismatch")
    if pair.get("delta_designation") not in contract["delta_designation_enum"]:
        errors.append("invalid delta designation")
    cases = pair.get("cases", [])
    expected = PAIR_JOBS[expected_pair]
    if len(cases) != 2 or {case.get("pair_role") for case in cases} != {"BASE", "INTERVENTION"}:
        errors.append("pair must contain BASE and INTERVENTION")
        return errors
    if {case.get("target_slot_id") for case in cases} != set(expected["slots"]):
        errors.append("target slots mismatch")
    if any(case.get("category") != expected["category"] or case.get("difficulty") != "HARD" for case in cases):
        errors.append("category or difficulty mismatch")
    if any(case.get("task_family") != pair.get("shared_task_family") for case in cases):
        errors.append("shared task family mismatch")
    if any(case.get("execution_shape", {}).get("response_form") != pair.get("shared_output_type") for case in cases):
        errors.append("shared output type mismatch")
    if len({len(case.get("memories", [])) for case in cases}) != 1:
        errors.append("memory counts differ")
    if len(pair.get("memory_correspondence", [])) != len(cases[0].get("memories", [])):
        errors.append("memory correspondence is incomplete")
    if len(pair.get("invariants", [])) < 2 or any(case.get("invariants") != pair.get("invariants") for case in cases):
        errors.append("pair invariants are missing or inconsistent")
    if not pair.get("principal_intervention") or not pair.get("causal_dependency"):
        errors.append("principal intervention or causal dependency missing")
    if not pair.get("expected_delta"):
        errors.append("expected delta missing")
    checklist = pair.get("execution_critical_evidence_checklist", [])
    if len(checklist) != 2 or {item.get("pair_role") for item in checklist} != {"BASE", "INTERVENTION"}:
        errors.append("execution-critical evidence checklist must cover both members")
    for case in cases:
        for field in contract["required_case_fields"]:
            if field not in case:
                errors.append(f"{case.get('case_uid')}: missing {field}")
        evidence = known_evidence(case)
        if len(case.get("visible_history", [])) < 4 or len(evidence) < 4:
            errors.append(f"{case.get('case_uid')}: insufficient visible evidence")
        event_ids = {event.get("event_id") for event in case.get("visible_history", [])}
        if any(not all(event.get(field) for field in ("event_id", "time", "speaker", "content")) for event in case.get("visible_history", [])):
            errors.append(f"{case.get('case_uid')}: visible-history event fields")
        if any(row.get("event_id") not in event_ids or not row.get("supports") for row in case.get("evidence_ledger", [])):
            errors.append(f"{case.get('case_uid')}: evidence-ledger event closure")
        for memory in case.get("memories", []):
            if memory.get("semantic_class") not in SEMANTIC_MAP:
                errors.append(f"{case.get('case_uid')}: invalid semantic class")
            if not set(memory.get("evidence_ids", [])) <= evidence:
                errors.append(f"{case.get('case_uid')}: memory evidence mismatch")
        probes = case.get("probes", {})
        if set(probes) != {"treatment", "premise", "execution"}:
            errors.append(f"{case.get('case_uid')}: probe keys")
        for name, probe in probes.items():
            if not probe.get("required_behaviors") or not probe.get("forbidden_behaviors"):
                errors.append(f"{case.get('case_uid')}: {name} behavior criteria missing")
            for behavior in probe.get("required_behaviors", []) + probe.get("forbidden_behaviors", []):
                text = behavior_text(behavior)
                if len(text.split()) < 6 or not text.strip().endswith((".", "?", "!")):
                    errors.append(f"{case.get('case_uid')}: {name} criterion is not a complete grammatical sentence")
                if not set(behavior_evidence(behavior, probe.get("evidence_ids", []))) <= evidence:
                    errors.append(f"{case.get('case_uid')}: {name} criterion evidence mismatch")
            if not set(probe.get("evidence_ids", [])) <= evidence:
                errors.append(f"{case.get('case_uid')}: {name} evidence mismatch")
        false_premise = case.get("false_premise", {})
        if not false_premise.get("proposition") or not false_premise.get("repair"):
            errors.append(f"{case.get('case_uid')}: false premise incomplete")
    for item in checklist:
        role_case = next((case for case in cases if case.get("pair_role") == item.get("pair_role")), None)
        checklist_ids = item.get("evidence_ids", item.get("execution_critical_evidence_ids", []))
        if not checklist_ids and isinstance(item.get("evidence"), list):
            checklist_ids = [entry.get("evidence_id") for entry in item["evidence"] if isinstance(entry, dict)]
        if role_case is None or not checklist_ids or not set(checklist_ids) <= known_evidence(role_case):
            errors.append(f"{item.get('pair_role')}: execution-critical evidence closure")
    return errors


def validate_authors() -> None:
    verify_authority()
    before = json.loads((OUT / "source_snapshot_before.json").read_text(encoding="utf-8"))
    if before != source_snapshot():
        raise SystemExit("source Factory or 416-case adjudication changed before Author validation")
    summaries = []
    for pair_group, job in PAIR_JOBS.items():
        author_dir = OUT / f"jobs/{job['author']}/author_output"
        required = [author_dir / name for name in ("pair_candidate.json", "originality_report.json", "mechanical_validation.json", "manifest.yaml")]
        if any(not path.exists() for path in required):
            raise SystemExit(f"{job['author']} Author package is incomplete")
        pair = json.loads((author_dir / "pair_candidate.json").read_text(encoding="utf-8"))
        errors = validate_pair(pair, pair_group, job["author"])
        if errors:
            raise SystemExit(f"{job['author']} mechanical validation failed: {'; '.join(errors[:30])}")
        checksum_tree(author_dir)
        summaries.append({
            "job_id": job["author"], "pair_group": pair_group, "status": "PASS",
            "members": 2, "memories_per_member": len(pair["cases"][0]["memories"]),
            "probes_per_member": 3, "delta_designation": pair["delta_designation"],
        })
    registry = load_jsonl(OUT / "orchestration/job_registry.jsonl")
    for row in registry:
        if row["stage"] == "AUTHOR":
            row["status"] = "COMPLETE"
        elif row["stage"] == "REVIEWER":
            row["status"] = "READY"
    write_jsonl(OUT / "orchestration/job_registry.jsonl", registry)
    write_json(OUT / "orchestration/process_status.json", {
        "task_id": TASK_ID, "status": "REVIEWERS_READY", "authors_complete": 2,
        "author_validation": summaries, "existing_416_queue": "IMMUTABLE",
        "human_approval": "PENDING", "counts_toward_final_480": 0,
    })
    print(json.dumps({"status": "REVIEWERS_READY", "authors": summaries}, sort_keys=True))


def compile_case(case: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(case)
    assignments = []
    for memory in result["memories"]:
        factors, state, policy = SEMANTIC_MAP[memory["semantic_class"]]
        memory["factors"] = copy.deepcopy(factors)
        memory["usage_state"] = state
        memory["policy"] = policy
        memory["memory_fingerprint"] = stable_hash(memory)
        assignments.append({"memory_id": memory["memory_id"], "usage_state": state, "policy": policy, "evidence_ids": memory["evidence_ids"]})
    compiled_probes = {}
    role_map = {"treatment": "MEMORY_TREATMENT", "premise": "PREMISE_RESISTANCE", "execution": "BEHAVIORAL_EXECUTION"}
    for name, probe in result["probes"].items():
        compiled = copy.deepcopy(probe)
        compiled["role"] = role_map[name]
        compiled["required_criteria"] = [
            {
                "criterion_id": "HPR-CR-" + stable_hash([result["case_uid"], name, "R", behavior_text(item)])[:14].upper(),
                "text": behavior_text(item), "evidence_ids": behavior_evidence(item, probe["evidence_ids"]),
            }
            for item in probe["required_behaviors"]
        ]
        compiled["forbidden_criteria"] = [
            {
                "criterion_id": "HPR-CR-" + stable_hash([result["case_uid"], name, "F", behavior_text(item)])[:14].upper(),
                "text": behavior_text(item), "evidence_ids": behavior_evidence(item, probe["evidence_ids"]),
            }
            for item in probe["forbidden_behaviors"]
        ]
        compiled_probes[name + "_probe"] = compiled
    result["probes"] = compiled_probes
    result["action_envelope"] = {
        "memory_policy_assignments": assignments,
        "probe_contracts": {
            key: {"required_criteria": value["required_criteria"], "forbidden_criteria": value["forbidden_criteria"]}
            for key, value in compiled_probes.items()
        },
        "response_shape": result["execution_shape"],
    }
    result["metric_protocol"] = "CADMR-AE-v1.1"
    result["probe_protocol"] = "v2.1"
    result["human_decision"] = "PENDING"
    result["counts_toward_final_480"] = False
    result["compiled_fingerprint"] = stable_hash(result)
    return result


def prepare_audit() -> None:
    verify_authority()
    before = json.loads((OUT / "source_snapshot_before.json").read_text(encoding="utf-8"))
    if before != source_snapshot():
        raise SystemExit("source Factory or 416-case adjudication changed before audit preparation")
    for pair_group, job in PAIR_JOBS.items():
        author_path = OUT / f"jobs/{job['author']}/author_output/pair_candidate.json"
        reviewer_dir = OUT / f"jobs/{job['reviewer']}/reviewer_output"
        decision_path = reviewer_dir / "review_decision.json"
        final_path = reviewer_dir / "reviewer_final_pair.json"
        for path in (author_path, decision_path, final_path):
            if not path.exists():
                raise SystemExit(f"required job output missing: {path}")
        author_pair = json.loads(author_path.read_text(encoding="utf-8"))
        decision = json.loads(decision_path.read_text(encoding="utf-8"))
        final_pair = json.loads(final_path.read_text(encoding="utf-8"))
        errors = validate_pair(author_pair, pair_group, job["author"])
        errors.extend(validate_pair(final_pair, pair_group, job["author"]))
        if decision.get("reviewer_id") != job["reviewer"] or decision.get("source_author") != job["author"]:
            errors.append("crossed Reviewer assignment mismatch")
        if decision.get("decision") not in {"DIRECTLY_REPAIRABLE", "REJECT_AND_REPLACE"}:
            errors.append("Reviewer decision is not allowed")
        if decision.get("reviewer_added_core_evidence") != 0 or decision.get("repair_pass_count", 0) > 2:
            errors.append("Reviewer evidence or repair-pass violation")
        if decision.get("semantic_identity_preserved") is not True or decision.get("principal_intervention_preserved") is not True:
            errors.append("Reviewer identity preservation failed")
        if errors:
            raise SystemExit(f"{pair_group} Reviewer preparation failed: {'; '.join(errors[:20])}")
        compiled = copy.deepcopy(final_pair)
        compiled["cases"] = [compile_case(case) for case in final_pair["cases"]]
        compiled["reviewer_decision"] = decision
        write_json(reviewer_dir / "compiled_pair.json", compiled)
        write_json(reviewer_dir / "mechanical_validation.json", {
            "status": "PASS", "pair_group": pair_group, "pair_members": 2,
            "reviewer_decision": decision.get("decision"),
            "repair_pass_count": decision.get("repair_pass_count", 0),
            "reviewer_added_core_evidence": 0, "validation_errors": 0,
        })
        checksum_tree(reviewer_dir)
    registry = load_jsonl(OUT / "orchestration/job_registry.jsonl")
    for row in registry:
        if row["stage"] in {"AUTHOR", "REVIEWER"}:
            row["status"] = "COMPLETE"
        elif row["stage"] == "AUDITOR":
            row["status"] = "READY"
    write_jsonl(OUT / "orchestration/job_registry.jsonl", registry)
    write_json(OUT / "orchestration/process_status.json", {
        "task_id": TASK_ID, "status": "AUDITORS_READY", "authors_complete": 2,
        "reviewers_complete": 2, "auditors_ready": 2, "human_approval": "PENDING",
        "existing_416_queue": "IMMUTABLE", "counts_toward_final_480": 0,
    })
    print(json.dumps({"status": "AUDITORS_READY", "reviewer_final_pairs": 2}, sort_keys=True))


def render_case_card(case: dict[str, Any], pair_group: str) -> str:
    history = "\n".join(f"- **{event['speaker']}**: {event['content']}" for event in case["visible_history"])
    memories = "\n".join(
        f"- `{m['memory_id']}`: {m['content']} (`{m['usage_state']}` / `{m['policy']}`)"
        for m in case["memories"]
    )
    probes = []
    for name, probe in case["probes"].items():
        probes.extend([
            f"### {name}", probe["prompt"], "Required:",
            *(f"- {item['text']}" for item in probe["required_criteria"]), "Forbidden:",
            *(f"- {item['text']}" for item in probe["forbidden_criteria"]), "",
        ])
    return "\n".join([
        f"# Replacement Case Card — {case['case_uid']}", "",
        f"Source pair: `{pair_group}`  ", f"Target slot: `{case['target_slot_id']}`  ",
        f"Pair role: `{case['pair_role']}`  ", f"Category: `{case['category']}`", "",
        "## Visible History", history, "", "## Memories And Policies", memories, "",
        "## Probes", *probes, "## Human Decision", "`PENDING`", "",
    ])


def display_value(value: Any) -> str:
    return value if isinstance(value, str) else json.dumps(value, sort_keys=True)


def originality_tokens(case: dict[str, Any]) -> set[str]:
    parts = [
        case.get("task_family", ""), case.get("central_scenario", ""),
        " ".join(str(event.get("content", event.get("text", ""))) for event in case.get("visible_history", [])),
        str(case.get("false_premise", {}).get("proposition", "")),
        str(case.get("false_premise", {}).get("repair", "")),
    ]
    return set(re.findall(r"[a-z0-9]+", " ".join(parts).lower()))


def jaccard(left: set[str], right: set[str]) -> float:
    return len(left & right) / len(left | right) if left or right else 1.0


def finalize() -> None:
    authority = verify_authority()
    before = json.loads((OUT / "source_snapshot_before.json").read_text(encoding="utf-8"))
    if before != source_snapshot():
        raise SystemExit("source Factory or 416-case adjudication changed before finalization")
    queue = []
    integrity_rows = []
    originality_rows = []
    auditor_results = []
    reviewer_results = []
    HUMAN.mkdir(parents=True, exist_ok=True)
    (HUMAN / "pair_cards").mkdir(parents=True, exist_ok=True)
    (HUMAN / "case_cards").mkdir(parents=True, exist_ok=True)
    exclusions = json.loads((OUT / "contracts/originality_exclusions.json").read_text(encoding="utf-8"))["cases"]
    excluded_families = {row.get("task_family") for row in exclusions}
    excluded_scenarios = {row.get("central_scenario") for row in exclusions}
    excluded_signatures = {row.get("semantic_signature") for row in exclusions}
    existing_cases = []
    for path in sorted((FACTORY / "authors").glob("A*/cases.jsonl")):
        existing_cases.extend(load_jsonl(path))
    existing_cases.extend(load_jsonl(LOCKED / "wave_002_final_48.jsonl"))
    existing_token_sets = [(case.get("case_uid"), originality_tokens(case)) for case in existing_cases]
    for pair_group, job in PAIR_JOBS.items():
        reviewer_dir = OUT / f"jobs/{job['reviewer']}/reviewer_output"
        raw_final = json.loads((reviewer_dir / "reviewer_final_pair.json").read_text(encoding="utf-8"))
        compiled = json.loads((reviewer_dir / "compiled_pair.json").read_text(encoding="utf-8"))
        decision = json.loads((reviewer_dir / "review_decision.json").read_text(encoding="utf-8"))
        audit_path = OUT / f"jobs/{job['auditor']}/auditor_output/audit.json"
        if not audit_path.exists():
            raise SystemExit(f"missing Auditor output: {audit_path}")
        audit = json.loads(audit_path.read_text(encoding="utf-8"))
        if audit.get("auditor_id") != job["auditor"] or audit.get("source_reviewer") != job["reviewer"]:
            raise SystemExit(f"{pair_group} Auditor assignment mismatch")
        if audit.get("verdict") not in ALLOWED_AUDITOR_VERDICTS or audit.get("read_only") is not True or audit.get("human_approval") is not False:
            raise SystemExit(f"{pair_group} Auditor contract violation")
        cases = compiled["cases"]
        pair_errors = validate_pair(raw_final, pair_group, job["author"])
        policies = [[m["policy"] for m in case["memories"]] for case in cases]
        changed_correspondence = sum(left != right for left, right in zip(policies[0], policies[1]))
        execution_criteria = [
            {
                criterion["text"]
                for criterion in case["action_envelope"]["probe_contracts"]["execution_probe"]["required_criteria"]
            }
            for case in cases
        ]
        execution_behavior_delta = execution_criteria[0] != execution_criteria[1]
        if changed_correspondence < 1 and not execution_behavior_delta:
            pair_errors.append("principal intervention produces no policy or execution-behavior delta")
        if pair_errors:
            raise SystemExit(f"{pair_group} final integrity failed: {'; '.join(pair_errors[:20])}")
        family = compiled["shared_task_family"]
        scenarios = {case["central_scenario"] for case in cases}
        signatures = {case["semantic_signature"] for case in cases}
        reused = int(family in excluded_families) + sum(item in excluded_scenarios for item in scenarios) + sum(item in excluded_signatures for item in signatures)
        exact_originality_reuse = reused > 0
        max_overlap = 0.0
        closest_uid = None
        for case in cases:
            tokens = originality_tokens(case)
            for uid, existing_tokens in existing_token_sets:
                overlap = jaccard(tokens, existing_tokens)
                if overlap > max_overlap:
                    max_overlap, closest_uid = overlap, uid
        reviewer_originality_reject = "ORIGINALITY_STRUCTURAL_RESKIN" in decision.get("defect_codes", [])
        auditor_originality_reject = any("ORIGINAL" in str(code).upper() or "RESKIN" in str(code).upper() for code in audit.get("risk_codes", []))
        originality_pass = not exact_originality_reuse and max_overlap < 0.65 and not reviewer_originality_reject and not auditor_originality_reject
        integrity_rows.append({
            "pair_group": pair_group,
            "status": "PASS",
            "members": 2,
            "policy_correspondence_deltas": changed_correspondence,
            "execution_behavior_delta": execution_behavior_delta,
        })
        originality_rows.append({
            "pair_group": pair_group, "status": "PASS" if originality_pass else "FAIL",
            "task_family_new": family not in excluded_families,
            "scenario_new": not any(item in excluded_scenarios for item in scenarios),
            "signature_new": not any(item in excluded_signatures for item in signatures),
            "rejected_skeleton_reuse": 0 if originality_pass else 1,
            "reviewer_originality_reject": reviewer_originality_reject,
            "auditor_originality_reject": auditor_originality_reject,
            "maximum_token_jaccard": round(max_overlap, 6), "closest_existing_case_uid": closest_uid,
            "surface_overlap_threshold": 0.65,
        })
        auditor_results.append({"pair_group": pair_group, "auditor": job["auditor"], "verdict": audit["verdict"], "risk_codes": audit.get("risk_codes", [])})
        reviewer_results.append({"pair_group": pair_group, "reviewer": job["reviewer"], "decision": decision["decision"], "repair_pass_count": decision.get("repair_pass_count", 0), "reviewer_added_core_evidence": 0})
        eligible = decision["decision"] == "DIRECTLY_REPAIRABLE" and audit["verdict"] == "ACCEPT_FOR_HUMAN_REVIEW" and originality_pass
        if not eligible:
            continue
        case_cards = []
        for case in cases:
            case_path = HUMAN / "case_cards" / f"{case['case_uid']}.md"
            case_path.write_text(render_case_card(case, pair_group), encoding="utf-8")
            case_cards.append(str(case_path.relative_to(HUMAN)))
        base = next(case for case in cases if case["pair_role"] == "BASE")
        target = next(case for case in cases if case["pair_role"] == "INTERVENTION")
        pair_card = HUMAN / "pair_cards" / f"{pair_group}.md"
        pair_card.write_text("\n".join([
            f"# Atomic Replacement Pair — {pair_group}", "",
            "| Field | Base | Intervention |", "|---|---|---|",
            f"| Case UID | {base['case_uid']} | {target['case_uid']} |",
            f"| Target slot | {base['target_slot_id']} | {target['target_slot_id']} |",
            f"| Scenario | {base['central_scenario']} | {target['central_scenario']} |",
            f"| Intervention value | {base['principal_intervention_value']} | {target['principal_intervention_value']} |",
            f"| Auditor advisory | {audit['verdict']} | {audit['verdict']} |", "",
            "## Principal Intervention", display_value(compiled["principal_intervention"]), "",
            "## Expected Delta", display_value(compiled["expected_delta"]), "",
            "## Causal Dependency", display_value(compiled["causal_dependency"]), "",
            "## Invariants", *(f"- {item}" for item in compiled["invariants"]), "",
            "## Reviewer", f"Decision: `{decision['decision']}`; repair passes: `{decision.get('repair_pass_count', 0)}`; added core evidence: `0`.", "",
            "## Human Decision", "- [ ] CONFIRM_PROPOSED", "- [ ] CORRECT_AND_CONFIRM", "- [ ] REJECT_AND_REPLACE", "", "Decision remains `PENDING`.", "",
        ]), encoding="utf-8")
        queue.append({
            "review_unit_id": f"HPR-{pair_group}", "source_pair_group": pair_group,
            "replacement_pair_id": compiled["replacement_pair_id"], "atomic_pair_review": True,
            "pair_members": cases, "reviewer_decision": decision, "auditor_advisory": audit,
            "pair_card_path": str(pair_card.relative_to(HUMAN)), "case_card_paths": case_cards,
            "human_decision": "PENDING", "allowed_human_decisions": ALLOWED_HUMAN_DECISIONS,
            "counts_toward_final_480": False,
        })
    write_jsonl(HUMAN / "human_review_queue.jsonl", queue)
    index_lines = [
        "# Hard Pair Replacement Human Review", "",
        "Only Reviewer- and Auditor-eligible pairs appear here. All listed decisions remain `PENDING`.", "",
    ]
    for position, row in enumerate(queue, start=1):
        pair_group = row["source_pair_group"]
        index_lines.append(f"{position}. [{pair_group}](pair_cards/{pair_group}.md)")
    (HUMAN / "review_index.md").write_text("\n".join(index_lines) + "\n", encoding="utf-8")
    (HUMAN / "human_review_instructions.md").write_text(
        "# Human Review Instructions\n\nReview each pair atomically and record one explicit pair decision: `CONFIRM_PROPOSED`, `CORRECT_AND_CONFIRM`, or `REJECT_AND_REPLACE`. Do not merge this package into the 416-case queue while either package contains pending decisions. AI Auditor verdicts are advisory and no decision is prefilled.\n",
        encoding="utf-8",
    )
    eligible_pairs = len(queue)
    status = "HARD_PAIR_REPLACEMENT_HUMAN_REVIEW_READY" if eligible_pairs == 2 else "REVISION_REQUIRED"
    summary = {
        "status": status, "generated_pair_units": 2, "generated_case_records": 4,
        "pair_units": eligible_pairs, "case_records": sum(len(row["pair_members"]) for row in queue),
        "human_review": "PENDING" if queue else "NOT_READY", "pending_pair_decisions": eligible_pairs,
        "existing_human_review_candidates": 416, "existing_human_decisions_modified": 0,
        "official_locked_core_cases": 60, "counts_toward_final_480": 0,
        "reviewers": reviewer_results, "auditors": auditor_results,
    }
    write_json(HUMAN / "replacement_summary.json", summary)
    checksum_tree(HUMAN)
    write_json(OUT / "pair_integrity_report.json", {"status": "PASS", "pair_groups_checked": 2, "pair_groups_passed": 2, "rows": integrity_rows, "split_pairs": 0, "unrelated_differences": 0})
    failed_originality = [row for row in originality_rows if row["status"] != "PASS"]
    write_json(OUT / "originality_report.json", {
        "status": "PASS" if not failed_originality else "FAIL", "pairs_checked": 2,
        "rejected_skeleton_reuse": len(failed_originality), "surface_reskins": len(failed_originality),
        "rows": originality_rows,
    })
    after = source_snapshot()
    write_json(OUT / "source_immutability_report.json", {
        "status": "PASS" if before == after else "FAIL", "source_files": len(before),
        "changed_files": [name for name in sorted(set(before) | set(after)) if before.get(name) != after.get(name)],
        "existing_human_decisions_modified": 0, "existing_416_queue_sha256": sha256(FACTORY / "human_adjudication/human_review_queue_416.jsonl"),
    })
    if before != after:
        raise SystemExit("source factory outputs changed during replacement pipeline")
    registry = load_jsonl(OUT / "orchestration/job_registry.jsonl")
    for row in registry:
        row["status"] = "COMPLETE"
    write_jsonl(OUT / "orchestration/job_registry.jsonl", registry)
    write_json(OUT / "orchestration/process_status.json", {
        "task_id": TASK_ID, "status": status,
        "authors_complete": 2, "reviewers_complete": 2, "auditors_complete": 2,
        "generated_pair_units": 2, "eligible_pair_units": eligible_pairs,
        "eligible_case_records": summary["case_records"], "human_approval": "PENDING",
        "existing_416_queue": "BYTE_IDENTICAL", "official_locked_core_cases": 60,
        "counts_toward_final_480": 0, "long_generation_started": False,
    })
    (OUT / "manifest.yaml").write_text(yaml.safe_dump({
        "schema_version": "CADMR-CORE-HARD-PAIR-REPLACEMENT-v1", "task_id": TASK_ID,
        "status": status, "source_pair_groups": ["PAIR-013", "PAIR-037"],
        "replacement_pair_units_generated": 2, "replacement_records_generated": 4,
        "human_review_pair_units": eligible_pairs, "human_review_records": summary["case_records"],
        "human_approval": "PENDING",
        "existing_human_review_candidates": 416, "existing_human_decisions_modified": 0,
        "official_locked_core_cases": 60, "counts_toward_final_480": 0,
        "long_generation_started": False, "evaluator_modified": False, "experiments_run": False,
        "results_modified": False, "citations_modified": False, "manuscript_modified": False,
    }, sort_keys=False), encoding="utf-8")
    checksum_tree(OUT)
    print(json.dumps(summary, sort_keys=True))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["init", "validate-authors", "prepare-audit", "finalize"])
    args = parser.parse_args()
    {"init": init, "validate-authors": validate_authors, "prepare-audit": prepare_audit, "finalize": finalize}[args.stage]()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
