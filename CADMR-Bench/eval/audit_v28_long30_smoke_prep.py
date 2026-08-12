"""Audit the no-API CADMR Long-30 adapter smoke-preparation package."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from typing import Any

import yaml

import adapt_v28_long30 as adapter
import build_long_eval_prompts as prompt_builder
import run_cadmr_long_eval as runner


TASK_ID = "EVAL-V28-LONG30-CADMR-ADAPTER-SMOKE-PREP"


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def audit(args: argparse.Namespace) -> dict[str, Any]:
    long_path = Path(args.long_data)
    core_path = Path(args.core_data)
    task_dir = Path(args.task_dir)
    adapted = json.loads((task_dir / "long30_balanced6_eval.json").read_text(encoding="utf-8"))
    ledger = read_jsonl(task_dir / "long30_balanced6_contract_ledger.jsonl")
    prompts = read_jsonl(task_dir / "baseline_prompts_mock_input.jsonl")
    baseline = read_jsonl(task_dir / "baseline_mock_outputs.jsonl")
    cadmr = read_jsonl(task_dir / "cadmr_mock_outputs.jsonl")
    cache_files = sorted((task_dir / "cache").glob("*.json"))

    gates: dict[str, bool] = {}
    gates["long30_authority"] = sha256_file(long_path) == adapter.EXPECTED_LONG_SHA256
    gates["core480_authority"] = sha256_file(core_path) == adapter.EXPECTED_CORE_SHA256
    gates["balanced_adapter_shape"] = (
        len(adapted) == len(ledger) == 6
        and len({row.get("category") for row in adapted}) == 6
        and all(len(row.get("haystack_session", [])) == 60 for row in adapted)
        and all(len(row.get("session_timestamps", [])) == 60 for row in adapted)
        and all(len(row.get("probing_queries", {})) == 3 for row in adapted)
    )
    gates["no_constraint_preload"] = all(
        row.get("active_constraints") == [] for row in adapted
    ) and all(row.get("active_constraints_preloaded") == 0 for row in ledger)

    expected_prompts = prompt_builder.build_prompts(adapted)
    gates["baseline_prompt_projection"] = prompts == expected_prompts
    changed_gold = copy.deepcopy(adapted)
    for row in changed_gold:
        row["ordinary_memories"] = [{"memory_id": "changed-gold"}]
        row["gold_memory_usability"] = []
        row["gold_behavior"] = {"changed": True}
    gates["gold_independence"] = prompt_builder.build_prompts(changed_gold) == expected_prompts
    gates["baseline_mock"] = (
        len(baseline) == 18
        and all(row.get("backend") == "mock" for row in baseline)
        and not any(row.get("error") for row in baseline)
    )
    gates["cadmr_mock"] = (
        len(cadmr) == 18
        and all(row.get("mode") == "CADMR" for row in cadmr)
        and all(row.get("model_name") == "cadrm-rule" for row in cadmr)
        and not any(row.get("error") for row in cadmr)
    )

    cache_rows = [json.loads(path.read_text(encoding="utf-8")) for path in cache_files]
    gates["history_replayed_once"] = len(cache_rows) == 6 and all(
        row.get("audit", {}).get("history_replay_count") == 1
        and row.get("audit", {}).get("source_sessions") == 60
        and row.get("audit", {}).get("source_messages") >= 120
        for row in cache_rows
    )
    gates["cache_contract"] = all(
        row.get("schema_version") == runner.SNAPSHOT_SCHEMA
        and row.get("contract", {}).get("llm_components") == "none"
        and row.get("contract", {}).get("gold_to_model_input") == "FORBIDDEN"
        for row in cache_rows
    )
    snapshot_by_uid: dict[str, set[str]] = {}
    for row in cadmr:
        snapshot_by_uid.setdefault(str(row.get("uid")), set()).add(
            str(row.get("model_meta", {}).get("history_snapshot_sha256", ""))
        )
    gates["probe_snapshot_isolation"] = (
        len(snapshot_by_uid) == 6
        and all(len(values) == 1 and "" not in values for values in snapshot_by_uid.values())
        and all(row.get("model_meta", {}).get("probe_snapshot_isolated") is True for row in cadmr)
    )
    gates["no_api_execution"] = all(
        row.get("backend") == "mock" for row in baseline
    ) and all(row.get("model_name") == "cadrm-rule" for row in cadmr)

    pytest_run = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "CADMR-Bench/tests/test_v28_long30_eval_adapter.py",
            "-q",
        ],
        cwd=args.repo_root,
        text=True,
        capture_output=True,
        check=False,
        env={**dict(__import__("os").environ), "PYTHONDONTWRITEBYTECODE": "1"},
    )
    gates["deterministic_tests"] = pytest_run.returncode == 0

    source_hashes_after = {
        "Long-30": sha256_file(long_path),
        "Core-480": sha256_file(core_path),
    }
    gates["source_immutability"] = source_hashes_after == {
        "Long-30": adapter.EXPECTED_LONG_SHA256,
        "Core-480": adapter.EXPECTED_CORE_SHA256,
    }
    status = "PASS" if all(gates.values()) else "FAIL"
    return {
        "task_id": TASK_ID,
        "validation_status": status,
        "gates": {name: "PASS" if passed else "FAIL" for name, passed in gates.items()},
        "scope": {
            "histories": 6,
            "categories": 6,
            "sessions": 360,
            "probes": 18,
            "baseline_mock_rows": len(baseline),
            "cadmr_mock_rows": len(cadmr),
            "api_calls": 0,
            "formal_experiments_run": False,
        },
        "source_hashes_after": source_hashes_after,
        "pytest": {
            "returncode": pytest_run.returncode,
            "summary": (pytest_run.stdout + pytest_run.stderr).strip(),
        },
        "naming": "CADMR",
    }


def write_package(args: argparse.Namespace, report: dict[str, Any]) -> None:
    task_dir = Path(args.task_dir).resolve()
    report_path = task_dir / "validation_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    manifest = {
        "task_id": TASK_ID,
        "task_status": "COMPLETE" if report["validation_status"] == "PASS" else "REVISION_REQUIRED",
        "preparation_status": report["validation_status"],
        "long30_sha256": adapter.EXPECTED_LONG_SHA256,
        "core480_sha256": adapter.EXPECTED_CORE_SHA256,
        "smoke_histories": 6,
        "smoke_probes": 18,
        "api_calls": 0,
        "formal_experiments_run": False,
        "long480_generated": False,
        "model_logic_modified": False,
        "source_datasets_modified": False,
        "experiment_approval_granted": False,
        "method_name": "CADMR",
    }
    (task_dir / "manifest.yaml").write_text(
        yaml.safe_dump(manifest, sort_keys=False, allow_unicode=False), encoding="utf-8"
    )

    repo_root = Path(args.repo_root)
    paths = [
        repo_root / "CADMR-Bench/eval/adapt_v28_long30.py",
        repo_root / "CADMR-Bench/eval/build_long_eval_prompts.py",
        repo_root / "CADMR-Bench/eval/run_cadmr_long_eval.py",
        repo_root / "CADMR-Bench/eval/audit_v28_long30_smoke_prep.py",
        repo_root / "CADMR-Bench/tests/test_v28_long30_eval_adapter.py",
    ]
    paths.extend(path for path in task_dir.rglob("*") if path.is_file() and path.name != "SHA256SUMS.txt")
    lines = []
    for path in sorted(set(paths)):
        lines.append(f"{sha256_file(path)}  {path.relative_to(repo_root)}")
    (task_dir / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Audit CADMR Long-30 smoke preparation.")
    parser.add_argument("--repo-root", required=True)
    parser.add_argument("--long-data", required=True)
    parser.add_argument("--core-data", required=True)
    parser.add_argument("--task-dir", required=True)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    report = audit(args)
    write_package(args, report)
    print(f"CADMR Long-30 smoke-preparation audit: {report['validation_status']}")
    return 0 if report["validation_status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
