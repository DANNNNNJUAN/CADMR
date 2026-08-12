import hashlib
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / (
    "writing/sections/03_cadmr_bench/long30_evidence_rebase/"
    "stale_aligned_statistics_relocation"
)
ADOPTION = SOURCE / "human_adoption"
SECTION03 = ROOT / "writing/sections/03_cadmr_bench/final.md"
APPENDIX_E = ROOT / (
    "writing/sections/10_appendix/draft_parts/"
    "APPENDIX-E-LONG30-RELEASE-STATISTICS.md"
)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_two_explicit_accept_revision_decisions_are_materialized():
    records = [
        json.loads(line)
        for line in (ADOPTION / "human_review_completed.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]

    assert [record["review_unit_id"] for record in records] == [
        "S03-STALE-01",
        "APP-E-L30-01",
    ]
    assert all(record["human_decision"] == "ACCEPT_REVISION" for record in records)
    assert all(
        record["decision_source"] == "EXPLICIT_REPOSITORY_OWNER_AUTHORIZATION"
        for record in records
    )


def test_human_adopted_files_are_byte_identical_to_accepted_sources():
    manifest = yaml.safe_load((ADOPTION / "manifest.yaml").read_text(encoding="utf-8"))
    adopted_section = ROOT / manifest["human_adopted_section03_path"]
    adopted_appendix = ROOT / manifest["human_adopted_appendix_e_path"]

    assert digest(adopted_section) == digest(SOURCE / "section03_stale_aligned_revision.md")
    assert digest(adopted_section) == manifest["source_section03_sha256"]
    assert digest(adopted_appendix) == manifest["source_appendix_e_sha256"]
    assert digest(SECTION03) == manifest["source_section03_sha256"]


def test_review_passes_but_stops_before_working_and_final_approval():
    manifest = yaml.safe_load((ADOPTION / "manifest.yaml").read_text(encoding="utf-8"))
    section_state = yaml.safe_load(
        (ROOT / "writing/sections/03_cadmr_bench/section_state.yaml").read_text(encoding="utf-8")
    )

    assert manifest["task_status"] == "COMPLETE"
    assert manifest["review_outcome"] == "PASS"
    assert manifest["human_decisions_recorded"] == 2
    assert manifest["accept_revision_decisions"] == 2
    assert manifest["pending_decisions"] == 0
    assert manifest["section03_human_review"] == "COMPLETED"
    assert manifest["appendix_e_human_review"] == "COMPLETED"
    assert manifest["section03_working_draft_approval"] == "PENDING"
    assert manifest["section03_final_approval"] is False
    assert manifest["overleaf_ready"] is False
    assert manifest["section04_modified"] is False
    assert manifest["long_480_generated"] is False
    assert manifest["experiments_run"] is False
    assert section_state["status"] == "WORKING_DRAFT_APPROVED"
    assert section_state["writing_status"] == "WORKING_DRAFT_APPROVED"
    assert section_state["working_draft_approval"] == "APPROVED"


def test_source_pending_queue_remains_immutable_provenance():
    records = [
        json.loads(line)
        for line in (SOURCE / "human_review_queue.jsonl").read_text(encoding="utf-8").splitlines()
    ]

    assert all(record["human_decision"] == "PENDING" for record in records)
    assert digest(SOURCE / "human_review_queue.jsonl") == (
        "a81e25e012a9f502c36d5e5f9bad4e1eea7c884da78e08b32d9e1cf9c2d7e5c0"
    )


def test_human_adoption_checksums_are_valid():
    for line in (ADOPTION / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        expected, relative = line.split("  ", 1)
        assert digest(ADOPTION / relative) == expected
