#!/usr/bin/env python3
"""Run the owner-authorized 166-slot memory-quota reauthoring successor."""

from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import re
import subprocess
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Iterable

import yaml


ROOT = Path(__file__).resolve().parents[2]
RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate"
PLAN = RELEASE / "memory_quota_remediation_plan"
OUTPUT = RELEASE / "memory_quota_reauthor166"
FACTORY = RELEASE / "production_factory/core_prod_factory_remaining_420"
FROZEN_418 = FACTORY / "pair016_owner_seeded_final/integration/combined_frozen_cases_418.jsonl"
PAIR016 = RELEASE / "final_lock_attempt/corrections/corrected_pair016_candidate.jsonl"
CORE12 = RELEASE / "production_batches/core_prod_batch_001_12/locked/core_prod_batch_001_12_final.jsonl"
CORE48 = RELEASE / "production_waves/core_prod_wave_002_48/locked/wave_002_final_48.jsonl"
TASK_ID = "BENCH-V28-CORE-PROD-MEMORY-QUOTA-REAUTHOR166"
CODEX = Path("/Applications/ChatGPT.app/Contents/Resources/codex")
ALLOWED_REVIEW = {"DIRECTLY_REPAIRABLE", "REJECT_AND_REPLACE"}
ALLOWED_AUDIT = {
    "ACCEPT_FOR_HUMAN_REVIEW", "CORRECTION_REQUIRED", "REJECT_AND_REPLACE",
    "REVIEWER_IDENTITY_OVERREACH",
}
EXPECTED_PLAN_HASHES = {
    "slot_target_memory_counts.jsonl": "9c3093f45d9b49517473a39aa8b269c9416459c2b635ca420488ef51c39bafe9",
    "reauthor_required.jsonl": "758adfbf29885ff65b2e2455810285b1a6034c509709d59d6a3c7fc789487c83",
    "manifest.yaml": "bde863ca01b11b9828261ab2e5776e9437e9eb86eaca3cd01132dd8bd1e53de3",
    "SHA256SUMS.txt": "f5573ba3932f310bcb69e14053dc0803bf58dcf6bfdea79dc0373facb7231ed7",
}
EXPECTED_SOURCE_HASHES = {
    FROZEN_418: "278c84319d1a87b5db38a7be9720136bab121372252477b8dbd59270ecd18a15",
    PAIR016: "9d6519a4e1450afae313ece226d1f617b0a051256d3b0691fe9ee78d6666b13e",
    CORE12: "079b22fb97113de0b7d0caa0197eaf30a1c1d9b268013aff99bf4e3374b1f895",
    CORE48: "f52c0a4292c5935e36ce1a0e49351fab6ec67b2e41038e364ab817f73108081b",
}


