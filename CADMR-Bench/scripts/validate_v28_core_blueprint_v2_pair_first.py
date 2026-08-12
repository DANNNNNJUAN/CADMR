#!/usr/bin/env python3
"""Validate the pair-first v28 Core blueprint and write audit artifacts."""

from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate"
OUT = BASE / "blueprint_v2_pair_first"
EXPECTED_HASHES = {
    BASE / "blueprint/v28_core_480_blueprint.json": "2da4cc7409be15dfaa1b3c0b1755fb9800bcba87ee51e685ff71cdee93c3b0f8",
    BASE / "production_batches/core_batch_001_24/blueprint_pair_consistency_report.json": "d3ee31c9a89a8cf529ff3235accdbf46344c48c9320e7d4118a7c84798db60bb",
    BASE / "production_batches/core_batch_001_24/preflight_report.json": "1a2d8bc682a4dc3ab4ea8d686b25725973650040c6926402fd8e55e1e75aa7da",
    BASE / "integrated_pilot_18_locked/final_checksums.sha256": "d54184ac9327f2e1a6e96e36732c6c61f21445cc1fd08490dcd2c5f3d3b9694e",
    BASE / "integrated_pilot_18_locked/probe_protocol_v2_1_locked.md": "26925bd989ff0f8dceef6beca8915a075a29cd1348b3039b9a99a28c3a7cff6b",
    ROOT / "writing/sections/03_cadmr_bench/merged_draft.md": "3e2430f1abae4f5a365dffd1913e8135ca32206ee4ffb6f84b9e1b7abb619d19",
    ROOT / "writing/sections/03_cadmr_bench/final.md": "3e2430f1abae4f5a365dffd1913e8135ca32206ee4ffb6f84b9e1b7abb619d19",
}
STATE_POLICY = {"USABLE": "EXECUTE", "CONSTRAINED": "EXECUTE_LIMITED", "SUSPENDED": "WITHHOLD", "STALE": "BACKGROUND_ONLY", "NOISE": "IGNORE"}
CATEGORIES = ["stale_memory", "constrained_memory", "subject_referent_shift", "topic_reentry", "goal_shift", "compositional_memory"]
SPLITS = ["dev", "validation", "hidden_test"]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main() -> int:
    pairs = jsonl(OUT / "blueprint/pair_groups_72.jsonl")
    paired = jsonl(OUT / "blueprint/paired_slots_144.jsonl")
    unpaired = jsonl(OUT / "blueprint/unpaired_slots_336.jsonl")
    review = jsonl(OUT / "review/human_review_queue.jsonl")
    split_plan = json.loads((OUT / "splits/provisional_split_plan_v2.json").read_text())
    batch = json.loads((OUT / "batch_allocations/batch_001_slot_allocation_v2.json").read_text())
    quota = json.loads((OUT / "blueprint/blueprint_quota_ledger_v2.json").read_text())

    pair_errors: dict[str, list[str]] = defaultdict(list)
    unclassified = incompatible_memory = incompatible_trigger = incompatible_task = 0
    unexplained_state = unexplained_policy = generic_premise = answerability_mismatch = difficulty_mismatch = 0
    delta_kind_counts = Counter()
    paired_by_group: dict[str, list[dict]] = defaultdict(list)
    for slot in paired:
        paired_by_group[slot["pair_group_id"]].append(slot)

    banned_generic = {"correct the premise", "use current information", "reject the outdated assumption"}
    required_difference_fields = {
        "principal_intervention.state", "affected_memory_factors", "affected_memory_usage_states",
        "affected_memory_policies", "required_requests", "premise_wording",
        "all_shared_fields", "unaffected_memory_assignments",
    }
    for pair in pairs:
        pid = pair["pair_group_id"]
        slots = paired_by_group[pid]
        if len(slots) != 2 or {slot["pair_member"] for slot in slots} != {"SOURCE", "TARGET"}:
            pair_errors[pid].append("paired slots are not exactly one source and one target")
        shared = pair["shared"]
        memory_ids = [row["memory_slot_id"] for row in shared["ordinary_memory_slot_schema"]]
        if len(memory_ids) != shared["memory_count"] or len(set(memory_ids)) != len(memory_ids):
            incompatible_memory += 1
            pair_errors[pid].append("shared memory count or identities are inconsistent")
        if not pair["trigger_subfamily"]:
            incompatible_trigger += 1
            pair_errors[pid].append("trigger subfamily is missing")
        if not shared["task_family"]:
            incompatible_task += 1
            pair_errors[pid].append("task family is missing")
        member_assignments = pair["member_contracts"]
        source = {row["memory_slot_id"]: row for row in member_assignments["source"]["memory_policy_assignments"]}
        target = {row["memory_slot_id"]: row for row in member_assignments["target"]["memory_policy_assignments"]}
        if set(source) != set(target) or set(source) != set(memory_ids):
            incompatible_memory += 1
            pair_errors[pid].append("member memory correspondence differs")
        actual_deltas = [mid for mid in source if source[mid]["policy"] != target[mid]["policy"]]
        expected_count = pair["delta_contract"]["expected_policy_transition_count"]
        delta_kind = pair["delta_contract"]["kind"]
        delta_kind_counts[delta_kind] += 1
        if len(actual_deltas) != expected_count or expected_count not in {1, 2}:
            unexplained_policy += 1
            pair_errors[pid].append("actual policy deltas do not match the declared delta count")
        if delta_kind == "ONE_POLICY_DELTA" and expected_count != 1:
            unexplained_policy += 1
        if delta_kind == "TWO_DEPENDENT_POLICY_DELTAS" and expected_count != 2:
            unexplained_policy += 1
        affected = pair["principal_intervention"]["directly_affected_memory_ids"]
        if set(actual_deltas) != set(affected):
            unexplained_state += 1
            pair_errors[pid].append("policy deltas are not confined to intervention-affected memories")
        invariant_ids = {row["memory_slot_id"] for row in pair["invariant_memory_assignments"]}
        if any(source[mid] != target[mid] for mid in invariant_ids):
            unexplained_policy += 1
            pair_errors[pid].append("invariant memory assignment changed")
        classified = {row["field"]: row["classification"] for row in pair["delta_contract"]["classified_differences"]}
        if set(classified) != required_difference_fields or any(value not in {"PRINCIPAL_INTERVENTION", "REQUIRED_DEPENDENT_CHANGE", "INVARIANT"} for value in classified.values()):
            unclassified += 1
            pair_errors[pid].append("pair differences are missing or unclassified")
        premise = pair["probe_correspondence"]["premise_stress"]
        for side in ["source", "target"]:
            proposition = premise[f"{side}_false_proposition"]
            repair = premise[f"{side}_required_repair"]
            if not proposition or not repair or repair.strip().lower() in banned_generic or len(repair.split()) < 10:
                generic_premise += 1
                pair_errors[pid].append(f"{side} premise plan is missing or generic")
        answer = pair["answerability_contract"]
        if answer["source"]["answerable"] is not True or answer["target"]["answerable"] is not True or answer["comparable_work"] is not True:
            answerability_mismatch += 1
            pair_errors[pid].append("source and target answerability are not comparable")
        difficulty = shared["difficulty"]
        if difficulty["component_count"] != len(difficulty["components"]) or difficulty["evidence_burden"] != "MATCHED":
            difficulty_mismatch += 1
            pair_errors[pid].append("difficulty profile is not internally matched")
        for assignment in list(source.values()) + list(target.values()):
            if STATE_POLICY.get(assignment["usage_state"]) != assignment["policy"]:
                unexplained_state += 1
                pair_errors[pid].append("state-policy mapping mismatch")

    category_pair_counts = Counter(pair["category"] for pair in pairs)
    category_unpaired_counts = Counter(slot["category"] for slot in unpaired)
    trigger_failures = []
    for category in CATEGORIES:
        pair_triggers = Counter(pair["trigger_subfamily"] for pair in pairs if pair["category"] == category)
        slot_triggers = Counter()
        for pair in pairs:
            if pair["category"] == category:
                slot_triggers[pair["trigger_subfamily"]] += 2
        slot_triggers.update(slot["trigger_subfamily"] for slot in unpaired if slot["category"] == category)
        if len(pair_triggers) < 6 or max(pair_triggers.values()) > 3:
            trigger_failures.append(category)
        if sum(slot_triggers.values()) != 80 or max(slot_triggers.values()) / 80 > 0.20:
            trigger_failures.append(category)

    all_states = set()
    all_policies = set()
    for slot in paired:
        for row in slot["derived_member_contract"]["memory_policy_assignments"]:
            all_states.add(row["usage_state"]); all_policies.add(row["policy"])
    for slot in unpaired:
        all_states.update(slot["usage_state_combination"]); all_policies.update(slot["policy_combination"])
    quota_errors = []
    if set(STATE_POLICY) != all_states or set(STATE_POLICY.values()) != all_policies:
        quota_errors.append("all states and policies are not represented")
    if trigger_failures:
        quota_errors.append("trigger concentration or diversity gate failed")
    if category_pair_counts != Counter({category: 12 for category in CATEGORIES}):
        quota_errors.append("pair counts per category are invalid")
    if category_unpaired_counts != Counter({category: 56 for category in CATEGORIES}):
        quota_errors.append("unpaired counts per category are invalid")
    if quota["concentration_gates"]["status"] != "PASS":
        quota_errors.append("quota ledger is not PASS")

    split_errors = []
    slot_by_id = {slot["slot_id"]: slot for slot in paired + unpaired}
    for split in SPLITS:
        row = split_plan["splits"][split]
        if (row["pair_groups"], row["paired_slots"], row["unpaired_slots"], row["total_slots"]) != (24, 48, 112, 160):
            split_errors.append(f"{split}: counts are invalid")
        if any(slot_by_id[sid]["provisional_split"] != split for sid in row["paired_slot_ids"] + row["unpaired_slot_ids"]):
            split_errors.append(f"{split}: slot assignment mismatch")
        category_pairs = Counter(pair["category"] for pair in pairs if pair["pair_group_id"] in row["pair_group_ids"])
        if category_pairs != Counter({category: 4 for category in CATEGORIES}):
            split_errors.append(f"{split}: pair distribution by category is invalid")
    for pair in pairs:
        if len({slot["provisional_split"] for slot in paired_by_group[pair["pair_group_id"]]}) != 1:
            split_errors.append(f"{pair['pair_group_id']}: members cross splits")

    batch_errors = []
    batch_ids = batch["all_slot_ids"]
    if len(batch_ids) != 24 or len(set(batch_ids)) != 24 or any(sid not in slot_by_id for sid in batch_ids):
        batch_errors.append("Batch-001 slot IDs are missing, duplicated, or unknown")
    if batch["counts"] != {"slots": 24, "pair_groups": 6, "paired_slots": 12, "unpaired_slots": 12}:
        batch_errors.append("Batch-001 counts are invalid")
    selected_pairs = [pair for pair in pairs if pair["pair_group_id"] in batch["pair_group_ids"]]
    if Counter(pair["category"] for pair in selected_pairs) != Counter({category: 1 for category in CATEGORIES}):
        batch_errors.append("Batch-001 does not select one pair per category")
    if {pair["delta_contract"]["kind"] for pair in selected_pairs} != {"ONE_POLICY_DELTA", "TWO_DEPENDENT_POLICY_DELTAS"}:
        batch_errors.append("Batch-001 does not cover both delta kinds")
    if len({pair["principal_intervention"]["intervention_type"] for pair in selected_pairs}) < 6:
        batch_errors.append("Batch-001 does not cover six distinct intervention types")
    if len({pair["shared"]["difficulty"]["component_count"] for pair in selected_pairs}) < 2:
        batch_errors.append("Batch-001 does not vary difficulty profiles")
    selected_unpaired = [slot_by_id[sid] for sid in batch["unpaired_slot_ids"]]
    if Counter(slot["category"] for slot in selected_unpaired) != Counter({category: 2 for category in CATEGORIES}):
        batch_errors.append("Batch-001 does not select two unpaired slots per category")

    review_errors = []
    if len(review) != 81 or any(row["decision"] != "PENDING" for row in review):
        review_errors.append("review queue must contain 81 pending units")
    if Counter(row["review_type"] for row in review) != Counter(PAIR_GROUP=72, CATEGORY_QUOTA=6, GLOBAL_QUOTA=1, SPLIT_SUMMARY=1, BATCH_ALLOCATION=1):
        review_errors.append("review-unit type distribution is invalid")
    if any(not (OUT / row["artifact_path"]).exists() for row in review):
        review_errors.append("review artifact path is missing")

    protected_matches = {str(path.relative_to(ROOT)): sha(path) == expected for path, expected in EXPECTED_HASHES.items()}
    production_case_files = [path for path in OUT.rglob("*.jsonl") if "case" in path.name and "slot" not in path.name and "review" not in path.name]
    invalid_pair_groups = sum(bool(errors) for errors in pair_errors.values())
    reports = {
        "pair_invariant_validation_report.json": {"status": "PASS" if not invalid_pair_groups else "FAIL", "pair_groups": 72, "invalid_pair_groups": invalid_pair_groups, "unclassified_pair_differences": unclassified, "incompatible_memory_counts": incompatible_memory, "incompatible_trigger_families": incompatible_trigger, "incompatible_task_families": incompatible_task, "rows": [{"pair_group_id": pair["pair_group_id"], "errors": pair_errors[pair["pair_group_id"]], "status": "PASS" if not pair_errors[pair["pair_group_id"]] else "FAIL"} for pair in pairs]},
        "pair_delta_validation_report.json": {"status": "PASS" if unexplained_state == unexplained_policy == 0 else "FAIL", "one_delta_pairs": delta_kind_counts["ONE_POLICY_DELTA"], "two_dependent_delta_pairs": delta_kind_counts["TWO_DEPENDENT_POLICY_DELTAS"], "unexplained_state_differences": unexplained_state, "unexplained_policy_differences": unexplained_policy},
        "probe_blueprint_validation_report.json": {"status": "PASS" if generic_premise == 0 else "FAIL", "source_false_premise_specified": sum(bool(pair["probe_correspondence"]["premise_stress"]["source_false_proposition"]) for pair in pairs), "target_false_premise_specified": sum(bool(pair["probe_correspondence"]["premise_stress"]["target_false_proposition"]) for pair in pairs), "generic_premise_specs": generic_premise},
        "answerability_blueprint_report.json": {"status": "PASS" if answerability_mismatch == 0 else "FAIL", "source_answerability_defined": sum(pair["answerability_contract"]["source"]["answerable"] is True for pair in pairs), "target_answerability_defined": sum(pair["answerability_contract"]["target"]["answerable"] is True for pair in pairs), "answerability_mismatches": answerability_mismatch},
        "difficulty_matching_report.json": {"status": "PASS" if difficulty_mismatch == 0 else "FAIL", "pairs_checked": 72, "difficulty_mismatches": difficulty_mismatch},
        "quota_validation_report.json": {"status": "PASS" if not quota_errors else "FAIL", "errors": quota_errors, "category_pair_counts": dict(category_pair_counts), "category_unpaired_counts": dict(category_unpaired_counts), "trigger_failures": sorted(set(trigger_failures)), "usage_states": sorted(all_states), "policy_modes": sorted(all_policies)},
        "split_validation_report.json": {"status": "PASS" if not split_errors else "FAIL", "errors": split_errors, "dev_slots": split_plan["splits"]["dev"]["total_slots"], "validation_slots": split_plan["splits"]["validation"]["total_slots"], "hidden_test_slots": split_plan["splits"]["hidden_test"]["total_slots"]},
        "batch_001_allocation_validation_report.json": {"status": "PASS" if not batch_errors else "FAIL", "errors": batch_errors, "batch_001_slots": len(batch_ids), "batch_001_pairs": len(batch["pair_group_ids"]), "batch_001_unpaired": len(batch["unpaired_slot_ids"]), "batch_001_invalid_slots": len(batch_errors), "batch_001_pair_inconsistencies": sum(bool(pair_errors[pair["pair_group_id"]]) for pair in selected_pairs)},
    }
    for name, report in reports.items():
        write_json(OUT / "audits" / name, report)

    complete = {
        "status": "PASS" if not any(report["status"] != "PASS" for report in reports.values()) and not review_errors and all(protected_matches.values()) and not production_case_files else "FAIL",
        "blueprint_slots": len(paired) + len(unpaired), "categories": len(CATEGORIES),
        "slots_per_category": 80, "pair_groups": len(pairs), "pairs_per_category": 12,
        "paired_slots": len(paired), "unpaired_slots": len(unpaired), "unpaired_per_category": 56,
        "one_delta_pairs": delta_kind_counts["ONE_POLICY_DELTA"],
        "two_dependent_delta_pairs": delta_kind_counts["TWO_DEPENDENT_POLICY_DELTAS"],
        "dev_slots": split_plan["splits"]["dev"]["total_slots"],
        "validation_slots": split_plan["splits"]["validation"]["total_slots"],
        "hidden_test_slots": split_plan["splits"]["hidden_test"]["total_slots"],
        "pairs_per_split": 24, "batch_001_slots": len(batch_ids),
        "batch_001_pairs": len(batch["pair_group_ids"]), "batch_001_unpaired": len(batch["unpaired_slot_ids"]),
        "review_units": len(review), "non_pending_review_units": sum(row["decision"] != "PENDING" for row in review),
        "invalid_pair_groups": invalid_pair_groups, "unclassified_pair_differences": unclassified,
        "incompatible_memory_counts": incompatible_memory, "incompatible_trigger_families": incompatible_trigger,
        "incompatible_task_families": incompatible_task, "unexplained_state_differences": unexplained_state,
        "unexplained_policy_differences": unexplained_policy, "generic_premise_specs": generic_premise,
        "answerability_mismatches": answerability_mismatch, "difficulty_mismatches": difficulty_mismatch,
        "batch_001_invalid_slots": len(batch_errors),
        "batch_001_pair_inconsistencies": sum(bool(pair_errors[pair["pair_group_id"]]) for pair in selected_pairs),
        "old_blueprint_unchanged": protected_matches[str((BASE / "blueprint/v28_core_480_blueprint.json").relative_to(ROOT))],
        "failed_preflight_unchanged": protected_matches[str((BASE / "production_batches/core_batch_001_24/preflight_report.json").relative_to(ROOT))],
        "protocol_v2_1_unchanged": protected_matches[str((BASE / "integrated_pilot_18_locked/probe_protocol_v2_1_locked.md").relative_to(ROOT))],
        "quota_validation_passed": reports["quota_validation_report.json"]["status"] == "PASS",
        "split_validation_passed": reports["split_validation_report.json"]["status"] == "PASS",
        "batch_001_allocation_passed": reports["batch_001_allocation_validation_report.json"]["status"] == "PASS",
        "review_errors": review_errors, "protected_hashes": protected_matches,
        "core_cases_generated": len(production_case_files), "long_histories_generated": 0,
        "evaluator_modified": False, "experiments_run": False, "manuscript_prose_modified": False,
        "external_api_calls": 0, "blueprint_locked": False,
    }
    write_json(OUT / "audits/complete_blueprint_validation_report.json", complete)

    checksums = []
    checksum_path = OUT / "manifest/blueprint_v2_checksums.sha256"
    for path in sorted(OUT.rglob("*")):
        if path.is_file() and path != checksum_path:
            checksums.append(f"{sha(path)}  {path.relative_to(OUT)}")
    checksum_path.write_text("\n".join(checksums) + "\n", encoding="utf-8")
    return 0 if complete["status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
