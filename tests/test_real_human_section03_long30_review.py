import hashlib
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "writing/sections/03_cadmr_bench/long30_evidence_rebase"
PACKAGE = SOURCE / "human_adoption"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_eight_owner_decisions_are_complete_and_exact():
    records = [
        json.loads(line)
        for line in (PACKAGE / "human_review_completed.jsonl").read_text().splitlines()
        if line
    ]
    assert [record["review_unit_id"] for record in records] == [
        f"S03-L30-{index:02d}" for index in range(1, 9)
    ]
    assert [record["human_decision"] for record in records] == [
        "ACCEPT_REVISION",
        "ACCEPT_REVISION",
        "ACCEPT_REVISION",
        "ACCEPT_REVISION",
        "ACCEPT_REVISION",
        "ACCEPT_REVISION",
        "CORRECT_REVISION",
        "ACCEPT_REVISION",
    ]
    correction = records[6]["corrected_fields"]
    assert len(correction) == 1
    assert correction[0]["field_path"] == "section03_long30_revision.md:77"
    assert correction[0]["final_value"] == (
        "The 79 canonical memory assignments span all five usage states: 34 `USABLE`, "
        "12 `CONSTRAINED`, eight `SUSPENDED`, 14 `STALE`, and 11 `NOISE`."
    )


def test_human_adopted_candidate_has_only_the_authorized_replacement():
    source = (SOURCE / "section03_long30_revision.md").read_text()
    adopted = (PACKAGE / "section03_long30_human_adopted.md").read_text()
    old = (
        "Their state distribution covers all five policies, with 34 `USABLE`, "
        "12 `CONSTRAINED`, eight `SUSPENDED`, 14 `STALE`, and 11 `NOISE` assignments."
    )
    final = (
        "The 79 canonical memory assignments span all five usage states: 34 `USABLE`, "
        "12 `CONSTRAINED`, eight `SUSPENDED`, 14 `STALE`, and 11 `NOISE`."
    )
    assert source.count(old) == 1
    assert adopted == source.replace(old, final, 1)


def test_adoption_manifest_stops_before_merge_final_approval_and_overleaf():
    manifest = yaml.safe_load((PACKAGE / "manifest.yaml").read_text())
    assert manifest["task_status"] == "COMPLETE"
    assert manifest["review_outcome"] == "PASS"
    assert manifest["human_decisions_recorded"] == 8
    assert manifest["pending_decisions"] == 0
    assert manifest["candidate_merged"] is False
    assert manifest["section03_working_draft_approval"] == "PENDING"
    assert manifest["section03_final_approval"] is False
    assert manifest["preview_export_ready"] is False
    assert manifest["overleaf_ready"] is False
    assert manifest["long_480_generated"] is False
    assert manifest["experiments_run"] is False


def test_source_review_package_remains_immutable_after_successor_adoption():
    assert digest(SOURCE / "section03_long30_revision.md") == (
        "1eb4915a573219a78c454f6842146195c548a5b039f5bd2d913f1c3f3729a124"
    )
    assert digest(SOURCE / "human_review/human_review_queue.jsonl") == (
        "f9571c459e5d0bd3f946efab0b1484a35058e12b188b02cccad04e5322a8d27f"
    )
    manifest = yaml.safe_load((PACKAGE / "manifest.yaml").read_text())
    assert manifest["source_package_modified"] is False
    assert manifest["candidate_merged"] is False


def test_human_adoption_checksums_are_valid():
    for line in (PACKAGE / "SHA256SUMS.txt").read_text().splitlines():
        expected, relative = line.split("  ", 1)
        assert digest(PACKAGE / relative) == expected
