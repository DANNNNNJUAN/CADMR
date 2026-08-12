import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/long_v7r3_thirty_history_formal_candidate"
SOURCE = BASE / "targeted_revision_r1/revised_histories/long_v7r3r1_targeted_candidate_30.jsonl"
OUTPUT = BASE / "targeted_revision_r2_final245"
CANDIDATE = OUTPUT / "revised_histories/long_v7r3r2_final245_candidate_30.jsonl"


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_authority_and_inventory_are_exact():
    assert sha256(SOURCE) == "ffb70195b5b022b7760ecd0839ab80a135b4810117b36445e6806541256ee9e4"
    registry = read_jsonl(OUTPUT / "repair_registry_245.jsonl")
    assert len(registry) == 245
    assert len({row["record_id"] for row in registry}) == 245


def test_candidate_changes_only_registered_messages():
    source = read_jsonl(SOURCE)
    final = read_jsonl(CANDIDATE)
    registry = read_jsonl(OUTPUT / "repair_registry_245.jsonl")
    keys = {(row["history_uid"], row["session_id"]) for row in registry}
    assert len(source) == len(final) == 30
    changed = set()
    for old_history, new_history in zip(source, final):
        assert old_history["long_case_uid"] == new_history["long_case_uid"]
        assert len(old_history["sessions"]) == len(new_history["sessions"]) == 60
        for old, new in zip(old_history["sessions"], new_history["sessions"]):
            assert old["session_id"] == new["session_id"]
            assert old["timestamp"] == new["timestamp"]
            if old["messages"] != new["messages"]:
                changed.add((old_history["long_case_uid"], old["session_id"]))
    assert changed == keys


def test_full_corpus_audit_passes():
    audit = json.loads((OUTPUT / "audit_report.json").read_text(encoding="utf-8"))
    assert audit["status"] == "PASS"
    assert all(audit["checks"].values())
    assert audit["changed_sessions"] == 245
    assert audit["unchanged_sessions"] == 1555
    assert audit["pattern_hits"] == []
    assert audit["duplicate_repaired_utterances"] == {}
    assert audit["pair_surface_mirrors"] == []


def test_human_review_remains_pending():
    queue = read_jsonl(OUTPUT / "human_review/human_review_queue_30.jsonl")
    assert len(queue) == 30
    assert {row["human_decision"] for row in queue} == {"PENDING"}
    assert sum(row["repaired_sessions"] for row in queue) == 245
