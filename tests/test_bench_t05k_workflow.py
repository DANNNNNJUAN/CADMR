from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import sys

import yaml


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import paper_workflow


def test_bench_t05k_is_explicitly_authorized_and_non_gating():
    task = next(item for item in paper_workflow.TASKS if item.task_id == "BENCH-T05K")
    assert task.task_type == "BENCHMARK_REMEDIATION"
    assert task.dependencies == ("BENCH-T05J",)
    assert task.auto_recommend is False
    assert task.task_type in paper_workflow.NON_GATING_TASK_TYPES
    assert "BENCH-T05K" in paper_workflow.BENCHMARK_REMEDIATION_AUTHORIZATIONS
    assert "BENCH-T05L" in paper_workflow.BENCHMARK_REMEDIATION_AUTHORIZATIONS
    assert "BENCH-T05M" in paper_workflow.BENCHMARK_REMEDIATION_AUTHORIZATIONS


def test_bench_t05k_path_scope_is_narrow():
    accepted = [
        "CADMR-Bench/scripts/successor_schema_v1.py",
        "CADMR-Bench/scripts/select_v27_sources.py",
        "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/release_plan.yaml",
        "CADMR-Bench/tests/test_successor_v1_planning.py",
        "writing/sections/03_cadmr_bench/draft_parts/BENCH-T05K.md",
    ]
    rejected = [
        "CADMR-Bench/data/cadmr_bench_v26_hard_80each_60session_humanized.json",
        "CADMR-Bench/data/cadmr_bench_v27_core_144_candidate.json",
        "CADMR-Bench/eval/score_outputs_v2.py",
        "writing/sections/01_introduction/final.md",
        "results/formal.json",
        "cadmr/pipeline.py",
    ]
    assert paper_workflow.benchmark_remediation_path_issues("BENCH-T05K", accepted) == []
    assert len(paper_workflow.benchmark_remediation_path_issues("BENCH-T05K", rejected)) == len(rejected)


def test_bench_t05k_authorization_and_completion_contract_pass_current_artifacts():
    tasks = yaml.safe_load((ROOT / "writing/task_registry.yaml").read_text())["tasks"]
    task = next(item for item in tasks if item["task_id"] == "BENCH-T05K")
    assert paper_workflow.benchmark_remediation_authorization_issues(task, tasks, ROOT) == []
    assert paper_workflow.benchmark_remediation_completion_issues(task, tasks, ROOT) == []


def test_bench_t05k_status_cannot_change_manuscript_progress():
    section_data = yaml.safe_load((ROOT / "writing/section_registry.yaml").read_text())["sections"]
    tasks = yaml.safe_load((ROOT / "writing/task_registry.yaml").read_text())["tasks"]
    before = deepcopy(tasks)
    after = deepcopy(tasks)
    next(item for item in before if item["task_id"] == "BENCH-T05K")["status"] = "NOT_STARTED"
    next(item for item in after if item["task_id"] == "BENCH-T05K")["status"] = "COMPLETE"
    assert paper_workflow.calculate_paper_progress(section_data, before) == paper_workflow.calculate_paper_progress(section_data, after)


def test_bench_t06_remains_closed_and_unstarted():
    tasks = yaml.safe_load((ROOT / "writing/task_registry.yaml").read_text())["tasks"]
    assert next(item for item in tasks if item["task_id"] == "BENCH-T06")["status"] == "NOT_STARTED"
    assert paper_workflow.bench_t06_gate_issues(tasks, ROOT)
