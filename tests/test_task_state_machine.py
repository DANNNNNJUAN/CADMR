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


def test_missing_dependency_fails(tmp_path):
    writing = _bootstrap(tmp_path)
    path = writing / "task_registry.yaml"
    data = _load(path)
    data["tasks"][0]["dependencies"] = ["MISSING-TASK"]
    _dump(path, data)

    result = validate_writing_workflow.validate_workflow(tmp_path)

    assert any("missing dependency MISSING-TASK" in error for error in result.errors)


def test_dependency_cycle_fails(tmp_path):
    writing = _bootstrap(tmp_path)
    path = writing / "task_registry.yaml"
    data = _load(path)
    intro1 = next(task for task in data["tasks"] if task["task_id"] == "INTRO-T01")
    intro2 = next(task for task in data["tasks"] if task["task_id"] == "INTRO-T02")
    intro1["dependencies"] = ["INTRO-T02"]
    intro2["dependencies"] = ["INTRO-T01"]
    _dump(path, data)

    result = validate_writing_workflow.validate_workflow(tmp_path)

    assert any("Dependency cycle detected" in error for error in result.errors)


def test_unknown_task_state_fails(tmp_path):
    writing = _bootstrap(tmp_path)
    path = writing / "task_registry.yaml"
    data = _load(path)
    data["tasks"][0]["status"] = "MAGICALLY_DONE"
    _dump(path, data)

    result = validate_writing_workflow.validate_workflow(tmp_path)

    assert any("unknown task state MAGICALLY_DONE" in error for error in result.errors)


def test_skipped_task_requires_approval(tmp_path):
    writing = _bootstrap(tmp_path)
    path = writing / "task_registry.yaml"
    data = _load(path)
    data["tasks"][0]["status"] = "SKIPPED"
    _dump(path, data)

    result = validate_writing_workflow.validate_workflow(tmp_path)

    assert any("SKIPPED task requires" in error for error in result.errors)


def test_next_task_recommendation_respects_dependencies(tmp_path):
    writing = _bootstrap(tmp_path)
    path = writing / "task_registry.yaml"
    data = _load(path)
    intro1 = next(task for task in data["tasks"] if task["task_id"] == "INTRO-T01")
    intro1["status"] = "COMPLETE"
    _dump(path, data)

    assert paper_workflow.find_next_task(data["tasks"], "01_introduction")["task_id"] == "INTRO-T02"


def test_complete_task_requires_output_file(tmp_path):
    writing = _bootstrap(tmp_path)
    path = writing / "task_registry.yaml"
    data = _load(path)
    intro1 = next(task for task in data["tasks"] if task["task_id"] == "INTRO-T01")
    intro1["status"] = "COMPLETE"
    _dump(path, data)

    result = validate_writing_workflow.validate_workflow(tmp_path)

    assert any("COMPLETE task output missing" in error for error in result.errors)


def test_transition_refuses_complete_without_output(tmp_path):
    _bootstrap(tmp_path)

    try:
        paper_workflow.transition_task("INTRO-T01", "COMPLETE", tmp_path)
    except SystemExit as exc:
        assert "output file missing" in str(exc)
    else:
        raise AssertionError("transition should fail when output is missing")


def test_transition_syncs_global_and_section_state(tmp_path):
    writing = _bootstrap(tmp_path)
    output = writing / "sections" / "01_introduction" / "draft_parts" / "INTRO-T01.md"
    output.write_text("gap audit\n", encoding="utf-8")

    paper_workflow.transition_task("INTRO-T01", "COMPLETE", tmp_path)

    global_tasks = _load(writing / "task_registry.yaml")
    local_tasks = _load(writing / "sections" / "01_introduction" / "tasks.yaml")
    section_state = _load(writing / "sections" / "01_introduction" / "section_state.yaml")
    paper_state = _load(writing / "paper_state.yaml")

    assert global_tasks["tasks"][0]["status"] == "COMPLETE"
    assert local_tasks["tasks"][0]["status"] == "COMPLETE"
    assert section_state["status"] == "EVIDENCE_INVENTORY_DONE"
    assert section_state["completed_tasks"] == ["INTRO-T01"]
    assert section_state["current_task_id"] == "INTRO-T02"
    assert paper_state["current_task_id"] == "INTRO-T02"

    result = validate_writing_workflow.validate_workflow(tmp_path)
    assert result.errors == []


def test_transition_latex_export_requires_approved_section(tmp_path):
    writing = _bootstrap(tmp_path)
    task_path = writing / "task_registry.yaml"
    tasks = _load(task_path)
    for task in tasks["tasks"]:
        if task["section_id"] == "01_introduction":
            task["status"] = "COMPLETE"
            (tmp_path / task["output_path"]).write_text("done\n", encoding="utf-8")
            if task["task_id"] == "INTRO-T11":
                task["status"] = "NOT_STARTED"
    _dump(task_path, tasks)
    (writing / "sections" / "01_introduction" / "merged_draft.md").write_text("merged\n", encoding="utf-8")
    (writing / "assets" / "latex" / "01_introduction.tex").write_text("latex\n", encoding="utf-8")

    try:
        paper_workflow.transition_task("INTRO-T11", "COMPLETE", tmp_path)
    except SystemExit as exc:
        assert "section must be FINAL_APPROVED" in str(exc)
    else:
        raise AssertionError("transition should fail without section approval")


