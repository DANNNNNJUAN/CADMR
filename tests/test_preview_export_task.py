from pathlib import Path
import sys

import pytest
import yaml


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import paper_workflow
import validate_writing_workflow


def _load(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _dump(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")


def _task(data, task_id):
    return next(item for item in data["tasks"] if item["task_id"] == task_id)


def _section(data, section_id="02_related_work"):
    return next(item for item in data["sections"] if item["section_id"] == section_id)


def _prepare_related_work_working_draft(tmp_path):
    paper_workflow.bootstrap(tmp_path)
    writing = tmp_path / "writing"
    tasks_path = writing / "task_registry.yaml"
    task_data = _load(tasks_path)
    completed_ids = {
        "RW-T01",
        "RW-T02",
        "RW-T03",
        "RW-T04",
        "RW-T05",
        "RW-T06",
        "RW-T07",
        "RW-T08",
    }
    for task in task_data["tasks"]:
        if task["task_id"] not in completed_ids:
            continue
        task["status"] = "COMPLETE"
        output = tmp_path / task["output_path"]
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text("Substantive workflow task report.\n" * 4, encoding="utf-8")
        if task["task_id"] == "RW-T06":
            task["review_outcome"] = "PASS"
        if task["task_id"] == "RW-T08":
            task["human_approval"] = "APPROVED"
    _dump(tasks_path, task_data)

    merged = writing / "sections" / "02_related_work" / "merged_draft.md"
    final = writing / "sections" / "02_related_work" / "final.md"
    merged.write_text("# Related Work\n\nApproved merged prose. " * 12, encoding="utf-8")
    final.write_text("# Related Work\n\nApproved final prose. " * 12, encoding="utf-8")

    section_data = _load(writing / "section_registry.yaml")
    related = _section(section_data)
    related.update(
        {
            "status": "WORKING_DRAFT_APPROVED",
            "writing_status": "WORKING_DRAFT_APPROVED",
            "citation_status": "CITATION_COMPLETE",
            "evidence_status": "EVIDENCE_COMPLETE",
            "human_approval": "WORKING_DRAFT_APPROVED",
            "working_draft_approval": "APPROVED",
            "final_approval": "PENDING",
            "preview_export_ready": False,
            "overleaf_ready": False,
        }
    )
    _dump(writing / "section_registry.yaml", section_data)
    paper_workflow._sync_section_after_task_transition(
        "02_related_work",
        section_data,
        task_data["tasks"],
        tmp_path,
    )
    paper_workflow._sync_paper_state("RW-T08", tmp_path)
    return writing


def _create_valid_preview_contract(tmp_path):
    artifact = tmp_path / "overleaf_preview" / "sections" / "02_related_work.tex"
    bibliography = tmp_path / "overleaf_preview" / "references.bib"
    archive = tmp_path / "overleaf_preview" / "CADMR_Introduction_RelatedWork_Overleaf_Preview.zip"
    report = tmp_path / "writing" / "sections" / "02_related_work" / "draft_parts" / "RW-T08P.md"
    artifact.parent.mkdir(parents=True, exist_ok=True)
    artifact.write_text(
        "% INTERNAL PREVIEW - NOT FOR SUBMISSION.\n"
        "\\section{Related Work}\n"
        "\\subsection{Memory Systems}\n"
        "A validated working-draft preview \\cite{known}.\n",
        encoding="utf-8",
    )
    bibliography.write_text("@misc{known, title={Known source}}\n", encoding="utf-8")
    archive.write_bytes(b"PK\x05\x06" + b"\x00" * 18)
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text("Validated internal preview export report.\n" * 4, encoding="utf-8")
    return artifact, bibliography


def test_rw_t08p_registration_is_consistent():
    spec = next(task for task in paper_workflow.TASKS if task.task_id == "RW-T08P")
    global_task = _task(_load(ROOT / "writing" / "task_registry.yaml"), "RW-T08P")
    local_task = _task(
        _load(ROOT / "writing" / "sections" / "02_related_work" / "tasks.yaml"),
        "RW-T08P",
    )

    assert spec.section_id == "02_related_work"
    assert spec.title == "Internal LaTeX preview export"
    assert spec.task_type == "PREVIEW_EXPORT"
    assert spec.dependencies == ("RW-T08",)
    assert spec.auto_recommend is False
    assert paper_workflow._task_entry(spec)["status"] == "NOT_STARTED"
    assert global_task["status"] == local_task["status"]
    for task in (global_task, local_task):
        assert task["dependencies"] == ["RW-T08"]
        assert task["human_approval_required"] is False
        assert task["human_approval"] == "NOT_REQUIRED"
        assert task["auto_recommend"] is False
        assert task["expected_artifacts"] == list(spec.expected_artifacts)
        assert task["validation_requirements"] == list(spec.validation_requirements)

    related = _section(_load(ROOT / "writing" / "section_registry.yaml"))
    assert "RW-T08P" in related["optional_task_ids"]
    assert "RW-T08P" not in related["required_task_ids"]


def test_preview_export_cannot_run_before_working_approval(tmp_path):
    paper_workflow.bootstrap(tmp_path)

    with pytest.raises(SystemExit, match="unmet dependencies: RW-T08"):
        paper_workflow.transition_task("RW-T08P", "IN_PROGRESS", tmp_path)


def test_preview_export_success_preserves_working_draft_state(tmp_path):
    writing = _prepare_related_work_working_draft(tmp_path)
    task_data = _load(writing / "task_registry.yaml")
    progress_before = paper_workflow.calculate_section_progress(
        paper_workflow.section_tasks("02_related_work", task_data["tasks"])
    )
    artifact, bibliography = _create_valid_preview_contract(tmp_path)

    paper_workflow.validate_preview_export(
        "02_related_work",
        artifact_path=str(artifact.relative_to(tmp_path)),
        bibliography_path=str(bibliography.relative_to(tmp_path)),
        root=tmp_path,
    )
    paper_workflow.transition_task("RW-T08P", "COMPLETE", tmp_path)

    tasks_after = _load(writing / "task_registry.yaml")
    section_after = _section(_load(writing / "section_registry.yaml"))
    state_after = _load(writing / "sections" / "02_related_work" / "section_state.yaml")
    paper_after = _load(writing / "paper_state.yaml")
    assert _task(tasks_after, "RW-T08P")["status"] == "COMPLETE"
    assert section_after["status"] == "WORKING_DRAFT_APPROVED"
    assert section_after["writing_status"] == "WORKING_DRAFT_APPROVED"
    assert section_after["citation_status"] == "CITATION_COMPLETE"
    assert section_after["evidence_status"] == "EVIDENCE_COMPLETE"
    assert section_after["final_approval"] == "PENDING"
    assert section_after["preview_export_ready"] is True
    assert section_after["overleaf_ready"] is False
    assert state_after["status"] == "WORKING_DRAFT_APPROVED"
    assert _task(tasks_after, "RW-T08F")["status"] == "NOT_STARTED"
    assert _task(tasks_after, "RW-T09")["status"] == "NOT_STARTED"
    assert paper_after["paper_status"] == "SECTION_DRAFTING"
    assert paper_workflow.calculate_section_progress(
        paper_workflow.section_tasks("02_related_work", tasks_after["tasks"])
    ) == progress_before
    assert validate_writing_workflow.validate_workflow(tmp_path).errors == []


def test_static_preview_validation_accepts_properly_nested_environments(tmp_path):
    artifact = tmp_path / "nested.tex"
    bibliography = tmp_path / "references.bib"
    artifact.write_text(
        "\\begin{longtable}{ll}\n"
        "\\begin{minipage}{2cm}x\\end{minipage} & y \\\\\n"
        "\\end{longtable}\n",
        encoding="utf-8",
    )
    bibliography.write_text("@article{example, title={Example}}\n", encoding="utf-8")

    assert paper_workflow._static_preview_validation_issues(artifact, bibliography) == []


def test_failed_preview_validation_does_not_change_approval_state(tmp_path):
    writing = _prepare_related_work_working_draft(tmp_path)
    before = _section(_load(writing / "section_registry.yaml")).copy()
    report = writing / "sections" / "02_related_work" / "draft_parts" / "RW-T08P.md"
    report.write_text("Failed preview report.\n" * 5, encoding="utf-8")

    with pytest.raises(SystemExit, match="preview artifact is missing"):
        paper_workflow.validate_preview_export(
            "02_related_work",
            artifact_path="overleaf_preview/sections/02_related_work.tex",
            bibliography_path="overleaf_preview/references.bib",
            root=tmp_path,
        )
    with pytest.raises(SystemExit, match="has not passed validation"):
        paper_workflow.transition_task("RW-T08P", "COMPLETE", tmp_path)

    task_after = _task(_load(writing / "task_registry.yaml"), "RW-T08P")
    section_after = _section(_load(writing / "section_registry.yaml"))
    assert task_after["status"] == "NOT_STARTED"
    assert section_after["preview_export_ready"] is False
    for field in (
        "status",
        "writing_status",
        "citation_status",
        "evidence_status",
        "human_approval",
        "working_draft_approval",
        "final_approval",
        "overleaf_ready",
    ):
        assert section_after[field] == before[field]


def test_preview_export_does_not_satisfy_canonical_export(tmp_path):
    writing = _prepare_related_work_working_draft(tmp_path)
    artifact, bibliography = _create_valid_preview_contract(tmp_path)
    paper_workflow.validate_preview_export(
        "02_related_work",
        artifact_path=str(artifact.relative_to(tmp_path)),
        bibliography_path=str(bibliography.relative_to(tmp_path)),
        root=tmp_path,
    )
    paper_workflow.transition_task("RW-T08P", "COMPLETE", tmp_path)

    canonical_report = writing / "sections" / "02_related_work" / "draft_parts" / "RW-T09.md"
    canonical_report.write_text("Canonical export report.\n" * 4, encoding="utf-8")
    with pytest.raises(SystemExit, match="unmet dependencies: RW-T08F"):
        paper_workflow.transition_task("RW-T09", "COMPLETE", tmp_path)

    task_data = _load(writing / "task_registry.yaml")
    final_task = _task(task_data, "RW-T08F")
    final_task["status"] = "COMPLETE"
    final_task["human_approval"] = "APPROVED"
    (tmp_path / final_task["output_path"]).write_text("Final approval report.\n" * 4, encoding="utf-8")
    _dump(writing / "task_registry.yaml", task_data)
    with pytest.raises(SystemExit, match="section must be FINAL_APPROVED"):
        paper_workflow.transition_task("RW-T09", "COMPLETE", tmp_path)


def test_preview_export_in_progress_does_not_regress_writing_status(tmp_path):
    writing = _prepare_related_work_working_draft(tmp_path)
    before = _section(_load(writing / "section_registry.yaml"))

    paper_workflow.transition_task("RW-T08P", "IN_PROGRESS", tmp_path)

    after = _section(_load(writing / "section_registry.yaml"))
    assert before["status"] == after["status"] == "WORKING_DRAFT_APPROVED"
    assert before["writing_status"] == after["writing_status"] == "WORKING_DRAFT_APPROVED"
    assert after["final_approval"] == "PENDING"
    assert after["preview_export_ready"] is False
    assert after["overleaf_ready"] is False
