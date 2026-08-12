from __future__ import annotations

import importlib.util
from collections import Counter, defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "CADMR-Bench/scripts/build_long_v7_microscenario_first_pilot.py"


def load_module():
    spec = importlib.util.spec_from_file_location("build_long_v7_microscenario_first_pilot", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_checksum_bound_v6_and_core_sources_are_exact():
    module = load_module()
    verified = module.verify_sources()
    assert len(verified) == 5
    assert verified[str(module.CORE.relative_to(module.ROOT))] == module.PROTECTED[module.CORE]
    assert verified[str(module.V6_HISTORIES.relative_to(module.ROOT))] == module.PROTECTED[module.V6_HISTORIES]


def test_baseline_reuses_exact_v6_pilot_composition():
    module = load_module()
    histories, cores = module.build_baseline()
    assert len(histories) == 24
    assert all(len(history["sessions"]) == 60 for history in histories)
    assert sum(bool(history.get("counterpart_pair_id")) for history in histories) == 12
    assert Counter(history.get("pair_role") for history in histories if history.get("counterpart_pair_id")) == Counter({"SOURCE": 6, "TARGET": 6})
    assert Counter(core["category"] for core in cores) == Counter({category: 2 for category in module.CATEGORIES})


def test_all_sessions_receive_semantic_contracts_with_strict_local_fact_authority():
    module = load_module()
    histories, _ = module.build_baseline()
    contracts = module.build_semantic_contracts(histories)
    assert len(contracts) == 1440
    assert len({row["record_id"] for row in contracts}) == 1440
    for row in contracts:
        if row["new_local_facts_allowed"]:
            assert row["role_label"] == "IRRELEVANT_NOISE"
            assert row["semantic_effect"] == "NONE"
            assert not row["source_fact_units"]
        else:
            assert row["source_fact_units"]
            assert "No new fact is allowed" in row["authority_boundary"]


def test_global_plans_are_necessity_driven_and_local_facts_expire():
    module = load_module()
    histories, _ = module.build_baseline()
    contracts = module.build_semantic_contracts(histories)
    plans = module.build_global_plans(contracts)
    assert len(plans) == 1440
    counts = Counter(row["message_count"] for row in plans)
    assert set(counts) <= {2, 4, 6}
    assert counts[4] > 0 and counts[6] > 0
    assert len({row["dialogue_function"] for row in plans}) >= 10
    for row in plans:
        releases = {fact["release_turn"] for fact in row["fact_units"]}
        if row["message_count"] == 4:
            assert "USER_2" in releases
            assert row["deletion_test_contract"] != "NOT_APPLICABLE"
        if row["message_count"] == 6:
            assert {"USER_2", "USER_3"} <= releases
            assert row["deletion_test_contract"] != "NOT_APPLICABLE"
        if row["local_fact_policy"].get("scope") == "SESSION_LOCAL":
            assert row["local_fact_policy"]["expires_at"] == "SESSION_END"
            assert row["local_fact_policy"]["persistence"] == "FORBIDDEN"
            assert all(fact["scope"] == "SESSION_LOCAL" and fact["expires_at"] == "SESSION_END" for fact in row["fact_units"])


def test_pair_members_share_message_count_and_dialogue_function_per_position():
    module = load_module()
    histories, _ = module.build_baseline()
    contracts = module.build_semantic_contracts(histories)
    plans = module.build_global_plans(contracts)
    plan_by = {row["record_id"]: row for row in plans}
    groups = defaultdict(list)
    for history in histories:
        if history.get("counterpart_pair_id"):
            groups[history["counterpart_pair_id"]].append(history)
    assert len(groups) == 6
    for members in groups.values():
        assert len(members) == 2
        left, right = members
        for a, b in zip(left["sessions"], right["sessions"]):
            pa = plan_by[module.record_id(left["long_case_uid"], a["session_id"])]
            pb = plan_by[module.record_id(right["long_case_uid"], b["session_id"])]
            assert pa["message_count"] == pb["message_count"]
            assert pa["dialogue_function"] == pb["dialogue_function"]
