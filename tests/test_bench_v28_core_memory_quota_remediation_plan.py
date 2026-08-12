import hashlib
import json
from collections import Counter
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate"
OUTPUT = RELEASE / "memory_quota_remediation_plan"


def load_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_authority_and_exact_target_distributions():
    authority = json.loads((OUTPUT / "authoritative_quota_report.json").read_text())
    assert authority["status"] == "PASS"
    assert authority["contract_sha256"] == "10abe0fe70ade9857b9750825091b670687834ca6fa240c644ebe71b838c3a3d"
    assert authority["later_owner_supersession_found"] is False
    assert authority["required_factory420_distribution"] == {"2": 174, "3": 191, "4": 55, "5": 0}
    slots = load_jsonl(OUTPUT / "slot_target_memory_counts.jsonl")
    assert len(slots) == 420
    assert len({row["slot_id"] for row in slots}) == 420
    assert Counter(row["target_canonical_memory_count"] for row in slots) == Counter({2: 174, 3: 191, 4: 55})
    assert Counter(row["current_raw_memory_count"] for row in slots) == Counter({2: 20, 3: 327, 4: 61, 5: 12})


def test_split_and_pair_atomicity():
    slots = load_jsonl(OUTPUT / "slot_target_memory_counts.jsonl")
    expected = {
        "dev": Counter({2: 58, 3: 63, 4: 19}),
        "validation": Counter({2: 58, 3: 64, 4: 18}),
        "hidden_test": Counter({2: 58, 3: 64, 4: 18}),
    }
    for split, counts in expected.items():
        assert Counter(
            row["target_canonical_memory_count"] for row in slots if row["planning_split"] == split
        ) == counts
    pairs = load_jsonl(OUTPUT / "pair_normalization_plan.jsonl")
    assert len(pairs) == 72
    assert all(row["members_co_located"] for row in pairs)
    assert all(len(row["one_to_one_raw_memory_correspondence"]) == row["current_memory_count_per_member"] for row in pairs)
    assert Counter(row["recommendation"] for row in pairs) == Counter({
        "SAFE_CANONICAL_MEMORY_NORMALIZATION": 66,
        "REAUTHOR_REQUIRED": 6,
    })


def test_zero_semantic_change_gate_fails_closed_to_reauthoring():
    safe = load_jsonl(OUTPUT / "safe_normalization_plan.jsonl")
    reauthor = load_jsonl(OUTPUT / "reauthor_required.jsonl")
    owner = load_jsonl(OUTPUT / "owner_review_required.jsonl")
    review = load_jsonl(OUTPUT / "human_review_queue.jsonl")
    assert len(safe) == 254
    assert all(row["count_change"] is False and row["deterministic_overlay_operations"] == [] for row in safe)
    assert len(reauthor) == 166
    assert len(owner) == 0
    assert len(review) == 166
    assert all(row["owner_decision"] is None for row in review)
    assert all(row["recommendation"] == "REAUTHOR_REQUIRED" for row in review)
    feasibility = json.loads((OUTPUT / "feasibility_report.json").read_text())
    assert feasibility["task_status"] == "MEMORY_QUOTA_REAUTHORING_REQUIRED"
    assert feasibility["quota_achievable_without_reauthoring"] is False
    assert feasibility["minimum_reauthored_records_required"] == 166
    assert feasibility["distribution_after_all_safe_changes"] == {"2": 20, "3": 327, "4": 61, "5": 12}


def test_every_memory_relationship_is_explicitly_classified():
    inventory = load_jsonl(OUTPUT / "current_memory_inventory.jsonl")
    relationships = load_jsonl(OUTPUT / "memory_relationship_classifications.jsonl")
    assert len(inventory) == 420
    expected_relationships = sum(
        row["current_raw_memory_count"] * (row["current_raw_memory_count"] - 1) // 2
        for row in inventory
    )
    assert len(relationships) == expected_relationships
    assert all(row["classification"] == "SEMANTICALLY_UNIQUE_MEMORY" for row in relationships)
    assert all(row["safe_to_merge"] is False for row in relationships)
    assert all(
        memory["relationship_classification"] == "INDEPENDENT_CANONICAL_MEMORY"
        for row in inventory for memory in row["raw_memories"]
    )


def test_manifest_source_immutability_locks_and_checksums():
    manifest = yaml.safe_load((OUTPUT / "manifest.yaml").read_text())
    assert manifest["task_status"] == "MEMORY_QUOTA_REAUTHORING_REQUIRED"
    assert manifest["source_immutability"] == "PASS"
    assert manifest["factory420"]["locked"] is False
    assert manifest["core480"]["locked"] is False
    assert manifest["normalizations_applied"] == 0
    assert manifest["cases_reauthored"] == 0
    expected_sources = {
        RELEASE / "blueprint_v3_closed_loop/quota_ledger_v3.json": "10abe0fe70ade9857b9750825091b670687834ca6fa240c644ebe71b838c3a3d",
        RELEASE / "production_factory/core_prod_factory_remaining_420/pair016_owner_seeded_final/integration/combined_frozen_cases_418.jsonl": "278c84319d1a87b5db38a7be9720136bab121372252477b8dbd59270ecd18a15",
        RELEASE / "final_lock_attempt/corrections/corrected_pair016_candidate.jsonl": "9d6519a4e1450afae313ece226d1f617b0a051256d3b0691fe9ee78d6666b13e",
    }
    assert all(sha256(path) == digest for path, digest in expected_sources.items())
    checksums = {}
    for line in (OUTPUT / "SHA256SUMS.txt").read_text().splitlines():
        digest, name = line.split("  ", 1)
        checksums[name] = digest
    expected_outputs = {
        str(path.relative_to(OUTPUT)) for path in OUTPUT.rglob("*")
        if path.is_file() and path.name != "SHA256SUMS.txt"
    }
    assert set(checksums) == expected_outputs
    assert all(sha256(OUTPUT / name) == digest for name, digest in checksums.items())
