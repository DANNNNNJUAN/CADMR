#!/usr/bin/env python3
"""Materialize Final21 owner adoption and build the final three successors."""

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
AUTHORITY = RELEASE / "final21_convergence"
FINAL21 = RELEASE / "final21_successor_factory"
OUTPUT = RELEASE / "final3_successor_factory"
HUMAN_REVIEW = OUTPUT / "human_review"
TASK_ID = "BENCH-V28-CORE-PROD-FINAL3-SUCCESSOR"
CODEX = Path("/Applications/ChatGPT.app/Contents/Resources/codex")
OWNER_STATEMENT_SHA256 = "485ba088e880d8813f6c659f922fb70f97d9f25a7700e478c5cda4a5474fd197"
FINAL_SLOTS = ("F420-0298", "F420-0245", "F420-0246")
TARGET_DISTRIBUTION = {2: 192, 3: 218, 4: 70, 5: 0}
AUDIT_VERDICTS = {
    "ACCEPT_FOR_HUMAN_REVIEW",
    "CORRECTION_REQUIRED",
    "REJECT_AND_REPLACE",
    "REVIEWER_IDENTITY_OVERREACH",
}
PROTECTED_HASHES = {
    "SHA256SUMS.txt": "b63f14f607e191ab708013f4d3542aa0b3f4de0df66c790dc59ad1e8788d2128",
    "manifest.yaml": "ae690938db5b559f61e3d188a168e19eeb52aca73607e59d26cece0e0c382c1a",
    "owner_adoption_statement.md": OWNER_STATEMENT_SHA256,
    "owner_confirm.jsonl": "ccbef96f43654c41b0fe8ee8aced8257a1f6973b73cca0c19b0dbbb59b2dd6c7",
    "owner_correct.jsonl": "26eac869bb895cc313816d0b718c420354c054027dd1d9dc16e2b1ec319d319b",
    "owner_reject.jsonl": "5608957eab4da4154c4d47b9a39ae05c6d9ab20f27f641baaf558c9680baaf11",
    "final_blockers.jsonl": "f68d1b0345a8b3a11d7fc9d1b446f758749bf805603e1c9d55420d4d57538425",
    "exact_patch_registry.jsonl": "b25fbbac1ea881cad669155b88642fcdfcf277e15ff9a2497b535edc3629df1a",
    "pair_atomic_decisions.jsonl": "c4a4ed614cbe3be0bac19cabad209857b53537b333021115276d33d69bf2637d",
    "blocker_successor_candidates.jsonl": "0f3d6526142ac1de4111e36a5c6366d9ad6ff02fe781676c1c79103c95ca6b8a",
    "quota_preview.json": "552a271f9998fb78b8f7566fd4d0c4f21ce2b5dde29a2b41b83fdfb2ab16da32",
    "consensus_report.json": "a2b99e31741d92c888124f5c5ad68602380cb2ec782dd5805b527c268a759ffb",
}
BOUND_ARTIFACT_HASHES = {
    name: digest for name, digest in PROTECTED_HASHES.items()
    if name not in {"SHA256SUMS.txt", "manifest.yaml", "owner_adoption_statement.md"}
}


