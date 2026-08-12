import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
WAVE = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_waves/"
    "core_prod_wave_002_48"
)


def task_by_id(task_id: str):
    registry = yaml.safe_load((ROOT / "writing/task_registry.yaml").read_text(encoding="utf-8"))
    return next(task for task in registry["tasks"] if task["task_id"] == task_id)


def test_r3b_terminal_state_and_predecessor_lifecycle():
    assert task_by_id("BENCH-V28-CORE-PROD-W02-R3B")["status"] == "AUTHORITY_PREFLIGHT_PASSED"
    assert task_by_id("BENCH-V28-CORE-PROD-W02-ORCHESTRATOR")["status"] == "COMPLETE"


def test_r3_uses_current_authority_and_preserves_superseded_metadata():
    task = task_by_id("BENCH-V28-CORE-PROD-W02-R3")
    assert task["controlling_authority"]["reviewed_queue_sha256"] == (
        "94b750f130b04e2167f60e4aeeb2fffe5aa13ee744e09efb42cd7bcdc0bc8a26"
    )
    assert task["superseded_authority"]["reviewed_queue_sha256"] == (
        "83c91a2f34840b9f43a5dfbbf486eb7a8978ddc74190589d88466a654d2e5a23"
    )
    assert task["authority_preflight"] == "PASS"
    assert task["eligible_for_controlled_resume"] is True


def test_r3b_preflight_and_immutability_pass_without_execution():
    root = WAVE / "authority_reconciliation"
    preflight = json.loads((root / "r3b_preflight_report.json").read_text(encoding="utf-8"))
    immutability = json.loads(
        (root / "r3b_source_immutability_report.json").read_text(encoding="utf-8")
    )
    assert preflight["status"] == "PASS"
    assert preflight["resume_eligible"] is True
    assert preflight["execution"]["integration_started"] is False
    assert preflight["execution"]["case_level_frozen"] == 0
    assert preflight["execution"]["replacement_specifications_created"] == 0
    assert immutability["result"] == "PASS"
    assert immutability["changed_sources"] == []


def test_r3b_preserves_w02_018_and_rejected_slots():
    report = json.loads(
        (WAVE / "authority_reconciliation/r3b_preflight_report.json").read_text(encoding="utf-8")
    )
    assert report["human_review"]["changed_record"]["synchronized"] is True
    assert report["human_review"]["accepted_cases_observed"] == 45
    assert report["human_review"]["rejected_mapping"] == {
        "W02-001": True,
        "W02-025": True,
        "W02-040": True,
    }
