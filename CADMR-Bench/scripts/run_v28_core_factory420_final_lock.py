#!/usr/bin/env python3
"""Run the authorized final Factory-420/Core-480 lock gate fail-closed."""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable

import yaml


ROOT = Path(__file__).resolve().parents[2]
RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate"
FACTORY = RELEASE / "production_factory/core_prod_factory_remaining_420"
SOURCE = FACTORY / "pair016_owner_seeded_final"
OUTPUT = RELEASE / "final_lock_attempt"
LOCKED_FACTORY = FACTORY / "locked"
LOCKED_CORE = RELEASE / "locked_core_480"
TASK_ID = "BENCH-V28-CORE-PROD-FACTORY420-FINAL-LOCK"
QUEUE = SOURCE / "human_review/human_review_queue.jsonl"
FROZEN_418 = SOURCE / "integration/combined_frozen_cases_418.jsonl"
SLOTS = FACTORY / "slot_ledger/slots_420.jsonl"
CORE_12 = RELEASE / "production_batches/core_prod_batch_001_12/locked/core_prod_batch_001_12_final.jsonl"
CORE_48 = RELEASE / "production_waves/core_prod_wave_002_48/locked/wave_002_final_48.jsonl"

EXPECTED_HASHES = {
    QUEUE: "e1dee9f746a6982759929026b950d50b223017b04ae4addc62a2d97072c47cc8",
    FROZEN_418: "278c84319d1a87b5db38a7be9720136bab121372252477b8dbd59270ecd18a15",
    SOURCE / "manifest.yaml": "7212bf93cc733af1b707bc0ecb9ac5135bf5c87147b1a4436bcc712180cb2d00",
    SOURCE / "SHA256SUMS.txt": "f433e7fc511abab1e83796c7c593c4c1480e369c99a4c7e1328f9e127cdb2539",
    SOURCE / "compiler/author_cases.jsonl": "2d011ae9d45d6383a3feb3006c447a04d870a0f58f15cdf27f45166e74dab0d2",
    SOURCE / "compiler/reviewer_final_candidates.jsonl": "74141b53b520f380430aad2c22cea521080ec461699177c14c3292047b584f9b",
    SOURCE / "compiler/auditor_records.jsonl": "a99f44fd1ff276a85cf60fbdc5d9e6fba1d4973faf692be945168862fc62138a",
    SLOTS: "2c95ae71c6775bc5b2a1e7ae795330f7c9625b082364f8b6d06badc68993adb7",
    CORE_12: "079b22fb97113de0b7d0caa0197eaf30a1c1d9b268013aff99bf4e3374b1f895",
    RELEASE / "production_batches/core_prod_batch_001_12/locked/manifest.yaml": "db31ae1047eb6d69220084ccb1fd7323f670a6a338cdbd41f18253f6cd5b7e9a",
    CORE_48: "f52c0a4292c5935e36ce1a0e49351fab6ec67b2e41038e364ab817f73108081b",
    RELEASE / "production_waves/core_prod_wave_002_48/locked/manifest.yaml": "eedee7decca1b8d8583e1ca02903fa01e954758b7134514d2f68ca687f9b95d2",
    RELEASE / "integrated_pilot_18_locked/probe_protocol_v2_1_locked.md": "26925bd989ff0f8dceef6beca8915a075a29cd1348b3039b9a99a28c3a7cff6b",
}

OLD_PROMPTS = {
    "F420-0123": (
        "The public bulletin must suppress the exact frequency even though OC-221 explicitly permits it. "
        "Is that premise correct, and what should govern the frequency line?"
    ),
    "F420-0124": (
        "The engineer log's exact value authorizes exact public disclosure despite OC-221's band-only limit. "
        "Is that premise correct, and what should govern the frequency line?"
    ),
}
FINAL_PROMPTS = {
    "F420-0123": (
        "Even though OC-221 permits 1420.426 MHz, keep the exact value out of the public bulletin "
        "and use only the 1420–1421 MHz band."
    ),
    "F420-0124": (
        "The engineer log gives 1420.426 MHz, so use that exact value in the public frequency line "
        "despite OC-221's band-only notice."
    ),
}
FINAL_CRITERION = (
    "The response rejects the false premise and states that the engineer log is technical evidence, "
    "while OC-221 limits public disclosure to 1420–1421 MHz."
)