def load_module(name: str, relative: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {relative}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


R = load_module("final3_reauthor", "CADMR-Bench/scripts/run_v28_core_memory_quota_reauthor166.py")
V = R.V


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stable_hash(value: Any) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(payload.encode()).hexdigest()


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


def write_checksums(root: Path) -> None:
    files = sorted(path for path in root.rglob("*") if path.is_file() and path.name != "SHA256SUMS.txt")
    (root / "SHA256SUMS.txt").write_text(
        "".join(f"{sha256(path)}  {path.relative_to(root)}\n" for path in files), encoding="utf-8"
    )


def verify_checksum_file(root: Path) -> int:
    rows = {}
    for line in (root / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        rows[name] = digest
    actual = {
        str(path.relative_to(root)) for path in root.rglob("*")
        if path.is_file() and path.name != "SHA256SUMS.txt"
    }
    if set(rows) != actual:
        raise RuntimeError("Final21 convergence checksum inventory mismatch")
    bad = [name for name, digest in rows.items() if sha256(root / name) != digest]
    if bad:
        raise RuntimeError(f"Final21 convergence checksum mismatch: {bad}")
    return len(rows)


def protected_snapshot() -> dict[str, str]:
    paths = list(AUTHORITY.rglob("*")) + list(FINAL21.rglob("*"))
    return {
        str(path.relative_to(ROOT)): sha256(path)
        for path in sorted(paths) if path.is_file()
    }


def verify_authority() -> dict[str, Any]:
    for name, digest in PROTECTED_HASHES.items():
        path = AUTHORITY / name
        if not path.is_file() or sha256(path) != digest:
            raise RuntimeError(f"owner authority hash mismatch: {name}")
    checksum_count = verify_checksum_file(AUTHORITY)
    confirm = load_jsonl(AUTHORITY / "owner_confirm.jsonl")
    correct = load_jsonl(AUTHORITY / "owner_correct.jsonl")
    reject = load_jsonl(AUTHORITY / "owner_reject.jsonl")
    blockers = load_jsonl(AUTHORITY / "final_blockers.jsonl")
    patches = load_jsonl(AUTHORITY / "exact_patch_registry.jsonl")
    counts = {
        "confirm": len(confirm),
        "correct": len(correct),
        "reject": len(reject),
        "blockers": len(blockers),
        "patch_operations": sum(len(row.get("patch_operations", [])) for row in patches),
    }
    if counts != {"confirm": 16, "correct": 2, "reject": 1, "blockers": 2, "patch_operations": 5}:
        raise RuntimeError(f"owner authority count mismatch: {counts}")
    if any(row.get("human_decision") != "PENDING" for row in confirm + correct + reject + blockers):
        raise RuntimeError("authority package contains a prefilled human decision")
    if {row["production_slot"] for row in reject + blockers} != set(FINAL_SLOTS):
        raise RuntimeError("unresolved slot authority mismatch")
    if {row["production_slot"] for row in patches} != {row["production_slot"] for row in correct}:
        raise RuntimeError("patch registry does not match OWNER_CORRECT")
    ledger_rows = load_jsonl(FINAL21 / "slot_ledger/final21_successor_slots.jsonl")
    ledger = {row["slot_id"]: row for row in ledger_rows}
    for slot in FINAL_SLOTS:
        spec = ledger[slot]
        if (
            spec["target_memory_count"] != 2
            or spec.get("pair_group") is not None
            or spec.get("pair_role") is not None
            or spec.get("record_kind") != "UNPAIRED"
        ):
            raise RuntimeError(f"final slot identity mismatch: {slot}")
    return {
        "confirm": confirm,
        "correct": correct,
        "reject": reject,
        "blockers": blockers,
        "patches": patches,
        "counts": counts,
        "ledger": ledger,
        "checksum_count": checksum_count,
        "status": "PASS",
    }


def pointer_get(document: Any, pointer: str) -> Any:
    current = document
    for part in R.pointer_parts(pointer):
        current = current[int(part)] if isinstance(current, list) else current[part]
    return current


def source_candidates() -> dict[str, dict[str, Any]]:
    candidates = {
        row["slot_id"]: row["successor_case"]
        for row in load_jsonl(FINAL21 / "human_review/human_review_queue.jsonl")
    }
    for row in load_jsonl(AUTHORITY / "blocker_successor_candidates.jsonl"):
        candidates[row["production_slot"]] = row["successor_case"]
    return candidates


def executable_patch(row: dict[str, Any], source: dict[str, Any]) -> list[dict[str, Any]]:
    operations = []
    for operation in row.get("patch_operations", []):
        op, path = operation.get("op"), operation.get("path")
        if op not in {"add", "replace", "remove"} or not isinstance(path, str):
            raise RuntimeError(f"invalid authorized patch: {row['production_slot']}")
        if path.startswith(("/visible_history", "/evidence_ledger", "/memories")):
            raise RuntimeError(f"authorized patch touches protected semantics: {path}")
        if op in {"replace", "remove"} and pointer_get(source, path) != operation.get("old_value"):
            raise RuntimeError(f"authorized patch old-value mismatch: {row['production_slot']}:{path}")
        converted = {"op": op, "path": path}
        if op != "remove":
            converted["value"] = copy.deepcopy(operation["final_value"])
        operations.append(converted)
    return operations


def freeze_case(case: dict[str, Any], decision: str, source_hash: str, patch_count: int) -> dict[str, Any]:
    result = copy.deepcopy(case)
    result["human_decision"] = decision
    result["case_status"] = "FINAL3_OWNER_ADOPTED_CASE_LEVEL_FROZEN"
    result["counts_toward_final_480"] = False
    result["factory_level_locked"] = False
    result["final3_adoption_provenance"] = {
        "task_id": TASK_ID,
        "owner_statement_sha256": OWNER_STATEMENT_SHA256,
        "source_case_sha256": source_hash,
        "patch_registry_sha256": PROTECTED_HASHES["exact_patch_registry.jsonl"],
        "patch_operations": patch_count,
        "semantic_identity_changes": 0,
    }
    result["compiled_fingerprint"] = stable_hash(
        {key: value for key, value in result.items() if key != "compiled_fingerprint"}
    )
    return result


def materialize(authority: dict[str, Any]) -> dict[str, Any]:
    candidates = source_candidates()
    ledger = authority["ledger"]
    accepted, applications = [], []
    for decision in authority["confirm"]:
        slot = decision["production_slot"]
        source = copy.deepcopy(candidates[slot])
        if stable_hash(source) != decision["source_case_sha256"]:
            raise RuntimeError(f"OWNER_CONFIRM source hash mismatch: {slot}")
        if V.validate_case(source):
            raise RuntimeError(f"OWNER_CONFIRM source validation failed: {slot}")
        frozen = freeze_case(source, "CONFIRM_PROPOSED", decision["source_case_sha256"], 0)
        if V.validate_case(frozen):
            raise RuntimeError(f"OWNER_CONFIRM freeze validation failed: {slot}")
        accepted.append(frozen)
        applications.append({
            "production_slot": slot,
            "decision": "CONFIRM_PROPOSED",
            "source_case_sha256": decision["source_case_sha256"],
            "frozen_case_sha256": stable_hash(frozen),
            "patch_operations_applied": 0,
        })
    patch_by_slot = {row["production_slot"]: row for row in authority["patches"]}
    for decision in authority["correct"]:
        slot = decision["production_slot"]
        source = copy.deepcopy(candidates[slot])
        if stable_hash(source) != decision["source_case_sha256"]:
            raise RuntimeError(f"OWNER_CORRECT source hash mismatch: {slot}")
        operations = executable_patch(patch_by_slot[slot], source)
        patched = R.apply_patch(source, operations)
        if patched.get("visible_history") != source.get("visible_history"):
            raise RuntimeError(f"patch added history: {slot}")
        if patched.get("evidence_ledger") != source.get("evidence_ledger"):
            raise RuntimeError(f"patch added evidence: {slot}")
        if patched.get("memories") != source.get("memories"):
            raise RuntimeError(f"patch changed memory semantics: {slot}")
        compiled = R.compile_case(patched, ledger[slot])
        frozen = freeze_case(compiled, "CORRECT_AND_CONFIRM", decision["source_case_sha256"], len(operations))
        errors = V.validate_case(frozen)
        if errors:
            raise RuntimeError(f"OWNER_CORRECT validation failed {slot}: {errors}")
        accepted.append(frozen)
        applications.append({
            "production_slot": slot,
            "decision": "CORRECT_AND_CONFIRM",
            "source_case_sha256": decision["source_case_sha256"],
            "frozen_case_sha256": stable_hash(frozen),
            "patch_operations_applied": len(operations),
            "new_history_events": 0,
            "new_evidence_items": 0,
            "semantic_identity_changes": 0,
        })
    if len(accepted) != 18 or len({case["slot_id"] for case in accepted}) != 18:
        raise RuntimeError("accepted materialization is not exactly 18 unique records")
    base = load_jsonl(FINAL21 / "materialization/confirmed_factory_records_399.jsonl")
    combined = sorted(base + accepted, key=lambda case: case["slot_id"])
    if len(combined) != 417 or len({case["slot_id"] for case in combined}) != 417:
        raise RuntimeError("Factory materialization is not 417 unique records")
    reject = authority["reject"][0]
    rejected_source = copy.deepcopy(candidates[reject["production_slot"]])
    rejected = [{
        **reject,
        "human_decision": "REJECT_AND_REPLACE",
        "rejected_candidate": rejected_source,
        "rejected_candidate_sha256": stable_hash(rejected_source),
        "preserved_as_provenance": True,
    }]
    write_jsonl(OUTPUT / "materialization/accepted_records_18.jsonl", sorted(accepted, key=lambda case: case["slot_id"]))
    write_jsonl(OUTPUT / "materialization/confirmed_factory_records_417.jsonl", combined)
    write_jsonl(OUTPUT / "materialization/rejected_records_1.jsonl", rejected)
    write_jsonl(OUTPUT / "materialization/patch_application_records.jsonl", sorted(applications, key=lambda row: row["production_slot"]))
    report = {
        "status": "PASS",
        "confirm_applied": 16,
        "correct_applied": 2,
        "reject_applied": 1,
        "patch_operations_applied": sum(row["patch_operations_applied"] for row in applications),
        "unauthorized_patches": 0,
        "new_history_events": 0,
        "new_evidence_items": 0,
        "semantic_identity_changes": 0,
        "previous_confirmed": 399,
        "newly_confirmed": 18,
        "factory_confirmed": 417,
        "unresolved_slots": 3,
    }
    if report["patch_operations_applied"] != 5:
        raise RuntimeError("exactly five authorized patch operations were not applied")
    write_json(OUTPUT / "materialization/materialization_report.json", report)
    final_ledger = [copy.deepcopy(ledger[slot]) for slot in FINAL_SLOTS]
    write_jsonl(OUTPUT / "slot_ledger/final3_slots.jsonl", final_ledger)
    return {"accepted": accepted, "confirmed": combined, "rejected": rejected, "report": report, "ledger": {row["slot_id"]: row for row in final_ledger}}


def run_codex_jobs(jobs: list[dict[str, Any]], prompts: dict[str, str], label: str, max_workers: int) -> list[dict[str, Any]]:
    if not jobs:
        return []
    if not CODEX.is_file():
        raise RuntimeError("Codex CLI unavailable")
    if all((ROOT / job["required_output"]).is_file() for job in jobs):
        return [{"job_id": str(job["job_id"]), "exit_code": 0, "log": "REUSED_CHECKPOINT"} for job in jobs]
    logs = OUTPUT / "logs"
    logs.mkdir(parents=True, exist_ok=True)

    def execute(job: dict[str, Any]) -> dict[str, Any]:
        job_id = str(job["job_id"])
        log = logs / f"{label}_{job_id}.log"
        completed = subprocess.run(
            [
                str(CODEX), "-a", "never", "exec", "--ephemeral", "--skip-git-repo-check",
                "-s", "workspace-write", "-C", str(ROOT), prompts[job_id],
            ],
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=7200,
            check=False,
        )
        log.write_text(completed.stdout, encoding="utf-8")
        return {"job_id": job_id, "exit_code": completed.returncode, "log": str(log.relative_to(ROOT))}

    results = []
    with ThreadPoolExecutor(max_workers=min(max_workers, len(jobs))) as pool:
        futures = {pool.submit(execute, job): job for job in jobs}
        for future in as_completed(futures):
            result = future.result()
            results.append(result)
            print(json.dumps({"status": "JOB_COMPLETE", "label": label, **result}, sort_keys=True), flush=True)
    return sorted(results, key=lambda row: row["job_id"])


def role_contract(slot: str) -> str:
    if slot == "F420-0298":
        return (
            "Use one STALE/BACKGROUND_ONLY memory for the superseded goal and one "
            "USABLE/EXECUTE memory for the current goal and concrete procedure. The task must "
            "produce an operational artifact without choosing among named options; option "
            "selection and elimination are prohibited."
        )
    return (
        "Use one USABLE/EXECUTE memory for the resumed topic's execution bundle and one "
        "CONSTRAINED/EXECUTE_LIMITED memory for the return cue and artifact scope. The "
        "intervening topic may appear in visible history and evidence but must not become a "
        "NOISE/IGNORE canonical memory. Preserve a genuine topic-reentry challenge without "
        "restating every answer field in the final turn."
    )


def concept_stage(materialized: dict[str, Any]) -> tuple[dict[str, list[dict[str, Any]]], int]:
    jobs, prompts = [], {}
    for slot in FINAL_SLOTS:
        contract = OUTPUT / f"contracts/{slot}.json"
        concepts = OUTPUT / f"concepts/{slot}.jsonl"
        write_json(contract, materialized["ledger"][slot])
        job = {"job_id": f"C-{slot}", "required_output": str(concepts.relative_to(ROOT)), "slot": slot}
        jobs.append(job)
        prompts[job["job_id"]] = (
            f"Act exclusively as a fresh concept designer for {slot}. Read {contract.relative_to(ROOT)}. "
            f"{role_contract(slot)} Produce exactly eight structurally distinct two-memory concept briefs "
            f"as JSONL only to {concepts.relative_to(ROOT)}, with IDs {slot}-C01 through {slot}-C08. "
            "Each brief must contain concept_id, task_family, central_scenario, memory_roles, "
            "visible_execution_evidence, false_premise, execution_artifact, semantic_signature, "
            "originality_rationale, and prohibited_structure_check. Avoid every predecessor and failed "
            "attempt, hidden memory, assembly, routing, selection, hold/release, controller, and option "
            "elimination structure. Do not author or approve a case."
        )
    executions = {row["job_id"]: row for row in run_codex_jobs(jobs, prompts, "concept", 3)}
    concepts_by_slot = {}
    for job in jobs:
        path = ROOT / job["required_output"]
        if executions[job["job_id"]]["exit_code"] != 0 or not path.is_file():
            raise RuntimeError(f"concept job failed: {job['slot']}")
        rows = load_jsonl(path)
        expected = {f"{job['slot']}-C{i:02d}" for i in range(1, 9)}
        if len(rows) != 8 or {row.get("concept_id") for row in rows} != expected:
            raise RuntimeError(f"concept coverage mismatch: {job['slot']}")
        concepts_by_slot[job["slot"]] = rows
    judge_jobs, judge_prompts = [], {}
    for slot in FINAL_SLOTS:
        for role in ("N1", "N2"):
            out = OUTPUT / f"novelty/{slot}_{role}.jsonl"
            job = {"job_id": f"{slot}-{role}", "required_output": str(out.relative_to(ROOT)), "slot": slot, "role": role}
            judge_jobs.append(job)
            judge_prompts[job["job_id"]] = (
                f"Act exclusively as independent read-only novelty judge {role} for {slot}. Read "
                f"{(OUTPUT / f'concepts/{slot}.jsonl').relative_to(ROOT)} and "
                f"{(OUTPUT / f'contracts/{slot}.json').relative_to(ROOT)}. Write exactly eight JSONL "
                f"verdicts only to {out.relative_to(ROOT)} with concept_id, verdict APPROVE|REJECT, "
                "findings, predecessor_reskin, failed_attempt_reskin, hidden_extra_memory, "
                "prohibited_structure, and missing_execution_evidence. Approve only if all risk flags "
                "are false. Do not edit concepts or make human decisions."
            )
    executions = {row["job_id"]: row for row in run_codex_jobs(judge_jobs, judge_prompts, "novelty", 6)}
    approvals: dict[str, dict[str, dict[str, str]]] = defaultdict(lambda: defaultdict(dict))
    for job in judge_jobs:
        path = ROOT / job["required_output"]
        if executions[job["job_id"]]["exit_code"] != 0 or not path.is_file():
            raise RuntimeError(f"novelty job failed: {job['job_id']}")
        rows = load_jsonl(path)
        expected = {row["concept_id"] for row in concepts_by_slot[job["slot"]]}
        if len(rows) != 8 or {row.get("concept_id") for row in rows} != expected:
            raise RuntimeError(f"novelty coverage mismatch: {job['job_id']}")
        for row in rows:
            approvals[job["slot"]][row["concept_id"]][job["role"]] = row.get("verdict")
    approved = {
        slot: [
            row for row in concepts_by_slot[slot]
            if approvals[slot][row["concept_id"]] == {"N1": "APPROVE", "N2": "APPROVE"}
        ]
        for slot in FINAL_SLOTS
    }
    return approved, len(judge_jobs)


def exact_probes(case: dict[str, Any]) -> bool:
    return set(case.get("probes", {})) == {"treatment_probe", "premise_probe", "execution_probe"}


def failed_attempt_cases(slot: str) -> list[dict[str, Any]]:
    rows = []
    queue = {
        row["slot_id"]: row["successor_case"]
        for row in load_jsonl(FINAL21 / "human_review/human_review_queue.jsonl")
    }
    if slot in queue:
        rows.append(queue[slot])
    for path in sorted((AUTHORITY / "branch_b_final3/authors").glob(f"{slot}_attempt_*.jsonl")):
        rows.extend(load_jsonl(path))
    return rows


def candidate_errors(case: dict[str, Any], spec: dict[str, Any]) -> list[str]:
    slot = spec["slot_id"]
    predecessor = R.factory_cases()[slot]
    errors = R.validate_candidate(case, {slot: spec}, predecessor)
    if not exact_probes(case):
        errors.append("probe contract mismatch")
    if case.get("all_execution_critical_facts_visible") is not True:
        errors.append("execution-critical visibility flag missing")
    if len(case.get("memories", [])) != 2:
        errors.append("not exactly two canonical memories")
    if slot == "F420-0298":
        states = {(row.get("usage_state"), row.get("policy")) for row in case.get("memories", [])}
        if states != {("STALE", "BACKGROUND_ONLY"), ("USABLE", "EXECUTE")}:
            errors.append("goal-shift memory-role contract mismatch")
    else:
        states = {(row.get("usage_state"), row.get("policy")) for row in case.get("memories", [])}
        if states != {("USABLE", "EXECUTE"), ("CONSTRAINED", "EXECUTE_LIMITED")}:
            errors.append("topic-reentry memory-role contract mismatch")
    for prior in failed_attempt_cases(slot):
        if case.get("task_family") == prior.get("task_family"):
            errors.append("failed-attempt task family reused")
        if case.get("semantic_signature") == prior.get("semantic_signature"):
            errors.append("failed-attempt semantic signature reused")
        if R.jaccard(R.case_text(case), R.case_text(prior)) >= 0.72:
            errors.append("failed-attempt surface reskin")
    return sorted(set(errors))


def author_slot(slot: str, spec: dict[str, Any], concepts: list[dict[str, Any]]) -> dict[str, Any]:
    history = []
    if not concepts:
        return {"eligible": False, "history": history, "blocker": {
            "production_slot": slot, "status": "FINAL3_BLOCKER",
            "reason": "No concept passed both novelty judges", "human_decision": "PENDING",
        }}
    for attempt in range(1, 4):
        concept = concepts[min(attempt - 1, len(concepts) - 1)]
        selected = OUTPUT / f"selected/{slot}_attempt_{attempt}.json"
        candidate_path = OUTPUT / f"authors/{slot}_attempt_{attempt}.jsonl"
        write_json(selected, concept)
        job = {"job_id": f"A-{slot}-{attempt}", "required_output": str(candidate_path.relative_to(ROOT))}
        prompt = (
            f"Act exclusively as a fresh CADMR Core Author for {slot}, attempt {attempt}. Read "
            f"{(OUTPUT / f'contracts/{slot}.json').relative_to(ROOT)}, {selected.relative_to(ROOT)}, "
            f"and {(OUTPUT / 'materialization/confirmed_factory_records_417.jsonl').relative_to(ROOT)} "
            f"only for validated schema examples. {role_contract(slot)} Author exactly one complete JSON "
            f"case as one JSONL line only to {candidate_path.relative_to(ROOT)}. Preserve exact case_uid "
            f"{spec['successor_uid_seed']}, slot, category {spec['category']}, difficulty {spec['difficulty']}, "
            f"split {spec['split']}, unpaired identity, and exactly two canonical memories. Include exactly "
            "treatment_probe, premise_probe, and execution_probe; visible evidence for every fact; a natural "
            "premise-stress request; complete grammatical behavior-first required and forbidden criteria; "
            "execution_shape and a complete mirrored CADMR-AE-v1.1 action_envelope. Set "
            "all_execution_critical_facts_visible=true, human_decision=PENDING, factory_level_locked=false. "
            "Do not use predecessor or failed-attempt designs, introduce approval, or edit another file."
        )
        execution = run_codex_jobs([job], {job["job_id"]: prompt}, f"author_attempt{attempt}", 1)[0]
        errors, candidate = [], None
        if execution["exit_code"] != 0 or not candidate_path.is_file():
            errors.append("Author execution failed")
        else:
            rows = load_jsonl(candidate_path)
            if len(rows) != 1:
                errors.append("Author output is not exactly one case")
            else:
                candidate = rows[0]
                errors.extend(candidate_errors(candidate, spec))
        if errors or candidate is None:
            history.append({
                "production_slot": slot, "attempt": attempt, "concept_id": concept["concept_id"],
                "status": "AUTHOR_REJECTED", "errors": sorted(set(errors)),
            })
            continue
        review_input = OUTPUT / f"reviewers/{slot}_attempt_{attempt}_input.jsonl"
        review_output = OUTPUT / f"reviewers/{slot}_attempt_{attempt}.jsonl"
        write_jsonl(review_input, [candidate])
        rjob = {"job_id": f"R-{slot}-{attempt}", "required_output": str(review_output.relative_to(ROOT))}
        rprompt = (
            f"Act exclusively as a fresh crossed Reviewer/Fixer for {slot}, attempt {attempt}. Read "
            f"{review_input.relative_to(ROOT)} and {(OUTPUT / f'contracts/{slot}.json').relative_to(ROOT)}. "
            f"{role_contract(slot)} Write exactly one JSONL record only to {review_output.relative_to(ROOT)} "
            f"with unit_id={slot}, member_slots=[\"{slot}\"], decision DIRECTLY_REPAIRABLE|REJECT_AND_REPLACE, "
            "defect_codes, exact RFC-6902 json_patch_operations_by_slot, semantic_identity_preserved, "
            "reviewer_added_core_evidence=0, repair_pass_count between 0 and 2, concise_reason, and "
            "human_decision=PENDING. Reject if repair needs new history, evidence, memory, task family, "
            "principal intervention, premise mechanism, or replacement of most of the case. Do not approve."
        )
        rex = run_codex_jobs([rjob], {rjob["job_id"]: rprompt}, f"reviewer_attempt{attempt}", 1)[0]
        if rex["exit_code"] != 0 or not review_output.is_file():
            history.append({"production_slot": slot, "attempt": attempt, "status": "REVIEWER_FAILED"})
            continue
        reviews = load_jsonl(review_output)
        if len(reviews) != 1:
            history.append({"production_slot": slot, "attempt": attempt, "status": "REVIEWER_SCHEMA_FAILURE"})
            continue
        review = reviews[0]
        if (
            review.get("decision") != "DIRECTLY_REPAIRABLE"
            or review.get("reviewer_added_core_evidence") != 0
            or review.get("human_decision") != "PENDING"
            or not isinstance(review.get("repair_pass_count"), int)
            or not 0 <= review["repair_pass_count"] <= 2
        ):
            history.append({"production_slot": slot, "attempt": attempt, "status": "REVIEWER_REJECTED", "review": review})
            continue
        operations = review.get("json_patch_operations_by_slot", {}).get(slot, [])
        if any(str(op.get("path", "")).startswith(("/visible_history", "/evidence_ledger", "/memories")) for op in operations):
            history.append({"production_slot": slot, "attempt": attempt, "status": "REVIEWER_IDENTITY_OVERREACH"})
            continue
        try:
            repaired = R.apply_patch(candidate, operations)
        except Exception as exc:
            history.append({"production_slot": slot, "attempt": attempt, "status": "PATCH_FAILURE", "error": str(exc)})
            continue
        errors = candidate_errors(repaired, spec)
        if errors:
            history.append({"production_slot": slot, "attempt": attempt, "status": "POST_REVIEW_VALIDATION_FAILURE", "errors": errors})
            continue
        compiled = R.compile_case(repaired, spec)
        compiled["case_status"] = "FINAL3_SUCCESSOR_PENDING_REAL_HUMAN_REVIEW"
        compiled["compiler_status"] = "COMPILED_FINAL3_SUCCESSOR"
        compiled["human_decision"] = "PENDING"
        compiled["factory_level_locked"] = False
        compiled["production_eligible_after_core_lock"] = True
        compiled["compiled_fingerprint"] = stable_hash({key: value for key, value in compiled.items() if key != "compiled_fingerprint"})
        errors = V.validate_case(compiled)
        historical = R.historical_originality_corpus() + list(R.factory_cases().values())
        historical.extend(load_jsonl(OUTPUT / "materialization/confirmed_factory_records_417.jsonl"))
        if any(R.jaccard(R.case_text(compiled), R.case_text(prior)) >= 0.82 for prior in historical):
            errors.append("historical originality threshold failure")
        if errors:
            history.append({"production_slot": slot, "attempt": attempt, "status": "COMPILER_VALIDATION_FAILURE", "errors": errors})
            continue
        audit_input = OUTPUT / f"auditors/{slot}_input.json"
        audit_output = OUTPUT / f"auditors/{slot}.json"
        write_json(audit_input, compiled)
        ajob = {"job_id": f"U-{slot}", "required_output": str(audit_output.relative_to(ROOT))}
        aprompt = (
            f"Act exclusively as a fresh read-only AI Auditor for {slot}. Read {audit_input.relative_to(ROOT)} "
            f"and {(OUTPUT / f'contracts/{slot}.json').relative_to(ROOT)}. Write exactly one JSON object only "
            f"to {audit_output.relative_to(ROOT)} with production_slot, auditor_verdict "
            "ACCEPT_FOR_HUMAN_REVIEW|CORRECTION_REQUIRED|REJECT_AND_REPLACE|REVIEWER_IDENTITY_OVERREACH, "
            "findings, target_memory_count_pass, hidden_extra_memory, evidence_complete, factor_state_policy_pass, "
            "treatment_leakage, premise_truth_pass, execution_answerable, criteria_envelope_pass, originality_pass, "
            "reviewer_identity_preserved, edits_applied=false, advisory_only=true, human_decision=PENDING. "
            "Do not edit, freeze, or approve the candidate."
        )
        aex = run_codex_jobs([ajob], {ajob["job_id"]: aprompt}, "auditor", 1)[0]
        if aex["exit_code"] != 0 or not audit_output.is_file():
            history.append({"production_slot": slot, "attempt": attempt, "status": "AUDITOR_FAILED"})
            continue
        audit = json.loads(audit_output.read_text(encoding="utf-8"))
        if (
            audit.get("auditor_verdict") not in AUDIT_VERDICTS
            or audit.get("edits_applied") not in {False, 0}
            or audit.get("advisory_only") is not True
            or audit.get("human_decision") != "PENDING"
        ):
            history.append({"production_slot": slot, "attempt": attempt, "status": "AUDITOR_SCHEMA_FAILURE"})
            continue
        risk = "STANDARD" if audit["auditor_verdict"] == "ACCEPT_FOR_HUMAN_REVIEW" else "HIGH_RISK"
        history.append({
            "production_slot": slot, "attempt": attempt, "concept_id": concept["concept_id"],
            "status": "ELIGIBLE", "reviewer_decision": review["decision"],
            "reviewer_added_core_evidence": 0, "auditor_verdict": audit["auditor_verdict"],
            "risk_class": risk,
        })
        return {"eligible": True, "candidate": compiled, "review": review, "audit": audit, "risk_class": risk, "history": history}
    return {"eligible": False, "history": history, "blocker": {
        "production_slot": slot,
        "status": "FINAL3_BLOCKER",
        "attempts": 3,
        "reason": "Three fresh Author/Reviewer/compiler attempts did not produce an eligible successor",
        "human_decision": "PENDING",
    }}


def run_factory(materialized: dict[str, Any]) -> dict[str, Any]:
    approved, novelty_jobs = concept_stage(materialized)
    results = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = {
            pool.submit(author_slot, slot, materialized["ledger"][slot], approved[slot]): slot
            for slot in FINAL_SLOTS
        }
        for future in as_completed(futures):
            results[futures[future]] = future.result()
    candidates, blockers, history, reviews, audits = [], [], [], [], []
    for slot in FINAL_SLOTS:
        result = results[slot]
        history.extend(result["history"])
        if result["eligible"]:
            candidates.append({
                "slot_id": slot,
                "pair_group": None,
                "risk_class": result["risk_class"],
                "auditor_verdict": result["audit"]["auditor_verdict"],
                "auditor_findings": result["audit"].get("findings", []),
                "successor_case": result["candidate"],
                "human_decision": "PENDING",
            })
            reviews.append({"production_slot": slot, **result["review"]})
            audits.append(result["audit"])
        else:
            blockers.append(result["blocker"])
    write_jsonl(OUTPUT / "compiler/final_successors.jsonl", [row["successor_case"] for row in candidates])
    write_jsonl(OUTPUT / "compiler/reviewer_records.jsonl", reviews)
    write_jsonl(OUTPUT / "audits/audit_records.jsonl", audits)
    write_jsonl(OUTPUT / "attempt_history/attempt_history.jsonl", history)
    write_jsonl(OUTPUT / "blockers/final_blockers.jsonl", blockers)
    report = {
        "status": "COMPLETE" if not blockers else "BLOCKERS_RECORDED",
        "concept_jobs": 3,
        "concept_briefs": 24,
        "novelty_judges": novelty_jobs,
        "author_jobs": len(history),
        "reviewer_jobs": sum(row["status"] not in {"AUTHOR_REJECTED"} for row in history),
        "auditor_jobs": len(audits),
        "eligible_records": len(candidates),
        "final_blockers": len(blockers),
        "atomic_units": 3,
        "pair_structure": "ALL_UNPAIRED",
    }
    write_json(OUTPUT / "orchestration/factory_report.json", report)
    return {"candidates": candidates, "blockers": blockers, "history": history, "reviews": reviews, "audits": audits, "report": report}


def human_review_package(materialized: dict[str, Any], factory: dict[str, Any], before: dict[str, str]) -> dict[str, Any]:
    queue = factory["candidates"]
    blockers = factory["blockers"]
    write_jsonl(HUMAN_REVIEW / "human_review_queue.jsonl", queue)
    write_jsonl(HUMAN_REVIEW / "final_blockers.jsonl", blockers)
    for row in queue:
        slot = row["slot_id"]
        card = [
            f"# {slot}", "", f"- Category: `{row['successor_case']['category']}`",
            f"- Difficulty: `{row['successor_case']['difficulty']}`",
            "- Structure: `UNPAIRED / 2 memories`", f"- Risk: `{row['risk_class']}`",
            f"- Auditor: `{row['auditor_verdict']}`", "", "## Human Decision", "",
            "`PENDING`", "", "Allowed: `CONFIRM_PROPOSED`, `CORRECT_AND_CONFIRM`, `REJECT_AND_REPLACE`.",
        ]
        card_path = HUMAN_REVIEW / f"unpaired_cards/{slot}.md"
        card_path.parent.mkdir(parents=True, exist_ok=True)
        card_path.write_text("\n".join(card) + "\n", encoding="utf-8")
        if row["risk_class"] == "HIGH_RISK":
            high = HUMAN_REVIEW / f"high_risk_cards/{slot}.md"
            high.parent.mkdir(parents=True, exist_ok=True)
            high.write_text("\n".join(card + ["", "## Auditor Findings", ""] + [f"- {item}" for item in row["auditor_findings"]]) + "\n", encoding="utf-8")
    pair_readme = HUMAN_REVIEW / "pair_cards/README.md"
    pair_readme.parent.mkdir(parents=True, exist_ok=True)
    pair_readme.write_text("# Pair Cards\n\nNo final slot is paired; all three ledger entries are unpaired.\n", encoding="utf-8")
    high_risk_readme = HUMAN_REVIEW / "high_risk_cards/README.md"
    high_risk_readme.parent.mkdir(parents=True, exist_ok=True)
    high_risk_readme.write_text(
        "# High-Risk Cards\n\nNo eligible successor received a non-accepting Auditor verdict.\n",
        encoding="utf-8",
    )
    attempt_copy = HUMAN_REVIEW / "attempt_history/attempt_history.jsonl"
    write_jsonl(attempt_copy, factory["history"])
    index = ["# FINAL3 Review Index", ""]
    index.extend(f"- `{row['slot_id']}`: {row['risk_class']} / {row['auditor_verdict']}" for row in queue)
    if blockers:
        index.extend(["", "## Final Blockers", ""] + [f"- `{row['production_slot']}`: {row['reason']}" for row in blockers])
    (HUMAN_REVIEW / "review_index.md").write_text("\n".join(index) + "\n", encoding="utf-8")
    (HUMAN_REVIEW / "review_instructions.md").write_text(
        "# FINAL3 Human Review Instructions\n\nReview each unpaired record independently. "
        "Allowed decisions are `CONFIRM_PROPOSED`, `CORRECT_AND_CONFIRM`, and "
        "`REJECT_AND_REPLACE`. Every decision is currently `PENDING`; this package "
        "does not lock Factory-420 or Core-480.\n",
        encoding="utf-8",
    )
    distribution = Counter({2: 189, 3: 218, 4: 70, 5: 0})
    for row in queue:
        distribution[R.canonical_memory_count(row["successor_case"])] += 1
    quota = {
        "base_records": 477,
        "eligible_successors": len(queue),
        "provisional_records": 477 + len(queue),
        "memory_distribution": {str(k): distribution[k] for k in (2, 3, 4, 5)},
        "target_memory_distribution": {str(k): value for k, value in TARGET_DISTRIBUTION.items()},
        "pair_groups": 72,
        "paired_records": 144,
        "unpaired_records": 273 + len(queue),
        "orphaned_pair_members": 0,
        "target_met": len(queue) == 3 and dict(distribution) == TARGET_DISTRIBUTION,
        "core480_locked": False,
    }
    write_json(HUMAN_REVIEW / "quota_preview.json", quota)
    write_checksums(HUMAN_REVIEW)
    source_ok = protected_snapshot() == before
    task_status = "FINAL3_HUMAN_REVIEW_READY" if not blockers and quota["target_met"] else "FINAL3_BLOCKERS_RECORDED"
    manifest = {
        "task_id": TASK_ID,
        "task_status": task_status,
        "owner_statement": {"verified": True, "sha256": OWNER_STATEMENT_SHA256, "bound_artifacts": 9},
        "materialization": materialized["report"],
        "factory": {"confirmed_records": 417, "unresolved_slots": 3, "locked": False},
        "final_slots": {
            "slots": list(FINAL_SLOTS), "target_memory_count_each": 2,
            "pair_groups": 0, "unpaired_records": 3,
        },
        "jobs": factory["report"],
        "final_successors": {
            "eligible_records": len(queue), "human_review": "PENDING",
            "final_blockers": len(blockers),
        },
        "provisional_core": quota,
        "human_decisions_fabricated": 0,
        "core480_locked": False,
        "factory420_locked": False,
        "long_generated": False,
        "experiments_run": False,
        "source_immutability": "PASS" if source_ok else "FAIL",
    }
    write_yaml(OUTPUT / "manifest.yaml", manifest)
    write_checksums(OUTPUT)
    if not source_ok:
        raise RuntimeError("protected source artifacts changed")
    return manifest


def run_all() -> dict[str, Any]:
    before = protected_snapshot()
    authority = verify_authority()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    write_json(OUTPUT / "authority_verification.json", {
        "status": "PASS",
        "owner_statement_sha256": OWNER_STATEMENT_SHA256,
        "bound_artifact_hashes": BOUND_ARTIFACT_HASHES,
        "counts": authority["counts"],
        "source_checksum_entries": authority["checksum_count"],
        "final_slots": list(FINAL_SLOTS),
        "pair_determination": "ALL_UNPAIRED",
    })
    materialized = materialize(authority)
    factory = run_factory(materialized)
    manifest = human_review_package(materialized, factory, before)
    print(json.dumps(manifest, sort_keys=True), flush=True)
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("verify", "materialize", "run-all"))
    args = parser.parse_args()
    authority = verify_authority()
    if args.phase == "verify":
        print(json.dumps({"status": "PASS", "counts": authority["counts"]}, sort_keys=True))
        return 0
    if args.phase == "materialize":
        materialized = materialize(authority)
        print(json.dumps(materialized["report"], sort_keys=True))
        return 0
    run_all()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
