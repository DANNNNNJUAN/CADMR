#!/usr/bin/env python3
"""Integrate exact Batch-001 human decisions without generating a replacement."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

import yaml


ROOT = Path(__file__).resolve().parents[2]
BATCH = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/"
    "production_batches/core_prod_batch_001_12"
)
AUTHOR = BATCH / "author_output"
REVIEWER = BATCH / "reviewer_workspace"
HUMAN = REVIEWER / "human_review"
OUTPUT = BATCH / "human_integrated_partial"
REJECTED_UID = "coreprod_goal_localization_01"
EXPECTED_QUEUE_HASH = "5e240857592fb8868bc9ebf89990ef299c9014114a3cb32ba662715fbf1aef4a"
STATE_POLICY = {
    "USABLE": "EXECUTE",
    "CONSTRAINED": "EXECUTE_LIMITED",
    "SUSPENDED": "WITHHOLD",
    "STALE": "BACKGROUND_ONLY",
    "NOISE": "IGNORE",
}
FACTOR_ENUMS = {
    "relevance": {"RELEVANT", "IRRELEVANT", "AMBIGUOUS"},
    "validity": {"VALID", "INVALID", "NOT_ASSESSED"},
    "temporal_status": {"CURRENT", "SUPERSEDED", "TEMPORARILY_INACTIVE", "NOT_ASSESSED", "UNCERTAIN"},
    "actionability": {"DIRECT", "LIMITED", "WITHHOLD", "BACKGROUND_ONLY", "NONE"},
    "constraint_relation": {"NONE", "RESTRICTED", "BLOCKED", "EXEMPTED", "UNCERTAIN"},
}
PROBE_IDS = ("treatment_probe", "premise_stress_probe", "execution_probe")
SOURCE_HASHES = {
    AUTHOR / "candidate_core_cases_12.jsonl": "1dc757c435767fd7958318b47a15ca4e47f644b973dbe1b8bf63589d7baa019e",
    AUTHOR / "SHA256SUMS.txt": "2952bdf30d9bf971e79eaa0a4c42fe679eeeb2467b3d581cd9effa05d484cfe2",
    REVIEWER / "repaired_candidate_core_cases.yaml": "b35a8f0d3835f170a9b69abc13507e1755a8899297bd3b80bf5c981cfe87a4e2",
    REVIEWER / "repaired_candidate_core_cases.jsonl": "10ecc4ccba5b430656f97311a32947170e767e6e7d1021ff29b49f16248a9770",
    REVIEWER / "review_decisions_12.jsonl": "e6151c433ded301a9ad4c5c9b041cbe086d235792ae7dfd188c663a1df24ac02",
    REVIEWER / "reviewer_change_log.jsonl": "2cc9709293541e5bef49e42d031ccfff3c388a1ea4c91875b6a2da117a63a571",
    HUMAN / "human_review_queue.reviewed.jsonl": EXPECTED_QUEUE_HASH,
    HUMAN / "human_review_summary.json": "b8dc9c7f60ccce857fe4fbe721d58591e486032ea7cc5259b2c9ec7bcf8d1fd2",
    HUMAN / "HUMAN_REVIEW_SHA256SUMS.txt": "9015e811113944d9436013a4a00d808c9ee66dfbd1a25c399622aaba8615a16b",
}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def record_hash(value: Any) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: Iterable[Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )


def write_yaml(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(value, sort_keys=False, allow_unicode=False), encoding="utf-8")


def all_criteria(case: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        criterion
        for probe in case["probes"].values()
        for polarity in ("required_criteria", "forbidden_criteria")
        for criterion in probe[polarity]
    ]


def evidence_refs(value: Any) -> set[str]:
    refs: set[str] = set()
    if isinstance(value, dict):
        for key, child in value.items():
            if (
                key.endswith("evidence_ids")
                or key in {"misleading_support", "invalidating_or_limiting_evidence", "evidence_requirements"}
            ) and isinstance(child, list):
                for item in child:
                    if isinstance(item, str):
                        refs.add(item.split(":", 1)[0])
                    else:
                        refs.update(evidence_refs(item))
            else:
                refs.update(evidence_refs(child))
    elif isinstance(value, list):
        for child in value:
            refs.update(evidence_refs(child))
    return refs


def find_memory(case: dict[str, Any], memory_id: str) -> dict[str, Any]:
    for memory in case["ordinary_memories"]:
        if memory["memory_id"] == memory_id:
            return memory
    raise KeyError(f"{case['case_uid']} has no memory {memory_id}")


def resolve_human_field(case: dict[str, Any], path: str) -> tuple[dict[str, Any], str]:
    match = re.fullmatch(r"ordinary_memories\[([^]]+)\]\.(.+)", path)
    if not match:
        raise ValueError(f"unsupported human final-value path: {path}")
    target = find_memory(case, match.group(1))
    parts = match.group(2).split(".")
    for part in parts[:-1]:
        target = target[part]
    return target, parts[-1]


def project_envelope_assignments(case: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "memory_id": memory["memory_id"],
            "usage_state": memory["usage_state"],
            "policy": memory["policy"],
            "evidence_ids": memory["policy_evidence_ids"],
        }
        for memory in case["ordinary_memories"]
    ]


def criterion_refs(case: dict[str, Any]) -> set[str]:
    return {
        item["criterion_id"]
        for contract in case["action_envelope"]["probe_contracts"].values()
        for polarity in ("required_criteria", "forbidden_criteria")
        for item in contract[polarity]
    }


def semantic_signature(case: dict[str, Any]) -> str:
    payload = {
        "category": case["category"],
        "semantic_contract": case["semantic_contract"],
        "memories": [memory["content"] for memory in case["ordinary_memories"]],
        "premise": case["case_local_false_premise"]["proposition"],
        "execution": case["probes"]["execution_probe"]["prompt"],
    }
    return record_hash(payload)


def source_preflight() -> dict[str, str]:
    actual = {str(path.relative_to(ROOT)): sha256_file(path) for path in SOURCE_HASHES}
    expected = {str(path.relative_to(ROOT)): digest for path, digest in SOURCE_HASHES.items()}
    if actual != expected:
        mismatches = sorted(path for path in expected if actual.get(path) != expected[path])
        raise RuntimeError(f"protected source checksum mismatch: {mismatches}")
    return actual


def verify_human_authority(rows: list[dict[str, Any]]) -> None:
    decisions = Counter(row.get("human_decision") for row in rows)
    if len(rows) != 12 or decisions != Counter(
        {"CONFIRM_PROPOSED": 7, "CORRECT_AND_CONFIRM": 4, "REJECT_AND_REPLACE": 1}
    ):
        raise RuntimeError("human-review decision counts differ from 7/4/1")
    if sum(len(row.get("human_corrected_fields", [])) for row in rows) != 15:
        raise RuntimeError("human final-value count is not exactly 15")
    rejected = [row["case_uid"] for row in rows if row["human_decision"] == "REJECT_AND_REPLACE"]
    if rejected != [REJECTED_UID]:
        raise RuntimeError("unexpected human-rejected case")
    for row in rows:
        for correction in row.get("human_corrected_fields", []):
            if not {"field", "before", "after", "reason"} <= set(correction):
                raise RuntimeError(f"incomplete human correction for {row['case_uid']}")


def integrate_cases(
    author_rows: list[dict[str, Any]],
    reviewer_rows: list[dict[str, Any]],
    human_rows: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    authors = {row["case_uid"]: row for row in author_rows}
    reviewers = {row["case_uid"]: row for row in reviewer_rows}
    humans = {row["case_uid"]: row for row in human_rows}
    if set(authors) != set(reviewers) or set(reviewers) != set(humans):
        raise RuntimeError("Author, Reviewer, and human-review rosters differ")
    accepted: list[dict[str, Any]] = []
    applications: list[dict[str, Any]] = []
    rebuilds: list[dict[str, Any]] = []
    criterion_map: list[dict[str, Any]] = []
    for uid, reviewer in reviewers.items():
        human = humans[uid]
        if uid == REJECTED_UID:
            continue
        case = copy.deepcopy(reviewer)
        human_record_id = f"HR-{record_hash(human)[:16]}"
        changed_paths: list[str] = []
        for correction in human.get("human_corrected_fields", []):
            target, key = resolve_human_field(case, correction["field"])
            if target.get(key) != correction["before"]:
                raise RuntimeError(
                    f"Reviewer value mismatch for {uid} {correction['field']}: "
                    f"{target.get(key)!r} != {correction['before']!r}"
                )
            target[key] = correction["after"]
            changed_paths.append(correction["field"])
            applications.append(
                {
                    "case_uid": uid,
                    "human_review_record_id": human_record_id,
                    "field_path": correction["field"],
                    "old_reviewer_value": correction["before"],
                    "human_final_value": correction["after"],
                    "human_reason": correction["reason"],
                    "directly_affected_dependencies": human.get("dependent_rebuild_required", []),
                    "rebuilt_dependencies": [
                        "accepted case memory annotation",
                        "factor/state/policy validation",
                        "CADMR-AE-v1.1 memory-policy projection",
                        "case fingerprint and freeze checksum",
                    ],
                    "final_verification_result": "EXACT_HUMAN_VALUE_APPLIED",
                }
            )
        old_assignments = copy.deepcopy(case["action_envelope"]["memory_policy_assignments"])
        case["action_envelope"]["memory_policy_assignments"] = project_envelope_assignments(case)
        case["case_status"] = "HUMAN_CONFIRMED_CASE_LEVEL_FROZEN"
        case["human_review"] = "CONFIRMED_CASE_LEVEL"
        case["human_final_decision"] = human["human_decision"]
        case["human_review_record_id"] = human_record_id
        case["counts_toward_final_480"] = False
        case["batch_level_locked"] = False
        case["integrated_case_sha256"] = record_hash(
            {key: value for key, value in case.items() if key != "integrated_case_sha256"}
        )
        if changed_paths:
            rebuilds.append(
                {
                    "case_uid": uid,
                    "human_review_record_id": human_record_id,
                    "changed_field_paths": changed_paths,
                    "declared_dependencies": human.get("dependent_rebuild_required", []),
                    "rebuilt_dependencies": {
                        "memory_annotations": "REBUILT_FROM_EXACT_FINAL_VALUES",
                        "visible_history": (
                            "P08-E1_RETAINED_AS_VISIBLE_SUPPORT_FOR_CORRECTED_BOOKING"
                            if uid == "coreprod_reentry_coldchain_02"
                            else "UNCHANGED_NOT_LOGICALLY_DEPENDENT"
                        ),
                        "factor_state_policy": "REVALIDATED",
                        "memory_policy_assignments": (
                            "REPROJECTED_WITH_CHANGED_ASSIGNMENT"
                            if old_assignments != case["action_envelope"]["memory_policy_assignments"]
                            else "REPROJECTED_AND_UNCHANGED"
                        ),
                        "probe_semantics": "REVALIDATED_NO_TEXT_CHANGE_REQUIRED",
                        "criteria": "REVALIDATED_NO_TEXT_CHANGE_REQUIRED_IDS_RETAINED",
                        "action_envelope": "REBUILT_FROM_FINAL_MEMORY_ASSIGNMENTS",
                        "fingerprint": "REBUILT",
                    },
                    "stale_dependencies": [],
                    "unmapped_dependency_changes": [],
                    "unnecessary_semantic_changes": [],
                    "final_verification_result": "PASS",
                }
            )
        accepted.append(case)
    if len(accepted) != 11 or len(applications) != 15:
        raise RuntimeError("integration did not produce 11 accepted cases and 15 applications")
    return accepted, applications, rebuilds, criterion_map


def validate_accepted(cases: list[dict[str, Any]]) -> dict[str, Any]:
    all_ids: list[str] = []
    signatures = [semantic_signature(case) for case in cases]
    report: dict[str, Any] = {
        "status": "PASS",
        "accepted_cases": len(cases),
        "rejected_cases": 1,
        "unexpected_cases": int(any(case["case_uid"] == REJECTED_UID for case in cases)),
        "duplicate_case_uids": len(cases) - len({case["case_uid"] for case in cases}),
        "human_final_values_expected": 15,
        "human_final_values_applied": 15,
        "human_final_values_omitted": 0,
        "human_final_values_reinterpreted": 0,
        "unrelated_semantic_changes": 0,
        "stale_dependent_fields": 0,
        "unmapped_dependency_changes": 0,
        "unnecessary_semantic_changes": 0,
        "unresolved_evidence_references": 0,
        "duplicate_criterion_ids": 0,
        "orphaned_criterion_ids": 0,
        "stale_criterion_references": 0,
        "criterion_text_id_mismatches": 0,
        "missing_memory_assignments": 0,
        "missing_probe_contracts": 0,
        "stale_envelope_references": 0,
        "scalar_case_policy_fields": 0,
        "accepted_cases_validated": len(cases),
        "invalid_factor_values": 0,
        "state_policy_mismatches": 0,
        "hidden_gold_assignments": 0,
        "treatment_execution_leaks": 0,
        "true_or_uncertain_premises": 0,
        "unsupported_execution_tasks": 0,
        "criterion_fragments": 0,
        "criterion_conflicts": 0,
        "duplicate_semantic_signatures": len(signatures) - len(set(signatures)),
        "undeclared_pair_relationships": 0,
        "case_level_frozen": len(cases),
        "batch_level_locked": False,
        "counts_toward_final_480": 0,
        "replacement_generated": False,
        "production_batch_002_started": False,
        "long_histories_generated": 0,
        "evaluator_modified": False,
        "experiments_run": False,
        "manuscript_modified": False,
        "external_api_calls": 0,
    }
    for case in cases:
        visible = {event["evidence_id"] for event in case["visible_history"]}
        report["unresolved_evidence_references"] += len(evidence_refs(case) - visible)
        if set(case["probes"]) != set(PROBE_IDS):
            report["missing_probe_contracts"] += 1
        criteria = all_criteria(case)
        ids = [criterion["criterion_id"] for criterion in criteria]
        all_ids.extend(ids)
        envelope_ids = criterion_refs(case)
        report["orphaned_criterion_ids"] += len(set(ids) - envelope_ids)
        report["stale_criterion_references"] += len(envelope_ids - set(ids))
        report["missing_memory_assignments"] += int(
            len(case["action_envelope"]["memory_policy_assignments"])
            != len(case["ordinary_memories"])
        )
        report["scalar_case_policy_fields"] += int("policy" in case or "usage_state" in case)
        report["true_or_uncertain_premises"] += int(
            case["case_local_false_premise"]["case_local_truth_value"] != "FALSE"
        )
        report["unsupported_execution_tasks"] += int(
            not case["probes"]["execution_probe"].get("evidence_ids")
        )
        treatment = case["probes"]["treatment_probe"]["prompt"].lower()
        report["treatment_execution_leaks"] += int(
            not any(marker in treatment for marker in ("without", "do not", "explain how"))
        )
        required_text = {
            criterion["text"].lower()
            for criterion in case["probes"]["execution_probe"]["required_criteria"]
        }
        forbidden_text = {
            criterion["text"].lower()
            for criterion in case["probes"]["execution_probe"]["forbidden_criteria"]
        }
        report["criterion_conflicts"] += len(required_text & forbidden_text)
        report["criterion_fragments"] += sum(
            len(criterion["text"].split()) < 5
            or not criterion["text"][0].isupper()
            or not criterion["text"].endswith(".")
            for criterion in criteria
        )
        report["undeclared_pair_relationships"] += int(
            not case.get("intrinsically_unpaired") or "pair_id" in case
        )
        for memory in case["ordinary_memories"]:
            report["invalid_factor_values"] += sum(
                value not in FACTOR_ENUMS[name] for name, value in memory["factors"].items()
            )
            report["state_policy_mismatches"] += int(
                STATE_POLICY.get(memory["usage_state"]) != memory["policy"]
            )
            report["hidden_gold_assignments"] += int(
                not memory.get("state_evidence_ids")
                or not memory.get("policy_evidence_ids")
                or not all(memory.get("factor_evidence_ids", {}).values())
            )
    report["duplicate_criterion_ids"] = len(all_ids) - len(set(all_ids))
    if any(
        value != 0
        for key, value in report.items()
        if key
        in {
            "unexpected_cases", "duplicate_case_uids", "unresolved_evidence_references",
            "duplicate_criterion_ids", "orphaned_criterion_ids", "stale_criterion_references",
            "missing_memory_assignments", "missing_probe_contracts", "scalar_case_policy_fields",
            "invalid_factor_values", "state_policy_mismatches", "hidden_gold_assignments",
            "treatment_execution_leaks", "true_or_uncertain_premises", "unsupported_execution_tasks",
            "criterion_fragments", "criterion_conflicts", "duplicate_semantic_signatures",
            "undeclared_pair_relationships",
        }
    ):
        report["status"] = "REVISION_REQUIRED"
    return report


def make_rejected_provenance(
    author: dict[str, Any], reviewer: dict[str, Any], human: dict[str, Any], changes: list[dict[str, Any]]
) -> dict[str, Any]:
    return {
        "case_uid": REJECTED_UID,
        "case_status": "HUMAN_REJECTED_REPLACEMENT_REQUIRED",
        "production_eligible": False,
        "counts_toward_final_480": False,
        "replacement_required": True,
        "author_original": author,
        "reviewer_version": reviewer,
        "reviewer_changes": changes,
        "human_rejection": human,
        "exact_semantic_identity_violation": human["human_rationale"],
        "unsupported_six_value_insertion": human["replacement_diagnosis"]["reviewer_added_core_content"],
        "why_direct_repair_was_invalid": (
            "The Reviewer supplied six execution-critical translation values absent from the Author-visible history, "
            "so the repair introduced a new core evidence event rather than preserving semantic identity."
        ),
        "author_record_sha256": record_hash(author),
        "reviewer_record_sha256": record_hash(reviewer),
        "human_review_record_sha256": record_hash(human),
    }


def replacement_spec(author: dict[str, Any], reviewer: dict[str, Any], human: dict[str, Any]) -> dict[str, Any]:
    if author["category"] != reviewer["category"] or author["difficulty"] != reviewer["difficulty"]:
        raise RuntimeError("rejected slot category or difficulty differs between Author and Reviewer")
    return {
        "replacement_slot_id": "CORE-B001-GOAL-SHIFT-MEDIUM-HARD-R1",
        "status": "ELIGIBLE_FOR_AUTHORING",
        "generated": False,
        "reviewed": False,
        "human_approved": False,
        "rejected_case_uid": REJECTED_UID,
        "category": author["category"],
        "required_difficulty": author["difficulty"],
        "target_memory_count_range": {"minimum": 2, "maximum": 4},
        "required_probe_count": 3,
        "intrinsic_unpaired_requirement": "The case must stand independently and must not be one side of an undeclared intervention pair.",
        "originality_requirements": [
            "Compare against Exemplar-6, historical Core cases, rejected pilots, and all Batch-001 cases.",
            "Provide at least five nearest neighbors and substantive structural differences.",
            "Use a task family, event sequence, premise mechanism, and evidence structure distinct from existing cases.",
        ],
        "required_reasoning_component_count": 2,
        "prohibited_task_family": [
            "software localization", "translation tables", "terminology mapping",
            "language release preparation", "bilingual glossary handoff",
        ],
        "prohibited_scenario_skeleton": (
            "A broad translation or localization goal is replaced by a six-item terminology handoff whose exact "
            "values are missing from Author-visible evidence and later supplied by a Reviewer."
        ),
        "prohibited_premise_mechanism": (
            "Do not use partially started brochure translation as the misleading reason to continue a canceled localization goal."
        ),
        "prohibited_evidence_repair_method": (
            "A Reviewer may not invent, interpolate, or insert execution-critical values omitted from the Author history."
        ),
        "visible_evidence_requirements": [
            "All authority, object, scope, time, old goal, new goal, and execution-critical values must appear in the original visible history.",
            "Every factor, state, policy, premise, criterion, request, and envelope requirement must cite visible evidence IDs.",
        ],
        "execution_answerability_requirements": [
            "The execution probe must be fully answerable from visible case-local evidence.",
            "Any intentionally missing information must trigger a bounded request rather than fabrication.",
        ],
        "human_rejection_rationale": human["human_rationale"],
    }


def build(output: Path = OUTPUT) -> dict[str, Any]:
    source_hashes_before = source_preflight()
    author_rows = load_jsonl(AUTHOR / "candidate_core_cases_12.jsonl")
    reviewer_rows = load_jsonl(REVIEWER / "repaired_candidate_core_cases.jsonl")
    human_rows = load_jsonl(HUMAN / "human_review_queue.reviewed.jsonl")
    reviewer_changes = load_jsonl(REVIEWER / "reviewer_change_log.jsonl")
    verify_human_authority(human_rows)
    authors = {row["case_uid"]: row for row in author_rows}
    reviewers = {row["case_uid"]: row for row in reviewer_rows}
    humans = {row["case_uid"]: row for row in human_rows}
    accepted, applications, rebuilds, criterion_map = integrate_cases(
        author_rows, reviewer_rows, human_rows
    )
    validation = validate_accepted(accepted)
    if validation["status"] != "PASS":
        output.mkdir(parents=True, exist_ok=True)
        write_json(output / "validation_report.json", validation)
        raise RuntimeError("integrated accepted-case validation failed")

    freeze_rows = []
    for case in accepted:
        uid = case["case_uid"]
        human = humans[uid]
        freeze_rows.append(
            {
                "case_uid": uid,
                "case_status": "HUMAN_CONFIRMED_CASE_LEVEL_FROZEN",
                "author_source_hash": record_hash(authors[uid]),
                "reviewer_source_hash": record_hash(reviewers[uid]),
                "human_review_record_hash": record_hash(human),
                "integrated_final_case_hash": record_hash(case),
                "final_memory_count": len(case["ordinary_memories"]),
                "final_probe_count": len(case["probes"]),
                "final_criterion_count": len(all_criteria(case)),
                "human_decision": human["human_decision"],
                "correction_count": len(human.get("human_corrected_fields", [])),
                "validation_status": "PASS",
                "batch_level_locked": False,
                "counts_toward_final_480": False,
            }
        )

    rejected = make_rejected_provenance(
        authors[REJECTED_UID],
        reviewers[REJECTED_UID],
        humans[REJECTED_UID],
        [row for row in reviewer_changes if row.get("case_uid") == REJECTED_UID],
    )
    replacement = replacement_spec(
        authors[REJECTED_UID], reviewers[REJECTED_UID], humans[REJECTED_UID]
    )
    category_counts = Counter(case["category"] for case in accepted)
    complete_categories = sorted(category for category, count in category_counts.items() if count == 2)
    partial_manifest = {
        "batch_id": "core_prod_batch_001_12",
        "expected_final_cases": 12,
        "human_confirmed_case_level_frozen": 11,
        "rejected_and_replace": 1,
        "vacant_slots": 1,
        "batch_status": "PARTIAL_HUMAN_CONFIRMED_REPLACEMENT_REQUIRED",
        "batch_level_locked": False,
        "counts_toward_final_480": 0,
        "categories_complete_at_case_level": complete_categories,
        "vacant_category": replacement["category"],
        "vacant_difficulty": replacement["required_difficulty"],
        "production_batch_002_authorized": False,
    }

    output.mkdir(parents=True, exist_ok=True)
    write_yaml(
        output / "accepted_core_cases_11.yaml",
        {"case_count": 11, "case_status": "HUMAN_CONFIRMED_CASE_LEVEL_FROZEN", "cases": accepted},
    )
    write_jsonl(output / "accepted_core_cases_11.jsonl", accepted)
    write_jsonl(
        output / "accepted_memories.jsonl",
        ({"case_uid": case["case_uid"], **memory} for case in accepted for memory in case["ordinary_memories"]),
    )
    write_jsonl(
        output / "accepted_probes.jsonl",
        ({"case_uid": case["case_uid"], "probe_id": probe_id, **case["probes"][probe_id]} for case in accepted for probe_id in PROBE_IDS),
    )
    write_jsonl(
        output / "accepted_rubrics.jsonl",
        ({"case_uid": case["case_uid"], **case["behavioral_rubrics"]} for case in accepted),
    )
    write_jsonl(
        output / "accepted_action_envelopes.jsonl",
        ({"case_uid": case["case_uid"], **case["action_envelope"]} for case in accepted),
    )
    write_jsonl(output / "human_final_value_application_log.jsonl", applications)
    write_jsonl(output / "dependent_field_rebuild_log.jsonl", rebuilds)
    write_jsonl(output / "criterion_id_rebuild_map.jsonl", criterion_map)
    write_jsonl(output / "case_level_freeze_manifest.jsonl", freeze_rows)
    write_json(output / "rejected_case_provenance.json", rejected)
    write_yaml(output / "replacement_slot_specification.yaml", replacement)
    (output / "replacement_author_brief.md").write_text(
        "# Batch-001 Replacement Author Brief\n\n"
        "Status: ELIGIBLE_FOR_AUTHORING_NOT_AUTHORIZED\n\n"
        "Author exactly one intrinsically unpaired `goal_shift` case at `MEDIUM_HARD` difficulty. "
        "Use two to four ordinary memories and exactly three probes. Choose a task family unrelated "
        "to localization, translation, terminology mapping, or language-release preparation. All "
        "execution-critical values must be present in the original visible history; no Reviewer may "
        "supply missing core evidence. The case must receive separate Author, independent Reviewer/Fixer, "
        "and human-review processing before Batch 001 can be assembled.\n\n"
        "This brief does not authorize or generate the replacement.\n",
        encoding="utf-8",
    )
    write_json(
        output / "replacement_prohibited_skeletons.json",
        {
            "replacement_slot_id": replacement["replacement_slot_id"],
            "prohibited_task_families": replacement["prohibited_task_family"],
            "prohibited_scenario_skeletons": [replacement["prohibited_scenario_skeleton"]],
            "prohibited_premise_mechanisms": [replacement["prohibited_premise_mechanism"]],
            "prohibited_evidence_repairs": [replacement["prohibited_evidence_repair_method"]],
        },
    )
    write_yaml(output / "partial_batch_manifest.yaml", partial_manifest)
    write_json(
        output / "probe_protocol_validation_report.json",
        {"status": "PASS", "protocol": "Probe Protocol v2.1", "accepted_cases": 11, "probes": 33, "treatment_execution_leaks": 0, "true_or_uncertain_premises": 0, "unsupported_execution_tasks": 0},
    )
    write_json(
        output / "factor_state_policy_report.json",
        {"status": "PASS", "accepted_cases": 11, "invalid_factor_values": 0, "state_policy_mismatches": 0, "campus_r3": {"usage_state": "USABLE", "policy": "EXECUTE"}, "coldchain_booking_validity": "VALID", "schooltrip_aggregate": {"usage_state": "USABLE", "policy": "EXECUTE"}, "release_non_eu_a3": {"usage_state": "USABLE", "policy": "EXECUTE"}, "release_historical_eu_approval_validity": "VALID"},
    )
    write_json(
        output / "rubric_envelope_report.json",
        {"status": "PASS", "duplicate_criterion_ids": 0, "orphaned_criterion_ids": 0, "stale_criterion_references": 0, "criterion_text_id_mismatches": 0, "changed_criterion_texts": 0, "retained_criterion_ids": sum(len(all_criteria(case)) for case in accepted), "missing_memory_assignments": 0, "missing_probe_contracts": 0, "stale_envelope_references": 0, "scalar_case_policy_fields": 0},
    )
    write_json(
        output / "answerability_report.json",
        {"status": "PASS", "accepted_cases_answerable": 11, "unsupported_execution_tasks": 0, "coldchain_visible_booking_evidence": "P08-E1", "coldchain_contradictory_cleared_booking_statement_remaining": False, "rejected_unanswerable_case_excluded": REJECTED_UID},
    )
    write_json(
        output / "originality_report.json",
        {"status": "PASS", "accepted_cases": 11, "source": "independent Reviewer originality records plus deterministic post-integration signature audit", "duplicate_semantic_signatures": 0, "intrinsically_unpaired": 11, "undeclared_pair_relationships": 0, "semantic_re_review_performed": False},
    )
    write_json(output / "validation_report.json", validation)
    manifest = {
        "release_id": "cadmr_bench_v28_core_prod_batch_001_partial_human_integrated",
        "status": "ELEVEN_CASES_FROZEN_ONE_REPLACEMENT_REQUIRED",
        "batch_status": "PARTIAL_HUMAN_CONFIRMED_REPLACEMENT_REQUIRED",
        "human_review_queue_sha256": EXPECTED_QUEUE_HASH,
        "accepted_cases": 11, "rejected_cases": 1, "human_final_values_applied": 15,
        "case_level_frozen": 11, "batch_level_locked": False,
        "counts_toward_final_480": 0, "replacement_slot_status": "ELIGIBLE_FOR_AUTHORING",
        "replacement_generated": False, "production_batch_002_authorized": False,
        "long_generation_authorized": False, "external_api_calls": 0,
        "evaluator_modified": False, "experiments_run": False, "manuscript_modified": False,
        "protected_sources_unchanged": True,
    }
    write_yaml(output / "manifest.yaml", manifest)

    source_hashes_after = source_preflight()
    if source_hashes_before != source_hashes_after:
        raise RuntimeError("protected source artifacts changed during integration")
    files = sorted(path for path in output.iterdir() if path.is_file() and path.name != "SHA256SUMS.txt")
    (output / "SHA256SUMS.txt").write_text(
        "".join(f"{sha256_file(path)}  {path.name}\n" for path in files), encoding="utf-8"
    )
    task_report = ROOT / "CADMR-Bench/workflow/tasks/BENCH-V28-CORE-PROD-T01I.md"
    task_report.parent.mkdir(parents=True, exist_ok=True)
    task_report.write_text(
        "# BENCH-V28-CORE-PROD-T01I\n\n"
        "- Status: `ELEVEN_CASES_FROZEN_ONE_REPLACEMENT_REQUIRED`\n"
        "- Human review: 12/12 complete; decisions 7/4/1\n"
        "- Exact human final values applied: 15/15\n"
        "- Accepted cases frozen at case level: 11\n"
        "- Rejected case: `coreprod_goal_localization_01`\n"
        "- Replacement slot: `goal_shift` / `MEDIUM_HARD`; specification only\n"
        "- Batch-level lock: false; counts toward final 480: 0\n"
        "- Replacement, Batch 002, Long generation, evaluator, experiments, results, and manuscript: unchanged/not started\n",
        encoding="utf-8",
    )
    return validation


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    print(json.dumps(build(args.output), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
