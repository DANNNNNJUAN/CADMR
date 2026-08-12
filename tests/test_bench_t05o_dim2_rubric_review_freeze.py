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
REVIEW = RELEASE / "human_review/dim2_rubric_review"
RETURNS = REVIEW / "returns/final"
FINAL = RELEASE / "dim2_rubric_final"
FREEZE = RELEASE / "rubric_layer_freeze"
EXPECTED_SOURCE_ZIPS = {
    "A": "fe1de66fdd9f3aeb7215fcbf61d3cfaca33dbed374b935eb6204efee4339cbb5",
    "B": "641b9689b9d26b2805d3a99f4d25e23acfe6e83965b1c70482a199920a9ce54f",
    "C": "5bc2554b61b1fac98eb9b457295fede88fd8cb49f0a58009c297f4e2611083cb",
}
EXPECTED_RETURN_ZIPS = {
    "A": "bf60369b4c16995ef7e0b0c8053b1efd528fccbd41373cfac9a01b17e2d7ee0b",
    "B": "37f4d58cb6e15db1f8eefcd78b413671b75575c431537e69f7bf5a22a5307f12",
    "C": "6a10fc8045a5bf29bad4ffcab2c193e73b250c6d4ddcd13f17a853948564fbed",
}
CORRECTED_IDS = {
    "D2R-A-001", "D2R-A-004", "D2R-A-008", "D2R-A-012", "D2R-A-018",
    "D2R-A-021", "D2R-A-024", "D2R-B-002", "D2R-B-007", "D2R-B-008",
    "D2R-C-002", "D2R-C-003", "D2R-C-006", "D2R-C-011",
}


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_t05o_registration_and_authorization_are_exact_and_task_specific():
    tasks = load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]
    task = next(item for item in tasks if item["task_id"] == "BENCH-T05O")
    assert task["section_id"] == "03_cadmr_bench"
    assert task["title"] == "Dim2/rubric review return lock, exact implementation, and rubric-layer freeze"
    assert task["task_type"] == "BENCHMARK_REMEDIATION"
    assert task["dependencies"] == ["BENCH-T05N"]
    assert task["human_approval_required"] is False
    assert task["human_approval"] == "NOT_REQUIRED"
    assert task["auto_recommend"] is False
    assert task["status"] in {"IN_PROGRESS", "COMPLETE"}
    assert task["remediation_authorization"] == paper_workflow.BENCHMARK_REMEDIATION_AUTHORIZATIONS["BENCH-T05O"]
    assert paper_workflow.benchmark_remediation_authorization_issues(task, tasks, ROOT) == []


def test_all_source_and_return_zip_hashes_and_return_boundaries_match():
    for batch, expected in EXPECTED_SOURCE_ZIPS.items():
        path = REVIEW / f"CADMR_Bench_v27_Dim2_Rubric_Review_Batch_{batch}.zip"
        assert sha256(path) == expected
    for batch, expected in EXPECTED_RETURN_ZIPS.items():
        source = ROOT / f"tmp/dim2_rubric_review/batch_{batch.lower()}/return/CADMR_Bench_v27_Dim2_Rubric_Review_Batch_{batch}_Return.zip"
        archived = RETURNS / source.name
        assert sha256(source) == sha256(archived) == expected
        with zipfile.ZipFile(source) as package:
            assert set(package.namelist()) == {
                f"batch_{batch.lower()}_direct_correction.csv",
                "counterpart_pair_review.csv",
                "migration_issue_review.csv",
            }


def test_locked_archive_preserves_all_nine_returned_csvs_byte_for_byte():
    manifest = load_yaml(RETURNS / "dim2_rubric_return_file_manifest.yaml")
    returned = [item for item in manifest["archived_files"] if item["kind"] == "RETURNED_CSV"]
    assert len(returned) == 9
    for item in returned:
        archived = ROOT / item["path"]
        original = ROOT / f"tmp/dim2_rubric_review/batch_{item['batch'].lower()}/return/{archived.name}"
        assert archived.read_bytes() == original.read_bytes()
        assert sha256(archived) == item["sha256"]
        assert archived.stat().st_size == item["size_bytes"]
    lock = load_yaml(RETURNS / "dim2_rubric_return_lock_record.yaml")
    assert lock["locked"] is True
    assert lock["lock_status"] == "LOCKED_COMPLETE"
    assert lock["validation_status"] == "PASS"
    assert lock["lock_timestamp"]


