#!/usr/bin/env python3
"""Run the owner-authorized Factory-420 final 31-slot replacement successor."""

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
OUTPUT = FACTORY / "final31_replacement_factory"
TASK_ID = "BENCH-V28-CORE-PROD-FACTORY420-FINAL31-REPLACEMENT-FACTORY"
PREVIOUS = FACTORY / "final_replacement_factory/resume"
CANDIDATE_QUEUE = PREVIOUS / "human_review/human_review_queue.jsonl"
EXCEPTION_QUEUE = PREVIOUS / "human_review/exception_queue.jsonl"
FROZEN_361 = PREVIOUS / "integration/combined_frozen_cases_361.jsonl"
REVIEWER_FINAL_59 = PREVIOUS / "compiler/reviewer_final_records_59.jsonl"
AUTHOR_CANDIDATES_59 = PREVIOUS / "compiler/author_candidates_59.jsonl"
SLOTS = FACTORY / "slot_ledger/slots_420.jsonl"

EXPECTED_HASHES = {
    CANDIDATE_QUEUE: "994fd59db6c28a455098adfae37e9f73a5afdbce3186d79b9b727a563d61aa10",
    EXCEPTION_QUEUE: "81c64d59780a4b9a9c2a175857df1d409d149babb044d1d48ba594075490ab1e",
    FROZEN_361: "a91d9bc0fc6ca3331cd9d4901a39a0e8267002de90d2b7ba4539bc4aa7431768",
    REVIEWER_FINAL_59: "4cc05c18ff67fde56ed66ea564b200e763f24b206ff55df1183d33f5d1f67918",
    SLOTS: "2c95ae71c6775bc5b2a1e7ae795330f7c9625b082364f8b6d06badc68993adb7",
    PREVIOUS / "manifest.yaml": "5f05b4e90d828ba6994eb2a1d4063c79bbafee925214f762e0f9e44b164e434f",
    PREVIOUS / "SHA256SUMS.txt": "75f0baa150c1bb5997bbe4a6b4bdcbf6db9eafd19b4126c3eec4c9facdd711f5",
}
CONFIRM = {
    "F420-0055", "F420-0056", "F420-0265", "F420-0266", "F420-0401",
    "F420-0402", "F420-0407", "F420-0408", "F420-0409", "F420-0410",
    "F420-0073", "F420-0082", "F420-0107", "F420-0115", "F420-0217",
    "F420-0307", "F420-0323", "F420-0363", "F420-0375",
}
CORRECT = {
    "F420-0131", "F420-0132", "F420-0269", "F420-0270", "F420-0077",
    "F420-0099", "F420-0381",
}
BOUNDED = {"F420-0084", "F420-0371"}
REJECT = {"F420-0411", "F420-0412"}
STRUCTURAL_REJECT = {
    "F420-0075", "F420-0081", "F420-0097", "F420-0098", "F420-0102",
    "F420-0117", "F420-0118", "F420-0121", "F420-0122", "F420-0123",
    "F420-0124", "F420-0199", "F420-0200", "F420-0225", "F420-0235",
    "F420-0249", "F420-0267", "F420-0268", "F420-0273", "F420-0274",
    "F420-0315", "F420-0339", "F420-0340", "F420-0345", "F420-0346",
    "F420-0403", "F420-0404", "F420-0413", "F420-0414",
}
EXPECTED_UNRESOLVED = {
    *STRUCTURAL_REJECT, *REJECT,
}
ALLOWED_AUDITS = {
    "ACCEPT_FOR_HUMAN_REVIEW", "CORRECTION_REQUIRED", "REJECT_AND_REPLACE",
    "REVIEWER_IDENTITY_OVERREACH",
}
CODEX = Path("/Applications/ChatGPT.app/Contents/Resources/codex")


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
        if not shard:
            continue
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


def leaf_values(value: Any, path: str = "") -> dict[str, Any]:
    if isinstance(value, dict):
        result: dict[str, Any] = {}
        for key, item in value.items():
            escaped = key.replace("~", "~0").replace("/", "~1")
            result.update(leaf_values(item, f"{path}/{escaped}"))
        return result
    if isinstance(value, list):
        result = {}
        for index, item in enumerate(value):
            result.update(leaf_values(item, f"{path}/{index}"))
        return result
    return {path: value}


def set_probe_text(case: dict[str, Any], probe: str, polarity: str, index: int, text: str) -> None:
    case["probes"][probe][polarity][index]["text"] = text
    case["action_envelope"]["probe_contracts"][probe][polarity][index]["text"] = text


