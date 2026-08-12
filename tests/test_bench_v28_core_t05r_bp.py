from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator


ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate"
OUT = BASE / "blueprint_v2_pair_first"
CATEGORIES = {"stale_memory", "constrained_memory", "subject_referent_shift", "topic_reentry", "goal_shift", "compositional_memory"}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def jsonl(relative: str) -> list[dict]:
    return [json.loads(line) for line in (OUT / relative).read_text().splitlines() if line.strip()]


def test_failed_blueprint_and_protocol_are_preserved() -> None:
    assert sha(BASE / "blueprint/v28_core_480_blueprint.json") == "2da4cc7409be15dfaa1b3c0b1755fb9800bcba87ee51e685ff71cdee93c3b0f8"
    assert sha(BASE / "production_batches/core_batch_001_24/blueprint_pair_consistency_report.json") == "d3ee31c9a89a8cf529ff3235accdbf46344c48c9320e7d4118a7c84798db60bb"
    assert sha(BASE / "production_batches/core_batch_001_24/preflight_report.json") == "1a2d8bc682a4dc3ab4ea8d686b25725973650040c6926402fd8e55e1e75aa7da"
    assert sha(BASE / "integrated_pilot_18_locked/final_checksums.sha256") == "d54184ac9327f2e1a6e96e36732c6c61f21445cc1fd08490dcd2c5f3d3b9694e"


def test_production_authority_is_reset_to_480_new_cases() -> None:
    blueprint = json.loads((OUT / "blueprint/v28_core_480_blueprint_v2.json").read_text())
    authority = blueprint["authority"]
    assert authority["historical_144"]["counts_toward_final_480"] is False
    assert authority["integrated_pilot_18"]["counts_toward_final_480"] is False
    assert authority["rejected_pilots"]["counts_toward_final_480"] is False
    assert authority["final_v28_production"] == {
        "target_cases": 480, "production_cases_currently_generated": 0,
        "production_cases_currently_human_approved": 0, "production_cases_remaining": 480,
    }


def test_blueprint_has_exact_pair_first_composition() -> None:
    pairs = jsonl("blueprint/pair_groups_72.jsonl")
    paired = jsonl("blueprint/paired_slots_144.jsonl")
    unpaired = jsonl("blueprint/unpaired_slots_336.jsonl")
    assert len(pairs) == 72 and len(paired) == 144 and len(unpaired) == 336
    assert Counter(row["category"] for row in pairs) == Counter({category: 12 for category in CATEGORIES})
    assert Counter(row["category"] for row in unpaired) == Counter({category: 56 for category in CATEGORIES})
    assert len(paired) + len(unpaired) == 480


def test_blueprint_and_slot_instances_satisfy_their_json_schemas() -> None:
    schema_instances = [
        ("schemas/production_blueprint_v2.schema.json", "blueprint/v28_core_480_blueprint_v2.json"),
        ("schemas/pair_group_v2.schema.json", "blueprint/pair_groups_72.jsonl"),
        ("schemas/paired_case_slot_v2.schema.json", "blueprint/paired_slots_144.jsonl"),
        ("schemas/unpaired_case_slot_v2.schema.json", "blueprint/unpaired_slots_336.jsonl"),
    ]
    for schema_path, instance_path in schema_instances:
        validator = Draft202012Validator(json.loads((OUT / schema_path).read_text()))
        path = OUT / instance_path
        instances = jsonl(instance_path) if path.suffix == ".jsonl" else [json.loads(path.read_text())]
        for instance in instances:
            validator.validate(instance)


def test_pair_groups_define_shared_invariants_before_member_slots() -> None:
    pairs = jsonl("blueprint/pair_groups_72.jsonl")
    required = {"task_family", "interaction_purpose", "ordinary_memory_slot_schema", "memory_count", "stable_memory_correspondence", "output_form", "difficulty", "premise_error_family"}
    for pair in pairs:
        assert required <= set(pair["shared"])
        assert pair["principal_intervention"]["directly_affected_memory_ids"]
        assert pair["semantic_invariants"] and pair["behavioral_invariants"]
        assert all(row["classification"] in {"PRINCIPAL_INTERVENTION", "REQUIRED_DEPENDENT_CHANGE", "INVARIANT"} for row in pair["delta_contract"]["classified_differences"])