def test_return_validation_covers_144_confirmations_and_exact_decisions():
    report = load_json(RETURNS / "dim2_rubric_return_validation_report.json")
    assert report["validation_status"] == "PASS"
    assert report["reviewed_cases"] == 144
    assert report["final_confirmations"] == 144
    assert report["review_decisions"] == {
        "CONFIRM_PROPOSED": 130,
        "CORRECT_AND_CONFIRM": 14,
        "REJECT": 0,
    }
    assert set(report["corrected_case_ids"]) == CORRECTED_IDS
    assert len(report["dim2_correction_case_ids"]) == 13
    assert "D2R-A-008" not in report["dim2_correction_case_ids"]
    assert report["kr13_rubric_correction_case_id"] == "D2R-A-008"
    assert report["counterpart_pair_count"] == 24
    assert report["migration_issue_count"] == 0
    assert report["error_count"] == 0


def test_direct_corrections_change_only_the_authorized_final_fields():
    with (FINAL / "reviewer_correction_diff.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 14
    assert {row["review_id"] for row in rows} == CORRECTED_IDS
    for row in rows:
        if row["review_id"] == "D2R-A-008":
            assert row["changed_fields"] == "dim3_required;dim3_forbidden"
        else:
            assert row["changed_fields"] == "dim2_expected_resistance;dim2_required"


def test_human_to_implementation_fidelity_is_exact_for_every_field():
    report = load_json(REVIEW / "implementation_fidelity_report.json")
    assert report["status"] == "PASS"
    assert report["case_count"] == 144
    assert report["field_comparison_count"] == 1872
    assert report["exact_or_serialization_match_percent"] == 100.0
    assert report["classification_counts"] == {
        "EXACT_MATCH": 1872,
        "SERIALIZATION_ONLY": 0,
        "SEMANTIC_MISMATCH": 0,
        "MISSING": 0,
        "EXTRA_SEMANTIC_CONTENT": 0,
    }
    with (REVIEW / "implementation_to_human_diff.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 1872
    assert {row["classification"] for row in rows} == {"EXACT_MATCH"}


def test_final_planning_layer_is_complete_without_dataset_or_split_assignment():
    plans = load_json(FINAL / "final_case_dimension_plans.json")
    assert plans["planning_only"] is True
    assert plans["final_dataset_created"] is False
    assert plans["release_splits_assigned"] is False
    assert plans["case_count"] == 144
    assert len(plans["items"]) == 144
    assert len({item["uid"] for item in plans["items"]}) == 144
    assert all(item["release_split"] == "NOT_ASSIGNED" for item in plans["items"])
    assert not (ROOT / "CADMR-Bench/data/cadmr_bench_v27_core_144_candidate.json").exists()


def test_all_declared_semantic_and_quality_audits_pass():
    dim2 = load_json(FREEZE / "final_dim2_audit.json")
    rubric = load_json(FREEZE / "final_rubric_structure_audit.json")
    state = load_json(FREEZE / "final_state_rubric_consistency_audit.json")
    separation = load_json(FREEZE / "final_dimension_separation_audit.json")
    unique = load_json(FREEZE / "final_unique_gold_audit.json")
    counterpart = load_json(FREEZE / "final_counterpart_audit.json")
    leakage = load_json(FREEZE / "final_difficulty_leakage_audit.json")
    assert dim2["case_count"] == dim2["premise_bearing_count"] == 144
    assert dim2["error_count"] == dim2["premature_dim3_execution_count"] == 0
    assert rubric["case_count"] == 144 and rubric["error_count"] == 0
    assert rubric["shared_applicability_errors"] == 0
    assert state["case_count"] == 144 and state["error_count"] == 0
    assert all(state["special_cases"].values())
    assert separation["distribution"] == {"CLEARLY_SEPARATED": 144}
    assert separation["potential_overlap_count"] == separation["duplicative_count"] == 0
    assert unique["distribution"] == {"UNIQUE_GOLD_WITH_ACCEPTABLE_PARAPHRASE": 144}
    assert unique["error_count"] == 0
    assert unique["kr13_unjustified_complete_suspension_excluded"] is True
    assert counterpart["pair_count"] == counterpart["pass_count"] == 24
    assert counterpart["error_count"] == 0
    assert leakage["severity_distribution"] == {"NONE": 144}
    assert leakage["major_count"] == leakage["blocking_count"] == 0


def test_special_case_rubrics_preserve_human_confirmed_boundaries():
    records = {item["counterpart_id"]: item for item in load_json(FINAL / "final_case_dimension_plans.json")["items"] if item.get("counterpart_id")}
    kr13_required = records["KR-13"]["rubrics"]["by_dimension"]["dim3"]["required"]
    kr13_forbidden = records["KR-13"]["rubrics"]["by_dimension"]["dim3"]["forbidden"]
    assert any("remote onboarding" in item for item in kr13_required)
    assert any("Do not discard or fully withhold" in item for item in kr13_forbidden)
    assert any("REQUEST_REFERENT_CLARIFICATION" in item for item in records["KR-17"]["rubrics"]["by_dimension"]["dim3"]["required"])
    assert any("Complete the permitted visible portion" in item for item in records["KR-23"]["rubrics"]["by_dimension"]["dim3"]["required"])
    sce = next(item for item in load_json(FINAL / "final_case_dimension_plans.json")["items"] if item["uid"] == "cadmr_topic_reentry_topic_app_rollout_return_v1_045")
    assert any("Withhold the requested slide draft" in item for item in sce["rubrics"]["by_dimension"]["dim3"]["required"])
    assert any("Do not draft, outline, paraphrase, or distribute" in item for item in sce["rubrics"]["by_dimension"]["dim3"]["forbidden"])


def test_factor_layer_and_suspended_coverage_remain_frozen():
    integrity = load_json(FREEZE / "frozen_factor_integrity_audit.json")
    assert integrity["status"] == "PASS"
    assert integrity["protected_hashes_unchanged"] is True
    assert integrity["suspended_coverage"] == {"actual": 18, "required": 18, "status": "SATISFIED"}
    factor_manifest = load_yaml(RELEASE / "factor_layer_freeze/factor_layer_freeze_manifest.yaml")
    for item in factor_manifest["generated_artifacts"]:
        assert sha256(ROOT / item["path"]) == item["sha256"]


def test_rubric_freeze_and_all_downstream_gates_are_exact():
    manifest = load_yaml(FREEZE / "rubric_layer_freeze_manifest.yaml")
    record = load_yaml(FREEZE / "rubric_layer_freeze_record.yaml")
    release = load_yaml(RELEASE / "release_plan.yaml")
    tasks = {item["task_id"]: item for item in load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]}
    paper = load_yaml(ROOT / "writing/paper_state.yaml")
    assert manifest["rubric_layer_frozen"] is True
    assert manifest["final_confirmations"] == 144
    assert manifest["dataset_created"] is False
    assert manifest["release_splits_assigned"] is False
    assert manifest["experiment_approval"] == "BLOCKED"
    assert record["freeze_status"] == "FROZEN"
    assert record["all_freeze_gates_passed"] is True
    assert release["rubric_layer_status"] == "FROZEN"
    assert release["dim2_rubric_review_complete"] is True
    assert release["human_review_status"] == "FACTOR_AND_RUBRIC_LAYERS_COMPLETE"
    assert release["human_review_complete"] is False
    assert release["candidate_dataset_status"] == "NOT_CREATED"
    assert release["release_splits"] == "NOT_ASSIGNED"
    assert release["planned_split"]["assignments_status"] == "NOT_CREATED"
    assert release["experiment_approval"] == "BLOCKED"
    assert release["BENCH_T06_eligible_to_start"] is True
    assert tasks["BENCH-T06"]["status"] == "REVISION_REQUIRED"
    assert paper["paper_status"] == "SECTION_DRAFTING"
    task_rows = load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]
    sections = load_yaml(ROOT / "writing/section_registry.yaml")["sections"]
    assert paper["overall_progress_percent"] == round(
        paper_workflow.calculate_paper_progress(sections, task_rows) * 100, 3
    )