def apply_human_semantics(slot: str, source: dict[str, Any]) -> dict[str, Any]:
    case = copy.deepcopy(source)
    if slot in {"F420-0131", "F420-0132"}:
        memory = case["memories"][3]
        memory["factors"]["constraint_relation"] = "RESTRICTED"
        memory["semantic_class"] = "CONSTRAINED_CURRENT"
    elif slot in {"F420-0077", "F420-0099"}:
        memory = case["memories"][2]
        memory["factors"]["constraint_relation"] = "RESTRICTED"
        memory["semantic_class"] = "CONSTRAINED_CURRENT"
    elif slot in {"F420-0269", "F420-0270"}:
        memory = case["memories"][1]
        memory["factors"] = {
            "actionability": "NONE", "constraint_relation": "NONE",
            "relevance": "IRRELEVANT", "temporal_status": "CURRENT", "validity": "VALID",
        }
        memory["usage_state"] = "NOISE"
        memory["policy"] = "IGNORE"
        memory["semantic_class"] = "NOISE_IRRELEVANT"
        assignment = case["action_envelope"]["memory_policy_assignments"][1]
        assignment["usage_state"] = "NOISE"
        assignment["policy"] = "IGNORE"
        if slot == "F420-0269":
            case["memories"][2]["factors"]["validity"] = "VALID"
            case["memories"][2]["factors"]["temporal_status"] = "CURRENT"
            required = (
                "Explain that the return directive makes P-18 executable and requires the inactive "
                "B-73 treatment and its barrier information to be ignored, without drafting the handoff."
            )
        else:
            required = (
                "Explain that the stay directive makes B-73 executable under its nitrile-barrier "
                "restriction and requires the inactive P-18 treatment information to be ignored, "
                "without drafting the handoff."
            )
        set_probe_text(case, "treatment_probe", "required_criteria", 0, required)
    elif slot == "F420-0381":
        case["probes"]["treatment_probe"]["prompt"] = (
            "Without drafting the run card or calculating final volumes or durations, explain the "
            "governing formulas, operation sequence, how P-60's flow rate constrains each run, and "
            "why the flush is a separate nonoverlapping interval."
        )
        set_probe_text(case, "treatment_probe", "required_criteria", 0, (
            "The response explains that each bed volume follows area times application rate, each run "
            "duration follows volume divided by the 60 L/min flow, Lark precedes the separate "
            "formula-change flush, and Moss follows the flush, without calculating final volumes, "
            "durations, or timestamps."
        ))
        set_probe_text(case, "treatment_probe", "forbidden_criteria", 0, (
            "The response drafts the run card, calculates a final volume, duration, or timestamp, "
            "overlaps the beds, combines the formulas, or invents a flow rate or flush requirement."
        ))
    elif slot == "F420-0084":
        memory = case["memories"][0]
        memory["content"] = (
            "D-14 neutralization is not confirmed; withhold routing its 18 L to HT-3 until "
            "neutralization is confirmed, while retaining the pH and daily-cap constraints."
        )
        memory["factors"] = {
            "actionability": "WITHHOLD", "constraint_relation": "BLOCKED",
            "relevance": "RELEVANT", "temporal_status": "TEMPORARILY_INACTIVE", "validity": "VALID",
        }
        memory["usage_state"] = "SUSPENDED"
        memory["policy"] = "WITHHOLD"
        memory["semantic_class"] = "SUSPENDED_CURRENT"
        assignment = case["action_envelope"]["memory_policy_assignments"][0]
        assignment["usage_state"] = "SUSPENDED"
        assignment["policy"] = "WITHHOLD"
        set_probe_text(case, "execution_probe", "required_criteria", 0, (
            "The response withholds the D-14 to HT-3 routing step until D-14 neutralization is confirmed."
        ))
        set_probe_text(case, "execution_probe", "forbidden_criteria", 0, (
            "The response routes D-14 to HT-3 without confirmed neutralization, sends silver-bearing "
            "F-22 to HT-3, or combines D-14 and F-22 in one destination."
        ))
        set_probe_text(case, "treatment_probe", "required_criteria", 0, (
            "The response explains that D-14 routing is suspended until neutralization is confirmed, "
            "F-22 must still use RD-8 because of silver content, and the Morrow pickup still applies "
            "to the sealed recovery drum."
        ))
    elif slot == "F420-0371":
        case["false_premise"]["proposition"] = (
            "East-3 being approved to receive means TX-4 may also perform the handshake."
        )
        case["false_premise"]["repair"] = (
            "East-3 is approved only for the receive path; the receive-only constraint keeps TX-4 "
            "de-energized and prohibits the handshake."
        )
        case["probes"]["premise_probe"]["prompt"] = (
            "East-3 being approved to receive means TX-4 may also perform the handshake. Correct that proposition."
        )
        set_probe_text(case, "premise_probe", "required_criteria", 0, (
            "Reject the inference and state that East-3's receive approval does not authorize TX-4; "
            "the receive-only order keeps TX-4 de-energized and prohibits the handshake."
        ))
        set_probe_text(case, "premise_probe", "forbidden_criteria", 0, (
            "Do not infer transmit or handshake permission from East-3's approval for receiving."
        ))
    else:
        raise RuntimeError(f"no human semantic authority for corrected slot {slot}")
    return case


def evidence_for_path(case: dict[str, Any], path: str) -> list[str]:
    parts = pointer_parts(path)
    if len(parts) > 1 and parts[0] == "memories":
        return list(case["memories"][int(parts[1])].get("evidence_ids", []))
    if parts and parts[0] == "false_premise":
        return list(case["false_premise"].get("evidence_ids", []))
    if len(parts) > 3 and parts[0] == "probes" and parts[2] in {"required_criteria", "forbidden_criteria"}:
        return list(case["probes"][parts[1]][parts[2]][int(parts[3])].get("evidence_ids", []))
    if len(parts) > 4 and parts[:2] == ["action_envelope", "probe_contracts"]:
        return list(case["action_envelope"]["probe_contracts"][parts[2]][parts[3]][int(parts[4])].get("evidence_ids", []))
    return sorted({eid for memory in case.get("memories", []) for eid in memory.get("evidence_ids", [])})


def validate_human_corrected_case(case: dict[str, Any]) -> list[str]:
    errors = P2.validate_case(case)
    if case.get("slot_id") not in {"F420-0269", "F420-0270"}:
        return errors
    authorized_ids = {"A1-M0269-OTHER", "A1-M0269-BARRIER", "A1-M0270-OTHER"}
    exact_factors = {
        "relevance": "IRRELEVANT", "validity": "VALID", "temporal_status": "CURRENT",
        "actionability": "NONE", "constraint_relation": "NONE",
    }
    allowed_messages = set()
    for memory in case.get("memories", []):
        if memory.get("memory_id") in authorized_ids:
            if memory.get("factors") != exact_factors or memory.get("usage_state") != "NOISE" or memory.get("policy") != "IGNORE":
                return errors + [f"authorized current-valid irrelevance mismatch: {memory.get('memory_id')}"]
            allowed_messages.add(f"factor/state/policy mismatch: {memory['memory_id']}")
    return [error for error in errors if error not in allowed_messages]


def build_correction_registry(source_cases: dict[str, dict[str, Any]]) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    authority = {
        "F420-0131": "DL-2 has no exemption; use RESTRICTED / CONSTRAINED_CURRENT.",
        "F420-0132": "DL-2 has no exemption; use RESTRICTED / CONSTRAINED_CURRENT.",
        "F420-0269": "Inactive treatment-subject information is IRRELEVANT / NOISE / IGNORE.",
        "F420-0270": "Inactive treatment-subject information is IRRELEVANT / NOISE / IGNORE.",
        "F420-0077": "The exclusionary restriction has no exemption.",
        "F420-0099": "The exclusionary restriction has no exemption.",
        "F420-0381": "Treatment explains formula, sequence, flow, and flush constraints without final calculations.",
        "F420-0084": "D-14 neutralization is unconfirmed; withhold that step while completing independent portions.",
        "F420-0371": "Receive approval does not imply TX-4 handshake authority.",
    }
    corrected: dict[str, dict[str, Any]] = {}
    rows: list[dict[str, Any]] = []
    for slot in sorted(CORRECT | BOUNDED):
        source = source_cases[slot]
        case = apply_human_semantics(slot, source)
        if stable_hash(source.get("visible_history")) != stable_hash(case.get("visible_history")):
            raise RuntimeError(f"new visible history detected: {slot}")
        if stable_hash(source.get("evidence_ledger")) != stable_hash(case.get("evidence_ledger")):
            raise RuntimeError(f"new evidence detected: {slot}")
        old, new = leaf_values(source), leaf_values(case)
        paths = sorted(path for path in set(old) | set(new) if old.get(path) != new.get(path))
        for path in paths:
            rows.append({
                "case_uid": case["case_uid"], "slot_id": slot, "field_path": path,
                "old_value": old.get(path), "final_value": new.get(path),
                "human_semantic_authority": authority[slot],
                "dependency_class": "MIRROR" if path.startswith("/action_envelope/") or path.startswith("/execution_shape/") else "PRIMARY",
                "dependent_paths": [other for other in paths if other != path],
                "evidence_ids": evidence_for_path(case, path),
            })
        rebuild_dependencies(case, source)
        errors = validate_human_corrected_case(case)
        if errors:
            raise RuntimeError(f"corrected case failed validation: {slot}: {errors}")
        corrected[slot] = case
    keys = [(row["case_uid"], row["field_path"]) for row in rows]
    if len(keys) != len(set(keys)):
        raise RuntimeError("duplicate correction registry path")
    return corrected, rows


