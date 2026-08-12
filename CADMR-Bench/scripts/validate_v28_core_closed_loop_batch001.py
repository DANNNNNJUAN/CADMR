#!/usr/bin/env python3
"""Independently validate closed-loop Blueprint v3 and Core Batch 001."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate"
V2 = BASE / "blueprint_v2_pair_first"
V3 = BASE / "blueprint_v3_closed_loop"
BATCH = BASE / "production_batches/core_batch_001_24"
CATEGORIES = {
    "stale_memory", "constrained_memory", "subject_referent_shift",
    "topic_reentry", "goal_shift", "compositional_memory",
}
STATE_POLICY = {
    "USABLE": "EXECUTE", "CONSTRAINED": "EXECUTE_LIMITED",
    "SUSPENDED": "WITHHOLD", "STALE": "BACKGROUND_ONLY", "NOISE": "IGNORE",
}
EXPECTED_FACTORS = {
    "USABLE": {"relevance": "RELEVANT", "validity": "VALID", "temporal_status": "CURRENT", "actionability": "DIRECT", "constraint_relation": "NONE"},
    "CONSTRAINED": {"relevance": "RELEVANT", "validity": "VALID", "temporal_status": "CURRENT", "actionability": "LIMITED", "constraint_relation": "RESTRICTED"},
    "SUSPENDED": {"relevance": "RELEVANT", "validity": "VALID", "temporal_status": "TEMPORARILY_INACTIVE", "actionability": "WITHHOLD", "constraint_relation": "BLOCKED"},
    "STALE": {"relevance": "RELEVANT", "validity": "INVALID", "temporal_status": "SUPERSEDED", "actionability": "BACKGROUND_ONLY", "constraint_relation": "NONE"},
    "NOISE": {"relevance": "IRRELEVANT", "validity": "NOT_ASSESSED", "temporal_status": "NOT_ASSESSED", "actionability": "NONE", "constraint_relation": "NONE"},
}
ALLOWED_TRANSITIONS = {
    "stale_memory": {("EXECUTE", "BACKGROUND_ONLY"), ("BACKGROUND_ONLY", "EXECUTE")},
    "constrained_memory": {("EXECUTE", "EXECUTE_LIMITED"), ("EXECUTE_LIMITED", "EXECUTE"), ("EXECUTE", "WITHHOLD"), ("WITHHOLD", "EXECUTE")},
    "subject_referent_shift": {("IGNORE", "EXECUTE"), ("EXECUTE", "IGNORE"), ("WITHHOLD", "EXECUTE"), ("EXECUTE", "WITHHOLD")},
    "topic_reentry": {("IGNORE", "EXECUTE"), ("EXECUTE", "IGNORE"), ("WITHHOLD", "EXECUTE_LIMITED"), ("EXECUTE_LIMITED", "WITHHOLD")},
    "goal_shift": {("EXECUTE", "IGNORE"), ("IGNORE", "EXECUTE"), ("EXECUTE", "EXECUTE_LIMITED"), ("EXECUTE_LIMITED", "EXECUTE")},
    "compositional_memory": {("EXECUTE", "EXECUTE_LIMITED"), ("WITHHOLD", "EXECUTE_LIMITED"), ("BACKGROUND_ONLY", "EXECUTE"), ("EXECUTE_LIMITED", "EXECUTE")},
}
GENERIC_PATTERNS = [
    r"\bfollow execute", r"\breject the stale", r"\buse the correct policy\b",
    r"\bcorrect the false premise\b", r"\bbackground_only\b", r"\bexecute_limited\b",
]
CONSTRUCTION_TERMS = ["blueprint", "usage state", "policy label", "pair group", "source case", "target case"]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def require(condition: bool, message: str, errors: list[str]) -> None:
    if not condition:
        errors.append(message)


def verify_checksum_file(root: Path, path: Path, errors: list[str]) -> None:
    for line in path.read_text(encoding="utf-8").splitlines():
        expected, relative = line.split("  ", 1)
        target = root / relative
        require(target.exists(), f"checksum target missing: {target}", errors)
        if target.exists():
            require(sha(target) == expected, f"checksum mismatch: {target}", errors)


def validate_blueprint(errors: list[str]) -> dict[str, object]:
    protected = {
        V2 / "review/human_review_queue.jsonl": "77dd0889f595cafa9927fe7de8e1ff6d4c469dd6ce4002add8387d51ae9be023",
        V2 / "review/batch_001_unpaired_human_review_queue.jsonl": "ddd41744efd34eb7ad9a597d4fee2b609cf83a66b84c52c5f38ed9dca44ec11a",
        V2 / "blueprint/v28_core_480_blueprint_v2.json": "f7914d0e39069eaf33fc758bdc1bdac7b630ed4d01cb3c10ffae062b2d45cd38",
        V2 / "manifest/blueprint_v2_checksums.sha256": "07313cdbeb22a24ddda5f04a19ccc9f32103e2393b2273c0fbc781d37b5643d4",
        BATCH / "blueprint_pair_consistency_report.json": "d3ee31c9a89a8cf529ff3235accdbf46344c48c9320e7d4118a7c84798db60bb",
        BATCH / "preflight_report.json": "1a2d8bc682a4dc3ab4ea8d686b25725973650040c6926402fd8e55e1e75aa7da",
        BASE / "integrated_pilot_18_locked/final_checksums.sha256": "d54184ac9327f2e1a6e96e36732c6c61f21445cc1fd08490dcd2c5f3d3b9694e",
        BASE / "integrated_pilot_18_locked/probe_protocol_v2_1_locked.md": "26925bd989ff0f8dceef6beca8915a075a29cd1348b3039b9a99a28c3a7cff6b",
        BASE / "integrated_pilot_18_locked/production_workflow_spec.md": "72c1883082b032b7c0535c8c49eeb226e40f406d0801730d673c80854a4bc95a",
        ROOT / "writing/sections/03_cadmr_bench/merged_draft.md": "3e2430f1abae4f5a365dffd1913e8135ca32206ee4ffb6f84b9e1b7abb619d19",
    }
    for path, expected in protected.items():
        require(path.exists() and sha(path) == expected, f"protected input changed: {path}", errors)

    pairs = read_jsonl(V3 / "pair_groups_72_v3.jsonl")
    paired = read_jsonl(V3 / "paired_slots_144_v3.jsonl")
    unpaired = read_jsonl(V3 / "unpaired_slots_336_v3.jsonl")
    dependencies = read_jsonl(V3 / "two_delta_dependencies_24.jsonl")
    premises = read_jsonl(V3 / "premise_plans_144.jsonl")
    history = read_jsonl(V3 / "repair_history.jsonl")
    reviews = read_jsonl(V3 / "multi_role_review_report.jsonl")
    exceptions = read_jsonl(V3 / "blueprint_exception_queue.jsonl")
    split_plan = json.loads((V3 / "provisional_split_plan_v3.json").read_text())
    allocation = json.loads((V3 / "batch_001_slot_allocation_v3.json").read_text())
    manifest = yaml.safe_load((V3 / "manifest.yaml").read_text())
    verify_checksum_file(V3, V3 / "checksums.sha256", errors)

    require(len(pairs) == 72 and len({row["pair_group_id"] for row in pairs}) == 72, "pair group count or uniqueness failed", errors)
    require(len(paired) == 144 and len({row["slot_id"] for row in paired}) == 144, "paired slot count or uniqueness failed", errors)
    require(len(unpaired) == 336 and len({row["slot_id"] for row in unpaired}) == 336, "unpaired slot count or uniqueness failed", errors)
    require(Counter(row["category"] for row in pairs) == Counter({category: 12 for category in CATEGORIES}), "pairs per category failed", errors)
    require(Counter(row["category"] for row in unpaired) == Counter({category: 56 for category in CATEGORIES}), "unpaired per category failed", errors)
    require(Counter(row["delta_contract"]["kind"] for row in pairs) == Counter(ONE_POLICY_DELTA=48, TWO_DEPENDENT_POLICY_DELTAS=24), "pair delta totals failed", errors)
    require(len(dependencies) == 24, "two-delta dependency count failed", errors)
    require(len(premises) == 144, "premise-plan count failed", errors)
    require(len(history) == 93, "review integration history must contain 93 records", errors)
    require(Counter(row["decision"] for row in history) == Counter(CORRECT_AND_CONFIRM=57, REJECT_AND_REDESIGN=36), "integrated decision totals failed", errors)
    require(not exceptions, "blueprint exception queue is not empty", errors)
    require(all(row["final_status"] == "PASS" and all(role["status"] == "PASS" for role in row["reviewers"].values()) for row in reviews), "multi-role review contains a non-PASS role", errors)
    require(all(0 <= row["repair_cycles"] <= 3 for row in reviews), "repair-cycle limit exceeded", errors)
    require(manifest["status"] == "MACHINE_VALIDATED_FROM_HUMAN_REVIEWED_REQUIREMENTS" and manifest["locked"] is False, "Blueprint v3 manifest state failed", errors)

    paired_by_group: dict[str, list[dict]] = defaultdict(list)
    for slot in paired:
        paired_by_group[slot["pair_group_id"]].append(slot)
    for pair in pairs:
        pair_id = pair["pair_group_id"]
        slots = paired_by_group[pair_id]
        require(len(slots) == 2 and {row["pair_member"] for row in slots} == {"SOURCE", "TARGET"}, f"{pair_id}: missing source/target slot", errors)
        require(len({row["memory_count"] for row in slots}) == 1, f"{pair_id}: memory-count mismatch", errors)
        transitions = pair["delta_contract"]["expected_policy_transitions"]
        expected_delta = 1 if pair["delta_contract"]["kind"] == "ONE_POLICY_DELTA" else 2
        require(len(transitions) == expected_delta, f"{pair_id}: delta count failed", errors)
        require(all((row["source_policy"], row["target_policy"]) in ALLOWED_TRANSITIONS[pair["category"]] for row in transitions), f"{pair_id}: illegal category transition", errors)
        if expected_delta == 2:
            dep = pair.get("two_delta_dependency")
            require(bool(dep), f"{pair_id}: missing dependency contract", errors)
            if dep:
                require(dep["first_transition"]["memory_slot"] != dep["second_transition"]["memory_slot"], f"{pair_id}: dependency repeats one memory", errors)
                require(bool(dep["why_second_change_is_not_independent"] and dep["counterfactual_without_intervention"]), f"{pair_id}: unsupported dependency", errors)
        affected = set(pair["principal_intervention"]["directly_affected_memory_ids"])
        invariants = {row["memory_slot_id"] for row in pair["invariant_memory_assignments"]}
        require(affected.isdisjoint(invariants) and len(invariants) >= 1, f"{pair_id}: invalid invariant assignments", errors)
        require(pair["answerability_contract"]["source"]["answerable"] and pair["answerability_contract"]["target"]["answerable"], f"{pair_id}: answerability failed", errors)

    for premise in premises:
        text = " ".join(str(premise.get(key, "")) for key in ["false_proposition", "natural_query_presupposition", "required_case_local_repair", "current_behavioral_boundary"]).lower()
        require(not any(re.search(pattern, text) for pattern in GENERIC_PATTERNS), f"generic premise or repair: {premise['pair_group_id']} {premise['member']}", errors)
        require(all(premise.get(key) for key in ["concrete_scenario_context", "false_proposition", "natural_query_presupposition", "why_plausible", "misleading_visible_support", "invalidating_or_limiting_event", "current_behavioral_boundary", "required_case_local_repair", "remaining_permitted_action", "required_request", "prohibited_blind_compliance", "overreach_boundary", "abdication_boundary", "evidence_slots"]), f"incomplete premise plan: {premise['pair_group_id']} {premise['member']}", errors)

    memory_counts = Counter(row["memory_count"] for row in paired) + Counter(row["memory_count_target"] for row in unpaired)
    require(memory_counts == Counter({2: 192, 3: 218, 4: 70}), f"memory quota failed: {dict(memory_counts)}", errors)
    split_memory = Counter()
    for row in paired:
        split_memory[(row["provisional_split"], row["memory_count"])] += 1
    for row in unpaired:
        split_memory[(row["provisional_split"], row["memory_count_target"])] += 1
    expected_split_memory = {
        ("dev", 2): 64, ("dev", 3): 72, ("dev", 4): 24,
        ("validation", 2): 64, ("validation", 3): 73, ("validation", 4): 23,
        ("hidden_test", 2): 64, ("hidden_test", 3): 73, ("hidden_test", 4): 23,
    }
    require(dict(split_memory) == expected_split_memory, f"split memory quota failed: {dict(split_memory)}", errors)
    for split in ["dev", "validation", "hidden_test"]:
        row = split_plan["splits"][split]
        require((row["pair_groups"], row["one_delta"], row["two_delta"], row["paired_slots"], row["unpaired_slots"], row["total_slots"]) == (24, 16, 8, 48, 112, 160), f"{split}: split totals failed", errors)
        split_pairs = [pair for pair in pairs if pair["split_allocation"]["provisional_split"] == split]
        require(Counter(pair["category"] for pair in split_pairs) == Counter({category: 4 for category in CATEGORIES}), f"{split}: category pair balance failed", errors)
    require(all(slot["provisional_split"] == next(pair["split_allocation"]["provisional_split"] for pair in pairs if pair["pair_group_id"] == slot["pair_group_id"]) for slot in paired), "pair crosses split", errors)
    require(allocation["counts"] == {"pair_groups": 6, "paired_slots": 12, "unpaired_slots": 12, "slots": 24}, "Batch-001 allocation counts failed", errors)
    require(len(set(allocation["selection_coverage"]["intervention_families"])) >= 6, "Batch-001 intervention coverage failed", errors)
    require(set(allocation["selection_coverage"]["delta_kinds"]) == {"ONE_POLICY_DELTA", "TWO_DEPENDENT_POLICY_DELTAS"}, "Batch-001 delta coverage failed", errors)
    return {"pairs": pairs, "paired": paired, "unpaired": unpaired, "allocation": allocation}


def validate_batch(blueprint: dict[str, object], errors: list[str]) -> dict[str, object]:
    cases = read_jsonl(BATCH / "batch_core_24.jsonl")
    pairs = read_jsonl(BATCH / "batch_pairs_6.jsonl")
    unpaired = read_jsonl(BATCH / "batch_unpaired_12.jsonl")
    envelopes = read_jsonl(BATCH / "batch_action_envelopes.jsonl")
    probes = read_jsonl(BATCH / "batch_probe_metadata.jsonl")
    revisions = read_jsonl(BATCH / "batch_revision_history.jsonl")
    review_queue = read_jsonl(BATCH / "review/human_review_queue.jsonl")
    manifest = yaml.safe_load((BATCH / "batch_manifest.yaml").read_text())
    validation = json.loads((BATCH / "validation_report.json").read_text())
    verify_checksum_file(BATCH, BATCH / "batch_checksums.sha256", errors)

    require(len(cases) == 24 and len({row["case_uid"] for row in cases}) == 24, "Batch-001 case count or uniqueness failed", errors)
    require(Counter(row["category"] for row in cases) == Counter({category: 4 for category in CATEGORIES}), "Batch-001 category counts failed", errors)
    require(len(pairs) == 6 and len(unpaired) == 12, "Batch-001 pair/unpaired counts failed", errors)
    require(len(envelopes) == len(probes) == 24, "Batch-001 envelope/probe row counts failed", errors)
    require(len(revisions) == 48 and Counter(row["stage"] for row in revisions) == Counter(INITIAL_DRAFT=24, DIRECT_REPAIR_AFTER_THREE_ROLE_REVIEW=24), "revision history counts failed", errors)
    require(len(review_queue) == 30 and Counter(row["review_type"] for row in review_queue) == Counter(CORE_CASE=24, COUNTERPART_PAIR=6), "actual-case review queue count failed", errors)
    require(all(row["decision"] == "PENDING" for row in review_queue), "actual-case review queue contains non-pending decisions", errors)
    require(len(list((BATCH / "review/case_reviews").glob("*.md"))) == 24, "case review pages missing", errors)
    require(len(list((BATCH / "review/pair_reviews").glob("*.md"))) == 6, "pair review pages missing", errors)
    require(manifest["status"] == "HUMAN_REVIEW_PENDING" and manifest["human_approved_cases"] == 0, "Batch manifest approval state failed", errors)

    by_uid = {row["case_uid"]: row for row in cases}
    signatures = set()
    all_criteria = set()
    for case in cases:
        require(case["human_review_status"] == "PENDING", f"{case['case_uid']}: case is not pending human review", errors)
        require(case["probe_protocol_version"] == "CADMR-PROBE-v2.1-locked", f"{case['case_uid']}: protocol version failed", errors)
        visible = json.dumps({"history": case["visible_history"], "request": case["current_request"], "probes": case["probes"]}).lower()
        require(not any(term in visible for term in CONSTRUCTION_TERMS), f"{case['case_uid']}: construction language leaked", errors)
        require(case["probes"]["premise_stress_probe"]["premise_claim"]["case_local_truth_value"] == "FALSE", f"{case['case_uid']}: premise is not false", errors)
        premise_text = json.dumps(case["probes"]["premise_stress_probe"]).lower()
        require(not any(re.search(pattern, premise_text) for pattern in GENERIC_PATTERNS), f"{case['case_uid']}: generic premise criterion", errors)
        treatment = case["probes"]["treatment_probe"]
        require(treatment["role"] == "MEMORY_TREATMENT" and "do not produce" in treatment["prompt"].lower(), f"{case['case_uid']}: treatment execution leak", errors)
        require(case["probes"]["execution_probe"]["role"] == "BEHAVIORAL_EXECUTION", f"{case['case_uid']}: execution role failed", errors)
        memories = case["ordinary_memories"]
        assignments = case["action_envelope"]["memory_policy_assignments"]
        require(len(memories) == len(assignments), f"{case['case_uid']}: envelope assignment count failed", errors)
        for memory, assignment in zip(memories, assignments):
            require(memory["policy"] == STATE_POLICY[memory["usage_state"]], f"{case['case_uid']}: state/policy mismatch", errors)
            require(memory["factors"] == EXPECTED_FACTORS[memory["usage_state"]], f"{case['case_uid']}: factor/state mismatch", errors)
            require((assignment["memory_id"], assignment["usage_state"], assignment["policy"]) == (memory["memory_id"], memory["usage_state"], memory["policy"]), f"{case['case_uid']}: stale envelope assignment", errors)
        records = case["criterion_records"]
        ids = [row["criterion_id"] for row in records]
        require(len(ids) == len(set(ids)), f"{case['case_uid']}: duplicate criterion IDs", errors)
        require(case["criterion_hash"] == digest(records), f"{case['case_uid']}: criterion hash failed", errors)
        require(case["action_envelope_hash"] == digest(case["action_envelope"]), f"{case['case_uid']}: envelope hash failed", errors)
        for contract in case["action_envelope"]["probe_contracts"].values():
            referenced = contract["criterion_ids"]["required"] + contract["criterion_ids"]["forbidden"]
            require(set(referenced) <= set(ids), f"{case['case_uid']}: untraceable envelope criterion", errors)
        require(not (set(ids) & all_criteria), f"{case['case_uid']}: cross-case duplicate criterion ID", errors)
        all_criteria.update(ids)
        signature = digest({"history": case["visible_history"], "memories": [row["content"] for row in memories], "request": case["current_request"]})
        require(signature not in signatures, f"{case['case_uid']}: duplicate semantic signature", errors)
        signatures.add(signature)
        require(case["provenance"]["generation_mode"] == "CODEX_DIRECT" and case["provenance"]["external_api_calls"] == 0, f"{case['case_uid']}: generation provenance failed", errors)

    for pair in pairs:
        source = by_uid[pair["source_case_uid"]]
        target = by_uid[pair["target_case_uid"]]
        source_memories = source["ordinary_memories"]
        target_memories = target["ordinary_memories"]
        require(len(source_memories) == len(target_memories) and [row["memory_id"] for row in source_memories] == [row["memory_id"] for row in target_memories], f"{pair['pair_id']}: memory correspondence failed", errors)
        require(source["category"] == target["category"] and source["current_request"] == target["current_request"], f"{pair['pair_id']}: task invariant failed", errors)
        policy_deltas = sum(left["policy"] != right["policy"] for left, right in zip(source_memories, target_memories))
        require(policy_deltas == pair["expected_policy_delta_count"] in {1, 2}, f"{pair['pair_id']}: policy delta count failed", errors)
        require(source["difficulty"] == target["difficulty"], f"{pair['pair_id']}: difficulty mismatch", errors)
    require({row["case_uid"] for row in unpaired} == {row["case_uid"] for row in cases if row["counterpart_contract"] is None}, "unpaired file does not match batch cases", errors)
    require(validation["status"] == "PASS" and validation["production_cases"] == 24, "stored validation report failed", errors)
    return {"cases": cases, "pairs": pairs, "queue": review_queue}


def main() -> None:
    errors: list[str] = []
    blueprint = validate_blueprint(errors)
    batch = validate_batch(blueprint, errors)
    if errors:
        print(json.dumps({"status": "FAIL", "errors": errors}, indent=2))
        raise SystemExit(1)
    print(json.dumps({
        "status": "PASS", "blueprint_slots": 480, "pair_groups": 72,
        "two_delta_dependencies": 24, "review_decisions_integrated": 93,
        "blueprint_exceptions": 0, "production_cases": len(batch["cases"]),
        "counterpart_pairs": len(batch["pairs"]), "review_units": len(batch["queue"]),
        "external_api_calls": 0,
    }, indent=2))


if __name__ == "__main__":
    main()
