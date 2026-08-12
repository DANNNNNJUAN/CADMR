import csv
import hashlib
import json
import zipfile
from collections import Counter
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate"
FACTOR_REVIEW = RELEASE / "human_review/factor_review"
PACKAGE = FACTOR_REVIEW / "adjudication_package"
ZIP_PATH = ROOT / "CADMR_Bench_v27_Adjudication_Package.zip"

EXPECTED_FILES = [
    "adjudication_instructions.md",
    "schema_decisions.csv",
    "mandatory_items.csv",
    "usage_state_adjudication.csv",
    "factor_adjudication.csv",
    "counterpart_impact_adjudication.csv",
    "case_design_adjudication.csv",
    "final_adjudication_summary.csv",
    "evidence_excerpt.json",
    "decision_schema.json",
    "return_instructions.md",
]

PROTECTED_HASHES = {
    "returns/stage1/noise_factor_review.csv": "a57a537c53217a99b1de2ce03c39968c8776eec32f76be968c07d41393bea85d",
    "returns/stage1/counterpart_stage1_source_factors.csv": "10e68afd835cece59074fd0023321d3aa35854a7d1e0e639b632c4c790318f01",
    "returns/stage2/counterpart_stage2_transition_review.csv": "1a6a4ffe67fa1dde532936025b2d411bef6eeb23b4e1d1f3afcbf5919058192d",
    "returns/stage2/suspended_singleton_review.csv": "a3b88253588be1b30ca14c06c6384d750b866eb0ddb314e7dc79af064588b93b",
    "returns/stage2/kr17_special_review.csv": "8d36050c1027a980fd596546b82d8e0aae5d4809a5f42e98ab6b67c3743f5db8",
    "returns/stage2/exempted_review.csv": "6b3cb54598932aed6c8c0cfefa26444a6df3d247060e4450fdfd1077958e0f18",
    "sealed_candidate_annotations.json": "4829e7fb2c1062bcf7c190879464d2edd43095b5ad2cd64059fca3db50b6c33f",
    "review_id_mapping.json": "2e913162c2ced88eb568f8ac905b9fdfb59f38470bb92d044913461a1d0feb19",
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(filename):
    with (PACKAGE / filename).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def test_package_and_zip_have_exact_allowed_files():
    assert sorted(path.name for path in PACKAGE.iterdir() if path.is_file()) == sorted(EXPECTED_FILES)
    assert digest(ZIP_PATH) == "8b0e0c655d5b99b7b7a11a9fa74fd559eece430b9226fa43e086ad5b3aa0510d"
    with zipfile.ZipFile(ZIP_PATH) as archive:
        assert archive.namelist() == EXPECTED_FILES
        assert "sealed_candidate_annotations.json" not in archive.namelist()
        assert "review_id_mapping.json" not in archive.namelist()


def test_locked_and_sealed_sources_remain_unchanged():
    for relpath, expected in PROTECTED_HASHES.items():
        assert digest(FACTOR_REVIEW / relpath) == expected


def test_all_41_records_are_visible_and_prioritized():
    final = rows("final_adjudication_summary.csv")
    assert len(final) == 41
    assert [row["review_id"] for row in final[:3]] == ["SG-005", "KR17-001", "EX-002"]
    assert Counter(row["priority"] for row in final) == {
        "PRIORITY_1_STATE_OR_CASE_DESIGN": 35,
        "PRIORITY_2_BEHAVIOR_AFFECTING_FACTOR": 5,
        "PRIORITY_4_GENUINE_UNCERTAINTY": 1,
    }
    assert all(row["candidate_value"] and row["human_value"] for row in final)
    assert all(row["candidate_rationale"] and row["reviewer_evidence_trace"] for row in final)
    assert all(row["evidence_excerpt_id"] for row in final)


def test_mandatory_recommendations_are_present_but_not_decided():
    mandatory = {row["review_id"]: row for row in rows("mandatory_items.csv")}
    assert mandatory["SG-005"]["technical_recommendation"] == "ACCEPT_HUMAN_CONSTRAINED"
    assert mandatory["KR17-001"]["technical_recommendation"] == "ACCEPT_HUMAN_SYMMETRIC_SUSPENSION"
    assert mandatory["EX-002"]["technical_recommendation"] == "ACCEPT_HUMAN_NONE"
    assert all(row["final_human_decision"] == "" for row in mandatory.values())
    assert all(row["final_human_rationale"] == "" for row in mandatory.values())
    assert all(row["status"] == "PENDING" for row in mandatory.values())


def test_temporal_schema_decision_is_pending_with_all_options():
    schema = rows("schema_decisions.csv")
    assert len(schema) == 1
    row = schema[0]
    assert row["decision_id"] == "TEMPORAL_SCHEMA_DECISION"
    assert row["technical_recommendation"] == "ADD_NOT_ASSESSED"
    assert row["TEMPORAL_SCHEMA_DECISION"] == "PENDING"
    assert row["option_a_retain_uncertain"]
    assert row["option_b_add_not_assessed"]
    assert row["option_c_make_optional"]
    assert row["final_human_decision"] == ""


def test_state_factor_counterpart_and_case_design_coverage():
    state = rows("usage_state_adjudication.csv")
    assert len(state) == 24
    assert Counter((row["candidate_value"], row["human_value"]) for row in state) == {
        ("USABLE", "CONSTRAINED"): 9,
        ("CONSTRAINED", "USABLE"): 6,
        ("CONSTRAINED", "STALE"): 6,
        ("USABLE", "STALE"): 1,
        ("NOISE", "SUSPENDED"): 1,
        ("SUSPENDED", "CONSTRAINED"): 1,
    }

    factor = rows("factor_adjudication.csv")
    assert len(factor) == 76
    assert Counter(row["factor_group"] for row in factor) == {
        "B_STATE_CHANGING": 53,
        "A_STATE_PRESERVING": 11,
        "C_SCHEMA_EXPRESSION": 9,
        "D_UNRESOLVED_EVIDENCE": 3,
    }

    counterpart = rows("counterpart_impact_adjudication.csv")
    assert len(counterpart) == 20
    assert len({row["transition_review_id"] for row in counterpart}) == 15
    assert Counter(row["item_level_classification"] for row in counterpart) == {
        "REQUIRES_TARGET_FACTOR_UPDATE": 10,
        "REMAINS_ONE_VARIABLE": 10,
    }
    transition_classes = {
        row["transition_review_id"]: row["transition_level_classification"]
        for row in counterpart
    }
    assert Counter(transition_classes.values()) == {
        "REQUIRES_TARGET_FACTOR_UPDATE": 8,
        "REMAINS_ONE_VARIABLE": 7,
    }
    assert len(rows("case_design_adjudication.csv")) == 34


def test_all_owner_fields_remain_blank_or_pending():
    for filename in EXPECTED_FILES:
        if not filename.endswith(".csv"):
            continue
        for row in rows(filename):
            assert row["final_human_decision"] in {"", "PENDING"}
            assert row["final_human_rationale"] in {"", "PENDING"}
            assert row["status"] == "PENDING"


def test_evidence_is_minimal_and_covers_every_decision():
    evidence = json.loads((PACKAGE / "evidence_excerpt.json").read_text())
    assert evidence["contains_full_sealed_candidate_annotations"] is False
    assert evidence["contains_review_id_mapping"] is False
    assert evidence["decision_count"] == 41
    assert len(evidence["decisions"]) == 41
    assert len(evidence["contexts"]) == 21
    assert all(item["ordinary_memories"] for item in evidence["contexts"])
    assert all("active_constraints" in item for item in evidence["contexts"])
    assert all("relevant_history_sessions" in item for item in evidence["contexts"])


def test_workflow_stops_before_adjudication_and_implementation():
    tasks = yaml.safe_load((ROOT / "writing/task_registry.yaml").read_text())["tasks"]
    mr7_applied = any(task["task_id"] == "BENCH-T05MR7" and task["status"] in {"IN_PROGRESS", "COMPLETE"} for task in tasks)
    t05n_applied = any(task["task_id"] == "BENCH-T05N" and task["status"] in {"IN_PROGRESS", "COMPLETE"} for task in tasks)
    t05o_applied = any(task["task_id"] == "BENCH-T05O" and task["status"] in {"IN_PROGRESS", "COMPLETE"} for task in tasks)
    release = yaml.safe_load((RELEASE / "release_plan.yaml").read_text())
    assert release["adjudication_package_status"] == "READY_FOR_HUMAN_DECISION"
    assert release["candidate_gold_comparison_status"] == "COMPLETE"
    assert release["adjudication_status"] == "LOCKED_COMPLETE"
    assert release["human_review_status"] == ("FACTOR_AND_RUBRIC_LAYERS_COMPLETE" if t05o_applied else "DIM2_RUBRIC_REVIEW_PENDING" if t05n_applied else "FACTOR_LAYER_COMPLETE" if mr7_applied else "ADJUDICATION_LOCKED")
    assert release["correction_authorization_status"] == "APPLIED"
    assert release["corrections_applied"] is True
    assert release["factor_review_complete"] is mr7_applied
    assert release["dataset_status"] == "NOT_CREATED"
    assert release["experiment_approval"] == "BLOCKED"

    by_id = {task["task_id"]: task for task in tasks}
    assert by_id["BENCH-T05LR6"]["status"] == "COMPLETE"
    assert by_id["BENCH-T05M"]["status"] in {"IN_PROGRESS", "COMPLETE"}
    assert by_id["BENCH-T06"]["status"] == "NOT_STARTED"
    assert yaml.safe_load((ROOT / "writing/paper_state.yaml").read_text())["overall_progress_percent"] == 20.5
