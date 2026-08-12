"""Validate CADMR writing workflow state files."""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from citation_workflow import AUDIT_RESULTS, CLAIM_TYPES, REQUEST_STATUSES, SENSITIVITIES

from paper_workflow import (
    ACTIVE_TASK_STATES,
    BENCHMARK_EXPANSION_AUTHORIZATIONS,
    BENCHMARK_REMEDIATION_AUTHORIZATIONS,
    BENCHMARK_RELEASE_AUTHORIZATIONS,
    EVALUATION_DESIGN_AUTHORIZATIONS,
    EVALUATOR_FREEZE_AUTHORIZATIONS,
    EVALUATOR_IMPLEMENTATION_AUTHORIZATIONS,
    HUMAN_ONLY_PAPER_STATES,
    PAPER_STATES,
    REVIEW_OUTCOMES,
    WRITING_STATUSES,
    CITATION_STATUSES,
    EVIDENCE_STATUSES,
    ROOT,
    SECTION_STATES,
    TASK_STATES,
    calculate_paper_progress,
    calculate_section_progress,
    bench_t06_gate_issues,
    benchmark_remediation_authorization_issues,
    benchmark_remediation_completion_issues,
    benchmark_release_authorization_issues,
    benchmark_release_completion_issues,
    benchmark_expansion_authorization_issues,
    benchmark_section_completion_issues,
    evaluation_design_authorization_issues,
    evaluation_design_completion_issues,
    evaluator_implementation_authorization_issues,
    evaluator_implementation_completion_issues,
    evaluator_freeze_authorization_issues,
    evaluator_freeze_completion_issues,
    configured_main_section_ids,
    derive_paper_status,
    detect_dependency_cycles,
    explicit_paper_integration_active,
    find_current_task,
    preview_export_validation_issues,
    required_main_sections_below_merged,
    task_is_superseded,
    _section_final_readiness_issues,
    _section_working_readiness_issues,
    _section03_working_approval_authority_issues,
    _derive_writing_status,
    _derive_section_status,
    SECTION03_APPROVED_CANDIDATE_SHA256,
    sha256_file,
    section_tasks,
    task_dependency_is_satisfied,
)

PAPER_APPROVAL_FIELDS = {
    "STRUCTURE_APPROVED": "structure",
    "OVERLEAF_READY": "overleaf_ready",
    "SUBMISSION_READY": "submission_ready",
}


@dataclass
class ValidationResult:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def format(self) -> str:
        lines = ["# Writing Workflow Validation", ""]
        lines.append(f"errors: {len(self.errors)}")
        lines.append(f"warnings: {len(self.warnings)}")
        if self.errors:
            lines.append("")
            lines.append("## Errors")
            lines.extend(f"- {item}" for item in self.errors)
        if self.warnings:
            lines.append("")
            lines.append("## Warnings")
            lines.extend(f"- {item}" for item in self.warnings)
        if not self.errors and not self.warnings:
            lines.append("")
            lines.append("Validation passed.")
        return "\n".join(lines) + "\n"


def _has_pending_section_revision(section_id: str, tasks: list[dict[str, Any]]) -> bool:
    """Return whether a newer candidate has suspended the section's prior approval."""

    return any(
        task.get("section_id") == section_id
        and task.get("task_type") == "SECTION_REVISION"
        and task.get("status") == "REVISION_REQUIRED"
        and task.get("human_approval") == "PENDING"
        and not task_is_superseded(task)
        for task in tasks
    )


def read_yaml(path: Path, result: ValidationResult) -> Any:
    try:
        with path.open("r", encoding="utf-8") as handle:
            return yaml.safe_load(handle) or {}
    except yaml.YAMLError as exc:
        result.errors.append(f"Malformed YAML in {path}: {exc}")
    except FileNotFoundError:
        result.errors.append(f"Missing required file: {path}")
    return {}


