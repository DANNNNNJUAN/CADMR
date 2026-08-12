import hashlib
import json
from pathlib import Path

import yaml

from scripts.paper_workflow import benchmark_remediation_completion_issues, read_yaml


ROOT = Path(__file__).resolve().parents[1]
FACTORY = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_factory/"
    "core_prod_factory_remaining_420"
)
OUTPUT = FACTORY / "human_adoption_phase1"
SOURCE = FACTORY / "human_adjudication_v2/human_review_queue_415.jsonl"


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_phase1_partial_adoption_counts_and_atomic_exceptions():
    manifest = yaml.safe_load((OUTPUT / "manifest.yaml").read_text())
    validation = json.loads((OUTPUT / "validation_report.json").read_text())
    adopted = load_jsonl(OUTPUT / "adopted_cases_239.jsonl")
    exceptions = load_jsonl(OUTPUT / "adoption_exceptions.jsonl")
    phase2 = load_jsonl(OUTPUT / "phase2_pending_queue_176.jsonl")

    assert manifest["status"] == "HUMAN_ADOPTION_PHASE1_PARTIAL"
    assert manifest["phase1"] == {
        "bulk_confirm_adopted": 110,
        "bulk_correct_adopted": 113,
        "adopted_total": 223,
        "case_level_frozen": 223,
        "adoption_exceptions": 16,
    }
    assert manifest["phase2"] == {
        "pending_manual": 83,
        "pending_recommend_reject": 93,
        "pending_adoption_exceptions": 16,
        "pending_total": 192,
    }
    assert validation["status"] == "PARTIAL_SUCCESS"
    assert validation["pair_contract_failures"] == 8
    assert validation["pair_memory_count_failures"] == 8
    assert {row["case_uid"] for row in adopted}.isdisjoint(
        {row["case_uid"] for row in phase2}
    )
    assert len({row["case_uid"] for row in adopted + phase2}) == 415

    expected_pairs = {
        "PAIR-042", "PAIR-043", "PAIR-051", "PAIR-063",
        "PAIR-066", "PAIR-067", "PAIR-068", "PAIR-069",
    }
    source_by_uid = {row["case_uid"]: row for row in load_jsonl(SOURCE)}
    assert {source_by_uid[row["case_uid"]]["pair_group"] for row in exceptions} == expected_pairs
    assert all("member memory counts differ" in " ".join(row["failures"]) for row in exceptions)
    assert all(row["human_decision"] == "PENDING" for row in phase2)


def test_phase1_adopted_records_are_case_level_frozen_only():
    adopted = load_jsonl(OUTPUT / "adopted_cases_239.jsonl")
    decision_log = load_jsonl(OUTPUT / "human_decision_application_log.jsonl")
    freeze_manifest = load_jsonl(OUTPUT / "case_level_freeze_manifest.jsonl")

    assert len(adopted) == len(decision_log) == len(freeze_manifest) == 223
    assert sum(row["human_decision"] == "CONFIRM_PROPOSED" for row in adopted) == 110
    assert sum(row["human_decision"] == "CORRECT_AND_CONFIRM" for row in adopted) == 113
    assert all(row["case_status"] == "HUMAN_CONFIRMED_CASE_LEVEL_FROZEN" for row in adopted)
    assert all(row["production_eligible_after_factory_lock"] is True for row in adopted)
    assert all(row["counts_toward_final_480"] is False for row in adopted)
    assert all(row["factory_level_locked"] is False for row in adopted)


def test_phase1_authority_hashes_sources_and_output_checksums():
    authority = json.loads((OUTPUT / "owner_adoption_authority.json").read_text())
    immutability = json.loads((OUTPUT / "source_immutability_report.json").read_text())
    assert authority["source_queue_sha256"] == sha256(SOURCE)
    assert authority["source_queue_sha256"] == (
        "b4f16e9e9eef1a7e4f055a2cc81f7e5ab7e404c3400040f2792ce2f0e8cd5614"
    )
    assert immutability["status"] == "PASS"
    assert immutability["changed_files"] == []

    checksums = {}
    for line in (OUTPUT / "SHA256SUMS.txt").read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        checksums[name.strip()] = digest
    output_files = {
        str(path.relative_to(OUTPUT)) for path in OUTPUT.rglob("*")
        if path.is_file() and path.name != "SHA256SUMS.txt"
    }
    assert set(checksums) == output_files
    assert all(sha256(OUTPUT / name) == digest for name, digest in checksums.items())


def test_phase1_completion_gate_accepts_the_fail_closed_partial_package():
    tasks_data = read_yaml(ROOT / "writing/task_registry.yaml")
    tasks = tasks_data["tasks"]
    task = next(
        row for row in tasks
        if row["task_id"] == "BENCH-V28-CORE-PROD-FACTORY420-HUMAN-ADOPTION-PHASE1"
    )
    assert benchmark_remediation_completion_issues(task, tasks, ROOT) == []

