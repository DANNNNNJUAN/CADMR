from pathlib import Path

import yaml

from scripts import paper_workflow


ROOT = Path(__file__).resolve().parents[1]


def load_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def test_bench_write_t01_is_preserved_as_superseded_history() -> None:
    tasks = load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]
    by_id = {task["task_id"]: task for task in tasks}
    task = by_id["BENCH-WRITE-T01"]
    assert task["task_type"] == "BENCHMARK_SECTION_COMPLETION"
    assert task["dependencies"] == ["BENCH-T06", "EVAL-T01", "EVAL-T03"]
    assert task["status"] == "BLOCKED"
    assert task["lifecycle_status"] == "SUPERSEDED_BY_BENCH-WRITE-T01R"
    assert "BENCH-WRITE-T01R" in by_id["BENCH-T07"]["dependencies"]
    issues = paper_workflow.benchmark_section_completion_issues(task, tasks, ROOT)
    assert any("BENCH-T06" in issue and "completed" in issue for issue in issues)
    assert any("EVAL-T03" in issue and "completed" in issue for issue in issues)
    assert any("CREATED_AND_LOCKED" in issue for issue in issues)
    assert any("freeze record" in issue for issue in issues)


def test_bench_write_t01r_creates_successor_section_outputs() -> None:
    section = ROOT / "writing/sections/03_cadmr_bench"
    expected = [
        "section_draft.md",
        "section_change_report.md",
        "remaining_placeholders.md",
        "terminology_audit.md",
        "statistics_consistency_report.json",
    ]
    assert all((section / name).exists() for name in expected)
    release_status = load_yaml(
        ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144/release_status.yaml"
    )
    assert release_status["final_dataset"] == "NOT_CREATED"
    assert release_status["release_splits"] == "NOT_ASSIGNED"
    assert release_status["experiments_run"] is False
