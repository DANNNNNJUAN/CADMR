#!/usr/bin/env python3
"""Run the owner-authorized FINAL21 successor factory."""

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
AUTHORITY = RELEASE / "memory_quota_autonomous_final_adjudication"
FINAL19 = RELEASE / "memory_quota_final19"
REAUTHOR = RELEASE / "memory_quota_reauthor166"
OUTPUT = RELEASE / "final21_successor_factory"
HUMAN_REVIEW = OUTPUT / "human_review"
TASK_ID = "BENCH-V28-CORE-PROD-FINAL21-SUCCESSOR-FACTORY"
CODEX = Path("/Applications/ChatGPT.app/Contents/Resources/codex")
CORE12 = RELEASE / "production_batches/core_prod_batch_001_12/locked/core_prod_batch_001_12_final.jsonl"
CORE48 = RELEASE / "production_waves/core_prod_wave_002_48/locked/wave_002_final_48.jsonl"
OWNER_STATEMENT_SHA256 = "3a4baba2df06bdd0fcfa268ec3bdedab6382ecc123b096e6a757e66768881f8a"
BOUND_HASHES = {
    "owner_confirm.jsonl": "516125ca31afe4828c35a3c8d8e8a40a3592965be024e954b430de5e4788e6b0",
    "owner_correct.jsonl": "423211e131d18179f3b086254ee3f97cd9ccc7d13b7d0c166b9233382734e94a",
    "owner_reject.jsonl": "62d480c3c115d197d763ce34a06f7e81718937c69fb3ff7769f1571fc3b57441",
    "final_blockers.jsonl": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
    "exact_patch_registry.jsonl": "e03a158cf543e60f44c7a47a67b3de7c4dd4c041fb7fd934776728de34440bad",
    "pair_atomic_decisions.jsonl": "00847d05628b1ed8b330c1a2ffad8040eedc83ef2fffacbc0ec7dc52214161ed",
    "f420_0290_final_candidate.json": "c8c6d482204fc256a8ee3275fc33ca5011332a052506e6a2d204c504693e2025",
    "quota_preview.json": "8cfedd582409620db892ee69921b6a7141bf9263ecce09689afd25745b9db42b",
    "consensus_report.json": "5e02541985a2d983f294bb36ee933ce720b1a97ea7976ffc6979100c8860f141",
}
EXPECTED_OWNER_COUNTS = {"confirm": 14, "correct": 4, "reject": 21, "blocker": 0, "patch_operations": 10}
TARGET_DISTRIBUTION = {2: 192, 3: 218, 4: 70, 5: 0}
AUDIT_VERDICTS = {"ACCEPT_FOR_HUMAN_REVIEW", "CORRECTION_REQUIRED", "REJECT_AND_REPLACE", "REVIEWER_IDENTITY_OVERREACH"}


def load_module(name: str, relative: str) -> Any:
    path = ROOT / relative
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {relative}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


R = load_module("mq_reauthor_final21", "CADMR-Bench/scripts/run_v28_core_memory_quota_reauthor166.py")
V = R.V


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stable_hash(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()).hexdigest()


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
    (root / "SHA256SUMS.txt").write_text("".join(f"{sha256(path)}  {path.relative_to(root)}\n" for path in files), encoding="utf-8")


def protected_snapshot() -> dict[str, str]:
    paths = []
    for root in (AUTHORITY, FINAL19, REAUTHOR):
        paths.extend(path for path in root.rglob("*") if path.is_file())
    paths.extend([R.FROZEN_418, R.PAIR016, CORE12, CORE48])
    for relative in (
        "writing/sections/03_cadmr_bench/merged_draft.md",
        "writing/sections/03_cadmr_bench/final.md",
        "references/references.bib",
    ):
        path = ROOT / relative
        if path.is_file():
            paths.append(path)
    return {str(path.relative_to(ROOT)): sha256(path) for path in sorted(set(paths))}


