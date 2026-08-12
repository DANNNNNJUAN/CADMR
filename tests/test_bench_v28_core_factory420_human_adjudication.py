import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
FACTORY = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_factory/core_prod_factory_remaining_420"
OUT = FACTORY / "human_adjudication"


def load_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_queue_covers_all_reviewer_final_candidates_and_stays_pending():
    queue = load_jsonl(OUT / "human_review_queue_416.jsonl")
    assert len(queue) == len({row["slot_id"] for row in queue}) == 416
    assert Counter(row["classification"] for row in queue) == Counter({
        "STANDARD_HUMAN_REVIEW": 246, "HIGH_RISK_HUMAN_REVIEW": 170,
    })
    assert all(row["human_decision"] == "PENDING" for row in queue)
    assert all(row["counts_toward_final_480"] is False for row in queue)
    assert all(row["auditor_advisory"]["advisory_only"] is True for row in queue)
    assert all(row["auditor_advisory"]["is_human_approval"] is False for row in queue)


def test_hard_replacement_authority_is_reviewer_only():
    hard = load_jsonl(OUT / "hard_replacement_queue.jsonl")
    assert len(hard) == 4
    assert {row["slot_id"] for row in hard} == {"F420-0082", "F420-0117", "F420-0118", "F420-0258"}
    assert all(row["replacement_authority"] == "REVIEWER_REJECT_AND_REPLACE" for row in hard)
    assert all(row["auditor_only_rejection"] is False for row in hard)
    assert {row["pair_group"] for row in hard if row["pair_group"]} == {"PAIR-013", "PAIR-037"}


def test_pairs_are_atomic_review_units_without_orphans():
    queue = load_jsonl(OUT / "human_review_queue_416.jsonl")
    by_pair = defaultdict(list)
    for row in queue:
        if row["pair_group"]:
            by_pair[row["pair_group"]].append(row)
    assert len(by_pair) == 71
    assert sum(len(rows) == 2 for rows in by_pair.values()) == 70
    assert len(by_pair["PAIR-037"]) == 1
    report = json.loads((OUT / "pair_restoration_report.json").read_text())
    assert report["complete_pair_review_units"] == 70
    assert report["mixed_candidate_and_hard_context_pair_units"] == 1
    assert report["hard_replacement_only_pair_groups"] == 1
    assert report["restored_pair_members"] == 20
    assert report["orphaned_pair_members"] == 0
    assert report["pairs_split_across_review_units"] == 0
    assert len(list((OUT / "pair_review_cards").glob("PAIR-*.md"))) == 71
    pair_card = (OUT / "pair_review_cards/PAIR-037.md").read_text(encoding="utf-8")
    assert "Returning to L-12" in pair_card
    assert "Three probes with required / forbidden behavior" in pair_card
    assert "Reviewer patch summary" in pair_card
    assert "Principal Intervention And Expected Delta" in pair_card
    assert "HARD_REPLACEMENT_CONTEXT" in pair_card


def test_auditor_only_rejections_return_to_human_review():
    queue = load_jsonl(OUT / "human_review_queue_416.jsonl")
    restored = [row for row in queue if row["auditor_advisory"]["verdict"] != "ACCEPT_FOR_HUMAN_REVIEW"]
    assert len(restored) == 170
    assert all(row["classification"] == "HIGH_RISK_HUMAN_REVIEW" for row in restored)
    hard_slots = {row["slot_id"] for row in load_jsonl(OUT / "hard_replacement_queue.jsonl")}
    assert not hard_slots.intersection(row["slot_id"] for row in restored)


def test_manifest_and_all_output_checksums_pass():
    manifest = yaml.safe_load((OUT / "manifest.yaml").read_text())
    assert manifest["status"] == "HUMAN_ADJUDICATION_QUEUE_READY"
    assert manifest["human_approval"] == "PENDING"
    assert manifest["human_review_candidates"] == 416
    assert manifest["source_factory_byte_identical"] is True
    assert manifest["replacement_generation_started"] is False
    assert manifest["long_generation_started"] is False
    for line in (OUT / "SHA256SUMS.txt").read_text().splitlines():
        expected, name = line.split("  ", 1)
        assert hashlib.sha256((OUT / name).read_bytes()).hexdigest() == expected


def test_original_merger_outputs_remain_superseded_provenance():
    assert len(load_jsonl(FACTORY / "human_review/human_review_queue.jsonl")) == 226
    assert len(load_jsonl(FACTORY / "replacement_pool/replacement_queue.jsonl")) == 194
    report = json.loads((OUT / "classification_report.json").read_text())
    assert report["original_queue_preserved"] is True
    assert report["original_replacement_pool_preserved"] is True
    assert report["human_approval_fabricated"] is False
    assert report["auditor_only_rejected_hard_replacements"] == 0


def test_review_cards_show_history_and_index_links_are_local():
    queue = load_jsonl(OUT / "human_review_queue_416.jsonl")
    unpaired = next(row for row in queue if not row["pair_group"])
    card = FACTORY / unpaired["review_card_path"]
    text = card.read_text(encoding="utf-8")
    assert "## Visible History" in text
    assert any(
        event.get("content", event.get("text", "")) in text
        for event in unpaired["compiled_case"]["visible_history"]
    )
    index = (OUT / "human_review_index.md").read_text(encoding="utf-8")
    assert "](human_adjudication/" not in index
