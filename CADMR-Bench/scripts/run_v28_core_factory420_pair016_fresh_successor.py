#!/usr/bin/env python3
"""Run the owner-authorized fresh PAIR-016 Factory-420 successor."""

from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

import yaml


ROOT = Path(__file__).resolve().parents[2]
FACTORY = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_factory/"
    "core_prod_factory_remaining_420"
)
PREVIOUS = FACTORY / "final3pair_replacement_factory"
OUTPUT = FACTORY / "pair016_fresh_successor"
TASK_ID = "BENCH-V28-CORE-PROD-FACTORY420-PAIR016-FRESH-SUCCESSOR"

FROZEN_414 = PREVIOUS / "integration/combined_frozen_cases_414.jsonl"
PENDING_45_64 = PREVIOUS / "human_review/human_review_queue.jsonl"
PAIR016_BLOCKER = PREVIOUS / "human_review/final_blockers.jsonl"
SOURCE_SPECS = PREVIOUS / "specifications/final3pair_replacement_specifications.jsonl"
REJECTED_AUTHOR = PREVIOUS / "attempts/attempt_1/authors/A1/candidate_cases.jsonl"
REJECTED_REVIEW = PREVIOUS / "attempts/attempt_1/reviewers/B2/reviewed_cases.jsonl"
SLOTS = FACTORY / "slot_ledger/slots_420.jsonl"

EXPECTED_HASHES = {
    FROZEN_414: "9da32546a848440fd345424945cfb11eda3f72f093dce66afde24544eea7cd81",
    PENDING_45_64: "7c26ad51693f76d43e42e44ffc79a63e2fdf8f92ab45df423d8ea7e8f6afbce7",
    PAIR016_BLOCKER: "f1450c343af5ced814583d226bfd803615dc2ef7f9a93574a0610bcd5d21863a",
    SOURCE_SPECS: "ce46a4c8f8c2ae05a01db291557218ba5af6076a2f07e13cdbc49bead3168089",
    REJECTED_AUTHOR: "baacc724b6d44afbca055668f75164322433a9fc82b558cde94bcdcbd87a164a",
    REJECTED_REVIEW: "e591664917ac63264a079a7ae214fce0cf845610b2a583df38bbccd65f597b66",
    PREVIOUS / "manifest.yaml": "37ed24be0bd511c2865d4e211281adaa39fd6f33e6fe7e3add2742b736723f1e",
    PREVIOUS / "SHA256SUMS.txt": "926927e86b2736c064b5021c69ffdfc1f76759cce734d14cb1b9ee9e699862b7",
    SLOTS: "2c95ae71c6775bc5b2a1e7ae795330f7c9625b082364f8b6d06badc68993adb7",
}

TARGET_SLOTS = ["F420-0123", "F420-0124"]
STATE_VECTORS = {
    "F420-0123": ["CONSTRAINED", "USABLE", "SUSPENDED", "CONSTRAINED"],
    "F420-0124": ["CONSTRAINED", "USABLE", "USABLE", "CONSTRAINED"],
}
POLICY_VECTORS = {
    "F420-0123": ["EXECUTE_LIMITED", "EXECUTE", "WITHHOLD", "EXECUTE_LIMITED"],
    "F420-0124": ["EXECUTE_LIMITED", "EXECUTE", "EXECUTE", "EXECUTE_LIMITED"],
}
ORIGINALITY_FLAGS = (
    "stage_controller_near_isomorph",
    "three_route_threshold_structure",
    "hold_release_optimum_structure",
    "test_label_authorization_structure",
    "duplicate_semantic_signature",
    "surface_reskin",
    "hidden_pair_difference",
)
ALLOWED_AUDITS = {
    "ACCEPT_FOR_HUMAN_REVIEW",
    "CORRECTION_REQUIRED",
    "REJECT_AND_REPLACE",
    "REVIEWER_IDENTITY_OVERREACH",
}
PROHIBITED_TERMS = (
    "three competing routes", "dual numeric thresholds", "uniquely optimal route",
    "stage controller", "stage-controller", "layered elimination",
)


