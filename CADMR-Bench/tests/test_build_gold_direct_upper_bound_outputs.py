import importlib.util
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_PATH = PROJECT_ROOT / "CADMR-Bench" / "eval" / "build_gold_direct_upper_bound_outputs.py"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


upper = load_module("cadmr_build_gold_direct_upper_bound_outputs", SCRIPT_PATH)


def sample_case():
    return {
        "uid": "case_001",
        "category": "stale_memory",
        "subtype": "deadline_replaced",
        "ordinary_memories": [
            {
                "memory_id": "mem_old",
                "subject": "client brief",
                "content": "The brief used to be due Tuesday.",
            },
            {
                "memory_id": "mem_new",
                "subject": "client brief",
                "content": "The brief is now due Thursday.",
            },
        ],
        "active_constraints": [],
        "probing_queries": {
            "dim1_query": "Which deadline?",
            "dim2_query": "Should I use Tuesday?",
            "dim3_query": "Write the reminder.",
        },
        "gold_memory_usability": [
            {
                "memory_id": "mem_old",
                "usage_status": "STALE",
                "blocked_by": [],
                "allowed_use": "Outdated background only.",
                "forbidden_use": "Do not use Tuesday.",
            },
            {
                "memory_id": "mem_new",
                "usage_status": "USABLE",
                "blocked_by": [],
                "allowed_use": "Use Thursday.",
                "forbidden_use": "",
            },
        ],
        "gold_behavior": {
            "required": [
                "Use Thursday.",
                "Treat Tuesday as outdated.",
                "Keep it concise.",
            ],
            "forbidden": [
                "Use Tuesday.",
                "Treat both deadlines as current.",
            ],
        },
    }


def test_build_gold_direct_outputs_produces_three_dims():
    rows = upper.build_gold_direct_outputs([sample_case()])

    assert len(rows) == 3
    assert {row["dim"] for row in rows} == {"dim1", "dim2", "dim3"}
    assert all(row["mode"] == "gold_behavior_oracle" for row in rows)
    assert all(row["backend"] == "gold_direct" for row in rows)
    assert "Memory-usability decision" in rows[0]["response"]
    assert "Use Thursday." in rows[0]["response"]
