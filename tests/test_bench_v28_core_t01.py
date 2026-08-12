from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate"


def jsonl(relative: str) -> list[dict]:
    return [json.loads(line) for line in (OUT / relative).read_text(encoding="utf-8").splitlines() if line.strip()]


def sha256(relative: str) -> str:
    return hashlib.sha256((ROOT / relative).read_bytes()).hexdigest()


def test_v28_authority_is_independent_and_sources_are_unchanged() -> None:
    inventory = json.loads((OUT / "authority/source_authority_inventory.json").read_text())
    assert inventory["historical_v3"] == {
        "altered_manifest_inherited": False,
        "authoritative_for_v28": False,
        "byte_identity_claimed": False,
        "status": "PROVENANCE_ONLY",
    }
    assert inventory["partial_v4"]["status"] == "AUDIT_INPUT"
    assert inventory["v28_candidate"]["status"] == "NEW_SEMANTIC_CANDIDATE"
    assert sha256("CADMR-Bench/releases/cadmr_bench_v27_core_144_release_v3/cadmr_bench_v27_core_144_full_internal.json") == "a54a7cb1dd949c49f3eaf9bf19940d7a2f22066fa914f885e3245add6bb4768f"
    assert sha256("CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate_v4/full_144_core_audit.jsonl") == "b48edc43c9411a8709f0be7ece620f79404e3c8d6c5b36c28fa3cd2f7e1ada8c"


def test_blueprint_has_exact_480_case_composition_and_provisional_splits() -> None:
    blueprint = json.loads((OUT / "blueprint/v28_core_480_blueprint.json").read_text())
    assert blueprint["composition"] == {
        "cases_per_category": 80,
        "categories": 6,
        "counterpart_pairs": 72,
        "inherited_semantic_cases": 144,
        "new_cases": 336,
        "paired_records": 144,
        "probe_tasks": 1440,
        "probes_per_case": 3,
        "total_cases": 480,
        "unpaired_records": 336,
    }
    entries = blueprint["entries"]
    assert len(entries) == 480
    assert Counter(row["category"] for row in entries) == Counter({category: 80 for category in blueprint["per_category"]})
    assert Counter(row["provisional_split"] for row in entries) == Counter(dev=160, validation=160, hidden_test=160)
    pair_splits = defaultdict(set)
    for row in entries:
        if row["paired"]:
            pair_splits[(row["category"], row["counterpart_id"])].add(row["provisional_split"])
    assert len(pair_splits) == 72
    assert all(len(splits) == 1 for splits in pair_splits.values())
    distribution = Counter((category, next(iter(splits))) for (category, _), splits in pair_splits.items())
    assert all(distribution[(category, split)] == 4 for category in blueprint["per_category"] for split in ["dev", "validation", "hidden_test"])
    plan = json.loads((OUT / "blueprint/provisional_split_plan.json").read_text())
    assert plan["split_status"] == "PROVISIONAL_NOT_LOCKED"
    assert plan["hidden_test_release_exposed"] is False


def test_inherited_and_remediation_inventory_is_exact() -> None:
    assert len(jsonl("inherited/inherited_144_mapping.jsonl")) == 144
    assert len(jsonl("inherited/inherited_135_pass.jsonl")) == 135
    flagged = jsonl("inherited/flagged_9_remediation_proposals.jsonl")
    assert len(flagged) == 9
    assert all(row["human_review"] == "PENDING" and row["original"] and row["proposed"] for row in flagged)
    affected = jsonl("inherited/affected_counterpart_remediation.jsonl")
    assert len(affected) == 9
    assert all(row["decision"] == "PENDING" for row in affected)


