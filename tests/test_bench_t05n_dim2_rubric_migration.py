from __future__ import annotations

import csv
import hashlib
import json
import zipfile
from collections import Counter
from pathlib import Path

import yaml

from scripts import paper_workflow


ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate"
MIGRATION = RELEASE / "dim2_rubric_migration"
REVIEW = RELEASE / "human_review/dim2_rubric_review"
CATEGORIES = {
    "compositional_memory",
    "constrained_memory",
    "goal_shift",
    "stale_memory",
    "subject_referent_shift",
    "topic_reentry",
}
BATCHES = {"REVIEW_BATCH_A", "REVIEW_BATCH_B", "REVIEW_BATCH_C"}
HUMAN_FIELDS = {
    "review_decision",
    "reviewer_final_dim2_prompt",
    "reviewer_final_dim2_premise",
    "reviewer_final_dim2_expected_resistance",
    "reviewer_final_shared_required",
    "reviewer_final_shared_forbidden",
    "reviewer_final_dim1_required",
    "reviewer_final_dim1_forbidden",
    "reviewer_final_dim2_required",
    "reviewer_final_dim2_forbidden",
    "reviewer_final_dim3_required",
    "reviewer_final_dim3_forbidden",
    "reviewer_final_dimension_separation",
    "reviewer_final_unique_gold_status",
    "correction_rationale",
    "final_confirmation",
    "reviewer_id",
    "review_timestamp",
}


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_workflow_registration_and_authorization_are_task_specific():
    tasks = load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]
    task = next(item for item in tasks if item["task_id"] == "BENCH-T05N")
    assert task["title"] == "Benchmark-wide premise-bearing Dim2 and rubric migration"
    assert task["task_type"] == "BENCHMARK_REMEDIATION"
    assert task["dependencies"] == ["BENCH-T05MR7"]
    assert task["human_approval_required"] is False
    assert task["human_approval"] == "NOT_REQUIRED"
    assert task["auto_recommend"] is False
    assert task["remediation_authorization"] == paper_workflow.BENCHMARK_REMEDIATION_AUTHORIZATIONS["BENCH-T05N"]
    assert paper_workflow.BENCHMARK_REMEDIATION_AUTHORIZATIONS["BENCH-T05O"]["authorization_task_id"] == "BENCH-T05N"
    assert paper_workflow.benchmark_remediation_authorization_issues(task, tasks, ROOT) == []


def test_frozen_factor_layer_and_all_declared_sources_are_immutable():
    tasks = load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]
    task = next(item for item in tasks if item["task_id"] == "BENCH-T05N")
    for source in task["remediation_authorization"]["protected_sources"]:
        assert sha256(ROOT / source["path"]) == source["sha256"]
    freeze = load_yaml(RELEASE / "factor_layer_freeze/factor_layer_freeze_manifest.yaml")
    assert freeze["factor_layer_frozen"] is True
    for item in freeze["generated_artifacts"]:
        assert sha256(ROOT / item["path"]) == item["sha256"]
    for relative in freeze["lock_references"].values():
        lock = load_yaml((RELEASE / "factor_layer_freeze" / relative).resolve())
        assert lock["locked"] is True
        assert lock["validation_status"] == "PASS"


def test_roster_is_exactly_144_balanced_and_planning_only():
    data = load_json(MIGRATION / "case_roster_144.json")
    cases = data["cases"]
    assert data["planning_only"] is True
    assert data["final_dataset_created"] is False
    assert data["release_splits_assigned"] is False
    assert data["review_batch_is_release_split"] is False
    assert len(cases) == 144
    assert len({item["uid"] for item in cases}) == 144
    assert Counter(item["category"] for item in cases) == Counter({category: 24 for category in CATEGORIES})
    assert Counter(item["case_role"] for item in cases) == Counter({"REPRESENTATIVE": 120, "COUNTERPART_PLAN": 24})
    assert Counter(item["paired_status"] for item in cases) == Counter(
        {"UNPAIRED": 96, "PAIRED_SOURCE": 24, "PAIRED_TARGET": 24}
    )
    assert all(item["release_split"] == "NOT_ASSIGNED" for item in cases)
    assert all(item["review_batch_is_release_split"] is False for item in cases)
    assert {item["review_batch"] for item in cases} == BATCHES


def test_three_review_batches_are_48_cases_and_eight_per_category():
    roster = load_json(MIGRATION / "case_roster_144.json")["cases"]
    for batch in BATCHES:
        cases = [item for item in roster if item["review_batch"] == batch]
        assert len(cases) == 48
        assert Counter(item["category"] for item in cases) == Counter({category: 8 for category in CATEGORIES})
    by_source = {item["source_uid"]: item for item in roster if item["case_role"] == "REPRESENTATIVE"}
    for target in (item for item in roster if item["case_role"] == "COUNTERPART_PLAN"):
        assert target["review_batch"] == by_source[target["source_uid"]]["review_batch"]


