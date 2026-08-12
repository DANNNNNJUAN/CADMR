import hashlib
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
FACTORY = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_factory/core_prod_factory_remaining_420"
OUT = FACTORY / "hard_pair_replacements"
HUMAN = OUT / "human_review"


def load_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_separate_human_queue_contains_only_the_eligible_complete_pending_pair():
    queue = load_jsonl(HUMAN / "human_review_queue.jsonl")
    assert len(queue) == 1
    assert {row["source_pair_group"] for row in queue} == {"PAIR-037"}
    assert sum(len(row["pair_members"]) for row in queue) == 2
    assert all({case["pair_role"] for case in row["pair_members"]} == {"BASE", "INTERVENTION"} for row in queue)
    assert all(row["human_decision"] == "PENDING" for row in queue)
    assert all(row["counts_toward_final_480"] is False for row in queue)
    assert all(row["allowed_human_decisions"] == ["CONFIRM_PROPOSED", "CORRECT_AND_CONFIRM", "REJECT_AND_REPLACE"] for row in queue)


def test_crossed_reviewers_add_no_core_evidence_and_auditors_are_read_only():
    mappings = {
        "PAIR-013": ("RPA1", "RPB2", "RPC1", "REJECT_AND_REPLACE", "REJECT_AND_REPLACE"),
        "PAIR-037": ("RPA2", "RPB1", "RPC2", "DIRECTLY_REPAIRABLE", "ACCEPT_FOR_HUMAN_REVIEW"),
    }
    for pair_group, (author, reviewer, auditor, reviewer_decision, auditor_verdict) in mappings.items():
        review = json.loads((OUT / f"jobs/{reviewer}/reviewer_output/review_decision.json").read_text())
        audit = json.loads((OUT / f"jobs/{auditor}/auditor_output/audit.json").read_text())
        assert review["source_author"] == author
        assert review["reviewer_id"] == reviewer
        assert review["decision"] == reviewer_decision
        assert review["repair_pass_count"] <= 2
        assert review["reviewer_added_core_evidence"] == 0
        assert review["semantic_identity_preserved"] is True
        assert audit["source_reviewer"] == reviewer
        assert audit["auditor_id"] == auditor
        assert audit["verdict"] == auditor_verdict
        assert audit["read_only"] is True
        assert audit["human_approval"] is False


def test_pair_integrity_passes_and_originality_fails_closed_for_pair_013():
    integrity = json.loads((OUT / "pair_integrity_report.json").read_text())
    originality = json.loads((OUT / "originality_report.json").read_text())
    assert integrity["status"] == "PASS"
    assert integrity["pair_groups_passed"] == 2
    assert integrity["split_pairs"] == 0
    assert integrity["unrelated_differences"] == 0
    assert originality["status"] == "FAIL"
    assert originality["rejected_skeleton_reuse"] == 1
    assert originality["surface_reskins"] == 1
    rows = {row["pair_group"]: row for row in originality["rows"]}
    assert rows["PAIR-013"]["status"] == "FAIL"
    assert rows["PAIR-037"]["status"] == "PASS"


def test_existing_416_queue_and_locked_core_remain_unchanged():
    report = json.loads((OUT / "source_immutability_report.json").read_text())
    summary = json.loads((HUMAN / "replacement_summary.json").read_text())
    existing = load_jsonl(FACTORY / "human_adjudication/human_review_queue_416.jsonl")
    assert report["status"] == "PASS"
    assert report["changed_files"] == []
    assert report["existing_human_decisions_modified"] == 0
    assert len(existing) == 416
    assert all(row["human_decision"] == "PENDING" for row in existing)
    assert summary["existing_human_review_candidates"] == 416
    assert summary["existing_human_decisions_modified"] == 0
    assert summary["official_locked_core_cases"] == 60


def test_manifest_preserves_all_prohibitions():
    manifest = yaml.safe_load((OUT / "manifest.yaml").read_text())
    assert manifest["status"] == "REVISION_REQUIRED"
    assert manifest["replacement_pair_units_generated"] == 2
    assert manifest["replacement_records_generated"] == 4
    assert manifest["human_review_pair_units"] == 1
    assert manifest["human_review_records"] == 2
    assert manifest["human_approval"] == "PENDING"
    assert manifest["counts_toward_final_480"] == 0
    assert manifest["long_generation_started"] is False
    assert manifest["evaluator_modified"] is False
    assert manifest["experiments_run"] is False
    assert manifest["results_modified"] is False
    assert manifest["citations_modified"] is False
    assert manifest["manuscript_modified"] is False


def test_output_checksums_pass():
    for base in (OUT, HUMAN):
        for line in (base / "SHA256SUMS.txt").read_text().splitlines():
            expected, name = line.split("  ", 1)
            assert hashlib.sha256((base / name).read_bytes()).hexdigest() == expected
