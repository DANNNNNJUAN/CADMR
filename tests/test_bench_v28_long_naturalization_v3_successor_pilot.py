import json
import sys
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "CADMR-Bench/scripts"))
import build_long_v3_naturalized_pilot as v3


def test_v3_successor_meets_frozen_pilot_thresholds(tmp_path):
    before = v3.protected_snapshot()
    output = tmp_path / "v3"
    manifest = v3.run(output)
    assert manifest["status"] == "LONG_V3_SUCCESSOR_PILOT_HUMAN_REVIEW_READY"
    assert manifest["long_480_generated"] is False
    assert v3.protected_snapshot() == before

    distribution = json.loads((output / "message_count_distribution_report.json").read_text())
    assert distribution["distinct_distributions"] >= 6
    assert all(38 <= row["two"] <= 48 and 9 <= row["four"] <= 19 and 1 <= row["six"] <= 5 for row in distribution["per_history"])

    expansion = json.loads((output / "expansion_function_report.json").read_text())
    diversity = json.loads((output / "dialogue_diversity_report.json").read_text())
    timestamps = json.loads((output / "timestamp_semantic_report.json").read_text())
    assert expansion["filler_only_expansions"] == 0
    assert diversity["result"] == "PASS"
    assert timestamps["anchor_changes"] == 0
    assert timestamps["identical_fixed_interval_histories"] == 0
    assert timestamps["identical_interval_sequences_across_histories"] == 0


def test_v3_human_package_is_pending_and_complete(tmp_path):
    output = tmp_path / "v3"
    v3.run(output)
    cards = [json.loads(line) for line in (output / "human_spot_check/human_spot_check_queue.jsonl").read_text().splitlines()]
    assert len(cards) >= 36
    assert all(card["human_decision"] == "PENDING" for card in cards)
    assert sum(card["card_type"] == "NOISE_REWRITE" for card in cards) >= 12
    assert sum(card["card_type"] == "FOUR_MESSAGE_EXPANSION" for card in cards) >= 12
    assert sum(card["card_type"] == "SIX_MESSAGE_EXPANSION" for card in cards) >= 6
    assert sum(card["card_type"] == "TIMESTAMP_NATURALIZATION" for card in cards) >= 6

    manifest = yaml.safe_load((output / "manifest.yaml").read_text())
    assert manifest["semantic_invariance"] == "PASS"
    assert manifest["noise_leakage"] == "PASS"
    assert manifest["timestamp_semantics"] == "PASS"
    assert manifest["scale_to_long_480"]["authorized"] is False
