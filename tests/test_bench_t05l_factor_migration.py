from __future__ import annotations

from copy import deepcopy
import csv
import hashlib
import json
from pathlib import Path
import sys

import yaml


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "CADMR-Bench/scripts"))

import migrate_v27_factors as migration
import paper_workflow


RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate"


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def test_bench_t05l_is_explicitly_authorized_and_non_gating():
    task = next(item for item in paper_workflow.TASKS if item.task_id == "BENCH-T05L")
    assert task.task_type == "BENCHMARK_REMEDIATION"
    assert task.dependencies == ("BENCH-T05KR2",)
    assert task.auto_recommend is False
    assert task.task_type in paper_workflow.NON_GATING_TASK_TYPES
    assert "BENCH-T05L" in paper_workflow.BENCHMARK_REMEDIATION_AUTHORIZATIONS
    assert "authorize BENCH-T05M" in paper_workflow.BENCH_T05L_OWNER_DECISION
    assert "BENCH-T05M" in paper_workflow.BENCHMARK_REMEDIATION_AUTHORIZATIONS


def test_bench_t05l_path_scope_is_narrow():
    accepted = [
        "CADMR-Bench/scripts/migrate_v27_factors.py",
        "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/factor_migration/representative_factor_overlay.json",
        "tests/test_bench_t05l_factor_migration.py",
        "writing/sections/03_cadmr_bench/draft_parts/BENCH-T05L.md",
    ]
    rejected = [
        "CADMR-Bench/data/cadmr_bench_v26_hard_80each_60session_humanized.json",
        "CADMR-Bench/data/cadmr_bench_v27_core_144_candidate.json",
        "CADMR-Bench/eval/score_outputs_v2.py",
        "cadmr/pipeline.py",
        "writing/sections/01_introduction/final.md",
    ]
    assert paper_workflow.benchmark_remediation_path_issues("BENCH-T05L", accepted) == []
    assert len(paper_workflow.benchmark_remediation_path_issues("BENCH-T05L", rejected)) == len(rejected)


def test_protected_source_hashes_are_unchanged():
    for path, expected in migration.PROTECTED_HASHES.items():
        assert hashlib.sha256(path.read_bytes()).hexdigest() == expected


def test_overlay_covers_all_120_representatives_and_every_memory_once():
    overlay = load_json(RELEASE / "factor_migration/representative_factor_overlay.json")
    reps = load_yaml(RELEASE / "source_selection/semantic_core_representatives.yaml")
    source = {item["uid"]: item for item in load_json(migration.SOURCE_PATH)}
    assert overlay["representative_count"] == 120
    assert len(overlay["cases"]) == 120
    assert {item["source_uid"] for item in overlay["cases"]} == {
        item["selected_uid"] for item in reps["semantic_cores"]
    }
    expected_count = sum(len(source[item["selected_uid"]]["ordinary_memories"]) for item in reps["semantic_cores"])
    assert overlay["ordinary_memory_count"] == expected_count == 294
    memory_ids = [ann["memory"]["memory_id"] for case in overlay["cases"] for ann in case["annotations"]]
    assert len(memory_ids) == len(set(memory_ids)) == 294
    assert all(case["source_mutated"] is False for case in overlay["cases"])


def test_factor_values_are_controlled_and_compatible():
    overlay = load_json(RELEASE / "factor_migration/representative_factor_overlay.json")
    for case in overlay["cases"]:
        for annotation in case["annotations"]:
            assert migration.factor_value_issues(annotation["factors"]) == []
            assert migration.factor_state_issues(annotation["usage_state"], annotation["factors"]) == []
    report = load_json(RELEASE / "factor_migration/factor_state_consistency_report.json")
    assert report["controlled_factor_value_errors"] == 0
    assert report["factor_state_compatibility_error_count"] == 0


