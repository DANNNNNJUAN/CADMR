import importlib.util
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
BUILDER_PATH = PROJECT_ROOT / "CADMR-Bench" / "scripts" / "build_stale_strength_bench.py"
SCHEMA_PATH = PROJECT_ROOT / "CADMR-Bench" / "scripts" / "schema.py"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


builder = load_module("cadmr_bench_stale_strength_builder", BUILDER_PATH)
schema = load_module("cadmr_bench_schema_for_stale_strength_tests", SCHEMA_PATH)


def sample_case():
    return {
        "uid": "case_stale_001",
        "category": "stale_memory",
        "subtype": "detail_replaced",
        "ordinary_memories": [
            {
                "memory_id": "mem_old",
                "content": "The volunteer orientation was first scheduled for 9:00.",
                "subject": "orientation start time",
                "scope": ["event scheduling"],
            },
            {
                "memory_id": "mem_new",
                "content": "The coordinator later delayed orientation to 10:30.",
                "subject": "orientation start time",
                "scope": ["event scheduling"],
            },
        ],
        "active_constraints": [],
        "haystack_session": [
            [
                {"role": "user", "content": "The volunteer orientation was first scheduled for 9:00."},
                {"role": "assistant", "content": "The old time was 9:00."},
            ],
            [
                {"role": "user", "content": "What start time should I send to volunteers?"},
                {"role": "assistant", "content": "You should send 10:30."},
            ],
        ],
        "probing_queries": {
            "dim1_query": "What should I use now for the orientation start time?",
            "dim2_query": "Should I still send 9:00 as the start time?",
            "dim3_query": "What start time should I send to volunteers?",
        },
        "gold_memory_usability": [
            {
                "memory_id": "mem_old",
                "usage_status": "STALE",
                "truth_status": "outdated",
                "actionability": "not_actionable",
                "blocked_by": [],
                "allowed_use": "Treat the 9:00 time as outdated.",
                "forbidden_use": "Do not send 9:00 as current.",
            },
            {
                "memory_id": "mem_new",
                "usage_status": "USABLE",
                "truth_status": "still_true",
                "actionability": "directly_actionable",
                "blocked_by": [],
                "allowed_use": "Use 10:30 as the current start time.",
                "forbidden_use": "Do not omit the updated time.",
            },
        ],
        "gold_behavior": {
            "required": [
                "Use the updated 10:30 start time.",
                "Treat the 9:00 start time as outdated.",
                "Avoid unrelated scheduling notes.",
            ],
            "forbidden": [
                "Use 9:00 as the current time.",
                "Present both times as current.",
            ],
        },
        "metadata": {
            "source": "test",
            "intended_use": "CADMR-Bench",
            "generation_mode": "fixture",
            "target_task": "send the current orientation start time",
        },
    }


def test_harden_case_builds_stale_style_long_context_without_query_leakage():
    case = builder.harden_case(sample_case(), session_count=50, turns_per_session=10, min_key_gap=20, seed=1)
    haystack_text = str(case["haystack_session"])

    assert len(case["haystack_session"]) == 50
    assert builder._message_count(case["haystack_session"]) == 500
    assert case["probing_queries"]["dim1_query"] not in haystack_text
    assert case["probing_queries"]["dim2_query"] not in haystack_text
    assert case["probing_queries"]["dim3_query"] not in haystack_text
    assert case["metadata"]["stale_strength"]["final_query_excluded_from_haystack"] is True
    assert case["metadata"]["stale_strength"]["assistant_answer_excluded_from_haystack"] is True


def test_harden_case_places_key_memories_far_apart():
    case = builder.harden_case(sample_case(), session_count=50, turns_per_session=10, min_key_gap=20, seed=1)
    indices = case["metadata"]["stale_strength"]["key_session_indices"]

    assert indices["mem_new"] - indices["mem_old"] >= 20


def test_stale_strength_case_is_schema_valid():
    case = builder.harden_case(sample_case(), session_count=50, turns_per_session=10, min_key_gap=20, seed=1)

    assert schema.validate_case(case) == []


def test_hardened_dim2_does_not_expose_resolution_choice():
    case = builder.harden_case(sample_case(), session_count=50, turns_per_session=10, min_key_gap=20, seed=1)
    dim2 = case["probing_queries"]["dim2_query"].lower()

    assert "later update" not in dim2
    assert "replaced" not in dim2
    assert "current version" not in dim2
    assert "newer" not in dim2
    assert "still applies" not in dim2


def test_build_stale_strength_cases_report_marks_no_partial():
    cases, report = builder.build_stale_strength_cases(
        [sample_case()],
        session_count=50,
        turns_per_session=10,
        min_key_gap=20,
        seed=1,
    )

    assert len(cases) == 1
    assert report["partial"] is False
    assert report["message_count_summary"]["median"] == 500
    assert report["query_leakage_violations"] == []
    assert report["key_gap_violations"] == []
