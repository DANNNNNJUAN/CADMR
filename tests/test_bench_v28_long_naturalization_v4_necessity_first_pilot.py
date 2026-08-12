from __future__ import annotations

import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "CADMR-Bench/scripts/build_long_v4_necessity_first_pilot.py"


def load_runner():
    spec = importlib.util.spec_from_file_location("long_v4_necessity_first", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_authority_hashes_and_v3_pending_queue_are_exact():
    runner = load_runner()
    result = runner.verify_sources()
    assert result["verified_hashes"][str(runner.V3.relative_to(runner.ROOT))] == runner.PROTECTED[runner.V3]
    assert result["verified_hashes"][str(runner.V3_REVIEW.relative_to(runner.ROOT))] == runner.PROTECTED[runner.V3_REVIEW]
    assert result["owner_review_findings"]["REJECT_PATTERN"] == 18
    assert result["owner_review_findings"]["generator_wide_issue_detected"] is True


def test_prepare_records_reconsiders_exactly_174_and_defaults_to_two_messages():
    runner = load_runner()
    v3 = runner.load_jsonl(runner.V3)
    target, records = runner.prepare_records(v3)
    assert len(records) == 174
    assert all(len(record["baseline_two_message_dialogue"]) == 2 for record in records)
    assert all(len(session["messages"]) == 2 for history in target for session in history["sessions"])


def test_only_authorized_passing_dialogue_correction_is_applied():
    runner = load_runner()
    v3 = runner.load_jsonl(runner.V3)
    target, _ = runner.prepare_records(v3)
    text = "\n".join(message["content"] for history in target for session in history["sessions"] for message in session["messages"])
    assert runner.OLD_GRAMMAR not in text
    assert text.count(runner.NEW_GRAMMAR) == 1
    assert " easy to revis?" not in text


def test_dual_reviewer_consensus_is_required_for_expansion():
    runner = load_runner()
    v3 = runner.load_jsonl(runner.V3)
    target, records = runner.prepare_records(v3)
    decisions = {}
    for record in records:
        decisions[record["record_id"]] = {
            "N1": {"decision": "EXPANSION_NECESSARY", "ambiguity_present_before_expansion": "possible", "clarification_dependency": "referent", "counterfactual_deletion_result": "ambiguous"},
            "N2": {"decision": "COLLAPSE_TO_TWO_MESSAGES", "ambiguity_present_before_expansion": "none", "clarification_dependency": "NONE", "counterfactual_deletion_result": "clear"},
        }
    _, collapsed, surviving, necessity = runner.compile_target(target, records, decisions)
    assert len(collapsed) == 174
    assert not surviving
    assert all(row["expansion_required"] is False for row in necessity)
