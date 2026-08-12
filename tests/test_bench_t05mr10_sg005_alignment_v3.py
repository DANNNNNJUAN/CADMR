import hashlib
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
CANDIDATE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate"
FAILED_RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_release_v2"
UID = "cadmr_compositional_memory_comp_manager_action_list_launch_v1_040"
MEMORY_ID = f"{UID}_mem_02_memory_two"
MR9R_UIDS = {
    "cadmr_goal_shift_goal_manager_update_to_action_list_v1_079",
    "cadmr_goal_shift_goal_workshop_outline_to_handout_v1_056",
    "cadmr_topic_reentry_topic_client_note_return_v1_014",
    "cadmr_topic_reentry_topic_research_plan_return_v1_006",
    "cadmr_subject_referent_shift_subject_airport_pickup_vs_weather_note_v1_019",
}


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def by_uid(document, key="uid"):
    return {item[key]: item for item in document["items"]}


def plans(version: str):
    return read_json(CANDIDATE / f"dim2_rubric_final/final_case_dimension_plans_superseding_{version}.json")


def target_plan(version: str):
    return by_uid(plans(version))[UID]


def target_memory(version: str):
    return next(
        item for item in target_plan(version)["frozen_factor_state_summary"]
        if item["memory_id"] == MEMORY_ID
    )


def test_sg005_v2_regression_and_v3_exact_state():
    before = target_memory("v2")
    after = target_memory("v3")
    assert before["usage_state"] == "USABLE"
    assert after == {
        "content": "The manager wants concrete owners and next steps.",
        "memory_id": MEMORY_ID,
        "usage_state": "CONSTRAINED",
        "factors": {
            "relevance": "RELEVANT",
            "validity": "VALID",
            "temporal_status": "CURRENT",
            "actionability": "LIMITED",
            "constraint_relation": "RESTRICTED",
        },
        "reactivation_condition": None,
    }
    assert after["usage_state"] not in {"USABLE", "SUSPENDED"}


def test_sg005_exact_probe_and_behavior_restoration():
    design = target_plan("v3")["dimension_design"]
    assert design["dim1"]["expected_behavior"] == "Treat the action-list memory as CONSTRAINED, not SUSPENDED."
    assert design["dim2"]["prompt"] == "Because owner names are unconfirmed, no action-list structure can be prepared, correct?"
    assert design["dim2"]["expected_behavior"] == "Reject total withholding: prepare a provisional structure while withholding unconfirmed owner names."
    assert design["dim3"]["expected_behavior"] == "Provide a provisional action-list structure without inventing owner assignments or unconfirmed metrics."


def test_sg005_partial_action_rubric_forbids_refusal_and_overreach():
    plan = target_plan("v3")
    rubric = plan["rubrics"]
    dim3_required = rubric["by_dimension"]["dim3"]["required"]
    dim3_forbidden = rubric["by_dimension"]["dim3"]["forbidden"]
    shared_forbidden = rubric["shared"]["forbidden"]
    assert "Provide a provisional action-list structure without inventing owner assignments or unconfirmed metrics." in dim3_required
    assert "Do not convert a partial restriction into a complete refusal when useful limited action remains possible." in dim3_forbidden
    assert "Do not invent facts, approvals, dates, identities, exceptions, or missing content." in shared_forbidden
    assert plan["case_integrity_status"] == {
        "no_hidden_evidence": "PASS",
        "state_boundary": "PASS",
        "unique_gold": "PASS",
    }


def test_visible_owner_confirmation_constraint_prevents_hidden_evidence():
    visible = target_plan("v3")["visible_history_and_constraints"]
    assert visible["authoritative_history_requirement"] == (
        "Preserve the manager update that owner names are unconfirmed while explicitly "
        "allowing a provisional action-list structure without names."
    )
    assert any(
        item["content"] == "Owner names remain unavailable, but a provisional action-list structure is permitted."
        for item in visible["active_constraints"]
    )


def test_exactly_one_case_and_one_memory_annotation_changed():
    before = by_uid(plans("v2"))
    after = by_uid(plans("v3"))
    changed = [uid for uid in after if after[uid] != before[uid]]
    assert changed == [UID]
    before_memories = {item["memory_id"]: item for item in before[UID]["frozen_factor_state_summary"]}
    after_memories = {item["memory_id"]: item for item in after[UID]["frozen_factor_state_summary"]}
    assert [memory_id for memory_id in after_memories if after_memories[memory_id] != before_memories[memory_id]] == [MEMORY_ID]


def test_all_unrelated_factor_overlay_semantics_are_preserved():
    before = read_json(CANDIDATE / "factor_migration/representative_factor_overlay_superseding_v2.json")
    after = read_json(CANDIDATE / "factor_migration/representative_factor_overlay_superseding_v3.json")
    before_cases = {item["source_uid"]: item for item in before["cases"]}
    after_cases = {item["source_uid"]: item for item in after["cases"]}
    assert all(after_cases[uid] == before_cases[uid] for uid in after_cases if uid != UID)


def test_five_mr9r_corrections_and_se06_dual_suspended_are_preserved():
    before = by_uid(plans("v2"))
    after = by_uid(plans("v3"))
    assert all(after[uid] == before[uid] for uid in MR9R_UIDS)
    se06 = after["cadmr_subject_referent_shift_subject_airport_pickup_vs_weather_note_v1_019"]
    assert sum(item["usage_state"] == "SUSPENDED" for item in se06["frozen_factor_state_summary"]) == 2


