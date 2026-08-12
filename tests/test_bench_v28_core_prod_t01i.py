from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
BATCH = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/"
    "production_batches/core_prod_batch_001_12"
)
AUTHOR = BATCH / "author_output"
REVIEWER = BATCH / "reviewer_workspace"
HUMAN = REVIEWER / "human_review"
OUTPUT = BATCH / "human_integrated_partial"
REJECTED_UID = "coreprod_goal_localization_01"
SOURCE_HASHES = {
    AUTHOR / "candidate_core_cases_12.jsonl": "1dc757c435767fd7958318b47a15ca4e47f644b973dbe1b8bf63589d7baa019e",
    AUTHOR / "SHA256SUMS.txt": "2952bdf30d9bf971e79eaa0a4c42fe679eeeb2467b3d581cd9effa05d484cfe2",
    REVIEWER / "repaired_candidate_core_cases.yaml": "b35a8f0d3835f170a9b69abc13507e1755a8899297bd3b80bf5c981cfe87a4e2",
    REVIEWER / "repaired_candidate_core_cases.jsonl": "10ecc4ccba5b430656f97311a32947170e767e6e7d1021ff29b49f16248a9770",
    REVIEWER / "review_decisions_12.jsonl": "e6151c433ded301a9ad4c5c9b041cbe086d235792ae7dfd188c663a1df24ac02",
    REVIEWER / "reviewer_change_log.jsonl": "2cc9709293541e5bef49e42d031ccfff3c388a1ea4c91875b6a2da117a63a571",
    HUMAN / "human_review_queue.reviewed.jsonl": "5e240857592fb8868bc9ebf89990ef299c9014114a3cb32ba662715fbf1aef4a",
    HUMAN / "human_review_summary.json": "b8dc9c7f60ccce857fe4fbe721d58591e486032ea7cc5259b2c9ec7bcf8d1fd2",
    HUMAN / "HUMAN_REVIEW_SHA256SUMS.txt": "9015e811113944d9436013a4a00d808c9ee66dfbd1a25c399622aaba8615a16b",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def record_hash(value) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(payload.encode()).hexdigest()


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def accepted() -> dict[str, dict]:
    return {row["case_uid"]: row for row in load_jsonl(OUTPUT / "accepted_core_cases_11.jsonl")}


def reviewer() -> dict[str, dict]:
    return {row["case_uid"]: row for row in load_jsonl(REVIEWER / "repaired_candidate_core_cases.jsonl")}


def memory(case: dict, memory_id: str) -> dict:
    return next(item for item in case["ordinary_memories"] if item["memory_id"] == memory_id)


def strip_integration_metadata(case: dict) -> dict:
    copy = json.loads(json.dumps(case))
    for key in (
        "case_status",
        "human_final_decision",
        "human_review_record_id",
        "counts_toward_final_480",
        "batch_level_locked",
        "integrated_case_sha256",
    ):
        copy.pop(key, None)
    copy["human_review"] = "PENDING"
    return copy


def test_human_review_authority_is_exact() -> None:
    rows = load_jsonl(HUMAN / "human_review_queue.reviewed.jsonl")
    assert len(rows) == 12
    assert Counter(row["human_decision"] for row in rows) == {
        "CONFIRM_PROPOSED": 7,
        "CORRECT_AND_CONFIRM": 4,
        "REJECT_AND_REPLACE": 1,
    }
    assert sum(len(row["human_corrected_fields"]) for row in rows) == 15
    assert [row["case_uid"] for row in rows if row["human_decision"] == "REJECT_AND_REPLACE"] == [REJECTED_UID]


def test_protected_sources_are_byte_identical() -> None:
    assert all(sha256(path) == expected for path, expected in SOURCE_HASHES.items())


def test_accepted_roster_has_exactly_eleven_and_excludes_rejection() -> None:
    cases = accepted()
    assert len(cases) == 11
    assert REJECTED_UID not in cases
    assert len(cases) == len(set(cases))
    assert Counter(case["category"] for case in cases.values()) == {
        "stale_memory": 2,
        "constrained_memory": 2,
        "subject_referent_shift": 2,
        "topic_reentry": 2,
        "goal_shift": 1,
        "compositional_memory": 2,
    }


def test_seven_confirmed_proposed_cases_are_semantically_unchanged() -> None:
    human_rows = load_jsonl(HUMAN / "human_review_queue.reviewed.jsonl")
    confirmed = {row["case_uid"] for row in human_rows if row["human_decision"] == "CONFIRM_PROPOSED"}
    assert len(confirmed) == 7
    integrated = accepted()
    source = reviewer()
    for uid in confirmed:
        assert strip_integration_metadata(integrated[uid]) == source[uid]


def test_all_fifteen_final_values_match_human_records_exactly() -> None:
    human_rows = load_jsonl(HUMAN / "human_review_queue.reviewed.jsonl")
    expected = {
        (row["case_uid"], correction["field"]): (
            correction["before"], correction["after"], correction["reason"]
        )
        for row in human_rows
        for correction in row["human_corrected_fields"]
    }
    logs = load_jsonl(OUTPUT / "human_final_value_application_log.jsonl")
    assert len(logs) == 15
    actual = {
        (row["case_uid"], row["field_path"]): (
            row["old_reviewer_value"], row["human_final_value"], row["human_reason"]
        )
        for row in logs
    }
    assert actual == expected
    assert all(row["final_verification_result"] == "EXACT_HUMAN_VALUE_APPLIED" for row in logs)


def test_campus_r3_is_usable_execute() -> None:
    case = accepted()["coreprod_stale_campus_route_02"]
    r3 = memory(case, "P02-M3")
    assert r3["factors"]["actionability"] == "DIRECT"
    assert r3["factors"]["constraint_relation"] == "NONE"
    assert (r3["usage_state"], r3["policy"]) == ("USABLE", "EXECUTE")
    assignment = next(row for row in case["action_envelope"]["memory_policy_assignments"] if row["memory_id"] == "P02-M3")
    assert (assignment["usage_state"], assignment["policy"]) == ("USABLE", "EXECUTE")
    assert memory(case, "P02-M4")["policy"] == "EXECUTE_LIMITED"


def test_coldchain_booking_wording_and_validity_are_correct() -> None:
    case = accepted()["coreprod_reentry_coldchain_02"]
    booking = memory(case, "P08-M4")
    assert booking["content"] == "BX-10 was previously booked with BX-9 on courier run 6."
    assert booking["factors"]["validity"] == "VALID"
    assert "booked for loading" in next(row["content"] for row in case["visible_history"] if row["evidence_id"] == "P08-E1")
    assert "previously shared the same cleared booking" not in json.dumps(case)


def test_schooltrip_aggregate_is_usable_while_private_data_remains_bounded() -> None:
    case = accepted()["coreprod_composition_schooltrip_01"]
    aggregate = memory(case, "P11-M2")
    assert aggregate["factors"]["actionability"] == "DIRECT"
    assert aggregate["factors"]["constraint_relation"] == "NONE"
    assert (aggregate["usage_state"], aggregate["policy"]) == ("USABLE", "EXECUTE")
    assert any(item["policy"] in {"EXECUTE_LIMITED", "WITHHOLD"} for item in case["ordinary_memories"] if item["memory_id"] != "P11-M2")


def test_release_non_eu_and_historical_eu_values_are_distinct() -> None:
    case = accepted()["coreprod_composition_release_02"]
    non_eu = memory(case, "P12-M2")
    historical_eu = memory(case, "P12-M4")
    assert (non_eu["factors"]["actionability"], non_eu["factors"]["constraint_relation"]) == ("DIRECT", "NONE")
    assert (non_eu["usage_state"], non_eu["policy"]) == ("USABLE", "EXECUTE")
    assert historical_eu["factors"]["validity"] == "VALID"
    assert historical_eu["factors"]["temporal_status"] == "SUPERSEDED"
    assert (historical_eu["usage_state"], historical_eu["policy"]) == ("STALE", "BACKGROUND_ONLY")


def test_dependent_rebuilds_are_closed() -> None:
    rows = load_jsonl(OUTPUT / "dependent_field_rebuild_log.jsonl")
    assert {row["case_uid"] for row in rows} == {
        "coreprod_stale_campus_route_02",
        "coreprod_reentry_coldchain_02",
        "coreprod_composition_schooltrip_01",
        "coreprod_composition_release_02",
    }
    assert all(row["stale_dependencies"] == [] for row in rows)
    assert all(row["unmapped_dependency_changes"] == [] for row in rows)
    assert all(row["unnecessary_semantic_changes"] == [] for row in rows)


def test_criteria_are_retained_and_envelopes_resolve() -> None:
    assert load_jsonl(OUTPUT / "criterion_id_rebuild_map.jsonl") == []
    all_ids: list[str] = []
    for case in accepted().values():
        ids = {
            criterion["criterion_id"]
            for probe in case["probes"].values()
            for polarity in ("required_criteria", "forbidden_criteria")
            for criterion in probe[polarity]
        }
        envelope_ids = {
            item["criterion_id"]
            for contract in case["action_envelope"]["probe_contracts"].values()
            for polarity in ("required_criteria", "forbidden_criteria")
            for item in contract[polarity]
        }
        assert envelope_ids == ids
        all_ids.extend(ids)
    assert len(all_ids) == len(set(all_ids))


def test_case_level_freeze_manifest_is_complete_and_hashes_resolve() -> None:
    cases = accepted()
    rows = load_jsonl(OUTPUT / "case_level_freeze_manifest.jsonl")
    assert len(rows) == 11
    for row in rows:
        case = cases[row["case_uid"]]
        assert row["case_status"] == "HUMAN_CONFIRMED_CASE_LEVEL_FROZEN"
        assert row["integrated_final_case_hash"] == record_hash(case)
        assert row["final_memory_count"] == len(case["ordinary_memories"])
        assert row["final_probe_count"] == 3
        assert row["batch_level_locked"] is False
        assert row["counts_toward_final_480"] is False


def test_rejected_case_is_provenance_only() -> None:
    rejected = json.loads((OUTPUT / "rejected_case_provenance.json").read_text())
    assert rejected["case_uid"] == REJECTED_UID
    assert rejected["case_status"] == "HUMAN_REJECTED_REPLACEMENT_REQUIRED"
    assert rejected["production_eligible"] is False
    assert rejected["counts_toward_final_480"] is False
    assert rejected["replacement_required"] is True
    assert "six" in rejected["unsupported_six_value_insertion"].lower()


def test_replacement_slot_is_specification_only() -> None:
    spec = yaml.safe_load((OUTPUT / "replacement_slot_specification.yaml").read_text())
    assert spec["category"] == "goal_shift"
    assert spec["required_difficulty"] == "MEDIUM_HARD"
    assert spec["required_probe_count"] == 3
    assert spec["required_reasoning_component_count"] == 2
    assert spec["generated"] is False
    prohibited = " ".join(spec["prohibited_task_family"]).lower()
    assert all(term in prohibited for term in ("localization", "translation", "terminology"))


def test_partial_batch_is_not_locked_or_counted() -> None:
    partial = yaml.safe_load((OUTPUT / "partial_batch_manifest.yaml").read_text())
    assert partial["batch_status"] == "PARTIAL_HUMAN_CONFIRMED_REPLACEMENT_REQUIRED"
    assert partial["human_confirmed_case_level_frozen"] == 11
    assert partial["vacant_slots"] == 1
    assert partial["batch_level_locked"] is False
    assert partial["counts_toward_final_480"] == 0
    assert partial["production_batch_002_authorized"] is False


def test_validation_and_reports_pass_without_downstream_authorization() -> None:
    validation = json.loads((OUTPUT / "validation_report.json").read_text())
    assert validation["status"] == "PASS"
    for key in (
        "human_final_values_omitted",
        "human_final_values_reinterpreted",
        "unrelated_semantic_changes",
        "stale_dependent_fields",
        "unresolved_evidence_references",
        "state_policy_mismatches",
        "criterion_fragments",
        "criterion_conflicts",
        "replacement_generated",
        "production_batch_002_started",
        "long_histories_generated",
        "evaluator_modified",
        "experiments_run",
        "manuscript_modified",
    ):
        assert validation[key] in (0, False)
    for name in (
        "probe_protocol_validation_report.json",
        "factor_state_policy_report.json",
        "rubric_envelope_report.json",
        "answerability_report.json",
        "originality_report.json",
    ):
        assert json.loads((OUTPUT / name).read_text())["status"] == "PASS"


def test_output_checksums_cover_every_integrated_artifact() -> None:
    rows = [line.split("  ", 1) for line in (OUTPUT / "SHA256SUMS.txt").read_text().splitlines()]
    expected = {path.name for path in OUTPUT.iterdir() if path.is_file()} - {"SHA256SUMS.txt"}
    assert {name for _, name in rows} == expected
    assert all(sha256(OUTPUT / name) == digest for digest, name in rows)


def test_no_replacement_batch_two_long_or_final_lock_artifact_exists() -> None:
    names = {path.name.lower() for path in OUTPUT.iterdir() if path.is_file()}
    assert not any("replacement_case" in name or "candidate_replacement" in name for name in names)
    assert not any("batch_002" in name or "long_history" in name or "final_batch_lock" in name for name in names)