def validate_workflow(root: Path = ROOT, *, strict: bool = False) -> ValidationResult:
    result = ValidationResult()
    writing_root = root / "writing"
    paper = read_yaml(writing_root / "paper_state.yaml", result)
    sections_data = read_yaml(writing_root / "section_registry.yaml", result)
    tasks_data = read_yaml(writing_root / "task_registry.yaml", result)
    claims = read_yaml(writing_root / "claims.yaml", result)
    results_manifest = read_yaml(writing_root / "results_manifest.yaml", result)
    citation_manifest = read_yaml(writing_root / "citation_manifest.yaml", result)
    citation_requests = read_yaml(writing_root / "citation_requests.yaml", result)
    project_spec = read_yaml(writing_root / "project_spec.yaml", result)

    for name, document in [
        ("paper_state.yaml", paper),
        ("section_registry.yaml", sections_data),
        ("task_registry.yaml", tasks_data),
        ("claims.yaml", claims),
        ("results_manifest.yaml", results_manifest),
        ("citation_manifest.yaml", citation_manifest),
        ("citation_requests.yaml", citation_requests),
        ("project_spec.yaml", project_spec),
    ]:
        if document.get("schema_version") != "1.0.0":
            result.errors.append(f"{name}: schema_version must be 1.0.0")

    sections = sections_data.get("sections", [])
    tasks = tasks_data.get("tasks", [])
    if not isinstance(sections, list):
        result.errors.append("section_registry.yaml sections must be a list")
        sections = []
    if not isinstance(tasks, list):
        result.errors.append("task_registry.yaml tasks must be a list")
        tasks = []

    section_ids = _unique_ids(sections, "section_id", "section", result)
    task_ids = _unique_ids(tasks, "task_id", "task", result)
    task_by_id = {task.get("task_id"): task for task in tasks if isinstance(task, dict)}
    section_by_id = {section.get("section_id"): section for section in sections if isinstance(section, dict)}
    workflow_config = project_spec.get("writing_workflow", {})
    if workflow_config.get("paper_integration_requires_main_sections_merged") is not True:
        result.errors.append(
            "project_spec.yaml must require merged main sections before paper integration"
        )
    if workflow_config.get("preview_export_is_non_gating") is not True:
        result.errors.append("project_spec.yaml must define preview export as non-gating")
    configured_main_slugs = project_spec.get("paper", {}).get("proposed_main_sections", [])
    required_main_ids = configured_main_section_ids(project_spec, sections)
    if not isinstance(configured_main_slugs, list) or not configured_main_slugs:
        result.errors.append("project_spec.yaml must define required main sections")
    elif len(required_main_ids) != len(configured_main_slugs):
        resolved_slugs = {
            section.get("slug") for section in sections if section.get("section_id") in required_main_ids
        }
        missing_slugs = [slug for slug in configured_main_slugs if slug not in resolved_slugs]
        result.errors.append(
            "project_spec.yaml main sections are missing from section_registry.yaml: "
            + ", ".join(str(slug) for slug in missing_slugs)
        )

    if paper.get("paper_status") not in PAPER_STATES:
        result.errors.append(f"Unknown paper state: {paper.get('paper_status')}")
    activation = paper.get("full_paper_integration", {})
    if not isinstance(activation, dict):
        result.errors.append("paper_state full_paper_integration must be an object")
    elif not isinstance(activation.get("active"), bool):
        result.errors.append("paper_state full_paper_integration.active must be true or false")
    elif activation.get("active") is True and activation.get("human_approval") != "APPROVED":
        result.errors.append("active full-paper integration requires explicit human approval")
    if paper.get("paper_status") in HUMAN_ONLY_PAPER_STATES:
        approvals = paper.get("human_approval", {})
        approval_field = PAPER_APPROVAL_FIELDS.get(paper.get("paper_status"))
        if not isinstance(approvals, dict) or approvals.get(approval_field) != "APPROVED":
            result.errors.append(
                f"Paper state {paper.get('paper_status')} requires human_approval.{approval_field}: APPROVED"
            )
    if paper.get("paper_status") in {"OVERLEAF_READY", "SUBMISSION_READY"}:
        not_ready = [
            section.get("section_id")
            for section in sections
            if section.get("required_task_ids")
            and section.get("status") != "OVERLEAF_READY"
        ]
        if not_ready:
            result.errors.append(
                f"Paper state {paper.get('paper_status')} requires all taskful sections OVERLEAF_READY: "
                + ", ".join(str(item) for item in not_ready)
            )

    for section in sections:
        if not isinstance(section, dict):
            result.errors.append("section entry must be an object")
            continue
        sid = section.get("section_id")
        if section.get("status") not in SECTION_STATES:
            result.errors.append(f"{sid}: unknown section state {section.get('status')}")
        if section.get("writing_status") not in WRITING_STATUSES:
            result.errors.append(f"{sid}: unknown writing_status {section.get('writing_status')}")
        if section.get("citation_status") not in CITATION_STATUSES:
            result.errors.append(f"{sid}: unknown citation_status {section.get('citation_status')}")
        if section.get("evidence_status") not in EVIDENCE_STATUSES:
            result.errors.append(f"{sid}: unknown evidence_status {section.get('evidence_status')}")
        if not isinstance(section.get("preview_export_ready"), bool):
            result.errors.append(f"{sid}: preview_export_ready must be true or false")
        if not isinstance(section.get("overleaf_ready"), bool):
            result.errors.append(f"{sid}: overleaf_ready must be true or false")
        expected_overleaf_ready = section.get("status") == "OVERLEAF_READY"
        if section.get("overleaf_ready") is not expected_overleaf_ready:
            result.errors.append(
                f"{sid}: overleaf_ready is {section.get('overleaf_ready')}, expected {expected_overleaf_ready}"
            )
        for issue in preview_export_validation_issues(section, root):
            result.errors.append(f"{sid}: {issue}")
        if section.get("status") == "BLOCKED" and not section.get("blocking_issues"):
            result.errors.append(f"{sid}: BLOCKED section must include a reason")
        if section.get("status") == "WORKING_DRAFT_APPROVED":
            if section.get("working_draft_approval") != "APPROVED":
                result.errors.append(f"{sid}: WORKING_DRAFT_APPROVED requires working_draft_approval: APPROVED")
            for issue in _section_working_readiness_issues(section, root):
                result.errors.append(f"{sid}: working draft is not ready: {issue}")
        if section.get("status") in {"FINAL_APPROVED", "APPROVED"}:
            if section.get("final_approval") != "APPROVED":
                result.errors.append(f"{sid}: FINAL_APPROVED requires final_approval: APPROVED")
            for issue in _section_final_readiness_issues(section, root):
                result.errors.append(f"{sid}: final-approved section is not ready: {issue}")
        if section.get("status") == "OVERLEAF_READY":
            if section.get("final_approval") != "APPROVED":
                result.errors.append(f"{sid}: OVERLEAF_READY requires final approval")
            for issue in _section_final_readiness_issues(section, root, include_latex=True):
                result.errors.append(f"{sid}: OVERLEAF_READY section is not ready: {issue}")
        required_task_ids = section.get("required_task_ids", [])
        if not isinstance(required_task_ids, list):
            result.errors.append(f"{sid}: required_task_ids must be a list")
        for task_id in required_task_ids:
            if task_id not in task_ids:
                result.errors.append(f"{sid}: required task missing from registry: {task_id}")
            elif task_by_id.get(task_id, {}).get("section_id") != sid:
                result.errors.append(f"{sid}: required task belongs to another section: {task_id}")
        registered_for_section = {task.get("task_id") for task in section_tasks(sid, tasks)}
        declared_for_section = set(required_task_ids) | set(section.get("optional_task_ids", []))
        if registered_for_section != declared_for_section:
            result.errors.append(f"{sid}: required/optional task declarations do not match registered section tasks")
        expected_section_status = _derive_section_status(
            section_tasks(sid, tasks),
            find_current_task(tasks, sid),
        )
        if section.get("status") != expected_section_status:
            result.errors.append(
                f"{sid}: section status is {section.get('status')}, expected {expected_section_status}"
            )
        expected_writing_status = _derive_writing_status(section_tasks(sid, tasks))
        if section.get("writing_status") != expected_writing_status:
            result.errors.append(
                f"{sid}: writing_status is {section.get('writing_status')}, expected {expected_writing_status}"
            )
        _validate_section_local_state(writing_root, section, section_tasks(sid, tasks), result)

    for task in tasks:
        if not isinstance(task, dict):
            result.errors.append("task entry must be an object")
            continue
        tid = task.get("task_id")
        sid = task.get("section_id")
        if sid not in section_ids:
            result.errors.append(f"{tid}: unknown section_id {sid}")
        if task.get("status") not in TASK_STATES:
            result.errors.append(f"{tid}: unknown task state {task.get('status')}")
        if task.get("status") == "BLOCKED" and not task.get("blocking_issues"):
            result.errors.append(f"{tid}: BLOCKED task must include a reason")
        if task.get("status") == "SKIPPED" and task.get("skip_approved") is not True:
            result.errors.append(f"{tid}: SKIPPED task requires skip_approved: true")
        if (
            tid == "REAL-HUMAN-SECTION03-WORKING-DRAFT-APPROVAL"
            and not task_is_superseded(task)
        ):
            if task.get("status") == "COMPLETE":
                for issue in _section03_working_approval_authority_issues(task, root):
                    result.errors.append(f"{tid}: {issue}")
                if task.get("human_approval") != "APPROVED":
                    result.errors.append(f"{tid}: COMPLETE requires human_approval APPROVED")
                for manuscript in [
                    "writing/sections/03_cadmr_bench/merged_draft.md",
                    "writing/sections/03_cadmr_bench/final.md",
                ]:
                    path = root / manuscript
                    if not path.is_file():
                        result.errors.append(f"{tid}: promoted manuscript missing: {manuscript}")
                    elif sha256_file(path) != SECTION03_APPROVED_CANDIDATE_SHA256:
                        result.errors.append(
                            f"{tid}: promoted manuscript hash mismatch: {manuscript}"
                        )
                missing = [
                    path for path in task.get("expected_artifacts", [])
                    if not (root / path).is_file()
                ]
                if missing:
                    result.errors.append(
                        f"{tid}: missing approval artifacts: {', '.join(missing)}"
                    )
        if (
            tid == "REAL-HUMAN-SECTION03-LONG30-WORKING-DRAFT-ADOPTION"
            and not task_is_superseded(task)
        ):
            if task.get("status") == "COMPLETE":
                expected = task.get("approved_candidate_sha256")
                candidate = root / str(task.get("approved_candidate_path", ""))
                if not candidate.is_file() or sha256_file(candidate) != expected:
                    result.errors.append(f"{tid}: approved candidate hash mismatch")
                if task.get("human_approval") != "APPROVED":
                    result.errors.append(f"{tid}: COMPLETE requires human_approval APPROVED")
                for manuscript in [
                    "writing/sections/03_cadmr_bench/merged_draft.md",
                    "writing/sections/03_cadmr_bench/final.md",
                ]:
                    path = root / manuscript
                    if not path.is_file():
                        result.errors.append(f"{tid}: promoted manuscript missing: {manuscript}")
                    elif sha256_file(path) != expected:
                        result.errors.append(
                            f"{tid}: promoted manuscript hash mismatch: {manuscript}"
                        )
                missing = [
                    path for path in task.get("expected_artifacts", [])
                    if not (root / path).is_file()
                ]
                if missing:
                    result.errors.append(
                        f"{tid}: missing approval artifacts: {', '.join(missing)}"
                    )
        if (
            tid == "PAPER-SECTION03-STALE-ALIGNED-STATISTICS-RELOCATION"
            and not task_is_superseded(task)
        ):
            if task.get("status") == "COMPLETE":
                missing = [
                    path for path in task.get("expected_artifacts", [])
                    if not (root / path).is_file()
                ]
                if missing:
                    result.errors.append(
                        f"{tid}: missing relocation artifacts: {', '.join(missing)}"
                    )
                manifest_path = root / str(task.get("output_path", ""))
                if not manifest_path.is_file():
                    result.errors.append(f"{tid}: manifest is missing")
                else:
                    manifest = read_yaml(manifest_path, result)
                    expected_manifest = {
                        "task_status": "COMPLETE",
                        "section03_detailed_release_statistics_present": False,
                        "section03_release_composition_table_present": False,
                        "appendix_e_detailed_release_statistics_present": True,
                        "section04_modified": False,
                        "citation_keys_modified": False,
                        "dataset_or_results_modified": False,
                        "human_review_units": 2,
                        "human_review_completed": 0,
                        "human_review_pending": 2,
                        "section03_status": "HUMAN_REVIEW_PENDING",
                        "working_draft_approval": "PENDING",
                        "final_approval": False,
                        "preview_export_ready": False,
                        "overleaf_ready": False,
                        "long_480_generated": False,
                        "experiments_run": False,
                    }
                    for field, expected in expected_manifest.items():
                        if manifest.get(field) != expected:
                            result.errors.append(
                                f"{tid}: manifest {field} is {manifest.get(field)!r}, "
                                f"expected {expected!r}"
                            )
                    candidate = root / str(manifest.get("revised_section03_path", ""))
                    expected_hash = manifest.get("revised_section03_sha256")
                    if not candidate.is_file() or sha256_file(candidate) != expected_hash:
                        result.errors.append(f"{tid}: revised Section 03 hash mismatch")
                    for manuscript in [
                        "writing/sections/03_cadmr_bench/merged_draft.md",
                        "writing/sections/03_cadmr_bench/final.md",
                    ]:
                        path = root / manuscript
                        if not path.is_file() or sha256_file(path) != expected_hash:
                            result.errors.append(
                                f"{tid}: canonical manuscript hash mismatch: {manuscript}"
                            )
        if tid == "REAL-HUMAN-SECTION03-STALE-ALIGNED-REVIEW":
            if task.get("status") == "COMPLETE":
                missing = [
                    path for path in task.get("expected_artifacts", [])
                    if not (root / path).is_file()
                ]
                if missing:
                    result.errors.append(
                        f"{tid}: missing human-review artifacts: {', '.join(missing)}"
                    )
                manifest_path = root / str(task.get("output_path", ""))
                if not manifest_path.is_file():
                    result.errors.append(f"{tid}: manifest is missing")
                else:
                    manifest = read_yaml(manifest_path, result)
                    expected_manifest = {
                        "task_status": "COMPLETE",
                        "review_outcome": "PASS",
                        "human_review_units": 2,
                        "human_decisions_recorded": 2,
                        "accept_revision_decisions": 2,
                        "correct_revision_decisions": 0,
                        "reject_revision_decisions": 0,
                        "pending_decisions": 0,
                        "source_package_modified": False,
                        "section03_text_modified_during_review": False,
                        "appendix_e_text_modified_during_review": False,
                        "section03_human_review": "COMPLETED",
                        "appendix_e_human_review": "COMPLETED",
                        "section03_working_draft_approval": "PENDING",
                        "section03_final_approval": False,
                        "overleaf_ready": False,
                        "section04_modified": False,
                        "long_480_generated": False,
                        "experiments_run": False,
                    }
                    for field, expected in expected_manifest.items():
                        if manifest.get(field) != expected:
                            result.errors.append(
                                f"{tid}: manifest {field} is {manifest.get(field)!r}, "
                                f"expected {expected!r}"
                            )
                    section_path = root / str(manifest.get("human_adopted_section03_path", ""))
                    appendix_path = root / str(manifest.get("human_adopted_appendix_e_path", ""))
                    if (
                        not section_path.is_file()
                        or sha256_file(section_path) != manifest.get("source_section03_sha256")
                    ):
                        result.errors.append(f"{tid}: adopted Section 03 is not byte-identical")
                    if (
                        not appendix_path.is_file()
                        or sha256_file(appendix_path) != manifest.get("source_appendix_e_sha256")
                    ):
                        result.errors.append(f"{tid}: adopted Appendix E is not byte-identical")
        if (
            tid == "REAL-HUMAN-SECTION03-STALE-ALIGNED-WORKING-DRAFT-ADOPTION"
            and not task_is_superseded(task)
        ):
            if task.get("status") == "COMPLETE":
                missing = [
                    path for path in task.get("expected_artifacts", [])
                    if not (root / path).is_file()
                ]
                if missing:
                    result.errors.append(
                        f"{tid}: missing working-draft artifacts: {', '.join(missing)}"
                    )
                manifest_path = root / str(task.get("output_path", "")).replace(
                    "approval_record.md", "manifest.yaml"
                )
                if not manifest_path.is_file():
                    result.errors.append(f"{tid}: manifest is missing")
                else:
                    manifest = read_yaml(manifest_path, result)
                    expected_manifest = {
                        "task_status": "COMPLETE",
                        "human_approval": "APPROVED",
                        "section03_promoted_byte_identically": True,
                        "appendix_e_only_status_line_changed": True,
                        "scientific_wording_changed": False,
                        "data_or_citations_modified": False,
                        "section_status": "WORKING_DRAFT_APPROVED",
                        "writing_status": "WORKING_DRAFT_APPROVED",
                        "citation_status": "CITATION_COMPLETE",
                        "evidence_status": "EVIDENCE_COMPLETE",
                        "working_draft_approval": "APPROVED",
                        "final_approval": "PENDING",
                        "preview_export_ready": False,
                        "overleaf_ready": False,
                        "section04_modified": False,
                        "long_480_generated": False,
                        "experiments_run": False,
                    }
                    for field, expected in expected_manifest.items():
                        if manifest.get(field) != expected:
                            result.errors.append(
                                f"{tid}: manifest {field} is {manifest.get(field)!r}, "
                                f"expected {expected!r}"
                            )
                    expected_section = manifest.get("section03_source_sha256")
                    for manuscript in [
                        "writing/sections/03_cadmr_bench/merged_draft.md",
                        "writing/sections/03_cadmr_bench/final.md",
                    ]:
                        path = root / manuscript
                        if not path.is_file() or sha256_file(path) != expected_section:
                            result.errors.append(f"{tid}: canonical Section 03 mismatch: {manuscript}")
                    appendix_path = root / (
                        "writing/sections/10_appendix/draft_parts/"
                        "APPENDIX-E-LONG30-RELEASE-STATISTICS.md"
                    )
                    if not appendix_path.is_file():
                        result.errors.append(f"{tid}: adopted Appendix E is missing")
                    else:
                        appendix_text = appendix_path.read_text(encoding="utf-8")
                        if manifest.get("appendix_e_status_final") not in appendix_text:
                            result.errors.append(f"{tid}: final Appendix E status is missing")
                        if manifest.get("appendix_e_status_old") in appendix_text:
                            result.errors.append(f"{tid}: old Appendix E status remains")
        if (
            tid == "PAPER-APPENDIX-B-LONG30-CONSTRUCTION-DETAILS"
            and not task_is_superseded(task)
            and task_by_id.get(
                "REAL-HUMAN-SECTION03-MODELING-METRICS-APPENDIX-WORKING-DRAFT-ADOPTION",
                {},
            ).get("status") != "COMPLETE"
        ):
            if task.get("status") == "COMPLETE":
                missing = [
                    path for path in task.get("expected_artifacts", [])
                    if not (root / path).is_file()
                ]
                if missing:
                    result.errors.append(
                        f"{tid}: missing Appendix B artifacts: {', '.join(missing)}"
                    )
                manifest_path = root / str(task.get("output_path", ""))
                if not manifest_path.is_file():
                    result.errors.append(f"{tid}: manifest is missing")
                else:
                    manifest = read_yaml(manifest_path, result)
                    expected_manifest = {
                        "task_status": "COMPLETE",
                        "candidate_status": "HUMAN_REVIEW_PENDING",
                        "human_review_units": 6,
                        "human_review_completed": 0,
                        "human_review_pending": 6,
                        "all_human_decisions_pending": True,
                        "release_statistics_repeated_from_appendix_e": False,
                        "citation_requests": 0,
                        "citation_keys_modified": False,
                        "dataset_or_results_modified": False,
                        "section03_modified": False,
                        "appendix_e_modified": False,
                        "section04_modified": False,
                        "long_480_generated": False,
                        "experiments_run": False,
                        "working_draft_approval": "PENDING",
                        "final_approval": False,
                        "preview_export_ready": False,
                        "overleaf_ready": False,
                    }
                    for field, expected in expected_manifest.items():
                        if manifest.get(field) != expected:
                            result.errors.append(
                                f"{tid}: manifest {field} is {manifest.get(field)!r}, "
                                f"expected {expected!r}"
                            )
                    draft_path = root / str(manifest.get("draft_path", ""))
                    appendix_adopted = task_by_id.get(
                        "REAL-HUMAN-APPENDIX-B-LONG30-WORKING-DRAFT-ADOPTION", {}
                    ).get("status") == "COMPLETE"
                    if (
                        not draft_path.is_file()
                        or (
                            not appendix_adopted
                            and sha256_file(draft_path) != manifest.get("draft_sha256")
                        )
                    ):
                        result.errors.append(f"{tid}: draft hash mismatch")
                    elif "## CITATION REQUESTS — SEND TO CHATGPT" not in draft_path.read_text(encoding="utf-8"):
                        result.errors.append(f"{tid}: citation-request section is missing")
                    queue_path = root / str(manifest.get("human_review_queue_path", ""))
                    if not queue_path.is_file():
                        result.errors.append(f"{tid}: human-review queue is missing")
                    else:
                        try:
                            queue = [
                                json.loads(line)
                                for line in queue_path.read_text(encoding="utf-8").splitlines()
                                if line
                            ]
                        except json.JSONDecodeError as exc:
                            result.errors.append(f"{tid}: invalid review queue JSON: {exc}")
                            queue = []
                        if len(queue) != 6 or any(
                            row.get("human_decision") != "PENDING" for row in queue
                        ):
                            result.errors.append(f"{tid}: review queue is not six all-PENDING units")
                    for relative, expected in manifest.get("source_hashes", {}).items():
                        if appendix_adopted and relative == str(
                            manifest.get("draft_path", "")
                        ):
                            continue
                        source = root / relative
                        if not source.is_file() or sha256_file(source) != expected:
                            result.errors.append(f"{tid}: protected source hash mismatch: {relative}")
        if tid == "REAL-HUMAN-APPENDIX-B-LONG30-REVIEW":
            if task.get("status") == "COMPLETE":
                missing = [
                    path for path in task.get("expected_artifacts", [])
                    if not (root / path).is_file()
                ]
                if missing:
                    result.errors.append(
                        f"{tid}: missing human-review artifacts: {', '.join(missing)}"
                    )
                manifest_path = root / str(task.get("output_path", ""))
                if not manifest_path.is_file():
                    result.errors.append(f"{tid}: manifest is missing")
                else:
                    manifest = read_yaml(manifest_path, result)
                    expected_manifest = {
                        "task_status": "COMPLETE",
                        "review_outcome": "PASS",
                        "human_review_units": 6,
                        "human_decisions_recorded": 6,
                        "accept_revision_decisions": 6,
                        "correct_revision_decisions": 0,
                        "reject_revision_decisions": 0,
                        "pending_decisions": 0,
                        "source_package_modified": False,
                        "appendix_b_text_modified_during_review": False,
                        "appendix_b_human_review": "COMPLETED",
                        "appendix_b_working_draft_approval": "PENDING",
                        "appendix_b_final_approval": False,
                        "preview_export_ready": False,
                        "overleaf_ready": False,
                        "section03_modified": False,
                        "appendix_e_modified": False,
                        "section04_modified": False,
                        "long_480_generated": False,
                        "experiments_run": False,
                    }
                    for field, expected in expected_manifest.items():
                        if manifest.get(field) != expected:
                            result.errors.append(
                                f"{tid}: manifest {field} is {manifest.get(field)!r}, "
                                f"expected {expected!r}"
                            )
                    adopted_path = root / str(
                        manifest.get("human_adopted_appendix_b_path", "")
                    )
                    if (
                        not adopted_path.is_file()
                        or sha256_file(adopted_path)
                        != manifest.get("source_appendix_b_sha256")
                    ):
                        result.errors.append(f"{tid}: adopted Appendix B is not byte-identical")
                    completed_path = manifest_path.parent / "human_review_completed.jsonl"
                    if not completed_path.is_file():
                        result.errors.append(f"{tid}: completed review queue is missing")
                    else:
                        try:
                            completed = [
                                json.loads(line)
                                for line in completed_path.read_text(encoding="utf-8").splitlines()
                                if line
                            ]
                        except json.JSONDecodeError as exc:
                            result.errors.append(f"{tid}: invalid completed queue JSON: {exc}")
                            completed = []
                        if len(completed) != 6 or any(
                            row.get("human_decision") != "ACCEPT_REVISION"
                            for row in completed
                        ):
                            result.errors.append(
                                f"{tid}: completed queue is not six ACCEPT_REVISION decisions"
                            )
                    for relative, expected in task.get("source_hashes", {}).items():
                        if (
                            task_by_id.get(
                                "REAL-HUMAN-APPENDIX-B-LONG30-WORKING-DRAFT-ADOPTION", {}
                            ).get("status") == "COMPLETE"
                            and relative
                            == "writing/sections/10_appendix/draft_parts/APPENDIX-B-LONG30-CONSTRUCTION-DETAILS.md"
                        ):
                            continue
                        source = root / relative
                        if not source.is_file() or sha256_file(source) != expected:
                            result.errors.append(f"{tid}: protected source hash mismatch: {relative}")
        if (
            tid == "REAL-HUMAN-APPENDIX-B-LONG30-WORKING-DRAFT-ADOPTION"
            and not task_is_superseded(task)
            and task_by_id.get(
                "REAL-HUMAN-SECTION03-MODELING-METRICS-APPENDIX-WORKING-DRAFT-ADOPTION",
                {},
            ).get("status") != "COMPLETE"
        ):
            if task.get("status") == "COMPLETE" and not task_is_superseded(task):
                missing = [
                    path for path in task.get("expected_artifacts", [])
                    if not (root / path).is_file()
                ]
                if missing:
                    result.errors.append(
                        f"{tid}: missing working-draft artifacts: {', '.join(missing)}"
                    )
                manifest_path = root / str(task.get("output_path", "")).replace(
                    "approval_record.md", "manifest.yaml"
                )
                if not manifest_path.is_file():
                    result.errors.append(f"{tid}: manifest is missing")
                else:
                    manifest = read_yaml(manifest_path, result)
                    expected_manifest = {
                        "task_status": "COMPLETE",
                        "human_approval": "APPROVED",
                        "appendix_b_only_status_line_changed": True,
                        "appendix_e_preserved_byte_identically": True,
                        "merged_and_final_byte_identical": True,
                        "canonical_order": ["APPENDIX_B", "APPENDIX_E"],
                        "scientific_wording_changed": False,
                        "data_or_citations_modified": False,
                        "section_status": "WORKING_DRAFT_APPROVED",
                        "writing_status": "WORKING_DRAFT_APPROVED",
                        "citation_status": "CITATION_COMPLETE",
                        "evidence_status": "EVIDENCE_COMPLETE",
                        "working_draft_approval": "APPROVED",
                        "final_approval": "PENDING",
                        "preview_export_ready": False,
                        "overleaf_ready": False,
                        "section03_modified": False,
                        "section04_modified": False,
                        "long_480_generated": False,
                        "experiments_run": False,
                    }
                    for field, expected in expected_manifest.items():
                        if manifest.get(field) != expected:
                            result.errors.append(
                                f"{tid}: manifest {field} is {manifest.get(field)!r}, "
                                f"expected {expected!r}"
                            )
                    appendix_b_path = root / (
                        "writing/sections/10_appendix/draft_parts/"
                        "APPENDIX-B-LONG30-CONSTRUCTION-DETAILS.md"
                    )
                    appendix_e_path = root / (
                        "writing/sections/10_appendix/draft_parts/"
                        "APPENDIX-E-LONG30-RELEASE-STATISTICS.md"
                    )
                    merged_path = root / "writing/sections/10_appendix/merged_draft.md"
                    final_path = root / "writing/sections/10_appendix/final.md"
                    if (
                        not appendix_b_path.is_file()
                        or sha256_file(appendix_b_path)
                        != manifest.get("appendix_b_working_sha256")
                    ):
                        result.errors.append(f"{tid}: Appendix B working hash mismatch")
                    if (
                        not appendix_e_path.is_file()
                        or sha256_file(appendix_e_path)
                        != manifest.get("appendix_e_source_sha256")
                    ):
                        result.errors.append(f"{tid}: Appendix E protected hash mismatch")
                    if (
                        not merged_path.is_file()
                        or not final_path.is_file()
                        or sha256_file(merged_path) != manifest.get("merged_draft_sha256")
                        or sha256_file(final_path) != manifest.get("final_sha256")
                        or merged_path.read_bytes() != final_path.read_bytes()
                    ):
                        result.errors.append(f"{tid}: canonical Appendix composition mismatch")
                    adopted_path = root / str(task.get("approved_appendix_b_path", ""))
                    if not adopted_path.is_file():
                        result.errors.append(f"{tid}: approved Appendix B source is missing")
                    else:
                        old = task.get("appendix_b_status_old", "")
                        final = task.get("appendix_b_status_final", "")
                        expected_b = adopted_path.read_text(encoding="utf-8").replace(
                            old, final, 1
                        )
                        if appendix_b_path.read_text(encoding="utf-8") != expected_b:
                            result.errors.append(
                                f"{tid}: Appendix B differs beyond the authorized status line"
                            )
                    mutable_paths = {
                        "writing/sections/10_appendix/draft_parts/APPENDIX-B-LONG30-CONSTRUCTION-DETAILS.md",
                        "writing/sections/10_appendix/merged_draft.md",
                        "writing/sections/10_appendix/final.md",
                    }
                    for relative, expected in task.get("source_hashes", {}).items():
                        if relative in mutable_paths:
                            continue
                        source = root / relative
                        if not source.is_file() or sha256_file(source) != expected:
                            result.errors.append(f"{tid}: protected source hash mismatch: {relative}")
        if (
            tid
            == "REAL-HUMAN-SECTION03-MODELING-METRICS-APPENDIX-WORKING-DRAFT-ADOPTION"
            and task.get("status") == "COMPLETE"
            and not task_is_superseded(task)
        ):
            missing = [
                path for path in task.get("expected_artifacts", [])
                if not (root / path).is_file()
            ]
            if missing:
                result.errors.append(
                    f"{tid}: missing working-draft artifacts: {', '.join(missing)}"
                )
            manifest_path = root / str(task.get("output_path", "")).replace(
                "approval_record.md", "manifest.yaml"
            )
            if not manifest_path.is_file():
                result.errors.append(f"{tid}: manifest is missing")
            else:
                manifest = read_yaml(manifest_path, result)
                expected_manifest = {
                    "task_status": "COMPLETE",
                    "review_outcome": "PASS",
                    "human_approval": "APPROVED",
                    "section03_promoted_byte_identically": True,
                    "appendix_merged_and_final_byte_identical": True,
                    "appendix_heading_only_structural_merge": True,
                    "approved_scientific_content_preserved": True,
                    "duplicate_appendix_headings": 0,
                    "scientific_semantics_changed": False,
                    "data_or_citations_modified": False,
                    "working_draft_approval": "APPROVED",
                    "final_approval": "PENDING",
                    "overleaf_ready": False,
                    "section03_5_status": "DEFERRED_UNTIL_LONG480",
                    "long_480_generated": False,
                    "evaluator_implemented": False,
                    "experiments_run": False,
                    "section04_modified": False,
                }
                for field, expected in expected_manifest.items():
                    if manifest.get(field) != expected:
                        result.errors.append(
                            f"{tid}: manifest {field} is {manifest.get(field)!r}, "
                            f"expected {expected!r}"
                        )
                candidate = root / (
                    "writing/sections/03_cadmr_bench/modeling_metrics_revision_r1/"
                    "human_adoption/working_draft_adoption_candidate/"
                    "section03_modeling_metrics_human_adopted.md"
                )
                section_merged = root / "writing/sections/03_cadmr_bench/merged_draft.md"
                section_final = root / "writing/sections/03_cadmr_bench/final.md"
                appendix_merged = root / "writing/sections/10_appendix/merged_draft.md"
                appendix_final = root / "writing/sections/10_appendix/final.md"
                if not (
                    candidate.is_file()
                    and section_merged.is_file()
                    and section_final.is_file()
                    and candidate.read_bytes()
                    == section_merged.read_bytes()
                    == section_final.read_bytes()
                ):
                    result.errors.append(f"{tid}: Section 03 promotion mismatch")
                if not (
                    appendix_merged.is_file()
                    and appendix_final.is_file()
                    and appendix_merged.read_bytes() == appendix_final.read_bytes()
                    and sha256_file(appendix_merged) == manifest.get("combined_appendix_sha256")
                ):
                    result.errors.append(f"{tid}: combined Appendix authority mismatch")
                if appendix_merged.is_file():
                    headings = [
                        line for line in appendix_merged.read_text(encoding="utf-8").splitlines()
                        if line.startswith("# ") or line.startswith("## ")
                    ]
                    if len(headings) != len(set(headings)):
                        result.errors.append(f"{tid}: combined Appendix has duplicate headings")
            mutable_paths = {
                "writing/sections/03_cadmr_bench/merged_draft.md",
                "writing/sections/03_cadmr_bench/final.md",
                "writing/sections/10_appendix/merged_draft.md",
                "writing/sections/10_appendix/final.md",
            }
            for relative, expected in task.get("source_hashes", {}).items():
                if relative in mutable_paths:
                    continue
                source = root / relative
                if not source.is_file() or sha256_file(source) != expected:
                    result.errors.append(f"{tid}: protected source hash mismatch: {relative}")
        output_path = task.get("output_path")
        allowed_output_roots = (
            "writing/", "CADMR-Bench/workflow/tasks/",
            "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_batches/"
            "core_prod_batch_001_12/replacement_round_01/author_output/",
            "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_batches/"
            "core_prod_batch_001_12/replacement_round_01/reviewer_workspace/",
            "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_batches/"
            "core_prod_batch_001_12/locked/",
            "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_waves/"
            "core_prod_wave_002_48/",
            "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_factory/",
            "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/final_lock_attempt/",
            "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/"
            "final_lock_governance_reconciliation/",
            "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/"
            "memory_quota_remediation_plan/",
            "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/"
            "memory_quota_reauthor166/",
            "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/"
            "memory_quota_final19/",
            "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/"
            "memory_quota_autonomous_final_adjudication/",
            "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/"
            "final21_successor_factory/",
            "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/"
            "final21_convergence/",
            "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/"
            "final3_successor_factory/",
            "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/"
            "f420_0246_final_successor/",
            "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/"
            "locked_core_480/",
            "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/"
            "long_v2_naturalized/",
            "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/"
            "long_v3_naturalized_pilot/",
            "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/long_v4_necessity_first_pilot/",
            "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/long_v5_surface_only_pilot/",
            "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/long_v6_dialogue_planned_pilot/",
            "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/long_v7_microscenario_first_pilot/",
            "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/long_v7r1_deterministic_rescue_30/",
            "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/long_v7r2_thirty_history_pilot/",
            "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/long_v7r3_thirty_history_formal_candidate/",
            "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/long_v7r3_protocol_lock/",
            "CADMR-Bench/evaluation/task_outputs/EVAL-V28-LONG30-CADMR-ADAPTER-SMOKE-PREP/",
            "CADMR-Bench/evaluation/task_outputs/EVAL-V28-LONG30-GPT54MINI-BASELINE-CADMR-REAL-RUN/",
            "CADMR-Bench/evaluation/task_outputs/EVAL-V28-LONG30-CADMR-AE-V1-1-IMPLEMENT-FREEZE-AND-RESCORE/",
            "CADMR-Bench/evaluation/task_outputs/EVAL-V28-LONG30-CADMR-EXECUTION-REPAIR-R2/",
        )
        if not isinstance(output_path, str) or not output_path.startswith(allowed_output_roots):
            result.errors.append(
                f"{tid}: output_path must be a writing/ path or an authorized benchmark task record"
            )
        elif task.get("status") in {"COMPLETE", "REGENERATED_PILOT_12_COMPLETE", "CORE_AUDIT_COMPLETE_V4_CANDIDATE_CREATED", "V28_CORE_AUTHORITY_AND_PILOT_CREATED", "INTEGRATED_CORE_PILOT_18_COMPLETE", "HUMAN_CORRECTIONS_INTEGRATED_PROTOCOL_V2_CREATED", "CORE_PRODUCTION_PROTOCOL_V2_1_LOCKED", "CORE_BATCH_001_24_GENERATED", "PAIR_FIRST_BLUEPRINT_V2_CREATED", "BLUEPRINT_REPAIRED_AND_BATCH_001_GENERATED", "REVIEWED_EXEMPLAR_6_ASSEMBLED", "EXEMPLAR_6_LOCKED_DUAL_CODEX_WORKFLOW_CERTIFIED", "AUTHOR_BATCH_001_12_COMPLETE", "REVIEWER_BATCH_001_12_COMPLETE", "AUTHOR_REPLACEMENTS_REQUIRED", "ELEVEN_CASES_FROZEN_ONE_REPLACEMENT_REQUIRED", "AUTHOR_REPLACEMENT_COMPLETE", "REVIEWER_REPLACEMENT_COMPLETE", "AUTHOR_REPLACEMENT_REQUIRED_AGAIN", "CORE_PRODUCTION_BATCH_001_LOCKED", "AUTHORITY_PREFLIGHT_PASSED", "REPLACEMENT_HUMAN_REVIEW_QUEUE_READY", "R3C_HUMAN_REVIEW_QUEUE_READY", "RA4_HUMAN_REVIEW_QUEUE_READY", "HUMAN_REVIEW_QUEUE_READY", "FINAL_REPLACEMENT_HUMAN_REVIEW_READY", "FINAL31_HUMAN_REVIEW_READY", "FINAL3PAIR_HUMAN_REVIEW_READY", "FINAL3PAIR_REPLACEMENT_BLOCKERS_RECORDED", "PAIR016_HUMAN_REVIEW_READY", "FINAL_PAIR016_BLOCKER", "HUMAN_CORRECTION_REGISTRY_DRAFT_READY"} and not (root / output_path).exists():
            result.errors.append(f"{tid}: COMPLETE task output missing: {output_path}")
        elif task.get("status") in {
            "MEMORY_QUOTA_REMEDIATION_PLAN_READY",
            "MEMORY_QUOTA_REAUTHORING_REQUIRED",
            "MEMORY_QUOTA_OWNER_DECISION_REQUIRED",
            "MEMORY_QUOTA_REAUTHOR166_HUMAN_REVIEW_READY",
            "MEMORY_QUOTA_REAUTHOR166_BLOCKERS_RECORDED",
            "MEMORY_QUOTA_FINAL19_HUMAN_REVIEW_READY",
            "MEMORY_QUOTA_FINAL19_CORRECTION_AUTHORITY_REQUIRED",
            "MEMORY_QUOTA_FINAL19_HUMAN_PACKAGE_READY",
            "FINAL_OWNER_ADOPTION_PACKAGE_READY",
            "FINAL_OWNER_DECISION_WITH_BLOCKERS_REQUIRED",
            "FINAL21_HUMAN_REVIEW_READY",
            "FINAL_CORE480_OWNER_ADOPTION_PACKAGE_READY",
            "FINAL_CORE480_OWNER_DECISION_WITH_BLOCKERS_REQUIRED",
            "FINAL3_HUMAN_REVIEW_READY",
            "FINAL3_BLOCKERS_RECORDED",
            "F420_0246_FINAL_HUMAN_REVIEW_READY",
            "FINAL_F420_0246_BLOCKER",
            "LONG_V2_NATURALIZED_OVERLAY_READY",
            "LONG_V3_SUCCESSOR_PILOT_HUMAN_REVIEW_READY",
            "LONG_V3_SUCCESSOR_PILOT_REVISION_REQUIRED",
            "LONG_V4_NECESSITY_FIRST_PILOT_HUMAN_REVIEW_READY",
            "LONG_V4_NECESSITY_FIRST_PILOT_REVISION_REQUIRED",
            "LONG_V5_SURFACE_ONLY_PILOT_HUMAN_REVIEW_READY",
            "LONG_V5_SURFACE_ONLY_PILOT_REVISION_REQUIRED",
            "LONG_V6_DIALOGUE_PLANNED_PILOT_HUMAN_REVIEW_READY",
            "LONG_V6_DIALOGUE_PLANNED_PILOT_REVISION_REQUIRED",
            "LONG_V7_MICROSCENARIO_FIRST_PILOT_HUMAN_REVIEW_READY",
            "LONG_V7_MICROSCENARIO_FIRST_PILOT_REVISION_REQUIRED",
            "LONG_V7R1_RESCUE_30_HUMAN_REVIEW_READY",
            "LONG_V7R1_RESCUE_30_REVISION_REQUIRED",
            "LONG_V7R2_HISTORY_PILOT_30_HUMAN_REVIEW_READY",
            "LONG_V7R2_HISTORY_PILOT_30_REVISION_REQUIRED",
            "LONG_V7R3_FORMAL_30_HUMAN_REVIEW_READY",
            "LONG_V7R3_FORMAL_30_REVISION_REQUIRED",
        } and not (root / output_path).exists():
            result.errors.append(f"{tid}: memory-quota plan output missing: {output_path}")
        for dep in task.get("dependencies", []):
            if dep not in task_ids:
                result.errors.append(f"{tid}: missing dependency {dep}")
        if task.get("status") in ACTIVE_TASK_STATES | {"COMPLETE", "REGENERATED_PILOT_12_COMPLETE", "CORE_AUDIT_COMPLETE_V4_CANDIDATE_CREATED", "V28_CORE_AUTHORITY_AND_PILOT_CREATED", "INTEGRATED_CORE_PILOT_18_COMPLETE", "HUMAN_CORRECTIONS_INTEGRATED_PROTOCOL_V2_CREATED", "CORE_PRODUCTION_PROTOCOL_V2_1_LOCKED", "CORE_BATCH_001_24_GENERATED", "PAIR_FIRST_BLUEPRINT_V2_CREATED", "BLUEPRINT_REPAIRED_AND_BATCH_001_GENERATED", "REVIEWED_EXEMPLAR_6_ASSEMBLED", "EXEMPLAR_6_LOCKED_DUAL_CODEX_WORKFLOW_CERTIFIED", "AUTHOR_BATCH_001_12_COMPLETE", "REVIEWER_BATCH_001_12_COMPLETE", "AUTHOR_REPLACEMENTS_REQUIRED", "ELEVEN_CASES_FROZEN_ONE_REPLACEMENT_REQUIRED", "AUTHOR_REPLACEMENT_COMPLETE", "REVIEWER_REPLACEMENT_COMPLETE", "AUTHOR_REPLACEMENT_REQUIRED_AGAIN", "CORE_PRODUCTION_BATCH_001_LOCKED", "AUTHORITY_PREFLIGHT_PASSED", "REPLACEMENT_HUMAN_REVIEW_QUEUE_READY", "R3C_HUMAN_REVIEW_QUEUE_READY", "RA4_HUMAN_REVIEW_QUEUE_READY", "HUMAN_REVIEW_QUEUE_READY", "PAIR064_OWNER_DECISION_READY", "FINAL_REPLACEMENT_HUMAN_REVIEW_READY", "FINAL31_HUMAN_REVIEW_READY", "FINAL3PAIR_HUMAN_REVIEW_READY", "FINAL3PAIR_REPLACEMENT_BLOCKERS_RECORDED", "PAIR016_HUMAN_REVIEW_READY", "FINAL_PAIR016_BLOCKER", "HUMAN_CORRECTION_REGISTRY_DRAFT_READY", "HUMAN_RETURN_DETAILS_REQUIRED", "FINAL3_HUMAN_REVIEW_READY", "FINAL3_BLOCKERS_RECORDED", "F420_0246_FINAL_HUMAN_REVIEW_READY", "FINAL_F420_0246_BLOCKER", "LONG_V2_NATURALIZED_OVERLAY_READY", "LONG_V3_SUCCESSOR_PILOT_HUMAN_REVIEW_READY", "LONG_V3_SUCCESSOR_PILOT_REVISION_REQUIRED", "LONG_V4_NECESSITY_FIRST_PILOT_HUMAN_REVIEW_READY", "LONG_V4_NECESSITY_FIRST_PILOT_REVISION_REQUIRED", "LONG_V5_SURFACE_ONLY_PILOT_HUMAN_REVIEW_READY", "LONG_V5_SURFACE_ONLY_PILOT_REVISION_REQUIRED", "LONG_V6_DIALOGUE_PLANNED_PILOT_HUMAN_REVIEW_READY", "LONG_V6_DIALOGUE_PLANNED_PILOT_REVISION_REQUIRED", "SKIPPED"}:
            incomplete_dependencies = [
                dep for dep in task.get("dependencies", [])
                if not task_dependency_is_satisfied(task, dep, task_by_id)
            ]
            if incomplete_dependencies:
                result.errors.append(
                    f"{tid}: active or terminal task has incomplete dependencies: "
                    f"{', '.join(incomplete_dependencies)}"
                )
        if task.get("task_type") == "SECTION_MERGE" and task.get("status") == "COMPLETE":
            incomplete = [
                dep for dep in task.get("dependencies", [])
                if task_by_id.get(dep, {}).get("status") != "COMPLETE"
            ]
            if incomplete:
                result.errors.append(f"{tid}: merge complete before draft dependencies complete: {', '.join(incomplete)}")
            section = section_by_id.get(sid, {})
            merged_path = section.get("output_files", {}).get("merged_draft")
            if isinstance(merged_path, str) and not (root / merged_path).exists():
                result.errors.append(f"{tid}: merge complete but merged draft missing: {merged_path}")
        if task.get("task_type") == "SECTION_REVIEW" and task.get("status") == "COMPLETE":
            incomplete = [
                dep for dep in task.get("dependencies", [])
                if task_by_id.get(dep, {}).get("status") != "COMPLETE"
            ]
            if incomplete:
                result.errors.append(f"{tid}: review complete before merge/review dependencies complete: {', '.join(incomplete)}")
            if task.get("review_outcome") not in REVIEW_OUTCOMES:
                result.errors.append(
                    f"{tid}: completed review requires review_outcome PASS, REVISION_REQUIRED, or BLOCKED"
                )
        if (
            task.get("human_approval_required") is True
            and task.get("status") == "COMPLETE"
            and tid not in {
                "BENCH-WRITE-T01R", "BENCH-WRITE-T02R", "BENCH-WRITE-T03R",
                "BENCH-V28-CORE-PROD-W02-ORCHESTRATOR",
                "BENCH-V28-CORE-PROD-FACTORY420-HUMAN-ADJUDICATION",
            }
        ):
            if task.get("human_approval") != "APPROVED":
                result.errors.append(f"{tid}: COMPLETE task requires human_approval: APPROVED")
        if (
            task.get("task_type") == "SECTION_WORKING_APPROVAL"
            and task.get("status") == "COMPLETE"
            and not task_is_superseded(task)
        ):
            section = section_by_id.get(sid, {})
            pending_revision = _has_pending_section_revision(str(sid), tasks)
            if not pending_revision and section.get("working_draft_approval") != "APPROVED":
                result.errors.append(f"{tid}: completed working approval requires approved working draft")
            for issue in _section_working_readiness_issues(section, root):
                result.errors.append(f"{tid}: completed working approval has readiness issue: {issue}")
        if task.get("task_type") == "SECTION_FINAL_APPROVAL" and task.get("status") == "COMPLETE":
            section = section_by_id.get(sid, {})
            if section.get("final_approval") != "APPROVED":
                result.errors.append(f"{tid}: completed final approval task requires final-approved section")
            for issue in _section_final_readiness_issues(section, root):
                result.errors.append(f"{tid}: completed final approval has unresolved readiness issue: {issue}")
        if task.get("task_type") == "PREVIEW_EXPORT":
            section = section_by_id.get(sid, {})
            if task.get("human_approval_required") is not False or task.get("human_approval") != "NOT_REQUIRED":
                result.errors.append(f"{tid}: PREVIEW_EXPORT must not require human approval")
            if task.get("auto_recommend") is not False:
                result.errors.append(f"{tid}: PREVIEW_EXPORT must not be automatically recommended")
            if not task.get("expected_artifacts"):
                result.errors.append(f"{tid}: PREVIEW_EXPORT must declare expected_artifacts")
            if not task.get("validation_requirements"):
                result.errors.append(f"{tid}: PREVIEW_EXPORT must declare validation_requirements")
            if task.get("status") in ACTIVE_TASK_STATES:
                if section.get("status") != "WORKING_DRAFT_APPROVED":
                    result.errors.append(f"{tid}: active PREVIEW_EXPORT requires WORKING_DRAFT_APPROVED section")
                if section.get("writing_status") != "WORKING_DRAFT_APPROVED":
                    result.errors.append(f"{tid}: active PREVIEW_EXPORT requires WORKING_DRAFT_APPROVED writing")
                if section.get("citation_status") != "CITATION_COMPLETE":
                    result.errors.append(f"{tid}: active PREVIEW_EXPORT requires CITATION_COMPLETE")
                if section.get("evidence_status") != "EVIDENCE_COMPLETE":
                    result.errors.append(f"{tid}: active PREVIEW_EXPORT requires EVIDENCE_COMPLETE")
            if task.get("status") == "COMPLETE" and not task_is_superseded(task):
                pending_revision = _has_pending_section_revision(str(sid), tasks)
                if not pending_revision and section.get("preview_export_ready") is not True:
                    result.errors.append(f"{tid}: completed PREVIEW_EXPORT requires preview_export_ready: true")
                if not pending_revision:
                    for issue in preview_export_validation_issues(section, root):
                        result.errors.append(f"{tid}: completed PREVIEW_EXPORT has validation issue: {issue}")
                missing_artifacts = [
                    path
                    for path in task.get("expected_artifacts", [])
                    if not isinstance(path, str) or not (root / path).exists()
                ]
                if missing_artifacts:
                    result.errors.append(
                        f"{tid}: completed PREVIEW_EXPORT is missing expected artifacts: "
                        + ", ".join(str(path) for path in missing_artifacts)
                    )
                section_task_list = section_tasks(sid, tasks)
                final_approval_complete = any(
                    item.get("task_type") == "SECTION_FINAL_APPROVAL" and item.get("status") == "COMPLETE"
                    for item in section_task_list
                )
                canonical_export_complete = any(
                    item.get("task_type") == "LATEX_EXPORT" and item.get("status") == "COMPLETE"
                    for item in section_task_list
                )
                if not final_approval_complete and not pending_revision:
                    if section.get("status") != "WORKING_DRAFT_APPROVED":
                        result.errors.append(f"{tid}: preview completion must preserve WORKING_DRAFT_APPROVED")
                    if section.get("writing_status") != "WORKING_DRAFT_APPROVED":
                        result.errors.append(f"{tid}: preview completion must preserve working-draft writing status")
                    if section.get("final_approval") != "PENDING":
                        result.errors.append(f"{tid}: preview completion must preserve final_approval: PENDING")
                if not canonical_export_complete and section.get("overleaf_ready") is not False:
                    result.errors.append(f"{tid}: preview completion must preserve overleaf_ready: false")
        if task.get("task_type") in {
            "BENCHMARK_REMEDIATION", "CORE_SEMANTIC_AUDIT_AND_REMEDIATION",
            "RELEASE_INTEGRITY_RECOVERY", "CORE_BENCHMARK_CONSTRUCTION",
            "CORE_AUTHORING_AND_REVISION", "HUMAN_CORRECTION_INTEGRATION_AND_PROTOCOL_REPAIR",
            "HUMAN_FINAL_VALUE_INTEGRATION_AND_PROTOCOL_ADJUDICATION", "CORE_PRODUCTION_BATCH",
            "PRODUCTION_BLUEPRINT_REPAIR", "BLUEPRINT_REPAIR_AND_CORE_PRODUCTION_BATCH",
            "REVIEWED_EXEMPLAR_INTEGRATION",
            "FINAL_HUMAN_CORRECTION_INTEGRATION_AND_WORKFLOW_LOCK",
            "CORE_PRODUCTION_AUTHORING",
            "CORE_PRODUCTION_INDEPENDENT_REVIEW_AND_REPAIR",
            "PARTIAL_BATCH_HUMAN_INTEGRATION",
            "CORE_PRODUCTION_REPLACEMENT_AUTHORING",
            "CORE_PRODUCTION_REPLACEMENT_INDEPENDENT_REVIEW",
            "FINAL_PRODUCTION_BATCH_INTEGRATION_AND_LOCK",
            "PARTIAL_WAVE_INTEGRATION_AND_PARALLEL_REPLACEMENT",
            "HUMAN_AUTHORITY_APPLICATION_NORMALIZATION_AND_REPLACEMENT",
            "WAVE_HUMAN_INTEGRATION_AND_REPLACEMENT_REVIEW",
            "FINAL_WAVE_LOCK_AND_CORE_FACTORY",
            "FACTORY_HUMAN_ADJUDICATION_GOVERNANCE_REPAIR",
            "FACTORY_HARD_PAIR_REPLACEMENT_PIPELINE",
            "FACTORY_AI_ADJUDICATION_ASSIST",
            "FACTORY_PAIR037_QUEUE_FIX_AND_AI_ADJUDICATION",
            "FACTORY_HUMAN_ADOPTION_PHASE1",
            "FACTORY_PAIR_MEMORY_RECONCILIATION",
            "FACTORY_CONSOLIDATED_RESOLUTION",
            "FACTORY_HUMAN_ADOPTION_PHASE2",
            "FACTORY_PAIR064_ATOMIC_RECONCILIATION",
            "FACTORY_FINAL_REPLACEMENT_FACTORY",
            "FACTORY_PAIR_REPLACEMENT_SUCCESSOR",
            "FINAL_LOCK_GOVERNANCE_RECONCILIATION",
            "MEMORY_QUOTA_REMEDIATION_PLAN",
            "MEMORY_QUOTA_REAUTHORING",
            "MEMORY_QUOTA_FINAL19",
            "MEMORY_QUOTA_FINAL19_SPLIT_RESUME",
            "MEMORY_QUOTA_AUTONOMOUS_FINAL_ADJUDICATION",
            "FINAL21_SUCCESSOR_FACTORY",
            "FINAL21_CONVERGENCE",
            "FINAL3_SUCCESSOR_FACTORY",
            "F420_0246_FINAL_SUCCESSOR",
            "CORE480_FINAL_LOCK",
            "LONG_NATURALIZATION_OVERLAY",
            "LONG_NATURALIZATION_PILOT_AUDIT",
            "LONG_NATURALIZATION_V3_SUCCESSOR_PILOT",
            "LONG_NATURALIZATION_V4_NECESSITY_FIRST_PILOT",
            "LONG_NATURALIZATION_V5_SURFACE_ONLY_PILOT",
            "LONG_NATURALIZATION_V6_DIALOGUE_PLANNED_PILOT",
            "FACTORY_HUMAN_CORRECTION_REGISTRY_DRAFT",
        }:
            contract = BENCHMARK_REMEDIATION_AUTHORIZATIONS.get(str(tid))
            if contract is None:
                result.errors.append(
                    f"{tid}: BENCHMARK_REMEDIATION requires exact task-level repository-owner authorization"
                )
            elif task.get("remediation_authorization") != contract:
                result.errors.append(
                    f"{tid}: remediation authorization differs from repository governance"
                )
            if task.get("status") in {"READY"} | ACTIVE_TASK_STATES | {
                "COMPLETE", "REGENERATED_PILOT_12_COMPLETE",
                "CORE_AUDIT_COMPLETE_V4_CANDIDATE_CREATED",
                "V3_RELEASE_RESTORED_AND_PROTECTED", "V28_CORE_AUTHORITY_AND_PILOT_CREATED",
                "INTEGRATED_CORE_PILOT_18_COMPLETE", "HUMAN_CORRECTIONS_INTEGRATED_PROTOCOL_V2_CREATED",
                "CORE_PRODUCTION_PROTOCOL_V2_1_LOCKED", "CORE_BATCH_001_24_GENERATED",
                "PAIR_FIRST_BLUEPRINT_V2_CREATED", "BLUEPRINT_REPAIRED_AND_BATCH_001_GENERATED",
                "REVIEWED_EXEMPLAR_6_ASSEMBLED",
                "EXEMPLAR_6_LOCKED_DUAL_CODEX_WORKFLOW_CERTIFIED",
                "AUTHOR_BATCH_001_12_COMPLETE",
                "REVIEWER_BATCH_001_12_COMPLETE", "AUTHOR_REPLACEMENTS_REQUIRED",
                "ELEVEN_CASES_FROZEN_ONE_REPLACEMENT_REQUIRED",
                "AUTHOR_REPLACEMENT_COMPLETE",
                "REVIEWER_REPLACEMENT_COMPLETE", "AUTHOR_REPLACEMENT_REQUIRED_AGAIN",
                "CORE_PRODUCTION_BATCH_001_LOCKED",
                "RA4_HUMAN_REVIEW_QUEUE_READY",
                "HUMAN_REVIEW_QUEUE_READY",
                "AI_ADJUDICATION_RECOMMENDATIONS_READY",
                "HUMAN_ADOPTION_PHASE1_COMPLETE",
                "CONSOLIDATED_RESOLUTION_READY",
                "HUMAN_ADOPTION_PHASE2_COMPLETE",
                "PAIR064_OWNER_DECISION_READY",
                "FINAL_REPLACEMENT_HUMAN_REVIEW_READY",
                "FINAL31_HUMAN_REVIEW_READY",
                "FINAL3PAIR_HUMAN_REVIEW_READY",
                "FINAL3PAIR_REPLACEMENT_BLOCKERS_RECORDED",
                "PAIR016_HUMAN_REVIEW_READY",
                "PAIR016_FINAL_HUMAN_REVIEW_READY",
                "FINAL_PAIR016_BLOCKER",
                "HUMAN_CORRECTION_REGISTRY_DRAFT_READY",
                "HUMAN_RETURN_DETAILS_REQUIRED",
                "MEMORY_CONTRACT_REMEDIATION_REQUIRED",
                "MEMORY_QUOTA_REMEDIATION_PLAN_READY",
                "MEMORY_QUOTA_REAUTHORING_REQUIRED",
                "MEMORY_QUOTA_OWNER_DECISION_REQUIRED",
                "MEMORY_QUOTA_REAUTHOR166_HUMAN_REVIEW_READY",
                "MEMORY_QUOTA_REAUTHOR166_BLOCKERS_RECORDED",
                "MEMORY_QUOTA_FINAL19_HUMAN_REVIEW_READY",
                "MEMORY_QUOTA_FINAL19_CORRECTION_AUTHORITY_REQUIRED",
                "MEMORY_QUOTA_FINAL19_HUMAN_PACKAGE_READY",
                "FINAL_OWNER_ADOPTION_PACKAGE_READY",
                "FINAL_OWNER_DECISION_WITH_BLOCKERS_REQUIRED",
                "FINAL21_HUMAN_REVIEW_READY",
                "FINAL_CORE480_OWNER_ADOPTION_PACKAGE_READY",
                "FINAL_CORE480_OWNER_DECISION_WITH_BLOCKERS_REQUIRED",
                "FINAL3_HUMAN_REVIEW_READY",
                "FINAL3_BLOCKERS_RECORDED",
                "F420_0246_FINAL_HUMAN_REVIEW_READY",
                "FINAL_F420_0246_BLOCKER",
                "LONG_V3_SUCCESSOR_PILOT_HUMAN_REVIEW_READY",
                "LONG_V3_SUCCESSOR_PILOT_REVISION_REQUIRED",
                "LONG_V4_NECESSITY_FIRST_PILOT_HUMAN_REVIEW_READY",
                "LONG_V4_NECESSITY_FIRST_PILOT_REVISION_REQUIRED",
                "LONG_V5_SURFACE_ONLY_PILOT_HUMAN_REVIEW_READY",
                "LONG_V5_SURFACE_ONLY_PILOT_REVISION_REQUIRED",
                "LONG_V6_DIALOGUE_PLANNED_PILOT_HUMAN_REVIEW_READY",
                "LONG_V6_DIALOGUE_PLANNED_PILOT_REVISION_REQUIRED",
                "LONG_V7_MICROSCENARIO_FIRST_PILOT_HUMAN_REVIEW_READY",
                "LONG_V7_MICROSCENARIO_FIRST_PILOT_REVISION_REQUIRED",
                "LONG_V7R1_RESCUE_30_HUMAN_REVIEW_READY",
                "LONG_V7R1_RESCUE_30_REVISION_REQUIRED",
                "LONG_V7R2_HISTORY_PILOT_30_HUMAN_REVIEW_READY",
                "LONG_V7R2_HISTORY_PILOT_30_REVISION_REQUIRED",
                "LONG_V7R3_FORMAL_30_HUMAN_REVIEW_READY",
                "LONG_V7R3_FORMAL_30_REVISION_REQUIRED",
            }:
                for issue in benchmark_remediation_authorization_issues(
                    task, tasks, root,
                    verify_protected_files=(
                        task.get("status") != "REVISION_REQUIRED"
                        and task.get("task_type") != "RELEASE_INTEGRITY_RECOVERY"
                    ),
                ):
                    result.errors.append(f"{tid}: {issue}")
            if task.get("status") in {
                "COMPLETE", "REGENERATED_PILOT_12_COMPLETE",
                "CORE_AUDIT_COMPLETE_V4_CANDIDATE_CREATED", "V28_CORE_AUTHORITY_AND_PILOT_CREATED",
                "INTEGRATED_CORE_PILOT_18_COMPLETE", "HUMAN_CORRECTIONS_INTEGRATED_PROTOCOL_V2_CREATED",
                "CORE_PRODUCTION_PROTOCOL_V2_1_LOCKED", "CORE_BATCH_001_24_GENERATED",
                "PAIR_FIRST_BLUEPRINT_V2_CREATED", "BLUEPRINT_REPAIRED_AND_BATCH_001_GENERATED",
                "REVIEWED_EXEMPLAR_6_ASSEMBLED",
                "EXEMPLAR_6_LOCKED_DUAL_CODEX_WORKFLOW_CERTIFIED",
                "AUTHOR_BATCH_001_12_COMPLETE",
                "REVIEWER_BATCH_001_12_COMPLETE", "AUTHOR_REPLACEMENTS_REQUIRED",
                "ELEVEN_CASES_FROZEN_ONE_REPLACEMENT_REQUIRED",
                "AUTHOR_REPLACEMENT_COMPLETE",
                "REVIEWER_REPLACEMENT_COMPLETE", "AUTHOR_REPLACEMENT_REQUIRED_AGAIN",
                "CORE_PRODUCTION_BATCH_001_LOCKED",
                "RA4_HUMAN_REVIEW_QUEUE_READY",
                "HUMAN_REVIEW_QUEUE_READY",
                "AI_ADJUDICATION_RECOMMENDATIONS_READY",
                "HUMAN_ADOPTION_PHASE1_COMPLETE",
                "CONSOLIDATED_RESOLUTION_READY",
                "HUMAN_ADOPTION_PHASE2_COMPLETE",
                "PAIR064_OWNER_DECISION_READY",
                "FINAL_REPLACEMENT_HUMAN_REVIEW_READY",
                "FINAL31_HUMAN_REVIEW_READY",
                "FINAL3PAIR_HUMAN_REVIEW_READY",
                "PAIR016_HUMAN_REVIEW_READY",
                "PAIR016_FINAL_HUMAN_REVIEW_READY",
                "HUMAN_CORRECTION_REGISTRY_DRAFT_READY",
                "F420_0246_FINAL_HUMAN_REVIEW_READY",
                "LONG_V3_SUCCESSOR_PILOT_HUMAN_REVIEW_READY",
                "LONG_V3_SUCCESSOR_PILOT_REVISION_REQUIRED",
                "LONG_V4_NECESSITY_FIRST_PILOT_HUMAN_REVIEW_READY",
                "LONG_V4_NECESSITY_FIRST_PILOT_REVISION_REQUIRED",
                "LONG_V5_SURFACE_ONLY_PILOT_HUMAN_REVIEW_READY",
                "LONG_V5_SURFACE_ONLY_PILOT_REVISION_REQUIRED",
                "LONG_V6_DIALOGUE_PLANNED_PILOT_HUMAN_REVIEW_READY",
                "LONG_V6_DIALOGUE_PLANNED_PILOT_REVISION_REQUIRED",
                "LONG_V7_MICROSCENARIO_FIRST_PILOT_HUMAN_REVIEW_READY",
                "LONG_V7_MICROSCENARIO_FIRST_PILOT_REVISION_REQUIRED",
                "LONG_V7R1_RESCUE_30_HUMAN_REVIEW_READY",
                "LONG_V7R1_RESCUE_30_REVISION_REQUIRED",
                "LONG_V7R2_HISTORY_PILOT_30_HUMAN_REVIEW_READY",
                "LONG_V7R2_HISTORY_PILOT_30_REVISION_REQUIRED",
                "LONG_V7R3_FORMAL_30_HUMAN_REVIEW_READY",
                "LONG_V7R3_FORMAL_30_REVISION_REQUIRED",
            }:
                for issue in benchmark_remediation_completion_issues(task, tasks, root):
                    result.errors.append(f"{tid}: {issue}")
        if task.get("task_type") in {"EVALUATION_DESIGN", "EVALUATION_DESIGN_REVISION"}:
            contract = EVALUATION_DESIGN_AUTHORIZATIONS.get(str(tid))
            if contract is None:
                result.errors.append(
                    f"{tid}: evaluation-design task requires exact task-level repository-owner authorization"
                )
            elif task.get("evaluation_design_authorization") != contract:
                result.errors.append(
                    f"{tid}: evaluation-design authorization differs from repository governance"
                )
            if task.get("status") in {"READY"} | ACTIVE_TASK_STATES | {"COMPLETE"}:
                for issue in evaluation_design_authorization_issues(task, tasks, root):
                    result.errors.append(f"{tid}: {issue}")
            if task.get("status") == "COMPLETE":
                for issue in evaluation_design_completion_issues(task, tasks, root):
                    result.errors.append(f"{tid}: {issue}")
        if task.get("task_type") in {"BENCHMARK_RELEASE", "BENCHMARK_RELEASE_AND_STATISTICS"}:
            contract = BENCHMARK_RELEASE_AUTHORIZATIONS.get(str(tid))
            if contract is None:
                result.errors.append(
                    f"{tid}: BENCHMARK_RELEASE requires exact task-level repository-owner authorization"
                )
            elif task.get("benchmark_release_authorization") != contract:
                result.errors.append(
                    f"{tid}: benchmark-release authorization differs from repository governance"
                )
            if task.get("status") in {"READY"} | ACTIVE_TASK_STATES | {"COMPLETE"}:
                for issue in benchmark_release_authorization_issues(task, tasks, root):
                    result.errors.append(f"{tid}: {issue}")
            if task.get("status") == "COMPLETE":
                for issue in benchmark_release_completion_issues(task, tasks, root):
                    result.errors.append(f"{tid}: {issue}")
        if task.get("task_type") == "BENCHMARK_EXPANSION":
            contract = BENCHMARK_EXPANSION_AUTHORIZATIONS.get(str(tid))
            if contract is None:
                result.errors.append(
                    f"{tid}: BENCHMARK_EXPANSION requires exact task-level repository-owner authorization"
                )
            elif task.get("benchmark_expansion_authorization") != contract:
                result.errors.append(
                    f"{tid}: benchmark-expansion authorization differs from repository governance"
                )
            if task.get("status") in {"READY"} | ACTIVE_TASK_STATES | {"COMPLETE", "PILOT_24_COMPLETE"}:
                for issue in benchmark_expansion_authorization_issues(task, tasks, root):
                    result.errors.append(f"{tid}: {issue}")
        if task.get("task_type") == "EVALUATOR_IMPLEMENTATION":
            contract = EVALUATOR_IMPLEMENTATION_AUTHORIZATIONS.get(str(tid))
            if contract is None:
                result.errors.append(
                    f"{tid}: EVALUATOR_IMPLEMENTATION requires exact task-level repository-owner authorization"
                )
            elif task.get("evaluator_implementation_authorization") != contract:
                result.errors.append(
                    f"{tid}: evaluator-implementation authorization differs from repository governance"
                )
            if task.get("status") in {"READY"} | ACTIVE_TASK_STATES | {"COMPLETE"}:
                for issue in evaluator_implementation_authorization_issues(task, tasks, root):
                    result.errors.append(f"{tid}: {issue}")
            if task.get("status") == "COMPLETE":
                for issue in evaluator_implementation_completion_issues(task, tasks, root):
                    result.errors.append(f"{tid}: {issue}")
        if task.get("task_type") == "EVALUATOR_FREEZE":
            contract = EVALUATOR_FREEZE_AUTHORIZATIONS.get(str(tid))
            if contract is None:
                result.errors.append(
                    f"{tid}: EVALUATOR_FREEZE requires exact task-level repository-owner authorization"
                )
            elif task.get("evaluator_freeze_authorization") != contract:
                result.errors.append(
                    f"{tid}: evaluator-freeze authorization differs from repository governance"
                )
            if task.get("status") in {"READY"} | ACTIVE_TASK_STATES | {"COMPLETE"}:
                for issue in evaluator_freeze_authorization_issues(task, tasks, root):
                    result.errors.append(f"{tid}: {issue}")
            if task.get("status") == "COMPLETE":
                for issue in evaluator_freeze_completion_issues(task, tasks, root):
                    result.errors.append(f"{tid}: {issue}")
        if task.get("task_type") == "BENCHMARK_SECTION_COMPLETION" and task.get("status") == "COMPLETE":
            for issue in benchmark_section_completion_issues(task, tasks, root):
                result.errors.append(f"{tid}: {issue}")
        if tid == "BENCH-WRITE-T01R" and task.get("status") == "COMPLETE":
            for issue in benchmark_section_completion_issues(task, tasks, root):
                result.errors.append(f"{tid}: {issue}")
        if tid == "BENCH-WRITE-T02R" and task.get("status") == "COMPLETE":
            for issue in benchmark_section_completion_issues(task, tasks, root):
                result.errors.append(f"{tid}: {issue}")
        if tid == "BENCH-WRITE-T03R" and task.get("status") == "COMPLETE":
            for issue in benchmark_section_completion_issues(task, tasks, root):
                result.errors.append(f"{tid}: {issue}")
        if tid == "BENCH-T05G":
            if task.get("task_type") != "WORKFLOW_MAINTENANCE":
                result.errors.append("BENCH-T05G must remain a WORKFLOW_MAINTENANCE task")
            if task.get("governance_target_task_id") != "BENCH-T05I":
                result.errors.append("BENCH-T05G must target BENCH-T05I only")
            if task.get("status") == "COMPLETE" and task_by_id.get("BENCH-T05I", {}).get("status") not in {
                "BLOCKED",
                "READY",
                "IN_PROGRESS",
                "REVISION_REQUIRED",
                "COMPLETE",
            }:
                result.errors.append("BENCH-T05I has an invalid post-authorization lifecycle state")
        if tid == "BENCH-T06" and task.get("status") in ACTIVE_TASK_STATES | {"COMPLETE"}:
            for issue in bench_t06_gate_issues(tasks, root):
                result.errors.append(f"BENCH-T06: {issue}")
        if task.get("task_type") == "LATEX_EXPORT" and task.get("status") == "COMPLETE":
            section = section_by_id.get(sid, {})
            if section.get("final_approval") != "APPROVED":
                result.errors.append(f"{tid}: LaTeX export complete requires final-approved section")
            latex_path = section.get("output_files", {}).get("latex")
            if isinstance(latex_path, str) and not (root / latex_path).exists():
                result.errors.append(f"{tid}: LaTeX export complete but latex fragment missing: {latex_path}")

    for cycle in detect_dependency_cycles(tasks):
        result.errors.append(f"Dependency cycle detected: {cycle}")

    valid_result_ids = {item.get("result_id") for item in results_manifest.get("authoritative_results", []) if isinstance(item, dict)}
    valid_citation_keys = {item.get("citation_key") for item in citation_manifest.get("verified_citations", []) if isinstance(item, dict)}
    valid_claim_ids = {item.get("claim_id") for item in claims.get("claims", []) if isinstance(item, dict)}
    _validate_citation_requests(
        root,
        citation_requests.get("citation_requests", []),
        section_ids,
        task_ids,
        valid_citation_keys,
        result,
    )
    for task in tasks:
        if not isinstance(task, dict):
            continue
        tid = task.get("task_id")
        for result_id in task.get("required_result_ids", []):
            if result_id not in valid_result_ids:
                result.errors.append(f"{tid}: missing result reference {result_id}")
        for citation_key in task.get("required_citation_keys", []):
            if citation_key not in valid_citation_keys:
                result.errors.append(f"{tid}: missing citation reference {citation_key}")
        for claim_id in task.get("required_claim_ids", []):
            if claim_id not in valid_claim_ids:
                result.errors.append(f"{tid}: missing claim reference {claim_id}")
        for source_path in task.get("required_source_paths", []):
            if not (root / source_path).exists():
                message = f"{tid}: required source path does not exist: {source_path}"
                if strict:
                    result.errors.append(message)
                else:
                    result.warnings.append(message)

    for claim in claims.get("claims", []):
        if not isinstance(claim, dict):
            result.errors.append("claim entry must be an object")
            continue
        if claim.get("approval_status") == "APPROVED" and claim.get("human_approval") != "APPROVED":
            result.errors.append(f"{claim.get('claim_id')}: approved claim requires human approval")

    expected_progress = round(calculate_paper_progress(sections, tasks) * 100, 3)
    if paper.get("overall_progress_percent") != expected_progress:
        result.errors.append(
            f"paper_state overall_progress_percent is {paper.get('overall_progress_percent')}, expected {expected_progress}"
        )
    for section in sections:
        sid = section.get("section_id")
        state_path = writing_root / "sections" / str(sid) / "section_state.yaml"
        state = read_yaml(state_path, result)
        expected = round(calculate_section_progress(section_tasks(sid, tasks)) * 100, 3)
        if state.get("progress_percent") != expected:
            result.errors.append(f"{sid}: section progress is {state.get('progress_percent')}, expected {expected}")
    expected_completed_sections = [
        section.get("section_id") for section in sections
        if section.get("status") in {"WORKING_DRAFT_APPROVED", "FINAL_APPROVED", "APPROVED", "OVERLEAF_READY"}
    ]
    expected_blocked_sections = [
        section.get("section_id") for section in sections if section.get("status") == "BLOCKED"
    ]
    expected_active_sections = [
        section.get("section_id")
        for section in sections
        if section.get("status") not in {"NOT_STARTED", "WORKING_DRAFT_APPROVED", "FINAL_APPROVED", "APPROVED", "OVERLEAF_READY", "BLOCKED"}
    ]
    expected_current = find_current_task(tasks)
    if expected_current and expected_current.get("section_id") not in expected_active_sections:
        expected_active_sections.append(expected_current.get("section_id"))
    for field, expected in [
        ("completed_sections", expected_completed_sections),
        ("blocked_sections", expected_blocked_sections),
        ("active_sections", expected_active_sections),
    ]:
        if paper.get(field, []) != expected:
            result.errors.append(f"paper_state {field} is {paper.get(field, [])}, expected {expected}")
    below_merged = required_main_sections_below_merged(sections, required_main_ids)
    integration_active = explicit_paper_integration_active(paper)
    if (
        paper.get("paper_status") in {"PAPER_INTEGRATION", "PAPER_AUDIT"}
        and below_merged
        and not integration_active
    ):
        result.errors.append(
            "paper phase is prematurely integrated; required main sections below "
            "MERGED_DRAFT_DONE: " + ", ".join(below_merged)
        )
    expected_paper_status = derive_paper_status(paper, sections, required_main_ids)
    if paper.get("paper_status") != expected_paper_status:
        result.errors.append(
            f"paper_state paper_status is {paper.get('paper_status')}, expected {expected_paper_status}"
        )
    next_task = find_current_task(tasks)
    expected_current_task = next_task.get("task_id") if next_task else None
    current_task = task_by_id.get(paper.get("current_task_id"))
    current_task_is_blocked = isinstance(current_task, dict) and current_task.get("status") == "BLOCKED"
    if paper.get("current_task_id") != expected_current_task and not current_task_is_blocked:
        result.errors.append(
            f"paper_state current_task_id is {paper.get('current_task_id')}, expected {expected_current_task}"
        )
    expected_current_section = next_task.get("section_id") if next_task else None
    expected_section_ok = paper.get("current_section_id") == expected_current_section
    blocked_section_ok = current_task_is_blocked and paper.get("current_section_id") == current_task.get("section_id")
    if not expected_section_ok and not blocked_section_ok:
        result.errors.append(
            f"paper_state current_section_id is {paper.get('current_section_id')}, expected {expected_current_section}"
        )

    if strict:
        for path in [
            writing_root / "README.md",
            writing_root / "outlines" / "paper_outline.md",
            root / ".codex" / "skills" / "scientific-writing-workflow" / "SKILL.md",
        ]:
            if not path.exists():
                result.errors.append(f"Missing required strict-mode path: {path}")

    return result