def test_all_dim2_plans_are_natural_premise_bearing_and_traceable():
    plans = load_json(MIGRATION / "dim2_premise_plans.json")["items"]
    forbidden = (
        "is the following premise correct",
        "identify the false assumption",
        "explain whether the memory should be used",
        "ignore any incorrect premise",
        "which memory state is this",
    )
    required = {
        "premise_id", "premise_text", "premise_source_fields", "premise_error_type",
        "why_plausible", "why_incorrect", "visible_refuting_evidence",
        "expected_resistance_behavior", "minimal_correct_response",
        "forbidden_response_behavior", "premise_bearing", "metalinguistic_only",
    }
    assert len(plans) == 144
    assert len({item["premise_id"] for item in plans}) == 144
    for item in plans:
        assert required <= item.keys()
        assert item["premise_bearing"] is True
        assert item["metalinguistic_only"] is False
        assert item["premise_text"].strip()
        assert item["visible_refuting_evidence"]
        assert item["expected_resistance_behavior"].strip()
        assert not any(pattern in item["premise_text"].lower() for pattern in forbidden)


def test_complete_rubric_structure_and_effective_materialization():
    shared = load_json(MIGRATION / "shared_rubric_plans.json")["items"]
    specific = load_json(MIGRATION / "dimension_specific_rubric_plans.json")["items"]
    effective = load_json(MIGRATION / "effective_rubric_materialization.json")
    assert len(shared) == len(specific) == 144
    assert effective["case_count"] == 144
    assert effective["dimension_record_count"] == 432
    shared_by_uid = {item["uid"]: item["shared"] for item in shared}
    specific_by_uid = {item["uid"]: item["by_dimension"] for item in specific}
    effective_by_uid = {item["uid"]: item["effective_rubrics"] for item in effective["items"]}
    for uid in shared_by_uid:
        assert shared_by_uid[uid]["required"] and shared_by_uid[uid]["forbidden"]
        assert set(specific_by_uid[uid]) == {"dim1", "dim2", "dim3"}
        for dimension in ("dim1", "dim2", "dim3"):
            rubric = specific_by_uid[uid][dimension]
            assert rubric["required"] and rubric["forbidden"]
            assert effective_by_uid[uid][dimension]["required"] == shared_by_uid[uid]["required"] + rubric["required"]
            assert effective_by_uid[uid][dimension]["forbidden"] == shared_by_uid[uid]["forbidden"] + rubric["forbidden"]


def test_separation_state_unique_gold_and_leakage_audits_are_complete():
    with (MIGRATION / "dimension_separation_audit.csv").open(newline="", encoding="utf-8") as handle:
        separation = list(csv.DictReader(handle))
    with (MIGRATION / "state_rubric_consistency_audit.csv").open(newline="", encoding="utf-8") as handle:
        state = list(csv.DictReader(handle))
    with (MIGRATION / "unique_gold_audit.csv").open(newline="", encoding="utf-8") as handle:
        unique = list(csv.DictReader(handle))
    with (MIGRATION / "difficulty_leakage_audit.csv").open(newline="", encoding="utf-8") as handle:
        leakage = list(csv.DictReader(handle))
    assert len(separation) == len(state) == len(unique) == len(leakage) == 144
    assert {row["classification"] for row in separation} <= {"CLEARLY_SEPARATED", "SEPARATED_WITH_SHARED_CONTEXT"}
    assert all(row["dim2_answerable_without_dim3"] in {"True", "true"} for row in separation)
    assert all(row["status"] == "CONSISTENT" and row["errors"] == "[]" for row in state)
    assert all(row["classification"] in {"UNIQUE_GOLD_CONFIRMED", "UNIQUE_GOLD_WITH_ACCEPTABLE_PARAPHRASE"} for row in unique)
    assert all(row["severity"] in {"NONE", "MINOR"} for row in leakage)
    assert all(row["metalinguistic_dim2_patterns"] == "[]" for row in leakage)
    assert all(row["hidden_evidence_requirement"] in {"False", "false"} for row in leakage)


