import hashlib
import json
import subprocess
import sys
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "CADMR-Bench/scripts/build_cadmr_bench_v27_release.py"
RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144"
AUDITS = RELEASE / "build_audits"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_builder() -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )


def test_bench_t06_fails_closed_on_mixed_state_policy_mode() -> None:
    first = run_builder()
    assert first.returncode == 2, first.stderr
    queue_path = AUDITS / "mapping_issue_queue.json"
    projection_path = AUDITS / "action_envelope_projection_audit.json"
    status_path = RELEASE / "release_status.yaml"
    queue = json.loads(queue_path.read_text(encoding="utf-8"))
    projection = json.loads(projection_path.read_text(encoding="utf-8"))
    status = yaml.safe_load(status_path.read_text(encoding="utf-8"))
    assert queue["case_count"] == 144
    assert queue["deterministic_mapping_count"] == 10
    assert queue["unresolved_mapping_issue_count"] == 134
    assert queue["required_action"] == "STOP_DATASET_CONSTRUCTION"
    assert projection["mapping_semantic_changes"] == 0
    assert projection["status"] == "REVISION_REQUIRED"
    assert status["final_dataset"] == "NOT_CREATED"
    assert status["release_splits"] == "NOT_ASSIGNED"
    assert status["experiment_approval"] == "BLOCKED"


def test_bench_t06_preflight_is_deterministic_and_creates_no_final_dataset() -> None:
    first = run_builder()
    assert first.returncode == 2, first.stderr
    paths = sorted(AUDITS.glob("*.json")) + [RELEASE / "release_status.yaml"]
    first_hashes = {path.name: digest(path) for path in paths}
    second = run_builder()
    assert second.returncode == 2, second.stderr
    second_hashes = {path.name: digest(path) for path in paths}
    assert first_hashes == second_hashes
    prohibited = [
        "cadmr_bench_v27_core_144_full_internal.json",
        "cadmr_bench_v27_core_144_dev.json",
        "cadmr_bench_v27_core_144_validation.json",
        "cadmr_bench_v27_core_144_hidden_test.json",
        "release_split_assignments.csv",
    ]
    assert not any((RELEASE / name).exists() for name in prohibited)
