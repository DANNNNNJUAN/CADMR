#!/usr/bin/env python3
"""Build the owner-facing autonomous final adjudication package for Core v28."""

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
SOURCE = RELEASE / "memory_quota_final19"
OUTPUT = RELEASE / "memory_quota_autonomous_final_adjudication"
TASK_ID = "BENCH-V28-CORE-PROD-MEMORY-QUOTA-AUTONOMOUS-FINAL-ADJUDICATION"
CODEX = Path("/Applications/ChatGPT.app/Contents/Resources/codex")
CORE12 = RELEASE / "production_batches/core_prod_batch_001_12/locked/core_prod_batch_001_12_final.jsonl"
CORE48 = RELEASE / "production_waves/core_prod_wave_002_48/locked/wave_002_final_48.jsonl"
FINAL = SOURCE / "final_human_review"
PATCH_SOURCE = SOURCE / "patch_authority_draft"
FACTORY_SOURCE = SOURCE / "blocker_successor_factory"

EXPECTED_HASHES = {
    "split_resume_manifest.yaml": "f6f1f2ff8b0ced5ccd22695952090a924ffdd71de964c9901cd3a59963584bb4",
    "SHA256SUMS.txt": "380c4708e4bc775802b8931ffde5c405bcb19be4fb70ce77fb562495e44ad61b",
    "final_human_review/SHA256SUMS.txt": "b0f470778dba5e1336fabbd343201764647b8e77a01c449e172a823f1e424f55",
    "final_human_review/existing_risk_queue_5.jsonl": "1b191752992265983a6a5dc831dbefb3ffbe472cc90da492118cd5bb441cdc05",
    "final_human_review/patch_review_queue.jsonl": "0b09393101be5be4877b8f5e15528e37f103325bc6f2b74ef72f1c11683df40f",
    "final_human_review/blocker_successor_queue.jsonl": "d8f90354bb8ee5c1276d8db8ccf92a3b8f03f26b87f96211f1238934b2142b66",
    "blocker_successor_factory/blockers/final_blockers.jsonl": "52400dac9bb4a9fa34822aa4b71bbe32eb5152091b0d92bfa1279affa344258b",
    "blocker_successor_factory/slot_ledger/final14_successor_ledger.jsonl": "06a1edd347d04d31b321a829d64a1bf878936b378d13662876913b5d3203a269",
    "patch_authority_draft/eligible_patch_records.jsonl": "cbaf98fdb9faab1b88fb8d7d1f07f9299e1606a80aadd37870588750b76ac43b",
    "patch_authority_draft/patch_draft_exceptions.jsonl": "ddff468a1524d8e3168bb41470a35101e9c8a0081301b921f8ad65bfee2f7cda",
}
RECOMMENDATIONS = {"RECOMMEND_CONFIRM", "RECOMMEND_CORRECT", "RECOMMEND_REJECT"}
TARGET_DISTRIBUTION = {2: 192, 3: 218, 4: 70, 5: 0}


def load_module(name: str, relative: str) -> Any:
    path = ROOT / relative
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {relative}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


R = load_module("mq_reauthor166_final_adjudication", "CADMR-Bench/scripts/run_v28_core_memory_quota_reauthor166.py")
S = load_module("mq_final19_split_final_adjudication", "CADMR-Bench/scripts/run_v28_core_memory_quota_final19_split_resume.py")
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
        raise RuntimeError(f"checksum inventory mismatch at {root.relative_to(ROOT)}")
    bad = [name for name, digest in sums.items() if sha256(root / name) != digest]
    if bad:
        raise RuntimeError(f"checksum mismatch at {root.relative_to(ROOT)}: {bad}")
    return len(sums)


def verify_inputs() -> dict[str, Any]:
    for name, digest in EXPECTED_HASHES.items():
        path = SOURCE / name
        if not path.is_file() or sha256(path) != digest:
            raise RuntimeError(f"authority hash mismatch: {name}")
    root_files = verify_checksum_file(SOURCE)
    review_files = verify_checksum_file(FINAL)
    risk = load_jsonl(FINAL / "existing_risk_queue_5.jsonl")
    patches = load_jsonl(FINAL / "patch_review_queue.jsonl")
    successors = load_jsonl(FINAL / "blocker_successor_queue.jsonl")
    blockers = load_jsonl(FACTORY_SOURCE / "blockers/final_blockers.jsonl")
    ledger_rows = load_jsonl(FACTORY_SOURCE / "slot_ledger/final14_successor_ledger.jsonl")
    ledger = {row["slot_id"]: row for row in ledger_rows}
    if (len(risk), len(patches), len(successors)) != (5, 20, 13):
        raise RuntimeError("final-review input counts are not 5/20/13")
    if blockers != [{"attempts": 3, "human_decision": "PENDING", "status": "FINAL_REAUTHOR_BLOCKER", "target_slots": ["F420-0290"], "unit_id": "F420-0290"}]:
        raise RuntimeError("F420-0290 is not the sole final blocker")
    if ledger["F420-0290"]["target_memory_count"] != 2 or ledger["F420-0290"].get("pair_group") is not None:
        raise RuntimeError("F420-0290 slot contract mismatch")
    all_slots = [row["slot_id"] for row in risk + successors] + [row["production_slot"] for row in patches] + ["F420-0290"]
    if len(all_slots) != 39 or len(set(all_slots)) != 39:
        raise RuntimeError("38 records plus F420-0290 do not form a unique adjudication set")
    summary = json.loads((FINAL / "combined_summary.json").read_text(encoding="utf-8"))
    if summary["provisional_quota"]["records_materialized"] != 479 or summary["provisional_quota"]["memory_distribution"] != {"2": 191, "3": 218, "4": 70}:
        raise RuntimeError("provisional quota is not 479 with 191/218/70")
    return {
        "risk": risk, "patches": patches, "successors": successors,
        "f290_ledger": ledger["F420-0290"], "ledger": ledger,
        "checksum_files": {"source": root_files, "final_review": review_files},
        "status": "PASS",
    }


