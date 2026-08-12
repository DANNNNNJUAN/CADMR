import hashlib
import json
import re
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "writing/sections/03_cadmr_bench/cross_benchmark_scientific_review"
PACKAGE = SOURCE / "human_adoption"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_authority_and_prior_candidates_are_immutable():
    assert digest(SOURCE / "SHA256SUMS.txt") == (
        "00f2a7dcc9bfaab60ad046006278b283dd5b6aabb8c6e17573534e18d7a422d2"
    )
    assert digest(SOURCE / "human_review/SHA256SUMS.txt") == (
        "a1e98dd34a6ed208c4047faa302388366e068451064662605cf598b2f8749e65"
    )
    assert digest(SOURCE / "human_review/human_review_queue.jsonl") == (
        "144e9f1c65a8011dd634f5531976b72f424df8eeb81c7eb4199ae686f8f45368"
    )
    immutability = json.loads((PACKAGE / "section03_source_immutability.json").read_text())
    assert immutability["status"] == "PASS"
    assert immutability["authoritative_working_draft_modified"] is False
    assert immutability["prior_revision_modified"] is False
    assert immutability["candidate_merged"] is False


def test_ten_exact_human_decisions_are_materialized():
    rows = [
        json.loads(line)
        for line in (PACKAGE / "reviewer_return/reviewed_human_review_queue.jsonl")
        .read_text().splitlines()
    ]
    decisions = {row["review_unit_id"]: row["human_decision"] for row in rows}
    assert decisions == {
        "S03-CBR-01": "ACCEPT_REVISION",
        "S03-CBR-02": "CORRECT_REVISION",
        "S03-CBR-03": "CORRECT_REVISION",
        "S03-CBR-04": "ACCEPT_REVISION",
        "S03-CBR-05": "CORRECT_REVISION",
        "S03-CBR-06": "ACCEPT_REVISION",
        "S03-CBR-07": "ACCEPT_REVISION",
        "S03-CBR-08": "ACCEPT_REVISION",
        "S03-CBR-09": "CORRECT_REVISION",
        "S03-CBR-10": "ACCEPT_REVISION",
    }
    assert "PENDING" not in decisions.values()
    corrections = [
        json.loads(line)
        for line in (PACKAGE / "reviewer_return/owner_corrections.jsonl")
        .read_text().splitlines()
    ]
    assert {row["review_unit"] for row in corrections} == {
        "S03-CBR-02", "S03-CBR-03", "S03-CBR-05", "S03-CBR-09"
    }
    assert all(not row["semantic_claim_changed"] for row in corrections)
    assert all(not row["citation_changed"] for row in corrections)


def test_notation_evidence_probe_and_usage_corrections_are_exact():
    text = (PACKAGE / "section03_human_adopted_revision.md").read_text()
    assert "x=(H,M,q,E,C)" in text
    assert "z_i=(r_i,v_i,t_i,a_i,c_i)" in text
    assert "u_i=g(z_i;E,C,q)" in text
    assert r"\pi_i=h(u_i)" in text
    assert "usage state $z_i$" not in text
    assert "not hidden evidence or extra information" in text
    assert "rubrics may not introduce hidden facts" in text
    assert "natural interaction rather than annotation language" in text
    assert "referent ambiguity can leave it unsupported or unresolved" in text
    assert "referent ambiguity makes it false" not in text
    suspended = (
        "Cannot support the affected action now; use may resume only after the stated "
        "reactivation condition is satisfied."
    )
    assert suspended in text
    assert suspended in (PACKAGE / "table_usage_states_human_adopted.tex").read_text()


def test_core_totals_citations_compilation_and_checksums():
    text = (PACKAGE / "section03_human_adopted_revision.md").read_text()
    assert set(re.findall(r"@([A-Za-z0-9_:-]+)", text)) == {
        "stale", "locomo", "longmemeval", "mem2actbench"
    }
    for value in ["480 cases", "144 paired records", "336 records are unpaired",
                  "192 two-memory", "218 three-memory", "70 four-memory", "1,440 probes"]:
        assert value in text
    compilation = json.loads((PACKAGE / "section03_compilation_report.json").read_text())
    assert compilation["status"] == "PASS"
    assert compilation["undefined_references"] == 0
    assert compilation["missing_files"] == 0
    validation = json.loads((PACKAGE / "section03_validation_report.json").read_text())
    assert validation["status"] == "PASS"
    assert all(validation["checks"].values())
    for checksum_file, base in [
        (PACKAGE / "SHA256SUMS.txt", PACKAGE),
        (PACKAGE / "reviewer_return/HUMAN_REVIEW_SHA256SUMS.txt", PACKAGE / "reviewer_return"),
    ]:
        for line in checksum_file.read_text().splitlines():
            expected, relative = line.split("  ", 1)
            assert digest(base / relative) == expected


def test_manifest_stops_before_approval_merge_and_long_generation():
    manifest = yaml.safe_load((PACKAGE / "manifest.yaml").read_text())
    assert manifest["task_status"] == "COMPLETE"
    assert manifest["review_outcome"] == "PASS"
    assert manifest["human_review_units"] == 10
    assert manifest["human_decisions_recorded"] == 10
    assert manifest["corrected_units"] == 4
    assert manifest["section03_human_review"] == "COMPLETED"
    assert manifest["section03_working_draft_approval"] == "PENDING"
    assert manifest["section03_final_approval"] is False
    assert manifest["candidate_merged"] is False
    assert manifest["long_dataset_status"] == "NOT_GENERATED"
    assert manifest["section4_modified"] is False
    assert manifest["experiments_run"] is False
