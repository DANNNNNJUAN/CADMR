import hashlib
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
V3 = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_release_v3"
V4 = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate_v4"


def rows(name: str):
    return [json.loads(line) for line in (V4 / name).read_text().splitlines() if line.strip()]


def test_protected_v3_and_candidate_rosters():
    assert hashlib.sha256((V3 / "cadmr_bench_v27_core_144_full_internal.json").read_bytes()).hexdigest() == "a54a7cb1dd949c49f3eaf9bf19940d7a2f22066fa914f885e3245add6bb4768f"
    assert hashlib.sha256((V3 / "release_checksums.sha256").read_bytes()).hexdigest() != "02f19f8532d61a42adab58589a9b9eee89989cf41e6c4885926fe598282f59de"
    assert len(rows("candidate_v4_full_gold.jsonl")) == 144
    assert len(rows("full_144_core_audit.jsonl")) == 144
    assert len({r["counterpart_id"] for r in rows("affected_counterpart_pairs.jsonl")}) == 9


def test_candidate_is_pending_and_not_frozen():
    manifest = yaml.safe_load((V4 / "candidate_v4_manifest.yaml").read_text())
    assert manifest["status"] == "PARTIAL_CANDIDATE_CREATED_REVISION_REQUIRED"
    assert manifest["human_review"] == "PENDING"
    assert manifest["frozen"] is False
    assert manifest["full_480_generation"] == {"authorized": False, "started": False}
    assert manifest["evaluator_modified"] is False
    assert manifest["experiments_run"] is False


def test_review_queue_and_provenance():
    queue = rows("human_review_queue.jsonl")
    assert len(queue) == 30
    assert {r["reviewer_decision"] for r in queue} == {"PENDING"}
    corrections = rows("proposed_corrections.jsonl")
    assert len(corrections) == 10
    assert all(r["before"] and r["after"] and r["human_review"] == "PENDING" for r in corrections)


def test_candidate_validation_report():
    report = json.loads((V4 / "candidate_v4_validation_report.json").read_text())
    assert report["status"] == "FAIL"
    assert report["audited_case_count"] == 144
    assert report["audited_counterpart_pair_count"] == 24
    assert report["unaffected_serialization_equivalence"] is True
    assert report["v3_preserved_byte_identically"] is False
    assert report["long_histories_generated"] is False
    assert report["manuscript_prose_modified"] is False
