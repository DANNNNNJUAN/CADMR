import hashlib
import importlib.util
from collections import Counter
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
BUILDER_PATH = PROJECT_ROOT / "CADMR-Bench" / "scripts" / "build_natural_long_bench.py"
NATURALNESS_PATH = PROJECT_ROOT / "CADMR-Bench" / "scripts" / "naturalness_gate.py"
SCHEMA_PATH = PROJECT_ROOT / "CADMR-Bench" / "scripts" / "schema.py"
DATA_PATH = PROJECT_ROOT / "CADMR-Bench" / "data" / "cadmr_bench_v0_medium.json"
EXPECTED_DATA_SHA256 = "da1732812bd88575994a7429cfbc0fd4f731e0883608ffbb450f0f3efcc4ac5e"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


builder = load_module("cadmr_bench_natural_long_builder", BUILDER_PATH)
naturalness = load_module("cadmr_bench_naturalness_gate", NATURALNESS_PATH)
schema = load_module("cadmr_bench_schema_for_natural_long", SCHEMA_PATH)


def build_default():
    return builder.build_natural_long_cases(
        target_per_category=10,
        min_messages=24,
        max_messages=40,
        seed=42,
        strict=True,
    )


def message_count(case):
    return sum(len(session) for session in case["haystack_session"])


def test_natural_long_outputs_sixty_balanced_cases():
    cases, report = build_default()

    assert len(cases) == 60
    assert report["final_total"] == 60
    assert Counter(case["category"] for case in cases) == {
        "stale_memory": 10,
        "constrained_memory": 10,
        "subject_referent_shift": 10,
        "topic_reentry": 10,
        "goal_shift": 10,
        "compositional_memory": 10,
    }


def test_natural_long_message_counts_are_in_range():
    cases, report = build_default()
    counts = [message_count(case) for case in cases]

    assert min(counts) >= 24
    assert max(counts) <= 40
    assert report["message_count_summary"]["min"] >= 24
    assert report["message_count_summary"]["max"] <= 40


def test_natural_long_passes_schema_quality_and_naturalness():
    cases, report = build_default()

    assert report["schema"]["valid"] is True
    assert report["quality_gate"]["hard_failed_cases"] == 0
    assert report["naturalness_gate"]["hard_failed_cases"] == 0
    assert report["partial"] is False
    for case in cases:
        assert schema.validate_case(case) == []


def test_natural_long_final_user_turn_matches_dim3_query():
    cases, _report = build_default()

    for case in cases:
        final_user = next(
            message["content"]
            for message in reversed(case["haystack_session"][-1])
            if message["role"] == "user"
        )
        assert final_user == case["probing_queries"]["dim3_query"]


def test_naturalness_gate_detects_mechanical_phrase():
    cases, _report = build_default()
    bad_case = cases[0].copy()
    bad_case["haystack_session"] = [[dict(message) for message in session] for session in cases[0]["haystack_session"]]
    bad_case["haystack_session"][0][0]["content"] = "I'm working on prepare a client brief."

    report = naturalness.run_naturalness_gate([bad_case], min_messages=24, max_messages=40)

    assert report["hard_failed_cases"] == 1
    assert "unnatural_phrase" in report["case_details"][0]["hard_fail_reasons"]


def test_frozen_v0_dataset_hash_is_unchanged():
    digest = hashlib.sha256(DATA_PATH.read_bytes()).hexdigest()

    assert digest == EXPECTED_DATA_SHA256