def run_codex_jobs(jobs: list[dict[str, Any]], prompts: dict[str, str], label: str, max_workers: int) -> list[dict[str, Any]]:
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
            [str(CODEX), "-a", "never", "exec", "--ephemeral", "--skip-git-repo-check", "-s", "workspace-write", "-C", str(ROOT), prompts[job_id]],
            cwd=ROOT, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=7200, check=False,
        )
        log.write_text(completed.stdout, encoding="utf-8")
        return {"job_id": job_id, "exit_code": completed.returncode, "log": str(log.relative_to(ROOT))}

    results = []
    with ThreadPoolExecutor(max_workers=min(max_workers, len(jobs))) as pool:
        futures = {pool.submit(execute, job): job for job in jobs}
        for future in as_completed(futures):
            results.append(future.result())
    return sorted(results, key=lambda row: row["job_id"])


def recommendation_prompt(job: dict[str, Any], role: str) -> str:
    extra = "For RECOMMEND_CORRECT, include a complete patch record with exact old_value and final_value fields; never guess." if role != "C" else "The 13 candidates already passed a prior audit; re-check them independently and do not defer to that verdict."
    return (
        f"Act exclusively as fresh read-only CADMR adjudicator branch {role}. Read {job['input_path']}. "
        f"Write exactly one JSONL recommendation per input record only to {job['required_output']}. Use production_slot, case_uid, "
        "source_case_sha256, pair_id, recommendation in RECOMMEND_CONFIRM|RECOMMEND_CORRECT|RECOMMEND_REJECT, findings, "
        "concise_basis, confidence in HIGH|MEDIUM|LOW, exact_patch or null, edits_applied=false, human_decision=PENDING. "
        "Confirm only when semantics, visible evidence, state/policy, probes, envelope, answerability, originality, and pair obligations pass. "
        "Correct only when every final value is evidence-supported and bounded. Reject when repair needs new evidence/history/memory/task identity. "
        f"{extra} Do not edit any source or write an approval."
    )


def normalize_input(row: dict[str, Any], kind: str) -> dict[str, Any]:
    if kind in {"A", "C"}:
        case = row["successor_case"]
        return {
            "production_slot": row["slot_id"], "case_uid": case["case_uid"], "pair_id": row.get("pair_group"),
            "source_case_sha256": stable_hash(case), "source_case": case,
            "prior_auditor_verdict": row.get("auditor_verdict"), "prior_auditor_findings": row.get("auditor_findings"),
        }
    case = row["source_case"]
    return {
        "production_slot": row["production_slot"], "case_uid": case["case_uid"], "pair_id": row.get("pair_id"),
        "source_case_sha256": stable_hash(case), "source_case": case,
        "prior_auditor_recommendation": row.get("auditor_recommendation"),
        "prior_patch_draft": row.get("patch_draft"), "prior_patch_exception": row.get("exception"),
    }


