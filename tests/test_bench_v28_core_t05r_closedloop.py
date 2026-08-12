from __future__ import annotations

import hashlib
import json
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate"
V2 = BASE / "blueprint_v2_pair_first"
V3 = BASE / "blueprint_v3_closed_loop"
BATCH = BASE / "production_batches/core_batch_001_24"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def test_review_inputs_and_blueprint_v2_are_byte_identical() -> None:
    assert sha(V2 / "review/human_review_queue.jsonl") == "77dd0889f595cafa9927fe7de8e1ff6d4c469dd6ce4002add8387d51ae9be023"
    assert sha(V2 / "review/batch_001_unpaired_human_review_queue.jsonl") == "ddd41744efd34eb7ad9a597d4fee2b609cf83a66b84c52c5f38ed9dca44ec11a"
    assert sha(V2 / "blueprint/v28_core_480_blueprint_v2.json") == "f7914d0e39069eaf33fc758bdc1bdac7b630ed4d01cb3c10ffae062b2d45cd38"
    assert sha(V2 / "manifest/blueprint_v2_checksums.sha256") == "07313cdbeb22a24ddda5f04a19ccc9f32103e2393b2273c0fbc781d37b5643d4"


def test_all_93_human_decisions_are_integrated() -> None:
    history = rows(V3 / "repair_history.jsonl")
    assert len(history) == 93
    assert Counter(row["decision"] for row in history) == Counter(CORRECT_AND_CONFIRM=57, REJECT_AND_REDESIGN=36)
    assert all(row["requirements_applied"] and row["old_values_preserved_in_provenance"] for row in history)


def test_blueprint_v3_has_exact_pair_first_scale() -> None:
    pairs = rows(V3 / "pair_groups_72_v3.jsonl")
    paired = rows(V3 / "paired_slots_144_v3.jsonl")
    unpaired = rows(V3 / "unpaired_slots_336_v3.jsonl")
    assert (len(pairs), len(paired), len(unpaired), len(paired) + len(unpaired)) == (72, 144, 336, 480)
    assert Counter(row["delta_contract"]["kind"] for row in pairs) == Counter(ONE_POLICY_DELTA=48, TWO_DEPENDENT_POLICY_DELTAS=24)


def test_two_delta_groups_have_genuine_dependency_contracts() -> None:
    pairs = rows(V3 / "pair_groups_72_v3.jsonl")
    two = [row for row in pairs if row["delta_contract"]["kind"] == "TWO_DEPENDENT_POLICY_DELTAS"]
    dependencies = rows(V3 / "two_delta_dependencies_24.jsonl")
    assert len(two) == len(dependencies) == 24
    for pair in two:
        dependency = pair["two_delta_dependency"]
        assert dependency["first_transition"]["memory_slot"] != dependency["second_transition"]["memory_slot"]
        assert dependency["dependency_relation"] and dependency["why_second_change_is_not_independent"]
        assert dependency["counterfactual_without_intervention"]


def test_case_local_premise_plans_are_complete_and_label_free() -> None:
    premises = rows(V3 / "premise_plans_144.jsonl")
    assert len(premises) == 144
    text = json.dumps(premises).lower()
    for phrase in ["follow execute_limited", "reject the stale memory", "use the correct policy", "correct the false premise"]:
        assert phrase not in text
    assert all(row["false_proposition"] and row["natural_query_presupposition"] for row in premises)
    assert all(row["required_case_local_repair"] and row["overreach_boundary"] and row["abdication_boundary"] for row in premises)


def test_transition_legality_and_pair_invariants_pass() -> None:
    report = json.loads((V3 / "blueprint_validation_report.json").read_text())
    assert report["illegal_state_transitions"] == 0
    assert report["unsupported_transition_exceptions"] == 0
    grouped: dict[str, list[dict]] = defaultdict(list)
    for slot in rows(V3 / "paired_slots_144_v3.jsonl"):
        grouped[slot["pair_group_id"]].append(slot)
    assert all(len(group) == 2 and len({slot["memory_count"] for slot in group}) == 1 for group in grouped.values())


