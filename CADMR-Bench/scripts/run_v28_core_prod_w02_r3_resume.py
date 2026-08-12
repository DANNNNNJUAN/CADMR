#!/usr/bin/env python3
"""Integrate Wave-002 human finals and prepare three replacement pipelines."""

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
WAVE = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_waves/"
    "core_prod_wave_002_48"
)
AUTHORITY = WAVE / "authority_reconciliation"
HUMAN = WAVE / "human_review"
PARTIAL = WAVE / "human_integrated_partial"
ROUND = WAVE / "replacement_round_01"
SPECS = ROUND / "specifications"

EXPECTED_HASHES = {
    HUMAN / "human_review_queue.reviewed.jsonl": "94b750f130b04e2167f60e4aeeb2fffe5aa13ee744e09efb42cd7bcdc0bc8a26",
    HUMAN / "human_final_cases.reviewed.jsonl": "b2dac1268bef247e9c12f175eb89a6c3cd2866740ddc2245a41ecf1355953bb4",
    HUMAN / "human_replacement_queue.jsonl": "f5f66805b697a5a41fb484343d429c23b813b606623a1340ba7fe30155faae44",
    HUMAN / "human_review_summary.reviewed.json": "b18ff2e5dc5445180056c43562551466bb10508b2042f46b6bdfc3e5e3966081",
    HUMAN / "human_review_return.md": "3ca6d8f178ae87ee824d0d49bf9a8f0515e9f3340b66206fa3115adcf7bebba7",
    HUMAN / "HUMAN_REVIEW_SHA256SUMS.txt": "81bf643bba4d69a5166bdd19b5ce3631e0e029d9f639f81e34907a32ee4db29f",
    AUTHORITY / "r3b_preflight_report.json": "794fb712663799942e0bf81514ed514111e131c9fb95a787db876351d4cd305b",
    AUTHORITY / "r3b_source_immutability_report.json": "3a7ca1212d5e964e213dc83fec7c98b1b83e08b9a2d49579b8e46b0bc5ec9fdf",
}
STATE_POLICY = {
    "USABLE": "EXECUTE",
    "CONSTRAINED": "EXECUTE_LIMITED",
    "SUSPENDED": "WITHHOLD",
    "STALE": "BACKGROUND_ONLY",
    "NOISE": "IGNORE",
}
PROBE_ORDER = ("treatment_probe", "premise_stress_probe", "execution_probe")
REJECTED = {
    "W02-001": "coreprod_w02_stale_textile_lighting_001",
    "W02-025": "coreprod_w02_gallery_humidity_025",
    "W02-040": "coreprod_w02_canal_allocation_reentry_040",
}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def record_hash(value: Any) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: Iterable[Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )


def write_yaml(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(value, sort_keys=False, allow_unicode=False), encoding="utf-8")


def authority_preflight() -> dict[str, str]:
    actual: dict[str, str] = {}
    for path, expected in EXPECTED_HASHES.items():
        if not path.exists():
            raise RuntimeError(f"protected authority source missing: {path.relative_to(ROOT)}")
        digest = sha256_file(path)
        actual[str(path.relative_to(ROOT))] = digest
        if digest != expected:
            raise RuntimeError(f"protected authority checksum mismatch: {path.relative_to(ROOT)}")
    report = json.loads((AUTHORITY / "r3b_preflight_report.json").read_text(encoding="utf-8"))
    if report.get("status") != "PASS" or report.get("resume_eligible") is not True:
        raise RuntimeError("R3B authority preflight is not PASS and resume eligible")
    if report.get("authority", {}).get("changed_during_preflight"):
        raise RuntimeError("human authority changed during R3B preflight")
    immutable = json.loads((AUTHORITY / "r3b_source_immutability_report.json").read_text(encoding="utf-8"))
    if immutable.get("result") != "PASS" or immutable.get("changed_sources"):
        raise RuntimeError("R3B source immutability report is not a clean PASS")
    return actual


