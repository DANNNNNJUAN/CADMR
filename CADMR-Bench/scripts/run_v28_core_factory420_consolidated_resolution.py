#!/usr/bin/env python3
"""Orchestrate the owner-authorized Factory-420 consolidated resolution."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable

import yaml


ROOT = Path(__file__).resolve().parents[2]
FACTORY = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_factory/"
    "core_prod_factory_remaining_420"
)
OUT = FACTORY / "consolidated_resolution"
PHASE1 = FACTORY / "human_adoption_phase1"
RECON = FACTORY / "pair_memory_reconciliation"
HARD = FACTORY / "hard_pair_replacements"
LOCKED = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_waves/"
    "core_prod_wave_002_48/locked"
)
TASK_ID = "BENCH-V28-CORE-PROD-FACTORY420-CONSOLIDATED-RESOLUTION"
REJECTED_PAIRS = (
    "PAIR-042", "PAIR-043", "PAIR-051", "PAIR-063",
    "PAIR-066", "PAIR-067", "PAIR-068", "PAIR-069",
)
PAIR_JOBS = ("PAIR-013",) + REJECTED_PAIRS
PAIR037 = "PAIR-037"
UNPAIRED_SLOT = "F420-0082"
PROTECTED = {
    PHASE1 / "adoption_exceptions.jsonl": "46a72133e7985d2c8703637fbddda78f1a12f11924c51766a25bf5e1c11af1c0",
    RECON / "pair_recommendations_8.jsonl": "a90e4fe1314e92bcb9fc0939bbc3c6e5c99b04a472f66b030d4cf85c07138d73",
    RECON / "SHA256SUMS.txt": "c139ffd818991cc7899a938daa0348440b3e436ec4215c7565a234ff554efece",
    PHASE1 / "phase2_pending_queue_176.jsonl": "5c531abd2e755728842c40aecc78f8a7913fd7a3142e528ccc3cdb7beb8bc8bd",
    PHASE1 / "adopted_cases_239.jsonl": "bc6c3d6ceff674dee40602b87530c8242935092a799c9820411f29cad8fc5e7b",
    FACTORY / "human_adjudication/hard_replacement_specifications.jsonl": "eb8ba40afc7a9017577bcd5b6bf081f0ac7bd579e69d188a1a94263b138825f7",
    HARD / "human_review/human_review_queue.jsonl": "465f6130c2d1e9e440376ea58869db2ad733d1e06e1ee10730ea6e10c8324489",
    HARD / "SHA256SUMS.txt": "a267fb7a4071be25ab2042cf8ba93218794a4cd27859f20058d1cb23751054c4",
    FACTORY / "human_adjudication/human_review_queue_416.jsonl": "1d20280f5eceb503c0b5b81747f2bb442fa68b61aadb57e83c196eea0a5e4033",
    FACTORY / "human_adjudication_v2/human_review_queue_415.jsonl": "b4f16e9e9eef1a7e4f055a2cc81f7e5ab7e404c3400040f2792ce2f0e8cd5614",
    LOCKED / "SHA256SUMS.txt": "ed58cea82f580923f37a5dff17a3edb22931a4cea4d5f9662069abb7dc345833",
}
ALLOWED_SECOND_PASS = {
    "SECOND_PASS_CONFIRM", "SECOND_PASS_CORRECT",
    "SECOND_PASS_REJECT", "OWNER_REVIEW_REQUIRED",
}
ALLOWED_AUDITS = {
    "ACCEPT_FOR_HUMAN_REVIEW", "CORRECTION_REQUIRED",
    "REJECT_AND_REPLACE", "REVIEWER_IDENTITY_OVERREACH",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stable_hash(value: Any) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(raw.encode()).hexdigest()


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
    path.write_text(yaml.safe_dump(value, sort_keys=False, allow_unicode=False, width=100), encoding="utf-8")


def snapshot() -> dict[str, str]:
    return {str(path.relative_to(ROOT)): sha256(path) for path in PROTECTED}


def verify_protected() -> None:
    for path, expected in PROTECTED.items():
        if not path.exists() or sha256(path) != expected:
            raise RuntimeError(f"protected source mismatch: {path.relative_to(ROOT)}")


def checksum_tree() -> None:
    files = sorted(path for path in OUT.rglob("*") if path.is_file() and path.name != "SHA256SUMS.txt")
    (OUT / "SHA256SUMS.txt").write_text(
        "".join(f"{sha256(path)}  {path.relative_to(OUT)}\n" for path in files), encoding="utf-8"
    )


def compiled(row: dict[str, Any]) -> dict[str, Any]:
    return row.get("compiled_case") or row.get("case") or row


def init() -> None:
    verify_protected()
    before = snapshot()
    phase2 = load_jsonl(PHASE1 / "phase2_pending_queue_176.jsonl")
    exceptions = load_jsonl(PHASE1 / "adoption_exceptions.jsonl")
    recommendations = load_jsonl(RECON / "pair_recommendations_8.jsonl")
    adopted = load_jsonl(PHASE1 / "adopted_cases_239.jsonl")
    if len(phase2) != 192 or len(exceptions) != 16 or len(adopted) != 223:
        raise RuntimeError("Phase-1 authority counts do not match 223/192/16")
    if {row.get("pair_id") for row in recommendations} != set(REJECTED_PAIRS):
        raise RuntimeError("pair reconciliation does not cover the eight owner-rejected pairs")
    if any(row.get("recommendation") != "REJECT_PAIR_AND_REPLACE" for row in recommendations):
        raise RuntimeError("a reconciliation recommendation is not REJECT_PAIR_AND_REPLACE")
    exception_slots = {row["slot_id"] for row in exceptions}
    rejected_rows = [row for row in phase2 if row.get("slot_id") in exception_slots]
    pending = [row for row in phase2 if row.get("slot_id") not in exception_slots]
    if len(rejected_rows) != 16 or len(pending) != 176:
        raise RuntimeError("successor pending partition is not 176 plus 16")
    if any(row.get("human_decision") != "PENDING" for row in pending):
        raise RuntimeError("successor pending records must remain PENDING")
    source_classes = Counter(row.get("phase2_source_class") for row in pending)
    if source_classes != {"MANUAL_REVIEW_REQUIRED": 83, "RECOMMEND_REJECT": 93}:
        raise RuntimeError(f"successor pending classes differ: {dict(source_classes)}")

    OUT.mkdir(parents=True, exist_ok=True)
    write_json(OUT / "source_snapshot_before.json", before)
    authority = {
        "task_id": TASK_ID,
        "owner_decision": "REJECT_AND_REPLACE",
        "pair_atomicity": True,
        "rejected_pairs": list(REJECTED_PAIRS),
        "rejected_pair_count": 8,
        "rejected_records": 16,
        "bounded_normalization_pairs": 0,
        "phase1_exception_sha256": sha256(PHASE1 / "adoption_exceptions.jsonl"),
        "pair_recommendations_sha256": sha256(RECON / "pair_recommendations_8.jsonl"),
    }
    write_json(OUT / "owner_pair_rejection_authority.json", authority)
    write_jsonl(OUT / "successor_pending_queue_176.jsonl", pending)

    by_pair: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in phase2:
        if row.get("pair_group"):
            by_pair[str(row["pair_group"])].append(row)
    hard_specs = load_jsonl(FACTORY / "human_adjudication/hard_replacement_specifications.jsonl")
    original_queue = load_jsonl(FACTORY / "human_adjudication/hard_replacement_queue.jsonl")
    hard_by_slot = {row["slot_id"]: row for row in original_queue}
    hard_spec_by_slot = {row["slot_id"]: row for row in hard_specs}
    all_locked: list[dict[str, Any]] = []
    for path in sorted((FACTORY / "authors").glob("A*/cases.jsonl")):
        all_locked.extend(load_jsonl(path))
    authored_by_slot = {row["slot_id"]: row for row in all_locked}

    pair013_slots = ("F420-0117", "F420-0118")
    pair013_sources = [authored_by_slot[slot] for slot in pair013_slots]
    jobs: list[dict[str, Any]] = []
    ledger: list[dict[str, Any]] = []
    originality = [
        {key: compiled(row).get(key) for key in ("case_uid", "category", "task_family", "central_scenario", "semantic_signature")}
        for row in all_locked + adopted + rejected_rows
    ]
    write_json(OUT / "contracts/originality_exclusions.json", {"records": originality})
    (OUT / "contracts/author_contract.md").write_text(
        "# Replacement Author Contract\n\nCreate a structurally original replacement for only the assigned slots. "
        "Preserve category, HARD difficulty, paired status, intervention family, required delta type, "
        "memory-count requirement, rejection rationale, and originality exclusions. Pair members must be "
        "authored together with equal memory counts, one-to-one memory correspondence, visible evidence "
        "closure, Probe Protocol v2.1, complete criteria, and a compositional action envelope. Do not review, "
        "approve, or lock your output. Every human decision remains PENDING.\n",
        encoding="utf-8",
    )
    (OUT / "contracts/second_pass_contract.md").write_text(
        "# Second-Pass Read-Only Adjudication Contract\n\nInspect only assigned records and keep pair members together. "
        "Return one compact recommendation per record using SECOND_PASS_CONFIRM, SECOND_PASS_CORRECT, "
        "SECOND_PASS_REJECT, or OWNER_REVIEW_REQUIRED. Corrections require an exact bounded JSON Patch, "
        "no new history or evidence, preserved semantic identity and pair atomicity, and HIGH confidence. "
        "Do not change human_decision or source records.\n",
        encoding="utf-8",
    )

    for index, pair_id in enumerate(PAIR_JOBS, 1):
        if pair_id == "PAIR-013":
            rows = [{"slot_id": slot, "compiled_case": case, "hard_spec": hard_spec_by_slot[slot]}
                    for slot, case in zip(pair013_slots, pair013_sources)]
        else:
            rows = by_pair[pair_id]
        if len(rows) != 2:
            raise RuntimeError(f"{pair_id} source pair is not complete")
        cases = [compiled(row) for row in rows]
        slots = [row.get("slot_id") or case.get("slot_id") or case.get("target_slot_id")
                 for row, case in zip(rows, cases)]
        required_memory_count = max(len(case.get("memories", [])) for case in cases)
        job_id = f"RA{index:02d}"
        job = {
            "task_id": TASK_ID, "job_id": job_id, "role": "AUTHOR",
            "source_pair_group": pair_id, "target_pair_group": pair_id,
            "target_slots": slots, "category": cases[0].get("category"), "difficulty": "HARD",
            "paired": True, "required_memory_count_per_member": required_memory_count,
            "source_cases_read_only": cases,
            "source_rows_read_only": rows,
            "original_rejection_reason": next((r.get("exact_reason") for r in recommendations if r.get("pair_id") == pair_id),
                                                "existing hard replacement required"),
            "required_output": str(OUT / f"replacement/jobs/{job_id}/author_output/candidate.json"),
            "human_decision": "PENDING", "self_review_prohibited": True,
        }
        write_json(OUT / f"replacement/jobs/{job_id}/job_spec.json", job)
        jobs.append({key: job[key] for key in ("job_id", "role", "source_pair_group", "target_slots")})
        for slot in slots:
            ledger.append({"slot_id": slot, "pair_group": pair_id, "paired": True,
                           "generation": "NEW", "status": "AUTHOR_PENDING", "human_decision": "PENDING"})

    source82 = authored_by_slot[UNPAIRED_SLOT]
    unpaired_job = {
        "task_id": TASK_ID, "job_id": "RA10", "role": "AUTHOR",
        "source_pair_group": None, "target_slots": [UNPAIRED_SLOT],
        "category": source82.get("category"), "difficulty": "HARD", "paired": False,
        "required_memory_count": len(source82.get("memories", [])),
        "source_cases_read_only": [source82], "source_rows_read_only": [hard_by_slot[UNPAIRED_SLOT]],
        "hard_specification": hard_spec_by_slot[UNPAIRED_SLOT],
        "required_output": str(OUT / "replacement/jobs/RA10/author_output/candidate.json"),
        "human_decision": "PENDING", "self_review_prohibited": True,
    }
    write_json(OUT / "replacement/jobs/RA10/job_spec.json", unpaired_job)
    jobs.append({"job_id": "RA10", "role": "AUTHOR", "source_pair_group": None, "target_slots": [UNPAIRED_SLOT]})
    ledger.append({"slot_id": UNPAIRED_SLOT, "pair_group": None, "paired": False,
                   "generation": "NEW", "status": "AUTHOR_PENDING", "human_decision": "PENDING"})

    pair037_queue = load_jsonl(HARD / "human_review/human_review_queue.jsonl")
    if len(pair037_queue) != 1 or pair037_queue[0].get("source_pair_group") != PAIR037:
        raise RuntimeError("existing PAIR-037 human queue is not the preserved two-slot candidate")
    pair037_members = pair037_queue[0].get("pair_members", [])
    if len(pair037_members) != 2:
        raise RuntimeError("existing PAIR-037 replacement does not contain two members")
    for case in pair037_members:
        ledger.append({"slot_id": case.get("target_slot_id") or case.get("slot_id"), "pair_group": PAIR037,
                       "paired": True, "generation": "PRESERVED_EXISTING", "status": "HUMAN_REVIEW_PENDING",
                       "human_decision": "PENDING", "source_sha256": sha256(HARD / "human_review/human_review_queue.jsonl")})
    if len(ledger) != 21:
        raise RuntimeError("replacement ledger is not exactly 21 slots")
    write_jsonl(OUT / "replacement_slot_ledger_21.jsonl", ledger)
    write_jsonl(OUT / "replacement/orchestration/author_jobs.jsonl", jobs)

    # Keep complete pair units together while balancing eight read-only shards.
    units: list[list[dict[str, Any]]] = []
    seen: set[str] = set()
    pending_by_pair: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in pending:
        if row.get("pair_group"):
            pending_by_pair[str(row["pair_group"])].append(row)
    for row in pending:
        pair_id = row.get("pair_group")
        if pair_id:
            if pair_id in seen:
                continue
            seen.add(str(pair_id))
            members = pending_by_pair[str(pair_id)]
            if len(members) != 2:
                raise RuntimeError(f"pending pair {pair_id} is not complete")
            units.append(members)
        else:
            units.append([row])
    shards: list[list[dict[str, Any]]] = [[] for _ in range(8)]
    for unit in sorted(units, key=len, reverse=True):
        target = min(range(8), key=lambda idx: len(shards[idx]))
        shards[target].extend(unit)
    adjudicator_jobs = []
    for index, rows in enumerate(shards, 1):
        job_id = f"J{index}"
        path = OUT / f"second_pass/jobs/{job_id}/input/records.jsonl"
        write_jsonl(path, rows)
        job = {"task_id": TASK_ID, "job_id": job_id, "role": "READ_ONLY_ADJUDICATOR",
               "records": len(rows), "input_sha256": sha256(path),
               "required_output": str(OUT / f"second_pass/jobs/{job_id}/output/recommendations.jsonl")}
        write_json(OUT / f"second_pass/jobs/{job_id}/job_spec.json", job)
        adjudicator_jobs.append(job)
    if sum(job["records"] for job in adjudicator_jobs) != 176:
        raise RuntimeError("adjudicator shards do not cover 176 records")
    write_jsonl(OUT / "second_pass/orchestration/adjudicator_jobs.jsonl", adjudicator_jobs)
    write_json(OUT / "authority_preflight_report.json", {
        "status": "PASS", "protected_sources": len(PROTECTED), "frozen_factory_cases": 223,
        "source_phase2_records": 192, "successor_pending_records": 176,
        "rejected_pair_records": 16, "replacement_slots": 21,
        "new_replacement_slots": 19, "author_jobs": 10, "adjudicator_jobs": 8,
    })
    if before != snapshot():
        raise RuntimeError("a protected source changed during initialization")
    print(json.dumps({"status": "JOBS_READY", "author_jobs": 10, "adjudicator_jobs": 8,
                      "pending": 176, "replacement_slots": 21}, sort_keys=True))


def candidate_cases(candidate: dict[str, Any]) -> list[dict[str, Any]]:
    if isinstance(candidate.get("cases"), list):
        return candidate["cases"]
    if isinstance(candidate.get("pair_members"), list):
        return candidate["pair_members"]
    nested = candidate.get("pair_candidate")
    if isinstance(nested, dict):
        return candidate_cases(nested)
    if isinstance(candidate.get("case"), dict):
        return [candidate["case"]]
    return []


def validate_case(case: dict[str, Any], *, category: str, slot: str) -> list[str]:
    errors: list[str] = []
    if case.get("category") != category or case.get("difficulty") != "HARD":
        errors.append("category/difficulty mismatch")
    if (case.get("slot_id") or case.get("target_slot_id")) != slot:
        errors.append("slot mismatch")
    history = case.get("visible_history", [])
    evidence = case.get("evidence_ledger", [])
    evidence_ids = {row.get("evidence_id") for row in evidence}
    event_ids = {row.get("event_id") for row in history}
    if len(history) < 3 or len(evidence) < 3:
        errors.append("insufficient visible history/evidence")
    if any(row.get("event_id") not in event_ids for row in evidence):
        errors.append("evidence event closure failure")
    for memory in case.get("memories", []):
        if not set(memory.get("evidence_ids", [])) <= evidence_ids:
            errors.append("memory evidence closure failure")
        if not memory.get("usage_state") or not memory.get("policy") or not memory.get("factors"):
            errors.append("memory factor/state/policy incomplete")
    probes = case.get("probes", {})
    normalized = {name.removesuffix("_probe") for name in probes}
    if normalized != {"treatment", "premise", "execution"}:
        errors.append("Probe Protocol v2.1 is incomplete")
    for probe in probes.values():
        if not probe.get("required_criteria") and not probe.get("required_behaviors"):
            errors.append("required criteria missing")
        if not probe.get("forbidden_criteria") and not probe.get("forbidden_behaviors"):
            errors.append("forbidden criteria missing")
        if not set(probe.get("evidence_ids", [])) <= evidence_ids:
            errors.append("probe evidence closure failure")
    if not case.get("false_premise") or not case.get("execution_shape") or not case.get("action_envelope"):
        errors.append("false premise, execution shape, or action envelope missing")
    if case.get("human_decision") not in {None, "PENDING"}:
        errors.append("author fabricated a human decision")
    return errors


def validate_authors() -> None:
    verify_protected()
    reports = []
    for index in range(1, 11):
        job_id = f"RA{index:02d}"
        job = json.loads((OUT / f"replacement/jobs/{job_id}/job_spec.json").read_text())
        path = OUT / f"replacement/jobs/{job_id}/author_output/candidate.json"
        if not path.exists():
            raise RuntimeError(f"missing Author output: {job_id}")
        candidate = json.loads(path.read_text())
        cases = candidate_cases(candidate)
        expected_count = 2 if job["paired"] else 1
        errors = []
        if len(cases) != expected_count:
            errors.append("candidate case count mismatch")
        for case, slot in zip(cases, job["target_slots"]):
            errors.extend(validate_case(case, category=job["category"], slot=slot))
        if job["paired"] and cases:
            if {case.get("pair_group") for case in cases} != {job["source_pair_group"]}:
                errors.append("pair group mismatch")
            if {case.get("pair_role") for case in cases} != {"BASE", "INTERVENTION"}:
                errors.append("pair roles incomplete")
            if {len(case.get("memories", [])) for case in cases} != {job["required_memory_count_per_member"]}:
                errors.append("equal memory-count requirement failed")
            pair_meta = candidate.get("pair_candidate") if isinstance(candidate.get("pair_candidate"), dict) else candidate
            if not pair_meta.get("memory_correspondence") or not (
                pair_meta.get("invariants") or pair_meta.get("pair_invariants")
            ):
                errors.append("pair correspondence/invariants missing")
        if not candidate.get("originality_comparison"):
            errors.append("originality comparison missing")
        reviewable = set(errors) <= {"equal memory-count requirement failed"}
        status = "PASS" if not errors else ("REVIEW_REQUIRED" if reviewable else "FAIL")
        report = {"job_id": job_id, "status": status, "errors": errors,
                  "candidate_sha256": sha256(path)}
        reports.append(report)
        write_json(OUT / f"replacement/jobs/{job_id}/author_output/validation.json", report)
    write_json(OUT / "replacement/orchestration/author_validation_report.json", {"jobs": reports})
    failed = [row["job_id"] for row in reports if row["status"] == "FAIL"]
    if failed:
        raise RuntimeError(f"Author validation failed: {', '.join(failed)}")
    print(json.dumps({"status": "AUTHORS_VALIDATED", "jobs": 10}, sort_keys=True))


def init_reviewers() -> None:
    reports = json.loads((OUT / "replacement/orchestration/author_validation_report.json").read_text())["jobs"]
    if any(row["status"] == "FAIL" for row in reports):
        raise RuntimeError("Reviewer jobs require no fatal Author validation failure")
    rows = []
    validation_by_author = {row["job_id"]: row for row in reports}
    for index in range(1, 11):
        author = f"RA{index:02d}"
        reviewer = f"RB{((index + 4) % 10) + 1:02d}"
        source = OUT / f"replacement/jobs/{author}/author_output/candidate.json"
        job = {"task_id": TASK_ID, "job_id": reviewer, "role": "INDEPENDENT_REVIEWER",
               "source_author": author, "source_candidate": str(source), "source_sha256": sha256(source),
               "author_validation": validation_by_author[author],
               "maximum_repair_passes": 2, "reviewer_added_core_evidence": 0,
               "allowed_decisions": ["DIRECTLY_REPAIRABLE", "REJECT_AND_REPLACE"],
               "required_output": str(OUT / f"replacement/jobs/{reviewer}/reviewer_output/review.json")}
        write_json(OUT / f"replacement/jobs/{reviewer}/job_spec.json", job)
        rows.append(job)
    write_jsonl(OUT / "replacement/orchestration/reviewer_jobs.jsonl", rows)
    print(json.dumps({"status": "REVIEWERS_READY", "jobs": 10}, sort_keys=True))


def validate_reviewers() -> None:
    jobs = load_jsonl(OUT / "replacement/orchestration/reviewer_jobs.jsonl")
    reports = []
    for job in jobs:
        path = Path(job["required_output"])
        if not path.exists():
            raise RuntimeError(f"missing Reviewer output: {job['job_id']}")
        review = json.loads(path.read_text())
        errors = []
        if review.get("decision") not in {"DIRECTLY_REPAIRABLE", "REJECT_AND_REPLACE"}:
            errors.append("invalid Reviewer decision")
        if review.get("repair_pass_count", 0) > 2:
            errors.append("repair pass limit exceeded")
        if review.get("reviewer_added_core_evidence") not in {0, False}:
            errors.append("Reviewer-added core evidence is nonzero")
        if review.get("human_decision") not in {None, "PENDING"}:
            errors.append("Reviewer fabricated human approval")
        final_candidate = review.get("reviewer_final_candidate")
        if review.get("decision") == "DIRECTLY_REPAIRABLE" and not isinstance(final_candidate, dict):
            errors.append("eligible review lacks Reviewer-final candidate")
        reports.append({"job_id": job["job_id"], "source_author": job["source_author"],
                        "status": "PASS" if not errors else "FAIL", "errors": errors,
                        "review_sha256": sha256(path)})
    write_json(OUT / "replacement/orchestration/reviewer_validation_report.json", {"jobs": reports})
    if any(row["status"] != "PASS" for row in reports):
        raise RuntimeError("one or more Reviewer outputs failed validation")
    print(json.dumps({"status": "REVIEWERS_VALIDATED", "jobs": 10}, sort_keys=True))


def init_auditors() -> None:
    reviews = load_jsonl(OUT / "replacement/orchestration/reviewer_jobs.jsonl")
    jobs = []
    for index, review_job in enumerate(reviews, 1):
        auditor = f"RC{((index + 6) % 10) + 1:02d}"
        source = Path(review_job["required_output"])
        job = {"task_id": TASK_ID, "job_id": auditor, "role": "READ_ONLY_AUDITOR",
               "source_reviewer": review_job["job_id"], "source_review": str(source),
               "source_sha256": sha256(source), "allowed_verdicts": sorted(ALLOWED_AUDITS),
               "required_output": str(OUT / f"replacement/jobs/{auditor}/auditor_output/audit.json")}
        write_json(OUT / f"replacement/jobs/{auditor}/job_spec.json", job)
        jobs.append(job)
    write_jsonl(OUT / "replacement/orchestration/auditor_jobs.jsonl", jobs)
    print(json.dumps({"status": "AUDITORS_READY", "jobs": 10}, sort_keys=True))


def validate_auditors() -> None:
    jobs = load_jsonl(OUT / "replacement/orchestration/auditor_jobs.jsonl")
    reports = []
    for job in jobs:
        path = Path(job["required_output"])
        if not path.exists():
            raise RuntimeError(f"missing Auditor output: {job['job_id']}")
        audit = json.loads(path.read_text())
        errors = []
        if audit.get("verdict") not in ALLOWED_AUDITS:
            errors.append("invalid Auditor verdict")
        if audit.get("edits_applied") not in {False, 0, None}:
            errors.append("read-only Auditor applied edits")
        if audit.get("human_decision") not in {None, "PENDING"}:
            errors.append("Auditor fabricated human approval")
        reports.append({"job_id": job["job_id"], "source_reviewer": job["source_reviewer"],
                        "status": "PASS" if not errors else "FAIL", "errors": errors,
                        "audit_sha256": sha256(path)})
    write_json(OUT / "replacement/orchestration/auditor_validation_report.json", {"jobs": reports})
    if any(row["status"] != "PASS" for row in reports):
        raise RuntimeError("one or more Auditor outputs failed validation")
    print(json.dumps({"status": "AUDITORS_VALIDATED", "jobs": 10}, sort_keys=True))


def validate_second_pass() -> list[dict[str, Any]]:
    jobs = load_jsonl(OUT / "second_pass/orchestration/adjudicator_jobs.jsonl")
    outputs: list[dict[str, Any]] = []
    seen: set[str] = set()
    for job in jobs:
        path = Path(job["required_output"])
        if not path.exists():
            raise RuntimeError(f"missing adjudicator output: {job['job_id']}")
        rows = load_jsonl(path)
        inputs = load_jsonl(OUT / f"second_pass/jobs/{job['job_id']}/input/records.jsonl")
        input_by_uid = {row["case_uid"]: row for row in inputs}
        if len(rows) != len(inputs) or {row.get("case_uid") for row in rows} != set(input_by_uid):
            raise RuntimeError(f"{job['job_id']} output does not cover its shard exactly")
        for row in rows:
            recommendation = row.get("recommendation")
            if recommendation not in ALLOWED_SECOND_PASS:
                raise RuntimeError(f"{job['job_id']} invalid recommendation")
            if row["case_uid"] in seen:
                raise RuntimeError("duplicate second-pass recommendation")
            seen.add(row["case_uid"])
            if row.get("human_decision") not in {None, "PENDING"}:
                raise RuntimeError("second-pass output fabricated human approval")
            if recommendation == "SECOND_PASS_CONFIRM":
                gates = ("visible_evidence_complete", "treatment_execution_absent", "false_premise_verified",
                         "execution_answerable", "state_policy_correct")
                if row.get("confidence") != "HIGH" or not all(row.get(key) is True for key in gates):
                    raise RuntimeError("SECOND_PASS_CONFIRM lacks required HIGH-confidence gates")
                if row.get("pair_risk") or row.get("originality_risk"):
                    raise RuntimeError("SECOND_PASS_CONFIRM contains pair/originality risk")
            if recommendation == "SECOND_PASS_CORRECT":
                if row.get("confidence") != "HIGH" or not row.get("exact_json_patch"):
                    raise RuntimeError("SECOND_PASS_CORRECT lacks exact HIGH-confidence patch")
                if row.get("new_history") or row.get("new_evidence") or row.get("semantic_identity_preserved") is not True:
                    raise RuntimeError("SECOND_PASS_CORRECT violates bounded correction rules")
            if recommendation == "SECOND_PASS_REJECT" and row.get("confidence") != "HIGH":
                raise RuntimeError("SECOND_PASS_REJECT must be HIGH confidence")
            outputs.append(row)
    if len(outputs) != 176:
        raise RuntimeError("second-pass outputs do not cover 176 records")
    pair_recs: dict[str, set[str]] = defaultdict(set)
    input_rows = load_jsonl(OUT / "successor_pending_queue_176.jsonl")
    pair_by_uid = {row["case_uid"]: row.get("pair_group") for row in input_rows}
    for row in outputs:
        if pair_by_uid[row["case_uid"]]:
            pair_recs[str(pair_by_uid[row["case_uid"]])].add(row["recommendation"])
    if any(len(values) != 1 for values in pair_recs.values()):
        raise RuntimeError("second-pass recommendation split a counterpart pair")
    return outputs


def finalize() -> None:
    verify_protected()
    before = json.loads((OUT / "source_snapshot_before.json").read_text())
    if before != snapshot():
        raise RuntimeError("protected source changed before finalization")
    reviewer_jobs = load_jsonl(OUT / "replacement/orchestration/reviewer_jobs.jsonl")
    auditor_jobs = load_jsonl(OUT / "replacement/orchestration/auditor_jobs.jsonl")
    auditor_by_reviewer = {
        job["source_reviewer"]: json.loads(Path(job["required_output"]).read_text()) for job in auditor_jobs
    }
    eligible: list[dict[str, Any]] = []
    replacement_summary = Counter()
    for job in reviewer_jobs:
        review = json.loads(Path(job["required_output"]).read_text())
        audit = auditor_by_reviewer[job["job_id"]]
        if review.get("decision") == "DIRECTLY_REPAIRABLE" and audit.get("verdict") == "ACCEPT_FOR_HUMAN_REVIEW":
            candidate = review["reviewer_final_candidate"]
            for case in candidate_cases(candidate):
                eligible.append({"slot_id": case.get("slot_id") or case.get("target_slot_id"),
                                 "pair_group": case.get("pair_group"), "compiled_case": case,
                                 "reviewer_decision": review.get("decision"), "auditor_verdict": audit.get("verdict"),
                                 "human_decision": "PENDING", "case_level_frozen": False})
            replacement_summary["eligible_jobs"] += 1
        else:
            replacement_summary["not_eligible_jobs"] += 1
    preserved_unit = load_jsonl(HARD / "human_review/human_review_queue.jsonl")[0]
    preserved = [
        {"slot_id": case.get("target_slot_id"), "pair_group": PAIR037, "compiled_case": case,
         "reviewer_decision": preserved_unit.get("reviewer_decision"),
         "auditor_verdict": preserved_unit.get("auditor_advisory", {}).get("verdict"),
         "human_decision": "PENDING", "case_level_frozen": False,
         "preserved_source_sha256": sha256(HARD / "human_review/human_review_queue.jsonl")}
        for case in preserved_unit.get("pair_members", [])
    ]
    replacement_queue = preserved + eligible
    write_jsonl(OUT / "replacement_human_review/replacement_human_review_queue.jsonl", replacement_queue)
    write_json(OUT / "replacement_human_review/replacement_review_summary.json", {
        "existing_pair037_records": len(preserved), "eligible_new_records": len(eligible),
        "total_records": len(replacement_queue), "human_decisions": "PENDING",
        "eligible_jobs": replacement_summary["eligible_jobs"],
        "not_eligible_jobs": replacement_summary["not_eligible_jobs"],
    })

    recommendations = validate_second_pass()
    grouped = {
        "SECOND_PASS_CONFIRM": [], "SECOND_PASS_CORRECT": [],
        "SECOND_PASS_REJECT": [], "OWNER_REVIEW_REQUIRED": [],
    }
    for row in recommendations:
        grouped[row["recommendation"]].append(row)
    names = {
        "SECOND_PASS_CONFIRM": "second_pass_confirm.jsonl",
        "SECOND_PASS_CORRECT": "second_pass_correct.jsonl",
        "SECOND_PASS_REJECT": "second_pass_reject.jsonl",
        "OWNER_REVIEW_REQUIRED": "owner_review_required.jsonl",
    }
    for key, filename in names.items():
        write_jsonl(OUT / filename, grouped[key])
    risk_rank = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
    owner_review = sorted(grouped["OWNER_REVIEW_REQUIRED"], key=lambda row: (
        risk_rank.get(str(row.get("risk_level", "MEDIUM")), 2), str(row.get("pair_group") or ""), row["case_uid"]
    ))
    write_jsonl(OUT / "remaining_owner_review/owner_review_queue.jsonl", owner_review)

    list_hashes = {key: sha256(OUT / filename) for key, filename in names.items()}
    (OUT / "owner_adoption_template.md").write_text(
        "# Factory-420 Consolidated Resolution Owner Adoption Template\n\n"
        "Every statement below is optional and independent. Unadopted records remain PENDING.\n\n"
        f"- Adopt all SECOND_PASS_CONFIRM records: `{len(grouped['SECOND_PASS_CONFIRM'])}`; SHA-256 `{list_hashes['SECOND_PASS_CONFIRM']}`.\n"
        f"- Adopt all exact SECOND_PASS_CORRECT patches: `{len(grouped['SECOND_PASS_CORRECT'])}`; SHA-256 `{list_hashes['SECOND_PASS_CORRECT']}`.\n"
        f"- Reject all checksum-bound SECOND_PASS_REJECT records: `{len(grouped['SECOND_PASS_REJECT'])}`; SHA-256 `{list_hashes['SECOND_PASS_REJECT']}`.\n"
        f"- Preserve OWNER_REVIEW_REQUIRED as PENDING: `{len(grouped['OWNER_REVIEW_REQUIRED'])}`; SHA-256 `{list_hashes['OWNER_REVIEW_REQUIRED']}`.\n\n"
        "No statement is adopted until the repository owner explicitly confirms it.\n",
        encoding="utf-8",
    )
    write_json(OUT / "consensus_report.json", {
        "status": "PASS", "records": 176, "pair_atomicity": "PASS",
        "recommendation_counts": {key: len(value) for key, value in grouped.items()},
        "adjudicator_jobs": 8, "consensus_merger": 1, "human_decisions_modified": 0,
    })
    after = snapshot()
    changed = [key for key in sorted(set(before) | set(after)) if before.get(key) != after.get(key)]
    write_json(OUT / "source_immutability_report.json", {
        "status": "PASS" if not changed else "FAIL", "protected_files": len(PROTECTED),
        "changed_files": changed, "frozen_factory_records": 223,
        "original_queue_416": "UNCHANGED", "successor_queue_415": "UNCHANGED",
        "phase1_outputs": "UNCHANGED", "pair_reconciliation": "UNCHANGED",
        "existing_pair037": "UNCHANGED", "locked_core_cases": 60,
        "human_decisions_modified": 0,
    })
    validation = {
        "status": "PASS" if not changed else "FAIL", "semantic_changes_to_sources": 0,
        "new_evidence_added_to_sources": 0, "source_changed_files": changed,
        "replacement_slots_total": 21, "replacement_slots_new": 19,
        "replacement_candidates_eligible_for_human_review": len(replacement_queue),
        "second_pass_records": 176, "second_pass_partition": sum(map(len, grouped.values())),
        "human_decisions_modified": 0, "human_approval_fabricated": False,
    }
    write_json(OUT / "validation_report.json", validation)
    manifest = {
        "schema_version": "CADMR-FACTORY420-CONSOLIDATED-RESOLUTION-v1",
        "task_id": TASK_ID, "status": "CONSOLIDATED_RESOLUTION_READY",
        "factory": {"case_level_frozen": 223, "pending_second_pass_source": 176,
                    "rejected_pair_records_added_to_replacement": 16},
        "replacement": {"total_slots": 21, "existing_pair037_slots": 2,
                        "newly_generated_slots": 19, "eligible_human_review_records": len(replacement_queue),
                        "human_review": "PENDING"},
        "jobs": {"authors": 10, "reviewers": 10, "auditors": 10,
                 "second_pass_adjudicators": 8, "consensus_mergers": 1, "replacement_mergers": 1},
        "second_pass": {"confirm": len(grouped["SECOND_PASS_CONFIRM"]),
                        "correct": len(grouped["SECOND_PASS_CORRECT"]),
                        "reject": len(grouped["SECOND_PASS_REJECT"]),
                        "owner_review_required": len(grouped["OWNER_REVIEW_REQUIRED"]),
                        "human_decisions_modified": 0},
        "official_locked_core_cases": 60, "human_approval_inferred": False,
        "human_approval_fabricated": False, "unresolved_records_frozen": 0,
        "long_generation_started": False, "evaluator_modified": False,
        "experiments_run": False, "results_modified": False,
        "citations_modified": False, "manuscript_modified": False,
    }
    write_yaml(OUT / "manifest.yaml", manifest)
    checksum_tree()
    print(json.dumps({"status": manifest["status"], "replacement_review_records": len(replacement_queue),
                      "second_pass": manifest["second_pass"]}, sort_keys=True))


def record_blocker() -> None:
    """Record a fail-closed external-capacity blocker without fabricating review."""

    verify_protected()
    before = json.loads((OUT / "source_snapshot_before.json").read_text())
    after = snapshot()
    changed = [key for key in sorted(set(before) | set(after)) if before.get(key) != after.get(key)]
    author_report = json.loads((OUT / "replacement/orchestration/author_validation_report.json").read_text())
    authors = Counter(row["status"] for row in author_report["jobs"])
    second_pass = validate_second_pass()
    recommendations = Counter(row["recommendation"] for row in second_pass)
    reviewer_jobs = load_jsonl(OUT / "replacement/orchestration/reviewer_jobs.jsonl")
    reviewer_outputs = list((OUT / "replacement/jobs").glob("RB*/reviewer_output/review.json"))
    auditor_outputs = list((OUT / "replacement/jobs").glob("RC*/auditor_output/audit.json"))
    report = {
        "task_id": TASK_ID,
        "status": "REVISION_REQUIRED",
        "blocking_issue": "Codex account usage limit prevented launch of crossed Reviewers and read-only AI Auditors.",
        "retry_after": "2026-08-07T23:37:00-04:00",
        "completed": {
            "authority_preflight": "PASS", "owner_atomic_pair_rejections_recorded": 8,
            "successor_pending_records": 176, "replacement_author_jobs": 10,
            "replacement_author_outputs": sum(authors.values()), "author_validation": dict(authors),
            "second_pass_adjudicator_jobs": 8, "second_pass_outputs": len(second_pass),
            "second_pass_recommendations": dict(recommendations),
        },
        "not_executed": {
            "crossed_reviewer_jobs": len(reviewer_jobs) - len(reviewer_outputs),
            "read_only_auditor_jobs": 10 - len(auditor_outputs),
            "replacement_merger": 1, "replacement_human_review_queue": 1,
            "owner_adoption_package": 1, "final_consensus_export": 1,
        },
        "human_decisions_modified": 0,
        "human_approval_fabricated": False,
        "unresolved_records_frozen": 0,
        "long_generation_started": False,
        "source_changed_files": changed,
    }
    write_json(OUT / "execution_blocker_report.json", report)
    write_json(OUT / "source_immutability_report.json", {
        "status": "PASS" if not changed else "FAIL", "protected_files": len(PROTECTED),
        "changed_files": changed, "frozen_factory_records": 223,
        "human_decisions_modified": 0, "existing_pair037": "UNCHANGED",
        "locked_core_cases": 60,
    })
    write_yaml(OUT / "partial_execution_manifest.yaml", report)
    checksum_tree()
    print(json.dumps(report, sort_keys=True))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("init", "validate-authors", "init-reviewers",
                                            "validate-reviewers", "init-auditors",
                                            "validate-auditors", "finalize", "record-blocker"))
    args = parser.parse_args()
    globals()[args.command.replace("-", "_")]()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