def verify_authority() -> dict[str, Any]:
    statement = AUTHORITY / "owner_adoption_statement.md"
    if not statement.is_file() or sha256(statement) != OWNER_STATEMENT_SHA256:
        raise RuntimeError("owner adoption statement hash mismatch")
    for name, digest in BOUND_HASHES.items():
        path = AUTHORITY / name
        if not path.is_file() or sha256(path) != digest:
            raise RuntimeError(f"owner package hash mismatch: {name}")
    confirm = load_jsonl(AUTHORITY / "owner_confirm.jsonl")
    correct = load_jsonl(AUTHORITY / "owner_correct.jsonl")
    reject = load_jsonl(AUTHORITY / "owner_reject.jsonl")
    blockers = load_jsonl(AUTHORITY / "final_blockers.jsonl")
    patches = load_jsonl(AUTHORITY / "exact_patch_registry.jsonl")
    actual = {
        "confirm": len(confirm), "correct": len(correct), "reject": len(reject),
        "blocker": len(blockers), "patch_operations": sum(len(row.get("patch_operations", [])) for row in patches),
    }
    if actual != EXPECTED_OWNER_COUNTS:
        raise RuntimeError(f"owner package count mismatch: {actual}")
    all_slots = [row["production_slot"] for row in confirm + correct + reject]
    if len(all_slots) != 39 or len(set(all_slots)) != 39:
        raise RuntimeError("owner package does not partition 39 unique slots")
    patch_slots = {row["production_slot"] for row in patches}
    if patch_slots != {row["production_slot"] for row in correct}:
        raise RuntimeError("exact patch registry does not match OWNER_CORRECT")
    if any(row.get("human_decision") != "PENDING" for row in confirm + correct + reject):
        raise RuntimeError("AI package contains a prefilled human decision")
    return {"confirm": confirm, "correct": correct, "reject": reject, "patches": patches, "counts": actual}


def current_candidate_map() -> dict[str, dict[str, Any]]:
    result = {}
    for name in ("existing_risk_queue_5.jsonl", "blocker_successor_queue.jsonl"):
        for row in load_jsonl(FINAL19 / f"final_human_review/{name}"):
            result[row["slot_id"]] = row["successor_case"]
    for row in load_jsonl(FINAL19 / "final_human_review/patch_review_queue.jsonl"):
        result[row["production_slot"]] = row["source_case"]
    result["F420-0290"] = json.loads((AUTHORITY / "f420_0290_final_candidate.json").read_text(encoding="utf-8"))
    return result


def pointer_get(document: Any, pointer: str) -> Any:
    current = document
    for part in R.pointer_parts(pointer):
        current = current[int(part)] if isinstance(current, list) else current[part]
    return current


def authorized_patch_operations(row: dict[str, Any], source: dict[str, Any]) -> list[dict[str, Any]]:
    operations = []
    for index, operation in enumerate(row.get("patch_operations", [])):
        op = operation.get("op")
        path = operation.get("path")
        if op not in {"replace", "add", "remove"} or not isinstance(path, str):
            raise RuntimeError(f"invalid authorized patch operation {row['production_slot']}:{index}")
        if op in {"replace", "remove"} and pointer_get(source, path) != operation.get("old_value"):
            raise RuntimeError(f"old value mismatch {row['production_slot']}:{path}")
        converted = {"op": op, "path": path}
        if op in {"replace", "add"}:
            converted["value"] = copy.deepcopy(operation["final_value"])
        operations.append(converted)
    return operations


