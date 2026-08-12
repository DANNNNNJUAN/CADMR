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


def test_status_and_next_recommend_intro_t01(tmp_path):
    _bootstrap(tmp_path)

    status = paper_workflow.status_report(tmp_path)
    next_task = paper_workflow.next_report(tmp_path)

    assert "paper_status: STRUCTURE_PROPOSED" in status
    assert "next_recommended_task: INTRO-T01" in status
    assert "task_id: INTRO-T01" in next_task


def test_markdown_citations_are_exported_as_latex_groups():
    source = "Systems [@mem0; @amem; @rmm] and evidence [@stale]."

    assert paper_workflow.markdown_citations_to_latex(source) == (
        "Systems \\cite{mem0,amem,rmm} and evidence \\cite{stale}."
    )


def test_latex_readiness_rejects_unconverted_markdown_citations(tmp_path):
    latex = tmp_path / "section.tex"
    latex.write_text(
        "A substantive exported section with enough content to pass the placeholder check "
        "but an unconverted citation [@mem0; @amem].\n",
        encoding="utf-8",
    )

    issues = paper_workflow._document_readiness_issues(latex, latex=True)

    assert any("unconverted Markdown citation syntax" in issue for issue in issues)


def test_blocked_task_reports_reason(tmp_path):
    _bootstrap(tmp_path)
    paper_workflow.transition_task(
        "INTRO-T01",
        "BLOCKED",
        tmp_path,
        reason="TODO-EVIDENCE: literature gap not inventoried",
    )

    result = validate_writing_workflow.validate_workflow(tmp_path)

    assert not result.errors
    assert "blocked_tasks: 1" in paper_workflow.status_report(tmp_path)


def test_blocked_task_without_reason_fails(tmp_path):
    writing = _bootstrap(tmp_path)
    registry_path = writing / "task_registry.yaml"
    registry = _load(registry_path)
    registry["tasks"][0]["status"] = "BLOCKED"
    registry["tasks"][0]["blocking_issues"] = []
    _dump(registry_path, registry)

    result = validate_writing_workflow.validate_workflow(tmp_path)

    assert any("BLOCKED task must include a reason" in error for error in result.errors)


def test_pending_revision_takes_precedence_over_historical_working_approval():
    tasks = [
        {
            "task_id": "APPROVAL",
            "task_type": "SECTION_WORKING_APPROVAL",
            "status": "COMPLETE",
            "human_approval": "APPROVED",
        },
        {
            "task_id": "REVISION",
            "task_type": "SECTION_REVISION",
            "status": "REVISION_REQUIRED",
            "human_approval": "PENDING",
        },
    ]

    assert paper_workflow._derive_section_status(tasks, tasks[-1]) == "REVISION_REQUIRED"
    assert paper_workflow._derive_writing_status(tasks) == "REVISION_REQUIRED"


def test_sync_pending_revision_suspends_current_approval_and_preview(tmp_path):
    writing = _bootstrap(tmp_path)
    task_registry = _load(writing / "task_registry.yaml")
    section_registry = _load(writing / "section_registry.yaml")
    revision = {
        "task_id": "INTRO-REVIEWER-REVISION",
        "section_id": "01_introduction",
        "task_type": "SECTION_REVISION",
        "status": "REVISION_REQUIRED",
        "human_approval": "PENDING",
        "citation_status": "CITATION_COMPLETE",
        "blocking_issues": [],
    }
    task_registry["tasks"].append(revision)
    intro = next(
        section
        for section in section_registry["sections"]
        if section["section_id"] == "01_introduction"
    )
    intro.update(
        {
            "status": "WORKING_DRAFT_APPROVED",
            "writing_status": "WORKING_DRAFT_APPROVED",
            "human_approval": "WORKING_DRAFT_APPROVED",
            "working_draft_approval": "APPROVED",
            "preview_export_ready": True,
        }
    )
    _dump(writing / "task_registry.yaml", task_registry)
    _dump(writing / "section_registry.yaml", section_registry)

    paper_workflow._sync_section_after_task_transition(
        "01_introduction", section_registry, task_registry["tasks"], tmp_path
    )

    updated = _load(writing / "section_registry.yaml")
    intro = next(
        section
        for section in updated["sections"]
        if section["section_id"] == "01_introduction"
    )
    assert intro["status"] == "REVISION_REQUIRED"
    assert intro["working_draft_approval"] == "PENDING"
    assert intro["human_approval"] == "PENDING"
    assert intro["preview_export_ready"] is False
    assert intro["previous_status"] == "WORKING_DRAFT_APPROVED"
    assert "INTRO-REVIEWER-REVISION" in intro["required_task_ids"]
