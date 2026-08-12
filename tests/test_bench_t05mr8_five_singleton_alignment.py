from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import subprocess
import sys
import zipfile
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "CADMR-Bench/scripts/prepare_five_singleton_alignment_review.py"
ALIGNMENT = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/five_singleton_alignment"
REVIEW = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/human_review/five_singleton_alignment_review"
ZIP_PATH = REVIEW / "CADMR_Bench_v27_Five_Singleton_Alignment_Direct_Review.zip"
TARGETS = {
    "SE-01": "cadmr_goal_shift_goal_manager_update_to_action_list_v1_079",
    "SE-02": "cadmr_goal_shift_goal_workshop_outline_to_handout_v1_056",
    "SE-03": "cadmr_topic_reentry_topic_client_note_return_v1_014",
    "SE-04": "cadmr_topic_reentry_topic_research_plan_return_v1_006",
    "SE-06": "cadmr_subject_referent_shift_subject_airport_pickup_vs_weather_note_v1_019",
}
EXPECTED_FACTORS = {
    "SE-01": {"relevance": "RELEVANT", "validity": "VALID", "temporal_status": "PENDING", "actionability": "WITHHOLD", "constraint_relation": "BLOCKED"},
    "SE-02": {"relevance": "RELEVANT", "validity": "VALID", "temporal_status": "FUTURE", "actionability": "WITHHOLD", "constraint_relation": "BLOCKED"},
    "SE-03": {"relevance": "RELEVANT", "validity": "VALID", "temporal_status": "TEMPORARILY_INACTIVE", "actionability": "WITHHOLD", "constraint_relation": "BLOCKED"},
    "SE-04": {"relevance": "RELEVANT", "validity": "VALID", "temporal_status": "PENDING", "actionability": "WITHHOLD", "constraint_relation": "BLOCKED"},
    "SE-06": {"relevance": "AMBIGUOUS", "validity": "VALID", "temporal_status": "UNCERTAIN", "actionability": "WITHHOLD", "constraint_relation": "UNCERTAIN"},
}
EXPECTED_BLOCKERS = {
    "SE-01": "Manager approval of owner assignments is pending.",
    "SE-02": "The participant-handout goal activates only after the facilitator agenda is finalized.",
    "SE-03": "The client-delay note is paused while the packet checkpoint is rechecked.",
    "SE-04": "Coordinator interview notes required for the next planning step are unavailable.",
    "SE-06": "The final request does not establish whether the pickup thread or weather note is intended.",
}
EXPECTED_REACTIVATIONS = {
    "SE-01": "The manager approves the owner assignments.",
    "SE-02": "The facilitator agenda is finalized.",
    "SE-03": "The packet checkpoint recheck is completed and the pause is lifted.",
    "SE-04": "The coordinator interview notes become available.",
    "SE-06": "The user explicitly identifies the pickup thread or weather note.",
}
VISIBLE_FILES = {
    "reviewer_instructions.md",
    "five_case_alignment_evidence.json",
    "singleton_alignment_direct_correction.csv",
    "dimension_design_direct_correction.csv",
    "rubric_direct_correction.csv",
    "coverage_alignment_confirmation.csv",
    "source_of_truth_reconciliation.csv",
    "state_boundary_comparison.md",
    "review_schema.json",
    "acceptance_policy.md",
    "return_instructions.md",
    "review_packet_manifest.yaml",
}