def materialize(authority: dict[str, Any]) -> dict[str, Any]:
    candidates = current_candidate_map()
    reauthor_ledger = {row["slot_id"]: row for row in load_jsonl(REAUTHOR / "slot_ledger/successor_slots_166.jsonl")}
    reauthor_slots = set(reauthor_ledger)
    original = R.factory_cases()
    unchanged = [copy.deepcopy(case) for slot, case in sorted(original.items()) if slot not in reauthor_slots]
    frozen127 = load_jsonl(FINAL19 / "branch_a/frozen_bulk_confirm_successors.jsonl")
    if len(unchanged) != 254 or len(frozen127) != 127:
        raise RuntimeError("254 unchanged plus 127 prior freezes are not available")
    confirmations = []
    for decision in authority["confirm"]:
        slot = decision["production_slot"]
        source = copy.deepcopy(candidates[slot])
        if stable_hash(source) != decision["source_case_sha256"]:
            raise RuntimeError(f"OWNER_CONFIRM source hash mismatch: {slot}")
        errors = V.validate_case(source)
        if errors:
            raise RuntimeError(f"OWNER_CONFIRM validation failure {slot}: {errors}")
        source["human_decision"] = "CONFIRM_PROPOSED"
        source["case_status"] = "FINAL21_OWNER_CONFIRMED_CASE_LEVEL_FROZEN"
        source["counts_toward_final_480"] = False
        source["factory_level_locked"] = False
        source["final21_adoption_provenance"] = {"task_id": TASK_ID, "owner_statement_sha256": OWNER_STATEMENT_SHA256, "source_case_sha256": decision["source_case_sha256"], "semantic_changes": 0}
        confirmations.append(source)
    patch_by_slot = {row["production_slot"]: row for row in authority["patches"]}
    corrected = []
    application_records = []
    for decision in authority["correct"]:
        slot = decision["production_slot"]
        source = copy.deepcopy(candidates[slot])
        if stable_hash(source) != decision["source_case_sha256"]:
            raise RuntimeError(f"OWNER_CORRECT source hash mismatch: {slot}")
        patch = patch_by_slot[slot]
        operations = authorized_patch_operations(patch, source)
        patched = R.apply_patch(source, operations)
        compiled = R.compile_case(patched, reauthor_ledger[slot])
        compiled["human_decision"] = "CORRECT_AND_CONFIRM"
        compiled["case_status"] = "FINAL21_OWNER_CORRECTED_CASE_LEVEL_FROZEN"
        compiled["counts_toward_final_480"] = False
        compiled["factory_level_locked"] = False
        compiled["final21_adoption_provenance"] = {"task_id": TASK_ID, "owner_statement_sha256": OWNER_STATEMENT_SHA256, "source_case_sha256": decision["source_case_sha256"], "patch_registry_sha256": BOUND_HASHES["exact_patch_registry.jsonl"], "patch_operations": len(operations)}
        errors = V.validate_case(compiled)
        if errors:
            raise RuntimeError(f"OWNER_CORRECT validation failure {slot}: {errors}")
        corrected.append(compiled)
        application_records.append({"production_slot": slot, "operations_applied": len(operations), "source_case_sha256": stable_hash(source), "corrected_case_sha256": stable_hash(compiled), "status": "APPLIED_EXACTLY", "human_decision": "CORRECT_AND_CONFIRM"})
    combined = unchanged + frozen127 + confirmations + corrected
    by_slot = {row["slot_id"]: row for row in combined}
    reject_slots = {row["production_slot"] for row in authority["reject"]}
    if len(combined) != 399 or len(by_slot) != 399 or set(by_slot) & reject_slots:
        raise RuntimeError("materialized Factory composition is not 399 confirmed plus 21 unresolved")
    expected_distribution = Counter({2: 157, 3: 187, 4: 55})
    distribution = Counter(R.canonical_memory_count(case) for case in combined)
    if distribution != expected_distribution:
        raise RuntimeError(f"399-record memory distribution mismatch: {dict(distribution)}")
    out = OUTPUT / "materialization"
    write_jsonl(out / "confirmed_factory_records_399.jsonl", sorted(combined, key=lambda row: row["slot_id"]))
    write_jsonl(out / "new_owner_confirmed_18.jsonl", sorted(confirmations + corrected, key=lambda row: row["slot_id"]))
    write_jsonl(out / "owner_patch_application_records.jsonl", application_records)
    write_jsonl(out / "rejected_provenance_21.jsonl", ({"production_slot": row["production_slot"], "pair_id": row.get("pair_id"), "source_case": candidates[row["production_slot"]], "source_case_sha256": row["source_case_sha256"], "human_decision": "REJECT_AND_REPLACE", "replacement_required": True, "owner_statement_sha256": OWNER_STATEMENT_SHA256} for row in authority["reject"]))
    write_json(out / "materialization_report.json", {"status": "PASS", "owner_counts": authority["counts"], "factory_confirmed_records": 399, "factory_unresolved_slots": 21, "official_locked_core_records": 60, "substantively_complete_core_records": 459, "patches_applied": 10, "unauthorized_patches_applied": 0, "memory_distribution": {str(k): v for k, v in sorted(distribution.items())}})
    return {"confirmed": combined, "candidates": candidates, "reauthor_ledger": reauthor_ledger, "reject_slots": reject_slots}


def build_final21_ledger(authority: dict[str, Any], materialized: dict[str, Any]) -> list[dict[str, Any]]:
    prior = materialized["reauthor_ledger"]
    candidates = materialized["candidates"]
    ledger = []
    for decision in authority["reject"]:
        slot = decision["production_slot"]
        base = copy.deepcopy(prior[slot])
        failed = list(base.get("previous_failed_attempts", []))
        failed.append({"source_path": str((AUTHORITY / "owner_reject.jsonl").relative_to(ROOT)), "source_case_sha256": stable_hash(candidates[slot]), "skeleton": R.compact_skeleton(candidates[slot]), "owner_decision": "REJECT_AND_REPLACE"})
        prohibited = list(base.get("prohibited_semantic_skeletons", base.get("prohibited_predecessor_skeletons", [])))
        prohibited.append(R.compact_skeleton(candidates[slot]))
        base.update({
            "successor_uid_seed": f"cadmr-{slot.lower()}-final21",
            "previous_failed_attempts": failed,
            "previous_failed_attempt_count": len(failed),
            "prohibited_semantic_skeletons": prohibited,
            "current_rejected_candidate_sha256": stable_hash(candidates[slot]),
            "current_rejected_candidate_uid": candidates[slot].get("case_uid"),
            "owner_reject_list_sha256": BOUND_HASHES["owner_reject.jsonl"],
            "required_probe_count": 3,
            "required_probe_names": ["treatment_probe", "premise_probe", "execution_probe"],
            "all_execution_critical_facts_visible": True,
            "human_decision": "REJECT_AND_REPLACE",
        })
        ledger.append(base)
    ledger = sorted(ledger, key=lambda row: row["slot_id"])
    slots = [row["slot_id"] for row in ledger]
    pairs = Counter(row.get("pair_group") for row in ledger if row.get("pair_group"))
    if len(ledger) != 21 or len(set(slots)) != 21 or pairs != Counter({"PAIR-037": 2, "PAIR-069": 2}):
        raise RuntimeError(f"FINAL21 ledger composition mismatch: records={len(ledger)}, pairs={dict(pairs)}")
    if Counter(row["target_memory_count"] for row in ledger) != Counter({2: 17, 3: 4}):
        raise RuntimeError("FINAL21 target memory counts are not 17x2 plus 4x3")
    write_jsonl(OUTPUT / "slot_ledger/final21_successor_slots.jsonl", ledger)
    write_jsonl(OUTPUT / "slot_ledger/successor_slots_166.jsonl", ledger)
    write_json(OUTPUT / "slot_ledger/validation_report.json", {"status": "PASS", "unresolved_slots": 21, "atomic_units": 19, "paired_records": 4, "pair_groups": 2, "unpaired_records": 17, "duplicate_slots": 0, "missing_slots": 0, "orphaned_pair_members": 0, "target_memory_counts": {"2": 17, "3": 4}})
    return ledger


