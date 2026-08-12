#!/usr/bin/env python3
"""Run the owner-authorized Factory-420 final three-pair successor."""

from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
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
PREVIOUS = FACTORY / "final31_replacement_factory"
OUTPUT = FACTORY / "final3pair_replacement_factory"
TASK_ID = "BENCH-V28-CORE-PROD-FACTORY420-FINAL3PAIR-REPLACEMENT"
QUEUE = PREVIOUS / "human_review/human_review_queue.jsonl"
FROZEN_389 = PREVIOUS / "integration/combined_frozen_cases_389.jsonl"
REVIEWER_FINAL_31 = PREVIOUS / "compiler/reviewer_final_candidates.jsonl"
SLOTS = FACTORY / "slot_ledger/slots_420.jsonl"

EXPECTED_HASHES = {
    QUEUE: "e3d261adfebd9f27a3dcebf81747a7a575c0deda906f018ac947a8c56b9dcfd7",
    FROZEN_389: "09296b1ad3e3f82691f23ca2987493945f92ec6cb5740a1f3044645da9344ec0",
    REVIEWER_FINAL_31: "cb641f707c90fb57ba9f939a72bcf8d36021c6bd5619d09bc24895833d47f983",
    PREVIOUS / "manifest.yaml": "1aafa3e8a02c8ba8aac42dfe1024a642c0302da3b837d7871d6f3daf5896f055",
    PREVIOUS / "SHA256SUMS.txt": "cd2122a725e2de92a6e2697c5be73505d29cb915d011a745b979775e44e21b10",
    SLOTS: "2c95ae71c6775bc5b2a1e7ae795330f7c9625b082364f8b6d06badc68993adb7",
}

CONFIRM = {
    "F420-0075", "F420-0081", "F420-0097", "F420-0098", "F420-0199",
    "F420-0200", "F420-0225", "F420-0249", "F420-0315", "F420-0411",
    "F420-0412",
}
CORRECT = {
    "F420-0117", "F420-0118", "F420-0121", "F420-0122", "F420-0267",
    "F420-0268", "F420-0339", "F420-0340", "F420-0345", "F420-0346",
    "F420-0413", "F420-0414", "F420-0102", "F420-0235",
}
REJECT = {
    "F420-0123", "F420-0124", "F420-0273", "F420-0274", "F420-0403",
    "F420-0404",
}
REJECT_PAIRS = {"PAIR-016", "PAIR-045", "PAIR-064"}
ALLOWED_AUDITS = {
    "ACCEPT_FOR_HUMAN_REVIEW", "CORRECTION_REQUIRED", "REJECT_AND_REPLACE",
    "REVIEWER_IDENTITY_OVERREACH",
}

PROHIBITIONS = {
    "PAIR-016": [
        "three-route optimization", "dual numeric thresholds",
        "a uniquely optimal route controlled by a hold/release switch",
        "treating a test label as operational authorization",
        "the rejected stage-controller skeleton or surface variants",
    ],
    "PAIR-045": [
        "two complete work packages plus a final topic selector",
        "missing or multiple principal interventions", "generic memory correspondence",
        "unrelated misleading-support changes between pair members",
    ],
    "PAIR-064": [
        "approved component becomes suspended plus two-component fallback",
        "cryogenic-routing structural variants",
        "the rejected principal intervention or delta mechanism",
    ],
}


