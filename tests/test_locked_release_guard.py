from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "CADMR-Bench/scripts"
sys.path.insert(0, str(SCRIPTS))

from locked_release_guard import (
    LockedReleaseWriteError,
    assert_output_path_allowed,
    scan_direct_locked_output_assignments,
    tree_manifest,
)


V3 = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_release_v3"
BUILDER = SCRIPTS / "build_cadmr_bench_v27_release_v1_1_v3.py"


def test_runtime_guard_rejects_locked_root_and_descendants():
    with pytest.raises(LockedReleaseWriteError):
        assert_output_path_allowed(V3, ROOT)
    with pytest.raises(LockedReleaseWriteError):
        assert_output_path_allowed(V3 / "release_checksums.sha256", ROOT)


def test_legacy_builder_default_fails_before_mutation():
    before = tree_manifest(V3)
    completed = subprocess.run(
        ["python", str(BUILDER)], cwd=ROOT, text=True, capture_output=True, check=False
    )
    assert completed.returncode != 0
    assert "Refusing write beneath locked release root" in completed.stderr
    assert tree_manifest(V3) == before


def test_repository_scan_finds_no_direct_locked_output_assignment():
    assert scan_direct_locked_output_assignments(SCRIPTS, ROOT) == []


def test_temporary_rebuild_does_not_mutate_locked_release(tmp_path):
    before = tree_manifest(V3)
    completed = subprocess.run(
        [
            "python", str(BUILDER),
            "--output-root", str(tmp_path / "release"),
            "--tables-root", str(tmp_path / "tables"),
        ],
        cwd=ROOT, text=True, capture_output=True, check=False,
    )
    assert completed.returncode == 0, completed.stderr
    assert tree_manifest(V3) == before