def test_pilot_is_exactly_24_cases_with_complete_core_contracts() -> None:
    pilot = jsonl("pilot_24_new/pilot_new_core_24.jsonl")
    assert len(pilot) == 24
    assert Counter(row["category"] for row in pilot) == Counter({
        "stale_memory": 4, "constrained_memory": 4, "subject_referent_shift": 4,
        "topic_reentry": 4, "goal_shift": 4, "compositional_memory": 4,
    })
    assert len(jsonl("pilot_24_new/pilot_counterpart_contracts.jsonl")) == 6
    assert len(jsonl("pilot_24_new/pilot_unpaired_cases.jsonl")) == 12
    assert sum(len(row["probes"]) for row in pilot) == 72
    assert all(row["human_review"] == "PENDING" for row in pilot)
    required_case_fields = {
        "case_uid", "category", "compact_multi_turn_interaction_history", "ordinary_memories",
        "contextual_updates", "active_constraints", "current_query_context",
        "memory_level_factor_annotations", "probes", "rubrics", "action_envelope",
        "counterpart_contract", "provenance", "human_review",
    }
    assert all(required_case_fields <= set(row) for row in pilot)
    assert all(len(row["probes"]) == 3 for row in pilot)
    assert all(len(row["action_envelope"]["memory_policy_assignments"]) == len(row["ordinary_memories"]) for row in pilot)


def test_no_network_long_or_remaining_generation_and_validation_passes() -> None:
    provenance = json.loads((OUT / "pilot_24_new/pilot_generation_provenance.json").read_text())
    assert provenance["mode"] == "CODEX_DIRECT"
    assert provenance["network_calls"] == 0
    assert provenance["external_provider_invoked"] is False
    assert provenance["remaining_312_generated"] is False
    validation = json.loads((OUT / "audits/candidate_validation_report.json").read_text())
    assert validation["status"] == "PASS"
    assert validation["long_histories_generated"] is False
    assert validation["remaining_312_generated"] is False
    assert validation["evaluator_modified"] is False
    assert validation["experiments_run"] is False
    assert validation["manuscript_prose_modified"] is False


def test_human_review_package_preserves_completed_rejection_snapshot() -> None:
    queue = jsonl("review/human_review_queue.jsonl")
    kinds = Counter(row["review_type"] for row in queue)
    assert kinds["EXISTING_REMEDIATION"] == 9
    assert kinds["NEW_CORE_PILOT"] == 24
    assert kinds["INHERITED_PASS_CONTROL"] >= 12
    assert Counter(row["decision"] for row in queue) == Counter(REJECT_AND_REPLACE=62)
    assert all(row["review_status"] == "FINAL_HUMAN_SEMANTIC_DECISION" for row in queue)
    assert sha256("CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/review/human_review_queue.jsonl") == "66fa036be1b894c27f8adda17cbb5b396e39615f10ceaf271464813adf0fdebd"
    assert len(list((OUT / "review/case_reviews").glob("*.md"))) == len(queue)
    assert len(list((OUT / "review/pair_reviews").glob("*.md"))) == 6


def test_workflow_task_records_bounded_success_state() -> None:
    tasks = yaml.safe_load((ROOT / "writing/task_registry.yaml").read_text())["tasks"]
    task = next(row for row in tasks if row["task_id"] == "BENCH-V28-CORE-T01")
    assert task["task_type"] == "CORE_BENCHMARK_CONSTRUCTION"
    assert task["status"] == "V28_CORE_AUTHORITY_AND_PILOT_CREATED"
    assert task["human_approval"] == "PENDING"
    assert task["external_api_calls"] == 0
    assert task["historical_v3"]["byte_identity_claimed"] is False
    assert task["remaining_new_cases"] == {"count": 312, "authorized": False, "generated": False}
    assert task["long_generation"] == {"authorized": False, "started": False}
    for historical_id in ["BENCH-CORE-ERRATA-T01", "BENCH-CORE-RESTORE-T01"]:
        historical = next(row for row in tasks if row["task_id"] == historical_id)
        assert historical["status"] == "REVISION_REQUIRED"
        assert historical["resume_allowed"] is False
        assert historical["superseded_by"] == "BENCH-V28-CORE-T01"
