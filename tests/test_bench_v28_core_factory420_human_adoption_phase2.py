from __future__ import annotations

import hashlib
import importlib.util
import json
from collections import Counter, defaultdict
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "CADMR-Bench/scripts/run_v28_core_factory420_human_adoption_phase2.py"
OUTPUT = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_factory/"
    "core_prod_factory_remaining_420/human_adoption_phase2"
)


def load_module():
    spec = importlib.util.spec_from_file_location("factory420_phase2", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_phase2_authority_preflight_is_exact_and_pending():
    module = load_module()
    groups, queue = module.preflight()
    assert {name: len(rows) for name, rows in groups.items()} == {
        "SECOND_PASS_CONFIRM": 4,
        "SECOND_PASS_CORRECT": 124,
        "SECOND_PASS_REJECT": 36,
        "OWNER_REVIEW_REQUIRED": 12,
    }
    assert len(queue) == 176
    assert all(row["human_decision"] == "PENDING" for row in queue.values())
    assert sum(len(row["exact_json_patch"]) for row in groups["SECOND_PASS_CORRECT"]) == 550


def test_phase2_fails_closed_only_pair064_and_freezes_126():
    manifest = yaml.safe_load((OUTPUT / "manifest.yaml").read_text())
    validation = json.loads((OUTPUT / "validation_report.json").read_text())
    frozen = load_jsonl(OUTPUT / "newly_frozen_cases_128.jsonl")
    combined = load_jsonl(OUTPUT / "combined_frozen_cases_351.jsonl")
    exceptions = load_jsonl(OUTPUT / "adoption_exceptions.jsonl")

    assert manifest["status"] == "HUMAN_ADOPTION_PHASE2_PARTIAL"
    assert manifest["factory"]["phase2_newly_frozen"] == len(frozen) == 126
    assert manifest["factory"]["total_case_level_frozen"] == len(combined) == 349
    assert validation["pair_atomicity"] == "FAIL_CLOSED_TO_ADOPTION_EXCEPTIONS"
    assert {row["slot_id"] for row in exceptions} == {"F420-0403", "F420-0404"}
    assert {row["pair_group"] for row in exceptions} == {"PAIR-064"}
    assert all(row["human_decision"] == "PENDING" for row in exceptions)
    assert all(row["failures"] == ["PAIR-064: memory counts differ"] for row in exceptions)
    assert all(row["case_status"] == "HUMAN_CONFIRMED_CASE_LEVEL_FROZEN" for row in frozen)
    assert all(row["counts_toward_final_480"] is False for row in frozen)
    assert all(row["factory_level_locked"] is False for row in frozen)


def test_phase2_decision_patch_and_freeze_logs_are_complete():
    decisions = load_jsonl(OUTPUT / "human_decision_application_log.jsonl")
    patches = load_jsonl(OUTPUT / "patch_application_log.jsonl")
    rebuilds = load_jsonl(OUTPUT / "dependency_rebuild_log.jsonl")
    freezes = load_jsonl(OUTPUT / "case_level_freeze_manifest.jsonl")
    rejected = load_jsonl(OUTPUT / "human_rejected_records.jsonl")

    assert len(decisions) == 164
    assert len(patches) == 550
    assert len(rebuilds) == 124
    assert len(freezes) == 126
    assert len(rejected) == 36
    status_counts = Counter(row["status"] for row in decisions)
    assert status_counts == {
        "APPLIED": 126,
        "APPLIED_AS_PROVENANCE": 36,
        "NOT_MATERIALIZED_PAIR_VALIDATION_FAILURE": 2,
    }
    pair64 = [row for row in decisions if row.get("intended_human_decision") == "CORRECT_AND_CONFIRM"]
    assert {row["slot_id"] for row in pair64} == {"F420-0403", "F420-0404"}
    assert all(row["human_decision"] == "PENDING" for row in pair64)
    assert all(row["production_eligible"] is False for row in rejected)
    assert all(row["counts_toward_final_480"] is False for row in rejected)


def test_phase2_replacement_ledger_is_consolidated_and_atomic():
    ledger = load_jsonl(OUTPUT / "consolidated_replacement_ledger.jsonl")
    assert len(ledger) == 57
    assert len({row["slot_id"] for row in ledger}) == 57
    assert sum(row.get("source") == "SECOND_PASS_REJECT" for row in ledger) == 36
    assert {"F420-0082", "F420-0117", "F420-0118"} <= {row["slot_id"] for row in ledger}
    by_pair = defaultdict(list)
    for row in ledger:
        if row.get("pair_group"):
            by_pair[row["pair_group"]].append(row)
    assert all(len(members) == 2 for members in by_pair.values())


def test_phase2_final_manual_queue_is_18_pending_atomic_records():
    queue = load_jsonl(OUTPUT / "final_manual_review/human_review_queue_18.jsonl")
    assert len(queue) == 18
    assert Counter(row["review_origin"] for row in queue) == {
        "OWNER_REVIEW_REQUIRED": 12,
        "ELIGIBLE_REPLACEMENT": 6,
    }
    assert all(row["human_decision"] == "PENDING" for row in queue)
    assert all(row["allowed_human_decisions"] == [
        "CONFIRM_PROPOSED", "CORRECT_AND_CONFIRM", "REJECT_AND_REPLACE"
    ] for row in queue)
    by_pair = defaultdict(list)
    for position, row in enumerate(queue):
        if row.get("pair_group"):
            by_pair[row["pair_group"]].append(position)
    assert all(len(positions) == 2 and positions[1] == positions[0] + 1 for positions in by_pair.values())
    assert len(list((OUTPUT / "final_manual_review/owner_review_cards").glob("*.md"))) == 12
    assert len(list((OUTPUT / "final_manual_review/replacement_cards").glob("*.md"))) == 6
    assert len(list((OUTPUT / "final_manual_review/pair_cards").glob("*.md"))) == len(by_pair)


def test_phase2_sources_and_checksum_manifests_are_immutable_and_valid():
    report = json.loads((OUTPUT / "source_immutability_report.json").read_text())
    assert report["status"] == "PASS"
    assert report["changed_files"] == []

    for root, manifest_name in (
        (OUTPUT, "SHA256SUMS.txt"),
        (OUTPUT / "final_manual_review", "SHA256SUMS.txt"),
    ):
        checksums = {}
        for line in (root / manifest_name).read_text().splitlines():
            digest, name = line.split("  ", 1)
            checksums[name] = digest
        expected = {
            str(path.relative_to(root)) for path in root.rglob("*")
            if (
                path.is_file()
                and path.name != manifest_name
                and "completed_return" not in path.relative_to(root).parts
            )
        }
        if root == OUTPUT:
            expected.discard("final_manual_review/SHA256SUMS.txt")
        assert set(checksums) == expected
        assert all(sha256(root / name) == digest for name, digest in checksums.items())
