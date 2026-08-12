from pathlib import Path
import sys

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


def _bootstrap(tmp_path):
    paper_workflow.bootstrap(tmp_path)
    writing = tmp_path / "writing"
    paper = _load(writing / "paper_state.yaml")
    sections = _load(writing / "section_registry.yaml")["sections"]
    project_spec = _load(writing / "project_spec.yaml")
    required_ids = paper_workflow.configured_main_section_ids(project_spec, sections)
    paper["human_approval"]["structure"] = "APPROVED"
    return writing, paper, sections, required_ids


def _set_required_statuses(sections, required_ids, status):
    for section in sections:
        if section["section_id"] in required_ids:
            section["status"] = status


def _create_valid_preview(tmp_path):
    artifact = tmp_path / "overleaf_preview" / "sections" / "01_introduction.tex"
    bibliography = tmp_path / "overleaf_preview" / "references.bib"
    artifact.parent.mkdir(parents=True, exist_ok=True)
    artifact.write_text(
        "% INTERNAL PREVIEW - NOT FOR SUBMISSION.\n"
        "\\section{Introduction}\nA validated internal preview \\cite{known}.\n",
        encoding="utf-8",
    )
    bibliography.write_text("@misc{known, title={Known source}}\n", encoding="utf-8")
    return artifact, bibliography


def test_one_approved_section_and_remaining_unstarted_is_section_drafting(tmp_path):
    _, paper, sections, required_ids = _bootstrap(tmp_path)
    intro = next(section for section in sections if section["section_id"] == "01_introduction")
    intro["status"] = "WORKING_DRAFT_APPROVED"

    assert paper_workflow.derive_paper_status(paper, sections, required_ids) == "SECTION_DRAFTING"


def test_one_merged_section_and_remaining_unstarted_is_section_drafting(tmp_path):
    _, paper, sections, required_ids = _bootstrap(tmp_path)
    intro = next(section for section in sections if section["section_id"] == "01_introduction")
    intro["status"] = "MERGED_DRAFT_DONE"

    assert paper_workflow.derive_paper_status(paper, sections, required_ids) == "SECTION_DRAFTING"


def test_multiple_approved_sections_and_one_unmerged_is_section_drafting(tmp_path):
    _, paper, sections, required_ids = _bootstrap(tmp_path)
    _set_required_statuses(sections, required_ids, "WORKING_DRAFT_APPROVED")
    incomplete = next(section for section in sections if section["section_id"] == required_ids[-1])
    incomplete["status"] = "NOT_STARTED"

    assert paper_workflow.derive_paper_status(paper, sections, required_ids) == "SECTION_DRAFTING"


def test_all_required_main_sections_merged_is_paper_integration(tmp_path):
    _, paper, sections, required_ids = _bootstrap(tmp_path)
    _set_required_statuses(sections, required_ids, "MERGED_DRAFT_DONE")

    assert paper_workflow.derive_paper_status(paper, sections, required_ids) == "PAPER_INTEGRATION"


def test_explicit_human_integration_activation_is_paper_integration(tmp_path):
    _, paper, sections, required_ids = _bootstrap(tmp_path)
    _set_required_statuses(sections, required_ids, "MERGED_DRAFT_DONE")
    paper["full_paper_integration"] = {"active": True, "human_approval": "APPROVED"}

    assert paper_workflow.derive_paper_status(paper, sections, required_ids) == "PAPER_INTEGRATION"


def test_validator_rejects_premature_stored_paper_integration(tmp_path):
    writing, _, _, _ = _bootstrap(tmp_path)
    paper = _load(writing / "paper_state.yaml")
    paper["paper_status"] = "PAPER_INTEGRATION"
    _dump(writing / "paper_state.yaml", paper)

    result = validate_writing_workflow.validate_workflow(tmp_path)

    assert any("paper phase is prematurely integrated" in error for error in result.errors)


def test_preview_ready_does_not_change_paper_phase(tmp_path):
    _, paper, sections, required_ids = _bootstrap(tmp_path)
    intro = next(section for section in sections if section["section_id"] == "01_introduction")
    intro["status"] = "MERGED_DRAFT_DONE"
    before = paper_workflow.derive_paper_status(paper, sections, required_ids)
    intro["preview_export_ready"] = True

    assert paper_workflow.derive_paper_status(paper, sections, required_ids) == before


def test_valid_preview_does_not_imply_overleaf_ready(tmp_path):
    writing, _, _, _ = _bootstrap(tmp_path)
    artifact, bibliography = _create_valid_preview(tmp_path)
    paper_workflow.validate_preview_export(
        "01_introduction",
        artifact_path=str(artifact.relative_to(tmp_path)),
        bibliography_path=str(bibliography.relative_to(tmp_path)),
        root=tmp_path,
    )
    intro = next(
        section
        for section in _load(writing / "section_registry.yaml")["sections"]
        if section["section_id"] == "01_introduction"
    )

    assert intro["preview_export_ready"] is True
    assert intro["overleaf_ready"] is False
    assert intro["status"] == "NOT_STARTED"


def test_preview_ready_without_validated_artifact_fails_validation(tmp_path):
    writing, _, _, _ = _bootstrap(tmp_path)
    registry = _load(writing / "section_registry.yaml")
    intro = next(section for section in registry["sections"] if section["section_id"] == "01_introduction")
    intro["preview_export_ready"] = True
    _dump(writing / "section_registry.yaml", registry)
    state_path = writing / "sections" / "01_introduction" / "section_state.yaml"
    state = _load(state_path)
    state["preview_export_ready"] = True
    _dump(state_path, state)

    result = validate_writing_workflow.validate_workflow(tmp_path)

    assert any("preview validation record is missing" in error for error in result.errors)


def test_validated_preview_state_passes_workflow_validation(tmp_path):
    _, _, _, _ = _bootstrap(tmp_path)
    artifact, bibliography = _create_valid_preview(tmp_path)
    paper_workflow.validate_preview_export(
        "01_introduction",
        artifact_path=str(artifact.relative_to(tmp_path)),
        bibliography_path=str(bibliography.relative_to(tmp_path)),
        root=tmp_path,
    )

    result = validate_writing_workflow.validate_workflow(tmp_path)

    assert result.errors == []


def test_migration_preserves_manuscript_prose(tmp_path):
    writing, _, _, _ = _bootstrap(tmp_path)
    merged = writing / "sections" / "01_introduction" / "merged_draft.md"
    final = writing / "sections" / "01_introduction" / "final.md"
    merged_text = "# Introduction\n\nMerged prose sentinel.\n"
    final_text = "# Introduction\n\nFinal prose sentinel.\n"
    merged.write_text(merged_text, encoding="utf-8")
    final.write_text(final_text, encoding="utf-8")

    paper_workflow.migrate_workflow(tmp_path)

    assert merged.read_text(encoding="utf-8") == merged_text
    assert final.read_text(encoding="utf-8") == final_text


def test_status_reports_independent_preview_and_overleaf_fields(tmp_path):
    _bootstrap(tmp_path)

    status = paper_workflow.status_report(tmp_path)

    assert "paper_phase:" in status
    assert "/writing:" in status
    assert "/preview_export:false/overleaf:false" in status
