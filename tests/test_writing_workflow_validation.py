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


def test_initialized_workflow_passes_validation(tmp_path):
    _bootstrap(tmp_path)

    result = validate_writing_workflow.validate_workflow(tmp_path)

    assert result.errors == []
    assert result.warnings == []


def test_duplicate_task_ids_fail(tmp_path):
    writing = _bootstrap(tmp_path)
    path = writing / "task_registry.yaml"
    data = _load(path)
    data["tasks"][1]["task_id"] = data["tasks"][0]["task_id"]
    _dump(path, data)

    result = validate_writing_workflow.validate_workflow(tmp_path)

    assert any("Duplicate task ID" in error for error in result.errors)


def test_duplicate_section_ids_fail(tmp_path):
    writing = _bootstrap(tmp_path)
    path = writing / "section_registry.yaml"
    data = _load(path)
    data["sections"][1]["section_id"] = data["sections"][0]["section_id"]
    _dump(path, data)

    result = validate_writing_workflow.validate_workflow(tmp_path)

    assert any("Duplicate section ID" in error for error in result.errors)


def test_missing_result_and_citation_references_fail(tmp_path):
    writing = _bootstrap(tmp_path)
    path = writing / "task_registry.yaml"
    data = _load(path)
    data["tasks"][0]["required_result_ids"] = ["RESULT-UNKNOWN"]
    data["tasks"][0]["required_citation_keys"] = ["citation_unknown_2026"]
    _dump(path, data)

    result = validate_writing_workflow.validate_workflow(tmp_path)

    assert any("missing result reference RESULT-UNKNOWN" in error for error in result.errors)
    assert any("missing citation reference citation_unknown_2026" in error for error in result.errors)


def test_validation_output_is_deterministic(tmp_path):
    _bootstrap(tmp_path)

    first = validate_writing_workflow.validate_workflow(tmp_path).format()
    second = validate_writing_workflow.validate_workflow(tmp_path).format()

    assert first == second
