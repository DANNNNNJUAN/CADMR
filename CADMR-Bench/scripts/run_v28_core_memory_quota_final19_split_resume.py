#!/usr/bin/env python3
"""Run the owner-authorized failure-isolated FINAL19 split resume."""

from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import subprocess
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Iterable

import yaml


ROOT = Path(__file__).resolve().parents[2]
RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate"
SOURCE = RELEASE / "memory_quota_reauthor166"
OUTPUT = RELEASE / "memory_quota_final19"
PATCH_ROOT = OUTPUT / "patch_authority_draft"
BRANCH_C = OUTPUT / "blocker_successor_factory"
FINAL_REVIEW = OUTPUT / "final_human_review"
TASK_ID = "BENCH-V28-CORE-PROD-MEMORY-QUOTA-FINAL19-SPLIT-RESUME"
CODEX = Path("/Applications/ChatGPT.app/Contents/Resources/codex")
CORE12 = RELEASE / "production_batches/core_prod_batch_001_12/locked/core_prod_batch_001_12_final.jsonl"
CORE48 = RELEASE / "production_waves/core_prod_wave_002_48/locked/wave_002_final_48.jsonl"

EXPECTED_HASHES = {
    "manifest.yaml": "e9655e6cba4e78c88bf9262a1f302a73c07a8911dc216a83f91c8b526de1cb08",
    "SHA256SUMS.txt": "b46dc201569a7f1122c092fe768e920a80e6e69cc30bb21d1f4a0526c40d1be0",
    "ai_adoption_assist/bulk_confirm_eligible.jsonl": "32a877caf557a7a07a56c0f2086cb1b44a748fe621bc91be43a4954c6e6137ee",
    "ai_adoption_assist/bulk_correct_eligible.jsonl": "18b65bdefa36fd50aedb34388c82c7fe62bc83f592b6506aa1581768ce2f975e",
    "ai_adoption_assist/manual_review_required.jsonl": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
    "ai_adoption_assist/recommend_reject.jsonl": "72140f3bf17b43b202323e362dca3c21715fae8f76327a1f1d134484e9d0bf29",
    "compiler/reviewer_final_successors.jsonl": "58f769c2438718a3f4752cfc23391b750d0522972343fbed02967fb9c4af0f9a",
    "blockers/final_blockers.jsonl": "87b4185d69626b4ea98548f65d326892dfd3037e739110df6b6a81b3a5454520",
}
ALLOWED_REVIEW = {"DIRECTLY_REPAIRABLE", "REJECT_AND_REPLACE"}
ALLOWED_AUDIT = {
    "ACCEPT_FOR_HUMAN_REVIEW", "CORRECTION_REQUIRED", "REJECT_AND_REPLACE",
    "REVIEWER_IDENTITY_OVERREACH",
}


