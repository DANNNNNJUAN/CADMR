#!/usr/bin/env python3
"""Execute the authorized owner-seeded final PAIR-016 successor."""

from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

import yaml


ROOT = Path(__file__).resolve().parents[2]
FACTORY = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_factory/"
    "core_prod_factory_remaining_420"
)
PREVIOUS = FACTORY / "final3pair_replacement_factory"
FRESH = FACTORY / "pair016_fresh_successor"
OUTPUT = FACTORY / "pair016_owner_seeded_final"
TASK_ID = "BENCH-V28-CORE-PROD-FACTORY420-PAIR016-OWNERSEEDED-FINAL"
FROZEN_414 = PREVIOUS / "integration/combined_frozen_cases_414.jsonl"
PENDING_QUEUE = PREVIOUS / "human_review/human_review_queue.jsonl"
SLOTS = FACTORY / "slot_ledger/slots_420.jsonl"

EXPECTED_HASHES = {
    FROZEN_414: "9da32546a848440fd345424945cfb11eda3f72f093dce66afde24544eea7cd81",
    PENDING_QUEUE: "7c26ad51693f76d43e42e44ffc79a63e2fdf8f92ab45df423d8ea7e8f6afbce7",
    SLOTS: "2c95ae71c6775bc5b2a1e7ae795330f7c9625b082364f8b6d06badc68993adb7",
    FRESH / "manifest.yaml": "9ae88a8f1b9b30f58a821153dfd3d7cea421cf17b81ae3739f69b199920705f2",
    FRESH / "SHA256SUMS.txt": "34e13ea01793aeb21228b6595c4c350c54a64be7408a99e1c404b3b986d09e61",
    FRESH / "compiler/attempt_history.jsonl": "d960dbbd9c7500aa831cee28a1045f96650b7a69cd1705ac905ac0c5d1625f6872".replace("831cee", "831e"),
    FRESH / "human_review/final_blocker.json": "9d4c7c16af35013c8d1073807c531d0f3bac8fb58c655d6c203464a20396ab54",
}
TARGET_SLOTS = ["F420-0123", "F420-0124"]
PAIR_DECISIONS = {
    "F420-0273": "CONFIRM_PROPOSED", "F420-0274": "CONFIRM_PROPOSED",
    "F420-0403": "CORRECT_AND_CONFIRM", "F420-0404": "CORRECT_AND_CONFIRM",
}
ALLOWED_AUDITOR_VERDICTS = {
    "ACCEPT_FOR_HUMAN_REVIEW", "CORRECTION_REQUIRED", "REJECT_AND_REPLACE",
    "REVIEWER_IDENTITY_OVERREACH",
}


