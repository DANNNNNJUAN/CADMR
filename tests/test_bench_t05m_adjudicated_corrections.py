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
sys.path.insert(0, str(ROOT / "CADMR-Bench/scripts"))

import apply_v27_adjudicated_corrections as corrections
import paper_workflow
import successor_schema_v1 as schema


RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate"
REVIEW = RELEASE / "human_review/factor_review"


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_csv(path: Path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def test_t05m_registration_authorization_and_non_gating_contract():
    task = next(item for item in paper_workflow.TASKS if item.task_id == "BENCH-T05M")
    assert task.title == "Adjudicated factor, schema, and planning corrections"
    assert task.task_type == "BENCHMARK_REMEDIATION"
    assert task.dependencies == ("BENCH-T05LR7",)
    assert task.auto_recommend is False
    assert task.human_approval_required is False
    assert task.task_type in paper_workflow.NON_GATING_TASK_TYPES
    contract = paper_workflow.BENCHMARK_REMEDIATION_AUTHORIZATIONS["BENCH-T05M"]
    assert contract["authorization_task_id"] == "BENCH-T05LR7"
    assert contract["completion_mode"] == "ADJUDICATED_PLANNING_CORRECTIONS"
    later = paper_workflow.BENCHMARK_REMEDIATION_AUTHORIZATIONS["BENCH-T05N"]
    assert later["authorization_task_id"] == "BENCH-T05MR7"
    assert later["completion_mode"] == "DIM2_RUBRIC_MIGRATION_PREPARATION"


def test_all_immutable_inputs_still_match_locked_hashes():
    for path, expected in corrections.LOCKED_HASHES.items():
        assert hashlib.sha256(path.read_bytes()).hexdigest() == expected
    report = corrections.verify_locked_inputs()
    assert report["status"] == "PASS"
    assert report["verified_file_count"] >= 20


def test_exact_decision_distribution_and_41_traceable_corrections():
    manifest = load_yaml(REVIEW / "corrections/correction_manifest.yaml")
    assert manifest["decision_counts"] == {
        "ACCEPT_CANDIDATE": 9,
        "ACCEPT_HUMAN": 16,
        "REVISE_BOTH": 16,
    }
    assert manifest["correction_record_count"] == 41
    assert manifest["unresolved_items"] == []
    mapping = load_csv(REVIEW / "corrections/adjudication_to_correction_mapping.csv")
    assert len(mapping) == 41
    assert len({row["adjudication_decision_id"] for row in mapping}) == 41


def test_temporal_not_assessed_schema_and_loader_support():
    candidate_schema = load_yaml(RELEASE / "schema/cadmr_bench_schema_v1_candidate.yaml")
    assert "NOT_ASSESSED" in candidate_schema["memory_annotation"]["memory_factors"]["temporal_status"]
    assert "NOT_ASSESSED" in schema.MEMORY_FACTOR_VALUES["temporal_status"]
    assert "NOT_ASSESSED" in corrections.ALLOWED_FACTORS["temporal_status"]


def test_adjudicated_overlay_preserves_original_and_updates_noise_independently():
    original = load_json(RELEASE / "factor_migration/representative_factor_overlay.json")
    corrected = load_json(RELEASE / "factor_migration/representative_factor_overlay_adjudicated.json")
    assert original["artifact_type"] != corrected["artifact_type"]
    assert len(original["cases"]) == len(corrected["cases"]) == 120
    assert corrected["ordinary_memory_count"] == 294
    noise = [a for case in corrected["cases"] for a in case["annotations"] if a["usage_state"] == "NOISE"]
    assert len(noise) == 60
    assert all(a["factors"]["relevance"] == "IRRELEVANT" for a in noise)
    assert all(a["factors"]["validity"] == "NOT_ASSESSED" for a in noise)
    assert all(a["factors"]["temporal_status"] == "NOT_ASSESSED" for a in noise)
    report = load_json(RELEASE / "factor_migration/corrected_factor_state_consistency_report.json")
    assert report["status"] == "PASS"
    assert report["factor_state_error_count"] == 0


def test_mandatory_sg005_kr17_and_ex002_corrections():
    singletons = load_yaml(RELEASE / "suspended_enrichment/selected_singletons_adjudicated.yaml")
    sg005 = next(item for item in singletons["singletons"] if item["singleton_id"] == "SE-05")
    assert sg005["target_usage_state"] == "CONSTRAINED"
    assert sg005["target_factors"] == {
        "relevance": "RELEVANT",
        "validity": "VALID",
        "temporal_status": "CURRENT",
        "actionability": "LIMITED",
        "constraint_relation": "RESTRICTED",
    }

    transitions = load_json(RELEASE / "counterpart_planning/counterpart_factor_transitions_adjudicated.json")
    by_id = {item["decision_id"]: item for item in transitions["transitions"]}
    kr17 = by_id["KR-17"]
    assert [item["target_usage_state"] for item in kr17["annotations"][:2]] == ["SUSPENDED", "SUSPENDED"]
    assert all(item["target_factors"]["actionability"] == "WITHHOLD" for item in kr17["annotations"][:2])
    assert "REQUEST_REFERENT_CLARIFICATION" in kr17["expected_behavior_change"]
    assert kr17["category"] == "subject_referent_shift"

    kr06 = by_id["KR-06"]
    ex002 = next(
        item for item in kr06["annotations"]
        if item["memory_id"].endswith("mem_01_hotel_preference")
    )
    assert ex002["target_factors"]["constraint_relation"] == "NONE"


def test_counterpart_alignment_counts_and_no_silent_redesign():
    transitions = load_json(RELEASE / "counterpart_planning/counterpart_factor_transitions_adjudicated.json")
    assert transitions["transition_count"] == len(transitions["transitions"]) == 24
    statuses = [item["adjudicated_alignment_status"] for item in transitions["transitions"]]
    assert statuses.count("ONE_VARIABLE_RETAINED_REVIEW_PENDING") == 7
    assert statuses.count("TARGET_FACTORS_ALIGNED_ONE_VARIABLE_REVIEW_PENDING") == 8
    assert all(item["one_variable_after_alignment"] is True for item in transitions["transitions"])
    assert all(item["redesign_status"] == "NOT_REQUIRED" for item in transitions["transitions"])
    assert all(item["review_status"] == "TARGETED_RE_REVIEW_REQUIRED" for item in transitions["transitions"])


def test_suspended_projection_is_exactly_18_and_threshold_is_met():
    projection = load_json(RELEASE / "suspended_enrichment/suspended_coverage_projection_adjudicated.json")
    assert projection["counterpart_suspended_annotations"] == 13
    assert projection["singleton_suspended_annotations"] == 5
    assert projection["projected_suspended_count"] == 18
    assert projection["minimum_satisfied"] is True
    assert projection["construction_status"] == "NOT_CREATED"


def test_consistency_audit_covers_required_boundaries():
    report = load_json(REVIEW / "corrections/corrected_consistency_audit.json")
    assert report["status"] == "PASS"
    assert all(report["checks"].values())
    assert report["automated_semantic_approval"] is False
    assert report["human_re_review_required"] is True


def test_re_review_has_41_pending_items_and_exact_zip_allowlist():
    re_review = REVIEW / "re_review"
    payload = load_json(re_review / "corrected_items_for_review.json")
    assert payload["item_count"] == len(payload["items"]) == 41
    assert len({item["re_review_id"] for item in payload["items"]}) == 41
    assert all(item["review_decision"] == "" and item["status"] == "PENDING" for item in payload["items"])

    forms = [
        re_review / "factor_re_review.csv",
        re_review / "usage_state_re_review.csv",
        re_review / "case_design_re_review.csv",
        re_review / "mandatory_items_re_review.csv",
    ]
    ids = [row["re_review_id"] for path in forms for row in load_csv(path)]
    assert len(ids) == len(set(ids)) == 41

    counterpart = load_csv(re_review / "counterpart_re_review.csv")
    assert len(counterpart) == 24
    assert all(row["review_decision"] == "" and row["status"] == "PENDING" for row in counterpart)

    zip_path = REVIEW / "CADMR_Bench_v27_Factor_ReReview.zip"
    with zipfile.ZipFile(zip_path) as archive:
        members = set(archive.namelist())
    assert "sealed_pre_correction_and_adjudication_values.json" not in members
    assert "review_id_mapping.json" not in members
    assert not any(name.endswith(".py") for name in members)
    assert len(members) == 11


def test_no_dataset_experiment_or_manuscript_progress_advance():
    assert not (ROOT / "CADMR-Bench/data/cadmr_bench_v27_core_144_candidate.json").exists()
    tasks = load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]
    mr7_applied = any(item["task_id"] == "BENCH-T05MR7" and item["status"] in {"IN_PROGRESS", "COMPLETE"} for item in tasks)
    release = load_yaml(RELEASE / "release_plan.yaml")
    assert release["candidate_dataset_status"] == "NOT_CREATED"
    assert release["factor_review_complete"] is mr7_applied
    assert release["human_review_complete"] is False
    assert release["experiment_approval"] == "BLOCKED"
    assert release["re_review_status"] == "READY"
    t05n = next(item for item in tasks if item["task_id"] == "BENCH-T05N")
    assert t05n["status"] in {"IN_PROGRESS", "COMPLETE"}
    assert t05n["dependencies"] == ["BENCH-T05MR7"]
    assert next(item for item in tasks if item["task_id"] == "BENCH-T06")["status"] == "NOT_STARTED"
    paper = load_yaml(ROOT / "writing/paper_state.yaml")
    assert paper["paper_status"] == "SECTION_DRAFTING"
    assert paper["overall_progress_percent"] == 20.5


def test_t05m_current_artifacts_satisfy_completion_contract():
    tasks = load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]
    task = next(item for item in tasks if item["task_id"] == "BENCH-T05M")
    assert paper_workflow.benchmark_remediation_authorization_issues(task, tasks, ROOT) == []
    assert paper_workflow.benchmark_remediation_completion_issues(task, tasks, ROOT) == []
