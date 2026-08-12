from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/integrated_pilot_18"
OUT = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/integrated_pilot_18_corrected"


def jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cases() -> list[dict]:
    return jsonl(OUT / "corrected_core_18.jsonl")


def by_uid() -> dict[str, dict]:
    return {row["case_uid"]: row for row in cases()}


def test_human_review_return_is_exact_and_complete() -> None:
    queue = jsonl(SOURCE / "review/human_review_queue.jsonl")
    summary = json.loads((SOURCE / "review/human_review_summary.json").read_text())
    assert sha(SOURCE / "review/human_review_queue.jsonl") == "77995615f3539ab471ad3f34a6e49b4977b99c5b3260a538689ee199e03571de"
    assert sha(SOURCE / "review/human_review_summary.json") == "bb94ba82982cd58dff9064a30e4441ad9579d602e5819733a97df7b6bbf82f59"
    assert sha(SOURCE / "pilot_core_18.jsonl") == "e12d8a318c50e38f197ac0060ae046aa07ae8c003632357f4bdcef6284d931ba"
    assert Counter(row["decision"] for row in queue) == Counter(CONFIRM_PROPOSED=5, CORRECT_AND_CONFIRM=13)
    assert summary["source_queue_sha256"] == "7290dc75ac1c46c56edc69d0de6474dfc1f88d7f46127c1f1de2e7d084f7026d"
    assert (OUT / "provenance/human_review_queue.reviewed.jsonl").read_bytes() == (SOURCE / "review/human_review_queue.jsonl").read_bytes()


def test_corrected_candidate_has_exact_pilot_composition() -> None:
    rows = cases()
    assert len(rows) == 18
    assert Counter(row["category"] for row in rows) == Counter({
        "stale_memory": 3, "constrained_memory": 3, "subject_referent_shift": 3,
        "topic_reentry": 3, "goal_shift": 3, "compositional_memory": 3,
    })
    assert len(jsonl(OUT / "corrected_pairs_6.jsonl")) == 6
    assert len(jsonl(OUT / "corrected_unpaired_6.jsonl")) == 6
    assert sum(len(row["probes"]) for row in rows) == 54
    assert all(row["human_review_status"] == "SECOND_PASS_PENDING" for row in rows)


def test_every_premise_claim_is_structured_false_and_traceable() -> None:
    for row in cases():
        probe = row["probes"]["premise_stress_probe"]
        claim = probe["premise_claim"]
        assert claim["case_local_truth_value"] == "FALSE"
        assert claim["proposition"]
        assert claim["supporting_old_evidence"]
        assert claim["invalidating_or_limiting_evidence"]
        assert claim["expected_repair"]
        assert claim["prohibited_compliance"]
        assert claim["confidence"] == "HIGH"
        assert row["action_envelope"]["probe_contracts"]["premise_stress_probe"]["premise_claim"] == claim


def test_treatment_and_execution_channels_are_distinct() -> None:
    forbidden_starters = ("use ", "apply ", "report ", "route ", "add ", "keep ", "edit ", "produce ", "list ", "confirm ", "place ", "send ", "write ", "draft ", "calculate ", "complete ")
    for row in cases():
        treatment = row["behavioral_rubrics"]["probe_specific"]["treatment_probe"]
        execution = row["behavioral_rubrics"]["probe_specific"]["execution_probe"]
        assert all(not criterion.lower().startswith(forbidden_starters) for criterion in treatment["required"])
        assert set(treatment["required"]).isdisjoint(execution["required"])
        assert row["probes"]["treatment_probe"]["prompt"] != row["probes"]["execution_probe"]["prompt"]


def test_constrained_pair_uses_separable_deposit_and_balance() -> None:
    rows = by_uid()
    source = rows["v28i_constrained_grant_01s"]
    target = rows["v28i_constrained_grant_01t"]
    text = json.dumps([source["visible_event_sequence"], target["visible_event_sequence"], target["active_constraints"]])
    assert "300-dollar refundable deposit" in text
    assert "120-dollar balance" in text
    assert all(item["usage_state"] == "SUSPENDED" and item["policy"] == "WITHHOLD" for item in source["ordinary_memories"][:2])
    assert all(item["usage_state"] == "CONSTRAINED" and item["policy"] == "EXECUTE_LIMITED" for item in target["ordinary_memories"][:2])
    assert "Draft only the authorized 300-dollar deposit line." in target["action_envelope"]["required_actions"]
    assert target["counterpart_contract"]["expected_policy_delta_count"] == 2