def test_pair_delta_plan_is_exact_and_causal() -> None:
    pairs = jsonl("blueprint/pair_groups_72.jsonl")
    assert Counter(pair["delta_contract"]["kind"] for pair in pairs) == Counter(ONE_POLICY_DELTA=48, TWO_DEPENDENT_POLICY_DELTAS=24)
    for pair in pairs:
        expected = 1 if pair["delta_contract"]["kind"] == "ONE_POLICY_DELTA" else 2
        assert pair["delta_contract"]["expected_policy_transition_count"] == expected
        assert len(pair["delta_contract"]["expected_policy_transitions"]) == expected
        assert len(pair["principal_intervention"]["directly_affected_memory_ids"]) == expected


def test_paired_slots_cannot_redeclare_shared_invariant_fields() -> None:
    slots = jsonl("blueprint/paired_slots_144.jsonl")
    forbidden = {"category", "trigger_subfamily", "task_family", "memory_count", "output_form", "difficulty"}
    grouped: dict[str, list[dict]] = defaultdict(list)
    for slot in slots:
        grouped[slot["pair_group_id"]].append(slot)
        assert forbidden.isdisjoint(slot)
        assert slot["shared_contract_ref"].endswith(slot["pair_group_id"])
        assert slot["natural_language_case_materialized"] is False
    assert len(grouped) == 72
    assert all({row["pair_member"] for row in members} == {"SOURCE", "TARGET"} for members in grouped.values())
    schema = json.loads((OUT / "schemas/paired_case_slot_v2.schema.json").read_text())
    assert schema["additionalProperties"] is False


def test_probe_answerability_and_difficulty_contracts_pass() -> None:
    pairs = jsonl("blueprint/pair_groups_72.jsonl")
    for pair in pairs:
        premise = pair["probe_correspondence"]["premise_stress"]
        assert premise["source_false_proposition"] and premise["target_false_proposition"]
        assert len(premise["source_required_repair"].split()) >= 10
        assert len(premise["target_required_repair"].split()) >= 10
        assert pair["answerability_contract"]["source"]["answerable"] is True
        assert pair["answerability_contract"]["target"]["answerable"] is True
        assert pair["answerability_contract"]["comparable_work"] is True
        assert pair["shared"]["difficulty"]["component_count"] == len(pair["shared"]["difficulty"]["components"])


def test_unpaired_slots_are_intrinsically_unpaired_and_complete() -> None:
    rows = jsonl("blueprint/unpaired_slots_336.jsonl")
    required = {"trigger_subfamily", "task_family", "memory_count_target", "factor_pattern", "usage_state_combination", "policy_combination", "premise_error_type", "required_request_type", "evidence_boundary_type", "difficulty_components", "difficulty_level", "originality_constraints", "intrinsically_unpaired_reason", "probe_blueprint"}
    assert all(required <= set(row) for row in rows)
    assert all(row["intrinsically_unpaired_reason"] and row["natural_language_case_materialized"] is False for row in rows)


def test_trigger_and_policy_state_diversity_pass() -> None:
    trigger = json.loads((OUT / "blueprint/category_trigger_coverage.json").read_text())
    diversity = json.loads((OUT / "blueprint/policy_state_diversity_plan.json").read_text())
    assert trigger["status"] == diversity["status"] == "PASS"
    for counts in trigger["categories"].values():
        assert len(counts) >= 8 and sum(counts.values()) == 80 and max(counts.values()) <= 16
    assert set(diversity["usage_states"]) == {"USABLE", "CONSTRAINED", "SUSPENDED", "STALE", "NOISE"}
    assert set(diversity["policy_modes"]) == {"EXECUTE", "EXECUTE_LIMITED", "WITHHOLD", "BACKGROUND_ONLY", "IGNORE"}


def test_provisional_splits_are_balanced_and_keep_pairs_together() -> None:
    plan = json.loads((OUT / "splits/provisional_split_plan_v2.json").read_text())
    slots = {row["slot_id"]: row for row in jsonl("blueprint/paired_slots_144.jsonl")}
    assert plan["status"] == "PROVISIONAL_NOT_LOCKED"
    for split, row in plan["splits"].items():
        assert (row["pair_groups"], row["paired_slots"], row["unpaired_slots"], row["total_slots"]) == (24, 48, 112, 160)
        assert all(slots[slot_id]["provisional_split"] == split for slot_id in row["paired_slot_ids"])


