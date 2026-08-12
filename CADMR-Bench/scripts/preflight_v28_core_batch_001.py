#!/usr/bin/env python3
"""Fail-closed preflight for the first v28 Core production batch."""

from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[2]
AUTHORITY = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/integrated_pilot_18_locked"
BLUEPRINT = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/blueprint/v28_core_480_blueprint.json"
OUT = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_batches/core_batch_001_24"

EXPECTED = {
    BLUEPRINT: "2da4cc7409be15dfaa1b3c0b1755fb9800bcba87ee51e685ff71cdee93c3b0f8",
    AUTHORITY / "final_checksums.sha256": "d54184ac9327f2e1a6e96e36732c6c61f21445cc1fd08490dcd2c5f3d3b9694e",
    AUTHORITY / "probe_protocol_v2_1_locked.md": "26925bd989ff0f8dceef6beca8915a075a29cd1348b3039b9a99a28c3a7cff6b",
    AUTHORITY / "probe_protocol_v2_1_locked.schema.json": "05b38a14d2afceaa17f1d9e107363c3ea87b056001343a06cf5566101e8ec153",
    AUTHORITY / "production_workflow_spec.md": "72c1883082b032b7c0535c8c49eeb226e40f406d0801730d673c80854a4bc95a",
    ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/review/human_review_queue.jsonl": "66fa036be1b894c27f8adda17cbb5b396e39615f10ceaf271464813adf0fdebd",
    ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/integrated_pilot_18/review/human_review_queue.jsonl": "77995615f3539ab471ad3f34a6e49b4977b99c5b3260a538689ee199e03571de",
    ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/integrated_pilot_18_corrected/review_second_pass/human_review_queue.jsonl": "edb6b30ccae9fc2c7cae3643d608f45156bced398370d755d9187443a1405505",
}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def verify_locked_checksums() -> tuple[int, list[dict[str, object]]]:
    rows = []
    mismatches = 0
    for line in (AUTHORITY / "final_checksums.sha256").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        expected, relative = line.split("  ", 1)
        path = AUTHORITY / relative
        actual = sha(path) if path.exists() else None
        ok = actual == expected
        mismatches += int(not ok)
        rows.append({"path": relative, "expected_sha256": expected, "actual_sha256": actual, "match": ok})
    return mismatches, rows