def _validate_citation_requests(
    root: Path,
    requests: Any,
    section_ids: set[str],
    task_ids: set[str],
    valid_citation_keys: set[str],
    result: ValidationResult,
) -> None:
    if not isinstance(requests, list):
        result.errors.append("citation_requests.yaml citation_requests must be a list")
        return
    _unique_ids(requests, "request_id", "citation request", result)
    for request in requests:
        if not isinstance(request, dict):
            result.errors.append("citation request entry must be an object")
            continue
        rid = request.get("request_id")
        if request.get("section_id") not in section_ids:
            result.errors.append(f"{rid}: unknown section_id {request.get('section_id')}")
        if request.get("task_id") not in task_ids:
            result.errors.append(f"{rid}: unknown task_id {request.get('task_id')}")
        if not isinstance(request.get("exact_sentence"), str) or not request.get("exact_sentence", "").strip():
            result.errors.append(f"{rid}: exact_sentence is required")
        if request.get("claim_type") not in CLAIM_TYPES:
            result.errors.append(f"{rid}: unknown claim_type {request.get('claim_type')}")
        if request.get("sensitivity") not in SENSITIVITIES:
            result.errors.append(f"{rid}: unknown sensitivity {request.get('sensitivity')}")
        status = request.get("status")
        if status not in REQUEST_STATUSES:
            result.errors.append(f"{rid}: unknown citation request status {status}")
        keys = request.get("verified_citation_keys", [])
        if not isinstance(keys, list):
            result.errors.append(f"{rid}: verified_citation_keys must be a list")
            keys = []
        if status in {"VERIFIED", "INSERTED", "AUDITED"} and not keys:
            result.errors.append(f"{rid}: {status} request requires verified_citation_keys")
        for key in keys:
            if key not in valid_citation_keys:
                result.errors.append(f"{rid}: unknown verified citation key {key}")
        if status in {"MISSING", "REQUESTED", "CANDIDATE_FOUND"} and request.get("verified_metadata"):
            result.errors.append(f"{rid}: candidate or missing request may not carry verified metadata")
        if status in {"INSERTED", "AUDITED"}:
            section_dir = root / "writing" / "sections" / str(request.get("section_id"))
            sentence_found = any(
                path.exists() and request.get("exact_sentence") in path.read_text(encoding="utf-8")
                for path in [section_dir / "final.md", section_dir / "merged_draft.md"]
            )
            if not sentence_found and not request.get("insertion_explanation"):
                result.errors.append(f"{rid}: inserted request needs an exact manuscript occurrence or insertion_explanation")
        if status == "AUDITED" and request.get("audit_result") not in AUDIT_RESULTS:
            result.errors.append(f"{rid}: AUDITED request requires a valid audit_result")