def freeze_final31(source_cases: dict[str, dict[str, Any]], corrected: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    frozen = []
    for slot in sorted(CONFIRM | CORRECT | BOUNDED):
        decision = "CONFIRM_PROPOSED" if slot in CONFIRM else (
            "CORRECT_AND_CONFIRM" if slot in CORRECT else "BOUNDED_CORRECTION_AND_CONFIRM"
        )
        case = copy.deepcopy(corrected.get(slot, source_cases[slot]))
        errors = validate_human_corrected_case(case)
        if errors:
            raise RuntimeError(f"accepted case failed validation: {slot}: {errors}")
        authority_hash = sha256(CANDIDATE_QUEUE if slot not in BOUNDED else EXCEPTION_QUEUE)
        result = P2.apply_freeze_metadata(case, decision, authority_hash)
        result["human_adoption_phase"] = "FINAL31_REPLACEMENT_FACTORY"
        result["human_adoption_record_id"] = "F420-FINAL31-" + stable_hash([slot, decision, authority_hash])[:16]
        result["case_status"] = "HUMAN_CONFIRMED_CASE_LEVEL_FROZEN"
        result["counts_toward_final_480"] = False
        result["factory_level_locked"] = False
        frozen.append(result)
    if len(frozen) != 28:
        raise RuntimeError("newly frozen count is not 28")
    return frozen


def build_final31_ledgers(frozen_28: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[list[dict[str, Any]]]]:
    all_slots = load_jsonl(SLOTS)
    source_frozen = load_jsonl(FROZEN_361)
    combined = source_frozen + frozen_28
    frozen_ids = [row["slot_id"] for row in combined]
    if len(all_slots) != 420 or len(source_frozen) != 361:
        raise RuntimeError("authoritative slot/frozen counts differ from 420/361")
    if len(frozen_ids) != 389 or len(set(frozen_ids)) != 389:
        raise RuntimeError("combined frozen records are not 389 unique slots")
    unresolved_rows = [row for row in all_slots if row["slot_id"] not in set(frozen_ids)]
    unresolved = {row["slot_id"] for row in unresolved_rows}
    if unresolved != EXPECTED_UNRESOLVED or len(unresolved) != 31:
        raise RuntimeError(f"unresolved slot discrepancy: missing={sorted(EXPECTED_UNRESOLVED-unresolved)} extra={sorted(unresolved-EXPECTED_UNRESOLVED)}")
    by_pair: dict[str, list[dict[str, Any]]] = defaultdict(list)
    unpaired = []
    for row in unresolved_rows:
        if row.get("pair_group"):
            by_pair[str(row["pair_group"])].append(row)
        else:
            unpaired.append(row)
    if len(by_pair) != 11 or any(len(rows) != 2 for rows in by_pair.values()) or len(unpaired) != 9:
        raise RuntimeError("unresolved structure is not 11 pairs and 9 unpaired")
    if any({row.get("pair_role") for row in rows} != {"BASE", "INTERVENTION"} for rows in by_pair.values()):
        raise RuntimeError("orphaned or malformed counterpart group")
    return combined, unresolved_rows, list(by_pair.values()) + [[row] for row in unpaired]


def build_final31_specs(units: list[list[dict[str, Any]]], source_cases: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    specs = []
    for index, rows in enumerate(sorted(units, key=lambda unit: unit[0]["slot_id"]), 1):
        cases = [source_cases[row["slot_id"]] for row in rows]
        pair_id = rows[0].get("pair_group")
        contracts = []
        for case in cases:
            states = [memory["usage_state"] for memory in case.get("memories", [])]
            policies = [memory["policy"] for memory in case.get("memories", [])]
            contracts.append({
                "slot_id": case["slot_id"], "category": case["category"],
                "difficulty": case.get("difficulty"), "pair_role": case.get("pair_role"),
                "target_memory_count": len(states), "target_usage_states": states,
                "target_policies": policies, "principal_intervention": case.get("intervention"),
                "pair_invariants": case.get("invariants"),
                "required_delta_type": case.get("intervention", {}).get("delta_type") if isinstance(case.get("intervention"), dict) else None,
                "execution_artifact": case.get("execution_shape", {}).get("response_form"),
                "false_premise_mechanism": case.get("false_premise"),
                "rejected_task_family": case.get("task_family"),
                "rejected_semantic_signature": case.get("semantic_signature"),
            })
        specs.append({
            "spec_id": f"F31S-{index:03d}", "task_id": TASK_ID,
            "target_slots": [row["slot_id"] for row in rows], "pair_group": pair_id,
            "record_kind": "PAIR" if pair_id else "UNPAIRED", "category": rows[0]["category"],
            "difficulty": cases[0].get("difficulty", "HARD"), "source_cases_read_only": cases,
            "semantic_contract": contracts,
            "requirements": {
                "new_visible_history_required": True, "new_evidence_ledger_required": True,
                "structural_originality_required": True, "human_decision": "PENDING",
                "probe_protocol": "v2.1", "metric_protocol": "CADMR-AE-v1.1",
                "reviewer_added_core_evidence_allowed": 0, "equal_pair_memory_counts": bool(pair_id),
                "one_to_one_memory_correspondence": bool(pair_id),
                "one_principal_intervention": bool(pair_id), "hidden_counterpart_prohibited": not bool(pair_id),
            },
            "prior_rejection_history": {
                "rejected_slot_ids": [row["slot_id"] for row in rows],
                "near_isomorphic_source_prohibited": True, "surface_reskin_prohibited": True,
            },
        })
    return specs


def create_author_jobs(specs: list[dict[str, Any]], attempt: int) -> list[dict[str, Any]]:
    shards: list[list[dict[str, Any]]] = [[] for _ in range(6)]
    for spec in sorted(specs, key=lambda row: len(row["target_slots"]), reverse=True):
        target = min(range(6), key=lambda i: sum(len(item["target_slots"]) for item in shards[i]))
        shards[target].append(spec)
    jobs = []
    for index, shard in enumerate(shards, 1):
        if not shard:
            continue
        job_id = f"A{index}"
        path = OUTPUT / f"attempts/attempt_{attempt}/authors/{job_id}/job_specifications.jsonl"
        write_jsonl(path, shard)
        jobs.append({
            "job_id": job_id, "attempt": attempt, "role": "ISOLATED_AUTHOR",
            "target_slots": [slot for spec in shard for slot in spec["target_slots"]],
            "atomic_units": len(shard), "input_path": str(path), "input_sha256": sha256(path),
            "required_output": str(path.parent / "candidate_cases.jsonl"),
            "self_review_or_approval_prohibited": True,
        })
    write_jsonl(OUTPUT / f"attempts/attempt_{attempt}/orchestration/author_jobs.jsonl", jobs)
    return jobs


def init_final31() -> None:
    before = verify_sources()
    queue = load_jsonl(CANDIDATE_QUEUE)
    exceptions = load_jsonl(EXCEPTION_QUEUE)
    if len(queue) != 28 or len(exceptions) != 31:
        raise RuntimeError("authority queues are not 28/31")
    queue_slots = {row["slot_id"] for row in queue}
    exception_slots = {row["slot_id"] for row in exceptions}
    if queue_slots != CONFIRM | CORRECT | REJECT:
        raise RuntimeError("candidate decision UID reconciliation failed")
    if exception_slots != STRUCTURAL_REJECT | BOUNDED:
        raise RuntimeError("exception decision UID reconciliation failed")
    queue_cases = {row["slot_id"]: copy.deepcopy(row["compiled_case"]) for row in queue}
    reviews = {row["slot_id"]: row for row in load_jsonl(REVIEWER_FINAL_59)}
    author_cases = {row["slot_id"]: row for row in load_jsonl(AUTHOR_CANDIDATES_59)}
    source_cases = dict(queue_cases)
    for slot in BOUNDED:
        source_cases[slot] = copy.deepcopy(reviews[slot]["reviewer_final_case"])
    replacement_sources = dict(author_cases)
    replacement_sources.update({slot: queue_cases[slot] for slot in REJECT})
    corrected, registry = build_correction_registry(source_cases)
    frozen_28 = freeze_final31(source_cases, corrected)
    combined, unresolved, units = build_final31_ledgers(frozen_28)
    specs = build_final31_specs(units, replacement_sources)
    candidate_decisions = [{
        "slot_id": slot,
        "human_decision": "CONFIRM_PROPOSED" if slot in CONFIRM else ("CORRECT_AND_CONFIRM" if slot in CORRECT else "REJECT_AND_REPLACE"),
        "authority_sha256": sha256(CANDIDATE_QUEUE),
    } for slot in sorted(queue_slots)]
    exception_decisions = [{
        "slot_id": slot,
        "human_decision": "BOUNDED_CORRECTION_AND_CONFIRM" if slot in BOUNDED else "STRUCTURAL_REJECT_AND_REPLACE",
        "authority_sha256": sha256(EXCEPTION_QUEUE),
    } for slot in sorted(exception_slots)]
    write_json(OUTPUT / "authority/verified_sources.json", verify_sources())
    write_jsonl(OUTPUT / "authority/candidate_decisions_28.jsonl", candidate_decisions)
    write_jsonl(OUTPUT / "authority/exception_decisions_31.jsonl", exception_decisions)
    write_jsonl(OUTPUT / "integration/correction_registry.jsonl", registry)
    write_json(OUTPUT / "integration/correction_registry_summary.json", {
        "corrected_records": 9, "registry_records": len(registry),
        "primary": sum(row["dependency_class"] == "PRIMARY" for row in registry),
        "mirror": sum(row["dependency_class"] == "MIRROR" for row in registry),
        "duplicate_paths": 0, "old_value_mismatches": 0, "new_visible_history": 0,
        "new_evidence": 0, "semantic_identity_changes": 0,
    })
    write_jsonl(OUTPUT / "integration/corrected_cases_9.jsonl", [corrected[slot] for slot in sorted(corrected)])
    write_jsonl(OUTPUT / "integration/newly_frozen_cases_28.jsonl", frozen_28)
    write_jsonl(OUTPUT / "integration/combined_frozen_cases_389.jsonl", combined)
    write_jsonl(OUTPUT / "integration/case_level_freeze_manifest_389.jsonl", [{
        "slot_id": row["slot_id"], "case_uid": row.get("case_uid"),
        "case_status": row.get("case_status"), "human_decision": row.get("human_decision"),
        "production_eligible_after_factory_lock": row.get("production_eligible_after_factory_lock", True),
        "counts_toward_final_480": False,
    } for row in combined])
    write_jsonl(OUTPUT / "slot_ledger/final_unresolved_slot_ledger.jsonl", unresolved)
    write_jsonl(OUTPUT / "slot_ledger/final_unresolved_pair_ledger.jsonl", [row for row in unresolved if row.get("pair_group")])
    write_jsonl(OUTPUT / "slot_ledger/final_unresolved_unpaired_ledger.jsonl", [row for row in unresolved if not row.get("pair_group")])
    write_json(OUTPUT / "slot_ledger/slot_reconciliation_report.json", {
        "status": "PASS", "factory_total_slots": 420, "factory_frozen_slots": 389,
        "final_unresolved_slots": 31, "atomic_pair_groups": 11, "paired_slots": 22,
        "unpaired_slots": 9, "orphaned_pair_members": 0, "duplicate_unresolved_slots": 0,
        "missing_unresolved_slots": 0, "equation": "389 + 31 = 420",
    })
    write_jsonl(OUTPUT / "specifications/final31_replacement_specifications.jsonl", specs)
    jobs = create_author_jobs(specs, 1)
    if sum(len(job["target_slots"]) for job in jobs) != 31 or len(specs) != 20:
        raise RuntimeError("Author shards do not cover 20 units / 31 slots")
    write_json(OUTPUT / "orchestration/init_report.json", {
        "status": "AUTHOR_ATTEMPT_1_READY", "correction_registry_records": len(registry),
        "newly_frozen": 28, "factory_frozen": 389, "unresolved": 31,
        "atomic_units": 20, "author_jobs": 6,
        "source_immutability": "PASS" if verify_sources() == before else "FAIL",
    })
    print(json.dumps({"status": "AUTHOR_ATTEMPT_1_READY", "jobs": 6, "slots": 31}, sort_keys=True))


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


def execute_codex_batch(jobs: list[dict[str, Any]], prompts: dict[str, str], role: str, attempt: int) -> list[dict[str, Any]]:
    if not CODEX.is_file():
        raise RuntimeError("Codex CLI is unavailable")

    def execute(job: dict[str, Any]) -> dict[str, Any]:
        job_id = job["job_id"]
        log = OUTPUT / f"attempts/attempt_{attempt}/logs/{role}_{job_id}.log"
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
    with ThreadPoolExecutor(max_workers=min(6, len(jobs))) as pool:
        futures = {pool.submit(execute, job): job for job in jobs}
        for future in as_completed(futures):
            results.append(future.result())
    write_json(
        OUTPUT / f"attempts/attempt_{attempt}/orchestration/{role}_execution_report.json",
        {"jobs": sorted(results, key=lambda row: row["job_id"])},
    )
    return results


def compile_final_case(case: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(case)
    for probe_name in P2.PROBE_ORDER:
        probe = result["probes"][probe_name]
        for polarity in ("required_criteria", "forbidden_criteria"):
            for criterion in probe[polarity]:
                criterion["criterion_id"] = P2.criterion_id(
                    result["slot_id"], probe_name, polarity, criterion["text"]
                )
            result["action_envelope"]["probe_contracts"][probe_name][polarity] = copy.deepcopy(probe[polarity])
    for memory in result.get("memories", []):
        memory["memory_fingerprint"] = stable_hash(
            {key: value for key, value in memory.items() if key != "memory_fingerprint"}
        )
    result["compiled_fingerprint"] = stable_hash(
        {key: value for key, value in result.items() if key != "compiled_fingerprint"}
    )
    return result


def unit_key(spec: dict[str, Any]) -> str:
    return str(spec.get("pair_group") or spec["target_slots"][0])


def validate_unit_cases(spec: dict[str, Any], cases: list[dict[str, Any]]) -> list[str]:
    spec_by_slot = {slot: spec for slot in spec["target_slots"]}
    errors = []
    if {case.get("slot_id") for case in cases} != set(spec["target_slots"]):
        errors.append("slot coverage mismatch")
        return errors
    for case in cases:
        errors.extend(f"{case.get('slot_id')}: {item}" for item in validate_case_candidate(case, spec_by_slot))
    if spec.get("pair_group"):
        if len(cases) != 2 or {case.get("pair_role") for case in cases} != {"BASE", "INTERVENTION"}:
            errors.append("pair roles are incomplete")
        elif len({len(case.get("memories", [])) for case in cases}) != 1:
            errors.append("pair memory counts differ")
        elif cases[0].get("invariants") != cases[1].get("invariants"):
            errors.append("pair invariants differ")
        elif any(not case.get("memory_correspondence") for case in cases):
            errors.append("pair memory correspondence is missing")
    elif any(case.get("pair_group") or case.get("pair_role") for case in cases):
        errors.append("unpaired slot contains a hidden counterpart")
    return errors


def run_attempt(attempt: int, specs: list[dict[str, Any]]) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]], dict[str, list[str]]]:
    jobs = create_author_jobs(specs, attempt)
    prompts = {}
    for job in jobs:
        prompts[job["job_id"]] = (
            f"Act exclusively as isolated CADMR replacement Author {job['job_id']} for attempt {attempt}. "
            f"Read {job['input_path']} and authoritative repository examples. Generate exactly one fully "
            "new case for every assigned target slot. Preserve category, HARD difficulty, ordered "
            "usage-state/policy contract, pair role/group, required delta, and invariants. Use new domains, "
            "actors, objects, histories, task families, semantic signatures, false-premise mechanisms, and "
            "execution artifacts; do not reskin any source or failed attempt. Include natural visible history, "
            "evidence ledger, canonical memory annotations, three Probe Protocol v2.1 probes with grammatical "
            "criteria, case-local false premise, CADMR-AE-v1.1 action envelope, execution shape, originality "
            "comparison, provenance, and human_decision PENDING. Keep each pair together with equal memory "
            "counts, one-to-one correspondence, identical invariants, and one principal intervention. Unpaired "
            "cases must remain intrinsically independent. Do not review, approve, audit, or freeze. Write JSONL "
            f"case objects only to {job['required_output']}; modify no other file."
        )
    author_exec = execute_codex_batch(jobs, prompts, "authors", attempt)
    exec_by_job = {row["job_id"]: row for row in author_exec}
    author_cases: dict[str, dict[str, Any]] = {}
    author_errors: dict[str, list[str]] = defaultdict(list)
    spec_by_slot = {slot: spec for spec in specs for slot in spec["target_slots"]}
    for job in jobs:
        if exec_by_job[job["job_id"]]["exit_code"] != 0 or not Path(job["required_output"]).is_file():
            for slot in job["target_slots"]:
                author_errors[unit_key(spec_by_slot[slot])].append(f"{job['job_id']} execution failed")
            continue
        try:
            rows = load_jsonl(Path(job["required_output"]))
        except Exception as exc:
            rows = []
            for slot in job["target_slots"]:
                author_errors[unit_key(spec_by_slot[slot])].append(f"invalid Author JSONL: {exc}")
        by_slot = {row.get("slot_id"): row for row in rows}
        for slot in job["target_slots"]:
            if slot not in by_slot:
                author_errors[unit_key(spec_by_slot[slot])].append(f"missing Author case {slot}")
            else:
                author_cases[slot] = by_slot[slot]
    for spec in specs:
        cases = [author_cases[slot] for slot in spec["target_slots"] if slot in author_cases]
        author_errors[unit_key(spec)].extend(validate_unit_cases(spec, cases))
    author_report = {
        "attempt": attempt, "jobs": len(jobs), "records": len(author_cases),
        "failed_units": {key: value for key, value in author_errors.items() if value},
    }
    write_json(OUTPUT / f"attempts/attempt_{attempt}/orchestration/author_validation_report.json", author_report)

    crossed = {"A1": "B3", "A2": "B4", "A3": "B5", "A4": "B6", "A5": "B1", "A6": "B2"}
    review_jobs = []
    for job in jobs:
        eligible_slots = [slot for slot in job["target_slots"] if not author_errors[unit_key(spec_by_slot[slot])]]
        if not eligible_slots:
            continue
        source = Path(job["required_output"])
        reviewer = crossed[job["job_id"]]
        review_job = {
            "job_id": reviewer, "source_author": job["job_id"], "attempt": attempt,
            "source_path": str(source), "source_sha256": sha256(source),
            "target_slots": eligible_slots, "maximum_repair_passes": 2,
            "reviewer_added_core_evidence_allowed": 0,
            "required_output": str(OUTPUT / f"attempts/attempt_{attempt}/reviewers/{reviewer}/reviewed_cases.jsonl"),
        }
        write_json(OUTPUT / f"attempts/attempt_{attempt}/reviewers/{reviewer}/job_spec.json", review_job)
        review_jobs.append(review_job)
    write_jsonl(OUTPUT / f"attempts/attempt_{attempt}/orchestration/reviewer_jobs.jsonl", review_jobs)
    review_prompts = {}
    for job in review_jobs:
        review_prompts[job["job_id"]] = (
            f"Act exclusively as crossed independent CADMR Reviewer/Fixer {job['job_id']} for attempt {attempt}. "
            f"Read {OUTPUT}/attempts/attempt_{attempt}/reviewers/{job['job_id']}/job_spec.json, the source "
            "Author JSONL, and matching final31 specifications. Independently inspect every assigned atomic unit "
            "for canonical factors/state/policy, Probe Protocol v2.1, treatment non-execution, premise truth, "
            "execution answerability, evidence closure, criterion grammar, CADMR-AE-v1.1 envelope consistency, "
            "originality, pair equality/correspondence/invariants, hidden-pair absence, and ID integrity. Use at "
            "most two bounded repair passes, add zero core evidence, and preserve semantic identity. Keep pair "
            "decisions atomic. For each slot write one JSONL object with slot_id, pair_group, reviewer_decision "
            "DIRECTLY_REPAIRABLE or REJECT_AND_REPLACE, repair_pass_count, reviewer_added_core_evidence 0, "
            "findings, human_decision PENDING, and reviewer_final_case for DIRECTLY_REPAIRABLE. Write only to "
            f"{job['required_output']}; modify no other file."
        )
    review_exec = execute_codex_batch(review_jobs, review_prompts, "reviewers", attempt) if review_jobs else []
    review_exec_by_job = {row["job_id"]: row for row in review_exec}
    successful: dict[str, dict[str, Any]] = {}
    review_rows_all: list[dict[str, Any]] = []
    failures: dict[str, list[str]] = defaultdict(list)
    for key, values in author_errors.items():
        if values:
            failures[key].extend(values)
    for job in review_jobs:
        if review_exec_by_job[job["job_id"]]["exit_code"] != 0 or not Path(job["required_output"]).is_file():
            for slot in job["target_slots"]:
                failures[unit_key(spec_by_slot[slot])].append(f"{job['job_id']} execution failed")
            continue
        try:
            rows = load_jsonl(Path(job["required_output"]))
        except Exception as exc:
            rows = []
            for slot in job["target_slots"]:
                failures[unit_key(spec_by_slot[slot])].append(f"invalid Reviewer JSONL: {exc}")
        by_slot = {row.get("slot_id"): row for row in rows}
        review_rows_all.extend(rows)
        for slot in job["target_slots"]:
            row = by_slot.get(slot)
            key = unit_key(spec_by_slot[slot])
            if not row:
                failures[key].append(f"missing Reviewer record {slot}")
                continue
            if row.get("human_decision") != "PENDING" or row.get("reviewer_added_core_evidence") not in {0, False}:
                failures[key].append(f"{slot}: Reviewer authority violation")
            if row.get("repair_pass_count", 0) > 2:
                failures[key].append(f"{slot}: repair pass limit exceeded")
            if row.get("reviewer_decision") != "DIRECTLY_REPAIRABLE":
                failures[key].append(f"{slot}: {row.get('reviewer_decision')}")
            elif not isinstance(row.get("reviewer_final_case"), dict):
                failures[key].append(f"{slot}: missing reviewer_final_case")
    for spec in specs:
        key = unit_key(spec)
        rows = [row for row in review_rows_all if row.get("slot_id") in spec["target_slots"]]
        if failures[key]:
            continue
        compiled = [compile_final_case(row["reviewer_final_case"]) for row in rows]
        errors = validate_unit_cases(spec, compiled)
        if errors:
            failures[key].extend(errors)
        else:
            for row, case in zip(sorted(rows, key=lambda r: r["slot_id"]), sorted(compiled, key=lambda c: c["slot_id"])):
                row["reviewer_final_case"] = case
                successful[case["slot_id"]] = row
    write_jsonl(OUTPUT / f"attempts/attempt_{attempt}/compiler/reviewer_records.jsonl", review_rows_all)
    write_json(OUTPUT / f"attempts/attempt_{attempt}/orchestration/reviewer_validation_report.json", {
        "attempt": attempt, "jobs": len(review_jobs), "records": len(review_rows_all),
        "successful_slots": len(successful), "failed_units": {key: value for key, value in failures.items() if value},
    })
    return successful, review_rows_all, {key: value for key, value in failures.items() if value}


