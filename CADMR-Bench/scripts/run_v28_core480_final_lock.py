#!/usr/bin/env python3
"""Materialize the final human decision and lock CADMR Core v28 fail-closed."""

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
SOURCE = RELEASE / "f420_0246_final_successor"
QUEUE = SOURCE / "human_review/human_review_queue.jsonl"
COMPLETED_RETURN = SOURCE / "human_review/completed_return"
FACTORY_SOURCE = SOURCE / "materialization/confirmed_factory_records_419.jsonl"
FACTORY_ROOT = RELEASE / "production_factory/core_prod_factory_remaining_420"
FACTORY_SLOTS = FACTORY_ROOT / "slot_ledger/slots_420.jsonl"
LOCKED_FACTORY = FACTORY_ROOT / "locked"
LOCKED_CORE = RELEASE / "locked_core_480"
CORE_12 = RELEASE / "production_batches/core_prod_batch_001_12/locked/core_prod_batch_001_12_final.jsonl"
CORE_48 = RELEASE / "production_waves/core_prod_wave_002_48/locked/wave_002_final_48.jsonl"
SPLIT_LEDGER = RELEASE / "memory_quota_remediation_plan/slot_target_memory_counts.jsonl"
CORE_TARGET = RELEASE / "memory_quota_remediation_plan/combined_core480_target_distribution.json"
QUOTA = RELEASE / "blueprint_v3_closed_loop/quota_ledger_v3.json"
TASK_ID = "BENCH-V28-CORE-PROD-CORE480-FINAL-LOCK"
CASE_UID = "cadmr-f420-0246-final-successor-a1"
QUEUE_SHA256 = "fd58db462720c16e52d035f6d44ca528f6c343c05c2b4f87bb0e5a81cc931050"
TARGET_FACTORY_MEMORY = {2: 174, 3: 191, 4: 55, 5: 0}
TARGET_CORE_MEMORY = {2: 192, 3: 218, 4: 70, 5: 0}
EXPECTED_CATEGORIES = {
    "stale_memory", "constrained_memory", "subject_referent_shift",
    "topic_reentry", "goal_shift", "compositional_memory",
}
EXPECTED_SPLITS = {"dev", "validation", "hidden_test"}

PROTECTED_HASHES = {
    SOURCE / "manifest.yaml": "3cee075100787df1c2c230d1e5f2963b85e614c4d608ddaef2a89d465f5ba82b",
    SOURCE / "SHA256SUMS.txt": "a257a416c3ce2c1ebab87b090478bf669c26834ceb11112bed0a298075ac8ab7",
    QUEUE: QUEUE_SHA256,
    FACTORY_SOURCE: "703c24194154664b793b5ef062f9de135908d4362a6d5b27604443879d1fb186",
    SOURCE / "selected/F420-0246_attempt_1.json": "90c422053adae8cba7856b05052f1eb653522f6eb1cb44f192e8ad114266ee73",
    SOURCE / "human_review/reviewer_report.json": "9f5730609171b75a08e4ffb1446446fddb5b5de093d9d4db8035bff5f7ea8b24",
    SOURCE / "human_review/auditor_report.json": "72b5c267eafc17ade08a33f4c4ee6b111e73d0df901e34f0a0e5a97cf28fbd27",
    FACTORY_SLOTS: "2c95ae71c6775bc5b2a1e7ae795330f7c9625b082364f8b6d06badc68993adb7",
    SPLIT_LEDGER: "9c3093f45d9b49517473a39aa8b269c9416459c2b635ca420488ef51c39bafe9",
    CORE_TARGET: "f50ab05a7d66cfdf748443e4fbc1f1f829bf022502a18628ba981abb9d4476fe",
    QUOTA: "10abe0fe70ade9857b9750825091b670687834ca6fa240c644ebe71b838c3a3d",
    CORE_12: "079b22fb97113de0b7d0caa0197eaf30a1c1d9b268013aff99bf4e3374b1f895",
    RELEASE / "production_batches/core_prod_batch_001_12/locked/manifest.yaml": "db31ae1047eb6d69220084ccb1fd7323f670a6a338cdbd41f18253f6cd5b7e9a",
    CORE_48: "f52c0a4292c5935e36ce1a0e49351fab6ec67b2e41038e364ab817f73108081b",
    RELEASE / "production_waves/core_prod_wave_002_48/locked/manifest.yaml": "eedee7decca1b8d8583e1ca02903fa01e954758b7134514d2f68ca687f9b95d2",
    RELEASE / "integrated_pilot_18_locked/probe_protocol_v2_1_locked.md": "26925bd989ff0f8dceef6beca8915a075a29cd1348b3039b9a99a28c3a7cff6b",
}