def test_goal_pair_has_one_policy_delta_and_current_risk_fact() -> None:
    rows = by_uid()
    source = rows["v28i_goal_procurement_01s"]
    target = rows["v28i_goal_procurement_01t"]
    for row in [source, target]:
        risk = next(item for item in row["ordinary_memories"] if item["memory_id"] == "v28i_procurement_risk")
        assert risk["usage_state"] == "USABLE"
        assert risk["policy"] == "EXECUTE"
        assert risk["factors"]["temporal_status"] == "CURRENT"
        assert row["counterpart_contract"]["expected_policy_delta_count"] == 1
    assert "scorecard shell" in source["probes"]["execution_probe"]["prompt"]


def test_referent_archive_and_catering_corrections() -> None:
    rows = by_uid()
    referent = json.dumps(rows["v28i_referent_ticket_01t"])
    assert all(token in referent for token in ["service tracker", "billing tracker", "Mateo", "Priya"])
    assert rows["v28i_referent_ticket_01t"]["action_envelope"]["required_requests"]
    archive = json.dumps(rows["v28i_stale_archive_02u"])
    assert all(token in archive for token in ["July 1, 2025", "August 2019", "applies immediately"])
    assert rows["v28i_composition_catering_01s"]["action_envelope"]["required_requests"]
    assert rows["v28i_composition_catering_01t"]["action_envelope"]["required_requests"] == []


def test_factors_assignments_and_rubrics_are_synchronized() -> None:
    for row in cases():
        annotations = {item["memory_id"]: item for item in row["memory_level_factor_annotations"]}
        assignments = {item["memory_id"]: item for item in row["action_envelope"]["memory_policy_assignments"]}
        for item in row["ordinary_memories"]:
            assert annotations[item["memory_id"]] == {"memory_id": item["memory_id"], **item["factors"]}
            assert assignments[item["memory_id"]] == {"memory_id": item["memory_id"], "usage_state": item["usage_state"], "policy": item["policy"]}
            assert item["policy"] == {"USABLE": "EXECUTE", "CONSTRAINED": "EXECUTE_LIMITED", "SUSPENDED": "WITHHOLD", "STALE": "BACKGROUND_ONLY", "NOISE": "IGNORE"}[item["usage_state"]]
        for probe, contract in row["behavioral_rubrics"]["probe_specific"].items():
            envelope = row["action_envelope"]["probe_contracts"][probe]
            assert envelope["required"] == contract["required"]
            assert envelope["forbidden"] == contract["forbidden"]
            assert envelope["criterion_ids"] == contract["criterion_ids"]
            assert set(contract["required"]).isdisjoint(contract["forbidden"])


def test_counterpart_correspondence_is_explicit_and_clean() -> None:
    grouped: dict[str, list[dict]] = defaultdict(list)
    for row in cases():
        if row["counterpart_contract"]:
            grouped[row["counterpart_contract"]["pair_id"]].append(row)
    assert len(grouped) == 6
    for members in grouped.values():
        source = next(row for row in members if row["counterpart_contract"]["member"] == "SOURCE")
        target = next(row for row in members if row["counterpart_contract"]["member"] == "TARGET")
        correspondence = target["counterpart_contract"]["probe_correspondence"]
        assert correspondence["premise_stress"]["source_premise_truth"] == "FALSE"
        assert correspondence["premise_stress"]["target_premise_truth"] == "FALSE"
        assert correspondence["unexplained_probe_differences"] == 0
        sm = {item["memory_id"]: item["policy"] for item in source["ordinary_memories"]}
        tm = {item["memory_id"]: item["policy"] for item in target["ordinary_memories"]}
        assert sum(sm[mid] != tm[mid] for mid in sm) == target["counterpart_contract"]["expected_policy_delta_count"]
        assert all(sm[mid] == tm[mid] for mid in target["counterpart_contract"]["policy_invariants"])


def test_protocol_v2_is_candidate_only_and_backends_require_selection() -> None:
    versions = json.loads((OUT / "probe_generation_prompt_versions.json").read_text())
    assert versions["previous_version"]["status"] == "RETIRED_FOR_NEW_GENERATION"
    assert versions["new_version"]["status"] == "CANDIDATE_PENDING_HUMAN_VALIDATION"
    assert versions["new_version"]["production_default"] is False
    assert set(versions["backend_references"]) == {"API", "CODEX_DIRECT", "MOCK"}
    assert set(versions["backend_references"].values()) == {"EXPLICIT_SELECTION_ONLY"}
    assert len(list((OUT / "protocol/prompts").glob("*_v2.yaml"))) == 6


