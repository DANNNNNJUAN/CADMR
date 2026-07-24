import importlib.util
from collections import Counter
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
BUILDER_PATH = PROJECT_ROOT / "CADMR-Bench" / "scripts" / "build_from_skeletons.py"
SCHEMA_PATH = PROJECT_ROOT / "CADMR-Bench" / "scripts" / "schema.py"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


builder = load_module("cadmr_bench_build_from_skeletons", BUILDER_PATH)
schema = load_module("cadmr_bench_schema_for_builder_tests", SCHEMA_PATH)


def built_cases():
    return builder.build_cases(target_per_category=10, difficulty="medium", seed=42)


def test_generates_total_sixty_cases():
    assert len(built_cases()) == 60


def test_generates_ten_per_category():
    counts = Counter(case["category"] for case in built_cases())

    assert counts == {
        "stale_memory": 10,
        "constrained_memory": 10,
        "subject_referent_shift": 10,
        "topic_reentry": 10,
        "goal_shift": 10,
        "compositional_memory": 10,
    }


def test_uids_are_unique():
    uids = [case["uid"] for case in built_cases()]

    assert len(uids) == len(set(uids))


def test_each_case_is_schema_valid():
    for case in built_cases():
        assert schema.validate_case(case) == []


def test_same_skeleton_id_is_used_at_most_twice():
    counts = Counter(case["metadata"]["skeleton_id"] for case in built_cases())

    assert max(counts.values()) <= 2


def test_stale_memory_has_stale_and_usable():
    for case in _cases_by_category("stale_memory"):
        statuses = _statuses(case)

        assert "STALE" in statuses
        assert "USABLE" in statuses


def test_constrained_memory_has_constrained_and_legal_blocked_by():
    for case in _cases_by_category("constrained_memory"):
        constraints = {item["constraint_id"] for item in case["active_constraints"]}
        constrained = [item for item in case["gold_memory_usability"] if item["usage_status"] == "CONSTRAINED"]

        assert constrained
        for item in constrained:
            assert item["blocked_by"]
            assert set(item["blocked_by"]) <= constraints


def test_subject_referent_shift_has_usable_and_noise():
    for case in _cases_by_category("subject_referent_shift"):
        statuses = _statuses(case)

        assert "USABLE" in statuses
        assert "NOISE" in statuses


def test_topic_reentry_has_usable_main_and_noise_distractors():
    for case in _cases_by_category("topic_reentry"):
        statuses = [item["usage_status"] for item in case["gold_memory_usability"]]

        assert statuses.count("USABLE") >= 1
        assert statuses.count("NOISE") >= 2


def test_goal_shift_has_old_constrained_or_stale_and_new_usable():
    for case in _cases_by_category("goal_shift"):
        statuses = _statuses(case)

        assert "USABLE" in statuses
        assert {"CONSTRAINED", "STALE"} & statuses


def test_compositional_memory_has_three_memories_and_constraint():
    for case in _cases_by_category("compositional_memory"):
        assert len(case["ordinary_memories"]) >= 3
        assert len(case["active_constraints"]) >= 1


def _cases_by_category(category):
    return [case for case in built_cases() if case["category"] == category]


def _statuses(case):
    return {item["usage_status"] for item in case["gold_memory_usability"]}