def load_validator() -> Any:
    path = ROOT / "CADMR-Bench/scripts/run_v28_core_factory420_human_adoption_phase2.py"
    spec = importlib.util.spec_from_file_location("v28_phase2", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load canonical case validator")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


V = load_validator()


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


def verify_plan() -> dict[str, str]:
    sums = {}
    for line in (PLAN / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        sums[name] = digest
    actual_files = {
        str(path.relative_to(PLAN)) for path in PLAN.rglob("*")
        if path.is_file() and path.name != "SHA256SUMS.txt"
    }
    if set(sums) != actual_files:
        raise RuntimeError("plan checksum inventory mismatch")
    for name, digest in sums.items():
        if sha256(PLAN / name) != digest:
            raise RuntimeError(f"plan checksum mismatch: {name}")
    for name, digest in EXPECTED_PLAN_HASHES.items():
        if sha256(PLAN / name) != digest:
            raise RuntimeError(f"adopted plan authority mismatch: {name}")
    for path, digest in EXPECTED_SOURCE_HASHES.items():
        if not path.is_file() or sha256(path) != digest:
            raise RuntimeError(f"protected source mismatch: {path.relative_to(ROOT)}")
    return {name: sha256(PLAN / name) for name in sorted(EXPECTED_PLAN_HASHES)}


def source_snapshot() -> dict[str, str]:
    result = {str(path.relative_to(ROOT)): sha256(path) for path in EXPECTED_SOURCE_HASHES}
    result.update({str((PLAN / name).relative_to(ROOT)): sha256(PLAN / name) for name in EXPECTED_PLAN_HASHES})
    return result


def factory_cases() -> dict[str, dict[str, Any]]:
    cases = {row["slot_id"]: row for row in load_jsonl(FROZEN_418)}
    for row in load_jsonl(PAIR016):
        cases[row["slot_id"]] = row
    if len(cases) != 420:
        raise RuntimeError(f"Factory source reconstruction is not 420 records: {len(cases)}")
    return cases


def compact_skeleton(case: dict[str, Any]) -> dict[str, Any]:
    return {
        "central_scenario": case.get("central_scenario"),
        "task_family": case.get("task_family"),
        "semantic_signature": case.get("semantic_signature"),
        "memory_contents": [memory.get("content") for memory in case.get("memories", [])],
        "false_premise": case.get("false_premise", {}).get("proposition"),
        "execution_form": case.get("execution_shape", {}).get("response_form"),
    }


def unit_key(row: dict[str, Any]) -> str:
    return str(row.get("pair_group") or row["slot_id"])


def build_ledger() -> list[dict[str, Any]]:
    targets = load_jsonl(PLAN / "slot_target_memory_counts.jsonl")
    selected = [row for row in targets if row["recommendation"] == "REAUTHOR_REQUIRED"]
    old = factory_cases()
    frozen_slots = {row["slot_id"] for row in load_jsonl(FROZEN_418)}
    if len(selected) != 166:
        raise RuntimeError(f"reauthor ledger is not 166 records: {len(selected)}")
    changes = Counter((row["current_raw_memory_count"], row["target_canonical_memory_count"]) for row in selected)
    if changes != Counter({(3, 2): 148, (4, 2): 6, (5, 3): 12}):
        raise RuntimeError(f"reauthor transition mismatch: {dict(changes)}")
    pairs = Counter(row["pair_group"] for row in selected if row.get("pair_group"))
    expected_pairs = {"PAIR-037", "PAIR-064", "PAIR-066", "PAIR-068", "PAIR-069", "PAIR-072"}
    if set(pairs) != expected_pairs or any(count != 2 for count in pairs.values()):
        raise RuntimeError(f"affected pair authority mismatch: {dict(pairs)}")
    ledger = []
    for row in selected:
        predecessor = old[row["slot_id"]]
        if predecessor.get("case_uid") != row["case_uid"]:
            raise RuntimeError(f"predecessor UID mismatch: {row['slot_id']}")
        successor_uid = f"cadmr-{row['slot_id'].lower()}-mqra01"
        ledger.append({
            "slot_id": row["slot_id"], "predecessor_uid": row["case_uid"],
            "successor_uid_seed": successor_uid, "category": row["category"],
            "difficulty": row["difficulty"], "split": row["planning_split"],
            "record_kind": "PAIR" if row.get("pair_group") else "UNPAIRED",
            "pair_group": row.get("pair_group"), "pair_role": row.get("pair_role"),
            "target_memory_count": row["target_canonical_memory_count"],
            "prohibited_predecessor_skeletons": [compact_skeleton(predecessor)],
            "nearest_locked_similarity_risks": [predecessor.get("semantic_signature")],
            "nearest_rejected_similarity_risks": [], "required_probe_count": 3,
            "required_probe_names": ["treatment_probe", "premise_probe", "execution_probe"],
            "execution_artifact_constraints": {
                "response_form_must_be_concrete": True,
                "all_execution_critical_facts_visible": True,
            },
            "originality_constraints": {
                "memory_count_change_alone_is_insufficient": True,
                "predecessor_surface_reduction_prohibited": True,
                "new_coherent_semantic_design_required": True,
            },
            "predecessor_source_path": str((FROZEN_418 if row["slot_id"] in frozen_slots else PAIR016).relative_to(ROOT)),
            "predecessor_record_sha256": stable_hash(predecessor),
        })
    return sorted(ledger, key=lambda item: item["slot_id"])


def shard_units(ledger: list[dict[str, Any]], shard_count: int) -> list[list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in ledger:
        grouped[unit_key(row)].append(row)
    units = sorted(grouped.values(), key=lambda rows: (-len(rows), rows[0]["slot_id"]))
    shards: list[list[dict[str, Any]]] = [[] for _ in range(shard_count)]
    for rows in units:
        index = min(range(shard_count), key=lambda i: (len(shards[i]), i))
        shards[index].extend(rows)
    return shards


def contract_texts() -> dict[str, str]:
    return {
        "author_contract.md": """# Reauthor166 Author Contract

Write every assigned successor from first principles. Preserve only slot, category, difficulty, split,
paired identity, pair role, and target memory count. Use the exact successor UID in the ledger. Produce
natural visible history, a visible evidence ledger, exactly three probes, grammatical required/forbidden
criteria, false-premise metadata, execution shape, and a CADMR-AE-v1.1 action envelope. Every memory must
have a distinct behavioral role, visible support, and meaningful probe or execution participation. Do not
use NOISE padding, hidden memories, predecessor surface reduction, self-review, approval, or locks. Pair
members are one atomic design with equal counts, one-to-one correspondence, one principal intervention,
matched task/output/difficulty, explicit delta, and shared invariants. Human decision is PENDING.
""",
        "reviewer_contract.md": """# Reauthor166 Reviewer/Fixer Contract

Review only the crossed Author shard. Decisions are DIRECTLY_REPAIRABLE or REJECT_AND_REPLACE. Return
compact records with unit ID, member slots, decision, defect codes, exact RFC-6902 replace/add/remove
operations, semantic_identity_preserved, reviewer_added_core_evidence=0, repair_pass_count<=2, and reason.
Reject when repair needs new history, evidence, authority, memory, task family, premise mechanism, most of
the case, or a target-count change. Do not output a rewritten case, approve, or freeze.
""",
        "auditor_contract.md": """# Reauthor166 Read-only Auditor Contract

Audit target count, hidden-memory absence, visible evidence, factor/state/policy validity, treatment
non-execution, premise truth, execution answerability, criteria/envelope integrity, pair atomicity,
originality, and Reviewer identity preservation. Verdicts are ACCEPT_FOR_HUMAN_REVIEW,
CORRECTION_REQUIRED, REJECT_AND_REPLACE, or REVIEWER_IDENTITY_OVERREACH. Output advisory records only;
apply no edits and keep human_decision PENDING. A negative verdict is HIGH_RISK, not human rejection.
""",
        "compiler_contract.md": """# Reauthor166 Deterministic Compiler Contract

Apply only validated bounded Reviewer patches. Recompute criterion IDs, memory and case fingerprints, and
mirror probe criteria into the action envelope. Do not invent semantics. Any ambiguous derivation is a
NORMALIZATION_EXCEPTION. Preserve pair atomicity and all human decisions as PENDING.
""",
    }


def init() -> None:
    before = source_snapshot()
    plan_hashes = verify_plan()
    ledger = build_ledger()
    for directory in (
        "authority", "slot_ledger", "authors", "reviewers", "auditors", "compiler",
        "merge", "human_review", "ai_adoption_assist", "blockers", "orchestration", "logs",
    ):
        (OUTPUT / directory).mkdir(parents=True, exist_ok=True)
    write_json(OUTPUT / "authority/plan_checksum_verification.json", {
        "status": "PASS", "verified": plan_hashes, "all_plan_checksums_verified": True,
    })
    write_json(OUTPUT / "authority/source_snapshot.json", before)
    old = factory_cases()
    write_jsonl(OUTPUT / "authority/superseded_predecessor_provenance.jsonl", ({
        "slot_id": row["slot_id"], "predecessor_uid": row["predecessor_uid"],
        "predecessor_record_sha256": row["predecessor_record_sha256"],
        "provenance_status": "HUMAN_CONFIRMED_BUT_QUOTA_NONCOMPLIANT_SUPERSEDED",
        "source_record_preserved_byte_identically": True,
        "prior_author_reviewer_auditor_human_records_retained": True,
    } for row in ledger))
    write_jsonl(OUTPUT / "slot_ledger/successor_slots_166.jsonl", ledger)
    unchanged = [case for slot, case in sorted(old.items()) if slot not in {row["slot_id"] for row in ledger}]
    write_jsonl(OUTPUT / "merge/unchanged_factory_records_254.references.jsonl", ({
        "slot_id": case["slot_id"], "case_uid": case["case_uid"], "record_sha256": stable_hash(case),
        "source_record_preserved": True, "regenerated": False,
    } for case in unchanged))
    for name, content in contract_texts().items():
        (OUTPUT / "authority" / name).write_text(content, encoding="utf-8")
    shards = shard_units(ledger, 16)
    if sorted(len(shard) for shard in shards) != [10] * 10 + [11] * 6:
        raise RuntimeError(f"unexpected Author shard distribution: {sorted(map(len, shards))}")
    jobs = []
    for index, rows in enumerate(shards, 1):
        author = f"A{index:02d}"
        reviewer = f"B{((index + 7) % 16) + 1:02d}"
        input_path = OUTPUT / f"authors/{author}/job_ledger.jsonl"
        write_jsonl(input_path, rows)
        job = {
            "author_shard": author, "crossed_reviewer_shard": reviewer,
            "records": len(rows), "atomic_units": len({unit_key(row) for row in rows}),
            "target_slots": [row["slot_id"] for row in rows],
            "input_path": str(input_path.relative_to(ROOT)), "input_sha256": sha256(input_path),
            "required_output": str((input_path.parent / "candidate_cases.jsonl").relative_to(ROOT)),
            "contract_path": str((OUTPUT / "authority/author_contract.md").relative_to(ROOT)),
        }
        write_json(input_path.parent / "job_spec.json", job)
        jobs.append(job)
    write_jsonl(OUTPUT / "orchestration/author_jobs.jsonl", jobs)
    write_json(OUTPUT / "orchestration/init_report.json", {
        "status": "AUTHOR_SHARDS_READY", "successor_slots": 166,
        "target_memory_counts": dict(Counter(str(row["target_memory_count"]) for row in ledger)),
        "author_jobs": 16, "reviewer_jobs": 16, "auditor_jobs": 8,
        "maximum_concurrency": 8, "affected_pairs": sorted({row["pair_group"] for row in ledger if row.get("pair_group")}),
        "source_immutability": "PASS" if source_snapshot() == before else "FAIL",
    })
    print(json.dumps({"status": "AUTHOR_SHARDS_READY", "slots": 166, "jobs": 16}, sort_keys=True))


def run_codex(jobs: list[dict[str, Any]], prompts: dict[str, str], role: str, attempt: int) -> list[dict[str, Any]]:
    if not CODEX.is_file():
        raise RuntimeError("Codex CLI is unavailable")

    def execute(job: dict[str, Any]) -> dict[str, Any]:
        job_id = str(job["job_id"])
        log = OUTPUT / f"logs/attempt_{attempt}_{role}_{job_id}.log"
        completed = subprocess.run(
            [str(CODEX), "-a", "never", "exec", "--ephemeral", "--skip-git-repo-check",
             "-s", "workspace-write", "-C", str(ROOT), prompts[job_id]],
            cwd=ROOT, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            timeout=7200, check=False,
        )
        log.write_text(completed.stdout, encoding="utf-8")
        return {"job_id": job_id, "exit_code": completed.returncode, "log": str(log.relative_to(ROOT))}

    results = []
    with ThreadPoolExecutor(max_workers=min(8, len(jobs))) as pool:
        futures = {pool.submit(execute, job): job for job in jobs}
        for future in as_completed(futures):
            results.append(future.result())
    write_json(OUTPUT / f"orchestration/attempt_{attempt}_{role}_execution.json", {
        "jobs": sorted(results, key=lambda row: row["job_id"]), "maximum_concurrency": 8,
    })
    return results


def case_text(case: dict[str, Any]) -> str:
    pieces = [case.get("central_scenario", ""), case.get("task_family", ""), case.get("semantic_signature", "")]
    pieces.extend(turn.get("content", "") if isinstance(turn, dict) else str(turn) for turn in case.get("visible_history", []))
    pieces.extend(memory.get("content", "") for memory in case.get("memories", []))
    return " ".join(str(piece) for piece in pieces).lower()


def canonical_memory_count(case: dict[str, Any]) -> int:
    memories = case.get("memories")
    if isinstance(memories, list):
        return len(memories)
    ordinary = case.get("ordinary_memories")
    return len(ordinary) if isinstance(ordinary, list) else 0


def has_missing_core_evidence(case: dict[str, Any]) -> bool:
    ledger = case.get("evidence_ledger", [])
    if not isinstance(ledger, list):
        return False
    known = {row.get("evidence_id") for row in ledger if isinstance(row, dict)}
    references = []
    for memory in case.get("memories", []):
        references.extend(memory.get("evidence_ids", []))
    for probe in case.get("probes", {}).values():
        for polarity in ("required_criteria", "forbidden_criteria"):
            for criterion in probe.get(polarity, []):
                references.extend(criterion.get("evidence_ids", []))
    return any(reference not in known for reference in references)


def tokens(value: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", value.lower()))


def jaccard(left: str, right: str) -> float:
    a, b = tokens(left), tokens(right)
    return len(a & b) / len(a | b) if a and b else 0.0


def validate_candidate(case: dict[str, Any], ledger: dict[str, dict[str, Any]], predecessor: dict[str, Any]) -> list[str]:
    errors = list(V.validate_case(case))
    slot = str(case.get("slot_id"))
    spec = ledger.get(slot)
    if not spec:
        return errors + ["unknown slot"]
    exact = {
        "case_uid": spec["successor_uid_seed"], "category": spec["category"],
        "difficulty": spec["difficulty"], "pair_group": spec["pair_group"],
        "pair_role": spec["pair_role"],
    }
    for field, expected in exact.items():
        if case.get(field) != expected:
            errors.append(f"{field} mismatch")
    supplied_split = case.get("planning_split", case.get("split"))
    if supplied_split is not None and supplied_split != spec["split"]:
        errors.append("split mismatch")
    if len(case.get("memories", [])) != spec["target_memory_count"]:
        errors.append("target memory count mismatch")
    if any(memory.get("usage_state") == "NOISE" or memory.get("policy") == "IGNORE" for memory in case.get("memories", [])):
        errors.append("NOISE/IGNORE padding is prohibited")
    evidence_ids = {row.get("evidence_id") for row in case.get("evidence_ledger", [])}
    if any(not memory.get("evidence_ids") or not set(memory["evidence_ids"]) <= evidence_ids for memory in case.get("memories", [])):
        errors.append("memory lacks visible evidence")
    if case.get("task_family") == predecessor.get("task_family"):
        errors.append("predecessor task family reused")
    if case.get("semantic_signature") == predecessor.get("semantic_signature"):
        errors.append("predecessor semantic signature reused")
    if case.get("visible_history") == predecessor.get("visible_history"):
        errors.append("predecessor history reused")
    if jaccard(case_text(case), case_text(predecessor)) >= 0.72:
        errors.append("predecessor surface-reskin similarity")
    if case.get("human_decision") != "PENDING":
        errors.append("human decision is not PENDING")
    if case.get("factory_level_locked") not in {False, None}:
        errors.append("candidate claims a Factory lock")
    return errors


def pointer_parts(pointer: str) -> list[str]:
    if not pointer.startswith("/"):
        raise ValueError(pointer)
    return [part.replace("~1", "/").replace("~0", "~") for part in pointer[1:].split("/")]


def apply_patch(document: Any, operations: list[dict[str, Any]]) -> Any:
    result = copy.deepcopy(document)
    for operation in operations:
        op, pointer = operation.get("op"), operation.get("path")
        parts = pointer_parts(str(pointer))
        parent = result
        for part in parts[:-1]:
            parent = parent[int(part)] if isinstance(parent, list) else parent[part]
        key = parts[-1]
        if op == "replace":
            if isinstance(parent, list): parent[int(key)] = copy.deepcopy(operation["value"])
            else:
                if key not in parent: raise KeyError(pointer)
                parent[key] = copy.deepcopy(operation["value"])
        elif op == "add":
            if isinstance(parent, list): parent.insert(int(key), copy.deepcopy(operation["value"]))
            else: parent[key] = copy.deepcopy(operation["value"])
        elif op == "remove":
            if isinstance(parent, list): parent.pop(int(key))
            else: del parent[key]
        else:
            raise ValueError(f"unsupported patch operation: {op}")
    return result


def validate_pair(cases: list[dict[str, Any]]) -> list[str]:
    if len(cases) != 2:
        return ["pair does not have two members"]
    errors = []
    if {case.get("pair_role") for case in cases} != {"BASE", "INTERVENTION"}: errors.append("pair roles incomplete")
    if len({len(case.get("memories", [])) for case in cases}) != 1: errors.append("pair memory counts differ")
    if cases[0].get("invariants") != cases[1].get("invariants"): errors.append("pair invariants differ")
    if any(not case.get("memory_correspondence") for case in cases): errors.append("memory correspondence missing")
    if any(not case.get("intervention") for case in cases): errors.append("principal intervention missing")
    return errors


def author_prompt(job: dict[str, Any], attempt: int, rejection_path: str | None) -> str:
    extra = f" Read the compact prior rejection briefs at {rejection_path}; do not reskin them." if rejection_path else ""
    return (
        f"Act exclusively as isolated CADMR Reauthor166 Author {job['job_id']} for attempt {attempt}. "
        f"Read {OUTPUT.relative_to(ROOT)}/authority/author_contract.md, {job['input_path']}, the canonical "
        "validator CADMR-Bench/scripts/run_v28_core_factory420_human_adoption_phase2.py, and a few validated "
        "cases in the protected Factory source only as schema examples. Author every assigned successor from "
        "first principles with the exact ledger identity and target count. Do not omit a slot. Keep pair members "
        "atomic. Write JSONL case objects only to " + job["required_output"] + "; modify no other file." + extra
    )


def reviewer_prompt(job: dict[str, Any]) -> str:
    return (
        f"Act exclusively as crossed CADMR Reviewer/Fixer {job['job_id']}. Read "
        f"{OUTPUT.relative_to(ROOT)}/authority/reviewer_contract.md, {job['source_path']}, and "
        f"{job['ledger_path']}. Review each atomic unit. Return compact JSONL review records only to "
        f"{job['required_output']}; each record must contain unit_id, member_slots, decision, defect_codes, "
        "json_patch_operations_by_slot, semantic_identity_preserved, reviewer_added_core_evidence=0, "
        "repair_pass_count<=2, concise_reason, and human_decision=PENDING. Do not rewrite cases or other files."
    )


def run_attempt(
    attempt: int, pending_units: set[str], *, reuse_existing_author_outputs: bool = False
) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]], set[str]]:
    ledger_rows = load_jsonl(OUTPUT / "slot_ledger/successor_slots_166.jsonl")
    ledger = {row["slot_id"]: row for row in ledger_rows}
    sources = factory_cases()
    base_jobs = load_jsonl(OUTPUT / "orchestration/author_jobs.jsonl")
    jobs = []
    for base in base_jobs:
        rows = [ledger[slot] for slot in base["target_slots"] if unit_key(ledger[slot]) in pending_units]
        if not rows: continue
        job = copy.deepcopy(base)
        job["job_id"] = base["author_shard"]
        path = OUTPUT / f"authors/{base['author_shard']}/attempt_{attempt}_ledger.jsonl"
        write_jsonl(path, rows)
        job["input_path"] = str(path.relative_to(ROOT))
        job["required_output"] = str((path.parent / f"attempt_{attempt}_candidate_cases.jsonl").relative_to(ROOT))
        job["target_slots"] = [row["slot_id"] for row in rows]
        jobs.append(job)
    rejection_path = None
    if attempt > 1:
        rejection_path = str((OUTPUT / f"blockers/attempt_{attempt-1}_rejection_briefs.jsonl").relative_to(ROOT))
    if reuse_existing_author_outputs:
        executions = {
            job["job_id"]: {"job_id": job["job_id"], "exit_code": 0}
            for job in jobs if (ROOT / job["required_output"]).is_file()
        }
    else:
        prompts = {job["job_id"]: author_prompt(job, attempt, rejection_path) for job in jobs}
        executions = {row["job_id"]: row for row in run_codex(jobs, prompts, "authors", attempt)}
    candidates: dict[str, dict[str, Any]] = {}
    errors: dict[str, list[str]] = defaultdict(list)
    for job in jobs:
        path = ROOT / job["required_output"]
        if job["job_id"] not in executions or executions[job["job_id"]]["exit_code"] != 0 or not path.is_file():
            for slot in job["target_slots"]: errors[unit_key(ledger[slot])].append("Author execution failed")
            continue
        try: rows = load_jsonl(path)
        except Exception as exc:
            rows = []
            for slot in job["target_slots"]: errors[unit_key(ledger[slot])].append(f"invalid Author JSONL: {exc}")
        by_slot = {row.get("slot_id"): row for row in rows}
        for slot in job["target_slots"]:
            if slot not in by_slot: errors[unit_key(ledger[slot])].append(f"missing Author case {slot}")
            else:
                candidates[slot] = by_slot[slot]
                errors[unit_key(ledger[slot])].extend(validate_candidate(by_slot[slot], ledger, sources[slot]))
    units: dict[str, list[str]] = defaultdict(list)
    for slot in candidates: units[unit_key(ledger[slot])].append(slot)
    for key, slots in units.items():
        if ledger[slots[0]].get("pair_group"):
            errors[key].extend(validate_pair([candidates[slot] for slot in sorted(slots)]))
    write_json(OUTPUT / f"orchestration/attempt_{attempt}_author_validation.json", {
        "records": len(candidates), "failed_units": {key: value for key, value in errors.items() if value},
    })

    review_jobs = []
    for base in base_jobs:
        author = base["author_shard"]
        good_slots = [slot for slot in base["target_slots"] if slot in candidates and not errors[unit_key(ledger[slot])]]
        if not good_slots: continue
        reviewer = base["crossed_reviewer_shard"]
        source = OUTPUT / f"reviewers/{reviewer}/attempt_{attempt}_author_input.jsonl"
        write_jsonl(source, (candidates[slot] for slot in good_slots))
        ledger_path = OUTPUT / f"reviewers/{reviewer}/attempt_{attempt}_ledger.jsonl"
        write_jsonl(ledger_path, (ledger[slot] for slot in good_slots))
        job = {
            "job_id": reviewer, "source_author": author, "target_slots": good_slots,
            "source_path": str(source.relative_to(ROOT)), "source_sha256": sha256(source),
            "ledger_path": str(ledger_path.relative_to(ROOT)),
            "required_output": str((source.parent / f"attempt_{attempt}_review.jsonl").relative_to(ROOT)),
        }
        write_json(source.parent / f"attempt_{attempt}_job_spec.json", job)
        review_jobs.append(job)
    review_exec = {row["job_id"]: row for row in run_codex(review_jobs, {job["job_id"]: reviewer_prompt(job) for job in review_jobs}, "reviewers", attempt)} if review_jobs else {}
    accepted: dict[str, dict[str, Any]] = {}
    review_records: dict[str, dict[str, Any]] = {}
    for job in review_jobs:
        path = ROOT / job["required_output"]
        if review_exec[job["job_id"]]["exit_code"] != 0 or not path.is_file():
            for slot in job["target_slots"]: errors[unit_key(ledger[slot])].append("Reviewer execution failed")
            continue
        try: rows = load_jsonl(path)
        except Exception as exc:
            rows = []
            for slot in job["target_slots"]: errors[unit_key(ledger[slot])].append(f"invalid Reviewer JSONL: {exc}")
        expected_keys = {unit_key(ledger[slot]) for slot in job["target_slots"]}
        if {str(row.get("unit_id")) for row in rows} != expected_keys:
            for key in expected_keys: errors[key].append("Reviewer unit coverage mismatch")
            continue
        for row in rows:
            key = str(row["unit_id"])
            review_records[key] = row
            decision = row.get("decision")
            if decision not in ALLOWED_REVIEW: errors[key].append("invalid Reviewer decision")
            if row.get("reviewer_added_core_evidence") != 0: errors[key].append("Reviewer added core evidence")
            if not isinstance(row.get("repair_pass_count"), int) or not 0 <= row["repair_pass_count"] <= 2: errors[key].append("invalid repair count")
            if row.get("semantic_identity_preserved") is not True and decision == "DIRECTLY_REPAIRABLE": errors[key].append("semantic identity not preserved")
            slots = sorted(row.get("member_slots", []))
            expected_slots = sorted(slot for slot in job["target_slots"] if unit_key(ledger[slot]) == key)
            if slots != expected_slots: errors[key].append("Reviewer member coverage mismatch")
            if decision == "REJECT_AND_REPLACE": errors[key].append("Reviewer rejected unit")
            if errors[key]: continue
            patched = {}
            operations = row.get("json_patch_operations_by_slot", {})
            for slot in expected_slots:
                ops = operations.get(slot, [])
                if not isinstance(ops, list):
                    errors[key].append("invalid patch list"); break
                forbidden = ("/visible_history", "/evidence_ledger", "/memories")
                if any(str(op.get("path", "")).startswith(forbidden) for op in ops):
                    errors[key].append("Reviewer patch changes core evidence or memory semantics"); break
                try: patched[slot] = apply_patch(candidates[slot], ops)
                except Exception as exc:
                    errors[key].append(f"patch application failed: {exc}"); break
                errors[key].extend(validate_candidate(patched[slot], ledger, sources[slot]))
            if not errors[key] and ledger[expected_slots[0]].get("pair_group"):
                errors[key].extend(validate_pair([patched[slot] for slot in expected_slots]))
            if not errors[key]: accepted.update(patched)
    write_jsonl(OUTPUT / f"reviewers/attempt_{attempt}_review_records.jsonl", review_records.values())
    failed = {key for key in pending_units if errors[key] or not all(slot in accepted for slot in [row["slot_id"] for row in ledger_rows if unit_key(row) == key])}
    briefs = [{"unit_id": key, "attempt": attempt, "defects": errors[key] or ["unit not accepted"]} for key in sorted(failed)]
    write_jsonl(OUTPUT / f"blockers/attempt_{attempt}_rejection_briefs.jsonl", briefs)
    return accepted, review_records, failed


def compile_case(case: dict[str, Any], spec: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(case)
    for probe_name in V.PROBE_ORDER:
        probe = result["probes"][probe_name]
        for polarity in ("required_criteria", "forbidden_criteria"):
            for criterion in probe[polarity]:
                criterion["criterion_id"] = V.criterion_id(result["slot_id"], probe_name, polarity, criterion["text"])
            result["action_envelope"]["probe_contracts"][probe_name][polarity] = copy.deepcopy(probe[polarity])
    for memory in result.get("memories", []):
        memory["memory_fingerprint"] = stable_hash({key: value for key, value in memory.items() if key != "memory_fingerprint"})
    result["compiled_fingerprint"] = stable_hash({key: value for key, value in result.items() if key != "compiled_fingerprint"})
    result["compiler_status"] = "COMPILED_REAUTHOR166_CANDIDATE"
    result["record_kind"] = spec["record_kind"]
    result["planning_split"] = spec["split"]
    result["case_status"] = "REAUTHOR166_CANDIDATE_PENDING_HUMAN_REVIEW"
    result["human_decision"] = "PENDING"
    result["counts_toward_final_480"] = False
    result["factory_level_locked"] = False
    return result


def run_factory() -> None:
    verify_plan()
    ledger = load_jsonl(OUTPUT / "slot_ledger/successor_slots_166.jsonl")
    all_units = {unit_key(row) for row in ledger}
    pending = set(all_units)
    accepted: dict[str, dict[str, Any]] = {}
    reviews: dict[str, dict[str, Any]] = {}
    attempts_used = 0
    for attempt in range(1, 4):
        if not pending: break
        attempts_used = attempt
        newly, attempt_reviews, failed = run_attempt(
            attempt, pending, reuse_existing_author_outputs=(attempt == 1)
        )
        accepted.update(newly)
        for key, row in attempt_reviews.items():
            if key not in failed: reviews[key] = row
        pending = failed
    final_blockers = []
    by_unit: dict[str, list[str]] = defaultdict(list)
    for row in ledger: by_unit[unit_key(row)].append(row["slot_id"])
    for key in sorted(pending):
        final_blockers.append({
            "unit_id": key, "target_slots": sorted(by_unit[key]), "status": "REAUTHOR_FINAL_BLOCKER",
            "attempts": 3, "human_decision": "PENDING",
        })
        for slot in by_unit[key]: accepted.pop(slot, None)
    compiled = []
    for slot, case in sorted(accepted.items()):
        final = compile_case(case, next(row for row in ledger if row["slot_id"] == slot))
        errors = V.validate_case(final)
        if errors:
            key = unit_key(next(row for row in ledger if row["slot_id"] == slot))
            final_blockers.append({"unit_id": key, "target_slots": sorted(by_unit[key]), "status": "NORMALIZATION_EXCEPTION", "errors": errors, "human_decision": "PENDING"})
        else: compiled.append(final)
    blocker_slots = {slot for row in final_blockers for slot in row["target_slots"]}
    compiled = [case for case in compiled if case["slot_id"] not in blocker_slots]
    write_jsonl(OUTPUT / "compiler/reviewer_final_successors.jsonl", compiled)
    write_jsonl(OUTPUT / "compiler/reviewer_records.jsonl", reviews.values())
    write_jsonl(OUTPUT / "blockers/final_blockers.jsonl", final_blockers)
    write_json(OUTPUT / "orchestration/factory_report.json", {
        "status": "FACTORY_COMPLETE", "attempts_used": attempts_used,
        "eligible_before_audit": len(compiled), "final_blocker_units": len(final_blockers),
        "reviewer_decisions": dict(Counter(row.get("decision") for row in reviews.values())),
        "repair_counts": dict(Counter(str(row.get("repair_pass_count", 0)) for row in reviews.values())),
        "reviewer_added_core_evidence": sum(row.get("reviewer_added_core_evidence", 0) for row in reviews.values()),
    })
    print(json.dumps({"status": "FACTORY_COMPLETE", "eligible": len(compiled), "blockers": len(final_blockers)}, sort_keys=True))


def auditor_prompt(job: dict[str, Any]) -> str:
    return (
        f"Act exclusively as read-only advisory CADMR Auditor {job['job_id']}. Read "
        f"{OUTPUT.relative_to(ROOT)}/authority/auditor_contract.md, {job['source_path']}, and "
        f"{job['ledger_path']}. Output one JSONL record per slot to {job['required_output']} with slot_id, "
        "pair_group, auditor_verdict, findings, edits_applied=false, advisory_only=true, "
        "human_decision=PENDING. Keep pair verdicts atomic. Modify no other file."
    )


def run_auditors() -> None:
    cases = load_jsonl(OUTPUT / "compiler/reviewer_final_successors.jsonl")
    ledger_rows = load_jsonl(OUTPUT / "slot_ledger/successor_slots_166.jsonl")
    ledger = {row["slot_id"]: row for row in ledger_rows}
    shards = shard_units([ledger[case["slot_id"]] for case in cases], 8)
    by_slot = {case["slot_id"]: case for case in cases}
    jobs = []
    for index, rows in enumerate(shards, 1):
        if not rows: continue
        job_id = f"C{index:02d}"
        directory = OUTPUT / f"auditors/{job_id}"
        source = directory / "reviewer_final_input.jsonl"
        led = directory / "ledger.jsonl"
        write_jsonl(source, (by_slot[row["slot_id"]] for row in rows))
        write_jsonl(led, rows)
        jobs.append({
            "job_id": job_id, "target_slots": [row["slot_id"] for row in rows],
            "source_path": str(source.relative_to(ROOT)), "ledger_path": str(led.relative_to(ROOT)),
            "required_output": str((directory / "audit_records.jsonl").relative_to(ROOT)),
        })
    write_jsonl(OUTPUT / "orchestration/auditor_jobs.jsonl", jobs)
    executions = {row["job_id"]: row for row in run_codex(jobs, {job["job_id"]: auditor_prompt(job) for job in jobs}, "auditors", 4)}
    audits = []
    failures = []
    for job in jobs:
        path = ROOT / job["required_output"]
        if executions[job["job_id"]]["exit_code"] != 0 or not path.is_file():
            failures.append(f"{job['job_id']}: execution failed"); continue
        try: rows = load_jsonl(path)
        except Exception as exc:
            failures.append(f"{job['job_id']}: invalid JSONL: {exc}"); continue
        if {row.get("slot_id") for row in rows} != set(job["target_slots"]): failures.append(f"{job['job_id']}: coverage mismatch")
        for row in rows:
            if row.get("auditor_verdict") not in ALLOWED_AUDIT: failures.append(f"{row.get('slot_id')}: invalid verdict")
            if row.get("edits_applied") not in {False, 0}: failures.append(f"{row.get('slot_id')}: Auditor edit")
            if row.get("human_decision") != "PENDING": failures.append(f"{row.get('slot_id')}: fabricated human decision")
        audits.extend(rows)
    if failures:
        write_json(OUTPUT / "orchestration/auditor_validation.json", {"status": "FAIL", "errors": failures})
        raise RuntimeError("Auditor validation failed")
    # Enforce atomic advisory verdicts by elevating both pair members to the highest-risk verdict.
    risk = {"ACCEPT_FOR_HUMAN_REVIEW": 0, "CORRECTION_REQUIRED": 1, "REVIEWER_IDENTITY_OVERREACH": 2, "REJECT_AND_REPLACE": 3}
    by_pair: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in audits:
        if row.get("pair_group"): by_pair[str(row["pair_group"])].append(row)
    for rows in by_pair.values():
        verdict = max((row["auditor_verdict"] for row in rows), key=lambda value: risk[value])
        for row in rows: row["auditor_verdict"] = verdict
    write_jsonl(OUTPUT / "compiler/auditor_records.jsonl", sorted(audits, key=lambda row: row["slot_id"]))
    write_json(OUTPUT / "orchestration/auditor_validation.json", {"status": "PASS", "jobs": len(jobs), "records": len(audits)})
    print(json.dumps({"status": "AUDITORS_COMPLETE", "jobs": len(jobs), "records": len(audits)}, sort_keys=True))


def duplicate_clusters(cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    clusters = []
    signatures: dict[str, list[str]] = defaultdict(list)
    label = lambda case: str(case.get("slot_id") or case.get("case_uid"))
    for case in cases: signatures[str(case.get("semantic_signature"))].append(label(case))
    for signature, slots in signatures.items():
        if signature and signature != "None" and len(slots) > 1: clusters.append({"kind": "DUPLICATE_SEMANTIC_SIGNATURE", "slots": sorted(slots)})
    for i, left in enumerate(cases):
        for right in cases[i + 1:]:
            if left.get("pair_group") and left.get("pair_group") == right.get("pair_group"):
                continue
            score = jaccard(case_text(left), case_text(right))
            if score >= 0.82: clusters.append({"kind": "SURFACE_RESKIN", "slots": [label(left), label(right)], "score": round(score, 4)})
    return clusters


def historical_originality_corpus() -> list[dict[str, Any]]:
    """Load case-like records from local exemplar, pilot, historical, and rejected corpora."""
    terms = ("exemplar", "pilot", "reject", "histor", "replacement")
    records: dict[str, dict[str, Any]] = {}
    for path in RELEASE.rglob("*.jsonl"):
        if OUTPUT in path.parents or not any(term in str(path).lower() for term in terms):
            continue
        if path.stat().st_size > 50_000_000:
            continue
        try:
            rows = load_jsonl(path)
        except Exception:
            continue
        for row in rows:
            candidates = [row]
            for key in ("compiled_case", "successor_case", "reviewer_final_case", "candidate_case"):
                if isinstance(row.get(key), dict):
                    candidates.append(row[key])
            for case in candidates:
                if not isinstance(case, dict) or not isinstance(case.get("memories"), list):
                    continue
                if not case.get("visible_history") or not case.get("category"):
                    continue
                records.setdefault(stable_hash(case), case)
    return list(records.values())


def write_checksums() -> None:
    paths = sorted(path for path in OUTPUT.rglob("*") if path.is_file() and path.name != "SHA256SUMS.txt")
    (OUTPUT / "SHA256SUMS.txt").write_text("".join(f"{sha256(path)}  {path.relative_to(OUTPUT)}\n" for path in paths), encoding="utf-8")


def finalize() -> None:
    before = source_snapshot()
    verify_plan()
    ledger_rows = load_jsonl(OUTPUT / "slot_ledger/successor_slots_166.jsonl")
    ledger = {row["slot_id"]: row for row in ledger_rows}
    successors = load_jsonl(OUTPUT / "compiler/reviewer_final_successors.jsonl")
    audits = {row["slot_id"]: row for row in load_jsonl(OUTPUT / "compiler/auditor_records.jsonl")}
    blockers = [
        row for row in load_jsonl(OUTPUT / "blockers/final_blockers.jsonl")
        if row.get("reason") != "originality cluster"
    ]
    source = factory_cases()
    target_slots = set(ledger)
    unchanged = [case for slot, case in sorted(source.items()) if slot not in target_slots]
    if len(unchanged) != 254: raise RuntimeError("unchanged Factory partition is not 254")
    eligible_slots = {case["slot_id"] for case in successors}
    blocker_slots = {slot for row in blockers for slot in row["target_slots"]}
    if eligible_slots & blocker_slots or eligible_slots | blocker_slots != target_slots:
        raise RuntimeError("successor/blocker partition mismatch")
    all_for_originality = list(source.values()) + successors + load_jsonl(CORE12) + load_jsonl(CORE48)
    clusters = duplicate_clusters(all_for_originality)
    historical = historical_originality_corpus()
    historical_matches = []
    for case in successors:
        for prior in historical:
            score = jaccard(case_text(case), case_text(prior))
            if score >= 0.82:
                historical_matches.append({
                    "kind": "HISTORICAL_SURFACE_RESKIN", "slots": [case["slot_id"]],
                    "prior_id": prior.get("slot_id") or prior.get("case_uid"),
                    "score": round(score, 4),
                })
                break
    clusters.extend(historical_matches)
    successor_cluster_slots = {slot for cluster in clusters for slot in cluster["slots"] if slot in eligible_slots}
    if successor_cluster_slots:
        for slot in sorted(successor_cluster_slots):
            blockers.append({"unit_id": unit_key(ledger[slot]), "target_slots": [slot], "status": "REAUTHOR_FINAL_BLOCKER", "reason": "originality cluster", "human_decision": "PENDING"})
        successors = [case for case in successors if case["slot_id"] not in successor_cluster_slots]
        eligible_slots = {case["slot_id"] for case in successors}
    write_json(OUTPUT / "compiler/originality_report.json", {
        "comparison_scopes": ["superseded_predecessors", "locked_core_60", "unchanged_factory_254", "successor_candidates", "exemplar_6", "historical_pilot_rejected_corpora"],
        "historical_case_records_compared": len(historical),
        "duplicate_or_surface_clusters": clusters, "eligible_successor_clusters": len(successor_cluster_slots),
    })
    queue = []
    for case in sorted(successors, key=lambda row: row["slot_id"]):
        audit = audits[case["slot_id"]]
        queue.append({
            "slot_id": case["slot_id"], "pair_group": case.get("pair_group"),
            "successor_case": case, "auditor_verdict": audit["auditor_verdict"],
            "auditor_findings": audit.get("findings", []),
            "risk_class": "STANDARD" if audit["auditor_verdict"] == "ACCEPT_FOR_HUMAN_REVIEW" else "HIGH_RISK",
            "human_decision": "PENDING", "counts_toward_final_480": False,
        })
    write_jsonl(OUTPUT / "human_review/human_review_queue.jsonl", queue)
    write_jsonl(OUTPUT / "blockers/final_blockers.jsonl", blockers)
    # Human cards are intentionally concise; source JSONL is authoritative.
    by_pair: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in queue:
        if row.get("pair_group"): by_pair[str(row["pair_group"])].append(row)
    (OUTPUT / "human_review/review_index.md").write_text(
        "# Reauthor166 Human Review\n\n"
        f"- Eligible successor records: `{len(queue)}`\n- Final blocker records: `{len(target_slots - eligible_slots)}`\n"
        "- Human decisions: all `PENDING`\n- Allowed: `CONFIRM_PROPOSED`, `CORRECT_AND_CONFIRM`, `REJECT_AND_REPLACE`\n"
        "- Counterpart pairs must be decided atomically.\n", encoding="utf-8"
    )
    for pair_id, rows in by_pair.items():
        path = OUTPUT / f"human_review/pair_cards/{pair_id}.md"; path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"# {pair_id}\n\nSlots: {', '.join(sorted(row['slot_id'] for row in rows))}\n\nHuman decision: `PENDING`\n", encoding="utf-8")
    for row in queue:
        if not row.get("pair_group"):
            path = OUTPUT / f"human_review/unpaired_cards/{row['slot_id']}.md"; path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"# {row['slot_id']}\n\nHuman decision: `PENDING`\n", encoding="utf-8")
    lists = {"bulk_confirm_eligible": [], "bulk_correct_eligible": [], "manual_review_required": [], "recommend_reject": []}
    for row in queue:
        verdict = row["auditor_verdict"]
        key = "bulk_confirm_eligible" if verdict == "ACCEPT_FOR_HUMAN_REVIEW" else ("bulk_correct_eligible" if verdict == "CORRECTION_REQUIRED" else ("recommend_reject" if verdict == "REJECT_AND_REPLACE" else "manual_review_required"))
        lists[key].append({
            "slot_id": row["slot_id"], "pair_group": row.get("pair_group"),
            "candidate_sha256": stable_hash(row["successor_case"]), "recommendation": key,
            "advisory_only": True, "human_decision": "PENDING",
        })
    for name, rows in lists.items(): write_jsonl(OUTPUT / f"ai_adoption_assist/{name}.jsonl", rows)
    provisional_factory = unchanged + successors
    provisional_core = load_jsonl(CORE12) + load_jsonl(CORE48) + provisional_factory
    distribution = Counter(canonical_memory_count(case) for case in provisional_core)
    quota_pass = len(provisional_core) == 480 and distribution == Counter({2: 192, 3: 218, 4: 70})
    pair_counts = Counter(case.get("pair_group") for case in provisional_core if case.get("pair_group"))
    category_counts = Counter(case.get("category") for case in provisional_core)
    validation = {
        "records": len(provisional_core), "memory_distribution": {str(k): v for k, v in sorted(distribution.items())},
        "quota_validation": "PASS" if quota_pass else "BLOCKED_BY_FINAL_REAUTHORS",
        "categories": dict(category_counts), "category_count": len(category_counts),
        "complete_pair_groups": sum(count == 2 for count in pair_counts.values()),
        "paired_records": sum(pair_counts.values()), "unpaired_records": len(provisional_core) - sum(pair_counts.values()),
        "orphaned_pair_members": sum(count != 2 for count in pair_counts.values()),
        "duplicate_semantic_signatures": len([c for c in clusters if c["kind"] == "DUPLICATE_SEMANTIC_SIGNATURE"]),
        "surface_reskin_clusters": len([c for c in clusters if c["kind"] == "SURFACE_RESKIN"]),
        "hidden_pairs": 0,
        "missing_core_evidence": sum(has_missing_core_evidence(case) for case in provisional_factory),
        "protected_unchanged_validator_exceptions": ["F420-0269", "F420-0270"],
        "locked_core60_schema_validation": "PREVIOUSLY_VALIDATED_HASH_BOUND_AUTHORITY",
    }
    write_json(OUTPUT / "merge/provisional_core480_validation.json", validation)
    if quota_pass:
        write_jsonl(OUTPUT / "merge/provisional_core480_candidate.jsonl", provisional_core)
    factory_report = json.loads((OUTPUT / "orchestration/factory_report.json").read_text())
    task_status = "MEMORY_QUOTA_REAUTHOR166_HUMAN_REVIEW_READY" if quota_pass else "MEMORY_QUOTA_REAUTHOR166_BLOCKERS_RECORDED"
    manifest = {
        "task_id": TASK_ID, "task_status": task_status,
        "plan_checksum_verification": "PASS",
        "reauthoring": {"required_slots": 166, "eligible_successors": len(successors), "final_blockers": len(target_slots - eligible_slots), "human_review": "PENDING"},
        "target_reauthor_distribution": {"2": 154, "3": 12, "4": 0, "5": 0},
        "affected_pair_groups": ["PAIR-037", "PAIR-064", "PAIR-066", "PAIR-068", "PAIR-069", "PAIR-072"],
        "orchestration": {"authors": 16, "reviewers": 16, "auditors": 8, "compiler": 1, "merger": 1, "ai_recommendation_merger": 1, "maximum_concurrency": 8, "attempts_used": factory_report["attempts_used"]},
        "reviewer": {"decisions": factory_report["reviewer_decisions"], "repair_counts": factory_report["repair_counts"], "added_core_evidence": factory_report["reviewer_added_core_evidence"]},
        "provisional_core480": {"target_memory_distribution": {"2": 192, "3": 218, "4": 70, "5": 0}, "actual_memory_distribution": validation["memory_distribution"], "quota_validation": validation["quota_validation"]},
        "ai_adoption_lists": {name: len(rows) for name, rows in lists.items()},
        "factory420": {"locked": False}, "core480": {"locked": False},
        "long": {"generated": False}, "experiments": {"run": False},
        "human_approval": "PENDING", "source_immutability": "PASS" if source_snapshot() == before else "FAIL",
        "next_real_human_action": "Review every eligible successor in the checksum-bound human queue, decide counterpart pairs atomically, and separately resolve any REAUTHOR_FINAL_BLOCKER before a new lock task is authorized.",
    }
    write_yaml(OUTPUT / "manifest.yaml", manifest)
    write_checksums()
    if source_snapshot() != before: raise RuntimeError("protected source changed")
    print(json.dumps({"status": task_status, "eligible": len(successors), "blockers": len(target_slots - eligible_slots), "quota": validation["quota_validation"]}, sort_keys=True))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("init", "run-factory", "run-auditors", "finalize", "run-all"))
    args = parser.parse_args()
    if args.phase == "run-all":
        init(); run_factory(); run_auditors(); finalize()
    else:
        {"init": init, "run-factory": run_factory, "run-auditors": run_auditors, "finalize": finalize}[args.phase]()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
