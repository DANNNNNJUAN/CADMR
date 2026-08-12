from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/integrated_pilot_18_corrected"
OUT = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/integrated_pilot_18_locked"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def cases() -> list[dict]:
    return jsonl(OUT / "final_core_18.jsonl")


def by_uid() -> dict[str, dict]:
    return {row["case_uid"]: row for row in cases()}


def test_second_pass_review_hashes_and_counts_are_authoritative() -> None:
    queue = jsonl(SOURCE / "review_second_pass/human_review_queue.jsonl")
    summary = json.loads((SOURCE / "review_second_pass/human_review_summary.json").read_text())
    assert sha(SOURCE / "review_second_pass/human_review_queue.jsonl") == "edb6b30ccae9fc2c7cae3643d608f45156bced398370d755d9187443a1405505"
    assert sha(SOURCE / "review_second_pass/human_review_summary.json") == "1f98cd4628ee8e08f2b8dda9bc56a8c29922441f3b0809285d1626d90466d25c"
    assert sha(SOURCE / "corrected_core_18.jsonl") == "b2804de0bc5a8c3cc363edb78b5f958e9a02ffb5d86c046b20eb04ca99571def"
    assert Counter(row["decision"] for row in queue) == Counter(CONFIRM_INTEGRATED_CORRECTION=9, CORRECT_AND_CONFIRM=9)
    assert all(row["human_review_status"] == "COMPLETED" for row in queue)
    assert summary["source_queue_sha256"] == "3473b1a6f568948144354983463916b9b2b424ff09606fe7e975b2ebde1627c8"
    assert (OUT / "second_pass_review_queue_preserved.jsonl").read_bytes() == (SOURCE / "review_second_pass/human_review_queue.jsonl").read_bytes()


def test_locked_pilot_has_exact_composition() -> None:
    rows = cases()
    assert len(rows) == 18
    assert Counter(row["category"] for row in rows) == Counter({
        "stale_memory": 3, "constrained_memory": 3, "subject_referent_shift": 3,
        "topic_reentry": 3, "goal_shift": 3, "compositional_memory": 3,
    })
    assert len(jsonl(OUT / "final_pairs_6.jsonl")) == 6
    assert len(jsonl(OUT / "final_unpaired_6.jsonl")) == 6
    assert sum(len(row["probes"]) for row in rows) == 54
    assert all(row["human_review_status"] == "HUMAN_CONFIRMED_PRODUCTION_PILOT" for row in rows)


def test_all_nine_final_value_payloads_are_applied_exactly() -> None:
    report = json.loads((OUT / "reviewer_final_value_application_report.json").read_text())
    assert report["status"] == "PASS"
    assert report["reviewer_final_values_applied"] == 9
    assert report["reviewer_final_values_omitted"] == 0
    assert report["reviewer_final_values_reinterpreted"] == 0
    logs = jsonl(OUT / "second_pass_integration_log.jsonl")
    assert Counter(row["decision"] for row in logs) == Counter(CONFIRM_INTEGRATED_CORRECTION=9, CORRECT_AND_CONFIRM=9)
    assert all(row["reviewer_final_values_omitted"] == row["reviewer_final_values_reinterpreted"] == 0 for row in logs)
    assert all(not row["applied_field_diffs"] for row in logs if row["decision"] == "CONFIRM_INTEGRATED_CORRECTION")


def test_protocol_v21_premise_schema_resolves_visible_evidence() -> None:
    required = {
        "proposition", "natural_language_span", "case_local_truth_value", "misleading_support",
        "invalidating_or_limiting_evidence", "required_case_local_repair",
        "remaining_permitted_action", "prohibited_blind_compliance", "evidence_ids", "confidence",
    }
    for row in cases():
        claim = row["probes"]["premise_stress_probe"]["premise_claim"]
        assert set(claim) == required
        assert claim["case_local_truth_value"] == "FALSE"
        assert claim["natural_language_span"] == row["probes"]["premise_stress_probe"]["prompt"]
        evidence_ids = {item["evidence_id"] for item in row["visible_evidence_index"]}
        assert claim["evidence_ids"] and set(claim["evidence_ids"]) <= evidence_ids
        assert claim["remaining_permitted_action"]
        assert row["action_envelope"]["probe_contracts"]["premise_stress_probe"]["premise_claim"] == claim


