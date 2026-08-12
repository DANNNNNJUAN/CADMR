from pathlib import Path
import sys

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import paper_workflow
import validate_writing_workflow


def _bootstrap(tmp_path):
    paper_workflow.bootstrap(tmp_path)
    return tmp_path / "writing"


def _load(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _dump(path, data):
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")


def test_review_before_merge_fails(tmp_path):
    writing = _bootstrap(tmp_path)
    path = writing / "task_registry.yaml"
    data = _load(path)
    review = next(task for task in data["tasks"] if task["task_id"] == "INTRO-T08")
    review["status"] = "COMPLETE"
    _dump(path, data)

    result = validate_writing_workflow.validate_workflow(tmp_path)

    assert any("review complete before merge" in error for error in result.errors)


def test_working_approval_without_human_marker_fails(tmp_path):
    writing = _bootstrap(tmp_path)
    path = writing / "section_registry.yaml"
    data = _load(path)
    section = next(item for item in data["sections"] if item["section_id"] == "01_introduction")
    section["status"] = "WORKING_DRAFT_APPROVED"
    section["writing_status"] = "WORKING_DRAFT_APPROVED"
    section["working_draft_approval"] = "PENDING"
    _dump(path, data)

    result = validate_writing_workflow.validate_workflow(tmp_path)

    assert any("WORKING_DRAFT_APPROVED requires working_draft_approval" in error for error in result.errors)


def test_overleaf_ready_without_approval_fails(tmp_path):
    writing = _bootstrap(tmp_path)
    path = writing / "section_registry.yaml"
    data = _load(path)
    section = next(item for item in data["sections"] if item["section_id"] == "01_introduction")
    section["status"] = "OVERLEAF_READY"
    section["final_approval"] = "PENDING"
    _dump(path, data)

    result = validate_writing_workflow.validate_workflow(tmp_path)

    assert any("OVERLEAF_READY requires final approval" in error for error in result.errors)


def test_section_completion_updates_paper_progress_when_tasks_complete(tmp_path):
    writing = _bootstrap(tmp_path)
    task_path = writing / "task_registry.yaml"
    paper_path = writing / "paper_state.yaml"
    section_registry_path = writing / "section_registry.yaml"
    section_state_path = writing / "sections" / "01_introduction" / "section_state.yaml"
    tasks = _load(task_path)
    for task in tasks["tasks"]:
        if task["section_id"] == "01_introduction" and task["task_id"] <= "INTRO-T07":
            task["status"] = "COMPLETE"
            (tmp_path / task["output_path"]).write_text("done\n", encoding="utf-8")
    (writing / "sections" / "01_introduction" / "merged_draft.md").write_text("merged\n", encoding="utf-8")
    _dump(task_path, tasks)
    section_registry = _load(section_registry_path)
    paper_workflow._sync_section_after_task_transition(
        "01_introduction",
        section_registry,
        tasks["tasks"],
        tmp_path,
    )
    paper_workflow._sync_paper_state("INTRO-T07", tmp_path)
    sections = _load(section_registry_path)["sections"]
    expected_paper = round(paper_workflow.calculate_paper_progress(sections, tasks["tasks"]) * 100, 3)

    result = validate_writing_workflow.validate_workflow(tmp_path)

    assert result.errors == []
    assert expected_paper > 0


def test_section_state_status_mismatch_fails(tmp_path):
    writing = _bootstrap(tmp_path)
    state_path = writing / "sections" / "01_introduction" / "section_state.yaml"
    state = _load(state_path)
    state["status"] = "MERGED_DRAFT_DONE"
    _dump(state_path, state)

    result = validate_writing_workflow.validate_workflow(tmp_path)

    assert any("section_state status" in error for error in result.errors)


def test_local_task_state_mismatch_fails(tmp_path):
    writing = _bootstrap(tmp_path)
    local_path = writing / "sections" / "01_introduction" / "tasks.yaml"
    local = _load(local_path)
    local["tasks"][0]["status"] = "COMPLETE"
    _dump(local_path, local)

    result = validate_writing_workflow.validate_workflow(tmp_path)

    assert any("local status" in error for error in result.errors)


def test_human_only_paper_state_requires_matching_approval_field(tmp_path):
    writing = _bootstrap(tmp_path)
    paper_path = writing / "paper_state.yaml"
    paper = _load(paper_path)
    paper["paper_status"] = "OVERLEAF_READY"
    paper["human_approval"]["structure"] = "APPROVED"
    paper["human_approval"]["overleaf_ready"] = "PENDING"
    _dump(paper_path, paper)

    result = validate_writing_workflow.validate_workflow(tmp_path)

    assert any("human_approval.overleaf_ready" in error for error in result.errors)
