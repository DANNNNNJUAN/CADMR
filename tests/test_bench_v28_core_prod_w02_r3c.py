"""Governance and artifact invariants for Wave-002 R3C."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
WAVE = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_waves/"
    "core_prod_wave_002_48"
)


def load_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_authority_amendment_is_overlay_only() -> None:
    amendment = json.loads(
        (WAVE / "authority_reconciliation/sponsor_finale_human_semantic_authority.json")
        .read_text(encoding="utf-8")
    )
    final = amendment["authoritative_final_semantics"]
    assert amendment["case_uid"] == "coreprod_w02_reentry_sponsor_finale_010"
    assert amendment["memory_id"] == "W02010-M1"
    assert final["temporal_status"] == "SUPERSEDED"
    assert final["usage_state"] == "STALE"
    assert final["policy"] == "BACKGROUND_ONLY"
    assert final["reactivation_condition"] is None
    assert amendment["source_human_review_files_modified"] is False


def test_resume_flag_compatibility_is_task_local() -> None:
    compatibility = json.loads(
        (WAVE / "authority_reconciliation/r3c_resume_flag_compatibility.json")
        .read_text(encoding="utf-8")
    )
    assert compatibility["r3b_preflight_status"] == "PASS"
    assert compatibility["resume_flag_equivalence_applied"] is True
    assert compatibility["scope"] == "BENCH-V28-CORE-PROD-W02-R3C_ONLY"
    assert compatibility["r3b_report_modified"] is False


def test_approved_authority_hashes_remain_unchanged() -> None:
    expected = {
        "human_review/human_review_queue.reviewed.jsonl": "94b750f130b04e2167f60e4aeeb2fffe5aa13ee744e09efb42cd7bcdc0bc8a26",
        "human_review/human_final_cases.reviewed.jsonl": "b2dac1268bef247e9c12f175eb89a6c3cd2866740ddc2245a41ecf1355953bb4",
        "human_review/human_replacement_queue.jsonl": "f5f66805b697a5a41fb484343d429c23b813b606623a1340ba7fe30155faae44",
    }
    assert {relative: sha256(WAVE / relative) for relative in expected} == expected


def test_replacement_specifications_use_authoritative_slot_metadata() -> None:
    specs = [
        yaml.safe_load((WAVE / f"replacement_round_r3c/specifications/R{index}.yaml").read_text())
        for index in range(1, 4)
    ]
    assert [(item["slot_id"], item["category"], item["difficulty"],
             item["memory_count_target"], item["original_shard"]) for item in specs] == [
        ("W02-001", "stale_memory", "MEDIUM_HARD", 2, "A1"),
        ("W02-025", "stale_memory", "MEDIUM_HARD", 3, "A5"),
        ("W02-040", "topic_reentry", "HARD", 4, "A7"),
    ]


def test_overlay_accounts_for_all_accepted_cases_when_present() -> None:
    report_path = WAVE / "normalization_overlay_v2_1/normalization_validation_report.json"
    if not report_path.exists():
        return
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["accepted_source_cases"] == 45
    assert report["normalized_cases"] + report["normalization_exceptions"] == 45
    assert report["semantic_rewrites"] == 0
    assert report["source_criterion_text_changes"] == 0
    assert report["duplicate_criterion_ids"] == 0
    assert report["orphaned_criterion_ids"] == 0


def test_combined_queue_never_contains_frozen_cases_or_human_decisions() -> None:
    queue_path = WAVE / "r3c_human_review/human_review_queue.jsonl"
    if not queue_path.exists():
        return
    rows = load_jsonl(queue_path)
    assert rows
    assert all(row["human_decision"] == "PENDING" for row in rows)
    assert all(row["review_type"] in {"NORMALIZATION_EXCEPTION", "REPLACEMENT_CASE"} for row in rows)
    assert not any(row.get("case_status") == "HUMAN_CONFIRMED_CASE_LEVEL_FROZEN" for row in rows)


def test_final_merge_preserves_protected_boundaries_when_present() -> None:
    report_path = WAVE / "r3c_human_review/merge_report.json"
    if not report_path.exists():
        return
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["wave_002_locked"] is False
    assert report["counts_toward_final_480"] == 0
    assert report["wave_003_started"] is False
    assert report["long_histories_generated"] is False
    assert report["human_approval_fabricated"] is False


def test_orchestration_jobs_are_terminal_and_auditable() -> None:
    jobs = load_jsonl(WAVE / "r3c_orchestration/job_registry.jsonl")
    assert {job["job_id"] for job in jobs} == {
        "N1", "RA1", "RA2", "RA3", "RB1", "RB2", "RB3",
        "RC1", "RC2", "RC3", "RM1", "HM1",
    }
    assert all(job["status"] == "COMPLETE" for job in jobs)
    assert all(job["exit_code"] == 0 for job in jobs)
    assert all(job["agent_id"] for job in jobs)
    assert all(job["output_hashes"] for job in jobs)
    assert all(job["human_approval"] == "PENDING" for job in jobs)


def test_source_immutability_and_failure_policy_are_explicit() -> None:
    immutability = json.loads(
        (WAVE / "r3c_orchestration/source_immutability_report.json").read_text(encoding="utf-8")
    )
    final = json.loads(
        (WAVE / "r3c_orchestration/final_execution_report.json").read_text(encoding="utf-8")
    )
    assert immutability["status"] == "PASS"
    assert immutability["changed"] == []
    assert immutability["missing"] == []
    assert final["status"] == "REVISION_REQUIRED"
    assert final["failure_policy_trigger"] == "R3_PROHIBITED_STRUCTURAL_RESKIN"
    assert final["normalization"] == {
        "accepted_source_cases": 45,
        "normalized_and_frozen": 45,
        "exceptions": 0,
        "semantic_rewrites": 0,
    }
    assert final["replacements"]["eligible"] == 2
    assert final["replacements"]["remaining_vacant_slots"] == ["W02-040"]
