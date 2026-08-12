from pathlib import Path
import sys

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import citation_workflow
import paper_workflow
import validate_writing_workflow


def _load(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _dump(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")


def _bootstrap(tmp_path):
    paper_workflow.bootstrap(tmp_path)
    return tmp_path / "writing"


def _request(status="MISSING", keys=None):
    return {
        "request_id": "CITE-TEST-001",
        "exact_sentence": "A sentence requiring support.",
        "section_id": "01_introduction",
        "task_id": "INTRO-T02",
        "paragraph_id": "INTRO-P01",
        "claim_type": "BACKGROUND",
        "evidence_needed": "A directly supporting source.",
        "candidate_papers": ["Candidate only"],
        "preferred_source_types": ["primary paper"],
        "current_placeholder": "TODO-CITATION",
        "sensitivity": "REQUIRED",
        "status": status,
        "verified_citation_keys": keys or [],
        "narrow_if_unsupported": "Narrow the sentence.",
    }


def _prepare_intro_for_working_approval(tmp_path):
    writing = tmp_path / "writing"
    tasks_data = _load(writing / "task_registry.yaml")
    for task in tasks_data["tasks"]:
        if task["task_id"] in {f"INTRO-T{i:02d}" for i in range(1, 10)}:
            task["status"] = "COMPLETE"
            output = tmp_path / task["output_path"]
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text("Completed task output with sufficient substantive content.\n", encoding="utf-8")
            if task["task_id"] == "INTRO-T08":
                task["review_outcome"] = "PASS"
    _dump(writing / "task_registry.yaml", tasks_data)
    final_path = writing / "sections" / "01_introduction" / "final.md"
    final_path.write_text(
        "# Introduction\n\nA substantive working draft remains usable. TODO-CITATION TODO-EVIDENCE "
        "These markers are intentionally allowed before final approval.\n",
        encoding="utf-8",
    )
    section_data = _load(writing / "section_registry.yaml")
    paper_workflow._sync_section_after_task_transition(
        "01_introduction", section_data, tasks_data["tasks"], tmp_path
    )


def test_missing_request_is_valid_and_candidate_is_not_verified(tmp_path):
    writing = _bootstrap(tmp_path)
    _dump(
        writing / "citation_requests.yaml",
        {"schema_version": "1.0.0", "citation_requests": [_request()]},
    )

    result = validate_writing_workflow.validate_workflow(tmp_path)

    assert result.errors == []
    assert citation_workflow.generate_request_package(tmp_path).count("CITE-TEST-001") == 1


def test_missing_request_does_not_block_drafting_task_completion(tmp_path):
    writing = _bootstrap(tmp_path)
    _dump(
        writing / "citation_requests.yaml",
        {"schema_version": "1.0.0", "citation_requests": [_request()]},
    )
    output = writing / "sections" / "01_introduction" / "draft_parts" / "INTRO-T01.md"
    output.write_text("Substantive evidence inventory with TODO-CITATION preserved.\n", encoding="utf-8")

    paper_workflow.transition_task("INTRO-T01", "COMPLETE", tmp_path)

    task = _load(writing / "task_registry.yaml")["tasks"][0]
    assert task["status"] == "COMPLETE"


def test_verified_request_requires_registered_key(tmp_path):
    writing = _bootstrap(tmp_path)
    _dump(
        writing / "citation_requests.yaml",
        {"schema_version": "1.0.0", "citation_requests": [_request("VERIFIED", ["missing_key"])]},
    )

    result = validate_writing_workflow.validate_workflow(tmp_path)

    assert any("unknown verified citation key missing_key" in error for error in result.errors)


def test_verified_request_without_key_fails(tmp_path):
    writing = _bootstrap(tmp_path)
    _dump(
        writing / "citation_requests.yaml",
        {"schema_version": "1.0.0", "citation_requests": [_request("VERIFIED")]},
    )

    result = validate_writing_workflow.validate_workflow(tmp_path)

    assert any("VERIFIED request requires verified_citation_keys" in error for error in result.errors)


def test_missing_exact_sentence_fails(tmp_path):
    writing = _bootstrap(tmp_path)
    request = _request()
    request["exact_sentence"] = ""
    _dump(
        writing / "citation_requests.yaml",
        {"schema_version": "1.0.0", "citation_requests": [request]},
    )

    result = validate_writing_workflow.validate_workflow(tmp_path)

    assert any("exact_sentence is required" in error for error in result.errors)


def test_duplicate_request_ids_fail(tmp_path):
    writing = _bootstrap(tmp_path)
    _dump(
        writing / "citation_requests.yaml",
        {"schema_version": "1.0.0", "citation_requests": [_request(), _request()]},
    )

    result = validate_writing_workflow.validate_workflow(tmp_path)

    assert any("Duplicate citation request ID" in error for error in result.errors)


def test_unknown_request_status_fails(tmp_path):
    writing = _bootstrap(tmp_path)
    request = _request()
    request["status"] = "PAPER_NAME_LOOKS_GOOD"
    _dump(
        writing / "citation_requests.yaml",
        {"schema_version": "1.0.0", "citation_requests": [request]},
    )

    result = validate_writing_workflow.validate_workflow(tmp_path)

    assert any("unknown citation request status" in error for error in result.errors)


def test_import_preserves_exact_supplied_metadata_and_bibtex(tmp_path):
    writing = _bootstrap(tmp_path)
    _dump(
        writing / "citation_requests.yaml",
        {"schema_version": "1.0.0", "citation_requests": [_request()]},
    )
    package = tmp_path / "supplied.yaml"
    supplied = {
        "request_id": "CITE-TEST-001",
        "verification_completed": True,
        "citation_key": "supplied_key",
        "title": "Supplied fixture title",
        "authors": ["Supplied fixture author"],
        "year": "SUPPLIED",
        "metadata_sources": ["local-human-verified-fixture"],
        "bibtex": "@misc{supplied_key, note={Supplied fixture}}",
        "support_assessment": "DIRECT",
        "insert_citation": True,
    }
    for name in ["final.md", "merged_draft.md"]:
        (writing / "sections" / "01_introduction" / name).write_text(
            "# Introduction\n\nA sentence requiring support.\n",
            encoding="utf-8",
        )
    _dump(package, {"verified_citations": [supplied]})

    citation_workflow.import_verified_citations(package, tmp_path)

    manifest_entry = _load(writing / "citation_manifest.yaml")["verified_citations"][0]
    assert manifest_entry["title"] == supplied["title"]
    assert manifest_entry["authors"] == supplied["authors"]
    assert supplied["bibtex"] in (tmp_path / "references" / "references.bib").read_text(encoding="utf-8")
    assert "A sentence requiring support [@supplied_key]." in (
        writing / "sections" / "01_introduction" / "final.md"
    ).read_text(encoding="utf-8")


def test_import_rejects_unverified_package(tmp_path):
    writing = _bootstrap(tmp_path)
    _dump(
        writing / "citation_requests.yaml",
        {"schema_version": "1.0.0", "citation_requests": [_request()]},
    )
    package = tmp_path / "supplied.yaml"
    _dump(
        package,
        {"verified_citations": [{"request_id": "CITE-TEST-001", "verification_completed": False}]},
    )

    with pytest.raises(SystemExit, match="verification_completed"):
        citation_workflow.import_verified_citations(package, tmp_path)


def test_inserted_request_needs_occurrence_or_explanation(tmp_path):
    writing = _bootstrap(tmp_path)
    manifest = _load(writing / "citation_manifest.yaml")
    manifest["verified_citations"] = [{"citation_key": "known", "verification_status": "VERIFIED"}]
    _dump(writing / "citation_manifest.yaml", manifest)
    _dump(
        writing / "citation_requests.yaml",
        {"schema_version": "1.0.0", "citation_requests": [_request("INSERTED", ["known"])]},
    )

    result = validate_writing_workflow.validate_workflow(tmp_path)

    assert any("exact manuscript occurrence or insertion_explanation" in error for error in result.errors)


def test_audit_records_unsupported_when_support_is_not_registered(tmp_path):
    writing = _bootstrap(tmp_path)
    request = _request("INSERTED", ["known"])
    request["insertion_explanation"] = "Recorded insertion for test."
    manifest = _load(writing / "citation_manifest.yaml")
    manifest["verified_citations"] = [{"citation_key": "known", "verification_status": "VERIFIED"}]
    _dump(writing / "citation_manifest.yaml", manifest)
    _dump(writing / "citation_requests.yaml", {"schema_version": "1.0.0", "citation_requests": [request]})

    counts = citation_workflow.audit_citations(tmp_path)

    audited = _load(writing / "citation_requests.yaml")["citation_requests"][0]
    assert counts["UNSUPPORTED"] == 1
    assert audited["status"] == "AUDITED"
    assert audited["audit_result"] == "UNSUPPORTED"


def test_audited_request_requires_audit_result(tmp_path):
    writing = _bootstrap(tmp_path)
    request = _request("AUDITED", ["known"])
    request["insertion_explanation"] = "Recorded insertion for test."
    manifest = _load(writing / "citation_manifest.yaml")
    manifest["verified_citations"] = [{"citation_key": "known", "verification_status": "VERIFIED"}]
    _dump(writing / "citation_manifest.yaml", manifest)
    _dump(writing / "citation_requests.yaml", {"schema_version": "1.0.0", "citation_requests": [request]})

    result = validate_writing_workflow.validate_workflow(tmp_path)

    assert any("AUDITED request requires a valid audit_result" in error for error in result.errors)


def test_working_approval_allows_pending_citations_and_evidence(tmp_path):
    writing = _bootstrap(tmp_path)
    _prepare_intro_for_working_approval(tmp_path)
    paper_workflow.set_section_readiness(
        "01_introduction",
        citation_status="CITATION_PENDING",
        evidence_status="EVIDENCE_PENDING",
        root=tmp_path,
    )

    paper_workflow.approve_section("01_introduction", confirm_human_approval=True, root=tmp_path)

    section = _load(writing / "section_registry.yaml")["sections"][1]
    assert section["writing_status"] == "WORKING_DRAFT_APPROVED"
    assert section["citation_status"] == "CITATION_PENDING"
    assert section["evidence_status"] == "EVIDENCE_PENDING"
    assert section["final_approval"] == "PENDING"


def test_final_approval_rejects_pending_citations_and_evidence(tmp_path):
    _bootstrap(tmp_path)
    _prepare_intro_for_working_approval(tmp_path)
    paper_workflow.set_section_readiness(
        "01_introduction",
        citation_status="CITATION_PENDING",
        evidence_status="EVIDENCE_PENDING",
        root=tmp_path,
    )
    paper_workflow.approve_section("01_introduction", confirm_human_approval=True, root=tmp_path)

    with pytest.raises(SystemExit, match="citation_status must be CITATION_COMPLETE"):
        paper_workflow.final_approve_section(
            "01_introduction", confirm_human_approval=True, root=tmp_path
        )