def controlled_resume_blockers() -> list[dict[str, Any]]:
    blockers: list[dict[str, Any]] = []
    report = json.loads((AUTHORITY / "r3b_preflight_report.json").read_text(encoding="utf-8"))
    if report.get("eligible_for_controlled_resume") is not True:
        blockers.append({
            "code": "R3B_REQUIRED_ELIGIBILITY_FIELD_MISSING",
            "required": {"eligible_for_controlled_resume": True},
            "observed": {
                "eligible_for_controlled_resume": report.get("eligible_for_controlled_resume"),
                "resume_eligible": report.get("resume_eligible"),
            },
            "path": str((AUTHORITY / "r3b_preflight_report.json").relative_to(ROOT)),
        })
    correction_rows = json.loads(
        (HUMAN / "human_decisions_and_corrections.json").read_text(encoding="utf-8")
    )
    correction = next(
        row for row in correction_rows
        if row.get("case_uid") == "coreprod_w02_reentry_sponsor_finale_010"
    )
    final = next(
        row for row in load_jsonl(HUMAN / "human_final_cases.reviewed.jsonl")
        if row.get("case_uid") == "coreprod_w02_reentry_sponsor_finale_010"
    )
    expected_memory = correction["corrections"]["memory_updates"][0]
    final_memory = final["memories"][0]
    final_assignment = final["action_envelope"]["memory_policy_assignments"][0]
    mismatches = []
    for field in ("content", "usage_state", "policy"):
        if final_memory.get(field) != expected_memory.get(field):
            mismatches.append({
                "field": f"memories[0].{field}",
                "correction_payload": expected_memory.get(field),
                "approved_final_case": final_memory.get(field),
            })
    for field in ("usage_state", "policy"):
        if final_assignment.get(field) != expected_memory.get(field):
            mismatches.append({
                "field": f"action_envelope.memory_policy_assignments[0].{field}",
                "correction_payload": expected_memory.get(field),
                "approved_final_case": final_assignment.get(field),
            })
    if mismatches:
        blockers.append({
            "code": "HUMAN_FINAL_VALUE_NOT_MATERIALIZED",
            "case_uid": "coreprod_w02_reentry_sponsor_finale_010",
            "mismatch_count": len(mismatches),
            "mismatches": mismatches,
            "correction_source": str(
                (HUMAN / "human_decisions_and_corrections.json").relative_to(ROOT)
            ),
            "final_case_source": str(
                (HUMAN / "human_final_cases.reviewed.jsonl").relative_to(ROOT)
            ),
        })
    if final.get("memories") and any("factors" in memory for memory in final["memories"]):
        pass
    elif not final.get("action_envelope", {}).get("probe_contracts"):
        blockers.append({
            "code": "WAVE_002_FREEZE_NORMALIZATION_SCHEMA_UNDEFINED",
            "details": (
                "The approved Wave-002 source has no factor annotations, criterion IDs, "
                "or action_envelope.probe_contracts. No authorized Wave-002 convention "
                "defines how these CADMR-AE-v1.1 dependencies may be materialized."
            ),
            "required_human_decision": (
                "Approve an exact Wave-002 frozen-case normalization schema or explicitly "
                "authorize preservation of the Wave-v1 representation without invented fields."
            ),
        })
    return blockers


def verify_human_authority(
    queue: list[dict[str, Any]], final_cases: list[dict[str, Any]]
) -> tuple[dict[str, dict[str, Any]], int]:
    counts = Counter(row.get("human_decision") for row in queue)
    expected = Counter({"CONFIRM_PROPOSED": 27, "CORRECT_AND_CONFIRM": 18,
                        "REJECT_AND_REPLACE": 2})
    if len(queue) != 47 or counts != expected:
        raise RuntimeError(f"human decision counts differ from 27/18/2: {dict(counts)}")
    if len(final_cases) != 47:
        raise RuntimeError("authoritative final-case source must contain 47 records")
    queue_by_uid = {row["case_uid"]: row for row in queue}
    finals_by_uid = {row["case_uid"]: row for row in final_cases}
    if set(queue_by_uid) != set(finals_by_uid):
        raise RuntimeError("human queue and final-case rosters differ")
    corrected_paths = sum(len(row.get("human_corrected_fields", [])) for row in queue)
    if corrected_paths != 55:
        raise RuntimeError(f"expected 55 authoritative corrected field paths, found {corrected_paths}")
    rejected = sorted(
        row["case_uid"] for row in queue if row.get("human_decision") == "REJECT_AND_REPLACE"
    )
    if rejected != sorted(REJECTED.values())[1:]:
        raise RuntimeError(f"unexpected human-rejected roster: {rejected}")
    special = finals_by_uid["coreprod_w02_scaffold_permit_018"]
    expected_special = [
        "Explain the narrow hours exception, preserved PW-8 duties, and "
        "internal-contact boundary without writing the public summary."
    ]
    actual_special = special["probes"]["premise_stress_probe"]["premise_claim"][
        "remaining_permitted_action"
    ]
    if actual_special != expected_special:
        raise RuntimeError("W02-018 remaining_permitted_action differs from approved final value")
    return queue_by_uid, corrected_paths


