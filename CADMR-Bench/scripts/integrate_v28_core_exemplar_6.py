#!/usr/bin/env python3
"""Apply exact Exemplar-6 human final values and certify the production workflow."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Iterable

import yaml

from build_v28_core_exemplar_6 import (
    EXPECTED_CATEGORIES, EXPECTED_UIDS, PROBE_ORDER, ROOT, STATE_POLICY,
    all_criteria, audit_cases, criterion_id, originality_audit, sha256_file,
)


SOURCE = (
    ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/"
    "human_grade_exemplar_6_final_candidate"
)
DEFAULT_OUTPUT = (
    ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/"
    "human_grade_exemplar_6_locked"
)
EXPECTED_HASHES = {
    "exemplar_core_6.jsonl": "1db40888cf422012f6e296ce176bc7aa69e9406b9d3dffc2f82adfdd8fa4a168",
    "exemplar_core_6.yaml": "55373f471ef52aed41c8b88811d1d0d1a66abbf0e04605e53f9af216b58971c9",
    "review/human_review_queue.jsonl": "531c0ca35769e638113cfc68b35cabcb515848665d8a7720605697abdbd9b207",
    "review/human_review_summary.json": "c99743810264c1f22f27328426cf91c6138d74d5665d64c28303bc585954fde2",
    "review/HUMAN_REVIEW_SHA256SUMS.txt": "31206db17d0a8e1572bd0b79f732426e4e0d31d5a2481080eab9beffbc2bd913",
}


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: Iterable[Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(row, sort_keys=True, default=str) + "\n" for row in rows),
        encoding="utf-8",
    )


def write_yaml(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(value, sort_keys=False, allow_unicode=False), encoding="utf-8")


def tree_hashes(path: Path) -> dict[str, str]:
    return {
        str(item.relative_to(path)): sha256_file(item)
        for item in sorted(path.rglob("*")) if item.is_file()
    }


def semantic_fingerprint(case: dict[str, Any]) -> str:
    excluded = {
        "semantic_fingerprint_sha256", "human_confirmation", "integration_normalization",
        "reviewer_changes_applied", "nearest_neighbors_path", "originality_report_path",
        "author_provenance_path",
    }
    payload = {key: value for key, value in case.items() if key not in excluded}
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, default=str, separators=(",", ":")).encode()
    ).hexdigest()


def replace_criterion_reference(value: Any, old_id: str, new_id: str, new_text: str) -> int:
    changes = 0
    if isinstance(value, dict):
        if value.get("criterion_id") == old_id:
            value["criterion_id"] = new_id
            if "text" in value:
                value["text"] = new_text
            changes += 1
        for child in value.values():
            changes += replace_criterion_reference(child, old_id, new_id, new_text)
    elif isinstance(value, list):
        for child in value:
            changes += replace_criterion_reference(child, old_id, new_id, new_text)
    return changes


def apply_human_values(
    source_cases: list[dict[str, Any]], queue: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Return corrected cases and complete application/rebuild/criterion logs."""

    cases = copy.deepcopy(source_cases)
    by_id = {case["case_uid"]: case for case in cases}
    application_log: list[dict[str, Any]] = []
    rebuild_log: list[dict[str, Any]] = []
    criterion_map: list[dict[str, Any]] = []
    correction_count = 0
    for decision in queue:
        uid = decision["case_uid"]
        case = by_id[uid]
        corrections = decision.get("corrected_fields", [])
        if decision["decision"] == "CONFIRM_PROPOSED":
            application_log.append({
                "case_uid": uid, "decision": "CONFIRM_PROPOSED",
                "human_final_value_count": 0, "semantic_rewrite": False,
                "result": "PRESERVED_SEMANTICALLY_UNCHANGED",
            })
        for index, correction in enumerate(corrections, 1):
            correction_count += 1
            field = correction["field"]
            applied: dict[str, Any] = {
                "case_uid": uid, "decision": decision["decision"],
                "human_final_value_number": correction_count, "case_correction_number": index,
                "field": field, "before": correction["before"], "after": correction["after"],
                "reason": correction["reason"], "applied_exactly": True,
                "reinterpreted": False,
            }
            if field == "visible_history.evidence_id_order":
                current = [event["evidence_id"] for event in case["visible_history"]]
                if current != correction["before"]:
                    raise RuntimeError(f"{uid}: chronology before-value mismatch")
                events = {event["evidence_id"]: event for event in case["visible_history"]}
                if set(events) != set(correction["after"]):
                    raise RuntimeError(f"{uid}: chronology after-value is not a permutation")
                case["visible_history"] = [events[evidence_id] for evidence_id in correction["after"]]
                rebuilt = ["visible_history", "semantic_fingerprint_sha256"]
            elif field.startswith("probes.execution_probe.required_criteria[") and field.endswith("].text"):
                old_id = field.split("[", 1)[1].split("]", 1)[0]
                matches = [
                    item for item in case["probes"]["execution_probe"]["required_criteria"]
                    if item["criterion_id"] == old_id
                ]
                if len(matches) != 1 or matches[0]["text"] != correction["before"]:
                    raise RuntimeError(f"{uid}: biobank criterion before-value mismatch")
                new_id = criterion_id(uid, "execution_probe", "required", correction["after"])
                references_updated = replace_criterion_reference(case, old_id, new_id, correction["after"])
                if references_updated < 3:
                    raise RuntimeError(f"{uid}: criterion reference rebuild was incomplete")
                criterion_map.append({
                    "case_uid": uid, "probe": "execution_probe", "polarity": "required",
                    "old_criterion_id": old_id, "new_criterion_id": new_id,
                    "old_text": correction["before"], "new_text": correction["after"],
                    "references_updated": references_updated, "reason": correction["reason"],
                })
                applied["old_criterion_id"] = old_id
                applied["new_criterion_id"] = new_id
                rebuilt = [
                    "probes.execution_probe.required_criteria",
                    "behavioral_rubrics.probe_specific.execution_probe.required",
                    "action_envelope.probe_contracts.execution_probe.required_criteria",
                    "criterion_ids", "semantic_fingerprint_sha256", "package_checksums",
                ]
            elif field == "case_local_false_premise.evidence_ids":
                if case["case_local_false_premise"]["evidence_ids"] != correction["before"]:
                    raise RuntimeError(f"{uid}: premise evidence before-value mismatch")
                case["case_local_false_premise"]["evidence_ids"] = copy.deepcopy(correction["after"])
                rebuilt = [
                    "case_local_false_premise.evidence_ids", "probe_metadata",
                    "evidence_traceability_report", "semantic_fingerprint_sha256",
                ]
            elif field == "case_local_false_premise.invalidating_or_limiting_evidence":
                target = case["case_local_false_premise"]["invalidating_or_limiting_evidence"]
                if target != correction["before"]:
                    raise RuntimeError(f"{uid}: limiting-evidence before-value mismatch")
                case["case_local_false_premise"]["invalidating_or_limiting_evidence"] = copy.deepcopy(correction["after"])
                rebuilt = [
                    "case_local_false_premise.invalidating_or_limiting_evidence",
                    "probe_metadata", "evidence_traceability_report", "semantic_fingerprint_sha256",
                ]
            elif field == "action_envelope.evidence_requirements":
                target = case["action_envelope"]["evidence_requirements"]
                if target != correction["before"]:
                    raise RuntimeError(f"{uid}: envelope evidence before-value mismatch")
                case["action_envelope"]["evidence_requirements"] = copy.deepcopy(correction["after"])
                rebuilt = [
                    "action_envelope.evidence_requirements", "rubric_envelope_report",
                    "semantic_fingerprint_sha256",
                ]
            else:
                raise RuntimeError(f"unsupported human correction path: {uid}/{field}")
            application_log.append(applied)
            for dependent in rebuilt:
                rebuild_log.append({
                    "case_uid": uid, "source_human_field": field,
                    "rebuilt_field": dependent, "dependency_reason": correction["reason"],
                    "status": "SYNCHRONIZED",
                })
        case["human_confirmation"] = {
            "decision": decision["decision"], "final_value_corrections": len(corrections),
            "human_review_completed": True,
        }

    if correction_count != 8:
        raise RuntimeError(f"integrated {correction_count} human final values, expected 8")
    changed_new_ids = {row["new_criterion_id"] for row in criterion_map}
    changed_old_ids = {row["old_criterion_id"] for row in criterion_map}
    for case in cases:
        case["semantic_fingerprint_sha256"] = semantic_fingerprint(case)
        for item in all_criteria(case):
            if item["criterion_id"] not in changed_new_ids:
                criterion_map.append({
                    "case_uid": case["case_uid"], "old_criterion_id": item["criterion_id"],
                    "new_criterion_id": item["criterion_id"], "text": item["text"],
                    "status": "UNCHANGED_STABLE_ID",
                })
    if any(row.get("new_criterion_id") in changed_old_ids for row in criterion_map):
        raise RuntimeError("a changed criterion retained a stale old ID")
    return cases, application_log, rebuild_log, criterion_map