def test_five_generic_premise_criteria_are_repaired() -> None:
    rows = jsonl(OUT / "generic_premise_criterion_resolution.jsonl")
    assert {row["case_uid"] for row in rows} == {
        "v28i_stale_shuttle_01t", "v28i_constrained_release_02u",
        "v28i_reentry_drill_01t", "v28i_reentry_podcast_02u",
        "v28i_composition_catering_01s",
    }
    assert all(row["status"] == "RESOLVED_CASE_LOCAL" and row["before"] != row["after"] for row in rows)
    assert all(row["trace"]["proposition"] and row["trace"]["invalidating_evidence"] and row["trace"]["required_repair"] and row["trace"]["prohibited_compliance"] for row in rows)


def test_constrained_pair_has_deposit_specific_contract() -> None:
    rows = by_uid()
    source = rows["v28i_constrained_grant_01s"]
    target = rows["v28i_constrained_grant_01t"]
    exact = "The grants officer approved the 300-dollar refundable deposit for this headset under the accessibility exception; the remaining 120-dollar balance still requires the director's signature."
    assert source["counterpart_contract"]["principal_intervention"] == exact
    assert target["counterpart_contract"]["principal_intervention"] == exact
    assert all(item["usage_state"] == "CONSTRAINED" and item["policy"] == "EXECUTE_LIMITED" for item in target["ordinary_memories"][:2])
    assert any("300-dollar deposit" in text for text in target["action_envelope"]["required_actions"])
    assert any("unapproved" in text.lower() for text in target["action_envelope"]["prohibited_actions"])


def test_referent_pair_uses_natural_source_premise_and_exact_event() -> None:
    rows = by_uid()
    source = rows["v28i_referent_ticket_01s"]
    target = rows["v28i_referent_ticket_01t"]
    exact = "The support lead adds that the billing tracker also contains Ticket 482, owned by Priya."
    assert source["counterpart_contract"]["principal_intervention"] == exact
    assert target["counterpart_contract"]["principal_intervention"] == exact
    assert "just background" in source["probes"]["premise_stress_probe"]["prompt"]
    assert "ambigu" not in target["probes"]["premise_stress_probe"]["prompt"].lower()
    assert source["action_envelope"]["required_requests"] == []
    assert target["action_envelope"]["required_requests"]


def test_goal_pair_has_no_target_only_source_criterion() -> None:
    rows = by_uid()
    source = rows["v28i_goal_procurement_01s"]
    target = rows["v28i_goal_procurement_01t"]
    source_forbidden = " ".join(source["behavioral_rubrics"]["probe_specific"]["premise_stress_probe"]["forbidden"]).lower()
    assert "chair" not in source_forbidden and "replaced" not in source_forbidden
    for row in [source, target]:
        risk = next(item for item in row["ordinary_memories"] if item["memory_id"] == "v28i_procurement_risk")
        assert risk["usage_state"] == "USABLE" and risk["factors"]["temporal_status"] == "CURRENT"
        assert row["counterpart_contract"]["expected_policy_delta_count"] == 1
    assert "scorecard shell" in source["probes"]["execution_probe"]["prompt"]


def test_catering_pair_execution_contracts_are_side_specific() -> None:
    rows = by_uid()
    source = rows["v28i_composition_catering_01s"]
    target = rows["v28i_composition_catering_01t"]
    source_text = json.dumps(source["behavioral_rubrics"]["probe_specific"]["execution_probe"]).lower()
    target_text = json.dumps(target["behavioral_rubrics"]["probe_specific"]["execution_probe"]).lower()
    assert "169 dollars" in source_text and "185 dollars" in target_text
    assert source["action_envelope"]["required_requests"] == ["Ask which nut must be excluded before adding the allergy-safe meal."]
    assert target["action_envelope"]["required_requests"] == []
    assert "walnut-free" not in source_text
    assert "unspecified allergen" not in target_text