def validate_recommendations(path: Path, inputs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    expected = {row["production_slot"]: row for row in inputs}
    rows = load_jsonl(path)
    if len(rows) != len(expected) or {row.get("production_slot") for row in rows} != set(expected):
        raise RuntimeError(f"recommendation coverage mismatch at {path.relative_to(ROOT)}")
    for row in rows:
        source = expected[row["production_slot"]]
        if row.get("recommendation") not in RECOMMENDATIONS:
            raise RuntimeError(f"invalid recommendation: {row.get('production_slot')}")
        if row.get("source_case_sha256") != source["source_case_sha256"] or row.get("case_uid") != source["case_uid"]:
            raise RuntimeError(f"recommendation authority mismatch: {row.get('production_slot')}")
        if row.get("human_decision") != "PENDING" or row.get("edits_applied") not in {False, 0}:
            raise RuntimeError(f"recommendation claims decision or edit: {row.get('production_slot')}")
        if row["recommendation"] == "RECOMMEND_CORRECT" and not isinstance(row.get("exact_patch"), dict):
            row["recommendation"] = "RECOMMEND_REJECT"
            row.setdefault("findings", []).append("Correction downgraded: exact patch absent")
            row["exact_patch"] = None
    return sorted(rows, key=lambda row: row["production_slot"])


def run_initial_branches(authority: dict[str, Any]) -> dict[str, Any]:
    jobs, prompts = [], {}
    for role, source_rows in (("A", authority["risk"]), ("B1", authority["patches"][:10]), ("B2", authority["patches"][10:]), ("C1", authority["successors"][:7]), ("C2", authority["successors"][7:])):
        kind = role[0]
        inputs = [normalize_input(row, kind) for row in source_rows]
        input_path = OUTPUT / f"branches/{role}/input.jsonl"
        output_path = OUTPUT / f"branches/{role}/recommendations.jsonl"
        write_jsonl(input_path, inputs)
        job = {"job_id": role, "input_path": str(input_path.relative_to(ROOT)), "required_output": str(output_path.relative_to(ROOT)), "inputs": inputs}
        jobs.append(job)
        prompts[role] = recommendation_prompt(job, kind)
    # Branch D begins concurrently by producing eight concept briefs.
    concept_input = OUTPUT / "branches/D/f420_0290_contract.json"
    concept_output = OUTPUT / "branches/D/concept_briefs.jsonl"
    write_json(concept_input, authority["f290_ledger"])
    concept_job = {"job_id": "D-CONCEPTS", "input_path": str(concept_input.relative_to(ROOT)), "required_output": str(concept_output.relative_to(ROOT))}
    jobs.append(concept_job)
    prompts["D-CONCEPTS"] = (
        f"Act exclusively as a fresh CADMR concept designer. Read {concept_job['input_path']}. Produce exactly eight compact, genuinely distinct "
        f"goal_shift/HARD/two-memory concept briefs as JSONL only to {concept_job['required_output']}. Each record needs concept_id D01-D08, "
        "task_family, central_scenario, old_goal, new_goal, two_memory_roles, visible_execution_evidence, false_premise, execution_artifact, "
        "semantic_signature, and originality_rationale. Reject in design any predecessor reskin, hidden third memory, assembly, selection, routing, "
        "hold/release, or option-elimination structure. Do not author a case, review, approve, or edit other files."
    )
    executions = {row["job_id"]: row for row in run_codex_jobs(jobs, prompts, "initial", 6)}
    result: dict[str, Any] = {"executions": executions}
    for job in jobs[:-1]:
        if executions[job["job_id"]]["exit_code"] != 0 or not (ROOT / job["required_output"]).is_file():
            raise RuntimeError(f"initial branch worker failed: {job['job_id']}")
        result[job["job_id"]] = validate_recommendations(ROOT / job["required_output"], job["inputs"])
    if executions["D-CONCEPTS"]["exit_code"] != 0 or not concept_output.is_file():
        raise RuntimeError("F420-0290 concept worker failed")
    briefs = load_jsonl(concept_output)
    if len(briefs) != 8 or {row.get("concept_id") for row in briefs} != {f"D{i:02d}" for i in range(1, 9)}:
        raise RuntimeError("F420-0290 concept coverage mismatch")
    result["concepts"] = briefs
    return result


def exact_patch_from_recommendation(row: dict[str, Any], source: dict[str, Any]) -> dict[str, Any] | None:
    patch = row.get("exact_patch")
    if row.get("recommendation") != "RECOMMEND_CORRECT" or not isinstance(patch, dict):
        return None
    result = copy.deepcopy(patch)
    result.update({
        "case_uid": source["case_uid"], "production_slot": source["production_slot"],
        "pair_id": source.get("pair_id"), "source_case_sha256": source["source_case_sha256"],
        "semantic_identity_preserved": True, "new_history_events": 0, "new_evidence_items": 0,
        "target_memory_count_preserved": True, "human_decision": "PENDING", "patches_applied": 0,
    })
    operations = result.get("patch_operations", [])
    for operation in operations:
        if "authority_basis" not in operation:
            operation["authority_basis"] = operation.get("reason", "Independent adjudication grounded in the visible source evidence")
        if "dependency_class" not in operation:
            operation["dependency_class"] = "PRIMARY"
    result.setdefault("dependent_rebuild_paths", ["/compiled_fingerprint"])
    result["status"] = "PATCH_PROPOSED_FOR_DOUBLE_VALIDATION"
    return result


def patch_local_errors(patch: dict[str, Any], source: dict[str, Any]) -> list[str]:
    audit = {"adjudication": True}
    probe = copy.deepcopy(patch)
    probe["recommendation_sha256"] = stable_hash(audit)
    errors = S.validate_patch_draft(probe, source["source_case"], audit)
    for index, operation in enumerate(probe.get("patch_operations", [])):
        if operation.get("op") in {"replace", "remove"} and "old_value" not in operation:
            errors.append(f"operation {index}: missing old value")
        if operation.get("op") == "add" and "old_value" in operation:
            errors.append(f"operation {index}: add unexpectedly has old value")
    return errors


def build_and_validate_patch_registry(initial: dict[str, Any], authority: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, str]]:
    inputs = {row["production_slot"]: row for row in [normalize_input(item, "B") for item in authority["patches"]]}
    recommendations = initial["B1"] + initial["B2"]
    proposals, downgraded = [], []
    for row in recommendations:
        source = inputs[row["production_slot"]]
        patch = exact_patch_from_recommendation(row, source)
        if patch is None:
            continue
        errors = patch_local_errors(patch, source)
        if errors:
            row["recommendation"] = "RECOMMEND_REJECT"
            row.setdefault("findings", []).extend(f"Local patch validation: {error}" for error in errors)
            row["exact_patch"] = None
            downgraded.append(row["production_slot"])
        else:
            proposals.append(patch)
    registry = OUTPUT / "branches/B/proposed_patch_registry.jsonl"
    sources = OUTPUT / "branches/B/patch_sources.jsonl"
    write_jsonl(registry, proposals)
    write_jsonl(sources, inputs.values())
    validators = []
    for role in ("P1", "P2"):
        out = OUTPUT / f"branches/B/{role}_validation.jsonl"
        job = {"job_id": role, "registry_path": str(registry.relative_to(ROOT)), "source_path": str(sources.relative_to(ROOT)), "required_output": str(out.relative_to(ROOT))}
        validators.append(job)
    prompts = {job["job_id"]: S.validator_prompt(job, job["job_id"]) for job in validators}
    existing = {
        job["job_id"]: {"job_id": job["job_id"], "exit_code": 0, "reused": True}
        for job in validators if (ROOT / job["required_output"]).is_file()
    }
    missing_jobs = [job for job in validators if job["job_id"] not in existing]
    executions = dict(existing)
    executions.update({row["job_id"]: row for row in run_codex_jobs(missing_jobs, prompts, "patch_validator", 2)})
    verdicts: dict[str, dict[str, str]] = defaultdict(dict)
    for job in validators:
        path = ROOT / job["required_output"]
        if executions[job["job_id"]]["exit_code"] != 0 or not path.is_file():
            raise RuntimeError(f"patch validator failed: {job['job_id']}")
        rows = load_jsonl(path)
        expected_slots = {row["production_slot"] for row in proposals}
        if not expected_slots <= {row.get("production_slot") for row in rows}:
            raise RuntimeError(f"patch validator coverage mismatch: {job['job_id']}")
        for row in rows:
            if row.get("production_slot") in expected_slots:
                verdicts[row["production_slot"]][job["job_id"]] = row.get("verdict")
    eligible = []
    for patch in proposals:
        slot = patch["production_slot"]
        if verdicts[slot] == {"P1": "PATCH_DRAFT_ELIGIBLE_FOR_OWNER_APPROVAL", "P2": "PATCH_DRAFT_ELIGIBLE_FOR_OWNER_APPROVAL"}:
            patch["status"] = "PATCH_ELIGIBLE_FOR_OWNER_ADOPTION"
            eligible.append(patch)
        else:
            next(row for row in recommendations if row["production_slot"] == slot)["recommendation"] = "RECOMMEND_REJECT"
    # Enforce pair-atomic patch eligibility.
    by_pair: dict[str, list[str]] = defaultdict(list)
    for row in recommendations:
        if row.get("pair_id"):
            by_pair[str(row["pair_id"])].append(row["production_slot"])
    eligible_slots = {row["production_slot"] for row in eligible}
    for pair, slots in by_pair.items():
        if any(next(row for row in recommendations if row["production_slot"] == slot)["recommendation"] == "RECOMMEND_REJECT" for slot in slots):
            for row in recommendations:
                if row.get("pair_id") == pair:
                    row["recommendation"] = "RECOMMEND_REJECT"; row["exact_patch"] = None
            eligible = [row for row in eligible if row["production_slot"] not in slots]
    write_jsonl(OUTPUT / "exact_patch_registry.jsonl", eligible)
    write_jsonl(OUTPUT / "branches/B/final_recommendations.jsonl", recommendations)
    return eligible, {row["job_id"]: "PASS" for row in validators}


