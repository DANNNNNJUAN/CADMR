from pathlib import Path
import sys

import yaml


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import paper_workflow


def test_working_approval_selector_ignores_completed_and_superseded_tasks():
    tasks = [
        {
            "task_id": "OLD",
            "section_id": "03_cadmr_bench",
            "task_type": "SECTION_WORKING_APPROVAL",
            "status": "COMPLETE",
        },
        {
            "task_id": "SUPERSEDED",
            "section_id": "03_cadmr_bench",
            "task_type": "SECTION_WORKING_APPROVAL",
            "status": "READY",
            "lifecycle_status": "SUPERSEDED_BY_SUCCESSOR",
        },
        {
            "task_id": "ACTIVE",
            "section_id": "03_cadmr_bench",
            "task_type": "SECTION_WORKING_APPROVAL",
            "status": "READY",
        },
    ]

    selected = paper_workflow._select_working_approval_task(tasks, "03_cadmr_bench")

    assert selected["task_id"] == "ACTIVE"


def test_section03_approval_authority_hashes_and_locked_core_are_valid():
    task = {
        "approved_candidate_path": (
            "writing/sections/03_cadmr_bench/cross_benchmark_scientific_review/"
            "human_adoption/section03_human_adopted_revision.md"
        ),
        "approval_hashes": {
            "candidate": paper_workflow.SECTION03_APPROVED_CANDIDATE_SHA256,
            "adoption_package": paper_workflow.SECTION03_ADOPTION_PACKAGE_SHA256,
            "reviewer_return": paper_workflow.SECTION03_REVIEWER_RETURN_SHA256,
        },
    }

    assert paper_workflow._section03_working_approval_authority_issues(task, ROOT) == []


def test_new_human_approval_overrides_prior_section03_completion_state():
    tasks = [
        {
            "task_id": "PAPER-SECTION03-EVIDENCE-BOUNDED-DRAFT-COMPLETION",
            "status": "PAPER_SECTION03_EVIDENCE_BOUNDED_DRAFT_COMPLETE",
            "task_type": "SECTION_EVIDENCE_BOUNDED_DRAFT_COMPLETION",
        },
        {
            "task_id": "REAL-HUMAN-SECTION03-WORKING-DRAFT-APPROVAL",
            "status": "COMPLETE",
            "task_type": "SECTION_WORKING_APPROVAL",
            "human_approval": "APPROVED",
        },
    ]

    assert paper_workflow._derive_section_status(tasks, None) == "WORKING_DRAFT_APPROVED"
    assert paper_workflow._derive_writing_status(tasks) == "WORKING_DRAFT_APPROVED"


def test_superseded_section03_approval_does_not_override_long30_revision():
    tasks = [
        {
            "task_id": "REAL-HUMAN-SECTION03-WORKING-DRAFT-APPROVAL",
            "status": "COMPLETE",
            "task_type": "SECTION_WORKING_APPROVAL",
            "human_approval": "APPROVED",
            "lifecycle_status": (
                "SUPERSEDED_BY_PAPER-SECTION03-LONG30-EVIDENCE-REBASE_"
                "FOR_PREVIOUS_CORE480_SECTION03_ONLY"
            ),
        },
        {
            "task_id": "PAPER-SECTION03-LONG30-EVIDENCE-REBASE",
            "status": "COMPLETE",
            "task_type": "SECTION_REVISION",
            "human_approval": "PENDING",
        },
    ]

    assert paper_workflow._derive_section_status(tasks, None) == "HUMAN_REVIEW_PENDING"
    assert paper_workflow._derive_writing_status(tasks) == "DRAFTING"


def test_blocked_noncurrent_work_does_not_hide_next_ready_task():
    tasks = [
        {
            "task_id": "BLOCKED-EVALUATION",
            "section_id": "05_experimental_setup",
            "task_type": "EVALUATOR_FREEZE",
            "status": "BLOCKED",
            "dependencies": [],
        },
        {
            "task_id": "METHOD-T01",
            "section_id": "04_cadmr_framework",
            "task_type": "EVIDENCE_AUDIT",
            "status": "READY",
            "dependencies": [],
        },
    ]

    assert paper_workflow.find_current_task(tasks)["task_id"] == "METHOD-T01"


def test_materialized_long30_approval_is_preserved_as_superseded_provenance():
    candidate = ROOT / (
        "writing/sections/03_cadmr_bench/long30_evidence_rebase/"
        "human_adoption/section03_long30_human_adopted.md"
    )
    merged = ROOT / "writing/sections/03_cadmr_bench/merged_draft.md"
    final = ROOT / "writing/sections/03_cadmr_bench/final.md"
    state = yaml.safe_load(
        (ROOT / "writing/sections/03_cadmr_bench/section_state.yaml").read_text()
    )

    expected = "4b63f5c82c8796e30c4d79c531c5624a94e823d6e22e218e7686f696d3408951"
    assert paper_workflow.sha256_file(candidate) == expected
    task_data = yaml.safe_load((ROOT / "writing/task_registry.yaml").read_text())
    adoption = next(
        task
        for task in task_data["tasks"]
        if task["task_id"] == "REAL-HUMAN-SECTION03-LONG30-WORKING-DRAFT-ADOPTION"
    )
    assert adoption["status"] == "COMPLETE"
    assert adoption["human_approval"] == "APPROVED"
    assert adoption["superseded_by"] == "PAPER-SECTION03-STALE-ALIGNED-STATISTICS-RELOCATION"
    relocation = next(
        task
        for task in task_data["tasks"]
        if task["task_id"] == "PAPER-SECTION03-STALE-ALIGNED-STATISTICS-RELOCATION"
    )
    manifest = yaml.safe_load((ROOT / relocation["output_path"]).read_text())
    expected_revision = manifest["revised_section03_sha256"]
    assert expected_revision == "e701f14bd6bf2b3b4f80f0f523694b9d9199bfe552a25bf6c9723da5aa850407"
    current_revision = next(
        task
        for task in task_data["tasks"]
        if task["task_id"] == "PAPER-REVIEWER-REMEDIATION-20260809-R1-SECTION03"
    )
    assert current_revision["status"] == "REVISION_REQUIRED"
    assert current_revision["human_approval"] == "PENDING"
    assert paper_workflow.sha256_file(merged) == current_revision["candidate_sha256"]
    assert paper_workflow.sha256_file(final) == current_revision["candidate_sha256"]
    assert paper_workflow.sha256_file(ROOT / current_revision["output_path"]) == current_revision["candidate_sha256"]
    assert state["status"] == "REVISION_REQUIRED"
    assert state["writing_status"] == "REVISION_REQUIRED"
    assert state["working_draft_approval"] == "PENDING"
    assert state["previous_status"] == "WORKING_DRAFT_APPROVED"
    assert state["preview_export_ready"] is False
    assert state["final_approval"] == "PENDING"
    assert state["overleaf_ready"] is False