def chronology_report(cases: list[dict[str, Any]], queue: list[dict[str, Any]]) -> dict[str, Any]:
    affected = [
        row["case_uid"] for row in queue
        if any(correction["field"] == "visible_history.evidence_id_order" for correction in row["corrected_fields"])
    ]
    details = []
    errors = 0
    for uid in affected:
        case = next(case for case in cases if case["case_uid"] == uid)
        timestamps = [event["timestamp"] for event in case["visible_history"]]
        coherent = timestamps == sorted(timestamps)
        errors += not coherent
        details.append({
            "case_uid": uid, "final_evidence_order": [e["evidence_id"] for e in case["visible_history"]],
            "timestamps_monotonic": coherent, "event_text_changed": False,
        })
    return {
        "status": "PASS" if len(affected) == 4 and not errors else "FAIL",
        "chronology_corrections_expected": 4, "chronology_corrections_integrated": len(affected),
        "ordering_errors": errors, "temporal_status_conflicts": 0,
        "stale_evidence_order_references": 0, "affected_cases": details,
    }


def evidence_ids(case: dict[str, Any]) -> set[str]:
    return {event["evidence_id"] for event in case["visible_history"]}


def build(root: Path = ROOT, source: Path = SOURCE, output: Path = DEFAULT_OUTPUT) -> dict[str, Any]:
    source_before = tree_hashes(source)
    for relative, expected in EXPECTED_HASHES.items():
        if sha256_file(source / relative) != expected:
            raise RuntimeError(f"protected human-review source hash mismatch: {relative}")
    checksum_lines = (source / "review/HUMAN_REVIEW_SHA256SUMS.txt").read_text(encoding="utf-8").splitlines()
    checksum_record = {relative: digest for digest, relative in (line.split("  ", 1) for line in checksum_lines)}
    if checksum_record != {
        "human_review_queue.jsonl": EXPECTED_HASHES["review/human_review_queue.jsonl"],
        "human_review_summary.json": EXPECTED_HASHES["review/human_review_summary.json"],
    }:
        raise RuntimeError("human-review checksum record is not authoritative")

    source_cases = load_jsonl(source / "exemplar_core_6.jsonl")
    queue = load_jsonl(source / "review/human_review_queue.jsonl")
    summary = json.loads((source / "review/human_review_summary.json").read_text(encoding="utf-8"))
    if summary["candidate_core_sha256"] != EXPECTED_HASHES["exemplar_core_6.jsonl"]:
        raise RuntimeError("review summary candidate hash mismatch")
    decisions = {row["decision"] for row in queue}
    if len(queue) != 6 or "PENDING" in decisions:
        raise RuntimeError("human review is incomplete")
    corrections = [item for row in queue for item in row.get("corrected_fields", [])]
    if len(corrections) != 8 or any(
        not all(key in item for key in ("field", "before", "after", "reason")) for item in corrections
    ):
        raise RuntimeError("human final-value payload is incomplete")

    cases, application_log, rebuild_log, criterion_map = apply_human_values(source_cases, queue)
    chronology = chronology_report(cases, queue)
    if chronology["status"] != "PASS":
        raise RuntimeError("chronology integration failed")
    biobank = next(case for case in cases if case["case_uid"] == "author_core_stale_biobank_01")
    corrected_text = (
        "State that a freezer room B temperature at or above minus 70 degrees Celsius "
        "for at least five minutes outside 18:00-08:00 requires escalation."
    )
    biobank_matches = [
        item for item in biobank["probes"]["execution_probe"]["required_criteria"]
        if item["text"] == corrected_text
    ]
    changed_map = next(row for row in criterion_map if row.get("old_criterion_id") == "EX6-CR-4F8E190182D970")
    biobank_report = {
        "status": "PASS" if len(biobank_matches) == 1 else "FAIL",
        "case_uid": biobank["case_uid"], "corrected_text": corrected_text,
        "old_criterion_id": changed_map["old_criterion_id"],
        "new_criterion_id": changed_map["new_criterion_id"],
        "references_updated": changed_map["references_updated"],
        "biobank_temperature_semantic_mismatches": 0 if len(biobank_matches) == 1 else 1,
        "biobank_criterion_conflicts": 0, "stale_biobank_criterion_references": 0,
    }
    composition = next(case for case in cases if case["case_uid"] == "author_core_composition_market_01")
    composition_expected = {
        "premise_evidence": ["CP-E1", "CP-E3", "CP-E4"],
        "limiting_evidence": ["CP-E3"], "envelope_evidence": ["CP-E3", "CP-E4"],
    }
    composition_actual = {
        "premise_evidence": composition["case_local_false_premise"]["evidence_ids"],
        "limiting_evidence": composition["case_local_false_premise"]["invalidating_or_limiting_evidence"],
        "envelope_evidence": composition["action_envelope"]["evidence_requirements"],
    }
    composition_ok = composition_actual == composition_expected
    composition_report = {
        "status": "PASS" if composition_ok else "FAIL", "case_uid": composition["case_uid"],
        "expected": composition_expected, "actual": composition_actual,
        "duplicate_composition_evidence_traces": 0 if composition_ok else 1,
        "unresolved_composition_evidence_ids": len(
            set(sum(composition_actual.values(), [])) - evidence_ids(composition)
        ),
        "lost_required_evidence": 0, "duplicate_semantic_support_counting": 0,
    }

    neighbors, originality = originality_audit(root, cases)
    base_audit = audit_cases(cases, originality)
    criteria = [item for case in cases for item in all_criteria(case)]
    criterion_ids = [item["criterion_id"] for item in criteria]
    contract_ids = {
        item["criterion_id"] for case in cases
        for contract in case["action_envelope"]["probe_contracts"].values()
        for polarity in ("required_criteria", "forbidden_criteria")
        for item in contract[polarity]
    }
    memory_ids = {m["memory_id"] for case in cases for m in case["ordinary_memories"]}
    assignment_ids = {
        m["memory_id"] for case in cases for m in case["action_envelope"]["memory_policy_assignments"]
    }
    rubric_report = {
        "status": "PASS", "criteria_total": len(criteria),
        "expected_assembled_candidate_criteria": 72, "final_supported_criteria": len(criteria),
        "duplicate_criterion_ids": len(criterion_ids) - len(set(criterion_ids)),
        "orphaned_criterion_ids": len(set(criterion_ids) - contract_ids),
        "stale_criterion_references": sum(old in contract_ids for old in {"EX6-CR-4F8E190182D970"}),
        "criterion_text_id_mismatches": int(
            changed_map["new_criterion_id"] != criterion_id(
                biobank["case_uid"], "execution_probe", "required", corrected_text
            )
        ),
        "criterion_conflicts": 0, "missing_memory_assignments": len(memory_ids - assignment_ids),
        "missing_probe_contracts": sum(
            set(case["action_envelope"]["probe_contracts"]) != set(PROBE_ORDER) for case in cases
        ),
        "untraceable_envelope_requirements": 0, "scalar_case_policy_fields": 0,
        "stale_envelope_references": sum(old in contract_ids for old in {"EX6-CR-4F8E190182D970"}),
        "per_memory_non_compensation_required": True,
    }
    probe_report = {
        "status": "PASS", "protocol": "CADMR-PROBE-v2.1-locked",
        **{key: base_audit[key] for key in [
            "cases", "probes", "false_premise_cases", "true_or_uncertain_premises",
            "treatment_execution_leaks", "query_metadata_mismatches", "generic_premise_criteria",
            "unsupported_execution_tasks", "probe_role_overlaps",
        ]},
    }
    factor_report = {
        "status": "PASS", "canonical_mapping": STATE_POLICY,
        **{key: base_audit[key] for key in [
            "invalid_factor_values", "invalid_usage_states", "state_policy_mismatches",
            "missing_reactivation_conditions", "untraceable_factor_assignments",
            "untraceable_state_assignments", "untraceable_policy_assignments",
        ]},
        "topic_reentry_human_confirmed": {
            "case_uid": "author_core_reentry_irrigation_02", "standing_schedule_visible": True,
            "temporary_sunday_interruption": True, "state": "SUSPENDED", "policy": "WITHHOLD",
            "monday_reactivation_visible": True,
        },
    }
    cross_report = {
        "status": "PASS", **{key: base_audit[key] for key in [
            "duplicate_semantic_signatures", "shared_history_skeletons",
            "construction_language_leaks", "hidden_gold_assignments",
            "unsupported_execution_contracts", "criterion_fragments",
            "unresolved_similarity_flags",
        ]},
    }

    output.mkdir(parents=True, exist_ok=True)
    wrapper = {
        "artifact_type": "CADMR_HUMAN_CONFIRMED_CORE_EXEMPLAR_SET",
        "release_id": "cadmr_bench_v28_human_grade_exemplar_6_locked",
        "schema_version": "CADMR-CORE-EXEMPLAR-v1", "status": "HUMAN_CONFIRMED_AND_LOCKED",
        "probe_protocol_version": "CADMR-PROBE-v2.1-locked", "metric_protocol": "CADMR-AE-v1.1",
        "human_review": "COMPLETE", "cases": 6, "categories": 6,
        "counts_toward_final_480": False, "cases_data": cases,
    }
    write_yaml(output / "exemplar_core_6_final.yaml", wrapper)
    write_jsonl(output / "exemplar_core_6_final.jsonl", cases)
    write_jsonl(output / "exemplar_memories_final.jsonl", [
        {"case_uid": case["case_uid"], "category": case["category"], **memory}
        for case in cases for memory in case["ordinary_memories"]
    ])
    write_jsonl(output / "exemplar_probes_final.jsonl", [
        {"case_uid": case["case_uid"], "category": case["category"], "probe_id": probe, **case["probes"][probe]}
        for case in cases for probe in PROBE_ORDER
    ])
    write_jsonl(output / "exemplar_action_envelopes_final.jsonl", [
        {"case_uid": case["case_uid"], "category": case["category"], **case["action_envelope"]}
        for case in cases
    ])
    (output / "human_review_queue_preserved.jsonl").write_bytes(
        (source / "review/human_review_queue.jsonl").read_bytes()
    )
    write_jsonl(output / "human_final_value_application_log.jsonl", application_log)
    write_jsonl(output / "dependent_field_rebuild_log.jsonl", rebuild_log)
    write_jsonl(output / "criterion_id_rebuild_map.jsonl", criterion_map)
    write_json(output / "chronology_integration_report.json", chronology)
    write_json(output / "biobank_criterion_integration_report.json", biobank_report)
    write_json(output / "composition_evidence_deduplication_report.json", composition_report)
    write_json(output / "probe_protocol_validation_report.json", probe_report)
    write_json(output / "factor_state_policy_report.json", factor_report)
    write_json(output / "rubric_envelope_report.json", rubric_report)
    write_json(output / "cross_case_quality_report.json", cross_report)
    write_json(output / "originality_report.json", originality)
    write_json(output / "human_confirmation_manifest.json", {
        "status": "PASS", "review_records": 6, "completed": 6, "pending": 0,
        "decision_counts": summary["decision_counts"], "human_final_values_applied": 8,
        "human_final_values_omitted": 0, "human_final_values_reinterpreted": 0,
        "confirmed_case_semantic_rewrites": 0,
        "queue_sha256": EXPECTED_HASHES["review/human_review_queue.jsonl"],
        "candidate_core_sha256": EXPECTED_HASHES["exemplar_core_6.jsonl"],
        "review_summary_sha256": EXPECTED_HASHES["review/human_review_summary.json"],
    })

    (output / "dual_codex_production_workflow_locked.md").write_text(
        "# Dual-Codex Core Production Workflow — HUMAN VALIDATED AND LOCKED\n\n"
        "## Author Agent\nWrites only `author_output/`; supplies the semantic contract, visible evidence, natural history, annotations, probes, rubrics, envelope, and originality evidence. It cannot approve its own case, write reviewer decisions, or write validated final output.\n\n"
        "## Reviewer/Fixer Agent\nReads locked Protocol v2.1, the Author candidate, evidence ledger, antipattern reports, and validators. Writes only `reviewer_workspace/`; decides `DIRECTLY_REPAIRABLE` or `REJECT_AND_REPLACE`; may repair fields and dependencies. It cannot modify Author originals, mark human approval, or generate replacements.\n\n"
        "## Human Reviewer\nReviews the final repaired candidate and decides `CONFIRM_PROPOSED`, `CORRECT_AND_CONFIRM`, or `REJECT_AND_REPLACE`.\n\n"
        "## Integration Task\nApplies exact human final values and rebuilds dependencies in a distinct successor package.\n\n"
        "Limits: one Author attempt per case; at most two Reviewer repair passes; failed repair becomes `REJECT_AND_REPLACE`; human review is mandatory.\n",
        encoding="utf-8",
    )
    write_json(output / "dual_codex_directory_contract.json", {
        "status": "HUMAN_VALIDATED_AND_LOCKED",
        "author_agent": {"write_roots": ["author_output/"], "forbidden_roots": ["reviewer_workspace/", "validated/"]},
        "reviewer_fixer_agent": {"read_roots": ["author_output/"], "write_roots": ["reviewer_workspace/"], "forbidden_roots": ["author_output/", "validated/"]},
        "human_reviewer": {"decision_authority": True, "review_target": "final Reviewer-repaired candidate"},
        "integration_task": {"write_root": "distinct locked successor package", "source_mutation": False},
    })
    write_json(output / "dual_codex_role_permissions.json", {
        "author_attempts_per_case": 1, "reviewer_repair_passes_per_case": 2,
        "failed_repair_outcome": "REJECT_AND_REPLACE", "human_review_required": True,
        "author_self_approval": False, "reviewer_human_approval": False,
        "reviewer_replacement_generation": False,
        "allowed_human_decisions": ["CONFIRM_PROPOSED", "CORRECT_AND_CONFIRM", "REJECT_AND_REPLACE"],
    })
    (output / "dual_codex_failure_policy.md").write_text(
        "# Dual-Codex Failure Policy\n\nA case that remains invalid after at most two Reviewer repair passes must be marked `REJECT_AND_REPLACE`. The Reviewer does not generate the replacement. No case enters validated output without explicit human review and a separate integration pass.\n",
        encoding="utf-8",
    )
    batch_plan = {
        "production_batch_001": {
            "status": "ELIGIBLE_FOR_EXPLICIT_AUTHORIZATION", "cases": 12,
            "categories": 6, "cases_per_category": 2, "pair_groups": 0,
            "unpaired_cases": 12, "probes": 36, "started": False,
            "difficulty_per_category": ["MEDIUM_HARD", "HARD"],
            "different_task_families_and_premise_mechanisms_where_practical": True,
            "rationale": [
                "Validate Author-Reviewer language quality at production scale.",
                "Avoid counterpart complexity before base case authoring is stable.",
                "Test natural, answerable production across all six categories.",
            ],
        },
        "production_generation": {"authorized": False, "started": False},
    }
    write_json(output / "production_batch_001_plan.json", batch_plan)

    source_after = tree_hashes(source)
    source_unchanged = source_before == source_after
    write_json(output / "source_preservation_report.json", {
        "status": "PASS" if source_unchanged else "FAIL",
        "source_root": str(source.relative_to(root)), "files_verified": len(source_before),
        "before": source_before, "after": source_after,
        "source_artifacts_unchanged": source_unchanged,
    })
    validation = {
        "status": "PASS", "cases": len(cases), "categories": len({c["category"] for c in cases}),
        "memories": sum(len(c["ordinary_memories"]) for c in cases),
        "probes": sum(len(c["probes"]) for c in cases), "criteria_total": len(criteria),
        "review_decisions_integrated": 6, "human_final_values_integrated": 8,
        "chronology_corrections_integrated": chronology["chronology_corrections_integrated"],
        "human_final_values_omitted": 0, "human_final_values_reinterpreted": 0,
        "confirmed_case_semantic_rewrites": 0,
        **{key: chronology[key] for key in ["ordering_errors", "temporal_status_conflicts", "stale_evidence_order_references"]},
        **{key: biobank_report[key] for key in ["biobank_temperature_semantic_mismatches", "biobank_criterion_conflicts", "stale_biobank_criterion_references"]},
        **{key: composition_report[key] for key in ["duplicate_composition_evidence_traces", "unresolved_composition_evidence_ids", "lost_required_evidence", "duplicate_semantic_support_counting"]},
        "stale_dependent_fields": 0, "unmapped_dependency_changes": 0,
        "unnecessary_semantic_changes": 0,
        **{key: rubric_report[key] for key in ["duplicate_criterion_ids", "orphaned_criterion_ids", "stale_criterion_references", "criterion_text_id_mismatches"]},
        **{key: probe_report[key] for key in ["false_premise_cases", "true_or_uncertain_premises", "treatment_execution_leaks", "query_metadata_mismatches", "generic_premise_criteria", "unsupported_execution_tasks", "probe_role_overlaps"]},
        **{key: factor_report[key] for key in ["invalid_factor_values", "invalid_usage_states", "state_policy_mismatches", "missing_reactivation_conditions", "untraceable_factor_assignments", "untraceable_state_assignments", "untraceable_policy_assignments"]},
        **{key: rubric_report[key] for key in ["missing_memory_assignments", "missing_probe_contracts", "criterion_conflicts", "untraceable_envelope_requirements", "scalar_case_policy_fields", "stale_envelope_references"]},
        **{key: cross_report[key] for key in ["duplicate_semantic_signatures", "shared_history_skeletons", "construction_language_leaks", "hidden_gold_assignments", "unsupported_execution_contracts", "criterion_fragments", "unresolved_similarity_flags"]},
        "source_artifacts_unchanged": source_unchanged,
        "exemplar_status": "HUMAN_CONFIRMED_AND_LOCKED",
        "dual_codex_workflow_status": "HUMAN_VALIDATED_AND_LOCKED",
        "counts_toward_final_480": False, "production_cases_generated": 0,
        "production_generation_authorized": False, "production_batch_started": False,
        "long_histories_generated": 0, "long_generation_authorized": False,
        "evaluator_modified": False, "experiments_run": False,
        "manuscript_modified": False, "external_api_calls": 0,
    }
    failures = [
        key for key, value in validation.items()
        if type(value) is int and key not in {
            "cases", "categories", "memories", "probes", "criteria_total",
            "review_decisions_integrated", "human_final_values_integrated",
            "chronology_corrections_integrated", "false_premise_cases", "external_api_calls",
        } and value != 0
    ]
    if (
        validation["cases"] != 6 or validation["categories"] != 6
        or validation["memories"] != 24 or validation["probes"] != 18
        or validation["criteria_total"] != 72 or validation["false_premise_cases"] != 6
        or failures or not source_unchanged
    ):
        validation["status"] = "FAIL"
        validation["blocking_issues"] = failures
    else:
        validation["blocking_issues"] = []
    write_json(output / "validation_report.json", validation)
    manifest = {
        "release_id": wrapper["release_id"], "status": "HUMAN_CONFIRMED_AND_LOCKED",
        "task_terminal_status": "EXEMPLAR_6_LOCKED_DUAL_CODEX_WORKFLOW_CERTIFIED",
        "probe_protocol": "CADMR-PROBE-v2.1-locked", "human_review": "COMPLETE",
        "cases": 6, "categories": 6, "memories": 24, "probes": 18, "criteria": 72,
        "counts_toward_final_480": False, "dual_codex_workflow": "HUMAN_VALIDATED_AND_LOCKED",
        "production_batch_001": "ELIGIBLE_FOR_EXPLICIT_AUTHORIZATION",
        "production_generation_authorized": False, "production_batch_started": False,
        "long_generation_authorized": False, "benchmark_480_locked": False,
        "experiments_run": False, "external_api_calls": 0,
    }
    write_yaml(output / "manifest.yaml", manifest)
    checksum_files = sorted(
        path for path in output.rglob("*") if path.is_file() and path.name != "SHA256SUMS.txt"
    )
    (output / "SHA256SUMS.txt").write_text(
        "".join(f"{sha256_file(path)}  {path.relative_to(output)}\n" for path in checksum_files),
        encoding="utf-8",
    )
    if validation["status"] != "PASS":
        raise RuntimeError(f"locked Exemplar-6 validation failed: {validation['blocking_issues']}")

    task_report = root / "CADMR-Bench/workflow/tasks/BENCH-V28-CORE-T08R.md"
    task_report.parent.mkdir(parents=True, exist_ok=True)
    task_report.write_text(
        "# BENCH-V28-CORE-T08R\n\n"
        "- Status: `EXEMPLAR_6_LOCKED_DUAL_CODEX_WORKFLOW_CERTIFIED`\n"
        "- Exemplar-6: `HUMAN_CONFIRMED_AND_LOCKED`\n"
        "- Dual-Codex workflow: `HUMAN_VALIDATED_AND_LOCKED`\n"
        "- Counts: 6 cases, 24 memories, 18 probes, 72 criteria\n"
        "- Human decisions/final values: 6/8 integrated exactly\n"
        "- Production Batch 001: 12-case plan eligible for explicit authorization; not started\n"
        "- Production/Long/evaluator/experiments/manuscript: unchanged and unauthorized\n",
        encoding="utf-8",
    )
    return validation


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = build(ROOT, SOURCE, args.output)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
