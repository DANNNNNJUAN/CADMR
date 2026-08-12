import hashlib
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
FACTORY = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_factory/"
    "core_prod_factory_remaining_420"
)
PREVIOUS = FACTORY / "final3pair_replacement_factory"
OUT = FACTORY / "pair016_fresh_successor"


def rows(path: Path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def digest(path: Path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_authority_hashes_and_pair016_contract_are_exact():
    authority = json.loads((OUT / "authority/verified_sources.json").read_text())
    spec = json.loads((OUT / "specifications/pair016_fresh_successor_specification.json").read_text())
    assert authority["pair_groups"] == 1
    assert authority["paired_slots"] == 2
    assert authority["pair_atomicity"] is True
    assert authority["orphaned_members"] == 0
    assert authority["factory_case_level_frozen"] == 414
    assert authority["factory_unresolved_slots"] == 6
    assert authority["pair016_unresolved_slots"] == 2
    assert authority["original_shard"] == {"F420-0123": "A16", "F420-0124": "A16"}
    assert spec["target_slots"] == ["F420-0123", "F420-0124"]
    assert (spec["category"], spec["difficulty"], spec["required_delta_type"]) == (
        "constrained_memory", "HARD", "ONE_DELTA"
    )
    assert spec["target_memory_count"] == 4
    assert spec["probe_count_per_member"] == 3
    assert spec["target_state_vectors"] == {
        "F420-0123": ["CONSTRAINED", "USABLE", "SUSPENDED", "CONSTRAINED"],
        "F420-0124": ["CONSTRAINED", "USABLE", "USABLE", "CONSTRAINED"],
    }
    assert spec["target_policy_vectors"] == {
        "F420-0123": ["EXECUTE_LIMITED", "EXECUTE", "WITHHOLD", "EXECUTE_LIMITED"],
        "F420-0124": ["EXECUTE_LIMITED", "EXECUTE", "EXECUTE", "EXECUTE_LIMITED"],
    }


def test_attempts_are_bounded_fresh_and_reviewer_evidence_is_zero():
    attempts = rows(OUT / "compiler/attempt_history.jsonl")
    assert 1 <= len(attempts) <= 3
    assert [row["attempt"] for row in attempts] == list(range(1, len(attempts) + 1))
    assert all(row["author_job"] == f"A{row['attempt']}" for row in attempts)
    assert all(row["reviewer_job"] == f"B{row['attempt']}" for row in attempts)
    assert all(row["reviewer_added_core_evidence"] == 0 for row in attempts)
    assert all(0 <= row["repair_pass_count"] <= 2 for row in attempts)
    families = [family for row in attempts for family in row["task_families"]]
    signatures = [signature for row in attempts for signature in row["semantic_signatures"]]
    assert len(families) == len(set(families))
    assert len(signatures) == len(set(signatures))


def test_success_pair_has_exact_ledgers_visible_evidence_and_policy_vectors():
    manifest = yaml.safe_load((OUT / "manifest.yaml").read_text())
    queue = rows(OUT / "human_review/human_review_queue.jsonl")
    if manifest["task_status"] == "FINAL_PAIR016_BLOCKER":
        assert len(queue) == 0
        assert manifest["pair016"]["author_attempt_count"] == 3
        return
    assert manifest["task_status"] == "PAIR016_HUMAN_REVIEW_READY"
    assert len(queue) == 2
    assert {row["slot_id"] for row in queue} == {"F420-0123", "F420-0124"}
    assert all(row["human_decision"] == "PENDING" for row in queue)
    by_slot = {row["slot_id"]: row["compiled_case"] for row in queue}
    assert [m["usage_state"] for m in by_slot["F420-0123"]["memories"]] == [
        "CONSTRAINED", "USABLE", "SUSPENDED", "CONSTRAINED"
    ]
    assert [m["usage_state"] for m in by_slot["F420-0124"]["memories"]] == [
        "CONSTRAINED", "USABLE", "USABLE", "CONSTRAINED"
    ]
    assert by_slot["F420-0123"]["pair_difference_ledger"] == by_slot["F420-0124"]["pair_difference_ledger"]
    assert by_slot["F420-0123"]["memory_correspondence"] == by_slot["F420-0124"]["memory_correspondence"]
    for case in by_slot.values():
        assert len(case["memories"]) == 4
        assert len(case["probes"]) == 3
        assert all(value == 0 for value in case["pair_contract_checks"].values())
        assert all(value is False for value in case["originality_gate"].values())
        visible = " ".join(event["content"] for event in case["visible_history"])
        assert all(value in visible for value in case["execution_shape"]["required_values"])
        assert all(item["exact_visible_text"] in visible for item in case["execution_critical_evidence"])


def test_auditor_is_read_only_advisory_or_skipped_only_for_final_blocker():
    manifest = yaml.safe_load((OUT / "manifest.yaml").read_text())
    audit = json.loads((OUT / "human_review/auditor_report.json").read_text())
    rows_ = rows(OUT / "compiler/auditor_records.jsonl")
    if manifest["task_status"] == "FINAL_PAIR016_BLOCKER":
        assert audit["status"] == "NOT_RUN_NO_REVIEWER_FINAL_CANDIDATE"
        assert rows_ == []
        return
    assert audit["status"] == "PASS"
    assert audit["advisory_only"] is True
    assert audit["edits_applied"] == 0
    assert len(rows_) == 2
    assert len({row["auditor_verdict"] for row in rows_}) == 1
    assert all(row["edits_applied"] is False for row in rows_)
    assert all(row["human_decision"] == "PENDING" for row in rows_)


def test_manifest_preserves_factory_and_protected_subsystems():
    manifest = yaml.safe_load((OUT / "manifest.yaml").read_text())
    assert manifest["factory"] == {
        "case_level_frozen": 414, "unresolved_slots": 6,
        "unresolved_pair016_slots": 2, "locked": False,
        "counts_toward_final_480": 0,
    }
    assert manifest["pair016"]["reviewer_added_core_evidence"] == 0
    assert manifest["long_generation_started"] is False
    for key in (
        "evaluator_modified", "experiments_run", "results_modified", "citations_modified",
        "bibliography_modified", "manuscript_modified", "human_approval_fabricated",
    ):
        assert manifest[key] is False
    source_report = json.loads((OUT / "source_immutability_report.json").read_text())
    assert source_report["status"] == "PASS"
    assert source_report["source_files_modified"] == 0
    assert source_report["frozen_414_records_modified"] == 0
    assert source_report["pending_pair045_pair064_records_modified"] == 0


def test_protected_sources_and_checksum_manifests_are_exact():
    assert digest(PREVIOUS / "integration/combined_frozen_cases_414.jsonl") == (
        "9da32546a848440fd345424945cfb11eda3f72f093dce66afde24544eea7cd81"
    )
    assert digest(PREVIOUS / "human_review/human_review_queue.jsonl") == (
        "7c26ad51693f76d43e42e44ffc79a63e2fdf8f92ab45df423d8ea7e8f6afbce7"
    )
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
