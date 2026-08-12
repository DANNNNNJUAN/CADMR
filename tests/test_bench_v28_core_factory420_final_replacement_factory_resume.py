import hashlib
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
FACTORY = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_factory/"
    "core_prod_factory_remaining_420"
)
OUT = FACTORY / "final_replacement_factory/resume"


def rows(path: Path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def digest(path: Path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_owner_authority_and_registry_application_are_exact():
    manifest = yaml.safe_load((OUT / "manifest.yaml").read_text())
    registry = manifest["correction_registry"]
    assert registry["sha256"] == "fdd12cd17cc07686487e9c1050b8ccd236a94d94791d3c0a3cb00827899f406f"
    assert (registry["applied"], registry["primary"], registry["mirror"]) == (104, 58, 46)
    assert registry["old_value_mismatches"] == 0
    assert registry["application_failures"] == 0
    assert registry["unauthorized_changes"] == 0
    assert len(rows(OUT / "integration/correction_application_log.jsonl")) == 104


def test_twelve_new_freezes_and_factory_partition_are_exact():
    new = rows(OUT / "integration/newly_frozen_cases_12.jsonl")
    combined = rows(OUT / "integration/combined_frozen_cases_361.jsonl")
    unresolved = rows(OUT / "slot_ledger/final_unresolved_slot_ledger.jsonl")
    assert len(new) == 12
    assert len(combined) == len({row["slot_id"] for row in combined}) == 361
    assert len(unresolved) == len({row["slot_id"] for row in unresolved}) == 59
    assert {row["slot_id"] for row in combined}.isdisjoint({row["slot_id"] for row in unresolved})
    assert all(row["case_status"] == "HUMAN_CONFIRMED_CASE_LEVEL_FROZEN" for row in new)
    assert all(row["counts_toward_final_480"] is False for row in new)


def test_unresolved_pair_and_unpaired_ledgers_are_complete():
    paired = rows(OUT / "slot_ledger/final_unresolved_pair_ledger.jsonl")
    unpaired = rows(OUT / "slot_ledger/final_unresolved_unpaired_ledger.jsonl")
    by_pair = {}
    for row in paired:
        by_pair.setdefault(row["pair_group"], []).append(row)
    assert len(paired) == 36
    assert len(by_pair) == 18
    assert all(len(group) == 2 for group in by_pair.values())
    assert all({row["pair_role"] for row in group} == {"BASE", "INTERVENTION"} for group in by_pair.values())
    assert len(unpaired) == 23


def test_author_reviewer_and_auditor_outputs_cover_all_slots():
    authors = rows(OUT / "compiler/author_candidates_59.jsonl")
    reviews = rows(OUT / "compiler/reviewer_final_records_59.jsonl")
    audits = rows(OUT / "compiler/auditor_records_59.jsonl")
    assert len({row["slot_id"] for row in authors}) == 59
    assert {row["slot_id"] for row in authors} == {row["slot_id"] for row in reviews}
    assert {row["slot_id"] for row in authors} == {row["slot_id"] for row in audits}
    assert sum(row["reviewer_added_core_evidence"] for row in reviews) == 0
    assert all(row["human_decision"] == "PENDING" for row in reviews + audits)


def test_human_review_and_exception_queues_partition_59_atomically():
    eligible = rows(OUT / "human_review/human_review_queue.jsonl")
    exceptions = rows(OUT / "human_review/exception_queue.jsonl")
    eligible_slots = {row["slot_id"] for row in eligible}
    exception_slots = {row["slot_id"] for row in exceptions}
    assert len(eligible) == 28
    assert len(exceptions) == 31
    assert eligible_slots.isdisjoint(exception_slots)
    assert len(eligible_slots | exception_slots) == 59
    assert all(row["human_decision"] == "PENDING" for row in eligible + exceptions)
    paired = rows(OUT / "slot_ledger/final_unresolved_pair_ledger.jsonl")
    by_pair = {}
    for row in paired:
        by_pair.setdefault(row["pair_group"], set()).add(row["slot_id"])
    for slots in by_pair.values():
        assert slots <= eligible_slots or slots <= exception_slots


def test_protected_sources_and_non_advancement_gates_hold():
    manifest = yaml.safe_load((OUT / "manifest.yaml").read_text())
    assert manifest["factory"] == {
        "previous_frozen": 349, "newly_frozen": 12, "case_level_frozen": 361,
        "unresolved_slots": 59, "locked": False, "counts_toward_final_480": 0,
    }
    assert manifest["long_generation_started"] is False
    assert manifest["experiments_run"] is False
    assert manifest["results_modified"] is False
    assert manifest["citations_modified"] is False
    assert manifest["bibliography_modified"] is False
    assert manifest["manuscript_modified"] is False
    assert manifest["human_approval_fabricated"] is False
    assert digest(FACTORY / "human_correction_registry_draft/proposed_correction_registry.jsonl") == manifest["correction_registry"]["sha256"]
    assert digest(FACTORY / "human_adoption_phase2/final_manual_review/completed_return/human_review_queue.reviewed.jsonl") == manifest["completed_review"]["sha256"]
