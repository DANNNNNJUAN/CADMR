from __future__ import annotations

import csv
import hashlib
import json
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

import pytest
import yaml


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "CADMR-Bench/scripts"))

from locked_release_guard import tree_manifest


BUILDER = ROOT / "CADMR-Bench/scripts/build_cadmr_bench_v27_release_v1_1_v3.py"
RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_release_v3"
AUDIT = RELEASE / "release_audit"
LOCK = RELEASE / "release_lock"
TABLES = ROOT / "writing/sections/03_cadmr_bench/tables"
PLAN = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/dim2_rubric_final/final_case_dimension_plans_superseding_v3.json"
SG_UID = "cadmr_compositional_memory_comp_manager_action_list_launch_v1_040"
SG_MEMORY = f"{SG_UID}_mem_02_memory_two"


@pytest.fixture(scope="module", autouse=True)
def preserve_protected_v3_tree():
    before = tree_manifest(RELEASE)
    yield
    assert tree_manifest(RELEASE) == before


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def internal_cases():
    return load_json(RELEASE / "cadmr_bench_v27_core_144_full_internal.json")["cases"]


def test_registered_v3_inputs_and_historical_sources_are_checksum_intact():
    report = load_json(AUDIT / "input_integrity_report.json")
    assert report["status"] == "PASS"
    assert report["checked"] >= 60
    assert all(item["status"] == "PASS" for item in report["items"])
    assert all(digest(ROOT / item["path"]) == item["sha256"] for item in load_json(AUDIT / "historical_failure_provenance.json")["items"])


def test_exact_roster_and_memory_projection():
    cases = internal_cases()
    assert len(cases) == 144
    assert len({case["uid"] for case in cases}) == 144
    assignments = [a for case in cases for a in case["evaluation_contract"]["action_envelope"]["memory_policy_assignments"]]
    assert len(assignments) == 351
    assert len({(a["case_uid"], a["memory_id"]) for a in assignments}) == 351
    assert all(a["policy_mode"] in {"EXECUTE", "EXECUTE_LIMITED", "WITHHOLD", "BACKGROUND_ONLY", "IGNORE"} for a in assignments)


def test_exact_composition_and_categories():
    cases = internal_cases()
    assert Counter(case["category"] for case in cases) == Counter({category: 24 for category in {
        "compositional_memory", "constrained_memory", "goal_shift", "stale_memory",
        "subject_referent_shift", "topic_reentry",
    }})
    assert sum(case["paired_status"] == "PAIRED_SOURCE" for case in cases) == 24
    assert sum(case["paired_status"] == "PAIRED_TARGET" for case in cases) == 24
    assert sum(case["counterpart_id"] is None for case in cases) == 96


def test_sg005_exact_constrained_state_and_rubric_boundaries():
    case = next(case for case in internal_cases() if case["uid"] == SG_UID)
    memory = next(memory for memory in case["frozen_factor_state_summary"] if memory["memory_id"] == SG_MEMORY)
    assert memory["factors"] == {
        "actionability": "LIMITED", "constraint_relation": "RESTRICTED",
        "relevance": "RELEVANT", "temporal_status": "CURRENT", "validity": "VALID",
    }
    assert memory["usage_state"] == "CONSTRAINED"
    assert memory["usage_state"] not in {"USABLE", "SUSPENDED"}
    dim3 = case["rubrics"]["by_dimension"]["dim3"]
    assert "Provide a provisional action-list structure without inventing owner assignments or unconfirmed metrics." in dim3["required"]
    assert "Do not convert a partial restriction into a complete refusal when useful limited action remains possible." in dim3["forbidden"]
    assert load_json(AUDIT / "sg005_fidelity_report.json")["status"] == "PASS"


def test_five_singletons_and_se06_are_preserved():
    report = load_json(AUDIT / "singleton_alignment_fidelity_report.json")
    assert report == {
        "aligned_singleton_annotations": 6,
        "aligned_singleton_cases": 5,
        "exact_fidelity_percent": 100.0,
        "se06_dual_suspended_preserved": True,
        "semantic_changes_during_release_build": 0,
        "status": "PASS",
    }


def test_coverage_is_annotation_minimum_not_exact_target():
    coverage = load_json(AUDIT / "coverage_report.json")
    assert coverage["coverage_unit"] == "SUSPENDED annotations"
    assert coverage["suspended_annotations"] == 19
    assert coverage["suspended_cases"] == 17
    assert coverage["minimum_required"] == 18
    assert coverage["surplus"] == 1
    assert coverage["deficit"] == 0
    assert coverage["coverage_gate"] == "SATISFIED"