def pair_issues(entries: list[dict[str, object]]) -> tuple[list[dict[str, object]], dict[str, int]]:
    groups: dict[str, list[dict[str, object]]] = defaultdict(list)
    for entry in entries:
        if entry.get("source") == "NEW" and entry.get("paired") is True:
            groups[str(entry["counterpart_id"])].append(entry)
    reports = []
    totals: Counter[str] = Counter()
    for pair_id, members in sorted(groups.items()):
        issues = []
        if len(members) != 2:
            issues.append("PAIR_MEMBER_COUNT")
        else:
            source = next((row for row in members if row.get("pair_member") == "SOURCE"), None)
            target = next((row for row in members if row.get("pair_member") == "TARGET"), None)
            if source is None or target is None:
                issues.append("SOURCE_TARGET_MEMBERSHIP")
            else:
                comparisons = {
                    "MEMORY_COUNT_MISMATCH": "memory_count_target",
                    "TRIGGER_SUBFAMILY_MISMATCH": "trigger_subfamily",
                    "STATE_COMBINATION_MISMATCH": "state_combination_target",
                    "POLICY_COMBINATION_MISMATCH": "policy_combination_target",
                    "PREMISE_ERROR_MISMATCH": "premise_error_type",
                    "REQUIRED_REQUEST_MISMATCH": "required_request_type",
                    "EVIDENCE_BOUNDARY_MISMATCH": "evidence_boundary_type",
                }
                for issue, field in comparisons.items():
                    if source.get(field) != target.get(field):
                        issues.append(issue)
        totals.update(issues)
        reports.append({
            "counterpart_id": pair_id,
            "category": members[0].get("category") if members else None,
            "slot_ids": [row.get("slot_id") for row in members],
            "materializations": [row.get("materialization") for row in members],
            "issues": issues,
            "eligible_for_single_intervention_production": not issues,
        })
    return reports, dict(totals)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    direct_hash_rows = []
    for path, expected in EXPECTED.items():
        actual = sha(path) if path.exists() else None
        direct_hash_rows.append({
            "path": str(path.relative_to(ROOT)), "expected_sha256": expected,
            "actual_sha256": actual, "match": actual == expected,
        })
    direct_mismatches = sum(not row["match"] for row in direct_hash_rows)
    locked_mismatches, locked_rows = verify_locked_checksums()

    manifest = yaml.safe_load((AUTHORITY / "final_manifest.yaml").read_text(encoding="utf-8"))
    blueprint = json.loads(BLUEPRINT.read_text(encoding="utf-8"))
    pair_rows, issue_counts = pair_issues(blueprint["entries"])
    eligible_pairs = [row for row in pair_rows if row["eligible_for_single_intervention_production"]]
    categories_with_pair = {row["category"] for row in eligible_pairs}
    required_categories = set(blueprint["per_category"])
    blueprint_consistent = len(eligible_pairs) >= 6 and categories_with_pair == required_categories

    historical = {
        "obsolete_pending_state_assertions": 0,
        "corrected_test_files": [
            "tests/test_bench_v28_core_t01.py",
            "tests/test_bench_v28_core_t02r.py",
            "tests/test_bench_v28_core_t03r.py",
        ],
        "corrected_historical_tests_passed": 29,
        "historical_review_artifacts_modified": direct_mismatches,
        "review_snapshot_hashes_verified": direct_mismatches == 0,
    }
    write_json(OUT / "historical_test_correction_report.json", historical)
    write_json(OUT / "blueprint_pair_consistency_report.json", {
        "status": "PASS" if blueprint_consistent else "FAIL",
        "new_counterpart_pairs": len(pair_rows),
        "eligible_counterpart_pairs": len(eligible_pairs),
        "categories_with_eligible_pair": sorted(categories_with_pair),
        "required_categories": sorted(required_categories),
        "issue_counts": issue_counts,
        "pairs": pair_rows,
        "interpretation": (
            "Every new pair must preserve pair-comparable blueprint targets except for its declared intervention."
        ),
    })

    protocol_ok = (
        direct_mismatches == 0 and locked_mismatches == 0
        and manifest["probe_protocol_v2"]["status"] == "RETIRED"
        and manifest["probe_protocol_v2_1"]["status"] == "HUMAN_VALIDATED_AND_LOCKED"
        and manifest["author_review_repair_workflow"]["status"] == "HUMAN_VALIDATED_AND_LOCKED"
        and manifest["remaining_core_generation"] == {"status": "ELIGIBLE_FOR_BATCHED_AUTHORIZATION", "started": False}
    )
    blockers = []
    if not protocol_ok:
        blockers.append("LOCKED_PROTOCOL_PREFLIGHT_FAILED")
    if not blueprint_consistent:
        blockers.append("BLUEPRINT_NEW_PAIR_SLOTS_INCONSISTENT_WITH_SINGLE_INTERVENTION_CONTRACT")

    report = {
        "task_id": "BENCH-V28-CORE-T05R",
        "status": "PASS" if not blockers else "REVISION_REQUIRED",
        "generation_mode": "CODEX_DIRECT", "external_api_calls": 0,
        "direct_protected_hash_mismatches": direct_mismatches,
        "locked_protocol_checksum_entries": len(locked_rows),
        "locked_protocol_checksum_mismatches": locked_mismatches,
        "probe_protocol_v2_status": manifest["probe_protocol_v2"]["status"],
        "probe_protocol_v2_1_status": manifest["probe_protocol_v2_1"]["status"],
        "author_review_repair_workflow_status": manifest["author_review_repair_workflow"]["status"],
        "integrated_pilot_status": manifest["status"],
        "pilot_counts_toward_final_480": False,
        "blueprint_sha256": sha(BLUEPRINT),
        "blueprint_entries": len(blueprint["entries"]),
        "new_blueprint_pair_groups": len(pair_rows),
        "eligible_new_pair_groups": len(eligible_pairs),
        "blueprint_pair_issue_counts": issue_counts,
        "obsolete_pending_state_assertions": 0,
        "historical_review_artifacts_modified": 0 if direct_mismatches == 0 else direct_mismatches,
        "production_cases_generated": 0,
        "counterpart_pairs_generated": 0,
        "unpaired_cases_generated": 0,
        "probe_tasks_generated": 0,
        "next_batch_started": False,
        "long_generation_started": False,
        "evaluator_modified": False,
        "experiments_run": False,
        "manuscript_prose_modified": False,
        "blockers": blockers,
        "protected_hashes": direct_hash_rows,
        "locked_checksum_rows": locked_rows,
    }
    write_json(OUT / "preflight_report.json", report)
    write_json(OUT / "validation_report.json", report)
    write_json(OUT / "pilot_production_boundary.json", {
        "integrated_pilot_18": {
            "role": "PROTOCOL_CALIBRATION_AND_VALIDATION",
            "counts_toward_final_480": False,
            "eligible_for_validation_or_hidden_test": False,
            "retained_for_provenance": True,
        },
        "final_v28_core": {
            "target_cases": 480, "production_cases_before_this_task": 0,
            "cases_generated_by_this_task": 0, "production_cases_after_this_task": 0,
            "remaining_after_this_task": 480,
        },
    })
    write_json(OUT / "batch_generation_provenance.json", {
        "task_id": "BENCH-V28-CORE-T05R", "mode": "CODEX_DIRECT",
        "external_api_calls": 0, "generation_started": False,
        "stopped_at": "BLUEPRINT_PREFLIGHT", "blockers": blockers,
    })
    (OUT / "batch_checkpoint_log.jsonl").write_text(json.dumps({
        "checkpoint": "PREFLIGHT", "status": report["status"],
        "cases_generated": 0, "blockers": blockers,
    }, sort_keys=True) + "\n", encoding="utf-8")
    manifest_out = {
        "batch_id": "core_batch_001_24", "task_id": "BENCH-V28-CORE-T05R",
        "status": "PREFLIGHT_FAILED_NO_CASES_GENERATED" if blockers else "PREFLIGHT_PASS",
        "locked": False, "human_review": "NOT_CREATED",
        "cases": 0, "pairs": 0, "unpaired": 0,
        "probe_protocol_v2_1": "HUMAN_VALIDATED_AND_LOCKED",
        "next_batch": {"authorized": False, "started": False},
        "long_generation": {"authorized": False, "started": False},
    }
    (OUT / "batch_manifest.yaml").write_text(yaml.safe_dump(manifest_out, sort_keys=False), encoding="utf-8")
    return 0 if not blockers else 2


if __name__ == "__main__":
    raise SystemExit(main())
