import hashlib
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
FACTORY = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_factory/"
    "core_prod_factory_remaining_420"
)
SOURCE = FACTORY / "human_adjudication/human_review_queue_416.jsonl"
AUTHORITY = FACTORY / "human_adjudication_v2"
OUT = FACTORY / "ai_adjudication_assist_v2"


def load_jsonl(path):
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def test_successor_authority_removes_only_pair037_base():
    source = load_jsonl(SOURCE)
    successor = load_jsonl(AUTHORITY / "human_review_queue_415.jsonl")
    assert hashlib.sha256(SOURCE.read_bytes()).hexdigest() == (
        "1d20280f5eceb503c0b5b81747f2bb442fa68b61aadb57e83c196eea0a5e4033"
    )
    assert len(source) == 416
    assert len(successor) == 415
    assert all(row["human_decision"] == "PENDING" for row in source)
    assert all(row["human_decision"] == "PENDING" for row in successor)
    source_by_uid = {row["case_uid"]: row for row in source}
    successor_by_uid = {row["case_uid"]: row for row in successor}
    assert set(source_by_uid) - set(successor_by_uid) == {"cadmr-v28-f420-0257-a13"}
    assert all(source_by_uid[uid] == row for uid, row in successor_by_uid.items())


def test_successor_pair_composition_and_preflight():
    queue = load_jsonl(AUTHORITY / "human_review_queue_415.jsonl")
    pairs = {}
    for row in queue:
        if row.get("pair_group"):
            pairs.setdefault(row["pair_group"], []).append(row)
    assert sum(not row.get("pair_group") for row in queue) == 275
    assert sum(len(rows) for rows in pairs.values()) == 140
    assert len(pairs) == 70
    assert all(len(rows) == 2 for rows in pairs.values())
    assert "PAIR-037" not in pairs
    report = json.loads((AUTHORITY / "authority_preflight_report.json").read_text())
    assert report["status"] == "PASS"
    assert report["modified_copied_records"] == 0
    assert report["orphaned_pair_members"] == 0
    assert report["split_pairs"] == 0
    assert report["human_decisions_modified"] == 0
    assert report["human_decisions_pending"] == 415


def test_pair037_governance_and_diff_are_exact():
    governance = json.loads((AUTHORITY / "pair037_atomic_handling.json").read_text())
    decision = governance["governance_decision"]
    handling = governance["handling"]
    assert governance["pair_id"] == "PAIR-037"
    assert decision["pair_atomicity_required"] is True
    assert decision["convert_base_to_unpaired"] is False
    assert decision["independent_human_approval_allowed"] is False
    assert decision["standalone_production_eligible"] is False
    assert decision["status"] == "SUPERSEDED_BY_ATOMIC_PAIR_REPLACEMENT"
    assert decision["counts_toward_final_480"] is False
    assert handling["include_in_successor_ai_queue"] is False
    diff = json.loads((AUTHORITY / "queue_diff.json").read_text())
    assert diff == {
        "added_records": 0,
        "modified_copied_records": 0,
        "removed": [{
            "case_uid": "cadmr-v28-f420-0257-a13",
            "slot_id": "F420-0257",
        }],
        "removed_records": 1,
        "source_records": 416,
        "successor_records": 415,
    }


def test_ai_recommendations_cover_and_partition_successor():
    queue = load_jsonl(AUTHORITY / "human_review_queue_415.jsonl")
    recommendations = load_jsonl(OUT / "ai_recommendations_415.jsonl")
    expected = {row["case_uid"] for row in queue}
    assert len(recommendations) == 415
    assert {row["case_uid"] for row in recommendations} == expected
    assert all("human_decision" not in row for row in recommendations)
    groups = [
        load_jsonl(OUT / f"{name}.jsonl")
        for name in (
            "bulk_confirm_eligible", "bulk_correct_eligible",
            "manual_review_required", "recommend_reject",
        )
    ]
    grouped = [row["case_uid"] for rows in groups for row in rows]
    assert len(grouped) == 415
    assert len(set(grouped)) == 415
    assert set(grouped) == expected


def test_pair_recommendations_are_complete_and_atomic():
    queue = load_jsonl(AUTHORITY / "human_review_queue_415.jsonl")
    recommendations = {
        row["case_uid"]: row for row in load_jsonl(OUT / "ai_recommendations_415.jsonl")
    }
    pairs = {}
    for row in queue:
        if row.get("pair_group"):
            pairs.setdefault(row["pair_group"], []).append(row)
    pair_rows = load_jsonl(OUT / "pair_atomic_recommendations.jsonl")
    assert len(pair_rows) == 70
    assert {row["pair_id"] for row in pair_rows} == set(pairs)
    for members in pairs.values():
        assert len({
            recommendations[member["case_uid"]]["ai_recommendation"]
            for member in members
        }) == 1


def test_corrections_and_patch_sidecar_are_synchronized():
    corrections = load_jsonl(OUT / "bulk_correct_eligible.jsonl")
    patches = load_jsonl(OUT / "suggested_patches.jsonl")
    assert {row["case_uid"] for row in patches} == {row["case_uid"] for row in corrections}
    assert all(row["suggested_json_patch"] for row in corrections)
    assert all(row["suggested_json_patch"] for row in patches)


def test_manifest_and_source_immutability_preserve_governance_boundaries():
    manifest = yaml.safe_load((OUT / "manifest.yaml").read_text())
    report = json.loads((OUT / "source_immutability_report.json").read_text())
    assert manifest["status"] == "AI_ADJUDICATION_RECOMMENDATIONS_READY"
    assert manifest["successor_authority"] == {
        "records": 415,
        "complete_pairs": 70,
        "orphaned_pair_members": 0,
        "human_decisions_pending": 415,
    }
    assert manifest["human_approval"] == {"inferred": False, "fabricated": False}
    assert manifest["human_decisions_modified"] == 0
    assert manifest["replacements_generated"] == 0
    assert manifest["cases_frozen"] == 0
    assert manifest["long_generation_started"] is False
    assert manifest["evaluator_modified"] is False
    assert manifest["experiments_run"] is False
    assert manifest["results_modified"] is False
    assert manifest["citations_modified"] is False
    assert manifest["manuscript_modified"] is False
    assert report["status"] == "PASS"
    assert report["changed_files"] == []
    assert report["original_pending_human_decisions"] == 416
    assert report["successor_pending_human_decisions"] == 415


def test_output_checksums_pass():
    for line in (OUT / "SHA256SUMS.txt").read_text().splitlines():
        expected, name = line.split("  ", 1)
        assert hashlib.sha256((OUT / name).read_bytes()).hexdigest() == expected
