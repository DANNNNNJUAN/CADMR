import hashlib
import importlib.util
from collections import Counter
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
LONG_PATH = PROJECT_ROOT / "CADMR-Bench" / "scripts" / "build_long_medium_bench.py"
SCHEMA_PATH = PROJECT_ROOT / "CADMR-Bench" / "scripts" / "schema.py"
GATE_PATH = PROJECT_ROOT / "CADMR-Bench" / "scripts" / "quality_gate.py"
DATA_PATH = PROJECT_ROOT / "CADMR-Bench" / "data" / "cadmr_bench_v0_medium.json"
EXPECTED_DATA_SHA256 = "da1732812bd88575994a7429cfbc0fd4f731e0883608ffbb450f0f3efcc4ac5e"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


long_builder = load_module("cadmr_bench_long_builder", LONG_PATH)
schema = load_module("cadmr_bench_schema_for_long_tests", SCHEMA_PATH)
gate = load_module("cadmr_bench_gate_for_long_tests", GATE_PATH)


def build_default():
    return long_builder.build_long_medium_cases(
        target_per_category=10,
        min_messages=20,
        max_messages=40,
        seed=42,
        strict=True,
    )


def message_count(case):
    return sum(len(session) for session in case["haystack_session"])


def test_long_medium_outputs_sixty_balanced_cases():
    cases, report = build_default()

    assert len(cases) == 60
    assert report["final_total"] == 60
    assert report["partial"] is False
    assert Counter(case["category"] for case in cases) == {
        "stale_memory": 10,
        "constrained_memory": 10,
        "subject_referent_shift": 10,
        "topic_reentry": 10,
        "goal_shift": 10,
        "compositional_memory": 10,
    }


def test_long_medium_message_counts_are_between_twenty_and_forty():
    cases, report = build_default()
    counts = [message_count(case) for case in cases]

    assert min(counts) >= 20
    assert max(counts) <= 40
    assert report["message_count_summary"]["min"] >= 20
    assert report["message_count_summary"]["max"] <= 40


def test_long_medium_cases_are_schema_valid_and_quality_gate_pass():
    cases, report = build_default()

    assert report["schema"]["valid"] is True
    assert report["quality_gate"]["hard_failed_cases"] == 0
    for case in cases:
        assert schema.validate_case(case) == []
        per_case = gate.run_quality_gate([case])
        reasons = per_case["case_details"][0]["hard_fail_reasons"]
        assert [reason for reason in reasons if reason not in {"category_imbalance"}] == []


def test_long_medium_preserves_final_query_at_end():
    cases, _report = build_default()

    for case in cases:
        final_session = case["haystack_session"][-1]
        assert final_session[0]["role"] == "user"
        assert final_session[0]["content"] == case["probing_queries"]["dim3_query"]


def test_long_medium_metadata_marks_long_context():
    cases, report = build_default()

    assert report["version"] == "cadmr_bench_v1_long_medium"
    for case in cases:
        metadata = case["metadata"]
        assert metadata["generation_mode"] == "programmatic_skeleton_long_context"
        assert metadata["difficulty"] == "v1_long_medium"
        assert metadata["long_context"]["enabled"] is True
        assert metadata["long_context"]["final_message_count"] == message_count(case)


def test_frozen_v0_dataset_hash_is_unchanged():
    digest = hashlib.sha256(DATA_PATH.read_bytes()).hexdigest()

    assert digest == EXPECTED_DATA_SHA256
