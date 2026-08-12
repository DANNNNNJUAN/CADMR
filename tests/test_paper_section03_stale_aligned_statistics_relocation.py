import hashlib
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / (
    "writing/sections/03_cadmr_bench/long30_evidence_rebase/"
    "stale_aligned_statistics_relocation"
)
SECTION03 = ROOT / "writing/sections/03_cadmr_bench/final.md"
MERGED = ROOT / "writing/sections/03_cadmr_bench/merged_draft.md"
APPENDIX_E = ROOT / (
    "writing/sections/10_appendix/draft_parts/"
    "APPENDIX-E-LONG30-RELEASE-STATISTICS.md"
)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_section03_removes_concentrated_release_statistics_but_keeps_design_scale():
    text = SECTION03.read_text(encoding="utf-8")

    assert "## 3.5 Validation and Reporting Boundary" in text
    assert "Detailed release composition" in text
    assert "Appendix E" in text
    assert "## 3.5 Dataset Composition and Validation" not in text
    assert "Table 2: Verified composition" not in text
    assert "30 histories and 1,800 sessions" not in text
    assert "1,646 / 128 / 26" not in text
    assert "0.683684" not in text
    assert "15 passing gates" not in text

    # Construction scale remains part of the benchmark definition.
    assert "visible 60-session interaction history" in text
    assert "across 60 sessions" in text


def test_detailed_release_statistics_are_preserved_in_adopted_appendix_e():
    text = APPENDIX_E.read_text(encoding="utf-8")

    for required in [
        "30 histories and 1,800 sessions",
        "1,646 / 128 / 26",
        "79 canonical memory assignments",
        "15 passing gates",
        "0.683684",
        "## CITATION REQUESTS — SEND TO CHATGPT",
        "None. This appendix uses checksum-bound repository evidence",
    ]:
        assert required in text
    assert "Status: WORKING-DRAFT APPROVED — FINAL APPROVAL PENDING" in text


def test_revised_section03_is_canonical_and_review_is_pending():
    manifest = yaml.safe_load((PACKAGE / "manifest.yaml").read_text(encoding="utf-8"))
    candidate = ROOT / manifest["revised_section03_path"]

    assert digest(candidate) == manifest["revised_section03_sha256"]
    assert digest(MERGED) == manifest["revised_section03_sha256"]
    assert digest(SECTION03) == manifest["revised_section03_sha256"]
    historical_appendix = PACKAGE / "human_adoption/appendix_e_long30_human_adopted.md"
    assert digest(historical_appendix) == manifest["appendix_e_draft_sha256"]
    assert manifest["section04_modified"] is False
    assert manifest["citation_keys_modified"] is False
    assert manifest["dataset_or_results_modified"] is False
    assert manifest["human_review_completed"] == 0
    assert manifest["human_review_pending"] == 2
    assert manifest["working_draft_approval"] == "PENDING"
    assert manifest["final_approval"] is False
    assert manifest["overleaf_ready"] is False


def test_relocation_review_queue_is_all_pending():
    records = [
        json.loads(line)
        for line in (PACKAGE / "human_review_queue.jsonl").read_text(encoding="utf-8").splitlines()
    ]

    assert [record["review_unit_id"] for record in records] == [
        "S03-STALE-01",
        "APP-E-L30-01",
    ]
    assert all(record["human_decision"] == "PENDING" for record in records)


def test_relocation_checksums_are_valid():
    for line in (PACKAGE / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        expected, relative = line.split("  ", 1)
        if relative == (
            "writing/sections/10_appendix/draft_parts/"
            "APPENDIX-E-LONG30-RELEASE-STATISTICS.md"
        ):
            # The historical checksum binds the accepted pre-adoption snapshot;
            # the canonical Appendix E now differs only by its authorized status line.
            path = PACKAGE / "human_adoption/appendix_e_long30_human_adopted.md"
        else:
            path = ROOT / relative if relative.startswith("writing/") else PACKAGE / relative
        assert digest(path) == expected
