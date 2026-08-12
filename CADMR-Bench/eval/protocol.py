"""Frozen CADMR-Bench v0.1 protocol loading and formal-experiment gate."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml


def load_protocol(path: str | Path) -> dict[str, Any]:
    protocol_path = Path(path)
    if not protocol_path.exists():
        raise RuntimeError(f"evaluation protocol is missing: {protocol_path}")
    data = yaml.safe_load(protocol_path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise RuntimeError("evaluation protocol must be a YAML object")
    return data


def formal_experiment_gate_issues(protocol: dict[str, Any]) -> list[str]:
    judge = protocol.get("judge")
    if not isinstance(judge, dict):
        return ["judge configuration is missing"]
    issues = []
    if judge.get("status") != "SELECTED":
        issues.append("judge.status must be SELECTED by a human")
    for field in ("provider", "model", "immutable_revision", "api_version"):
        if not judge.get(field):
            issues.append(f"judge.{field} requires human selection")
    if protocol.get("formal_experiments") == "BLOCKED":
        issues.append("formal_experiments remains BLOCKED")
    return issues


def assert_formal_experiment_ready(path: str | Path) -> None:
    issues = formal_experiment_gate_issues(load_protocol(path))
    if issues:
        raise RuntimeError("formal experiment refused: " + "; ".join(issues))
