#!/usr/bin/env python3
"""Converge the final 21 CADMR Core v28 Factory slots into an owner package."""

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
SOURCE = RELEASE / "final21_successor_factory"
OUTPUT = RELEASE / "final21_convergence"
TASK_ID = "BENCH-V28-CORE-PROD-FINAL21-CONVERGENCE"
CODEX = Path("/Applications/ChatGPT.app/Contents/Resources/codex")
QUEUE = SOURCE / "human_review/human_review_queue.jsonl"
BLOCKERS = SOURCE / "human_review/final_blockers.jsonl"
LEDGER = SOURCE / "slot_ledger/final21_successor_slots.jsonl"
CONFIRMED = SOURCE / "materialization/confirmed_factory_records_399.jsonl"
CORE12 = RELEASE / "production_batches/core_prod_batch_001_12/locked/core_prod_batch_001_12_final.jsonl"
CORE48 = RELEASE / "production_waves/core_prod_wave_002_48/locked/wave_002_final_48.jsonl"
BLOCKER_SLOTS = ("F420-0184", "F420-0245", "F420-0246")
RECOMMENDATIONS = {"RECOMMEND_CONFIRM", "RECOMMEND_CORRECT", "RECOMMEND_REJECT"}
AUDIT_VERDICTS = {"ACCEPT_FOR_HUMAN_REVIEW", "CORRECTION_REQUIRED", "REJECT_AND_REPLACE", "REVIEWER_IDENTITY_OVERREACH"}
TARGET_DISTRIBUTION = {2: 192, 3: 218, 4: 70, 5: 0}
EXPECTED_HASHES = {
    "SHA256SUMS.txt": "30fbe6398b0508ea8ae370f6527abc140ce07958bc5f2190cbcde1a61345d73a",
    "manifest.yaml": "2473179c9e39d61e19c0f34c4a90c2749d400f70158e1283da0f988d679857c2",
    "human_review/SHA256SUMS.txt": "2d376da2858ca1907de11624750c3cfe7a75d5b4df0c335597fe7c3f258ab6e9",
    "human_review/human_review_queue.jsonl": "8749469438de1788be839f49f7116441dca3bf737c575b530c5dcc1cfb787f7b",
    "human_review/final_blockers.jsonl": "89f406be93e12d33efb536ced5b29c77f8ad858fe74c9d238a7f6a3c95abd83f",
    "human_review/quota_preview.json": "2e2931d218eb9d96d067de281e63b92568653f0b023c0fee2670d3c9cfe1a5fa",
    "slot_ledger/final21_successor_slots.jsonl": "3ebfc06fb2ed800f70e99a6a26aa279b200d8144112750c30d7f6fd4e8ecb040",
    "materialization/confirmed_factory_records_399.jsonl": "675e4cd5531c73ef0f5627407793bc2adaf437fc65a51634ebf97cedf97394d1",
    "compiler/reviewer_final_successors.jsonl": "2249b8a1b891d5efbe61a8288e60a0af8a034fa697086a8c3892fd817912d5c0",
}


