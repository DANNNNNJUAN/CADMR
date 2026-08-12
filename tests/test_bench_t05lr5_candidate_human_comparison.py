import csv
import hashlib
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate"
FACTOR_REVIEW = RELEASE / "human_review/factor_review"
COMPARISON = FACTOR_REVIEW / "comparison"

EXPECTED_OUTPUTS = {
    "mapping_validation_report.json",
    "candidate_human_factor_comparison.csv",
    "candidate_human_state_comparison.csv",
    "noise_comparison_summary.md",
    "counterpart_source_comparison.csv",
    "counterpart_transition_comparison.csv",
    "singleton_comparison.csv",
    "kr17_comparison.md",
    "exempted_comparison.csv",
    "agreement_metrics.json",
    "state_confusion_matrix.csv",
    "no_action_agreement_queue.csv",
    "documentation_only_queue.csv",
    "factor_revision_queue.csv",
    "state_revision_queue.csv",
    "case_design_revision_queue.csv",
    "mandatory_known_revision_queue.csv",
    "adjudication_queue.csv",
    "release_impact_projection.json",
    "comparison_summary.md",
    "README.md",
}

PROTECTED_HASHES = {
    "factor_migration/representative_factor_overlay.json": "3ac1a0f6255b4bed03ba4ae7c10fff46f491f3012947198e026c069f4f554ed9",
    "factor_migration/representative_factor_audit.csv": "96218d1e6997d2923a291cb620984fe9c3a5fd49649ec08661850e997c055b2a",
    "factor_migration/noise_validity_review_queue.csv": "6599ccb66a21c3939ec295af78eefe3a839cb2b4160ed5310c476e94477dc44b",
    "counterpart_planning/counterpart_factor_transitions.json": "25b0717e4f9383d01612259eec0b5f67c4507c6cf09d799ef1f2e8e1a10c7a87",
    "counterpart_planning/approved_counterpart_plan.yaml": "e0ac67ec1d798f62d8e092329cce3691465dd29ac40a3243f8ec89647aba4dcb",
    "counterpart_planning/freeze_ready_counterpart_plan.yaml": "c9d1251fcaa34866f961e0f52cfea80c5056b04a392572d3f003bf89f8b570d9",
    "suspended_enrichment/selected_suspended_singletons.yaml": "ca9ad1109f98ffe1212d326871a99eaf5b5e34bed62d125b9be833f87a4d3c9f",
    "suspended_enrichment/suspended_singleton_designs.md": "02203438a98cd86f0482492c75761416b7ac71b072014cd13f390928c2240e26",
    "suspended_enrichment/suspended_review_queue.csv": "0f43d483711ec221ff8091e94b95a3830cda5a20bd501425a70362a8ee88e658",
    "schema/cadmr_bench_schema_v1_candidate.yaml": "609d7ef1c8ac40837079cf56067fb720dcad2fbff6ff34333a833fa4e497e144",
}

