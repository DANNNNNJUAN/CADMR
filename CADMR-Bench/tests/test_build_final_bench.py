import importlib.util
from collections import Counter
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
FINAL_PATH = PROJECT_ROOT / "CADMR-Bench" / "scripts" / "build_final_bench.py"
SCHEMA_PATH = PROJECT_ROOT / "CADMR-Bench" / "scripts" / "schema.py"
GATE_PATH = PROJECT_ROOT / "CADMR-Bench" / "scripts" / "quality_gate.py"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


final_builder = load_module("cadmr_bench_final_builder", FINAL_PATH)
schema = load_module("cadmr_bench_schema_for_final_tests", SCHEMA_PATH)
gate = load_module("cadmr_bench_gate_for_final_tests", GATE_PATH)


def build_default():
    return final_builder.build_final_cases(
        target_per_category=10,
        difficulty="medium",
        max_per_skeleton=2,
        max_attempts_per_category=50,
        seed=42,
        strict=True,
    )


def test_final_outputs_sixty_cases():
    cases, report = build_default()

    assert len(cases) == 60
    assert report["final_total"] == 60
    assert report["partial"] is False


def test_final_outputs_ten_per_category():
    cases, report = build_default()

    assert Counter(case["category"] for case in cases) == {
        "stale_memory": 10,
        "constrained_memory": 10,
        "subject_referent_shift": 10,
        "topic_reentry": 10,
        "goal_shift": 10,
        "compositional_memory": 10,
    }
    assert set(report["final_category_counts"].values()) == {10}


def test_uids_are_unique():
    cases, _report = build_default()
    uids = [case["uid"] for case in cases]

    assert len(uids) == len(set(uids))


def test_same_skeleton_id_not_over_two():
    cases, report = build_default()
    counts = Counter(case["metadata"]["skeleton_id"] for case in cases)

    assert max(counts.values()) <= 2
    assert max(report["accepted_by_skeleton_id"].values()) <= 2


def test_each_case_schema_valid():
    cases, _report = build_default()

    for case in cases:
        assert schema.validate_case(case) == []


def test_each_case_quality_gate_hard_pass():
    cases, _report = build_default()

    for case in cases:
        report = gate.run_quality_gate([case])
        reasons = report["case_details"][0]["hard_fail_reasons"]
        assert [reason for reason in reasons if reason not in {"category_imbalance"}] == []


def test_single_failure_does_not_prevent_other_cases_from_being_saved(monkeypatch):
    original = final_builder.naturalize_surfaces.naturalize_case
    calls = {"count": 0}

    def sometimes_bad(case, *args, **kwargs):
        calls["count"] += 1
        output = original(case, *args, **kwargs)
        if calls["count"] == 1:
            output["haystack_session"][0][0]["content"] = "Please use mem_bad in this answer."
            output.setdefault("metadata", {})["quality_gate"] = {
                "status": "failed",
                "failed_rules": ["memory_id_surface_leakage"],
                "rewrite_attempts": 1,
            }
        return output

    monkeypatch.setattr(final_builder.naturalize_surfaces, "naturalize_case", sometimes_bad)

    cases, report = final_builder.build_final_cases(
        target_per_category=1,
        max_per_skeleton=2,
        max_attempts_per_category=5,
        seed=42,
    )

    assert len(cases) == 6
    assert report["rejected_reasons"]["memory_id_surface_leakage"] >= 1
    assert report["accepted_by_category"]["stale_memory"] == 1


def test_when_one_category_is_short_only_that_category_keeps_attempting(monkeypatch):
    original = final_builder._acceptance_result

    def reject_stale_only(case):
        if case["category"] == "stale_memory":
            return False, ["forced_stale_reject"], []
        return original(case)

    monkeypatch.setattr(final_builder, "_acceptance_result", reject_stale_only)

    cases, report = final_builder.build_final_cases(
        target_per_category=1,
        max_per_skeleton=2,
        max_attempts_per_category=3,
        seed=42,
    )

    counts = Counter(case["category"] for case in cases)
    assert counts.get("stale_memory", 0) == 0
    assert all(counts[category] == 1 for category in final_builder.CATEGORY_ORDER if category != "stale_memory")
    assert report["attempts_by_category"]["stale_memory"] == 3
    assert all(report["attempts_by_category"][category] == 1 for category in final_builder.CATEGORY_ORDER if category != "stale_memory")


def test_max_attempts_partial_report(monkeypatch):
    def reject_all(case):
        return False, ["forced_reject"], []

    monkeypatch.setattr(final_builder, "_acceptance_result", reject_all)

    cases, report = final_builder.build_final_cases(
        target_per_category=1,
        max_per_skeleton=2,
        max_attempts_per_category=2,
        seed=42,
    )

    assert cases == []
    assert report["partial"] is True
    assert report["final_total"] == 0
    assert set(report["attempts_by_category"].values()) == {2}
    assert report["rejected_reasons"]["forced_reject"] == 12