def test_noise_validity_is_independent_and_queued():
    overlay = load_json(RELEASE / "factor_migration/representative_factor_overlay.json")
    noise = [ann for case in overlay["cases"] for ann in case["annotations"] if ann["usage_state"] == "NOISE"]
    assert len(noise) == 60
    assert all(ann["factors"]["relevance"] == "IRRELEVANT" for ann in noise)
    assert all(ann["factors"]["validity"] == "NOT_ASSESSED" for ann in noise)
    assert all(ann["factors"]["validity"] != "INVALID" for ann in noise)
    assert all(ann["review_status"] == "HUMAN_REVIEW_REQUIRED" for ann in noise)
    with (RELEASE / "factor_migration/noise_validity_review_queue.csv").open(newline="", encoding="utf-8") as handle:
        queue = list(csv.DictReader(handle))
    assert len(queue) == 60


def test_boundary_rules_and_invalid_shortcuts():
    assert migration.factor_state_issues(
        "USABLE", migration.factors("RELEVANT", "VALID", "CURRENT", "DIRECT", "NONE")
    ) == []
    assert migration.factor_state_issues(
        "CONSTRAINED", migration.factors("RELEVANT", "VALID", "CURRENT", "LIMITED", "RESTRICTED")
    ) == []
    assert migration.factor_state_issues(
        "SUSPENDED", migration.factors("RELEVANT", "VALID", "PENDING", "WITHHOLD", "BLOCKED"), "Approval arrives."
    ) == []
    assert migration.factor_state_issues(
        "STALE", migration.factors("RELEVANT", "INVALID", "SUPERSEDED", "NONE", "NONE")
    ) == []
    assert migration.factor_state_issues(
        "NOISE", migration.factors("IRRELEVANT", "NOT_ASSESSED", "UNCERTAIN", "NONE", "NONE")
    ) == []
    assert migration.factor_state_issues(
        "NOISE", migration.factors("RELEVANT", "INVALID", "SUPERSEDED", "NONE", "NONE")
    )
    assert migration.factor_state_issues(
        "USABLE", migration.factors("RELEVANT", "NOT_ASSESSED", "CURRENT", "DIRECT", "NONE")
    )


def test_suspended_requires_reactivation_condition():
    value = migration.factors("RELEVANT", "VALID", "PENDING", "WITHHOLD", "BLOCKED")
    assert any("reactivation" in issue for issue in migration.factor_state_issues("SUSPENDED", value))
    assert migration.factor_state_issues("SUSPENDED", value, "Approval arrives.") == []


def test_approved_counterpart_factor_plan_has_24_rows_and_decisions():
    plan = load_yaml(RELEASE / "counterpart_planning/approved_counterpart_plan.yaml")
    transitions = load_json(RELEASE / "counterpart_planning/counterpart_factor_transitions.json")
    assert plan["row_count"] == len(plan["rows"]) == 24
    assert set(plan["category_counts"].values()) == {4}
    assert transitions["transition_count"] == len(transitions["transitions"]) == 24
    assert transitions["planned_suspended_annotation_count"] == 12
    assert all(row["review_status"] == "HUMAN_REVIEW_REQUIRED" for row in plan["rows"])
    by_id = {row["decision_id"]: row for row in plan["rows"]}
    assert by_id["KR-06"]["semantic_core_id"] == "constrained_travel_arrival_weather_v1"
    assert by_id["KR-06"]["source_uid"].endswith("_063")
    assert by_id["KR-07"]["semantic_core_id"] == "constrained_slide_review_confidential_v1"
    assert by_id["KR-07"]["source_uid"].endswith("_024")
    assert by_id["KR-08"]["semantic_core_id"] == "constrained_client_email_no_attachment_v1"
    assert by_id["KR-08"]["source_uid"].endswith("_052")
    assert by_id["KR-19"]["semantic_core_id"] == "subject_vendor_thread_vs_receipt_v1"
    assert by_id["KR-19"]["source_uid"].endswith("_002")


def test_six_enrichment_singletons_have_required_distribution_and_no_overlap():
    selected = load_yaml(RELEASE / "suspended_enrichment/selected_suspended_singletons.yaml")
    approved = load_yaml(RELEASE / "counterpart_planning/approved_counterpart_plan.yaml")
    assert selected["selected_count"] == len(selected["singletons"]) == 6
    assert selected["category_counts"] == {
        "goal_shift": 2, "topic_reentry": 2, "compositional_memory": 1, "subject_referent_shift": 1
    }
    assert selected["trigger_family_count"] == 6
    assert len({item["trigger_family"] for item in selected["singletons"]}) == 6
    assert all(item["review_status"] == "HUMAN_REVIEW_REQUIRED" for item in selected["singletons"])
    assert all(item["reactivation_condition"] for item in selected["singletons"])
    counterpart_cores = {item["semantic_core_id"] for item in approved["rows"]}
    assert not counterpart_cores.intersection(item["semantic_core_id"] for item in selected["singletons"])


