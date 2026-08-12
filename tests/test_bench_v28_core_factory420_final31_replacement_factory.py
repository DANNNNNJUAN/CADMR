import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
FACTORY = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_factory/"
    "core_prod_factory_remaining_420"
)
OUT = FACTORY / "final31_replacement_factory"
PREVIOUS = FACTORY / "final_replacement_factory/resume"


def rows(path: Path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def digest(path: Path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_authority_hashes_and_decision_counts_are_exact():
    manifest = yaml.safe_load((OUT / "manifest.yaml").read_text())
    assert manifest["authority"]["candidate_queue_sha256"] == "994fd59db6c28a455098adfae37e9f73a5afdbce3186d79b9b727a563d61aa10"
    assert manifest["authority"]["exception_queue_sha256"] == "81c64d59780a4b9a9c2a175857df1d409d149babb044d1d48ba594075490ab1e"
    assert manifest["authority"]["candidate_decisions"] == {
        "CONFIRM_PROPOSED": 19, "CORRECT_AND_CONFIRM": 7,
        "REJECT_AND_REPLACE": 2, "PENDING": 0,
    }
    assert manifest["authority"]["exception_decisions"] == {
        "BOUNDED_CORRECTION_AND_CONFIRM": 2,
        "STRUCTURAL_REJECT_AND_REPLACE": 29,
    }


def test_nine_case_registry_is_schema_aware_and_nondestructive():
    registry = rows(OUT / "integration/correction_registry.jsonl")
    summary = json.loads((OUT / "integration/correction_registry_summary.json").read_text())
    assert len(registry) == 57
    assert Counter(row["dependency_class"] for row in registry) == {"PRIMARY": 42, "MIRROR": 15}
    assert len({(row["case_uid"], row["field_path"]) for row in registry}) == 57
    assert len({row["case_uid"] for row in registry}) == 9
    assert all(row["human_semantic_authority"] and row["evidence_ids"] for row in registry)
    assert summary == {
        "corrected_records": 9, "registry_records": 57, "primary": 42, "mirror": 15,
        "duplicate_paths": 0, "old_value_mismatches": 0, "new_visible_history": 0,
        "new_evidence": 0, "semantic_identity_changes": 0,
    }


def test_freeze_and_slot_partition_are_exact():
    new = rows(OUT / "integration/newly_frozen_cases_28.jsonl")
    combined = rows(OUT / "integration/combined_frozen_cases_389.jsonl")
    unresolved = rows(OUT / "slot_ledger/final_unresolved_slot_ledger.jsonl")
    assert len(new) == 28
    assert len(combined) == len({row["slot_id"] for row in combined}) == 389
    assert len(unresolved) == len({row["slot_id"] for row in unresolved}) == 31
    assert {row["slot_id"] for row in combined}.isdisjoint({row["slot_id"] for row in unresolved})
    assert all(row["case_status"] == "HUMAN_CONFIRMED_CASE_LEVEL_FROZEN" for row in new)
    assert all(row["counts_toward_final_480"] is False for row in new)


def test_unresolved_structure_is_eleven_pairs_and_nine_unpaired():
    paired = rows(OUT / "slot_ledger/final_unresolved_pair_ledger.jsonl")
    unpaired = rows(OUT / "slot_ledger/final_unresolved_unpaired_ledger.jsonl")
    by_pair = defaultdict(list)
    for row in paired:
        by_pair[row["pair_group"]].append(row)
    assert len(paired) == 22
    assert len(by_pair) == 11
    assert all(len(group) == 2 for group in by_pair.values())
    assert all({row["pair_role"] for row in group} == {"BASE", "INTERVENTION"} for group in by_pair.values())
    assert len(unpaired) == 9


def test_bounded_three_attempt_factory_has_complete_coverage():
    manifest = yaml.safe_load((OUT / "manifest.yaml").read_text())
    replacement = manifest["replacement"]
    assert replacement["maximum_attempts_per_unit"] == 3
    assert replacement["total_unit_attempts"] == 32
    assert replacement["total_record_attempts"] == 51
    assert replacement["successful_records"] == 31
    assert replacement["final_blocker_units"] == 0
    assert replacement["reviewer_added_core_evidence"] == 0
    history = rows(OUT / "compiler/attempt_history.jsonl")
    assert max(row["attempt"] for row in history) == 3
    assert [row["unit_id"] for row in history if row["attempt"] == 3] == ["F420-0097"]


def test_auditors_are_advisory_and_pair_atomic():
    audits = rows(OUT / "compiler/auditor_records.jsonl")
    assert len(audits) == len({row["slot_id"] for row in audits}) == 31
    assert all(row["human_decision"] == "PENDING" for row in audits)
    assert all(row.get("edits_applied") in {False, 0, None} for row in audits)
    by_pair = defaultdict(list)
    for row in audits:
        if row.get("pair_group"):
            by_pair[row["pair_group"]].append(row["auditor_verdict"])
    assert all(len(set(verdicts)) == 1 for verdicts in by_pair.values())


def test_final_human_queue_is_complete_and_pending():
    queue = rows(OUT / "human_review/human_review_queue.jsonl")
    blockers = rows(OUT / "human_review/final_blockers.jsonl")
    summary = json.loads((OUT / "human_review/replacement_summary.json").read_text())
    assert len(queue) == len({row["slot_id"] for row in queue}) == 31
    assert blockers == []
    assert all(row["human_decision"] == "PENDING" for row in queue)
    assert summary["eligible_records"] == summary["pending"] == 31
    assert summary["pair_records"] == 22
    assert summary["unpaired_records"] == 9
    assert summary["human_decisions_prefilled"] == 0


def test_protected_sources_and_nonadvancement_gates_hold():
    manifest = yaml.safe_load((OUT / "manifest.yaml").read_text())
    assert digest(PREVIOUS / "human_review/human_review_queue.jsonl") == manifest["authority"]["candidate_queue_sha256"]
    assert digest(PREVIOUS / "human_review/exception_queue.jsonl") == manifest["authority"]["exception_queue_sha256"]
    assert digest(PREVIOUS / "integration/combined_frozen_cases_361.jsonl") == "a91d9bc0fc6ca3331cd9d4901a39a0e8267002de90d2b7ba4539bc4aa7431768"
    assert manifest["factory"]["locked"] is False
    assert manifest["factory"]["counts_toward_final_480"] == 0
    assert manifest["long_generation_started"] is False
    for key in (
        "evaluator_modified", "experiments_run", "results_modified", "citations_modified",
        "bibliography_modified", "manuscript_modified", "human_approval_fabricated",
    ):
        assert manifest[key] is False


def test_checksum_manifests_cover_exact_artifact_sets():
    for root in (OUT / "human_review", OUT):
        checksums = {}
        for line in (root / "SHA256SUMS.txt").read_text().splitlines():
            if line.strip():
                checksum, name = line.split("  ", 1)
                checksums[name] = checksum
        expected = {
            str(path.relative_to(root)) for path in root.rglob("*")
            if path.is_file() and path.name != "SHA256SUMS.txt"
        }
        assert set(checksums) == expected
        assert all(digest(root / name) == checksum for name, checksum in checksums.items())
