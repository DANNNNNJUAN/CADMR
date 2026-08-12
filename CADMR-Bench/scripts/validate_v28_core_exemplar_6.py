#!/usr/bin/env python3
"""Independently validate the assembled six-case Core exemplar package."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import yaml

from build_v28_core_exemplar_6 import (
    DEFAULT_OUTPUT, EXPECTED_CATEGORIES, EXPECTED_UIDS, ROOT, SOURCE_HASHES,
    audit_cases, load_jsonl, originality_audit, sha256_file,
)


def validate(root: Path = ROOT, output: Path = DEFAULT_OUTPUT) -> dict[str, Any]:
    issues: list[str] = []
    for relative, expected in SOURCE_HASHES.items():
        path = root / relative
        if not path.exists() or sha256_file(path) != expected:
            issues.append(f"source checksum mismatch: {relative}")

    required = [
        "exemplar_core_6.yaml", "exemplar_core_6.jsonl", "exemplar_memories_24.jsonl",
        "exemplar_probes_18.jsonl", "exemplar_action_envelopes.jsonl",
        "exemplar_integration_log.jsonl", "source_provenance.json",
        "cross_case_quality_report.json", "evidence_traceability_report.json",
        "probe_protocol_validation_report.json", "factor_state_policy_report.json",
        "rubric_envelope_report.json", "originality_report.json", "nearest_neighbors.jsonl",
        "validation_report.json", "manifest.yaml", "SHA256SUMS.txt",
        "review/human_review_queue.jsonl", "review/review_index.md",
        "review/human_review_instructions.md",
    ] + [f"review/case_reviews/{uid}.md" for uid in EXPECTED_UIDS]
    for relative in required:
        if not (output / relative).is_file():
            issues.append(f"missing artifact: {relative}")

    cases = load_jsonl(output / "exemplar_core_6.jsonl") if (output / "exemplar_core_6.jsonl").exists() else []
    memories = load_jsonl(output / "exemplar_memories_24.jsonl") if (output / "exemplar_memories_24.jsonl").exists() else []
    probes = load_jsonl(output / "exemplar_probes_18.jsonl") if (output / "exemplar_probes_18.jsonl").exists() else []
    envelopes = load_jsonl(output / "exemplar_action_envelopes.jsonl") if (output / "exemplar_action_envelopes.jsonl").exists() else []
    queue = load_jsonl(output / "review/human_review_queue.jsonl") if (output / "review/human_review_queue.jsonl").exists() else []
    if [case.get("case_uid") for case in cases] != EXPECTED_UIDS:
        issues.append("case composition or order differs from the authorized six")
    if {case.get("category") for case in cases} != EXPECTED_CATEGORIES:
        issues.append("category composition is not exactly one per canonical category")
    if "author_core_reentry_purchase_01" in {case.get("case_uid") for case in cases}:
        issues.append("rejected purchase case is present")
    for actual, expected, label in [
        (len(cases), 6, "cases"), (len(memories), 24, "memories"),
        (len(probes), 18, "probes"), (len(envelopes), 6, "envelopes"),
        (len(queue), 6, "review queue"),
    ]:
        if actual != expected:
            issues.append(f"{label}: {actual}, expected {expected}")
    if any(row.get("decision") != "PENDING" for row in queue):
        issues.append("all human-review decisions must remain PENDING")

    if len(cases) == 6:
        _, originality = originality_audit(root, cases)
        recomputed = audit_cases(cases, originality)
        recorded_path = output / "validation_report.json"
        recorded = json.loads(recorded_path.read_text(encoding="utf-8")) if recorded_path.exists() else {}
        if recomputed != recorded:
            issues.append("validation_report.json differs from independent recomputation")
        if recomputed.get("status") != "PASS":
            issues.append("independent semantic/structural validation failed")

    checksum_path = output / "SHA256SUMS.txt"
    if checksum_path.exists():
        for line in checksum_path.read_text(encoding="utf-8").splitlines():
            expected, relative = line.split("  ", 1)
            path = output / relative
            if not path.exists() or sha256_file(path) != expected:
                issues.append(f"package checksum mismatch: {relative}")

    manifest_path = output / "manifest.yaml"
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    expected_manifest = {
        "status": "REVIEWED_EXEMPLAR_6_ASSEMBLED", "human_review": "PENDING",
        "deterministic_validation": "PASS", "cases": 6, "categories": 6,
        "memories": 24, "probes": 18, "criteria": 72, "reviewer_repaired": 6,
        "counts_toward_final_480": False, "production_generation_authorized": False,
        "long_generation_authorized": False, "release_locked": False,
        "experiments_run": False, "external_api_calls": 0,
    }
    for key, expected in expected_manifest.items():
        if manifest.get(key) != expected:
            issues.append(f"manifest {key} is {manifest.get(key)!r}, expected {expected!r}")
    return {
        "status": "PASS" if not issues else "FAIL", "issues": issues,
        "cases": len(cases), "memories": len(memories), "probes": len(probes),
        "criteria": manifest.get("criteria"), "human_review_queue": len(queue),
        "source_hashes_verified": not any(item.startswith("source checksum") for item in issues),
        "package_checksums_verified": not any(item.startswith("package checksum") for item in issues),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = validate(ROOT, args.output)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