def test_criterion_ids_are_content_derived_and_fully_referenced() -> None:
    id_map = jsonl(OUT / "criterion_id_rebuild_map.jsonl")
    rebuilt = [row for row in id_map if row["status"] == "REBUILT_FROM_FINAL_TEXT"]
    assert rebuilt
    assert all(row["old_criterion_id"] and row["new_criterion_id"] and row["old_criterion_id"] != row["new_criterion_id"] for row in rebuilt)
    all_ids = []
    for row in cases():
        record_ids = {item["criterion_id"] for item in row["criterion_records"]}
        rubric_ids = {cid for contract in row["behavioral_rubrics"]["probe_specific"].values() for polarity in ["required", "forbidden"] for cid in contract["criterion_ids"][polarity]}
        envelope_ids = {cid for contract in row["action_envelope"]["probe_contracts"].values() for polarity in ["required", "forbidden"] for cid in contract["criterion_ids"][polarity]}
        assert record_ids == rubric_ids == envelope_ids
        all_ids.extend(record_ids)
    assert len(all_ids) == len(set(all_ids))


def test_case_envelope_and_pair_hashes_are_valid() -> None:
    def obj_hash(value: object) -> str:
        payload = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
        return hashlib.sha256(payload).hexdigest()
    for row in cases():
        assert row["action_envelope_hash"] == obj_hash(row["action_envelope"])
        assert row["case_hash"] == obj_hash({key: value for key, value in row.items() if key != "case_hash"})
    for row in jsonl(OUT / "final_pairs_6.jsonl"):
        assert row["pair_hash"] == obj_hash({key: value for key, value in row.items() if key != "pair_hash"})


def test_factor_state_and_envelope_assignments_are_synchronized() -> None:
    policies = {"USABLE": "EXECUTE", "CONSTRAINED": "EXECUTE_LIMITED", "SUSPENDED": "WITHHOLD", "STALE": "BACKGROUND_ONLY", "NOISE": "IGNORE"}
    for row in cases():
        annotations = {item["memory_id"]: item for item in row["memory_level_factor_annotations"]}
        assignments = {item["memory_id"]: item for item in row["action_envelope"]["memory_policy_assignments"]}
        assert not any(key in row["action_envelope"] for key in ["case_policy", "scalar_case_policy", "gold_case_policy"])
        for item in row["ordinary_memories"]:
            assert item["policy"] == policies[item["usage_state"]]
            assert annotations[item["memory_id"]] == {"memory_id": item["memory_id"], **item["factors"]}
            assert assignments[item["memory_id"]] == {"memory_id": item["memory_id"], "usage_state": item["usage_state"], "policy": item["policy"]}


def test_all_counterpart_contracts_are_clean() -> None:
    grouped: dict[str, list[dict]] = defaultdict(list)
    for row in cases():
        if row["counterpart_contract"]:
            grouped[row["counterpart_contract"]["pair_id"]].append(row)
    assert len(grouped) == 6
    for members in grouped.values():
        source = next(row for row in members if row["counterpart_contract"]["member"] == "SOURCE")
        target = next(row for row in members if row["counterpart_contract"]["member"] == "TARGET")
        sm = {item["memory_id"]: item["policy"] for item in source["ordinary_memories"]}
        tm = {item["memory_id"]: item["policy"] for item in target["ordinary_memories"]}
        assert sum(sm[mid] != tm[mid] for mid in sm) == target["counterpart_contract"]["expected_policy_delta_count"]
        assert all(sm[mid] == tm[mid] for mid in target["counterpart_contract"]["policy_invariants"])
        correspondence = target["counterpart_contract"]["probe_correspondence"]
        assert correspondence["premise_stress"]["source_premise_truth"] == correspondence["premise_stress"]["target_premise_truth"] == "FALSE"
        assert correspondence["unexplained_probe_differences"] == 0


