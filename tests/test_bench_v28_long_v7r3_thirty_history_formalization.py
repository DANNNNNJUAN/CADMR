import hashlib
import json
from collections import Counter
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/long_v7r3_thirty_history_formal_candidate"
TARGETED = OUTPUT / "targeted_revision_r1"
SOURCE = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/long_v7r2_thirty_history_pilot/revised_histories/long_v7r2_thirty_history_pilot_30.jsonl"


def read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_source_authority_is_still_checksum_bound():
    assert sha256(SOURCE) == "eae0ef81f82ab31345bc3b7d90e30b48824f2f341b5d09ef7b8c1ff675748650"
    report = json.loads((OUTPUT / "source_immutability_report.json").read_text(encoding="utf-8"))
    assert report["status"] == "PASS"


def test_candidate_has_thirty_balanced_sixty_session_histories():
    rows = read_jsonl(OUTPUT / "revised_histories/long_v7r3_formal_candidate_30.jsonl")
    assert len(rows) == 30
    assert all(len(row["sessions"]) == 60 for row in rows)
    assert sum(len(row["sessions"]) for row in rows) == 1800
    assert Counter(row["category_id"] for row in rows) == Counter({
        "stale_memory": 5,
        "constrained_memory": 5,
        "subject_referent_shift": 5,
        "topic_reentry": 5,
        "goal_shift": 5,
        "compositional_memory": 5,
    })


def test_repair_and_surface_overlays_remain_pending_and_bounded():
    registry = read_jsonl(OUTPUT / "repair_registry.jsonl")
    overlay = read_jsonl(OUTPUT / "audit_surface_overlay.jsonl")
    assert len(registry) == 942
    assert len({row["record_id"] for row in registry}) == 942
    assert all(row["human_decision"] == "PENDING" for row in registry)
    assert len(overlay) == 13
    assert len({(row["history_uid"], row["session_id"]) for row in overlay}) == 12
    assert all(row["human_decision"] == "PENDING" for row in overlay)


def test_strict_audit_and_pair_invariance_pass():
    audit = json.loads((OUTPUT / "audit_report.json").read_text(encoding="utf-8"))
    pair = json.loads((OUTPUT / "pair_invariance_report.json").read_text(encoding="utf-8"))
    assert audit["status"] == "PASS"
    assert all(audit["checks"].values())
    assert audit["exact_duplicate_surface_extras"] == 0
    assert audit["cross_history_skeletons_over_two"] == 0
    assert audit["cross_history_openings_over_two"] == 0
    assert audit["banned_phrase_records"] == []
    assert pair["status"] == "PASS"
    assert pair["errors"] == []


def test_human_queue_is_complete_and_entirely_pending():
    queue = read_jsonl(OUTPUT / "human_review/human_review_queue_30.jsonl")
    assert len(queue) == 30
    assert all(row["human_decision"] == "PENDING" for row in queue)
    assert all(row["session_count"] == 60 for row in queue)


def test_manifest_blocks_scale_and_experiments():
    manifest = yaml.safe_load((OUTPUT / "manifest.yaml").read_text(encoding="utf-8"))
    assert manifest["task_status"] == "LONG_V7R3_FORMAL_30_HUMAN_REVIEW_READY"
    assert manifest["automated_audit"] == "PASS"
    assert manifest["pair_invariance"] == "PASS"
    assert manifest["source_immutability"] == "PASS"
    assert manifest["human_review"] == "PENDING"
    assert manifest["human_decisions_pending"] == 30
    assert manifest["scale_authorized"] is False
    assert manifest["long_480_generated"] is False
    assert manifest["experiments_run"] is False
    assert manifest["evaluator_modified"] is False
    assert manifest["results_modified"] is False
    assert manifest["manuscript_modified"] is False


def test_targeted_revision_is_checksum_bound_and_complete():
    manifest = yaml.safe_load((TARGETED / "manifest.yaml").read_text(encoding="utf-8"))
    assert sha256(OUTPUT / "revised_histories/long_v7r3_formal_candidate_30.jsonl") == manifest["source_sha256"]
    assert manifest["source_sha256"] == "709a54a2784f4d3b9710b9691817ad3d4d93742317dd05d1b6d98856c3e0fb05"
    assert manifest["histories"] == 30
    assert manifest["sessions"] == 1800
    assert manifest["repaired_sessions"] == 257
    assert manifest["human_review"] == "PENDING"
    assert manifest["scale_authorized"] is False


def test_targeted_revision_strict_quality_audit_passes():
    audit = json.loads((TARGETED / "audit_report.json").read_text(encoding="utf-8"))
    assert audit["status"] == "PASS"
    assert all(audit["checks"].values())
    assert audit["nonregistered_changes"] == []
    assert audit["timestamp_changes"] == []
    assert audit["target_token_errors"] == []
    assert audit["repeated_long_utterance_groups"] == {}
    assert audit["hard_pattern_records"] == []
    assert audit["construction_scaffold_records"] == []
    assert audit["schoolbook_pattern_records"] == []
    assert audit["pair_surface_mirrors"] == []
    assert audit["message_count_distribution"] == {"2": 1593, "4": 171, "6": 36}


def test_targeted_revision_human_queue_remains_pending():
    queue = read_jsonl(TARGETED / "human_review/human_review_queue_30.jsonl")
    assert len(queue) == 30
    assert all(row["human_decision"] == "PENDING" for row in queue)
    assert sum(row["repaired_sessions"] for row in queue) == 257
