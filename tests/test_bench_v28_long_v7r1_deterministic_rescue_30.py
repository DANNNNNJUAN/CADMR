from __future__ import annotations

import importlib.util
from collections import Counter, defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "CADMR-Bench/scripts/build_long_v7r1_deterministic_rescue_30.py"
SPEC = importlib.util.spec_from_file_location("v7r1_rescue", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def rescue_rows():
    inputs = MODULE.load_inputs()
    plans = {row["record_id"]: row for row in inputs["plans"]}
    surfaces, census = MODULE.build_surface_census(plans, inputs["candidates"])
    rows = MODULE.classify(
        inputs["plans"], inputs["histories"], inputs["candidates"],
        inputs["reviews"], surfaces, inputs["old_selected"],
    )
    return inputs, rows, census


def test_checksum_bound_v7_authority_is_verified():
    authority = MODULE.verify_source()
    assert authority["manifest.yaml"] == MODULE.SOURCE_HASHES["manifest.yaml"]
    assert authority["reviewer_reports.jsonl"] == MODULE.SOURCE_HASHES["reviewer_reports.jsonl"]


def test_rescue_rescores_every_session_without_model_calls():
    _, rows, _ = rescue_rows()
    assert len(rows) == 1440
    assert len({row["record_id"] for row in rows}) == 1440
    assert set(row["rescue_classification"] for row in rows) <= {
        "KEEP", "COLLAPSE", "LOCAL_REPAIR", "REGENERATE"
    }


def test_surface_census_counts_distinct_scenarios():
    _, _, census = rescue_rows()
    assert census["method"] == "COUNT_DISTINCT_SCENARIO_IDS_EXCLUDING_SIBLING_CANDIDATE_MULTIPLICITY"
    assert census["unique_openings"] > 0
    assert census["unique_skeletons"] > 0


def test_pair_units_receive_atomic_classification_and_author():
    _, rows, _ = rescue_rows()
    groups = defaultdict(list)
    for row in rows:
        if row["atomic_unit_size"] == 2:
            groups[row["atomic_unit"]].append(row)
    assert groups
    for members in groups.values():
        assert len(members) == 2
        assert len({row["rescue_classification"] for row in members}) == 1
        assert len({row["selected_author_id"] for row in members}) == 1


def test_diagnostic_set_has_exactly_30_pending_keep_records():
    inputs, rows, _ = rescue_rows()
    cards = MODULE.select_diagnostic_30(rows, inputs["histories"])
    assert len(cards) == 30
    assert Counter(row["human_decision"] for row in cards) == {"PENDING": 30}
    assert {row["rescue_classification"] for row in cards} == {"KEEP"}
    assert all(row["new_dialogue_generated"] is False for row in cards)
    assert set(Counter(row["category_id"] for row in cards).values()) == {5}
    assert Counter(row["planned_message_count"] for row in cards) == {2: 15, 4: 7, 6: 8}
    assert sum(row["atomic_unit_size"] == 2 for row in cards) == 10
