import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate"
OUTPUT = RELEASE / "memory_quota_reauthor166"


def load_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_adopted_plan_and_source_hashes_are_unchanged():
    expected = {
        RELEASE / "memory_quota_remediation_plan/slot_target_memory_counts.jsonl": "9c3093f45d9b49517473a39aa8b269c9416459c2b635ca420488ef51c39bafe9",
        RELEASE / "memory_quota_remediation_plan/reauthor_required.jsonl": "758adfbf29885ff65b2e2455810285b1a6034c509709d59d6a3c7fc789487c83",
        RELEASE / "memory_quota_remediation_plan/manifest.yaml": "bde863ca01b11b9828261ab2e5776e9437e9eb86eaca3cd01132dd8bd1e53de3",
        RELEASE / "memory_quota_remediation_plan/SHA256SUMS.txt": "f5573ba3932f310bcb69e14053dc0803bf58dcf6bfdea79dc0373facb7231ed7",
        RELEASE / "production_factory/core_prod_factory_remaining_420/pair016_owner_seeded_final/integration/combined_frozen_cases_418.jsonl": "278c84319d1a87b5db38a7be9720136bab121372252477b8dbd59270ecd18a15",
        RELEASE / "final_lock_attempt/corrections/corrected_pair016_candidate.jsonl": "9d6519a4e1450afae313ece226d1f617b0a051256d3b0691fe9ee78d6666b13e",
    }
    assert all(sha256(path) == digest for path, digest in expected.items())
    verification = json.loads((OUTPUT / "authority/plan_checksum_verification.json").read_text())
    assert verification["status"] == "PASS"
    assert verification["all_plan_checksums_verified"] is True


def test_successor_ledger_is_exact_and_pair_atomic():
    rows = load_jsonl(OUTPUT / "slot_ledger/successor_slots_166.jsonl")
    assert len(rows) == 166
    assert len({row["slot_id"] for row in rows}) == 166
    assert len({row["successor_uid_seed"] for row in rows}) == 166
    assert Counter(row["target_memory_count"] for row in rows) == {2: 154, 3: 12}
    assert Counter(row["record_kind"] for row in rows) == {"UNPAIRED": 154, "PAIR": 12}
    pairs = defaultdict(list)
    for row in rows:
        if row["pair_group"]:
            pairs[row["pair_group"]].append(row)
    assert set(pairs) == {"PAIR-037", "PAIR-064", "PAIR-066", "PAIR-068", "PAIR-069", "PAIR-072"}
    assert all(len(members) == 2 for members in pairs.values())
    assert all({row["pair_role"] for row in members} == {"BASE", "INTERVENTION"} for members in pairs.values())
    assert all(len({row["target_memory_count"] for row in members}) == 1 for members in pairs.values())


def test_orchestration_shards_and_crossed_reviewers():
    jobs = load_jsonl(OUTPUT / "orchestration/author_jobs.jsonl")
    assert len(jobs) == 16
    assert Counter(job["records"] for job in jobs) == {10: 10, 11: 6}
    assert sum(job["records"] for job in jobs) == 166
    for index, job in enumerate(jobs, 1):
        assert job["author_shard"] == f"A{index:02d}"
        assert job["crossed_reviewer_shard"] == f"B{((index + 7) % 16) + 1:02d}"
    init = json.loads((OUTPUT / "orchestration/init_report.json").read_text())
    assert init["author_jobs"] == 16
    assert init["reviewer_jobs"] == 16
    assert init["auditor_jobs"] == 8
    assert init["maximum_concurrency"] == 8


def test_three_attempt_factory_partition_and_review_contract():
    report = json.loads((OUTPUT / "orchestration/factory_report.json").read_text())
    assert report["attempts_used"] == 3
    assert report["eligible_before_audit"] == 152
    assert report["final_blocker_units"] == 12
    assert report["reviewer_decisions"] == {"DIRECTLY_REPAIRABLE": 148}
    assert report["repair_counts"] == {"0": 116, "1": 32}
    assert report["reviewer_added_core_evidence"] == 0
    successors = load_jsonl(OUTPUT / "compiler/reviewer_final_successors.jsonl")
    blockers = load_jsonl(OUTPUT / "blockers/final_blockers.jsonl")
    blocker_slots = {slot for row in blockers for slot in row["target_slots"]}
    assert len(successors) == 152
    assert len(blockers) == 12
    assert len(blocker_slots) == 14
    assert {row["slot_id"] for row in successors}.isdisjoint(blocker_slots)
    assert {row["slot_id"] for row in successors} | blocker_slots == {
        row["slot_id"] for row in load_jsonl(OUTPUT / "slot_ledger/successor_slots_166.jsonl")
    }
    assert all(row["status"] == "REAUTHOR_FINAL_BLOCKER" for row in blockers)


def test_audits_human_queue_and_ai_lists_are_advisory_pending():
    audits = load_jsonl(OUTPUT / "compiler/auditor_records.jsonl")
    queue = load_jsonl(OUTPUT / "human_review/human_review_queue.jsonl")
    assert len(audits) == len(queue) == 152
    assert Counter(row["auditor_verdict"] for row in audits) == {
        "ACCEPT_FOR_HUMAN_REVIEW": 127,
        "CORRECTION_REQUIRED": 20,
        "REJECT_AND_REPLACE": 5,
    }
    assert all(row["edits_applied"] is False and row["human_decision"] == "PENDING" for row in audits)
    assert all(row["human_decision"] == "PENDING" for row in queue)
    lists = {
        name: load_jsonl(OUTPUT / f"ai_adoption_assist/{name}.jsonl")
        for name in (
            "bulk_confirm_eligible", "bulk_correct_eligible",
            "manual_review_required", "recommend_reject",
        )
    }
    assert {name: len(rows) for name, rows in lists.items()} == {
        "bulk_confirm_eligible": 127,
        "bulk_correct_eligible": 20,
        "manual_review_required": 0,
        "recommend_reject": 5,
    }
    assert all(row["advisory_only"] is True and row["human_decision"] == "PENDING" for rows in lists.values() for row in rows)


def test_blocked_provisional_quota_and_no_lock_state():
    manifest = yaml.safe_load((OUTPUT / "manifest.yaml").read_text())
    assert manifest["task_status"] == "MEMORY_QUOTA_REAUTHOR166_BLOCKERS_RECORDED"
    assert manifest["reauthoring"] == {
        "required_slots": 166, "eligible_successors": 152,
        "final_blockers": 14, "human_review": "PENDING",
    }
    assert manifest["provisional_core480"]["target_memory_distribution"] == {"2": 192, "3": 218, "4": 70, "5": 0}
    assert manifest["provisional_core480"]["actual_memory_distribution"] == {"2": 182, "3": 214, "4": 70}
    assert manifest["provisional_core480"]["quota_validation"] == "BLOCKED_BY_FINAL_REAUTHORS"
    assert manifest["factory420"]["locked"] is False
    assert manifest["core480"]["locked"] is False
    assert manifest["long"]["generated"] is False
    assert manifest["experiments"]["run"] is False
    assert manifest["human_approval"] == "PENDING"
    assert manifest["source_immutability"] == "PASS"
    validation = json.loads((OUTPUT / "merge/provisional_core480_validation.json").read_text())
    assert validation["records"] == 466
    assert validation["memory_distribution"] == {"2": 182, "3": 214, "4": 70}
    assert validation["quota_validation"] == "BLOCKED_BY_FINAL_REAUTHORS"
    assert validation["duplicate_semantic_signatures"] == 0
    assert validation["surface_reskin_clusters"] == 0


def test_checksums_cover_every_output_artifact():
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
