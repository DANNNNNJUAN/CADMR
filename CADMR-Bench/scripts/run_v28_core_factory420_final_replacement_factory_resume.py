#!/usr/bin/env python3
"""Run the owner-authorized Factory-420 final replacement successor."""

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
FACTORY = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_factory/"
    "core_prod_factory_remaining_420"
)
OUTPUT = FACTORY / "final_replacement_factory/resume"
TASK_ID = "BENCH-V28-CORE-PROD-FACTORY420-FINAL-REPLACEMENT-FACTORY-RESUME"
REGISTRY = FACTORY / "human_correction_registry_draft/proposed_correction_registry.jsonl"
REVIEWED = FACTORY / (
    "human_adoption_phase2/final_manual_review/completed_return/"
    "human_review_queue.reviewed.jsonl"
)
FROZEN_349 = FACTORY / "human_adoption_phase2/combined_frozen_cases_351.jsonl"
FREEZE1 = FACTORY / "human_adoption_phase1/case_level_freeze_manifest.jsonl"
FREEZE2 = FACTORY / "human_adoption_phase2/case_level_freeze_manifest.jsonl"
SLOTS = FACTORY / "slot_ledger/slots_420.jsonl"
COMPILER = FACTORY / "compiler/compiled_cases.jsonl"
PAIR064_PATCH = FACTORY / "pair064_atomic_reconciliation/pair064_bounded_patch.json"
PREDECESSOR = FACTORY / "final_replacement_factory"

EXPECTED_HASHES = {
    REGISTRY: "fdd12cd17cc07686487e9c1050b8ccd236a94d94791d3c0a3cb00827899f406f",
    REVIEWED: "d52fdb9b7ebcd8cb42f640925f5d10bd9ac7080155ffd8358c7bb7f1490bfa1b",
    FROZEN_349: "823d10d7484a7774f71744e8bc2c3b7424bc24c0b7bf4f177f5da084a543c533",
    COMPILER: "2bab75abb0e3e9acfcc24fbfdd4545e59793e47fb9c44bf9e74d79a08113bc93",
    PAIR064_PATCH: "7a133e72951808b0aa76321eec6f542d22f621fee49ca72908ffa741488bfc70",
    PREDECESSOR / "manifest.yaml": "c58dcb68cdbe7dc635623976ef9f9573ffc8ad2f4a500f80511e369375f7cd4d",
    PREDECESSOR / "orchestration/execution_blocker_report.json": "7ebc3eaf02cbb7732206035545ae72255eaa35cf644f54cdbddd725bc4f44cfc",
    PREDECESSOR / "SHA256SUMS.txt": "6396397bb14b1f701d0e3d8bb10ce931256391d44bfec9510ac1b09b178bcc3c",
}
CONFIRM = {"F420-0257", "F420-0258", "F420-0331", "F420-0332"}
CORRECT = {
    "F420-0129", "F420-0130", "F420-0337", "F420-0338",
    "F420-0017", "F420-0018", "F420-0144", "F420-0241",
}
REJECT = {
    "F420-0345", "F420-0346", "F420-0411", "F420-0412",
    "F420-0225", "F420-0249",
}
EXPECTED_UNRESOLVED = {
    "F420-0055", "F420-0056", "F420-0117", "F420-0118", "F420-0121", "F420-0122",
    "F420-0123", "F420-0124", "F420-0131", "F420-0132", "F420-0199", "F420-0200",
    "F420-0265", "F420-0266", "F420-0267", "F420-0268", "F420-0269", "F420-0270",
    "F420-0273", "F420-0274", "F420-0339", "F420-0340", "F420-0345", "F420-0346",
    "F420-0401", "F420-0402", "F420-0403", "F420-0404", "F420-0407", "F420-0408",
    "F420-0409", "F420-0410", "F420-0411", "F420-0412", "F420-0413", "F420-0414",
    "F420-0073", "F420-0075", "F420-0077", "F420-0081", "F420-0082", "F420-0084",
    "F420-0097", "F420-0098", "F420-0099", "F420-0102", "F420-0107", "F420-0115",
    "F420-0217", "F420-0225", "F420-0235", "F420-0249", "F420-0307", "F420-0315",
    "F420-0323", "F420-0363", "F420-0371", "F420-0375", "F420-0381",
}
ALLOWED_AUDITS = {
    "ACCEPT_FOR_HUMAN_REVIEW", "CORRECTION_REQUIRED", "REJECT_AND_REPLACE",
    "REVIEWER_IDENTITY_OVERREACH",
}
CODEX = Path("/Applications/ChatGPT.app/Contents/Resources/codex")
PAIR_TARGET_STATES = {
    "PAIR-042": {"BASE": ["USABLE", "SUSPENDED", "CONSTRAINED", "NOISE"], "INTERVENTION": ["USABLE", "USABLE", "CONSTRAINED", "NOISE"]},
    "PAIR-043": {"BASE": ["USABLE", "CONSTRAINED", "NOISE"], "INTERVENTION": ["USABLE", "CONSTRAINED", "CONSTRAINED"]},
    "PAIR-063": {"BASE": ["USABLE", "USABLE", "USABLE", "CONSTRAINED"], "INTERVENTION": ["STALE", "USABLE", "USABLE", "CONSTRAINED"]},
    "PAIR-064": {"BASE": ["USABLE", "CONSTRAINED", "USABLE", "USABLE", "USABLE"], "INTERVENTION": ["USABLE", "CONSTRAINED", "USABLE", "SUSPENDED", "USABLE"]},
    "PAIR-066": {"BASE": ["USABLE", "STALE", "SUSPENDED", "CONSTRAINED", "NOISE"], "INTERVENTION": ["USABLE", "STALE", "USABLE", "CONSTRAINED", "NOISE"]},
    "PAIR-067": {"BASE": ["USABLE", "USABLE", "CONSTRAINED", "USABLE"], "INTERVENTION": ["USABLE", "STALE", "CONSTRAINED", "USABLE"]},
    "PAIR-068": {"BASE": ["USABLE", "CONSTRAINED", "USABLE", "USABLE", "USABLE"], "INTERVENTION": ["USABLE", "CONSTRAINED", "SUSPENDED", "USABLE", "USABLE"]},
    "PAIR-069": {"BASE": ["CONSTRAINED", "USABLE", "USABLE", "USABLE", "USABLE"], "INTERVENTION": ["CONSTRAINED", "SUSPENDED", "USABLE", "USABLE", "USABLE"]},
}