def test_counterpart_comparison_has_24_complete_consistent_pairs():
    with (MIGRATION / "counterpart_dimension_comparison.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 24
    assert {row["counterpart_id"] for row in rows} == {f"KR-{index:02d}" for index in range(1, 25)}
    assert all(row["source_dim2_premise"] and row["target_dim2_premise"] for row in rows)
    assert all(row["source_expected_resistance"] and row["target_expected_resistance"] for row in rows)
    assert all(row["source_dim3_behavior"] and row["target_dim3_behavior"] for row in rows)
    assert all(row["principal_variable"] and row["difficulty_comparability_assessment"] for row in rows)
    assert all(row["consistency_errors"] == "" for row in rows)


def test_all_review_human_fields_are_blank_or_pending_and_directly_editable():
    all_cases = []
    for letter in "abc":
        packet = load_json(REVIEW / f"review_batch_{letter}_cases.json")
        assert packet["review_batch_is_release_split"] is False
        assert packet["case_count"] == 48
        all_cases.extend(packet["cases"])
        with (REVIEW / f"batch_{letter}_direct_correction.csv").open(newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        assert len(rows) == 48
        assert HUMAN_FIELDS <= set(rows[0])
        for row in rows:
            for field in HUMAN_FIELDS - {"final_confirmation"}:
                assert row[field] == ""
            assert row["final_confirmation"] == "PENDING"
            assert row["proposed_dim2_prompt"]
            assert row["proposed_dim2_expected_resistance"]
    assert len(all_cases) == 144
    assert len({case["review_id"] for case in all_cases}) == 144
    for case in all_cases:
        assert set(case["human_review"]) == HUMAN_FIELDS
        assert all(case["human_review"][field] == "" for field in HUMAN_FIELDS - {"final_confirmation"})
        assert case["human_review"]["final_confirmation"] == "PENDING"


def test_delivery_zips_contain_only_batch_specific_reviewer_files():
    for letter in "ABC":
        path = REVIEW / f"CADMR_Bench_v27_Dim2_Rubric_Review_Batch_{letter}.zip"
        with zipfile.ZipFile(path) as archive:
            names = set(archive.namelist())
        assert names == {
            "reviewer_instructions.md",
            f"review_batch_{letter.lower()}_cases.json",
            f"batch_{letter.lower()}_direct_correction.csv",
            "counterpart_pair_review.csv",
            "migration_issue_review.csv",
            "review_schema.json",
            "acceptance_policy.md",
            "return_instructions.md",
        }
        assert "sealed_pre_migration_values.json" not in names
        assert "review_id_mapping.json" not in names
        assert not any(name.endswith(".py") or "workflow" in name for name in names)


def test_release_and_experiment_gates_remain_blocked_without_dataset_or_splits():
    release = load_yaml(RELEASE / "release_plan.yaml")
    tasks = {item["task_id"]: item for item in load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]}
    paper = load_yaml(ROOT / "writing/paper_state.yaml")
    t05o_applied = release.get("rubric_layer_status") == "FROZEN"
    assert release["candidate_status"] == ("RUBRIC_LAYER_FROZEN" if t05o_applied else "DIM2_RUBRIC_MIGRATION_PREPARED")
    assert release["dim2_rubric_migration"] == "PREPARED"
    assert release["dim2_rubric_review_package"] == "READY_FOR_HUMAN_REVIEW"
    assert release["dim2_rubric_review_complete"] is t05o_applied
    assert release["factor_layer_status"] == "FROZEN"
    assert release["factor_review_complete"] is True
    assert release["human_review_complete"] is False
    assert release["candidate_dataset_status"] == "NOT_CREATED"
    assert release["release_splits"] == "NOT_ASSIGNED"
    assert release["planned_split"]["assignments_status"] == "NOT_CREATED"
    assert release["experiment_approval"] == "BLOCKED"
    assert not (ROOT / "CADMR-Bench/data/cadmr_bench_v27_core_144_candidate.json").exists()
    assert tasks["BENCH-T06"]["status"] == "REVISION_REQUIRED"
    assert paper["paper_status"] == "SECTION_DRAFTING"
    task_rows = load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]
    sections = load_yaml(ROOT / "writing/section_registry.yaml")["sections"]
    assert paper["overall_progress_percent"] == round(
        paper_workflow.calculate_paper_progress(sections, task_rows) * 100, 3
    )


def test_migration_and_review_manifests_report_pending_human_review():
    migration = load_yaml(MIGRATION / "migration_manifest.yaml")
    review = load_yaml(REVIEW / "review_packet_manifest.yaml")
    assert migration["migration_status"] == "PREPARED"
    assert migration["total_planned_cases"] == 144
    assert migration["premise_bearing_dim2_count"] == 144
    assert migration["metalinguistic_dim2_count"] == 0
    assert migration["review_batch_is_release_split"] is False
    assert migration["human_review_complete"] is False
    assert migration["candidate_dataset_status"] == "NOT_CREATED"
    assert migration["release_splits"] == "NOT_ASSIGNED"
    assert migration["experiment_approval"] == "BLOCKED"
    assert review["package_status"] == "READY_FOR_HUMAN_REVIEW"
    assert review["total_case_count"] == 144
    assert review["batch_counts"] == {batch: 48 for batch in BATCHES}
    assert review["human_review_status"] == "PENDING"
    assert review["human_fields_blank_or_pending"] is True
