import hashlib
import json
import re
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "writing/sections/03_cadmr_bench/evidence_bounded_draft_completion"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_authority_and_core_statistics_are_verified():
    expected = {
        "manifest.yaml": "06f70df586eac78ecd0f6eeaf416828bb7fa0d4ac97d9b4318c04849c4b3c5b8",
        "protocol_specification.yaml": "647da023a3bf52a8c39dcc24a3385d0f1d8e8af5602981caaffe3ab645653f30",
        "protocol_rule_ledger.jsonl": "4428541fc8f000da8a683a2ffb0800807bc1e390de2920c714d9a48ccb22a016",
        "core_post_lock_audit_report.json": "469be7bbc2685b80372d8de9720cedab7df2779d7d3c058419a3dc344d7059ab",
        "SHA256SUMS.txt": "9184e534eeb472eb18e99155166d8145cdd7a444c55194588aaa6da026ad7b33",
    }
    protocol = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/long_v7r3_protocol_lock"
    assert {name: digest(protocol / name) for name in expected} == expected
    stats = json.loads((PACKAGE / "section03_core_statistics_verification.json").read_text())
    assert stats["status"] == "PASS"
    assert stats["counts"]["records"] == 480
    assert stats["counts"]["memory_distribution"] == {"2": 192, "3": 218, "4": 70, "5": 0}
    assert stats["counts"]["pair_groups"] == 72
    assert stats["counts"]["probes"] == 1440


def test_manuscript_structure_language_and_long_boundary():
    text = (PACKAGE / "section03_working_draft.md").read_text()
    assert text.startswith("# 3 CADMR-Bench: Evaluating Memory Usability for Compositional Action")
    assert len(re.findall(r"^## 3\.[1-5]", text, re.MULTILINE)) == 5
    assert "480" in text and "1,440" in text and "192 / 218 / 70" in text
    for term in ["PENDING", "BLOCKED", "PLACEHOLDER", "TODO", "PILOT", "UNFINISHED",
                 "INCOMPLETE", "READY", "LOCKED", "WORKFLOW", "CHECKSUM", "SHA-256"]:
        assert not re.search(rf"\b{re.escape(term)}\b", text, re.IGNORECASE)
    protocol = json.loads((PACKAGE / "section03_long_protocol_claims.json").read_text())
    assert protocol["status"] == "METHOD_ONLY"
    assert protocol["long_histories_generated"] == 0
    assert protocol["realized_statistics_included"] is False


def test_claims_citations_visuals_and_review_separation():
    claims = [json.loads(line) for line in (PACKAGE / "section03_claim_evidence_ledger.jsonl").read_text().splitlines()]
    assert claims and all(item["evidence_status"] == "VERIFIED" for item in claims)
    assert all(item["evidence_artifacts"] for item in claims)
    citations = [json.loads(line) for line in (PACKAGE / "section03_citation_ledger.jsonl").read_text().splitlines()]
    keys = {item["citation_key"] for item in citations}
    assert keys == {"stale", "locomo", "longmemeval", "mem2actbench"}
    bib = (ROOT / "references/references.bib").read_text()
    assert all(re.search(rf"^@.*\{{{key},", bib, re.MULTILINE) for key in keys)
    tex = (PACKAGE / "section03_working_draft.tex").read_text()
    assert "\\input{table_usage_states.tex}" in tex
    assert "\\input{table_core_composition.tex}" in tex
    assert "\\input{figure_construction_pipeline.tex}" in tex
    queue = [json.loads(line) for line in (PACKAGE / "human_review/human_review_queue.jsonl").read_text().splitlines()]
    assert len(queue) == 8
    assert all(item["human_decision"] == "PENDING" for item in queue)
    assert {choice for item in queue for choice in item["allowed_decisions"]} == {
        "ACCEPT", "CORRECT_AND_ACCEPT", "REJECT_AND_REVISE"
    }


def test_compilation_immutability_and_checksums_pass():
    compilation = json.loads((PACKAGE / "section03_compilation_report.json").read_text())
    assert compilation["status"] == "PASS"
    assert compilation["pdf_pages"] == 3
    assert compilation["undefined_references"] == 0
    assert compilation["missing_files"] == 0
    assert compilation["duplicate_labels"] == 0
    assert compilation["overfull_boxes"] == 0
    immutability = json.loads((PACKAGE / "section03_source_immutability.json").read_text())
    assert immutability["status"] == "PASS"
    manifest = yaml.safe_load((PACKAGE / "manifest.yaml").read_text())
    assert manifest["section03_human_review"] == "PENDING"
    assert manifest["section03_final_approval"] is False
    assert manifest["long_dataset_status"] == "NOT_GENERATED"
    for line in (PACKAGE / "SHA256SUMS.txt").read_text().splitlines():
        expected, relative = line.split("  ", 1)
        assert digest(PACKAGE / relative) == expected