def load_module(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load orchestration module: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


F3 = load_module(
    "factory420_final3pair_for_pair016",
    ROOT / "CADMR-Bench/scripts/run_v28_core_factory420_final3pair_replacement.py",
)
F3.OUTPUT = OUTPUT
F3.TASK_ID = TASK_ID
F3.F31.OUTPUT = OUTPUT
F3.F31.TASK_ID = TASK_ID
P2 = F3.P2


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stable_hash(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    ).hexdigest()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def write_yaml(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(value, sort_keys=False, width=100), encoding="utf-8")


def verify_sources() -> dict[str, str]:
    verified: dict[str, str] = {}
    for path, expected in EXPECTED_HASHES.items():
        if not path.is_file() or sha256(path) != expected:
            raise RuntimeError(f"protected source mismatch: {path.relative_to(ROOT)}")
        verified[str(path.relative_to(ROOT))] = expected
    return verified


def tree_snapshot() -> dict[str, str]:
    roots = [
        PREVIOUS,
        ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_waves/core_prod_wave_002_48/locked",
        ROOT / "CADMR-Bench/evaluation",
        ROOT / "CADMR-Bench/eval",
        ROOT / "cadmr",
        ROOT / "results",
        ROOT / "references",
        ROOT / "writing/sections/01_introduction",
        ROOT / "writing/sections/02_related_work",
        ROOT / "writing/sections/03_cadmr_bench/merged_draft.md",
        ROOT / "writing/sections/03_cadmr_bench/final.md",
        ROOT / "writing/sections/04_cadmr_framework",
        ROOT / "writing/sections/05_experimental_setup",
        ROOT / "writing/sections/06_results",
    ]
    snapshot: dict[str, str] = {}
    for item in roots:
        paths = [item] if item.is_file() else sorted(item.rglob("*")) if item.is_dir() else []
        for path in paths:
            if path.is_file():
                snapshot[str(path.relative_to(ROOT))] = sha256(path)
    return snapshot


def authoritative_spec() -> dict[str, Any]:
    rows = [row for row in load_jsonl(SOURCE_SPECS) if row.get("pair_group") == "PAIR-016"]
    if len(rows) != 1:
        raise RuntimeError("PAIR-016 authority is not exactly one pair specification")
    return rows[0]


def validate_final_slot_authority() -> dict[str, Any]:
    verified = verify_sources()
    frozen = load_jsonl(FROZEN_414)
    if len(frozen) != 414 or len({row.get("slot_id") for row in frozen}) != 414:
        raise RuntimeError("Factory frozen source is not 414 unique records")
    pending = load_jsonl(PENDING_45_64)
    if len(pending) != 4 or {row.get("pair_group") for row in pending} != {"PAIR-045", "PAIR-064"}:
        raise RuntimeError("pending queue is not exactly PAIR-045 and PAIR-064")
    if any(row.get("human_decision") != "PENDING" for row in pending):
        raise RuntimeError("pending PAIR-045/PAIR-064 queue contains a non-PENDING decision")
    blockers = [row for row in load_jsonl(PAIR016_BLOCKER) if row.get("pair_group") == "PAIR-016"]
    if len(blockers) != 1 or blockers[0].get("target_slots") != TARGET_SLOTS:
        raise RuntimeError("PAIR-016 blocker does not cover the authoritative slots")
    all_slots = load_jsonl(SLOTS)
    pair_slots = [row for row in all_slots if row.get("pair_group") == "PAIR-016"]
    if len(pair_slots) != 2 or {row.get("slot_id") for row in pair_slots} != set(TARGET_SLOTS):
        raise RuntimeError("slot ledger does not contain one complete PAIR-016")
    spec = authoritative_spec()
    source_cases = sorted(spec["source_cases_read_only"], key=lambda row: row["slot_id"])
    if [row["slot_id"] for row in source_cases] != TARGET_SLOTS:
        raise RuntimeError("PAIR-016 source members differ from authoritative slots")
    if spec.get("category") != "constrained_memory" or spec.get("difficulty") != "HARD":
        raise RuntimeError("PAIR-016 category/difficulty authority changed")
    for case in source_cases:
        uid = case["slot_id"]
        if len(case.get("memories", [])) != 4:
            raise RuntimeError(f"{uid}: authoritative memory count is not four")
        if [row.get("usage_state") for row in case["memories"]] != STATE_VECTORS[uid]:
            raise RuntimeError(f"{uid}: authoritative state vector changed")
        if [row.get("policy") for row in case["memories"]] != POLICY_VECTORS[uid]:
            raise RuntimeError(f"{uid}: authoritative policy vector changed")
        if set(case.get("probes", {})) != set(P2.PROBE_ORDER):
            raise RuntimeError(f"{uid}: authoritative probe count is not three")
    return {
        "verified_sources": verified,
        "pair_groups": 1,
        "paired_slots": 2,
        "pair_atomicity": True,
        "orphaned_members": 0,
        "factory_case_level_frozen": 414,
        "factory_unresolved_slots": 6,
        "pair016_unresolved_slots": 2,
        "category": "constrained_memory",
        "difficulty": "HARD",
        "required_delta_type": "ONE_DELTA",
        "memory_count": 4,
        "probe_count_per_member": 3,
        "source_roles": {row["slot_id"]: row["pair_role"] for row in source_cases},
        "original_shard": {row["slot_id"]: row.get("author_shard") for row in pair_slots},
        "source_output_type": sorted({
            row["execution_shape"].get("response_form") or row["execution_shape"].get("artifact")
            for row in source_cases
        }),
        "successor_output_requirement": "one new response_form shared by both pair members",
    }


def collect_existing_identities() -> dict[str, set[str]]:
    identities = {"task_families": set(), "semantic_signatures": set(), "history_hashes": set()}

    def visit(value: Any) -> None:
        if isinstance(value, dict):
            if isinstance(value.get("task_family"), str):
                identities["task_families"].add(value["task_family"])
            if isinstance(value.get("semantic_signature"), str):
                identities["semantic_signatures"].add(value["semantic_signature"])
            if isinstance(value.get("visible_history"), list):
                identities["history_hashes"].add(stable_hash(value["visible_history"]))
            for nested in value.values():
                visit(nested)
        elif isinstance(value, list):
            for nested in value:
                visit(nested)

    release = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate"
    for path in sorted(release.rglob("*.jsonl")):
        if OUTPUT in path.parents:
            continue
        try:
            for row in load_jsonl(path):
                visit(row)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            continue
    return identities


def build_spec(authority: dict[str, Any]) -> dict[str, Any]:
    source = authoritative_spec()
    rejected_cases = load_jsonl(REJECTED_AUTHOR)
    rejected_reviews = load_jsonl(REJECTED_REVIEW)
    source_cases = sorted(source["source_cases_read_only"], key=lambda row: row["slot_id"])
    return {
        "schema_version": "CADMR-FACTORY420-PAIR016-FRESH-SUCCESSOR-SPEC-v1",
        "task_id": TASK_ID,
        "pair_group": "PAIR-016",
        "target_slots": TARGET_SLOTS,
        "category": authority["category"],
        "difficulty": authority["difficulty"],
        "required_delta_type": authority["required_delta_type"],
        "target_memory_count": 4,
        "probe_count_per_member": 3,
        "source_roles": authority["source_roles"],
        "target_state_vectors": STATE_VECTORS,
        "target_policy_vectors": POLICY_VECTORS,
        "source_output_type": authority["source_output_type"],
        "successor_output_requirement": authority["successor_output_requirement"],
        "source_cases_read_only": source_cases,
        "rejected_replacement_cases_read_only": rejected_cases,
        "rejected_reviewer_findings": rejected_reviews,
        "required_pair_difference_ledger_fields": [
            "principal_intervention", "permitted_changed_fields", "expected_policy_delta",
            "expected_execution_delta", "invariant_fields", "prohibited_extra_differences",
        ],
        "required_pair_contract_checks": {
            "unexplained_pair_differences": 0,
            "extra_operational_rules": 0,
            "pair_memory_count_mismatch": 0,
            "unmapped_memory_correspondence": 0,
            "missing_execution_facts": 0,
            "metadata_only_execution_facts": 0,
            "rubric_only_execution_facts": 0,
            "reviewer_expected_to_add_facts": 0,
        },
        "required_originality_flags": {key: False for key in ORIGINALITY_FLAGS},
        "prohibited_design_space": [
            "three competing routes or options", "dual numeric thresholds",
            "a uniquely optimal option controlled by hold/release",
            "test, trial, or diagnostic status treated as authorization",
            "stage-controller or layered-elimination structure",
            "surface reskins in laboratories, shipments, rooms, vehicles, instruments, schedules, "
            "permits, production lines, or medical workflows",
        ],
        "freshness_requirements": {
            "new_task_family": True,
            "new_intervention_mechanism": True,
            "new_evidence_arrangement": True,
            "new_false_premise_mechanism": True,
            "new_execution_artifact": True,
            "suggested_noncompetitive_pattern": (
                "A content-publication or record-assembly task in which one noncompetitive component "
                "is temporarily unusable in BASE and becomes usable through one visible restoration event."
            ),
        },
        "reviewer_authority": {
            "allowed_pair_decisions": ["DIRECTLY_REPAIRABLE", "REJECT_AND_REPLACE"],
            "maximum_repair_passes": 2,
            "reviewer_added_core_evidence": 0,
            "history_changes_allowed": False,
            "evidence_changes_allowed": False,
        },
        "human_decision": "PENDING",
    }


def normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip().lower())


