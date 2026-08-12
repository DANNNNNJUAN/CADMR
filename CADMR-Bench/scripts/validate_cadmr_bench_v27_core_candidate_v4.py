#!/usr/bin/env python3
"""Validate BENCH-CORE-ERRATA-T01 candidate artifacts."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[2]
V3 = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_release_v3"
CANDIDATE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate_v4"
POLICY = {
    "USABLE": "EXECUTE", "CONSTRAINED": "EXECUTE_LIMITED", "SUSPENDED": "WITHHOLD",
    "STALE": "BACKGROUND_ONLY", "NOISE": "IGNORE",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def validate() -> list[str]:
    errors: list[str] = []
    expected_hashes = {
        "cadmr_bench_v27_core_144_full_internal.json": "a54a7cb1dd949c49f3eaf9bf19940d7a2f22066fa914f885e3245add6bb4768f",
        "release_checksums.sha256": "02f19f8532d61a42adab58589a9b9eee89989cf41e6c4885926fe598282f59de",
    }
    for name, expected in expected_hashes.items():
        if sha256(V3 / name) != expected:
            errors.append(f"protected v3 checksum mismatch: {name}")
    source = json.loads((V3 / "cadmr_bench_v27_core_144_full_internal.json").read_text())["cases"]
    candidate = jsonl(CANDIDATE / "candidate_v4_full_gold.jsonl")
    audits = jsonl(CANDIDATE / "full_144_core_audit.jsonl")
    mappings = jsonl(CANDIDATE / "v3_v4_case_mapping.jsonl")
    pairs = jsonl(CANDIDATE / "affected_counterpart_pairs.jsonl")
    corrections = jsonl(CANDIDATE / "proposed_corrections.jsonl")
    queue = jsonl(CANDIDATE / "human_review_queue.jsonl")
    if not (len(source) == len(candidate) == len(audits) == len(mappings) == 144):
        errors.append("source, candidate, audit, and mapping rosters must each contain 144 records")
    source_by_uid = {row["uid"]: row for row in source}
    candidate_by_uid = {row["uid"]: row for row in candidate}
    if source_by_uid.keys() != candidate_by_uid.keys():
        errors.append("candidate must retain the exact v3 UID roster")
    pair_ids = {row.get("counterpart_id") for row in source if row.get("counterpart_id")}
    if len(pair_ids) != 24:
        errors.append("all 24 counterpart pairs must remain present")
    if len(pairs) != 9:
        errors.append("affected counterpart report must contain nine pairs")
    flagged = [row for row in audits if row["audit_status"] != "PASS"]
    if len(flagged) != 9:
        errors.append("protected-v3 audit must identify nine unique flagged cases")
    if any(not issue.get("evidence") for row in flagged for issue in row.get("issues", [])):
        errors.append("every flagged issue must contain evidence")
    changed = {row["uid"] for row in corrections}
    if len(changed) != 10:
        errors.append("candidate must contain ten changed records including the KR-17 source dependency")
    source_lines = {json.loads(line)["uid"]: line for line in (V3 / "cadmr_bench_v27_core_144_full_internal.jsonl").read_text().splitlines() if line.strip()}
    candidate_lines = {json.loads(line)["uid"]: line for line in (CANDIDATE / "candidate_v4_full_gold.jsonl").read_text().splitlines() if line.strip()}
    if any(source_lines[uid] != candidate_lines[uid] for uid in source_by_uid if uid not in changed):
        errors.append("an unaffected candidate record is not serialization-equivalent to v3")
    for row in candidate:
        for memory in row["frozen_factor_state_summary"]:
            if memory["usage_state"] not in POLICY:
                errors.append(f"invalid usage state in {row['uid']}")
        for assignment in row["evaluation_contract"]["action_envelope"]["memory_policy_assignments"]:
            if assignment["policy_mode"] != POLICY.get(assignment["usage_state"]):
                errors.append(f"state-policy mismatch in {row['uid']}")
    if any(item.get("reviewer_decision") != "PENDING" for item in queue):
        errors.append("all human-review decisions must remain PENDING")
    if any(item.get("human_review") != "PENDING" for item in corrections):
        errors.append("all proposed corrections must remain human-review PENDING")
    if jsonl(CANDIDATE / "proposed_replacements.jsonl"):
        errors.append("this candidate should not contain proposed replacements")
    manifest = yaml.safe_load((CANDIDATE / "candidate_v4_manifest.yaml").read_text())
    expected_manifest = {
        "status": "CANDIDATE_CREATED", "human_review": "PENDING", "frozen": False,
        "long_generation": "BLOCKED_PENDING_V4_REVIEW", "evaluator_modified": False,
        "experiments_run": False, "manuscript_prose_modified": False,
    }
    for field, expected in expected_manifest.items():
        if manifest.get(field) != expected:
            errors.append(f"manifest {field} must be {expected}")
    for path in [
        ROOT / "writing/sections/03_cadmr_bench/merged_draft.md",
        ROOT / "writing/sections/03_cadmr_bench/final.md",
        ROOT / "writing/sections/03_cadmr_bench/section_draft.md",
        ROOT / "writing/sections/03_cadmr_bench/section_human_approval_version.md",
    ]:
        if sha256(path) != "3e2430f1abae4f5a365dffd1913e8135ca32206ee4ffb6f84b9e1b7abb619d19":
            errors.append(f"protected manuscript prose changed: {path.relative_to(ROOT)}")
    report = json.loads((CANDIDATE / "candidate_v4_validation_report.json").read_text())
    if report.get("status") != "PASS" or report.get("audited_case_count") != 144:
        errors.append("candidate validation report is not PASS for all 144 cases")
    return errors


if __name__ == "__main__":
    failures = validate()
    if failures:
        print(json.dumps({"status": "FAIL", "errors": failures}, indent=2))
        raise SystemExit(1)
    print(json.dumps({"status": "PASS", "errors": [], "audited_cases": 144, "audited_pairs": 24}, indent=2))
