import hashlib
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
FACTORY = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_factory/core_prod_factory_remaining_420"
SOURCE_QUEUE = FACTORY / "human_adjudication/human_review_queue_416.jsonl"
OUT = FACTORY / "ai_adjudication_assist"


def load_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_authority_preflight_fails_closed_on_pair_037_orphan():
    report = json.loads((OUT / "authority_preflight_report.json").read_text())
    assert report["status"] == "REVISION_REQUIRED"
    assert report["actual"]["reviewer_final_candidates"] == 416
    assert report["actual"]["pending_human_decisions"] == 416
    assert report["actual"]["standard_candidates"] == 246
    assert report["actual"]["high_risk_candidates"] == 170
    assert report["actual"]["complete_pair_units"] == 70
    assert report["actual"]["orphaned_pair_members"] == 1
    assert report["orphan_details"] == [{
        "pair_group": "PAIR-037",
        "member_count": 1,
        "members": [{
            "slot_id": "F420-0257",
            "case_uid": "cadmr-v28-f420-0257-a13",
            "pair_role": "BASE",
            "reviewer_decision": "DIRECTLY_REPAIRABLE",
            "human_decision": "PENDING",
        }],
    }]


def test_no_adjudicator_or_consensus_output_was_created():
    manifest = yaml.safe_load((OUT / "manifest.yaml").read_text())
    assert manifest["status"] == "REVISION_REQUIRED"
    assert manifest["authority_preflight"] == "FAIL"
    assert manifest["ai_recommendations_created"] == 0
    assert manifest["adjudicator_shards_started"] == 0
    assert manifest["consensus_merger_started"] is False
    assert not (OUT / "ai_recommendations_416.jsonl").exists()
    assert not (OUT / "jobs").exists()


def test_authoritative_queue_is_unchanged_and_all_decisions_pending():
    queue = load_jsonl(SOURCE_QUEUE)
    report = json.loads((OUT / "source_immutability_report.json").read_text())
    assert hashlib.sha256(SOURCE_QUEUE.read_bytes()).hexdigest() == "1d20280f5eceb503c0b5b81747f2bb442fa68b61aadb57e83c196eea0a5e4033"
    assert len(queue) == 416
    assert all(row["human_decision"] == "PENDING" for row in queue)
    assert report["status"] == "PASS"
    assert report["changed_files"] == []
    assert report["human_decisions_modified"] == 0


def test_prohibited_actions_remain_false():
    manifest = yaml.safe_load((OUT / "manifest.yaml").read_text())
    assert manifest["human_approval_inferred"] is False
    assert manifest["human_approval_fabricated"] is False
    assert manifest["replacements_generated"] == 0
    assert manifest["cases_frozen"] == 0
    assert manifest["long_generation_started"] is False
    assert manifest["evaluator_modified"] is False
    assert manifest["experiments_run"] is False
    assert manifest["results_modified"] is False
    assert manifest["citations_modified"] is False
    assert manifest["manuscript_modified"] is False


def test_output_checksums_pass():
    for line in (OUT / "SHA256SUMS.txt").read_text().splitlines():
        expected, name = line.split("  ", 1)
        assert hashlib.sha256((OUT / name).read_bytes()).hexdigest() == expected