def test_batch_001_allocation_is_valid_but_not_authorized() -> None:
    row = json.loads((OUT / "batch_allocations/batch_001_slot_allocation_v2.json").read_text())
    assert row["status"] == "VALID_SLOTS_ALLOCATED_NOT_AUTHORIZED"
    assert row["counts"] == {"slots": 24, "pair_groups": 6, "paired_slots": 12, "unpaired_slots": 12}
    assert len(row["selection_coverage"]["categories"]) == 6
    assert len(row["selection_coverage"]["principal_intervention_types"]) >= 6
    assert row["selection_coverage"]["delta_kinds"] == ["ONE_POLICY_DELTA", "TWO_DEPENDENT_POLICY_DELTAS"]
    assert len(row["selection_coverage"]["difficulty_profiles"]) >= 2
    assert row["case_generation_authorized"] is False


def test_human_review_package_has_81_completed_authoritative_units() -> None:
    rows = jsonl("review/human_review_queue.jsonl")
    assert len(rows) == 81
    assert Counter(row["review_type"] for row in rows) == Counter(PAIR_GROUP=72, CATEGORY_QUOTA=6, GLOBAL_QUOTA=1, SPLIT_SUMMARY=1, BATCH_ALLOCATION=1)
    assert Counter(row["decision"] for row in rows) == Counter(CORRECT_AND_CONFIRM=47, REJECT_AND_REDESIGN=34)
    assert all((OUT / row["artifact_path"]).exists() for row in rows)
    assert sha(OUT / "review/human_review_queue.jsonl") == "77dd0889f595cafa9927fe7de8e1ff6d4c469dd6ce4002add8387d51ae9be023"
    assert len(list((OUT / "review/pair_group_reviews").glob("*.md"))) == 72
    assert len(list((OUT / "review/category_reviews").glob("*.md"))) == 6


def test_all_blueprint_audits_pass() -> None:
    for path in (OUT / "audits").glob("*.json"):
        assert json.loads(path.read_text())["status"] == "PASS", path.name
    complete = json.loads((OUT / "audits/complete_blueprint_validation_report.json").read_text())
    assert complete["invalid_pair_groups"] == 0
    assert complete["unclassified_pair_differences"] == 0
    assert complete["generic_premise_specs"] == 0
    assert complete["answerability_mismatches"] == 0
    assert complete["difficulty_mismatches"] == 0


def test_manifest_and_checksums_preserve_the_unlocked_v2_snapshot() -> None:
    manifest = yaml.safe_load((OUT / "manifest/blueprint_v2_manifest.yaml").read_text())
    assert manifest["status"] == "HUMAN_REVIEW_PENDING" and manifest["locked"] is False
    assert manifest["review_units"] == 81 and manifest["all_decisions_pending"] is True
    assert manifest["production_cases_materialized"] == 0
    checksums = {}
    for line in (OUT / "manifest/blueprint_v2_checksums.sha256").read_text().splitlines():
        digest, relative = line.split("  ", 1); checksums[relative] = digest
    authorized_human_return = {"review/human_review_queue.jsonl"}
    assert checksums and all(
        relative in authorized_human_return or sha(OUT / relative) == digest
        for relative, digest in checksums.items()
    )
    assert sha(OUT / "manifest/blueprint_v2_checksums.sha256") == "07313cdbeb22a24ddda5f04a19ccc9f32103e2393b2273c0fbc781d37b5643d4"


def test_no_case_long_evaluator_experiment_or_manuscript_change() -> None:
    complete = json.loads((OUT / "audits/complete_blueprint_validation_report.json").read_text())
    assert complete["core_cases_generated"] == complete["long_histories_generated"] == 0
    assert complete["evaluator_modified"] is False and complete["experiments_run"] is False
    assert complete["manuscript_prose_modified"] is False and complete["external_api_calls"] == 0
    assert sha(ROOT / "writing/sections/03_cadmr_bench/merged_draft.md") == "3e2430f1abae4f5a365dffd1913e8135ca32206ee4ffb6f84b9e1b7abb619d19"


def test_workflow_task_is_authorized_active_or_complete() -> None:
    tasks = yaml.safe_load((ROOT / "writing/task_registry.yaml").read_text())["tasks"]
    task = next(row for row in tasks if row["task_id"] == "BENCH-V28-CORE-T05R-BP")
    assert task["task_type"] == "PRODUCTION_BLUEPRINT_REPAIR"
    assert task["status"] in {"IN_PROGRESS", "PAIR_FIRST_BLUEPRINT_V2_CREATED"}
    assert task["human_approval"] == "PENDING"
    assert task["generation_mode"] == "STRUCTURED_BLUEPRINT_AUTHORING"
    assert task["external_api_calls"] == 0
