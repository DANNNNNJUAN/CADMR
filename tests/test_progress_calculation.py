from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import paper_workflow


def test_progress_calculation_uses_declared_weights():
    tasks = [
        {"status": "COMPLETE"},
        {"status": "DRAFTED"},
        {"status": "IN_PROGRESS"},
        {"status": "READY"},
    ]

    assert paper_workflow.calculate_section_progress(tasks) == 0.4625


def test_skipped_task_excluded_only_when_approved():
    tasks = [
        {"status": "COMPLETE"},
        {"status": "SKIPPED", "skip_approved": True},
    ]
    unapproved = [
        {"status": "COMPLETE"},
        {"status": "SKIPPED"},
    ]

    assert paper_workflow.calculate_section_progress(tasks) == 1.0
    assert paper_workflow.calculate_section_progress(unapproved) == 0.5


def test_paper_progress_is_equal_section_average():
    sections = [{"section_id": "a"}, {"section_id": "b"}]
    tasks = [
        {"section_id": "a", "status": "COMPLETE"},
        {"section_id": "b", "status": "READY"},
    ]

    assert paper_workflow.calculate_paper_progress(sections, tasks) == 0.5


def test_taskless_optional_section_is_excluded_from_progress():
    sections = [{"section_id": "a"}, {"section_id": "b"}, {"section_id": "appendix"}]
    tasks = [
        {"section_id": "a", "status": "COMPLETE"},
        {"section_id": "b", "status": "READY"},
    ]

    assert paper_workflow.calculate_paper_progress(sections, tasks) == 0.5


def test_human_review_preparation_is_a_non_gating_task_type():
    assert "HUMAN_REVIEW_PREPARATION" in paper_workflow.NON_GATING_TASK_TYPES
    task = next(task for task in paper_workflow.TASKS if task.task_id == "BENCH-T05H")
    assert task.dependencies == ("BENCH-T05I",)
    assert task.auto_recommend is False
