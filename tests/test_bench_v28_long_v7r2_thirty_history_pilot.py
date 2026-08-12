import json
from collections import Counter
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/long_v7r2_thirty_history_pilot"


def read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_thirty_complete_histories_with_sixty_sessions_each():
    rows = read_jsonl(OUTPUT / "revised_histories/long_v7r2_thirty_history_pilot_30.jsonl")
    assert len(rows) == 30
    assert all(len(row["sessions"]) == 60 for row in rows)
    assert sum(len(row["sessions"]) for row in rows) == 1800


def test_category_balance_and_composition():
    rows = read_jsonl(OUTPUT / "revised_histories/long_v7r2_thirty_history_pilot_30.jsonl")
    assert Counter(row["category_id"] for row in rows) == Counter({
        "stale_memory": 5, "constrained_memory": 5,
        "subject_referent_shift": 5, "topic_reentry": 5,
        "goal_shift": 5, "compositional_memory": 5,
    })
    assert sum("source_long_case_uid" in row for row in rows) == 24
    assert sum("source_long_case_uid" not in row for row in rows) == 6


def test_session_registry_and_human_queue_are_complete_and_pending():
    registry = read_jsonl(OUTPUT / "session_status_registry.jsonl")
    queue = read_jsonl(OUTPUT / "human_review/human_review_queue_30.jsonl")
    assert len(registry) == 1800
    assert len(queue) == 30
    assert all(row["human_decision"] == "PENDING" for row in registry)
    assert all(row["human_decision"] == "PENDING" for row in queue)


def test_manifest_remains_test_only_and_zero_call():
    manifest = yaml.safe_load((OUTPUT / "manifest.yaml").read_text(encoding="utf-8"))
    assert manifest["task_status"] == "LONG_V7R2_HISTORY_PILOT_30_HUMAN_REVIEW_READY"
    assert manifest["histories"] == 30
    assert manifest["sessions"] == 1800
    assert manifest["model_calls"] == 0
    assert manifest["human_review"] == "PENDING"
    assert manifest["scale_authorized"] is False
    assert manifest["long_480_generated"] is False


def test_no_formal_t2_dialogue_text_is_copied():
    report = json.loads((OUTPUT / "validation_report.json").read_text(encoding="utf-8"))
    assert report["status"] == "PASS"
    assert report["formal_t2_exact_dialogue_matches"] == 0
    assert report["checks"]["formal_t2_dialogue_text_copied"] is True