LOCKED_HASHES = {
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


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def test_locked_sealed_and_planning_sources_are_unchanged():
    for relpath, expected in PROTECTED_HASHES.items():
        assert digest(RELEASE / relpath) == expected
    for relpath, expected in LOCKED_HASHES.items():
        assert digest(FACTOR_REVIEW / relpath) == expected


def test_exact_output_set_and_mapping_coverage():
    assert {path.name for path in COMPARISON.iterdir() if path.is_file()} == EXPECTED_OUTPUTS
    report = json.loads((COMPARISON / "mapping_validation_report.json").read_text())
    assert report["status"] == "PASS"
    assert report["duplicate_mapping_ids_within_scope"] is False
    assert all(item["status"] == "PASS" for item in report["checks"].values())
    assert all(report["candidate_targets_accounted_for"].values())


def test_agreement_metrics_and_locked_review_decisions():
    metrics = json.loads((COMPARISON / "agreement_metrics.json").read_text())
    assert metrics["not_inter_annotator_agreement"] is True
    assert metrics["cohens_kappa_reported"] is False
    assert metrics["usage_state"] == {
        "comparison_rows": 180,
        "exact_matches": 156,
        "exact_agreement_rate_percent": 86.6667,
        "classification_counts": {
            "EXACT_AGREEMENT": 156,
            "SUBSTANTIVE_DISAGREEMENT": 24,
        },
    }
    assert metrics["review_decisions"]["stage1_memory"] == {"PASS": 60}
    assert metrics["review_decisions"]["stage2_counterpart"] == {"APPROVE": 24}
    assert metrics["review_decisions"]["stage2_singleton"] == {"APPROVE": 5, "MAJOR_REVISION": 1}
    assert metrics["review_decisions"]["stage2_exempted"] == {"APPROVE": 3, "REVISE_INTERVENTION": 1}


def test_known_mandatory_revisions_are_exact_and_unadjudicated():
    rows = read_csv(COMPARISON / "mandatory_known_revision_queue.csv")
    assert [row["review_id"] for row in rows] == ["SG-005", "KR17-001", "EX-002"]
    by_id = {row["review_id"]: row for row in rows}
    assert by_id["SG-005"]["locked_human_value"] == "CONSTRAINED"
    assert '"first": "SUSPENDED"' in by_id["KR17-001"]["locked_human_value"]
    assert '"second": "SUSPENDED"' in by_id["KR17-001"]["locked_human_value"]
    assert "REQUEST_REFERENT_CLARIFICATION" in by_id["KR17-001"]["locked_human_value"]
    assert by_id["EX-002"]["locked_human_value"] == "NONE"
    for row in rows:
        assert row["human_adjudication_decision"] == ""
        assert row["adjudication_rationale"] == ""
        assert row["implementation_task"] == "PENDING_AUTHORIZATION"
        assert row["status"] == "PENDING"


def test_all_queues_preserve_pending_adjudication_fields():
    expected_counts = {
        "no_action_agreement_queue.csv": 86,
        "documentation_only_queue.csv": 90,
        "factor_revision_queue.csv": 76,
        "state_revision_queue.csv": 24,
        "case_design_revision_queue.csv": 34,
        "mandatory_known_revision_queue.csv": 3,
        "adjudication_queue.csv": 41,
    }
    for filename, count in expected_counts.items():
        rows = read_csv(COMPARISON / filename)
        assert len(rows) == count
        assert all(row["human_adjudication_decision"] == "" for row in rows)
        assert all(row["adjudication_rationale"] == "" for row in rows)
        assert all(row["status"] == "PENDING" for row in rows)


def test_release_projection_is_provisional_and_does_not_create_gold():
    impact = json.loads((COMPARISON / "release_impact_projection.json").read_text())
    assert impact["gold_modified"] is False
    assert impact["candidate_dataset_created"] is False
    assert impact["projected_annotation_count"] == 351
    assert impact["projected_final_distribution_if_locked_human_decisions_are_later_adopted"] == {
        "USABLE": 165,
        "CONSTRAINED": 65,
        "STALE": 32,
        "SUSPENDED": 18,
        "NOISE": 71,
    }
    assert impact["human_supported_suspended_count"] == 18
    assert impact["counterpart_interventions_remaining_valid"] == 24
    assert impact["singleton_plans_remaining_valid"] == 5
    assert impact["exempted_relations_remaining_valid"] == 3
    assert impact["mandatory_known_revision_count"] == 3


def test_singleton_factors_are_not_inferred_from_usage_state():
    rows = [
        row for row in read_csv(COMPARISON / "candidate_human_factor_comparison.csv")
        if row["review_source"] == "SINGLETON_TARGET"
    ]
    assert len(rows) == 30
    assert {row["locked_human_value"] for row in rows} == {"NOT_COLLECTED_SEPARATELY"}
    assert {row["difference_type"] for row in rows} == {"NOT_COMPARABLE"}


def test_workflow_stops_at_adjudication_ready():
    tasks = yaml.safe_load((ROOT / "writing/task_registry.yaml").read_text())["tasks"]
    mr7_applied = any(task["task_id"] == "BENCH-T05MR7" and task["status"] in {"IN_PROGRESS", "COMPLETE"} for task in tasks)
    t05n_applied = any(task["task_id"] == "BENCH-T05N" and task["status"] in {"IN_PROGRESS", "COMPLETE"} for task in tasks)
    t05o_applied = any(task["task_id"] == "BENCH-T05O" and task["status"] in {"IN_PROGRESS", "COMPLETE"} for task in tasks)
    release = yaml.safe_load((RELEASE / "release_plan.yaml").read_text())
    assert release["human_review_status"] == ("FACTOR_AND_RUBRIC_LAYERS_COMPLETE" if t05o_applied else "DIM2_RUBRIC_REVIEW_PENDING" if t05n_applied else "FACTOR_LAYER_COMPLETE" if mr7_applied else "ADJUDICATION_LOCKED")
    assert release["candidate_gold_comparison_status"] == "COMPLETE"
    assert release["adjudication_status"] == "LOCKED_COMPLETE"
    assert release["adjudication_package_status"] == "READY_FOR_HUMAN_DECISION"
    assert release["corrections_applied"] is True
    assert release["factor_review_complete"] is mr7_applied
    assert release["dataset_status"] == "NOT_CREATED"
    assert release["experiment_approval"] == "BLOCKED"

    by_id = {task["task_id"]: task for task in tasks}
    assert by_id["BENCH-T05LR5"]["status"] == "COMPLETE"
    assert by_id["BENCH-T05M"]["status"] in {"IN_PROGRESS", "COMPLETE"}
    assert by_id["BENCH-T06"]["status"] == "NOT_STARTED"
    assert yaml.safe_load((ROOT / "writing/paper_state.yaml").read_text())["overall_progress_percent"] == 20.5
