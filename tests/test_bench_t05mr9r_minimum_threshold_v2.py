from __future__ import annotations

import hashlib
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
CANDIDATE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate"
LOCKED = CANDIDATE / "human_review/five_singleton_alignment_review/returns/final"
SE06 = "cadmr_subject_referent_shift_subject_airport_pickup_vs_weather_note_v1_019"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def test_locked_return_remains_immutable() -> None:
    expected = {
        "CADMR_Bench_v27_Five_Singleton_Alignment_Direct_Review_Return.zip": "55bf5d77bc60a5ec88122acbedfdfdd85fd7ec13b155f0a5b80a30c52d98fad2",
        "singleton_alignment_direct_correction.csv": "759c4e8868ebb647385fa87257291a8c6dbdf5163a7fd67721b5f9bda114a47c",
        "dimension_design_direct_correction.csv": "e0b5c4534a2da48e082f4518a705ca2f2f4574f8ee71c53315f29cbbc2801137",
        "rubric_direct_correction.csv": "de47800df61a17ef0e70f5df7a32aede3ba7d8bebe34f225476f3a20b07c5fa2",
        "coverage_alignment_confirmation.csv": "db355741527e0e950e03c8757cdeb03ca2ebe2934f4f1798c04497b1d7067259",
        "five_singleton_return_lock_record.yaml": "ae995b9eff4ef53f8f82f680f11bdf4ba6914055593a66eceadb04763280fe23",
    }
    assert {name: sha256(LOCKED / name) for name in expected} == expected
    lock = read_yaml(LOCKED / "five_singleton_return_lock_record.yaml")
    assert lock["locked"] is True
    assert lock["validation_status"] == "PASS"


def test_minimum_threshold_accepts_valid_19_of_18() -> None:
    contract = read_yaml(CANDIDATE / "coverage_governance/suspended_coverage_contract_v2.yaml")
    audit = read_json(CANDIDATE / "coverage_governance/suspended_coverage_audit_v2.json")
    assert contract["minimum_required"] == 18
    assert contract["preferred_target"] == 24
    assert contract["exact_target"] is None
    assert contract["maximum_allowed"] is None
    assert audit["suspended_after_alignment"] == 19
    assert audit["suspended_after_alignment"] >= contract["minimum_required"]
    assert audit["coverage_gate"] == "SATISFIED"
    assert audit["surplus"] == 1
    assert audit["deficit"] == 0


def test_annotation_count_is_distinct_from_case_count() -> None:
    audit = read_json(CANDIDATE / "coverage_governance/suspended_coverage_audit_v2.json")
    assert audit["suspended_case_count"] == 17
    assert audit["suspended_annotation_count"] == 19
    assert audit["suspended_case_count"] != audit["suspended_annotation_count"]


def test_se06_preserves_both_reviewer_confirmed_suspended_memories() -> None:
    plans = read_json(CANDIDATE / "dim2_rubric_final/final_case_dimension_plans_superseding_v2.json")
    case = next(item for item in plans["items"] if item["uid"] == SE06)
    assert len(case["frozen_factor_state_summary"]) == 2
    for memory in case["frozen_factor_state_summary"]:
        assert memory["usage_state"] == "SUSPENDED"
        assert memory["factors"] == {
            "relevance": "AMBIGUOUS",
            "validity": "VALID",
            "temporal_status": "UNCERTAIN",
            "actionability": "WITHHOLD",
            "constraint_relation": "UNCERTAIN",
        }
    assert not any(memory["usage_state"] == "NOISE" for memory in case["frozen_factor_state_summary"])


def test_exact_five_case_and_six_annotation_implementation() -> None:
    manifest = read_yaml(CANDIDATE / "five_singleton_alignment_final/implementation_manifest.yaml")
    fidelity = read_json(CANDIDATE / "human_review/five_singleton_alignment_review/implementation_fidelity_report_v2.json")
    assert manifest["status"] == "EXACTLY_APPLIED"
    assert manifest["corrected_case_count"] == 5
    assert manifest["corrected_annotation_count"] == 6
    assert fidelity["status"] == "PASS"
    assert fidelity["exact_or_serialization_only_percent"] == 100.0
    assert fidelity["semantic_mismatch"] == 0
    assert fidelity["missing"] == 0
    assert fidelity["extra_semantic_content"] == 0


