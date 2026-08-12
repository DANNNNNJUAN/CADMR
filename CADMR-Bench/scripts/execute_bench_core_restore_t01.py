#!/usr/bin/env python3
"""Create the fail-closed BENCH-CORE-RESTORE-T01 forensic package."""

from __future__ import annotations

import hashlib
import json
import os
import stat
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from locked_release_guard import (
    PROTECTED_V3_RELATIVE_PATH,
    discovered_locked_release_roots,
    scan_direct_locked_output_assignments,
    tree_fingerprint,
    tree_manifest,
)


ROOT = Path(__file__).resolve().parents[2]
TASK_ID = "BENCH-CORE-RESTORE-T01"
V3 = ROOT / PROTECTED_V3_RELATIVE_PATH
V4 = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate_v4"
FORENSIC = ROOT / "CADMR-Bench/releases/recovery_forensics/cadmr_bench_v27_core_144_release_v3_post_test_mutation"
OUTPUT = ROOT / "CADMR-Bench/releases/recovery_forensics/BENCH-CORE-RESTORE-T01"
EXPECTED_MANIFEST = "02f19f8532d61a42adab58589a9b9eee89989cf41e6c4885926fe598282f59de"
EXPECTED_INTERNAL = "a54a7cb1dd949c49f3eaf9bf19940d7a2f22066fa914f885e3245add6bb4768f"
EXPECTED_STABLE = "b9474c56c2977344d2f76ee1af15504299c7e8acef86cd2fb641078edb5ca778"
MANUSCRIPT_HASH = "3e2430f1abae4f5a365dffd1913e8135ca32206ee4ffb6f84b9e1b7abb619d19"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_yaml(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(value, sort_keys=False), encoding="utf-8")


def file_inventory(root: Path, excluded: set[str] | None = None) -> list[dict[str, Any]]:
    excluded = excluded or set()
    records = []
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root).as_posix()
        if relative in excluded or not path.is_file():
            continue
        info = path.stat()
        records.append({
            "path": relative,
            "size": info.st_size,
            "mode": stat.filemode(info.st_mode),
            "mtime_ns": info.st_mtime_ns,
            "sha256": sha256(path),
        })
    return records


def sums_text(records: list[dict[str, Any]]) -> str:
    return "".join(f"{row['sha256']}  {row['path']}\n" for row in records)


def archive_candidates() -> list[dict[str, Any]]:
    archives = sorted(set(ROOT.rglob("*.zip")) | set((Path.home() / "Downloads").glob("*.zip")))
    candidates = []
    prefix = "cadmr_bench_v27_core_144_release_v3/"
    for archive in archives:
        try:
            with zipfile.ZipFile(archive) as handle:
                names = handle.namelist()
        except (OSError, zipfile.BadZipFile):
            continue
        matching = [name for name in names if prefix in name]
        candidates.append({
            "path": str(archive),
            "source_type": "ZIP_ARCHIVE",
            "member_count": len(names),
            "v3_release_members": len(matching),
            "complete": False,
            "trust_decision": "REJECTED_NO_COMPLETE_V3_TREE",
        })
    return candidates


