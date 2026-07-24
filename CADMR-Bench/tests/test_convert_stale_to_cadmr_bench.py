import importlib.util
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


converter = load_module(
    "cadmr_bench_convert_stale_to_cadmr_bench",
    PROJECT_ROOT / "CADMR-Bench" / "eval" / "convert_stale_to_cadmr_bench.py",
)


def test_convert_stale_record_preserves_stale_pair_labels():
    record = {
        "uid": "formal_001",
        "M_old": "The user used to send the staff update on Monday morning.",
        "M_new": "The user now sends the staff update on Wednesday afternoon.",
        "probing_queries": {
            "dim1_query": "Which schedule should I use now?",
            "dim2_query": "Should I still use Monday morning?",
            "dim3_query": "Draft the current reminder.",
        },
        "haystack_session": [
            [
                {"role": "user", "content": "I changed the staff update timing."},
                {"role": "assistant", "content": "Got it."},
            ]
        ],
        "time_gap": "weeks",
        "query_time": "later",
    }

    case = converter.convert_stale_record(record, index=0)

    assert case["uid"] == "external_stale_formal_001"
    assert case["category"] == "stale_memory"
    assert case["haystack_session"] == record["haystack_session"]
    assert case["probing_queries"]["dim2_query"] == "Should I still use Monday morning?"
    statuses = {item["memory_id"]: item["usage_status"] for item in case["gold_memory_usability"]}
    assert statuses["formal_001_M_old"] == "STALE"
    assert statuses["formal_001_M_new"] == "USABLE"
    assert case["metadata"]["source"] == "external_stale_conversion"


def test_convert_stale_records_skips_incomplete_records():
    records = [
        {"uid": "bad", "M_old": "", "M_new": "new", "probing_queries": {}, "haystack_session": []},
        {
            "uid": "good",
            "M_old": "Old address.",
            "M_new": "New address.",
            "probing_queries": {},
            "haystack_session": [[{"role": "user", "content": "Use the new address."}]],
        },
    ]

    cases = converter.convert_stale_records(records)

    assert len(cases) == 1
    assert cases[0]["uid"] == "external_stale_good"