def test_full_roster_pair_and_memory_invariants() -> None:
    original = read_json(CANDIDATE / "dim2_rubric_final/final_case_dimension_plans.json")
    successor = read_json(CANDIDATE / "dim2_rubric_final/final_case_dimension_plans_superseding_v2.json")
    assert len(successor["items"]) == 144
    assert sum(len(item["frozen_factor_state_summary"]) for item in successor["items"]) == 351
    assert sum(item["paired_status"] == "PAIRED_SOURCE" for item in successor["items"]) == 24
    assert sum(item["paired_status"] == "PAIRED_TARGET" for item in successor["items"]) == 24
    original_pairs = [(item["uid"], item["paired_status"], item["counterpart_id"]) for item in original["items"]]
    successor_pairs = [(item["uid"], item["paired_status"], item["counterpart_id"]) for item in successor["items"]]
    assert successor_pairs == original_pairs


def test_control_cases_remain_in_their_confirmed_states() -> None:
    plans = read_json(CANDIDATE / "dim2_rubric_final/final_case_dimension_plans_superseding_v2.json")["items"]
    by_uid = {item["uid"]: item for item in plans}
    sg_decisions = read_yaml(CANDIDATE / "case_design/adjudicated_case_design_changes.yaml")["changes"]
    sg = next(item for item in sg_decisions if item.get("review_id") == "SG-005")
    assert sg["corrected_value"]["usage_state"] == "CONSTRAINED"
    sce = by_uid["cadmr_topic_reentry_topic_app_rollout_return_v1_045"]
    assert next(memory for memory in sce["frozen_factor_state_summary"] if memory["memory_id"].endswith("mem_01_main_rollout"))["usage_state"] == "SUSPENDED"
    kr = by_uid["cadmr_topic_reentry_topic_vendor_reply_return_v1_037__kr_23_counterpart_plan"]
    assert next(memory for memory in kr["frozen_factor_state_summary"] if memory["memory_id"].endswith("mem_01_main_topic"))["usage_state"] == "CONSTRAINED"


def test_predecessor_freezes_and_failed_mr9_record_are_preserved() -> None:
    expected = {
        CANDIDATE / "factor_layer_freeze/factor_layer_freeze_manifest.yaml": "21b1ad6c7bf11e31cb3abf481cd762de887d61ab233d8a322c198701a3ed238d",
        CANDIDATE / "rubric_layer_freeze/rubric_layer_freeze_manifest.yaml": "d9a3a06eae2e981e89ae4397685a04d25adf2c276439fa8a28286ca94b0df597",
        ROOT / "writing/sections/03_cadmr_bench/draft_parts/BENCH-T05MR9.md": "1cc87f490028192b00232c6a80bc08a494eb1f06dfa000f01e0b454eb9f7b012",
    }
    assert {path: sha256(path) for path in expected} == expected


def test_v2_freezes_and_controlled_rerun_readiness() -> None:
    factor = read_yaml(CANDIDATE / "factor_layer_freeze_v2/factor_layer_freeze_manifest_v2.yaml")
    rubric = read_yaml(CANDIDATE / "rubric_layer_freeze_v2/rubric_layer_freeze_manifest_v2.yaml")
    readiness = read_yaml(CANDIDATE / "bench_t06r_controlled_rerun_readiness.yaml")
    assert factor["factor_layer_status"] == "FROZEN_V2"
    assert factor["suspended_annotation_count"] == 19
    assert factor["coverage_gate"] == "SATISFIED"
    assert rubric["rubric_layer_status"] == "FROZEN_V2"
    assert readiness["BENCH-T06R_controlled_rerun_eligibility"] is True
    assert readiness["automatic_rerun_authorized"] is False


def test_no_dataset_split_release_lock_or_experiment_was_created() -> None:
    status = read_yaml(CANDIDATE / "release_alignment_status_v2.yaml")
    assert status["dataset"] == "NOT_CREATED"
    assert status["release_splits"] == "NOT_ASSIGNED"
    assert status["experiments"] == "BLOCKED"
    assert status["experiments_run"] is False
    assert not (ROOT / "CADMR-Bench/data/cadmr_bench_v27_core_144_candidate.json").exists()
    assert not (ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_release/release_lock").exists()
