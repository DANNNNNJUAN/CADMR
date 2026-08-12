import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WAVE = (
    ROOT
    / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_waves"
    / "core_prod_wave_002_48"
)
R3C_HUMAN = WAVE / "r3c_human_review"
RA4 = WAVE / "replacement_round_r3_ra4"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_jsonl(path):
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def assert_checksum_file(directory):
    for line in (directory / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        expected, name = line.split("  ", 1)
        assert digest(directory / name) == expected


def test_r1_r2_human_authority_is_exact_and_source_queue_is_immutable():
    queue = R3C_HUMAN / "human_review_queue.jsonl"
    assert digest(queue) == "b647c2dc71025fd41d05df2c99268f6a37487681886f301186bd7ae8f0b0a992"
    rows = load_jsonl(queue)
    assert [(row["replacement_id"], row["human_decision"]) for row in rows] == [
        ("R1", "CONFIRM_PROPOSED"),
        ("R2", "CONFIRM_PROPOSED"),
    ]
    assert all(row["human_corrected_fields"] == [] for row in rows)

    authority = load_json(R3C_HUMAN / "human_review_authority_record.json")
    assert authority["controlling_queue_sha256"] == digest(queue)
    assert authority["pending"] == 0
    assert authority["human_corrected_fields"] == 0
    assert authority["source_queue_modified"] is False
    assert authority["superseded_manifest_preserved_unchanged"] is True
    assert digest(R3C_HUMAN / "SHA256SUMS.txt") == (
        "5b5186cf517167ebb0f6826cc7ce48cc1432401545fb87e987fa408d79954645"
    )


def test_r1_r2_are_integrated_without_semantic_change_and_total_is_47():
    integrated = R3C_HUMAN / "human_integrated_r1_r2"
    rows = load_jsonl(integrated / "human_confirmed_cases.jsonl")
    assert len(rows) == 2
    source_paths = {
        "R1": WAVE / "replacement_round_r3c/jobs/RB2/reviewer_output/reviewer_final_case.json",
        "R2": WAVE / "replacement_round_r3c/jobs/RB3/reviewer_output/reviewer_final_case.json",
    }
    for row in rows:
        source = source_paths[row["replacement_id"]]
        assert row["case_status"] == "HUMAN_CONFIRMED_CASE_LEVEL_FROZEN"
        assert row["counts_toward_final_480"] is False
        assert row["human_decision"] == "CONFIRM_PROPOSED"
        assert row["human_corrected_fields"] == []
        assert row["source_semantic_payload_sha256"] == digest(source)
        assert row["semantic_payload"] == load_json(source)
    report = load_json(integrated / "integration_report.json")
    assert report["existing_case_level_frozen"] == 45
    assert report["case_level_frozen"] == 2
    assert report["human_confirmed_case_level_frozen"] == 47
    assert report["vacant_slots"] == 1
    assert report["wave_002_locked"] is False
    assert report["counts_toward_final_480"] == 0
    assert_checksum_file(integrated)


def test_ra4_author_package_remains_exactly_immutable():
    author = RA4 / "author_output"
    assert digest(author / "SHA256SUMS.txt") == (
        "36bc46378e408fca2896b4b2cb3e44b92afbcfb72589ef685962c32adc54aff9"
    )
    assert digest(author / "candidate_core_case.json") == (
        "bb402fb5692071cac10680a2371ec7dbdd213f1f9c8584cdbc13b14963667ae2"
    )
    assert len([path for path in author.iterdir() if path.is_file()]) == 17
    assert_checksum_file(author)


def test_fresh_reviewer_obeys_repair_and_identity_limits():
    reviewer = RA4 / "reviewer_workspace"
    expected = {
        "review_decision.json",
        "review_findings.jsonl",
        "reviewer_change_log.jsonl",
        "reviewer_final_case.json",
        "reviewer_final_case.yaml",
        "semantic_review_report.json",
        "originality_report.json",
        "validation_report.json",
        "reviewer_manifest.yaml",
        "SHA256SUMS.txt",
    }
    assert {path.name for path in reviewer.iterdir() if path.is_file()} == expected
    decision = load_json(reviewer / "review_decision.json")
    assert decision["decision"] in {"DIRECTLY_REPAIRABLE", "REJECT_AND_REPLACE"}
    assert decision["reviewer_repair_passes"] <= 2
    assert decision["reviewer_added_core_evidence_count"] == 0
    assert decision["semantic_identity_changed"] is False
    assert decision["human_approval_claimed"] is False
    final_case = load_json(reviewer / "reviewer_final_case.json")
    assert final_case["case_uid"] == "coreprod_w02_reentry_harborvoices_scope_040_ra4"
    assert_checksum_file(reviewer)


def test_read_only_auditor_reports_required_independent_checks():
    auditor = RA4 / "auditor_output"
    assert {path.name for path in auditor.iterdir() if path.is_file()} == {
        "audit_verdict.json",
        "audit_report.md",
        "manifest.yaml",
        "SHA256SUMS.txt",
    }
    verdict = load_json(auditor / "audit_verdict.json")
    assert verdict["verdict"] in {
        "ACCEPT_FOR_HUMAN_REVIEW",
        "CORRECTION_REQUIRED",
        "REJECT_AND_REPLACE",
        "REVIEWER_IDENTITY_OVERREACH",
    }
    for key in (
        "genuine_topic_reentry_result",
        "source_object_scope_correction_result",
        "irrigation_canal_observatory_similarity",
        "state_policy_risks",
        "treatment_leakage",
        "premise_truth",
        "execution_answerability",
    ):
        assert key in verdict
    assert verdict["reviewer_added_core_evidence_count"] == 0
    assert verdict["reviewer_semantic_identity_change"] is False
    assert verdict["human_decision"] == "PENDING"
    assert verdict["human_approval_claimed"] is False
    assert verdict["source_files_modified"] is False
    assert_checksum_file(auditor)


def test_eligible_ra4_has_exactly_one_pending_human_review_record():
    reviewer_decision = load_json(RA4 / "reviewer_workspace/review_decision.json")
    auditor_verdict = load_json(RA4 / "auditor_output/audit_verdict.json")
    if not (
        reviewer_decision["decision"] == "DIRECTLY_REPAIRABLE"
        and auditor_verdict["verdict"] == "ACCEPT_FOR_HUMAN_REVIEW"
    ):
        return
    human = RA4 / "human_review"
    assert {path.name for path in human.iterdir() if path.is_file()} == {
        "human_review_queue.jsonl",
        "review_index.md",
        "case_review.md",
        "human_review_instructions.md",
        "SHA256SUMS.txt",
    }
    rows = load_jsonl(human / "human_review_queue.jsonl")
    assert len(rows) == 1
    row = rows[0]
    assert row["slot_id"] == "W02-040"
    assert row["human_decision"] == "PENDING"
    assert row["allowed_human_decisions"] == [
        "CONFIRM_PROPOSED",
        "CORRECT_AND_CONFIRM",
        "REJECT_AND_REPLACE",
    ]
    assert row["ai_audit_is_human_approval"] is False
    assert row["counts_toward_final_480"] is False
    assert row["wave_002_locked"] is False
    assert_checksum_file(human)


def test_final_state_preserves_wave_and_protected_system_boundaries():
    report = load_json(RA4 / "final_review/final_validation_report.json")
    assert report["status"] == "RA4_HUMAN_REVIEW_QUEUE_READY"
    assert report["human_confirmed_case_level_frozen"] == 47
    assert report["vacant_slots"] == 1
    assert report["wave_002_locked"] is False
    assert report["counts_toward_final_480"] == 0
    assert report["wave_003_started"] is False
    assert report["long_generation_started"] is False
    assert report["evaluator_modified"] is False
    assert report["experiments_run"] is False
    assert report["results_modified"] is False
    assert report["manuscript_modified"] is False
    immutability = load_json(RA4 / "final_review/source_immutability_report.json")
    assert immutability["status"] == "PASS"
    assert immutability["changed"] == []
    assert_checksum_file(RA4 / "final_review")
