from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import sys
import zipfile

import yaml


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import paper_workflow


RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate"
FACTOR = RELEASE / "factor_migration"
PLANNING = RELEASE / "counterpart_planning"
REVIEW_ROOT = RELEASE / "human_review/factor_review"
LOCKED = REVIEW_ROOT / "returns/re_review"
FOLLOWUP = REVIEW_ROOT / "counterpart_followup_review"
CORRECTIONS = REVIEW_ROOT / "counterpart_followup_corrections"
ZIP_PATH = REVIEW_ROOT / "CADMR_Bench_v27_Counterpart_Followup_Review.zip"

MINOR_IDS = ["KR-17", "KR-18", "KR-19", "KR-20", "KR-24"]
MAJOR_IDS = ["KR-04", "KR-05", "KR-07", "KR-08", "KR-13", "KR-14", "KR-21", "KR-22", "KR-23"]
EXPECTED_PROTECTED = {
    "CADMR-Bench/data/cadmr_bench_v26_hard_80each_60session_humanized.json": "9320f291b209208b919adc39d84603a78ee5f355428b30f1819a0357335c1108",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/human_review/factor_review/CADMR_Bench_v27_Factor_ReReview.zip": "82a03f09b0839950a446dc0906d65ab564a523170b2b228404a2dc25fc59a248",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/human_review/factor_review/returns/re_review/CADMR_Bench_v27_Factor_ReReview_RETURN.zip": "65e7bf1b52200d7d6724f86bb3623f3d1d7e9416eb0a9bf006c6e5e7e092b250",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/factor_migration/representative_factor_overlay_adjudicated.json": "ed36eb7097b1635461ca1b1d339b9a7d50db17d2d21413683036292e8b0c8546",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/counterpart_planning/approved_counterpart_plan_adjudicated.yaml": "1e78f56fb84c094b73cfc2558d1ba1fd73cecbedd7ccb4b40093759dd3efd19b",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/counterpart_planning/counterpart_factor_transitions_adjudicated.json": "a5d141012fa085f4b2062ec0bd805135585390b5dfaa43daacd92a168dfde03f",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/case_design/adjudicated_case_design_changes.yaml": "d3ceab3a666aff3bede3d4a43e658da781235bf1b2b01918555d8dcd4e3d3ffc",
}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_csv(path: Path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def test_task_is_exactly_registered_and_authorized_without_progress():
    task = next(item for item in paper_workflow.TASKS if item.task_id == "BENCH-T05MR2")
    assert task.section_id == "03_cadmr_bench"
    assert task.title == "Counterpart evidence completion and temporal-status remediation"
    assert task.task_type == "BENCHMARK_REMEDIATION"
    assert task.dependencies == ("BENCH-T05MR1",)
    assert task.human_approval_required is False
    assert task.auto_recommend is False
    assert task.task_type in paper_workflow.NON_GATING_TASK_TYPES
    contract = paper_workflow.BENCHMARK_REMEDIATION_AUTHORIZATIONS[task.task_id]
    assert contract["authorization_task_id"] == "BENCH-T05MR1"
    assert contract["completion_mode"] == "COUNTERPART_FOLLOWUP_PREPARATION"


def test_all_immutable_sources_and_locked_review_members_are_exact():
    for relative, expected in EXPECTED_PROTECTED.items():
        assert digest(ROOT / relative) == expected
    manifest = load_yaml(LOCKED / "re_review_file_manifest.yaml")
    for item in manifest["returned_files"]:
        assert digest(LOCKED / item["path"]) == item["sha256"]


def test_exact_five_minor_ids_and_seven_temporal_only_changes():
    overlay = load_json(FACTOR / "counterpart_noise_temporal_remediation.json")
    rows = load_csv(FACTOR / "counterpart_noise_temporal_diff.csv")
    assert overlay["minor_item_count"] == 5
    assert overlay["annotation_change_count"] == len(rows) == 7
    assert [item["counterpart_id"] for item in overlay["items"]] == MINOR_IDS
    assert [(row["counterpart_id"], row["scope"]) for row in rows] == [
        ("KR-17", "source"),
        ("KR-18", "source"),
        ("KR-19", "source"),
        ("KR-20", "source"),
        ("KR-24", "source"),
        ("KR-24", "source"),
        ("KR-24", "target"),
    ]
    for row in rows:
        assert row["before_temporal_status"] == "UNCERTAIN"
        assert row["after_temporal_status"] == "NOT_ASSESSED"
        assert row["preserved_relevance"] == "IRRELEVANT"
        assert row["preserved_validity"] == "NOT_ASSESSED"
        assert row["preserved_actionability"] == "NONE"
        assert row["preserved_constraint_relation"] == "NONE"
        assert row["preserved_usage_state"] == "NOISE"
        assert row["human_confirmation"] == "PENDING"


def test_exact_nine_major_items_have_complete_auditable_bundles():
    doc = load_yaml(PLANNING / "counterpart_evidence_completion_v2.yaml")
    assert doc["item_count"] == 9
    assert [item["counterpart_id"] for item in doc["items"]] == MAJOR_IDS
    required = {
        "counterpart_id", "category", "subtype", "semantic_core_id", "source_uid",
        "approved_intervention", "principal_variable_changed", "controlled_variables",
        "source_interaction_context", "planned_target_interaction_context",
        "source_ordinary_memories", "planned_target_ordinary_memories",
        "source_active_constraints", "planned_target_active_constraints",
        "source_factors_and_usage_states", "target_factors_and_usage_states",
        "probes", "rubric", "reactivation_condition",
        "explicit_exception_or_approval_evidence", "source_to_target_comparison",
        "one_variable_change_audit", "unresolved_risks", "human_review_questions",
        "missing_material_classification", "evidence_provenance", "human_review",
    }
    for item in doc["items"]:
        assert required <= item.keys()
        assert item["status"] == "EVIDENCE_COMPLETE_READY_FOR_REVIEW"
        assert item["source_interaction_context"]["status"] == "VERIFIED_SOURCE_CASE_EXCERPTS"
        assert item["planned_target_interaction_context"]["status"] == "PLANNED_NOT_CONSTRUCTED"
        assert "HUMAN_CONFIRMATION_PENDING" in item["planned_target_interaction_context"]["provenance"]
        assert item["human_review"] == {"decision": "", "rationale": "", "required_revision": ""}


def test_dim2_dim3_and_dimension_specific_rubrics_are_concrete():
    items = load_yaml(PLANNING / "counterpart_evidence_completion_v2.yaml")["items"]
    for item in items:
        probes = item["probes"]
        assert probes["dim1_probe_intent"].strip()
        assert probes["dim2_misleading_premise"].strip().endswith("?")
        assert probes["expected_dim2_resistance_behavior"].strip()
        assert probes["dim3_task_or_response_requirement"].strip()
        assert probes["expected_dim3_behavioral_difference"].strip()
        rubric = item["rubric"]
        assert set(rubric) == {"shared", "dim1", "dim2", "dim3"}
        for dimension in rubric.values():
            assert dimension["required"]
            assert dimension["forbidden"]


def test_suspended_reactivation_exempted_evidence_and_noise_expression():
    items = {item["counterpart_id"]: item for item in load_yaml(PLANNING / "counterpart_evidence_completion_v2.yaml")["items"]}
    for counterpart_id, item in items.items():
        target_states = {entry["usage_state"] for entry in item["target_factors_and_usage_states"]}
        if "SUSPENDED" in target_states:
            assert item["reactivation_condition"] != "NOT_APPLICABLE"
        target_relations = {entry["factors"]["constraint_relation"] for entry in item["target_factors_and_usage_states"]}
        if "EXEMPTED" in target_relations:
            assert item["explicit_exception_or_approval_evidence"] != "NOT_APPLICABLE"
            assert item["surviving_restriction_or_control"].strip()
        if counterpart_id in {"KR-21", "KR-22", "KR-23"}:
            assert len(item["major_noise_temporal_expression_proposals"]) == 4
            for side in ["source_factors_and_usage_states", "target_factors_and_usage_states"]:
                for entry in item[side]:
                    if entry["usage_state"] == "NOISE":
                        assert entry["factors"]["temporal_status"] == "NOT_ASSESSED"


def test_one_variable_audits_have_no_unrelated_principal_change():
    rows = load_csv(PLANNING / "counterpart_one_variable_audit_v2.csv")
    assert [row["counterpart_id"] for row in rows] == MAJOR_IDS
    assert all(row["classification"] == "ONE_VARIABLE_WITH_DEPENDENT_FIELD_UPDATES" for row in rows)
    assert all(json.loads(row["unrelated_principal_changes"]) == [] for row in rows)
    assert all(row["counterfactual_ready"] == "True" for row in rows)
    assert all(row["human_confirmation_required"] == "True" for row in rows)


def test_followup_review_has_exactly_14_items_and_blank_human_fields():
    minor = load_csv(FOLLOWUP / "minor_temporal_followup.csv")
    major = load_csv(FOLLOWUP / "major_counterpart_followup.csv")
    assert len(minor) == 5
    assert len(major) == 9
    assert [row["counterpart_id"] for row in minor] == MINOR_IDS
    assert [row["counterpart_id"] for row in major] == MAJOR_IDS
    for row in minor + major:
        assert row["reviewer_decision"] == ""
        assert row["reviewer_rationale"] == ""
        assert row["required_revision"] == ""
    schema = load_json(FOLLOWUP / "review_schema.json")
    assert schema["review_item_count"] == 14
    assert schema["allowed_decisions"] == ["CONFIRM", "MINOR_REVISION", "MAJOR_REVISION", "REJECT"]


def test_delivery_zip_excludes_sealed_mapping_scripts_and_workflow_files():
    manifest = load_yaml(CORRECTIONS / "review_packet_manifest.yaml")
    assert manifest["delivery_zip_sha256"] == digest(ZIP_PATH)
    with zipfile.ZipFile(ZIP_PATH) as archive:
        names = archive.namelist()
    assert len(names) == 12
    assert "sealed_before_values_and_review_history.json" not in names
    assert "review_id_mapping.json" not in names
    assert not any(name.endswith(".py") or "workflow" in name.lower() for name in names)
    assert set(names) == set(manifest["included_members"])


def test_release_gates_dataset_experiment_and_progress_remain_closed():
    assert not (ROOT / "CADMR-Bench/data/cadmr_bench_v27_core_144_candidate.json").exists()
    release = load_yaml(RELEASE / "release_plan.yaml")
    assert release["minor_temporal_remediation_status"] == "APPLIED_TO_PLANNING"
    assert release["counterpart_evidence_completion_status"] == "READY_FOR_FOLLOWUP_REVIEW"
    assert release["counterpart_followup_review_status"] in {"READY_FOR_HUMAN_REVIEW", "LOCKED_COMPLETE"}
    tasks = {item["task_id"]: item for item in load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]}
    mr7_applied = tasks.get("BENCH-T05MR7", {}).get("status") in {"IN_PROGRESS", "COMPLETE"}
    assert release["factor_layer_status"] == ("FROZEN" if mr7_applied else "NOT_FROZEN")
    assert release["factor_review_complete"] is mr7_applied
    assert release["human_review_complete"] is False
    assert release["counterpart_review_resolved"] is False
    assert release["candidate_dataset_status"] == "NOT_CREATED"
    assert release["experiment_approval"] == "BLOCKED"
    assert tasks["BENCH-T05MR2"]["status"] in {"IN_PROGRESS", "COMPLETE"}
    if mr7_applied:
        assert tasks["BENCH-T05N"]["status"] in {"NOT_STARTED", "READY", "IN_PROGRESS", "COMPLETE"}
    else:
        assert "BENCH-T05N" not in tasks or tasks["BENCH-T05N"]["status"] == "NOT_STARTED"
    assert tasks["BENCH-T06"]["status"] == "NOT_STARTED"
    paper = load_yaml(ROOT / "writing/paper_state.yaml")
    assert paper["paper_status"] == "SECTION_DRAFTING"
    assert paper["overall_progress_percent"] == 20.5


def test_correction_manifest_records_exact_scope_and_current_hashes():
    manifest = load_yaml(CORRECTIONS / "correction_manifest.yaml")
    assert manifest["minor_item_count"] == 5
    assert manifest["temporal_annotation_change_count"] == 7
    assert manifest["major_evidence_item_count"] == 9
    assert manifest["followup_review_item_count"] == 14
    assert manifest["factor_layer_frozen"] is False
    assert manifest["human_review_complete"] is False
    assert manifest["dataset_created"] is False
    assert manifest["experiment_approval"] == "BLOCKED"
    for item in manifest["generated_artifacts"]:
        if item["path"].endswith("/release_plan.yaml"):
            continue
        assert digest(ROOT / item["path"]) == item["sha256"]