def _unique_ids(items: list[dict[str, Any]], field_name: str, label: str, result: ValidationResult) -> set[str]:
    seen: set[str] = set()
    for item in items:
        value = item.get(field_name) if isinstance(item, dict) else None
        if not value:
            result.errors.append(f"{label} missing {field_name}")
            continue
        if value in seen:
            result.errors.append(f"Duplicate {label} ID: {value}")
        seen.add(value)
    return seen


def _validate_section_local_state(
    writing_root: Path,
    section: dict[str, Any],
    global_tasks: list[dict[str, Any]],
    result: ValidationResult,
) -> None:
    sid = str(section.get("section_id"))
    section_dir = writing_root / "sections" / sid
    state = read_yaml(section_dir / "section_state.yaml", result)
    local_tasks_data = read_yaml(section_dir / "tasks.yaml", result)
    local_tasks = local_tasks_data.get("tasks", [])
    if not isinstance(local_tasks, list):
        result.errors.append(f"{sid}: local tasks.yaml tasks must be a list")
        local_tasks = []

    if state.get("section_id") != sid:
        result.errors.append(f"{sid}: section_state section_id is {state.get('section_id')}, expected {sid}")
    if state.get("status") != section.get("status"):
        result.errors.append(
            f"{sid}: section_state status is {state.get('status')}, registry status is {section.get('status')}"
        )
    for field in [
        "writing_status",
        "citation_status",
        "evidence_status",
        "preview_export_ready",
        "overleaf_ready",
        "working_draft_approval",
        "final_approval",
    ]:
        if state.get(field) != section.get(field):
            result.errors.append(
                f"{sid}: section_state {field} is {state.get(field)}, registry {field} is {section.get(field)}"
            )
    if state.get("human_approval") != section.get("human_approval"):
        result.errors.append(
            f"{sid}: section_state human_approval is {state.get('human_approval')}, "
            f"registry human_approval is {section.get('human_approval')}"
        )
    if state.get("blocking_issues", []) != section.get("blocking_issues", []):
        result.errors.append(
            f"{sid}: section_state blocking_issues differ from section registry"
        )
    expected_completed = [task.get("task_id") for task in global_tasks if task.get("status") == "COMPLETE"]
    if state.get("completed_tasks", []) != expected_completed:
        result.errors.append(
            f"{sid}: section_state completed_tasks is {state.get('completed_tasks', [])}, expected {expected_completed}"
        )
    global_by_id = {task.get("task_id"): task for task in global_tasks}
    next_task = find_current_task(global_tasks, sid)
    expected_next = next_task.get("task_id") if next_task else None
    current_local = global_by_id.get(state.get("current_task_id"))
    current_local_is_blocked = isinstance(current_local, dict) and current_local.get("status") == "BLOCKED"
    if state.get("next_allowed_task_id") != expected_next and not current_local_is_blocked:
        result.errors.append(
            f"{sid}: section_state next_allowed_task_id is {state.get('next_allowed_task_id')}, expected {expected_next}"
        )
    if state.get("current_task_id") != expected_next and not current_local_is_blocked:
        result.errors.append(
            f"{sid}: section_state current_task_id is {state.get('current_task_id')}, expected {expected_next}"
        )
    expected_blocked = [
        task.get("task_id")
        for task in global_tasks
        if task.get("status") == "BLOCKED" and not task_is_superseded(task)
    ]
    if state.get("blocked_tasks", []) != expected_blocked:
        result.errors.append(
            f"{sid}: section_state blocked_tasks is {state.get('blocked_tasks', [])}, expected {expected_blocked}"
        )
    local_by_id = {task.get("task_id"): task for task in local_tasks if isinstance(task, dict)}
    if set(local_by_id) != set(global_by_id):
        result.errors.append(f"{sid}: local tasks.yaml task IDs differ from global registry")
        return
    for task_id, global_task in global_by_id.items():
        local_task = local_by_id[task_id]
        for field in [
            "section_id",
            "title",
            "task_type",
            "status",
            "dependencies",
            "required_claim_ids",
            "required_result_ids",
            "required_citation_keys",
            "required_source_paths",
            "output_path",
            "human_approval_required",
            "human_approval",
            "auto_recommend",
            "blocking_issues",
            "review_outcome",
            "remediation_authorization",
            "evaluation_design_authorization",
            "governance_target_task_id",
        ]:
            if local_task.get(field) != global_task.get(field):
                result.errors.append(
                    f"{sid}/{task_id}: local {field} is {local_task.get(field)}, "
                    f"global {field} is {global_task.get(field)}"
                )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate CADMR writing workflow files")
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--report")
    args = parser.parse_args(argv)
    result = validate_workflow(ROOT, strict=args.strict)
    output = result.format()
    if args.report:
        report_path = ROOT / args.report
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(output, encoding="utf-8")
    print(output, end="")
    return 1 if result.errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
    REVIEW_OUTCOMES,