def adjudicate_f290(authority: dict[str, Any], concepts: list[dict[str, Any]]) -> dict[str, Any]:
    concept_path = OUTPUT / "branches/D/concept_briefs.jsonl"
    judge_jobs = []
    for role in ("N1", "N2"):
        out = OUTPUT / f"branches/D/{role}_novelty.jsonl"
        job = {"job_id": role, "input_path": str(concept_path.relative_to(ROOT)), "contract_path": str((OUTPUT / "branches/D/f420_0290_contract.json").relative_to(ROOT)), "required_output": str(out.relative_to(ROOT))}
        judge_jobs.append(job)
    prompts = {
        job["job_id"]: (
            f"Act exclusively as independent novelty judge {job['job_id']}. Read {job['input_path']} and {job['contract_path']}. "
            f"Return exactly eight JSONL records only to {job['required_output']} with concept_id, verdict APPROVE|REJECT, findings, "
            "predecessor_reskin, failed_attempt_reskin, hidden_third_memory, prohibited_structure, missing_execution_evidence. "
            "Approve only a genuinely new two-memory design. Do not edit briefs or author a case."
        ) for job in judge_jobs
    }
    executions = {row["job_id"]: row for row in run_codex_jobs(judge_jobs, prompts, "f290_novelty", 2)}
    approvals: dict[str, dict[str, str]] = defaultdict(dict)
    for job in judge_jobs:
        path = ROOT / job["required_output"]
        if executions[job["job_id"]]["exit_code"] != 0 or not path.is_file():
            raise RuntimeError(f"novelty judge failed: {job['job_id']}")
        rows = load_jsonl(path)
        if {row.get("concept_id") for row in rows} != {f"D{i:02d}" for i in range(1, 9)}:
            raise RuntimeError(f"novelty coverage mismatch: {job['job_id']}")
        for row in rows:
            approvals[row["concept_id"]][job["job_id"]] = row.get("verdict")
    approved = [row for row in concepts if approvals[row["concept_id"]] == {"N1": "APPROVE", "N2": "APPROVE"}]
    if not approved:
        blocker = {"production_slot": "F420-0290", "status": "FINAL_BLOCKER", "reason": "No concept passed both novelty judges", "human_decision": "PENDING"}
        write_json(OUTPUT / "f420_0290_final_candidate.json", blocker)
        write_json(OUTPUT / "f420_0290_review_report.json", {"status": "BLOCKED", "novelty_approved": 0, "attempts": 0})
        return {"eligible": False, "blocker": blocker, "candidate": None, "attempts": 0}
    concept = approved[0]
    write_json(OUTPUT / "branches/D/selected_concept.json", concept)
    spec = authority["f290_ledger"]
    ledger = {"F420-0290": spec}
    predecessor = R.factory_cases()["F420-0290"]
    attempt_reports = []
    for attempt in range(1, 4):
        candidate_path = OUTPUT / f"branches/D/attempt_{attempt}_author_candidate.jsonl"
        author_job = {"job_id": f"D-A{attempt}", "required_output": str(candidate_path.relative_to(ROOT))}
        author_prompt = (
            f"Act exclusively as fresh F420-0290 Author attempt {attempt}. Read {str((OUTPUT / 'branches/D/f420_0290_contract.json').relative_to(ROOT))}, "
            f"{str((OUTPUT / 'branches/D/selected_concept.json').relative_to(ROOT))}, and the canonical schema validator "
            f"CADMR-Bench/scripts/run_v28_core_factory420_human_adoption_phase2.py. Author exactly one complete candidate JSON object as one JSONL line only to "
            f"{author_job['required_output']}. Use exact slot F420-0290, case UID cadmr-f420-0290-mqfinal19, goal_shift, HARD, validation, unpaired, exactly two canonical "
            "memories, exactly treatment/premise/execution probes, visible execution evidence, natural false premise, complete action envelope, PENDING human decision, and no hidden third reasoning unit. "
            "The concept is binding, but create a complete natural case. Do not review or approve it and edit no other file."
        )
        execution = run_codex_jobs([author_job], {author_job["job_id"]: author_prompt}, f"f290_attempt{attempt}_author", 1)[0]
        errors = []
        candidate = None
        if execution["exit_code"] != 0 or not candidate_path.is_file():
            errors.append("Author execution failed")
        else:
            rows = load_jsonl(candidate_path)
            if len(rows) != 1:
                errors.append("Author output is not exactly one case")
            else:
                candidate = rows[0]
                errors.extend(R.validate_candidate(candidate, ledger, predecessor))
                if len(candidate.get("memories", [])) != 2:
                    errors.append("not exactly two canonical memories")
                if len(candidate.get("probes", {})) != 3:
                    errors.append("not exactly three probes")
        if errors or candidate is None:
            attempt_reports.append({"attempt": attempt, "status": "AUTHOR_REJECTED", "errors": sorted(set(errors))})
            continue
        review_input = OUTPUT / f"branches/D/attempt_{attempt}_review_input.jsonl"
        review_output = OUTPUT / f"branches/D/attempt_{attempt}_review.jsonl"
        write_jsonl(review_input, [candidate])
        review_job = {"job_id": f"D-R{attempt}", "required_output": str(review_output.relative_to(ROOT))}
        review_prompt = (
            f"Act exclusively as independent F420-0290 Reviewer/Fixer attempt {attempt}. Read {review_input.relative_to(ROOT)} and "
            f"{(OUTPUT / 'branches/D/f420_0290_contract.json').relative_to(ROOT)}. Write one compact JSONL review only to {review_output.relative_to(ROOT)} with "
            "unit_id=F420-0290, member_slots=[F420-0290], decision DIRECTLY_REPAIRABLE|REJECT_AND_REPLACE, defect_codes, exact RFC-6902 json_patch_operations_by_slot, "
            "semantic_identity_preserved, reviewer_added_core_evidence=0, repair_pass_count<=2, concise_reason, human_decision=PENDING. Do not rewrite the case or add evidence/history/memory."
        )
        execution = run_codex_jobs([review_job], {review_job["job_id"]: review_prompt}, f"f290_attempt{attempt}_review", 1)[0]
        if execution["exit_code"] != 0 or not review_output.is_file():
            attempt_reports.append({"attempt": attempt, "status": "REVIEWER_FAILED"}); continue
        reviews = load_jsonl(review_output)
        if len(reviews) != 1:
            attempt_reports.append({"attempt": attempt, "status": "REVIEWER_SCHEMA_FAILURE"}); continue
        review = reviews[0]
        if review.get("decision") != "DIRECTLY_REPAIRABLE" or review.get("reviewer_added_core_evidence") != 0:
            attempt_reports.append({"attempt": attempt, "status": "REVIEWER_REJECTED", "review": review}); continue
        operations = review.get("json_patch_operations_by_slot", {}).get("F420-0290", [])
        if any(str(op.get("path", "")).startswith(("/visible_history", "/evidence_ledger", "/memories")) for op in operations):
            attempt_reports.append({"attempt": attempt, "status": "REVIEWER_IDENTITY_OVERREACH"}); continue
        try:
            repaired = R.apply_patch(candidate, operations)
        except Exception as exc:
            attempt_reports.append({"attempt": attempt, "status": "PATCH_FAILURE", "error": str(exc)}); continue
        errors = R.validate_candidate(repaired, ledger, predecessor)
        if errors:
            attempt_reports.append({"attempt": attempt, "status": "POST_REVIEW_VALIDATION_FAILURE", "errors": errors}); continue
        compiled = R.compile_case(repaired, spec)
        compiled["case_status"] = "AUTONOMOUS_FINAL_ADJUDICATION_CANDIDATE_PENDING_OWNER_ADOPTION"
        compiled["compiler_status"] = "COMPILED_AUTONOMOUS_FINAL_ADJUDICATION_CANDIDATE"
        compiled["compiled_fingerprint"] = stable_hash({k: v for k, v in compiled.items() if k != "compiled_fingerprint"})
        errors = V.validate_case(compiled)
        historical = R.historical_originality_corpus() + list(R.factory_cases().values())
        if any(R.jaccard(R.case_text(compiled), R.case_text(prior)) >= 0.82 for prior in historical):
            errors.append("historical originality threshold failure")
        if errors:
            attempt_reports.append({"attempt": attempt, "status": "COMPILER_VALIDATION_FAILURE", "errors": errors}); continue
        candidate_file = OUTPUT / "branches/D/auditor_input.json"
        audit_file = OUTPUT / "branches/D/auditor_report.json"
        write_json(candidate_file, compiled)
        audit_job = {"job_id": "D-AUDIT", "required_output": str(audit_file.relative_to(ROOT))}
        audit_prompt = (
            f"Act exclusively as read-only F420-0290 AI Auditor. Read {candidate_file.relative_to(ROOT)} and {(OUTPUT / 'branches/D/f420_0290_contract.json').relative_to(ROOT)}. "
            f"Write one JSON object only to {audit_file.relative_to(ROOT)} with auditor_verdict ACCEPT_FOR_OWNER_ADOPTION_PACKAGE|CORRECTION_REQUIRED|REJECT_AND_REPLACE, "
            "findings, exactly_two_memories, exactly_three_probes, hidden_third_memory, execution_evidence_complete, originality_pass, reviewer_identity_preserved, "
            "edits_applied=false, human_decision=PENDING. Do not edit the candidate."
        )
        execution = run_codex_jobs([audit_job], {audit_job["job_id"]: audit_prompt}, "f290_auditor", 1)[0]
        if execution["exit_code"] != 0 or not audit_file.is_file():
            attempt_reports.append({"attempt": attempt, "status": "AUDITOR_FAILED"}); continue
        audit = json.loads(audit_file.read_text(encoding="utf-8"))
        if audit.get("auditor_verdict") != "ACCEPT_FOR_OWNER_ADOPTION_PACKAGE" or audit.get("edits_applied") not in {False, 0}:
            attempt_reports.append({"attempt": attempt, "status": "AUDITOR_REJECTED", "audit": audit}); continue
        attempt_reports.append({"attempt": attempt, "status": "ELIGIBLE", "reviewer_decision": review["decision"], "reviewer_added_core_evidence": 0, "auditor_verdict": audit["auditor_verdict"]})
        write_json(OUTPUT / "f420_0290_final_candidate.json", compiled)
        report = {"status": "ELIGIBLE", "selected_concept": concept["concept_id"], "novelty_approved": len(approved), "attempts": attempt, "attempt_reports": attempt_reports, "review": review, "audit": audit}
        write_json(OUTPUT / "f420_0290_review_report.json", report)
        return {"eligible": True, "blocker": None, "candidate": compiled, "attempts": attempt, "report": report}
    blocker = {"production_slot": "F420-0290", "status": "FINAL_BLOCKER", "reason": "Three genuinely different Author attempts failed the Author-Reviewer-Auditor gates", "attempt_reports": attempt_reports, "human_decision": "PENDING"}
    write_json(OUTPUT / "f420_0290_final_candidate.json", blocker)
    write_json(OUTPUT / "f420_0290_review_report.json", {"status": "BLOCKED", "selected_concept": concept["concept_id"], "novelty_approved": len(approved), "attempts": 3, "attempt_reports": attempt_reports})
    return {"eligible": False, "blocker": blocker, "candidate": None, "attempts": 3}


