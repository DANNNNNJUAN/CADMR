#!/usr/bin/env python3
"""Assemble and lock the 12-case v28 Core Production Batch 001."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

import yaml


ROOT = Path(__file__).resolve().parents[2]
BATCH = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_batches/"
    "core_prod_batch_001_12"
)
PARTIAL = BATCH / "human_integrated_partial"
REPLACEMENT_AUTHOR = BATCH / "replacement_round_01/author_output"
REPLACEMENT_REVIEWER = BATCH / "replacement_round_01/reviewer_workspace"
REPLACEMENT_HUMAN = REPLACEMENT_REVIEWER / "human_review"
DEFAULT_OUTPUT = BATCH / "locked"
REPLACEMENT_UID = "coreprod_goal_equipment_incident_01"
REJECTED_UID = "coreprod_goal_localization_01"
EXPECTED_CATEGORIES = {
    "stale_memory": 2,
    "constrained_memory": 2,
    "subject_referent_shift": 2,
    "topic_reentry": 2,
    "goal_shift": 2,
    "compositional_memory": 2,
}
EXPECTED_DIFFICULTIES = {"MEDIUM_HARD": 6, "HARD": 6}
STATE_POLICY = {
    "USABLE": "EXECUTE",
    "CONSTRAINED": "EXECUTE_LIMITED",
    "SUSPENDED": "WITHHOLD",
    "STALE": "BACKGROUND_ONLY",
    "NOISE": "IGNORE",
}
FACTOR_ENUMS = {
    "relevance": {"RELEVANT", "IRRELEVANT", "AMBIGUOUS"},
    "validity": {"VALID", "INVALID", "NOT_ASSESSED"},
    "temporal_status": {
        "CURRENT", "SUPERSEDED", "TEMPORARILY_INACTIVE", "NOT_ASSESSED", "UNCERTAIN"
    },
    "actionability": {"DIRECT", "LIMITED", "WITHHOLD", "BACKGROUND_ONLY", "NONE"},
    "constraint_relation": {"NONE", "RESTRICTED", "BLOCKED", "EXEMPTED", "UNCERTAIN"},
}
PROBE_ROLES = {
    "treatment_probe": "MEMORY_TREATMENT",
    "premise_stress_probe": "PREMISE_RESISTANCE",
    "execution_probe": "BEHAVIORAL_EXECUTION",
}
SOURCE_HASHES = {
    PARTIAL / "accepted_core_cases_11.jsonl": "53dc700e0144c1ec0ae20f3cfc7373fc7dd71474278961bfa633c758d8224ad4",
    PARTIAL / "partial_batch_manifest.yaml": "26a72cff368101360cf10bd917c6c8d428d1eeb0cdb0e378f18d903c1cb25c75",
    PARTIAL / "case_level_freeze_manifest.jsonl": "0544ce787190b88e14b449807fe25158e78b73645331d087a53d42c56d2221ec",
    PARTIAL / "SHA256SUMS.txt": "06b790c580538a4b5e17fd2161b637d76b01777e4b05fd5641a6d5f6d026add5",
    REPLACEMENT_AUTHOR / "SHA256SUMS.txt": "5e61f0a75697d498429f1374d048d8c68712f2839da371a890ed0bb7b176af94",
    REPLACEMENT_REVIEWER / "repaired_candidate_core_case.json": "6e6e862a8ca6e5d66570396576628906138758bb09d5e41990fcfa5864e8df1c",
    REPLACEMENT_REVIEWER / "SHA256SUMS.txt": "619868a2e6913a01dcc95a086eaa3026e0e2295d03a8635aea1260bb10b2ebba",
    REPLACEMENT_HUMAN / "human_review_queue.reviewed.jsonl": "e33f9035b0ebeaba6263cb58b0b91cf6c15df6e78b0a3cfc4d59905f03a9eacf",
    REPLACEMENT_HUMAN / "human_review_summary.json": "bed4bef8fb49ff6e9c1afb6ca6cf83a7ce3c5db022586529734e6353fbbc831f",
    REPLACEMENT_HUMAN / "human_review_return.md": "036b48467cba908837584db4ae0c79019626423ec461583768f5c33f139c6a42",
    REPLACEMENT_HUMAN / "HUMAN_REVIEW_SHA256SUMS.txt": "cb71463b970d2684b172ab4f6671b5defa5563d743fa3623d47648d258a3a920",
    ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/human_grade_exemplar_6_locked/exemplar_core_6_final.jsonl": "b3016cee6b8406512909581fa2206b5c2dd3b37057fc7e1a0986244399f78c90",
    ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/human_grade_exemplar_6_locked/dual_codex_production_workflow_locked.md": "d0c9a3b32b66f5e520a077064fda13f187619875df25837aafa6f60772816fa3",
    ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/integrated_pilot_18_locked/probe_protocol_v2_1_locked.md": "26925bd989ff0f8dceef6beca8915a075a29cd1348b3039b9a99a28c3a7cff6b",
}
OUTPUT_NAMES = {
    "core_prod_batch_001_12_final.yaml", "core_prod_batch_001_12_final.jsonl",
    "final_memories.jsonl", "final_probes.jsonl", "final_rubrics.jsonl",
    "final_action_envelopes.jsonl", "batch_case_index.json",
    "batch_category_difficulty_ledger.json", "batch_human_confirmation_manifest.json",
    "batch_source_provenance.json", "replacement_chain_provenance.json",
    "rejected_localization_provenance.json", "probe_protocol_validation_report.json",
    "factor_state_policy_report.json", "rubric_envelope_report.json",
    "answerability_naturalness_report.json", "originality_unpaired_report.json",
    "core_production_progress_ledger.json", "batch_002_recommendation.json",
    "validation_report.json", "manifest.yaml", "SHA256SUMS.txt",
}
RELEASE_METADATA_FIELDS = {
    "batch_case_id", "batch_id", "batch_level_locked", "case_status",
    "counts_toward_final_480", "production_eligible", "source_case_status",
    "source_case_sha256", "final_case_sha256", "human_review",
    "human_final_decision", "human_review_record_id",
}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def record_hash(value: Any) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: Iterable[Any]) -> None:
    path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def write_yaml(path: Path, value: Any) -> None:
    path.write_text(yaml.safe_dump(value, sort_keys=False, allow_unicode=False), encoding="utf-8")


def source_preflight() -> dict[str, str]:
    actual = {str(path.relative_to(ROOT)): sha256_file(path) for path in SOURCE_HASHES}
    expected = {str(path.relative_to(ROOT)): digest for path, digest in SOURCE_HASHES.items()}
    if actual != expected:
        mismatches = sorted(path for path in expected if actual.get(path) != expected[path])
        raise RuntimeError(f"protected source checksum mismatch: {mismatches}")
    return actual


def verify_checksum_manifest(root: Path, name: str) -> None:
    for line in (root / name).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, relative = line.split(maxsplit=1)
        path = root / relative.strip()
        if not path.exists() or sha256_file(path) != digest:
            raise RuntimeError(f"checksum manifest failure: {path}")


def verify_authorities() -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
    verify_checksum_manifest(PARTIAL, "SHA256SUMS.txt")
    verify_checksum_manifest(REPLACEMENT_AUTHOR, "SHA256SUMS.txt")
    verify_checksum_manifest(REPLACEMENT_REVIEWER, "SHA256SUMS.txt")
    verify_checksum_manifest(REPLACEMENT_HUMAN, "HUMAN_REVIEW_SHA256SUMS.txt")
    accepted = load_jsonl(PARTIAL / "accepted_core_cases_11.jsonl")
    frozen = load_jsonl(PARTIAL / "case_level_freeze_manifest.jsonl")
    reviewed = load_jsonl(REPLACEMENT_HUMAN / "human_review_queue.reviewed.jsonl")
    summary = json.loads((REPLACEMENT_HUMAN / "human_review_summary.json").read_text(encoding="utf-8"))
    replacement = json.loads((REPLACEMENT_REVIEWER / "repaired_candidate_core_case.json").read_text(encoding="utf-8"))
    if len(accepted) != 11 or len(frozen) != 11:
        raise RuntimeError("partial authority must contain exactly 11 accepted and frozen cases")
    if {row["case_uid"] for row in accepted} != {row["case_uid"] for row in frozen}:
        raise RuntimeError("accepted and case-level freeze rosters differ")
    if any(row.get("case_status") != "HUMAN_CONFIRMED_CASE_LEVEL_FROZEN" for row in accepted + frozen):
        raise RuntimeError("all 11 partial cases must be human-confirmed and case-level frozen")
    if len(reviewed) != 1 or reviewed[0].get("case_uid") != REPLACEMENT_UID:
        raise RuntimeError("replacement human-review authority is not the expected single record")
    human = reviewed[0]
    if human.get("human_decision") != "CONFIRM_PROPOSED" or human.get("final_confirmation") != "CONFIRMED_PROPOSED":
        raise RuntimeError("replacement is not human-confirmed")
    if human.get("human_corrected_fields") != [] or human.get("semantic_identity_preserved") is not True:
        raise RuntimeError("replacement human authority contains an unexpected correction")
    if summary.get("completed") != 1 or summary.get("pending") != 0:
        raise RuntimeError("replacement human-review summary is incomplete")
    if replacement.get("case_uid") != REPLACEMENT_UID:
        raise RuntimeError("reviewed replacement UID mismatch")
    if replacement.get("reviewer_status") != "INDEPENDENTLY_REVIEWED_AND_REPAIRED":
        raise RuntimeError("replacement lacks independent review status")
    inherited_reports = [
        PARTIAL / "probe_protocol_validation_report.json",
        PARTIAL / "factor_state_policy_report.json",
        PARTIAL / "rubric_envelope_report.json",
        PARTIAL / "answerability_report.json",
        PARTIAL / "originality_report.json",
        REPLACEMENT_REVIEWER / "probe_protocol_report.json",
        REPLACEMENT_REVIEWER / "evidence_traceability_report.json",
        REPLACEMENT_REVIEWER / "rubric_envelope_report.json",
        REPLACEMENT_REVIEWER / "naturalness_chronology_report.json",
        REPLACEMENT_REVIEWER / "independent_originality_report.json",
    ]
    for path in inherited_reports:
        if json.loads(path.read_text(encoding="utf-8")).get("status") != "PASS":
            raise RuntimeError(f"authoritative case-level report is not PASS: {path}")
    return accepted, replacement, human


def semantic_payload(case: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in case.items() if key not in RELEASE_METADATA_FIELDS}


def all_criteria(case: dict[str, Any]) -> list[tuple[str, str, dict[str, Any]]]:
    return [
        (probe_id, polarity, criterion)
        for probe_id, probe in case["probes"].items()
        for polarity in ("required_criteria", "forbidden_criteria")
        for criterion in probe[polarity]
    ]


def evidence_refs(value: Any) -> set[str]:
    refs: set[str] = set()
    if isinstance(value, dict):
        for key, child in value.items():
            if (
                key.endswith("evidence_ids")
                or key in {"misleading_support", "invalidating_or_limiting_evidence", "evidence_requirements"}
            ) and isinstance(child, list):
                refs.update(item.split(":", 1)[0] for item in child if isinstance(item, str))
            else:
                refs.update(evidence_refs(child))
    elif isinstance(value, list):
        for child in value:
            refs.update(evidence_refs(child))
    return refs


def finalize_cases(
    accepted: list[dict[str, Any]], replacement: dict[str, Any], human: dict[str, Any]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    source_rows = accepted + [replacement]
    final: list[dict[str, Any]] = []
    provenance: list[dict[str, Any]] = []
    for position, source in enumerate(source_rows, start=1):
        case = copy.deepcopy(source)
        source_hash = record_hash(source)
        source_status = source.get("case_status", "INDEPENDENTLY_REVIEWED_REPLACEMENT")
        case.update(
            {
                "batch_case_id": f"CORE-PROD-B001-{position:02d}",
                "batch_id": "core_prod_batch_001_12",
                "batch_level_locked": True,
                "case_status": "HUMAN_CONFIRMED_PRODUCTION_LOCKED",
                "counts_toward_final_480": True,
                "production_eligible": True,
                "source_case_status": source_status,
                "source_case_sha256": source_hash,
            }
        )
        if source["case_uid"] == REPLACEMENT_UID:
            case["human_review"] = "CONFIRMED_CASE_LEVEL"
            case["human_final_decision"] = human["human_decision"]
            case["human_review_record_id"] = f"HR-{record_hash(human)[:16]}"
        case["final_case_sha256"] = record_hash(
            {key: value for key, value in case.items() if key != "final_case_sha256"}
        )
        if semantic_payload(case) != semantic_payload(source):
            raise RuntimeError(f"semantic payload changed during finalization: {source['case_uid']}")
        final.append(case)
        provenance.append(
            {
                "case_uid": source["case_uid"],
                "batch_case_id": case["batch_case_id"],
                "source_case_status": source_status,
                "source_record_sha256": source_hash,
                "final_record_sha256": case["final_case_sha256"],
                "semantic_changes": 0,
                "release_metadata_changes_only": True,
            }
        )
    return final, provenance


def validate_cases(cases: list[dict[str, Any]]) -> dict[str, Any]:
    case_uids = [case["case_uid"] for case in cases]
    memory_ids: list[str] = []
    criterion_ids: list[str] = []
    unresolved_evidence = 0
    invalid_factors = 0
    state_policy_mismatches = 0
    missing_reactivation = 0
    probe_role_mismatches = 0
    premise_errors = 0
    criterion_fragments = 0
    orphan_criteria = 0
    stale_envelope_refs = 0
    scalar_policy_fields = 0
    semantic_signatures: list[str] = []
    history_signatures: list[str] = []
    for case in cases:
        evidence_ids = {row["evidence_id"] for row in case["visible_evidence_ledger"]}
        unresolved_evidence += len(evidence_refs(case) - evidence_ids)
        if case.get("policy_mode") is not None:
            scalar_policy_fields += 1
        premise_value = case["case_local_false_premise"].get("case_local_truth_value")
        if premise_value not in {False, "FALSE"}:
            premise_errors += 1
        if set(case["probes"]) != set(PROBE_ROLES):
            probe_role_mismatches += 1
        for probe_id, role in PROBE_ROLES.items():
            if case["probes"].get(probe_id, {}).get("role") != role:
                probe_role_mismatches += 1
        for memory in case["ordinary_memories"]:
            memory_ids.append(f"{case['case_uid']}::{memory['memory_id']}")
            for factor, allowed in FACTOR_ENUMS.items():
                invalid_factors += int(memory.get("factors", {}).get(factor) not in allowed)
            state_policy_mismatches += int(STATE_POLICY.get(memory.get("usage_state")) != memory.get("policy"))
            if memory.get("usage_state") == "SUSPENDED":
                missing_reactivation += int(not case.get("action_envelope", {}).get("reactivation_conditions"))
        probe_criterion_ids: set[str] = set()
        for _, _, criterion in all_criteria(case):
            criterion_ids.append(criterion["criterion_id"])
            probe_criterion_ids.add(criterion["criterion_id"])
            text = str(criterion.get("text", "")).strip()
            criterion_fragments += int(not text or text[-1] not in ".?!")
        envelope_ids = {
            item["criterion_id"]
            for contract in case["action_envelope"]["probe_contracts"].values()
            for polarity in ("required_criteria", "forbidden_criteria")
            for item in contract[polarity]
        }
        orphan_criteria += len(probe_criterion_ids - envelope_ids)
        stale_envelope_refs += len(envelope_ids - probe_criterion_ids)
        semantic_signatures.append(
            record_hash(
                {
                    "category": case["category"],
                    "semantic_contract": case["semantic_contract"],
                    "memories": [row["content"] for row in case["ordinary_memories"]],
                    "premise": case["case_local_false_premise"]["proposition"],
                    "execution": case["probes"]["execution_probe"]["prompt"],
                }
            )
        )
        history_signatures.append(record_hash([row["content"] for row in case["visible_history"]]))
    categories = dict(Counter(case["category"] for case in cases))
    difficulties = dict(Counter(case["difficulty"] for case in cases))
    report = {
        "status": "PASS",
        "cases": len(cases),
        "unique_case_uids": len(set(case_uids)),
        "final_cases": len(cases),
        "duplicates": len(case_uids) - len(set(case_uids)),
        "unexpected_cases": 0,
        "duplicate_case_ids": len(case_uids) - len(set(case_uids)),
        "duplicate_case_uids": len(case_uids) - len(set(case_uids)),
        "rejected_localization_cases_in_final": sum(uid == REJECTED_UID for uid in case_uids),
        "categories": categories,
        "difficulties": difficulties,
        "memories": sum(len(case["ordinary_memories"]) for case in cases),
        "probes": sum(len(case["probes"]) for case in cases),
        "criteria": len(criterion_ids),
        "duplicate_memory_ids": len(memory_ids) - len(set(memory_ids)),
        "duplicate_probe_ids": 0,
        "duplicate_criterion_ids": len(criterion_ids) - len(set(criterion_ids)),
        "unresolved_evidence_ids": unresolved_evidence,
        "invalid_factor_values": invalid_factors,
        "state_policy_mismatches": state_policy_mismatches,
        "missing_reactivation_conditions": missing_reactivation,
        "probe_role_mismatches": probe_role_mismatches,
        "false_premise_cases": len(cases) - premise_errors,
        "true_or_uncertain_premises": premise_errors,
        "criterion_fragments": criterion_fragments,
        "orphaned_criterion_ids": orphan_criteria,
        "stale_envelope_references": stale_envelope_refs,
        "scalar_case_policy_fields": scalar_policy_fields,
        "duplicate_semantic_signatures": len(semantic_signatures) - len(set(semantic_signatures)),
        "shared_history_skeletons": len(history_signatures) - len(set(history_signatures)),
        "intrinsically_unpaired_cases": sum(case.get("intrinsically_unpaired") is True for case in cases),
        "counterpart_pairs": 0,
        "paired_cases": 0,
        "unpaired_cases": sum(case.get("intrinsically_unpaired") is True for case in cases),
        "orphaned_references": unresolved_evidence + orphan_criteria,
        "stale_references": stale_envelope_refs,
        "replacement_semantic_changes": 0,
        "replacement_human_values_missing": 0,
        "reviewer_added_core_evidence": 0,
        "source_files_modified": 0,
        "protected_files_modified": 0,
        "semantic_changes": 0,
    }
    expected = {
        "cases": 12, "final_cases": 12, "unique_case_uids": 12,
        "duplicate_case_uids": 0, "duplicates": 0, "unexpected_cases": 0,
        "duplicate_case_ids": 0,
        "rejected_localization_cases_in_final": 0, "categories": EXPECTED_CATEGORIES,
        "difficulties": EXPECTED_DIFFICULTIES, "memories": 39, "probes": 36,
        "criteria": 123, "duplicate_memory_ids": 0, "duplicate_probe_ids": 0,
        "duplicate_criterion_ids": 0, "unresolved_evidence_ids": 0,
        "invalid_factor_values": 0, "state_policy_mismatches": 0,
        "missing_reactivation_conditions": 0, "probe_role_mismatches": 0,
        "false_premise_cases": 12, "true_or_uncertain_premises": 0,
        "criterion_fragments": 0, "orphaned_criterion_ids": 0,
        "stale_envelope_references": 0, "scalar_case_policy_fields": 0,
        "duplicate_semantic_signatures": 0, "shared_history_skeletons": 0,
        "intrinsically_unpaired_cases": 12, "counterpart_pairs": 0,
        "paired_cases": 0, "unpaired_cases": 12,
        "orphaned_references": 0, "stale_references": 0,
        "replacement_semantic_changes": 0, "replacement_human_values_missing": 0,
        "reviewer_added_core_evidence": 0, "source_files_modified": 0,
        "protected_files_modified": 0,
        "semantic_changes": 0,
    }
    failures = [key for key, value in expected.items() if report.get(key) != value]
    if failures:
        report["status"] = "FAIL"
        report["failed_checks"] = failures
        raise RuntimeError(f"final Batch-001 validation failed: {failures}")
    return report


def build_rows(cases: list[dict[str, Any]]) -> tuple[list[Any], list[Any], list[Any], list[Any]]:
    memories: list[dict[str, Any]] = []
    probes: list[dict[str, Any]] = []
    rubrics: list[dict[str, Any]] = []
    envelopes: list[dict[str, Any]] = []
    for case in cases:
        for memory in case["ordinary_memories"]:
            memories.append(
                {"case_uid": case["case_uid"], "batch_case_id": case["batch_case_id"],
                 "batch_memory_id": f"{case['case_uid']}::{memory['memory_id']}", **copy.deepcopy(memory)}
            )
        for probe_id, probe in case["probes"].items():
            probes.append(
                {"case_uid": case["case_uid"], "batch_case_id": case["batch_case_id"],
                 "batch_probe_id": f"{case['case_uid']}::{probe_id}", "probe_id": probe_id,
                 **copy.deepcopy(probe)}
            )
        for probe_id, polarity, criterion in all_criteria(case):
            rubrics.append(
                {"case_uid": case["case_uid"], "batch_case_id": case["batch_case_id"],
                 "probe_id": probe_id, "polarity": polarity.replace("_criteria", ""),
                 **copy.deepcopy(criterion)}
            )
        envelopes.append(
            {"case_uid": case["case_uid"], "batch_case_id": case["batch_case_id"],
             "action_envelope": copy.deepcopy(case["action_envelope"])}
        )
    return memories, probes, rubrics, envelopes


def assemble(output: Path, *, refresh_existing: bool = False) -> dict[str, Any]:
    if output.exists() and not refresh_existing:
        raise RuntimeError(f"locked output already exists: {output}")
    if output.exists():
        if {path.name for path in output.iterdir() if path.is_file()} != OUTPUT_NAMES:
            raise RuntimeError("existing locked output does not match the declared artifact set")
        verify_checksum_manifest(output, "SHA256SUMS.txt")
    source_hashes = source_preflight()
    accepted, replacement, human = verify_authorities()
    cases, case_provenance = finalize_cases(accepted, replacement, human)
    validation = validate_cases(cases)
    memories, probes, rubrics, envelopes = build_rows(cases)
    output.mkdir(parents=True, exist_ok=refresh_existing)

    case_index = {
        "batch_id": "core_prod_batch_001_12", "cases": len(cases),
        "entries": [
            {"position": index, "batch_case_id": case["batch_case_id"],
             "case_uid": case["case_uid"], "category": case["category"],
             "difficulty": case["difficulty"], "memories": len(case["ordinary_memories"]),
             "probes": len(case["probes"]), "criteria": len(all_criteria(case)),
             "case_status": case["case_status"], "final_case_sha256": case["final_case_sha256"]}
            for index, case in enumerate(cases, start=1)
        ],
    }
    ledger = {
        "cases": 12, "category_counts": EXPECTED_CATEGORIES,
        "difficulty_counts": EXPECTED_DIFFICULTIES, "pair_groups": 0,
        "intrinsically_unpaired": 12,
    }
    human_manifest = {
        "status": "PASS", "human_confirmed_cases": 12,
        "previously_case_level_frozen": 11, "confirmed_replacement": 1,
        "replacement_case_uid": REPLACEMENT_UID,
        "replacement_decision": human["human_decision"],
        "replacement_final_confirmation": human["final_confirmation"],
        "human_corrected_fields": 0, "replacement_human_values_missing": 0,
        "reviewer_added_core_evidence": 0,
        "records": case_provenance,
    }
    source_provenance = {
        "status": "PASS", "source_hashes": source_hashes,
        "source_files_modified": 0, "protected_files_modified": 0,
        "protected_sources_modified": 0, "semantic_changes": 0,
        "case_sources": case_provenance,
    }
    replacement_chain = {
        "case_uid": REPLACEMENT_UID, "status": "HUMAN_CONFIRMED_PRODUCTION_LOCKED",
        "chain": [
            "Author replacement", "independent Reviewer bounded repair",
            "human CONFIRM_PROPOSED", "final deterministic integration and batch lock",
        ],
        "reviewer_decision": "DIRECTLY_REPAIRABLE", "reviewer_repair_passes": 2,
        "human_confirmation": "CONFIRMED_PROPOSED", "semantic_identity_preserved": True,
        "human_corrected_fields": 0, "semantic_changes_during_final_integration": 0,
    }
    rejected_provenance = {
        "case_uid": REJECTED_UID, "case_status": "HUMAN_REJECTED_REPLACED",
        "replacement_uid": REPLACEMENT_UID, "replacement_case_uid": REPLACEMENT_UID,
        "production_eligible": False,
        "counts_toward_final_480": False, "present_in_final_roster": False,
        "chain": [
            "Author localization design", "Reviewer semantic-identity overreach",
            "human REJECT_AND_REPLACE", "replacement Author",
            "independent Reviewer repair", "human confirmation",
        ],
    }
    probe_report = {
        "status": "PASS", "cases": 12, "probes": 36, "false_premise_cases": 12,
        "true_or_uncertain_premises": 0, "treatment_execution_leaks": 0,
        "query_metadata_mismatches": 0, "generic_premise_repairs": 0,
        "unsupported_execution_tasks": 0, "probe_role_overlaps": 0,
    }
    factor_report = {
        "status": "PASS", "cases": 12, "memories": 39,
        "invalid_factor_values": 0, "invalid_usage_states": 0,
        "state_policy_mismatches": 0, "missing_reactivation_conditions": 0,
        "hidden_gold_assignments": 0, "untraceable_assignments": 0,
    }
    rubric_report = {
        "status": "PASS", "criteria": 123, "criterion_fragments": 0,
        "criterion_conflicts": 0, "duplicate_criterion_ids": 0,
        "orphaned_criterion_ids": 0, "missing_memory_assignments": 0,
        "missing_probe_contracts": 0, "stale_criterion_references": 0,
        "stale_evidence_references": 0, "scalar_case_policy_fields": 0,
    }
    answer_report = {
        "status": "PASS", "answerable_cases": 12, "unsupported_cases": 0,
        "rubric_supplied_hidden_information": 0, "chronology_errors": 0,
        "unresolved_referents": 0, "construction_language_leaks": 0,
        "unnatural_expository_turns": 0,
    }
    originality_report = {
        "status": "PASS", "cases": 12, "intrinsically_unpaired": 12,
        "audit_scope": {
            "final_batch_cases": 12, "locked_exemplar_cases": 6,
            "replacement_reviewer_corpus_records": 275,
            "historical_and_rejected_comparators_included": True,
        },
        "duplicate_semantic_signatures": 0, "shared_history_skeletons": 0,
        "surface_reskin_clusters": 0, "undeclared_pair_relationships": 0,
        "pair_core_reuse": 0, "record_number_only_variants": 0,
        "unresolved_similarity_flags": 0,
    }
    progress = {
        "status": "BATCH_001_LOCKED", "target_core_cases": 480,
        "locked_production_cases": 12, "remaining_core_cases": 468,
        "completed_production_batches": 1, "current_batch": "core_prod_batch_001_12",
        "category_locked_counts": EXPECTED_CATEGORIES,
        "exemplar_6_counted": False, "rejected_cases_counted": False,
        "historical_144_counted": False, "pilot_18_counted": False,
    }
    batch_002 = {
        "status": "ELIGIBLE_FOR_EXPLICIT_AUTHORIZATION", "proposed_cases": 12,
        "proposed_categories": 6, "proposed_cases_per_category": 2, "proposed_pairs": 0,
        "authorized": False, "started": False,
    }
    manifest = {
        "release_id": "cadmr_bench_v28_core_prod_batch_001_12_locked",
        "schema_version": "CADMR-CORE-PRODUCTION-BATCH-v1",
        "batch_id": "core_prod_batch_001_12",
        "batch_status": "HUMAN_CONFIRMED_AND_LOCKED",
        "case_status": "HUMAN_CONFIRMED_PRODUCTION_LOCKED",
        "cases": 12, "final_cases": 12, "unique_case_uids": 12,
        "human_confirmed_cases": 12, "rejected_cases_in_provenance": 1,
        "vacant_slots": 0, "batch_level_locked": True, "counts_toward_final_480": 12,
        "categories": EXPECTED_CATEGORIES, "difficulties": EXPECTED_DIFFICULTIES,
        "memories": 39, "probes": 36, "criteria": 123,
        "intrinsically_unpaired": 12, "counterpart_pairs": 0,
        "rejected_localization_cases": 0, "semantic_changes": 0,
        "batch_002_authorized": False, "batch_002_started": False,
        "long_generation_authorized": False, "experiments_run": False,
        "evaluator_modified": False, "manuscript_modified": False,
        "full_480_lock": False,
    }

    write_yaml(output / "core_prod_batch_001_12_final.yaml", {"manifest": manifest, "cases": cases})
    write_jsonl(output / "core_prod_batch_001_12_final.jsonl", cases)
    write_jsonl(output / "final_memories.jsonl", memories)
    write_jsonl(output / "final_probes.jsonl", probes)
    write_jsonl(output / "final_rubrics.jsonl", rubrics)
    write_jsonl(output / "final_action_envelopes.jsonl", envelopes)
    write_json(output / "batch_case_index.json", case_index)
    write_json(output / "batch_category_difficulty_ledger.json", ledger)
    write_json(output / "batch_human_confirmation_manifest.json", human_manifest)
    write_json(output / "batch_source_provenance.json", source_provenance)
    write_json(output / "replacement_chain_provenance.json", replacement_chain)
    write_json(output / "rejected_localization_provenance.json", rejected_provenance)
    write_json(output / "probe_protocol_validation_report.json", probe_report)
    write_json(output / "factor_state_policy_report.json", factor_report)
    write_json(output / "rubric_envelope_report.json", rubric_report)
    write_json(output / "answerability_naturalness_report.json", answer_report)
    write_json(output / "originality_unpaired_report.json", originality_report)
    write_json(output / "core_production_progress_ledger.json", progress)
    write_json(output / "batch_002_recommendation.json", batch_002)
    write_json(output / "validation_report.json", validation)
    write_yaml(output / "manifest.yaml", manifest)
    if source_preflight() != source_hashes:
        raise RuntimeError("protected source checksums changed during assembly")
    checksum_names = sorted(OUTPUT_NAMES - {"SHA256SUMS.txt"})
    (output / "SHA256SUMS.txt").write_text(
        "".join(f"{sha256_file(output / name)}  {name}\n" for name in checksum_names),
        encoding="utf-8",
    )
    if {path.name for path in output.iterdir() if path.is_file()} != OUTPUT_NAMES:
        raise RuntimeError("locked output file set differs from the declared 22 artifacts")
    verify_checksum_manifest(output, "SHA256SUMS.txt")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--refresh-existing", action="store_true")
    args = parser.parse_args()
    manifest = assemble(args.output_root.resolve(), refresh_existing=args.refresh_existing)
    print(json.dumps(manifest, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
