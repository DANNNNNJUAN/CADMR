import hashlib
import json
import re
from collections import Counter
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "writing/sections/03_cadmr_bench/long30_evidence_rebase"
LONG_ROOT = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/"
    "long_v7r3_thirty_history_formal_candidate/targeted_revision_r2_final245/"
    "human_adopted_locked_long30/surface_remediation/final_lock"
)
DATASET = LONG_ROOT / "cadmr_bench_v28_long_v7r3r2_human_locked_30.jsonl"
DATASET_SHA256 = "e6a9b284e988d2aba16ade021b8c18ee856b234c029bdc6d7b104481cb61208e"
OLD_SECTION03_SHA256 = "12d10b05a33f91f4691f067756b68b0a76eb14a90a56b79c73101a6102219a6a"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(path: Path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def test_locked_long30_authority_and_statistics_are_exact():
    assert digest(DATASET) == DATASET_SHA256
    manifest = yaml.safe_load((LONG_ROOT / "manifest.yaml").read_text())
    assert manifest["release_status"] == "HUMAN_CONFIRMED_AND_LOCKED"
    assert manifest["dataset_locked"] is True
    assert manifest["histories"] == 30
    assert manifest["sessions"] == 1800
    assert manifest["all_audits"] == "PASS"
    assert manifest["long_480_generated"] is False

    records = rows(DATASET)
    assert len(records) == 30
    assert sum(len(record["sessions"]) for record in records) == 1800
    assert sum(len(session["messages"]) for record in records for session in record["sessions"]) == 3960
    assert Counter(record["category_id"] for record in records) == {
        "compositional_memory": 5,
        "constrained_memory": 5,
        "goal_shift": 5,
        "stale_memory": 5,
        "subject_referent_shift": 5,
        "topic_reentry": 5,
    }


def test_candidate_reports_only_verified_long30_composition():
    text = (PACKAGE / "section03_long30_revision.md").read_text()
    assert len(re.findall(r"^## 3\.[1-5]", text, re.MULTILINE)) == 5
    assert set(re.findall(r"@([A-Za-z0-9_:-]+)", text)) == {
        "locomo", "longmemeval", "mem2actbench", "stale"
    }
    for exact in [
        "30 histories and 1,800 sessions",
        "1,646 / 128 / 26",
        "16 / 9 / 5",
        "3 / 90",
        "0.683684",
        "0.75",
    ]:
        assert exact in text
    assert "The released Core contains 480 cases" not in text
    assert "a method specification: realized session" not in text
    assert "Long-480" not in text
    assert "TODO-EVIDENCE" not in text


def test_candidate_statistics_match_recomputed_release_values():
    records = rows(DATASET)
    stats = json.loads((PACKAGE / "section03_long30_statistics.json").read_text())
    memory_counts = Counter()
    states = Counter()
    message_counts = Counter()
    roles = Counter()
    pair_ids = Counter()
    for record in records:
        snapshot = record["gold_semantic_snapshot"]
        memories = snapshot.get(
            "frozen_factor_state_summary", snapshot.get("ordinary_memories")
        )
        memory_counts[len(memories)] += 1
        states.update(memory["usage_state"] for memory in memories)
        if record.get("counterpart_pair_id"):
            pair_ids[record["counterpart_pair_id"]] += 1
        for session in record["sessions"]:
            message_counts[len(session["messages"])] += 1
            roles[session["role_label"]] += 1
    assert stats["memory_count_by_history"] == {
        str(key): value for key, value in sorted(memory_counts.items())
    }
    assert stats["usage_states"] == dict(states)
    assert stats["messages_per_session"] == {
        str(key): value for key, value in sorted(message_counts.items())
    }
    assert stats["session_roles"] == dict(roles)
    assert stats["counterpart_groups"] == len(pair_ids) == 6
    assert stats["paired_histories"] == sum(pair_ids.values()) == 12
    assert stats["unpaired_histories"] == 18


def test_review_package_is_all_pending_and_sources_remain_immutable():
    queue = rows(PACKAGE / "human_review/human_review_queue.jsonl")
    assert len(queue) == 8
    assert all(item["human_decision"] == "PENDING" for item in queue)
    assert {item["review_unit_id"] for item in queue} == {
        f"S03-L30-{index:02d}" for index in range(1, 9)
    }
    manifest = yaml.safe_load((PACKAGE / "manifest.yaml").read_text())
    assert manifest["previous_approved_candidate_sha256"] == OLD_SECTION03_SHA256
    assert manifest["previous_authoritative_files_modified"] is False


def test_manifest_stops_before_adoption_and_approval():
    manifest = yaml.safe_load((PACKAGE / "manifest.yaml").read_text())
    assert manifest["revision_candidate_status"] == "HUMAN_REVIEW_PENDING"
    assert manifest["source_dataset_sha256"] == DATASET_SHA256
    assert manifest["section03_human_review"] == "PENDING"
    assert manifest["human_decisions_modified"] == 0
    assert manifest["working_draft_approval"] == "PENDING"
    assert manifest["final_approval"] is False
    assert manifest["overleaf_ready"] is False
    assert manifest["long_480_generated"] is False
    assert manifest["experiments_run"] is False


def test_package_checksums_are_complete_and_valid():
    for checksum_path, base in [
        (PACKAGE / "SHA256SUMS.txt", PACKAGE),
        (PACKAGE / "human_review/SHA256SUMS.txt", PACKAGE / "human_review"),
    ]:
        for line in checksum_path.read_text().splitlines():
            expected, relative = line.split("  ", 1)
            assert digest(base / relative) == expected
