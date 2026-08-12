from pathlib import Path

import yaml

from scripts import paper_workflow


ROOT = Path(__file__).resolve().parents[1]


def load_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def test_eval_t02_is_registered_but_blocked_by_bench_t06_and_final_schema() -> None:
    tasks = load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]
    task = next(item for item in tasks if item["task_id"] == "EVAL-T02")
    assert task["task_type"] == "EVALUATOR_IMPLEMENTATION"
    assert task["dependencies"] == ["EVAL-T01", "BENCH-T06"]
    assert task["status"] == "BLOCKED"
    issues = paper_workflow.evaluator_implementation_authorization_issues(task, tasks, ROOT)
    assert any("BENCH-T06" in issue and "completed" in issue for issue in issues)
    assert any("cadmr_bench_schema_v1.yaml" in issue for issue in issues)
    assert any("action_envelope_schema_v1.yaml" in issue for issue in issues)
    assert any("full_internal.json" in issue for issue in issues)


def test_eval_t02_has_not_modified_or_created_evaluator_implementation() -> None:
    evaluation = ROOT / "CADMR-Bench/evaluation"
    absent = [
        "prediction_schema.py",
        "judge_output_schema.py",
        "validate_prediction.py",
        "validate_judge_output.py",
        "score_action_envelope.py",
        "score_counterfactual_pairs.py",
        "policy_mode_metrics.py",
        "error_diagnostics.py",
        "aggregate_metrics.py",
        "evaluation_cli.py",
    ]
    assert not any((evaluation / name).exists() for name in absent)
    assert load_yaml(ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144/release_status.yaml")[
        "final_dataset"
    ] == "NOT_CREATED"