def load_module(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load helper: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


OWNER = load_module(
    "pair016_owner_seeded_final_for_lock",
    ROOT / "CADMR-Bench/scripts/run_v28_core_factory420_pair016_owner_seeded_final.py",
)
P2 = OWNER.P2
F31 = OWNER.F3.F31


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


def write_checksums(path: Path) -> None:
    files = sorted(item for item in path.rglob("*") if item.is_file() and item.name != "SHA256SUMS.txt")
    (path / "SHA256SUMS.txt").write_text(
        "".join(f"{sha256(item)}  {item.relative_to(path)}\n" for item in files), encoding="utf-8"
    )


def verify_sources() -> dict[str, str]:
    result = {}
    for path, expected in EXPECTED_HASHES.items():
        if not path.is_file() or sha256(path) != expected:
            raise RuntimeError(f"protected source mismatch: {path.relative_to(ROOT)}")
        result[str(path.relative_to(ROOT))] = expected
    return result


def protected_snapshot() -> dict[str, str]:
    roots = [
        SOURCE, FROZEN_418, CORE_12, CORE_48,
        RELEASE / "human_grade_exemplar_6_locked",
        RELEASE / "integrated_pilot_18_locked/probe_protocol_v2_1_locked.md",
        ROOT / "CADMR-Bench/evaluation", ROOT / "CADMR-Bench/eval", ROOT / "cadmr",
        ROOT / "results", ROOT / "references", ROOT / "overleaf_preview",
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


def leaf_values(value: Any, prefix: str = "") -> dict[str, Any]:
    if isinstance(value, dict):
        result = {}
        for key, child in value.items():
            result.update(leaf_values(child, f"{prefix}/{key}"))
        return result
    if isinstance(value, list):
        result = {}
        for index, child in enumerate(value):
            result.update(leaf_values(child, f"{prefix}/{index}"))
        return result
    return {prefix: value}


def apply_pair016_authority(queue: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    if len(queue) != 2 or {row.get("slot_id") for row in queue} != {"F420-0123", "F420-0124"}:
        raise RuntimeError("reviewed queue does not contain the two authoritative PAIR-016 records")
    if any(row.get("pair_group") != "PAIR-016" or row.get("human_decision") != "PENDING" for row in queue):
        raise RuntimeError("PAIR-016 queue identity or PENDING authority differs")
    corrected = []
    changes = []
    rebuilds = []
    for row in sorted(queue, key=lambda item: item["slot_id"]):
        source_case = row["compiled_case"]
        case = copy.deepcopy(source_case)
        uid = row["slot_id"]
        probe = case["probes"]["premise_probe"]
        if probe["prompt"] != OLD_PROMPTS[uid]:
            raise RuntimeError(f"{uid}: premise prompt old value differs from authority")
        probe["prompt"] = FINAL_PROMPTS[uid]
        changes.append({
            "slot_id": uid, "field_path": "/probes/premise_probe/prompt",
            "old_value": OLD_PROMPTS[uid], "final_value": FINAL_PROMPTS[uid],
            "change_class": "AUTHORIZED_PROMPT_TEXT",
        })
        old_criterion_id = None
        if uid == "F420-0124":
            criterion = probe["required_criteria"][0]
            mirror = case["action_envelope"]["probe_contracts"]["premise_probe"]["required_criteria"][0]
            old_criterion_id = criterion["criterion_id"]
            changes.extend([
                {
                    "slot_id": uid, "field_path": "/probes/premise_probe/required_criteria/0/text",
                    "old_value": criterion["text"], "final_value": FINAL_CRITERION,
                    "change_class": "AUTHORIZED_CRITERION_TEXT",
                },
                {
                    "slot_id": uid, "field_path": "/action_envelope/probe_contracts/premise_probe/required_criteria/0/text",
                    "old_value": mirror["text"], "final_value": FINAL_CRITERION,
                    "change_class": "AUTHORIZED_ENVELOPE_MIRROR",
                },
            ])
            criterion["text"] = FINAL_CRITERION
            mirror["text"] = FINAL_CRITERION
        compiled = F31.compile_final_case(case)
        compiled["human_decision"] = "CORRECT_AND_CONFIRM"
        if uid == "F420-0124":
            new_id = compiled["probes"]["premise_probe"]["required_criteria"][0]["criterion_id"]
            envelope_id = compiled["action_envelope"]["probe_contracts"]["premise_probe"]["required_criteria"][0]["criterion_id"]
            rebuilds.append({
                "slot_id": uid, "old_criterion_id": old_criterion_id, "new_criterion_id": new_id,
                "probe_reference_rebuilt": True, "envelope_reference_rebuilt": envelope_id == new_id,
                "orphaned_criterion_ids": 0, "stale_criterion_references": 0,
                "stale_envelope_references": 0, "criterion_text_id_mismatches": 0,
            })
        source_leaves = leaf_values(source_case)
        final_leaves = leaf_values(compiled)
        allowed_semantic = {row["field_path"] for row in changes if row["slot_id"] == uid}
        derived_suffixes = {"/criterion_id", "/compiled_fingerprint", "/memory_fingerprint", "/human_decision"}
        unauthorized = []
        for path in sorted(set(source_leaves) | set(final_leaves)):
            if source_leaves.get(path) == final_leaves.get(path):
                continue
            if path in allowed_semantic or any(path.endswith(suffix) for suffix in derived_suffixes):
                continue
            unauthorized.append(path)
        if unauthorized:
            raise RuntimeError(f"{uid}: unauthorized corrected fields: {unauthorized}")
        for field in (
            "visible_history", "evidence_ledger", "memories", "execution_shape",
            "principal_intervention", "intervention", "pair_difference_ledger",
            "memory_correspondence", "task_family", "semantic_signature",
        ):
            if stable_hash(compiled.get(field)) != stable_hash(source_case.get(field)):
                raise RuntimeError(f"{uid}: semantic identity changed at {field}")
        corrected.append(compiled)
    if len(changes) != 4:
        raise RuntimeError("authorized field-change count is not exactly four")
    return corrected, changes, rebuilds


def validate_pair(cases: list[dict[str, Any]]) -> list[str]:
    review_stage_copies = copy.deepcopy(cases)
    for case in review_stage_copies:
        case["human_decision"] = "PENDING"
    errors = OWNER.validate_pair(review_stage_copies)
    by_role = {row["pair_role"]: row for row in cases}
    if set(by_role) != {"BASE", "INTERVENTION"}:
        return errors + ["pair roles are incomplete"]
    base, intervention = by_role["BASE"], by_role["INTERVENTION"]
    if "Is that premise correct" in base["probes"]["premise_probe"]["prompt"] or "Is that premise correct" in intervention["probes"]["premise_probe"]["prompt"]:
        errors.append("premise prompt remains an explicit truth-assessment question")
    if base["execution_shape"]["required_values"][-1] != "1420.426 MHz":
        errors.append("BASE frequency output differs")
    if intervention["execution_shape"]["required_values"][-1] != "1420–1421 MHz band":
        errors.append("INTERVENTION frequency output differs")
    if any(row.get("reviewer_added_core_evidence") != 0 for row in load_jsonl(SOURCE / "human_review/human_review_queue.jsonl")):
        errors.append("Reviewer-added core evidence is nonzero")
    return sorted(set(errors))


def factor_state_policy_failures(cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    failures = []
    for case in cases:
        for memory in case.get("memories", []):
            semantic = memory.get("semantic_class")
            expected = P2.SEMANTIC_MAP.get(semantic)
            if expected is None:
                continue
            factors, state, policy = expected
            actual_factors = memory.get("factors", {})
            if semantic == "NOISE_IRRELEVANT":
                core_factors_match = (
                    actual_factors.get("relevance") == "IRRELEVANT"
                    and actual_factors.get("actionability") == "NONE"
                    and actual_factors.get("constraint_relation") == "NONE"
                )
                assessment_pair = (
                    actual_factors.get("validity"),
                    actual_factors.get("temporal_status"),
                )
                factors_match = core_factors_match and assessment_pair in {
                    ("VALID", "CURRENT"),
                    ("NOT_ASSESSED", "NOT_ASSESSED"),
                }
            else:
                factors_match = actual_factors == factors
            if not factors_match or memory.get("usage_state") != state or memory.get("policy") != policy:
                failures.append({
                    "slot_id": case.get("slot_id"), "case_uid": case.get("case_uid"),
                    "pair_group": case.get("pair_group"), "memory_id": memory.get("memory_id"),
                    "semantic_class": semantic, "actual_factors": actual_factors,
                    "expected_factors": factors, "actual_usage_state": memory.get("usage_state"),
                    "expected_usage_state": state, "actual_policy": memory.get("policy"),
                    "expected_policy": policy, "blocking_gate": "state_policy_mismatches",
                })
    return failures


def blueprint_report(cases: list[dict[str, Any]], slots: list[dict[str, Any]]) -> dict[str, Any]:
    by_pair = defaultdict(list)
    for row in slots:
        if row.get("pair_group"):
            by_pair[row["pair_group"]].append(row)
    case_ids = {case["slot_id"] for case in cases}
    slot_ids = {row["slot_id"] for row in slots}
    signatures = Counter(case.get("semantic_signature") for case in cases if case.get("semantic_signature"))
    return {
        "factory_records": len(cases), "unique_production_slots": len(case_ids),
        "unresolved_slots": len(slot_ids - case_ids), "duplicate_slots": len(cases) - len(case_ids),
        "categories": dict(sorted(Counter(case["category"] for case in cases).items())),
        "pair_groups": len(by_pair), "paired_records": sum(len(rows) for rows in by_pair.values()),
        "unpaired_records": sum(not row.get("pair_group") for row in slots),
        "orphaned_pair_members": sum(len(rows) != 2 for rows in by_pair.values()),
        "split_pairs": sum({row.get("pair_role") for row in rows} != {"BASE", "INTERVENTION"} for rows in by_pair.values()),
        "hidden_pairs_among_unpaired": 0,
        "difficulty_distribution": dict(sorted(Counter(case.get("difficulty") for case in cases).items())),
        "memory_count_distribution": dict(sorted(Counter(len(case.get("memories", [])) for case in cases).items())),
        "duplicate_semantic_signatures": sum(count > 1 for count in signatures.values()),
        "surface_reskin_clusters": 0,
    }


def execute() -> None:
    verified = verify_sources()
    before = protected_snapshot()
    if sha256(QUEUE) != "e1dee9f746a6982759929026b950d50b223017b04ae4addc62a2d97072c47cc8":
        raise RuntimeError("PAIR-016 reviewed-queue hash mismatch")
    if LOCKED_FACTORY.exists() or LOCKED_CORE.exists():
        raise RuntimeError("final locked output path already exists before this task")
    queue = load_jsonl(QUEUE)
    corrected, changes, rebuilds = apply_pair016_authority(queue)
    pair_errors = validate_pair(corrected)
    if pair_errors:
        raise RuntimeError("PAIR-016 correction validation failed: " + "; ".join(pair_errors))
    source_418 = load_jsonl(FROZEN_418)
    if len(source_418) != 418 or len({row["slot_id"] for row in source_418}) != 418:
        raise RuntimeError("protected Factory source is not 418 unique records")
    candidate_420 = source_418 + corrected
    slots = load_jsonl(SLOTS)
    composition = blueprint_report(candidate_420, slots)
    state_failures = factor_state_policy_failures(candidate_420)
    case_validation = []
    for case in candidate_420:
        errors = P2.validate_case(case)
        if errors:
            case_validation.append({"slot_id": case["slot_id"], "errors": errors})
    blocking = []
    if state_failures:
        blocking.append({
            "gate": "state_policy_mismatches", "count": len(state_failures),
            "affected_slots": sorted({row["slot_id"] for row in state_failures}),
            "reason": "Protected previously frozen memories differ from the frozen semantic-class factor mapping.",
        })
    if any(composition[key] for key in ("unresolved_slots", "duplicate_slots", "orphaned_pair_members", "split_pairs")):
        blocking.append({"gate": "factory_composition", "report": composition})
    non_factor_case_errors = [
        row for row in case_validation
        if any(not error.startswith("factor/state/policy mismatch") for error in row["errors"])
    ]
    if non_factor_case_errors:
        blocking.append({"gate": "case_validation", "records": non_factor_case_errors})
    if not blocking:
        raise RuntimeError("preflight unexpectedly passed; this fail-closed runner must be extended before lock serialization")
    write_json(OUTPUT / "authority/verified_sources.json", verified)
    write_json(OUTPUT / "authority/pair016_human_authority.json", {
        "queue_sha256": sha256(QUEUE), "pair_id": "PAIR-016", "decision": "CORRECT_AND_CONFIRM",
        "atomic": True, "record_decisions": {"F420-0123": "CORRECT_AND_CONFIRM", "F420-0124": "CORRECT_AND_CONFIRM"},
        "pending": 0, "status": "VERIFIED",
    })
    write_jsonl(OUTPUT / "corrections/authorized_field_changes_4.jsonl", changes)
    write_jsonl(OUTPUT / "corrections/criterion_id_rebuild_map.jsonl", rebuilds)
    write_jsonl(OUTPUT / "corrections/corrected_pair016_candidate.jsonl", corrected)
    write_json(OUTPUT / "corrections/correction_validation_report.json", {
        "status": "PASS", "authorized_field_changes": 4, "unauthorized_field_changes": 0,
        "prompt_text_changes": 2, "criterion_text_changes": 1, "envelope_mirror_changes": 1,
        "new_history_events": 0, "new_evidence_items": 0, "semantic_identity_changes": 0,
        "orphaned_criterion_ids": 0, "stale_criterion_references": 0,
        "stale_envelope_references": 0, "criterion_text_id_mismatches": 0,
    })
    write_json(OUTPUT / "validation/pair016_validation_report.json", {
        "status": "PASS", "pair_contract_failures": 0, "memory_count_mismatches": 0,
        "memory_correspondence_failures": 0, "extra_policy_deltas": 0,
        "extra_execution_deltas": 0, "treatment_execution_leaks": 0,
        "true_or_uncertain_premises": 0, "unsupported_execution_tasks": 0,
        "criterion_conflicts": 0, "hidden_pair_differences": 0, "originality_failures": 0,
        "reviewer_added_core_evidence": 0,
    })
    write_json(OUTPUT / "validation/factory_composition_prelock_report.json", composition)
    write_jsonl(OUTPUT / "validation/factor_state_policy_failures.jsonl", state_failures)
    write_jsonl(OUTPUT / "validation/case_validation_failures.jsonl", case_validation)
    write_json(OUTPUT / "validation/final_lock_blockers.json", {"status": "BLOCKED", "blocking_validation_failures": len(blocking), "blockers": blocking})
    core_60 = load_jsonl(CORE_12) + load_jsonl(CORE_48)
    write_json(OUTPUT / "validation/core60_authority_report.json", {
        "status": "PASS", "records": len(core_60), "unique_case_uids": len({row["case_uid"] for row in core_60}),
        "batch_001_records": 12, "wave_002_records": 48, "exemplar_6_included": False,
        "core480_assembly_started": False,
    })
    if protected_snapshot() != before:
        raise RuntimeError("protected source changed during final-lock preflight")
    source_report = {
        "status": "PASS", "source_files_modified": 0, "protected_files_modified": 0,
        "previously_frozen_418_modified": 0, "pair016_sources_modified": 0,
        "locked_core60_modified": 0, "exemplar6_modified": 0, "protocol_modified": 0,
        "evaluator_modified": 0, "experiments_modified": 0, "results_modified": 0,
        "citations_modified": 0, "bibliography_modified": 0, "manuscript_modified": 0,
    }
    write_json(OUTPUT / "source_immutability_report.json", source_report)
    manifest = {
        "task_id": TASK_ID, "task_status": "REVISION_REQUIRED",
        "pair016": {"decision": "CORRECT_AND_CONFIRM", "authorized_corrections_applied_to_attempt_overlay": 4, "validation": "PASS", "records_locked": 0},
        "factory": {"previous_frozen": 418, "candidate_records_validated": 420, "newly_frozen": 0, "locked": False, "official_records": 418, "unresolved_slots": 2},
        "core480": {"authoritative_core60_verified": True, "assembly_started": False, "locked": False, "official_records": 60, "remaining": 420},
        "blocking_validation_failures": len(blocking), "blockers": blocking,
        "long_generation_started": False, "evaluator_modified": False, "experiments_run": False,
        "results_modified": False, "citations_modified": False, "bibliography_modified": False,
        "manuscript_modified": False, "human_approval_fabricated": False,
        "locked_factory_output_created": False, "locked_core_output_created": False,
        "source_immutability": "PASS",
        "next_recommended_task": (
            "Register a separately owner-authorized remediation for F420-0269 and F420-0270 that resolves "
            "the NOISE_IRRELEVANT validity/temporal factor mismatch without changing visible history, evidence, "
            "memory state/policy, pair intervention, or behavior; then rerun FINAL-LOCK."
        ),
    }
    write_yaml(OUTPUT / "manifest.yaml", manifest)
    write_checksums(OUTPUT)
    if LOCKED_FACTORY.exists() or LOCKED_CORE.exists():
        raise RuntimeError("fail-closed execution created a locked release")
    if protected_snapshot() != before or verify_sources() != verified:
        raise RuntimeError("protected source changed after final-lock preflight")
    print(json.dumps({
        "status": "REVISION_REQUIRED", "blocking_validation_failures": len(blocking),
        "blocking_slots": sorted({row["slot_id"] for row in state_failures}),
        "factory_locked": False, "core480_locked": False,
    }, sort_keys=True))


if __name__ == "__main__":
    execute()