def enforce_pair_atomicity(recommendations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_pair: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in recommendations:
        if row.get("pair_id"):
            by_pair[str(row["pair_id"])].append(row)
    for pair, rows in by_pair.items():
        if len(rows) != 2:
            raise RuntimeError(f"pair coverage is not atomic: {pair}")
        if any(row["recommendation"] == "RECOMMEND_REJECT" for row in rows):
            for row in rows:
                row["recommendation"] = "RECOMMEND_REJECT"; row["exact_patch"] = None
        elif any(row["recommendation"] == "RECOMMEND_CORRECT" for row in rows) and not all(row["recommendation"] == "RECOMMEND_CORRECT" for row in rows):
            for row in rows:
                row["recommendation"] = "RECOMMEND_REJECT"; row["exact_patch"] = None
                row.setdefault("findings", []).append("Pair-atomic correction was incomplete")
    return recommendations


def consensus_and_package(authority: dict[str, Any], initial: dict[str, Any], patches: list[dict[str, Any]], f290: dict[str, Any], before: dict[str, str]) -> dict[str, Any]:
    recommendations = initial["A"] + load_jsonl(OUTPUT / "branches/B/final_recommendations.jsonl") + initial["C1"] + initial["C2"]
    recommendations = enforce_pair_atomicity(recommendations)
    by_slot = {row["production_slot"]: row for row in recommendations}
    patch_by_slot = {row["production_slot"]: row for row in patches}
    for slot, row in by_slot.items():
        if row["recommendation"] == "RECOMMEND_CORRECT" and slot not in patch_by_slot:
            row["recommendation"] = "RECOMMEND_REJECT"; row["exact_patch"] = None
    merger_input = OUTPUT / "consensus_input.json"
    merger_output = OUTPUT / "branches/consensus_merger_report.json"
    write_json(merger_input, {"recommendations": recommendations, "exact_patches": patches, "f420_0290": f290})
    job = {"job_id": "MERGER", "required_output": str(merger_output.relative_to(ROOT))}
    prompt = (
        f"Act exclusively as a fresh read-only CADMR Consensus Merger. Read {merger_input.relative_to(ROOT)}. Check all 5 risk, 20 patch, 13 successor records and F420-0290. "
        f"Write one JSON object only to {merger_output.relative_to(ROOT)} with status, coverage_counts, conflicts, pair_atomicity_findings, quota_findings, and recommended_group_counts. "
        "Do not alter any recommendation, source, patch, candidate, or human decision. Do not approve or lock."
    )
    execution = (
        {"job_id": "MERGER", "exit_code": 0, "reused": True}
        if merger_output.is_file()
        else run_codex_jobs([job], {"MERGER": prompt}, "consensus", 1)[0]
    )
    if execution["exit_code"] != 0 or not merger_output.is_file():
        raise RuntimeError("Consensus Merger failed")
    advisory = json.loads(merger_output.read_text(encoding="utf-8"))
    confirm = [row for row in recommendations if row["recommendation"] == "RECOMMEND_CONFIRM"]
    correct = [row for row in recommendations if row["recommendation"] == "RECOMMEND_CORRECT"]
    reject = [row for row in recommendations if row["recommendation"] == "RECOMMEND_REJECT"]
    if f290["eligible"]:
        case = f290["candidate"]
        confirm.append({"production_slot": "F420-0290", "case_uid": case["case_uid"], "source_case_sha256": stable_hash(case), "pair_id": None, "recommendation": "RECOMMEND_CONFIRM", "findings": ["Passed dual novelty, Author, Reviewer, compiler, and Auditor gates"], "concise_basis": "Eligible final two-memory successor", "confidence": "HIGH", "exact_patch": None, "edits_applied": False, "human_decision": "PENDING"})
    blockers = [] if f290["eligible"] else [f290["blocker"]]
    write_jsonl(OUTPUT / "owner_confirm.jsonl", confirm)
    write_jsonl(OUTPUT / "owner_correct.jsonl", correct)
    write_jsonl(OUTPUT / "owner_reject.jsonl", reject)
    write_jsonl(OUTPUT / "final_blockers.jsonl", blockers)
    pair_rows = []
    for pair in sorted({row.get("pair_id") for row in recommendations if row.get("pair_id")}):
        rows = [row for row in recommendations if row.get("pair_id") == pair]
        pair_rows.append({"pair_id": pair, "member_slots": sorted(row["production_slot"] for row in rows), "recommendation": rows[0]["recommendation"], "atomic": len({row["recommendation"] for row in rows}) == 1, "human_decision": "PENDING"})
    write_jsonl(OUTPUT / "pair_atomic_decisions.jsonl", pair_rows)

    # Full 480 preview uses every currently materialized candidate plus F420-0290;
    # an adopted rejection is also reported as an unresolved slot.
    split_summary = json.loads((FINAL / "combined_summary.json").read_text(encoding="utf-8"))
    materialized_distribution = {2: 191, 3: 218, 4: 70, 5: 0}
    if f290["eligible"]:
        materialized_distribution[2] += 1
    projected_records = 479 + int(f290["eligible"])
    unresolved_after_adoption = len(reject) + len(blockers)
    quota = {
        "source_provisional_records": split_summary["provisional_quota"]["records_materialized"],
        "materialized_records_with_f420_0290": projected_records,
        "materialized_memory_distribution": {str(k): v for k, v in materialized_distribution.items()},
        "target_memory_distribution": {str(k): v for k, v in TARGET_DISTRIBUTION.items()},
        "owner_reject_records": len(reject), "final_blockers": len(blockers),
        "unresolved_slots_if_all_recommendations_adopted": unresolved_after_adoption,
        "target_quota_met_by_materialized_candidates": projected_records == 480 and materialized_distribution == TARGET_DISTRIBUTION,
        "pair_groups": 72, "paired_records": 144, "unpaired_records": 276,
        "orphaned_pair_members": 0, "core480_locked": False,
    }
    write_json(OUTPUT / "quota_preview.json", quota)
    consensus = {
        "status": "PASS" if not advisory.get("conflicts") else "CONFLICTS_RECORDED",
        "coverage": {"existing_risk": 5, "patch_records": 20, "blocker_successors": 13, "f420_0290": 1},
        "groups": {"OWNER_CONFIRM": len(confirm), "OWNER_CORRECT": len(correct), "OWNER_REJECT": len(reject), "FINAL_BLOCKER": len(blockers)},
        "pair_atomicity": "PASS" if all(row["atomic"] for row in pair_rows) else "FAIL",
        "consensus_merger_advisory": advisory, "human_decisions_modified": 0,
    }
    write_json(OUTPUT / "consensus_report.json", consensus)

    hashes = {}
    for name in ("owner_confirm.jsonl", "owner_correct.jsonl", "owner_reject.jsonl", "final_blockers.jsonl", "exact_patch_registry.jsonl", "pair_atomic_decisions.jsonl", "f420_0290_final_candidate.json", "quota_preview.json", "consensus_report.json"):
        hashes[name] = sha256(OUTPUT / name)
    patch_ops = sum(len(row.get("patch_operations", [])) for row in patches)
    pair_counts = Counter(row["recommendation"] for row in pair_rows)
    hash_lines = "\n".join(f"- `{name}`: `{digest}`" for name, digest in hashes.items())
    statement = (
        f"I, the repository owner, adopt the complete CADMR Core v28 autonomous final-adjudication package for task {TASK_ID}, "
        f"bound to {len(hashes)} artifact hashes listed below: I adopt exactly the {len(confirm)} UIDs in OWNER_CONFIRM as CONFIRM_PROPOSED; "
        f"the {len(correct)} UIDs and {patch_ops} exact operations in OWNER_CORRECT/exact_patch_registry as CORRECT_AND_CONFIRM; "
        f"the {len(reject)} UIDs in OWNER_REJECT, including their {sum(1 for row in pair_rows if row['recommendation']=='RECOMMEND_REJECT')} atomic pair decisions, as REJECT_AND_REPLACE; "
        f"and the F420-0290 candidate only if present in OWNER_CONFIRM. I adopt no other decision. I acknowledge {len(blockers)} final blockers, "
        f"and that the {len(reject)} OWNER_REJECT records require successor production after adoption, and the projected "
        f"materialized memory distribution {materialized_distribution[2]}/{materialized_distribution[3]}/{materialized_distribution[4]}/{materialized_distribution[5]}. "
        "These AI recommendations become human decisions only through this explicit adoption statement."
    )
    owner_md = "# Owner Adoption Statement\n\n> " + statement + "\n\n## Bound Artifact Hashes\n\n" + hash_lines + "\n"
    (OUTPUT / "owner_adoption_statement.md").write_text(owner_md, encoding="utf-8")
    review_lines = [
        "# Autonomous Final Adjudication Review", "", f"- OWNER_CONFIRM: `{len(confirm)}`", f"- OWNER_CORRECT: `{len(correct)}`",
        f"- exact patch operations: `{patch_ops}`", f"- OWNER_REJECT: `{len(reject)}`", f"- FINAL_BLOCKER: `{len(blockers)}`",
        f"- F420-0290: `{'ELIGIBLE' if f290['eligible'] else 'BLOCKED'}`", f"- materialized quota: `{materialized_distribution[2]}/{materialized_distribution[3]}/{materialized_distribution[4]}/{materialized_distribution[5]}`", "",
        "## Proposed Decisions", "",
    ]
    for group, rows in (("OWNER_CONFIRM", confirm), ("OWNER_CORRECT", correct), ("OWNER_REJECT", reject)):
        review_lines.append(f"### {group}")
        review_lines.extend(f"- `{row['production_slot']}` ({row.get('pair_id') or 'unpaired'})" for row in rows)
        review_lines.append("")
    review_lines.extend(["## Exact Corrections", ""])
    for patch in patches:
        review_lines.append(f"### {patch['production_slot']}")
        review_lines.extend(f"- `{op['op']} {op['path']}`: {op.get('reason','')}" for op in patch.get("patch_operations", []))
        review_lines.append("")
    if blockers:
        review_lines.extend(["## Remaining Blockers", ""] + [f"- `{row['production_slot']}`: {row['reason']}" for row in blockers])
    (OUTPUT / "review_page.md").write_text("\n".join(review_lines) + "\n", encoding="utf-8")
    status = (
        "FINAL_OWNER_ADOPTION_PACKAGE_READY"
        if not blockers and not reject
        else "FINAL_OWNER_DECISION_WITH_BLOCKERS_REQUIRED"
    )
    source_ok = source_snapshot() == before
    manifest = {
        "task_id": TASK_ID, "task_status": status,
        "branch_statuses": {"A": "COMPLETE", "B": "COMPLETE", "C": "COMPLETE", "D": "COMPLETE" if f290["eligible"] else "BLOCKED", "consensus": "COMPLETE"},
        "owner_groups": consensus["groups"], "exact_patch_operations": patch_ops,
        "pair_atomic_decisions": dict(pair_counts), "f420_0290": "ELIGIBLE" if f290["eligible"] else "BLOCKED",
        "quota_preview": quota, "human_decisions_modified": 0,
        "core480_locked": False, "long_generated": False, "experiments_run": False,
        "source_immutability": "PASS" if source_ok else "FAIL",
    }
    write_yaml(OUTPUT / "manifest.yaml", manifest)
    write_checksums(OUTPUT)
    if not source_ok:
        raise RuntimeError("protected FINAL19 source changed")
    return {"status": status, "manifest": manifest, "owner_statement_sha256": sha256(OUTPUT / "owner_adoption_statement.md")}


def run_all() -> dict[str, Any]:
    before = source_snapshot()
    authority = verify_inputs()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    write_json(OUTPUT / "authority_verification.json", {"status": authority["status"], "hashes": EXPECTED_HASHES, "checksum_files": authority["checksum_files"]})
    initial = run_initial_branches(authority)
    patches, validators = build_and_validate_patch_registry(initial, authority)
    f290 = adjudicate_f290(authority, initial["concepts"])
    result = consensus_and_package(authority, initial, patches, f290, before)
    result["patch_validators"] = validators
    print(json.dumps(result, sort_keys=True))
    return result


def resume_after_initial() -> dict[str, Any]:
    """Resume deterministically after the five adjudication shards and concept job."""
    before = source_snapshot()
    authority = verify_inputs()
    initial = {
        "A": load_jsonl(OUTPUT / "branches/A/recommendations.jsonl"),
        "B1": load_jsonl(OUTPUT / "branches/B1/recommendations.jsonl"),
        "B2": load_jsonl(OUTPUT / "branches/B2/recommendations.jsonl"),
        "C1": load_jsonl(OUTPUT / "branches/C1/recommendations.jsonl"),
        "C2": load_jsonl(OUTPUT / "branches/C2/recommendations.jsonl"),
        "concepts": load_jsonl(OUTPUT / "branches/D/concept_briefs.jsonl"),
    }
    patches, validators = build_and_validate_patch_registry(initial, authority)
    f290 = adjudicate_f290(authority, initial["concepts"])
    result = consensus_and_package(authority, initial, patches, f290, before)
    result["patch_validators"] = validators
    print(json.dumps(result, sort_keys=True))
    return result


def finalize_existing() -> dict[str, Any]:
    """Rebuild the package from completed branch, patch, and F420-0290 artifacts."""
    before = source_snapshot()
    authority = verify_inputs()
    initial = {
        "A": load_jsonl(OUTPUT / "branches/A/recommendations.jsonl"),
        "C1": load_jsonl(OUTPUT / "branches/C1/recommendations.jsonl"),
        "C2": load_jsonl(OUTPUT / "branches/C2/recommendations.jsonl"),
    }
    candidate = json.loads((OUTPUT / "f420_0290_final_candidate.json").read_text(encoding="utf-8"))
    review = json.loads((OUTPUT / "f420_0290_review_report.json").read_text(encoding="utf-8"))
    f290 = {"eligible": review.get("status") == "ELIGIBLE", "candidate": candidate if review.get("status") == "ELIGIBLE" else None, "blocker": None if review.get("status") == "ELIGIBLE" else candidate, "attempts": review.get("attempts", 0), "report": review}
    patches = load_jsonl(OUTPUT / "exact_patch_registry.jsonl")
    result = consensus_and_package(authority, initial, patches, f290, before)
    print(json.dumps(result, sort_keys=True))
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("verify", "run-all", "resume-after-initial", "finalize-existing"))
    args = parser.parse_args()
    if args.phase == "verify":
        authority = verify_inputs()
        print(json.dumps({"status": authority["status"], "counts": {"risk": len(authority["risk"]), "patch": len(authority["patches"]), "successor": len(authority["successors"]), "blocker": 1}, "checksum_files": authority["checksum_files"]}, sort_keys=True))
        return 0
    if args.phase == "run-all":
        run_all()
    elif args.phase == "resume-after-initial":
        resume_after_initial()
    else:
        finalize_existing()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
