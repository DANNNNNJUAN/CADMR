from pathlib import Path

import yaml

from scripts import paper_workflow


ROOT = Path(__file__).resolve().parents[1]


def load_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def test_eval_t03_is_registered_but_blocked_by_its_dependencies() -> None:
    tasks = load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]
    task = next(item for item in tasks if item["task_id"] == "EVAL-T03")
    assert task["task_type"] == "EVALUATOR_FREEZE"
    assert task["dependencies"] == ["EVAL-T02", "BENCH-T06"]
    assert task["status"] == "BLOCKED"
    issues = paper_workflow.evaluator_freeze_authorization_issues(task, tasks, ROOT)
    assert any("EVAL-T02" in issue and "completed" in issue for issue in issues)
    assert any("BENCH-T06" in issue and "completed" in issue for issue in issues)
    assert any("full_internal.json" in issue for issue in issues)
    assert any("evaluation_cli.py" in issue for issue in issues)


def test_eval_t03_does_not_create_premature_fixture_or_freeze_artifacts() -> None:
    evaluation = ROOT / "CADMR-Bench/evaluation"
    assert not (evaluation / "fixtures").exists()
    assert not (evaluation / "freeze").exists()
    release_status = load_yaml(
        ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144/release_status.yaml"
    )
    assert release_status["final_dataset"] == "NOT_CREATED"
    assert release_status["experiment_approval"] == "BLOCKED"
