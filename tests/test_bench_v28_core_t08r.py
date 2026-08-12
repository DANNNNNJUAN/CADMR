from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "CADMR-Bench/scripts"
sys.path.insert(0, str(SCRIPTS))
SPEC = importlib.util.spec_from_file_location(
    "integrate_v28_core_exemplar_6", SCRIPTS / "integrate_v28_core_exemplar_6.py"
)
assert SPEC and SPEC.loader
integration = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(integration)
SOURCE = integration.SOURCE
OUTPUT = integration.DEFAULT_OUTPUT


def jsonl(path: Path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def report(name: str):
    return json.loads((OUTPUT / name).read_text())


def cases():
    return jsonl(OUTPUT / "exemplar_core_6_final.jsonl")


def test_authoritative_review_hashes_are_exact():
    for relative, expected in integration.EXPECTED_HASHES.items():
        assert integration.sha256_file(SOURCE / relative) == expected


def test_human_decision_distribution_is_complete():
    queue = jsonl(SOURCE / "review/human_review_queue.jsonl")
    assert len(queue) == 6
    assert sum(row["decision"] == "CONFIRM_PROPOSED" for row in queue) == 1
    assert sum(row["decision"] == "CORRECT_AND_CONFIRM" for row in queue) == 5
    assert sum(row["decision"] == "REJECT_AND_REPLACE" for row in queue) == 0
    assert sum(row["decision"] == "PENDING" for row in queue) == 0


def test_all_eight_human_values_are_logged_exactly():
    rows = jsonl(OUTPUT / "human_final_value_application_log.jsonl")
    corrections = [row for row in rows if "human_final_value_number" in row]
    assert len(corrections) == 8
    assert all(row["applied_exactly"] and not row["reinterpreted"] for row in corrections)


def test_confirmed_topic_reentry_is_semantically_preserved():
    source_case = next(c for c in jsonl(SOURCE / "exemplar_core_6.jsonl") if c["case_uid"] == "author_core_reentry_irrigation_02")
    final_case = next(c for c in cases() if c["case_uid"] == source_case["case_uid"])
    for key in source_case:
        if key not in {"semantic_fingerprint_sha256", "human_confirmation"}:
            assert final_case[key] == source_case[key]


def test_four_chronology_corrections_are_monotonic():
    chronology = report("chronology_integration_report.json")
    assert chronology["chronology_corrections_integrated"] == 4
    assert chronology["ordering_errors"] == 0
    assert all(item["timestamps_monotonic"] for item in chronology["affected_cases"])


def test_biobank_criterion_text_and_id_are_rebuilt():
    result = report("biobank_criterion_integration_report.json")
    assert result["status"] == "PASS"
    assert result["old_criterion_id"] == "EX6-CR-4F8E190182D970"
    assert result["new_criterion_id"] != result["old_criterion_id"]
    assert result["stale_biobank_criterion_references"] == 0


def test_composition_evidence_is_exactly_deduplicated():
    result = report("composition_evidence_deduplication_report.json")
    assert result["status"] == "PASS"
    assert result["actual"] == {
        "premise_evidence": ["CP-E1", "CP-E3", "CP-E4"],
        "limiting_evidence": ["CP-E3"],
        "envelope_evidence": ["CP-E3", "CP-E4"],
    }


def test_exact_final_counts():
    validation = report("validation_report.json")
    assert (validation["cases"], validation["categories"]) == (6, 6)
    assert (validation["memories"], validation["probes"], validation["criteria_total"]) == (24, 18, 72)


def test_criterion_map_has_one_changed_and_71_stable_ids():
    rows = jsonl(OUTPUT / "criterion_id_rebuild_map.jsonl")
    assert len(rows) == 72
    assert sum(row.get("status") == "UNCHANGED_STABLE_ID" for row in rows) == 71
    assert sum("references_updated" in row for row in rows) == 1


def test_probe_protocol_v21_revalidation_passes():
    probe = report("probe_protocol_validation_report.json")
    assert probe["protocol"] == "CADMR-PROBE-v2.1-locked"
    assert probe["false_premise_cases"] == 6
    for key in [
        "true_or_uncertain_premises", "treatment_execution_leaks", "query_metadata_mismatches",
        "generic_premise_criteria", "unsupported_execution_tasks", "probe_role_overlaps",
    ]:
        assert probe[key] == 0


def test_factor_state_policy_revalidation_and_topic_reentry():
    factor = report("factor_state_policy_report.json")
    assert factor["status"] == "PASS"
    assert factor["topic_reentry_human_confirmed"]["state"] == "SUSPENDED"
    assert factor["topic_reentry_human_confirmed"]["policy"] == "WITHHOLD"
    for key in [
        "invalid_factor_values", "invalid_usage_states", "state_policy_mismatches",
        "missing_reactivation_conditions", "untraceable_factor_assignments",
        "untraceable_state_assignments", "untraceable_policy_assignments",
    ]:
        assert factor[key] == 0


def test_rubric_and_envelope_rebuild_has_no_stale_references():
    rubric = report("rubric_envelope_report.json")
    assert rubric["final_supported_criteria"] == 72
    for key in [
        "duplicate_criterion_ids", "orphaned_criterion_ids", "stale_criterion_references",
        "criterion_text_id_mismatches", "criterion_conflicts", "missing_memory_assignments",
        "missing_probe_contracts", "untraceable_envelope_requirements", "scalar_case_policy_fields",
        "stale_envelope_references",
    ]:
        assert rubric[key] == 0


def test_cross_case_and_originality_checks_pass():
    cross = report("cross_case_quality_report.json")
    originality = report("originality_report.json")
    assert cross["status"] == originality["status"] == "PASS"
    assert originality["neighbors_per_case"] == 5
    assert originality["unresolved_similarity_flags"] == 0


def test_source_tree_is_preserved_byte_identically():
    preservation = report("source_preservation_report.json")
    assert preservation["source_artifacts_unchanged"] is True
    assert preservation["before"] == preservation["after"] == integration.tree_hashes(SOURCE)


def test_dual_codex_directory_and_role_boundaries_are_locked():
    directory = report("dual_codex_directory_contract.json")
    roles = report("dual_codex_role_permissions.json")
    assert directory["status"] == "HUMAN_VALIDATED_AND_LOCKED"
    assert directory["author_agent"]["write_roots"] == ["author_output/"]
    assert directory["reviewer_fixer_agent"]["write_roots"] == ["reviewer_workspace/"]
    assert roles["author_attempts_per_case"] == 1
    assert roles["reviewer_repair_passes_per_case"] == 2
    assert roles["failed_repair_outcome"] == "REJECT_AND_REPLACE"
    assert roles["human_review_required"] is True


def test_production_batch_is_plan_only_and_unstarted():
    plan = report("production_batch_001_plan.json")["production_batch_001"]
    assert plan == {
        **plan,
        "status": "ELIGIBLE_FOR_EXPLICIT_AUTHORIZATION", "cases": 12,
        "categories": 6, "cases_per_category": 2, "pair_groups": 0,
        "unpaired_cases": 12, "probes": 36, "started": False,
    }


def test_no_production_case_or_long_history_was_generated():
    validation = report("validation_report.json")
    assert validation["production_cases_generated"] == 0
    assert validation["long_histories_generated"] == 0
    assert validation["production_generation_authorized"] is False
    assert validation["long_generation_authorized"] is False


def test_evaluator_experiments_and_manuscript_remain_unchanged():
    validation = report("validation_report.json")
    assert validation["evaluator_modified"] is False
    assert validation["experiments_run"] is False
    assert validation["manuscript_modified"] is False
    assert validation["external_api_calls"] == 0


def test_package_checksums_verify():
    for line in (OUTPUT / "SHA256SUMS.txt").read_text().splitlines():
        expected, relative = line.split("  ", 1)
        assert integration.sha256_file(OUTPUT / relative) == expected


def test_manifest_locks_only_exemplar_and_workflow():
    manifest = yaml.safe_load((OUTPUT / "manifest.yaml").read_text())
    assert manifest["status"] == "HUMAN_CONFIRMED_AND_LOCKED"
    assert manifest["dual_codex_workflow"] == "HUMAN_VALIDATED_AND_LOCKED"
    assert manifest["counts_toward_final_480"] is False
    assert manifest["benchmark_480_locked"] is False
    assert manifest["production_batch_started"] is False


def test_workflow_task_registration_is_exact():
    registry = yaml.safe_load((ROOT / "writing/task_registry.yaml").read_text())
    task = next(row for row in registry["tasks"] if row["task_id"] == "BENCH-V28-CORE-T08R")
    assert task["task_type"] == "FINAL_HUMAN_CORRECTION_INTEGRATION_AND_WORKFLOW_LOCK"
    assert task["human_approval_required"] is False
    assert task["auto_recommend"] is False
    assert task["remediation_authorization"]["production_generation_allowed"] is False
