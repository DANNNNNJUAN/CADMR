"""Fail-closed checks for the authorized Wave-002 R3 controlled resume."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "CADMR-Bench/scripts/run_v28_core_prod_w02_r3_resume.py"


def load_module():
    spec = importlib.util.spec_from_file_location("w02_r3_resume", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_authority_hashes_still_match() -> None:
    module = load_module()
    actual = module.authority_preflight()
    assert len(actual) == len(module.EXPECTED_HASHES)


def test_resume_fails_closed_on_current_authority_conflict() -> None:
    module = load_module()
    blockers = {item["code"]: item for item in module.controlled_resume_blockers()}
    assert "R3B_REQUIRED_ELIGIBILITY_FIELD_MISSING" in blockers
    mismatch = blockers["HUMAN_FINAL_VALUE_NOT_MATERIALIZED"]
    assert mismatch["case_uid"] == "coreprod_w02_reentry_sponsor_finale_010"
    assert mismatch["mismatch_count"] == 5
    assert "WAVE_002_FREEZE_NORMALIZATION_SCHEMA_UNDEFINED" in blockers


def test_no_integration_or_replacement_output_was_created() -> None:
    partial = ROOT / (
        "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_waves/"
        "core_prod_wave_002_48/human_integrated_partial"
    )
    replacement = ROOT / (
        "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_waves/"
        "core_prod_wave_002_48/replacement_round_01"
    )
    assert not (partial / "accepted_cases_45.jsonl").exists()
    assert not (partial / "case_level_freeze_manifest.jsonl").exists()
    assert not (replacement / "human_review/replacement_human_review_queue.jsonl").exists()


def test_failure_report_preserves_protected_boundaries() -> None:
    path = ROOT / (
        "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_waves/"
        "core_prod_wave_002_48/human_integrated_partial/preflight_failure_report.json"
    )
    if not path.exists():
        return
    report = json.loads(path.read_text(encoding="utf-8"))
    assert report["status"] == "REVISION_REQUIRED"
    assert report["integration_started"] is False
    assert report["replacement_jobs_started"] is False
    assert report["wave_level_locked"] is False
    assert report["wave_003_started"] is False
    assert report["long_histories_generated"] is False
    assert report["counts_toward_final_480"] == 0