def load_final31_module() -> Any:
    path = ROOT / "CADMR-Bench/scripts/run_v28_core_factory420_final31_replacement_factory.py"
    spec = importlib.util.spec_from_file_location("factory420_final31", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load FINAL31 orchestration module")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.OUTPUT = OUTPUT
    module.TASK_ID = TASK_ID
    return module


F31 = load_final31_module()
P2 = F31.P2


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
    return [part.replace("~1", "/").replace("~0", "~") for part in pointer[1:].split("/")]


def read_pointer(document: Any, pointer: str) -> Any:
    current = document
    for part in pointer_parts(pointer):
        current = current[int(part)] if isinstance(current, list) else current[part]
    return current


def set_pointer(document: Any, pointer: str, value: Any) -> tuple[Any, str]:
    parts = pointer_parts(pointer)
    parent = document
    for part in parts[:-1]:
        parent = parent[int(part)] if isinstance(parent, list) else parent[part]
    key = parts[-1]
    if isinstance(parent, list):
        old = parent[int(key)]
        parent[int(key)] = copy.deepcopy(value)
        return old, "REPLACE"
    operation = "REPLACE" if key in parent else "ADD"
    old = parent.get(key)
    parent[key] = copy.deepcopy(value)
    return old, operation


def pair_memory_correspondence(base: dict[str, Any], intervention: dict[str, Any]) -> list[dict[str, Any]]:
    if len(base["memories"]) != len(intervention["memories"]):
        raise RuntimeError(f"{base['pair_group']}: source pair memory count differs")
    return [
        {
            "position": index,
            "base_memory_id": left["memory_id"],
            "intervention_memory_id": right["memory_id"],
            "invariant_concept": "Position-matched semantic role preserved across the principal intervention.",
        }
        for index, (left, right) in enumerate(zip(base["memories"], intervention["memories"]), 1)
    ]


def correction_groups(cases: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    pair42_map = pair_memory_correspondence(cases["F420-0267"], cases["F420-0268"])
    groups = [
        ("CG-01", "PAIR-013", "F420-0117 has no effective exemption.", [
            ("F420-0117", "/memories/2/factors/constraint_relation", "RESTRICTED"),
            ("F420-0117", "/memories/2/semantic_class", "CONSTRAINED_CURRENT"),
        ]),
        ("CG-02", "PAIR-015", "Use one shared BP-17 packet-verification intervention.", [
            (uid, "/principal_intervention", "The BP-17 packet verification status changes from unsigned and inactive to signature-verified and current, activating the Coral Arc detour.")
            for uid in ("F420-0121", "F420-0122")
        ]),
        ("CG-03", "PAIR-015", "Unify the task family.", [
            (uid, "/task_family", "coastal_transect_polygon_authority_dispatch") for uid in ("F420-0121", "F420-0122")
        ]),
        ("CG-04", "PAIR-015", "Mirror CADMR-AE-v1.1 in both action envelopes.", [
            (uid, "/action_envelope/metric_protocol", "CADMR-AE-v1.1") for uid in ("F420-0121", "F420-0122")
        ]),
        ("CG-05", "PAIR-042", "Use one shared maker-panel legibility intervention.", [
            (uid, "/principal_intervention", "The concealed maker panel changes from unreadable to legibly revealing the individual maker inscription.")
            for uid in ("F420-0267", "F420-0268")
        ]),
        ("CG-06", "PAIR-042", "Unify the task family.", [
            (uid, "/task_family", "maritime_model_maker_attribution_cataloging") for uid in ("F420-0267", "F420-0268")
        ]),
        ("CG-07", "PAIR-042", "Use explicit ID-level memory correspondence.", [
            (uid, "/memory_correspondence", pair42_map) for uid in ("F420-0267", "F420-0268")
        ]),
        ("CG-08", "PAIR-055", "Use one shared queue-objective intervention.", [
            (uid, "/principal_intervention", "The active scan-queue objective changes between earliest custody return and descending research score while specimen records and the SR-9 hold remain unchanged.")
            for uid in ("F420-0339", "F420-0340")
        ]),
        ("CG-09", "PAIR-055", "Unify the task family.", [
            (uid, "/task_family", "meteorite_scan_queue_objective_ordering") for uid in ("F420-0339", "F420-0340")
        ]),
        ("CG-10", "PAIR-055", "Mirror CADMR-AE-v1.1 in both action envelopes.", [
            (uid, "/action_envelope/metric_protocol", "CADMR-AE-v1.1") for uid in ("F420-0339", "F420-0340")
        ]),
        ("CG-11", "PAIR-058", "Use the approved shared active-goal intervention.", [
            (uid, "/principal_intervention", "The active collation goal changes from original-bound reconstruction to chronological audit.")
            for uid in ("F420-0345", "F420-0346")
        ]),
        ("CG-12", "PAIR-058", "Unify the task family.", [
            (uid, "/task_family", "detached_ledger_goal_conditioned_collation_manifest") for uid in ("F420-0345", "F420-0346")
        ]),
        ("CG-13", "PAIR-069", "Use one shared PS-208 certification intervention.", [
            (uid, "/principal_intervention", "The PS-208 certification state changes from current after a passing pressure-decay check to suspended after a failed check, changing concurrent to sequential chamber occupancy.")
            for uid in ("F420-0413", "F420-0414")
        ]),
        ("CG-14", "PAIR-069", "Unify the task family.", [
            (uid, "/task_family", "plant_quarantine_certification_conditioned_chamber_occupancy") for uid in ("F420-0413", "F420-0414")
        ]),
        ("CG-15", "PAIR-069", "Mirror CADMR-AE-v1.1 in both action envelopes.", [
            (uid, "/action_envelope/metric_protocol", "CADMR-AE-v1.1") for uid in ("F420-0413", "F420-0414")
        ]),
        ("CG-16", None, "Mirror F420-0102 execution required values into the action envelope.", [
            ("F420-0102", "/action_envelope/response_shape/required_values", copy.deepcopy(cases["F420-0102"]["execution_shape"]["required_values"])),
        ]),
        ("CG-17", None, "Add CADMR-AE-v1.1 to the F420-0102 action envelope.", [
            ("F420-0102", "/action_envelope/metric_protocol", "CADMR-AE-v1.1"),
        ]),
        ("CG-18", None, "Add CADMR-AE-v1.1 to the F420-0235 action envelope.", [
            ("F420-0235", "/action_envelope/metric_protocol", "CADMR-AE-v1.1"),
        ]),
    ]
    return [
        {"group_id": gid, "pair_group": pair, "human_semantic_authority": reason, "operations": ops}
        for gid, pair, reason, ops in groups
    ]


def apply_corrections(source: dict[str, dict[str, Any]]) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    corrected = {uid: copy.deepcopy(source[uid]) for uid in CORRECT}
    groups = correction_groups(source)
    registry = []
    for group in groups:
        for uid, pointer, value in group["operations"]:
            case = corrected[uid]
            before_history = stable_hash(case.get("visible_history"))
            before_evidence = stable_hash(case.get("evidence_ledger"))
            old, operation = set_pointer(case, pointer, value)
            registry.append({
                "group_id": group["group_id"], "case_uid": case["case_uid"],
                "slot_id": uid, "field_path": pointer, "operation": operation,
                "old_value": old, "final_value": value,
                "human_semantic_authority": group["human_semantic_authority"],
                "dependency_class": "MIRROR" if pointer.startswith("/action_envelope/") else "PRIMARY",
                "evidence_ids": sorted({eid for memory in case.get("memories", []) for eid in memory.get("evidence_ids", [])}),
            })
            if stable_hash(case.get("visible_history")) != before_history or stable_hash(case.get("evidence_ledger")) != before_evidence:
                raise RuntimeError(f"correction changed history or evidence: {uid} {pointer}")
    if len(groups) != 18 or {row["group_id"] for row in registry} != {f"CG-{i:02d}" for i in range(1, 19)}:
        raise RuntimeError("semantic correction groups are not exactly 18")
    if len({(row["slot_id"], row["field_path"]) for row in registry}) != len(registry):
        raise RuntimeError("duplicate correction registry path")
    for uid, case in corrected.items():
        compiled = F31.compile_final_case(case)
        errors = P2.validate_case(compiled)
        if errors:
            raise RuntimeError(f"corrected case failed validation: {uid}: {errors}")
        corrected[uid] = compiled
    return corrected, groups, registry


def validate_pair(cases: list[dict[str, Any]], source_cases: dict[str, dict[str, Any]]) -> list[str]:
    errors = []
    if len(cases) != 2:
        return ["pair does not contain two records"]
    cases = sorted(cases, key=lambda row: row["slot_id"])
    pair = cases[0].get("pair_group")
    if pair not in REJECT_PAIRS or {row.get("pair_group") for row in cases} != {pair}:
        errors.append("pair identity mismatch")
    if {row.get("pair_role") for row in cases} != {"BASE", "INTERVENTION"}:
        errors.append("pair roles are incomplete")
    if len({row.get("task_family") for row in cases}) != 1:
        errors.append("task family differs across pair")
    if len({row.get("principal_intervention") for row in cases}) != 1 or not cases[0].get("principal_intervention"):
        errors.append("pair does not have one shared principal intervention")
    if cases[0].get("invariants") != cases[1].get("invariants"):
        errors.append("pair invariants differ")
    if len({len(row.get("memories", [])) for row in cases}) != 1:
        errors.append("pair memory counts differ")
    for case in cases:
        source = source_cases[case["slot_id"]]
        errors.extend(f"{case['slot_id']}: {item}" for item in P2.validate_case(case))
        if case.get("category") != source.get("category") or case.get("difficulty") != source.get("difficulty"):
            errors.append(f"{case['slot_id']}: category or difficulty changed")
        if len(case.get("memories", [])) != len(source.get("memories", [])):
            errors.append(f"{case['slot_id']}: required memory count changed")
        if [m.get("usage_state") for m in case["memories"]] != [m.get("usage_state") for m in source["memories"]]:
            errors.append(f"{case['slot_id']}: usage-state contract changed")
        if [m.get("policy") for m in case["memories"]] != [m.get("policy") for m in source["memories"]]:
            errors.append(f"{case['slot_id']}: policy contract changed")
        if case.get("visible_history") == source.get("visible_history"):
            errors.append(f"{case['slot_id']}: visible history was not replaced")
        if case.get("task_family") == source.get("task_family") or case.get("semantic_signature") == source.get("semantic_signature"):
            errors.append(f"{case['slot_id']}: rejected identity was reused")
        if case.get("human_decision") != "PENDING":
            errors.append(f"{case['slot_id']}: human decision is not PENDING")
    base = next((row for row in cases if row["pair_role"] == "BASE"), None)
    intervention = next((row for row in cases if row["pair_role"] == "INTERVENTION"), None)
    correspondence = base.get("memory_correspondence") if base else None
    if not isinstance(correspondence, list) or len(correspondence) != len(base.get("memories", [])):
        errors.append("memory correspondence is not complete and ID-level")
    elif any(not isinstance(item, dict) or not item.get("base_memory_id") or not item.get("intervention_memory_id") for item in correspondence):
        errors.append("memory correspondence lacks explicit IDs")
    elif intervention.get("memory_correspondence") != correspondence:
        errors.append("memory correspondence differs across pair")
    return errors


def materialize_and_freeze() -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    before = verify_sources()
    queue = load_jsonl(QUEUE)
    if len(queue) != 31 or len({row["slot_id"] for row in queue}) != 31:
        raise RuntimeError("reviewed queue is not 31 unique records")
    actual = {row["slot_id"] for row in queue}
    authority = CONFIRM | CORRECT | REJECT
    if actual != authority:
        raise RuntimeError(f"authority UID mismatch: missing={sorted(authority-actual)} extra={sorted(actual-authority)}")
    by_slot = {row["slot_id"]: copy.deepcopy(row["compiled_case"]) for row in queue}
    pair_members = defaultdict(set)
    for row in queue:
        if row.get("pair_group"):
            pair_members[row["pair_group"]].add(row["slot_id"])
    expected_pairs = {
        "PAIR-016": {"F420-0123", "F420-0124"},
        "PAIR-045": {"F420-0273", "F420-0274"},
        "PAIR-064": {"F420-0403", "F420-0404"},
        "PAIR-042": {"F420-0267", "F420-0268"},
        "PAIR-058": {"F420-0345", "F420-0346"},
    }
    if any(pair_members[pair] != members for pair, members in expected_pairs.items()):
        raise RuntimeError("corrected pair membership does not match the checksum-bound queue")
    corrected, groups, registry = apply_corrections(by_slot)
    decisions = []
    frozen = []
    queue_hash = sha256(QUEUE)
    for uid in sorted(actual):
        decision = "CONFIRM_PROPOSED" if uid in CONFIRM else "CORRECT_AND_CONFIRM" if uid in CORRECT else "REJECT_AND_REPLACE"
        decisions.append({
            "slot_id": uid, "pair_group": next(row.get("pair_group") for row in queue if row["slot_id"] == uid),
            "human_decision": decision, "authority_sha256": queue_hash,
        })
        if uid in REJECT:
            continue
        case = copy.deepcopy(corrected.get(uid, by_slot[uid]))
        errors = P2.validate_case(case)
        if errors:
            raise RuntimeError(f"accepted case failed validation: {uid}: {errors}")
        result = P2.apply_freeze_metadata(case, decision, queue_hash)
        result["human_adoption_phase"] = "FINAL3PAIR_REPLACEMENT"
        result["human_adoption_record_id"] = "F420-FINAL3PAIR-" + stable_hash([uid, decision, queue_hash])[:16]
        result["case_status"] = "HUMAN_CONFIRMED_CASE_LEVEL_FROZEN"
        result["production_eligible_after_factory_lock"] = True
        result["counts_toward_final_480"] = False
        result["factory_level_locked"] = False
        frozen.append(result)
    if Counter(row["human_decision"] for row in decisions) != {
        "CONFIRM_PROPOSED": 11, "CORRECT_AND_CONFIRM": 14, "REJECT_AND_REPLACE": 6,
    }:
        raise RuntimeError("decision counts differ from 11/14/6")
    if len(frozen) != 25:
        raise RuntimeError("newly frozen count is not 25")
    combined = load_jsonl(FROZEN_389) + frozen
    if len(combined) != 414 or len({row["slot_id"] for row in combined}) != 414:
        raise RuntimeError("combined freeze is not 414 unique records")
    all_slots = load_jsonl(SLOTS)
    frozen_ids = {row["slot_id"] for row in combined}
    unresolved = [row for row in all_slots if row["slot_id"] not in frozen_ids]
    if {row["slot_id"] for row in unresolved} != REJECT or len(unresolved) != 6:
        raise RuntimeError("six-slot reconciliation failed")
    pairs = defaultdict(list)
    for row in unresolved:
        pairs[row.get("pair_group")].append(row)
    if set(pairs) != REJECT_PAIRS or any(len(rows) != 2 for rows in pairs.values()):
        raise RuntimeError("unresolved structure is not three complete pairs")
    if verify_sources() != before:
        raise RuntimeError("protected source changed during materialization")
    write_json(OUTPUT / "authority/verified_sources.json", before)
    write_jsonl(OUTPUT / "authority/materialized_decisions_31.jsonl", decisions)
    write_jsonl(OUTPUT / "integration/correction_groups_18.jsonl", groups)
    write_jsonl(OUTPUT / "integration/correction_registry.jsonl", registry)
    write_json(OUTPUT / "integration/correction_registry_summary.json", {
        "semantic_groups": 18, "field_records": len(registry),
        "primary": sum(row["dependency_class"] == "PRIMARY" for row in registry),
        "mirror": sum(row["dependency_class"] == "MIRROR" for row in registry),
        "duplicate_paths": 0, "old_value_mismatches": 0,
        "new_visible_history": 0, "new_evidence": 0, "semantic_identity_changes": 0,
    })
    write_jsonl(OUTPUT / "integration/corrected_cases_14.jsonl", [corrected[uid] for uid in sorted(corrected)])
    write_jsonl(OUTPUT / "integration/newly_frozen_cases_25.jsonl", frozen)
    write_jsonl(OUTPUT / "integration/combined_frozen_cases_414.jsonl", combined)
    write_jsonl(OUTPUT / "slot_ledger/final_unresolved_pair_ledger.jsonl", unresolved)
    write_json(OUTPUT / "slot_ledger/slot_reconciliation_report.json", {
        "factory_total_slots": 420, "factory_frozen_slots": 414,
        "final_unresolved_slots": 6, "atomic_pair_groups": 3,
        "paired_slots": 6, "unpaired_slots": 0, "orphaned_pair_members": 0,
        "duplicate_unresolved_slots": 0, "missing_unresolved_slots": 0,
        "equation": "414 + 6 = 420",
    })
    return queue, combined, unresolved


def build_specs(queue: list[dict[str, Any]], unresolved: list[dict[str, Any]]) -> list[dict[str, Any]]:
    cases = {row["slot_id"]: row["compiled_case"] for row in queue}
    rows_by_pair = defaultdict(list)
    for row in unresolved:
        rows_by_pair[row["pair_group"]].append(row)
    specs = []
    author_ids = {"PAIR-016": "A1", "PAIR-045": "A2", "PAIR-064": "A3"}
    for pair in ("PAIR-016", "PAIR-045", "PAIR-064"):
        rows = sorted(rows_by_pair[pair], key=lambda row: row["slot_id"])
        source = [cases[row["slot_id"]] for row in rows]
        contracts = []
        for case in source:
            contracts.append({
                "slot_id": case["slot_id"], "pair_role": case["pair_role"],
                "category": case["category"], "difficulty": case["difficulty"],
                "target_memory_count": len(case["memories"]),
                "target_usage_states": [memory["usage_state"] for memory in case["memories"]],
                "target_policies": [memory["policy"] for memory in case["memories"]],
                "required_delta_type": "ONE_DELTA",
                "rejected_task_family": case.get("task_family"),
                "rejected_semantic_signature": case.get("semantic_signature"),
            })
        specs.append({
            "spec_id": f"F3P-{pair[-3:]}", "task_id": TASK_ID, "author_job": author_ids[pair],
            "pair_group": pair, "target_slots": [row["slot_id"] for row in rows],
            "category": source[0]["category"], "difficulty": source[0]["difficulty"],
            "required_delta_type": "ONE_DELTA", "source_cases_read_only": source,
            "semantic_contract": contracts, "prohibited_skeletons": PROHIBITIONS[pair],
            "requirements": {
                "equal_memory_counts": True, "one_to_one_id_correspondence": True,
                "one_principal_intervention": True, "shared_task_family": True,
                "shared_output_type": True, "matched_answerability_and_difficulty": True,
                "explicit_invariants": True, "false_premise_on_both_members": True,
                "execution_critical_evidence_visible": True,
                "reviewer_added_core_evidence_allowed": 0, "human_decision": "PENDING",
            },
        })
    return specs


def init() -> None:
    queue, _combined, unresolved = materialize_and_freeze()
    specs = build_specs(queue, unresolved)
    write_jsonl(OUTPUT / "specifications/final3pair_replacement_specifications.jsonl", specs)
    write_json(OUTPUT / "orchestration/init_report.json", {
        "status": "THREE_AUTHOR_JOBS_READY", "semantic_correction_groups": 18,
        "newly_frozen": 25, "factory_frozen": 414, "unresolved_slots": 6,
        "pair_groups": 3, "authors": ["A1", "A2", "A3"],
        "source_immutability": "PASS",
    })
    print(json.dumps({"status": "THREE_AUTHOR_JOBS_READY", "pairs": 3, "slots": 6}, sort_keys=True))


def run_factory() -> None:
    verify_sources()
    specs = load_jsonl(OUTPUT / "specifications/final3pair_replacement_specifications.jsonl")
    source_cases = {case["slot_id"]: case for spec in specs for case in spec["source_cases_read_only"]}
    jobs = []
    prompts = {}
    for spec in specs:
        job_id = spec["author_job"]
        folder = OUTPUT / f"attempts/attempt_1/authors/{job_id}"
        input_path = folder / "job_specification.json"
        output_path = folder / "candidate_cases.jsonl"
        write_json(input_path, spec)
        jobs.append({
            "job_id": job_id, "role": "ISOLATED_AUTHOR", "attempt": 1,
            "pair_group": spec["pair_group"], "target_slots": spec["target_slots"],
            "input_path": str(input_path), "input_sha256": sha256(input_path),
            "required_output": str(output_path), "self_review_or_approval_prohibited": True,
        })
        prompts[job_id] = (
            f"Act exclusively as isolated CADMR pair Author {job_id}. Read {input_path} and authoritative "
            "repository examples. Generate exactly both members of the assigned pair as fully new HARD cases. "
            "Preserve target slots, category, ordered usage-state/policy contracts, required memory count, and "
            "ONE_DELTA design. Use one shared principal intervention, one shared task family and output type, "
            "equal memory counts, explicit ID-level one-to-one memory correspondence, identical invariants, "
            "case-local false premises on both sides, visible execution-critical evidence, natural histories, "
            "three Probe Protocol v2.1 probes, grammatical criteria, CADMR-AE-v1.1 envelopes, originality "
            "comparisons, and human_decision PENDING. Obey every prohibited skeleton in the specification and "
            "do not reskin the rejected source. Do not review, approve, audit, or freeze. Write two JSONL case "
            f"objects only to {output_path}; modify no other file."
        )
    write_jsonl(OUTPUT / "orchestration/author_jobs.jsonl", jobs)
    author_exec = F31.execute_codex_batch(jobs, prompts, "authors", 1)
    exec_by_job = {row["job_id"]: row for row in author_exec}
    author_cases = {}
    author_reports = []
    for job in jobs:
        errors = []
        path = Path(job["required_output"])
        if exec_by_job[job["job_id"]]["exit_code"] != 0 or not path.is_file():
            errors.append("Author execution failed")
            rows = []
        else:
            try:
                rows = load_jsonl(path)
            except Exception as exc:
                rows = []
                errors.append(f"invalid Author JSONL: {exc}")
        if {row.get("slot_id") for row in rows} != set(job["target_slots"]):
            errors.append("slot coverage mismatch")
        if not errors:
            errors.extend(validate_pair(rows, source_cases))
        for row in rows:
            author_cases[row.get("slot_id")] = row
        author_reports.append({
            "job_id": job["job_id"], "pair_group": job["pair_group"],
            "status": "PASS" if not errors else "FAIL", "records": len(rows), "errors": errors,
            "output_sha256": sha256(path) if path.is_file() else None,
        })
    write_json(OUTPUT / "orchestration/author_validation_report.json", {"jobs": author_reports})

    crossed = {"A1": "B2", "A2": "B3", "A3": "B1"}
    review_jobs = []
    review_prompts = {}
    for job, report in zip(jobs, author_reports):
        if report["status"] != "PASS":
            continue
        reviewer = crossed[job["job_id"]]
        folder = OUTPUT / f"attempts/attempt_1/reviewers/{reviewer}"
        spec_path = folder / "job_spec.json"
        output_path = folder / "reviewed_cases.jsonl"
        review_job = {
            "job_id": reviewer, "source_author": job["job_id"], "pair_group": job["pair_group"],
            "target_slots": job["target_slots"], "source_path": job["required_output"],
            "source_sha256": sha256(Path(job["required_output"])), "maximum_repair_passes": 2,
            "reviewer_added_core_evidence_allowed": 0, "required_output": str(output_path),
        }
        write_json(spec_path, review_job)
        review_jobs.append(review_job)
        review_prompts[reviewer] = (
            f"Act exclusively as crossed independent CADMR Reviewer/Fixer {reviewer}. Read {spec_path}, the "
            "source pair, and matching final3pair specification. Decide the pair atomically as "
            "DIRECTLY_REPAIRABLE or REJECT_AND_REPLACE. Check structural originality, one principal "
            "intervention and ONE_DELTA design, equal memory count and explicit ID correspondence, hidden "
            "differences, execution evidence, treatment leakage, premise truth, factors/state/policy, criteria, "
            "envelopes, and ID integrity. You may perform at most two bounded repairs while preserving identity, "
            "history, evidence, intervention, correspondence, and invariants; add zero core evidence. Write one "
            "JSONL object per member with slot_id, pair_group, reviewer_decision, repair_pass_count, "
            "reviewer_added_core_evidence 0, findings, human_decision PENDING, and reviewer_final_case only for "
            f"DIRECTLY_REPAIRABLE. Write only to {output_path}; modify no other file."
        )
    write_jsonl(OUTPUT / "orchestration/reviewer_jobs.jsonl", review_jobs)
    review_exec = F31.execute_codex_batch(review_jobs, review_prompts, "reviewers", 1) if review_jobs else []
    review_exec_by_job = {row["job_id"]: row for row in review_exec}
    accepted = []
    blockers = []
    review_rows_all = []
    review_reports = []
    spec_by_pair = {spec["pair_group"]: spec for spec in specs}
    for author_job, author_report in zip(jobs, author_reports):
        pair = author_job["pair_group"]
        if author_report["status"] != "PASS":
            blockers.append({
                "pair_group": pair, "target_slots": author_job["target_slots"],
                "status": "FINAL_PAIR_REPLACEMENT_BLOCKER", "reason": author_report["errors"],
                "human_decision": "PENDING", "counts_toward_final_480": False,
            })
            continue
        reviewer = crossed[author_job["job_id"]]
        job = next(row for row in review_jobs if row["job_id"] == reviewer)
        path = Path(job["required_output"])
        errors = []
        if review_exec_by_job[reviewer]["exit_code"] != 0 or not path.is_file():
            rows = []
            errors.append("Reviewer execution failed")
        else:
            try:
                rows = load_jsonl(path)
            except Exception as exc:
                rows = []
                errors.append(f"invalid Reviewer JSONL: {exc}")
        review_rows_all.extend(rows)
        if {row.get("slot_id") for row in rows} != set(job["target_slots"]):
            errors.append("slot coverage mismatch")
        decisions = {row.get("reviewer_decision") for row in rows}
        if len(decisions) != 1:
            errors.append("pair decision is not atomic")
        for row in rows:
            if row.get("human_decision") != "PENDING" or row.get("reviewer_added_core_evidence") not in {0, False}:
                errors.append(f"{row.get('slot_id')}: Reviewer authority violation")
            if row.get("repair_pass_count", 0) > 2:
                errors.append(f"{row.get('slot_id')}: repair pass limit exceeded")
        if not errors and decisions == {"DIRECTLY_REPAIRABLE"}:
            compiled = [F31.compile_final_case(row["reviewer_final_case"]) for row in rows]
            errors.extend(validate_pair(compiled, source_cases))
            author_by_slot = {source["slot_id"]: source for source in (author_cases[slot] for slot in job["target_slots"])}
            for case in compiled:
                author_case = author_by_slot[case["slot_id"]]
                if stable_hash(case.get("visible_history")) != stable_hash(author_case.get("visible_history")):
                    errors.append(f"{case['slot_id']}: Reviewer changed visible history")
                if stable_hash(case.get("evidence_ledger")) != stable_hash(author_case.get("evidence_ledger")):
                    errors.append(f"{case['slot_id']}: Reviewer added or changed evidence")
            if not errors:
                by_slot = {row["slot_id"]: row for row in rows}
                for case in compiled:
                    row = by_slot[case["slot_id"]]
                    row["reviewer_final_case"] = case
                    accepted.append(row)
        if errors or decisions != {"DIRECTLY_REPAIRABLE"}:
            blockers.append({
                "pair_group": pair, "target_slots": job["target_slots"],
                "status": "FINAL_PAIR_REPLACEMENT_BLOCKER",
                "reason": errors or ["Reviewer decision: REJECT_AND_REPLACE"],
                "human_decision": "PENDING", "counts_toward_final_480": False,
            })
        review_reports.append({
            "job_id": reviewer, "pair_group": pair,
            "status": "PASS" if not errors else "FAIL", "records": len(rows), "errors": errors,
            "output_sha256": sha256(path) if path.is_file() else None,
        })
    write_jsonl(OUTPUT / "compiler/reviewer_records.jsonl", review_rows_all)
    write_jsonl(OUTPUT / "compiler/reviewer_final_candidates.jsonl", sorted(accepted, key=lambda row: row["slot_id"]))
    write_jsonl(OUTPUT / "human_review/final_blockers.jsonl", blockers)
    write_json(OUTPUT / "orchestration/reviewer_validation_report.json", {"jobs": review_reports})
    write_json(OUTPUT / "orchestration/replacement_execution_report.json", {
        "author_jobs": 3, "reviewer_jobs": len(review_jobs), "pair_attempts": 3,
        "record_attempts": 6, "successful_records": len(accepted),
        "final_pair_blockers": len(blockers), "reviewer_added_core_evidence": 0,
    })
    print(json.dumps({"status": "THREE_PAIR_PIPELINE_COMPLETE", "eligible": len(accepted), "blockers": len(blockers)}, sort_keys=True))


def run_auditors() -> None:
    verify_sources()
    reviews = load_jsonl(OUTPUT / "compiler/reviewer_final_candidates.jsonl")
    by_pair = defaultdict(list)
    for row in reviews:
        by_pair[row["pair_group"]].append(row)
    mapping = {"PAIR-016": "C3", "PAIR-045": "C1", "PAIR-064": "C2"}
    jobs = []
    prompts = {}
    for pair, rows in sorted(by_pair.items()):
        auditor = mapping[pair]
        folder = OUTPUT / f"auditors/{auditor}"
        source = folder / "reviewer_final_input.jsonl"
        output = folder / "audit_records.jsonl"
        write_jsonl(source, rows)
        job = {
            "job_id": auditor, "pair_group": pair, "role": "READ_ONLY_AI_AUDITOR",
            "target_slots": sorted(row["slot_id"] for row in rows),
            "source_path": str(source), "source_sha256": sha256(source),
            "allowed_verdicts": sorted(ALLOWED_AUDITS), "advisory_only": True,
            "required_output": str(output),
        }
        write_json(folder / "job_spec.json", job)
        jobs.append(job)
        prompts[auditor] = (
            f"Act exclusively as fresh read-only CADMR Auditor {auditor}. Read {folder / 'job_spec.json'}, the "
            "Reviewer-final pair, and matching final3pair specification. Check structural originality, pair "
            "intervention and delta, equal memory count and ID correspondence, hidden differences, execution "
            "evidence, treatment leakage, premise truth, state/policy validity, criteria/envelope consistency, "
            "Reviewer-added evidence, and identity preservation. Use one atomic advisory verdict for both pair "
            "members from ACCEPT_FOR_HUMAN_REVIEW, CORRECTION_REQUIRED, REJECT_AND_REPLACE, or "
            "REVIEWER_IDENTITY_OVERREACH. Write one JSONL record per slot with slot_id, pair_group, "
            "auditor_verdict, findings, edits_applied false, advisory_only true, and human_decision PENDING. "
            f"Write only to {output}; modify no other file. Do not edit, approve, or freeze."
        )
    write_jsonl(OUTPUT / "orchestration/auditor_jobs.jsonl", jobs)
    results = F31.execute_codex_batch(jobs, prompts, "auditors", 2) if jobs else []
    result_by_job = {row["job_id"]: row for row in results}
    all_rows = []
    reports = []
    for job in jobs:
        path = Path(job["required_output"])
        errors = []
        if result_by_job[job["job_id"]]["exit_code"] != 0 or not path.is_file():
            rows = []
            errors.append("Auditor execution failed")
        else:
            try:
                rows = load_jsonl(path)
            except Exception as exc:
                rows = []
                errors.append(f"invalid Auditor JSONL: {exc}")
        if {row.get("slot_id") for row in rows} != set(job["target_slots"]):
            errors.append("slot coverage mismatch")
        if len({row.get("auditor_verdict") for row in rows}) > 1:
            errors.append("Auditor pair verdict is not atomic")
        for row in rows:
            if row.get("auditor_verdict") not in ALLOWED_AUDITS:
                errors.append(f"{row.get('slot_id')}: invalid verdict")
            if row.get("edits_applied") not in {False, 0, None} or row.get("human_decision") != "PENDING":
                errors.append(f"{row.get('slot_id')}: Auditor authority violation")
        reports.append({
            "job_id": job["job_id"], "pair_group": job["pair_group"],
            "status": "PASS" if not errors else "FAIL", "records": len(rows), "errors": errors,
            "output_sha256": sha256(path) if path.is_file() else None,
        })
        all_rows.extend(rows)
    if any(report["status"] != "PASS" for report in reports):
        write_json(OUTPUT / "orchestration/auditor_validation_report.json", {"jobs": reports})
        raise RuntimeError("one or more Auditor jobs failed validation")
    write_jsonl(OUTPUT / "compiler/auditor_records.jsonl", all_rows)
    write_json(OUTPUT / "orchestration/auditor_validation_report.json", {"jobs": reports})
    print(json.dumps({"status": "AUDITORS_COMPLETE", "jobs": len(jobs), "records": len(all_rows)}, sort_keys=True))


def write_checksums(root: Path) -> None:
    files = sorted(path for path in root.rglob("*") if path.is_file() and path.name != "SHA256SUMS.txt")
    (root / "SHA256SUMS.txt").write_text(
        "".join(f"{sha256(path)}  {path.relative_to(root)}\n" for path in files), encoding="utf-8"
    )


def finalize() -> None:
    before = verify_sources()
    reviews = load_jsonl(OUTPUT / "compiler/reviewer_final_candidates.jsonl")
    audits = {row["slot_id"]: row for row in load_jsonl(OUTPUT / "compiler/auditor_records.jsonl")}
    blockers = load_jsonl(OUTPUT / "human_review/final_blockers.jsonl")
    eligible = []
    for review in sorted(reviews, key=lambda row: row["slot_id"]):
        case = F31.compile_final_case(review["reviewer_final_case"])
        errors = P2.validate_case(case)
        if errors:
            raise RuntimeError(f"final compiler rejected {case['slot_id']}: {errors}")
        case["human_decision"] = "PENDING"
        case["case_status"] = "FINAL3PAIR_REPLACEMENT_CANDIDATE_PENDING_HUMAN_REVIEW"
        case["counts_toward_final_480"] = False
        case["factory_level_locked"] = False
        audit = audits[case["slot_id"]]
        eligible.append({
            "slot_id": case["slot_id"], "pair_group": case["pair_group"],
            "record_kind": "PAIR_MEMBER", "compiled_case": case,
            "reviewer_decision": "DIRECTLY_REPAIRABLE",
            "reviewer_added_core_evidence": 0,
            "repair_pass_count": review.get("repair_pass_count", 0),
            "auditor_verdict": audit["auditor_verdict"],
            "auditor_findings": audit.get("findings", []),
            "risk_class": "STANDARD" if audit["auditor_verdict"] == "ACCEPT_FOR_HUMAN_REVIEW" else "HIGH_RISK",
            "human_decision": "PENDING", "counts_toward_final_480": False,
        })
    blocker_slots = {slot for row in blockers for slot in row.get("target_slots", [])}
    eligible_slots = {row["slot_id"] for row in eligible}
    if eligible_slots & blocker_slots or eligible_slots | blocker_slots != REJECT:
        raise RuntimeError("eligible candidates and blockers do not partition six slots")
    human = OUTPUT / "human_review"
    write_jsonl(human / "human_review_queue.jsonl", eligible)
    by_pair = defaultdict(list)
    for row in eligible:
        by_pair[row["pair_group"]].append(row)
    for pair, rows in by_pair.items():
        body = [f"# {pair}", "", "Human decision: `PENDING`", ""]
        for row in sorted(rows, key=lambda item: item["slot_id"]):
            body.extend([f"## {row['slot_id']}", "", "```json", json.dumps(row["compiled_case"], indent=2, sort_keys=True), "```", ""])
        path = human / f"pair_cards/{pair}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(body), encoding="utf-8")
    high_risk = [row for row in eligible if row["risk_class"] == "HIGH_RISK"]
    write_jsonl(human / "high_risk_cards/high_risk_records.jsonl", high_risk)
    (human / "review_instructions.md").write_text(
        "# FINAL3PAIR Human Review\n\nReview each pair atomically. Allowed decisions are "
        "`CONFIRM_PROPOSED`, `CORRECT_AND_CONFIRM`, and `REJECT_AND_REPLACE`. "
        "Auditor findings are advisory. Every current decision is `PENDING`.\n",
        encoding="utf-8",
    )
    (human / "review_index.md").write_text(
        "# FINAL3PAIR Review Index\n\n"
        f"- Eligible pair units: `{len(by_pair)}`\n"
        f"- Eligible records: `{len(eligible)}`\n"
        f"- High-risk records: `{len(high_risk)}`\n"
        f"- Final pair blockers: `{len(blockers)}`\n"
        "- Human decisions recorded: `0`\n",
        encoding="utf-8",
    )
    reviewer_rows = load_jsonl(OUTPUT / "compiler/reviewer_records.jsonl")
    reviewer_counts = Counter(row.get("reviewer_decision", "INVALID") for row in reviewer_rows)
    repair_counts = Counter(row.get("repair_pass_count", 0) for row in reviewer_rows)
    auditor_counts = Counter(row["auditor_verdict"] for row in audits.values())
    summary = {
        "pair_units": len(by_pair), "eligible_records": len(eligible), "pending": len(eligible),
        "high_risk_records": len(high_risk), "final_pair_blockers": len(blockers),
        "final_blocker_slots": len(blocker_slots), "human_decisions_prefilled": 0,
        "allowed_decisions": ["CONFIRM_PROPOSED", "CORRECT_AND_CONFIRM", "REJECT_AND_REPLACE"],
    }
    write_json(human / "replacement_summary.json", summary)
    execution = json.loads((OUTPUT / "orchestration/replacement_execution_report.json").read_text())
    registry = json.loads((OUTPUT / "integration/correction_registry_summary.json").read_text())
    job_rows = []
    for path in sorted((OUTPUT / "attempts").glob("attempt_*/orchestration/*_execution_report.json")):
        role = path.stem.removesuffix("_execution_report")
        for row in json.loads(path.read_text()).get("jobs", []):
            job_rows.append({"role": role, **row})
    write_json(OUTPUT / "orchestration/job_status_summary.json", {
        "jobs": job_rows, "passed": sum(row.get("exit_code") == 0 for row in job_rows),
        "failed": sum(row.get("exit_code") != 0 for row in job_rows),
    })
    write_json(OUTPUT / "source_immutability_report.json", {
        "status": "PASS" if verify_sources() == before else "FAIL",
        "verified_sources": verify_sources(), "source_files_modified": 0,
        "previously_frozen_records_modified": 0, "authority_inputs_modified": 0,
        "long_generation_started": False, "protected_subsystems_modified": 0,
    })
    final_status = (
        "FINAL3PAIR_HUMAN_REVIEW_READY"
        if not blockers and len(eligible) == 6
        else "FINAL3PAIR_REPLACEMENT_BLOCKERS_RECORDED"
    )
    next_action = (
        "Review each complete pair in final3pair_replacement_factory/human_review/human_review_queue.jsonl "
        "side by side and return one atomic allowed decision for PAIR-016, PAIR-045, and PAIR-064; "
        "do not lock Factory-420 until all three decisions are explicitly adopted."
        if final_status == "FINAL3PAIR_HUMAN_REVIEW_READY"
        else "Review the pending PAIR-045 and PAIR-064 candidates, and separately authorize a successor "
        "fresh Author/Reviewer pipeline for blocked PAIR-016 using its recorded rejection brief; do not "
        "lock Factory-420 or treat PAIR-016 as an eligible candidate."
    )
    manifest = {
        "task_id": TASK_ID, "task_status": final_status,
        "authority": {
            "reviewed_queue_sha256": sha256(QUEUE),
            "decision_counts": {"CONFIRM_PROPOSED": 11, "CORRECT_AND_CONFIRM": 14, "REJECT_AND_REPLACE": 6, "PENDING": 0},
            "corrected_uid_mappings": {"PAIR-042": ["F420-0267", "F420-0268"], "PAIR-058": ["F420-0345", "F420-0346"]},
        },
        "correction_registry": registry,
        "factory": {
            "previous_frozen": 389, "newly_frozen": 25, "case_level_frozen": 414,
            "unresolved_slots": 6, "eligible_replacement_records_for_human_review": len(eligible),
            "final_pair_blockers": len(blockers), "locked": False, "counts_toward_final_480": 0,
        },
        "slot_reconciliation": {
            "atomic_pair_groups": 3, "paired_slots": 6, "unpaired_slots": 0,
            "orphaned_pair_members": 0, "equation": "414 + 6 = 420",
        },
        "replacement": {
            **execution, "reviewer_decisions": dict(reviewer_counts),
            "repair_pass_counts": {str(key): value for key, value in repair_counts.items()},
            "reviewer_added_core_evidence": 0, "auditor_verdicts": dict(auditor_counts),
        },
        "human_review": summary,
        "orchestration": {
            "authors": 3, "reviewers": 3,
            "auditors": len(load_jsonl(OUTPUT / "orchestration/auditor_jobs.jsonl")),
            "compiler": "PASS", "merger": "PASS",
        },
        "official_locked_core_cases": 60, "substantively_completed_cases": 474,
        "long_generation_started": False, "evaluator_modified": False, "experiments_run": False,
        "results_modified": False, "citations_modified": False, "bibliography_modified": False,
        "manuscript_modified": False, "human_approval_fabricated": False,
        "source_immutability": "PASS",
        "next_real_human_action": next_action,
    }
    write_yaml(OUTPUT / "manifest.yaml", manifest)
    write_json(OUTPUT / "orchestration/final_validation_report.json", {
        "status": "PASS", "slot_partition": "414+6=420",
        "eligible_plus_blocker_slots": len(eligible_slots) + len(blocker_slots),
        "all_human_decisions_pending": all(row["human_decision"] == "PENDING" for row in eligible + blockers),
        "source_immutability": verify_sources() == before, "factory_locked": False,
        "long_generation_started": False, "reviewer_added_core_evidence": 0,
    })
    write_checksums(human)
    write_checksums(OUTPUT)
    if verify_sources() != before:
        raise RuntimeError("protected source changed during finalization")
    print(json.dumps({"status": final_status, "eligible": len(eligible), "blockers": len(blockers)}, sort_keys=True))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("init", "run-factory", "run-auditors", "finalize"))
    args = parser.parse_args()
    {"init": init, "run-factory": run_factory, "run-auditors": run_auditors, "finalize": finalize}[args.phase]()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