def run_codex_jobs(jobs: list[dict[str, Any]], prompts: dict[str, str], label: str, max_workers: int = 8) -> list[dict[str, Any]]:
    if not jobs:
        return []
    if not CODEX.is_file():
        raise RuntimeError("Codex CLI unavailable")
    if all((ROOT / job["required_output"]).is_file() for job in jobs):
        print(json.dumps({"status": "REUSED_CHECKPOINT", "label": label, "jobs": len(jobs)}, sort_keys=True), flush=True)
        return [
            {"job_id": str(job["job_id"]), "exit_code": 0, "log": "REUSED_CHECKPOINT"}
            for job in sorted(jobs, key=lambda row: str(row["job_id"]))
        ]
    logs = OUTPUT / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    def execute(job: dict[str, Any]) -> dict[str, Any]:
        job_id = str(job["job_id"])
        log = logs / f"{label}_{job_id}.log"
        completed = subprocess.run([str(CODEX), "-a", "never", "exec", "--ephemeral", "--skip-git-repo-check", "-s", "workspace-write", "-C", str(ROOT), prompts[job_id]], cwd=ROOT, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=7200, check=False)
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


def author_prompt(job: dict[str, Any], attempt: int, rejection_path: str | None) -> str:
    prior = f" Read {rejection_path} and create genuinely different designs; do not reskin failed attempts." if rejection_path else ""
    return (
        f"Act exclusively as isolated CADMR FINAL21 Author {job['job_id']} attempt {attempt}. Read {job['input_path']}, "
        "CADMR-Bench/scripts/run_v28_core_factory420_human_adoption_phase2.py, and only a few validated records in "
        f"{(OUTPUT / 'materialization/confirmed_factory_records_399.jsonl').relative_to(ROOT)} as schema examples. Author every assigned successor from first principles. "
        "Preserve exact slot, successor UID, category, difficulty, split, target memory count, and pair identity. Include natural visible history, visible evidence, exactly three probes, complete grammatical criteria, false-premise metadata, execution shape, and action envelope. "
        "No hidden memory, NOISE padding, predecessor/failed-attempt reskin, approval, or lock. Keep pair members together with equal memory count, one-to-one correspondence, one intervention, exact delta, matched task/output/difficulty, explicit invariants, and no unrelated differences. "
        f"Write JSONL cases only to {job['required_output']}; do not edit anything else.{prior}"
    )


def reviewer_prompt(job: dict[str, Any]) -> str:
    return (
        f"Act exclusively as crossed CADMR FINAL21 Reviewer/Fixer {job['job_id']}. Read {job['source_path']} and {job['ledger_path']}. "
        f"Write compact JSONL review records only to {job['required_output']} with unit_id, member_slots, decision DIRECTLY_REPAIRABLE|REJECT_AND_REPLACE, defect_codes, exact RFC-6902 json_patch_operations_by_slot, semantic_identity_preserved, reviewer_added_core_evidence=0, repair_pass_count<=2, concise_reason, human_decision=PENDING. "
        "Reject if repair needs new visible history, evidence, canonical memory, task family, principal intervention, premise mechanism, or replacement of most of the case. Do not rewrite a case, approve, freeze, or edit other files."
    )


