import hashlib
import json
from pathlib import Path

import yaml

from scripts.paper_workflow import benchmark_remediation_completion_issues, read_yaml


ROOT = Path(__file__).resolve().parents[1]
FACTORY = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_factory/"
    "core_prod_factory_remaining_420"
)
OUTPUT = FACTORY / "pair_memory_reconciliation"
QUEUE = FACTORY / "human_adjudication_v2/human_review_queue_415.jsonl"
EXPECTED_PAIRS = {
    "PAIR-042", "PAIR-043", "PAIR-051", "PAIR-063",
    "PAIR-066", "PAIR-067", "PAIR-068", "PAIR-069",
}


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_reconciliation_rejects_all_eight_pairs_without_applying_patches():
    manifest = yaml.safe_load((OUTPUT / "manifest.yaml").read_text())
    recommendations = load_jsonl(OUTPUT / "pair_recommendations_8.jsonl")
    replacements = load_jsonl(OUTPUT / "pair_replacement_recommendations.jsonl")
    assert manifest["status"] == "COMPLETE"
    assert manifest["bounded_normalization_pairs"] == 0
    assert manifest["reject_and_replace_pairs"] == 8
    assert manifest["semantic_changes"] == 0
    assert manifest["new_evidence"] == 0
    assert manifest["patches_applied"] == 0
    assert manifest["human_decisions_modified"] == 0
    assert {row["pair_id"] for row in recommendations} == EXPECTED_PAIRS
    assert {row["pair_id"] for row in replacements} == EXPECTED_PAIRS
    assert all(row["recommendation"] == "REJECT_PAIR_AND_REPLACE" for row in recommendations)
    assert all(row["human_decision"] == "PENDING" for row in recommendations + replacements)
    assert (OUTPUT / "bounded_normalization_patches.jsonl").read_bytes() == b""


def test_every_memory_is_covered_once_and_every_unmatched_memory_is_semantically_unique():
    queue = load_jsonl(QUEUE)
    cases_by_slot = {row["slot_id"]: row["compiled_case"] for row in queue}
    maps = load_jsonl(OUTPUT / "memory_correspondence_maps.jsonl")
    assert len(maps) == 8
    for pair_map in maps:
        source_ids = {
            row["source_memory"]["memory_id"] for row in pair_map["correspondences"]
        }
        target_ids = {
            row["target_memory"]["memory_id"] for row in pair_map["correspondences"]
        }
        unmatched = pair_map["unmatched_memories"]
        source_ids.update(
            row["source_memory"]["memory_id"] for row in unmatched if row["source_memory"]
        )
        target_ids.update(
            row["target_memory"]["memory_id"] for row in unmatched if row["target_memory"]
        )
        source_case = cases_by_slot[pair_map["source_slot"]]
        target_case = cases_by_slot[pair_map["target_slot"]]
        assert source_ids == {row["memory_id"] for row in source_case["memories"]}
        assert target_ids == {row["memory_id"] for row in target_case["memories"]}
        assert len(unmatched) == 1
        assert unmatched[0]["classification"] == "SEMANTICALLY_UNIQUE_MEMORY"
        assert unmatched[0]["normalization_eligibility"] == "NOT_ELIGIBLE"
        assert pair_map["pair_invariants"] == source_case["invariants"] == target_case["invariants"]


def test_reconciliation_hashes_and_source_immutability_are_closed():
    manifest = yaml.safe_load((OUTPUT / "manifest.yaml").read_text())
    immutability = json.loads((OUTPUT / "source_immutability_report.json").read_text())
    assert immutability["status"] == "PASS"
    assert immutability["changed_files"] == []
    assert immutability["phase1_exceptions_sha256"] == (
        "46a72133e7985d2c8703637fbddda78f1a12f11924c51766a25bf5e1c11af1c0"
    )
    for name, digest in manifest["list_hashes"].items():
        assert sha256(OUTPUT / name) == digest
    checksums = {}
    for line in (OUTPUT / "SHA256SUMS.txt").read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        checksums[name.strip()] = digest
    files = {
        str(path.relative_to(OUTPUT)) for path in OUTPUT.rglob("*")
        if path.is_file() and path.name != "SHA256SUMS.txt"
    }
    assert set(checksums) == files
    assert all(sha256(OUTPUT / name) == digest for name, digest in checksums.items())


def test_reconciliation_workflow_completion_gate_passes():
    tasks = read_yaml(ROOT / "writing/task_registry.yaml")["tasks"]
    task = next(
        row for row in tasks
        if row["task_id"] == "BENCH-V28-CORE-PROD-FACTORY420-PAIR-MEMORY-RECONCILIATION"
    )
    assert benchmark_remediation_completion_issues(task, tasks, ROOT) == []