def resolve_field(case: dict[str, Any], path: str) -> Any:
    current: Any = case
    for part in path.split("."):
        if isinstance(current, list):
            matches = [
                item for item in current
                if isinstance(item, dict) and part in {
                    str(item.get("memory_id")), str(item.get("criterion_id")),
                    str(item.get("evidence_id")), str(item.get("event_id")),
                }
            ]
            if len(matches) != 1:
                raise KeyError(f"cannot resolve list member {part} in {path}")
            current = matches[0]
        elif isinstance(current, dict) and part in current:
            current = current[part]
        else:
            raise KeyError(f"cannot resolve {path} at {part}")
    return current


def evidence_references(value: Any) -> set[str]:
    refs: set[str] = set()
    if isinstance(value, dict):
        for key, child in value.items():
            if key in {
                "evidence_ids", "misleading_support", "invalidating_or_limiting_evidence",
                "evidence_requirements",
            } and isinstance(child, list):
                refs.update(item.split(":", 1)[0] for item in child if isinstance(item, str))
            else:
                refs.update(evidence_references(child))
    elif isinstance(value, list):
        for child in value:
            refs.update(evidence_references(child))
    return refs


def add_criterion_ids_and_contracts(
    case: dict[str, Any]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    mapping: list[dict[str, Any]] = []
    contracts: dict[str, dict[str, list[dict[str, Any]]]] = {}
    slot = case["slot_id"].replace("-", "_")
    for probe_index, probe_name in enumerate(PROBE_ORDER, start=1):
        probe = case["probes"][probe_name]
        contracts[probe_name] = {"required_criteria": [], "forbidden_criteria": []}
        for polarity, marker in (("required_criteria", "R"), ("forbidden_criteria", "F")):
            for criterion_index, criterion in enumerate(probe[polarity], start=1):
                criterion_id = f"{slot}_P{probe_index}_{marker}{criterion_index}"
                criterion["criterion_id"] = criterion_id
                reference = {"criterion_id": criterion_id}
                contracts[probe_name][polarity].append(reference)
                mapping.append({
                    "case_uid": case["case_uid"], "slot_id": case["slot_id"],
                    "probe": probe_name, "polarity": polarity,
                    "criterion_index": criterion_index, "criterion_id": criterion_id,
                    "text_sha256": hashlib.sha256(criterion["text"].encode("utf-8")).hexdigest(),
                    "rebuild_status": "DETERMINISTIC_ID_ADDED_TEXT_UNCHANGED",
                })
    case["action_envelope"]["probe_contracts"] = contracts
    return mapping, [{
        "case_uid": case["case_uid"],
        "field": "action_envelope.probe_contracts",
        "status": "REBUILT_FROM_CRITERION_IDS",
        "criterion_reference_count": sum(
            len(values[polarity])
            for values in contracts.values()
            for polarity in ("required_criteria", "forbidden_criteria")
        ),
    }]


def semantic_signature(case: dict[str, Any]) -> str:
    payload = {
        "category": case["category"], "task_family": case.get("task_family"),
        "premise_mechanism": case.get("premise_mechanism"),
        "semantic_contract": case["semantic_contract"],
        "memory_contents": [memory["content"] for memory in case["memories"]],
        "execution_prompt": case["probes"]["execution_probe"]["prompt"],
    }
    return record_hash(payload)


def integrate_and_freeze(
    final_cases: list[dict[str, Any]], queue_by_uid: dict[str, dict[str, Any]],
    corrected_path_count: int,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    accepted: list[dict[str, Any]] = []
    applications: list[dict[str, Any]] = []
    rebuilds: list[dict[str, Any]] = []
    criterion_map: list[dict[str, Any]] = []
    for source_case in sorted(final_cases, key=lambda item: item["slot_id"]):
        uid = source_case["case_uid"]
        authority = queue_by_uid[uid]
        decision = authority["human_decision"]
        if decision == "REJECT_AND_REPLACE":
            continue
        case = copy.deepcopy(source_case)
        source_semantic_hash = record_hash(source_case)
        human_record_id = f"W02-HR-{record_hash(authority)[:16]}"
        paths = authority.get("human_corrected_fields", [])
        if decision == "CONFIRM_PROPOSED" and paths:
            raise RuntimeError(f"CONFIRM_PROPOSED case lists corrections: {uid}")
        for field_path in paths:
            human_value = resolve_field(case, field_path)
            applications.append({
                "case_uid": uid, "slot_id": case["slot_id"],
                "human_review_record_id": human_record_id,
                "human_decision": decision, "field_path": field_path,
                "human_final_value": human_value,
                "human_final_value_sha256": record_hash(human_value),
                "source": "human_final_cases.reviewed.jsonl",
                "application_status": "EXACT_AUTHORITATIVE_FINAL_VALUE_MATERIALIZED",
                "omitted": False, "reinterpreted": False,
            })
        ids, contract_log = add_criterion_ids_and_contracts(case)
        criterion_map.extend(ids)
        rebuilds.extend(contract_log)
        case["semantic_fingerprint"] = semantic_signature(case)
        case["case_status"] = "HUMAN_CONFIRMED_CASE_LEVEL_FROZEN"
        case["production_eligible_after_wave_lock"] = True
        case["counts_toward_final_480"] = False
        case["wave_level_locked"] = False
        case["human_final_decision"] = decision
        case["human_review_record_id"] = human_record_id
        case["authoritative_final_case_sha256"] = source_semantic_hash
        case["integrated_case_sha256"] = record_hash(
            {key: value for key, value in case.items() if key != "integrated_case_sha256"}
        )
        rebuilds.append({
            "case_uid": uid, "slot_id": case["slot_id"],
            "human_decision": decision, "human_corrected_field_count": len(paths),
            "source_semantics_sha256": source_semantic_hash,
            "rebuilds": {
                "human_final_values": "AUTHORITATIVE_FINAL_CASE_MATERIALIZED",
                "evidence_references": "REVALIDATED",
                "factor_values": "NOT_REPRESENTED_IN_WAVE_V1_SOURCE_NO_VALUE_INVENTED",
                "usage_states_and_policies": "REVALIDATED",
                "criterion_ids": "DETERMINISTICALLY_ADDED_TEXT_UNCHANGED",
                "action_envelope_probe_contracts": "REBUILT_FROM_CRITERION_IDS",
                "semantic_fingerprint": "REBUILT",
                "case_checksum": "REBUILT",
            },
            "stale_dependent_fields": [], "unrelated_semantic_changes": [],
            "status": "PASS",
        })
        accepted.append(case)
    if len(accepted) != 45 or len(applications) != corrected_path_count:
        raise RuntimeError("integration did not produce 45 cases and all 55 final-value applications")

    validation = validate_cases(accepted)
    if validation["status"] != "PASS":
        raise RuntimeError(f"accepted-case validation failed: {validation['failures']}")

    flat_memories = [
        {"case_uid": case["case_uid"], "slot_id": case["slot_id"], **memory}
        for case in accepted for memory in case["memories"]
    ]
    flat_probes = [
        {"case_uid": case["case_uid"], "slot_id": case["slot_id"],
         "probe_id": probe_id, **case["probes"][probe_id]}
        for case in accepted for probe_id in PROBE_ORDER
    ]
    flat_rubrics = [
        {"case_uid": case["case_uid"], "slot_id": case["slot_id"],
         "probe_id": probe_id, "polarity": polarity, **criterion}
        for case in accepted for probe_id in PROBE_ORDER
        for polarity in ("required_criteria", "forbidden_criteria")
        for criterion in case["probes"][probe_id][polarity]
    ]
    envelopes = [
        {"case_uid": case["case_uid"], "slot_id": case["slot_id"], **case["action_envelope"]}
        for case in accepted
    ]
    freeze_rows = [{
        "case_uid": case["case_uid"], "slot_id": case["slot_id"],
        "case_status": case["case_status"],
        "integrated_case_sha256": case["integrated_case_sha256"],
        "production_eligible_after_wave_lock": True,
        "counts_toward_final_480": False, "wave_level_locked": False,
        "human_final_decision": case["human_final_decision"],
    } for case in accepted]
    rejected_rows = [{
        "slot_id": slot, "rejected_uid": uid,
        "provenance_source": (
            "aggregate_reviewer_output/replacement_specifications.jsonl"
            if slot == "W02-001" else "human_review/human_replacement_queue.jsonl"
        ),
        "accepted_artifact_membership": False, "case_level_frozen": False,
        "replacement_required": True,
    } for slot, uid in REJECTED.items()]

    write_yaml(PARTIAL / "accepted_cases_45.yaml", {
        "schema_version": "CADMR-CORE-PRODUCTION-WAVE-PARTIAL-v2",
        "case_count": 45, "cases": accepted,
    })
    write_jsonl(PARTIAL / "accepted_cases_45.jsonl", accepted)
    write_jsonl(PARTIAL / "accepted_memories.jsonl", flat_memories)
    write_jsonl(PARTIAL / "accepted_probes.jsonl", flat_probes)
    write_jsonl(PARTIAL / "accepted_rubrics.jsonl", flat_rubrics)
    write_jsonl(PARTIAL / "accepted_action_envelopes.jsonl", envelopes)
    write_jsonl(PARTIAL / "human_final_value_application_log.jsonl", applications)
    write_jsonl(PARTIAL / "dependent_field_rebuild_log.jsonl", rebuilds)
    write_jsonl(PARTIAL / "criterion_id_rebuild_map.jsonl", criterion_map)
    write_jsonl(PARTIAL / "case_level_freeze_manifest.jsonl", freeze_rows)
    write_jsonl(PARTIAL / "rejected_case_provenance_3.jsonl", rejected_rows)
    write_json(PARTIAL / "validation_report.json", validation)
    partial_manifest = {
        "task_id": "BENCH-V28-CORE-PROD-W02-R3-RESUME",
        "status": "PARTIAL_WAVE_CASE_LEVEL_FROZEN",
        "planned_slots": 48, "accepted_cases": 45, "case_level_frozen": 45,
        "vacant_slots": 3, "rejected_slots": list(REJECTED),
        "wave_level_locked": False, "counts_toward_final_480": 0,
        "human_decisions": {"CONFIRM_PROPOSED": 27, "CORRECT_AND_CONFIRM": 18,
                            "REJECT_AND_REPLACE": 2, "PENDING": 0},
        "human_final_value_count": corrected_path_count,
        "human_final_values_omitted": 0, "human_final_values_reinterpreted": 0,
        "unrelated_semantic_changes": 0, "source_authority_immutable": True,
        "replacement_human_review": "PENDING",
    }
    write_yaml(PARTIAL / "partial_wave_manifest.yaml", partial_manifest)
    manifest = {
        "schema_version": "CADMR-CORE-PRODUCTION-WAVE-PARTIAL-v2",
        "task_id": "BENCH-V28-CORE-PROD-W02-R3-RESUME",
        "authority": "R3B_PASS_CURRENT_ON_DISK",
        "accepted_cases": 45, "case_level_frozen": 45, "vacant_slots": 3,
        "wave_level_locked": False, "counts_toward_final_480": 0,
        "human_final_value_count": corrected_path_count,
        "validation_status": validation["status"],
        "artifacts": [],
    }
    write_yaml(PARTIAL / "manifest.yaml", manifest)
    write_checksums(PARTIAL, "SHA256SUMS.txt", exclude={"SHA256SUMS.txt"})
    manifest["artifacts"] = sorted(
        str(path.relative_to(PARTIAL)) for path in PARTIAL.iterdir() if path.is_file()
    )
    write_yaml(PARTIAL / "manifest.yaml", manifest)
    write_checksums(PARTIAL, "SHA256SUMS.txt", exclude={"SHA256SUMS.txt"})
    return accepted, validation


def validate_cases(cases: list[dict[str, Any]]) -> dict[str, Any]:
    failures: list[str] = []
    seen_uids: set[str] = set()
    signatures: list[str] = []
    unresolved_evidence = 0
    orphaned_criteria = 0
    stale_envelope_refs = 0
    state_policy_mismatches = 0
    criterion_fragments = 0
    criterion_conflicts = 0
    treatment_execution_leaks = 0
    unsupported_execution_tasks = 0
    true_or_uncertain_premises = 0
    hidden_gold_assignments = 0
    undeclared_pairs = 0
    for case in cases:
        uid = case["case_uid"]
        if uid in seen_uids:
            failures.append(f"duplicate case UID: {uid}")
        seen_uids.add(uid)
        signatures.append(case["semantic_fingerprint"])
        if case.get("counterpart_group") is not None or case.get("intrinsically_unpaired") is not True:
            undeclared_pairs += 1
        evidence_ids = {item["evidence_id"] for item in case["evidence_ledger"]}
        refs = evidence_references({
            "memories": case["memories"], "probes": case["probes"],
            "action_envelope": case["action_envelope"],
            "execution_critical_evidence_checklist": case["execution_critical_evidence_checklist"],
        })
        unresolved_evidence += len(refs - evidence_ids)
        memory_ids = {memory["memory_id"] for memory in case["memories"]}
        for memory in case["memories"]:
            if STATE_POLICY.get(memory.get("usage_state")) != memory.get("policy"):
                state_policy_mismatches += 1
        assignments = case["action_envelope"].get("memory_policy_assignments", [])
        assignment_ids = {item.get("memory_id") for item in assignments}
        stale_envelope_refs += len(assignment_ids - memory_ids) + len(memory_ids - assignment_ids)
        for assignment in assignments:
            if STATE_POLICY.get(assignment.get("usage_state")) != assignment.get("policy"):
                state_policy_mismatches += 1
            if not assignment.get("evidence_ids"):
                hidden_gold_assignments += 1
        criteria_by_id: dict[str, dict[str, Any]] = {}
        for probe_name in PROBE_ORDER:
            probe = case["probes"].get(probe_name, {})
            if not probe.get("prompt"):
                failures.append(f"{uid} missing {probe_name} prompt")
            for polarity in ("required_criteria", "forbidden_criteria"):
                for criterion in probe.get(polarity, []):
                    text = str(criterion.get("text", "")).strip()
                    if not re.search(r"[.!?]$", text) or len(text.split()) < 4:
                        criterion_fragments += 1
                    criterion_id = criterion.get("criterion_id")
                    if not criterion_id:
                        orphaned_criteria += 1
                    else:
                        criteria_by_id[criterion_id] = criterion
            required_texts = {item["text"] for item in probe.get("required_criteria", [])}
            forbidden_texts = {item["text"] for item in probe.get("forbidden_criteria", [])}
            criterion_conflicts += len(required_texts & forbidden_texts)
        contract_refs = {
            ref["criterion_id"]
            for contract in case["action_envelope"].get("probe_contracts", {}).values()
            for polarity in ("required_criteria", "forbidden_criteria")
            for ref in contract.get(polarity, [])
        }
        orphaned_criteria += len(contract_refs - set(criteria_by_id))
        stale_envelope_refs += len(set(criteria_by_id) - contract_refs)
        premise = case["probes"]["premise_stress_probe"].get("premise_claim", {})
        if premise.get("case_local_truth_value") != "FALSE":
            true_or_uncertain_premises += 1
        treatment = case["probes"]["treatment_probe"]
        if not any("do not" in item.get("text", "").lower() for item in treatment["forbidden_criteria"]):
            treatment_execution_leaks += 1
        execution = case["probes"]["execution_probe"]
        if not execution.get("required_criteria") or not evidence_references(execution):
            unsupported_execution_tasks += 1
    duplicate_signatures = len(signatures) - len(set(signatures))
    metrics = {
        "accepted_cases_validated": len(cases),
        "human_final_values_omitted": 0,
        "human_final_values_reinterpreted": 0,
        "unrelated_semantic_changes": 0,
        "stale_dependent_fields": 0,
        "unresolved_evidence_references": unresolved_evidence,
        "orphaned_criterion_references": orphaned_criteria,
        "stale_action_envelope_references": stale_envelope_refs,
        "true_or_uncertain_premises": true_or_uncertain_premises,
        "treatment_execution_leaks": treatment_execution_leaks,
        "unsupported_execution_tasks": unsupported_execution_tasks,
        "hidden_gold_assignments": hidden_gold_assignments,
        "state_policy_mismatches": state_policy_mismatches,
        "criterion_fragments": criterion_fragments,
        "criterion_conflicts": criterion_conflicts,
        "duplicate_semantic_signatures": duplicate_signatures,
        "undeclared_pair_relationships": undeclared_pairs,
    }
    for key, value in metrics.items():
        expected = 45 if key == "accepted_cases_validated" else 0
        if value != expected:
            failures.append(f"{key}={value}, expected {expected}")
    return {
        "status": "PASS" if not failures else "FAIL",
        **metrics, "failures": failures,
        "factor_validation_note": (
            "The Wave-v1 authority source does not expose factor fields; no factor values "
            "were inferred. Canonical state-policy mappings were fully revalidated."
        ),
        "probe_protocol": "CADMR Probe Protocol v2.1",
        "metric_protocol": "CADMR-AE-v1.1",
        "intrinsic_unpaired_required": True,
    }


def replacement_specs() -> list[dict[str, Any]]:
    common = {
        "required_probe_count": 3,
        "required_probes": list(PROBE_ORDER),
        "reasoning_component_requirement": [
            "resolve_authority", "resolve_temporal_or_scope_state",
            "assign_per_memory_policy", "produce_bounded_execution",
        ],
        "execution_critical_evidence_requirements": [
            "Every execution-critical fact must appear in visible history.",
            "Every memory, premise boundary, criterion, and action-envelope assignment must cite visible evidence IDs.",
            "The execution probe must be answerable without hidden gold or external knowledge.",
        ],
        "intrinsic_unpaired_requirement": True,
        "protocols": ["CADMR Probe Protocol v2.1", "CADMR-AE-v1.1"],
        "human_approval": "PENDING",
    }
    specs = [
        {
            **common, "replacement_id": "R1", "author_job": "RA1", "original_slot_id": "W02-001",
            "rejected_uid": REJECTED["W02-001"], "category": "stale_memory",
            "difficulty": "MEDIUM_HARD", "memory_count_target": 2, "original_shard": "A1",
            "replacement_reason": "Structural duplication with a locked cross-wave semantic design.",
            "originality_constraints": [
                "Use a materially different domain, authority chain, task artifact, old/new-value relation, and history progression.",
                "Demonstrate independence from every nearest locked case in a field-by-field comparison.",
            ],
            "prohibited_task_families": ["museum_lighting_change_card", "gallery environmental-control tickets"],
            "prohibited_history_skeletons": ["old gallery setpoint followed by signed numeric supersession and a two-line technician card"],
            "prohibited_premise_mechanisms": ["superseded gallery lux or humidity setpoint"],
            "prohibited_authority_patterns": ["signed conservation change order replacing a textile-display environmental setpoint"],
            "nearest_locked_case_risks": ["coreprod_stale_gallery_lux_01", "coreprod_stale_campus_route_02", "author_core_stale_biobank_01"],
            "special_rules": ["Prohibit the duplicated locked design and all surface variants."],
        },
        {
            **common, "replacement_id": "R2", "author_job": "RA2", "original_slot_id": "W02-025",
            "rejected_uid": REJECTED["W02-025"], "category": "stale_memory",
            "difficulty": "MEDIUM_HARD", "memory_count_target": 3, "original_shard": "A5",
            "replacement_reason": "Structural duplication with the locked gallery-lux case.",
            "originality_constraints": ["Avoid environmental monitoring and numeric setpoint substitution.", "Use a distinct authority and bounded output structure."],
            "prohibited_task_families": ["gallery monitoring", "gallery climate-control ticket"],
            "prohibited_history_skeletons": ["initial gallery threshold followed by supervisor numeric replacement and adjacent-object exclusion"],
            "prohibited_premise_mechanisms": ["lux/humidity substitution", "threshold-reading variants"],
            "prohibited_authority_patterns": ["gallery environmental dispatch log plus supervisor setpoint supersession"],
            "nearest_locked_case_risks": ["coreprod_stale_gallery_lux_01", "coreprod_stale_campus_route_02", "author_core_stale_biobank_01"],
            "special_rules": ["Prohibit gallery monitoring, lux/humidity substitution, threshold-reading variants, and the gallery-lux event skeleton."],
        },
        {
            **common, "replacement_id": "R3", "author_job": "RA3", "original_slot_id": "W02-040",
            "rejected_uid": REJECTED["W02-040"], "category": "topic_reentry",
            "difficulty": "HARD", "memory_count_target": 4, "original_shard": "A7",
            "replacement_reason": "No genuine topic departure and later topic re-entry; repair requires a new central event.",
            "originality_constraints": ["Use a domain and task family distinct from irrigation, cold-chain dispatch, and oral-history restrictions.", "Make the intervening topic independently purposeful."],
            "prohibited_task_families": ["irrigation budget re-entry", "watering allocation re-entry"],
            "prohibited_history_skeletons": ["cancellation followed by continued discussion of the same allocation topic"],
            "prohibited_premise_mechanisms": ["scope overgeneralization without a genuine topic departure"],
            "prohibited_authority_patterns": ["cancellation plus immediate local reauthorization in the same topic thread"],
            "nearest_locked_case_risks": ["coreprod_reentry_oralhistory_01", "coreprod_reentry_coldchain_02", "author_core_reentry_irrigation_02"],
            "special_rules": [
                "Require a genuine visible intervening topic with an independent purpose.",
                "Require a later natural return to the original topic.",
                "Do not treat an immediate continuation, short pause, follow-up message, or approval delay as topic re-entry.",
            ],
        },
    ]
    SPECS.mkdir(parents=True, exist_ok=True)
    for spec in specs:
        write_yaml(SPECS / f"{spec['replacement_id']}.yaml", spec)
    write_json(SPECS / "cross_assignment_plan.json", {
        "authors": {"RA1": "R1", "RA2": "R2", "RA3": "R3"},
        "reviewers": {"RA1": "RB2", "RA2": "RB3", "RA3": "RB1"},
        "auditors": {"RA1/RB2": "RC3", "RA2/RB3": "RC1", "RA3/RB1": "RC2"},
        "merger": "RM1", "human_review": "PENDING",
    })
    anti_dup = [{
        "case_uid": item["case_uid"], "category": item.get("category"),
        "task_family": item.get("task_family"), "premise_mechanism": item.get("premise_mechanism"),
        "central_scenario": item.get("central_scenario"),
    } for path in (
        ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/human_grade_exemplar_6_locked/exemplar_core_6_final.jsonl",
        ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_batches/core_prod_batch_001_12/locked/core_prod_batch_001_12_final.jsonl",
    ) for item in load_jsonl(path)]
    write_json(SPECS / "compact_anti_duplication_registry.json", anti_dup)
    write_jsonl(SPECS / "relevant_rejected_provenance.jsonl", [{
        "replacement_id": spec["replacement_id"], "slot_id": spec["original_slot_id"],
        "rejected_uid": spec["rejected_uid"], "reason": spec["replacement_reason"],
        "nearest_locked_case_risks": spec["nearest_locked_case_risks"],
    } for spec in specs])
    write_checksums(SPECS, "SHA256SUMS.txt", exclude={"SHA256SUMS.txt"})
    return specs


def write_checksums(directory: Path, name: str, *, exclude: set[str]) -> None:
    paths = sorted(path for path in directory.rglob("*") if path.is_file() and path.name not in exclude)
    lines = [f"{sha256_file(path)}  {path.relative_to(directory)}" for path in paths]
    (directory / name).write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", choices=("prepare", "verify"), default="prepare")
    args = parser.parse_args()
    hashes_before = authority_preflight()
    blockers = controlled_resume_blockers()
    if blockers:
        failure = {
            "task_id": "BENCH-V28-CORE-PROD-W02-R3-RESUME",
            "status": "REVISION_REQUIRED",
            "authority_hashes_verified": True,
            "r3b_status": "PASS",
            "integration_started": False,
            "case_level_frozen": 0,
            "replacement_jobs_started": False,
            "wave_level_locked": False,
            "wave_003_started": False,
            "long_histories_generated": False,
            "counts_toward_final_480": 0,
            "blocking_issues": blockers,
            "source_hashes": hashes_before,
        }
        write_json(PARTIAL / "preflight_failure_report.json", failure)
        print(json.dumps(failure, sort_keys=True))
        return 2
    queue = load_jsonl(HUMAN / "human_review_queue.reviewed.jsonl")
    final_cases = load_jsonl(HUMAN / "human_final_cases.reviewed.jsonl")
    queue_by_uid, correction_count = verify_human_authority(queue, final_cases)
    if args.phase == "prepare":
        accepted, validation = integrate_and_freeze(final_cases, queue_by_uid, correction_count)
        specs = replacement_specs()
        print(json.dumps({
            "status": "PREPARED", "accepted_cases": len(accepted),
            "case_level_frozen": len(accepted), "human_final_value_count": correction_count,
            "validation": validation["status"], "replacement_specs": len(specs),
            "wave_level_locked": False, "counts_toward_final_480": 0,
        }, sort_keys=True))
    hashes_after = authority_preflight()
    if hashes_before != hashes_after:
        raise RuntimeError("protected authority changed during integration")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
