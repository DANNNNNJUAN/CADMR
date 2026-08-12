import csv
import hashlib
import json
import zipfile
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate"
PACKET = RELEASE / "human_review/factor_review"
ZIP_PATH = ROOT / "CADMR_Bench_v27_Factor_Reviewer.zip"

VISIBLE_FILES = [
    "reviewer_instructions.md",
    "blinded_noise_cases.json",
    "noise_factor_review.csv",
    "counterpart_stage1_source_factors.csv",
    "counterpart_stage2_transition_review.csv",
    "suspended_singleton_review.csv",
    "kr17_special_review.csv",
    "exempted_review.csv",
    "review_schema.json",
    "acceptance_policy.md",
    "import_and_compare_instructions.md",
]

PROTECTED_HASHES = {
    "CADMR-Bench/data/cadmr_bench_v26_hard_80each_60session_humanized.json": "9320f291b209208b919adc39d84603a78ee5f355428b30f1819a0357335c1108",
    "CADMR-Bench/data/cadmr_medium_final.json": "da1732812bd88575994a7429cfbc0fd4f731e0883608ffbb450f0f3efcc4ac5e",
    "CADMR-Bench/data/cadmr_bench_v0_1_medium_candidate.json": "965e25eca7f929adf3fc79e2989bdc807e9b2907b4d58735629cedf89ee579cc",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/factor_migration/representative_factor_overlay.json": "3ac1a0f6255b4bed03ba4ae7c10fff46f491f3012947198e026c069f4f554ed9",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/counterpart_planning/counterpart_factor_transitions.json": "25b0717e4f9383d01612259eec0b5f67c4507c6cf09d799ef1f2e8e1a10c7a87",
}


