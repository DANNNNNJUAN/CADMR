import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "CADMR-Bench/scripts/preflight_v28_core_prod_w02_r3.py"
SPEC = importlib.util.spec_from_file_location("w02_r3_preflight", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


def test_preflight_accepts_owner_selected_authority():
    report = MODULE.build_report(ROOT)
    assert report["status"] == "PASS"
    assert report["next_task_status"] == "IN_PROGRESS"
    assert report["resume_eligible"] is True
    assert report["authority"]["direct_hash_checks"]["human_review_queue.reviewed.jsonl"]["matches"] is True


def test_preflight_records_current_decision_counts():
    report = MODULE.build_report(ROOT)
    assert report["human_review"]["reviewed_candidates"] == 47
    assert report["human_review"]["pending"] == 0
    assert report["human_review"]["decision_counts"] == report["human_review"]["expected_decision_counts"]


def test_preflight_preserves_rejected_slot_mapping():
    report = MODULE.build_report(ROOT)
    assert report["human_review"]["rejected_mapping"] == {
        "W02-001": True,
        "W02-025": True,
        "W02-040": True,
    }


def test_preflight_starts_no_integration_or_replacement_job():
    execution = MODULE.build_report(ROOT)["execution"]
    assert execution["integration_started"] is False
    assert execution["case_level_frozen"] == 0
    assert execution["replacement_specifications_created"] == 0
    assert all(execution[job] == "NOT_STARTED" for job in (
        "RA1", "RA2", "RA3", "RB1", "RB2", "RB3",
        "RC1", "RC2", "RC3", "RM1",
    ))


def test_preflight_records_completed_predecessor_lifecycle():
    dependencies = MODULE.build_report(ROOT)["dependencies"]
    assert dependencies["orchestrator_registry_status"] == "COMPLETE"
    assert dependencies["orchestrator_process_status"] == "HUMAN_REVIEW_QUEUE_READY"


def test_preflight_verifies_w02_018_corrected_value_is_synchronized():
    changed = MODULE.build_report(ROOT)["human_review"]["changed_record"]
    assert changed["case_uid"] == "coreprod_w02_scaffold_permit_018"
    assert changed["decision"] == "CORRECT_AND_CONFIRM"
    assert changed["synchronized"] is True