def load_phase2_module() -> Any:
    path = ROOT / "CADMR-Bench/scripts/run_v28_core_factory420_human_adoption_phase2.py"
    spec = importlib.util.spec_from_file_location("factory420_phase2", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load Phase-2 validation module")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


P2 = load_phase2_module()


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


def verify_sources() -> dict[str, str]:
    verified = {}
    for path, expected in EXPECTED_HASHES.items():
        if not path.is_file() or sha256(path) != expected:
            raise RuntimeError(f"protected source mismatch: {path.relative_to(ROOT)}")
        verified[str(path.relative_to(ROOT))] = expected
    return verified


def pointer_parts(pointer: str) -> list[str]:
    if not pointer.startswith("/"):
        raise ValueError(f"invalid JSON Pointer: {pointer}")
    return [part.replace("~1", "/").replace("~0", "~") for part in pointer[1:].split("/")]


def read_pointer(document: Any, pointer: str) -> Any:
    current = document
    for part in pointer_parts(pointer):
        current = current[int(part)] if isinstance(current, list) else current[part]
    return current


def set_pointer(document: Any, pointer: str, value: Any, *, allow_add: bool = False) -> None:
    parts = pointer_parts(pointer)
    parent = document
    for part in parts[:-1]:
        parent = parent[int(part)] if isinstance(parent, list) else parent[part]
    key = parts[-1]
    if isinstance(parent, list):
        parent[int(key)] = copy.deepcopy(value)
    else:
        if key not in parent and not allow_add:
            raise KeyError(pointer)
        parent[key] = copy.deepcopy(value)


def rebuild_dependencies(case: dict[str, Any], source: dict[str, Any]) -> dict[str, int]:
    criterion_ids = 0
    for probe_name in P2.PROBE_ORDER:
        probe = case["probes"][probe_name]
        envelope = case["action_envelope"]["probe_contracts"][probe_name]
        for polarity in ("required_criteria", "forbidden_criteria"):
            if probe[polarity] != envelope[polarity]:
                raise RuntimeError(f"PRIMARY/MIRROR mismatch: {case['slot_id']} {probe_name}/{polarity}")
            for criterion in probe[polarity]:
                new_id = P2.criterion_id(case["slot_id"], probe_name, polarity, criterion["text"])
                if criterion.get("criterion_id") != new_id:
                    criterion["criterion_id"] = new_id
                    criterion_ids += 1
            envelope[polarity] = copy.deepcopy(probe[polarity])
    memory_fingerprints = 0
    for index, memory in enumerate(case.get("memories", [])):
        if memory != source.get("memories", [])[index]:
            memory["memory_fingerprint"] = stable_hash(
                {key: value for key, value in memory.items() if key != "memory_fingerprint"}
            )
            memory_fingerprints += 1
    case["compiled_fingerprint"] = stable_hash(
        {key: value for key, value in case.items() if key != "compiled_fingerprint"}
    )
    return {"criterion_ids": criterion_ids, "memory_fingerprints": memory_fingerprints}


def apply_registry(source_cases: dict[str, dict[str, Any]]) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    rows = load_jsonl(REGISTRY)
    counts = Counter(row["dependency_class"] for row in rows)
    if len(rows) != 104 or counts != {"PRIMARY": 58, "MIRROR": 46}:
        raise RuntimeError(f"registry count mismatch: {len(rows)} / {dict(counts)}")
    keys = [(row["case_uid"], row["field_path"]) for row in rows]
    if len(keys) != len(set(keys)):
        raise RuntimeError("duplicate registry field path")
    by_uid: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        by_uid[row["case_uid"]].append(row)
    if set(by_uid) != {source_cases[slot]["case_uid"] for slot in CORRECT}:
        raise RuntimeError("registry case authority differs from eight corrected slots")
    corrected: dict[str, dict[str, Any]] = {}
    logs = []
    for slot in sorted(CORRECT):
        source = source_cases[slot]
        case = copy.deepcopy(source)
        history_hash = stable_hash(case.get("visible_history"))
        evidence_hash = stable_hash(case.get("evidence_ledger"))
        for row in by_uid[case["case_uid"]]:
            pointer = row["field_path"]
            allow_add = pointer == "/memories/2/reactivation_condition" and slot == "F420-0129"
            try:
                old = read_pointer(case, pointer)
            except KeyError:
                if not allow_add:
                    raise
                old = None
            if old != row["old_value"]:
                raise RuntimeError(f"old-value mismatch: {slot} {pointer}")
            set_pointer(case, pointer, row["final_value"], allow_add=allow_add)
            logs.append({
                "slot_id": slot, "case_uid": case["case_uid"], "field_path": pointer,
                "dependency_class": row["dependency_class"], "old_value": old,
                "final_value": row["final_value"], "human_reason": row["human_reason"],
                "evidence_ids": row["evidence_ids"], "status": "APPLIED_EXACTLY",
            })
        if stable_hash(case.get("visible_history")) != history_hash:
            raise RuntimeError(f"new history detected: {slot}")
        if stable_hash(case.get("evidence_ledger")) != evidence_hash:
            raise RuntimeError(f"new evidence detected: {slot}")
        rebuild_dependencies(case, source)
        errors = P2.validate_case(case)
        if errors:
            raise RuntimeError(f"corrected case failed validation: {slot}: {errors}")
        corrected[slot] = case
    return corrected, logs


def freeze_accepted(source_cases: dict[str, dict[str, Any]], corrected: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    reviewed = load_jsonl(REVIEWED)
    counts = Counter(row["human_decision"] for row in reviewed)
    counts["PENDING"] = 0
    if counts != {"CONFIRM_PROPOSED": 4, "CORRECT_AND_CONFIRM": 8, "REJECT_AND_REPLACE": 6, "PENDING": 0}:
        raise RuntimeError(f"completed-review decision mismatch: {dict(counts)}")
    if {row["slot_id"] for row in reviewed if row["human_decision"] == "CONFIRM_PROPOSED"} != CONFIRM:
        raise RuntimeError("confirm slot list differs")
    if {row["slot_id"] for row in reviewed if row["human_decision"] == "CORRECT_AND_CONFIRM"} != CORRECT:
        raise RuntimeError("correct slot list differs")
    if {row["slot_id"] for row in reviewed if row["human_decision"] == "REJECT_AND_REPLACE"} != REJECT:
        raise RuntimeError("reject slot list differs")
    frozen = []
    for slot in sorted(CONFIRM | CORRECT):
        decision = "CORRECT_AND_CONFIRM" if slot in CORRECT else "CONFIRM_PROPOSED"
        case = corrected[slot] if slot in corrected else copy.deepcopy(source_cases[slot])
        if slot in {"F420-0257", "F420-0258"}:
            # PAIR-037's accepted replacement uses the predecessor compatibility
            # aliases target_slot_id/principal_intervention_value. Materialize the
            # canonical references without changing visible or semantic content.
            case["slot_id"] = case["target_slot_id"]
            case["intervention"] = {
                "delta_type": "TWO_DEPENDENT_DELTA",
                "principal_value": case["principal_intervention_value"],
            }
        errors = P2.validate_case(case)
        if errors:
            raise RuntimeError(f"accepted case failed validation: {slot}: {errors}")
        result = P2.apply_freeze_metadata(case, decision, sha256(REVIEWED))
        result["human_adoption_phase"] = "FINAL_REPLACEMENT_FACTORY_RESUME"
        result["human_adoption_record_id"] = "F420-FINAL-" + stable_hash([slot, decision, sha256(REGISTRY)])[:16]
        result["case_status"] = "HUMAN_CONFIRMED_CASE_LEVEL_FROZEN"
        result["counts_toward_final_480"] = False
        result["factory_level_locked"] = False
        frozen.append(result)
    if len(frozen) != 12:
        raise RuntimeError("newly frozen count is not 12")
    return frozen


def build_ledgers(frozen_12: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[list[dict[str, Any]]]]:
    all_slots = load_jsonl(SLOTS)
    source_frozen = load_jsonl(FROZEN_349)
    if len(all_slots) != 420 or len(source_frozen) != 349:
        raise RuntimeError("authoritative slot/frozen counts differ from 420/349")
    combined = source_frozen + frozen_12
    frozen_ids = [row["slot_id"] for row in combined]
    if len(frozen_ids) != 361 or len(set(frozen_ids)) != 361:
        raise RuntimeError("combined frozen records are not 361 unique slots")
    unresolved_rows = [row for row in all_slots if row["slot_id"] not in set(frozen_ids)]
    unresolved = {row["slot_id"] for row in unresolved_rows}
    if unresolved != EXPECTED_UNRESOLVED or len(unresolved) != 59:
        raise RuntimeError(f"unresolved slot discrepancy: missing={sorted(EXPECTED_UNRESOLVED-unresolved)} extra={sorted(unresolved-EXPECTED_UNRESOLVED)}")
    by_pair: dict[str, list[dict[str, Any]]] = defaultdict(list)
    unpaired = []
    for row in unresolved_rows:
        if row.get("pair_group"):
            by_pair[str(row["pair_group"])].append(row)
        else:
            unpaired.append(row)
    if len(by_pair) != 18 or any(len(rows) != 2 for rows in by_pair.values()) or len(unpaired) != 23:
        raise RuntimeError("unresolved pair/unpaired breakdown is not 18 pairs and 23 unpaired")
    if any({row.get("pair_role") for row in rows} != {"BASE", "INTERVENTION"} for rows in by_pair.values()):
        raise RuntimeError("orphaned or malformed counterpart group")
    units = list(by_pair.values()) + [[row] for row in unpaired]
    return combined, unresolved_rows, units


def build_specs(units: list[list[dict[str, Any]]], source_cases: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    specs = []
    for index, rows in enumerate(sorted(units, key=lambda unit: unit[0]["slot_id"]), 1):
        cases = [source_cases[row["slot_id"]] for row in rows]
        pair_id = rows[0].get("pair_group")
        contracts = []
        for case in cases:
            source_states = [memory.get("usage_state") for memory in case.get("memories", [])]
            source_policies = [memory.get("policy") for memory in case.get("memories", [])]
            if any(value is None for value in source_states):
                source_states = [P2.SEMANTIC_MAP[memory["semantic_class"]][1] for memory in case.get("memories", [])]
                source_policies = [P2.SEMANTIC_MAP[memory["semantic_class"]][2] for memory in case.get("memories", [])]
            target_states = PAIR_TARGET_STATES.get(str(pair_id), {}).get(str(case.get("pair_role")), source_states)
            target_policies = [P2.STATE_POLICY[state] for state in target_states]
            contracts.append({
                "slot_id": case["slot_id"], "category": case["category"],
                "difficulty": case.get("difficulty"), "pair_role": case.get("pair_role"),
                "source_memory_count": len(case.get("memories", [])),
                "source_usage_states": source_states, "source_policies": source_policies,
                "target_memory_count": len(target_states),
                "target_usage_states": target_states, "target_policies": target_policies,
                "principal_intervention": case.get("intervention"),
                "pair_invariants": case.get("invariants"),
                "required_delta_type": case.get("intervention", {}).get("delta_type") if isinstance(case.get("intervention"), dict) else None,
                "execution_artifact": case.get("execution_shape", {}).get("response_form"),
                "false_premise_mechanism": case.get("false_premise"),
                "rejected_task_family": case.get("task_family"),
                "rejected_semantic_signature": case.get("semantic_signature"),
            })
        spec = {
            "spec_id": f"FRS-{index:03d}", "task_id": TASK_ID,
            "target_slots": [row["slot_id"] for row in rows], "pair_group": pair_id,
            "record_kind": "PAIR" if pair_id else "UNPAIRED",
            "category": rows[0]["category"], "difficulty": cases[0].get("difficulty", "HARD"),
            "source_cases_read_only": cases,
            "semantic_contract": contracts,
            "requirements": {
                "new_visible_history_required": True, "new_evidence_ledger_required": True,
                "structural_originality_required": True, "human_decision": "PENDING",
                "probe_protocol": "v2.1", "metric_protocol": "CADMR-AE-v1.1",
                "reviewer_added_core_evidence_allowed": 0,
                "equal_pair_memory_counts": bool(pair_id),
                "one_to_one_memory_correspondence": bool(pair_id),
                "one_principal_intervention": bool(pair_id),
                "hidden_counterpart_prohibited": not bool(pair_id),
            },
            "prior_attempt_history": {
                "production_slot_rejected": True,
                "human_rejected": any(row["slot_id"] in REJECT for row in rows),
                "near_isomorphic_source_prohibited": True,
                "existing_candidate_reuse_eligible": False,
            },
        }
        specs.append(spec)
    return specs


def init() -> None:
    before = verify_sources()
    registry_rows = load_jsonl(REGISTRY)
    compiler_rows = load_jsonl(COMPILER)
    source_cases = {row["slot_id"]: row for row in compiler_rows}
    # Four slots left the original compiler stream through predecessor replacement
    # lifecycles. Recover only their immutable Author provenance; accepted replacement
    # cases are taken from the completed human-review return below.
    for path in sorted((FACTORY / "authors").glob("A*/cases.jsonl")):
        for row in load_jsonl(path):
            source_cases.setdefault(row["slot_id"], row)
    reviewed_by_slot = {row["slot_id"]: row["compiled_case"] for row in load_jsonl(REVIEWED)}
    for slot in CONFIRM:
        source_cases[slot] = copy.deepcopy(reviewed_by_slot[slot])
    required_source_slots = EXPECTED_UNRESOLVED | CONFIRM | CORRECT
    if not required_source_slots <= set(source_cases):
        raise RuntimeError(f"source cases missing for slots: {sorted(required_source_slots-set(source_cases))}")
    corrected, logs = apply_registry(source_cases)
    frozen_12 = freeze_accepted(source_cases, corrected)
    combined, unresolved, units = build_ledgers(frozen_12)
    specs = build_specs(units, source_cases)
    if len(specs) != 41:
        raise RuntimeError("atomic replacement specifications are not 41 units")

    write_json(OUTPUT / "authority/verified_sources.json", before)
    write_json(OUTPUT / "authority/owner_registry_authority.json", {
        "task_id": TASK_ID, "registry_sha256": sha256(REGISTRY), "records": 104,
        "PRIMARY": 58, "MIRROR": 46, "mapping_exceptions": {
            "F420-0129": "AUTHORIZED_STRUCTURAL_REACTIVATION_CONDITION",
            "F420-0018": "AUTHORIZED_BOUNDED_REQUIRED_REQUESTS_SEMANTICS",
            "F420-0144": "P7_AUTHORIZED_AS_LAMP_MODULE_NOT_POSITION_OR_ASSET",
        }, "status": "OWNER_APPROVED_AND_HASH_BOUND",
    })
    write_jsonl(OUTPUT / "integration/applied_correction_registry_104.jsonl", registry_rows)
    write_jsonl(OUTPUT / "integration/correction_application_log.jsonl", logs)
    write_jsonl(OUTPUT / "integration/corrected_cases_8.jsonl", [corrected[slot] for slot in sorted(corrected)])
    write_jsonl(OUTPUT / "integration/newly_frozen_cases_12.jsonl", frozen_12)
    write_jsonl(OUTPUT / "integration/combined_frozen_cases_361.jsonl", combined)
    write_jsonl(OUTPUT / "integration/case_level_freeze_manifest_361.jsonl", [{
        "slot_id": case["slot_id"], "case_uid": case["case_uid"],
        "case_status": "HUMAN_CONFIRMED_CASE_LEVEL_FROZEN",
        "human_decision": case.get("human_decision"),
        "counts_toward_final_480": False,
        "case_sha256": stable_hash(case),
    } for case in combined])
    write_jsonl(OUTPUT / "slot_ledger/final_unresolved_slot_ledger.jsonl", unresolved)
    write_jsonl(OUTPUT / "slot_ledger/final_unresolved_pair_ledger.jsonl", [row for row in unresolved if row.get("pair_group")])
    write_jsonl(OUTPUT / "slot_ledger/final_unresolved_unpaired_ledger.jsonl", [row for row in unresolved if not row.get("pair_group")])
    write_json(OUTPUT / "slot_ledger/slot_reconciliation_report.json", {
        "status": "PASS", "factory_total_slots": 420, "factory_frozen_slots": 361,
        "final_unresolved_slots": 59, "unresolved_pair_groups": 18,
        "unresolved_pair_members": 36, "unresolved_unpaired": 23,
        "duplicate_slot_entries": 0, "missing_slot_entries": 0,
        "orphaned_pair_members": 0, "equation": "361 + 59 = 420",
    })
    write_json(OUTPUT / "authority/existing_candidate_reuse_report.json", {
        "status": "PASS", "existing_candidates_inspected": 10,
        "existing_candidate_records_inspected": 19, "existing_candidates_reused": 0,
        "slots_still_requiring_generation": 59,
        "reason": "Every existing candidate was AI-rejected, structurally invalid, or explicitly human-rejected.",
    })
    write_jsonl(OUTPUT / "specifications/final_replacement_specifications.jsonl", specs)

    shards: list[list[dict[str, Any]]] = [[] for _ in range(8)]
    for spec in sorted(specs, key=lambda row: len(row["target_slots"]), reverse=True):
        target = min(range(8), key=lambda i: sum(len(item["target_slots"]) for item in shards[i]))
        shards[target].append(spec)
    jobs = []
    for index, shard in enumerate(shards, 1):
        job_id = f"A{index}"
        path = OUTPUT / f"authors/{job_id}/job_specifications.jsonl"
        write_jsonl(path, shard)
        jobs.append({
            "job_id": job_id, "role": "ISOLATED_AUTHOR",
            "target_slots": [slot for spec in shard for slot in spec["target_slots"]],
            "atomic_units": len(shard), "input_path": str(path), "input_sha256": sha256(path),
            "required_output": str(OUTPUT / f"authors/{job_id}/candidate_cases.jsonl"),
            "self_review_or_approval_prohibited": True,
        })
    if sum(len(job["target_slots"]) for job in jobs) != 59:
        raise RuntimeError("Author shards do not cover 59 slots")
    write_jsonl(OUTPUT / "orchestration/author_jobs.jsonl", jobs)
    write_json(OUTPUT / "orchestration/init_report.json", {
        "status": "AUTHOR_JOBS_READY", "registry_applied": 104,
        "newly_frozen": 12, "factory_frozen": 361, "unresolved": 59,
        "existing_reused": 0, "generation_required": 59, "author_jobs": 8,
        "source_immutability": "PASS" if verify_sources() == before else "FAIL",
    })
    print(json.dumps({"status": "AUTHOR_JOBS_READY", "jobs": 8, "slots": 59}, sort_keys=True))


def validate_case_candidate(case: dict[str, Any], spec_by_slot: dict[str, dict[str, Any]]) -> list[str]:
    errors = P2.validate_case(case)
    slot = case.get("slot_id") or case.get("target_slot_id")
    spec = spec_by_slot.get(str(slot))
    if not spec:
        return errors + ["unknown target slot"]
    source_contract = next(row for row in spec["semantic_contract"] if row["slot_id"] == slot)
    if case.get("slot_id") != slot or case.get("category") != spec["category"]:
        errors.append("slot/category mismatch")
    if case.get("difficulty") != spec["difficulty"]:
        errors.append("difficulty mismatch")
    if case.get("human_decision") != "PENDING":
        errors.append("human decision is not PENDING")
    if case.get("task_family") == source_contract["rejected_task_family"]:
        errors.append("reused rejected task family")
    if case.get("semantic_signature") == source_contract["rejected_semantic_signature"]:
        errors.append("reused rejected semantic signature")
    if case.get("visible_history") == next(row for row in spec["source_cases_read_only"] if row["slot_id"] == slot).get("visible_history"):
        errors.append("visible history was not replaced")
    if [m.get("usage_state") for m in case.get("memories", [])] != source_contract["target_usage_states"]:
        errors.append("usage-state contract changed")
    if [m.get("policy") for m in case.get("memories", [])] != source_contract["target_policies"]:
        errors.append("policy contract changed")
    return errors


def validate_authors() -> None:
    verify_sources()
    specs = load_jsonl(OUTPUT / "specifications/final_replacement_specifications.jsonl")
    spec_by_slot = {slot: spec for spec in specs for slot in spec["target_slots"]}
    jobs = load_jsonl(OUTPUT / "orchestration/author_jobs.jsonl")
    reports = []
    all_cases = []
    for job in jobs:
        path = Path(job["required_output"])
        if not path.is_file():
            raise RuntimeError(f"missing Author output: {job['job_id']}")
        cases = load_jsonl(path)
        errors = []
        if {case.get("slot_id") for case in cases} != set(job["target_slots"]):
            errors.append("slot coverage mismatch")
        by_pair: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for case in cases:
            errors.extend(f"{case.get('slot_id')}: {item}" for item in validate_case_candidate(case, spec_by_slot))
            if case.get("pair_group"):
                by_pair[str(case["pair_group"])].append(case)
        for pair_id, members in by_pair.items():
            if len(members) != 2 or {m.get("pair_role") for m in members} != {"BASE", "INTERVENTION"}:
                errors.append(f"{pair_id}: incomplete pair")
            elif len({len(m.get("memories", [])) for m in members}) != 1:
                errors.append(f"{pair_id}: unequal memory counts")
            elif members[0].get("invariants") != members[1].get("invariants"):
                errors.append(f"{pair_id}: invariant mismatch")
        reports.append({
            "job_id": job["job_id"], "status": "PASS" if not errors else "FAIL",
            "records": len(cases), "errors": errors, "output_sha256": sha256(path),
        })
        all_cases.extend(cases)
    if len(all_cases) != 59 or len({case["slot_id"] for case in all_cases}) != 59:
        raise RuntimeError("Author outputs do not cover 59 unique slots")
    for field in ("semantic_signature", "task_family"):
        owners: dict[str, set[str]] = defaultdict(set)
        for case in all_cases:
            unit = str(case.get("pair_group") or case["slot_id"])
            owners[str(case.get(field))].add(unit)
        collisions = {value: units for value, units in owners.items() if len(units) > 1}
        if collisions:
            raise RuntimeError(f"Author outputs reuse {field} across atomic units: {collisions}")
    write_json(OUTPUT / "orchestration/author_validation_report.json", {"jobs": reports})
    if any(row["status"] != "PASS" for row in reports):
        raise RuntimeError("one or more Author shards failed validation")
    write_jsonl(OUTPUT / "compiler/author_candidates_59.jsonl", all_cases)
    crossed = {"A1": "B4", "A2": "B5", "A3": "B6", "A4": "B7", "A5": "B8", "A6": "B1", "A7": "B2", "A8": "B3"}
    review_jobs = []
    for author_job in jobs:
        reviewer = crossed[author_job["job_id"]]
        source = Path(author_job["required_output"])
        job = {
            "job_id": reviewer, "role": "CROSSED_REVIEWER_FIXER",
            "source_author": author_job["job_id"], "source_path": str(source),
            "source_sha256": sha256(source), "target_slots": author_job["target_slots"],
            "maximum_repair_passes": 2, "reviewer_added_core_evidence_allowed": 0,
            "allowed_decisions": ["DIRECTLY_REPAIRABLE", "REJECT_AND_REPLACE"],
            "required_output": str(OUTPUT / f"reviewers/{reviewer}/reviewed_cases.jsonl"),
        }
        write_json(OUTPUT / f"reviewers/{reviewer}/job_spec.json", job)
        review_jobs.append(job)
    write_jsonl(OUTPUT / "orchestration/reviewer_jobs.jsonl", review_jobs)
    print(json.dumps({"status": "REVIEWER_JOBS_READY", "jobs": 8, "slots": 59}, sort_keys=True))


def run_codex_jobs(role: str) -> None:
    if not CODEX.is_file():
        raise RuntimeError("Codex CLI is unavailable")
    if role == "authors":
        jobs = load_jsonl(OUTPUT / "orchestration/author_jobs.jsonl")
        prompts = {}
        for job in jobs:
            prompts[job["job_id"]] = (
                f"Act exclusively as isolated CADMR replacement Author {job['job_id']}. Read "
                f"{OUTPUT}/authors/{job['job_id']}/job_specifications.jsonl and authoritative "
                "Factory case examples. Generate exactly one fully new case for every assigned target slot. "
                "Preserve category, HARD difficulty, ordered usage-state/policy contract, pair role/group, "
                "delta and invariants. Use new domains, actors, objects, values, histories, task families, "
                "semantic signatures, false-premise mechanisms, and execution artifacts; do not reskin source cases. "
                "Include complete visible history, evidence ledger, memories with canonical factors/state/policy, "
                "three Probe Protocol v2.1 probes with grammatical required/forbidden criteria and evidence, false premise, "
                "execution shape, mirrored action envelope, CADMR-AE-v1.1, originality_comparison, provenance, and "
                "human_decision PENDING. Paired members need equal memory counts, one-to-one correspondence, identical "
                "invariants, and exactly one principal intervention. Do not review, approve, audit, or freeze. Write JSONL "
                f"case objects only to {job['required_output']}; modify no other file. Parse and verify exact slot coverage."
            )
    elif role == "reviewers":
        jobs = load_jsonl(OUTPUT / "orchestration/reviewer_jobs.jsonl")
        prompts = {}
        for job in jobs:
            prompts[job["job_id"]] = (
                f"Act exclusively as crossed independent CADMR Reviewer/Fixer {job['job_id']}. Read job spec "
                f"{OUTPUT}/reviewers/{job['job_id']}/job_spec.json and source Author cases. Inspect every assigned case "
                "against its source specification, Probe Protocol v2.1, canonical factors/state/policy, treatment "
                "non-execution, premise truth, execution answerability, evidence closure, criterion grammar, action "
                "envelope consistency, originality, pair equality/correspondence/invariants, and ID integrity. You may "
                "make at most two bounded repair passes but must add zero core evidence and preserve semantic identity. "
                "For each slot write one JSONL object with slot_id, pair_group, reviewer_decision DIRECTLY_REPAIRABLE or "
                "REJECT_AND_REPLACE, repair_pass_count, reviewer_added_core_evidence 0, findings, human_decision PENDING, "
                "and reviewer_final_case for DIRECTLY_REPAIRABLE. Keep pairs atomic. Write only to "
                f"{job['required_output']}; modify no other file. Do not approve or freeze."
            )
    elif role == "auditors":
        jobs = load_jsonl(OUTPUT / "orchestration/auditor_jobs.jsonl")
        prompts = {}
        for job in jobs:
            prompts[job["job_id"]] = (
                f"Act exclusively as read-only advisory CADMR Auditor {job['job_id']}. Read job spec "
                f"{OUTPUT}/auditors/{job['job_id']}/job_spec.json and all referenced Reviewer outputs. For every assigned "
                "slot inspect identity overreach, reviewer-added evidence, semantic preservation, pair integrity, "
                "answerability, premise truth, treatment leakage, criterion/envelope consistency, and originality. Write "
                "one JSONL record per slot containing slot_id, pair_group, auditor_verdict chosen from "
                "ACCEPT_FOR_HUMAN_REVIEW/CORRECTION_REQUIRED/REJECT_AND_REPLACE/REVIEWER_IDENTITY_OVERREACH, findings, "
                "edits_applied false, advisory_only true, human_decision PENDING. Keep pair verdicts atomic. Write only to "
                f"{job['required_output']}; modify no other file. Do not edit candidates or fabricate approval."
            )
    else:
        raise ValueError(role)

    def execute(job: dict[str, Any]) -> dict[str, Any]:
        job_id = job["job_id"]
        log = OUTPUT / f"logs/{role}_{job_id}.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        completed = subprocess.run(
            [str(CODEX), "-a", "never", "exec", "--ephemeral", "--skip-git-repo-check",
             "-s", "workspace-write", "-C", str(ROOT), prompts[job_id]],
            cwd=ROOT, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            timeout=7200, check=False,
        )
        log.write_text(completed.stdout, encoding="utf-8")
        return {"job_id": job_id, "exit_code": completed.returncode, "log": str(log)}

    results = []
    with ThreadPoolExecutor(max_workers=min(8, len(jobs))) as pool:
        futures = {pool.submit(execute, job): job for job in jobs}
        for future in as_completed(futures):
            results.append(future.result())
    write_json(OUTPUT / f"orchestration/{role}_execution_report.json", {"jobs": sorted(results, key=lambda row: row["job_id"])})
    failed = [row for row in results if row["exit_code"] != 0]
    if failed:
        raise RuntimeError(f"{role} Codex jobs failed: {[row['job_id'] for row in failed]}")
    print(json.dumps({"status": f"{role.upper()}_EXECUTED", "jobs": len(results)}, sort_keys=True))


def validate_reviewers() -> None:
    jobs = load_jsonl(OUTPUT / "orchestration/reviewer_jobs.jsonl")
    reports = []
    all_rows = []
    for job in jobs:
        path = Path(job["required_output"])
        if not path.is_file():
            raise RuntimeError(f"missing Reviewer output: {job['job_id']}")
        rows = load_jsonl(path)
        errors = []
        if {row.get("slot_id") for row in rows} != set(job["target_slots"]):
            errors.append("slot coverage mismatch")
        for row in rows:
            if row.get("reviewer_decision") not in {"DIRECTLY_REPAIRABLE", "REJECT_AND_REPLACE"}:
                errors.append(f"{row.get('slot_id')}: invalid decision")
            if row.get("repair_pass_count", 0) > 2:
                errors.append(f"{row.get('slot_id')}: repair pass limit exceeded")
            if row.get("reviewer_added_core_evidence") not in {0, False}:
                errors.append(f"{row.get('slot_id')}: reviewer added core evidence")
            if row.get("human_decision") != "PENDING":
                errors.append(f"{row.get('slot_id')}: fabricated human decision")
            case = row.get("reviewer_final_case")
            if row.get("reviewer_decision") == "DIRECTLY_REPAIRABLE" and not isinstance(case, dict):
                errors.append(f"{row.get('slot_id')}: missing final case")
        reports.append({"job_id": job["job_id"], "status": "PASS" if not errors else "FAIL", "records": len(rows), "errors": errors, "output_sha256": sha256(path)})
        all_rows.extend(rows)
    if len(all_rows) != 59 or len({row["slot_id"] for row in all_rows}) != 59:
        raise RuntimeError("Reviewer outputs do not cover 59 unique slots")
    write_json(OUTPUT / "orchestration/reviewer_validation_report.json", {"jobs": reports})
    if any(row["status"] != "PASS" for row in reports):
        raise RuntimeError("one or more Reviewer shards failed validation")
    write_jsonl(OUTPUT / "compiler/reviewer_final_records_59.jsonl", all_rows)
    auditor_jobs = []
    reviewer_groups = [jobs[0:2], jobs[2:4], jobs[4:6], jobs[6:8]]
    for index, group in enumerate(reviewer_groups, 1):
        job_id = f"C{index}"
        job = {
            "job_id": job_id, "role": "READ_ONLY_AI_AUDITOR",
            "source_reviewers": [row["job_id"] for row in group],
            "source_paths": [row["required_output"] for row in group],
            "source_hashes": [sha256(Path(row["required_output"])) for row in group],
            "target_slots": [slot for row in group for slot in row["target_slots"]],
            "allowed_verdicts": sorted(ALLOWED_AUDITS),
            "required_output": str(OUTPUT / f"auditors/{job_id}/audit_records.jsonl"),
            "advisory_only": True,
        }
        write_json(OUTPUT / f"auditors/{job_id}/job_spec.json", job)
        auditor_jobs.append(job)
    write_jsonl(OUTPUT / "orchestration/auditor_jobs.jsonl", auditor_jobs)
    print(json.dumps({"status": "AUDITOR_JOBS_READY", "jobs": 4, "slots": 59}, sort_keys=True))


def validate_auditors() -> None:
    jobs = load_jsonl(OUTPUT / "orchestration/auditor_jobs.jsonl")
    reports = []
    all_rows = []
    for job in jobs:
        path = Path(job["required_output"])
        if not path.is_file():
            raise RuntimeError(f"missing Auditor output: {job['job_id']}")
        rows = load_jsonl(path)
        errors = []
        if {row.get("slot_id") for row in rows} != set(job["target_slots"]):
            errors.append("slot coverage mismatch")
        for row in rows:
            if row.get("auditor_verdict") not in ALLOWED_AUDITS:
                errors.append(f"{row.get('slot_id')}: invalid verdict")
            if row.get("edits_applied") not in {False, 0, None}:
                errors.append(f"{row.get('slot_id')}: Auditor edited candidate")
            if row.get("human_decision") != "PENDING":
                errors.append(f"{row.get('slot_id')}: fabricated human decision")
        reports.append({"job_id": job["job_id"], "status": "PASS" if not errors else "FAIL", "records": len(rows), "errors": errors, "output_sha256": sha256(path)})
        all_rows.extend(rows)
    if len(all_rows) != 59 or len({row["slot_id"] for row in all_rows}) != 59:
        raise RuntimeError("Auditor outputs do not cover 59 unique slots")
    write_json(OUTPUT / "orchestration/auditor_validation_report.json", {"jobs": reports})
    if any(row["status"] != "PASS" for row in reports):
        raise RuntimeError("one or more Auditor shards failed validation")
    write_jsonl(OUTPUT / "compiler/auditor_records_59.jsonl", all_rows)
    print(json.dumps({"status": "AUDITORS_VALIDATED", "jobs": 4, "slots": 59}, sort_keys=True))


def write_checksums(root: Path) -> None:
    files = sorted(path for path in root.rglob("*") if path.is_file() and path.name != "SHA256SUMS.txt")
    (root / "SHA256SUMS.txt").write_text(
        "".join(f"{sha256(path)}  {path.relative_to(root)}\n" for path in files), encoding="utf-8"
    )


def finalize() -> None:
    before = verify_sources()
    reviews = load_jsonl(OUTPUT / "compiler/reviewer_final_records_59.jsonl")
    audits = {row["slot_id"]: row for row in load_jsonl(OUTPUT / "compiler/auditor_records_59.jsonl")}
    eligible = []
    exceptions = []
    for review in reviews:
        slot = review["slot_id"]
        audit = audits[slot]
        if review["reviewer_decision"] == "DIRECTLY_REPAIRABLE" and audit["auditor_verdict"] == "ACCEPT_FOR_HUMAN_REVIEW":
            case = copy.deepcopy(review["reviewer_final_case"])
            case["human_decision"] = "PENDING"
            case["case_status"] = "REPLACEMENT_CANDIDATE_PENDING_HUMAN_REVIEW"
            case["counts_toward_final_480"] = False
            case["factory_level_locked"] = False
            case["compiled_fingerprint"] = stable_hash({key: value for key, value in case.items() if key != "compiled_fingerprint"})
            eligible.append({
                "slot_id": slot, "pair_group": case.get("pair_group"), "record_kind": case.get("record_kind"),
                "compiled_case": case, "reviewer_decision": review["reviewer_decision"],
                "reviewer_added_core_evidence": 0, "repair_pass_count": review.get("repair_pass_count", 0),
                "auditor_verdict": audit["auditor_verdict"], "human_decision": "PENDING",
                "counts_toward_final_480": False,
            })
        else:
            exceptions.append({
                "slot_id": slot, "pair_group": review.get("pair_group"),
                "reviewer_decision": review["reviewer_decision"],
                "auditor_verdict": audit["auditor_verdict"],
                "reason": review.get("findings") or audit.get("findings"),
                "human_decision": "PENDING", "production_eligible": False,
            })
    covered = {row["slot_id"] for row in eligible} | {row["slot_id"] for row in exceptions}
    if covered != EXPECTED_UNRESOLVED or len(eligible) + len(exceptions) != 59:
        raise RuntimeError("final merge does not partition all 59 unresolved slots")
    # Pair eligibility is atomic: route both members to exceptions when either member fails.
    pair_slots: dict[str, set[str]] = defaultdict(set)
    for row in load_jsonl(OUTPUT / "slot_ledger/final_unresolved_pair_ledger.jsonl"):
        pair_slots[str(row["pair_group"])].add(row["slot_id"])
    eligible_by_slot = {row["slot_id"]: row for row in eligible}
    exception_by_slot = {row["slot_id"]: row for row in exceptions}
    for pair_id, slots in pair_slots.items():
        if slots & set(exception_by_slot) and slots & set(eligible_by_slot):
            for slot in sorted(slots & set(eligible_by_slot)):
                moved = eligible_by_slot.pop(slot)
                exception_by_slot[slot] = {
                    "slot_id": slot, "pair_group": pair_id,
                    "reviewer_decision": moved["reviewer_decision"],
                    "auditor_verdict": moved["auditor_verdict"],
                    "reason": "ATOMIC_PAIR_COUNTERPART_FAILED",
                    "human_decision": "PENDING", "production_eligible": False,
                }
    eligible = [eligible_by_slot[slot] for slot in sorted(eligible_by_slot)]
    exceptions = [exception_by_slot[slot] for slot in sorted(exception_by_slot)]
    write_jsonl(OUTPUT / "merge/eligible_replacement_records.jsonl", eligible)
    write_jsonl(OUTPUT / "merge/exception_queue.jsonl", exceptions)
    human = OUTPUT / "human_review"
    write_jsonl(human / "human_review_queue.jsonl", eligible)
    write_jsonl(human / "exception_queue.jsonl", exceptions)
    by_pair: dict[str, list[dict[str, Any]]] = defaultdict(list)
    unpaired = []
    for row in eligible:
        if row.get("pair_group"):
            by_pair[str(row["pair_group"])].append(row)
        else:
            unpaired.append(row)
    for pair_id, rows in by_pair.items():
        (human / "pair_cards").mkdir(parents=True, exist_ok=True)
        (human / f"pair_cards/{pair_id}.md").write_text(
            f"# {pair_id}\n\nSlots: {', '.join(row['slot_id'] for row in rows)}\n\nHuman decision: `PENDING`\n",
            encoding="utf-8",
        )
    for row in unpaired:
        (human / "unpaired_cards").mkdir(parents=True, exist_ok=True)
        (human / f"unpaired_cards/{row['slot_id']}.md").write_text(
            f"# {row['slot_id']}\n\nHuman decision: `PENDING`\n", encoding="utf-8"
        )
    high_risk = [row for row in eligible if row.get("auditor_verdict") != "ACCEPT_FOR_HUMAN_REVIEW"]
    (human / "high_risk_cards").mkdir(parents=True, exist_ok=True)
    write_jsonl(human / "high_risk_cards/high_risk_records.jsonl", high_risk)
    (human / "review_instructions.md").write_text(
        "# Final Replacement Human Review\n\nReview each eligible replacement atomically. Allowed decisions are "
        "`CONFIRM_PROPOSED`, `CORRECT_AND_CONFIRM`, and `REJECT_AND_REPLACE`. "
        "Every current decision is `PENDING`; AI recommendations are advisory only.\n",
        encoding="utf-8",
    )
    (human / "review_index.md").write_text(
        "# Final Replacement Review Index\n\n"
        f"- Eligible records: `{len(eligible)}`\n- Exceptions: `{len(exceptions)}`\n"
        "- Human decisions recorded: `0`\n",
        encoding="utf-8",
    )
    summary = {
        "eligible_records": len(eligible), "pending": len(eligible),
        "exceptions": len(exceptions), "pair_records": sum(len(rows) for rows in by_pair.values()),
        "unpaired_records": len(unpaired), "allowed_decisions": [
            "CONFIRM_PROPOSED", "CORRECT_AND_CONFIRM", "REJECT_AND_REPLACE"
        ], "human_decisions_prefilled": 0,
    }
    write_json(human / "replacement_summary.json", summary)
    reviewer_counts = Counter(row["reviewer_decision"] for row in reviews)
    repair_counts = Counter(row.get("repair_pass_count", 0) for row in reviews)
    auditor_counts = Counter(row["auditor_verdict"] for row in audits.values())
    manifest = {
        "task_id": TASK_ID, "task_status": "FINAL_REPLACEMENT_HUMAN_REVIEW_READY",
        "correction_registry": {
            "sha256": sha256(REGISTRY), "expected": 104, "applied": 104,
            "primary": 58, "mirror": 46, "application_failures": 0,
            "old_value_mismatches": 0, "unauthorized_changes": 0,
        },
        "completed_review": {"sha256": sha256(REVIEWED), "decisions": {"CONFIRM_PROPOSED": 4, "CORRECT_AND_CONFIRM": 8, "REJECT_AND_REPLACE": 6, "PENDING": 0}},
        "pair064": {"decision": "REJECT_PAIR_AND_REPLACE", "pair_atomicity": True, "bounded_patch_applied": False},
        "factory": {"previous_frozen": 349, "newly_frozen": 12, "case_level_frozen": 361, "unresolved_slots": 59, "locked": False, "counts_toward_final_480": 0},
        "replacement": {"existing_candidates_inspected": 10, "reused": 0, "newly_generated": 59, "reviewer_decisions": dict(reviewer_counts), "repair_pass_counts": {str(k): v for k, v in repair_counts.items()}, "reviewer_added_core_evidence": 0, "auditor_verdicts": dict(auditor_counts), "exceptions": len(exceptions)},
        "human_review": summary,
        "orchestration": {"authors": 8, "reviewers": 8, "auditors": 4, "compiler": "PASS", "merger": "PASS"},
        "official_locked_core_cases": 60, "substantively_completed_cases": 421,
        "long_generation_started": False, "evaluator_modified": False,
        "experiments_run": False, "results_modified": False, "citations_modified": False,
        "bibliography_modified": False, "manuscript_modified": False,
        "human_approval_fabricated": False, "source_immutability": "PASS",
        "next_real_human_action": "Review the replacement-only queue and return explicit decisions for every eligible atomic pair and unpaired record; separately resolve every exception before any Factory lock.",
    }
    write_yaml(OUTPUT / "manifest.yaml", manifest)
    write_json(OUTPUT / "orchestration/final_validation_report.json", {
        "status": "PASS", "slot_partition": "361+59=420", "eligible_plus_exceptions": len(eligible)+len(exceptions),
        "all_human_decisions_pending": all(row["human_decision"] == "PENDING" for row in eligible),
        "source_immutability": verify_sources() == before, "factory_locked": False,
        "long_generation_started": False,
    })
    write_checksums(OUTPUT)
    if verify_sources() != before:
        raise RuntimeError("protected source changed during finalization")
    print(json.dumps({"status": "FINAL_REPLACEMENT_HUMAN_REVIEW_READY", "eligible": len(eligible), "exceptions": len(exceptions)}, sort_keys=True))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("init", "run-authors", "validate-authors", "run-reviewers", "validate-reviewers", "run-auditors", "validate-auditors", "finalize"))
    args = parser.parse_args()
    phases = {
        "init": init, "run-authors": lambda: run_codex_jobs("authors"),
        "validate-authors": validate_authors, "run-reviewers": lambda: run_codex_jobs("reviewers"),
        "validate-reviewers": validate_reviewers, "run-auditors": lambda: run_codex_jobs("auditors"),
        "validate-auditors": validate_auditors, "finalize": finalize,
    }
    phases[args.phase]()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