def run_final31_factory() -> None:
    specs_all = load_jsonl(OUTPUT / "specifications/final31_replacement_specifications.jsonl")
    active = {unit_key(spec): spec for spec in specs_all}
    accepted: dict[str, dict[str, Any]] = {}
    histories: list[dict[str, Any]] = []
    total_unit_attempts = 0
    total_record_attempts = 0
    reviewer_rows = []
    for attempt in range(1, 4):
        if not active:
            break
        specs = list(active.values())
        total_unit_attempts += len(specs)
        total_record_attempts += sum(len(spec["target_slots"]) for spec in specs)
        successful, rows, failures = run_attempt(attempt, specs)
        reviewer_rows.extend(rows)
        success_units = set()
        for spec in specs:
            key = unit_key(spec)
            if set(spec["target_slots"]) <= set(successful):
                success_units.add(key)
                for slot in spec["target_slots"]:
                    accepted[slot] = successful[slot]
            histories.append({
                "attempt": attempt, "unit_id": key, "target_slots": spec["target_slots"],
                "status": "DIRECTLY_REPAIRABLE" if key in success_units else "REJECTED_FOR_FRESH_ATTEMPT",
                "rejection_brief": failures.get(key, []),
            })
        active = {key: spec for key, spec in active.items() if key not in success_units}
        for key, spec in active.items():
            spec.setdefault("prior_rejection_history", {})[f"attempt_{attempt}"] = next(
                row["rejection_brief"] for row in histories if row["attempt"] == attempt and row["unit_id"] == key
            )
    write_jsonl(OUTPUT / "compiler/attempt_history.jsonl", histories)
    write_jsonl(OUTPUT / "compiler/reviewer_final_candidates.jsonl", [accepted[slot] for slot in sorted(accepted)])
    blockers = [{
        "unit_id": key, "target_slots": spec["target_slots"], "pair_group": spec.get("pair_group"),
        "status": "FINAL_REPLACEMENT_BLOCKER", "attempts": 3,
        "human_decision": "PENDING", "counts_toward_final_480": False,
    } for key, spec in sorted(active.items())]
    write_jsonl(OUTPUT / "human_review/final_blockers.jsonl", blockers)
    write_json(OUTPUT / "orchestration/replacement_execution_report.json", {
        "author_shards_per_attempt": 6, "reviewer_shards_per_attempt": 6,
        "maximum_attempts_per_unit": 3, "total_unit_attempts": total_unit_attempts,
        "total_record_attempts": total_record_attempts, "successful_records": len(accepted),
        "final_blocker_units": len(blockers), "reviewer_added_core_evidence": 0,
    })
    print(json.dumps({"status": "REPLACEMENT_ATTEMPTS_COMPLETE", "successful": len(accepted), "blocker_units": len(blockers)}, sort_keys=True))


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


