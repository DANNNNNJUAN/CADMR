import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
FACTORY = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_factory/"
    "core_prod_factory_remaining_420"
)
OUT = FACTORY / "final3pair_replacement_factory"
PREVIOUS = FACTORY / "final31_replacement_factory"


def rows(path: Path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def digest(path: Path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_authority_hash_decisions_and_corrected_uid_mappings_are_exact():
    manifest = yaml.safe_load((OUT / "manifest.yaml").read_text())
    assert manifest["authority"] == {
        "reviewed_queue_sha256": "e3d261adfebd9f27a3dcebf81747a7a575c0deda906f018ac947a8c56b9dcfd7",
        "decision_counts": {
            "CONFIRM_PROPOSED": 11, "CORRECT_AND_CONFIRM": 14,
            "REJECT_AND_REPLACE": 6, "PENDING": 0,
        },
        "corrected_uid_mappings": {
            "PAIR-042": ["F420-0267", "F420-0268"],
            "PAIR-058": ["F420-0345", "F420-0346"],
        },
    }
    decisions = rows(OUT / "authority/materialized_decisions_31.jsonl")
    assert len(decisions) == len({row["slot_id"] for row in decisions}) == 31
    assert Counter(row["human_decision"] for row in decisions) == {
        "CONFIRM_PROPOSED": 11, "CORRECT_AND_CONFIRM": 14,
        "REJECT_AND_REPLACE": 6,
    }


def test_eighteen_semantic_groups_expand_to_schema_aware_registry():
    groups = rows(OUT / "integration/correction_groups_18.jsonl")
    registry = rows(OUT / "integration/correction_registry.jsonl")
    summary = json.loads((OUT / "integration/correction_registry_summary.json").read_text())
    assert [row["group_id"] for row in groups] == [f"CG-{index:02d}" for index in range(1, 19)]
    assert len(registry) == 33
    assert len({(row["slot_id"], row["field_path"]) for row in registry}) == 33
    assert Counter(row["dependency_class"] for row in registry) == {"PRIMARY": 24, "MIRROR": 9}
    assert summary == {
        "semantic_groups": 18, "field_records": 33, "primary": 24, "mirror": 9,
        "duplicate_paths": 0, "old_value_mismatches": 0, "new_visible_history": 0,
        "new_evidence": 0, "semantic_identity_changes": 0,
    }


def test_twenty_five_records_freeze_and_factory_accounting_are_exact():
    new = rows(OUT / "integration/newly_frozen_cases_25.jsonl")
    combined = rows(OUT / "integration/combined_frozen_cases_414.jsonl")
    assert len(new) == 25
    assert len(combined) == len({row["slot_id"] for row in combined}) == 414
    assert all(row["case_status"] == "HUMAN_CONFIRMED_CASE_LEVEL_FROZEN" for row in new)
    assert all(row["production_eligible_after_factory_lock"] is True for row in new)
    assert all(row["counts_toward_final_480"] is False for row in new)


def test_six_unresolved_slots_are_three_complete_pairs():
    unresolved = rows(OUT / "slot_ledger/final_unresolved_pair_ledger.jsonl")
    report = json.loads((OUT / "slot_ledger/slot_reconciliation_report.json").read_text())
    by_pair = defaultdict(list)
    for row in unresolved:
        by_pair[row["pair_group"]].append(row)
    assert set(by_pair) == {"PAIR-016", "PAIR-045", "PAIR-064"}
    assert all(len(group) == 2 for group in by_pair.values())
    assert all({row["pair_role"] for row in group} == {"BASE", "INTERVENTION"} for group in by_pair.values())
    assert report["equation"] == "414 + 6 = 420"
    assert report["unpaired_slots"] == report["orphaned_pair_members"] == 0


def test_author_and_crossed_reviewer_pipeline_is_atomic():
    authors = json.loads((OUT / "orchestration/author_validation_report.json").read_text())["jobs"]
    reviewers = json.loads((OUT / "orchestration/reviewer_validation_report.json").read_text())["jobs"]
    review_rows = rows(OUT / "compiler/reviewer_records.jsonl")
    assert [(row["job_id"], row["pair_group"], row["status"]) for row in authors] == [
        ("A1", "PAIR-016", "PASS"), ("A2", "PAIR-045", "PASS"), ("A3", "PAIR-064", "PASS")
    ]
    assert {(row["job_id"], row["pair_group"], row["status"]) for row in reviewers} == {
        ("B2", "PAIR-016", "PASS"), ("B3", "PAIR-045", "PASS"), ("B1", "PAIR-064", "PASS")
    }
    assert Counter(row["reviewer_decision"] for row in review_rows) == {
        "REJECT_AND_REPLACE": 2, "DIRECTLY_REPAIRABLE": 4,
    }
    assert all(row["reviewer_added_core_evidence"] == 0 for row in review_rows)
    assert all(row["repair_pass_count"] == 0 for row in review_rows)


def test_pair016_is_blocked_and_not_presented_as_eligible():
    blockers = rows(OUT / "human_review/final_blockers.jsonl")
    queue = rows(OUT / "human_review/human_review_queue.jsonl")
    assert len(blockers) == 1
    assert blockers[0]["pair_group"] == "PAIR-016"
    assert set(blockers[0]["target_slots"]) == {"F420-0123", "F420-0124"}
    assert {row["pair_group"] for row in queue} == {"PAIR-045", "PAIR-064"}
    assert len(queue) == 4
    assert all(row["human_decision"] == "PENDING" for row in queue)


def test_auditors_are_read_only_advisory_and_cover_eligible_pairs():
    audits = rows(OUT / "compiler/auditor_records.jsonl")
    assert len(audits) == 4
    assert {row["pair_group"] for row in audits} == {"PAIR-045", "PAIR-064"}
    assert all(row["auditor_verdict"] == "ACCEPT_FOR_HUMAN_REVIEW" for row in audits)
    assert all(row["edits_applied"] is False for row in audits)
    assert all(row["human_decision"] == "PENDING" for row in audits)


def test_manifest_records_controlled_blocker_without_advancement():
    manifest = yaml.safe_load((OUT / "manifest.yaml").read_text())
    assert manifest["task_status"] == "FINAL3PAIR_REPLACEMENT_BLOCKERS_RECORDED"
    assert manifest["factory"] == {
        "previous_frozen": 389, "newly_frozen": 25, "case_level_frozen": 414,
        "unresolved_slots": 6, "eligible_replacement_records_for_human_review": 4,
        "final_pair_blockers": 1, "locked": False, "counts_toward_final_480": 0,
    }
    assert manifest["replacement"]["reviewer_added_core_evidence"] == 0
    assert manifest["orchestration"] == {
        "authors": 3, "reviewers": 3, "auditors": 2, "compiler": "PASS", "merger": "PASS",
    }
    assert manifest["long_generation_started"] is False
    for key in (
        "evaluator_modified", "experiments_run", "results_modified", "citations_modified",
        "bibliography_modified", "manuscript_modified", "human_approval_fabricated",
    ):
        assert manifest[key] is False


def test_sources_and_checksum_manifests_are_immutable_and_exact():
    assert digest(PREVIOUS / "human_review/human_review_queue.jsonl") == "e3d261adfebd9f27a3dcebf81747a7a575c0deda906f018ac947a8c56b9dcfd7"
    assert digest(PREVIOUS / "integration/combined_frozen_cases_389.jsonl") == "09296b1ad3e3f82691f23ca2987493945f92ec6cb5740a1f3044645da9344ec0"
    for root in (OUT / "human_review", OUT):
        checksums = {}
        for line in (root / "SHA256SUMS.txt").read_text().splitlines():
            if line.strip():
                checksum, name = line.split("  ", 1)
                checksums[name] = checksum
        expected = {
            str(path.relative_to(root)) for path in root.rglob("*")
            if path.is_file() and path.name != "SHA256SUMS.txt"
        }
        assert set(checksums) == expected
        assert all(digest(root / name) == checksum for name, checksum in checksums.items())