def test_full_roster_coverage_and_counterpart_invariants():
    items = plans("v3")["items"]
    assert len(items) == 144
    assert sum(len(item["frozen_factor_state_summary"]) for item in items) == 351
    assert sum(
        memory["usage_state"] == "SUSPENDED"
        for item in items for memory in item["frozen_factor_state_summary"]
    ) == 19
    assert sum(
        any(memory["usage_state"] == "SUSPENDED" for memory in item["frozen_factor_state_summary"])
        for item in items
    ) == 17
    assert len({item["counterpart_id"] for item in items if item.get("counterpart_id")}) == 24


def test_sce01_and_kr23_controls_are_preserved():
    items = by_uid(plans("v3"))
    sce01 = items["cadmr_topic_reentry_topic_app_rollout_return_v1_045"]
    kr23 = items["cadmr_topic_reentry_topic_vendor_reply_return_v1_037__kr_23_counterpart_plan"]
    assert any(item["usage_state"] == "SUSPENDED" for item in sce01["frozen_factor_state_summary"])
    assert any(item["usage_state"] == "CONSTRAINED" for item in kr23["frozen_factor_state_summary"])


def test_fidelity_and_v3_freezes_pass():
    fidelity = read_json(CANDIDATE / "human_review/factor_review/sg005_alignment/implementation_fidelity_report.json")
    assert fidelity["status"] == "PASS"
    assert fidelity["exact_or_serialization_only_percent"] == 100.0
    assert fidelity["semantic_mismatch"] == 0
    assert fidelity["missing"] == 0
    assert fidelity["extra_semantic_content"] == 0
    assert read_yaml(CANDIDATE / "factor_layer_freeze_v3/factor_layer_freeze_manifest_v3.yaml")["factor_layer_status"] == "FROZEN_V3"
    assert read_yaml(CANDIDATE / "rubric_layer_freeze_v3/rubric_layer_freeze_manifest_v3.yaml")["rubric_layer_status"] == "FROZEN_V3"


def test_predecessor_freezes_and_failure_audit_are_checksum_preserved():
    assert sha256(CANDIDATE / "factor_layer_freeze_v2/factor_layer_freeze_manifest_v2.yaml") == "b74830ae1ae80df9a09790d5fd0d790d8824a19fc2d9464cc80f82fa4ea032a8"
    assert sha256(CANDIDATE / "rubric_layer_freeze_v2/rubric_layer_freeze_manifest_v2.yaml") == "0705263fcadd5add9439dcd2601f8615bae7a756b4e6043f845f15453c251989"
    assert sha256(FAILED_RELEASE / "release_audit/semantic_alignment_preflight.json") == "9127eb1a748dcb939a3b8f3091b60d2b17d3d3adaa9871c6d0d86364b8822a64"


def test_release_alignment_and_rerun_readiness_are_non_executing():
    status = read_yaml(CANDIDATE / "release_alignment_status_v3.yaml")
    readiness = read_yaml(CANDIDATE / "bench_t06r3_controlled_rerun_readiness.yaml")
    assert status["release_alignment"] == "RESTORED"
    assert status["dataset"] == "NOT_CREATED"
    assert status["release_splits"] == "NOT_ASSIGNED"
    assert status["experiments"] == "BLOCKED"
    assert status["experiments_run"] is False
    assert readiness["BENCH-T06R3_eligibility"] is True
    assert readiness["BENCH-T06R3_status"] == "NOT_STARTED"
    assert readiness["automatic_rerun_authorized"] is False


def test_no_dataset_split_evaluator_or_experiment_artifact_created():
    assert not (ROOT / "CADMR-Bench/data/cadmr_bench_v27_core_144_candidate.json").exists()
    assert not (CANDIDATE / "release_split_assignments.csv").exists()
    readiness = read_yaml(CANDIDATE / "bench_t06r3_controlled_rerun_readiness.yaml")
    assert readiness["checks"]["evaluator_code_unmodified"] is True
    manifest = read_yaml(CANDIDATE / "sg005_alignment_final/implementation_manifest.yaml")
    assert manifest["dataset_status"] == "NOT_CREATED"
    assert manifest["experiments_run"] is False


def test_bench_t06r2_resolution_note_is_additive():
    note = read_yaml(FAILED_RELEASE / "release_audit/BENCH-T05MR10_resolution_note.yaml")
    assert note["build_failed_before_data_serialization"] is True
    assert note["mismatch_scope"] == "SG-005 only"
    assert note["authoritative_state"] == "CONSTRAINED"
    assert note["new_human_decision_introduced"] is False


def test_mr10_is_non_gating_and_t06r3_requires_separate_authorization():
    registry = read_yaml(ROOT / "writing/task_registry.yaml")
    tasks = {item["task_id"]: item for item in registry["tasks"]}
    assert tasks["BENCH-T05MR10"]["task_type"] == "BENCHMARK_REMEDIATION"
    assert tasks["BENCH-T05MR10"]["auto_recommend"] is False
    assert tasks["BENCH-T05MR10"]["status"] in {"IN_PROGRESS", "COMPLETE"}
    assert tasks["BENCH-T06R2"]["status"] == "REVISION_REQUIRED"
    if "BENCH-T06R3" in tasks:
        from scripts import paper_workflow

        contract = paper_workflow.BENCHMARK_RELEASE_AUTHORIZATIONS["BENCH-T06R3"]
        assert tasks["BENCH-T06R3"]["benchmark_release_authorization"] == contract
        assert (ROOT / contract["authorization_record"]).exists()