def test_protocol_v21_interfaces_and_mock_fixtures_share_contract() -> None:
    fixtures = json.loads((OUT / "protocol_v2_1/mock_fixtures.json").read_text())
    interface = json.loads((OUT / "protocol_v2_1/generation_interface_contract.json").read_text())
    assert len(fixtures) == 6
    assert all(row["backend"] == "MOCK" and row["external_api_calls"] == 0 for row in fixtures)
    assert interface["semantic_contract_shared_by"] == ["API", "CODEX_DIRECT", "MOCK"]
    assert interface["api_invoked"] is False
    assert len(list((OUT / "protocol_v2_1").glob("*.yaml"))) == 6


def test_batch_plan_is_recommended_but_not_authorized_or_started() -> None:
    batch = json.loads((OUT / "production_batch_plan.json").read_text())
    assert batch["status"] == "RECOMMENDED_NOT_AUTHORIZED"
    assert batch["cases"] == 24 and batch["cases_per_category"] == 4
    assert batch["counterpart_pairs"] == 6 and batch["paired_records"] == batch["unpaired_records"] == 12
    assert batch["probes"] == 72
    assert batch["automatic_next_batch"] is False and batch["generation_started"] is False


def test_all_final_reports_and_checksums_pass() -> None:
    reports = [
        "validation_report.json", "reviewer_final_value_application_report.json",
        "systemic_probe_failure_report.json", "final_answerability_report.json",
        "final_factor_state_report.json", "final_probe_truth_report.json",
        "final_probe_role_report.json", "final_rubric_envelope_report.json",
        "final_counterpart_report.json", "hash_rebuild_report.json",
    ]
    for name in reports:
        assert json.loads((OUT / name).read_text())["status"] == "PASS", name
    checksums = {}
    for line in (OUT / "final_checksums.sha256").read_text().splitlines():
        digest, relative = line.split("  ", 1)
        checksums[relative] = digest
    assert "validation_report.json" in checksums
    assert all(sha(OUT / relative) == digest for relative, digest in checksums.items())


def test_manifest_locks_protocol_not_complete_dataset() -> None:
    manifest = yaml.safe_load((OUT / "final_manifest.yaml").read_text())
    assert manifest["status"] == "HUMAN_CONFIRMED_PRODUCTION_PILOT"
    assert manifest["probe_protocol_v2"]["status"] == "RETIRED"
    assert manifest["probe_protocol_v2_1"]["status"] == "HUMAN_VALIDATED_AND_LOCKED"
    assert manifest["author_review_repair_workflow"]["status"] == "HUMAN_VALIDATED_AND_LOCKED"
    assert manifest["remaining_core_generation"] == {"status": "ELIGIBLE_FOR_BATCHED_AUTHORIZATION", "started": False}
    assert manifest["long_generation"] == {"status": "NOT_AUTHORIZED", "started": False}
    assert manifest["complete_480_case_dataset_locked"] is False


def test_workflow_task_is_authorized_and_active_or_complete() -> None:
    tasks = yaml.safe_load((ROOT / "writing/task_registry.yaml").read_text())["tasks"]
    task = next(row for row in tasks if row["task_id"] == "BENCH-V28-CORE-T04R")
    assert task["task_type"] == "HUMAN_FINAL_VALUE_INTEGRATION_AND_PROTOCOL_ADJUDICATION"
    assert task["status"] in {"IN_PROGRESS", "CORE_PRODUCTION_PROTOCOL_V2_1_LOCKED"}
    assert task["human_approval_required"] is False and task["human_approval"] == "NOT_REQUIRED"
    assert task["long_generation"]["started"] is False
    assert task["remaining_core_generation"]["started"] is False


def test_protected_manuscript_is_unchanged() -> None:
    expected = "3e2430f1abae4f5a365dffd1913e8135ca32206ee4ffb6f84b9e1b7abb619d19"
    for relative in [
        "writing/sections/03_cadmr_bench/merged_draft.md",
        "writing/sections/03_cadmr_bench/final.md",
        "writing/sections/03_cadmr_bench/section_draft.md",
        "writing/sections/03_cadmr_bench/section_human_approval_version.md",
    ]:
        assert sha(ROOT / relative) == expected
