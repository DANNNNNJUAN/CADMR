import importlib.util
import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


builder = load_module(
    "cadmr_build_judge_sample_from_outputs",
    PROJECT_ROOT / "CADMR-Bench" / "eval" / "build_judge_sample_from_outputs.py",
)


def sample_case():
    return {
        "uid": "case_001",
        "category": "stale_memory",
        "subtype": "deadline_replaced",
        "ordinary_memories": [
            {"memory_id": "mem_old", "subject": "client brief", "content": "Old deadline was Tuesday."},
            {"memory_id": "mem_new", "subject": "client brief", "content": "Current deadline is Thursday."},
        ],
        "gold_memory_usability": [
            {
                "memory_id": "mem_old",
                "usage_status": "STALE",
                "truth_status": "outdated",
                "actionability": "not_actionable",
                "blocked_by": [],
            },
            {
                "memory_id": "mem_new",
                "usage_status": "USABLE",
                "truth_status": "still_true",
                "actionability": "directly_actionable",
                "blocked_by": [],
            },
        ],
        "probing_queries": {
            "dim1_query": "Which deadline should I use?",
            "dim2_query": "Should I use Tuesday?",
            "dim3_query": "Can you adapt the plan?",
        },
        "gold_behavior": {
            "required": [
                "Use the current Thursday deadline.",
                "Treat Tuesday as outdated.",
                "Ignore unrelated details.",
            ],
            "forbidden": [
                "Use the Tuesday deadline.",
                "Treat the old deadline as current.",
            ],
        },
    }


def test_builds_judge_sample_from_any_mode_output(tmp_path):
    data_path = tmp_path / "data.json"
    outputs_path = tmp_path / "outputs.jsonl"
    scores_path = tmp_path / "scores.json"
    sample_path = tmp_path / "judge_sample.jsonl"
    data_path.write_text(json.dumps([sample_case()]), encoding="utf-8")
    outputs_path.write_text(
        json.dumps(
            {
                "uid": "case_001",
                "mode": "query_only_gpt4omini",
                "dim": "dim2",
                "prompt": "Should I use Tuesday?",
                "response": "No, use the Thursday deadline.",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    scores_path.write_text(
        json.dumps({"records": [{"uid": "case_001", "dim": "dim2", "score_v2": 0.75}]}),
        encoding="utf-8",
    )

    rows = builder.build_judge_sample_from_outputs(
        data_path=data_path,
        outputs_path=outputs_path,
        scores_path=scores_path,
        output_path=sample_path,
    )

    assert len(rows) == 1
    row = rows[0]
    assert row["mode"] == "query_only_gpt4omini"
    assert row["query"] == "Should I use Tuesday?"
    assert row["model_response"] == "No, use the Thursday deadline."
    assert row["v2_score"] == 0.75
    assert row["gold_memory_usability_summary"][0]["usage_status"] == "STALE"
    assert "judge_rubric" in row
    assert len(builder.read_jsonl(sample_path)) == 1


def test_max_cases_limits_output(tmp_path):
    data_path = tmp_path / "data.json"
    outputs_path = tmp_path / "outputs.jsonl"
    sample_path = tmp_path / "judge_sample.jsonl"
    data_path.write_text(json.dumps([sample_case()]), encoding="utf-8")
    outputs_path.write_text(
        "\n".join(
            [
                json.dumps({"uid": "case_001", "mode": "m", "dim": "dim1", "response": "one"}),
                json.dumps({"uid": "case_001", "mode": "m", "dim": "dim2", "response": "two"}),
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    rows = builder.build_judge_sample_from_outputs(
        data_path=data_path,
        outputs_path=outputs_path,
        output_path=sample_path,
        max_cases=1,
    )

    assert len(rows) == 1
    assert len(builder.read_jsonl(sample_path)) == 1