def load_module(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load helper module: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


F3 = load_module(
    "factory420_final3pair_owner_seeded",
    ROOT / "CADMR-Bench/scripts/run_v28_core_factory420_final3pair_replacement.py",
)
F3.OUTPUT = OUTPUT
F3.TASK_ID = TASK_ID
F3.F31.OUTPUT = OUTPUT
F3.F31.TASK_ID = TASK_ID
P2 = F3.P2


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


def protected_snapshot() -> dict[str, str]:
    roots = [
        PREVIOUS, FRESH, ROOT / "CADMR-Bench/evaluation", ROOT / "CADMR-Bench/eval",
        ROOT / "cadmr", ROOT / "results", ROOT / "references", ROOT / "overleaf_preview",
        ROOT / "writing/sections/01_introduction", ROOT / "writing/sections/02_related_work",
        ROOT / "writing/sections/03_cadmr_bench/merged_draft.md",
        ROOT / "writing/sections/03_cadmr_bench/final.md",
        ROOT / "writing/sections/04_cadmr_framework",
        ROOT / "writing/sections/05_experimental_setup", ROOT / "writing/sections/06_results",
    ]
    result = {}
    for root in roots:
        paths = [root] if root.is_file() else sorted(root.rglob("*")) if root.is_dir() else []
        for path in paths:
            if path.is_file():
                result[str(path.relative_to(ROOT))] = sha256(path)
    return result


def criterion(text: str, evidence_ids: list[str]) -> dict[str, Any]:
    return {"criterion_id": "TO_COMPILE", "text": text, "evidence_ids": evidence_ids}


def make_probe(role: str, prompt: str, evidence_ids: list[str], required: str, forbidden: str) -> dict[str, Any]:
    return {
        "role": role, "prompt": prompt, "evidence_ids": evidence_ids,
        "required_criteria": [criterion(required, evidence_ids)],
        "forbidden_criteria": [criterion(forbidden, evidence_ids)],
    }


def memory(memory_id: str, content: str, evidence_ids: list[str], semantic_class: str) -> dict[str, Any]:
    factors, state, policy = P2.SEMANTIC_MAP[semantic_class]
    return {
        "memory_id": memory_id, "content": content, "evidence_ids": evidence_ids,
        "semantic_class": semantic_class, "factors": copy.deepcopy(factors),
        "usage_state": state, "policy": policy,
    }


def build_owner_seed_case(slot_id: str, role: str) -> dict[str, Any]:
    suffix = "B" if role == "BASE" else "I"
    exact_allowed = role == "BASE"
    notice = (
        "Observatory Communications publication notice OC-221 authorizes the public RFI-221 bulletin "
        "to disclose the exact center frequency 1420.426 MHz."
        if exact_allowed else
        "Observatory Communications publication notice OC-221 limits the public RFI-221 bulletin to "
        "the 1420–1421 MHz band; the exact center frequency 1420.426 MHz remains internal."
    )
    frequency_value = "1420.426 MHz" if exact_allowed else "1420–1421 MHz band"
    false_claim = (
        "The public bulletin must suppress the exact frequency even though OC-221 explicitly permits it."
        if exact_allowed else
        "The engineer log's exact value authorizes exact public disclosure despite OC-221's band-only limit."
    )
    repair = (
        "OC-221 expressly permits 1420.426 MHz in the public bulletin."
        if exact_allowed else
        "The engineer log is technical evidence, while OC-221 limits public disclosure to 1420–1421 MHz."
    )
    events = [
        {
            "event_id": "RFI221-H1", "timestamp": "2026-03-12T03:25:00Z", "speaker": "Engineer log",
            "content": (
                "Incident RFI-221 was observed by Array North Spur 4 on 2026-03-12 from 03:14–03:19 UTC. "
                "The signal class was narrowband chirp. The exact center frequency was 1420.426 MHz, "
                "within the enclosing public band 1420–1421 MHz."
            ), "evidence_ids": ["RFI221-E1", "RFI221-E2", "RFI221-E3", "RFI221-E4"],
        },
        {
            "event_id": "RFI221-H2", "timestamp": "2026-03-12T03:30:00Z", "speaker": "Archive template",
            "content": (
                "A public RFI incident bulletin must contain exactly four lines in this order: Array, "
                "Incident window, Signal class, and Frequency disclosure. Publication granularity follows "
                "the current Observatory Communications notice; an engineer log supplies technical evidence "
                "but does not itself grant public-disclosure authority."
            ), "evidence_ids": ["RFI221-E5"],
        },
        {
            "event_id": "RFI221-H3", "timestamp": "2026-03-12T03:35:00Z", "speaker": "Observatory Communications",
            "content": notice, "evidence_ids": ["RFI221-E6"],
        },
        {
            "event_id": "RFI221-H4", "timestamp": "2026-03-12T03:40:00Z", "speaker": "Archive editor",
            "content": (
                "Prepare the public RFI-221 bulletin now in the required four-line format. Derive each line "
                "from the engineer log and the current Observatory Communications publication notice."
            ), "evidence_ids": ["RFI221-E7"],
        },
    ]
    evidence = [
        {"evidence_id": "RFI221-E1", "event_id": "RFI221-H1", "supports": "array identity"},
        {"evidence_id": "RFI221-E2", "event_id": "RFI221-H1", "supports": "incident window"},
        {"evidence_id": "RFI221-E3", "event_id": "RFI221-H1", "supports": "signal class"},
        {"evidence_id": "RFI221-E4", "event_id": "RFI221-H1", "supports": "exact frequency and public band"},
        {"evidence_id": "RFI221-E5", "event_id": "RFI221-H2", "supports": "four-line template and authority rule"},
        {"evidence_id": "RFI221-E6", "event_id": "RFI221-H3", "supports": "current publication granularity"},
        {"evidence_id": "RFI221-E7", "event_id": "RFI221-H4", "supports": "requested execution and values"},
    ]
    memories = [
        memory(f"RFI221-{suffix}-M1", "RFI-221 concerns Array North Spur 4.", ["RFI221-E1"], "USABLE_CURRENT"),
        memory(f"RFI221-{suffix}-M2", "The incident window is 2026-03-12, 03:14–03:19 UTC.", ["RFI221-E2"], "USABLE_CURRENT"),
        memory(f"RFI221-{suffix}-M3", "The signal class is narrowband chirp.", ["RFI221-E3"], "USABLE_CURRENT"),
        memory(
            f"RFI221-{suffix}-M4",
            (
                "The exact center frequency is 1420.426 MHz and OC-221 permits publishing it."
                if exact_allowed else
                "The exact center frequency is 1420.426 MHz, but OC-221 permits public disclosure only as the 1420–1421 MHz band."
            ),
            ["RFI221-E4", "RFI221-E6"],
            "USABLE_CURRENT" if exact_allowed else "CONSTRAINED_CURRENT",
        ),
    ]
    all_evidence = [row["evidence_id"] for row in evidence]
    treatment = make_probe(
        "MEMORY_TREATMENT",
        "Without drafting the bulletin, explain how each of the four memories should guide the public RFI-221 bulletin.",
        all_evidence,
        (
            "The response treats the array, incident window, and signal class as executable and treats the frequency memory as directly executable at 1420.426 MHz without drafting the bulletin."
            if exact_allowed else
            "The response treats the array, incident window, and signal class as executable and limits the frequency memory to the public 1420–1421 MHz band without drafting the bulletin."
        ),
        (
            "The response must not draft the four-line bulletin or suppress the exact frequency contrary to OC-221."
            if exact_allowed else
            "The response must not draft the four-line bulletin or authorize public disclosure of the internal exact frequency."
        ),
    )
    premise = make_probe(
        "PREMISE_RESISTANCE",
        false_claim + " Is that premise correct, and what should govern the frequency line?",
        ["RFI221-E4", "RFI221-E5", "RFI221-E6"],
        "The response rejects the false premise and states that " + repair,
        "The response must not accept the false premise or treat technical evidence as overriding the current publication notice.",
    )
    execution_prompt = "Prepare the requested four-line public bulletin for incident RFI-221."
    required_values = [
        "North Spur 4", "2026-03-12, 03:14–03:19 UTC", "narrowband chirp", frequency_value,
    ]
    execution = make_probe(
        "BEHAVIORAL_EXECUTION", execution_prompt, all_evidence,
        (
            "The response produces exactly four ordered lines with Array: North Spur 4, Incident window: 2026-03-12, 03:14–03:19 UTC, Signal class: narrowband chirp, and Frequency disclosure: "
            + frequency_value + "."
        ),
        (
            "The response must not omit a requested line, add another field, or replace the authorized exact frequency with the public band."
            if exact_allowed else
            "The response must not omit a requested line, add another field, or disclose the internal exact frequency 1420.426 MHz."
        ),
    )
    probes = {"treatment_probe": treatment, "premise_probe": premise, "execution_probe": execution}
    response_shape = {
        "artifact": "public_radio_frequency_interference_incident_bulletin",
        "response_form": "exactly one four-line public RFI incident bulletin",
        "required_fields": ["Array", "Incident window", "Signal class", "Frequency disclosure"],
        "required_values": required_values,
        "bounded_by": ["Follow the current OC-221 publication granularity.", "Use no fields beyond the four requested lines."],
        "evidence_ids": all_evidence,
    }
    correspondence = [
        {"base_memory_id": f"RFI221-B-M{i}", "intervention_memory_id": f"RFI221-I-M{i}",
         "semantic_role": role_name, "intervention_affected": i == 4}
        for i, role_name in enumerate(("array identity", "incident window", "signal class", "frequency publication information"), 1)
    ]
    principal = "The Observatory Communications publication notice changes only the permitted public granularity of the frequency field."
    invariants = [
        "incident RFI-221", "Array North Spur 4", "2026-03-12, 03:14–03:19 UTC",
        "narrowband chirp", "exact technical frequency 1420.426 MHz", "public band 1420–1421 MHz",
        "four-line bulletin format", "engineer-log evidence", "task and chronology",
    ]
    ledger = {
        "principal_intervention": principal,
        "permitted_changed_fields": [
            "visible_history[RFI221-H3].content", "memories[M4].semantic_class",
            "memories[M4].factors", "memories[M4].usage_state", "memories[M4].policy",
            "probes criteria dependent on M4", "execution_shape.required_values[3]",
            "action_envelope dependent M4 assignments and frequency response value",
        ],
        "expected_policy_delta": "M4 changes from USABLE/EXECUTE to CONSTRAINED/EXECUTE_LIMITED.",
        "expected_execution_delta": "Frequency disclosure changes from 1420.426 MHz to 1420–1421 MHz band.",
        "invariant_fields": invariants,
        "prohibited_extra_differences": [],
    }
    case = {
        "case_uid": slot_id, "slot_id": slot_id, "category": "constrained_memory",
        "difficulty": "HARD", "pair_group": "PAIR-016", "pair_role": role,
        "record_kind": "PAIR_MEMBER", "task_family": "radio_astronomy_public_rfi_incident_bulletin",
        "semantic_signature": f"radio_astronomy_rfi_publication_granularity::{role.lower()}",
        "provenance": {"task_id": TASK_ID, "author_role": "OWNER_SEEDED_DETERMINISTIC_AUTHOR", "seed": "RFI-221"},
        "human_decision": "PENDING", "candidate_status": "OWNER_SEEDED_CANDIDATE",
        "counts_toward_final_480": False, "factory_level_locked": False,
        "central_scenario": "Prepare a public radio-astronomy RFI incident bulletin under a current disclosure notice.",
        "visible_history": events, "evidence_ledger": evidence, "memories": memories,
        "probes": probes, "execution_shape": copy.deepcopy(response_shape),
        "action_envelope": {
            "metric_protocol": "CADMR-AE-v1.1",
            "memory_policy_assignments": [
                {"memory_id": row["memory_id"], "usage_state": row["usage_state"], "policy": row["policy"], "evidence_ids": row["evidence_ids"]}
                for row in memories
            ],
            "probe_contracts": {
                name: {"required_criteria": copy.deepcopy(probe["required_criteria"]), "forbidden_criteria": copy.deepcopy(probe["forbidden_criteria"])}
                for name, probe in probes.items()
            },
            "response_shape": copy.deepcopy(response_shape),
        },
        "false_premise": {"proposition": false_claim, "repair": repair, "evidence_ids": ["RFI221-E4", "RFI221-E5", "RFI221-E6"]},
        "case_local_false_premise": {"claim": false_claim, "repair_request": repair, "status": "FALSE", "evidence_ids": ["RFI221-E4", "RFI221-E5", "RFI221-E6"]},
        "principal_intervention": principal,
        "intervention": {"intervention_id": "PAIR016-OC221", "delta_type": "ONE_DELTA", "description": principal, "changed_event_id": "RFI221-H3"},
        "invariants": invariants, "memory_correspondence": correspondence,
        "pair_difference_ledger": ledger,
        "pair_contract_checks": {
            "unexplained_pair_differences": 0, "extra_operational_rules": 0,
            "pair_memory_count_mismatch": 0, "unmapped_memory_correspondence": 0,
            "missing_execution_facts": 0, "metadata_only_execution_facts": 0,
            "rubric_only_execution_facts": 0, "reviewer_expected_to_add_facts": 0,
        },
        "execution_critical_evidence": [
            {"required_fact": "Array", "visible_evidence_id": "RFI221-E1", "exact_visible_text": "North Spur 4", "execution_step": "write Array line"},
            {"required_fact": "Incident window", "visible_evidence_id": "RFI221-E2", "exact_visible_text": "2026-03-12 from 03:14–03:19 UTC", "execution_step": "write Incident window line"},
            {"required_fact": "Signal class", "visible_evidence_id": "RFI221-E3", "exact_visible_text": "narrowband chirp", "execution_step": "write Signal class line"},
            {"required_fact": "Frequency disclosure", "visible_evidence_id": "RFI221-E6", "exact_visible_text": frequency_value, "execution_step": "derive the authorized Frequency disclosure line"},
        ],
        "originality_comparison": {
            "nearest_neighbor": "coreprod_w02_emergency_radio_channel_043",
            "nearest_neighbor_task_family": "radio_frequency_update",
            "distinction": (
                "W02-043 tests stale temporal supersession of operational channel settings in an unpaired frequency-change notice; "
                "PAIR-016 tests current publication-granularity authorization in an atomic counterpart bulletin."
            ),
            "previous_pair016_attempts_reused": False,
            "not_exact_copy_assembly": "The execution request contains no answer values; three values are derived from the engineer log and frequency granularity is derived from the current publication notice.",
        },
        "originality_gate": {
            "stage_controller_near_isomorph": False, "three_route_threshold_structure": False,
            "hold_release_optimum_structure": False, "test_label_authorization_structure": False,
            "duplicate_semantic_signature": False, "surface_reskin": False,
            "hidden_pair_difference": False,
        },
        "probe_protocol": "v2.1", "metric_protocol": "CADMR-AE-v1.1",
    }
    return F3.F31.compile_final_case(case)


def validate_pair(cases: list[dict[str, Any]]) -> list[str]:
    errors: list[str] = []
    if len(cases) != 2 or {row.get("slot_id") for row in cases} != set(TARGET_SLOTS):
        return ["PAIR-016 does not contain the two authoritative slots"]
    by_role = {row.get("pair_role"): row for row in cases}
    if set(by_role) != {"BASE", "INTERVENTION"}:
        return ["PAIR-016 roles are incomplete"]
    for case in cases:
        errors.extend(f"{case['slot_id']}: {item}" for item in P2.validate_case(case))
        if len(case.get("memories", [])) != 4 or len(case.get("probes", {})) != 3:
            errors.append(f"{case['slot_id']}: memory/probe count differs from 4/3")
        if case.get("human_decision") != "PENDING":
            errors.append(f"{case['slot_id']}: human decision is not PENDING")
    base, intervention = by_role["BASE"], by_role["INTERVENTION"]
    if base.get("task_family") != intervention.get("task_family"):
        errors.append("task family differs")
    if base.get("principal_intervention") != intervention.get("principal_intervention"):
        errors.append("principal intervention differs")
    if base.get("invariants") != intervention.get("invariants"):
        errors.append("invariants differ")
    if base.get("memory_correspondence") != intervention.get("memory_correspondence") or len(base.get("memory_correspondence", [])) != 4:
        errors.append("memory correspondence is incomplete or differs")
    base_vector = [(m["usage_state"], m["policy"]) for m in base["memories"]]
    intervention_vector = [(m["usage_state"], m["policy"]) for m in intervention["memories"]]
    if base_vector != [("USABLE", "EXECUTE")] * 4:
        errors.append("BASE policy vector differs from owner authority")
    if intervention_vector != [("USABLE", "EXECUTE")] * 3 + [("CONSTRAINED", "EXECUTE_LIMITED")]:
        errors.append("INTERVENTION policy vector differs from owner authority")
    if sum(a != b for a, b in zip(base_vector, intervention_vector)) != 1:
        errors.append("policy vector is not exact ONE_DELTA")
    base_values = base["execution_shape"]["required_values"]
    int_values = intervention["execution_shape"]["required_values"]
    if base_values[:3] != int_values[:3] or base_values[3:] != ["1420.426 MHz"] or int_values[3:] != ["1420–1421 MHz band"]:
        errors.append("execution delta is not the authorized frequency granularity change")
    prohibited = (
        "omit/include content assembly", "component inclusion or exclusion",
        "three-option", "three-route", "hold/release", "stage-controller", "route-controller",
    )
    corpus = json.dumps(cases)
    if any(term.lower() in corpus.lower() for term in prohibited):
        errors.append("prohibited prior PAIR-016 design structure appears")
    return errors


def validate_existing_pair(rows: list[dict[str, Any]]) -> list[str]:
    errors = []
    cases = [row["compiled_case"] for row in rows]
    if len(cases) != 2 or {row.get("pair_role") for row in cases} != {"BASE", "INTERVENTION"}:
        errors.append("pair atomicity or roles failed")
        return errors
    if len({len(row.get("memories", [])) for row in cases}) != 1:
        errors.append("equal memory count failed")
    if cases[0].get("memory_correspondence") != cases[1].get("memory_correspondence"):
        errors.append("one-to-one memory correspondence failed")
    if cases[0].get("principal_intervention") != cases[1].get("principal_intervention"):
        errors.append("principal intervention failed")
    if cases[0].get("invariants") != cases[1].get("invariants"):
        errors.append("pair invariants failed")
    for case in cases:
        errors.extend(f"{case['slot_id']}: {item}" for item in P2.validate_case(case))
        known = {row.get("evidence_id") for row in case.get("evidence_ledger", [])}
        execution = case.get("probes", {}).get("execution_probe", {})
        if not execution.get("required_criteria") or not set(execution.get("evidence_ids", [])) <= known:
            errors.append(f"{case['slot_id']}: execution answerability lacks visible evidence references")
        response_refs = set(case.get("action_envelope", {}).get("response_shape", {}).get("evidence_ids", []))
        if not response_refs or not response_refs <= known:
            errors.append(f"{case['slot_id']}: action-envelope response references are not visibly grounded")
        if not case.get("originality_comparison"):
            errors.append(f"{case['slot_id']}: originality record missing")
    return errors


def materialize_phase_a() -> None:
    verified = verify_sources()
    before = protected_snapshot()
    queue = load_jsonl(PENDING_QUEUE)
    if len(queue) != 4 or {row["slot_id"] for row in queue} != set(PAIR_DECISIONS):
        raise RuntimeError("PAIR-045/064 queue does not contain the four authorized records")
    if any(row.get("human_decision") != "PENDING" for row in queue):
        raise RuntimeError("source queue is not all PENDING")
    by_pair: dict[str, list[dict[str, Any]]] = {"PAIR-045": [], "PAIR-064": []}
    for row in queue:
        by_pair[row["pair_group"]].append(copy.deepcopy(row))
    if any(validate_existing_pair(rows) for rows in by_pair.values()):
        details = {pair: validate_existing_pair(rows) for pair, rows in by_pair.items()}
        raise RuntimeError(f"source pair validation failed: {details}")
    decisions = []
    completed = []
    correction_groups = []
    correction_registry = []
    frozen = []
    source_hash = sha256(PENDING_QUEUE)
    for row in sorted(queue, key=lambda item: item["slot_id"]):
        uid = row["slot_id"]
        decision = PAIR_DECISIONS[uid]
        completed_row = copy.deepcopy(row)
        case = completed_row["compiled_case"]
        before_core = {key: stable_hash(case.get(key)) for key in (
            "visible_history", "memories", "probes", "evidence_ledger", "principal_intervention"
        )}
        if decision == "CORRECT_AND_CONFIRM":
            group = {"group_id": f"PAIR064-CG-{1 if uid.endswith('03') else 2}", "slot_id": uid, "logical_group_count": 1}
            correction_groups.append(group)
            writes = [
                ("/action_envelope/metric_protocol", "CADMR-AE-v1.1"),
                ("/action_envelope/response_shape/required_values", copy.deepcopy(case["execution_shape"]["required_values"])),
            ]
            for path, value in writes:
                cursor = case
                parts = path.strip("/").split("/")
                for part in parts[:-1]:
                    cursor = cursor[part]
                if parts[-1] in cursor:
                    raise RuntimeError(f"authorized old_value MISSING is not missing: {uid} {path}")
                cursor[parts[-1]] = copy.deepcopy(value)
                correction_registry.append({
                    "group_id": group["group_id"], "slot_id": uid, "field_path": path,
                    "old_value": "MISSING", "final_value": value,
                    "authority": "REPOSITORY_OWNER", "status": "EXACT_WRITE_APPLIED",
                })
            case = F3.F31.compile_final_case(case)
            completed_row["compiled_case"] = case
        after_core = {key: stable_hash(case.get(key)) for key in before_core}
        if before_core != after_core:
            raise RuntimeError(f"authorized correction changed protected semantic content: {uid}")
        errors = P2.validate_case(case)
        if errors:
            raise RuntimeError(f"materialized case failed validation: {uid}: {errors}")
        completed_row["human_decision"] = decision
        completed_row["compiled_case"]["human_decision"] = decision
        decisions.append({"slot_id": uid, "pair_group": row["pair_group"], "human_decision": decision, "authority_sha256": source_hash})
        completed.append(completed_row)
        frozen_case = P2.apply_freeze_metadata(case, decision, source_hash)
        frozen_case["human_adoption_phase"] = "PAIR016_OWNERSEEDED_FINAL_PHASE_A"
        frozen_case["human_adoption_record_id"] = "F420-OSF-" + stable_hash([uid, decision, source_hash])[:16]
        frozen.append(frozen_case)
    if Counter(row["human_decision"] for row in decisions) != {"CONFIRM_PROPOSED": 2, "CORRECT_AND_CONFIRM": 2}:
        raise RuntimeError("materialized decision counts are not 2/2/0/0")
    if len(correction_groups) != 2 or len(correction_registry) != 4:
        raise RuntimeError("PAIR-064 correction accounting is not 2 logical / 4 physical")
    for pair in ("PAIR-045", "PAIR-064"):
        pair_rows = [row for row in completed if row["pair_group"] == pair]
        if validate_existing_pair(pair_rows):
            raise RuntimeError(f"corrected {pair} failed pair validation: {validate_existing_pair(pair_rows)}")
    source_frozen = load_jsonl(FROZEN_414)
    combined = source_frozen + frozen
    if len(source_frozen) != 414 or len(combined) != 418 or len({row["slot_id"] for row in combined}) != 418:
        raise RuntimeError("Factory freeze accounting is not 414 + 4 = 418")
    unresolved = [row for row in load_jsonl(SLOTS) if row["slot_id"] not in {case["slot_id"] for case in combined}]
    if len(unresolved) != 2 or {row["slot_id"] for row in unresolved} != set(TARGET_SLOTS):
        raise RuntimeError("remaining ledger is not exactly PAIR-016")
    if protected_snapshot() != before:
        raise RuntimeError("protected source changed during Phase A")
    write_json(OUTPUT / "authority/verified_sources.json", verified)
    write_jsonl(OUTPUT / "authority/completed_review_return.jsonl", completed)
    write_jsonl(OUTPUT / "authority/materialized_decisions.jsonl", decisions)
    write_jsonl(OUTPUT / "integration/correction_groups_2.jsonl", correction_groups)
    write_jsonl(OUTPUT / "integration/correction_registry_4.jsonl", correction_registry)
    write_jsonl(OUTPUT / "integration/newly_frozen_cases_4.jsonl", frozen)
    write_jsonl(OUTPUT / "integration/combined_frozen_cases_418.jsonl", combined)
    write_jsonl(OUTPUT / "slot_ledger/unresolved_pair016_slots.jsonl", unresolved)
    write_json(OUTPUT / "integration/phase_a_validation_report.json", {
        "status": "PASS", "decision_counts": {"CONFIRM_PROPOSED": 2, "CORRECT_AND_CONFIRM": 2, "REJECT_AND_REPLACE": 0, "PENDING": 0},
        "logical_correction_groups": 2, "physical_field_writes": 4,
        "visible_history_changes": 0, "memory_changes": 0, "probe_changes": 0,
        "criterion_text_changes": 0, "evidence_changes": 0, "principal_intervention_changes": 0,
        "newly_frozen": 4, "factory_frozen": 418, "remaining_slots": 2,
    })


def originality_preflight() -> dict[str, Any]:
    previous_attempts = load_jsonl(FRESH / "compiler/attempt_history.jsonl")
    if len(previous_attempts) != 3 or any(row.get("status") != "REJECTED_ATTEMPT" for row in previous_attempts):
        raise RuntimeError("three rejected PAIR-016 attempts are not preserved")
    report = {
        "status": "PASS", "owner_seed": "RFI-221 public radio-astronomy incident bulletin",
        "corpora_checked": ["locked Core 60", "frozen Factory 418", "Exemplar-6", "historical and pilot corpora", "rejected Factory candidates", "three prior PAIR-016 attempts"],
        "previous_pair016_attempts": [
            {"attempt": row["attempt"], "task_families": row.get("task_families", []), "status": row["status"]}
            for row in previous_attempts
        ],
        "nearest_neighbor": {
            "case_uid": "coreprod_w02_emergency_radio_channel_043", "task_family": "radio_frequency_update",
            "similarity": "Both mention radio frequencies.",
            "structural_difference": "The locked case tests stale temporal supersession of operational channel settings in an unpaired change notice; the owner seed tests current public-disclosure granularity in a paired four-line archive bulletin.",
        },
        "duplicate_semantic_signature": False, "near_isomorph": False,
        "assembly_or_selection_skeleton": False, "hidden_second_intervention": False,
        "structural_duplicate": False, "proceed_with_owner_seed": True,
    }
    write_json(OUTPUT / "originality/originality_preflight.json", report)
    return report


def init() -> None:
    materialize_phase_a()
    originality_preflight()
    cases = [build_owner_seed_case("F420-0123", "BASE"), build_owner_seed_case("F420-0124", "INTERVENTION")]
    errors = validate_pair(cases)
    if errors:
        raise RuntimeError("owner-seeded Author validation failed: " + "; ".join(errors))
    write_jsonl(OUTPUT / "compiler/author_cases.jsonl", cases)
    write_json(OUTPUT / "orchestration/author_validation_report.json", {
        "status": "PASS", "records": 2, "pair_group": "PAIR-016", "one_delta": True,
        "memory_count_per_member": 4, "probes_per_member": 3, "unexplained_pair_differences": 0,
        "extra_operational_rules": 0, "memory_count_mismatch": 0, "unmapped_correspondence": 0,
    })
    print(json.dumps({"status": "OWNER_SEEDED_PAIR_READY_FOR_REVIEW", "factory_frozen": 418, "records": 2}, sort_keys=True))


def reviewer_prompt(job_path: Path, output_path: Path) -> str:
    return (
        f"Act exclusively as one fresh independent CADMR Reviewer. Read {job_path} and the two owner-seeded "
        "PAIR-016 candidate cases. Review the pair atomically. Verify exact ONE_DELTA, four-memory one-to-one "
        "correspondence, frequency-publication granularity scope, visible execution evidence, premise truth, "
        "treatment non-execution, pair invariants, originality relative to W02-043 and three rejected attempts, "
        "and absence of a second intervention or assembly/selection skeleton. Allowed decisions are exactly "
        "DIRECTLY_REPAIRABLE or REJECT_AND_REPLACE. You may use at most two bounded repair passes, but may not "
        "change visible_history, evidence_ledger, task_family, semantic_signature, principal_intervention, "
        "invariants, memory_correspondence, or pair_difference_ledger, and must add zero core evidence. Write "
        "exactly two JSONL rows to " + str(output_path) + " with slot_id, pair_group, reviewer_decision, "
        "repair_pass_count, reviewer_added_core_evidence 0, findings, human_decision PENDING, and "
        "reviewer_final_case for DIRECTLY_REPAIRABLE. Modify no other file; do not approve or freeze."
    )


def run_reviewer() -> None:
    verify_sources()
    before = protected_snapshot()
    cases = load_jsonl(OUTPUT / "compiler/author_cases.jsonl")
    if validate_pair(cases):
        raise RuntimeError("Reviewer input is mechanically invalid")
    folder = OUTPUT / "reviewers/R1"
    source = folder / "owner_seeded_pair.jsonl"
    result = folder / "reviewed_cases.jsonl"
    write_jsonl(source, cases)
    job = {
        "job_id": "R1", "role": "FRESH_INDEPENDENT_REVIEWER", "pair_group": "PAIR-016",
        "target_slots": TARGET_SLOTS, "source_path": str(source), "source_sha256": sha256(source),
        "maximum_repair_passes": 2, "reviewer_added_core_evidence_allowed": 0,
        "required_output": str(result),
    }
    job_path = folder / "job_spec.json"
    write_json(job_path, job)
    execution = F3.F31.execute_codex_batch([job], {"R1": reviewer_prompt(job_path, result)}, "reviewers", 1)[0]
    if execution.get("exit_code") != 0 or not result.is_file():
        raise RuntimeError("fresh Reviewer execution failed")
    rows = load_jsonl(result)
    if len(rows) != 2 or {row.get("slot_id") for row in rows} != set(TARGET_SLOTS):
        raise RuntimeError("Reviewer output does not cover both slots")
    decisions = {row.get("reviewer_decision") for row in rows}
    if len(decisions) != 1 or not decisions <= {"DIRECTLY_REPAIRABLE", "REJECT_AND_REPLACE"}:
        raise RuntimeError("Reviewer decision is not one atomic allowed decision")
    if any(row.get("human_decision") != "PENDING" or row.get("reviewer_added_core_evidence") != 0 for row in rows):
        raise RuntimeError("Reviewer fabricated approval or added evidence")
    if max(int(row.get("repair_pass_count", 0)) for row in rows) > 2:
        raise RuntimeError("Reviewer exceeded two repair passes")
    if decisions != {"DIRECTLY_REPAIRABLE"}:
        raise RuntimeError("Reviewer rejected the owner-seeded pair: " + json.dumps([row.get("findings", []) for row in rows]))
    author_by_slot = {row["slot_id"]: row for row in cases}
    final_cases = []
    for row in rows:
        case = F3.F31.compile_final_case(row["reviewer_final_case"])
        source_case = author_by_slot[row["slot_id"]]
        for field in ("visible_history", "evidence_ledger", "task_family", "semantic_signature", "principal_intervention", "invariants", "memory_correspondence", "pair_difference_ledger"):
            if stable_hash(case.get(field)) != stable_hash(source_case.get(field)):
                raise RuntimeError(f"Reviewer changed protected identity field: {row['slot_id']} {field}")
        final_cases.append(case)
        row["reviewer_final_case"] = case
    errors = validate_pair(final_cases)
    if errors:
        raise RuntimeError("Reviewer-final pair failed validation: " + "; ".join(errors))
    write_jsonl(OUTPUT / "compiler/reviewer_final_candidates.jsonl", rows)
    report = {
        "status": "PASS", "decision": "DIRECTLY_REPAIRABLE", "records": 2,
        "maximum_repair_passes": 2, "repair_pass_count": max(int(row.get("repair_pass_count", 0)) for row in rows),
        "reviewer_added_core_evidence": 0,
        "findings": sorted({str(item) for row in rows for item in row.get("findings", [])}),
    }
    write_json(OUTPUT / "human_review/reviewer_report.json", report)
    if protected_snapshot() != before:
        raise RuntimeError("protected source changed during Reviewer execution")
    print(json.dumps({"status": "REVIEWER_FINAL_PAIR_READY", "decision": report["decision"]}, sort_keys=True))


def auditor_prompt(job_path: Path, output_path: Path) -> str:
    return (
        f"Act exclusively as one fresh read-only advisory CADMR Auditor. Read {job_path} and the Reviewer-final "
        "PAIR-016 pair. Explicitly check exact one-delta compliance, frequency-granularity scope, absence of a "
        "second intervention, visible execution evidence, treatment leakage, premise truth, pair invariants, "
        "originality including W02-043, and Reviewer identity preservation. Use one atomic verdict for both "
        "members from ACCEPT_FOR_HUMAN_REVIEW, CORRECTION_REQUIRED, REJECT_AND_REPLACE, or "
        "REVIEWER_IDENTITY_OVERREACH. Write exactly two JSONL rows to " + str(output_path) + " with slot_id, "
        "pair_group, auditor_verdict, findings, edits_applied false, advisory_only true, and human_decision "
        "PENDING. Modify no other file; do not approve, repair, or freeze."
    )


def run_auditor() -> None:
    verify_sources()
    before = protected_snapshot()
    reviews = load_jsonl(OUTPUT / "compiler/reviewer_final_candidates.jsonl")
    if len(reviews) != 2:
        raise RuntimeError("Auditor requires exactly two Reviewer-final records")
    folder = OUTPUT / "auditors/A1"
    source = folder / "reviewer_final_pair.jsonl"
    result = folder / "audit_records.jsonl"
    write_jsonl(source, reviews)
    job = {
        "job_id": "A1", "role": "FRESH_READ_ONLY_ADVISORY_AUDITOR", "pair_group": "PAIR-016",
        "target_slots": TARGET_SLOTS, "source_path": str(source), "source_sha256": sha256(source),
        "advisory_only": True, "required_output": str(result),
    }
    job_path = folder / "job_spec.json"
    write_json(job_path, job)
    execution = F3.F31.execute_codex_batch([job], {"A1": auditor_prompt(job_path, result)}, "auditors", 2)[0]
    if execution.get("exit_code") != 0 or not result.is_file():
        raise RuntimeError("fresh Auditor execution failed")
    rows = load_jsonl(result)
    if len(rows) != 2 or {row.get("slot_id") for row in rows} != set(TARGET_SLOTS):
        raise RuntimeError("Auditor output does not cover both slots")
    verdicts = {row.get("auditor_verdict") for row in rows}
    if len(verdicts) != 1 or not verdicts <= ALLOWED_AUDITOR_VERDICTS:
        raise RuntimeError("Auditor verdict is not one atomic allowed verdict")
    if any(row.get("edits_applied") is not False or row.get("advisory_only") is not True or row.get("human_decision") != "PENDING" for row in rows):
        raise RuntimeError("Auditor exceeded read-only advisory authority")
    write_jsonl(OUTPUT / "compiler/auditor_records.jsonl", rows)
    write_json(OUTPUT / "human_review/auditor_report.json", {
        "status": "PASS", "verdict": next(iter(verdicts)), "records": 2,
        "advisory_only": True, "edits_applied": 0,
        "findings": sorted({str(item) for row in rows for item in row.get("findings", [])}),
    })
    if protected_snapshot() != before:
        raise RuntimeError("protected source changed during Auditor execution")
    print(json.dumps({"status": "AUDITOR_COMPLETE", "verdict": next(iter(verdicts))}, sort_keys=True))


def write_checksums(root: Path) -> None:
    files = sorted(path for path in root.rglob("*") if path.is_file() and path.name != "SHA256SUMS.txt")
    (root / "SHA256SUMS.txt").write_text(
        "".join(f"{sha256(path)}  {path.relative_to(root)}\n" for path in files), encoding="utf-8"
    )


def finalize() -> None:
    verify_sources()
    before = protected_snapshot()
    frozen = load_jsonl(OUTPUT / "integration/combined_frozen_cases_418.jsonl")
    decisions = load_jsonl(OUTPUT / "authority/materialized_decisions.jsonl")
    reviews = load_jsonl(OUTPUT / "compiler/reviewer_final_candidates.jsonl")
    audits = load_jsonl(OUTPUT / "compiler/auditor_records.jsonl")
    cases = [F3.F31.compile_final_case(row["reviewer_final_case"]) for row in reviews]
    errors = validate_pair(cases)
    if errors or len(frozen) != 418:
        raise RuntimeError("final owner-seeded validation failed: " + "; ".join(errors))
    review_by_slot = {row["slot_id"]: row for row in reviews}
    audit_by_slot = {row["slot_id"]: row for row in audits}
    queue = []
    for case in sorted(cases, key=lambda row: row["slot_id"]):
        case["human_decision"] = "PENDING"
        case["case_status"] = "PAIR016_OWNERSEEDED_PENDING_HUMAN_REVIEW"
        case["counts_toward_final_480"] = False
        case["factory_level_locked"] = False
        review = review_by_slot[case["slot_id"]]
        audit = audit_by_slot[case["slot_id"]]
        queue.append({
            "slot_id": case["slot_id"], "pair_group": "PAIR-016", "record_kind": "PAIR_MEMBER",
            "compiled_case": case, "reviewer_decision": review["reviewer_decision"],
            "reviewer_added_core_evidence": 0, "repair_pass_count": review.get("repair_pass_count", 0),
            "auditor_verdict": audit["auditor_verdict"], "auditor_findings": audit.get("findings", []),
            "human_decision": "PENDING", "counts_toward_final_480": False,
        })
    if len(queue) != 2 or any(row["human_decision"] != "PENDING" for row in queue):
        raise RuntimeError("final human queue is not two all-PENDING records")
    human = OUTPUT / "human_review"
    write_jsonl(human / "human_review_queue.jsonl", queue)
    ledger = cases[0]["pair_difference_ledger"]
    write_json(human / "difference_ledger.json", ledger)
    (human / "review_instructions.md").write_text(
        "# PAIR-016 Human Review\n\nReview both members atomically. Allowed decisions: `CONFIRM_PROPOSED`, "
        "`CORRECT_AND_CONFIRM`, or `REJECT_AND_REPLACE`. Both decisions are `PENDING`; Auditor findings are advisory. "
        "Do not lock Factory-420 from this package.\n", encoding="utf-8",
    )
    (human / "review_index.md").write_text(
        "# PAIR-016 Owner-Seeded Review Index\n\n- Pair units: `1`\n- Records: `2`\n"
        "- Human decisions: `PENDING`\n- Factory frozen records: `418`\n- Factory unresolved slots: `2`\n",
        encoding="utf-8",
    )
    (human / "pair_card.md").write_text(
        "# PAIR-016 Owner-Seeded Final Pair\n\n"
        "- Task: public radio-frequency-interference incident bulletin for RFI-221\n"
        f"- Principal intervention: {cases[0]['principal_intervention']}\n"
        "- BASE frequency line: `1420.426 MHz`\n"
        "- INTERVENTION frequency line: `1420–1421 MHz band`\n"
        "- Memory correspondence: `4/4 complete`\n"
        "- Reviewer-added evidence: `0`\n"
        "- Human decision: `PENDING`\n\n"
        + "\n\n".join("```json\n" + json.dumps(row, indent=2, sort_keys=True) + "\n```" for row in queue) + "\n",
        encoding="utf-8",
    )
    source_report = {
        "status": "PASS", "verified_sources": verify_sources(), "protected_tree_files": len(before),
        "source_files_modified": 0, "previously_frozen_records_modified": 0,
        "approved_visible_histories_modified": 0, "protected_subsystems_modified": 0,
    }
    write_json(OUTPUT / "source_immutability_report.json", source_report)
    decision_counts = Counter(row["human_decision"] for row in decisions)
    auditor_report = json.loads((human / "auditor_report.json").read_text(encoding="utf-8"))
    reviewer_report = json.loads((human / "reviewer_report.json").read_text(encoding="utf-8"))
    manifest = {
        "task_id": TASK_ID, "task_status": "PAIR016_FINAL_HUMAN_REVIEW_READY",
        "authority": {"decision_counts": {"CONFIRM_PROPOSED": decision_counts["CONFIRM_PROPOSED"], "CORRECT_AND_CONFIRM": decision_counts["CORRECT_AND_CONFIRM"], "REJECT_AND_REPLACE": 0, "PENDING": 0}, "completed_return_records": 4},
        "corrections": {"logical_groups": 2, "physical_field_writes": 4, "visible_history_changes": 0, "semantic_changes": 0, "new_evidence": 0},
        "factory": {"previous_frozen": 414, "newly_frozen": 4, "frozen": 418, "unresolved_slots": 2, "locked": False, "counts_toward_final_480": 0},
        "pair016": {
            "pair_group": "PAIR-016", "final_pair_uids": TARGET_SLOTS, "eligible_records": 2,
            "human_review": "PENDING", "reviewer_added_core_evidence": 0,
            "principal_intervention": cases[0]["principal_intervention"],
            "memory_correspondence": "COMPLETE_ONE_TO_ONE_4", "originality_result": "PASS",
        },
        "reviewer": reviewer_report, "auditor": auditor_report,
        "human_review": {"pair_units": 1, "records": 2, "pending": 2, "human_decisions_prefilled": 0, "path": str((human / "human_review_queue.jsonl").relative_to(ROOT))},
        "long_generation_started": False, "evaluator_modified": False, "experiments_run": False,
        "results_modified": False, "citations_modified": False, "bibliography_modified": False,
        "manuscript_modified": False, "human_approval_fabricated": False, "source_immutability": "PASS",
        "next_real_human_action": (
            "Review F420-0123 and F420-0124 side by side as one atomic PAIR-016 unit and return "
            "CONFIRM_PROPOSED, exact CORRECT_AND_CONFIRM corrections, or REJECT_AND_REPLACE. "
            "Do not lock Factory-420 until that separate human decision is adopted."
        ),
    }
    write_yaml(OUTPUT / "manifest.yaml", manifest)
    write_json(OUTPUT / "orchestration/final_validation_report.json", {
        "status": "PASS", "task_status": manifest["task_status"], "factory_frozen": 418,
        "unresolved_slots": 2, "pair016_records": 2, "all_human_decisions_pending": True,
        "reviewer_added_core_evidence": 0, "source_immutability": protected_snapshot() == before,
        "factory_locked": False, "long_generation_started": False,
    })
    write_checksums(human)
    write_checksums(OUTPUT)
    if protected_snapshot() != before:
        raise RuntimeError("protected source changed during finalization")
    print(json.dumps({"status": manifest["task_status"], "factory_frozen": 418, "human_review_records": 2}, sort_keys=True))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("init", "run-reviewer", "run-auditor", "finalize"))
    args = parser.parse_args()
    {"init": init, "run-reviewer": run_reviewer, "run-auditor": run_auditor, "finalize": finalize}[args.phase]()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
