from __future__ import annotations

import importlib.util
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "CADMR-Bench/scripts/build_long_v6_dialogue_planned_pilot.py"


def load_module():
    spec = importlib.util.spec_from_file_location("build_long_v6_dialogue_planned_pilot", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_checksum_bound_sources_and_fail_closed_v5_are_exact():
    module = load_module()
    verified = module.verify_sources()
    assert len(verified) == 5
    assert verified[str(module.CORE.relative_to(module.ROOT))] == module.PROTECTED[module.CORE]


def test_baseline_contains_six_pairs_and_twelve_balanced_unpaired_histories():
    module = load_module()
    histories, cores = module.build_baseline()
    assert len(histories) == 24
    assert all(len(history["sessions"]) == 60 for history in histories)
    assert Counter(core["category"] for core in cores) == Counter({category: 2 for category in module.CATEGORIES})
    assert sum(bool(history.get("counterpart_pair_id")) for history in histories) == 12
    assert sum(history.get("pair_role") == "UNPAIRED" for history in histories) == 12


def test_dialogue_plans_are_necessity_eligible_and_pair_aligned():
    module = load_module()
    histories, _ = module.build_baseline()
    plans = module.build_plans(histories)
    assert len(plans) == 1440
    assert Counter(row["message_count"] for row in plans) == Counter({2: 1152, 4: 240, 6: 48})
    by_history = {}
    for row in plans:
        by_history.setdefault(row["history_uid"], []).append(row)
        if row["message_count"] == 4:
            assert len(row["information_redistribution"]) == 2
        if row["message_count"] == 6:
            assert len(row["information_redistribution"]) == 3
    groups = {}
    for history in histories:
        if history.get("counterpart_pair_id"):
            groups.setdefault(history["counterpart_pair_id"], []).append(history)
    for members in groups.values():
        left, right = members
        assert [row["message_count"] for row in by_history[left["long_case_uid"]]] == [row["message_count"] for row in by_history[right["long_case_uid"]]]


def test_unpaired_target_sessions_reproduce_only_locked_visible_evidence():
    module = load_module()
    histories, cores = module.build_baseline()
    by_uid = {core["case_uid"]: core for core in cores}
    for history in histories:
        if history.get("pair_role") != "UNPAIRED":
            continue
        core = by_uid[history["core_case_uid"]]
        expected = {item["evidence_id"] for item in core["visible_history"]}
        observed = {
            evidence_id
            for session in history["sessions"]
            for evidence_id in session.get("evidence_ids", [])
        }
        assert observed == expected
        assert all(
            session["semantic_effect"] == "NONE" and not session["evidence_ids"]
            for session in history["sessions"]
            if session["role_label"] == "IRRELEVANT_NOISE"
        )