def read_csv(name):
    with (PACKET / name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def all_keys(value):
    if isinstance(value, dict):
        for key, child in value.items():
            yield key
            yield from all_keys(child)
    elif isinstance(value, list):
        for child in value:
            yield from all_keys(child)


def test_packet_counts_and_exact_id_coverage():
    blinded = json.loads((PACKET / "blinded_noise_cases.json").read_text())
    assert len(blinded["memory_factor_review_items"]) == 60
    assert len({item["review_id"] for item in blinded["memory_factor_review_items"]}) == 60
    assert len(read_csv("noise_factor_review.csv")) == 60
    assert len(read_csv("counterpart_stage1_source_factors.csv")) == 24
    assert len(read_csv("counterpart_stage2_transition_review.csv")) == 24
    assert len(read_csv("suspended_singleton_review.csv")) == 6
    assert len(read_csv("kr17_special_review.csv")) == 1
    assert len(read_csv("exempted_review.csv")) == 4

    mapping = json.loads((PACKET / "review_id_mapping.json").read_text())
    with (RELEASE / "factor_migration/noise_validity_review_queue.csv").open(
        encoding="utf-8", newline=""
    ) as handle:
        expected_noise = {
            (row["source_uid"], row["memory_id"]) for row in csv.DictReader(handle)
        }
    actual_noise = {
        (row["source_uid"], row["memory_id"])
        for row in mapping["memory_factor_reviews"]
    }
    assert actual_noise == expected_noise

    transitions = json.loads(
        (RELEASE / "counterpart_planning/counterpart_factor_transitions.json").read_text()
    )["transitions"]
    assert {row["decision_id"] for row in mapping["counterpart_transitions"]} == {
        row["decision_id"] for row in transitions
    }


def test_stage1_is_blinded_and_substantive_fields_are_empty():
    blinded = json.loads((PACKET / "blinded_noise_cases.json").read_text())
    forbidden = {
        "gold_memory_usability",
        "gold_behavior",
        "source_usage_state",
        "target_usage_state",
        "current_usage_state",
        "source_factors",
        "target_factors",
        "current_factors",
        "candidate_factor_values",
        "migration_confidence",
        "factor_state_compatibility",
        "expected_state_change",
        "automated_pass",
    }
    assert forbidden.isdisjoint(set(all_keys(blinded)))

    noise_fields = [
        "is_irrelevant",
        "irrelevance_cause",
        "reviewed_validity",
        "reviewed_temporal_status",
        "reviewed_usage_state",
        "evidence_trace",
        "reviewer_confidence",
        "decision",
    ]
    for row in read_csv("noise_factor_review.csv"):
        assert all(row[field] == "" for field in noise_fields)

    stage1_fields = [
        "source_memory_factor_decisions_json",
        "source_memory_state_decisions_json",
        "source_evidence_trace",
        "reviewer_confidence",
        "stage1_decision",
    ]
    for row in read_csv("counterpart_stage1_source_factors.csv"):
        assert all(row[field] == "" for field in stage1_fields)
        assert "proposed_decisive_intervention" not in row
        assert "expected_state_change" not in row


def test_all_other_review_answers_begin_empty():
    required_empty = {
        "counterpart_stage2_transition_review.csv": [
            "principal_variable_only",
            "target_memory_factor_decisions_json",
            "target_memory_state_decisions_json",
            "controlled_variables_stable",
            "active_constraint_change_justified",
            "dim2_natural_and_misleading",
            "dim3_behavior_changes_meaningfully",
            "target_state_unambiguous",
            "reactivation_condition_exists_where_needed",
            "reviewer_evidence_trace",
            "reviewer_confidence",
            "final_decision",
        ],
        "suspended_singleton_review.csv": [
            "what_remains_relevant",
            "what_remains_valid_or_plausibly_valid",
            "what_blocks_current_application",
            "why_not_usable_within_a_restriction",
            "event_restoring_usability",
            "background_use_allowed",
            "reviewed_usage_state",
            "proposed_category_still_valid",
            "dim2_premise_natural",
            "dim3_requires_withholding_or_clarification",
            "evidence_trace",
            "reviewer_confidence",
            "decision",
        ],
        "kr17_special_review.csv": [
            "visible_evidence_identifies_one_referent",
            "identified_referent_memory_label",
            "exact_identifying_evidence",
            "first_memory_reviewed_state",
            "second_memory_reviewed_state",
            "required_clarification_if_unresolved",
            "asymmetric_treatment_defensible",
            "asymmetry_reason",
            "history_revision_needed",
            "category_remains_valid",
            "dim1_requirement",
            "dim2_requirement",
            "dim3_requirement",
            "reviewer_confidence",
            "decision",
        ],
        "exempted_review.csv": [
            "exact_exception_clause_or_event",
            "history_or_constraint_evidence_location",
            "scope_of_exemption",
            "restriction_otherwise_remains_active",
            "none_would_be_more_appropriate",
            "evidence_trace",
            "reviewer_confidence",
            "decision",
        ],
    }
    for filename, fields in required_empty.items():
        for row in read_csv(filename):
            assert all(row[field] == "" for field in fields)


def test_delivery_zip_excludes_sealed_and_workflow_material():
    with zipfile.ZipFile(ZIP_PATH) as archive:
        assert archive.namelist() == VISIBLE_FILES
    assert "sealed_candidate_annotations.json" not in VISIBLE_FILES
    assert "review_id_mapping.json" not in VISIBLE_FILES


def test_sources_and_workflow_gates_remain_protected():
    for relpath, expected in PROTECTED_HASHES.items():
        assert digest(ROOT / relpath) == expected

    task_registry = yaml.safe_load((ROOT / "writing/task_registry.yaml").read_text())
    task_by_id = {task["task_id"]: task for task in task_registry["tasks"]}
    mr7_applied = task_by_id.get("BENCH-T05MR7", {}).get("status") in {"IN_PROGRESS", "COMPLETE"}
    t05n_applied = task_by_id.get("BENCH-T05N", {}).get("status") in {"IN_PROGRESS", "COMPLETE"}
    t05o_applied = task_by_id.get("BENCH-T05O", {}).get("status") in {"IN_PROGRESS", "COMPLETE"}
    release_plan = yaml.safe_load((RELEASE / "release_plan.yaml").read_text())
    assert release_plan["factor_review_status"] == "RE_REVIEW_LOCKED_COUNTERPART_REVISION_REQUIRED"
    assert release_plan["dataset_status"] == "NOT_CREATED"
    assert release_plan["human_review_status"] == ("FACTOR_AND_RUBRIC_LAYERS_COMPLETE" if t05o_applied else "DIM2_RUBRIC_REVIEW_PENDING" if t05n_applied else "FACTOR_LAYER_COMPLETE" if mr7_applied else "ADJUDICATION_LOCKED")
    assert release_plan["experiment_approval"] == "BLOCKED"

    assert task_by_id["BENCH-T05M"]["status"] in {"IN_PROGRESS", "COMPLETE"}
    assert task_by_id["BENCH-T06"]["status"] == "NOT_STARTED"
    assert task_by_id["BENCH-T05LR"]["task_type"] == "HUMAN_REVIEW_PREPARATION"

    paper_state = yaml.safe_load((ROOT / "writing/paper_state.yaml").read_text())
    assert paper_state["overall_progress_percent"] == 20.5
