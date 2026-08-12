from __future__ import annotations

from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import yaml


ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/pilot_12_regenerated"
LONG = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/pilot_12_regenerated"
HISTORICAL = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/historical_failures/pilot_24_rejected"


def jsonl(path: Path) -> list[dict[str, object]]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def test_registered_remediation_scope_is_exact() -> None:
    registry = yaml.safe_load((ROOT / "writing/task_registry.yaml").read_text())
    task = next(row for row in registry["tasks"] if row["task_id"] == "BENCH-LONG-T02R")
    assert task["task_type"] == "BENCHMARK_REMEDIATION"
    assert task["dependencies"] == ["BENCH-LONG-T01R", "PILOT24_HUMAN_REVIEW_RETURN"]
    assert task["status"] in {"IN_PROGRESS", "REGENERATED_PILOT_12_COMPLETE"}
    assert task["human_approval"] == "PENDING"
    assert task["auto_recommend"] is False
    contract = task["remediation_authorization"]
    assert contract["completion_mode"] == "LONG_PILOT_12_REGENERATION"
    assert contract["external_model_calls_allowed"] is False
    assert contract["formal_experiments_allowed"] is False


def test_review_return_and_rejected_pilot_are_preserved() -> None:
    historical = yaml.safe_load((HISTORICAL / "historical_failure_manifest.yaml").read_text())
    assert historical["review_outcomes"] == {"CONFIRM_PROPOSED": 0, "CORRECT_AND_CONFIRM": 0, "REJECT": 24}
    assert historical["pilot_24"]["status"] == "REJECTED_BY_HUMAN_REVIEW"
    originals = json.loads((HISTORICAL / "original_checksums.json").read_text())
    for relative, expected in originals.items():
        assert hashlib.sha256((ROOT / relative).read_bytes()).hexdigest() == expected


def test_exact_pilot_composition_and_pending_review() -> None:
    cores = jsonl(CORE / "pilot_core_12_full_gold.jsonl")
    histories = jsonl(LONG / "pilot_long_12_full_gold.jsonl")
    assert len(cores) == len(histories) == 12
    categories = ["stale_memory", "constrained_memory", "subject_referent_shift", "topic_reentry", "goal_shift", "compositional_memory"]
    assert Counter(row["core"]["category"] for row in cores) == {name: 2 for name in categories}
    assert Counter(row["source_kind"] for row in cores) == {"NEW_REPAIRED_V28": 4, "PROTECTED_V27_REPLACEMENT": 6, "PROTECTED_V27": 2}
    assert sum(len(row["sessions"]) for row in histories) == 720
    assert sum(len(row["probes"]) for row in histories) == 36
    assert all(row["human_review_status"] == "PENDING" for row in cores + histories)
    assert all(row["generation_mode"] == "CODEX_DIRECT" and row["api_calls"] == 0 for row in histories)


def test_counterparts_share_59_sessions_and_one_intervention() -> None:
    grouped: dict[str, list[dict[str, object]]] = {}
    for row in jsonl(LONG / "pilot_long_12_full_gold.jsonl"):
        grouped.setdefault(row["counterpart_pair_id"], []).append(row)
    assert len(grouped) == 6
    for rows in grouped.values():
        source = next(row for row in rows if row["pair_role"] == "SOURCE")
        target = next(row for row in rows if row["pair_role"] == "TARGET")
        assert sum(left == right for left, right in zip(source["sessions"], target["sessions"])) == 59


def test_all_regenerated_pilot_reports_pass() -> None:
    reports = list(LONG.glob("pilot_*_report.json")) + [LONG / "pilot_length_statistics.json", LONG / "pilot_target_position_statistics.json"]
    assert len(reports) >= 10
    assert all(json.loads(path.read_text())["status"] == "PASS" for path in reports)
    leakage = json.loads((LONG / "pilot_surface_role_leakage_report.json").read_text())
    assert 0.80 <= leakage["distractor_target_median_ratio"] <= 1.25
    assert leakage["deterministic_classifier"]["balanced_accuracy"] < 0.75


def test_semantic_resolution_and_human_review_render_are_complete() -> None:
    resolution = json.loads((LONG / "pilot_semantic_issue_resolution.json").read_text())
    assert resolution["issues_resolved"] == 6
    assert set(resolution["protected_pairs_excluded"]) == {"KR-01", "KR-09", "KR-17"}
    assert len(jsonl(LONG / "pilot_human_review_queue.jsonl")) == 12
    assert len(list((LONG / "pair_reviews").glob("*_review.md"))) == 6
    assert (LONG / "pilot_review_index.md").read_text().count("](pair_reviews/") == 6


def test_full_480_and_protected_work_remain_blocked() -> None:
    manifest = yaml.safe_load((LONG / "pilot_manifest.yaml").read_text())
    assert manifest["full_generation_started"] is False
    assert manifest["full_core_480"]["status"] == manifest["full_long_480"]["status"] == "NOT_CREATED"
    assert manifest["evaluator_modified"] is False
    assert manifest["experiments_run"] is False
    assert manifest["manuscript_modified"] is False
    assert manifest["human_review"] == "PENDING"


def test_public_generation_documentation_is_retained() -> None:
    documentation = (ROOT / "CADMR-Bench/generation/README.md").read_text()
    for required in ["CODEX_DIRECT", "API", "MOCK", "--dry-run", "--no-network", "checkpoint", "resume", "human review"]:
        assert required in documentation


def test_standalone_validator_passes() -> None:
    completed = subprocess.run(
        [sys.executable, "CADMR-Bench/scripts/validate_cadmr_bench_v28_pilot_12_regenerated.py"],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert json.loads(completed.stdout)["status"] == "PASS"