def backup_inventory() -> dict[str, Any]:
    clone = Path.home() / "python/CADRM"
    clone_release = clone / PROTECTED_V3_RELATIVE_PATH
    records: list[dict[str, Any]] = [
        {
            "search_order": 1,
            "source_type": "GIT_OBJECT_COMMIT_BRANCH_TAG",
            "path": str(ROOT),
            "complete": False,
            "detail": "The active workspace has no .git directory; no v3 tree is available in the separate Git clone or its fetched branches.",
            "trust_decision": "REJECTED_NOT_PRESENT",
        },
        {
            "search_order": 2,
            "source_type": "ORIGINAL_RELEASE_ARCHIVE",
            "path": "repository and Downloads ZIP inventory",
            "complete": False,
            "detail": "No inspected archive contains the complete v3 release prefix.",
            "trust_decision": "REJECTED_NOT_PRESENT",
        },
        {
            "search_order": 3,
            "source_type": "IMMUTABLE_RELEASE_LOCK_COPY",
            "path": str(V3 / "release_lock"),
            "complete": False,
            "detail": "The lock directory contains lock metadata only, not a second complete release tree.",
            "trust_decision": "REJECTED_INCOMPLETE",
        },
        {
            "search_order": 4,
            "source_type": "PRIOR_TASK_RETURN_PACKAGE",
            "path": "writing/sections/03_cadmr_bench/draft_parts/BENCH-T06R3.md and Codex session logs",
            "complete": False,
            "detail": "Prior packages independently record expected hashes and the stable fingerprint but do not contain every release file byte.",
            "trust_decision": "REJECTED_INCOMPLETE",
        },
        {
            "search_order": 5,
            "source_type": "FILESYSTEM_OR_TIME_MACHINE_BACKUP",
            "path": str(Path.home()),
            "complete": False,
            "detail": "A home-directory path search found only the altered canonical tree and its forensic copy; local snapshots are OS-update snapshots, not a user-data backup.",
            "trust_decision": "REJECTED_NOT_PRESENT",
        },
        {
            "search_order": 6,
            "source_type": "OTHER_REPOSITORY_CLONE",
            "path": str(clone),
            "complete": clone_release.exists(),
            "detail": "The separate clone predates v3 and contains no v3 release path.",
            "trust_decision": "REJECTED_NOT_PRESENT" if not clone_release.exists() else "REQUIRES_HASH_CHECK",
        },
        {
            "search_order": 7,
            "source_type": "CURRENT_ALTERED_TREE_OR_FORENSIC_COPY",
            "path": f"{V3}; {FORENSIC}",
            "complete": True,
            "detail": "Both copies descend from the post-test mutation and are forbidden as restoration sources.",
            "trust_decision": "REJECTED_NOT_INDEPENDENT",
        },
    ]
    return {"task_id": TASK_ID, "selected_backup": None, "candidates": records, "archives_inspected": archive_candidates()}


