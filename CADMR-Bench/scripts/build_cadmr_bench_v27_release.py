#!/usr/bin/env python3
"""Fail-closed BENCH-T06 release assembly from immutable frozen inputs."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

import yaml


ROOT = Path(__file__).resolve().parents[2]
CANDIDATE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate"
OUTPUT = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144"
AUDITS = OUTPUT / "build_audits"

PROTECTED_INPUTS = {
    "factor_layer_freeze": (
        CANDIDATE / "factor_layer_freeze/factor_layer_freeze_manifest.yaml",
        "21b1ad6c7bf11e31cb3abf481cd762de887d61ab233d8a322c198701a3ed238d",
    ),
    "rubric_layer_freeze": (
        CANDIDATE / "rubric_layer_freeze/rubric_layer_freeze_manifest.yaml",
        "d9a3a06eae2e981e89ae4397685a04d25adf2c276439fa8a28286ca94b0df597",
    ),
    "rubric_implementation": (
        CANDIDATE / "dim2_rubric_final/implementation_manifest.yaml",
        "9e0eb25e8fdbd08bd38295e38d76dc3c1081f4cb1aa942c0aa83ded2a33473d7",
    ),
    "final_case_plans": (
        CANDIDATE / "dim2_rubric_final/final_case_dimension_plans.json",
        "cfa24fb28a0f54ce92000bce59d9399052e5fd6298d8e5a224d6ecbbddae52e9",
    ),
    "final_effective_rubrics": (
        CANDIDATE / "dim2_rubric_final/final_effective_rubrics.json",
        "17308c3f59535cd6f1c7200dbf07866a1b99db46ef1078749b2fc9909878e5b5",
    ),
    "final_review_provenance": (
        CANDIDATE / "dim2_rubric_final/final_review_provenance.json",
        "37c1aaa9fdf9f372823138d4ff24a0ffce5d650855bddc0e9764d83740e80f3a",
    ),
    "counterpart_audit": (
        CANDIDATE / "rubric_layer_freeze/final_counterpart_audit.json",
        "3668a2e36b29d0daed77f813aa10e0b0d20dd0d2d582b4ba05a9c592647bf1a6",
    ),
    "dataset_contract": (
        ROOT / "CADMR-Bench/evaluation/protocol/action_envelope_dataset_contract.yaml",
        "d7f68bf293eadafde7e4d0e92e04e6f7e87bd3baff36250c1d45d91d1efb3452",
    ),
    "metric_spec": (
        ROOT / "CADMR-Bench/evaluation/protocol/action_envelope_metric_spec.yaml",
        "9b3aefce460b3f30e3476423fbb6ca285f61e6aea3566c5878f2148a80a90de1",
    ),
}

FINAL_DATASET_NAMES = {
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
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_yaml(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        value = yaml.safe_load(handle)
    if not isinstance(value, dict):
        raise RuntimeError(f"expected YAML mapping: {path.relative_to(ROOT)}")
    return value


def read_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise RuntimeError(f"expected JSON object: {path.relative_to(ROOT)}")
    return value


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_yaml(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(value, sort_keys=False, allow_unicode=False), encoding="utf-8")


def verify_protected_inputs() -> list[dict[str, Any]]:
    audit: list[dict[str, Any]] = []
    for role, (path, expected) in PROTECTED_INPUTS.items():
        actual = sha256_file(path) if path.exists() else None
        audit.append(
            {
                "role": role,
                "path": str(path.relative_to(ROOT)),
                "expected_sha256": expected,
                "actual_sha256": actual,
                "status": "PASS" if actual == expected else "FAIL",
            }
        )
    failures = [item for item in audit if item["status"] != "PASS"]
    if failures:
        write_json(AUDITS / "input_checksum_audit.json", {"status": "FAIL", "inputs": audit})
        raise RuntimeError(f"protected input checksum failure: {len(failures)}")
    return audit


def verify_manifest_artifacts(manifest_path: Path) -> list[dict[str, Any]]:
    manifest = read_yaml(manifest_path)
    results: list[dict[str, Any]] = []
    for artifact in manifest.get("generated_artifacts", manifest.get("artifacts", [])):
        path = ROOT / artifact["path"]
        actual = sha256_file(path) if path.exists() else None
        expected = artifact["sha256"]
        results.append(
            {
                "manifest": str(manifest_path.relative_to(ROOT)),
                "path": artifact["path"],
                "expected_sha256": expected,
                "actual_sha256": actual,
                "status": "PASS" if actual == expected else "FAIL",
            }
        )
    failures = [item for item in results if item["status"] != "PASS"]
    if failures:
        raise RuntimeError(
            f"frozen manifest artifact checksum failure in {manifest_path.relative_to(ROOT)}: "
            f"{len(failures)}"
        )
    return results


def composition_audit(cases: list[dict[str, Any]]) -> dict[str, Any]:
    category_counts = Counter(case["category"] for case in cases)
    paired_counts = Counter(case["paired_status"] for case in cases)
    counterpart_ids = Counter(
        case["counterpart_id"] for case in cases if case["counterpart_id"] is not None
    )
    checks = {
        "total_cases": len(cases) == 144,
        "category_count": len(category_counts) == 6,
        "twenty_four_per_category": set(category_counts.values()) == {24},
        "unpaired_representatives": paired_counts["UNPAIRED"] == 96,
        "paired_sources": paired_counts["PAIRED_SOURCE"] == 24,
        "paired_targets": paired_counts["PAIRED_TARGET"] == 24,
        "counterpart_pairs": len(counterpart_ids) == 24 and set(counterpart_ids.values()) == {2},
    }
    return {
        "status": "PASS" if all(checks.values()) else "FAIL",
        "checks": checks,
        "case_count": len(cases),
        "category_counts": dict(sorted(category_counts.items())),
        "paired_status_counts": dict(sorted(paired_counts.items())),
        "counterpart_pair_count": len(counterpart_ids),
    }


def mapping_audit(
    cases: list[dict[str, Any]], state_to_policy: dict[str, str]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    deterministic: list[dict[str, Any]] = []
    issues: list[dict[str, Any]] = []
    for case in sorted(cases, key=lambda item: item["uid"]):
        states = sorted({item["usage_state"] for item in case["frozen_factor_state_summary"]})
        source_paths = [
            f"final_case_dimension_plans.json:items[uid={case['uid']}]."
            f"frozen_factor_state_summary[{index}].usage_state"
            for index, _ in enumerate(case["frozen_factor_state_summary"])
        ]
        unknown = [state for state in states if state not in state_to_policy]
        if unknown:
            issues.append(
                {
                    "uid": case["uid"],
                    "issue_type": "UNKNOWN_FROZEN_USAGE_STATE",
                    "frozen_usage_states": states,
                    "source_paths": source_paths,
                    "blocking_reason": f"No CADMR-AE-v1 mapping exists for: {', '.join(unknown)}.",
                }
            )
        elif len(states) != 1:
            issues.append(
                {
                    "uid": case["uid"],
                    "issue_type": "AMBIGUOUS_MIXED_STATE_POLICY_MODE",
                    "frozen_usage_states": states,
                    "candidate_policy_modes": [state_to_policy[state] for state in states],
                    "source_paths": source_paths,
                    "blocking_reason": (
                        "The frozen case contains multiple usage states, while CADMR-AE-v1 "
                        "requires one response-governing policy mode and prohibits majority "
                        "voting, numeric priority, or an inferred restriction hierarchy."
                    ),
                }
            )
        else:
            deterministic.append(
                {
                    "uid": case["uid"],
                    "frozen_usage_state": states[0],
                    "policy_mode": state_to_policy[states[0]],
                    "source_paths": source_paths,
                }
            )
    return deterministic, issues


def assert_no_final_outputs() -> None:
    present = sorted(name for name in FINAL_DATASET_NAMES if (OUTPUT / name).exists())
    if present:
        raise RuntimeError("fail-closed preflight found pre-existing final outputs: " + ", ".join(present))


def main() -> int:
    AUDITS.mkdir(parents=True, exist_ok=True)
    assert_no_final_outputs()
    protected = verify_protected_inputs()
    manifest_checks: list[dict[str, Any]] = []
    for role in ("factor_layer_freeze", "rubric_layer_freeze", "rubric_implementation"):
        manifest_checks.extend(verify_manifest_artifacts(PROTECTED_INPUTS[role][0]))
    checksum_audit = {
        "task_id": "BENCH-T06",
        "status": "PASS",
        "protected_input_count": len(protected),
        "manifest_artifact_count": len(manifest_checks),
        "protected_inputs": protected,
        "manifest_artifacts": manifest_checks,
    }
    write_json(AUDITS / "input_checksum_audit.json", checksum_audit)

    plans = read_json(PROTECTED_INPUTS["final_case_plans"][0])
    cases = plans.get("items", [])
    if not isinstance(cases, list):
        raise RuntimeError("final case plan items must be a list")
    composition = composition_audit(cases)
    write_json(AUDITS / "composition_preflight.json", composition)
    if composition["status"] != "PASS":
        raise RuntimeError("144-case composition preflight failed")

    metric_spec = read_yaml(PROTECTED_INPUTS["metric_spec"][0])
    dataset_contract = read_yaml(PROTECTED_INPUTS["dataset_contract"][0])
    if metric_spec.get("metric_protocol_version") != "CADMR-AE-v1":
        raise RuntimeError("metric protocol version mismatch")
    if dataset_contract.get("metric_protocol_version") != "CADMR-AE-v1":
        raise RuntimeError("dataset contract version mismatch")
    state_to_policy = metric_spec.get("state_to_policy_mode", {})
    deterministic, issues = mapping_audit(cases, state_to_policy)
    queue = {
        "task_id": "BENCH-T06",
        "metric_protocol_version": "CADMR-AE-v1",
        "required_action": "STOP_DATASET_CONSTRUCTION" if issues else "CONTINUE",
        "case_count": len(cases),
        "deterministic_mapping_count": len(deterministic),
        "unresolved_mapping_issue_count": len(issues),
        "issues": issues,
    }
    write_json(AUDITS / "mapping_issue_queue.json", queue)
    projection_audit = {
        "task_id": "BENCH-T06",
        "metric_protocol_version": "CADMR-AE-v1",
        "status": "REVISION_REQUIRED" if issues else "PASS",
        "mapping_semantic_changes": 0,
        "deterministic_mappings": len(deterministic),
        "required_deterministic_mappings": 144,
        "unresolved_mapping_issues": len(issues),
        "deterministic_records": deterministic,
    }
    write_json(AUDITS / "action_envelope_projection_audit.json", projection_audit)

    if issues:
        status = {
            "task_id": "BENCH-T06",
            "release_id": "cadmr_bench_v27_core_144",
            "status": "REVISION_REQUIRED",
            "final_dataset": "NOT_CREATED",
            "release_splits": "NOT_ASSIGNED",
            "action_envelope_projection": "REVISION_REQUIRED",
            "metric_protocol_version": "CADMR-AE-v1",
            "factor_layer": "FROZEN",
            "rubric_layer": "FROZEN",
            "experiment_approval": "BLOCKED",
            "experiments_run": False,
            "mapping_semantic_changes": 0,
            "deterministic_mapping_count": len(deterministic),
            "unresolved_mapping_issue_count": len(issues),
            "blocking_reason": (
                "CADMR-AE-v1 does not define a deterministic case-level policy-mode "
                "projection for records containing multiple frozen usage states."
            ),
        }
        write_yaml(OUTPUT / "release_status.yaml", status)
        return 2

    raise RuntimeError(
        "Mapping preflight unexpectedly passed; this repository state requires the "
        "full post-mapping assembly stage to be reviewed before release creation."
    )


if __name__ == "__main__":
    raise SystemExit(main())