def load_reauthor_module() -> Any:
    path = ROOT / "CADMR-Bench/scripts/run_v28_core_memory_quota_reauthor166.py"
    spec = importlib.util.spec_from_file_location("mq_reauthor166", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load Reauthor166 orchestration")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


R = load_reauthor_module()


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stable_hash(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    ).hexdigest()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def write_yaml(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(value, sort_keys=False, width=100), encoding="utf-8")


def source_snapshot() -> dict[str, str]:
    return {
        str(path.relative_to(ROOT)): sha256(path)
        for path in sorted(SOURCE.rglob("*")) if path.is_file()
    }


def verify_inputs() -> dict[str, Any]:
    declared: dict[str, str] = {}
    for line in (SOURCE / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        declared[name] = digest
    actual = {
        str(path.relative_to(SOURCE)) for path in SOURCE.rglob("*")
        if path.is_file() and path.name != "SHA256SUMS.txt"
    }
    bad = [name for name, digest in declared.items() if sha256(SOURCE / name) != digest]
    authority_bad = [name for name, digest in EXPECTED_HASHES.items() if sha256(SOURCE / name) != digest]
    if set(declared) != actual or bad or authority_bad:
        raise RuntimeError(f"Reauthor166 checksum failure: inventory={set(declared)==actual}, bad={bad}, authority={authority_bad}")
    manifest = yaml.safe_load((SOURCE / "manifest.yaml").read_text(encoding="utf-8"))
    if manifest["reauthoring"] != {
        "required_slots": 166, "eligible_successors": 152,
        "final_blockers": 14, "human_review": "PENDING",
    }:
        raise RuntimeError("Reauthor166 manifest authority mismatch")
    lists = {
        name: load_jsonl(SOURCE / f"ai_adoption_assist/{name}.jsonl")
        for name in ("bulk_confirm_eligible", "bulk_correct_eligible", "recommend_reject", "manual_review_required")
    }
    counts = {name: len(rows) for name, rows in lists.items()}
    if counts != {
        "bulk_confirm_eligible": 127, "bulk_correct_eligible": 20,
        "recommend_reject": 5, "manual_review_required": 0,
    }:
        raise RuntimeError(f"recommendation counts mismatch: {counts}")
    successors = {row["slot_id"]: row for row in load_jsonl(SOURCE / "compiler/reviewer_final_successors.jsonl")}
    listed = []
    for rows in lists.values():
        for row in rows:
            listed.append(row["slot_id"])
            if stable_hash(successors[row["slot_id"]]) != row["candidate_sha256"]:
                raise RuntimeError(f"candidate hash mismatch: {row['slot_id']}")
    if len(listed) != 152 or len(set(listed)) != 152:
        raise RuntimeError("recommendation lists do not partition 152 records")
    blockers = load_jsonl(SOURCE / "blockers/final_blockers.jsonl")
    slots = [slot for row in blockers for slot in row["target_slots"]]
    ledger = {row["slot_id"]: row for row in load_jsonl(SOURCE / "slot_ledger/successor_slots_166.jsonl")}
    if len(blockers) != 12 or len(slots) != 14 or Counter(ledger[s]["target_memory_count"] for s in slots) != Counter({2: 10, 3: 4}):
        raise RuntimeError("final blocker composition mismatch")
    return {
        "status": "PASS", "checksum_files": len(declared), "lists": lists,
        "successors": successors, "blockers": blockers, "ledger": ledger,
        "source_hashes": EXPECTED_HASHES,
    }


def validate_pair_atomic(cases: list[dict[str, Any]]) -> list[str]:
    return R.validate_pair(cases)


def branch_a(authority: dict[str, Any]) -> dict[str, Any]:
    lists, successors, ledger = authority["lists"], authority["successors"], authority["ledger"]
    reviews = {row["unit_id"]: row for row in load_jsonl(SOURCE / "compiler/reviewer_records.jsonl")}
    audits = {row["slot_id"]: row for row in load_jsonl(SOURCE / "compiler/auditor_records.jsonl")}
    originality = json.loads((SOURCE / "compiler/originality_report.json").read_text(encoding="utf-8"))
    blocked_originality = {
        slot for cluster in originality.get("duplicate_or_surface_clusters", [])
        for slot in cluster.get("slots", []) if slot in successors
    }
    selected = {row["slot_id"] for row in lists["bulk_confirm_eligible"]}
    by_unit: dict[str, list[str]] = defaultdict(list)
    for slot in selected:
        by_unit[str(ledger[slot].get("pair_group") or slot)].append(slot)
    frozen, exceptions, validations = [], [], []
    for unit_id, slots in sorted(by_unit.items()):
        errors = []
        review = reviews.get(unit_id)
        if review is None or review.get("decision") != "DIRECTLY_REPAIRABLE": errors.append("Reviewer decision is not DIRECTLY_REPAIRABLE")
        if review is None or review.get("reviewer_added_core_evidence") != 0: errors.append("Reviewer-added core evidence is not zero")
        for slot in slots:
            case, spec, audit = successors[slot], ledger[slot], audits.get(slot, {})
            if audit.get("auditor_verdict") != "ACCEPT_FOR_HUMAN_REVIEW": errors.append(f"{slot}: Auditor verdict is not ACCEPT_FOR_HUMAN_REVIEW")
            if len(case.get("memories", [])) != spec["target_memory_count"]: errors.append(f"{slot}: target memory count mismatch")
            if case.get("human_decision") != "PENDING": errors.append(f"{slot}: human decision is not PENDING")
            if slot in blocked_originality: errors.append(f"{slot}: unresolved originality risk")
            errors.extend(f"{slot}: {error}" for error in R.V.validate_case(case))
        if len(slots) == 2:
            errors.extend(validate_pair_atomic([successors[slot] for slot in sorted(slots)]))
        confidence = "HIGH" if not errors else "NOT_HIGH"
        validations.append({
            "unit_id": unit_id, "slots": sorted(slots), "confidence": confidence,
            "confidence_basis": [
                "CHECKSUM_BOUND_BULK_CONFIRM_ELIGIBLE",
                "REVIEWER_DIRECTLY_REPAIRABLE_ZERO_NEW_EVIDENCE",
                "AUDITOR_ACCEPT_FOR_HUMAN_REVIEW",
                "SCHEMA_PAIR_AND_ORIGINALITY_VALIDATION",
            ],
            "errors": sorted(set(errors)),
        })
        if errors:
            exceptions.append({"unit_id": unit_id, "slots": sorted(slots), "human_decision": "PENDING", "errors": sorted(set(errors))})
            continue
        for slot in sorted(slots):
            case = copy.deepcopy(successors[slot])
            case["human_decision"] = "CONFIRM_PROPOSED"
            case["case_status"] = "HUMAN_CONFIRMED_CASE_LEVEL_FROZEN"
            case["production_eligible_after_core_lock"] = True
            case["counts_toward_final_480"] = False
            case["adoption_provenance"] = {
                "task_id": TASK_ID,
                "decision_source": "REPOSITORY_OWNER_CHECKSUM_BOUND_BULK_CONFIRM",
                "bulk_confirm_list_sha256": EXPECTED_HASHES["ai_adoption_assist/bulk_confirm_eligible.jsonl"],
                "source_case_sha256": stable_hash(successors[slot]),
                "semantic_changes": 0,
            }
            frozen.append(case)
    out = OUTPUT / "branch_a"
    write_jsonl(out / "frozen_bulk_confirm_successors.jsonl", frozen)
    write_jsonl(out / "branch_a_adoption_exceptions.jsonl", exceptions)
    write_jsonl(out / "adoption_validation.jsonl", validations)
    write_json(out / "validation_report.json", {
        "status": "COMPLETE" if not exceptions else "PARTIAL",
        "adopted_and_frozen": len(frozen), "adoption_exceptions": sum(len(row["slots"]) for row in exceptions),
        "semantic_changes": 0, "list_sha256": EXPECTED_HASHES["ai_adoption_assist/bulk_confirm_eligible.jsonl"],
    })
    return {"frozen": frozen, "exceptions": exceptions, "status": "COMPLETE" if not exceptions else "PARTIAL"}


def run_codex_jobs(jobs: list[dict[str, Any]], prompts: dict[str, str], label: str, max_workers: int = 6) -> list[dict[str, Any]]:
    if not jobs:
        return []
    if not CODEX.is_file():
        raise RuntimeError("Codex CLI unavailable")
    logs = OUTPUT / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    def execute(job: dict[str, Any]) -> dict[str, Any]:
        job_id = str(job["job_id"])
        log = logs / f"{label}_{job_id}.log"
        completed = subprocess.run(
            [str(CODEX), "-a", "never", "exec", "--ephemeral", "--skip-git-repo-check",
             "-s", "workspace-write", "-C", str(ROOT), prompts[job_id]],
            cwd=ROOT, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            timeout=7200, check=False,
        )
        log.write_text(completed.stdout, encoding="utf-8")
        return {"job_id": job_id, "exit_code": completed.returncode, "log": str(log.relative_to(ROOT))}
    results = []
    with ThreadPoolExecutor(max_workers=min(max_workers, len(jobs))) as pool:
        futures = {pool.submit(execute, job): job for job in jobs}
        for future in as_completed(futures): results.append(future.result())
    return sorted(results, key=lambda row: row["job_id"])


def build_patch_inputs(authority: dict[str, Any]) -> list[dict[str, Any]]:
    successors = authority["successors"]
    audits = {row["slot_id"]: row for row in load_jsonl(SOURCE / "compiler/auditor_records.jsonl")}
    rows = []
    for item in authority["lists"]["bulk_correct_eligible"]:
        slot = item["slot_id"]
        rows.append({
            "slot_id": slot, "case_uid": successors[slot]["case_uid"],
            "source_case_sha256": stable_hash(successors[slot]),
            "recommendation_sha256": stable_hash(audits[slot]),
            "pair_id": item.get("pair_group"), "source_case": successors[slot],
            "auditor_recommendation": audits[slot],
        })
    return rows


def patch_draft_prompt(job: dict[str, Any]) -> str:
    return (
        f"Act exclusively as CADMR FINAL19 Patch Draft Author {job['job_id']}. Read {job['input_path']}. "
        "For every input record, propose exact bounded JSON-Patch authority without applying it. Output one JSON object per slot to "
        f"{job['required_output']}. Each object must contain status PATCH_DRAFT_PROPOSED or PATCH_DRAFT_EXCEPTION, case_uid, "
        "production_slot, pair_id, source_case_sha256, recommendation_sha256, patch_operations, dependent_rebuild_paths, "
        "semantic_identity_preserved, new_history_events=0, new_evidence_items=0, target_memory_count_preserved=true, and exception_reason. "
        "Each operation must contain op, exact JSON-pointer path, old_value for replace/remove, final_value for add/replace, reason, "
        "authority_basis quoting the existing Auditor recommendation and evidence IDs, and dependency_class PRIMARY or MIRROR. "
        "Do not invent final values, add evidence/history/memories, apply edits, or modify any other file. Pair proposals must be atomic."
    )


def pointer_get(document: Any, pointer: str) -> Any:
    current = document
    for part in R.pointer_parts(pointer):
        current = current[int(part)] if isinstance(current, list) else current[part]
    return current


def validate_patch_draft(row: dict[str, Any], source: dict[str, Any], audit: dict[str, Any]) -> list[str]:
    errors = []
    if row.get("source_case_sha256") != stable_hash(source): errors.append("source case hash mismatch")
    if row.get("recommendation_sha256") != stable_hash(audit): errors.append("recommendation hash mismatch")
    if row.get("case_uid") != source.get("case_uid") or row.get("production_slot") != source.get("slot_id"): errors.append("identity mismatch")
    operations = row.get("patch_operations")
    if not isinstance(operations, list) or not operations: errors.append("no exact patch operations")
    for index, operation in enumerate(operations if isinstance(operations, list) else []):
        op, path = operation.get("op"), operation.get("path")
        if op not in {"replace", "add", "remove"}: errors.append(f"operation {index}: invalid op"); continue
        if not isinstance(path, str) or not path.startswith("/"): errors.append(f"operation {index}: invalid path"); continue
        if path.startswith(("/visible_history", "/evidence_ledger")): errors.append(f"operation {index}: protected evidence/history path")
        if path in {"/memories", "/task_family", "/category", "/difficulty", "/pair_group", "/pair_role"}: errors.append(f"operation {index}: protected semantic identity path")
        try:
            current = pointer_get(source, path)
            if op in {"replace", "remove"} and operation.get("old_value") != current: errors.append(f"operation {index}: old value mismatch")
        except Exception:
            if op != "add": errors.append(f"operation {index}: unresolved path")
        if op in {"replace", "add"} and "final_value" not in operation: errors.append(f"operation {index}: missing final value")
        if not operation.get("reason") or not operation.get("authority_basis"): errors.append(f"operation {index}: missing rationale")
        if operation.get("dependency_class") not in {"PRIMARY", "MIRROR"}: errors.append(f"operation {index}: invalid dependency class")
    if row.get("semantic_identity_preserved") is not True: errors.append("semantic identity not preserved")
    if row.get("new_history_events") != 0 or row.get("new_evidence_items") != 0: errors.append("new history or evidence proposed")
    if row.get("target_memory_count_preserved") is not True: errors.append("target memory count not preserved")
    return errors


def validator_prompt(job: dict[str, Any], role: str) -> str:
    focus = "semantic identity, evidence support, behavior, pair invariants, and absence of guessed values" if role == "P1" else "JSON pointers, exact old values, schema validity, mirror dependencies, criterion rebuilds, and pair atomicity"
    return (
        f"Act exclusively as independent read-only CADMR patch validator {role}. Read {job['registry_path']} and {job['source_path']}. "
        f"Validate {focus}. Output one JSONL record per production slot to {job['required_output']} with production_slot, "
        "verdict PATCH_DRAFT_ELIGIBLE_FOR_OWNER_APPROVAL or PATCH_DRAFT_EXCEPTION, findings, edits_applied=false, and human_decision=PENDING. "
        "Do not alter patches, source cases, or any other file."
    )


def branch_b(authority: dict[str, Any]) -> dict[str, Any]:
    inputs = build_patch_inputs(authority)
    source_by_slot = {row["slot_id"]: row["source_case"] for row in inputs}
    audit_by_slot = {
        row["slot_id"]: row["auditor_recommendation"] for row in inputs
    }
    input_dir = PATCH_ROOT / "draft_jobs"
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in inputs:
        grouped[str(row.get("pair_id") or row["slot_id"])].append(row)
    shards = [[] for _ in range(4)]
    for unit_rows in sorted(grouped.values(), key=lambda values: (-len(values), values[0]["slot_id"])):
        target = min(range(4), key=lambda index: (len(shards[index]), index))
        shards[target].extend(unit_rows)
    jobs = []
    for index, rows in enumerate(shards, 1):
        job_id = f"D{index}"
        source = input_dir / job_id / "input.jsonl"
        output = input_dir / job_id / "drafts.jsonl"
        write_jsonl(source, rows)
        jobs.append({"job_id": job_id, "input_path": str(source.relative_to(ROOT)), "required_output": str(output.relative_to(ROOT)), "slots": [row["slot_id"] for row in rows]})
    executions = {row["job_id"]: row for row in run_codex_jobs(jobs, {job["job_id"]: patch_draft_prompt(job) for job in jobs}, "patch_draft")}
    drafts: dict[str, dict[str, Any]] = {}
    generation_exceptions = []
    for job in jobs:
        path = ROOT / job["required_output"]
        if executions[job["job_id"]]["exit_code"] != 0 or not path.is_file():
            generation_exceptions.extend({"production_slot": slot, "status": "PATCH_DRAFT_EXCEPTION", "exception_reason": "draft worker failed"} for slot in job["slots"])
            continue
        try: rows = load_jsonl(path)
        except Exception as exc:
            rows = []
            generation_exceptions.extend({"production_slot": slot, "status": "PATCH_DRAFT_EXCEPTION", "exception_reason": f"invalid draft JSONL: {exc}"} for slot in job["slots"])
        for row in rows: drafts[str(row.get("production_slot"))] = row
        for slot in job["slots"]:
            if slot not in drafts: generation_exceptions.append({"production_slot": slot, "status": "PATCH_DRAFT_EXCEPTION", "exception_reason": "draft missing"})
    normalized, local_exceptions = [], list(generation_exceptions)
    for item in inputs:
        slot = item["slot_id"]
        row = drafts.get(slot)
        if not row: continue
        errors = validate_patch_draft(row, source_by_slot[slot], audit_by_slot[slot])
        if row.get("status") != "PATCH_DRAFT_PROPOSED" or errors:
            local_exceptions.append({"production_slot": slot, "case_uid": item["case_uid"], "pair_id": item["pair_id"], "status": "PATCH_DRAFT_EXCEPTION", "errors": errors, "exception_reason": row.get("exception_reason")})
        else: normalized.append(row)
    # Pair proposals are atomic before independent validation.
    pair_slots: dict[str, set[str]] = defaultdict(set)
    for item in inputs:
        if item["pair_id"]: pair_slots[str(item["pair_id"])].add(item["slot_id"])
    normalized_slots = {row["production_slot"] for row in normalized}
    for pair_id, slots in pair_slots.items():
        if not slots <= normalized_slots:
            normalized = [row for row in normalized if row["production_slot"] not in slots]
            for slot in sorted(slots):
                if not any(row.get("production_slot") == slot for row in local_exceptions):
                    local_exceptions.append({"production_slot": slot, "pair_id": pair_id, "status": "PATCH_DRAFT_EXCEPTION", "exception_reason": "atomic pair draft incomplete"})
    write_jsonl(PATCH_ROOT / "proposed_patch_registry.jsonl", normalized)
    source_path = PATCH_ROOT / "validator_source_cases.jsonl"
    write_jsonl(source_path, inputs)
    validator_jobs = []
    for role in ("P1", "P2"):
        out = PATCH_ROOT / f"validators/{role}/validation.jsonl"
        validator_jobs.append({"job_id": role, "registry_path": str((PATCH_ROOT / 'proposed_patch_registry.jsonl').relative_to(ROOT)), "source_path": str(source_path.relative_to(ROOT)), "required_output": str(out.relative_to(ROOT))})
    val_exec = {row["job_id"]: row for row in run_codex_jobs(validator_jobs, {job["job_id"]: validator_prompt(job, job["job_id"]) for job in validator_jobs}, "patch_validator", max_workers=2)}
    validations: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    validator_failures = []
    for job in validator_jobs:
        path = ROOT / job["required_output"]
        if val_exec[job["job_id"]]["exit_code"] != 0 or not path.is_file(): validator_failures.append(job["job_id"]); continue
        try: rows = load_jsonl(path)
        except Exception: validator_failures.append(job["job_id"]); continue
        for row in rows: validations[str(row.get("production_slot"))][job["job_id"]] = row
    eligible, validation_exceptions = [], []
    for row in normalized:
        slot = row["production_slot"]
        records = validations.get(slot, {})
        if set(records) == {"P1", "P2"} and all(records[r].get("verdict") == "PATCH_DRAFT_ELIGIBLE_FOR_OWNER_APPROVAL" and records[r].get("edits_applied") in {False, 0} for r in records):
            final = copy.deepcopy(row); final["status"] = "PATCH_DRAFT_ELIGIBLE_FOR_OWNER_APPROVAL"; eligible.append(final)
        else:
            validation_exceptions.append({"production_slot": slot, "pair_id": row.get("pair_id"), "status": "PATCH_DRAFT_EXCEPTION", "validator_records": records, "exception_reason": "independent validators did not both approve"})
    # Enforce validator-stage pair atomicity.
    eligible_slots = {row["production_slot"] for row in eligible}
    for pair_id, slots in pair_slots.items():
        if slots & eligible_slots and not slots <= eligible_slots:
            eligible = [row for row in eligible if row["production_slot"] not in slots]
            for slot in sorted(slots): validation_exceptions.append({"production_slot": slot, "pair_id": pair_id, "status": "PATCH_DRAFT_EXCEPTION", "exception_reason": "pair validators did not agree atomically"})
    exceptions_by_slot = {}
    for row in local_exceptions + validation_exceptions: exceptions_by_slot[row["production_slot"]] = row
    eligible_slots = {row["production_slot"] for row in eligible}
    for item in inputs:
        if item["slot_id"] not in eligible_slots and item["slot_id"] not in exceptions_by_slot:
            exceptions_by_slot[item["slot_id"]] = {"production_slot": item["slot_id"], "pair_id": item["pair_id"], "status": "PATCH_DRAFT_EXCEPTION", "exception_reason": "no eligible patch draft"}
    exceptions = [exceptions_by_slot[slot] for slot in sorted(exceptions_by_slot)]
    write_jsonl(PATCH_ROOT / "eligible_patch_records.jsonl", eligible)
    write_jsonl(PATCH_ROOT / "patch_draft_exceptions.jsonl", exceptions)
    write_jsonl(PATCH_ROOT / "pair_atomic_patch_records.jsonl", [row for row in eligible if row.get("pair_id")])
    rebuilds = [{"production_slot": row["production_slot"], "dependent_rebuild_paths": row.get("dependent_rebuild_paths", []), "deterministic_only": True} for row in eligible]
    write_jsonl(PATCH_ROOT / "deterministic_rebuild_plan.jsonl", rebuilds)
    write_json(PATCH_ROOT / "patch_semantic_validation.json", {"validator": "P1", "status": "PASS" if "P1" not in validator_failures else "FAIL", "records": [v.get("P1") for v in validations.values() if v.get("P1")]})
    write_json(PATCH_ROOT / "patch_schema_validation.json", {"validator": "P2", "status": "PASS" if "P2" not in validator_failures else "FAIL", "records": [v.get("P2") for v in validations.values() if v.get("P2")]})
    patch_ops = sum(len(row.get("patch_operations", [])) for row in eligible)
    registry_hash = sha256(PATCH_ROOT / "eligible_patch_records.jsonl")
    write_jsonl(PATCH_ROOT / "human_verification_queue.jsonl", ({"production_slot": item["slot_id"], "pair_id": item["pair_id"], "source_case": item["source_case"], "auditor_recommendation": item["auditor_recommendation"], "patch_draft": next((row for row in eligible if row["production_slot"] == item["slot_id"]), None), "exception": exceptions_by_slot.get(item["slot_id"]), "human_decision": "PENDING"} for item in inputs))
    cards = PATCH_ROOT / "case_reviews"; cards.mkdir(parents=True, exist_ok=True)
    for item in inputs:
        slot = item["slot_id"]; patch = next((row for row in eligible if row["production_slot"] == slot), None)
        (cards / f"{slot}.md").write_text(f"# {slot}\n\n- Pair: `{item['pair_id']}`\n- Source hash: `{item['source_case_sha256']}`\n- Status: `{patch.get('status') if patch else 'PATCH_DRAFT_EXCEPTION'}`\n- Human decision: `PENDING`\n\n## Recommendation\n\n{json.dumps(item['auditor_recommendation'].get('findings', []), indent=2)}\n\n## Proposed Patch\n\n```json\n{json.dumps(patch.get('patch_operations', []) if patch else exceptions_by_slot.get(slot), indent=2)}\n```\n", encoding="utf-8")
    (PATCH_ROOT / "review_index.md").write_text(f"# FINAL19 Patch Draft Review\n\n- Eligible records: `{len(eligible)}`\n- Exceptions: `{len(exceptions)}`\n- Patch operations: `{patch_ops}`\n- Human decisions: all `PENDING`\n", encoding="utf-8")
    (PATCH_ROOT / "owner_patch_adoption_template.md").write_text(f"# Owner Patch Adoption Template\n\nRegistry SHA-256: `{registry_hash}`\n\nEligible records: `{len(eligible)}`  \nPatch operations: `{patch_ops}`  \nPair records: `{sum(bool(row.get('pair_id')) for row in eligible)}`  \nExceptions: `{len(exceptions)}`\n\n> I, the repository owner, approve exactly the FINAL19 patch registry bound to SHA-256 {registry_hash}, containing {len(eligible)} records and {patch_ops} operations. I authorize a separate successor task to apply only those exact operations atomically, while all exceptions remain PENDING.\n\nUnapproved patches remain unapplied.\n", encoding="utf-8")
    branch_status = "COMPLETE" if len(eligible) + len(exceptions) == 20 and not validator_failures else "PARTIAL"
    write_yaml(PATCH_ROOT / "manifest.yaml", {"branch": "B", "status": branch_status, "patch_drafts_eligible": len(eligible), "patch_draft_exceptions": len(exceptions), "patch_operations": patch_ops, "patches_applied": 0, "registry_sha256": registry_hash, "validators": {"P1": "PASS" if "P1" not in validator_failures else "FAIL", "P2": "PASS" if "P2" not in validator_failures else "FAIL"}})
    write_checksums(PATCH_ROOT)
    return {"eligible": eligible, "exceptions": exceptions, "patch_operations": patch_ops, "registry_sha256": registry_hash, "status": branch_status, "jobs": {"drafters": len(jobs), "validators": 2}}


def compact_attempt_skeleton(case: dict[str, Any]) -> dict[str, Any]:
    return R.compact_skeleton(case)


def build_blocker_ledger(authority: dict[str, Any]) -> list[dict[str, Any]]:
    old_ledger = authority["ledger"]
    blocker_slots = {slot for row in authority["blockers"] for slot in row["target_slots"]}
    attempts: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for path in SOURCE.glob("authors/*/attempt_*_candidate_cases.jsonl"):
        try: rows = load_jsonl(path)
        except Exception: continue
        for case in rows:
            if case.get("slot_id") in blocker_slots:
                attempts[case["slot_id"]].append({"source_path": str(path.relative_to(ROOT)), "skeleton": compact_attempt_skeleton(case)})
    ledger = []
    for slot in sorted(blocker_slots):
        row = copy.deepcopy(old_ledger[slot])
        row["successor_uid_seed"] = f"cadmr-{slot.lower()}-mqfinal19"
        row["previous_failed_attempts"] = attempts[slot]
        row["previous_failed_attempt_count"] = 3
        row["prohibited_semantic_skeletons"] = row.get("prohibited_predecessor_skeletons", []) + [item["skeleton"] for item in attempts[slot]]
        row["nearest_rejected_similarity_risks"] = [item["skeleton"].get("semantic_signature") for item in attempts[slot]]
        ledger.append(row)
    return ledger


def branch_c_author_prompt(job: dict[str, Any], attempt: int, rejection_path: str | None) -> str:
    prior = f" Read {rejection_path} and avoid every rejected design." if rejection_path else ""
    return (
        f"Act exclusively as isolated CADMR FINAL19 Author {job['job_id']} attempt {attempt}. Read {job['input_path']} and "
        f"{BRANCH_C.relative_to(ROOT)}/authority/author_contract.md. Author every assigned slot from first principles, using the exact "
        "successor UID and target count, exactly three probes, visible execution evidence, and a genuinely new semantic design. "
        "Keep pair members atomic. Write JSONL case objects only to " + job["required_output"] + ". Do not review, approve, freeze, or modify another file." + prior
    )


def branch_c_reviewer_prompt(job: dict[str, Any]) -> str:
    return (
        f"Act exclusively as crossed CADMR FINAL19 Reviewer/Fixer {job['job_id']}. Read {job['source_path']}, {job['ledger_path']}, "
        f"and {BRANCH_C.relative_to(ROOT)}/authority/reviewer_contract.md. Output one compact JSONL record per atomic unit only to "
        f"{job['required_output']} with unit_id, member_slots, decision DIRECTLY_REPAIRABLE or REJECT_AND_REPLACE, defect_codes, "
        "json_patch_operations_by_slot, semantic_identity_preserved, reviewer_added_core_evidence=0, repair_pass_count<=2, concise_reason, "
        "and human_decision=PENDING. Never add history, evidence, memory, or authority."
    )


def branch_c(authority: dict[str, Any]) -> dict[str, Any]:
    ledger_rows = build_blocker_ledger(authority)
    for directory in ("authority", "slot_ledger", "authors", "reviewers", "auditors", "compiler", "blockers", "orchestration"):
        (BRANCH_C / directory).mkdir(parents=True, exist_ok=True)
    write_jsonl(BRANCH_C / "slot_ledger/final14_successor_ledger.jsonl", ledger_rows)
    write_jsonl(BRANCH_C / "slot_ledger/successor_slots_166.jsonl", ledger_rows)
    (BRANCH_C / "authority/author_contract.md").write_text("# FINAL19 Author Contract\n\nFresh semantic design; exact target count; no hidden memory; three probes; visible execution evidence; pair atomicity; no approval.\n", encoding="utf-8")
    (BRANCH_C / "authority/reviewer_contract.md").write_text("# FINAL19 Reviewer Contract\n\nDIRECTLY_REPAIRABLE or REJECT_AND_REPLACE; at most two bounded passes; zero new core evidence; preserve identity and pair atomicity.\n", encoding="utf-8")
    shards = R.shard_units(ledger_rows, 6)
    mapping = {1: 3, 2: 4, 3: 5, 4: 6, 5: 1, 6: 2}
    jobs = []
    for index, rows in enumerate(shards, 1):
        author, reviewer = f"A{index}", f"B{mapping[index]}"
        path = BRANCH_C / f"authors/{author}/job_ledger.jsonl"
        write_jsonl(path, rows)
        jobs.append({"author_shard": author, "crossed_reviewer_shard": reviewer, "records": len(rows), "atomic_units": len({R.unit_key(row) for row in rows}), "target_slots": [row["slot_id"] for row in rows], "input_path": str(path.relative_to(ROOT)), "required_output": str((path.parent / 'candidate_cases.jsonl').relative_to(ROOT)), "contract_path": str((BRANCH_C / 'authority/author_contract.md').relative_to(ROOT))})
    write_jsonl(BRANCH_C / "orchestration/author_jobs.jsonl", jobs)
    # Reuse the validated three-attempt compiler with FINAL19 paths and six-worker dispatch.
    old_output, old_run, old_ap, old_rp, old_validate = R.OUTPUT, R.run_codex, R.author_prompt, R.reviewer_prompt, R.validate_candidate
    def dispatch(jobs_arg: list[dict[str, Any]], prompts: dict[str, str], role: str, attempt: int) -> list[dict[str, Any]]:
        return run_codex_jobs(jobs_arg, prompts, f"branch_c_attempt{attempt}_{role}", max_workers=6)
    def safe_validate(case: dict[str, Any], ledger_map: dict[str, dict[str, Any]], predecessor: dict[str, Any]) -> list[str]:
        try:
            return old_validate(case, ledger_map, predecessor)
        except Exception as exc:
            return [f"candidate schema validator exception: {type(exc).__name__}: {exc}"]
    try:
        R.OUTPUT = BRANCH_C
        R.run_codex = dispatch
        R.author_prompt = branch_c_author_prompt
        R.reviewer_prompt = branch_c_reviewer_prompt
        R.validate_candidate = safe_validate
        all_units = {R.unit_key(row) for row in ledger_rows}
        pending = set(all_units); accepted: dict[str, dict[str, Any]] = {}; reviews = {}; attempts_used = 0
        for attempt in range(1, 4):
            if not pending: break
            attempts_used = attempt
            newly, attempt_reviews, failed = R.run_attempt(
                attempt, pending, reuse_existing_author_outputs=(attempt == 1)
            )
            accepted.update(newly)
            for key, row in attempt_reviews.items():
                if key not in failed: reviews[key] = row
            pending = failed
    finally:
        R.OUTPUT, R.run_codex, R.author_prompt, R.reviewer_prompt, R.validate_candidate = old_output, old_run, old_ap, old_rp, old_validate
    by_unit: dict[str, list[str]] = defaultdict(list)
    for row in ledger_rows: by_unit[R.unit_key(row)].append(row["slot_id"])
    blockers = [{"unit_id": key, "target_slots": sorted(by_unit[key]), "status": "FINAL_REAUTHOR_BLOCKER", "attempts": 3, "human_decision": "PENDING"} for key in sorted(pending)]
    compiled = []
    ledger = {row["slot_id"]: row for row in ledger_rows}
    for slot, case in sorted(accepted.items()):
        final = R.compile_case(case, ledger[slot])
        final["case_status"] = "FINAL19_BLOCKER_SUCCESSOR_PENDING_HUMAN_REVIEW"
        final["compiler_status"] = "COMPILED_FINAL19_BLOCKER_SUCCESSOR"
        final["compiled_fingerprint"] = stable_hash({k: v for k, v in final.items() if k != "compiled_fingerprint"})
        errors = R.V.validate_case(final)
        if errors:
            key = R.unit_key(ledger[slot]); blockers.append({"unit_id": key, "target_slots": sorted(by_unit[key]), "status": "FINAL_REAUTHOR_BLOCKER", "errors": errors, "human_decision": "PENDING"})
        else: compiled.append(final)
    blocker_slots = {slot for row in blockers for slot in row["target_slots"]}
    compiled = [case for case in compiled if case["slot_id"] not in blocker_slots]
    # Originality against current Core, Reauthor166 attempts, and historical corpora.
    source_cases = list(R.factory_cases().values()) + load_jsonl(CORE12) + load_jsonl(CORE48)
    clusters = R.duplicate_clusters(source_cases + compiled)
    historical = R.historical_originality_corpus()
    duplicate_slots = {slot for cluster in clusters for slot in cluster.get("slots", []) if slot in {case["slot_id"] for case in compiled}}
    for case in compiled:
        if any(R.jaccard(R.case_text(case), R.case_text(prior)) >= 0.82 for prior in historical): duplicate_slots.add(case["slot_id"])
    if duplicate_slots:
        for slot in sorted(duplicate_slots): blockers.append({"unit_id": R.unit_key(ledger[slot]), "target_slots": sorted(by_unit[R.unit_key(ledger[slot])]), "status": "FINAL_REAUTHOR_BLOCKER", "reason": "originality cluster", "human_decision": "PENDING"})
        blocked = {s for row in blockers for s in row["target_slots"]}
        compiled = [case for case in compiled if case["slot_id"] not in blocked]
    write_jsonl(BRANCH_C / "compiler/reviewer_final_successors.jsonl", compiled)
    write_jsonl(BRANCH_C / "compiler/reviewer_records.jsonl", reviews.values())
    write_jsonl(BRANCH_C / "blockers/final_blockers.jsonl", blockers)
    # Three advisory auditor shards.
    candidate_ledger = [ledger[case["slot_id"]] for case in compiled]
    audit_shards = R.shard_units(candidate_ledger, 3)
    by_slot = {case["slot_id"]: case for case in compiled}
    audit_jobs = []
    for index, rows in enumerate(audit_shards, 1):
        if not rows: continue
        job_id = f"C{index}"; directory = BRANCH_C / f"auditors/{job_id}"
        source = directory / "input.jsonl"; led = directory / "ledger.jsonl"; output = directory / "audit.jsonl"
        write_jsonl(source, [by_slot[row["slot_id"]] for row in rows]); write_jsonl(led, rows)
        audit_jobs.append({"job_id": job_id, "source_path": str(source.relative_to(ROOT)), "ledger_path": str(led.relative_to(ROOT)), "required_output": str(output.relative_to(ROOT)), "slots": [row["slot_id"] for row in rows]})
    audit_prompts = {job["job_id"]: f"Act exclusively as read-only advisory CADMR FINAL19 Auditor {job['job_id']}. Read {job['source_path']} and {job['ledger_path']}. Check target count, hidden memories, evidence, state/policy, treatment leakage, premise truth, answerability, pair invariants, originality, and Reviewer identity. Output one JSONL record per slot only to {job['required_output']} with slot_id, pair_group, auditor_verdict in ACCEPT_FOR_HUMAN_REVIEW|CORRECTION_REQUIRED|REJECT_AND_REPLACE|REVIEWER_IDENTITY_OVERREACH, findings, edits_applied=false, advisory_only=true, human_decision=PENDING. Do not edit anything else." for job in audit_jobs}
    audit_exec = {row["job_id"]: row for row in run_codex_jobs(audit_jobs, audit_prompts, "branch_c_auditor", max_workers=3)}
    audits, audit_failures = [], []
    for job in audit_jobs:
        path = ROOT / job["required_output"]
        if audit_exec[job["job_id"]]["exit_code"] != 0 or not path.is_file(): audit_failures.extend(job["slots"]); continue
        try: rows = load_jsonl(path)
        except Exception: audit_failures.extend(job["slots"]); continue
        if {row.get("slot_id") for row in rows} != set(job["slots"]): audit_failures.extend(job["slots"]); continue
        for row in rows:
            if row.get("auditor_verdict") not in ALLOWED_AUDIT or row.get("edits_applied") not in {False, 0}: audit_failures.append(row.get("slot_id")); continue
            audits.append(row)
    if audit_failures:
        failed_units = {R.unit_key(ledger[slot]) for slot in audit_failures if slot in ledger}
        for key in sorted(failed_units): blockers.append({"unit_id": key, "target_slots": sorted(by_unit[key]), "status": "FINAL_REAUTHOR_BLOCKER", "reason": "Auditor execution or schema failure", "human_decision": "PENDING"})
        blocked = {s for row in blockers for s in row["target_slots"]}; compiled = [case for case in compiled if case["slot_id"] not in blocked]; audits = [row for row in audits if row["slot_id"] not in blocked]
    risk = {"ACCEPT_FOR_HUMAN_REVIEW": 0, "CORRECTION_REQUIRED": 1, "REVIEWER_IDENTITY_OVERREACH": 2, "REJECT_AND_REPLACE": 3}
    by_pair: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in audits:
        if row.get("pair_group"): by_pair[str(row["pair_group"])].append(row)
    for rows in by_pair.values():
        verdict = max((row["auditor_verdict"] for row in rows), key=lambda value: risk[value])
        for row in rows: row["auditor_verdict"] = verdict
    write_jsonl(BRANCH_C / "compiler/auditor_records.jsonl", sorted(audits, key=lambda row: row["slot_id"]))
    write_jsonl(BRANCH_C / "compiler/reviewer_final_successors.jsonl", compiled)
    # Deduplicate blocker units after downstream gates.
    blocker_map = {row["unit_id"]: row for row in blockers}
    blockers = [blocker_map[key] for key in sorted(blocker_map)]
    write_jsonl(BRANCH_C / "blockers/final_blockers.jsonl", blockers)
    audit_by_slot = {row["slot_id"]: row for row in audits}
    queue = [{"slot_id": case["slot_id"], "pair_group": case.get("pair_group"), "successor_case": case, "auditor_verdict": audit_by_slot[case["slot_id"]]["auditor_verdict"], "auditor_findings": audit_by_slot[case["slot_id"]].get("findings", []), "risk_class": "STANDARD" if audit_by_slot[case["slot_id"]]["auditor_verdict"] == "ACCEPT_FOR_HUMAN_REVIEW" else "HIGH_RISK", "human_decision": "PENDING"} for case in compiled]
    write_jsonl(BRANCH_C / "human_review_queue.jsonl", queue)
    report = {"status": "COMPLETE" if len(compiled)+sum(len(row["target_slots"]) for row in blockers)==14 else "PARTIAL", "author_jobs_configured": 6, "reviewer_jobs_configured": 6, "auditor_jobs_configured": 3, "attempts_used": attempts_used, "eligible_successor_records": len(compiled), "final_reauthor_blockers": sum(len(row["target_slots"]) for row in blockers), "reviewer_added_core_evidence": sum(row.get("reviewer_added_core_evidence", 0) for row in reviews.values()), "historical_cases_compared": len(historical)}
    write_json(BRANCH_C / "orchestration/factory_report.json", report)
    write_checksums(BRANCH_C)
    return {"queue": queue, "blockers": blockers, "compiled": compiled, "report": report, "status": report["status"]}


def render_case_card(title: str, row: dict[str, Any]) -> str:
    case = row.get("successor_case", row)
    return f"# {title}\n\n- Human decision: `PENDING`\n- Pair: `{case.get('pair_group')}`\n- Category: `{case.get('category')}`\n- Difficulty: `{case.get('difficulty')}`\n- Memories: `{len(case.get('memories', []))}`\n\n## Visible History\n\n```json\n{json.dumps(case.get('visible_history', []), indent=2)}\n```\n\n## Memories\n\n```json\n{json.dumps(case.get('memories', []), indent=2)}\n```\n\n## Probes\n\n```json\n{json.dumps(case.get('probes', {}), indent=2)}\n```\n"


def final_package(authority: dict[str, Any], a: dict[str, Any], b: dict[str, Any], c: dict[str, Any]) -> dict[str, Any]:
    FINAL_REVIEW.mkdir(parents=True, exist_ok=True)
    source_queue = {row["slot_id"]: row for row in load_jsonl(SOURCE / "human_review/human_review_queue.jsonl")}
    risk = [copy.deepcopy(source_queue[row["slot_id"]]) for row in authority["lists"]["recommend_reject"]]
    for row in risk: row["human_decision"] = "PENDING"
    patch_queue = load_jsonl(PATCH_ROOT / "human_verification_queue.jsonl")
    write_jsonl(FINAL_REVIEW / "patch_review_queue.jsonl", patch_queue)
    write_jsonl(FINAL_REVIEW / "existing_risk_queue_5.jsonl", risk)
    write_jsonl(FINAL_REVIEW / "blocker_successor_queue.jsonl", c["queue"])
    for directory in ("patch_cards", "existing_risk_cards", "blocker_successor_cards", "pair_cards", "final_blocker_cards"):
        (FINAL_REVIEW / directory).mkdir(parents=True, exist_ok=True)
    for row in patch_queue:
        slot = row["production_slot"]
        (FINAL_REVIEW / f"patch_cards/{slot}.md").write_text((PATCH_ROOT / f"case_reviews/{slot}.md").read_text(encoding="utf-8"), encoding="utf-8")
    for row in risk: (FINAL_REVIEW / f"existing_risk_cards/{row['slot_id']}.md").write_text(render_case_card(row["slot_id"], row), encoding="utf-8")
    for row in c["queue"]: (FINAL_REVIEW / f"blocker_successor_cards/{row['slot_id']}.md").write_text(render_case_card(row["slot_id"], row), encoding="utf-8")
    by_pair: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in risk + c["queue"]:
        if row.get("pair_group"): by_pair[str(row["pair_group"])].append(row)
    for pair_id, rows in by_pair.items(): (FINAL_REVIEW / f"pair_cards/{pair_id}.md").write_text(f"# {pair_id}\n\nSlots: {', '.join(sorted(row['slot_id'] for row in rows))}\n\nAtomic human decision: `PENDING`\n", encoding="utf-8")
    for row in c["blockers"]: (FINAL_REVIEW / f"final_blocker_cards/{row['unit_id']}.md").write_text(f"# {row['unit_id']}\n\nSlots: {', '.join(row['target_slots'])}\n\nStatus: `FINAL_REAUTHOR_BLOCKER`\n\nHuman decision: `PENDING`\n\n```json\n{json.dumps(row, indent=2)}\n```\n", encoding="utf-8")
    # Provisional quota preview.
    all_reauthor_slots = set(authority["ledger"])
    unchanged = [case for slot, case in sorted(R.factory_cases().items()) if slot not in all_reauthor_slots]
    correct_cases = [authority["successors"][row["slot_id"]] for row in authority["lists"]["bulk_correct_eligible"]]
    risk_cases = [authority["successors"][row["slot_id"]] for row in authority["lists"]["recommend_reject"]]
    provisional = load_jsonl(CORE12) + load_jsonl(CORE48) + unchanged + a["frozen"] + correct_cases + risk_cases + c["compiled"]
    distribution = Counter(R.canonical_memory_count(case) for case in provisional)
    summary = {
        "task_id": TASK_ID,
        "branch_a": {"status": a["status"], "adopted_and_frozen": len(a["frozen"]), "adoption_exceptions": sum(len(row["slots"]) for row in a["exceptions"])},
        "branch_b": {"status": b["status"], "patch_drafts_eligible": len(b["eligible"]), "patch_draft_exceptions": len(b["exceptions"]), "patch_operations": b["patch_operations"], "patches_applied": 0, "registry_sha256": b["registry_sha256"]},
        "branch_c": {"status": c["status"], **c["report"]},
        "human_review": {"existing_risk_records": 5, "patch_review_records": len(patch_queue), "blocker_successor_records": len(c["queue"]), "final_blocker_records": sum(len(row["target_slots"]) for row in c["blockers"]), "decisions_modified": 0},
        "provisional_quota": {"records_materialized": len(provisional), "memory_distribution": {str(k): v for k, v in sorted(distribution.items())}, "expected_final_distribution": {"2": 192, "3": 218, "4": 70, "5": 0}, "core480_locked": False},
    }
    write_json(FINAL_REVIEW / "combined_summary.json", summary)
    (FINAL_REVIEW / "human_review_index.md").write_text(f"# FINAL19 Split Resume Human Review\n\n- Existing risk cases: `5`\n- Patch drafts and exceptions: `{len(patch_queue)}`\n- Blocker successors: `{len(c['queue'])}`\n- Final blocker slots: `{sum(len(row['target_slots']) for row in c['blockers'])}`\n- All decisions: `PENDING`\n", encoding="utf-8")
    (FINAL_REVIEW / "review_instructions.md").write_text("# Review Instructions\n\nCase decisions: `CONFIRM_PROPOSED`, `CORRECT_AND_CONFIRM`, or `REJECT_AND_REPLACE`. Patch decisions: `APPROVE_PATCH`, `CORRECT_PATCH_AND_APPROVE`, or `REJECT_PATCH`. Decide pairs atomically. Do not edit source queues.\n", encoding="utf-8")
    write_checksums(FINAL_REVIEW)
    return summary


def write_checksums(root: Path) -> None:
    paths = sorted(path for path in root.rglob("*") if path.is_file() and path.name != "SHA256SUMS.txt")
    (root / "SHA256SUMS.txt").write_text("".join(f"{sha256(path)}  {path.relative_to(root)}\n" for path in paths), encoding="utf-8")


def finalize_manifest(before: dict[str, str], authority: dict[str, Any], a: dict[str, Any], b: dict[str, Any], c: dict[str, Any], summary: dict[str, Any]) -> None:
    states = [a["status"], b["status"], c["status"]]
    overall = "MEMORY_QUOTA_FINAL19_HUMAN_PACKAGE_READY" if any(state == "COMPLETE" for state in states) else "MEMORY_QUOTA_FINAL19_SPLIT_RESUME_BLOCKED"
    write_json(OUTPUT / "split_resume_validation_report.json", {"status": overall, "branches": {"A": a["status"], "B": b["status"], "C": c["status"]}, "source_immutability": "PASS" if source_snapshot() == before else "FAIL", "core480_locked": False, "long_generated": False, "experiments_run": False})
    write_yaml(OUTPUT / "split_resume_manifest.yaml", {
        "task_id": TASK_ID, "task_status": overall,
        "branch_a": {"adopted_and_frozen": len(a["frozen"]), "adoption_exceptions": sum(len(row["slots"]) for row in a["exceptions"])},
        "branch_b": {"patch_drafts_eligible": len(b["eligible"]), "patch_draft_exceptions": len(b["exceptions"]), "patch_operations": b["patch_operations"], "patches_applied": 0, "registry_sha256": b["registry_sha256"]},
        "branch_c": {"blocker_slots": 14, "eligible_successor_records": len(c["compiled"]), "final_reauthor_blockers": sum(len(row["target_slots"]) for row in c["blockers"])},
        "human_review": summary["human_review"], "provisional_quota": summary["provisional_quota"],
        "core480": {"locked": False}, "long": {"generated": False}, "experiments": {"run": False},
        "source_immutability": "PASS" if source_snapshot() == before else "FAIL",
    })
    write_checksums(OUTPUT)
    if source_snapshot() != before: raise RuntimeError("Reauthor166 protected source changed")
    print(json.dumps({"status": overall, "branch_a_frozen": len(a["frozen"]), "branch_b_eligible": len(b["eligible"]), "branch_c_eligible": len(c["compiled"]), "branch_c_blockers": sum(len(row["target_slots"]) for row in c["blockers"]), "human_review_path": str(FINAL_REVIEW.relative_to(ROOT))}, sort_keys=True))


def run_all() -> None:
    before = source_snapshot()
    authority = verify_inputs()
    write_json(OUTPUT / "split_resume_authority_verification.json", {k: v for k, v in authority.items() if k not in {"lists", "successors", "blockers", "ledger"}})
    a = branch_a(authority)
    b = branch_b(authority)
    c = branch_c(authority)
    summary = final_package(authority, a, b, c)
    finalize_manifest(before, authority, a, b, c, summary)


def finalize_existing() -> None:
    """Deterministically merge already completed branch outputs without workers."""
    before = source_snapshot()
    authority = verify_inputs()
    a = branch_a(authority)
    b_manifest = yaml.safe_load((PATCH_ROOT / "manifest.yaml").read_text(encoding="utf-8"))
    b = {
        "eligible": load_jsonl(PATCH_ROOT / "eligible_patch_records.jsonl"),
        "exceptions": load_jsonl(PATCH_ROOT / "patch_draft_exceptions.jsonl"),
        "patch_operations": b_manifest["patch_operations"],
        "registry_sha256": b_manifest["registry_sha256"],
        "status": b_manifest["status"],
    }
    c_report = json.loads((BRANCH_C / "orchestration/factory_report.json").read_text(encoding="utf-8"))
    logs = OUTPUT / "logs"
    c_report["author_worker_invocations"] = len(list(logs.glob("branch_c_attempt*_authors_*.log")))
    c_report["reviewer_worker_invocations"] = len(list(logs.glob("branch_c_attempt*_reviewers_*.log")))
    c_report["auditor_worker_invocations"] = len(list(logs.glob("branch_c_auditor_*.log")))
    write_json(BRANCH_C / "orchestration/factory_report.json", c_report)
    write_checksums(BRANCH_C)
    c = {
        "queue": load_jsonl(BRANCH_C / "human_review_queue.jsonl"),
        "blockers": load_jsonl(BRANCH_C / "blockers/final_blockers.jsonl"),
        "compiled": load_jsonl(BRANCH_C / "compiler/reviewer_final_successors.jsonl"),
        "report": c_report,
        "status": c_report["status"],
    }
    summary = final_package(authority, a, b, c)
    finalize_manifest(before, authority, a, b, c, summary)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("verify", "branch-a", "branch-b", "branch-c", "finalize", "run-all"))
    args = parser.parse_args()
    authority = verify_inputs()
    if args.phase == "verify":
        print(json.dumps({"status": authority["status"], "checksum_files": authority["checksum_files"]}, sort_keys=True)); return 0
    if args.phase == "run-all": run_all(); return 0
    if args.phase == "branch-a": branch_a(authority); return 0
    if args.phase == "branch-b": branch_b(authority); return 0
    if args.phase == "branch-c": branch_c(authority); return 0
    if args.phase == "finalize": finalize_existing(); return 0
    raise SystemExit("unsupported phase")


if __name__ == "__main__":
    raise SystemExit(main())
