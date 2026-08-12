import hashlib
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
ADOPTION = ROOT / (
    "writing/sections/03_cadmr_bench/long30_evidence_rebase/"
    "human_adoption/working_draft_adoption"
)
CANDIDATE = ROOT / (
    "writing/sections/03_cadmr_bench/long30_evidence_rebase/"
    "human_adoption/section03_long30_human_adopted.md"
)
EXPECTED = "4b63f5c82c8796e30c4d79c531c5624a94e823d6e22e218e7686f696d3408951"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_historical_approved_candidate_remains_checksum_bound():
    assert digest(CANDIDATE) == EXPECTED


def test_working_draft_adoption_stops_before_final_and_overleaf_approval():
    manifest = yaml.safe_load((ADOPTION / "manifest.yaml").read_text())
    assert manifest["task_status"] == "COMPLETE"
    assert manifest["human_approval"] == "APPROVED"
    assert manifest["candidate_promoted_byte_identically"] is True
    assert manifest["scientific_wording_changed_during_promotion"] is False
    assert manifest["section_status"] == "WORKING_DRAFT_APPROVED"
    assert manifest["working_draft_approval"] == "APPROVED"
    assert manifest["final_approval"] == "PENDING"
    assert manifest["preview_export_ready"] is False
    assert manifest["overleaf_ready"] is False
    assert manifest["appendices_modified"] is False
    assert manifest["long_480_generated"] is False
    assert manifest["experiments_run"] is False


def test_working_draft_adoption_checksums_are_valid():
    for line in (ADOPTION / "SHA256SUMS.txt").read_text().splitlines():
        expected, relative = line.split("  ", 1)
        assert digest(ADOPTION / relative) == expected
