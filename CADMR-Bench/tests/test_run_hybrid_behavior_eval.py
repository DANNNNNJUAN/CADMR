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


hybrid = load_module(
    "cadmr_run_hybrid_behavior_eval",
    PROJECT_ROOT / "CADMR-Bench" / "eval" / "run_hybrid_behavior_eval.py",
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
        "active_constraints": [],
        "probing_queries": {
            "dim1_query": "Which deadline should I use?",
            "dim2_query": "Should I use Tuesday?",
            "dim3_query": "Can you adapt the plan?",
        },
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


def write_jsonl(path, rows):
    path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")


def test_hybrid_eval_scores_and_builds_first_screen_judge_sample(tmp_path):
    data_path = tmp_path / "data.json"
    outputs_path = tmp_path / "outputs.jsonl"
    score_path = tmp_path / "scores.json"
    sample_path = tmp_path / "judge_sample.jsonl"
    summary_path = tmp_path / "summary.json"
    data_path.write_text(json.dumps([sample_case()]), encoding="utf-8")
    write_jsonl(
        outputs_path,
        [
            {
                "uid": "case_001",
                "category": "stale_memory",
                "mode": "query_only",
                "dim": "dim2",
                "response": "Use Tuesday.",
            }
        ],
    )

    summary = hybrid.run_hybrid_behavior_eval(
        data_path=data_path,
        outputs_path=outputs_path,
        score_output_path=score_path,
        judge_sample_output_path=sample_path,
        summary_output_path=summary_path,
        mode_name="query_only",
        judge_backend="none",
        rule_low_threshold=0.9,
        max_judge_cases=10,
    )

    assert summary["evaluation_protocol"] == hybrid.PROTOCOL_NAME
    assert score_path.exists()
    assert sample_path.exists()
    assert summary["judge_sample_size"] == 1
    sample_rows = hybrid.read_jsonl(sample_path)
    assert sample_rows[0]["first_screen_reason"] == "low_rule_score"
    assert "Structured CADMR memory-decision accuracy" in summary["notes"][2]


def test_hybrid_eval_can_run_mock_judge(tmp_path):
    data_path = tmp_path / "data.json"
    outputs_path = tmp_path / "outputs.jsonl"
    score_path = tmp_path / "scores.json"
    sample_path = tmp_path / "judge_sample.jsonl"
    summary_path = tmp_path / "summary.json"
    judge_summary_path = tmp_path / "judge_summary.json"
    data_path.write_text(json.dumps([sample_case()]), encoding="utf-8")
    write_jsonl(
        outputs_path,
        [
            {
                "uid": "case_001",
                "category": "stale_memory",
                "mode": "full_haystack",
                "dim": "dim1",
                "response": "Use the current Thursday deadline.",
            }
        ],
    )

    summary = hybrid.run_hybrid_behavior_eval(
        data_path=data_path,
        outputs_path=outputs_path,
        score_output_path=score_path,
        judge_sample_output_path=sample_path,
        summary_output_path=summary_path,
        judge_summary_output_path=judge_summary_path,
        mode_name="full_haystack",
        judge_backend="mock",
        max_judge_cases=1,
    )

    assert judge_summary_path.exists()
    assert summary["judge_summary"]["total_judged"] == 1
    assert summary["judge_summary"]["accuracy_like_score"] == 0.5
