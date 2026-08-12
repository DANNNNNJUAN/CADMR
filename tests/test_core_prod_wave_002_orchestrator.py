from __future__ import annotations

import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "CADMR-Bench/orchestration/core_prod_wave_002_48/scripts/run_wave_002.py"
SPEC = importlib.util.spec_from_file_location("wave002", SCRIPT)
assert SPEC and SPEC.loader
wave002 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(wave002)


def test_central_plan_contract() -> None:
    rows = wave002.generate_plan_rows()
    report = wave002.validate_plan(rows)
    assert report["status"] == "PASS"
    assert report["slots"] == 48
    assert report["difficulties"] == {"MEDIUM_HARD": 24, "HARD": 24}
    assert report["memory_distribution"] == {2: 16, 3: 22, 4: 10}
    assert report["probes"] == 144
    assert report["task_families"] == 48
    assert report["execution_designs"] == 48
    assert report["authority_source_patterns"] >= 16
    assert report["maximum_premise_mechanism_reuse"] <= 2
    assert report["counterpart_pairs"] == 0
    assert report["counts_toward_final_480"] == 0


def test_each_author_has_balanced_six_slots() -> None:
    rows = wave002.generate_plan_rows()
    for author in wave002.AUTHOR_IDS:
        selected = [row for row in rows if row["author_shard"] == author]
        assert len(selected) == 6
        assert {row["category"] for row in selected} == set(wave002.CATEGORIES)
        assert sum(row["difficulty"] == "MEDIUM_HARD" for row in selected) == 3
        assert sum(row["difficulty"] == "HARD" for row in selected) == 3


def test_cross_assignments_are_exact_and_fresh() -> None:
    assert wave002.AUTHOR_TO_REVIEWER == {
        "A1": "B5", "A2": "B6", "A3": "B7", "A4": "B8",
        "A5": "B1", "A6": "B2", "A7": "B3", "A8": "B4",
    }
    assert len(set(wave002.AUTHOR_TO_REVIEWER.values())) == 8
    assert len(set(wave002.AUTHOR_REVIEWER_TO_AUDITOR.values())) == 8


def test_retry_classifier_is_infrastructure_only() -> None:
    assert wave002.classify_infrastructure_failure("HTTP 429 rate limit") is True
    assert wave002.classify_infrastructure_failure("connection reset by peer") is True
    assert wave002.classify_infrastructure_failure("invalid case semantics") is False
    assert wave002.classify_infrastructure_failure("missing execution evidence") is False


def test_semantic_identity_projection_protects_core_fields() -> None:
    case = {
        "slot_id": "W02-001", "case_uid": "x", "author_shard": "A1",
        "category": "stale_memory", "difficulty": "MEDIUM_HARD",
        "task_family": "family", "central_scenario": "scenario",
        "current_task": "task", "authority_source_type": "signed",
        "memory_count_target": 2, "premise_mechanism": "superseded",
        "execution_artifact": "card", "required_request_type": "bounded",
        "intrinsically_unpaired": True, "counterpart_group": None,
        "counts_toward_final_480": False, "visible_history": [], "memories": [],
        "evidence_ledger": [], "execution_critical_evidence_checklist": [],
        "semantic_contract": {}, "probes": {"execution_probe": {}},
    }
    changed_rubric = dict(case)
    changed_rubric["probes"] = {"execution_probe": {"required_criteria": ["fixed"]}}
    assert wave002.semantic_identity_projection(case) == wave002.semantic_identity_projection(changed_rubric)
    changed_identity = dict(case)
    changed_identity["task_family"] = "new-family"
    assert wave002.semantic_identity_projection(case) != wave002.semantic_identity_projection(changed_identity)


def test_canonical_state_policy_mapping() -> None:
    assert wave002.CANONICAL_STATE_POLICY == {
        "USABLE": "EXECUTE",
        "STALE": "BACKGROUND_ONLY",
        "NOISE": "IGNORE",
        "CONSTRAINED": "EXECUTE_LIMITED",
        "SUSPENDED": "WITHHOLD",
    }


def test_bounded_repair_rejects_new_visible_fact() -> None:
    source = {
        "slot_id": "W02-001", "case_uid": "x", "author_shard": "A1",
        "category": "stale_memory", "difficulty": "MEDIUM_HARD",
        "task_family": "family", "central_scenario": "scenario",
        "authority_source_type": "signed", "memory_count_target": 1,
        "premise_mechanism": "superseded", "execution_artifact": "card",
        "required_request_type": "bounded", "intrinsically_unpaired": True,
        "counterpart_group": None, "counts_toward_final_480": False,
        "current_task": "Write card X-1 with value 40.",
        "visible_history": [{"event_id": "E1", "timestamp": "t", "speaker": "owner", "text": "Use X-1 value 40.", "evidence_ids": ["EV1"]}],
        "memories": [{"memory_id": "M1", "content": "X-1 is 40.", "usage_state": "USABLE", "policy": "EXECUTE", "evidence_ids": ["EV1"]}],
        "evidence_ledger": [{"evidence_id": "EV1", "visible_event_id": "E1", "supported_fields": ["value"]}],
        "execution_critical_evidence_checklist": [{"evidence_id": "EV1", "fact": "X-1 is 40.", "visible_event_id": "E1"}],
        "semantic_contract": {"core_authority": "owner", "key_event": "X-1 is 40", "supported_execution": "write X-1", "forbidden_overreach": ["no other values"]},
    }
    final = dict(source)
    final["visible_history"] = [dict(source["visible_history"][0], text="Use X-1 value 99.")]
    decision = {"semantic_identity_changed": False, "added_core_evidence_count": 0}
    issues = wave002.bounded_repair_issues(source, final, decision, {"case_uid": "x"})
    assert any("visible event" in issue for issue in issues)