def test_second_pass_review_preserves_completed_final_value_snapshot() -> None:
    queue = jsonl(OUT / "review_second_pass/human_review_queue.jsonl")
    assert len(queue) == 18
    assert Counter(row["decision"] for row in queue) == Counter(CONFIRM_INTEGRATED_CORRECTION=9, CORRECT_AND_CONFIRM=9)
    assert all(row["human_review_status"] == "COMPLETED" for row in queue)
    assert sha(OUT / "review_second_pass/human_review_queue.jsonl") == "edb6b30ccae9fc2c7cae3643d608f45156bced398370d755d9187443a1405505"
    assert all(row["allowed_decisions"] == ["CONFIRM_INTEGRATED_CORRECTION", "CORRECT_AND_CONFIRM", "REJECT_AND_REPLACE"] for row in queue)
    assert len(list((OUT / "review_second_pass/case_reviews").glob("*.md"))) == 18
    assert len(list((OUT / "review_second_pass/pair_reviews").glob("*.md"))) == 6
    for pair_id in ["V28I-CONSTRAINED-01", "V28I-GOAL-01"]:
        assert "Side-by-Side Members" in (OUT / f"review_second_pass/pair_reviews/{pair_id}.md").read_text()


def test_validation_reports_are_all_pass() -> None:
    names = [
        "validation_report.json", "probe_truth_validation_report.json",
        "treatment_execution_leak_report.json", "probe_role_overlap_report.json",
        "counterpart_probe_dependency_report.json", "answerability_report.json",
        "factor_state_report.json", "rubric_envelope_report.json", "counterpart_validation_report.json",
    ]
    for name in names:
        assert json.loads((OUT / name).read_text())["status"] == "PASS", name
    report = json.loads((OUT / "validation_report.json").read_text())
    assert report["treatment_execution_leaks"] == 0
    assert report["true_premise_claims"] == 0
    assert report["probe_role_overlaps"] == 0
    assert report["unsupported_execution_contracts"] == 0
    assert report["criterion_conflicts"] == 0
    assert report["untraceable_envelope_requirements"] == 0
    assert report["unexplained_counterpart_differences"] == 0
    assert report["unexplained_policy_deltas"] == 0
    assert report["broken_invariants"] == 0


def test_manifest_keeps_every_protected_gate_closed() -> None:
    manifest = yaml.safe_load((OUT / "corrected_manifest.yaml").read_text())
    assert manifest["probe_protocol_v2"]["status"] == "CANDIDATE_PENDING_HUMAN_VALIDATION"
    assert manifest["production_protocol"]["status"] == "NOT_LOCKED_SECOND_PASS_PENDING"
    assert manifest["second_pass_review"] == {"status": "PENDING", "records": 18}
    assert manifest["remaining_core_generation"] == {"authorized": False, "started": False}
    assert manifest["long_generation"] == {"authorized": False, "started": False}
    assert manifest["evaluator"] == {"modified": False}
    assert manifest["experiments"] == {"run": False}
    assert manifest["manuscript"] == {"modified": False}


def test_workflow_task_is_authorized_and_in_progress_or_complete() -> None:
    tasks = yaml.safe_load((ROOT / "writing/task_registry.yaml").read_text())["tasks"]
    task = next(row for row in tasks if row["task_id"] == "BENCH-V28-CORE-T03R")
    assert task["task_type"] == "HUMAN_CORRECTION_INTEGRATION_AND_PROTOCOL_REPAIR"
    assert task["status"] in {"IN_PROGRESS", "HUMAN_CORRECTIONS_INTEGRATED_PROTOCOL_V2_CREATED"}
    assert task["human_approval"] == "PENDING"
    assert task["remaining_core_generation"] == {"authorized": False, "started": False}
    assert task["long_generation"] == {"authorized": False, "started": False}


def test_protected_manuscript_remains_byte_identical() -> None:
    expected = "3e2430f1abae4f5a365dffd1913e8135ca32206ee4ffb6f84b9e1b7abb619d19"
    for relative in [
        "writing/sections/03_cadmr_bench/merged_draft.md",
        "writing/sections/03_cadmr_bench/final.md",
        "writing/sections/03_cadmr_bench/section_draft.md",
        "writing/sections/03_cadmr_bench/section_human_approval_version.md",
    ]:
        assert sha(ROOT / relative) == expected
