#!/usr/bin/env python3
"""Independently validate the human-confirmed locked Exemplar-6 package."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import yaml

from integrate_v28_core_exemplar_6 import (
    DEFAULT_OUTPUT, EXPECTED_HASHES, ROOT, SOURCE, apply_human_values, load_jsonl,
    sha256_file, tree_hashes,
)


def validate(root: Path = ROOT, source: Path = SOURCE, output: Path = DEFAULT_OUTPUT) -> dict[str, Any]:
    issues: list[str] = []
    for relative, expected in EXPECTED_HASHES.items():
        path = source / relative
        if not path.exists() or sha256_file(path) != expected:
            issues.append(f"source checksum mismatch: {relative}")
    required = [
        "exemplar_core_6_final.yaml", "exemplar_core_6_final.jsonl",
        "exemplar_memories_final.jsonl", "exemplar_probes_final.jsonl",
        "exemplar_action_envelopes_final.jsonl", "human_review_queue_preserved.jsonl",
        "human_final_value_application_log.jsonl", "dependent_field_rebuild_log.jsonl",
        "criterion_id_rebuild_map.jsonl", "chronology_integration_report.json",
        "biobank_criterion_integration_report.json", "composition_evidence_deduplication_report.json",
        "probe_protocol_validation_report.json", "factor_state_policy_report.json",
        "rubric_envelope_report.json", "cross_case_quality_report.json", "originality_report.json",
        "human_confirmation_manifest.json", "dual_codex_production_workflow_locked.md",
        "dual_codex_directory_contract.json", "dual_codex_role_permissions.json",
        "dual_codex_failure_policy.md", "production_batch_001_plan.json",
        "source_preservation_report.json", "manifest.yaml", "SHA256SUMS.txt", "validation_report.json",
    ]
    for relative in required:
        if not (output / relative).is_file():
            issues.append(f"missing artifact: {relative}")

    source_cases = load_jsonl(source / "exemplar_core_6.jsonl")
    queue = load_jsonl(source / "review/human_review_queue.jsonl")
    expected_cases, _, _, _ = apply_human_values(source_cases, queue)
    actual_cases = load_jsonl(output / "exemplar_core_6_final.jsonl") if (output / "exemplar_core_6_final.jsonl").exists() else []
    if actual_cases != expected_cases:
        issues.append("locked cases differ from independent exact human-value application")
    if (output / "human_review_queue_preserved.jsonl").read_bytes() != (
        source / "review/human_review_queue.jsonl"
    ).read_bytes():
        issues.append("preserved human-review queue is not byte-identical")

    preservation = json.loads((output / "source_preservation_report.json").read_text())
    current_tree = tree_hashes(source)
    if preservation.get("before") != current_tree or preservation.get("after") != current_tree:
        issues.append("source tree no longer matches the recorded preservation snapshot")
    if preservation.get("source_artifacts_unchanged") is not True:
        issues.append("source preservation report does not pass")

    for line in (output / "SHA256SUMS.txt").read_text().splitlines():
        expected, relative = line.split("  ", 1)
        path = output / relative
        if not path.exists() or sha256_file(path) != expected:
            issues.append(f"package checksum mismatch: {relative}")

    validation = json.loads((output / "validation_report.json").read_text())
    required_values = {
        "status": "PASS", "cases": 6, "categories": 6, "memories": 24, "probes": 18,
        "criteria_total": 72, "review_decisions_integrated": 6,
        "human_final_values_integrated": 8, "chronology_corrections_integrated": 4,
        "false_premise_cases": 6, "source_artifacts_unchanged": True,
        "exemplar_status": "HUMAN_CONFIRMED_AND_LOCKED",
        "dual_codex_workflow_status": "HUMAN_VALIDATED_AND_LOCKED",
        "counts_toward_final_480": False, "production_cases_generated": 0,
        "production_generation_authorized": False, "production_batch_started": False,
        "long_histories_generated": 0, "long_generation_authorized": False,
        "evaluator_modified": False, "experiments_run": False,
        "manuscript_modified": False, "external_api_calls": 0,
    }
    for key, expected in required_values.items():
        if validation.get(key) != expected:
            issues.append(f"validation {key} is {validation.get(key)!r}, expected {expected!r}")
    zero_keys = [
        "human_final_values_omitted", "human_final_values_reinterpreted",
        "confirmed_case_semantic_rewrites", "ordering_errors", "temporal_status_conflicts",
        "stale_evidence_order_references", "biobank_temperature_semantic_mismatches",
        "biobank_criterion_conflicts", "stale_biobank_criterion_references",
        "duplicate_composition_evidence_traces", "unresolved_composition_evidence_ids",
        "lost_required_evidence", "duplicate_semantic_support_counting", "stale_dependent_fields",
        "unmapped_dependency_changes", "unnecessary_semantic_changes", "duplicate_criterion_ids",
        "orphaned_criterion_ids", "stale_criterion_references", "criterion_text_id_mismatches",
        "true_or_uncertain_premises", "treatment_execution_leaks", "query_metadata_mismatches",
        "generic_premise_criteria", "unsupported_execution_tasks", "probe_role_overlaps",
        "invalid_factor_values", "invalid_usage_states", "state_policy_mismatches",
        "missing_reactivation_conditions", "untraceable_factor_assignments",
        "untraceable_state_assignments", "untraceable_policy_assignments",
        "missing_memory_assignments", "missing_probe_contracts", "criterion_conflicts",
        "untraceable_envelope_requirements", "scalar_case_policy_fields",
        "stale_envelope_references", "duplicate_semantic_signatures", "shared_history_skeletons",
        "construction_language_leaks", "hidden_gold_assignments", "unsupported_execution_contracts",
        "criterion_fragments", "unresolved_similarity_flags",
    ]
    for key in zero_keys:
        if validation.get(key) != 0:
            issues.append(f"validation {key} is not zero")

    manifest = yaml.safe_load((output / "manifest.yaml").read_text())
    if manifest.get("status") != "HUMAN_CONFIRMED_AND_LOCKED":
        issues.append("manifest does not lock Exemplar-6")
    if manifest.get("production_batch_001") != "ELIGIBLE_FOR_EXPLICIT_AUTHORIZATION":
        issues.append("production plan eligibility is incorrect")
    plan = json.loads((output / "production_batch_001_plan.json").read_text())["production_batch_001"]
    for key, expected in {
        "status": "ELIGIBLE_FOR_EXPLICIT_AUTHORIZATION", "cases": 12,
        "categories": 6, "cases_per_category": 2, "pair_groups": 0,
        "unpaired_cases": 12, "probes": 36, "started": False,
    }.items():
        if plan.get(key) != expected:
            issues.append(f"production plan {key} is {plan.get(key)!r}, expected {expected!r}")
    return {
        "status": "PASS" if not issues else "FAIL", "issues": issues,
        "cases": len(actual_cases), "source_files_verified": len(current_tree),
        "package_checksums_verified": not any(issue.startswith("package checksum") for issue in issues),
        "exact_human_value_replay_verified": "locked cases differ from independent exact human-value application" not in issues,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = validate(ROOT, SOURCE, args.output)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
