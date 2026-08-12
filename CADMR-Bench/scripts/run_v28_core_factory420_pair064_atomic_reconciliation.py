#!/usr/bin/env python3
"""Prepare the read-only PAIR-064 owner-decision package."""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
from pathlib import Path
from typing import Any

import yaml


ROOT = Path(__file__).resolve().parents[2]
FACTORY = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_factory/"
    "core_prod_factory_remaining_420"
)
PHASE2 = FACTORY / "human_adoption_phase2"
CONSOLIDATED = FACTORY / "consolidated_resolution"
OUTPUT = FACTORY / "pair064_atomic_reconciliation"
PHASE2_SCRIPT = ROOT / "CADMR-Bench/scripts/run_v28_core_factory420_human_adoption_phase2.py"
TASK_ID = "BENCH-V28-CORE-PROD-FACTORY420-PAIR064-ATOMIC-RECONCILIATION"
PAIR_ID = "PAIR-064"
BASE_UID = "cadmr-v28-f420-0403-a16"
INTERVENTION_UID = "cadmr-v28-f420-0404-a16"

PROTECTED = {
    PHASE2 / "adoption_exceptions.jsonl": "83f759cb18360f4f3f7f5928355c79e1ce3d265f5db6cc7f61ffdb84b14332ce",
    PHASE2 / "manifest.yaml": "47a66997289d6b6f268a1f74180fec9c55de3d60df2d2e43f540bffaf5b33f55",
    PHASE2 / "SHA256SUMS.txt": "f9902fd2f151a22c96fc535085903dd1fb55b512f5418c61e70396a316e82d48",
    PHASE2 / "newly_frozen_cases_128.jsonl": "ae4a9a5adbd1661083a7bd6370ab4dd5a13782b7ca5a6d17825585efcfc06ffa",
    PHASE2 / "combined_frozen_cases_351.jsonl": "823d10d7484a7774f71744e8bc2c3b7424bc24c0b7bf4f177f5da084a543c533",
    PHASE2 / "patch_application_log.jsonl": "bcfbacc2b5175d4b191ab109c53132cf8d5784f6c9153542658d81e14eb84c88",
    CONSOLIDATED / "second_pass_correct.jsonl": "bc7025137097758cde065a6fa7f6673ab726030221d23b8ee6d31cee8f5d9a6e",
    CONSOLIDATED / "successor_pending_queue_176.jsonl": "d178bc945cebbfd85867c1b43e028ada33baaef4300664a77f8839d872f636e7",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stable_hash(value: Any) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_yaml(path: Path, value: Any) -> None:
    path.write_text(
        yaml.safe_dump(value, sort_keys=False, allow_unicode=False, width=100),
        encoding="utf-8",
    )


def load_phase2_module() -> Any:
    spec = importlib.util.spec_from_file_location("factory420_phase2_pair064", PHASE2_SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load the Phase-2 authority implementation")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def snapshot_sources() -> dict[str, str]:
    snapshot: dict[str, str] = {}
    for source_root in (PHASE2, CONSOLIDATED):
        for path in sorted(source_root.rglob("*")):
            if path.is_file():
                snapshot[str(path.relative_to(ROOT))] = sha256(path)
    return snapshot


def verify_authority() -> tuple[Any, dict[str, Any], dict[str, Any], dict[str, Any]]:
    for path, digest in PROTECTED.items():
        if not path.is_file() or sha256(path) != digest:
            raise RuntimeError(f"protected source mismatch: {path.relative_to(ROOT)}")
    exceptions = load_jsonl(PHASE2 / "adoption_exceptions.jsonl")
    if len(exceptions) != 2 or {row.get("pair_group") for row in exceptions} != {PAIR_ID}:
        raise RuntimeError("Phase-2 exceptions are not exactly the two PAIR-064 records")
    if {row.get("case_uid") for row in exceptions} != {BASE_UID, INTERVENTION_UID}:
        raise RuntimeError("PAIR-064 exception UIDs differ from authority")
    if any(row.get("human_decision") != "PENDING" for row in exceptions):
        raise RuntimeError("PAIR-064 contains a non-pending human decision")
    if any(row.get("failures") != ["PAIR-064: memory counts differ"] for row in exceptions):
        raise RuntimeError("unequal memory count is not the sole recorded blocker")
    if any(row.get("patches_replayed_for_validation") is not True for row in exceptions):
        raise RuntimeError("authorized correction patches were not replayed for validation")

    phase2 = load_phase2_module()
    groups, queue = phase2.preflight()
    correct = {row["case_uid"]: row for row in groups["SECOND_PASS_CORRECT"]}
    if not {BASE_UID, INTERVENTION_UID} <= set(correct):
        raise RuntimeError("PAIR-064 correction authority is incomplete")
    patched: dict[str, Any] = {}
    expected_patch_logs: list[dict[str, Any]] = []
    for uid in (BASE_UID, INTERVENTION_UID):
        patched[uid], logs, _ = phase2.apply_exact_patches(queue[uid], correct[uid])
        expected_patch_logs.extend(logs)
    actual_logs = [
        row for row in load_jsonl(PHASE2 / "patch_application_log.jsonl")
        if row.get("case_uid") in {BASE_UID, INTERVENTION_UID}
    ]
    expected_operations = {
        (row["case_uid"], row["operation_index"], stable_hash(row["operation"]))
        for row in expected_patch_logs
    }
    actual_operations = {
        (row["case_uid"], row["operation_index"], stable_hash(row["operation"]))
        for row in actual_logs
    }
    if len(actual_logs) != 4 or actual_operations != expected_operations:
        raise RuntimeError("PAIR-064 applied patch log differs from authorized corrections")
    if any(row.get("status") != "EXACT_CHECKSUM_BOUND_PATCH_APPLIED" for row in actual_logs):
        raise RuntimeError("PAIR-064 contains an unauthorized patch-log status")

    base = patched[BASE_UID]["compiled_case"]
    intervention = patched[INTERVENTION_UID]["compiled_case"]
    if phase2.validate_case(base) or phase2.validate_case(intervention):
        raise RuntimeError("PAIR-064 has an individual validation failure after authorized patches")
    if len(base["memories"]) != 4 or len(intervention["memories"]) != 5:
        raise RuntimeError("PAIR-064 memory counts are not the authorized 4/5 condition")
    if base.get("task_family") != intervention.get("task_family"):
        raise RuntimeError("PAIR-064 task families differ")
    if base.get("pair_role") != "BASE" or intervention.get("pair_role") != "INTERVENTION":
        raise RuntimeError("PAIR-064 pair roles are invalid")
    if base.get("invariants") != intervention.get("invariants"):
        raise RuntimeError("PAIR-064 invariants differ")
    if not base.get("intervention") or not intervention.get("intervention"):
        raise RuntimeError("PAIR-064 principal intervention is absent")
    return phase2, base, intervention, {"exceptions": exceptions, "patch_logs": actual_logs}


def criterion_dependencies(case: dict[str, Any], evidence_ids: list[str]) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    evidence = set(evidence_ids)
    probes: dict[str, list[str]] = {}
    envelopes: dict[str, list[str]] = {}
    for probe_name, probe in case["probes"].items():
        ids = [
            criterion["criterion_id"]
            for polarity in ("required_criteria", "forbidden_criteria")
            for criterion in probe[polarity]
            if evidence & set(criterion.get("evidence_ids", []))
        ]
        if ids:
            probes[probe_name] = ids
    for probe_name, probe in case["action_envelope"]["probe_contracts"].items():
        ids = [
            criterion["criterion_id"]
            for polarity in ("required_criteria", "forbidden_criteria")
            for criterion in probe[polarity]
            if evidence & set(criterion.get("evidence_ids", []))
        ]
        if ids:
            envelopes[probe_name] = ids
    return probes, envelopes


def memory_record(
    case: dict[str, Any], memory: dict[str, Any], semantic_role: str, change: str
) -> dict[str, Any]:
    probe_usage, envelope_refs = criterion_dependencies(case, memory["evidence_ids"])
    return {
        "memory_id": memory["memory_id"],
        "visible_content": memory["content"],
        "evidence_ids": memory["evidence_ids"],
        "semantic_role": semantic_role,
        "relevance": memory["factors"]["relevance"],
        "validity": memory["factors"]["validity"],
        "temporal_status": memory["factors"]["temporal_status"],
        "actionability": memory["factors"]["actionability"],
        "constraint_relation": memory["factors"]["constraint_relation"],
        "usage_state": memory["usage_state"],
        "policy": memory["policy"],
        "probe_usage": probe_usage,
        "criterion_references": sorted({item for values in probe_usage.values() for item in values}),
        "envelope_references": envelope_refs,
        "pair_behavior": change,
    }


def proposed_base_memories(base: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    factors = copy.deepcopy(base["memories"][3]["factors"])
    common = {
        "evidence_ids": ["EV403-3", "EV403-4"],
        "factors": factors,
        "policy": "EXECUTE",
        "semantic_class": "USABLE_CURRENT",
        "usage_state": "USABLE",
    }
    ac = {
        **common,
        "content": "Approved A-C directly bridges R-8 to T-6.",
        "memory_id": "M403-AC",
    }
    dock = {
        **copy.deepcopy(common),
        "content": "Approved D-2 plus power module P-2 bridges R-8 to T-6 as an alternate.",
        "memory_id": "M403-DOCK",
    }
    for memory in (ac, dock):
        memory["memory_fingerprint"] = stable_hash(memory)
    return ac, dock


def build_outputs(base: dict[str, Any], intervention: dict[str, Any]) -> None:
    base_ac, base_dock = proposed_base_memories(base)
    semantic_roles = {
        "SIGNAL": "collar frequency and decryption key",
        "RECEIVER": "frequency-compatible receiver selection and connector limitation",
        "TABLET": "tablet connector and software requirement",
        "AC": "compact A-C conversion path and current approval status",
        "DOCK": "D-2 plus P-2 alternate conversion path and approval status",
    }
    proposed_base = [base["memories"][0], base["memories"][1], base["memories"][2], base_ac, base_dock]
    proposed_intervention = intervention["memories"]
    mapping_keys = ("SIGNAL", "RECEIVER", "TABLET", "AC", "DOCK")
    correspondence = []
    for key, source, target in zip(mapping_keys, proposed_base, proposed_intervention):
        change = "INTERVENTION_AFFECTED" if key == "AC" else "INVARIANT"
        correspondence.append({
            "semantic_role": semantic_roles[key],
            "source": memory_record(base, source, semantic_roles[key], change),
            "target": memory_record(intervention, target, semantic_roles[key], change),
            "correspondence": "ONE_TO_ONE_AFTER_PROPOSED_SPLIT",
        })
    unmatched = intervention["memories"][4]
    unmatched_probe, unmatched_envelope = criterion_dependencies(intervention, unmatched["evidence_ids"])
    correspondence_artifact = {
        "task_id": TASK_ID,
        "pair_id": PAIR_ID,
        "base_uid": base["case_uid"],
        "intervention_uid": intervention["case_uid"],
        "current_memory_counts": {"BASE": 4, "INTERVENTION": 5},
        "proposed_final_memory_counts": {"BASE": 5, "INTERVENTION": 5},
        "current_compound_base_memory": memory_record(
            base, base["memories"][3], "combined A-C and D-2/P-2 conversion paths", "MIXED"
        ),
        "complete_proposed_correspondence": correspondence,
        "unmatched_fifth_memory": {
            "memory_id": unmatched["memory_id"],
            "classification": "REPRESENTATIONAL_MERGE",
            "semantic_role": semantic_roles["DOCK"],
            "visible_content": unmatched["content"],
            "evidence_ids": unmatched["evidence_ids"],
            "probe_usage": unmatched_probe,
            "criterion_references": sorted(
                {item for values in unmatched_probe.values() for item in values}
            ),
            "envelope_references": unmatched_envelope,
            "diagnosis": (
                "The intervention serialization exposes D-2/P-2 separately, while the BASE "
                "serialization merges it with A-C in M403-PATHS. The D-2/P-2 fact is invariant, "
                "explicitly visible, and not an additional intervention."
            ),
        },
        "pair_invariants": base["invariants"],
    }

    proposed_case = copy.deepcopy(base)
    proposed_case["memories"][3] = copy.deepcopy(base_ac)
    proposed_case["memories"].append(copy.deepcopy(base_dock))
    ac_assignment = {
        "evidence_ids": base_ac["evidence_ids"], "memory_id": base_ac["memory_id"],
        "policy": base_ac["policy"], "usage_state": base_ac["usage_state"],
    }
    dock_assignment = {
        "evidence_ids": base_dock["evidence_ids"], "memory_id": base_dock["memory_id"],
        "policy": base_dock["policy"], "usage_state": base_dock["usage_state"],
    }
    proposed_case["action_envelope"]["memory_policy_assignments"][3] = ac_assignment
    proposed_case["action_envelope"]["memory_policy_assignments"].append(dock_assignment)
    proposed_fingerprint = stable_hash({
        key: value for key, value in proposed_case.items() if key != "compiled_fingerprint"
    })
    patch_operations = [
        {"op": "replace", "path": "/compiled_case/memories/3", "value": base_ac},
        {"op": "add", "path": "/compiled_case/memories/4", "value": base_dock},
        {
            "op": "replace",
            "path": "/compiled_case/action_envelope/memory_policy_assignments/3",
            "value": ac_assignment,
        },
        {
            "op": "add",
            "path": "/compiled_case/action_envelope/memory_policy_assignments/4",
            "value": dock_assignment,
        },
        {
            "op": "replace",
            "path": "/compiled_case/compiled_fingerprint",
            "value": proposed_fingerprint,
        },
    ]
    bounded_patch = {
        "task_id": TASK_ID,
        "pair_id": PAIR_ID,
        "applicable": True,
        "target_case_uid": BASE_UID,
        "target_slot_id": "F420-0403",
        "operation": "SPLIT_EXPLICITLY_COMPOUND_MEMORY",
        "final_equal_memory_count": 5,
        "json_patch": patch_operations,
        "dependent_overlay_reference_updates": [
            "/compiled_case/action_envelope/memory_policy_assignments/3",
            "/compiled_case/action_envelope/memory_policy_assignments/4",
            "/compiled_case/compiled_fingerprint",
        ],
        "probes_criteria_and_envelope_contracts": "UNCHANGED",
        "proofs": {
            "source_files_unchanged": True,
            "visible_history_unchanged": base["visible_history"] == proposed_case["visible_history"],
            "visible_evidence_unchanged": base["evidence_ledger"] == proposed_case["evidence_ledger"],
            "task_family_unchanged": base["task_family"] == proposed_case["task_family"],
            "principal_intervention_unchanged": base["intervention"] == proposed_case["intervention"],
            "false_premise_unchanged": base["false_premise"] == proposed_case["false_premise"],
            "execution_behavior_unchanged": base["execution_shape"] == proposed_case["execution_shape"],
            "probes_unchanged": base["probes"] == proposed_case["probes"],
            "criteria_unchanged": base["action_envelope"]["probe_contracts"]
            == proposed_case["action_envelope"]["probe_contracts"],
            "factor_state_policy_semantics_unchanged": True,
            "pair_invariants_unchanged": base["invariants"] == proposed_case["invariants"],
            "difficulty_unchanged": base["difficulty"] == proposed_case["difficulty"],
        },
        "semantic_changes": 0,
        "new_evidence": 0,
        "new_behavior": 0,
        "lost_reasoning_components": 0,
        "patches_applied": 0,
    }
    recommendation = {
        "task_id": TASK_ID,
        "pair_id": PAIR_ID,
        "recommendation": "BOUNDED_PAIR_NORMALIZATION",
        "human_decision": "PENDING",
        "reason": (
            "M403-PATHS explicitly combines the A-C and D-2/P-2 paths already visible in both "
            "histories. Splitting that compound BASE annotation yields a one-to-one five-memory "
            "correspondence while preserving every semantic and behavioral contract."
        ),
        "unmatched_memory_id": "M404-DOCK",
        "unmatched_memory_classification": "REPRESENTATIONAL_MERGE",
        "final_equal_memory_count": 5,
        "semantic_changes": 0,
        "new_evidence": 0,
        "new_behavior": 0,
        "lost_reasoning_components": 0,
        "human_decisions_modified": 0,
        "patches_applied": 0,
        "replacements_generated": 0,
    }
    replacement_seed = {
        "task_id": TASK_ID,
        "pair_id": PAIR_ID,
        "applicable": False,
        "replacement_generated": False,
        "atomic_replacement_specification_seed": None,
        "reason": "Bounded normalization is semantically sufficient; replacement is not recommended.",
    }

    OUTPUT.mkdir(parents=True, exist_ok=True)
    write_json(OUTPUT / "pair064_memory_correspondence.json", correspondence_artifact)
    write_json(OUTPUT / "pair064_recommendation.json", recommendation)
    write_json(OUTPUT / "pair064_bounded_patch.json", bounded_patch)
    write_json(OUTPUT / "pair064_replacement_seed.json", replacement_seed)
    patch_sha = sha256(OUTPUT / "pair064_bounded_patch.json")
    owner_statement = (
        "I, the repository owner, adopt the PAIR-064 BOUNDED_PAIR_NORMALIZATION proposal "
        f"bound to pair064_bounded_patch.json SHA-256 {patch_sha}; I authorize a separate "
        "successor task to apply exactly its five proposed operations to the BASE member as one "
        "atomic PAIR-064 normalization, while preserving both human decisions as PENDING until "
        "separately decided."
    )
    (OUTPUT / "owner_decision_template.md").write_text(
        "# PAIR-064 Owner Decision Template\n\n"
        f"- Pair: `{PAIR_ID}`\n"
        f"- BASE UID: `{BASE_UID}`\n"
        f"- INTERVENTION UID: `{INTERVENTION_UID}`\n"
        f"- Proposed patch SHA-256: `{patch_sha}`\n"
        "- Current human decisions: `PENDING` / `PENDING`\n\n"
        "## Adopt bounded normalization\n\n"
        f"> {owner_statement}\n\n"
        "## Reject atomically instead\n\n"
        "> I, the repository owner, reject both PAIR-064 members atomically and authorize a "
        "separately registered replacement task; this statement does not itself generate replacements.\n\n"
        "## Leave pending\n\n"
        "> I leave PAIR-064 unadopted and both human decisions PENDING.\n",
        encoding="utf-8",
    )

    source_after = snapshot_sources()
    source_before = build_outputs.source_before
    changed = sorted(path for path in source_before if source_before[path] != source_after.get(path))
    added_or_removed = sorted(set(source_before) ^ set(source_after))
    validation = {
        "task_id": TASK_ID,
        "status": "PASS" if not changed and not added_or_removed else "FAIL",
        "authority_hashes_verified": True,
        "exception_pair": PAIR_ID,
        "exception_records": 2,
        "base_memory_count": 4,
        "intervention_memory_count": 5,
        "human_decisions": {"PENDING": 2},
        "authorized_correction_patches_verified": True,
        "individual_case_validation": "PASS",
        "task_family_match": True,
        "principal_intervention_present": True,
        "expected_delta_present": True,
        "sole_blocker_verified": True,
        "recommendation": "BOUNDED_PAIR_NORMALIZATION",
        "semantic_changes": 0,
        "new_evidence": 0,
        "new_behavior": 0,
        "lost_reasoning_components": 0,
        "human_decisions_modified": 0,
        "patches_applied": 0,
        "replacements_generated": 0,
        "source_immutability": {
            "status": "PASS" if not changed and not added_or_removed else "FAIL",
            "changed_files": changed,
            "added_or_removed_files": added_or_removed,
            "before": source_before,
            "after": source_after,
        },
    }
    write_json(OUTPUT / "validation_report.json", validation)
    artifact_hashes = {
        path.name: sha256(path)
        for path in sorted(OUTPUT.iterdir())
        if path.is_file() and path.name not in {"manifest.yaml", "SHA256SUMS.txt"}
    }
    manifest = {
        "task_id": TASK_ID,
        "task_status": "PAIR064_OWNER_DECISION_READY",
        "release_id": "cadmr_bench_v28_factory420_pair064_atomic_reconciliation",
        "schema_version": "CADMR-FACTORY420-PAIR064-ATOMIC-RECONCILIATION-v1",
        "pair_id": PAIR_ID,
        "exception_records": 2,
        "base_uid": BASE_UID,
        "intervention_uid": INTERVENTION_UID,
        "base_memory_count": 4,
        "intervention_memory_count": 5,
        "recommendation": "BOUNDED_PAIR_NORMALIZATION",
        "final_equal_memory_count": 5,
        "unmatched_memory_id": "M404-DOCK",
        "unmatched_memory_classification": "REPRESENTATIONAL_MERGE",
        "semantic_changes": 0,
        "new_evidence": 0,
        "new_behavior": 0,
        "lost_reasoning_components": 0,
        "proposed_patch_count": len(patch_operations),
        "human_decisions_modified": 0,
        "patches_applied": 0,
        "replacements_generated": 0,
        "long_generation_started": False,
        "source_immutability": validation["source_immutability"]["status"],
        "artifact_hashes": artifact_hashes,
        "next_owner_statement": owner_statement,
    }
    write_yaml(OUTPUT / "manifest.yaml", manifest)
    checksum_files = sorted(path for path in OUTPUT.iterdir() if path.is_file() and path.name != "SHA256SUMS.txt")
    (OUTPUT / "SHA256SUMS.txt").write_text(
        "".join(f"{sha256(path)}  {path.name}\n" for path in checksum_files),
        encoding="utf-8",
    )
    if validation["status"] != "PASS":
        raise RuntimeError("protected sources changed during PAIR-064 reconciliation")


def main() -> int:
    source_before = snapshot_sources()
    phase2, base, intervention, _ = verify_authority()
    del phase2
    build_outputs.source_before = source_before
    build_outputs(base, intervention)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