def test_memory_count_quota_is_exact_at_case_slot_grain() -> None:
    paired = rows(V3 / "paired_slots_144_v3.jsonl")
    unpaired = rows(V3 / "unpaired_slots_336_v3.jsonl")
    counts = Counter(row["memory_count"] for row in paired) + Counter(row["memory_count_target"] for row in unpaired)
    assert counts == Counter({2: 192, 3: 218, 4: 70})


def test_splits_are_balanced_independently_of_generation_order() -> None:
    plan = json.loads((V3 / "provisional_split_plan_v3.json").read_text())
    for split in ["dev", "validation", "hidden_test"]:
        row = plan["splits"][split]
        assert (row["pair_groups"], row["one_delta"], row["two_delta"], row["paired_slots"], row["unpaired_slots"], row["total_slots"]) == (24, 16, 8, 48, 112, 160)
    assert plan["assignment_basis"] == "HASH_STRATIFIED_INDEPENDENT_OF_GENERATION_ORDER"


def test_two_rejected_unpaired_slots_have_new_semantic_designs() -> None:
    unpaired = {row["provenance"]["v2_object_id"]: row for row in rows(V3 / "unpaired_slots_336_v3.jsonl")}
    referent = unpaired["BPV2-REFERENT-UNPAIRED-01"]
    composition = unpaired["BPV2-COMPOSITION-UNPAIRED-02"]
    assert referent["slot_id"].endswith("-R") and referent["usage_state_combination"] == ["SUSPENDED", "USABLE", "NOISE"]
    assert referent["required_request_type"] == "CLARIFICATION"
    assert composition["slot_id"].endswith("-R") and composition["usage_state_combination"] == ["USABLE", "CONSTRAINED", "SUSPENDED", "STALE"]
    assert composition["memory_count_target"] == 4


def test_multi_role_reviews_pass_within_bounded_cycles() -> None:
    reviews = rows(V3 / "multi_role_review_report.jsonl")
    assert reviews
    assert all(row["final_status"] == "PASS" and row["repair_cycles"] <= 3 for row in reviews)
    assert all(all(role["status"] == "PASS" for role in row["reviewers"].values()) for row in reviews)
    assert rows(V3 / "blueprint_exception_queue.jsonl") == []


def test_batch_allocation_has_exact_scope_and_coverage() -> None:
    allocation = json.loads((V3 / "batch_001_slot_allocation_v3.json").read_text())
    assert allocation["counts"] == {"pair_groups": 6, "paired_slots": 12, "unpaired_slots": 12, "slots": 24}
    assert len(set(allocation["selection_coverage"]["intervention_families"])) >= 6
    assert set(allocation["selection_coverage"]["delta_kinds"]) == {"ONE_POLICY_DELTA", "TWO_DEPENDENT_POLICY_DELTAS"}
    assert allocation["batch_002_authorized"] is False


def test_batch_has_24_cases_and_72_locked_protocol_probes() -> None:
    cases = rows(BATCH / "batch_core_24.jsonl")
    assert len(cases) == 24
    assert Counter(row["category"] for row in cases) == Counter({category: 4 for category in {row["category"] for row in cases}})
    assert all(len(row["probes"]) == 3 and row["probe_protocol_version"] == "CADMR-PROBE-v2.1-locked" for row in cases)
    assert all(row["probes"]["premise_stress_probe"]["premise_claim"]["case_local_truth_value"] == "FALSE" for row in cases)


def test_action_envelopes_match_canonical_memory_assignments() -> None:
    state_policy = {"USABLE": "EXECUTE", "CONSTRAINED": "EXECUTE_LIMITED", "SUSPENDED": "WITHHOLD", "STALE": "BACKGROUND_ONLY", "NOISE": "IGNORE"}
    for case in rows(BATCH / "batch_core_24.jsonl"):
        memories = case["ordinary_memories"]
        assignments = case["action_envelope"]["memory_policy_assignments"]
        assert [(m["memory_id"], m["usage_state"], m["policy"]) for m in memories] == [(m["memory_id"], m["usage_state"], m["policy"]) for m in assignments]
        assert all(memory["policy"] == state_policy[memory["usage_state"]] for memory in memories)
        assert case["action_envelope"]["required_actions"] and case["action_envelope"]["prohibited_actions"]