def run_factory(ledger: list[dict[str, Any]]) -> dict[str, Any]:
    for directory in ("authors", "reviewers", "auditors", "compiler", "blockers", "orchestration", "logs"):
        (OUTPUT / directory).mkdir(parents=True, exist_ok=True)
    shards = R.shard_units(ledger, 8)
    mapping = {"A1": "B4", "A2": "B5", "A3": "B6", "A4": "B7", "A5": "B8", "A6": "B1", "A7": "B2", "A8": "B3"}
    jobs = []
    for index, rows in enumerate(shards, 1):
        author = f"A{index}"; path = OUTPUT / f"authors/{author}/attempt_1_ledger.jsonl"
        write_jsonl(path, rows)
        jobs.append({"job_id": author, "author_shard": author, "crossed_reviewer_shard": mapping[author], "records": len(rows), "atomic_units": len({R.unit_key(row) for row in rows}), "target_slots": [row["slot_id"] for row in rows], "input_path": str(path.relative_to(ROOT)), "required_output": str((path.parent / "attempt_1_candidate_cases.jsonl").relative_to(ROOT))})
    write_jsonl(OUTPUT / "orchestration/author_jobs.jsonl", jobs)
    old_output, old_run, old_author, old_reviewer, old_validate = R.OUTPUT, R.run_codex, R.author_prompt, R.reviewer_prompt, R.validate_candidate
    def dispatch(jobs_arg: list[dict[str, Any]], prompts: dict[str, str], role: str, attempt: int) -> list[dict[str, Any]]:
        return run_codex_jobs(jobs_arg, prompts, f"attempt{attempt}_{role}", 8)
    def safe_validate(case: dict[str, Any], ledger_map: dict[str, dict[str, Any]], predecessor: dict[str, Any]) -> list[str]:
        try: return old_validate(case, ledger_map, predecessor)
        except Exception as exc: return [f"candidate validator exception: {type(exc).__name__}: {exc}"]
    try:
        R.OUTPUT = OUTPUT; R.run_codex = dispatch; R.author_prompt = author_prompt; R.reviewer_prompt = reviewer_prompt; R.validate_candidate = safe_validate
        all_units = {R.unit_key(row) for row in ledger}; pending = set(all_units); accepted = {}; reviews = {}; attempts_used = 0
        for attempt in range(1, 4):
            if not pending: break
            attempts_used = attempt
            required_authors = {
                job["author_shard"]
                for job in jobs
                if any(
                    R.unit_key(row) in pending and row["slot_id"] in job["target_slots"]
                    for row in ledger
                )
            }
            reuse_authors = bool(required_authors) and all(
                (OUTPUT / f"authors/{author}/attempt_{attempt}_candidate_cases.jsonl").is_file()
                for author in required_authors
            )
            newly, attempt_reviews, failed = R.run_attempt(
                attempt,
                pending,
                reuse_existing_author_outputs=reuse_authors,
            )
            accepted.update(newly)
            for key, row in attempt_reviews.items():
                if key not in failed: reviews[key] = row
            pending = failed
    finally:
        R.OUTPUT, R.run_codex, R.author_prompt, R.reviewer_prompt, R.validate_candidate = old_output, old_run, old_author, old_reviewer, old_validate
    ledger_map = {row["slot_id"]: row for row in ledger}; by_unit = defaultdict(list)
    for row in ledger: by_unit[R.unit_key(row)].append(row["slot_id"])
    blockers = [{"unit_id": key, "target_slots": sorted(by_unit[key]), "status": "FINAL21_BLOCKER", "attempts": 3, "human_decision": "PENDING"} for key in sorted(pending)]
    compiled = []
    for slot, case in sorted(accepted.items()):
        final = R.compile_case(case, ledger_map[slot])
        final["case_status"] = "FINAL21_SUCCESSOR_PENDING_HUMAN_REVIEW"
        final["compiler_status"] = "COMPILED_FINAL21_SUCCESSOR"
        final["compiled_fingerprint"] = stable_hash({k: v for k, v in final.items() if k != "compiled_fingerprint"})
        errors = V.validate_case(final)
        if errors:
            key = R.unit_key(ledger_map[slot]); blockers.append({"unit_id": key, "target_slots": sorted(by_unit[key]), "status": "FINAL21_BLOCKER", "reason": "compiler validation", "errors": errors, "human_decision": "PENDING"})
        else: compiled.append(final)
    blocker_units = {row["unit_id"] for row in blockers}
    compiled = [case for case in compiled if R.unit_key(ledger_map[case["slot_id"]]) not in blocker_units]
    historical = (
        R.historical_originality_corpus()
        + list(R.factory_cases().values())
        + list(current_candidate_map().values())
    )
    duplicate_slots = set()
    for case in compiled:
        if any(R.jaccard(R.case_text(case), R.case_text(prior)) >= 0.82 for prior in historical): duplicate_slots.add(case["slot_id"])
    if duplicate_slots:
        units = {R.unit_key(ledger_map[slot]) for slot in duplicate_slots}
        for key in units: blockers.append({"unit_id": key, "target_slots": sorted(by_unit[key]), "status": "FINAL21_BLOCKER", "reason": "historical originality threshold", "human_decision": "PENDING"})
        compiled = [case for case in compiled if R.unit_key(ledger_map[case["slot_id"]]) not in units]
    blocker_map = {row["unit_id"]: row for row in blockers}; blockers = [blocker_map[key] for key in sorted(blocker_map)]
    write_jsonl(OUTPUT / "compiler/reviewer_final_successors.jsonl", compiled)
    write_jsonl(OUTPUT / "compiler/reviewer_records.jsonl", reviews.values())
    write_jsonl(OUTPUT / "blockers/final_blockers.jsonl", blockers)
    # Four read-only audit shards; negative verdicts remain advisory/high-risk.
    audit_shards = R.shard_units([ledger_map[case["slot_id"]] for case in compiled], 4)
    case_by_slot = {case["slot_id"]: case for case in compiled}; audit_jobs = []
    for index, rows in enumerate(audit_shards, 1):
        if not rows: continue
        job_id = f"C{index}"; directory = OUTPUT / f"auditors/{job_id}"
        source = directory / "input.jsonl"; led = directory / "ledger.jsonl"; out = directory / "audit.jsonl"
        write_jsonl(source, [case_by_slot[row["slot_id"]] for row in rows]); write_jsonl(led, rows)
        audit_jobs.append({"job_id": job_id, "source_path": str(source.relative_to(ROOT)), "ledger_path": str(led.relative_to(ROOT)), "required_output": str(out.relative_to(ROOT)), "slots": [row["slot_id"] for row in rows]})
    prompts = {job["job_id"]: f"Act exclusively as read-only advisory CADMR FINAL21 Auditor {job['job_id']}. Read {job['source_path']} and {job['ledger_path']}. Check target memory count, hidden memories, evidence completeness, state-policy validity, treatment leakage, premise truth, answerability, criteria/envelope integrity, pair correspondence/invariants, originality, and Reviewer identity. Write one JSONL record per slot only to {job['required_output']} with slot_id, pair_group, auditor_verdict in ACCEPT_FOR_HUMAN_REVIEW|CORRECTION_REQUIRED|REJECT_AND_REPLACE|REVIEWER_IDENTITY_OVERREACH, findings, edits_applied=false, human_decision=PENDING. Do not edit candidates or any other file." for job in audit_jobs}
    executions = {row["job_id"]: row for row in run_codex_jobs(audit_jobs, prompts, "auditor", 4)}
    audits = []
    for job in audit_jobs:
        path = ROOT / job["required_output"]
        if executions[job["job_id"]]["exit_code"] != 0 or not path.is_file():
            raise RuntimeError(f"FINAL21 Auditor failed: {job['job_id']}")
        rows = load_jsonl(path)
        if {row.get("slot_id") for row in rows} != set(job["slots"]):
            raise RuntimeError(f"FINAL21 Auditor coverage mismatch: {job['job_id']}")
        for row in rows:
            if row.get("auditor_verdict") not in AUDIT_VERDICTS or row.get("edits_applied") not in {False, 0} or row.get("human_decision") != "PENDING":
                raise RuntimeError(f"invalid Auditor record: {row.get('slot_id')}")
            audits.append(row)
    # Normalize pair risk to the higher-risk member without converting it to a human decision.
    risk_order = {"ACCEPT_FOR_HUMAN_REVIEW": 0, "CORRECTION_REQUIRED": 1, "REVIEWER_IDENTITY_OVERREACH": 2, "REJECT_AND_REPLACE": 3}
    by_pair = defaultdict(list)
    for row in audits:
        if row.get("pair_group"): by_pair[row["pair_group"]].append(row)
    for rows in by_pair.values():
        verdict = max((row["auditor_verdict"] for row in rows), key=lambda value: risk_order[value])
        for row in rows: row["auditor_verdict"] = verdict
    write_jsonl(OUTPUT / "compiler/auditor_records.jsonl", sorted(audits, key=lambda row: row["slot_id"]))
    report = {"status": "COMPLETE", "author_jobs_configured": 8, "reviewer_jobs_configured": 8, "auditor_jobs_configured": 4, "attempts_used": attempts_used, "eligible_successors": len(compiled), "final_blockers": sum(len(row["target_slots"]) for row in blockers), "reviewer_added_core_evidence": sum(row.get("reviewer_added_core_evidence", 0) for row in reviews.values()), "author_worker_invocations": len(list((OUTPUT / 'logs').glob('attempt*_authors_*.log'))), "reviewer_worker_invocations": len(list((OUTPUT / 'logs').glob('attempt*_reviewers_*.log'))), "auditor_worker_invocations": len(audit_jobs)}
    write_json(OUTPUT / "orchestration/factory_report.json", report)
    return {"compiled": compiled, "blockers": blockers, "audits": audits, "reviews": reviews, "report": report}