def load_module(name: str, relative: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {relative}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


R = load_module("final21_convergence_reauthor", "CADMR-Bench/scripts/run_v28_core_memory_quota_reauthor166.py")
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


def source_snapshot() -> dict[str, str]:
    return {str(path.relative_to(ROOT)): sha256(path) for path in sorted(SOURCE.rglob("*")) if path.is_file()}


def verify_checksum_file(root: Path) -> int:
    sums = {}
    for line in (root / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        sums[name] = digest
    actual = {str(path.relative_to(root)) for path in root.rglob("*") if path.is_file() and path.name != "SHA256SUMS.txt"}
    if set(sums) != actual:
        raise RuntimeError(f"checksum inventory mismatch: {root.relative_to(ROOT)}")
    bad = [name for name, digest in sums.items() if sha256(root / name) != digest]
    if bad:
        raise RuntimeError(f"checksum mismatch: {bad}")
    return len(sums)


def verify_inputs() -> dict[str, Any]:
    for name, digest in EXPECTED_HASHES.items():
        path = SOURCE / name
        if not path.is_file() or sha256(path) != digest:
            raise RuntimeError(f"Final21 authority hash mismatch: {name}")
    checksum_counts = {"root": verify_checksum_file(SOURCE), "human_review": verify_checksum_file(SOURCE / "human_review")}
    manifest = yaml.safe_load((SOURCE / "manifest.yaml").read_text(encoding="utf-8"))
    queue = load_jsonl(QUEUE)
    blockers = load_jsonl(BLOCKERS)
    ledger_rows = load_jsonl(LEDGER)
    ledger = {row["slot_id"]: row for row in ledger_rows}
    confirmed = load_jsonl(CONFIRMED)
    quota = json.loads((SOURCE / "human_review/quota_preview.json").read_text(encoding="utf-8"))
    if manifest["factory"] != {"confirmed_records": 399, "successor_slots": 21, "eligible_successors": 18, "final_blockers": 3, "locked": False}:
        raise RuntimeError("Final21 manifest factory authority mismatch")
    if len(queue) != 18 or len({row["slot_id"] for row in queue}) != 18 or any(row.get("human_decision") != "PENDING" for row in queue):
        raise RuntimeError("Final21 review queue is not exactly 18 unique PENDING records")
    if len(confirmed) != 399:
        raise RuntimeError("Final21 confirmed Factory count is not 399")
    blocker_slots = sorted(slot for row in blockers for slot in row.get("target_slots", []))
    if blocker_slots != list(BLOCKER_SLOTS):
        raise RuntimeError(f"Final21 blocker slots mismatch: {blocker_slots}")
    if quota["final_records"] != 477 or quota["memory_distribution"] != {"2": 189, "3": 218, "4": 70, "5": 0}:
        raise RuntimeError("Final21 provisional quota is not 477 with 189/218/70/0")
    for slot in BLOCKER_SLOTS:
        spec = ledger[slot]
        if spec["target_memory_count"] != 2 or spec.get("pair_group") is not None or spec.get("pair_role") is not None:
            raise RuntimeError(f"blocker identity mismatch: {slot}")
    pair_determination = {"F420-0245_F420-0246_atomic_pair": False, "reason": "Both authoritative ledger entries are unpaired with null pair_group and pair_role."}
    return {"manifest": manifest, "queue": queue, "blockers": blockers, "ledger": ledger, "confirmed": confirmed, "quota": quota, "checksum_counts": checksum_counts, "pair_determination": pair_determination, "status": "PASS"}


def run_codex_jobs(jobs: list[dict[str, Any]], prompts: dict[str, str], label: str, max_workers: int) -> list[dict[str, Any]]:
    if not jobs:
        return []
    if not CODEX.is_file():
        raise RuntimeError("Codex CLI unavailable")
    if all((ROOT / job["required_output"]).is_file() for job in jobs):
        print(json.dumps({"status": "REUSED_CHECKPOINT", "label": label, "jobs": len(jobs)}, sort_keys=True), flush=True)
        return [{"job_id": str(job["job_id"]), "exit_code": 0, "log": "REUSED_CHECKPOINT"} for job in jobs]
    logs = OUTPUT / "logs"
    logs.mkdir(parents=True, exist_ok=True)

    def execute(job: dict[str, Any]) -> dict[str, Any]:
        job_id = str(job["job_id"])
        log = logs / f"{label}_{job_id}.log"
        completed = subprocess.run(
            [str(CODEX), "-a", "never", "exec", "--ephemeral", "--skip-git-repo-check", "-s", "workspace-write", "-C", str(ROOT), prompts[job_id]],
            cwd=ROOT, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=7200, check=False,
        )
        log.write_text(completed.stdout, encoding="utf-8")
        return {"job_id": job_id, "exit_code": completed.returncode, "log": str(log.relative_to(ROOT))}

    results = []
    with ThreadPoolExecutor(max_workers=min(max_workers, len(jobs))) as pool:
        futures = {pool.submit(execute, job): job for job in jobs}
        for future in as_completed(futures):
            result = future.result(); results.append(result)
            print(json.dumps({"status": "JOB_COMPLETE", "label": label, **result}, sort_keys=True), flush=True)
    return sorted(results, key=lambda row: row["job_id"])


def pointer_value(document: Any, pointer: str) -> Any:
    current = document
    for part in R.pointer_parts(pointer):
        current = current[int(part)] if isinstance(current, list) else current[part]
    return current


def normalize_queue_row(row: dict[str, Any]) -> dict[str, Any]:
    case = row["successor_case"]
    return {"production_slot": row["slot_id"], "case_uid": case["case_uid"], "pair_id": row.get("pair_group"), "source_case_sha256": stable_hash(case), "source_case": case, "prior_auditor_verdict": row.get("auditor_verdict"), "prior_auditor_findings": row.get("auditor_findings", [])}


def base_confirmed_distribution(authority: dict[str, Any]) -> Counter[int]:
    source = Counter({int(k): int(v) for k, v in authority["quota"]["memory_distribution"].items()})
    pending = Counter(R.canonical_memory_count(row["successor_case"]) for row in authority["queue"])
    return source - pending


def has_exact_probes(case: dict[str, Any]) -> bool:
    return set(case.get("probes", {})) == {"treatment_probe", "premise_probe", "execution_probe"}


def shard_atomic(rows: list[dict[str, Any]], count: int) -> list[list[dict[str, Any]]]:
    units: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        units[str(row.get("pair_id") or row["production_slot"])].append(row)
    shards = [[] for _ in range(count)]
    for unit in sorted(units.values(), key=lambda value: (-len(value), value[0]["production_slot"])):
        target = min(range(count), key=lambda index: len(shards[index]))
        shards[target].extend(unit)
    return shards


def validate_recommendations(path: Path, inputs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    expected = {row["production_slot"]: row for row in inputs}
    rows = load_jsonl(path)
    if len(rows) != len(expected) or {row.get("production_slot") for row in rows} != set(expected):
        raise RuntimeError(f"adjudicator coverage mismatch: {path.relative_to(ROOT)}")
    for row in rows:
        source = expected[row["production_slot"]]
        if row.get("recommendation") not in RECOMMENDATIONS or row.get("case_uid") != source["case_uid"] or row.get("source_case_sha256") != source["source_case_sha256"]:
            raise RuntimeError(f"invalid adjudication authority: {row.get('production_slot')}")
        if row.get("human_decision") != "PENDING" or row.get("edits_applied") not in {False, 0}:
            raise RuntimeError(f"adjudicator modified human authority: {row.get('production_slot')}")
        if row["recommendation"] == "RECOMMEND_CORRECT" and not isinstance(row.get("exact_patch"), dict):
            row["recommendation"] = "RECOMMEND_REJECT"; row["exact_patch"] = None
    return sorted(rows, key=lambda row: row["production_slot"])


def validate_patch_local(patch: dict[str, Any], source: dict[str, Any]) -> list[str]:
    errors = []
    required = {"case_uid", "production_slot", "pair_id", "source_case_sha256", "patch_operations", "deterministic_rebuild_paths", "semantic_identity_preserved", "new_history_events", "new_evidence_items", "target_memory_count_preserved"}
    if not required <= set(patch): errors.append("missing patch fields")
    if patch.get("source_case_sha256") != source["source_case_sha256"]: errors.append("source hash mismatch")
    if patch.get("semantic_identity_preserved") is not True or patch.get("new_history_events") != 0 or patch.get("new_evidence_items") != 0 or patch.get("target_memory_count_preserved") is not True: errors.append("bounded patch invariants fail")
    operations = patch.get("patch_operations")
    if not isinstance(operations, list) or not operations: return errors + ["empty patch operations"]
    executable = []
    for index, op in enumerate(operations):
        if op.get("op") not in {"add", "replace", "remove"} or not isinstance(op.get("path"), str): errors.append(f"operation {index}: invalid op/path"); continue
        if str(op["path"]).startswith(("/visible_history", "/evidence_ledger", "/memories")): errors.append(f"operation {index}: protected semantic path")
        if not isinstance(op.get("reason"), str) or not op["reason"].strip() or op.get("dependency_class") not in {"PRIMARY", "MIRROR"} or not isinstance(op.get("evidence_ids"), list): errors.append(f"operation {index}: incomplete rationale")
        if op["op"] in {"replace", "remove"}:
            try:
                if pointer_value(source["source_case"], op["path"]) != op.get("old_value"): errors.append(f"operation {index}: old value mismatch")
            except Exception: errors.append(f"operation {index}: path missing")
        if op["op"] != "remove" and "final_value" not in op: errors.append(f"operation {index}: missing final value")
        executable.append({"op": op["op"], "path": op["path"], **({} if op["op"] == "remove" else {"value": op.get("final_value")})})
    if not errors:
        try:
            repaired = R.apply_patch(source["source_case"], executable)
            if len(repaired.get("memories", [])) != len(source["source_case"].get("memories", [])): errors.append("memory count changed")
            errors.extend(V.validate_case(repaired))
        except Exception as exc: errors.append(f"patch simulation failed: {exc}")
    return errors


def branch_a(authority: dict[str, Any]) -> dict[str, Any]:
    root = OUTPUT / "branch_a_final18"
    inputs = [normalize_queue_row(row) for row in authority["queue"]]
    jobs, prompts = [], {}
    for index, rows in enumerate(shard_atomic(inputs, 4), 1):
        input_path = root / f"adjudicators/J{index}/input.jsonl"; output_path = root / f"adjudicators/J{index}/recommendations.jsonl"
        write_jsonl(input_path, rows)
        job = {"job_id": f"A-J{index}", "required_output": str(output_path.relative_to(ROOT)), "input_path": str(input_path.relative_to(ROOT)), "rows": rows}
        jobs.append(job)
        prompts[job["job_id"]] = (
            f"Act exclusively as independent read-only CADMR Final18 adjudicator J{index}. Read {job['input_path']}. Keep pair members atomic. "
            f"Write one JSONL recommendation per record only to {job['required_output']} with production_slot, case_uid, pair_id, source_case_sha256, "
            "recommendation RECOMMEND_CONFIRM|RECOMMEND_CORRECT|RECOMMEND_REJECT, findings, concise_basis, confidence HIGH|MEDIUM|LOW, exact_patch or null, edits_applied=false, human_decision=PENDING. "
            "Inspect visible history, exact memory count, hidden memories, factors/states/policies, all three probes, execution evidence, criteria, envelope, Reviewer changes, originality, and pair contracts. "
            "A correction must use the exact requested patch schema, add no history/evidence, preserve memory count and semantic identity, and contain exact non-guessed old/final values. Do not edit sources or approve anything."
        )
    executions = {row["job_id"]: row for row in run_codex_jobs(jobs, prompts, "branch_a_adjudicator", 4)}
    recommendations = []
    for job in jobs:
        if executions[job["job_id"]]["exit_code"] != 0 or not (ROOT / job["required_output"]).is_file(): raise RuntimeError(f"Branch A worker failed: {job['job_id']}")
        recommendations.extend(validate_recommendations(ROOT / job["required_output"], job["rows"]))
    source_by_slot = {row["production_slot"]: row for row in inputs}
    proposals = []
    for row in recommendations:
        patch = copy.deepcopy(row.get("exact_patch")) if row["recommendation"] == "RECOMMEND_CORRECT" else None
        if not isinstance(patch, dict): continue
        patch.update({"case_uid": row["case_uid"], "production_slot": row["production_slot"], "pair_id": row.get("pair_id"), "source_case_sha256": row["source_case_sha256"], "semantic_identity_preserved": True, "new_history_events": 0, "new_evidence_items": 0, "target_memory_count_preserved": True, "human_decision": "PENDING", "patches_applied": 0})
        errors = validate_patch_local(patch, source_by_slot[row["production_slot"]])
        if errors:
            row["recommendation"] = "RECOMMEND_REJECT"; row["exact_patch"] = None; row.setdefault("findings", []).extend(errors)
        else: proposals.append(patch)
    proposal_path = root / "patch_validation/proposals.jsonl"; source_path = root / "patch_validation/sources.jsonl"
    write_jsonl(proposal_path, proposals); write_jsonl(source_path, inputs)
    validator_jobs, validator_prompts = [], {}
    for role in ("P1", "P2"):
        out = root / f"patch_validation/{role}.jsonl"
        job = {"job_id": f"A-{role}", "required_output": str(out.relative_to(ROOT))}; validator_jobs.append(job)
        dimension = "semantic validity and evidence-grounded identity preservation" if role == "P1" else "schema, old values, dependencies, target count, and pair atomicity"
        validator_prompts[job["job_id"]] = f"Act exclusively as independent patch validator {role}. Read {proposal_path.relative_to(ROOT)} and {source_path.relative_to(ROOT)}. Validate {dimension}. Write one JSONL record per proposal only to {out.relative_to(ROOT)} with production_slot, verdict PASS|FAIL, findings, edits_applied=false, human_decision=PENDING. Do not apply a patch."
    verdicts: dict[str, dict[str, str]] = defaultdict(dict)
    if proposals:
        vex = {row["job_id"]: row for row in run_codex_jobs(validator_jobs, validator_prompts, "branch_a_patch_validator", 2)}
        expected = {row["production_slot"] for row in proposals}
        for job, role in zip(validator_jobs, ("P1", "P2")):
            path = ROOT / job["required_output"]
            if vex[job["job_id"]]["exit_code"] != 0 or not path.is_file(): raise RuntimeError(f"Branch A patch validator failed: {role}")
            rows = load_jsonl(path)
            if {row.get("production_slot") for row in rows} != expected: raise RuntimeError(f"Branch A patch validator coverage mismatch: {role}")
            for row in rows:
                if row.get("edits_applied") not in {False, 0} or row.get("human_decision") != "PENDING": raise RuntimeError("patch validator modified authority")
                verdicts[row["production_slot"]][role] = row.get("verdict")
    eligible = [row for row in proposals if verdicts[row["production_slot"]] == {"P1": "PASS", "P2": "PASS"}]
    eligible_slots = {row["production_slot"] for row in eligible}
    for row in recommendations:
        if row["recommendation"] == "RECOMMEND_CORRECT" and row["production_slot"] not in eligible_slots:
            row["recommendation"] = "RECOMMEND_REJECT"; row["exact_patch"] = None
    by_pair: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in recommendations:
        if row.get("pair_id"): by_pair[str(row["pair_id"])].append(row)
    for pair, rows in by_pair.items():
        if len(rows) != 2: raise RuntimeError(f"Branch A orphaned pair: {pair}")
        if len({row["recommendation"] for row in rows}) != 1:
            for row in rows: row["recommendation"] = "RECOMMEND_REJECT"; row["exact_patch"] = None
            eligible = [patch for patch in eligible if patch["pair_id"] != pair]
    write_jsonl(root / "final_recommendations.jsonl", sorted(recommendations, key=lambda row: row["production_slot"]))
    write_jsonl(root / "exact_patch_registry.jsonl", sorted(eligible, key=lambda row: row["production_slot"]))
    report = {"status": "COMPLETE", "adjudicator_shards": 4, "records": 18, "recommendations": dict(Counter(row["recommendation"] for row in recommendations)), "patch_operations": sum(len(row["patch_operations"]) for row in eligible), "patch_validators": 2}
    write_json(root / "state.json", report)
    return {"status": "COMPLETE", "recommendations": recommendations, "patches": eligible, "report": report}


def blocker_concepts(authority: dict[str, Any]) -> tuple[dict[str, list[dict[str, Any]]], dict[str, list[dict[str, Any]]]]:
    root = OUTPUT / "branch_b_final3"
    write_json(root / "pair_determination.json", authority["pair_determination"])
    jobs, prompts = [], {}
    for slot in BLOCKER_SLOTS:
        contract = root / f"contracts/{slot}.json"; out = root / f"concepts/{slot}.jsonl"
        write_json(contract, authority["ledger"][slot])
        job = {"job_id": f"B-C-{slot}", "required_output": str(out.relative_to(ROOT)), "contract": str(contract.relative_to(ROOT)), "slot": slot}; jobs.append(job)
        prompts[job["job_id"]] = f"Act exclusively as fresh concept designer for {slot}. Read {job['contract']}. Produce exactly eight distinct two-memory concept briefs as JSONL only to {job['required_output']}, IDs {slot}-C01 through {slot}-C08. Each needs concept_id, task_family, central_scenario, two_memory_roles, visible_execution_evidence, false_premise, execution_artifact, semantic_signature, originality_rationale, prohibited_structure_check. Avoid every predecessor/failed-attempt skeleton, hidden third memory, assembly, routing, selection, hold/release, and option elimination. Do not author or approve a case."
    executions = {row["job_id"]: row for row in run_codex_jobs(jobs, prompts, "branch_b_concepts", 3)}
    concepts = {}
    for job in jobs:
        path = ROOT / job["required_output"]
        if executions[job["job_id"]]["exit_code"] != 0 or not path.is_file(): raise RuntimeError(f"concept worker failed: {job['slot']}")
        rows = load_jsonl(path); expected = {f"{job['slot']}-C{i:02d}" for i in range(1, 9)}
        if len(rows) != 8 or {row.get("concept_id") for row in rows} != expected: raise RuntimeError(f"concept coverage mismatch: {job['slot']}")
        concepts[job["slot"]] = rows
    judge_jobs, judge_prompts = [], {}
    for slot in BLOCKER_SLOTS:
        for role in ("N1", "N2"):
            out = root / f"novelty/{slot}_{role}.jsonl"
            job = {"job_id": f"B-{slot}-{role}", "required_output": str(out.relative_to(ROOT)), "slot": slot, "role": role}; judge_jobs.append(job)
            judge_prompts[job["job_id"]] = f"Act exclusively as independent novelty judge {role} for {slot}. Read {(root / f'concepts/{slot}.jsonl').relative_to(ROOT)} and {(root / f'contracts/{slot}.json').relative_to(ROOT)}. Write exactly eight JSONL verdicts only to {out.relative_to(ROOT)} with concept_id, verdict APPROVE|REJECT, findings, predecessor_reskin, failed_attempt_reskin, hidden_third_memory, prohibited_structure, missing_execution_evidence. Approve only when every risk flag is false. Do not edit concepts."
    jex = {row["job_id"]: row for row in run_codex_jobs(judge_jobs, judge_prompts, "branch_b_novelty", 6)}
    approvals: dict[str, dict[str, dict[str, str]]] = defaultdict(lambda: defaultdict(dict))
    judge_rows: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for job in judge_jobs:
        path = ROOT / job["required_output"]
        if jex[job["job_id"]]["exit_code"] != 0 or not path.is_file(): raise RuntimeError(f"novelty judge failed: {job['job_id']}")
        rows = load_jsonl(path); expected = {row["concept_id"] for row in concepts[job["slot"]]}
        if {row.get("concept_id") for row in rows} != expected: raise RuntimeError(f"novelty coverage mismatch: {job['job_id']}")
        judge_rows[job["slot"]].extend(rows)
        for row in rows: approvals[job["slot"]][row["concept_id"]][job["role"]] = row.get("verdict")
    approved = {slot: [row for row in concepts[slot] if approvals[slot][row["concept_id"]] == {"N1": "APPROVE", "N2": "APPROVE"}] for slot in BLOCKER_SLOTS}
    return approved, judge_rows


def author_blocker(slot: str, spec: dict[str, Any], concepts: list[dict[str, Any]]) -> dict[str, Any]:
    root = OUTPUT / "branch_b_final3"
    predecessor = R.factory_cases()[slot]
    ledger = {slot: spec}
    history = []
    if not concepts:
        return {"eligible": False, "blocker": {"production_slot": slot, "status": "FINAL_CONVERGENCE_BLOCKER", "reason": "No concept passed both novelty judges", "human_decision": "PENDING"}, "history": history}
    for attempt in range(1, 4):
        concept = concepts[min(attempt - 1, len(concepts) - 1)]
        selected = root / f"selected/{slot}_attempt_{attempt}.json"; candidate_path = root / f"authors/{slot}_attempt_{attempt}.jsonl"
        write_json(selected, concept)
        job = {"job_id": f"B-A-{slot}-{attempt}", "required_output": str(candidate_path.relative_to(ROOT))}
        prompt = f"Act exclusively as fresh CADMR Author for {slot}, attempt {attempt}. Read {(root / f'contracts/{slot}.json').relative_to(ROOT)} and {selected.relative_to(ROOT)} plus the canonical validator CADMR-Bench/scripts/run_v28_core_factory420_human_adoption_phase2.py. Author exactly one complete JSON case as one JSONL line only to {candidate_path.relative_to(ROOT)}. Preserve exact case_uid {spec['successor_uid_seed']}, slot, category {spec['category']}, difficulty {spec['difficulty']}, split {spec['split']}, unpaired identity, exactly two canonical memories, exactly treatment/premise/execution probes, visible execution-critical evidence, natural premise stress, complete behavior-first criteria and CADMR-AE-v1.1 action envelope. No hidden third memory, prohibited structure, reskin, approval, or lock."
        execution = run_codex_jobs([job], {job["job_id"]: prompt}, f"branch_b_author_attempt{attempt}", 1)[0]
        errors, candidate = [], None
        if execution["exit_code"] != 0 or not candidate_path.is_file(): errors.append("Author execution failed")
        else:
            rows = load_jsonl(candidate_path)
            if len(rows) != 1: errors.append("Author output is not exactly one case")
            else:
                candidate = rows[0]; errors.extend(R.validate_candidate(candidate, ledger, predecessor))
                if len(candidate.get("memories", [])) != 2: errors.append("not exactly two canonical memories")
                if not has_exact_probes(candidate): errors.append("probe contract mismatch")
        if errors or candidate is None:
            history.append({"production_slot": slot, "attempt": attempt, "status": "AUTHOR_REJECTED", "concept_id": concept["concept_id"], "errors": sorted(set(errors))}); continue
        review_input = root / f"reviewers/{slot}_attempt_{attempt}_input.jsonl"; review_output = root / f"reviewers/{slot}_attempt_{attempt}.jsonl"
        write_jsonl(review_input, [candidate])
        rjob = {"job_id": f"B-R-{slot}-{attempt}", "required_output": str(review_output.relative_to(ROOT))}
        rprompt = f"Act exclusively as fresh independent Reviewer/Fixer for {slot}, attempt {attempt}. Read {review_input.relative_to(ROOT)} and {(root / f'contracts/{slot}.json').relative_to(ROOT)}. Write one JSONL record only to {review_output.relative_to(ROOT)} with unit_id={slot}, member_slots=[{slot}], decision DIRECTLY_REPAIRABLE|REJECT_AND_REPLACE, defect_codes, exact RFC-6902 json_patch_operations_by_slot, semantic_identity_preserved, reviewer_added_core_evidence=0, repair_pass_count<=2, concise_reason, human_decision=PENDING. Reject if repair needs history, evidence, a third memory, task family, intervention, or premise replacement. Do not rewrite or approve."
        rex = run_codex_jobs([rjob], {rjob["job_id"]: rprompt}, f"branch_b_reviewer_attempt{attempt}", 1)[0]
        if rex["exit_code"] != 0 or not review_output.is_file(): history.append({"production_slot": slot, "attempt": attempt, "status": "REVIEWER_FAILED"}); continue
        reviews = load_jsonl(review_output)
        if len(reviews) != 1: history.append({"production_slot": slot, "attempt": attempt, "status": "REVIEWER_SCHEMA_FAILURE"}); continue
        review = reviews[0]
        if review.get("decision") != "DIRECTLY_REPAIRABLE" or review.get("reviewer_added_core_evidence") != 0 or review.get("human_decision") != "PENDING": history.append({"production_slot": slot, "attempt": attempt, "status": "REVIEWER_REJECTED", "review": review}); continue
        operations = review.get("json_patch_operations_by_slot", {}).get(slot, [])
        if any(str(op.get("path", "")).startswith(("/visible_history", "/evidence_ledger", "/memories")) for op in operations): history.append({"production_slot": slot, "attempt": attempt, "status": "REVIEWER_IDENTITY_OVERREACH"}); continue
        try: repaired = R.apply_patch(candidate, operations)
        except Exception as exc: history.append({"production_slot": slot, "attempt": attempt, "status": "PATCH_FAILURE", "error": str(exc)}); continue
        errors = R.validate_candidate(repaired, ledger, predecessor)
        if errors: history.append({"production_slot": slot, "attempt": attempt, "status": "POST_REVIEW_VALIDATION_FAILURE", "errors": errors}); continue
        compiled = R.compile_case(repaired, spec)
        compiled["case_status"] = "FINAL21_CONVERGENCE_CANDIDATE_PENDING_OWNER_ADOPTION"
        compiled["compiler_status"] = "COMPILED_FINAL21_CONVERGENCE_CANDIDATE"
        compiled["compiled_fingerprint"] = stable_hash({k: v for k, v in compiled.items() if k != "compiled_fingerprint"})
        errors = V.validate_case(compiled)
        historical = R.historical_originality_corpus() + list(R.factory_cases().values()) + [row["successor_case"] for row in load_jsonl(QUEUE) if row["slot_id"] != slot]
        if any(R.jaccard(R.case_text(compiled), R.case_text(prior)) >= 0.82 for prior in historical): errors.append("historical originality threshold failure")
        if errors: history.append({"production_slot": slot, "attempt": attempt, "status": "COMPILER_VALIDATION_FAILURE", "errors": errors}); continue
        audit_input = root / f"auditors/{slot}_input.json"; audit_output = root / f"auditors/{slot}.json"
        write_json(audit_input, compiled)
        ajob = {"job_id": f"B-U-{slot}", "required_output": str(audit_output.relative_to(ROOT))}
        aprompt = f"Act exclusively as fresh read-only Auditor for {slot}. Read {audit_input.relative_to(ROOT)} and {(root / f'contracts/{slot}.json').relative_to(ROOT)}. Write one JSON object only to {audit_output.relative_to(ROOT)} with production_slot, auditor_verdict ACCEPT_FOR_HUMAN_REVIEW|CORRECTION_REQUIRED|REJECT_AND_REPLACE|REVIEWER_IDENTITY_OVERREACH, findings, target_memory_count_pass, hidden_third_memory, evidence_complete, state_policy_pass, probes_pass, criteria_envelope_pass, originality_pass, reviewer_identity_preserved, edits_applied=false, human_decision=PENDING. Do not edit or approve."
        aex = run_codex_jobs([ajob], {ajob["job_id"]: aprompt}, "branch_b_auditor", 1)[0]
        if aex["exit_code"] != 0 or not audit_output.is_file(): history.append({"production_slot": slot, "attempt": attempt, "status": "AUDITOR_FAILED"}); continue
        audit = json.loads(audit_output.read_text(encoding="utf-8"))
        if audit.get("auditor_verdict") not in AUDIT_VERDICTS or audit.get("edits_applied") not in {False, 0} or audit.get("human_decision") != "PENDING": history.append({"production_slot": slot, "attempt": attempt, "status": "AUDITOR_SCHEMA_FAILURE"}); continue
        risk = "STANDARD" if audit["auditor_verdict"] == "ACCEPT_FOR_HUMAN_REVIEW" else "HIGH_RISK"
        history.append({"production_slot": slot, "attempt": attempt, "status": "ELIGIBLE", "concept_id": concept["concept_id"], "reviewer_added_core_evidence": 0, "auditor_verdict": audit["auditor_verdict"], "risk_class": risk})
        return {"eligible": True, "candidate": compiled, "review": review, "audit": audit, "risk_class": risk, "history": history}
    blocker = {"production_slot": slot, "status": "FINAL_CONVERGENCE_BLOCKER", "reason": "Three fresh Author attempts failed the Author-Reviewer-compiler gates", "attempts": 3, "human_decision": "PENDING"}
    return {"eligible": False, "blocker": blocker, "history": history}


def branch_b(authority: dict[str, Any]) -> dict[str, Any]:
    approved, judge_rows = blocker_concepts(authority)
    results = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = {pool.submit(author_blocker, slot, authority["ledger"][slot], approved[slot]): slot for slot in BLOCKER_SLOTS}
        for future in as_completed(futures): results[futures[future]] = future.result()
    candidates, history, reviews, audits, blockers = [], [], [], [], []
    for slot in BLOCKER_SLOTS:
        result = results[slot]; history.extend(result["history"])
        if result["eligible"]:
            candidates.append({"production_slot": slot, "successor_case": result["candidate"], "risk_class": result["risk_class"], "auditor_verdict": result["audit"]["auditor_verdict"], "human_decision": "PENDING"})
            reviews.append({"production_slot": slot, **result["review"]}); audits.append(result["audit"])
        else: blockers.append(result["blocker"])
    write_jsonl(OUTPUT / "blocker_successor_candidates.jsonl", candidates)
    write_jsonl(OUTPUT / "blocker_attempt_history.jsonl", history)
    write_jsonl(OUTPUT / "blocker_review_reports.jsonl", reviews)
    write_jsonl(OUTPUT / "blocker_audit_reports.jsonl", audits)
    report = {"status": "COMPLETE" if not blockers else "BLOCKED", "concept_jobs": 3, "concept_briefs": 24, "novelty_judges": 6, "author_invocations": sum(1 for row in history if row["status"] in {"AUTHOR_REJECTED", "REVIEWER_FAILED", "REVIEWER_SCHEMA_FAILURE", "REVIEWER_REJECTED", "REVIEWER_IDENTITY_OVERREACH", "PATCH_FAILURE", "POST_REVIEW_VALIDATION_FAILURE", "COMPILER_VALIDATION_FAILURE", "AUDITOR_FAILED", "AUDITOR_SCHEMA_FAILURE", "ELIGIBLE"}), "reviewer_invocations": len(reviews) + sum(1 for row in history if row["status"].startswith("REVIEWER") or row["status"] in {"PATCH_FAILURE", "POST_REVIEW_VALIDATION_FAILURE", "COMPILER_VALIDATION_FAILURE", "AUDITOR_FAILED", "AUDITOR_SCHEMA_FAILURE"}), "auditor_invocations": len(audits), "eligible_successors": len(candidates), "final_blockers": len(blockers), "pair_determination": authority["pair_determination"]}
    write_json(OUTPUT / "branch_b_final3/state.json", report)
    return {"status": report["status"], "candidates": candidates, "blockers": blockers, "history": history, "reviews": reviews, "audits": audits, "report": report, "judge_rows": judge_rows}


def prune_stale_branch_b_attempt_artifacts(history: list[dict[str, Any]]) -> list[str]:
    """Remove checkpoint artifacts that do not belong to the terminal attempt history."""
    valid_attempts = {(row["production_slot"], int(row["attempt"])) for row in history}
    removed: list[str] = []
    for slot in BLOCKER_SLOTS:
        for directory, pattern in (
            (OUTPUT / "branch_b_final3/authors", f"{slot}_attempt_*.jsonl"),
            (OUTPUT / "branch_b_final3/selected", f"{slot}_attempt_*.json"),
        ):
            for path in directory.glob(pattern):
                attempt = int(path.stem.rsplit("_attempt_", 1)[1])
                if (slot, attempt) not in valid_attempts:
                    path.unlink()
                    removed.append(str(path.relative_to(OUTPUT)))
        for path in (OUTPUT / "logs").glob(f"branch_b_author_attempt*_B-A-{slot}-*.log"):
            attempt = int(path.stem.rsplit("-", 1)[1])
            if (slot, attempt) not in valid_attempts:
                path.unlink()
                removed.append(str(path.relative_to(OUTPUT)))
    return sorted(removed)


def consensus_package(authority: dict[str, Any], a: dict[str, Any], b: dict[str, Any], before: dict[str, str]) -> dict[str, Any]:
    prune_stale_branch_b_attempt_artifacts(b.get("history", []))
    recommendations = copy.deepcopy(a.get("recommendations", []))
    patches = copy.deepcopy(a.get("patches", []))
    patch_slots = {row["production_slot"] for row in patches}
    for row in recommendations:
        if row["recommendation"] == "RECOMMEND_CORRECT" and row["production_slot"] not in patch_slots: row["recommendation"] = "RECOMMEND_REJECT"; row["exact_patch"] = None
    for row in b.get("candidates", []):
        case = row["successor_case"]
        recommendations.append({"production_slot": row["production_slot"], "case_uid": case["case_uid"], "pair_id": None, "source_case_sha256": stable_hash(case), "recommendation": "RECOMMEND_CONFIRM", "findings": [f"Concept-first successor passed Author, Reviewer, compiler and Auditor; risk={row['risk_class']}"], "concise_basis": "Eligible blocker successor", "confidence": "HIGH" if row["risk_class"] == "STANDARD" else "MEDIUM", "exact_patch": None, "edits_applied": False, "human_decision": "PENDING", "successor_case": case, "auditor_verdict": row["auditor_verdict"]})
    confirm = sorted((row for row in recommendations if row["recommendation"] == "RECOMMEND_CONFIRM"), key=lambda row: row["production_slot"])
    correct = sorted((row for row in recommendations if row["recommendation"] == "RECOMMEND_CORRECT"), key=lambda row: row["production_slot"])
    reject = sorted((row for row in recommendations if row["recommendation"] == "RECOMMEND_REJECT"), key=lambda row: row["production_slot"])
    blockers = sorted(b.get("blockers", []), key=lambda row: row["production_slot"])
    pair_rows = []
    for pair in sorted({row.get("pair_id") for row in recommendations if row.get("pair_id")}):
        rows = [row for row in recommendations if row.get("pair_id") == pair]
        pair_rows.append({"pair_id": pair, "member_slots": sorted(row["production_slot"] for row in rows), "recommendation": rows[0]["recommendation"], "atomic": len(rows) == 2 and len({row["recommendation"] for row in rows}) == 1, "human_decision": "PENDING"})
    write_jsonl(OUTPUT / "owner_confirm.jsonl", confirm); write_jsonl(OUTPUT / "owner_correct.jsonl", correct); write_jsonl(OUTPUT / "owner_reject.jsonl", reject); write_jsonl(OUTPUT / "final_blockers.jsonl", blockers); write_jsonl(OUTPUT / "exact_patch_registry.jsonl", patches); write_jsonl(OUTPUT / "pair_atomic_decisions.jsonl", pair_rows)
    all_source_cases = {row["slot_id"]: row["successor_case"] for row in authority["queue"]}
    all_source_cases.update({row["production_slot"]: row["successor_case"] for row in b.get("candidates", [])})
    materialized_distribution = base_confirmed_distribution(authority)
    for case in all_source_cases.values(): materialized_distribution[R.canonical_memory_count(case)] += 1
    records_materialized = 459 + len(all_source_cases)
    unresolved = {row["production_slot"] for row in reject} | {row["production_slot"] for row in blockers}
    adopted_distribution = materialized_distribution.copy()
    for slot in unresolved:
        case = all_source_cases.get(slot)
        if case: adopted_distribution[R.canonical_memory_count(case)] -= 1
    quota = {"source_confirmed_records": 459, "materialized_candidate_records": len(all_source_cases), "projected_materialized_core_records": records_materialized, "projected_materialized_memory_distribution": {str(k): materialized_distribution.get(k, 0) for k in (2, 3, 4, 5)}, "records_after_adopting_recommendations": records_materialized - len(reject), "memory_distribution_after_adopting_recommendations": {str(k): adopted_distribution.get(k, 0) for k in (2, 3, 4, 5)}, "target_memory_distribution": {str(k): v for k, v in TARGET_DISTRIBUTION.items()}, "owner_reject_records": len(reject), "final_blockers": len(blockers), "unresolved_slots_if_adopted": len(unresolved), "pair_groups": 72, "paired_records": 144, "unpaired_records": 276 if records_materialized == 480 else 276 - (480 - records_materialized), "orphaned_pair_members": 0, "target_quota_met_by_materialized_candidates": records_materialized == 480 and materialized_distribution == Counter(TARGET_DISTRIBUTION), "core480_locked": False}
    write_json(OUTPUT / "quota_preview.json", quota)
    merger_input = OUTPUT / "consensus_input.json"; merger_output = OUTPUT / "consensus_report.json"
    write_json(merger_input, {"branch_a": a.get("report"), "branch_b": b.get("report"), "recommendations": recommendations, "patches": patches, "pair_decisions": pair_rows, "blockers": blockers, "quota": quota})
    job = {"job_id": "CONSENSUS", "required_output": str(merger_output.relative_to(ROOT))}
    prompt = f"Act exclusively as fresh read-only CADMR Final21 Consensus Merger. Read {merger_input.relative_to(ROOT)}. Verify exact 21-slot coverage, branch terminal states, hidden-memory and evidence gates, treatment/premise/execution integrity, state-policy mappings, criteria/envelopes, originality, IDs/references, pair atomicity, and quota arithmetic. Write one JSON object only to {merger_output.relative_to(ROOT)} with status PASS|CONFLICTS_RECORDED, coverage, group_counts, pair_findings, quota_findings, conflicts, edits_applied=false, human_decisions_modified=0. Do not change recommendations or approve/lock anything."
    execution = run_codex_jobs([job], {"CONSENSUS": prompt}, "consensus_merger", 1)[0]
    if execution["exit_code"] != 0 or not merger_output.is_file(): raise RuntimeError("Consensus Merger failed")
    consensus = json.loads(merger_output.read_text(encoding="utf-8"))
    if consensus.get("edits_applied") not in {False, 0} or consensus.get("human_decisions_modified") != 0: raise RuntimeError("Consensus Merger exceeded authority")
    decision_files = ("owner_confirm.jsonl", "owner_correct.jsonl", "owner_reject.jsonl", "final_blockers.jsonl", "exact_patch_registry.jsonl", "pair_atomic_decisions.jsonl", "blocker_successor_candidates.jsonl", "quota_preview.json", "consensus_report.json")
    hashes = {name: sha256(OUTPUT / name) for name in decision_files}
    patch_ops = sum(len(row.get("patch_operations", [])) for row in patches)
    hash_lines = "\n".join(f"- `{name}`: `{digest}`" for name, digest in hashes.items())
    confirm_label = "UID" if len(confirm) == 1 else "UIDs"
    correct_label = "UID" if len(correct) == 1 else "UIDs"
    reject_label = "UID" if len(reject) == 1 else "UIDs"
    rejected_pair_count = sum(row["recommendation"] == "RECOMMEND_REJECT" for row in pair_rows)
    statement = f"I, the repository owner, adopt the complete CADMR Core v28 Final21 convergence package for task {TASK_ID}, bound to the {len(hashes)} artifact hashes listed below: I adopt every UID in OWNER_CONFIRM ({len(confirm)} {confirm_label}) as CONFIRM_PROPOSED; every exact patch in OWNER_CORRECT/exact_patch_registry ({len(correct)} {correct_label} and {patch_ops} operations) as CORRECT_AND_CONFIRM; every atomic UID or pair in OWNER_REJECT ({len(reject)} {reject_label} and {rejected_pair_count} rejected pair decisions) as REJECT_AND_REPLACE; and all eligible blocker successors present in OWNER_CONFIRM. The package contains {len(pair_rows)} pair-atomic decisions in total. I adopt no other decision. I acknowledge {len(blockers)} FINAL_BLOCKER records and the projected materialized Core quota {records_materialized} with memory distribution {materialized_distribution[2]}/{materialized_distribution[3]}/{materialized_distribution[4]}/{materialized_distribution[5]}. These AI recommendations become human authority only through this explicit adoption statement."
    (OUTPUT / "owner_adoption_statement.md").write_text("# Owner Adoption Statement\n\n> " + statement + "\n\n## Bound Artifact Hashes\n\n" + hash_lines + "\n", encoding="utf-8")
    review = ["# Final21 Convergence Review", "", f"- OWNER_CONFIRM: `{len(confirm)}`", f"- OWNER_CORRECT: `{len(correct)}`", f"- patch operations: `{patch_ops}`", f"- OWNER_REJECT: `{len(reject)}`", f"- FINAL_BLOCKER: `{len(blockers)}`", f"- projected materialized Core: `{records_materialized}`", f"- projected memory distribution: `{materialized_distribution[2]}/{materialized_distribution[3]}/{materialized_distribution[4]}/{materialized_distribution[5]}`", "", "## Decisions", ""]
    for label, rows in (("OWNER_CONFIRM", confirm), ("OWNER_CORRECT", correct), ("OWNER_REJECT", reject)):
        review.append(f"### {label}"); review.extend(f"- `{row['production_slot']}` ({row.get('pair_id') or 'unpaired'})" for row in rows); review.append("")
    review.extend(["## Final Blockers", ""] + ([f"- `{row['production_slot']}`: {row['reason']}" for row in blockers] or ["- None"]))
    (OUTPUT / "review_page.md").write_text("\n".join(review) + "\n", encoding="utf-8")
    status = "FINAL_CORE480_OWNER_ADOPTION_PACKAGE_READY" if not reject and not blockers and quota["target_quota_met_by_materialized_candidates"] else "FINAL_CORE480_OWNER_DECISION_WITH_BLOCKERS_REQUIRED"
    source_ok = source_snapshot() == before
    manifest = {"task_id": TASK_ID, "task_status": status, "branch_statuses": {"A": a.get("status", "FAILED"), "B": b.get("status", "FAILED"), "consensus": "COMPLETE"}, "owner_groups": {"confirm": len(confirm), "correct": len(correct), "reject": len(reject), "final_blockers": len(blockers)}, "exact_patch_operations": patch_ops, "pair_atomic_decisions": len(pair_rows), "quota_preview": quota, "human_decisions_modified": 0, "core480_locked": False, "factory420_locked": False, "long_generated": False, "experiments_run": False, "source_immutability": "PASS" if source_ok else "FAIL", "owner_adoption_statement_sha256": sha256(OUTPUT / "owner_adoption_statement.md")}
    write_yaml(OUTPUT / "manifest.yaml", manifest); write_checksums(OUTPUT)
    if not source_ok: raise RuntimeError("protected Final21 source changed")
    return {"status": status, "manifest": manifest, "owner_statement_sha256": manifest["owner_adoption_statement_sha256"]}


def run_all() -> dict[str, Any]:
    before = source_snapshot(); authority = verify_inputs(); OUTPUT.mkdir(parents=True, exist_ok=True)
    write_json(OUTPUT / "authority_verification.json", {"status": "PASS", "expected_hashes": EXPECTED_HASHES, "checksum_counts": authority["checksum_counts"], "source": {"confirmed": 399, "pending": 18, "blockers": 3, "records": 477, "memory_distribution": {"2": 189, "3": 218, "4": 70, "5": 0}}, "pair_determination": authority["pair_determination"]})
    branch_results, branch_errors = {}, {}
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = {pool.submit(branch_a, authority): "A", pool.submit(branch_b, authority): "B"}
        for future in as_completed(futures):
            role = futures[future]
            try: branch_results[role] = future.result()
            except Exception as exc:
                branch_errors[role] = f"{type(exc).__name__}: {exc}"
                branch_results[role] = {"status": "FAILED", "report": {"status": "FAILED", "error": branch_errors[role]}}
            write_json(OUTPUT / f"branch_{role.lower()}_terminal_state.json", branch_results[role]["report"])
    if branch_errors:
        # Both branches reached terminal status; preserve successful output and fail closed for missing coverage.
        missing = []
        if "A" in branch_errors:
            missing.extend({"production_slot": row["slot_id"], "status": "FINAL_CONVERGENCE_BLOCKER", "reason": "Branch A failed", "human_decision": "PENDING"} for row in authority["queue"])
            branch_results["A"].update({"recommendations": [], "patches": []})
        if "B" in branch_errors:
            missing.extend({"production_slot": slot, "status": "FINAL_CONVERGENCE_BLOCKER", "reason": "Branch B failed", "human_decision": "PENDING"} for slot in BLOCKER_SLOTS)
            branch_results["B"].update({"candidates": [], "blockers": missing})
    result = consensus_package(authority, branch_results["A"], branch_results["B"], before)
    result["branch_errors"] = branch_errors
    print(json.dumps(result, sort_keys=True), flush=True)
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("verify", "run-all"))
    args = parser.parse_args()
    if args.command == "verify": print(json.dumps({"status": verify_inputs()["status"], "source_snapshot_files": len(source_snapshot())}, sort_keys=True))
    else: run_all()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
