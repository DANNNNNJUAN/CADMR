import hashlib
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_factory/"
    "core_prod_factory_remaining_420/pair016_owner_seeded_final"
)


def load_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def sha256(path: Path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_owner_decisions_and_exact_corrections():
    decisions = load_jsonl(OUTPUT / "authority/materialized_decisions.jsonl")
    assert {row["slot_id"]: row["human_decision"] for row in decisions} == {
        "F420-0273": "CONFIRM_PROPOSED", "F420-0274": "CONFIRM_PROPOSED",
        "F420-0403": "CORRECT_AND_CONFIRM", "F420-0404": "CORRECT_AND_CONFIRM",
    }
    groups = load_jsonl(OUTPUT / "integration/correction_groups_2.jsonl")
    writes = load_jsonl(OUTPUT / "integration/correction_registry_4.jsonl")
    assert len(groups) == 2
    assert len(writes) == 4
    assert {row["field_path"] for row in writes} == {
        "/action_envelope/metric_protocol",
        "/action_envelope/response_shape/required_values",
    }
    assert all(row["old_value"] == "MISSING" for row in writes)


def test_factory_accounting_and_source_hashes():
    frozen = load_jsonl(OUTPUT / "integration/combined_frozen_cases_418.jsonl")
    unresolved = load_jsonl(OUTPUT / "slot_ledger/unresolved_pair016_slots.jsonl")
    assert len(frozen) == 418 == len({row["slot_id"] for row in frozen})
    assert {row["slot_id"] for row in unresolved} == {"F420-0123", "F420-0124"}
    source = ROOT / (
        "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_factory/"
        "core_prod_factory_remaining_420/final3pair_replacement_factory/integration/"
        "combined_frozen_cases_414.jsonl"
    )
    assert sha256(source) == "9da32546a848440fd345424945cfb11eda3f72f093dce66afde24544eea7cd81"


def test_pair016_exact_one_delta_and_correspondence():
    queue = load_jsonl(OUTPUT / "human_review/human_review_queue.jsonl")
    assert len(queue) == 2
    cases = {row["compiled_case"]["pair_role"]: row["compiled_case"] for row in queue}
    base, intervention = cases["BASE"], cases["INTERVENTION"]
    assert len(base["memories"]) == len(intervention["memories"]) == 4
    assert base["memory_correspondence"] == intervention["memory_correspondence"]
    assert len(base["memory_correspondence"]) == 4
    base_vector = [(m["usage_state"], m["policy"]) for m in base["memories"]]
    intervention_vector = [(m["usage_state"], m["policy"]) for m in intervention["memories"]]
    assert base_vector == [("USABLE", "EXECUTE")] * 4
    assert intervention_vector == [("USABLE", "EXECUTE")] * 3 + [("CONSTRAINED", "EXECUTE_LIMITED")]
    assert sum(a != b for a, b in zip(base_vector, intervention_vector)) == 1
    assert base["visible_history"][3] == intervention["visible_history"][3]
    assert base["execution_shape"]["required_values"][-1] == "1420.426 MHz"
    assert intervention["execution_shape"]["required_values"][-1] == "1420–1421 MHz band"


def test_originality_and_rejected_provenance():
    report = json.loads((OUTPUT / "originality/originality_preflight.json").read_text())
    assert report["status"] == "PASS"
    assert report["structural_duplicate"] is False
    assert report["nearest_neighbor"]["case_uid"] == "coreprod_w02_emergency_radio_channel_043"
    assert len(report["previous_pair016_attempts"]) == 3
    assert (OUTPUT / "reviewer_history/pass_0_rejected/reviewed_cases.jsonl").is_file()


def test_reviewer_auditor_and_pending_queue():
    reviewer = json.loads((OUTPUT / "human_review/reviewer_report.json").read_text())
    auditor = json.loads((OUTPUT / "human_review/auditor_report.json").read_text())
    queue = load_jsonl(OUTPUT / "human_review/human_review_queue.jsonl")
    assert reviewer["decision"] == "DIRECTLY_REPAIRABLE"
    assert reviewer["reviewer_added_core_evidence"] == 0
    assert reviewer["repair_pass_count"] <= 2
    assert auditor["verdict"] == "ACCEPT_FOR_HUMAN_REVIEW"
    assert auditor["advisory_only"] is True and auditor["edits_applied"] == 0
    assert all(row["human_decision"] == "PENDING" for row in queue)


def test_manifest_protections_and_checksums():
    manifest = yaml.safe_load((OUTPUT / "manifest.yaml").read_text())
    assert manifest["task_status"] == "PAIR016_FINAL_HUMAN_REVIEW_READY"
    assert manifest["factory"] == {
        "previous_frozen": 414, "newly_frozen": 4, "frozen": 418,
        "unresolved_slots": 2, "locked": False, "counts_toward_final_480": 0,
    }
    assert manifest["pair016"]["eligible_records"] == 2
    assert manifest["pair016"]["reviewer_added_core_evidence"] == 0
    for key in (
        "long_generation_started", "evaluator_modified", "experiments_run", "results_modified",
        "citations_modified", "bibliography_modified", "manuscript_modified",
        "human_approval_fabricated",
    ):
        assert manifest[key] is False
    checksums = {}
    for line in (OUTPUT / "SHA256SUMS.txt").read_text().splitlines():
        digest, name = line.split("  ", 1)
        checksums[name] = digest
    expected = {
        str(path.relative_to(OUTPUT)) for path in OUTPUT.rglob("*")
        if path.is_file() and path.name != "SHA256SUMS.txt"
    }
    assert set(checksums) == expected
    assert all(sha256(OUTPUT / name) == digest for name, digest in checksums.items())