def finalize(materialized: dict[str, Any], ledger: list[dict[str, Any]], factory: dict[str, Any], before: dict[str, str]) -> dict[str, Any]:
    HUMAN_REVIEW.mkdir(parents=True, exist_ok=True)
    audit_by_slot = {row["slot_id"]: row for row in factory["audits"]}
    queue = []
    for case in factory["compiled"]:
        audit = audit_by_slot[case["slot_id"]]
        queue.append({"slot_id": case["slot_id"], "pair_group": case.get("pair_group"), "successor_case": case, "auditor_verdict": audit["auditor_verdict"], "auditor_findings": audit.get("findings", []), "risk_class": "STANDARD" if audit["auditor_verdict"] == "ACCEPT_FOR_HUMAN_REVIEW" else "HIGH_RISK", "human_decision": "PENDING"})
    write_jsonl(HUMAN_REVIEW / "human_review_queue.jsonl", queue)
    write_jsonl(HUMAN_REVIEW / "final_blockers.jsonl", factory["blockers"])
    for directory in ("pair_cards", "unpaired_cards", "high_risk_cards", "attempt_history"):
        (HUMAN_REVIEW / directory).mkdir(parents=True, exist_ok=True)
    by_pair = defaultdict(list)
    for row in queue:
        if row.get("pair_group"): by_pair[row["pair_group"]].append(row)
        else:
            case = row["successor_case"]
            (HUMAN_REVIEW / f"unpaired_cards/{row['slot_id']}.md").write_text(f"# {row['slot_id']}\n\n- Category: `{case.get('category')}`\n- Difficulty: `{case.get('difficulty')}`\n- Memories: `{len(case.get('memories', []))}`\n- Auditor: `{row['auditor_verdict']}`\n- Human decision: `PENDING`\n", encoding="utf-8")
        if row["risk_class"] == "HIGH_RISK":
            (HUMAN_REVIEW / f"high_risk_cards/{row['slot_id']}.md").write_text(f"# {row['slot_id']} High Risk\n\n- Auditor: `{row['auditor_verdict']}`\n- Human decision: `PENDING`\n\n```json\n{json.dumps(row.get('auditor_findings', []), indent=2)}\n```\n", encoding="utf-8")
    for pair, rows in by_pair.items():
        (HUMAN_REVIEW / f"pair_cards/{pair}.md").write_text(f"# {pair}\n\n- Members: `{', '.join(sorted(row['slot_id'] for row in rows))}`\n- Atomic decision required: `true`\n- Auditor verdicts: `{', '.join(sorted({row['auditor_verdict'] for row in rows}))}`\n- Human decision: `PENDING`\n", encoding="utf-8")
    for attempt in range(1, 4):
        path = OUTPUT / f"blockers/attempt_{attempt}_rejection_briefs.jsonl"
        if path.is_file():
            (HUMAN_REVIEW / f"attempt_history/attempt_{attempt}.jsonl").write_bytes(path.read_bytes())
    full = load_jsonl(CORE12) + load_jsonl(CORE48) + materialized["confirmed"] + factory["compiled"]
    distribution = Counter(R.canonical_memory_count(case) for case in full)
    pair_groups = Counter(case.get("pair_group") for case in full if case.get("pair_group"))
    paired_records = sum(pair_groups.values()); orphaned = sum(1 for count in pair_groups.values() if count != 2)
    factory_full = materialized["confirmed"] + factory["compiled"]
    factory_pairs = Counter(case.get("pair_group") for case in factory_full if case.get("pair_group"))
    factory_paired = sum(factory_pairs.values())
    factory_unpaired = len(factory_full) - factory_paired
    quota = {"final_records": len(full), "memory_distribution": {str(k): distribution.get(k, 0) for k in (2, 3, 4, 5)}, "target_memory_distribution": {str(k): v for k, v in TARGET_DISTRIBUTION.items()}, "pair_groups": len(factory_pairs), "paired_records": factory_paired, "unpaired_records": factory_unpaired, "locked_core_unpaired_records": 60, "total_core_unpaired_records": len(full) - paired_records, "orphaned_pair_members": orphaned, "all_successors_eligible": len(factory["compiled"]) == 21, "core480_locked": False}
    quota["status"] = "PASS" if len(full) == 480 and distribution == Counter(TARGET_DISTRIBUTION) and len(factory_pairs) == 72 and factory_paired == 144 and factory_unpaired == 276 and orphaned == 0 else "PARTIAL"
    write_json(HUMAN_REVIEW / "quota_preview.json", quota)
    (HUMAN_REVIEW / "review_index.md").write_text(f"# FINAL21 Human Review\n\n- Eligible successors: `{len(queue)}`\n- High-risk successors: `{sum(row['risk_class']=='HIGH_RISK' for row in queue)}`\n- Final blockers: `{sum(len(row['target_slots']) for row in factory['blockers'])}`\n- All human decisions: `PENDING`\n", encoding="utf-8")
    (HUMAN_REVIEW / "review_instructions.md").write_text("# Review Instructions\n\nAllowed decisions: `CONFIRM_PROPOSED`, `CORRECT_AND_CONFIRM`, `REJECT_AND_REPLACE`. Review pairs atomically. Do not edit source artifacts; return a checksum-bound reviewed queue.\n", encoding="utf-8")
    # Read-only central merger checks coverage and package consistency.
    merger_input = OUTPUT / "orchestration/merger_input.json"
    merger_output = OUTPUT / "orchestration/merger_report.json"
    write_json(merger_input, {"ledger": ledger, "queue": queue, "blockers": factory["blockers"], "quota": quota})
    job = {"job_id": "MERGER", "required_output": str(merger_output.relative_to(ROOT))}
    prompt = f"Act exclusively as the read-only CADMR FINAL21 central Merger. Read {merger_input.relative_to(ROOT)}. Verify exact 21-slot coverage, pair atomicity, queue/blocker partition, PENDING human decisions, and quota arithmetic. Write one JSON object only to {merger_output.relative_to(ROOT)} with status PASS|FAIL, ledger_records, eligible_records, blocker_records, pair_findings, quota_findings, conflicts, edits_applied=false. Do not edit any source or candidate."
    execution = run_codex_jobs([job], {"MERGER": prompt}, "merger", 1)[0]
    if execution["exit_code"] != 0 or not merger_output.is_file(): raise RuntimeError("FINAL21 central Merger failed")
    merger = json.loads(merger_output.read_text(encoding="utf-8"))
    if merger.get("edits_applied") not in {False, 0}: raise RuntimeError("FINAL21 Merger applied edits")
    write_checksums(HUMAN_REVIEW)
    source_ok = protected_snapshot() == before
    task_status = "FINAL21_HUMAN_REVIEW_READY"
    manifest = {"task_id": TASK_ID, "task_status": task_status, "owner_statement_sha256": OWNER_STATEMENT_SHA256, "materialization": {"confirm": 14, "correct": 4, "reject": 21, "patch_operations_applied": 10, "factory_confirmed_records": 399, "factory_unresolved_slots": 21, "official_locked_core_records": 60, "substantively_complete_core_records": 459}, "slot_ledger": {"records": 21, "atomic_units": 19, "paired_records": 4, "unpaired_records": 17}, "factory": {"confirmed_records": 399, "successor_slots": 21, "eligible_successors": len(factory["compiled"]), "final_blockers": sum(len(row["target_slots"]) for row in factory["blockers"]), "locked": False}, "jobs": factory["report"], "provisional_core": quota, "human_decisions_pending": len(queue), "long": {"generated": False}, "experiments": {"run": False}, "source_immutability": "PASS" if source_ok else "FAIL", "central_merger": merger}
    write_yaml(OUTPUT / "manifest.yaml", manifest)
    write_json(OUTPUT / "validation_report.json", {"status": "PASS" if source_ok else "FAIL", "source_immutability": manifest["source_immutability"], "owner_hashes_verified": True, "patch_operations_applied": 10, "unauthorized_patches_applied": 0, "core480_locked": False, "long_generated": False})
    write_checksums(OUTPUT)
    if not source_ok: raise RuntimeError("protected source changed")
    print(json.dumps({"status": task_status, "confirmed": 399, "ledger": 21, "eligible": len(factory["compiled"]), "blockers": manifest["factory"]["final_blockers"], "human_review": str(HUMAN_REVIEW.relative_to(ROOT)), "quota": quota}, sort_keys=True))
    return manifest


def run_all() -> None:
    before = protected_snapshot()
    authority = verify_authority()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    write_json(OUTPUT / "authority_verification.json", {"status": "PASS", "owner_statement_sha256": OWNER_STATEMENT_SHA256, "bound_hashes": BOUND_HASHES, "counts": authority["counts"], "verbatim_owner_adoption_received": True})
    materialized = materialize(authority)
    ledger = build_final21_ledger(authority, materialized)
    factory = run_factory(ledger)
    finalize(materialized, ledger, factory, before)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("verify", "materialize", "run-all"))
    args = parser.parse_args()
    authority = verify_authority()
    if args.phase == "verify":
        print(json.dumps({"status": "PASS", "owner_statement_sha256": OWNER_STATEMENT_SHA256, "counts": authority["counts"]}, sort_keys=True)); return 0
    before = protected_snapshot()
    materialized = materialize(authority)
    ledger = build_final21_ledger(authority, materialized)
    if args.phase == "materialize":
        print(json.dumps({"status": "PASS", "confirmed": 399, "ledger": len(ledger)}, sort_keys=True)); return 0
    factory = run_factory(ledger)
    finalize(materialized, ledger, factory, before)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