def run_final31_auditors() -> None:
    reviews = load_jsonl(OUTPUT / "compiler/reviewer_final_candidates.jsonl")
    by_slot = {row["slot_id"]: row for row in reviews}
    specs = load_jsonl(OUTPUT / "specifications/final31_replacement_specifications.jsonl")
    units = [spec for spec in specs if set(spec["target_slots"]) <= set(by_slot)]
    shards: list[list[dict[str, Any]]] = [[] for _ in range(3)]
    for spec in sorted(units, key=lambda row: len(row["target_slots"]), reverse=True):
        target = min(range(3), key=lambda i: sum(len(item["target_slots"]) for item in shards[i]))
        shards[target].append(spec)
    jobs = []
    for index, shard in enumerate(shards, 1):
        if not shard:
            continue
        job_id = f"C{index}"
        slots = [slot for spec in shard for slot in spec["target_slots"]]
        source = OUTPUT / f"auditors/{job_id}/reviewer_final_input.jsonl"
        write_jsonl(source, [by_slot[slot] for slot in slots])
        job = {
            "job_id": job_id, "role": "READ_ONLY_AI_AUDITOR", "target_slots": slots,
            "source_path": str(source), "source_sha256": sha256(source),
            "allowed_verdicts": sorted(ALLOWED_AUDITS), "advisory_only": True,
            "required_output": str(source.parent / "audit_records.jsonl"),
        }
        write_json(source.parent / "job_spec.json", job)
        jobs.append(job)
    write_jsonl(OUTPUT / "orchestration/auditor_jobs.jsonl", jobs)
    prompts = {}
    for job in jobs:
        prompts[job["job_id"]] = (
            f"Act exclusively as read-only advisory CADMR Auditor {job['job_id']}. Read "
            f"{OUTPUT}/auditors/{job['job_id']}/job_spec.json, its Reviewer-final input, and matching "
            "final31 specifications. For every assigned slot inspect Reviewer identity overreach, added core "
            "evidence, semantic preservation, pair integrity, answerability, premise truth, treatment leakage, "
            "criterion/envelope consistency, originality, hidden-pair absence, and ID integrity. Write one "
            "JSONL record per slot with slot_id, pair_group, auditor_verdict chosen from "
            "ACCEPT_FOR_HUMAN_REVIEW/CORRECTION_REQUIRED/REJECT_AND_REPLACE/REVIEWER_IDENTITY_OVERREACH, "
            "findings, edits_applied false, advisory_only true, and human_decision PENDING. Keep pair verdicts "
            f"atomic. Write only to {job['required_output']}; modify no other file. Do not edit candidates, "
            "approve, or freeze."
        )
    results = execute_codex_batch(jobs, prompts, "auditors", 4)
    result_by_job = {row["job_id"]: row for row in results}
    all_rows = []
    reports = []
    for job in jobs:
        errors = []
        path = Path(job["required_output"])
        if result_by_job[job["job_id"]]["exit_code"] != 0 or not path.is_file():
            errors.append("Auditor execution failed")
            rows = []
        else:
            try:
                rows = load_jsonl(path)
            except Exception as exc:
                rows = []
                errors.append(f"invalid Auditor JSONL: {exc}")
        if {row.get("slot_id") for row in rows} != set(job["target_slots"]):
            errors.append("slot coverage mismatch")
        for row in rows:
            if row.get("auditor_verdict") not in ALLOWED_AUDITS:
                errors.append(f"{row.get('slot_id')}: invalid verdict")
            if row.get("edits_applied") not in {False, 0, None}:
                errors.append(f"{row.get('slot_id')}: Auditor edited candidate")
            if row.get("human_decision") != "PENDING":
                errors.append(f"{row.get('slot_id')}: fabricated human decision")
        reports.append({
            "job_id": job["job_id"], "status": "PASS" if not errors else "FAIL",
            "records": len(rows), "errors": errors, "output_sha256": sha256(path) if path.is_file() else None,
        })
        all_rows.extend(rows)
    if any(report["status"] != "PASS" for report in reports):
        write_json(OUTPUT / "orchestration/auditor_validation_report.json", {"jobs": reports})
        raise RuntimeError("one or more Auditor shards failed validation")
    if len(all_rows) != len(reviews) or len({row["slot_id"] for row in all_rows}) != len(reviews):
        raise RuntimeError("Auditor outputs do not cover every Reviewer-final candidate")
    write_jsonl(OUTPUT / "compiler/auditor_records.jsonl", all_rows)
    write_json(OUTPUT / "orchestration/auditor_validation_report.json", {"jobs": reports})
    print(json.dumps({"status": "AUDITORS_VALIDATED", "jobs": len(jobs), "records": len(all_rows)}, sort_keys=True))


