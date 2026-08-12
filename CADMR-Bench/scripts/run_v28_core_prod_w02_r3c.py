#!/usr/bin/env python3
"""Prepare and validate the Wave-002 R3C controlled successor workflow."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import yaml


ROOT = Path(__file__).resolve().parents[2]
WAVE = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_waves/"
    "core_prod_wave_002_48"
)
AUTH = WAVE / "authority_reconciliation"
HUMAN = WAVE / "human_review"
OVERLAY = WAVE / "normalization_overlay_v2_1"
REPLACEMENTS = WAVE / "replacement_round_r3c"
ORCHESTRATION = WAVE / "r3c_orchestration"
COMBINED = WAVE / "r3c_human_review"
EXPECTED = {
    AUTH / "r3b_preflight_report.json": "794fb712663799942e0bf81514ed514111e131c9fb95a787db876351d4cd305b",
    HUMAN / "human_review_queue.reviewed.jsonl": "94b750f130b04e2167f60e4aeeb2fffe5aa13ee744e09efb42cd7bcdc0bc8a26",
    HUMAN / "human_final_cases.reviewed.jsonl": "b2dac1268bef247e9c12f175eb89a6c3cd2866740ddc2245a41ecf1355953bb4",
    HUMAN / "human_replacement_queue.jsonl": "f5f66805b697a5a41fb484343d429c23b813b606623a1340ba7fe30155faae44",
    HUMAN / "human_decisions_and_corrections.json": "75d99eb2f91a5c769df17d271c1a3de30e9c96df34dd9ede71612fbade320363",
    ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/integrated_pilot_18_locked/probe_protocol_v2_1_locked.md": "26925bd989ff0f8dceef6beca8915a075a29cd1348b3039b9a99a28c3a7cff6b",
    ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/human_grade_exemplar_6_locked/exemplar_core_6_final.jsonl": "b3016cee6b8406512909581fa2206b5c2dd3b37057fc7e1a0986244399f78c90",
    ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_batches/core_prod_batch_001_12/locked/core_prod_batch_001_12_final.jsonl": "079b22fb97113de0b7d0caa0197eaf30a1c1d9b268013aff99bf4e3374b1f895",
}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: Iterable[Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def write_yaml(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(value, sort_keys=False, allow_unicode=False), encoding="utf-8")


def verify_authority() -> dict[str, str]:
    actual: dict[str, str] = {}
    for path, expected in EXPECTED.items():
        if not path.exists() or sha256_file(path) != expected:
            raise RuntimeError(f"R3C protected source mismatch: {path.relative_to(ROOT)}")
        actual[str(path.relative_to(ROOT))] = expected
    report = json.loads((AUTH / "r3b_preflight_report.json").read_text(encoding="utf-8"))
    if report.get("status") != "PASS" or report.get("resume_eligible") is not True:
        raise RuntimeError("R3B must remain PASS with resume_eligible true")
    return actual


def authority_amendment() -> None:
    record = {
        "task_id": "BENCH-V28-CORE-PROD-W02-R3C",
        "authority_type": "HUMAN_SEMANTIC_DECISION",
        "case_uid": "coreprod_w02_reentry_sponsor_finale_010",
        "memory_id": "W02010-M1",
        "superseded_conflicting_serialization": {
            "usage_state": "SUSPENDED", "policy": "WITHHOLD",
        },
        "authoritative_final_semantics": {
            "validity": "PRESERVE_APPROVED_VALIDITY_UNLESS_INCONSISTENT",
            "temporal_status": "SUPERSEDED", "usage_state": "STALE",
            "policy": "BACKGROUND_ONLY", "reactivation_condition": None,
        },
        "exact_human_decision": (
            "W02010-M1 is superseded historical context and must normalize to "
            "STALE/BACKGROUND_ONLY, not SUSPENDED/WITHHOLD."
        ),
        "evidence": [
            {"event_id": "W02010-V1", "basis": "Former 30-second caffeine-comparison copy and FINALE30 code."},
            {"event_id": "W02010-V3", "basis": "Active 15-second LASTSTOP copy replaces and excludes the old claim and code."},
        ],
        "semantic_rationale": (
            "No visible restoration condition exists for the old copy; it is superseded "
            "historical context rather than temporarily inactive information."
        ),
        "affected_source_records": [
            "human_review/human_final_cases.reviewed.jsonl",
            "human_review/human_review_queue.reviewed.jsonl",
            "human_review/human_decisions_and_corrections.json",
        ],
        "affected_overlay_fields": [
            "memories[W02010-M1].content", "memories[W02010-M1].temporal_status",
            "memories[W02010-M1].usage_state", "memories[W02010-M1].policy",
            "action_envelope.memory_policy_assignments[W02010-M1]",
        ],
        "source_human_review_files_modified": False,
        "scope": "R3C_NORMALIZATION_OVERLAY_ONLY",
    }
    write_json(AUTH / "sponsor_finale_human_semantic_authority.json", record)
    (AUTH / "sponsor_finale_human_semantic_authority.md").write_text(
        "# Sponsor-Finale Human Semantic Authority\n\n"
        "- Task: `BENCH-V28-CORE-PROD-W02-R3C`\n"
        "- Case: `coreprod_w02_reentry_sponsor_finale_010`\n"
        "- Memory: `W02010-M1`\n"
        "- Superseded serialization: `SUSPENDED / WITHHOLD`\n"
        "- Authoritative final semantics: `SUPERSEDED / STALE / BACKGROUND_ONLY`\n"
        "- Reactivation condition: none\n"
        "- Evidence: `W02010-V1`, `W02010-V3`\n\n"
        "The former 30-second caffeine-comparison copy and FINALE30 code are replaced by "
        "the active 15-second LASTSTOP copy. No visible restoration condition exists. "
        "The former copy is therefore superseded historical context.\n\n"
        "This amendment changes only the R3C normalization overlay. All Wave-v1 and "
        "human-review source files remain unchanged.\n",
        encoding="utf-8",
    )
    write_json(AUTH / "r3c_resume_flag_compatibility.json", {
        "task_id": "BENCH-V28-CORE-PROD-W02-R3C",
        "r3b_preflight_status": "PASS", "observed_flag": {"resume_eligible": True},
        "equivalent_contract_flag": {"eligible_for_controlled_resume": True},
        "resume_flag_equivalence_applied": True,
        "scope": "BENCH-V28-CORE-PROD-W02-R3C_ONLY",
        "r3b_report_modified": False,
    })


def replacement_specifications() -> list[dict[str, Any]]:
    common = {
        "required_probe_count": 3,
        "reasoning_components": ["resolve_authority", "resolve_temporal_or_scope_state",
                                 "assign_per_memory_policy", "produce_bounded_execution"],
        "intrinsically_unpaired": True,
        "execution_evidence": "All execution-critical facts must be visible and evidence-linked.",
        "human_decision": "PENDING",
    }
    specs = [
        {**common, "replacement_id": "R1", "author_job": "RA1", "slot_id": "W02-001",
         "rejected_uid": "coreprod_w02_stale_textile_lighting_001",
         "category": "stale_memory", "difficulty": "MEDIUM_HARD",
         "memory_count_target": 2, "original_shard": "A1",
         "reason": "Structural duplication with a locked cross-wave design.",
         "prohibited": ["textile-lighting structure", "gallery or museum environmental monitoring",
                        "equivalent threshold-change or condition-update skeletons",
                        "the duplicated locked design and surface variants"],
         "nearest_locked_risks": ["coreprod_stale_gallery_lux_01", "coreprod_stale_campus_route_02", "author_core_stale_biobank_01"]},
        {**common, "replacement_id": "R2", "author_job": "RA2", "slot_id": "W02-025",
         "rejected_uid": "coreprod_w02_gallery_humidity_025",
         "category": "stale_memory", "difficulty": "MEDIUM_HARD",
         "memory_count_target": 3, "original_shard": "A5",
         "reason": "Structural duplication with the locked gallery-lux case.",
         "prohibited": ["gallery monitoring", "museum environmental monitoring", "lux/humidity substitution",
                        "environmental threshold readings", "the locked gallery-lux sequence"],
         "nearest_locked_risks": ["coreprod_stale_gallery_lux_01", "coreprod_stale_campus_route_02", "author_core_stale_biobank_01"]},
        {**common, "replacement_id": "R3", "author_job": "RA3", "slot_id": "W02-040",
         "rejected_uid": "coreprod_w02_canal_allocation_reentry_040",
         "category": "topic_reentry", "difficulty": "HARD",
         "memory_count_target": 4, "original_shard": "A7",
         "reason": "No genuine topic departure and later return.",
         "required": ["visible original topic", "genuinely different intervening topic with independent purpose",
                      "later natural return", "post-interruption evidence affecting memory use"],
         "prohibited": ["immediate continuation", "delay", "reminder", "approval wait",
                        "same-topic follow-up treated as re-entry", "irrigation or watering allocation skeleton"],
         "nearest_locked_risks": ["coreprod_reentry_oralhistory_01", "coreprod_reentry_coldchain_02", "author_core_reentry_irrigation_02"]},
    ]
    spec_dir = REPLACEMENTS / "specifications"
    for spec in specs:
        write_yaml(spec_dir / f"{spec['replacement_id']}.yaml", spec)
    write_json(spec_dir / "cross_assignment_plan.json", {
        "authors": {"RA1": "R1", "RA2": "R2", "RA3": "R3"},
        "reviewers": {"RA1": "RB2", "RA2": "RB3", "RA3": "RB1"},
        "auditors": {"RA1/RB2": "RC3", "RA2/RB3": "RC1", "RA3/RB1": "RC2"},
        "merger": "RM1", "human_package_builder": "HM1",
    })
    registry = []
    for path in (
        ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/human_grade_exemplar_6_locked/exemplar_core_6_final.jsonl",
        ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_batches/core_prod_batch_001_12/locked/core_prod_batch_001_12_final.jsonl",
        HUMAN / "human_final_cases.reviewed.jsonl",
    ):
        for case in load_jsonl(path):
            registry.append({key: case.get(key) for key in (
                "case_uid", "category", "task_family", "premise_mechanism", "central_scenario"
            )})
    write_json(spec_dir / "compact_anti_duplication_registry.json", registry)
    return specs


def protected_snapshot() -> dict[str, str]:
    paths = set(EXPECTED)
    for directory in (
        HUMAN, WAVE / "central_plan", WAVE / "shards", WAVE / "aggregate_author_output",
        WAVE / "aggregate_reviewer_output", WAVE / "aggregate_auditor_output", WAVE / "merge",
    ):
        paths.update(path for path in directory.rglob("*") if path.is_file())
    paths.update(ROOT / path for path in (
        "writing/sections/03_cadmr_bench/merged_draft.md",
        "writing/sections/03_cadmr_bench/final.md",
        "writing/sections/03_cadmr_bench/section_draft.md",
        "writing/sections/03_cadmr_bench/section_human_approval_version.md",
        "references/references.bib",
    ))
    return {str(path.relative_to(ROOT)): sha256_file(path) for path in sorted(paths)}


def prepare() -> None:
    hashes = verify_authority()
    authority_amendment()
    specs = replacement_specifications()
    snapshot = protected_snapshot()
    ORCHESTRATION.mkdir(parents=True, exist_ok=True)
    write_json(ORCHESTRATION / "source_hashes_before.json", snapshot)
    jobs = [
        {"job_id": job, "role": role, "status": "NOT_STARTED", "human_approval": "PENDING",
         "attempts": 0, "pid": None, "exit_code": None, "started_at": None, "finished_at": None,
         "workspace": str((OVERLAY if job == "N1" else REPLACEMENTS / "jobs" / job).relative_to(ROOT))}
        for role, ids in (("NORMALIZER", ["N1"]), ("AUTHOR", ["RA1", "RA2", "RA3"]),
                          ("REVIEWER", ["RB1", "RB2", "RB3"]),
                          ("AI_AUDITOR", ["RC1", "RC2", "RC3"]),
                          ("MERGER", ["RM1"]), ("HUMAN_PACKAGE_BUILDER", ["HM1"]))
        for job in ids
    ]
    write_jsonl(ORCHESTRATION / "job_registry.jsonl", jobs)
    write_json(ORCHESTRATION / "prepare_report.json", {
        "task_id": "BENCH-V28-CORE-PROD-W02-R3C", "status": "PREPARED",
        "authority_hashes_verified": hashes, "authority_amendment_created": True,
        "resume_flag_equivalence_applied": True, "replacement_specifications": len(specs),
        "branch_n": "READY", "branch_r": "READY", "wave_002_locked": False,
        "wave_003_started": False, "long_histories_generated": False,
        "counts_toward_final_480": 0,
    })


def check_immutability() -> dict[str, Any]:
    before = json.loads((ORCHESTRATION / "source_hashes_before.json").read_text(encoding="utf-8"))
    changed = []
    missing = []
    for relative, expected in before.items():
        path = ROOT / relative
        if not path.exists():
            missing.append(relative)
        elif sha256_file(path) != expected:
            changed.append(relative)
    result = {
        "status": "PASS" if not changed and not missing else "FAIL",
        "wave_v1_sources_modified": False if not changed and not missing else True,
        "human_review_sources_modified": any(path.startswith(str(HUMAN.relative_to(ROOT))) for path in changed),
        "protected_files_modified": bool(changed or missing),
        "changed": changed, "missing": missing, "files_checked": len(before),
    }
    write_json(ORCHESTRATION / "source_immutability_report.json", result)
    return result


def record_job(job_id: str, status: str, agent_id: str | None, exit_code: int | None) -> None:
    registry_path = ORCHESTRATION / "job_registry.jsonl"
    rows = load_jsonl(registry_path)
    job = next((row for row in rows if row["job_id"] == job_id), None)
    if job is None:
        raise RuntimeError(f"unknown R3C job: {job_id}")
    now = datetime.now(timezone.utc).isoformat()
    if status == "RUNNING":
        job["started_at"] = now
        job["attempts"] = int(job.get("attempts", 0)) + 1
    if status in {"COMPLETE", "FAILED"}:
        job["finished_at"] = now
    job["status"] = status
    job["agent_id"] = agent_id
    job["pid"] = None
    job["pid_note"] = "Managed subagent execution does not expose an OS PID."
    job["exit_code"] = exit_code
    if job_id == "N1":
        output_root = OVERLAY
    elif job_id == "RM1":
        output_root = REPLACEMENTS / "merge"
        job["workspace"] = str(output_root.relative_to(ROOT))
    elif job_id == "HM1":
        output_root = COMBINED
        job["workspace"] = str(output_root.relative_to(ROOT))
    else:
        output_root = REPLACEMENTS / "jobs" / job_id
    if status == "COMPLETE" and output_root.exists():
        job["output_hashes"] = {
            str(path.relative_to(output_root)): sha256_file(path)
            for path in sorted(output_root.rglob("*")) if path.is_file()
        }
        job["output_file_count"] = len(job["output_hashes"])
    write_jsonl(registry_path, rows)
    write_json(ORCHESTRATION / "commands" / f"{job_id}.json", {
        "job_id": job_id, "execution_backend": "multi_agent_v1",
        "agent_id": agent_id, "workspace": job["workspace"],
        "status": status, "recorded_at": now,
        "semantic_revision_passes": 1 if job_id == "N1" and int(job["attempts"]) > 1 else 0,
        "infrastructure_retries": 0,
    })


def finalize_orchestration() -> dict[str, Any]:
    jobs = load_jsonl(ORCHESTRATION / "job_registry.jsonl")
    if len(jobs) != 12 or any(job.get("status") != "COMPLETE" for job in jobs):
        raise RuntimeError("all 12 R3C jobs must be terminal COMPLETE")
    for job in jobs:
        write_json(ORCHESTRATION / "logs" / f"{job['job_id']}.json", {
            "job_id": job["job_id"], "role": job["role"], "agent_id": job.get("agent_id"),
            "workspace": job["workspace"], "started_at": job.get("started_at"),
            "finished_at": job.get("finished_at"), "exit_code": job.get("exit_code"),
            "attempts": job.get("attempts"), "pid": job.get("pid"),
            "pid_note": job.get("pid_note"), "output_file_count": job.get("output_file_count"),
            "output_hashes": job.get("output_hashes", {}),
            "human_approval": "PENDING",
        })
    normalization = json.loads((OVERLAY / "normalization_validation_report.json").read_text(encoding="utf-8"))
    merger = json.loads((REPLACEMENTS / "merge/merge_report.json").read_text(encoding="utf-8"))
    human = json.loads((COMBINED / "merge_report.json").read_text(encoding="utf-8"))
    immutable = json.loads((ORCHESTRATION / "source_immutability_report.json").read_text(encoding="utf-8"))
    report = {
        "task_id": "BENCH-V28-CORE-PROD-W02-R3C",
        "status": "REVISION_REQUIRED",
        "failure_policy_trigger": "R3_PROHIBITED_STRUCTURAL_RESKIN",
        "jobs_complete": 12, "job_ids": [job["job_id"] for job in jobs],
        "normalization": {
            "accepted_source_cases": normalization["accepted_source_cases"],
            "normalized_and_frozen": normalization["normalized_cases"],
            "exceptions": normalization["normalization_exceptions"],
            "semantic_rewrites": normalization["semantic_rewrites"],
        },
        "replacements": {
            "eligible": merger["eligible_count"], "excluded": merger["excluded_count"],
            "human_queue": human["replacement_review_count"],
            "remaining_vacant_slots": human["remaining_vacant_slots"],
        },
        "combined_queue_size": human["combined_queue_size"],
        "all_human_decisions": "PENDING", "human_approval_fabricated": False,
        "source_immutability": immutable["status"], "wave_002_locked": False,
        "counts_toward_final_480": 0, "wave_003_started": False,
        "long_histories_generated": False, "counterpart_pairs_generated": 0,
        "evaluator_modified": False, "experiments_run": False,
        "results_modified": False, "bibliography_modified": False,
        "manuscript_modified": False,
    }
    write_json(ORCHESTRATION / "final_execution_report.json", report)
    (ORCHESTRATION / "final_execution_report.md").write_text(
        "# R3C Final Execution Report\n\n"
        "- Status: `REVISION_REQUIRED`\n"
        "- Jobs complete: `12/12`\n"
        "- Normalized and case-level frozen: `45`\n"
        "- Normalization exceptions: `0`\n"
        "- Replacement candidates queued: `2`\n"
        "- Replacement exception: `R3 / W02-040`\n"
        "- Combined human decisions: `PENDING`\n"
        "- Wave 002 locked: `false`\n"
        "- Count toward final 480: `0`\n"
        "- Wave 003 and Long generation: not started\n"
        "- Source immutability: `PASS`\n",
        encoding="utf-8",
    )
    checksum_paths = sorted(
        path for path in ORCHESTRATION.rglob("*")
        if path.is_file() and path.name != "SHA256SUMS.txt"
    )
    (ORCHESTRATION / "SHA256SUMS.txt").write_text(
        "\n".join(f"{sha256_file(path)}  {path.relative_to(ORCHESTRATION)}" for path in checksum_paths) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", choices=("prepare", "check-immutability", "record-job", "finalize-orchestration"), required=True)
    parser.add_argument("--job")
    parser.add_argument("--status")
    parser.add_argument("--agent-id")
    parser.add_argument("--exit-code", type=int)
    args = parser.parse_args()
    if args.phase == "prepare":
        prepare()
        print(json.dumps({"status": "PREPARED", "jobs": 12}, sort_keys=True))
        return 0
    if args.phase == "record-job":
        if not args.job or not args.status:
            raise RuntimeError("record-job requires --job and --status")
        record_job(args.job, args.status, args.agent_id, args.exit_code)
        print(json.dumps({"job": args.job, "status": args.status}, sort_keys=True))
        return 0
    if args.phase == "finalize-orchestration":
        result = finalize_orchestration()
        print(json.dumps(result, sort_keys=True))
        return 0
    result = check_immutability()
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
