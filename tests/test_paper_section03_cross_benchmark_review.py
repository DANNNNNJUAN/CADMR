import hashlib
import json
import re
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "writing/sections/03_cadmr_bench/cross_benchmark_scientific_review"
SOURCE = ROOT / "writing/sections/03_cadmr_bench/evidence_bounded_draft_completion"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_authority_and_source_draft_remain_immutable():
    assert digest(SOURCE / "SHA256SUMS.txt") == (
        "1fcec994a21404dca8bd3c905fdd3944143daf60454ad7aa63fbb945b3d77e0b"
    )
    assert digest(SOURCE / "human_review/SHA256SUMS.txt") == (
        "e535a0bccff5bdfeb973f7e5f1f8b09563b41518cf629febf702a30629f98f3b"
    )
    immutability = json.loads((PACKAGE / "section03_source_immutability.json").read_text())
    assert immutability["status"] == "PASS"
    assert immutability["merged_draft_sha256_before"] == immutability[
        "merged_draft_sha256_after"
    ]
    # The review task preserved the then-authoritative draft. A later,
    # checksum-bound real-human approval may legitimately promote its successor.
    approval_manifest = PACKAGE / "human_adoption/working_draft_approval/manifest.yaml"
    if approval_manifest.is_file():
        approval = yaml.safe_load(approval_manifest.read_text())
        assert digest(ROOT / "writing/sections/03_cadmr_bench/merged_draft.md") == (
            approval["approved_candidate_sha256"]
        )
    else:
        assert (
            ROOT / "writing/sections/03_cadmr_bench/merged_draft.md"
        ).read_bytes() == (SOURCE / "section03_working_draft.md").read_bytes()


def test_revision_preserves_claims_citations_and_scientific_identity():
    text = (PACKAGE / "section03_cross_benchmark_revision.md").read_text()
    assert text.startswith("# 3 CADMR-Bench: Evaluating Memory Usability")
    assert len(re.findall(r"^## 3\.[1-5]", text, re.MULTILINE)) == 5
    assert "compositional authorization of memory-grounded action" in text
    citations = set(re.findall(r"@([A-Za-z0-9_:-]+)", text))
    assert citations == {"stale", "locomo", "longmemeval", "mem2actbench"}
    claims = [
        json.loads(line)
        for line in (PACKAGE / "section03_claim_evidence_revalidation.jsonl")
        .read_text().splitlines()
    ]
    assert len(claims) == 17
    assert all(item["revalidation_status"] == "VERIFIED" for item in claims)
    quality = json.loads((PACKAGE / "section03_quality_report.json").read_text())
    assert quality["status"] == "PASS"
    assert quality["changed_core_facts"] == 0
    assert quality["unsupported_long_statistics"] == 0
    assert quality["false_single_label_delta_claim"] is False


def test_comparative_review_is_non_imitative_and_complete():
    rows = json.loads((PACKAGE / "comparative_architecture_matrix.json").read_text())
    names = {row["reference_paper"] for row in rows}
    assert {
        "STALE", "LongMemEval", "LoCoMo", "AMemGym",
        "Mem2ActBench", "LoCoMo-Plus", "ImplicitMemBench",
    } <= names
    decisions = {row["recommendation"] for row in rows}
    assert {
        "BORROW_ARCHITECTURAL_PRINCIPLE",
        "ADAPT_TO_CADMR",
        "REJECT_AS_INCOMPATIBLE",
        "NO_REVISION_NEEDED",
    } <= decisions
    non_imitation = (PACKAGE / "non_imitation_audit.md").read_text()
    assert "Result: **PASS**" in non_imitation
    paragraph_records = [
        json.loads(line)
        for line in (PACKAGE / "paragraph_recommendation_ledger.jsonl")
        .read_text().splitlines()
    ]
    assert len(paragraph_records) >= 20
    assert {"VIS-T1", "VIS-F1", "VIS-T2"} <= {
        item["component_id"] for item in paragraph_records
    }


def test_human_review_compilation_and_checksums():
    queue = [
        json.loads(line)
        for line in (PACKAGE / "human_review/human_review_queue.jsonl")
        .read_text().splitlines()
    ]
    assert len(queue) == 10
    assert all(item["human_decision"] == "PENDING" for item in queue)
    assert {item["review_unit_id"] for item in queue} == {
        f"S03-CBR-{index:02d}" for index in range(1, 11)
    }
    compilation = json.loads((PACKAGE / "section03_compilation_report.json").read_text())
    assert compilation["status"] == "PASS"
    assert compilation["pdf_pages"] == 3
    assert compilation["undefined_references"] == 0
    assert compilation["missing_files"] == 0
    assert compilation["duplicate_labels"] == 0
    assert compilation["overfull_boxes"] == 0
    budget = json.loads((PACKAGE / "section03_word_page_budget.json").read_text())
    assert budget["status"] == "PASS"
    assert 1700 <= budget["revised_word_count"] <= 2100
    for checksum_file, base in [
        (PACKAGE / "SHA256SUMS.txt", PACKAGE),
        (PACKAGE / "human_review/SHA256SUMS.txt", PACKAGE / "human_review"),
    ]:
        for line in checksum_file.read_text().splitlines():
            expected, relative = line.split("  ", 1)
            assert digest(base / relative) == expected


def test_manifest_stops_before_human_approval_and_section4():
    manifest = yaml.safe_load((PACKAGE / "manifest.yaml").read_text())
    assert manifest["task_status"] == "PAPER_SECTION03_CROSS_BENCHMARK_REVIEW_READY"
    assert manifest["original_section03_status"] == "SECTION03_WORKING_DRAFT_COMPLETE"
    assert manifest["revision_candidate_status"] == "HUMAN_REVIEW_PENDING"
    assert manifest["section03_human_review"] == "PENDING"
    assert manifest["section03_final_approval"] is False
    assert manifest["section04_status"] == "NOT_STARTED"
    assert manifest["long_dataset_status"] == "NOT_GENERATED"
    assert manifest["human_decisions_modified"] == 0
    assert manifest["next_authorized_task"] == (
        "REAL-HUMAN-SECTION03-CROSS-BENCHMARK-REVIEW"
    )
