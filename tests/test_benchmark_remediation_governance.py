from copy import deepcopy
from pathlib import Path
import shutil
import sys

import yaml


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import paper_workflow


def _load(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _dump(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")


def _authorized_root(tmp_path):
    paper_workflow.bootstrap(tmp_path)
    contract = paper_workflow.BENCHMARK_REMEDIATION_AUTHORIZATIONS["BENCH-T05I"]
    for relative in [contract["frozen_release"]["path"], *contract["protected_manuscript_hashes"]]:
        source = ROOT / relative
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    record = tmp_path / contract["authorization_record"]
    record.parent.mkdir(parents=True, exist_ok=True)
    record.write_text("Repository-owner authorization recorded.\n", encoding="utf-8")
    return contract


def _authorized_release_root(tmp_path):
    paper_workflow.bootstrap(tmp_path)
    contract = paper_workflow.BENCHMARK_RELEASE_AUTHORIZATIONS["BENCH-T06"]
    for source in contract["protected_sources"]:
        origin = ROOT / source["path"]
        target = tmp_path / source["path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(origin, target)
    record = tmp_path / contract["authorization_record"]
    record.parent.mkdir(parents=True, exist_ok=True)
    record.write_text("Repository-owner authorization recorded.\n", encoding="utf-8")
    return contract


def test_normal_writing_tasks_cannot_modify_protected_scientific_paths():
    for path in [
        "CADMR-Bench/data/example.json",
        "CADMR-Bench/eval/score_outputs_v2.py",
        "results/formal.json",
    ]:
        issues = paper_workflow.benchmark_remediation_path_issues("INTRO-T01", [path])
        assert issues
        assert "no explicit repository-owner" in issues[0]


def test_bench_t05i_accepts_only_declared_candidate_scope():
    accepted = [
        "CADMR-Bench/scripts/schema.py",
        "CADMR-Bench/eval/score_outputs_v2.py",
        "CADMR-Bench/config/eval_protocol_v0_1.yaml",
        "CADMR-Bench/tests/test_schema_v0_1.py",
        "CADMR-Bench/data/cadmr_bench_v0_1_medium_candidate.json",
        "CADMR-Bench/releases/cadmr_bench_v0_1_medium_candidate/manifest.yaml",
        "tests/test_benchmark_remediation_governance.py",
    ]

    assert paper_workflow.benchmark_remediation_path_issues("BENCH-T05I", accepted) == []


def test_bench_t05i_rejects_frozen_results_manuscript_and_unrelated_paths():
    rejected = [
        "CADMR-Bench/data/cadmr_medium_final.json",
        "CADMR-Bench/eval/results/formal.json",
        "CADMR-Bench/reports/cadmr_bench_v0_medium_manifest.json",
        "writing/sections/01_introduction/final.md",
        "writing/sections/02_related_work/final.md",
        "writing/sections/03_cadmr_bench/draft_parts/BENCH-T05.md",
        "cadmr/pipeline.py",
        "references/references.bib",
    ]

    issues = paper_workflow.benchmark_remediation_path_issues("BENCH-T05I", rejected)

    assert len(issues) == len(rejected)
    assert all("protected path" in issue or "outside the declared scope" in issue for issue in issues)


def test_future_remediation_is_not_authorized_by_task_type_or_self_metadata():
    fake = {
        "task_id": "BENCH-T99I",
        "task_type": "BENCHMARK_REMEDIATION",
        "remediation_authorization": deepcopy(
            paper_workflow.BENCHMARK_REMEDIATION_AUTHORIZATIONS["BENCH-T05I"]
        ),
    }

    issues = paper_workflow.benchmark_remediation_authorization_issues(
        fake, [fake], verify_protected_files=False
    )

    assert issues == ["BENCH-T99I is not explicitly authorized for BENCHMARK_REMEDIATION"]


def test_formal_inference_and_approval_operations_remain_prohibited():
    for operation in [
        "formal_experiment",
        "model_inference",
        "human_review_approval",
        "final_release_approval",
        "results_integration",
    ]:
        assert paper_workflow.benchmark_remediation_operation_issues("BENCH-T05I", operation)
    assert paper_workflow.benchmark_remediation_operation_issues("BENCH-T05I", "automated_audit") == []


def test_authorized_ready_transition_requires_completed_governance_and_preserves_progress(tmp_path):
    _authorized_root(tmp_path)
    registry_path = tmp_path / "writing" / "task_registry.yaml"
    registry = _load(registry_path)
    by_id = {task["task_id"]: task for task in registry["tasks"]}
    by_id["BENCH-T05"]["status"] = "COMPLETE"
    by_id["BENCH-T05G"]["status"] = "COMPLETE"
    by_id["BENCH-T05I"]["status"] = "BLOCKED"
    by_id["BENCH-T05I"]["blocking_issues"] = ["policy blocked"]
    _dump(registry_path, registry)
    _, sections_before, tasks_before = paper_workflow.load_state(tmp_path)
    progress_before = paper_workflow.calculate_paper_progress(sections_before, tasks_before)

    paper_workflow.transition_task("BENCH-T05I", "READY", tmp_path)

    _, sections_after, tasks_after = paper_workflow.load_state(tmp_path)
    after = {task["task_id"]: task for task in tasks_after}
    assert after["BENCH-T05I"]["status"] == "READY"
    assert after["BENCH-T06"]["status"] == "NOT_STARTED"
    assert paper_workflow.find_current_task(tasks_after)["task_id"] == "BENCH-T05I"
    assert paper_workflow.calculate_paper_progress(sections_after, tasks_after) == progress_before


def test_ready_transition_rejects_incomplete_governance(tmp_path):
    _authorized_root(tmp_path)
    registry_path = tmp_path / "writing" / "task_registry.yaml"
    registry = _load(registry_path)
    by_id = {task["task_id"]: task for task in registry["tasks"]}
    by_id["BENCH-T05"]["status"] = "COMPLETE"
    by_id["BENCH-T05I"]["status"] = "BLOCKED"
    by_id["BENCH-T05I"]["blocking_issues"] = ["policy blocked"]
    _dump(registry_path, registry)

    try:
        paper_workflow.transition_task("BENCH-T05I", "READY", tmp_path)
    except SystemExit as exc:
        assert "requires completed governance task BENCH-T05G" in str(exc)
    else:
        raise AssertionError("READY transition unexpectedly bypassed governance")


def test_remediation_cannot_jump_from_blocked_to_execution(tmp_path):
    _authorized_root(tmp_path)
    registry_path = tmp_path / "writing" / "task_registry.yaml"
    registry = _load(registry_path)
    by_id = {task["task_id"]: task for task in registry["tasks"]}
    by_id["BENCH-T05"]["status"] = "COMPLETE"
    by_id["BENCH-T05G"]["status"] = "COMPLETE"
    by_id["BENCH-T05I"]["status"] = "BLOCKED"
    by_id["BENCH-T05I"]["blocking_issues"] = ["policy blocked"]
    _dump(registry_path, registry)

    try:
        paper_workflow.transition_task("BENCH-T05I", "IN_PROGRESS", tmp_path)
    except SystemExit as exc:
        assert "must be separated by READY" in str(exc)
    else:
        raise AssertionError("BENCH-T05I skipped the READY governance boundary")


def test_frozen_and_manuscript_hashes_are_enforced(tmp_path):
    contract = _authorized_root(tmp_path)
    registry = _load(tmp_path / "writing" / "task_registry.yaml")
    by_id = {task["task_id"]: task for task in registry["tasks"]}
    by_id["BENCH-T05"]["status"] = "COMPLETE"
    by_id["BENCH-T05G"]["status"] = "COMPLETE"
    task = by_id["BENCH-T05I"]
    frozen = tmp_path / contract["frozen_release"]["path"]
    frozen.write_text("changed", encoding="utf-8")

    issues = paper_workflow.benchmark_remediation_authorization_issues(task, registry["tasks"], tmp_path)
    assert any("frozen release checksum mismatch" in issue for issue in issues)

    shutil.copyfile(ROOT / contract["frozen_release"]["path"], frozen)
    protected = next(iter(contract["protected_manuscript_hashes"]))
    (tmp_path / protected).write_text("changed", encoding="utf-8")
    issues = paper_workflow.benchmark_remediation_authorization_issues(task, registry["tasks"], tmp_path)
    assert any("protected manuscript checksum mismatch" in issue for issue in issues)


def test_candidate_completion_rejects_approval_and_release_state_escalation(tmp_path):
    contract = _authorized_root(tmp_path)
    registry = _load(tmp_path / "writing" / "task_registry.yaml")
    by_id = {task["task_id"]: task for task in registry["tasks"]}
    by_id["BENCH-T05"]["status"] = "COMPLETE"
    by_id["BENCH-T05G"]["status"] = "COMPLETE"
    task = by_id["BENCH-T05I"]
    successor = contract["successor_release"]
    candidate = tmp_path / successor["path"]
    candidate.parent.mkdir(parents=True, exist_ok=True)
    candidate.write_text("{}\n", encoding="utf-8")
    manifest = {
        "release_id": contract["frozen_release"]["release_id"],
        "schema_version": successor["schema_version"],
        "sha256": paper_workflow.sha256_file(candidate),
        "audit_status": "AUTOMATED_AUDIT_PASS",
        "human_review_status": "COMPLETE",
        "experiment_approval": "APPROVED",
        "candidate_status": "FINAL_RELEASE_APPROVED",
    }
    _dump(tmp_path / successor["manifest_path"], manifest)

    issues = paper_workflow.benchmark_remediation_completion_issues(task, registry["tasks"], tmp_path)

    assert any("release_id must be" in issue for issue in issues)
    assert any("human_review_status must be PENDING" in issue for issue in issues)
    assert any("experiment_approval must be BLOCKED" in issue for issue in issues)
    assert any("candidate_status must be CANDIDATE_READY_FOR_HUMAN_REVIEW" in issue for issue in issues)
    assert any("must differ from the frozen release ID" in issue for issue in issues)


def test_bench_t06_gate_uses_frozen_dependencies_while_experiments_remain_blocked(tmp_path):
    _authorized_release_root(tmp_path)
    registry = _load(tmp_path / "writing" / "task_registry.yaml")
    by_id = {task["task_id"]: task for task in registry["tasks"]}
    initial = paper_workflow.bench_t06_gate_issues(registry["tasks"], tmp_path)
    assert any("BENCH-T05O" in issue for issue in initial)
    assert any("EVAL-T01" in issue for issue in initial)

    by_id["BENCH-T05O"]["status"] = "COMPLETE"
    by_id["EVAL-T01"]["status"] = "COMPLETE"
    issues = paper_workflow.bench_t06_gate_issues(registry["tasks"], tmp_path)
    assert issues == []


def test_blocked_bench_t06_is_not_recommended_after_remediation_completion(tmp_path, monkeypatch):
    contract = _authorized_root(tmp_path)
    registry = _load(tmp_path / "writing" / "task_registry.yaml")
    by_id = {task["task_id"]: task for task in registry["tasks"]}
    by_id["BENCH-T05"]['status'] = "COMPLETE"
    by_id["BENCH-T05G"]["status"] = "COMPLETE"
    by_id["BENCH-T05I"]["status"] = "COMPLETE"
    _dump(
        tmp_path / contract["successor_release"]["manifest_path"],
        {"experiment_approval": "BLOCKED"},
    )
    monkeypatch.setattr(paper_workflow, "ROOT", tmp_path)

    next_task = paper_workflow.find_next_task(registry["tasks"])

    assert next_task is None or next_task["task_id"] != "BENCH-T06"