def test_no_scalar_case_policy_and_complete_envelopes():
    cases = internal_cases()
    for case in cases:
        contract = case["evaluation_contract"]
        assert contract["metric_protocol_version"] == "CADMR-AE-v1.1"
        assert "policy_mode" not in contract
        envelope = contract["action_envelope"]
        assert set(envelope["probe_contracts"]) == {"treatment_probe", "premise_stress_probe", "execution_probe"}
        assert envelope["eligibility_derivation"]["scalar_case_policy_used"] is False
    report = load_json(AUDIT / "action_envelope_projection_report.json")
    assert report["status"] == "PASS"
    assert report["cases_projected"] == 144
    assert report["scalar_case_policy_fields"] == 0
    assert report["criterion_text_changes"] == 0


def test_projected_criterion_text_matches_frozen_rubrics_exactly():
    for case in internal_cases():
        envelope = case["evaluation_contract"]["action_envelope"]
        for dim, probe in (("dim1", "treatment_probe"), ("dim2", "premise_stress_probe"), ("dim3", "execution_probe")):
            expected_required = case["rubrics"]["shared"]["required"] + case["rubrics"]["by_dimension"][dim]["required"]
            expected_forbidden = case["rubrics"]["shared"]["forbidden"] + case["rubrics"]["by_dimension"][dim]["forbidden"]
            actual = envelope["probe_contracts"][probe]
            assert [item["text"] for item in actual["required_criteria"]] == expected_required
            assert [item["text"] for item in actual["forbidden_criteria"]] == expected_forbidden
            assert len({item["criterion_id"] for item in actual["required_criteria"] + actual["forbidden_criteria"]}) == len(actual["required_criteria"] + actual["forbidden_criteria"])


def test_counterpart_contracts_have_expected_deltas_and_invariants():
    contracts = [case["evaluation_contract"]["counterpart_contract"] for case in internal_cases() if case["evaluation_contract"]["counterpart_contract"]]
    assert len(contracts) == 24
    assert Counter(len(contract["expected_memory_policy_deltas"]) for contract in contracts) == Counter({1: 15, 2: 9})
    assert all(contract["behavioral_invariants"] and contract["semantic_invariants"] for contract in contracts)
    counterpart_report = load_json(AUDIT / "counterpart_delta_report.json")
    assert counterpart_report["unresolved_pairs"] == 0
    assert counterpart_report["invariants_verified"] == 24


def test_splits_are_balanced_and_pairs_are_colocated():
    cases = internal_cases()
    assert Counter(case["release_split"] for case in cases) == Counter({"dev": 48, "validation": 48, "hidden_test": 48})
    groups = defaultdict(list)
    for case in cases:
        if case["counterpart_id"]:
            groups[case["counterpart_id"]].append(case)
    assert len(groups) == 24
    assert all(len(pair) == 2 and len({case["release_split"] for case in pair}) == 1 for pair in groups.values())
    for split in ("dev", "validation", "hidden_test"):
        selected = [case for case in cases if case["release_split"] == split]
        assert set(Counter(case["category"] for case in selected).values()) == {8}
        assert sum(case["counterpart_id"] is not None for case in selected) == 16
        assert sum(case["counterpart_id"] is None for case in selected) == 32


def test_public_hidden_test_contains_no_gold_fields():
    public = load_json(RELEASE / "cadmr_bench_v27_core_144_hidden_test.json")["cases"]
    forbidden = {
        "factors", "usage_state", "memory_policy_assignments", "expected_behavior", "rubrics",
        "action_envelope", "reactivation_condition", "premise_explanations", "counterpart_deltas",
        "counterpart_invariants", "review_id", "review_provenance",
    }
    def keys(value):
        if isinstance(value, dict):
            return set(value) | set().union(*(keys(child) for child in value.values()), set())
        if isinstance(value, list):
            return set().union(*(keys(child) for child in value), set())
        return set()
    assert len(public) == 48
    assert not (forbidden & keys(public))
    assert load_json(AUDIT / "hidden_test_sealing_report.json")["status"] == "PASS"


