#!/usr/bin/env python3
"""Build the 415-case authority and orchestrate read-only AI adjudication."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[2]
FACTORY = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_factory/core_prod_factory_remaining_420"
SOURCE = FACTORY / "human_adjudication"
SOURCE_QUEUE = SOURCE / "human_review_queue_416.jsonl"
AUTHORITY_V2 = FACTORY / "human_adjudication_v2"
OUT = FACTORY / "ai_adjudication_assist_v2"
FINAL_JOBS = OUT / "jobs_final"
HARD_PAIR = FACTORY / "hard_pair_replacements"
LOCKED = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_waves/core_prod_wave_002_48/locked"
TASK_ID = "BENCH-V28-CORE-PROD-FACTORY420-PAIR037-QUEUE-FIX-AND-AI-ADJUDICATION"

ALLOWED_RECOMMENDATIONS = {
    "RECOMMEND_CONFIRM", "RECOMMEND_CORRECT", "RECOMMEND_REJECT", "MANUAL_REVIEW_REQUIRED"
}
ALLOWED_CONFIDENCE = {"HIGH", "MEDIUM", "LOW"}
RECOMMENDATION_FIELDS = {
    "case_uid", "slot_id", "pair_id", "ai_recommendation", "confidence", "risk_codes",
    "affected_field_paths", "suggested_json_patch", "semantic_identity_preserved",
    "reviewer_added_core_evidence", "evidence_ids", "concise_reason",
}
PROTECTED_HASHES = {
    SOURCE_QUEUE: "1d20280f5eceb503c0b5b81747f2bb442fa68b61aadb57e83c196eea0a5e4033",
    SOURCE / "SHA256SUMS.txt": "8e93a6aab8027946d095a54b5a93e83ec2dbf1fb7f47cd09037557589f61db82",
    SOURCE / "hard_replacement_specifications.jsonl": "eb8ba40afc7a9017577bcd5b6bf081f0ac7bd579e69d188a1a94263b138825f7",
    SOURCE / "hard_replacement_queue.jsonl": "02c614641a1d551fc3b7dd6e6f973130739a2f119cbf070e88b3e7de0af5d7c6",
    HARD_PAIR / "SHA256SUMS.txt": "a267fb7a4071be25ab2042cf8ba93218794a4cd27859f20058d1cb23751054c4",
    FACTORY / "ai_adjudication_assist/SHA256SUMS.txt": "39f8bcecedb2800f8c963f1bdf117a9f133ee5d4027aa8d2e4d50601d7c3a930",
    LOCKED / "SHA256SUMS.txt": "ed58cea82f580923f37a5dff17a3edb22931a4cea4d5f9662069abb7dc345833",
}
SOURCE_ROOTS = (
    FACTORY / "authors", FACTORY / "reviewers", FACTORY / "auditors",
    FACTORY / "compiler", FACTORY / "contracts", FACTORY / "merge",
    FACTORY / "slot_ledger", SOURCE, HARD_PAIR,
    FACTORY / "ai_adjudication_assist", LOCKED,
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def source_snapshot() -> dict[str, str]:
    snapshot: dict[str, str] = {}
    for source_root in SOURCE_ROOTS:
        for path in sorted(source_root.rglob("*")):
            if path.is_file() and OUT not in path.parents and AUTHORITY_V2 not in path.parents:
                snapshot[str(path.relative_to(ROOT))] = sha256(path)
    return snapshot


def checksum_tree(root: Path, name: str = "SHA256SUMS.txt") -> None:
    rows = []
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.name not in {"SHA256SUMS.txt", "SHA256SUMS_PREFLIGHT.txt"}:
            rows.append(f"{sha256(path)}  {path.relative_to(root)}")
    (root / name).write_text("\n".join(rows) + "\n", encoding="utf-8")


def pair_groups(rows: list[dict]) -> dict[str, list[dict]]:
    groups: dict[str, list[dict]] = {}
    for row in rows:
        if row.get("pair_group"):
            groups.setdefault(str(row["pair_group"]), []).append(row)
    return groups


def verify_protected() -> None:
    for path, expected in PROTECTED_HASHES.items():
        if not path.exists() or sha256(path) != expected:
            raise SystemExit(f"protected source hash mismatch: {path.relative_to(ROOT)}")


def init() -> None:
    verify_protected()
    source_before = source_snapshot()
    source_rows = load_jsonl(SOURCE_QUEUE)
    if len(source_rows) != 416 or sum(row.get("human_decision") == "PENDING" for row in source_rows) != 416:
        raise SystemExit("source 416-case authority count or pending decisions differ")
    orphan = [row for row in source_rows if row.get("slot_id") == "F420-0257"]
    if len(orphan) != 1:
        raise SystemExit("expected exactly one F420-0257 source record")
    base = orphan[0]
    expected_base = {
        "case_uid": "cadmr-v28-f420-0257-a13", "pair_group": "PAIR-037",
        "pair_role": "BASE", "reviewer_decision": "DIRECTLY_REPAIRABLE", "human_decision": "PENDING",
    }
    for field, value in expected_base.items():
        if base.get(field) != value:
            raise SystemExit(f"F420-0257 authority mismatch for {field}")
    hard = load_jsonl(SOURCE / "hard_replacement_queue.jsonl")
    counterpart = [row for row in hard if row.get("slot_id") == "F420-0258"]
    if len(counterpart) != 1 or counterpart[0].get("reviewer_decision") != "REJECT_AND_REPLACE":
        raise SystemExit("PAIR-037 rejected intervention authority mismatch")
    specs = load_jsonl(SOURCE / "hard_replacement_specifications.jsonl")
    old_spec = next(row for row in specs if row.get("slot_id") == "F420-0258")
    if old_spec.get("required_replacement_properties", {}).get("preserve_pair_contract") is not True:
        raise SystemExit("PAIR-037 source specification does not preserve pair contract")

    successor = [row for row in source_rows if row.get("slot_id") != "F420-0257"]
    if len(successor) != 415:
        raise SystemExit("successor queue must contain 415 records")
    AUTHORITY_V2.mkdir(parents=True, exist_ok=True)
    write_jsonl(AUTHORITY_V2 / "human_review_queue_415.jsonl", successor)
    governance = {
        "pair_id": "PAIR-037",
        "original_base_member": {"slot_id": "F420-0257", "case_uid": "cadmr-v28-f420-0257-a13"},
        "governance_decision": {
            "pair_atomicity_required": True, "convert_base_to_unpaired": False,
            "independent_human_approval_allowed": False, "standalone_production_eligible": False,
            "status": "SUPERSEDED_BY_ATOMIC_PAIR_REPLACEMENT", "counts_toward_final_480": False,
        },
        "handling": {
            "preserve_as_provenance": True, "preserve_as_replacement_context": True,
            "include_in_successor_ai_queue": False, "include_in_pair037_replacement_review": "context_only",
        },
        "supersedes_prior_rule": old_spec.get("basis"),
    }
    write_json(AUTHORITY_V2 / "pair037_atomic_handling.json", governance)
    write_json(AUTHORITY_V2 / "queue_authority_record.json", {
        "task_id": TASK_ID, "status": "SUCCESSOR_AUTHORITY_CREATED",
        "source_queue": str(SOURCE_QUEUE.relative_to(ROOT)), "source_queue_sha256": sha256(SOURCE_QUEUE),
        "successor_queue": str((AUTHORITY_V2 / "human_review_queue_415.jsonl").relative_to(ROOT)),
        "successor_queue_sha256": sha256(AUTHORITY_V2 / "human_review_queue_415.jsonl"),
        "owner_decision": governance,
    })
    write_json(AUTHORITY_V2 / "superseded_queue_provenance.json", {
        "source_queue_status": "SUPERSEDED_FOR_AI_ADJUDICATION_BY_415_QUEUE",
        "reason": "atomic removal of the non-independent PAIR-037 base member",
        "source_queue_records": 416, "source_queue_sha256": sha256(SOURCE_QUEUE),
        "source_preserved_byte_identically": True,
    })
    write_json(AUTHORITY_V2 / "queue_diff.json", {
        "source_records": 416, "successor_records": 415, "removed_records": 1,
        "removed": [{"slot_id": "F420-0257", "case_uid": "cadmr-v28-f420-0257-a13"}],
        "added_records": 0, "modified_copied_records": 0,
    })

    groups = pair_groups(successor)
    incomplete = {key: rows for key, rows in groups.items() if len(rows) != 2}
    paired_records = sum(len(rows) for rows in groups.values())
    preflight = {
        "status": "PASS",
        "source_queue_records": len(source_rows), "successor_queue_records": len(successor),
        "removed_records": 1, "modified_copied_records": 0,
        "unpaired_records": sum(not row.get("pair_group") for row in successor),
        "paired_records": paired_records, "complete_pair_units": sum(len(rows) == 2 for rows in groups.values()),
        "orphaned_pair_members": sum(len(rows) for rows in incomplete.values()),
        "split_pairs": 0, "human_decisions_modified": 0,
        "human_decisions_pending": sum(row.get("human_decision") == "PENDING" for row in successor),
        "source_queue_sha256": sha256(SOURCE_QUEUE),
        "successor_queue_sha256": sha256(AUTHORITY_V2 / "human_review_queue_415.jsonl"),
        "hard_replacement_pool_sha256": sha256(SOURCE / "hard_replacement_queue.jsonl"),
        "pair037_replacement_manifest_sha256": sha256(HARD_PAIR / "SHA256SUMS.txt"),
    }
    expected = {
        "source_queue_records": 416, "successor_queue_records": 415, "removed_records": 1,
        "modified_copied_records": 0, "unpaired_records": 275, "paired_records": 140,
        "complete_pair_units": 70, "orphaned_pair_members": 0, "split_pairs": 0,
        "human_decisions_modified": 0, "human_decisions_pending": 415,
    }
    mismatches = [{"field": key, "expected": value, "actual": preflight.get(key)} for key, value in expected.items() if preflight.get(key) != value]
    if mismatches:
        preflight["status"] = "FAIL"
        preflight["mismatches"] = mismatches
    write_json(AUTHORITY_V2 / "authority_preflight_report.json", preflight)
    checksum_tree(AUTHORITY_V2, "SHA256SUMS_PREFLIGHT.txt")
    if mismatches:
        raise SystemExit(f"successor authority preflight failed: {mismatches}")

    # Keep pair units intact while greedily balancing record counts.
    units: list[list[dict]] = []
    seen_pairs: set[str] = set()
    for row in successor:
        pair_id = row.get("pair_group")
        if pair_id:
            if pair_id in seen_pairs:
                continue
            seen_pairs.add(pair_id)
            units.append(sorted(groups[str(pair_id)], key=lambda item: item["slot_id"]))
        else:
            units.append([row])
    units.sort(key=lambda unit: (-len(unit), unit[0]["slot_id"]))
    shards: list[list[dict]] = [[] for _ in range(8)]
    for unit in units:
        target = min(range(8), key=lambda index: (len(shards[index]), index))
        shards[target].extend(unit)
    OUT.mkdir(parents=True, exist_ok=True)
    write_json(OUT / "source_snapshot_before.json", source_before)
    registry = []
    for index, rows in enumerate(shards, start=1):
        job_id = f"J{index}"
        input_dir = OUT / f"jobs/{job_id}/input"
        output_dir = OUT / f"jobs/{job_id}/output"
        output_dir.mkdir(parents=True, exist_ok=True)
        rows.sort(key=lambda row: row["slot_id"])
        write_jsonl(input_dir / "shard.jsonl", rows)
        write_json(input_dir / "job_spec.json", {
            "job_id": job_id, "role": "INDEPENDENT_READ_ONLY_AI_ADJUDICATOR",
            "record_count": len(rows), "pair_groups": sorted({row["pair_group"] for row in rows if row.get("pair_group")}),
            "allowed_recommendations": sorted(ALLOWED_RECOMMENDATIONS),
            "output_dir": str(output_dir.relative_to(ROOT)), "human_decision_writes_allowed": False,
        })
        registry.append({"job_id": job_id, "record_count": len(rows), "status": "READY", "output_dir": str(output_dir.relative_to(ROOT))})
    write_json(OUT / "orchestration/job_registry.json", registry)
    write_json(OUT / "orchestration/process_status.json", {
        "task_id": TASK_ID, "status": "ADJUDICATORS_READY", "successor_records": 415,
        "shard_counts": [len(rows) for rows in shards], "pairs_split": 0,
        "adjudicators_started": 0, "consensus_merger_started": False,
    })
    print(json.dumps({"status": "ADJUDICATORS_READY", "shard_counts": [len(rows) for rows in shards], "preflight": preflight}, sort_keys=True))


def validate_recommendation(row: dict, source: dict) -> list[str]:
    errors = []
    if set(row) != RECOMMENDATION_FIELDS:
        errors.append("recommendation fields differ from compact schema")
    if row.get("case_uid") != source.get("case_uid") or row.get("slot_id") != source.get("slot_id"):
        errors.append("case identity mismatch")
    if row.get("pair_id") != source.get("pair_group"):
        errors.append("pair identity mismatch")
    if row.get("ai_recommendation") not in ALLOWED_RECOMMENDATIONS:
        errors.append("invalid AI recommendation")
    if row.get("confidence") not in ALLOWED_CONFIDENCE:
        errors.append("invalid confidence")
    if "human_decision" in row:
        errors.append("human_decision field is prohibited")
    for field in ("risk_codes", "affected_field_paths", "suggested_json_patch", "evidence_ids"):
        if not isinstance(row.get(field), list):
            errors.append(f"{field} must be a list")
    if row.get("ai_recommendation") == "RECOMMEND_CORRECT" and not row.get("suggested_json_patch"):
        errors.append("RECOMMEND_CORRECT requires exact JSON Patch operations")
    if row.get("ai_recommendation") != "RECOMMEND_CORRECT" and row.get("suggested_json_patch"):
        errors.append("only RECOMMEND_CORRECT may contain suggested patches")
    if row.get("reviewer_added_core_evidence") != source.get("reviewer_added_core_evidence"):
        errors.append("reviewer-added core evidence count mismatch")
    if not isinstance(row.get("concise_reason"), str) or not row.get("concise_reason", "").strip():
        errors.append("concise_reason is required")
    return errors


def validate_adjudicators() -> None:
    all_rows = []
    all_pairs = []
    summaries = []
    for index in range(1, 9):
        job_id = f"J{index}"
        base = FINAL_JOBS / job_id
        source_rows = load_jsonl(base / "input/shard.jsonl")
        rec_path = base / "output/recommendations.jsonl"
        pair_path = base / "output/pair_recommendations.jsonl"
        summary_path = base / "output/summary.json"
        if not rec_path.exists() or not pair_path.exists() or not summary_path.exists():
            raise SystemExit(f"{job_id} output is incomplete")
        recs = load_jsonl(rec_path)
        source_by_uid = {row["case_uid"]: row for row in source_rows}
        if len(recs) != len(source_rows) or set(row.get("case_uid") for row in recs) != set(source_by_uid):
            raise SystemExit(f"{job_id} recommendation coverage mismatch")
        errors = []
        for row in recs:
            errors.extend(f"{row.get('case_uid')}: {error}" for error in validate_recommendation(row, source_by_uid[row["case_uid"]]))
        pair_recs = load_jsonl(pair_path)
        expected_pairs = {row["pair_group"] for row in source_rows if row.get("pair_group")}
        if {row.get("pair_id") for row in pair_recs} != expected_pairs:
            errors.append("pair recommendation coverage mismatch")
        for pair in pair_recs:
            if pair.get("atomic_recommendation") not in ALLOWED_RECOMMENDATIONS:
                errors.append(f"{pair.get('pair_id')}: invalid atomic recommendation")
            if len(pair.get("member_uids", [])) != 2:
                errors.append(f"{pair.get('pair_id')}: pair must have two members")
        if errors:
            raise SystemExit(f"{job_id} validation failed: {'; '.join(errors[:20])}")
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        if summary.get("job_id") != job_id or summary.get("record_count") != len(recs) or summary.get("human_decisions_written") != 0:
            raise SystemExit(f"{job_id} summary mismatch")
        summaries.append(summary)
        all_rows.extend(recs)
        all_pairs.extend(pair_recs)
    if len(all_rows) != 415 or len({row["case_uid"] for row in all_rows}) != 415:
        raise SystemExit("adjudicator union must cover 415 unique cases")
    if len(all_pairs) != 70 or len({row["pair_id"] for row in all_pairs}) != 70:
        raise SystemExit("adjudicator union must cover 70 unique complete pairs")
    consensus_input = OUT / "consensus/input"
    write_jsonl(consensus_input / "recommendations_415.jsonl", sorted(all_rows, key=lambda row: row["slot_id"]))
    write_jsonl(consensus_input / "pair_recommendations_70.jsonl", sorted(all_pairs, key=lambda row: row["pair_id"]))
    write_json(consensus_input / "shard_summaries.json", summaries)
    (consensus_input / "successor_queue_415.jsonl").write_bytes(
        (AUTHORITY_V2 / "human_review_queue_415.jsonl").read_bytes()
    )
    write_json(OUT / "orchestration/process_status.json", {
        "task_id": TASK_ID, "status": "CONSENSUS_READY", "successor_records": 415,
        "adjudicators_complete": 8, "pair_recommendations": 70,
        "human_decisions_written": 0, "consensus_merger_started": False,
    })
    print(json.dumps({"status": "CONSENSUS_READY", "records": 415, "pairs": 70}, sort_keys=True))


def prepare_final_jobs() -> None:
    """Create clean job roots after discarding any ambiguous mixed-run outputs."""

    for index in range(1, 9):
        job_id = f"J{index}"
        source = OUT / f"jobs/{job_id}/input"
        target = FINAL_JOBS / job_id / "input"
        output = FINAL_JOBS / job_id / "output"
        target.mkdir(parents=True, exist_ok=True)
        output.mkdir(parents=True, exist_ok=True)
        (target / "shard.jsonl").write_bytes((source / "shard.jsonl").read_bytes())
        spec = json.loads((source / "job_spec.json").read_text(encoding="utf-8"))
        spec["output_dir"] = str(output.relative_to(ROOT))
        spec["run_designation"] = "AUTHORITATIVE_CLEAN_RERUN"
        write_json(target / "job_spec.json", spec)
    write_json(OUT / "orchestration/clean_rerun_status.json", {
        "status": "FINAL_ADJUDICATORS_READY", "jobs": 8,
        "discarded_mixed_output_root": str((OUT / "jobs").relative_to(ROOT)),
        "authoritative_output_root": str(FINAL_JOBS.relative_to(ROOT)),
    })
    print(json.dumps({"status": "FINAL_ADJUDICATORS_READY", "jobs": 8}, sort_keys=True))


def finalize() -> None:
    verify_protected()
    before = json.loads((OUT / "source_snapshot_before.json").read_text(encoding="utf-8"))
    merger = OUT / "consensus/merger_output"
    required = [
        "ai_recommendations_415.jsonl", "bulk_confirm_eligible.jsonl",
        "bulk_correct_eligible.jsonl", "manual_review_required.jsonl",
        "recommend_reject.jsonl", "pair_atomic_recommendations.jsonl",
        "suggested_patches.jsonl", "adjudicator_shard_summary.json", "consensus_report.json",
    ]
    for name in required:
        if not (merger / name).exists():
            raise SystemExit(f"Consensus Merger output missing: {name}")
    source_rows = load_jsonl(AUTHORITY_V2 / "human_review_queue_415.jsonl")
    source_by_uid = {row["case_uid"]: row for row in source_rows}
    merged = load_jsonl(merger / "ai_recommendations_415.jsonl")
    if len(merged) != 415 or set(row.get("case_uid") for row in merged) != set(source_by_uid):
        raise SystemExit("consensus recommendation coverage mismatch")
    errors = []
    for row in merged:
        errors.extend(f"{row.get('case_uid')}: {error}" for error in validate_recommendation(row, source_by_uid[row["case_uid"]]))
    groups = {name: load_jsonl(merger / f"{name}.jsonl") for name in (
        "bulk_confirm_eligible", "bulk_correct_eligible", "manual_review_required", "recommend_reject"
    )}
    grouped_uids = [row["case_uid"] for rows in groups.values() for row in rows]
    if len(grouped_uids) != 415 or len(set(grouped_uids)) != 415 or set(grouped_uids) != set(source_by_uid):
        errors.append("consensus groups must partition all 415 cases exactly once")
    expected_rec = {
        "bulk_confirm_eligible": "RECOMMEND_CONFIRM",
        "bulk_correct_eligible": "RECOMMEND_CORRECT",
        "recommend_reject": "RECOMMEND_REJECT",
    }
    for name, expected in expected_rec.items():
        if any(row.get("ai_recommendation") != expected for row in groups[name]):
            errors.append(f"{name} contains a mismatched recommendation")
    if any(row.get("ai_recommendation") != "MANUAL_REVIEW_REQUIRED" for row in groups["manual_review_required"]):
        errors.append("manual group contains a mismatched recommendation")
    pair_rows = load_jsonl(merger / "pair_atomic_recommendations.jsonl")
    if len(pair_rows) != 70 or len({row.get("pair_id") for row in pair_rows}) != 70:
        errors.append("consensus must contain 70 pair recommendations")
    for pair_id, members in pair_groups(source_rows).items():
        member_recs = {next(row for row in merged if row["case_uid"] == member["case_uid"])["ai_recommendation"] for member in members}
        if len(member_recs) != 1:
            errors.append(f"{pair_id} has asymmetric final case recommendations")
    patches = load_jsonl(merger / "suggested_patches.jsonl")
    correction_uids = {row["case_uid"] for row in groups["bulk_correct_eligible"]}
    if {row.get("case_uid") for row in patches} != correction_uids:
        errors.append("suggested patch coverage must match bulk-correct UIDs")
    if errors:
        raise SystemExit(f"consensus validation failed: {'; '.join(errors[:20])}")

    for name in required:
        (OUT / name).write_bytes((merger / name).read_bytes())
    list_hashes = {name: sha256(OUT / f"{name}.jsonl") for name in groups}
    template = [
        "# Authority Adoption Template", "",
        "AI recommendations are advisory and do not alter any human decision until the repository owner adopts an exact checksum-bound list.", "",
        "## Complete Bulk Confirm", "",
        f"I adopt all {len(groups['bulk_confirm_eligible'])} UIDs in `bulk_confirm_eligible.jsonl` at SHA-256 `{list_hashes['bulk_confirm_eligible']}`, subject to the 70 pair-atomic recommendations in the same package.", "",
        "## Selected Bulk Corrections", "",
        f"I adopt only the explicitly listed UIDs from the {len(groups['bulk_correct_eligible'])}-UID `bulk_correct_eligible.jsonl` at SHA-256 `{list_hashes['bulk_correct_eligible']}` and their exact JSON Patch operations; all unlisted corrections remain PENDING.", "",
        "## Exclusions", "", "I exclude the following UIDs from adoption: [INSERT EXACT UID LIST].", "",
        "## Remaining Authority", "", "All records not explicitly adopted remain PENDING. No AI recommendation is human approval, and no replacement or case lock is authorized by this statement.", "",
    ]
    (OUT / "authority_adoption_template.md").write_text("\n".join(template), encoding="utf-8")
    after = source_snapshot()
    immutability = {
        "status": "PASS" if before == after else "FAIL", "source_files": len(before),
        "changed_files": [key for key in sorted(set(before) | set(after)) if before.get(key) != after.get(key)],
        "original_queue_sha256": sha256(SOURCE_QUEUE), "original_pending_human_decisions": 416,
        "successor_pending_human_decisions": sum(row.get("human_decision") == "PENDING" for row in source_rows),
        "hard_pair_manifest_sha256": sha256(HARD_PAIR / "SHA256SUMS.txt"),
        "locked_core_manifest_sha256": sha256(LOCKED / "SHA256SUMS.txt"),
    }
    write_json(OUT / "source_immutability_report.json", immutability)
    if before != after:
        raise SystemExit("protected source changed during AI adjudication")
    counts = {name: len(rows) for name, rows in groups.items()}
    manifest = {
        "schema_version": "CADMR-FACTORY420-AI-ADJUDICATION-ASSIST-v2", "task_id": TASK_ID,
        "status": "AI_ADJUDICATION_RECOMMENDATIONS_READY",
        "successor_authority": {"records": 415, "complete_pairs": 70, "orphaned_pair_members": 0, "human_decisions_pending": 415},
        "pair037_base": {"status": "SUPERSEDED_BY_ATOMIC_PAIR_REPLACEMENT", "converted_to_unpaired": False, "production_eligible": False},
        "ai_assistance": counts, "pair_recommendations": 70, "suggested_patches": len(patches),
        "human_approval": {"inferred": False, "fabricated": False},
        "human_decisions_modified": 0, "replacements_generated": 0, "cases_frozen": 0,
        "long_generation_started": False, "evaluator_modified": False, "experiments_run": False,
        "results_modified": False, "citations_modified": False, "manuscript_modified": False,
    }
    (OUT / "manifest.yaml").write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")
    checksum_tree(OUT)
    print(json.dumps(manifest, sort_keys=True))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["init", "prepare-final-jobs", "validate-adjudicators", "finalize"])
    args = parser.parse_args()
    {
        "init": init,
        "prepare-final-jobs": prepare_final_jobs,
        "validate-adjudicators": validate_adjudicators,
        "finalize": finalize,
    }[args.stage]()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
