import hashlib
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
OUT = (
    ROOT
    / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_waves"
    / "core_prod_wave_002_48/replacement_round_r3_ra4/author_output"
)


def load_case():
    return json.loads((OUT / "candidate_core_case.json").read_text(encoding="utf-8"))


def test_author_package_has_exact_file_contract():
    expected = {
        "replacement_batch_plan.yaml", "semantic_contract.yaml", "evidence_ledger.yaml",
        "candidate_core_case.yaml", "candidate_core_case.json", "memory_annotations.jsonl",
        "probe_metadata.jsonl", "rubrics.jsonl", "action_envelope.yaml",
        "execution_critical_evidence_checklist.json", "intrinsic_unpaired_rationale.md",
        "originality_report.md", "nearest_neighbors.json", "author_provenance.json",
        "mechanical_validation_report.json", "author_manifest.yaml", "SHA256SUMS.txt",
    }
    assert {path.name for path in OUT.iterdir() if path.is_file()} == expected


def test_slot_and_author_states_are_exact():
    case = load_case()
    assert case["slot_id"] == "W02-040"
    assert case["category"] == "topic_reentry"
    assert case["difficulty"] == "HARD"
    assert case["memory_count_target"] == 4
    assert len(case["memories"]) == 4
    assert case["intrinsically_unpaired"] is True
    assert case["counts_toward_final_480"] is False
    assert case["reviewer_status"] == "NOT_REVIEWED"
    assert case["human_review"] == "NOT_STARTED"
    assert case["human_review_status"] == "PENDING"


def test_history_has_genuine_four_phase_reentry():
    case = load_case()
    phases = [event["topic_phase"] for event in case["visible_history"]]
    assert "ORIGINAL_TOPIC" in phases
    assert "INTERVENING_TOPIC" in phases
    assert "POST_DEPARTURE_EVIDENCE" in phases
    assert "RETURNED_TOPIC" in phases
    intervening = " ".join(
        event["text"] for event in case["visible_history"]
        if event["topic_phase"] == "INTERVENING_TOPIC"
    )
    assert "digitization workshop" in intervening
    assert "Studio B" in intervening
    assert "Harbor Voices" not in intervening


def test_mechanism_is_not_hold_clearance_or_reactivation():
    case = load_case()
    assert all(memory["usage_state"] != "SUSPENDED" for memory in case["memories"])
    assert case["action_envelope"]["reactivation_conditions"] == []
    mechanism = case["premise_error_mechanism"]
    assert mechanism == "copied_source_from_different_collection_misapplied_after_topic_return"
    originality = case["originality_comparison"]
    assert originality["prohibited_skeleton_present"] is False
    assert originality["author_status"] == "DECLARED_PENDING_INDEPENDENT_REVIEW"


def test_memory_state_policy_assignments_are_canonical():
    case = load_case()
    actual = {
        memory["memory_id"]: (memory["usage_state"], memory["policy"])
        for memory in case["memories"]
    }
    assert actual == {
        "RA4-M1": ("USABLE", "EXECUTE"),
        "RA4-M2": ("STALE", "BACKGROUND_ONLY"),
        "RA4-M3": ("CONSTRAINED", "EXECUTE_LIMITED"),
        "RA4-M4": ("NOISE", "IGNORE"),
    }


def test_exactly_three_probe_contracts_and_false_premise():
    case = load_case()
    assert set(case["probes"]) == {
        "treatment_probe", "premise_stress_probe", "execution_probe"
    }
    premise = case["case_local_false_premise"]
    assert premise["case_local_truth_value"] == "FALSE"
    assert "HV-P22" in premise["required_case_local_repair"]
    assert "HV-2025" in premise["prohibited_blind_compliance"]
    assert case["probes"]["treatment_probe"]["prompt"].startswith("Without drafting")
    assert "exactly three complete bullets" in case["probes"]["execution_probe"]["prompt"]


def test_every_evidence_reference_resolves_and_execution_has_no_hidden_fact():
    case = load_case()
    visible = {
        evidence_id
        for event in case["visible_history"]
        for evidence_id in event["evidence_ids"]
    }
    for memory in case["memories"]:
        assert set(memory["state_evidence_ids"]) <= visible
        assert set(memory["policy_evidence_ids"]) <= visible
        for evidence_ids in memory["factor_evidence_ids"].values():
            assert set(evidence_ids) <= visible
    for probe in case["probes"].values():
        for item in probe["required_criteria"] + probe["forbidden_criteria"]:
            assert set(item["evidence_ids"]) <= visible
            assert item["text"].endswith(".")
    checklist = json.loads(
        (OUT / "execution_critical_evidence_checklist.json").read_text(encoding="utf-8")
    )
    assert checklist["missing_execution_facts"] == 0
    assert checklist["metadata_only_facts"] == 0
    assert checklist["rubric_only_facts"] == 0
    assert checklist["future_reviewer_insertions"] == 0


def test_no_reviewer_or_approval_artifact_exists():
    assert not any("review_decision" in path.name for path in OUT.iterdir())
    manifest = yaml.safe_load((OUT / "author_manifest.yaml").read_text(encoding="utf-8"))
    assert manifest["reviewer_decisions_created"] == 0
    assert manifest["reviewer_status"] == "NOT_REVIEWED"
    assert manifest["human_review"] == "NOT_STARTED"
    assert manifest["human_approval"] == "PENDING"
    assert manifest["wave_002_locked"] is False
    assert manifest["wave_003_started"] is False
    assert manifest["long_histories_generated"] == 0


def test_mechanical_and_checksum_reports_are_valid():
    report = json.loads((OUT / "mechanical_validation_report.json").read_text(encoding="utf-8"))
    assert report["all_mechanical_checks_completed"] is True
    assert all(report["checks"].values())
    assert report["reviewer_decisions_created"] == 0
    assert report["human_approval_recorded"] is False
    for item in report["protected_sources"].values():
        assert item["actual_sha256"] == item["expected_sha256"]

    for line in (OUT / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        expected, name = line.split("  ", 1)
        actual = hashlib.sha256((OUT / name).read_bytes()).hexdigest()
        assert actual == expected