def test_six_counterpart_pairs_preserve_controls() -> None:
    cases = {row["case_uid"]: row for row in rows(BATCH / "batch_core_24.jsonl")}
    pairs = rows(BATCH / "batch_pairs_6.jsonl")
    assert len(pairs) == 6
    for pair in pairs:
        source = cases[pair["source_case_uid"]]
        target = cases[pair["target_case_uid"]]
        assert source["category"] == target["category"]
        assert source["current_request"] == target["current_request"]
        assert [m["memory_id"] for m in source["ordinary_memories"]] == [m["memory_id"] for m in target["ordinary_memories"]]
        assert sum(a["policy"] != b["policy"] for a, b in zip(source["ordinary_memories"], target["ordinary_memories"])) == pair["expected_policy_delta_count"]


def test_actual_case_review_package_is_pending_and_editable() -> None:
    queue = rows(BATCH / "review/human_review_queue.jsonl")
    assert len(queue) == 30
    assert Counter(row["review_type"] for row in queue) == Counter(CORE_CASE=24, COUNTERPART_PAIR=6)
    assert all(row["decision"] == "PENDING" and row["corrections"] == {} for row in queue)
    assert len(list((BATCH / "review/case_reviews").glob("*.md"))) == 24
    assert len(list((BATCH / "review/pair_reviews").glob("*.md"))) == 6


def test_batch_quality_reports_and_pending_manifest_pass() -> None:
    for filename in [
        "batch_originality_report.json", "batch_answerability_report.json",
        "batch_factor_state_report.json", "batch_probe_truth_report.json",
        "batch_probe_role_report.json", "batch_rubric_envelope_report.json",
        "batch_counterpart_report.json", "batch_difficulty_report.json", "validation_report.json",
    ]:
        assert json.loads((BATCH / filename).read_text())["status"] == "PASS"
    manifest = yaml.safe_load((BATCH / "batch_manifest.yaml").read_text())
    assert manifest["status"] == "HUMAN_REVIEW_PENDING"
    assert manifest["human_approved_cases"] == 0 and manifest["remaining_production_cases"] == 456


def test_scope_protections_and_generation_provenance_hold() -> None:
    validation = json.loads((BATCH / "validation_report.json").read_text())
    assert validation["batch_002_started"] is False
    assert validation["long_histories_generated"] == validation["external_api_calls"] == 0
    assert validation["evaluator_modified"] is validation["experiments_run"] is validation["manuscript_prose_modified"] is False
    assert sha(ROOT / "writing/sections/03_cadmr_bench/merged_draft.md") == "3e2430f1abae4f5a365dffd1913e8135ca32206ee4ffb6f84b9e1b7abb619d19"


def test_independent_validator_passes() -> None:
    completed = subprocess.run(
        ["python", "CADMR-Bench/scripts/validate_v28_core_closed_loop_batch001.py"],
        cwd=ROOT, check=True, capture_output=True, text=True,
    )
    assert json.loads(completed.stdout)["status"] == "PASS"


def test_workflow_task_is_authorized_active_or_complete() -> None:
    task_data = yaml.safe_load((ROOT / "writing/task_registry.yaml").read_text())
    task = next(row for row in task_data["tasks"] if row["task_id"] == "BENCH-V28-CORE-T05R-CLOSEDLOOP")
    assert task["task_type"] == "BLUEPRINT_REPAIR_AND_CORE_PRODUCTION_BATCH"
    assert task["status"] in {"IN_PROGRESS", "BLUEPRINT_REPAIRED_AND_BATCH_001_GENERATED"}
    assert task["generation_mode"] == "CODEX_DIRECT" and task["external_api_calls"] == 0
    assert task["human_approval"] == "PENDING"


def test_completed_successor_hides_failed_predecessor_from_current_task() -> None:
    completed = subprocess.run(
        ["python", "scripts/paper_workflow.py", "status"],
        cwd=ROOT, check=True, capture_output=True, text=True,
    )
    assert "current_task_id: BENCH-V28-CORE-T05R\n" not in completed.stdout