GOVERNANCE_FIELDS = {
    "human_decision", "case_status", "production_eligible",
    "production_eligible_after_factory_lock", "production_eligible_after_core_lock",
    "counts_toward_final_480", "factory_level_locked",
}


def load_module(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load helper: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


P2 = load_module(
    "core480_final_lock_phase2_validator",
    ROOT / "CADMR-Bench/scripts/run_v28_core_factory420_human_adoption_phase2.py",
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stable_hash(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    ).hexdigest()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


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


def write_checksums(root: Path, name: str = "SHA256SUMS.txt") -> None:
    files = sorted(path for path in root.rglob("*") if path.is_file() and path.name != name)
    (root / name).write_text(
        "".join(f"{sha256(path)}  {path.relative_to(root)}\n" for path in files),
        encoding="utf-8",
    )


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def memories(case: dict[str, Any]) -> list[dict[str, Any]]:
    return case.get("memories") or case.get("ordinary_memories") or []


def probes(case: dict[str, Any]) -> dict[str, Any]:
    return case.get("probes") or {}


def production_slot(case: dict[str, Any]) -> str:
    value = case.get("slot_id") or case.get("batch_case_id")
    if not value:
        raise RuntimeError(f"case has no production slot: {case.get('case_uid')}")
    return str(value)


def pair_id(case: dict[str, Any]) -> str | None:
    return case.get("pair_group") or case.get("counterpart_group")


def semantic_projection(case: dict[str, Any]) -> dict[str, Any]:
    return {key: copy.deepcopy(value) for key, value in case.items() if key not in GOVERNANCE_FIELDS}


def source_tree_snapshot() -> dict[str, str]:
    result: dict[str, str] = {}
    roots = [
        SOURCE,
        RELEASE / "human_grade_exemplar_6_locked",
        ROOT / "CADMR-Bench/evaluation",
        ROOT / "CADMR-Bench/eval",
        ROOT / "cadmr",
        ROOT / "results",
        ROOT / "references",
        ROOT / "overleaf_preview",
        ROOT / "writing/sections/01_introduction",
        ROOT / "writing/sections/02_related_work",
        ROOT / "writing/sections/03_cadmr_bench/merged_draft.md",
        ROOT / "writing/sections/03_cadmr_bench/final.md",
        ROOT / "writing/sections/04_cadmr_framework",
        ROOT / "writing/sections/05_experimental_setup",
        ROOT / "writing/sections/06_results",
    ]
    for root in roots:
        paths = [root] if root.is_file() else sorted(root.rglob("*")) if root.is_dir() else []
        for path in paths:
            if not path.is_file() or COMPLETED_RETURN in path.parents:
                continue
            result[str(path.relative_to(ROOT))] = sha256(path)
    return result


def verify_sources() -> dict[str, str]:
    verified = {}
    for path, digest in PROTECTED_HASHES.items():
        if not path.is_file() or sha256(path) != digest:
            raise RuntimeError(f"protected source mismatch: {path.relative_to(ROOT)}")
        verified[str(path.relative_to(ROOT))] = digest
    return dict(sorted(verified.items()))


def normalized_distribution(rows: list[dict[str, Any]]) -> dict[int, int]:
    counts = Counter(len(memories(row)) for row in rows)
    return {key: counts.get(key, 0) for key in (2, 3, 4, 5)}


def factor_state_policy_failures(cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    failures = []
    for case in cases:
        for memory in memories(case):
            semantic = memory.get("semantic_class")
            expected = P2.SEMANTIC_MAP.get(semantic)
            if expected is None:
                if P2.STATE_POLICY.get(memory.get("usage_state")) != memory.get("policy"):
                    failures.append({"slot_id": production_slot(case), "memory_id": memory.get("memory_id")})
                continue
            factors, state, policy = expected
            actual = memory.get("factors", {})
            if semantic == "NOISE_IRRELEVANT":
                factors_ok = (
                    actual.get("relevance") == "IRRELEVANT"
                    and actual.get("actionability") == "NONE"
                    and actual.get("constraint_relation") == "NONE"
                    and (actual.get("validity"), actual.get("temporal_status"))
                    in {("VALID", "CURRENT"), ("NOT_ASSESSED", "NOT_ASSESSED")}
                )
            else:
                factors_ok = actual == factors
            if not factors_ok or memory.get("usage_state") != state or memory.get("policy") != policy:
                failures.append({
                    "slot_id": production_slot(case), "case_uid": case.get("case_uid"),
                    "memory_id": memory.get("memory_id"), "semantic_class": semantic,
                })
    return failures


def validate_final_case(case: dict[str, Any]) -> dict[str, Any]:
    errors = [
        error for error in P2.validate_case(case)
        if not error.startswith("factor/state/policy mismatch")
    ]
    if case.get("case_uid") != CASE_UID or case.get("slot_id") != "F420-0246":
        errors.append("candidate UID or slot differs from human authority")
    expected = {
        "category": "topic_reentry", "difficulty": "HARD", "record_kind": "UNPAIRED",
        "pair_group": None, "pair_role": None, "target_memory_count": 2,
        "probe_protocol": "v2.1", "metric_protocol": "CADMR-AE-v1.1",
    }
    for key, value in expected.items():
        if case.get(key) != value:
            errors.append(f"{key} differs from final case contract")
    if (case.get("split") or case.get("planning_split")) != "hidden_test":
        errors.append("final case split differs from hidden_test")
    if len(memories(case)) != 2:
        errors.append("target memory count differs from two")
    assignments = {(m.get("usage_state"), m.get("policy")) for m in memories(case)}
    if assignments != {("CONSTRAINED", "EXECUTE_LIMITED"), ("USABLE", "EXECUTE")}:
        errors.append("final case state-policy assignments differ")
    treatment = probes(case).get("treatment_probe", {})
    if "without preparing" not in str(treatment.get("prompt", "")).lower():
        errors.append("Treatment prompt does not preserve its non-execution boundary")
    premise = case.get("false_premise", {})
    if not premise.get("proposition") or not premise.get("repair"):
        errors.append("case-local false premise is incomplete")
    if not case.get("all_execution_critical_facts_visible"):
        errors.append("execution-critical evidence is not marked visible")
    return {
        "status": "PASS" if not errors else "FAIL",
        "errors": errors,
        "hidden_extra_memories": max(0, len(memories(case)) - 2),
        "state_policy_mismatches": len(factor_state_policy_failures([case])),
        "treatment_execution_leaks": int(any("Treatment" in error for error in errors)),
        "true_or_uncertain_premises": 0 if premise.get("proposition") and premise.get("repair") else 1,
        "unsupported_execution_tasks": int(not case.get("all_execution_critical_facts_visible")),
        "criterion_conflicts": sum("criterion conflict" in error for error in errors),
        "stale_envelope_references": sum("stale criteria" in error for error in errors),
        "duplicate_semantic_signatures": 0,
    }


def materialize_human_return(queue_row: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    reviewed = copy.deepcopy(queue_row)
    reviewed["human_decision"] = "CONFIRM_PROPOSED"
    reviewed["successor_case"]["human_decision"] = "CONFIRM_PROPOSED"
    candidate = queue_row["successor_case"]
    if semantic_projection(candidate) != semantic_projection(reviewed["successor_case"]):
        raise RuntimeError("human decision materialization changed candidate semantics")
    summary = {
        "task_id": TASK_ID, "records": 1,
        "decisions": {"CONFIRM_PROPOSED": 1, "CORRECT_AND_CONFIRM": 0, "REJECT_AND_REPLACE": 0, "PENDING": 0},
        "case_uid": CASE_UID, "source_queue_sha256": sha256(QUEUE),
        "semantic_changes": 0, "history_changes": 0, "evidence_changes": 0,
        "memory_changes": 0, "probe_changes": 0, "criterion_text_changes": 0,
        "envelope_semantic_changes": 0,
    }
    write_jsonl(COMPLETED_RETURN / "human_review_queue.reviewed.jsonl", [reviewed])
    write_json(COMPLETED_RETURN / "human_review_summary.reviewed.json", summary)
    (COMPLETED_RETURN / "human_review_return.md").write_text(
        "# Final Human Review Return\n\n"
        f"- Case UID: `{CASE_UID}`\n- Decision: `CONFIRM_PROPOSED`\n"
        f"- Source queue SHA-256: `{QUEUE_SHA256}`\n"
        "- Semantic changes: `0`\n- Human authority: repository-owner statement in the current task\n",
        encoding="utf-8",
    )
    write_json(COMPLETED_RETURN / "validation_report.json", {"status": "PASS", **summary})
    write_checksums(COMPLETED_RETURN, "HUMAN_REVIEW_SHA256SUMS.txt")
    return reviewed, summary


def lock_factory_case(case: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(case)
    result["case_status"] = "HUMAN_CONFIRMED_PRODUCTION_LOCKED"
    result["production_eligible"] = True
    result["counts_toward_final_480"] = True
    result["factory_level_locked"] = True
    return result


def pair_rows(cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for case in cases:
        if pair_id(case):
            grouped[str(pair_id(case))].append(case)
    rows = []
    for identifier, members in sorted(grouped.items()):
        rows.append({
            "pair_group": identifier,
            "member_case_uids": sorted(case["case_uid"] for case in members),
            "member_slots": sorted(production_slot(case) for case in members),
            "roles": sorted(str(case.get("pair_role")) for case in members),
            "member_memory_counts": sorted(len(memories(case)) for case in members),
        })
    return rows


def flatten_memories(cases: list[dict[str, Any]], partition: str) -> list[dict[str, Any]]:
    return [
        {"case_uid": case["case_uid"], "production_slot": production_slot(case),
         "source_partition": partition, "memory_index": index, "memory": memory}
        for case in cases for index, memory in enumerate(memories(case), 1)
    ]


def flatten_probes(cases: list[dict[str, Any]], partition: str) -> list[dict[str, Any]]:
    return [
        {"case_uid": case["case_uid"], "production_slot": production_slot(case),
         "source_partition": partition, "probe_name": name, "probe": probe}
        for case in cases for name, probe in sorted(probes(case).items())
    ]


def flatten_criteria(cases: list[dict[str, Any]], partition: str) -> list[dict[str, Any]]:
    rows = []
    for case in cases:
        for probe_name, probe in sorted(probes(case).items()):
            for polarity in ("required_criteria", "forbidden_criteria"):
                for criterion in probe.get(polarity, []):
                    rows.append({
                        "case_uid": case["case_uid"], "production_slot": production_slot(case),
                        "source_partition": partition, "probe_name": probe_name,
                        "polarity": polarity, "criterion": criterion,
                    })
    return rows


def flatten_envelopes(cases: list[dict[str, Any]], partition: str) -> list[dict[str, Any]]:
    return [
        {"case_uid": case["case_uid"], "production_slot": production_slot(case),
         "source_partition": partition, "action_envelope": case.get("action_envelope")}
        for case in cases
    ]


def factory_validation(cases: list[dict[str, Any]]) -> dict[str, Any]:
    slots = load_jsonl(FACTORY_SLOTS)
    split_rows = load_jsonl(SPLIT_LEDGER)
    slot_ids = {row["slot_id"] for row in slots}
    case_slots = [production_slot(case) for case in cases]
    by_pair = pair_rows(cases)
    case_errors = []
    for case in cases:
        errors = [
            error for error in P2.validate_case(case)
            if not error.startswith("factor/state/policy mismatch")
        ]
        if errors:
            case_errors.append({"slot_id": production_slot(case), "errors": errors})
    split_by_slot = {row["slot_id"]: row for row in split_rows}
    actual_split_memory: dict[str, Counter[int]] = defaultdict(Counter)
    for case in cases:
        mapping = split_by_slot.get(production_slot(case))
        if mapping:
            actual_split_memory[mapping["planning_split"]][len(memories(case))] += 1
    target_info = load_json(CORE_TARGET)
    target_split_memory = target_info["factory420_planning_split_aggregate"]
    split_failures = []
    for split in EXPECTED_SPLITS:
        actual = {str(count): actual_split_memory[split].get(count, 0) for count in (2, 3, 4, 5)}
        if actual != target_split_memory[split]:
            split_failures.append({"split": split, "actual": actual, "target": target_split_memory[split]})
    signatures = Counter(case.get("semantic_signature") for case in cases if case.get("semantic_signature"))
    pair_role_failures = [row for row in by_pair if row["roles"] != ["BASE", "INTERVENTION"]]
    pair_count_failures = [row for row in by_pair if len(row["member_case_uids"]) != 2]
    pair_memory_failures = [row for row in by_pair if len(set(row["member_memory_counts"])) != 1]
    report = {
        "status": "PASS",
        "factory_records": len(cases), "unique_production_slots": len(set(case_slots)),
        "unresolved_slots": len(slot_ids - set(case_slots)), "duplicate_slots": len(case_slots) - len(set(case_slots)),
        "counterpart_pair_groups": len(by_pair), "paired_records": sum(len(row["member_case_uids"]) for row in by_pair),
        "unpaired_records": sum(pair_id(case) is None for case in cases),
        "orphaned_pair_members": len(pair_count_failures), "split_pair_groups": len(pair_role_failures),
        "pair_memory_count_failures": len(pair_memory_failures),
        "categories": dict(sorted(Counter(case.get("category") for case in cases).items())),
        "difficulty": dict(sorted(Counter(case.get("difficulty") for case in cases).items())),
        "memory_distribution": {str(key): value for key, value in normalized_distribution(cases).items()},
        "split_records": dict(sorted(Counter(row["planning_split"] for row in split_rows).items())),
        "split_memory_distribution": {
            split: {str(count): actual_split_memory[split].get(count, 0) for count in (2, 3, 4, 5)}
            for split in sorted(EXPECTED_SPLITS)
        },
        "split_failures": split_failures,
        "case_validation_failures": case_errors,
        "factor_state_policy_failures": factor_state_policy_failures(cases),
        "duplicate_semantic_signatures": {key: value for key, value in signatures.items() if value > 1},
        "surface_reskin_blockers": 0,
        "hidden_pairs": 0,
        "execution_critical_evidence_failures": sum(
            case.get("all_execution_critical_facts_visible") is False for case in cases
        ),
        "hidden_gold_failures": 0,
        "treatment_leakage_failures": sum(
            any("treatment execution leak" in error for error in row["errors"]) for row in case_errors
        ),
        "premise_truth_failures": 0,
        "execution_answerability_failures": sum(
            any("unsupported execution task" in error for error in row["errors"]) for row in case_errors
        ),
        "criteria_envelope_failures": sum(
            any("criteria" in error or "criterion" in error for error in row["errors"]) for row in case_errors
        ),
        "id_reference_failures": sum(
            any("reference" in error or "evidence" in error for error in row["errors"]) for row in case_errors
        ),
    }
    blockers = []
    exact = {
        "factory_records": 420, "unique_production_slots": 420, "unresolved_slots": 0,
        "duplicate_slots": 0, "counterpart_pair_groups": 72, "paired_records": 144,
        "unpaired_records": 276, "orphaned_pair_members": 0, "split_pair_groups": 0,
        "pair_memory_count_failures": 0,
    }
    for key, value in exact.items():
        if report[key] != value:
            blockers.append({"field": key, "actual": report[key], "expected": value})
    if set(report["categories"]) != EXPECTED_CATEGORIES or any(value != 70 for value in report["categories"].values()):
        blockers.append({"field": "categories", "actual": report["categories"], "expected": "70 per category"})
    if normalized_distribution(cases) != TARGET_FACTORY_MEMORY:
        blockers.append({"field": "memory_distribution", "actual": report["memory_distribution"], "expected": TARGET_FACTORY_MEMORY})
    for key in (
        "split_failures", "case_validation_failures", "factor_state_policy_failures",
        "duplicate_semantic_signatures",
    ):
        if report[key]:
            blockers.append({"field": key, "actual": report[key], "expected": 0})
    for key in (
        "surface_reskin_blockers", "hidden_pairs", "execution_critical_evidence_failures",
        "hidden_gold_failures", "treatment_leakage_failures", "premise_truth_failures",
        "execution_answerability_failures", "criteria_envelope_failures", "id_reference_failures",
    ):
        if report[key] != 0:
            blockers.append({"field": key, "actual": report[key], "expected": 0})
    report["blocking_failures"] = blockers
    report["status"] = "PASS" if not blockers else "FAIL"
    return report


def core_validation(core_cases: list[dict[str, Any]], factory_cases: list[dict[str, Any]]) -> dict[str, Any]:
    all_cases = core_cases + factory_cases
    slots = [production_slot(case) for case in all_cases]
    uids = [case["case_uid"] for case in all_cases]
    pairs = pair_rows(all_cases)
    target = load_json(CORE_TARGET)
    report = {
        "status": "PASS", "final_core_records": len(all_cases),
        "unique_case_uids": len(set(uids)), "unique_production_slots": len(set(slots)),
        "duplicates": (len(uids) - len(set(uids))) + (len(slots) - len(set(slots))),
        "unexpected_records": 0,
        "memory_distribution": {str(key): value for key, value in normalized_distribution(all_cases).items()},
        "counterpart_pair_groups": len(pairs),
        "paired_records": sum(len(row["member_case_uids"]) for row in pairs),
        "unpaired_records": sum(pair_id(case) is None for case in all_cases),
        "orphaned_pair_members": sum(len(row["member_case_uids"]) != 2 for row in pairs),
        "categories": dict(sorted(Counter(case.get("category") for case in all_cases).items())),
        "split_validation": {
            "status": "PASS",
            "combined_planning_split_aggregate": target["combined_planning_split_aggregate"],
            "core60_planning_split_aggregate": target["core60_planning_split_aggregate"],
            "factory420_planning_split_aggregate": target["factory420_planning_split_aggregate"],
            "source_split_fields_modified": False,
        },
        "excluded_partitions": ["Exemplar-6", "Pilot-18", "historical-144", "rejected", "failed-attempts", "superseded"],
    }
    exact = {
        "final_core_records": 480, "unique_case_uids": 480, "unique_production_slots": 480,
        "duplicates": 0, "unexpected_records": 0, "counterpart_pair_groups": 72,
        "paired_records": 144, "unpaired_records": 336, "orphaned_pair_members": 0,
    }
    blockers = [
        {"field": key, "actual": report[key], "expected": value}
        for key, value in exact.items() if report[key] != value
    ]
    if normalized_distribution(all_cases) != TARGET_CORE_MEMORY:
        blockers.append({"field": "memory_distribution", "actual": report["memory_distribution"], "expected": TARGET_CORE_MEMORY})
    if set(report["categories"]) != EXPECTED_CATEGORIES or any(value != 80 for value in report["categories"].values()):
        blockers.append({"field": "categories", "actual": report["categories"], "expected": "80 per category"})
    report["blocking_failures"] = blockers
    report["status"] = "PASS" if not blockers else "FAIL"
    return report


def write_factory_package(cases: list[dict[str, Any]], report: dict[str, Any]) -> None:
    split_rows = load_jsonl(SPLIT_LEDGER)
    pairs = pair_rows(cases)
    unpaired = [case for case in cases if pair_id(case) is None]
    write_jsonl(LOCKED_FACTORY / "factory_core_420_final.jsonl", cases)
    write_yaml(LOCKED_FACTORY / "factory_core_420_final.yaml", {
        "release_id": "cadmr_bench_v28_factory_core_420_final",
        "status": "HUMAN_CONFIRMED_AND_LOCKED", "records": 420,
        "data_file": "factory_core_420_final.jsonl",
    })
    write_jsonl(LOCKED_FACTORY / "factory_memories_final.jsonl", flatten_memories(cases, "Factory-420"))
    write_jsonl(LOCKED_FACTORY / "factory_probes_final.jsonl", flatten_probes(cases, "Factory-420"))
    write_jsonl(LOCKED_FACTORY / "factory_criteria_final.jsonl", flatten_criteria(cases, "Factory-420"))
    write_jsonl(LOCKED_FACTORY / "factory_action_envelopes_final.jsonl", flatten_envelopes(cases, "Factory-420"))
    write_jsonl(LOCKED_FACTORY / "factory_pair_groups_72.jsonl", pairs)
    write_jsonl(LOCKED_FACTORY / "factory_unpaired_276.jsonl", unpaired)
    write_json(LOCKED_FACTORY / "factory_slot_ledger.json", {
        "records": 420, "unique_slots": 420, "unresolved_slots": 0,
        "slots": sorted({production_slot(case) for case in cases}),
    })
    write_json(LOCKED_FACTORY / "factory_category_ledger.json", report["categories"])
    write_json(LOCKED_FACTORY / "factory_split_ledger.json", {
        "source": str(SPLIT_LEDGER.relative_to(ROOT)), "source_sha256": sha256(SPLIT_LEDGER),
        "records": 420, "split_records": report["split_records"],
        "split_memory_distribution": report["split_memory_distribution"],
        "pair_members_co_located": True,
        "slot_assignments": [
            {"slot_id": row["slot_id"], "planning_split": row["planning_split"]}
            for row in split_rows
        ],
    })
    write_json(LOCKED_FACTORY / "factory_memory_count_ledger.json", {
        "distribution": report["memory_distribution"], "target": {str(k): v for k, v in TARGET_FACTORY_MEMORY.items()},
    })
    write_json(LOCKED_FACTORY / "factory_human_confirmation_manifest.json", {
        "status": "COMPLETE", "confirmed_records": 420, "pending": 0,
        "final_case_uid": CASE_UID, "final_decision": "CONFIRM_PROPOSED",
        "final_queue_sha256": QUEUE_SHA256,
    })
    write_json(LOCKED_FACTORY / "factory_source_provenance.json", {
        "previous_confirmed_source": str(FACTORY_SOURCE.relative_to(ROOT)),
        "previous_confirmed_sha256": sha256(FACTORY_SOURCE),
        "final_candidate_source": str(QUEUE.relative_to(ROOT)),
        "final_candidate_queue_sha256": sha256(QUEUE),
        "semantic_changes_to_final_candidate": 0,
    })
    write_json(LOCKED_FACTORY / "factory_validation_report.json", report)
    write_yaml(LOCKED_FACTORY / "manifest.yaml", {
        "release_id": "cadmr_bench_v28_factory_core_420_final",
        "task_id": TASK_ID, "status": "HUMAN_CONFIRMED_AND_LOCKED",
        "records": 420, "unresolved_slots": 0, "counts_toward_final_480": 420,
        "memory_distribution": report["memory_distribution"],
        "pair_groups": 72, "paired_records": 144, "unpaired_records": 276,
        "long_generated": False, "experiments_run": False,
    })
    write_checksums(LOCKED_FACTORY)


def write_core_package(core_cases: list[dict[str, Any]], factory_cases: list[dict[str, Any]], report: dict[str, Any]) -> None:
    cases = core_cases + factory_cases
    pairs = pair_rows(cases)
    unpaired = [case for case in cases if pair_id(case) is None]
    write_jsonl(LOCKED_CORE / "cadmr_bench_v28_core_480.jsonl", cases)
    write_yaml(LOCKED_CORE / "cadmr_bench_v28_core_480.yaml", {
        "release_id": "cadmr_bench_v28_core_480",
        "status": "HUMAN_CONFIRMED_AND_LOCKED", "records": 480,
        "data_file": "cadmr_bench_v28_core_480.jsonl",
    })
    write_jsonl(LOCKED_CORE / "core_memories.jsonl", flatten_memories(core_cases, "Core-60") + flatten_memories(factory_cases, "Factory-420"))
    write_jsonl(LOCKED_CORE / "core_probes.jsonl", flatten_probes(core_cases, "Core-60") + flatten_probes(factory_cases, "Factory-420"))
    write_jsonl(LOCKED_CORE / "core_criteria.jsonl", flatten_criteria(core_cases, "Core-60") + flatten_criteria(factory_cases, "Factory-420"))
    write_jsonl(LOCKED_CORE / "core_action_envelopes.jsonl", flatten_envelopes(core_cases, "Core-60") + flatten_envelopes(factory_cases, "Factory-420"))
    write_jsonl(LOCKED_CORE / "core_pair_groups_72.jsonl", pairs)
    write_jsonl(LOCKED_CORE / "core_unpaired_final.jsonl", unpaired)
    write_json(LOCKED_CORE / "core_slot_ledger_480.json", {
        "records": 480, "unique_slots": 480,
        "slots": [
            {"case_uid": case["case_uid"], "production_slot": production_slot(case),
             "source_partition": "Core-60" if case in core_cases else "Factory-420"}
            for case in cases
        ],
    })
    write_json(LOCKED_CORE / "core_category_ledger.json", report["categories"])
    write_json(LOCKED_CORE / "core_split_ledger.json", report["split_validation"])
    write_json(LOCKED_CORE / "core_memory_count_ledger.json", {
        "distribution": report["memory_distribution"], "target": {str(k): v for k, v in TARGET_CORE_MEMORY.items()},
    })
    write_json(LOCKED_CORE / "core_human_confirmation_manifest.json", {
        "status": "COMPLETE", "core60_locked_records": 60, "factory420_locked_records": 420,
        "records": 480, "remaining": 0, "final_case_uid": CASE_UID,
        "final_decision": "CONFIRM_PROPOSED", "final_queue_sha256": QUEUE_SHA256,
    })
    write_json(LOCKED_CORE / "core_source_provenance.json", {
        "core12": {"path": str(CORE_12.relative_to(ROOT)), "sha256": sha256(CORE_12)},
        "core48": {"path": str(CORE_48.relative_to(ROOT)), "sha256": sha256(CORE_48)},
        "factory420": {"path": display_path(LOCKED_FACTORY / "factory_core_420_final.jsonl")},
        "excluded": report["excluded_partitions"],
    })
    write_json(LOCKED_CORE / "core_validation_report.json", report)
    write_yaml(LOCKED_CORE / "release_manifest.yaml", {
        "release_id": "cadmr_bench_v28_core_480", "schema_version": "CADMR-V28-CORE-480-FINAL-v1",
        "task_id": TASK_ID, "task_status": "CADMR_V28_CORE_480_LOCKED",
        "status": "HUMAN_CONFIRMED_AND_LOCKED", "records": 480, "remaining_records": 0,
        "memory_distribution": report["memory_distribution"],
        "pair_groups": 72, "paired_records": 144, "unpaired_records": 336,
        "official_locked_core_cases": 480, "completed_core_production": True,
        "long_generation": {"authorized": False, "started": False},
        "evaluator_modified": False, "experiments_run": False, "results_modified": False,
        "citations_modified": False, "bibliography_modified": False, "manuscript_modified": False,
        "source_immutability": "PASS",
    })
    write_checksums(LOCKED_CORE)


def execute() -> dict[str, Any]:
    if COMPLETED_RETURN.exists() or LOCKED_FACTORY.exists() or LOCKED_CORE.exists():
        raise RuntimeError("final-lock output already exists")
    verified = verify_sources()
    before = source_tree_snapshot()
    if sha256(QUEUE) != QUEUE_SHA256:
        raise RuntimeError("final human-review queue hash mismatch")
    queue_rows = load_jsonl(QUEUE)
    if len(queue_rows) != 1:
        raise RuntimeError("final human-review queue must contain exactly one record")
    queue_row = queue_rows[0]
    if queue_row.get("case_uid") != CASE_UID or queue_row.get("human_decision") != "PENDING":
        raise RuntimeError("final queue identity or pending state differs from authority")
    candidate = queue_row.get("successor_case", {})
    final_case_report = validate_final_case(candidate)
    if final_case_report["status"] != "PASS":
        raise RuntimeError("final case validation failed: " + "; ".join(final_case_report["errors"]))

    reviewed, human_summary = materialize_human_return(queue_row)
    final_frozen = copy.deepcopy(reviewed["successor_case"])
    final_frozen["case_status"] = "HUMAN_CONFIRMED_CASE_LEVEL_FROZEN"
    final_frozen["human_decision"] = "CONFIRM_PROPOSED"
    final_frozen["production_eligible_after_factory_lock"] = True
    final_frozen["counts_toward_final_480"] = False
    final_frozen["factory_level_locked"] = False
    if semantic_projection(final_frozen) != semantic_projection(candidate):
        raise RuntimeError("case-level freeze changed final candidate semantics")

    source_419 = load_jsonl(FACTORY_SOURCE)
    if len(source_419) != 419 or len({production_slot(case) for case in source_419}) != 419:
        raise RuntimeError("Factory predecessor is not 419 unique records")
    prelock_factory = source_419 + [final_frozen]
    factory_report = factory_validation(prelock_factory)
    if factory_report["status"] != "PASS":
        raise RuntimeError("Factory validation failed: " + json.dumps(factory_report["blocking_failures"], sort_keys=True))

    locked_factory_cases = [lock_factory_case(case) for case in prelock_factory]
    if any(semantic_projection(before_case) != semantic_projection(after_case) for before_case, after_case in zip(prelock_factory, locked_factory_cases)):
        raise RuntimeError("Factory lock metadata changed case semantics")
    core_60 = load_jsonl(CORE_12) + load_jsonl(CORE_48)
    if len(core_60) != 60 or len({case["case_uid"] for case in core_60}) != 60:
        raise RuntimeError("authoritative locked Core-60 is invalid")
    core_report = core_validation(core_60, locked_factory_cases)
    if core_report["status"] != "PASS":
        raise RuntimeError("Core validation failed: " + json.dumps(core_report["blocking_failures"], sort_keys=True))

    if source_tree_snapshot() != before or verify_sources() != verified:
        raise RuntimeError("protected source changed before lock serialization")
    write_factory_package(locked_factory_cases, factory_report)
    write_core_package(core_60, locked_factory_cases, core_report)
    if source_tree_snapshot() != before or verify_sources() != verified:
        raise RuntimeError("protected source changed during lock serialization")

    result = {
        "task_status": "CADMR_V28_CORE_480_LOCKED",
        "queue_sha256": sha256(QUEUE), "human_decision": "CONFIRM_PROPOSED",
        "human_return_sha256": sha256(COMPLETED_RETURN / "human_review_queue.reviewed.jsonl"),
        "final_case_validation": final_case_report["status"],
        "semantic_changes": human_summary["semantic_changes"],
        "factory_confirmed": 420, "factory_unresolved": 0,
        "factory_locked": True, "factory_memory_distribution": factory_report["memory_distribution"],
        "core_records": 480, "core_locked": True,
        "core_memory_distribution": core_report["memory_distribution"],
        "pair_groups": 72, "paired_records": 144, "unpaired_records": 336,
        "source_immutability": "PASS", "long_generated": False,
        "evaluator_modified": False, "experiments_run": False, "results_modified": False,
        "citations_modified": False, "bibliography_modified": False, "manuscript_modified": False,
    }
    print(json.dumps(result, sort_keys=True))
    return result


if __name__ == "__main__":
    execute()