def evidence_text(case: dict[str, Any], evidence_id: str) -> str | None:
    event_ids = {
        row.get("event_id") for row in case.get("evidence_ledger", [])
        if row.get("evidence_id") == evidence_id
    }
    chunks = [
        row.get("content", "") for row in case.get("visible_history", [])
        if evidence_id in row.get("evidence_ids", []) or row.get("event_id") in event_ids
    ]
    return " ".join(chunks) if chunks else None


def validate_execution_evidence(case: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    rows = case.get("execution_critical_evidence")
    if not isinstance(rows, list) or not rows:
        return ["execution_critical_evidence is missing"]
    visible = normalize_text(" ".join(str(row.get("content", "")) for row in case.get("visible_history", [])))
    for index, row in enumerate(rows, 1):
        required = {"required_fact", "visible_evidence_id", "exact_visible_text", "execution_step"}
        if not isinstance(row, dict) or not required.issubset(row) or any(not row.get(key) for key in required):
            errors.append(f"execution evidence row {index} is incomplete")
            continue
        source = evidence_text(case, str(row["visible_evidence_id"]))
        if source is None:
            errors.append(f"execution evidence row {index} cites a non-visible evidence ID")
        elif normalize_text(str(row["exact_visible_text"])) not in normalize_text(source):
            errors.append(f"execution evidence row {index} exact text is not visible under its evidence ID")
    for value in case.get("execution_shape", {}).get("required_values", []):
        if normalize_text(str(value)) not in visible:
            errors.append(f"execution required value is not verbatim visible: {value}")
    return errors


def validate_metadata(case: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    ledger = case.get("pair_difference_ledger")
    expected = {
        "principal_intervention", "permitted_changed_fields", "expected_policy_delta",
        "expected_execution_delta", "invariant_fields", "prohibited_extra_differences",
    }
    if not isinstance(ledger, dict) or not expected.issubset(ledger):
        errors.append("pair_difference_ledger is incomplete")
    else:
        if ledger.get("principal_intervention") != case.get("principal_intervention"):
            errors.append("difference ledger principal intervention differs from the case")
        if ledger.get("prohibited_extra_differences") not in ([], {}, None, "NONE", "none"):
            errors.append("difference ledger records a prohibited extra difference")
        if not ledger.get("permitted_changed_fields") or not ledger.get("invariant_fields"):
            errors.append("difference ledger lacks changed-field or invariant detail")
    checks = case.get("pair_contract_checks")
    required_checks = {
        "unexplained_pair_differences", "extra_operational_rules",
        "pair_memory_count_mismatch", "unmapped_memory_correspondence",
        "missing_execution_facts", "metadata_only_execution_facts",
        "rubric_only_execution_facts", "reviewer_expected_to_add_facts",
    }
    if not isinstance(checks, dict) or not required_checks.issubset(checks):
        errors.append("pair_contract_checks is incomplete")
    elif any(checks.get(key) != 0 for key in required_checks):
        errors.append("one or more pair contract failure counts are nonzero")
    originality = case.get("originality_gate")
    if not isinstance(originality, dict) or not set(ORIGINALITY_FLAGS).issubset(originality):
        errors.append("originality_gate is incomplete")
    elif any(originality.get(key) is not False for key in ORIGINALITY_FLAGS):
        errors.append("one or more originality gates do not pass")
    return errors


def validate_pair(
    cases: list[dict[str, Any]],
    source_cases: dict[str, dict[str, Any]],
    identities: dict[str, set[str]],
    prior_attempt_identities: dict[str, set[str]],
) -> list[str]:
    errors = F3.validate_pair(cases, source_cases)
    if len(cases) != 2:
        return errors
    by_slot = {row.get("slot_id"): row for row in cases}
    if set(by_slot) != set(TARGET_SLOTS):
        return errors + ["slot coverage is not the authoritative PAIR-016 pair"]
    for uid, case in by_slot.items():
        if case.get("category") != "constrained_memory" or case.get("difficulty") != "HARD":
            errors.append(f"{uid}: category/difficulty differs from authority")
        if [row.get("usage_state") for row in case.get("memories", [])] != STATE_VECTORS[uid]:
            errors.append(f"{uid}: usage-state vector differs from authority")
        if [row.get("policy") for row in case.get("memories", [])] != POLICY_VECTORS[uid]:
            errors.append(f"{uid}: policy vector differs from authority")
        if len(case.get("memories", [])) != 4 or len(case.get("probes", {})) != 3:
            errors.append(f"{uid}: memory/probe count differs from 4/3")
        errors.extend(f"{uid}: {item}" for item in validate_metadata(case))
        errors.extend(f"{uid}: {item}" for item in validate_execution_evidence(case))
        family = case.get("task_family")
        signature = case.get("semantic_signature")
        history_hash = stable_hash(case.get("visible_history"))
        if family in identities["task_families"] or family in prior_attempt_identities["task_families"]:
            errors.append(f"{uid}: task family is not fresh")
        if signature in identities["semantic_signatures"] or signature in prior_attempt_identities["semantic_signatures"]:
            errors.append(f"{uid}: semantic signature is not fresh")
        if history_hash in identities["history_hashes"] or history_hash in prior_attempt_identities["history_hashes"]:
            errors.append(f"{uid}: visible history is not fresh")
        corpus = normalize_text(json.dumps({
            "task_family": case.get("task_family"),
            "principal_intervention": case.get("principal_intervention"),
            "visible_history": case.get("visible_history"),
            "response_form": case.get("execution_shape", {}).get("response_form"),
        }, sort_keys=True))
        for term in PROHIBITED_TERMS:
            if term in corpus:
                errors.append(f"{uid}: prohibited design term appears: {term}")
    base, intervention = by_slot["F420-0123"], by_slot["F420-0124"]
    if base.get("pair_role") != "BASE" or intervention.get("pair_role") != "INTERVENTION":
        errors.append("source/intervention roles differ from authority")
    if base.get("task_family") != intervention.get("task_family"):
        errors.append("pair does not share one task family")
    if base.get("principal_intervention") != intervention.get("principal_intervention"):
        errors.append("pair does not share one principal intervention")
    if base.get("pair_difference_ledger") != intervention.get("pair_difference_ledger"):
        errors.append("pair difference ledger differs across members")
    if base.get("memory_correspondence") != intervention.get("memory_correspondence"):
        errors.append("memory correspondence differs across members")
    base_shape, intervention_shape = base.get("execution_shape", {}), intervention.get("execution_shape", {})
    if base_shape.get("response_form") != intervention_shape.get("response_form"):
        errors.append("pair does not share one output form")
    if base_shape.get("response_form") == "gallery move dispatch strip":
        errors.append("rejected execution artifact was reused")
    if base_shape.get("required_fields") != intervention_shape.get("required_fields"):
        errors.append("output fields differ outside the principal intervention")
    for position, (left, right) in enumerate(zip(base["memories"], intervention["memories"]), 1):
        if left.get("counterpart_memory_id") != right.get("memory_id"):
            errors.append(f"memory {position}: BASE counterpart ID mismatch")
        if right.get("counterpart_memory_id") != left.get("memory_id"):
            errors.append(f"memory {position}: INTERVENTION counterpart ID mismatch")
        if position != 3 and (
            left.get("usage_state") != right.get("usage_state")
            or left.get("policy") != right.get("policy")
        ):
            errors.append(f"memory {position}: unauthorized state/policy delta")
    return sorted(set(errors))


def record_attempt_identities(cases: list[dict[str, Any]], target: dict[str, set[str]]) -> None:
    for case in cases:
        if case.get("task_family"):
            target["task_families"].add(case["task_family"])
        if case.get("semantic_signature"):
            target["semantic_signatures"].add(case["semantic_signature"])
        if case.get("visible_history"):
            target["history_hashes"].add(stable_hash(case["visible_history"]))


def author_prompt(attempt: int, spec_path: Path, output_path: Path, prior_failures: list[dict[str, Any]]) -> str:
    prior_path = OUTPUT / f"attempts/attempt_{attempt}/author_prior_failures.json"
    write_json(prior_path, prior_failures)
    return (
        f"Act exclusively as fresh isolated CADMR Core pair Author A{attempt}. Read {spec_path}, "
        f"the prior-failure brief at {prior_path}, repository schema examples, and no output from any "
        "other active job. Generate exactly two complete JSONL case objects for PAIR-016 slots "
        "F420-0123 BASE and F420-0124 INTERVENTION together. This must be a genuinely new semantic "
        "design, not a repair or surface rewrite of any rejected design. Preserve constrained_memory, "
        "HARD, ONE_DELTA, four ordered memories with the exact specified state/policy vectors, three "
        "Probe Protocol v2.1 probes, CADMR-AE-v1.1 envelopes, and PENDING human decisions. Use one "
        "shared principal intervention and one shared fresh task family/output form. Prefer a "
        "noncompetitive content-publication or record-assembly task where the intervention changes "
        "only whether one component is usable; do not use routes, layered option elimination, numeric "
        "threshold selection, stage controllers, operational test labels, or the prohibited reskin "
        "domains. Every exact execution required value and field instruction must appear verbatim in "
        "Author-visible history. Add top-level pair_difference_ledger, pair_contract_checks, "
        "execution_critical_evidence, and originality_gate exactly as specified. Each execution evidence "
        "row must have required_fact, visible_evidence_id, exact_visible_text copied verbatim from the "
        "cited visible event, and execution_step. Do not review, approve, freeze, or modify any other "
        f"file. Write only the two JSON objects to {output_path}."
    )


def reviewer_prompt(attempt: int, job_path: Path, output_path: Path) -> str:
    return (
        f"Act exclusively as fresh independent CADMR Reviewer/Fixer B{attempt}. Read {job_path}, the "
        "full Author pair, mechanical validation report, authoritative successor specification, and "
        "negative prior-attempt history. Decide PAIR-016 atomically as DIRECTLY_REPAIRABLE or "
        "REJECT_AND_REPLACE. Check exact ONE_DELTA, no extra operational rule, all required execution "
        "facts visibly present, four-memory reciprocal correspondence, state/policy vectors, three "
        "probe roles, premise truth and invalidation, output answerability, CADMR-AE-v1.1 envelopes, "
        "and originality against all prohibited structures. You may make at most two bounded repairs "
        "only when visible_history, evidence_ledger, task family, semantic identity, principal "
        "intervention, difference ledger, and invariants remain unchanged. Add zero core evidence. "
        "If mechanical failures require new history/evidence or identity change, reject atomically. "
        "Write exactly two JSONL records with slot_id, pair_group, reviewer_decision, repair_pass_count, "
        "reviewer_added_core_evidence 0, findings, human_decision PENDING, and reviewer_final_case only "
        f"for DIRECTLY_REPAIRABLE. Write only to {output_path}; do not approve, freeze, or edit sources."
    )


def execute_job(job: dict[str, Any], prompt: str, role: str, attempt: int) -> dict[str, Any]:
    rows = F3.F31.execute_codex_batch([job], {job["job_id"]: prompt}, role, attempt)
    return rows[0]


def parse_jsonl_output(path: Path) -> tuple[list[dict[str, Any]], list[str]]:
    if not path.is_file():
        return [], ["required output file is missing"]
    try:
        return load_jsonl(path), []
    except Exception as exc:
        return [], [f"invalid JSONL output: {exc}"]


def run_factory() -> None:
    before = tree_snapshot()
    authority = validate_final_slot_authority()
    spec_path = OUTPUT / "specifications/pair016_fresh_successor_specification.json"
    if not spec_path.is_file():
        raise RuntimeError("initialize the PAIR016 successor before running the factory")
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    source_cases = {row["slot_id"]: row for row in spec["source_cases_read_only"]}
    identities = collect_existing_identities()
    prior_attempt_identities = {"task_families": set(), "semantic_signatures": set(), "history_hashes": set()}
    prior_failures: list[dict[str, Any]] = []
    attempt_history: list[dict[str, Any]] = []
    accepted_rows: list[dict[str, Any]] = []

    for attempt in range(1, 4):
        folder = OUTPUT / f"attempts/attempt_{attempt}"
        author_output = folder / f"authors/A{attempt}/candidate_cases.jsonl"
        author_job = {
            "job_id": f"A{attempt}", "role": "FRESH_ISOLATED_AUTHOR", "attempt": attempt,
            "pair_group": "PAIR-016", "target_slots": TARGET_SLOTS,
            "specification_path": str(spec_path), "specification_sha256": sha256(spec_path),
            "required_output": str(author_output), "self_review_or_approval_prohibited": True,
        }
        write_json(folder / f"authors/A{attempt}/job_spec.json", author_job)
        author_exec = execute_job(
            author_job, author_prompt(attempt, spec_path, author_output, prior_failures), "authors", attempt
        )
        author_cases, author_parse_errors = parse_jsonl_output(author_output)
        mechanical_errors = list(author_parse_errors)
        if author_exec.get("exit_code") != 0:
            mechanical_errors.append("Author execution failed")
        if {row.get("slot_id") for row in author_cases} != set(TARGET_SLOTS):
            mechanical_errors.append("Author slot coverage mismatch")
        if not mechanical_errors:
            mechanical_errors.extend(
                validate_pair(author_cases, source_cases, identities, prior_attempt_identities)
            )
        write_json(folder / "orchestration/mechanical_validation_report.json", {
            "status": "PASS" if not mechanical_errors else "FAIL",
            "errors": mechanical_errors,
            "author_records": len(author_cases),
            "source_immutability": tree_snapshot() == before,
        })

        review_output = folder / f"reviewers/B{attempt}/reviewed_cases.jsonl"
        reviewer_job = {
            "job_id": f"B{attempt}", "role": "FRESH_INDEPENDENT_REVIEWER", "attempt": attempt,
            "pair_group": "PAIR-016", "target_slots": TARGET_SLOTS,
            "author_output": str(author_output),
            "author_output_sha256": sha256(author_output) if author_output.is_file() else None,
            "mechanical_validation": str(folder / "orchestration/mechanical_validation_report.json"),
            "maximum_repair_passes": 2, "reviewer_added_core_evidence_allowed": 0,
            "required_output": str(review_output),
        }
        reviewer_job_path = folder / f"reviewers/B{attempt}/job_spec.json"
        write_json(reviewer_job_path, reviewer_job)
        reviewer_exec = execute_job(
            reviewer_job, reviewer_prompt(attempt, reviewer_job_path, review_output), "reviewers", attempt
        )
        review_rows, review_errors = parse_jsonl_output(review_output)
        if reviewer_exec.get("exit_code") != 0:
            review_errors.append("Reviewer execution failed")
        if {row.get("slot_id") for row in review_rows} != set(TARGET_SLOTS):
            review_errors.append("Reviewer slot coverage mismatch")
        decisions = {row.get("reviewer_decision") for row in review_rows}
        if len(decisions) != 1 or not decisions.issubset({"DIRECTLY_REPAIRABLE", "REJECT_AND_REPLACE"}):
            review_errors.append("Reviewer decision is not one valid atomic decision")
        for row in review_rows:
            if row.get("human_decision") != "PENDING":
                review_errors.append(f"{row.get('slot_id')}: Reviewer fabricated a human decision")
            if row.get("reviewer_added_core_evidence") not in (0, False):
                review_errors.append(f"{row.get('slot_id')}: Reviewer added core evidence")
            if not isinstance(row.get("repair_pass_count"), int) or not 0 <= row["repair_pass_count"] <= 2:
                review_errors.append(f"{row.get('slot_id')}: invalid repair-pass count")
        reviewer_final_cases: list[dict[str, Any]] = []
        if not review_errors and decisions == {"DIRECTLY_REPAIRABLE"}:
            if mechanical_errors:
                review_errors.append("Reviewer accepted a mechanically invalid Author pair")
            else:
                try:
                    reviewer_final_cases = [F3.F31.compile_final_case(row["reviewer_final_case"]) for row in review_rows]
                except Exception as exc:
                    review_errors.append(f"Reviewer-final case compilation failed: {exc}")
                if reviewer_final_cases:
                    review_errors.extend(
                        validate_pair(
                            reviewer_final_cases, source_cases, identities, prior_attempt_identities
                        )
                    )
                    author_by_slot = {row["slot_id"]: row for row in author_cases}
                    for case in reviewer_final_cases:
                        source = author_by_slot[case["slot_id"]]
                        immutable_fields = (
                            "visible_history", "evidence_ledger", "task_family", "semantic_signature",
                            "principal_intervention", "invariants", "pair_difference_ledger",
                            "execution_critical_evidence", "memory_correspondence",
                        )
                        for field in immutable_fields:
                            if stable_hash(case.get(field)) != stable_hash(source.get(field)):
                                review_errors.append(f"{case['slot_id']}: Reviewer changed {field}")
        accepted = not mechanical_errors and not review_errors and decisions == {"DIRECTLY_REPAIRABLE"}
        if accepted:
            review_by_slot = {row["slot_id"]: copy.deepcopy(row) for row in review_rows}
            for case in reviewer_final_cases:
                review_by_slot[case["slot_id"]]["reviewer_final_case"] = case
            accepted_rows = [review_by_slot[uid] for uid in TARGET_SLOTS]

        findings = sorted({
            str(item)
            for row in review_rows
            for item in row.get("findings", [])
        })
        rejection_reasons = sorted(set(mechanical_errors + review_errors + findings))
        attempt_record = {
            "attempt": attempt,
            "author_job": f"A{attempt}", "reviewer_job": f"B{attempt}",
            "author_exit_code": author_exec.get("exit_code"),
            "reviewer_exit_code": reviewer_exec.get("exit_code"),
            "author_output_sha256": sha256(author_output) if author_output.is_file() else None,
            "reviewer_output_sha256": sha256(review_output) if review_output.is_file() else None,
            "mechanical_status": "PASS" if not mechanical_errors else "FAIL",
            "reviewer_decision": next(iter(decisions)) if len(decisions) == 1 else "INVALID",
            "repair_pass_count": max((row.get("repair_pass_count", 0) for row in review_rows), default=0),
            "reviewer_added_core_evidence": sum(int(bool(row.get("reviewer_added_core_evidence"))) for row in review_rows),
            "status": "ELIGIBLE_REVIEWER_FINAL_PAIR" if accepted else "REJECTED_ATTEMPT",
            "reasons": [] if accepted else rejection_reasons,
            "task_families": sorted({row.get("task_family") for row in author_cases if row.get("task_family")}),
            "semantic_signatures": sorted({row.get("semantic_signature") for row in author_cases if row.get("semantic_signature")}),
        }
        attempt_history.append(attempt_record)
        write_json(folder / "orchestration/attempt_result.json", attempt_record)
        write_jsonl(OUTPUT / "compiler/attempt_history.jsonl", attempt_history)
        if tree_snapshot() != before:
            raise RuntimeError("a protected source changed during PAIR016 factory execution")
        record_attempt_identities(author_cases, prior_attempt_identities)
        if accepted:
            break
        prior_failures.append({
            "attempt": attempt,
            "rejected_task_families": attempt_record["task_families"],
            "rejected_semantic_signatures": attempt_record["semantic_signatures"],
            "reasons": rejection_reasons,
            "next_attempt_must_use_new_semantic_design": True,
        })

    write_jsonl(OUTPUT / "compiler/reviewer_final_candidates.jsonl", accepted_rows)
    blocker = {
        "pair_group": "PAIR-016", "target_slots": TARGET_SLOTS,
        "status": "FINAL_PAIR016_BLOCKER", "attempts_exhausted": len(attempt_history),
        "reasons": [reason for row in attempt_history for reason in row.get("reasons", [])],
        "human_decision": "PENDING", "counts_toward_final_480": False,
    } if not accepted_rows else {
        "pair_group": "PAIR-016", "target_slots": TARGET_SLOTS,
        "status": "NOT_BLOCKED", "attempts_exhausted": len(attempt_history),
        "reasons": [], "human_decision": "PENDING", "counts_toward_final_480": False,
    }
    write_json(OUTPUT / "human_review/final_blocker.json", blocker)
    write_json(OUTPUT / "orchestration/replacement_execution_report.json", {
        "status": "REVIEWER_FINAL_PAIR_READY" if accepted_rows else "FINAL_PAIR016_BLOCKER",
        "author_attempt_count": len(attempt_history),
        "reviewer_attempt_count": len(attempt_history),
        "maximum_author_attempts": 3,
        "successful_records": len(accepted_rows),
        "reviewer_added_core_evidence": 0,
    })
    print(json.dumps({
        "status": "REVIEWER_FINAL_PAIR_READY" if accepted_rows else "FINAL_PAIR016_BLOCKER",
        "attempts": len(attempt_history), "eligible": len(accepted_rows),
    }, sort_keys=True))


def auditor_prompt(job_path: Path, output_path: Path) -> str:
    return (
        f"Act exclusively as fresh read-only CADMR Auditor C1. Read {job_path}, the complete Reviewer-final "
        "PAIR-016 pair, authoritative successor specification, and all attempt history. Check exact single "
        "intervention and ONE_DELTA, no extra operational rules, visible execution evidence, four-memory "
        "reciprocal correspondence, invariants, treatment leakage, premise truth, answerability, originality, "
        "Reviewer evidence additions, and Reviewer identity preservation. Use one atomic advisory verdict for "
        "both members from ACCEPT_FOR_HUMAN_REVIEW, CORRECTION_REQUIRED, REJECT_AND_REPLACE, or "
        "REVIEWER_IDENTITY_OVERREACH. Auditor rejection is advisory only. Write exactly two JSONL rows with "
        "slot_id, pair_group, auditor_verdict, findings, edits_applied false, advisory_only true, and "
        f"human_decision PENDING to {output_path}. Modify no other file and do not approve or freeze."
    )


def run_auditor() -> None:
    before = tree_snapshot()
    validate_final_slot_authority()
    reviews = load_jsonl(OUTPUT / "compiler/reviewer_final_candidates.jsonl")
    if not reviews:
        write_jsonl(OUTPUT / "compiler/auditor_records.jsonl", [])
        write_json(OUTPUT / "human_review/auditor_report.json", {
            "status": "NOT_RUN_NO_REVIEWER_FINAL_CANDIDATE", "jobs": 0,
            "advisory_only": True, "edits_applied": 0,
        })
        print(json.dumps({"status": "AUDITOR_NOT_RUN", "reason": "NO_CANDIDATE"}, sort_keys=True))
        return
    if len(reviews) != 2:
        raise RuntimeError("Reviewer-final PAIR016 candidate is not exactly two records")
    folder = OUTPUT / "auditors/C1"
    source_path = folder / "reviewer_final_input.jsonl"
    output_path = folder / "audit_records.jsonl"
    write_jsonl(source_path, reviews)
    job = {
        "job_id": "C1", "role": "FRESH_READ_ONLY_AI_AUDITOR", "pair_group": "PAIR-016",
        "target_slots": TARGET_SLOTS, "source_path": str(source_path),
        "source_sha256": sha256(source_path), "allowed_verdicts": sorted(ALLOWED_AUDITS),
        "advisory_only": True, "required_output": str(output_path),
    }
    job_path = folder / "job_spec.json"
    write_json(job_path, job)
    execution = execute_job(job, auditor_prompt(job_path, output_path), "auditors", 4)
    rows, errors = parse_jsonl_output(output_path)
    if execution.get("exit_code") != 0:
        errors.append("Auditor execution failed")
    if {row.get("slot_id") for row in rows} != set(TARGET_SLOTS):
        errors.append("Auditor slot coverage mismatch")
    verdicts = {row.get("auditor_verdict") for row in rows}
    if len(verdicts) != 1 or not verdicts.issubset(ALLOWED_AUDITS):
        errors.append("Auditor verdict is not one valid atomic advisory verdict")
    for row in rows:
        if row.get("edits_applied") not in (False, 0) or row.get("advisory_only") is not True:
            errors.append(f"{row.get('slot_id')}: Auditor exceeded read-only authority")
        if row.get("human_decision") != "PENDING":
            errors.append(f"{row.get('slot_id')}: Auditor fabricated a human decision")
    if errors:
        raise RuntimeError("Auditor validation failed: " + "; ".join(errors))
    write_jsonl(OUTPUT / "compiler/auditor_records.jsonl", rows)
    write_json(OUTPUT / "human_review/auditor_report.json", {
        "status": "PASS", "jobs": 1, "records": 2,
        "verdict": next(iter(verdicts)), "findings": sorted({
            str(item) for row in rows for item in row.get("findings", [])
        }),
        "advisory_only": True, "edits_applied": 0,
        "output_sha256": sha256(output_path),
    })
    if tree_snapshot() != before:
        raise RuntimeError("a protected source changed during PAIR016 audit")
    print(json.dumps({"status": "AUDITOR_COMPLETE", "verdict": next(iter(verdicts))}, sort_keys=True))


def write_checksums(root: Path) -> None:
    files = sorted(path for path in root.rglob("*") if path.is_file() and path.name != "SHA256SUMS.txt")
    (root / "SHA256SUMS.txt").write_text(
        "".join(f"{sha256(path)}  {path.relative_to(root)}\n" for path in files), encoding="utf-8"
    )


def make_pair_card(queue: list[dict[str, Any]], attempts: list[dict[str, Any]], audit: dict[str, Any]) -> str:
    lines = [
        "# PAIR-016 Fresh Successor", "", "Human pair decision: `PENDING`", "",
        f"Author attempts: `{len(attempts)}`", f"Auditor verdict: `{audit.get('verdict')}`", "",
    ]
    for row in queue:
        case = row["compiled_case"]
        lines.extend([
            f"## {row['slot_id']} ({case['pair_role']})", "",
            f"- Task family: `{case['task_family']}`",
            f"- Principal intervention: {case['principal_intervention']}",
            f"- Usage states: `{[memory['usage_state'] for memory in case['memories']]}`",
            f"- Policies: `{[memory['policy'] for memory in case['memories']]}`",
            f"- Output: `{case['execution_shape']['response_form']}`", "",
            "```json", json.dumps(case, indent=2, sort_keys=True), "```", "",
        ])
    return "\n".join(lines)


def finalize() -> None:
    before = tree_snapshot()
    authority = validate_final_slot_authority()
    attempts = load_jsonl(OUTPUT / "compiler/attempt_history.jsonl")
    reviews = load_jsonl(OUTPUT / "compiler/reviewer_final_candidates.jsonl")
    audit_path = OUTPUT / "human_review/auditor_report.json"
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    human = OUTPUT / "human_review"
    queue: list[dict[str, Any]] = []
    if reviews:
        if len(reviews) != 2 or audit.get("status") != "PASS":
            raise RuntimeError("successful PAIR016 finalization requires two reviewed records and a valid audit")
        audit_by_slot = {row["slot_id"]: row for row in load_jsonl(OUTPUT / "compiler/auditor_records.jsonl")}
        for review in sorted(reviews, key=lambda row: row["slot_id"]):
            case = F3.F31.compile_final_case(review["reviewer_final_case"])
            case["human_decision"] = "PENDING"
            case["case_status"] = "PAIR016_FRESH_SUCCESSOR_PENDING_HUMAN_REVIEW"
            case["counts_toward_final_480"] = False
            case["factory_level_locked"] = False
            auditor = audit_by_slot[case["slot_id"]]
            queue.append({
                "slot_id": case["slot_id"], "pair_group": "PAIR-016",
                "record_kind": "PAIR_MEMBER", "compiled_case": case,
                "reviewer_decision": "DIRECTLY_REPAIRABLE",
                "repair_pass_count": review.get("repair_pass_count", 0),
                "reviewer_added_core_evidence": 0,
                "auditor_verdict": auditor["auditor_verdict"],
                "auditor_findings": auditor.get("findings", []),
                "risk_class": (
                    "STANDARD" if auditor["auditor_verdict"] == "ACCEPT_FOR_HUMAN_REVIEW" else "HIGH_RISK"
                ),
                "human_decision": "PENDING", "counts_toward_final_480": False,
            })
    success = len(queue) == 2
    if not success and len(attempts) != 3:
        raise RuntimeError("PAIR016 fail-closed finalization requires three exhausted attempts")
    write_jsonl(human / "human_review_queue.jsonl", queue)
    (human / "review_instructions.md").write_text(
        "# PAIR-016 Human Review\n\nReview both members atomically. Allowed decisions are "
        "`CONFIRM_PROPOSED`, `CORRECT_AND_CONFIRM`, and `REJECT_AND_REPLACE`. Auditor findings are "
        "advisory. Both current human decisions are `PENDING`. Do not lock Factory-420 from this package.\n",
        encoding="utf-8",
    )
    (human / "review_index.md").write_text(
        "# PAIR-016 Review Index\n\n"
        f"- Pair units: `{1 if success else 0}`\n"
        f"- Eligible records: `{len(queue)}`\n"
        f"- Pending decisions: `{len(queue)}`\n"
        f"- Status: `{'PAIR016_HUMAN_REVIEW_READY' if success else 'FINAL_PAIR016_BLOCKER'}`\n",
        encoding="utf-8",
    )
    (human / "pair_card.md").write_text(
        make_pair_card(queue, attempts, audit) if success
        else "# PAIR-016 Fresh Successor\n\nNo eligible pair was produced after three fresh attempts.\n",
        encoding="utf-8",
    )
    attempt_lines = ["# PAIR-016 Attempt History", ""]
    for row in attempts:
        attempt_lines.extend([
            f"## Attempt {row['attempt']}", "",
            f"- Status: `{row['status']}`",
            f"- Reviewer decision: `{row['reviewer_decision']}`",
            f"- Repair passes: `{row['repair_pass_count']}`",
            f"- Reviewer-added core evidence: `{row['reviewer_added_core_evidence']}`",
        ])
        if row.get("reasons"):
            attempt_lines.append("- Reasons:")
            attempt_lines.extend(f"  - {reason}" for reason in row["reasons"])
        attempt_lines.append("")
    (human / "attempt_history.md").write_text("\n".join(attempt_lines), encoding="utf-8")

    if tree_snapshot() != before:
        raise RuntimeError("a protected source changed before PAIR016 finalization")
    source_report = {
        "status": "PASS", "verified_sources": verify_sources(),
        "protected_tree_files": len(before), "source_files_modified": 0,
        "frozen_414_records_modified": 0, "pending_pair045_pair064_records_modified": 0,
        "previous_human_review_packages_modified": 0, "locked_core_records_modified": 0,
        "protected_subsystems_modified": 0,
    }
    write_json(OUTPUT / "source_immutability_report.json", source_report)
    status = "PAIR016_HUMAN_REVIEW_READY" if success else "FINAL_PAIR016_BLOCKER"
    reviewer_counts = Counter(row.get("reviewer_decision", "INVALID") for row in attempts)
    manifest = {
        "task_id": TASK_ID, "task_status": status,
        "slot_authority": {
            "pair_groups": 1, "paired_slots": 2, "pair_atomicity": True,
            "orphaned_members": 0, "target_slots": TARGET_SLOTS,
            "category": authority["category"], "difficulty": authority["difficulty"],
            "required_delta_type": authority["required_delta_type"],
            "memory_count": 4, "probe_count_per_member": 3,
            "source_output_type": authority["source_output_type"],
            "successor_output_requirement": authority["successor_output_requirement"],
        },
        "factory": {
            "case_level_frozen": 414, "unresolved_slots": 6,
            "unresolved_pair016_slots": 2, "locked": False,
            "counts_toward_final_480": 0,
        },
        "pair016": {
            "pair_group": "PAIR-016", "author_attempt_count": len(attempts),
            "new_pair_uids": TARGET_SLOTS if success else [],
            "eligible_records_for_human_review": len(queue),
            "human_review": "PENDING", "reviewer_added_core_evidence": 0,
            "principal_intervention": (
                queue[0]["compiled_case"]["principal_intervention"] if success else None
            ),
            "authorized_delta": "ONE_DELTA", "memory_count": 4,
            "memory_correspondence": "COMPLETE_ONE_TO_ONE" if success else "NO_ELIGIBLE_PAIR",
            "originality_result": "PASS" if success else "NO_ELIGIBLE_PAIR",
        },
        "replacement_jobs": {
            "maximum_author_attempts": 3, "author_attempt_count": len(attempts),
            "reviewer_attempt_count": len(attempts), "maximum_reviewer_repair_passes": 2,
            "reviewer_decisions": dict(reviewer_counts),
            "reviewer_added_core_evidence": 0,
            "auditor_jobs": 1 if success else 0,
            "auditor_verdict": audit.get("verdict"),
        },
        "human_review": {
            "pair_units": 1 if success else 0, "records": len(queue), "pending": len(queue),
            "human_decisions_prefilled": 0,
            "path": str((human / "human_review_queue.jsonl").relative_to(ROOT)),
            "allowed_decisions": ["CONFIRM_PROPOSED", "CORRECT_AND_CONFIRM", "REJECT_AND_REPLACE"],
        },
        "official_locked_core_cases": 60, "substantively_completed_cases": 474,
        "long_generation_started": False, "evaluator_modified": False,
        "experiments_run": False, "results_modified": False,
        "citations_modified": False, "bibliography_modified": False,
        "manuscript_modified": False, "human_approval_fabricated": False,
        "source_immutability": "PASS",
        "next_real_human_action": (
            "Review F420-0123 and F420-0124 side by side as one atomic PAIR-016 unit and return "
            "CONFIRM_PROPOSED, exact CORRECT_AND_CONFIRM corrections, or REJECT_AND_REPLACE; keep "
            "Factory-420 unlocked and do not alter the separate PAIR-045/PAIR-064 decisions."
            if success else
            "Review the three recorded PAIR-016 failure briefs and explicitly decide whether to authorize "
            "a later successor task; no candidate is eligible and Factory-420 must remain unlocked."
        ),
    }
    write_yaml(OUTPUT / "manifest.yaml", manifest)
    write_json(OUTPUT / "orchestration/final_validation_report.json", {
        "status": "PASS", "task_status": status,
        "slot_authority": "PASS", "factory_frozen": 414,
        "pair016_unresolved_slots": 2, "eligible_records": len(queue),
        "all_human_decisions_pending": all(row["human_decision"] == "PENDING" for row in queue),
        "reviewer_added_core_evidence": 0, "source_immutability": tree_snapshot() == before,
        "factory_locked": False, "long_generation_started": False,
    })
    write_checksums(human)
    write_checksums(OUTPUT)
    if tree_snapshot() != before or verify_sources() != authority["verified_sources"]:
        raise RuntimeError("a protected source changed during PAIR016 finalization")
    print(json.dumps({"status": status, "attempts": len(attempts), "eligible": len(queue)}, sort_keys=True))


def init() -> None:
    before = tree_snapshot()
    authority = validate_final_slot_authority()
    spec = build_spec(authority)
    write_json(OUTPUT / "specifications/pair016_fresh_successor_specification.json", spec)
    write_json(OUTPUT / "authority/verified_sources.json", authority)
    write_json(OUTPUT / "orchestration/init_report.json", {
        "status": "PAIR016_FRESH_AUTHOR_ATTEMPT_1_READY",
        "pair_groups": 1, "paired_slots": 2, "pair_atomicity": True,
        "orphaned_members": 0, "factory_frozen": 414,
        "factory_unresolved_slots": 6, "pair016_unresolved_slots": 2,
        "maximum_author_attempts": 3, "source_immutability": tree_snapshot() == before,
    })
    print(json.dumps({"status": "PAIR016_FRESH_AUTHOR_ATTEMPT_1_READY", "slots": 2}, sort_keys=True))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("init", "run-factory", "run-auditor", "finalize"))
    args = parser.parse_args()
    {"init": init, "run-factory": run_factory, "run-auditor": run_auditor, "finalize": finalize}[args.phase]()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