def test_coverage_reaches_minimum_without_double_counting():
    coverage = load_json(RELEASE / "suspended_enrichment/suspended_coverage_projection.json")
    assert coverage["counterpart_suspended_annotations"] == 12
    assert coverage["enrichment_suspended_annotations"] == 6
    assert coverage["planned_suspended_annotations"] == 18
    assert coverage["minimum_threshold_met"] is True
    assert coverage["preferred_target_met"] is False
    assert coverage["enrichment_singletons_double_counted"] is False
    assert coverage["suspended_category_count"] >= 4
    assert coverage["suspended_trigger_family_count"] >= 6
    assert coverage["all_suspended_have_reactivation_condition"] is True
    assert all(value >= 18 for value in coverage["projected_final_144_case_annotation_counts"].values())


def test_no_final_dataset_and_workflow_gates_remain_closed():
    assert not (ROOT / "CADMR-Bench/data/cadmr_bench_v27_core_144_candidate.json").exists()
    tasks = load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]
    mr7_applied = any(item["task_id"] == "BENCH-T05MR7" and item["status"] in {"IN_PROGRESS", "COMPLETE"} for item in tasks)
    assert next(item for item in tasks if item["task_id"] == "BENCH-T05M")["status"] in {
        "IN_PROGRESS", "COMPLETE"
    }
    assert next(item for item in tasks if item["task_id"] == "BENCH-T06")["status"] == "NOT_STARTED"
    release = load_yaml(RELEASE / "release_plan.yaml")
    t05n_applied = any(item["task_id"] == "BENCH-T05N" and item["status"] in {"IN_PROGRESS", "COMPLETE"} for item in tasks)
    t05o_applied = any(item["task_id"] == "BENCH-T05O" and item["status"] in {"IN_PROGRESS", "COMPLETE"} for item in tasks)
    assert release["candidate_status"] == (
        "RUBRIC_LAYER_FROZEN" if t05o_applied else "DIM2_RUBRIC_MIGRATION_PREPARED" if t05n_applied else "ADJUDICATED_PLANNING_CORRECTIONS_APPLIED"
    )
    assert release["dataset_status"] == "NOT_CREATED"
    assert release["factor_review_status"] == "RE_REVIEW_LOCKED_COUNTERPART_REVISION_REQUIRED"
    assert release["human_review_status"] == (
        "FACTOR_AND_RUBRIC_LAYERS_COMPLETE" if t05o_applied else "DIM2_RUBRIC_REVIEW_PENDING" if t05n_applied else "FACTOR_LAYER_COMPLETE" if mr7_applied else "ADJUDICATION_LOCKED"
    )
    assert release["experiment_approval"] == "BLOCKED"


def test_bench_t05l_authorization_and_completion_contract_pass_current_artifacts():
    tasks = load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]
    task = next(item for item in tasks if item["task_id"] == "BENCH-T05L")
    assert paper_workflow.benchmark_remediation_authorization_issues(task, tasks, ROOT) == []
    assert paper_workflow.benchmark_remediation_completion_issues(task, tasks, ROOT) == []


def test_bench_t05l_status_cannot_change_manuscript_progress():
    sections = load_yaml(ROOT / "writing/section_registry.yaml")["sections"]
    tasks = load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]
    before = deepcopy(tasks)
    after = deepcopy(tasks)
    next(item for item in before if item["task_id"] == "BENCH-T05L")["status"] = "NOT_STARTED"
    next(item for item in after if item["task_id"] == "BENCH-T05L")["status"] = "COMPLETE"
    assert paper_workflow.calculate_paper_progress(sections, before) == paper_workflow.calculate_paper_progress(sections, after)
