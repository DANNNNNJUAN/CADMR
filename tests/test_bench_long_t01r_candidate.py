from __future__ import annotations

from collections import Counter
import hashlib
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
LOCKED_RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_release_v3"
LONG_CANDIDATE = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate"
CORE_CANDIDATE = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate"
CORE_PILOT = CORE_CANDIDATE / "pilot_24"
LONG_PILOT = LONG_CANDIDATE / "pilot_24"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _jsonl(path: Path) -> list[dict[str, object]]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def test_bench_long_t01r_is_same_resumed_nonfinal_expansion() -> None:
    registry = yaml.safe_load((ROOT / "writing/task_registry.yaml").read_text())
    tasks = [item for item in registry["tasks"] if item["task_id"] == "BENCH-LONG-T01R"]

    assert len(tasks) == 1
    task = tasks[0]
    assert task["task_type"] == "BENCHMARK_EXPANSION"
    assert task["status"] in {"IN_PROGRESS", "PILOT_24_COMPLETE"}
    assert task["human_approval"] == "PENDING"
    contract = task["benchmark_expansion_authorization"]
    assert contract["authorized_pilot_cases"] == 24
    assert contract["authorized_pilot_counterpart_pairs"] == 12
    assert contract["generation_backend"] == "CODEX_DIRECT"
    assert contract["full_480_generation_allowed"] is False
    assert contract["external_model_calls_allowed"] is False
    assert contract["candidate_freeze_allowed"] is False
    assert contract["formal_experiments_allowed"] is False
    assert contract["evaluator_modification_allowed"] is False
    assert contract["manuscript_modification_allowed"] is False


def test_previous_contradiction_preflight_is_preserved() -> None:
    audit = json.loads(
        (LONG_CANDIDATE / "pilot/pilot_contract_feasibility.json").read_text()
    )

    assert audit["status"] == "BLOCKING_CONTRACT_CONTRADICTION"
    assert audit["requested_pilot_cases"] == 12
    assert audit["maximum_complete_counterpart_pairs_under_selection_rule"] == 0
    assert audit["full_generation_authorized_by_gate"] is False
    assert (LONG_CANDIDATE / "preflight/historical_generator_inventory.md").is_file()


def test_locked_v27_release_checksum_is_unchanged() -> None:
    assert _sha256(LOCKED_RELEASE / "release_checksums.sha256") == (
        "02f19f8532d61a42adab58589a9b9eee89989cf41e6c4885926fe598282f59de"
    )
    assert _sha256(LOCKED_RELEASE / "cadmr_bench_v27_core_144_full_internal.json") == (
        "a54a7cb1dd949c49f3eaf9bf19940d7a2f22066fa914f885e3245add6bb4768f"
    )


def test_pilot_has_exact_authorized_composition() -> None:
    cores = _jsonl(CORE_PILOT / "pilot_core_24_full_gold.jsonl")
    histories = _jsonl(LONG_PILOT / "pilot_long_24_full_gold.jsonl")
    categories = Counter(row["core"]["category"] for row in cores)
    provenance = Counter(row["source_kind"] for row in cores)
    pairs = Counter(row["core"]["counterpart_id"] for row in cores)

    assert len(cores) == len(histories) == 24
    assert set(categories.values()) == {4}
    assert provenance == {"PROTECTED_V27": 12, "NEW_V28": 12}
    assert len(pairs) == 12 and set(pairs.values()) == {2}
    assert sum(len(row["sessions"]) for row in histories) == 1440
    assert {len(row["sessions"]) for row in histories} == {60}
    assert sum(len(row["probes"]) for row in histories) == 72
    assert {len(row["probes"]) for row in histories} == {3}
    assert all(row["human_review_status"] == "PENDING" for row in histories)
    assert all(row["api_calls"] == 0 for row in histories)


def test_pilot_has_no_placeholder_and_shared_pair_noise() -> None:
    histories = _jsonl(LONG_PILOT / "pilot_long_24_full_gold.jsonl")
    grouped: dict[str, list[dict[str, object]]] = {}
    for history in histories:
        grouped.setdefault(str(history["counterpart_pair_id"]), []).append(history)

    for rows in grouped.values():
        assert len(rows) == 2
        left, right = rows
        assert not any(session["role_label"] == "PLACEHOLDER" for session in left["sessions"])
        assert not any(session["role_label"] == "PLACEHOLDER" for session in right["sessions"])
        for first, second in zip(left["sessions"], right["sessions"]):
            if first["role_label"] in {
                "IRRELEVANT_NOISE",
                "SEMANTIC_DISTRACTOR",
                "POLICY_DISTRACTOR",
            }:
                assert first == second


def test_required_audits_and_review_queue_pass() -> None:
    reports = [
        "pilot_semantic_safety_report.json",
        "pilot_action_envelope_impact_report.json",
        "pilot_counterpart_diff_report.json",
        "pilot_temporal_consistency_report.json",
        "pilot_duplication_report.json",
        "pilot_length_statistics.json",
        "pilot_target_position_statistics.json",
    ]
    assert all(json.loads((LONG_PILOT / name).read_text())["status"] == "PASS" for name in reports)
    queue = _jsonl(LONG_PILOT / "pilot_human_review_queue.jsonl")
    assert len(queue) == 24
    assert all(row["human_review_status"] == "PENDING" for row in queue)
    checkpoints = _jsonl(LONG_PILOT / "pilot_checkpoint_log.jsonl")
    assert len(checkpoints) == 6
    assert all(row["status"] == "PASS" for row in checkpoints)


def test_full_candidate_was_not_materialized_or_frozen() -> None:
    forbidden_names = {
        "core_480_full_gold.jsonl",
        "long_480_full_gold.jsonl",
        "cadmr_bench_v28_core_480_full_gold.jsonl",
        "cadmr_bench_v28_long_480_full_gold.jsonl",
    }
    materialized = [
        path
        for root in (CORE_CANDIDATE, LONG_CANDIDATE)
        for path in root.rglob("*")
        if path.is_file() and path.name in forbidden_names
    ]
    assert materialized == []
    core_status = yaml.safe_load(
        (CORE_CANDIDATE / "build_logs/candidate_status.yaml").read_text()
    )
    long_status = yaml.safe_load(
        (LONG_CANDIDATE / "build_logs/candidate_status.yaml").read_text()
    )
    assert core_status["status"] == long_status["status"] == "NOT_CREATED"
    assert core_status["stage_reached"] == long_status["stage_reached"] == "PILOT_24_COMPLETE"
    assert core_status["release_frozen"] is False
    assert long_status["release_frozen"] is False
