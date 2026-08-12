import hashlib
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = ROOT / "writing/sections/10_appendix/long30_construction_details"
ADOPTION = SOURCE_ROOT / "human_adoption"
SOURCE_DRAFT = ROOT / (
    "writing/sections/10_appendix/draft_parts/"
    "APPENDIX-B-LONG30-CONSTRUCTION-DETAILS.md"
)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_six_owner_decisions_are_materialized_exactly():
    records = [
        json.loads(line)
        for line in (ADOPTION / "human_review_completed.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line
    ]

    assert [record["review_unit_id"] for record in records] == [
        "APP-B-L30-01",
        "APP-B-L30-02",
        "APP-B-L30-03",
        "APP-B-L30-04",
        "APP-B-L30-05",
        "APP-B-L30-06",
    ]
    assert all(record["human_decision"] == "ACCEPT_REVISION" for record in records)
    assert all(
        record["decision_source"] == "EXPLICIT_REPOSITORY_OWNER_AUTHORIZATION"
        for record in records
    )


def test_human_adopted_appendix_is_byte_identical():
    manifest = yaml.safe_load((ADOPTION / "manifest.yaml").read_text(encoding="utf-8"))
    adopted = ADOPTION / "appendix_b_long30_human_adopted.md"

    assert digest(adopted) == manifest["source_appendix_b_sha256"]
    assert manifest["appendix_b_text_modified_during_review"] is False
    assert manifest["source_package_modified"] is False


def test_review_is_complete_but_adoption_and_final_approval_are_pending():
    manifest = yaml.safe_load((ADOPTION / "manifest.yaml").read_text(encoding="utf-8"))
    state = yaml.safe_load(
        (ROOT / "writing/sections/10_appendix/section_state.yaml").read_text(encoding="utf-8")
    )

    assert manifest["task_status"] == "COMPLETE"
    assert manifest["review_outcome"] == "PASS"
    assert manifest["human_decisions_recorded"] == 6
    assert manifest["accept_revision_decisions"] == 6
    assert manifest["pending_decisions"] == 0
    assert manifest["appendix_b_human_review"] == "COMPLETED"
    assert manifest["appendix_b_working_draft_approval"] == "PENDING"
    assert manifest["appendix_b_final_approval"] is False
    assert manifest["overleaf_ready"] is False
    assert manifest["section03_modified"] is False
    assert manifest["appendix_e_modified"] is False
    assert manifest["section04_modified"] is False
    assert manifest["long_480_generated"] is False
    assert manifest["experiments_run"] is False
    working_adoption = ADOPTION / "working_draft_adoption/manifest.yaml"
    if working_adoption.is_file():
        assert state["status"] == "WORKING_DRAFT_APPROVED"
        assert state["working_draft_approval"] == "APPROVED"
    else:
        assert state["status"] == "INTERNAL_REVIEW_DONE"
        assert state["working_draft_approval"] == "PENDING"
    assert state["final_approval"] == "PENDING"


def test_human_review_checksums_are_valid():
    for line in (ADOPTION / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        expected, relative = line.split("  ", 1)
        assert digest(ADOPTION / relative) == expected