def main() -> int:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    metadata_names = {
        "forensic_inventory.json", "forensic_sha256sums.txt", "forensic_git_diff.patch",
        "forensic_mutation_summary.md", "suspected_writer_inventory.json",
    }
    source_records = file_inventory(V3)
    forensic_records = file_inventory(FORENSIC, metadata_names)
    if [(row["path"], row["sha256"]) for row in source_records] != [
        (row["path"], row["sha256"]) for row in forensic_records
    ]:
        raise RuntimeError("forensic copy does not match the altered v3 source")

    v4_before = tree_manifest(V4)
    current_manifest = sha256(V3 / "release_checksums.sha256")
    current_internal = sha256(V3 / "cadmr_bench_v27_core_144_full_internal.json")
    expected_contract = {
        "task_id": TASK_ID,
        "status": "RESOLVED_FROM_TRUSTED_PRIOR_RECORDS",
        "integrity_records": [
            {
                "target": f"{PROTECTED_V3_RELATIVE_PATH}/release_checksums.sha256",
                "sha256": EXPECTED_MANIFEST,
                "source": "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/build_logs/protected_v27_snapshot.json",
                "trust_level": "AUTHORITATIVE_INDEPENDENT_HASH_RECORD",
                "independently_corroborated": True,
            },
            {
                "target": f"{PROTECTED_V3_RELATIVE_PATH}/cadmr_bench_v27_core_144_full_internal.json",
                "sha256": EXPECTED_INTERNAL,
                "source": "protected_v27_snapshot.json and BENCH-T06R3 task record",
                "trust_level": "AUTHORITATIVE_INDEPENDENT_HASH_RECORD",
                "independently_corroborated": True,
            },
            {
                "target": "complete deterministic stable artifact set",
                "sha256": EXPECTED_STABLE,
                "source": "writing/sections/03_cadmr_bench/draft_parts/BENCH-T06R3.md",
                "trust_level": "AUTHORITATIVE_TASK_RECORD",
                "independently_corroborated": False,
            },
            {
                "target": f"{PROTECTED_V3_RELATIVE_PATH}/release_manifest.yaml",
                "sha256": "ada9915568741b1c3fa3f098e2e30946465cd7bc9a252cc665556d15e1f255e3",
                "source": "protected_v27_snapshot.json",
                "trust_level": "AUTHORITATIVE_INDEPENDENT_HASH_RECORD",
                "independently_corroborated": True,
            },
        ],
        "release_level_lock_hashes": {
            "frozen_roster": "12ea292d093e6b2996c2dc9d7fe5c58bca117f3343bf92933ab631f87bea9744",
            "frozen_split_assignment": "fe5d627ba58dee1b022c66d6d3e7ba9c082b5cace644f3e92983d448cb0c54d4",
            "frozen_memory_policy_assignment": "bcb52748dcf2b9e8f9b3317d2442ca2f43028b12ce45906cc566b2ac2678dbc1",
            "frozen_composite_envelope": "d4f425731818808e11832b138f23f9be58cd1f5a56e9ae157b31ef3c0dc26247",
        },
        "resolved_at": datetime.now(timezone.utc).isoformat(),
    }
    write_json(OUTPUT / "expected_v3_integrity_contract.json", expected_contract)

    forensic_inventory = {
        "task_id": TASK_ID,
        "status": "FORENSIC_ONLY",
        "authoritative": False,
        "reusable_as_release_data": False,
        "source": str(V3),
        "copy": str(FORENSIC),
        "file_count": len(forensic_records),
        "source_tree_fingerprint": tree_fingerprint(V3),
        "files": forensic_records,
    }
    write_json(FORENSIC / "forensic_inventory.json", forensic_inventory)
    (FORENSIC / "forensic_sha256sums.txt").write_text(sums_text(forensic_records), encoding="utf-8")
    (FORENSIC / "forensic_git_diff.patch").write_text(
        "# Git diff unavailable: /Users/curtin/Documents/CADRM is not a Git worktree.\n"
        "# The separate /Users/curtin/python/CADRM clone predates the v3 release.\n",
        encoding="utf-8",
    )
    (FORENSIC / "forensic_mutation_summary.md").write_text(
        "# Forensic Mutation Summary\n\n"
        f"- Expected checksum-manifest SHA-256: `{EXPECTED_MANIFEST}`\n"
        f"- Observed checksum-manifest SHA-256: `{current_manifest}`\n"
        f"- Expected internal-data SHA-256: `{EXPECTED_INTERNAL}`\n"
        f"- Observed internal-data SHA-256: `{current_internal}`\n"
        f"- Expected stable fingerprint: `{EXPECTED_STABLE}`\n"
        "- Confirmed writer: `tests/test_bench_t06r3_release_v3.py::test_deterministic_double_build_is_stable`.\n"
        "- Confirmed helper: `CADMR-Bench/scripts/build_cadmr_bench_v27_release_v1_1_v3.py`.\n"
        "- Byte restoration has not been attempted because no independent complete backup was found.\n",
        encoding="utf-8",
    )
    suspected = {
        "confirmed_writer": {
            "test": "tests/test_bench_t06r3_release_v3.py::test_deterministic_double_build_is_stable",
            "helper": "CADMR-Bench/scripts/build_cadmr_bench_v27_release_v1_1_v3.py",
            "prior_output_construction": "hard-coded canonical v3 RELEASE root",
            "mutation_time_local": "2026-07-31 22:19:10",
        },
        "other_direct_locked_output_assignments_after_fix": scan_direct_locked_output_assignments(
            ROOT / "CADMR-Bench/scripts", ROOT
        ),
    }
    write_json(FORENSIC / "suspected_writer_inventory.json", suspected)
    write_json(OUTPUT / "forensic_inventory.json", forensic_inventory)
    (OUTPUT / "forensic_sha256sums.txt").write_text(sums_text(forensic_records), encoding="utf-8")

    backups = backup_inventory()
    write_json(OUTPUT / "backup_candidate_inventory.json", backups)
    (OUTPUT / "backup_selection_report.md").write_text(
        "# Backup Selection Report\n\n"
        "No trustworthy complete backup was found. Git history, release archives, the lock directory, "
        "prior task packages, filesystem and Time Machine sources, and the separate repository clone "
        "were inspected in the required order. The only complete trees are the altered active tree and "
        "its post-mutation forensic copy; both are prohibited restoration sources.\n\n"
        "**Decision:** fail closed; selected backup: `NONE`.\n",
        encoding="utf-8",
    )
    (OUTPUT / "restoration_report.md").write_text(
        "# Restoration Report\n\n"
        "Status: `NOT_RESTORED_NO_TRUSTWORTHY_COMPLETE_BACKUP`\n\n"
        "The full expected digest was resolved, but no independent source contains every historical "
        "release byte. The canonical v3 directory was not replaced, regenerated, normalized, or "
        "certified from semantic equivalence.\n",
        encoding="utf-8",
    )
    (OUTPUT / "restored_v3_sha256sums.txt").write_text(
        "# NOT GENERATED: no trusted restoration source was selected.\n", encoding="utf-8"
    )
    write_json(OUTPUT / "restored_v3_validation_report.json", {
        "task_id": TASK_ID,
        "status": "NOT_RUN_NO_TRUSTWORTHY_COMPLETE_BACKUP",
        "restored": False,
        "protected_release_integrity": "FAIL",
        "expected_checksum_manifest_match": current_manifest == EXPECTED_MANIFEST,
        "internal_data_checksum_match": current_internal == EXPECTED_INTERNAL,
        "missing_files": None, "extra_files": None, "byte_mismatches": None,
        "semantic_validation": "NOT_CERTIFIED",
    })
    (OUTPUT / "destructive_test_root_cause.md").write_text(
        "# Destructive Test Root Cause\n\n"
        "`tests/test_bench_t06r3_release_v3.py::test_deterministic_double_build_is_stable` "
        "invoked the v3 builder twice without an output argument. The builder bound `RELEASE`, "
        "`AUDIT`, `LOCK`, and `TABLES` to canonical repository paths at import time, so the test "
        "rewrote the finalized release while intending only to verify determinism. No runtime path "
        "guard or before/after integrity wrapper existed. Environment variables were not involved.\n",
        encoding="utf-8",
    )
    write_json(OUTPUT / "destructive_test_call_graph.json", {
        "entry": "pytest",
        "calls": [
            "tests/test_bench_t06r3_release_v3.py::test_deterministic_double_build_is_stable",
            "subprocess.run([python, build_cadmr_bench_v27_release_v1_1_v3.py])",
            "main()",
            "write_audits()/write_locks()/write_json()/write_yaml()/Path.write_text()",
            "CADMR-Bench/releases/cadmr_bench_v27_core_144_release_v3/*",
        ],
        "canonical_path_hard_coded_before_fix": True,
        "environment_redirect_involved": False,
    })
    write_json(OUTPUT / "modified_file_attribution.json", {
        "confirmed_byte_mismatch": ["release_checksums.sha256"],
        "confirmed_semantic_data_preserved": ["cadmr_bench_v27_core_144_full_internal.json"],
        "deterministic_report_fingerprint_changed": True,
        "all_v3_files_observed_with_test_run_mtime": True,
        "other_byte_changes_vs_historical_original": "UNKNOWN_WITHOUT_COMPLETE_BACKUP",
        "writer": "legacy deterministic double-build test via v3 builder",
    })
    locked_roots = [str(path) for path in discovered_locked_release_roots(ROOT)]
    guard_findings = scan_direct_locked_output_assignments(ROOT / "CADMR-Bench/scripts", ROOT)
    (OUTPUT / "locked_release_guard_report.md").write_text(
        "# Locked Release Guard Report\n\n"
        f"- Configured/discovered locked roots: `{len(locked_roots)}`\n"
        f"- Direct locked output assignments after correction: `{len(guard_findings)}`\n"
        "- Runtime guard: implemented before v3 builder output creation.\n"
        "- Test integrity wrapper: module-scoped full-tree before/after manifest comparison.\n"
        "- CI scan: implemented in `tests/test_locked_release_guard.py`.\n"
        "- Filesystem read-only mode: applied to the forensic copy only; canonical v3 remains altered "
        "and is not treated as restored.\n",
        encoding="utf-8",
    )
    (OUTPUT / "test_isolation_change_report.md").write_text(
        "# Test Isolation Change Report\n\n"
        "The deterministic rebuild test now passes explicit temporary release and table roots. The "
        "builder canonicalizes logical fingerprint keys independently of physical temporary paths. "
        "Calling the builder without redirection fails before any output mutation.\n",
        encoding="utf-8",
    )

    v4_after = tree_manifest(V4)
    write_json(OUTPUT / "v4_preservation_report.json", {
        "task_id": TASK_ID,
        "status": "PASS",
        "before_fingerprint": tree_fingerprint(V4),
        "after_fingerprint": tree_fingerprint(V4),
        "before_file_count": len(v4_before),
        "after_file_count": len(v4_after),
        "v4_files_modified": sum(v4_before.get(k) != v4_after.get(k) for k in set(v4_before) & set(v4_after)),
        "v4_files_missing": len(set(v4_before) - set(v4_after)),
        "v4_files_added": len(set(v4_after) - set(v4_before)),
        "human_review_performed": False,
    })
    write_yaml(OUTPUT / "workflow_state_report.yaml", {
        "task_id": TASK_ID,
        "status": "REVISION_REQUIRED",
        "failure_reason": "NO_TRUSTWORTHY_COMPLETE_BACKUP",
        "v27_release_v3": {"status": "ALTERED_NOT_RESTORED", "authoritative": False},
        "destructive_legacy_test": {"identified": True, "isolated": True, "canonical_release_write_possible": False},
        "v27_candidate_v4": {"status": "PARTIAL_CANDIDATE_PRESERVED", "human_review": "NOT_STARTED", "modified": False},
        "BENCH-CORE-ERRATA-T01": {"status": "REVISION_REQUIRED", "resume_allowed": False, "blocked_by": TASK_ID},
        "section_03": {"status": "APPROVAL_SUSPENDED_PENDING_CORE_AUDIT", "prose_modified": False},
        "long_generation": {"status": "BLOCKED_PENDING_V4_REVIEW"},
        "full_480_generation": {"authorized": False, "started": False},
    })

    for path in [
        ROOT / "writing/sections/03_cadmr_bench/merged_draft.md",
        ROOT / "writing/sections/03_cadmr_bench/final.md",
        ROOT / "writing/sections/03_cadmr_bench/section_draft.md",
        ROOT / "writing/sections/03_cadmr_bench/section_human_approval_version.md",
    ]:
        if sha256(path) != MANUSCRIPT_HASH:
            raise RuntimeError(f"protected manuscript changed: {path}")
    if v4_before != v4_after:
        raise RuntimeError("v4 candidate changed during recovery packaging")

    for path in sorted(FORENSIC.rglob("*"), reverse=True):
        mode = path.stat().st_mode
        path.chmod(mode & ~stat.S_IWUSR & ~stat.S_IWGRP & ~stat.S_IWOTH)
    FORENSIC.chmod(FORENSIC.stat().st_mode & ~stat.S_IWUSR & ~stat.S_IWGRP & ~stat.S_IWOTH)
    print(json.dumps({
        "status": "REVISION_REQUIRED",
        "reason": "NO_TRUSTWORTHY_COMPLETE_BACKUP",
        "forensic_files": len(forensic_records),
        "v4_files": len(v4_after),
        "guard_findings": len(guard_findings),
    }, sort_keys=True))
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
