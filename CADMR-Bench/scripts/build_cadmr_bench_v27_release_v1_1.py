#!/usr/bin/env python3
"""Fail-closed BENCH-T06R preflight for the CADMR-AE-v1.1 release."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import yaml


ROOT = Path(__file__).resolve().parents[2]
CANDIDATE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate"
FAILED = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144"
OUTPUT = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_release"
AUDIT = OUTPUT / "release_audit"

PROTECTED_INPUTS = {
    "factor_layer_freeze": (CANDIDATE / "factor_layer_freeze/factor_layer_freeze_manifest.yaml", "21b1ad6c7bf11e31cb3abf481cd762de887d61ab233d8a322c198701a3ed238d"),
    "rubric_layer_freeze": (CANDIDATE / "rubric_layer_freeze/rubric_layer_freeze_manifest.yaml", "d9a3a06eae2e981e89ae4397685a04d25adf2c276439fa8a28286ca94b0df597"),
    "rubric_implementation": (CANDIDATE / "dim2_rubric_final/implementation_manifest.yaml", "9e0eb25e8fdbd08bd38295e38d76dc3c1081f4cb1aa942c0aa83ded2a33473d7"),
    "final_case_plans": (CANDIDATE / "dim2_rubric_final/final_case_dimension_plans.json", "cfa24fb28a0f54ce92000bce59d9399052e5fd6298d8e5a224d6ecbbddae52e9"),
    "final_effective_rubrics": (CANDIDATE / "dim2_rubric_final/final_effective_rubrics.json", "17308c3f59535cd6f1c7200dbf07866a1b99db46ef1078749b2fc9909878e5b5"),
    "final_review_provenance": (CANDIDATE / "dim2_rubric_final/final_review_provenance.json", "37c1aaa9fdf9f372823138d4ff24a0ffce5d650855bddc0e9764d83740e80f3a"),
    "counterpart_audit": (CANDIDATE / "rubric_layer_freeze/final_counterpart_audit.json", "3668a2e36b29d0daed77f813aa10e0b0d20dd0d2d582b4ba05a9c592647bf1a6"),
    "metric_spec_v1_1": (ROOT / "CADMR-Bench/evaluation/protocol/action_envelope_metric_spec_v1_1.yaml", "e25af40eca1c378c3a8b59c598cca3e1046c6c7b0fe536a214f6bf53fd4c0259"),
    "dataset_contract_v1_1": (ROOT / "CADMR-Bench/evaluation/protocol/compositional_action_envelope_contract.yaml", "95a3d503182c726c6d72749f0234c21750b0f06590f287927eb4715afd0473f0"),
    "counterpart_contract_v1_1": (ROOT / "CADMR-Bench/evaluation/protocol/counterpart_policy_delta_contract.yaml", "6201565fd8b775ee228f2744b6f0a44a28de462067450c4f60e883e3ea4ca8a0"),
    "metric_manifest_v1_1": (ROOT / "CADMR-Bench/evaluation/protocol/metric_version_manifest_v1_1.yaml", "243b0d71667122644489eaf26706028aff4d50101e87aea989c00c5eac54a4bf"),
    "failed_projection_audit": (FAILED / "build_audits/action_envelope_projection_audit.json", "531887ec8e9eec4d3fed59c30ba7b4fa47a76cf6aad5001e2d6c91bddeeba98b"),
    "failed_mapping_queue": (FAILED / "build_audits/mapping_issue_queue.json", "13eef2fc3986ea412efa1a29a5e6ca460906cd98197db8355390255e3cbce1b5"),
    "failed_composition_preflight": (FAILED / "build_audits/composition_preflight.json", "ed8a3ed4b4cff3003066a9bbd92aeb6caed0e9916938f41d5733434871614e8a"),
    "failed_input_audit": (FAILED / "build_audits/input_checksum_audit.json", "7f302a49f26f53e22b3bc6b5bbba72bc9525a0ef39095f6b9cc0e16f18fc5412"),
    "failed_release_status": (FAILED / "release_status.yaml", "3a15d6313c7552d06f23549cc36ff246fdac9530e19fb0ce3840a4ab519ae5a2"),
}

PROHIBITED_FINAL_OUTPUTS = [
    "cadmr_bench_v27_core_144_full_internal.json",
    "cadmr_bench_v27_core_144_full_internal.jsonl",
    "cadmr_bench_v27_core_144_dev_internal.json",
    "cadmr_bench_v27_core_144_validation_internal.json",
    "cadmr_bench_v27_core_144_hidden_test_internal.json",
    "hidden_test_gold_sealed.json",
    "release_split_assignments.csv",
    "cadmr_bench_v27_core_144_dev.json",
    "cadmr_bench_v27_core_144_validation.json",
    "cadmr_bench_v27_core_144_hidden_test.json",
    "release_manifest.yaml",
    "release_checksums.sha256",
]


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise RuntimeError(f"expected JSON object: {path}")
    return value


def read_yaml(path: Path) -> dict[str, Any]:
    value = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise RuntimeError(f"expected YAML mapping: {path}")
    return value


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_yaml(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(value, sort_keys=False, allow_unicode=False), encoding="utf-8")


def verify_manifest_artifacts(manifest_path: Path) -> list[dict[str, Any]]:
    manifest = read_yaml(manifest_path)
    results = []
    for item in manifest.get("generated_artifacts", manifest.get("artifacts", [])):
        path = ROOT / item["path"]
        actual = sha256_file(path) if path.exists() else None
        results.append({
            "manifest": str(manifest_path.relative_to(ROOT)),
            "path": item["path"],
            "expected_sha256": item["sha256"],
            "actual_sha256": actual,
            "status": "PASS" if actual == item["sha256"] else "FAIL",
        })
    return results


def input_integrity_report() -> dict[str, Any]:
    direct = []
    for role, (path, expected) in PROTECTED_INPUTS.items():
        actual = sha256_file(path) if path.exists() else None
        direct.append({
            "role": role,
            "path": str(path.relative_to(ROOT)),
            "expected_sha256": expected,
            "actual_sha256": actual,
            "status": "PASS" if actual == expected else "FAIL",
        })
    manifest = []
    for role in ("factor_layer_freeze", "rubric_layer_freeze", "rubric_implementation"):
        manifest.extend(verify_manifest_artifacts(PROTECTED_INPUTS[role][0]))
    failures = [item for item in direct + manifest if item["status"] != "PASS"]
    return {
        "task_id": "BENCH-T06R",
        "status": "PASS" if not failures else "FAIL",
        "protected_input_count": len(direct),
        "manifest_artifact_count": len(manifest),
        "failure_count": len(failures),
        "protected_inputs": direct,
        "manifest_artifacts": manifest,
    }


def semantic_alignment_preflight() -> dict[str, Any]:
    plans = read_json(PROTECTED_INPUTS["final_case_plans"][0])["items"]
    by_uid = {row["uid"]: row for row in plans}
    singleton_plan = read_yaml(CANDIDATE / "suspended_enrichment/selected_singletons_adjudicated.yaml")
    expected_singletons = [
        item for item in singleton_plan["singletons"] if item["target_usage_state"] == "SUSPENDED"
    ]
    issues = []
    for singleton in expected_singletons:
        uid = singleton["source_uid"]
        memory_id = singleton["current_memory_id"]
        case = by_uid.get(uid)
        if case is None:
            issues.append({
                "case_uid": uid,
                "memory_id": memory_id,
                "field": "case",
                "file": "final_case_dimension_plans.json",
                "expected_value": "present",
                "actual_value": "missing",
                "blocking_reason": "Frozen singleton case is absent from final plans.",
            })
            continue
        memory = next(
            (item for item in case["frozen_factor_state_summary"] if item["memory_id"] == memory_id),
            None,
        )
        field_mismatches = []
        if memory is None:
            field_mismatches.append({"field": "memory_id", "expected": memory_id, "actual": None})
        else:
            if memory["usage_state"] != singleton["target_usage_state"]:
                field_mismatches.append({
                    "field": "usage_state",
                    "expected": singleton["target_usage_state"],
                    "actual": memory["usage_state"],
                })
            for field, expected in singleton["target_factors"].items():
                actual = memory["factors"].get(field)
                if actual != expected:
                    field_mismatches.append({
                        "field": f"factors.{field}", "expected": expected, "actual": actual
                    })
            if memory.get("reactivation_condition") != singleton["reactivation_condition"]:
                field_mismatches.append({
                    "field": "reactivation_condition",
                    "expected": singleton["reactivation_condition"],
                    "actual": memory.get("reactivation_condition"),
                })
        dim1 = case["rubrics"]["by_dimension"]["dim1"]["required"]
        expected_rubric_state_present = any(
            memory_id in text and "SUSPENDED" in text for text in dim1
        )
        if not expected_rubric_state_present:
            actual_lines = [text for text in dim1 if memory_id in text]
            field_mismatches.append({
                "field": "rubrics.by_dimension.dim1.required",
                "expected": f"human-confirmed criterion treating {memory_id} as SUSPENDED",
                "actual": actual_lines,
            })
        history_blob = json.dumps(case["visible_history_and_constraints"], sort_keys=True)
        if singleton["temporary_blocker"] not in history_blob:
            field_mismatches.append({
                "field": "visible_history_and_constraints",
                "expected": singleton["temporary_blocker"],
                "actual": "frozen blocker absent",
            })
        if field_mismatches:
            issues.append({
                "singleton_id": singleton["singleton_id"],
                "case_uid": uid,
                "memory_id": memory_id,
                "counterpart_id": None,
                "file": "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/dim2_rubric_final/final_case_dimension_plans.json",
                "factor_source": "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/suspended_enrichment/selected_singletons_adjudicated.yaml",
                "mismatches": field_mismatches,
                "blocking_reason": (
                    "The frozen singleton SUSPENDED factor design is not represented in the "
                    "final human-confirmed case factor summary, visible context, and rubric."
                ),
            })
    plan_suspended = sum(
        memory["usage_state"] == "SUSPENDED"
        for case in plans
        for memory in case["frozen_factor_state_summary"]
    )
    coverage = read_json(CANDIDATE / "factor_layer_freeze/suspended_coverage_final.json")
    return {
        "task_id": "BENCH-T06R",
        "status": "FAIL" if issues else "PASS",
        "case_count": len(plans),
        "frozen_coverage_suspended_count": coverage["total_suspended"],
        "final_case_plan_suspended_count": plan_suspended,
        "suspended_count_difference": coverage["total_suspended"] - plan_suspended,
        "expected_singleton_suspended_count": len(expected_singletons),
        "unaligned_singleton_count": len(issues),
        "semantic_changes_attempted": 0,
        "issues": issues,
        "required_action": "STOP_DATASET_CONSTRUCTION" if issues else "CONTINUE",
    }


def assert_no_final_outputs() -> None:
    present = [name for name in PROHIBITED_FINAL_OUTPUTS if (OUTPUT / name).exists()]
    if present:
        raise RuntimeError("pre-existing final outputs prevent fail-closed preflight: " + ", ".join(present))


def deterministic_report() -> dict[str, Any]:
    paths = [
        AUDIT / "input_integrity_report.json",
        AUDIT / "semantic_alignment_preflight.json",
        AUDIT / "action_envelope_projection_report.json",
        AUDIT / "known_issues.yaml",
        OUTPUT / "release_status.yaml",
    ]
    current = {str(path.relative_to(OUTPUT)): sha256_file(path) for path in paths}
    prior_path = AUDIT / "deterministic_build_report.json"
    prior = read_json(prior_path) if prior_path.exists() else None
    prior_hashes = prior.get("current_artifact_hashes") if prior else None
    return {
        "task_id": "BENCH-T06R",
        "status": "PASS" if prior_hashes == current else "BASELINE_CAPTURED",
        "build_outcome": "FAIL_CLOSED_PRECONDITION",
        "approved_timestamp_exclusions": [],
        "artifact_count": len(current),
        "current_artifact_hashes": current,
        "prior_artifact_hashes": prior_hashes,
        "byte_identical_to_prior_run": prior_hashes == current,
    }


def main() -> int:
    AUDIT.mkdir(parents=True, exist_ok=True)
    assert_no_final_outputs()
    integrity = input_integrity_report()
    write_json(AUDIT / "input_integrity_report.json", integrity)
    if integrity["status"] != "PASS":
        raise RuntimeError("protected input integrity failure")
    alignment = semantic_alignment_preflight()
    write_json(AUDIT / "semantic_alignment_preflight.json", alignment)
    projection = {
        "task_id": "BENCH-T06R",
        "metric_protocol_version": "CADMR-AE-v1.1",
        "status": "INCOMPLETE" if alignment["status"] != "PASS" else "READY",
        "cases_projected": 0,
        "memory_assignments_projected": 0,
        "criterion_text_changes": 0,
        "semantic_changes": 0,
        "blocking_issue_count": alignment["unaligned_singleton_count"],
        "required_action": alignment["required_action"],
    }
    write_json(AUDIT / "action_envelope_projection_report.json", projection)
    known = {
        "task_id": "BENCH-T06R",
        "status": "REVISION_REQUIRED" if alignment["status"] != "PASS" else "READY",
        "issue_counts": {
            "BLOCKING": alignment["unaligned_singleton_count"],
            "MAJOR": 0,
            "MINOR": 1,
            "INFORMATIONAL": 1,
        },
        "blocking_issues": alignment["issues"],
        "minor_issues": [
            "Reviewer identity remains HUMAN_REVIEWER_ID_PENDING_RECORD; semantic validity is unaffected."
        ],
        "informational_issues": [
            "The original BENCH-T06 failed scalar-policy preflight remains preserved."
        ],
    }
    write_yaml(AUDIT / "known_issues.yaml", known)
    status = {
        "task_id": "BENCH-T06R",
        "release_id": "cadmr_bench_v27_core_144_release",
        "status": "REVISION_REQUIRED" if alignment["status"] != "PASS" else "READY",
        "dataset_status": "NOT_LOCKED",
        "final_dataset": "NOT_CREATED",
        "release_splits_status": "NOT_LOCKED",
        "release_splits": "NOT_ASSIGNED",
        "action_envelope_projection": "INCOMPLETE",
        "release_candidate": "NOT_READY",
        "metric_protocol_version": "CADMR-AE-v1.1",
        "factor_layer": "FROZEN",
        "rubric_layer": "FROZEN",
        "experiment_approval": "BLOCKED",
        "experiments_run": False,
        "semantic_changes_attempted": 0,
        "blocking_issue_count": alignment["unaligned_singleton_count"],
        "blocking_reason": (
            "Five frozen singleton SUSPENDED factor designs are absent from the final "
            "human-confirmed case factors, visible contexts, and rubrics."
        ),
    }
    write_yaml(OUTPUT / "release_status.yaml", status)
    quality = "\n".join([
        "# BENCH-T06R Release Quality Report",
        "",
        "Status: REVISION_REQUIRED",
        "",
        f"- BLOCKING: {alignment['unaligned_singleton_count']}",
        "- MAJOR: 0",
        "- MINOR: 1",
        "- INFORMATIONAL: 1",
        "",
        "Dataset construction stopped before projection, split assignment, serialization, or locking.",
        "The five frozen singleton SUSPENDED designs must be reconciled with the final human-confirmed",
        "case factors, visible contexts, and rubrics through a separately authorized human-review workflow.",
        "No scalar policy, semantic criterion, or priority rule was introduced.",
        "",
    ])
    (AUDIT / "release_quality_report.md").write_text(quality, encoding="utf-8")
    write_json(AUDIT / "deterministic_build_report.json", deterministic_report())
    return 2 if alignment["status"] != "PASS" else 0


if __name__ == "__main__":
    raise SystemExit(main())
