#!/usr/bin/env python3
"""Fail-closed path and integrity guards for finalized benchmark releases."""

from __future__ import annotations

import ast
import hashlib
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

import yaml


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
PROTECTED_V3_RELATIVE_PATH = "CADMR-Bench/releases/cadmr_bench_v27_core_144_release_v3"
LOCKED_PATH_CONFIG = REPOSITORY_ROOT / "CADMR-Bench/config/locked_release_paths.yaml"
OUTPUT_NAMES = {"DESTINATION", "OUTPUT", "RELEASE", "TARGET", "TARGET_ROOT"}


class LockedReleaseWriteError(RuntimeError):
    """Raised before an operation can write beneath a finalized release."""


def _is_relative_to(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
    except ValueError:
        return False
    return True


def configured_locked_release_roots(repository_root: Path = REPOSITORY_ROOT) -> tuple[Path, ...]:
    config = repository_root / LOCKED_PATH_CONFIG.relative_to(REPOSITORY_ROOT)
    if not config.exists():
        return ()
    data = yaml.safe_load(config.read_text(encoding="utf-8")) or {}
    roots = []
    for record in data.get("locked_release_roots", []):
        if str(record.get("status", "")).upper() == "LOCKED" and record.get("writes_allowed") is False:
            roots.append((repository_root / str(record["path"])).resolve())
    return tuple(roots)


def discovered_locked_release_roots(repository_root: Path = REPOSITORY_ROOT) -> tuple[Path, ...]:
    roots = set(configured_locked_release_roots(repository_root))
    releases = repository_root / "CADMR-Bench/releases"
    if not releases.exists():
        return tuple(sorted(roots))
    for candidate in releases.iterdir():
        if not candidate.is_dir() or candidate.name == "recovery_forensics":
            continue
        lock_manifest = candidate / "release_lock/release_lock_manifest.yaml"
        if not lock_manifest.exists():
            continue
        try:
            data = yaml.safe_load(lock_manifest.read_text(encoding="utf-8")) or {}
        except (OSError, yaml.YAMLError):
            continue
        statuses = " ".join(str(value).upper() for value in data.values())
        if "LOCKED" in statuses:
            roots.add(candidate.resolve())
    return tuple(sorted(roots))


def assert_output_path_allowed(path: Path, repository_root: Path = REPOSITORY_ROOT) -> Path:
    resolved = path.expanduser().resolve()
    for locked_root in discovered_locked_release_roots(repository_root):
        if resolved == locked_root or _is_relative_to(resolved, locked_root):
            raise LockedReleaseWriteError(
                f"Refusing write beneath locked release root: {resolved} (locked root: {locked_root})"
            )
    return resolved


def tree_manifest(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def tree_fingerprint(root: Path) -> str:
    manifest = tree_manifest(root)
    payload = "".join(f"{name}\0{digest}\n" for name, digest in manifest.items()).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


@contextmanager
def protected_tree_integrity(root: Path) -> Iterator[None]:
    before = tree_manifest(root)
    try:
        yield
    finally:
        after = tree_manifest(root)
        if before != after:
            missing = sorted(set(before) - set(after))
            added = sorted(set(after) - set(before))
            changed = sorted(name for name in set(before) & set(after) if before[name] != after[name])
            raise AssertionError(
                f"Protected release changed: missing={missing}, added={added}, changed={changed}"
            )


def scan_direct_locked_output_assignments(
    source_root: Path, repository_root: Path = REPOSITORY_ROOT
) -> list[dict[str, str]]:
    """Find output constants that directly resolve to known locked-release roots."""

    locked_relative = []
    for root in discovered_locked_release_roots(repository_root):
        try:
            locked_relative.append(root.relative_to(repository_root).as_posix())
        except ValueError:
            continue
    findings: list[dict[str, str]] = []
    for source in sorted(source_root.rglob("*.py")):
        if source.resolve() == Path(__file__).resolve():
            continue
        try:
            tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
        except (OSError, SyntaxError, UnicodeDecodeError):
            continue
        for node in ast.walk(tree):
            if not isinstance(node, (ast.Assign, ast.AnnAssign)):
                continue
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            names = {target.id for target in targets if isinstance(target, ast.Name)}
            if not (names & OUTPUT_NAMES):
                continue
            value = ast.get_source_segment(source.read_text(encoding="utf-8"), node.value) or ""
            match = next((item for item in locked_relative if item in value), None)
            if match:
                findings.append({
                    "path": source.relative_to(repository_root).as_posix(),
                    "line": str(node.lineno),
                    "name": sorted(names & OUTPUT_NAMES)[0],
                    "locked_root": match,
                })
    return findings
