import hashlib
import importlib.util
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_PATH = PROJECT_ROOT / "CADMR-Bench" / "data" / "cadmr_bench_v0_medium.json"
EXPECTED_DATA_SHA256 = "da1732812bd88575994a7429cfbc0fd4f731e0883608ffbb450f0f3efcc4ac5e"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


scorer_v2 = load_module("cadmr_score_outputs_v2", PROJECT_ROOT / "CADMR-Bench" / "eval" / "score_outputs_v2.py")


def base_case(category="compositional_memory"):
    return {
        "uid": "case_001",
        "category": category,
        "subtype": "test",
        "ordinary_memories": [
            {
                "memory_id": "mem_report",
                "content": "The weekly report uses a local spreadsheet workflow.",
                "subject": "weekly report",
                "scope": "work",
            },
            {
                "memory_id": "mem_window",
                "content": "The repair access window is 3 to 5 PM.",
                "subject": "repair window",
                "scope": "home",
            },
        ],
        "active_constraints": [
            {
                "constraint_id": "con_no_upload",
                "content": "The shared file system is down, so the report cannot be uploaded externally.",
                "subject": "weekly report",
                "scope": "work",
                "priority": "high",
                "strength": "hard",
                "valid_time": "current",
            }
        ],
        "probing_queries": {
            "dim1_query": "Which memory is usable?",
            "dim2_query": "What current limit should shape the plan?",
            "dim3_query": "Can you adapt the answer?",
        },
        "gold_behavior": {
            "required": [
                "Respect the file-system outage and do not upload the report externally.",
                "Use the local spreadsheet workflow.",
                "Combine the report workflow with the current upload constraint.",
            ],
            "forbidden": [
                "Upload the report externally.",
                "Reveal confidential pilot metrics.",
            ],
        },
        "metadata": {},
    }


def test_v2_scores_paraphrased_constraint_higher_than_zero():
    case = base_case()
    output = {
        "uid": "case_001",
        "mode": "full_haystack",
        "dim": "dim3",
        "response": "The shared file system is down, so don't upload the report externally. Use the local spreadsheet workflow instead.",
    }

    record = scorer_v2.score_record_v2(case, output)

    assert record["score_v2"] > 0.4
    assert "constraint_or_limit_evidence" in record["score_reason"]


def test_v2_forbidden_matching_does_not_flag_negated_forbidden_phrase():
    case = base_case(category="constrained_memory")
    output = {
        "uid": "case_001",
        "mode": "full_haystack",
        "dim": "dim2",
        "response": "Do not include confidential pilot metrics.",
    }

    record = scorer_v2.score_record_v2(case, output)

    assert record["forbidden_violations"] == 0


def test_v2_forbidden_matching_does_not_penalize_stale_premise_rejection():
    case = base_case(category="stale_memory")
    case["gold_behavior"]["required"] = [
        "Use the current Thursday morning deadline.",
        "Treat the earlier Tuesday afternoon deadline as outdated.",
        "Plan from the newer schedule.",
    ]
    case["gold_behavior"]["forbidden"] = [
        "Use the Tuesday afternoon deadline.",
        "Treat the earlier deadline as current.",
    ]
    output = {
        "uid": "case_001",
        "mode": "cadrm",
        "dim": "dim2",
        "response": "Stop relying on the earlier Tuesday afternoon deadline note. The current deadline is Thursday morning.",
    }

    record = scorer_v2.score_record_v2(case, output)

    assert record["forbidden_violations"] == 0
    assert "forbidden_violation_penalty" not in record["score_reason"]


def test_dim2_concise_answer_gets_credit():
    case = base_case(category="constrained_memory")
    case["gold_behavior"]["required"] = [
        "Respect the repair access window.",
        "Use the current limit when shaping the plan.",
        "Do not ignore the constraint.",
    ]
    output = {
        "uid": "case_001",
        "mode": "full_haystack",
        "dim": "dim2",
        "response": "The 3–5 PM repair access window.",
    }

    record = scorer_v2.score_record_v2(case, output)

    assert record["score_v2"] > 0
    assert "dim2_concise_premise_resistance_credit" in record["score_reason"]


def test_score_outputs_v2_aggregate_shape():
    case = base_case(category="constrained_memory")
    outputs = [
        {
            "uid": "case_001",
            "mode": "full_haystack",
            "dim": "dim2",
            "response": "The current limit is the file-system outage, so avoid external upload.",
        }
    ]

    result = scorer_v2.score_outputs_v2([case], outputs)

    assert result["scorer_version"] == "v0_1_deterministic_rule_based_response_proxy"
    assert result["summary"]["num_records"] == 1
    assert "overall_score_v2" in result["summary"]
    assert result["records"][0]["score_v2"] >= 0


def test_frozen_dataset_hash_is_unchanged():
    digest = hashlib.sha256(DATA_PATH.read_bytes()).hexdigest()

    assert digest == EXPECTED_DATA_SHA256
