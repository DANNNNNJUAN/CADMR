from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
FACTORY = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_factory/"
    "core_prod_factory_remaining_420"
)
FINAL_REVIEW = FACTORY / "human_adoption_phase2/final_manual_review"
COMPLETED = FINAL_REVIEW / "completed_return"
OUTPUT = FACTORY / "final_replacement_factory"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def test_phase0_materializes_only_the_explicit_owner_decisions():
    source = load_jsonl(FINAL_REVIEW / "human_review_queue_18.jsonl")
    reviewed = load_jsonl(COMPLETED / "human_review_queue.reviewed.jsonl")
    assert len(source) == len(reviewed) == 18
    assert all(row["human_decision"] == "PENDING" for row in source)
    assert Counter(row["human_decision"] for row in reviewed) == {
        "CONFIRM_PROPOSED": 4,
        "CORRECT_AND_CONFIRM": 8,
        "REJECT_AND_REPLACE": 6,
    }
    assert all(row["human_decision_materialization"] == "EXPLICIT_OWNER_LIST" for row in reviewed)
    corrected = [row for row in reviewed if row["human_decision"] == "CORRECT_AND_CONFIRM"]
    assert all(row["human_corrections"] == [] for row in corrected)
    assert all(row["human_correction_materialization"] == "HUMAN_RETURN_DETAILS_REQUIRED" for row in corrected)


def test_phase0_fails_closed_on_zero_of_eighty_exact_corrections():
    validation = json.loads((COMPLETED / "validation_report.json").read_text())
    summary = json.loads((COMPLETED / "human_review_summary.reviewed.json").read_text())
    assert validation["phase0_status"] == summary["phase0_status"] == "HUMAN_RETURN_DETAILS_REQUIRED"
    assert validation["corrected_field_groups"] == 0
    assert validation["corrected_field_groups_expected"] == 80
    assert validation["correction_gate"] == "FAIL_CLOSED"
    assert len(validation["missing_correction_authority"]) == 8
    assert all(row["exact_missing_paths"] == [] for row in validation["missing_correction_authority"])
    assert all("PATHS_NOT_INFERRED" in row["path_enumeration_status"] for row in validation["missing_correction_authority"])
    assert (COMPLETED / "human_correction_application_source.jsonl").read_bytes() == b""


def test_pair064_owner_rejection_supersedes_but_does_not_apply_patch():
    authority = json.loads((OUTPUT / "authority/pair064_owner_rejection.json").read_text())
    assert authority["pair_id"] == "PAIR-064"
    assert authority["decision"] == "REJECT_PAIR_AND_REPLACE"
    assert authority["pair_atomicity"] is True
    assert authority["bounded_normalization_authorized"] is False
    assert authority["supersedes_recommendation"] == "BOUNDED_PAIR_NORMALIZATION"
    assert authority["superseded_patch_operations_applied"] == 0
    assert authority["superseded_patch_sha256"] == (
        "7a133e72951808b0aa76321eec6f542d22f621fee49ca72908ffa741488bfc70"
    )


def test_no_freeze_reconciliation_or_replacement_job_started():
    manifest = yaml.safe_load((OUTPUT / "manifest.yaml").read_text())
    blocker = json.loads((OUTPUT / "orchestration/execution_blocker_report.json").read_text())
    assert manifest["task_status"] == "HUMAN_RETURN_DETAILS_REQUIRED"
    assert manifest["factory"]["case_level_frozen"] == 349
    assert manifest["factory"]["newly_frozen"] == 0
    assert manifest["factory"]["unresolved_slots_before_replacement"] is None
    assert manifest["factory"]["locked"] is False
    assert manifest["replacement_jobs_started"] is False
    assert manifest["long_generation_started"] is False
    assert blocker["slot_reconciliation_started"] is False
    assert blocker["author_jobs_started"] == 0
    assert blocker["reviewer_jobs_started"] == 0
    assert blocker["auditor_jobs_started"] == 0
    assert blocker["compiler_started"] is False
    assert blocker["merger_started"] is False


def test_source_immutability_and_both_checksum_manifests_pass():
    report = json.loads((OUTPUT / "source_immutability_report.json").read_text())
    assert report["status"] == "PASS"
    assert report["changed_sources"] == []
    assert report["pending_source_preserved_byte_identically"] is True
    assert report["pair064_patch_preserved_and_not_applied"] is True
    assert sha256(FINAL_REVIEW / "human_review_queue_18.jsonl") == (
        "64506b505cdcbe033fb536cebf17befafa750990e46e2d34074dc5d743b12b37"
    )
    for root, name in (
        (COMPLETED, "HUMAN_REVIEW_SHA256SUMS.txt"),
        (OUTPUT, "SHA256SUMS.txt"),
    ):
        checksums = {}
        for line in (root / name).read_text().splitlines():
            digest, relative = line.split("  ", 1)
            checksums[relative] = digest
        expected = {
            str(path.relative_to(root)) for path in root.rglob("*")
            if path.is_file() and path.name != name
            and not (root == OUTPUT and OUTPUT / "resume" in path.parents)
        }
        assert set(checksums) == expected
        assert all(sha256(root / relative) == digest for relative, digest in checksums.items())