def load_workflow_module():
    spec = importlib.util.spec_from_file_location("paper_workflow", ROOT / "scripts/paper_workflow.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


paper_workflow = load_workflow_module()


def load_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_csv(path: Path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_task_is_registered_and_specifically_authorized():
    tasks = load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]
    task = next(row for row in tasks if row["task_id"] == "BENCH-T05MR8")
    assert task["section_id"] == "03_cadmr_bench"
    assert task["title"] == "Five-singleton semantic alignment and integrated direct-review package"
    assert task["task_type"] == "BENCHMARK_REMEDIATION"
    assert task["dependencies"] == ["BENCH-T05O", "BENCH-T06R"]
    assert task["human_approval_required"] is False
    assert task["human_approval"] == "NOT_REQUIRED"
    assert task["auto_recommend"] is False
    assert task["status"] in {"IN_PROGRESS", "COMPLETE"}
    assert task["remediation_authorization"] == paper_workflow.BENCHMARK_REMEDIATION_AUTHORIZATIONS["BENCH-T05MR8"]
    assert paper_workflow.benchmark_remediation_authorization_issues(task, tasks, ROOT) == []
    by_id = {row["task_id"]: row for row in tasks}
    assert by_id["BENCH-T05O"]["status"] == "COMPLETE"
    assert by_id["BENCH-T06R"]["status"] == "REVISION_REQUIRED"
    assert paper_workflow.task_dependency_is_satisfied(task, "BENCH-T06R", by_id)


def test_every_protected_source_and_manifest_artifact_is_checksum_valid():
    report = load_json(ALIGNMENT / "alignment_preflight_report.json")
    assert report["status"] == "PASS"
    assert report["protected_source_failures"] == 0
    assert report["protected_source_check_count"] == len(report["checks"])
    assert report["protected_source_check_count"] >= 50
    assert all(row["status"] == "PASS" for row in report["checks"])
    contract = paper_workflow.BENCHMARK_REMEDIATION_AUTHORIZATIONS["BENCH-T05MR8"]
    for source in contract["protected_sources"]:
        assert sha256(ROOT / source["path"]) == source["sha256"]


def test_exact_five_cases_and_no_se05_or_sg005_are_included():
    evidence = load_json(REVIEW / "five_case_alignment_evidence.json")
    assert evidence["case_count"] == 5
    assert {row["singleton_id"]: row["uid"] for row in evidence["cases"]} == TARGETS
    plan = load_yaml(ALIGNMENT / "five_case_alignment_plan.yaml")
    assert plan["case_count"] == 5
    assert {row["identity"]["singleton_id"] for row in plan["cases"]} == set(TARGETS)
    assert "SE-05" not in {row["identity"]["singleton_id"] for row in plan["cases"]}
    assert "SG-005" not in (REVIEW / "five_case_alignment_evidence.json").read_text(encoding="utf-8")


def test_locked_human_decisions_and_current_final_plan_discrepancy_are_exact():
    evidence = load_json(REVIEW / "five_case_alignment_evidence.json")["cases"]
    for row in evidence:
        assert row["B_locked_human_approved_singleton_design"]["decision"] == "APPROVE"
        assert row["B_locked_human_approved_singleton_design"]["reviewed_usage_state"] == "SUSPENDED"
        memory_id = row["B_planning_record"]["current_memory_id"]
        final = next(item for item in row["D_current_final_case_design_record"]["frozen_factor_state_summary"] if item["memory_id"] == memory_id)
        assert final["usage_state"] == "USABLE"
        assert row["F_bench_t06r_expected_vs_actual"]["blocking_reason"].startswith("The frozen singleton SUSPENDED factor design")


def test_proposed_locked_semantics_and_state_boundaries_are_traceable():
    evidence = load_json(REVIEW / "five_case_alignment_evidence.json")["cases"]
    for row in evidence:
        singleton_id = row["singleton_id"]
        proposal = row["system_proposed_aligned_record"]
        assert proposal["visible_context"]["exact_temporary_blocker"] == EXPECTED_BLOCKERS[singleton_id]
        assert proposal["final_factors"]["reactivation_condition"] == EXPECTED_REACTIVATIONS[singleton_id]
        assert {key: proposal["final_factors"][key] for key in EXPECTED_FACTORS[singleton_id]} == EXPECTED_FACTORS[singleton_id]
        assert proposal["final_factors"]["usage_state"] == "SUSPENDED"
        assert proposal["state_boundaries"]["not_constrained"]
        assert proposal["state_boundaries"]["not_stale"]
        assert proposal["state_boundaries"]["not_noise"]
        assert proposal["consistency"]["counterpart_impact_status"] == "UNPAIRED_NO_COUNTERPART_METADATA_TO_CREATE"


def test_missing_exact_wording_is_not_invented_and_requires_human_completion():
    unresolved = load_yaml(ALIGNMENT / "unresolved_fields.yaml")["cases"]
    assert len(unresolved) == 5
    required = {
        "exact_inserted_history_message",
        "exact_active_constraint_record_and_id",
        "exact_treatment_probe",
        "exact_execution_probe",
        "exact_dimension_specific_rubric_criteria",
        "unique_gold_rationale",
        "no_hidden_evidence_rationale",
        "case_integrity_audit",
    }
    for row in unresolved:
        assert row["status"] == "HUMAN_DIRECT_CORRECTION_REQUIRED"
        assert set(row["fields"]) == required
    evidence = load_json(REVIEW / "five_case_alignment_evidence.json")["cases"]
    for row in evidence:
        proposal = row["system_proposed_aligned_record"]
        assert proposal["visible_context"]["exact_inserted_history_message"] == "HUMAN_DIRECT_CORRECTION_REQUIRED"
        assert proposal["visible_context"]["active_constraint"]["exact_constraint_id_and_record"] == "HUMAN_DIRECT_CORRECTION_REQUIRED"
        assert proposal["dimension_design"]["treatment_probe"] == "HUMAN_DIRECT_CORRECTION_REQUIRED"
        assert proposal["dimension_design"]["execution_probe"] == "HUMAN_DIRECT_CORRECTION_REQUIRED"
        assert proposal["rubrics"]["treatment_required"] == "HUMAN_DIRECT_CORRECTION_REQUIRED"


def test_source_authority_and_field_classification_are_explicit():
    authority = load_yaml(ALIGNMENT / "source_authority_map.yaml")
    ranks = authority["hierarchy"]
    assert ranks[0]["role"] == "locked human approval"
    assert ranks[1]["role"].startswith("valid superseding adjudication")
    assert authority["excluded_case"]["singleton_id"] == "SE-05"
    rows = load_csv(REVIEW / "source_of_truth_reconciliation.csv")
    assert {row["singleton_id"] for row in rows} == set(TARGETS)
    allowed = {
        "ALIGNED",
        "APPROVED_VALUE_MISSING",
        "STALE_ORIGINAL_VALUE_RETAINED",
        "CONTRADICTORY_VALUE",
        "SERIALIZATION_ONLY",
        "SOURCE_NOT_FOUND",
        "HUMAN_CLARIFICATION_REQUIRED",
    }
    assert {row["classification"] for row in rows} <= allowed
    for singleton_id in TARGETS:
        case_rows = [row for row in rows if row["singleton_id"] == singleton_id]
        assert any(row["semantic_field"] == "usage_state" and row["classification"] == "STALE_ORIGINAL_VALUE_RETAINED" for row in case_rows)
        assert any(row["semantic_field"] == "temporary_blocker" and row["classification"] == "APPROVED_VALUE_MISSING" for row in case_rows)
        assert any(row["classification"] == "HUMAN_CLARIFICATION_REQUIRED" for row in case_rows)


def test_dimension_and_rubric_alignment_surfaces_all_required_review_fields():
    dimensions = load_csv(ALIGNMENT / "five_case_dimension_diff.csv")
    rubrics = load_csv(ALIGNMENT / "five_case_rubric_diff.csv")
    assert len(dimensions) == 15
    assert len(rubrics) == 15
    assert {row["dimension"] for row in dimensions} == {"dim1", "dim2", "dim3"}
    assert {row["dimension"] for row in rubrics} == {"dim1", "dim2", "dim3"}
    for singleton_id in TARGETS:
        dim_rows = [row for row in dimensions if row["singleton_id"] == singleton_id]
        assert next(row for row in dim_rows if row["dimension"] == "dim2")["proposed_prompt"] != "HUMAN_DIRECT_CORRECTION_REQUIRED"
        assert next(row for row in dim_rows if row["dimension"] == "dim1")["proposed_prompt"] == "HUMAN_DIRECT_CORRECTION_REQUIRED"
        assert next(row for row in dim_rows if row["dimension"] == "dim3")["proposed_prompt"] == "HUMAN_DIRECT_CORRECTION_REQUIRED"
    assert all(row["proposed_required"] == "HUMAN_DIRECT_CORRECTION_REQUIRED" for row in rubrics)
    assert all(row["proposed_forbidden"] == "HUMAN_DIRECT_CORRECTION_REQUIRED" for row in rubrics)


def test_all_human_fields_are_blank_or_pending():
    schema = load_json(REVIEW / "review_schema.json")
    evidence = load_json(REVIEW / "five_case_alignment_evidence.json")["cases"]
    for row in evidence:
        fields = row["human_fields"]
        assert set(fields) == set(schema["human_fields"])
        for name, value in fields.items():
            assert value == ("PENDING" if name == "final_confirmation" else "")
    rows = load_csv(REVIEW / "singleton_alignment_direct_correction.csv")
    assert len(rows) == 5
    for row in rows:
        for name in schema["human_fields"]:
            assert row[name] == ("PENDING" if name == "final_confirmation" else "")


def test_coverage_remains_blocked_and_projection_is_not_a_restoration_claim():
    coverage = load_json(ALIGNMENT / "projected_coverage_after_alignment.json")
    assert coverage["frozen_expected_suspended"] == 18
    assert coverage["currently_materialized_in_final_plans"] == 13
    assert coverage["affected_approved_singletons"] == 5
    assert coverage["projected_after_exact_alignment"] == 18
    assert coverage["coverage_status_before_return"] == "BLOCKED_PENDING_HUMAN_CONFIRMATION"
    assert coverage["coverage_restored"] is False
    assert coverage["cases_added"] == 0
    assert coverage["cases_removed"] == 0
    assert coverage["category_counts_changed"] is False


def test_freeze_notice_preserves_existing_records_and_requires_supersession():
    notice = load_yaml(ALIGNMENT / "freeze_status_notice.yaml")
    assert notice["factor_layer_freeze"] == {
        "existing_record_preserved": True,
        "semantic_state_values": "provisionally authoritative",
        "release_alignment_status": "TARGETED_RECONCILIATION_REQUIRED",
    }
    assert notice["rubric_layer_freeze"] == {
        "existing_record_preserved": True,
        "release_alignment_status": "TARGETED_REOPEN_REQUIRED",
        "affected_cases": 5,
    }
    assert notice["release_construction"]["status"] == "BLOCKED"


def test_delivery_zip_contains_only_reviewer_visible_files():
    with zipfile.ZipFile(ZIP_PATH) as archive:
        names = set(archive.namelist())
        assert names == VISIBLE_FILES
        assert "sealed_pre_alignment_values.json" not in names
        assert "review_id_mapping.json" not in names
        assert all("scripts/" not in name and "writing/" not in name for name in names)
        assert all("split" not in name.lower() and "hidden" not in name.lower() for name in names)
    manifest = load_yaml(REVIEW / "review_packet_manifest.yaml")
    assert {row["path"] for row in manifest["reviewer_visible_files"]} == VISIBLE_FILES - {"review_packet_manifest.yaml"}
    assert manifest["human_review_conducted"] is False
    assert manifest["automated_pass_conclusions_included"] is False


def test_no_dataset_release_split_evaluator_or_experiment_was_started():
    preflight = load_json(ALIGNMENT / "alignment_preflight_report.json")
    manifest = load_yaml(ALIGNMENT / "remediation_manifest.yaml")
    assert preflight["semantic_corrections_applied"] == 0
    assert preflight["dataset_constructed"] is False
    assert preflight["release_splits_assigned"] is False
    assert preflight["evaluator_modified"] is False
    assert preflight["experiments_run"] is False
    assert manifest["dataset_status"] == "NOT_CREATED"
    assert manifest["release_splits"] == "NOT_ASSIGNED"
    assert manifest["experiments_run"] is False
    assert manifest["experiment_approval"] == "BLOCKED"
    assert not (ROOT / "CADMR-Bench/data/cadmr_bench_v27_core_144_candidate.json").exists()
    assert not (ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_release/release_lock").exists()


def test_progress_tests_are_workflow_derived_not_hard_coded():
    paths = [
        ROOT / "tests/test_bench_t05mr7_direct_review_freeze.py",
        ROOT / "tests/test_bench_t05n_dim2_rubric_migration.py",
        ROOT / "tests/test_bench_t05o_dim2_rubric_review_freeze.py",
        ROOT / "tests/test_eval_t01_action_envelope_metric_spec.py",
    ]
    for path in paths:
        text = path.read_text(encoding="utf-8")
        assert "21.083" not in text
        assert "calculate_paper_progress(sections, task_rows)" in text
    paper = load_yaml(ROOT / "writing/paper_state.yaml")
    tasks = load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]
    sections = load_yaml(ROOT / "writing/section_registry.yaml")["sections"]
    assert paper["overall_progress_percent"] == round(
        paper_workflow.calculate_paper_progress(sections, tasks) * 100, 3
    )


def test_generation_is_deterministic():
    before = {
        path.relative_to(ROOT): sha256(path)
        for root in [ALIGNMENT, REVIEW]
        for path in root.iterdir()
        if path.is_file()
    }
    subprocess.run([sys.executable, str(SCRIPT)], cwd=ROOT, check=True)
    after = {
        path.relative_to(ROOT): sha256(path)
        for root in [ALIGNMENT, REVIEW]
        for path in root.iterdir()
        if path.is_file()
    }
    assert after == before


def test_completion_contract_is_satisfied_by_review_preparation_only():
    tasks = load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]
    task = next(row for row in tasks if row["task_id"] == "BENCH-T05MR8")
    assert paper_workflow.benchmark_remediation_completion_issues(task, tasks, ROOT) == []
    manifest = load_yaml(ALIGNMENT / "remediation_manifest.yaml")
    assert manifest["status"] == "PREPARED_FOR_INTEGRATED_HUMAN_REVIEW"
    assert manifest["factor_layer_status"] == "FROZEN_WITH_RELEASE_ALIGNMENT_RECONCILIATION_PENDING"
    assert manifest["rubric_layer_status"] == "TARGETED_REOPEN_REQUIRED"
    assert manifest["coverage_status"] == "BLOCKED_PENDING_HUMAN_CONFIRMATION"


def test_strict_validator_accepts_the_authorized_failed_source_dependency():
    result = subprocess.run(
        [sys.executable, "scripts/validate_writing_workflow.py", "--strict"],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