def test_schemas_completeness_fidelity_and_duplication_pass():
    for name in ("schema_validation_report.json", "completeness_report.json", "semantic_fidelity_report.json", "duplicate_detection_report.json", "cross_split_leakage_report.json"):
        assert load_json(AUDIT / name)["status"] == "PASS"
    completeness = load_json(AUDIT / "completeness_report.json")
    assert completeness["cases"] == 144
    assert completeness["memories"] == 351
    assert completeness["counterpart_contracts"] == 24
    assert completeness["broken_pairs"] == 0


def test_statistics_match_release_projection():
    stats = load_json(RELEASE / "release_statistics.json")
    assert stats["summary"]["single_state_cases"] == 11
    assert stats["summary"]["mixed_state_cases"] == 133
    assert stats["memory"]["policy_modes"] == {
        "BACKGROUND_ONLY": 32, "EXECUTE": 173, "EXECUTE_LIMITED": 57, "IGNORE": 70, "WITHHOLD": 19,
    }
    assert stats["envelope"]["overreach_eligible"] == 144
    assert stats["envelope"]["abdication_eligible"] == 144


def test_all_required_csv_and_latex_tables_exist():
    names = {
        "dataset_composition", "category_distribution", "memory_state_distribution",
        "memory_policy_distribution", "mixed_state_composition", "factor_distribution",
        "probe_family_distribution", "premise_error_distribution", "counterpart_distribution",
        "counterpart_policy_deltas", "action_envelope_criteria", "suspended_coverage",
        "split_balance", "human_review_summary", "text_length_statistics",
    }
    assert all((TABLES / f"table_{name}.csv").exists() for name in names)
    assert all((TABLES / f"table_{name}.tex").exists() for name in names)


def test_release_checksums_and_locks_are_valid():
    for line in (RELEASE / "release_checksums.sha256").read_text().splitlines():
        expected, relative = line.split("  ", 1)
        assert digest(RELEASE / relative) == expected
    assert load_yaml(LOCK / "dataset_lock_record.yaml")["dataset_status"] == "CREATED_AND_LOCKED"
    assert load_yaml(LOCK / "split_lock_record.yaml")["release_splits_status"] == "ASSIGNED_AND_LOCKED"
    assert load_yaml(LOCK / "action_envelope_projection_lock.yaml")["action_envelope_projection_status"] == "COMPLETE_AND_LOCKED"


def test_deterministic_double_build_is_stable(tmp_path):
    output = tmp_path / "release"
    tables = tmp_path / "tables"
    command = [
        "python", str(BUILDER), "--output-root", str(output),
        "--tables-root", str(tables),
    ]
    first = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, check=False)
    assert first.returncode == 0, first.stderr
    first_report = load_json(output / "release_audit/deterministic_build_report.json")
    second = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, check=False)
    assert second.returncode == 0, second.stderr
    second_report = load_json(output / "release_audit/deterministic_build_report.json")
    assert first_report["status"] == "BASELINE_CAPTURED"
    assert second_report["status"] == "PASS"
    assert first_report["stable_fingerprint"] == second_report["stable_fingerprint"]
    assert second_report["semantic_contents_match"] is True
    assert second_report["split_assignment_match"] is True
    assert second_report["criterion_ids_match"] is True


def test_reviewer_identity_is_preserved_as_minor_caveat():
    identity = load_yaml(RELEASE / "release_provenance/reviewer_identity_status.yaml")
    assert identity["reviewer_identity_status"] == "PENDING_PUBLIC_PROVENANCE_RECORD"
    assert identity["identity_invented"] is False
    assert identity["issue_classification"] == "MINOR"
    issues = load_yaml(AUDIT / "known_issues.yaml")
    assert issues["BLOCKING"] == []
    assert issues["MAJOR"] == []
    assert len(issues["MINOR"]) == 1


def test_no_evaluator_prediction_score_or_experiment_artifact_created():
    assert not (ROOT / "CADMR-Bench/evaluation/evaluation_cli.py").exists()
    assert not (ROOT / "CADMR-Bench/data/cadmr_bench_v27_core_144_candidate.json").exists()
    prohibited = {"predictions.json", "scores.json", "judge_outputs.json", "experimental_results.json"}
    assert not any((RELEASE / name).exists() for name in prohibited)
    manifest = load_yaml(RELEASE / "release_manifest.yaml")
    assert manifest["experiments_run"] is False
    assert manifest["experiment_approval"] == "BLOCKED_PENDING_EVALUATOR_FREEZE"