def test_complete_task_cannot_regress_to_not_started(tmp_path):
    writing = _bootstrap(tmp_path)
    output = writing / "sections" / "01_introduction" / "draft_parts" / "INTRO-T01.md"
    output.write_text("completed evidence audit\n", encoding="utf-8")
    paper_workflow.transition_task("INTRO-T01", "COMPLETE", tmp_path)

    try:
        paper_workflow.transition_task("INTRO-T01", "NOT_STARTED", tmp_path)
    except SystemExit as exc:
        assert "Prohibited task transition" in str(exc)
    else:
        raise AssertionError("completed tasks must not regress")


def test_in_progress_task_remains_current(tmp_path):
    _bootstrap(tmp_path)
    paper_workflow.transition_task("INTRO-T01", "IN_PROGRESS", tmp_path)

    _, _, tasks = paper_workflow.load_state(tmp_path)
    assert paper_workflow.find_current_task(tasks)["task_id"] == "INTRO-T01"
    assert "current_task_id: INTRO-T01" in paper_workflow.status_report(tmp_path)


def test_review_completion_requires_explicit_outcome(tmp_path):
    writing = _bootstrap(tmp_path)
    task_path = writing / "task_registry.yaml"
    tasks = _load(task_path)
    for task in tasks["tasks"]:
        if task["section_id"] == "01_introduction" and task["task_id"] <= "INTRO-T07":
            task["status"] = "COMPLETE"
            (tmp_path / task["output_path"]).write_text("completed task output\n", encoding="utf-8")
    _dump(task_path, tasks)
    (writing / "sections" / "01_introduction" / "merged_draft.md").write_text(
        "A substantive merged draft for review. " * 4,
        encoding="utf-8",
    )
    (writing / "sections" / "01_introduction" / "draft_parts" / "INTRO-T08.md").write_text(
        "A substantive internal review. " * 4,
        encoding="utf-8",
    )

    try:
        paper_workflow.transition_task("INTRO-T08", "COMPLETE", tmp_path)
    except SystemExit as exc:
        assert "--review-outcome" in str(exc)
    else:
        raise AssertionError("review completion must require a classified outcome")

    paper_workflow.transition_task(
        "INTRO-T08",
        "COMPLETE",
        tmp_path,
        review_outcome="REVISION_REQUIRED",
    )
    sections = _load(writing / "section_registry.yaml")
    intro = next(section for section in sections["sections"] if section["section_id"] == "01_introduction")
    assert intro["status"] == "REVISION_REQUIRED"


def test_approve_section_records_explicit_approval_after_readiness_passes(tmp_path):
    writing = _bootstrap(tmp_path)
    task_path = writing / "task_registry.yaml"
    tasks = _load(task_path)
    for task in tasks["tasks"]:
        if task["section_id"] == "01_introduction" and task["task_id"] <= "INTRO-T09":
            task["status"] = "COMPLETE"
            (tmp_path / task["output_path"]).write_text("substantive workflow output\n" * 5, encoding="utf-8")
            if task["task_id"] == "INTRO-T08":
                task["review_outcome"] = "PASS"
    _dump(task_path, tasks)
    (writing / "sections" / "01_introduction" / "merged_draft.md").write_text(
        "Substantive merged Introduction content. " * 5,
        encoding="utf-8",
    )
    (writing / "sections" / "01_introduction" / "final.md").write_text(
        "Substantive final Introduction content approved for export readiness. " * 4,
        encoding="utf-8",
    )
    _dump(
        writing / "claims.yaml",
        {
            "schema_version": "1.0.0",
            "claims": [
                {
                    "claim_id": "C-READY",
                    "claim_type": "DESCRIPTIVE",
                    "approval_status": "APPROVED",
                    "human_approval": "APPROVED",
                }
            ],
        },
    )
    _dump(
        writing / "citation_manifest.yaml",
        {
            "schema_version": "1.0.0",
            "verified_citations": [
                {"citation_key": "memory_system", "topics": ["memory systems"]},
                {"citation_key": "memory_benchmark", "topics": ["memory benchmarks"]},
            ],
        },
    )
    sections = _load(writing / "section_registry.yaml")
    paper_workflow._sync_section_after_task_transition(
        "01_introduction",
        sections,
        tasks["tasks"],
        tmp_path,
    )
    paper_workflow._sync_paper_state("INTRO-T09", tmp_path)

    paper_workflow.approve_section(
        "01_introduction",
        confirm_human_approval=True,
        root=tmp_path,
    )

    tasks_after = _load(task_path)
    approval = next(task for task in tasks_after["tasks"] if task["task_id"] == "INTRO-T10")
    section_after = next(
        section
        for section in _load(writing / "section_registry.yaml")["sections"]
        if section["section_id"] == "01_introduction"
    )
    assert approval["status"] == "COMPLETE"
    assert approval["human_approval"] == "APPROVED"
    assert section_after["status"] == "WORKING_DRAFT_APPROVED"
    assert section_after["writing_status"] == "WORKING_DRAFT_APPROVED"
    assert section_after["working_draft_approval"] == "APPROVED"
    assert section_after["final_approval"] == "PENDING"
