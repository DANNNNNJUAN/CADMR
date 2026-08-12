from __future__ import annotations

import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "CADMR-Bench/scripts/build_long_v5_surface_only_pilot.py"


def load_module():
    spec = importlib.util.spec_from_file_location("build_long_v5_surface_only_pilot", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_authority_hashes_and_review_counts_are_exact():
    module = load_module()
    authority = module.verify_sources()
    assert authority["verified_hashes"][str(module.V4.relative_to(module.ROOT))] == module.PROTECTED[module.V4]
    assert authority["v4_review_counts"] == {
        "REJECT_PATTERN": 21,
        "MINOR_REWRITE": 12,
        "ACCEPT": 9,
    }


def test_v4_structure_is_exactly_twelve_by_sixty_by_two():
    module = load_module()
    histories = module.load_jsonl(module.V4)
    records, lookup = module.prepare_records(histories)
    assert len(histories) == 12
    assert all(len(history["sessions"]) == 60 for history in histories)
    assert len(records) == len(lookup) == 720
    assert all(len(record["v4_dialogue"]) == 2 for record in records)


def test_mandatory_noise_and_human_patch_scope_are_complete():
    module = load_module()
    histories = module.load_jsonl(module.V4)
    records, _ = module.prepare_records(histories)
    assert sum(
        record["role_label"] == "IRRELEVANT_NOISE" and record["semantic_effect"] == "NONE"
        for record in records
    ) == 464
    patch_keys, fields = module.human_patch_sessions()
    assert len(fields) == 16
    assert patch_keys
    assert all(record["human_patch_requirements"] for record in records if record["record_id"] in patch_keys)


def test_before_census_detects_the_rejected_surface_pattern():
    module = load_module()
    census = module.before_census(module.load_jsonl(module.V4))
    assert census["sessions"] == 720
    assert census["noise_sessions"] == 464
    assert census["repeated_eight_token_openings_over_limit"] > 0
    assert census["response_skeleton_clusters_over_limit"] > 0
    assert census["unsupported_recommendations"] > 0
    assert census["cross_topic_slot_substitution_clusters"] == 5


def test_human_card_sampler_reserves_24_reviewable_noise_sessions():
    module = load_module()
    histories = module.load_jsonl(module.V4)
    records, _ = module.prepare_records(histories)
    noise_ids = [
        row["record_id"] for row in records if row["role_label"] == "IRRELEVANT_NOISE"
    ]
    selected_ids = set(noise_ids[:30])
    reviewed = module.load_jsonl(module.V4_REVIEWED)
    rejected_ids = {
        module.record_id(card["history_uid"], card["session_id"])
        for card in reviewed
        if card["card_type"] == "PRESERVED_TWO_MESSAGE_NOISE"
        and card["human_decision"] == "REJECT_PATTERN"
    }
    selected_rejected = [key for key in rejected_ids if key in selected_ids]
    additional = [
        row["record_id"]
        for row in records
        if row["role_label"] == "IRRELEVANT_NOISE"
        and row["record_id"] in selected_ids
        and row["record_id"] not in selected_rejected
    ][: 24 - len(selected_rejected)]
    assert len(selected_rejected) + len(additional) == 24