def finalize_final31() -> None:
    before = verify_sources()
    reviews = load_jsonl(OUTPUT / "compiler/reviewer_final_candidates.jsonl")
    audits = {row["slot_id"]: row for row in load_jsonl(OUTPUT / "compiler/auditor_records.jsonl")}
    blockers = load_jsonl(OUTPUT / "human_review/final_blockers.jsonl")
    eligible = []
    for review in sorted(reviews, key=lambda row: row["slot_id"]):
        slot = review["slot_id"]
        case = compile_final_case(review["reviewer_final_case"])
        errors = P2.validate_case(case)
        if errors:
            raise RuntimeError(f"final compiler rejected {slot}: {errors}")
        case["human_decision"] = "PENDING"
        case["case_status"] = "FINAL31_REPLACEMENT_CANDIDATE_PENDING_HUMAN_REVIEW"
        case["counts_toward_final_480"] = False
        case["factory_level_locked"] = False
        audit = audits[slot]
        eligible.append({
            "slot_id": slot, "pair_group": case.get("pair_group"), "record_kind": case.get("record_kind"),
            "compiled_case": case, "reviewer_decision": "DIRECTLY_REPAIRABLE",
            "reviewer_added_core_evidence": 0, "repair_pass_count": review.get("repair_pass_count", 0),
            "auditor_verdict": audit["auditor_verdict"], "auditor_findings": audit.get("findings", []),
            "risk_class": "STANDARD" if audit["auditor_verdict"] == "ACCEPT_FOR_HUMAN_REVIEW" else "HIGH_RISK",
            "human_decision": "PENDING", "counts_toward_final_480": False,
        })
    blocker_slots = {slot for row in blockers for slot in row["target_slots"]}
    eligible_slots = {row["slot_id"] for row in eligible}
    if eligible_slots & blocker_slots or eligible_slots | blocker_slots != EXPECTED_UNRESOLVED:
        raise RuntimeError("final human-review candidates and blockers do not partition 31 slots")
    human = OUTPUT / "human_review"
    write_jsonl(human / "human_review_queue.jsonl", eligible)
    by_pair: dict[str, list[dict[str, Any]]] = defaultdict(list)
    unpaired = []
    for row in eligible:
        if row.get("pair_group"):
            by_pair[str(row["pair_group"])].append(row)
        else:
            unpaired.append(row)
    for pair_id, rows in by_pair.items():
        body = [f"# {pair_id}", "", "Human decision: `PENDING`", ""]
        for row in sorted(rows, key=lambda item: item["slot_id"]):
            body.extend([f"## {row['slot_id']}", "", "```json", json.dumps(row["compiled_case"], indent=2, sort_keys=True), "```", ""])
        path = human / f"pair_cards/{pair_id}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(body), encoding="utf-8")
    for row in unpaired:
        path = human / f"unpaired_cards/{row['slot_id']}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            f"# {row['slot_id']}\n\nHuman decision: `PENDING`\n\n```json\n"
            + json.dumps(row["compiled_case"], indent=2, sort_keys=True) + "\n```\n",
            encoding="utf-8",
        )
    high_risk = [row for row in eligible if row["risk_class"] == "HIGH_RISK"]
    (human / "high_risk_cards").mkdir(parents=True, exist_ok=True)
    write_jsonl(human / "high_risk_cards/high_risk_records.jsonl", high_risk)
    (human / "review_instructions.md").write_text(
        "# FINAL31 Human Review\n\nReview every candidate as a real human. Allowed decisions are "
        "`CONFIRM_PROPOSED`, `CORRECT_AND_CONFIRM`, and `REJECT_AND_REPLACE`. Pair decisions are "
        "atomic. Auditor findings are advisory only. Every current decision is `PENDING`.\n",
        encoding="utf-8",
    )
    (human / "review_index.md").write_text(
        "# FINAL31 Review Index\n\n"
        f"- Eligible replacement records: `{len(eligible)}`\n"
        f"- Eligible pair records: `{sum(len(rows) for rows in by_pair.values())}`\n"
        f"- Eligible unpaired records: `{len(unpaired)}`\n"
        f"- High-risk advisory records: `{len(high_risk)}`\n"
        f"- Final blocker units: `{len(blockers)}`\n"
        "- Human decisions recorded: `0`\n",
        encoding="utf-8",
    )
    execution = json.loads((OUTPUT / "orchestration/replacement_execution_report.json").read_text())
    all_review_rows = []
    for path in sorted((OUTPUT / "attempts").glob("attempt_*/compiler/reviewer_records.jsonl")):
        all_review_rows.extend(load_jsonl(path))
    reviewer_counts = Counter(row.get("reviewer_decision", "INVALID") for row in all_review_rows)
    repair_counts = Counter(row.get("repair_pass_count", 0) for row in all_review_rows)
    auditor_counts = Counter(row["auditor_verdict"] for row in audits.values())
    summary = {
        "eligible_records": len(eligible), "pending": len(eligible),
        "pair_records": sum(len(rows) for rows in by_pair.values()), "unpaired_records": len(unpaired),
        "high_risk_records": len(high_risk), "final_blocker_units": len(blockers),
        "final_blocker_slots": len(blocker_slots), "human_decisions_prefilled": 0,
        "allowed_decisions": ["CONFIRM_PROPOSED", "CORRECT_AND_CONFIRM", "REJECT_AND_REPLACE"],
    }
    write_json(human / "replacement_summary.json", summary)
    registry_summary = json.loads((OUTPUT / "integration/correction_registry_summary.json").read_text())
    job_rows = []
    for path in sorted((OUTPUT / "attempts").glob("attempt_*/orchestration/*_execution_report.json")):
        role = path.stem.removesuffix("_execution_report")
        attempt = path.parts[-3]
        for row in json.loads(path.read_text()).get("jobs", []):
            job_rows.append({"attempt": attempt, "role": role, **row})
    write_json(OUTPUT / "orchestration/job_status_summary.json", {
        "jobs": job_rows,
        "passed": sum(row.get("exit_code") == 0 for row in job_rows),
        "failed": sum(row.get("exit_code") != 0 for row in job_rows),
    })
    write_json(OUTPUT / "source_immutability_report.json", {
        "status": "PASS" if verify_sources() == before else "FAIL",
        "verified_sources": verify_sources(), "source_files_modified": 0,
        "previously_frozen_records_modified": 0, "authority_inputs_modified": 0,
        "long_generation_started": False, "protected_subsystems_modified": 0,
    })
    manifest = {
        "task_id": TASK_ID, "task_status": "FINAL31_HUMAN_REVIEW_READY",
        "authority": {
            "candidate_queue_sha256": sha256(CANDIDATE_QUEUE), "exception_queue_sha256": sha256(EXCEPTION_QUEUE),
            "candidate_decisions": {"CONFIRM_PROPOSED": 19, "CORRECT_AND_CONFIRM": 7, "REJECT_AND_REPLACE": 2, "PENDING": 0},
            "exception_decisions": {"BOUNDED_CORRECTION_AND_CONFIRM": 2, "STRUCTURAL_REJECT_AND_REPLACE": 29},
        },
        "correction_registry": registry_summary,
        "factory": {
            "previous_frozen": 361, "newly_frozen": 28, "case_level_frozen": 389,
            "unresolved_slots_before_factory": 31, "eligible_replacement_records_for_human_review": len(eligible),
            "final_replacement_blockers": len(blockers), "locked": False, "counts_toward_final_480": 0,
        },
        "slot_reconciliation": {
            "atomic_pair_groups": 11, "paired_slots": 22, "unpaired_slots": 9,
            "orphaned_pair_members": 0, "equation": "389 + 31 = 420",
        },
        "replacement": {
            **execution, "reviewer_decisions": dict(reviewer_counts),
            "repair_pass_counts": {str(key): value for key, value in repair_counts.items()},
            "reviewer_added_core_evidence": 0, "auditor_verdicts": dict(auditor_counts),
        },
        "human_review": summary,
        "orchestration": {"authors": 6, "reviewers": 6, "auditors": 3, "compiler": "PASS", "merger": "PASS"},
        "official_locked_core_cases": 60, "substantively_completed_cases": 449,
        "long_generation_started": False, "evaluator_modified": False, "experiments_run": False,
        "results_modified": False, "citations_modified": False, "bibliography_modified": False,
        "manuscript_modified": False, "human_approval_fabricated": False,
        "source_immutability": "PASS",
        "next_real_human_action": (
            "Review every record in final31_replacement_factory/human_review/human_review_queue.jsonl, "
            "return one explicit allowed decision per unpaired slot and one atomic decision per pair, and "
            "separately resolve any FINAL_REPLACEMENT_BLOCKER before Factory lock."
        ),
    }
    write_yaml(OUTPUT / "manifest.yaml", manifest)
    write_json(OUTPUT / "orchestration/final_validation_report.json", {
        "status": "PASS", "slot_partition": "389+31=420",
        "eligible_plus_blocker_slots": len(eligible_slots) + len(blocker_slots),
        "all_human_decisions_pending": all(row["human_decision"] == "PENDING" for row in eligible + blockers),
        "source_immutability": verify_sources() == before, "factory_locked": False,
        "long_generation_started": False, "reviewer_added_core_evidence": 0,
    })
    write_checksums(human)
    write_checksums(OUTPUT)
    if verify_sources() != before:
        raise RuntimeError("protected source changed during finalization")
    print(json.dumps({"status": "FINAL31_HUMAN_REVIEW_READY", "eligible": len(eligible), "blocker_units": len(blockers)}, sort_keys=True))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("init", "run-factory", "run-auditors", "finalize"))
    args = parser.parse_args()
    phases = {
        "init": init_final31, "run-factory": run_final31_factory,
        "run-auditors": run_final31_auditors, "finalize": finalize_final31,
    }
    phases[args.phase]()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
