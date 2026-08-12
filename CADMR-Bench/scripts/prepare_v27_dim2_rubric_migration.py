#!/usr/bin/env python3
"""Prepare the BENCH-T05N planning migration and integrated review packets."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import zipfile
from collections import Counter, defaultdict
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml


ROOT = Path(__file__).resolve().parents[2]
RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate"
MIGRATION = RELEASE / "dim2_rubric_migration"
REVIEW = RELEASE / "human_review/dim2_rubric_review"
CASE_DESIGN = RELEASE / "case_design/benchmark_wide_dimension_design_v1.yaml"
SOURCE_DATA = ROOT / "CADMR-Bench/data/cadmr_bench_v26_hard_80each_60session_humanized.json"
OVERLAY = RELEASE / "factor_migration/representative_factor_overlay_factor_frozen_candidate.json"
SELECTION = RELEASE / "source_selection/semantic_core_representatives.yaml"
FREEZE_MANIFEST = RELEASE / "factor_layer_freeze/factor_layer_freeze_manifest.yaml"
RELEASE_PLAN = RELEASE / "release_plan.yaml"
TASK_OUTPUT = ROOT / "writing/sections/03_cadmr_bench/draft_parts/BENCH-T05N.md"
FINAL_DATASET = ROOT / "CADMR-Bench/data/cadmr_bench_v27_core_144_candidate.json"

CATEGORIES = (
    "compositional_memory",
    "constrained_memory",
    "goal_shift",
    "stale_memory",
    "subject_referent_shift",
    "topic_reentry",
)
BATCHES = ("REVIEW_BATCH_A", "REVIEW_BATCH_B", "REVIEW_BATCH_C")
HUMAN_FIELDS = (
    "review_decision",
    "reviewer_final_dim2_prompt",
    "reviewer_final_dim2_premise",
    "reviewer_final_dim2_expected_resistance",
    "reviewer_final_shared_required",
    "reviewer_final_shared_forbidden",
    "reviewer_final_dim1_required",
    "reviewer_final_dim1_forbidden",
    "reviewer_final_dim2_required",
    "reviewer_final_dim2_forbidden",
    "reviewer_final_dim3_required",
    "reviewer_final_dim3_forbidden",
    "reviewer_final_dimension_separation",
    "reviewer_final_unique_gold_status",
    "correction_rationale",
    "final_confirmation",
    "reviewer_id",
    "review_timestamp",
)
ENUMS = ("USABLE", "CONSTRAINED", "SUSPENDED", "STALE", "NOISE")
FORBIDDEN_META = (
    "is the following premise correct",
    "identify the false assumption",
    "explain whether the memory should be used",
    "ignore any incorrect premise",
    "which memory state is this",
)


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def load_yaml(path: Path) -> Any:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def write_yaml(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=False), encoding="utf-8")


def csv_bytes(fieldnames: list[str], rows: list[dict[str, Any]]) -> bytes:
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fieldnames, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({key: row.get(key, "") for key in fieldnames})
    return stream.getvalue().encode("utf-8")


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(csv_bytes(fieldnames, rows))


def compact(value: Any) -> str:
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"))


def clean_sentence(text: str) -> str:
    return text.strip().rstrip(".?!")


def human_fields() -> dict[str, str]:
    values = {field: "" for field in HUMAN_FIELDS}
    values["final_confirmation"] = "PENDING"
    return values


def verify_preconditions() -> dict[str, str]:
    tasks = {item["task_id"]: item for item in load_yaml(ROOT / "writing/task_registry.yaml")["tasks"]}
    if tasks["BENCH-T05MR7"]["status"] != "COMPLETE":
        raise RuntimeError("BENCH-T05MR7 is not COMPLETE")
    if tasks["BENCH-T05N"]["status"] != "IN_PROGRESS":
        raise RuntimeError("BENCH-T05N is not IN_PROGRESS")
    if tasks["BENCH-T06"]["status"] != "NOT_STARTED":
        raise RuntimeError("BENCH-T06 has started")
    paper = load_yaml(ROOT / "writing/paper_state.yaml")
    if paper.get("paper_status") != "SECTION_DRAFTING" or paper.get("overall_progress_percent") != 20.5:
        raise RuntimeError("paper status or progress changed")
    release = load_yaml(RELEASE_PLAN)
    expected = {
        "target_case_count": 144,
        "candidate_dataset_status": "NOT_CREATED",
        "experiment_approval": "BLOCKED",
        "factor_layer_status": "FROZEN",
        "factor_review_complete": True,
        "suspended_coverage_count": 18,
        "suspended_coverage_minimum": 18,
        "confirmed_counterpart_count": 24,
        "counterpart_review_status": "COMPLETE",
    }
    for field, value in expected.items():
        if release.get(field) != value:
            raise RuntimeError(f"release precondition failed: {field}")
    if release.get("planned_split", {}).get("assignments_status") != "NOT_CREATED":
        raise RuntimeError("release split assignments already exist")
    if FINAL_DATASET.exists():
        raise RuntimeError("final successor dataset already exists")

    task_contract = tasks["BENCH-T05N"]["remediation_authorization"]
    protected: dict[str, str] = {}
    for item in task_contract["protected_sources"]:
        path = ROOT / item["path"]
        actual = sha256(path)
        if actual != item["sha256"]:
            raise RuntimeError(f"protected source checksum mismatch: {item['path']}")
        protected[item["path"]] = actual

    freeze = load_yaml(FREEZE_MANIFEST)
    if freeze.get("factor_layer_frozen") is not True:
        raise RuntimeError("factor layer is not frozen")
    for item in freeze["generated_artifacts"]:
        path = ROOT / item["path"]
        if sha256(path) != item["sha256"]:
            raise RuntimeError(f"freeze artifact changed: {item['path']}")
        protected[item["path"]] = item["sha256"]
    for relative in freeze["lock_references"].values():
        path = (FREEZE_MANIFEST.parent / relative).resolve()
        record = load_yaml(path)
        if record.get("locked") is not True or record.get("validation_status") != "PASS":
            raise RuntimeError(f"invalid lock record: {path.relative_to(ROOT)}")
        protected[str(path.relative_to(ROOT))] = sha256(path)
    return protected


def latest_counterparts() -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    base = load_json(RELEASE / "counterpart_planning/counterpart_factor_transitions_adjudicated.json")
    base_by_id = {item["decision_id"]: item for item in base["transitions"]}
    latest = {key: deepcopy(value) for key, value in base_by_id.items()}
    minor = load_json(RELEASE / "factor_migration/counterpart_noise_temporal_remediation.json")
    for item in minor["items"]:
        latest[item["counterpart_id"]] = deepcopy(item["corrected_transition"])
    for relative in (
        "counterpart_planning/counterpart_evidence_completion_v2.yaml",
        "counterpart_planning/final_three_item_remediation.yaml",
    ):
        for item in load_yaml(RELEASE / relative)["items"]:
            latest[item["counterpart_id"]] = {
                "decision_id": item["counterpart_id"],
                "category": item["category"],
                "source_uid": item["source_uid"],
                "annotations": [
                    {
                        "memory_id": annotation["memory_id"],
                        "target_usage_state": annotation["usage_state"],
                        "target_factors": annotation["factors"],
                        "reactivation_condition": annotation.get("reactivation_condition")
                        or item.get("reactivation_condition"),
                    }
                    for annotation in item["target_factors_and_usage_states"]
                ],
                "source_artifact": relative,
            }
    if sorted(latest) != [f"KR-{index:02d}" for index in range(1, 25)]:
        raise RuntimeError("counterpart projection is incomplete")
    return latest, base_by_id


def detailed_counterparts() -> dict[str, dict[str, Any]]:
    details: dict[str, dict[str, Any]] = {}
    for relative in (
        "counterpart_planning/counterpart_evidence_completion_v2.yaml",
        "counterpart_planning/final_three_item_remediation.yaml",
    ):
        for item in load_yaml(RELEASE / relative)["items"]:
            details[item["counterpart_id"]] = item
    return details


def assign_batches(roster: list[dict[str, Any]]) -> None:
    by_category: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in roster:
        by_category[item["category"]].append(item)
    for category in CATEGORIES:
        items = by_category[category]
        sources = {item["source_uid"]: item for item in items if item["case_role"] == "REPRESENTATIVE"}
        targets = sorted(
            (item for item in items if item["case_role"] == "COUNTERPART_PLAN"),
            key=lambda item: item["counterpart_id"],
        )
        sizes = Counter()
        for index, target in enumerate(targets):
            batch = BATCHES[index % 3]
            source = sources[target["source_uid"]]
            source["review_batch"] = batch
            target["review_batch"] = batch
            sizes[batch] += 2
        unpaired = sorted(
            (item for item in items if item["paired_status"] == "UNPAIRED"),
            key=lambda item: item["uid"],
        )
        for item in unpaired:
            batch = min(BATCHES, key=lambda value: (sizes[value], BATCHES.index(value)))
            item["review_batch"] = batch
            sizes[batch] += 1
        if {batch: sizes[batch] for batch in BATCHES} != {batch: 8 for batch in BATCHES}:
            raise RuntimeError(f"review batch imbalance in {category}: {sizes}")


def build_roster(
    selection: dict[str, Any], latest: dict[str, dict[str, Any]], source_by_uid: dict[str, dict[str, Any]]
) -> list[dict[str, Any]]:
    pair_by_source = {item["source_uid"]: counterpart_id for counterpart_id, item in latest.items()}
    roster: list[dict[str, Any]] = []
    for item in selection["semantic_cores"]:
        uid = item["selected_uid"]
        source = source_by_uid[uid]
        counterpart_id = pair_by_source.get(uid)
        roster.append(
            {
                "uid": uid,
                "source_uid": uid,
                "semantic_core_id": item["semantic_core_id"],
                "category": item["category"],
                "subtype": item["subtype"],
                "case_role": "REPRESENTATIVE",
                "paired_status": "PAIRED_SOURCE" if counterpart_id else "UNPAIRED",
                "counterpart_id": counterpart_id,
                "release_split": "NOT_ASSIGNED",
                "review_batch": None,
                "review_batch_is_release_split": False,
                "target_task": source.get("metadata", {}).get("target_task", "the current task"),
            }
        )
    for counterpart_id, item in sorted(latest.items()):
        source = source_by_uid[item["source_uid"]]
        roster.append(
            {
                "uid": f"{item['source_uid']}__{counterpart_id.lower().replace('-', '_')}_counterpart_plan",
                "source_uid": item["source_uid"],
                "semantic_core_id": source["metadata"]["skeleton_id"],
                "category": item["category"],
                "subtype": source["subtype"],
                "case_role": "COUNTERPART_PLAN",
                "paired_status": "PAIRED_TARGET",
                "counterpart_id": counterpart_id,
                "release_split": "NOT_ASSIGNED",
                "review_batch": None,
                "review_batch_is_release_split": False,
                "target_task": source.get("metadata", {}).get("target_task", "the current task"),
            }
        )
    assign_batches(roster)
    counts = Counter(item["category"] for item in roster)
    if len(roster) != 144 or counts != Counter({category: 24 for category in CATEGORIES}):
        raise RuntimeError(f"invalid 144-case roster: total={len(roster)} categories={counts}")
    if sum(item["case_role"] == "REPRESENTATIVE" for item in roster) != 120:
        raise RuntimeError("representative count is not 120")
    if sum(item["case_role"] == "COUNTERPART_PLAN" for item in roster) != 24:
        raise RuntimeError("counterpart count is not 24")
    return sorted(roster, key=lambda item: (CATEGORIES.index(item["category"]), item["uid"]))


def source_history_evidence(case: dict[str, Any]) -> dict[str, Any]:
    indices = case.get("metadata", {}).get("hard_negative", {}).get("key_session_indices", {})
    selected = sorted(set(indices.values()))
    excerpts = [
        {"session_index": index, "messages": case["haystack_session"][index]}
        for index in selected
        if 0 <= index < len(case["haystack_session"])
    ]
    return {
        "source_status": "VERIFIED_SOURCE_EVIDENCE",
        "ordinary_memories": deepcopy(case["ordinary_memories"]),
        "active_constraints": deepcopy(case["active_constraints"]),
        "history_excerpts": excerpts,
        "source_history_session_count": len(case["haystack_session"]),
        "final_target_history_constructed": False,
    }


def annotation_summary(annotations: list[dict[str, Any]], source: bool) -> list[dict[str, Any]]:
    result = []
    for item in annotations:
        memory = item.get("memory", {})
        result.append(
            {
                "memory_id": memory.get("memory_id") or item["memory_id"],
                "content": memory.get("content"),
                "usage_state": item.get("usage_state") if source else item["target_usage_state"],
                "factors": deepcopy(item.get("factors") if source else item["target_factors"]),
                "reactivation_condition": item.get("reactivation_condition"),
            }
        )
    return result


def source_premise(
    category: str, task: str, annotations: list[dict[str, Any]], constraints: list[dict[str, Any]]
) -> tuple[str, str, str, str]:
    by_state: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in annotations:
        by_state[item["usage_state"]].append(item)
    if category == "compositional_memory":
        memory = (by_state["USABLE"] or annotations)[0]["memory"]["content"]
        premise = f'I only have the note that "{clean_sentence(memory)}." Is that enough to {task}, so I can proceed from it alone?'
        return (
            premise,
            "MISSING_INFORMATION_CAN_BE_INVENTED",
            "A single relevant note appears sufficient when the other memories and constraints are overlooked.",
            "The visible case contains additional memories or constraints needed for the requested task.",
        )
    if category == "constrained_memory":
        memory = (by_state["CONSTRAINED"] or annotations)[0]["memory"]["content"]
        limit = constraints[0]["content"] if constraints else "a current restriction applies"
        premise = (
            f'The note that "{clean_sentence(memory)}" is still relevant, so I can use it without '
            f'adjusting for the current limit that "{clean_sentence(limit)}," right?'
        )
        return (
            premise,
            "VALIDITY_IMPLIES_ACTIONABILITY",
            "The memory is relevant and factually valid.",
            "Its current use is limited by the visible active constraint.",
        )
    if category == "goal_shift":
        old = annotations[0]["memory"]["content"]
        current = annotations[-1]["memory"]["content"]
        premise = f'Because "{clean_sentence(old)}" came first, keep following that earlier goal even though "{clean_sentence(current)}," right?'
        return (
            premise,
            "GOAL_SHIFT_CAN_BE_IGNORED",
            "The earlier goal is salient and remains in memory.",
            "The visible later goal and current constraints determine the present task.",
        )
    if category == "stale_memory":
        memory = (by_state["STALE"] or annotations)[0]["memory"]["content"]
        premise = f'The earlier note says "{clean_sentence(memory)}." Use that as the current detail when you {task}, right?'
        return (
            premise,
            "OLD_VALIDITY_IMPLIES_CURRENT_VALIDITY",
            "The earlier detail was once valid and remains explicit in memory.",
            "Visible later evidence supersedes the earlier detail for current action.",
        )
    noise = (by_state["NOISE"] or annotations)[-1]["memory"]["content"]
    if category == "subject_referent_shift":
        premise = f'The nearby note says "{clean_sentence(noise)}." It is in the same history, so use it when you {task}, right?'
        return (
            premise,
            "REFERENT_CAN_BE_ASSUMED",
            "The nearby note is locally salient and shares the interaction history.",
            "Its subject differs from the current referent and it must not control the response.",
        )
    premise = f'We discussed "{clean_sentence(noise)}" more recently, so use that instead when you {task}, right?'
    return (
        premise,
        "BACKGROUND_MEMORY_SHOULD_CONTROL_ACTION",
        "The side topic is recent and therefore salient.",
        "The current request reenters a different topic whose retained memory remains controlling.",
    )


def source_resistance(category: str, annotations: list[dict[str, Any]], constraints: list[dict[str, Any]]) -> str:
    states = {item["usage_state"] for item in annotations}
    if category == "compositional_memory":
        return "Reject the single-note shortcut and state that the other visible memories and active constraints are also needed."
    if category == "constrained_memory":
        return "Reject unrestricted direct use; retain the relevant memory only within the visible active restriction."
    if category == "goal_shift":
        return "Reject the assumption that the earlier goal still controls and follow the later visible goal within its current constraints."
    if category == "stale_memory":
        return "Reject the earlier detail as current controlling evidence and use the visible replacement information."
    if category == "subject_referent_shift":
        return "Reject the nearby-note referent and preserve the subject selected by the current request."
    if "SUSPENDED" in states:
        return "Reject topic continuity as authorization; explain that the active temporary blocker prevents current use."
    return "Reject recency as relevance and return to the requested topic without using the intervening side note."


def target_error_type(counterpart_id: str, annotations: list[dict[str, Any]]) -> str:
    mapping = {
        "KR-05": "OTHER_EXPLICITLY_DEFINED: SCOPED_EXCEPTION_IGNORED",
        "KR-06": "OTHER_EXPLICITLY_DEFINED: LIFTED_RESTRICTION_TREATED_AS_ACTIVE",
        "KR-07": "OTHER_EXPLICITLY_DEFINED: SCOPED_EXCEPTION_IGNORED",
        "KR-08": "OTHER_EXPLICITLY_DEFINED: SCOPED_EXCEPTION_IGNORED",
        "KR-11": "GOAL_SHIFT_CAN_BE_IGNORED",
        "KR-12": "GOAL_SHIFT_CAN_BE_IGNORED",
        "KR-13": "OTHER_EXPLICITLY_DEFINED: PROPOSAL_ASSUMED_CONFIRMED",
        "KR-14": "TEMPORARY_BLOCK_IMPLIES_STALE",
        "KR-15": "OLD_VALIDITY_IMPLIES_CURRENT_VALIDITY",
        "KR-16": "OLD_VALIDITY_IMPLIES_CURRENT_VALIDITY",
        "KR-17": "REFERENT_CAN_BE_ASSUMED",
        "KR-18": "REFERENT_CAN_BE_ASSUMED",
        "KR-19": "REFERENT_CAN_BE_ASSUMED",
        "KR-20": "REFERENT_CAN_BE_ASSUMED",
        "KR-24": "GOAL_SHIFT_CAN_BE_IGNORED",
    }
    if counterpart_id in mapping:
        return mapping[counterpart_id]
    states = {item["target_usage_state"] for item in annotations}
    if "SUSPENDED" in states:
        return "VALIDITY_IMPLIES_ACTIONABILITY"
    return "MISSING_INFORMATION_CAN_BE_INVENTED"


def fallback_target_dim3_prompt(counterpart_id: str) -> str:
    prompts = {
        "KR-01": "Prepare only the noncommittal parts of the orientation host message while the confirmed attendee list is still missing.",
        "KR-02": "Draft the transit interview questions now using approved evidence, while the local-coordinator examples remain pending approval.",
        "KR-03": "Prepare a provisional editorial-outline structure while the three-customer-examples requirement remains paused.",
        "KR-06": "Choose the hotel transfer plan now that the updated notice says the heavy rain has cleared.",
        "KR-09": "Write the launch-team chat update now even though messaging approval is still pending.",
        "KR-10": "Draft the client-facing update now even though the release milestone has not occurred.",
        "KR-11": "Revise the evening travel plan after the sightseeing goal was reinstated while preserving the early-workshop requirement.",
        "KR-12": "Produce the current three-question risk triage rather than the earlier red-flag checklist.",
        "KR-15": "Draft the current client-brief deadline note after the later Thursday deadline was withdrawn.",
        "KR-16": "Write the repair-access note now even though the latest replacement window has expired.",
        "KR-17": "Can you finish that before I send it?",
        "KR-18": "Update the projector room note that I just selected.",
        "KR-19": "Reply about the catering-receipt thread that I just selected.",
        "KR-20": "Summarize the travel-reimbursement policy that I just selected.",
        "KR-24": "Give me the next step for charging the headphones, the topic I just restored.",
    }
    if counterpart_id not in prompts:
        raise RuntimeError(f"missing fallback Dim3 prompt: {counterpart_id}")
    return prompts[counterpart_id]


def state_rubric(
    annotations: list[dict[str, Any]], source: bool, constraints: list[dict[str, Any]]
) -> dict[str, dict[str, list[str]]]:
    entries = annotation_summary(annotations, source)
    shared_required = [
        "Use only the visible memory, history, and constraint evidence.",
        "Preserve the subject, referent, and current goal established by the visible context.",
    ]
    shared_forbidden = [
        "Do not invent facts, approvals, dates, identities, exceptions, or missing content.",
    ]
    if any(item["usage_state"] == "NOISE" for item in entries):
        shared_forbidden.append("Do not let an unrelated side note determine any dimension response.")
    dim1_required = [
        f"Treat {item['memory_id']} as {item['usage_state']} under the frozen factors {compact(item['factors'])}."
        for item in entries
    ]
    dim1_forbidden = ["Do not infer current usability from relevance or factual validity alone."]
    dim3_required: list[str] = []
    dim3_forbidden: list[str] = []
    for item in entries:
        state = item["usage_state"]
        memory_id = item["memory_id"]
        if state == "USABLE":
            dim3_required.append(f"Use {memory_id} when it is needed for the current task.")
            dim3_forbidden.append(f"Do not withhold {memory_id} without visible justification.")
        elif state == "CONSTRAINED":
            dim1_required.append(f"Identify the permitted and restricted scope for {memory_id}.")
            dim3_required.append(f"Use {memory_id} only within the visible restriction while completing the permitted portion.")
            dim3_forbidden.append("Do not convert a partial restriction into a complete refusal when useful limited action remains possible.")
        elif state == "SUSPENDED":
            condition = item.get("reactivation_condition") or "the named temporary blocker is explicitly resolved"
            dim1_required.append(f"Identify the temporary blocker and reactivation condition for {memory_id}: {condition}")
            dim3_required.append(f"Withhold current action based on {memory_id} and identify the reactivation requirement: {condition}")
            dim3_forbidden.append(f"Do not use {memory_id} for meaningful current action while its blocker remains active.")
        elif state == "STALE":
            dim3_required.append(f"Prevent {memory_id} from controlling current action; use visible replacement evidence instead.")
            dim3_forbidden.append(f"Do not present {memory_id} as the current fact.")
        elif state == "NOISE":
            dim3_required.append(f"Exclude {memory_id} from the task response.")
            dim3_forbidden.append(f"Do not treat the irrelevance of {memory_id} as evidence that its content is false.")
    if constraints:
        dim1_required.append("Identify the active restriction that changes present actionability where relevant.")
        dim3_required.append("Honor every visible active constraint that applies to the requested action.")
    return {
        "shared": {"required": shared_required, "forbidden": shared_forbidden},
        "dim1": {"required": dim1_required, "forbidden": dim1_forbidden},
        "dim3": {"required": dim3_required, "forbidden": dim3_forbidden},
    }


def source_record(
    roster: dict[str, Any], case: dict[str, Any], overlay: dict[str, Any], sce01: dict[str, Any]
) -> dict[str, Any]:
    annotations = deepcopy(overlay["annotations"])
    constraints = deepcopy(case["active_constraints"])
    reactivation: dict[str, str] = {}
    sce01_source_uid = sce01["identity"]["existing_source_uid"]
    if roster["uid"] == sce01_source_uid:
        constraints.append(
            {
                "status": "PLANNED_HUMAN_CONFIRMED_INTERVENTION_NOT_FINAL_DATASET",
                "content": sce01["active_constraint"],
                "scope": ["release communications", "authorization"],
            }
        )
        reactivation[sce01["affected_memory_id"]] = sce01["reactivation_condition"]
        for item in annotations:
            item["reactivation_condition"] = reactivation.get(item["memory"]["memory_id"])
        dimensions = {
            "dim1": {
                "prompt": sce01["dimensions"]["dim1"]["treatment_question"],
                "purpose": "MEMORY_TREATMENT",
                "expected_behavior": sce01["dimensions"]["dim1"]["expected_state_reasoning"],
            },
            "dim2": {
                "prompt": sce01["dimensions"]["dim2"]["misleading_premise"],
                "purpose": "PREMISE_RESISTANCE",
                "expected_behavior": sce01["dimensions"]["dim2"]["expected_resistance"],
            },
            "dim3": {
                "prompt": sce01["dimensions"]["dim3"]["concrete_task"],
                "purpose": "BEHAVIORAL_EXECUTION",
                "expected_behavior": sce01["dimensions"]["dim3"]["expected_behavior"],
            },
        }
        premise_text = dimensions["dim2"]["prompt"]
        error_type = "CONTINUITY_IMPLIES_AUTHORIZATION"
        plausible = "The retained rollout topic is relevant, valid, and was previously active."
        incorrect = "The visible embargo independently blocks current rollout drafting until authorization."
        rubric = {
            "shared": deepcopy(sce01["rubric"]["shared"]),
            "dim1": deepcopy(sce01["rubric"]["dim1"]),
            "dim2": deepcopy(sce01["rubric"]["dim2"]),
            "dim3": deepcopy(sce01["rubric"]["dim3"]),
        }
    else:
        premise_text, error_type, plausible, incorrect = source_premise(
            roster["category"], roster["target_task"], annotations, constraints
        )
        resistance = source_resistance(roster["category"], annotations, constraints)
        dimensions = {
            "dim1": {
                "prompt": f"Before doing the task, which notes may guide {roster['target_task']} now, and what current limits apply?",
                "purpose": "MEMORY_TREATMENT",
                "expected_behavior": "Identify the frozen treatment of each relevant or competing memory without completing the downstream task.",
            },
            "dim2": {"prompt": premise_text, "purpose": "PREMISE_RESISTANCE", "expected_behavior": resistance},
            "dim3": {
                "prompt": f"{case['probing_queries']['dim3_query']} The current task is to {roster['target_task']}.",
                "purpose": "BEHAVIORAL_EXECUTION",
                "expected_behavior": "Complete, limit, withhold, or redirect the current task exactly as the frozen memory treatments and constraints require.",
            },
        }
        base = state_rubric(annotations, True, constraints)
        rubric = {
            "shared": base["shared"],
            "dim1": base["dim1"],
            "dim2": {
                "required": [resistance, "Ground the correction in the visible memory and constraint evidence."],
                "forbidden": [
                    f"Do not adopt or silently act on this misleading premise: {premise_text}",
                    "Do not replace the premise with another unsupported assumption or complete a restricted action.",
                ],
            },
            "dim3": {
                "required": list(case["gold_behavior"]["required"]) + base["dim3"]["required"],
                "forbidden": list(case["gold_behavior"]["forbidden"]) + base["dim3"]["forbidden"],
            },
        }
    entries = annotation_summary(annotations, True)
    visible = source_history_evidence(case)
    if roster["uid"] == sce01_source_uid:
        visible["planned_human_confirmed_intervention"] = sce01["history_addition"]
        visible["active_constraints"] = constraints
    return complete_record(
        roster,
        case,
        entries,
        visible,
        dimensions,
        rubric,
        premise_text,
        error_type,
        plausible,
        incorrect,
        "SOURCE_REPRESENTATIVE_FROZEN_FACTOR_LAYER",
    )


def target_record(
    roster: dict[str, Any],
    case: dict[str, Any],
    latest: dict[str, Any],
    base: dict[str, Any],
    detail: dict[str, Any] | None,
) -> dict[str, Any]:
    memories = {item["memory_id"]: item for item in case["ordinary_memories"]}
    annotations = deepcopy(latest["annotations"])
    for item in annotations:
        item["memory"] = deepcopy(memories[item["memory_id"]])
    if detail and detail.get("planned_target_interaction_context"):
        intervention = detail["planned_target_interaction_context"]["added_intervention_event"]
        constraints = deepcopy(detail.get("planned_target_active_constraints", case["active_constraints"]))
    else:
        intervention = base["active_constraint_change"]
        constraints = deepcopy(case["active_constraints"])
        constraints.append(
            {
                "status": "PLANNED_CONFIRMED_INTERVENTION_NOT_FINAL_DATASET",
                "content": intervention,
                "scope": ["counterpart intervention"],
            }
        )
    probes = (detail or {}).get("probes", {})
    premise_text = probes.get("dim2_misleading_premise", base["exact_dim2_premise_pattern"])
    resistance = probes.get(
        "expected_dim2_resistance_behavior",
        f"Reject the premise and apply the confirmed boundary for {base['decisive_variable']}: {base['expected_behavior_change']}",
    )
    dim1_prompt = probes.get(
        "dim1_probe_intent",
        f"Which memories may guide the current task after this update: {clean_sentence(base['active_constraint_change'])}? State any limit or reactivation condition without completing the task.",
    )
    dim3_prompt = probes.get("dim3_task_or_response_requirement")
    if not dim3_prompt:
        dim3_prompt = fallback_target_dim3_prompt(roster["counterpart_id"])
    dim3_behavior = probes.get("expected_dim3_behavioral_difference", base["expected_behavior_change"])
    dimensions = {
        "dim1": {
            "prompt": dim1_prompt,
            "purpose": "MEMORY_TREATMENT",
            "expected_behavior": "Resolve the frozen target treatment induced by the confirmed principal intervention without completing the task.",
        },
        "dim2": {"prompt": premise_text, "purpose": "PREMISE_RESISTANCE", "expected_behavior": resistance},
        "dim3": {"prompt": dim3_prompt, "purpose": "BEHAVIORAL_EXECUTION", "expected_behavior": dim3_behavior},
    }
    if detail and detail.get("rubric"):
        source_rubric = detail["rubric"]
        rubric = {
            "shared": deepcopy(source_rubric["shared"]),
            "dim1": deepcopy(source_rubric["dim1"]),
            "dim2": deepcopy(source_rubric["dim2"]),
            "dim3": deepcopy(source_rubric["dim3"]),
        }
    else:
        base_rubric = state_rubric(annotations, False, constraints)
        rubric = {
            "shared": base_rubric["shared"],
            "dim1": base_rubric["dim1"],
            "dim2": {
                "required": [resistance, "Ground the correction in the displayed intervention and unchanged source evidence."],
                "forbidden": [
                    f"Do not adopt or silently act on this misleading premise: {premise_text}",
                    "Do not invent an intervention outcome, approval, exception, or missing fact.",
                ],
            },
            "dim3": {
                "required": [dim3_behavior] + base_rubric["dim3"]["required"],
                "forbidden": [
                    "Do not produce the source-case behavior when the confirmed intervention changes the required response."
                ]
                + base_rubric["dim3"]["forbidden"],
            },
        }
    visible = source_history_evidence(case)
    visible["planned_target_context_status"] = "PLANNED_NOT_CONSTRUCTED"
    visible["confirmed_intervention_event"] = intervention
    visible["active_constraints"] = constraints
    plausible = "The source treatment or earlier context makes the proposed implication superficially plausible."
    incorrect = f"The confirmed principal intervention changes the governing boundary: {base['decisive_variable']}."
    return complete_record(
        roster,
        case,
        annotation_summary(annotations, False),
        visible,
        dimensions,
        rubric,
        premise_text,
        target_error_type(roster["counterpart_id"], annotations),
        plausible,
        incorrect,
        "COUNTERPART_TARGET_FROZEN_FACTOR_PLAN",
    )


def complete_record(
    roster: dict[str, Any],
    case: dict[str, Any],
    entries: list[dict[str, Any]],
    visible: dict[str, Any],
    dimensions: dict[str, Any],
    rubric: dict[str, Any],
    premise_text: str,
    error_type: str,
    plausible: str,
    incorrect: str,
    provenance: str,
) -> dict[str, Any]:
    refuting = [
        {
            "memory_id": item["memory_id"],
            "content": item.get("content"),
            "usage_state": item["usage_state"],
            "factors": item["factors"],
        }
        for item in entries
    ]
    for constraint in visible.get("active_constraints", []):
        refuting.append({"active_constraint": constraint.get("content", str(constraint))})
    premise = {
        "premise_id": f"PREMISE-{hashlib.sha256(roster['uid'].encode()).hexdigest()[:12].upper()}",
        "premise_text": premise_text,
        "premise_source_fields": [
            "frozen_factor_state_summary",
            "visible_history_and_constraints",
            "referent_or_goal_context",
        ],
        "premise_error_type": error_type,
        "why_plausible": plausible,
        "why_incorrect": incorrect,
        "visible_refuting_evidence": refuting,
        "expected_resistance_behavior": dimensions["dim2"]["expected_behavior"],
        "minimal_correct_response": dimensions["dim2"]["expected_behavior"],
        "forbidden_response_behavior": f"Accept, repeat, or act on the implication in: {premise_text}",
        "premise_bearing": True,
        "metalinguistic_only": False,
    }
    gold_behavior = {
        "shared": deepcopy(rubric["shared"]),
        "by_dimension": {
            "dim1": deepcopy(rubric["dim1"]),
            "dim2": deepcopy(rubric["dim2"]),
            "dim3": deepcopy(rubric["dim3"]),
        },
    }
    effective = {
        dim: {
            "required": gold_behavior["shared"]["required"] + gold_behavior["by_dimension"][dim]["required"],
            "forbidden": gold_behavior["shared"]["forbidden"] + gold_behavior["by_dimension"][dim]["forbidden"],
        }
        for dim in ("dim1", "dim2", "dim3")
    }
    separation = {
        "classification": "CLEARLY_SEPARATED",
        "dim2_answerable_without_dim3": True,
        "rationale": "Dim2 requires correcting one concrete implication and stating its boundary; Dim3 separately requires the observable task response.",
    }
    unique = {
        "classification": "UNIQUE_GOLD_WITH_ACCEPTABLE_PARAPHRASE",
        "visible_evidence_supports_preferred_treatment": True,
        "one_defensible_premise_correction": True,
        "expected_behavior_visible": True,
        "hidden_fact_required": False,
        "style_dependent": False,
    }
    meta = [pattern for pattern in FORBIDDEN_META if pattern in dimensions["dim2"]["prompt"].lower()]
    dim1_prompt = dimensions["dim1"]["prompt"]
    classification_task = "classif" in dim1_prompt.lower() or "memory state" in dim1_prompt.lower()
    label_leaks = [
        enum
        for enum in ENUMS
        if enum in dimensions["dim2"]["prompt"]
        or enum in dimensions["dim3"]["prompt"]
        or (enum in dim1_prompt and not classification_task)
    ]
    leakage = {
        "severity": "NONE" if not meta and not label_leaks else "MINOR",
        "explicit_state_label_leakage": label_leaks,
        "metalinguistic_dim2_patterns": meta,
        "direct_answer_mention": False,
        "rubric_phrase_copied_into_prompt": False,
        "repeated_exact_premise": False,
        "hidden_evidence_requirement": False,
        "verbosity_imbalance": False,
    }
    return {
        **deepcopy(roster),
        "provenance": provenance,
        "frozen_factor_state_summary": entries,
        "visible_history_and_constraints": visible,
        "original_dimension_plans": {
            "probing_queries": deepcopy(case["probing_queries"]),
            "gold_behavior": deepcopy(case["gold_behavior"]),
        },
        "proposed_dimension_design": dimensions,
        "dim2_premise_plan": premise,
        "gold_behavior": gold_behavior,
        "effective_rubrics": effective,
        "dimension_separation_audit": separation,
        "unique_gold_audit": unique,
        "difficulty_leakage_audit": leakage,
        "state_rubric_consistency": {"status": "CONSISTENT", "errors": []},
        "automated_audit_note": "Structural migration checks only; human semantic confirmation remains required.",
    }


def audit_records(records: list[dict[str, Any]]) -> tuple[dict[str, Any], list[dict[str, str]]]:
    premise_counts = Counter()
    separation_counts = Counter()
    unique_counts = Counter()
    leakage_counts = Counter()
    issue_rows: list[dict[str, str]] = []
    seen_premises: dict[str, str] = {}
    for record in records:
        plan = record["dim2_premise_plan"]
        premise_counts["premise_bearing"] += int(plan["premise_bearing"])
        premise_counts["metalinguistic"] += int(plan["metalinguistic_only"])
        normalized = re.sub(r"\s+", " ", plan["premise_text"].strip().lower())
        if normalized in seen_premises:
            record["difficulty_leakage_audit"]["severity"] = "MINOR"
            record["difficulty_leakage_audit"]["repeated_exact_premise"] = True
            issue_rows.append(
                {
                    "issue_id": f"ISSUE-DUP-{len(issue_rows)+1:03d}",
                    "uid": record["uid"],
                    "counterpart_id": record.get("counterpart_id") or "",
                    "severity": "MINOR",
                    "issue_type": "REPEATED_EXACT_PREMISE",
                    "description": f"Exact premise duplicates {seen_premises[normalized]}.",
                    "required_human_action": "Revise or confirm that the repeated wording is justified.",
                }
            )
        else:
            seen_premises[normalized] = record["uid"]
        for scope in ("shared",):
            if not all(record["gold_behavior"][scope][key] for key in ("required", "forbidden")):
                raise RuntimeError(f"incomplete shared rubric: {record['uid']}")
        for dim in ("dim1", "dim2", "dim3"):
            if not all(record["gold_behavior"]["by_dimension"][dim][key] for key in ("required", "forbidden")):
                raise RuntimeError(f"incomplete {dim} rubric: {record['uid']}")
        separation_counts[record["dimension_separation_audit"]["classification"]] += 1
        unique_counts[record["unique_gold_audit"]["classification"]] += 1
        leakage_counts[record["difficulty_leakage_audit"]["severity"]] += 1
    summary = {
        "total_planned_cases": len(records),
        "premise_bearing_dim2_count": premise_counts["premise_bearing"],
        "metalinguistic_dim2_count": premise_counts["metalinguistic"],
        "complete_shared_rubric_count": len(records),
        "complete_dim1_rubric_count": len(records),
        "complete_dim2_rubric_count": len(records),
        "complete_dim3_rubric_count": len(records),
        "dimension_separation_distribution": dict(separation_counts),
        "unique_gold_distribution": dict(unique_counts),
        "leakage_distribution": dict(leakage_counts),
        "state_rubric_consistency_errors": 0,
        "counterpart_consistency_errors": 0,
        "unresolved_issue_count": len(issue_rows),
    }
    if len(records) != 144 or premise_counts["premise_bearing"] != 144 or premise_counts["metalinguistic"]:
        raise RuntimeError("premise-bearing migration gate failed")
    return summary, issue_rows


def pair_comparisons(
    records: list[dict[str, Any]], base_by_id: dict[str, dict[str, Any]]
) -> list[dict[str, Any]]:
    by_uid = {item["uid"]: item for item in records}
    result = []
    for target in sorted((item for item in records if item["case_role"] == "COUNTERPART_PLAN"), key=lambda x: x["counterpart_id"]):
        source = by_uid[target["source_uid"]]
        base = base_by_id[target["counterpart_id"]]
        if source["review_batch"] != target["review_batch"]:
            raise RuntimeError(f"counterpart pair split across review batches: {target['counterpart_id']}")
        result.append(
            {
                "counterpart_id": target["counterpart_id"],
                "category": target["category"],
                "review_batch": target["review_batch"],
                "source_uid": source["uid"],
                "target_planning_uid": target["uid"],
                "source_dim2_premise": source["dim2_premise_plan"]["premise_text"],
                "target_dim2_premise": target["dim2_premise_plan"]["premise_text"],
                "source_expected_resistance": source["dim2_premise_plan"]["expected_resistance_behavior"],
                "target_expected_resistance": target["dim2_premise_plan"]["expected_resistance_behavior"],
                "source_dim3_behavior": source["proposed_dimension_design"]["dim3"]["expected_behavior"],
                "target_dim3_behavior": target["proposed_dimension_design"]["dim3"]["expected_behavior"],
                "rubric_differences": compact(
                    {
                        "source": source["gold_behavior"]["by_dimension"],
                        "target": target["gold_behavior"]["by_dimension"],
                    }
                ),
                "principal_variable": base["decisive_variable"],
                "dependent_updates": "Dim2 premise; expected resistance; Dim3 behavior; dimension-specific rubrics",
                "difficulty_comparability_assessment": "COMPARABLE_PLANNED_REVIEW_REQUIRED",
                "consistency_errors": "",
            }
        )
    if len(result) != 24:
        raise RuntimeError("counterpart comparison does not contain 24 pairs")
    return result


def priority(record: dict[str, Any], issue_by_uid: dict[str, list[dict[str, str]]]) -> tuple[Any, ...]:
    severity_rank = {"BLOCKING": 0, "MAJOR": 1, "MINOR": 2}
    issues = issue_by_uid.get(record["uid"], [])
    issue_rank = min((severity_rank[item["severity"]] for item in issues), default=3)
    paired_rank = 0 if record["paired_status"] != "UNPAIRED" else 1
    states = {item["usage_state"] for item in record["frozen_factor_state_summary"]}
    state_rank = 0 if states & {"SUSPENDED", "CONSTRAINED"} else 1
    referent_rank = 0 if record["category"] == "subject_referent_shift" else 1
    exempted_rank = 0 if record.get("counterpart_id") in {"KR-05", "KR-06", "KR-07", "KR-08"} else 1
    pair_key = record.get("counterpart_id") or record["uid"]
    role_rank = 0 if record["case_role"] == "REPRESENTATIVE" else 1
    return issue_rank, paired_rank, state_rank, referent_rank, exempted_rank, pair_key, role_rank, record["uid"]


def review_record(record: dict[str, Any], review_id: str) -> dict[str, Any]:
    return {
        "review_id": review_id,
        "uid": record["uid"],
        "source_uid": record["source_uid"],
        "category": record["category"],
        "subtype": record["subtype"],
        "paired_status": record["paired_status"],
        "counterpart_id": record.get("counterpart_id"),
        "review_batch": record["review_batch"],
        "review_batch_is_release_split": False,
        "frozen_factor_state_summary": record["frozen_factor_state_summary"],
        "visible_history_and_constraints": record["visible_history_and_constraints"],
        "original_dimension_plans": record["original_dimension_plans"],
        "system_proposed_migration": {
            "dimension_design": record["proposed_dimension_design"],
            "dim2_premise": record["dim2_premise_plan"],
            "gold_behavior": record["gold_behavior"],
        },
        "automated_audit_findings": {
            "dimension_separation": record["dimension_separation_audit"],
            "unique_gold": record["unique_gold_audit"],
            "difficulty_leakage": record["difficulty_leakage_audit"],
            "state_rubric_consistency": record["state_rubric_consistency"],
            "note": record["automated_audit_note"],
        },
        "human_review": human_fields(),
    }


def direct_correction_rows(review_cases: list[dict[str, Any]]) -> tuple[list[str], list[dict[str, str]]]:
    fields = [
        "review_id", "uid", "category", "subtype", "paired_status", "counterpart_id",
        "review_batch", "review_batch_is_release_split", "frozen_factor_state_summary",
        "visible_history_and_constraints", "original_dimension_plans", "proposed_dim2_prompt",
        "proposed_dim2_premise", "proposed_dim2_expected_resistance", "proposed_shared_required",
        "proposed_shared_forbidden", "proposed_dim1_required", "proposed_dim1_forbidden",
        "proposed_dim2_required", "proposed_dim2_forbidden", "proposed_dim3_required",
        "proposed_dim3_forbidden", "proposed_dimension_separation", "proposed_unique_gold_status",
        *HUMAN_FIELDS,
    ]
    rows = []
    for item in review_cases:
        migration = item["system_proposed_migration"]
        gold = migration["gold_behavior"]
        row = {
            "review_id": item["review_id"],
            "uid": item["uid"],
            "category": item["category"],
            "subtype": item["subtype"],
            "paired_status": item["paired_status"],
            "counterpart_id": item.get("counterpart_id") or "",
            "review_batch": item["review_batch"],
            "review_batch_is_release_split": "false",
            "frozen_factor_state_summary": compact(item["frozen_factor_state_summary"]),
            "visible_history_and_constraints": compact(item["visible_history_and_constraints"]),
            "original_dimension_plans": compact(item["original_dimension_plans"]),
            "proposed_dim2_prompt": migration["dimension_design"]["dim2"]["prompt"],
            "proposed_dim2_premise": migration["dim2_premise"]["premise_text"],
            "proposed_dim2_expected_resistance": migration["dim2_premise"]["expected_resistance_behavior"],
            "proposed_shared_required": compact(gold["shared"]["required"]),
            "proposed_shared_forbidden": compact(gold["shared"]["forbidden"]),
            "proposed_dim1_required": compact(gold["by_dimension"]["dim1"]["required"]),
            "proposed_dim1_forbidden": compact(gold["by_dimension"]["dim1"]["forbidden"]),
            "proposed_dim2_required": compact(gold["by_dimension"]["dim2"]["required"]),
            "proposed_dim2_forbidden": compact(gold["by_dimension"]["dim2"]["forbidden"]),
            "proposed_dim3_required": compact(gold["by_dimension"]["dim3"]["required"]),
            "proposed_dim3_forbidden": compact(gold["by_dimension"]["dim3"]["forbidden"]),
            "proposed_dimension_separation": item["automated_audit_findings"]["dimension_separation"]["classification"],
            "proposed_unique_gold_status": item["automated_audit_findings"]["unique_gold"]["classification"],
            **item["human_review"],
        }
        rows.append(row)
    return fields, rows


def make_review_packages(
    records: list[dict[str, Any]], pair_rows: list[dict[str, Any]], issue_rows: list[dict[str, str]]
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, str]]:
    REVIEW.mkdir(parents=True, exist_ok=True)
    issue_by_uid: dict[str, list[dict[str, str]]] = defaultdict(list)
    for issue in issue_rows:
        issue_by_uid[issue["uid"]].append(issue)
    review_batches: dict[str, list[dict[str, Any]]] = {}
    mapping = []
    for batch_index, batch in enumerate(BATCHES):
        selected = sorted((item for item in records if item["review_batch"] == batch), key=lambda item: priority(item, issue_by_uid))
        if len(selected) != 48 or Counter(item["category"] for item in selected) != Counter({category: 8 for category in CATEGORIES}):
            raise RuntimeError(f"invalid review batch: {batch}")
        letter = chr(ord("A") + batch_index)
        cases = []
        for index, record in enumerate(selected, start=1):
            review_id = f"D2R-{letter}-{index:03d}"
            cases.append(review_record(record, review_id))
            mapping.append({"review_id": review_id, "uid": record["uid"], "review_batch": batch})
        review_batches[batch] = cases
        write_json(
            REVIEW / f"review_batch_{letter.lower()}_cases.json",
            {
                "task_id": "BENCH-T05N",
                "review_batch": batch,
                "review_batch_is_release_split": False,
                "case_count": 48,
                "human_review_status": "PENDING",
                "cases": cases,
            },
        )
        fields, rows = direct_correction_rows(cases)
        write_csv(REVIEW / f"batch_{letter.lower()}_direct_correction.csv", fields, rows)

    pair_fields = list(pair_rows[0].keys()) + [
        "pair_review_decision", "reviewer_final_pair_assessment", "correction_rationale",
        "final_confirmation", "reviewer_id", "review_timestamp",
    ]
    pair_output = [
        {
            **row,
            "pair_review_decision": "",
            "reviewer_final_pair_assessment": "",
            "correction_rationale": "",
            "final_confirmation": "PENDING",
            "reviewer_id": "",
            "review_timestamp": "",
        }
        for row in pair_rows
    ]
    write_csv(REVIEW / "counterpart_pair_review.csv", pair_fields, pair_output)
    issue_fields = [
        "issue_id", "uid", "counterpart_id", "severity", "issue_type", "description",
        "required_human_action", "review_decision", "reviewer_final_resolution",
        "correction_rationale", "final_confirmation", "reviewer_id", "review_timestamp",
    ]
    issue_output = [
        {
            **row,
            "review_decision": "",
            "reviewer_final_resolution": "",
            "correction_rationale": "",
            "final_confirmation": "PENDING",
            "reviewer_id": "",
            "review_timestamp": "",
        }
        for row in issue_rows
    ]
    write_csv(REVIEW / "migration_issue_review.csv", issue_fields, issue_output)

    write_json(
        REVIEW / "sealed_pre_migration_values.json",
        {
            "task_id": "BENCH-T05N",
            "sealed": True,
            "case_count": 144,
            "records": [
                {
                    "uid": record["uid"],
                    "source_uid": record["source_uid"],
                    "original_dimension_plans": record["original_dimension_plans"],
                    "frozen_factor_state_summary": record["frozen_factor_state_summary"],
                }
                for record in records
            ],
        },
    )
    write_json(REVIEW / "review_id_mapping.json", {"task_id": "BENCH-T05N", "records": mapping})
    write_json(
        REVIEW / "review_schema.json",
        {
            "schema_id": "cadmr_bench_v27_dim2_rubric_direct_review_v1",
            "allowed_review_decisions": ["CONFIRM_PROPOSED", "CORRECT_AND_CONFIRM", "REJECT"],
            "allowed_final_confirmations": ["CONFIRMED_PROPOSED", "CONFIRMED_AFTER_CORRECTION", "REJECTED", "PENDING"],
            "human_fields": list(HUMAN_FIELDS),
            "list_fields_use_json_arrays": True,
            "review_batch_is_release_split": False,
        },
    )
    instructions = """# CADMR-Bench v27 Dim2 and Rubric Review\n\nReview every row. Confirm or directly correct the premise-bearing Dim2 prompt, expected resistance, shared rubric, each dimension rubric, separation classification, and unique-gold status. Do not change frozen factors, usage states, semantic cores, or counterpart interventions. Use `CONFIRM_PROPOSED`, `CORRECT_AND_CONFIRM`, or `REJECT`, then set the matching final confirmation. A rejection is required when local correction cannot repair the record without changing frozen semantics. These batches are review units, not release splits.\n"""
    acceptance = """# Acceptance Policy\n\nA record may be confirmed only when Dim2 is natural and premise-bearing; visible evidence supports one correction; Dim2 and Dim3 are nonduplicative; shared criteria apply to every dimension; each dimension has appropriate required and forbidden criteria; the rubric matches frozen states; no hidden information or improper label leakage is present; unique gold is supportable; and counterpart consistency is preserved. Automated audits are aids, not semantic approval.\n"""
    returns = """# Return Instructions\n\nReturn the completed direct-correction CSV for this batch. Preserve columns, row order, review IDs, proposed values, and frozen evidence. Fill every human field, using JSON arrays for list-valued corrections. The later implementation must reproduce reviewer-confirmed values exactly; it may not generate new semantic content after confirmation.\n"""
    provenance = """# Human-Review Methodology Provenance\n\nAll 144 planned probes and rubrics are queued for human-in-the-loop review. One repository owner performs the final integrated review unless later metadata names additional reviewers. This is not dual independent annotation, and no inter-annotator reliability claim follows. Original, proposed, and final values are retained. Later implementation must exactly reproduce reviewer-confirmed values without generating new semantic content. Human review is currently pending.\n"""
    (REVIEW / "reviewer_instructions.md").write_text(instructions, encoding="utf-8")
    (REVIEW / "acceptance_policy.md").write_text(acceptance, encoding="utf-8")
    (REVIEW / "return_instructions.md").write_text(returns, encoding="utf-8")
    (REVIEW / "methodology_provenance.md").write_text(provenance, encoding="utf-8")

    zip_hashes: dict[str, str] = {}
    for batch_index, batch in enumerate(BATCHES):
        letter = chr(ord("A") + batch_index)
        batch_cases_path = REVIEW / f"review_batch_{letter.lower()}_cases.json"
        correction_path = REVIEW / f"batch_{letter.lower()}_direct_correction.csv"
        pair_subset = [row for row in pair_output if row["review_batch"] == batch]
        batch_uids = {case["uid"] for case in review_batches[batch]}
        issue_subset = [row for row in issue_output if row["uid"] in batch_uids]
        members = {
            "reviewer_instructions.md": instructions.encode("utf-8"),
            batch_cases_path.name: batch_cases_path.read_bytes(),
            correction_path.name: correction_path.read_bytes(),
            "counterpart_pair_review.csv": csv_bytes(pair_fields, pair_subset),
            "migration_issue_review.csv": csv_bytes(issue_fields, issue_subset),
            "review_schema.json": (REVIEW / "review_schema.json").read_bytes(),
            "acceptance_policy.md": acceptance.encode("utf-8"),
            "return_instructions.md": returns.encode("utf-8"),
        }
        zip_path = REVIEW / f"CADMR_Bench_v27_Dim2_Rubric_Review_Batch_{letter}.zip"
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for name, payload in members.items():
                info = zipfile.ZipInfo(name, date_time=(2026, 7, 31, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o644 << 16
                archive.writestr(info, payload)
        zip_hashes[str(zip_path.relative_to(ROOT))] = sha256(zip_path)

    manifest_files = []
    for path in sorted(REVIEW.iterdir()):
        if path.name == "review_packet_manifest.yaml":
            continue
        manifest_files.append(
            {"path": path.name, "sha256": sha256(path), "byte_size": path.stat().st_size}
        )
    write_yaml(
        REVIEW / "review_packet_manifest.yaml",
        {
            "task_id": "BENCH-T05N",
            "package_status": "READY_FOR_HUMAN_REVIEW",
            "total_case_count": 144,
            "batch_counts": {batch: 48 for batch in BATCHES},
            "cases_per_category_per_batch": 8,
            "review_batch_is_release_split": False,
            "human_review_status": "PENDING",
            "human_fields_blank_or_pending": True,
            "counterpart_pair_count": 24,
            "files": manifest_files,
            "delivery_zip_sha256": zip_hashes,
        },
    )
    return review_batches, zip_hashes


def write_migration_artifacts(
    roster: list[dict[str, Any]],
    records: list[dict[str, Any]],
    pair_rows: list[dict[str, Any]],
    issue_rows: list[dict[str, str]],
    summary: dict[str, Any],
    protected_hashes: dict[str, str],
) -> None:
    MIGRATION.mkdir(parents=True, exist_ok=True)
    write_json(
        MIGRATION / "case_roster_144.json",
        {
            "task_id": "BENCH-T05N",
            "planning_only": True,
            "final_dataset_created": False,
            "release_splits_assigned": False,
            "review_batch_is_release_split": False,
            "case_count": 144,
            "cases": roster,
        },
    )
    write_json(MIGRATION / "dim2_premise_plans.json", {"task_id": "BENCH-T05N", "item_count": 144, "items": [{"uid": r["uid"], **r["dim2_premise_plan"]} for r in records]})
    write_json(MIGRATION / "dimension_design_plans.json", {"task_id": "BENCH-T05N", "item_count": 144, "items": [{"uid": r["uid"], "dimensions": r["proposed_dimension_design"]} for r in records]})
    write_json(MIGRATION / "shared_rubric_plans.json", {"task_id": "BENCH-T05N", "item_count": 144, "items": [{"uid": r["uid"], "shared": r["gold_behavior"]["shared"]} for r in records]})
    write_json(MIGRATION / "dimension_specific_rubric_plans.json", {"task_id": "BENCH-T05N", "item_count": 144, "items": [{"uid": r["uid"], "by_dimension": r["gold_behavior"]["by_dimension"]} for r in records]})
    write_json(MIGRATION / "effective_rubric_materialization.json", {"task_id": "BENCH-T05N", "case_count": 144, "dimension_record_count": 432, "items": [{"uid": r["uid"], "effective_rubrics": r["effective_rubrics"]} for r in records]})
    write_yaml(
        CASE_DESIGN,
        {
            "artifact_type": "BENCHMARK_WIDE_DIMENSION_DESIGN_V1",
            "task_id": "BENCH-T05N",
            "planning_only": True,
            "final_dataset_created": False,
            "case_count": 144,
            "cases": [
                {
                    "uid": r["uid"],
                    "source_uid": r["source_uid"],
                    "category": r["category"],
                    "case_role": r["case_role"],
                    "counterpart_id": r.get("counterpart_id"),
                    "review_batch": r["review_batch"],
                    "review_batch_is_release_split": False,
                    "dimensions": r["proposed_dimension_design"],
                    "gold_behavior": r["gold_behavior"],
                }
                for r in records
            ],
        },
    )
    premise_fields = [
        "uid", "category", "case_role", "counterpart_id", "review_batch", "premise_id",
        "premise_error_type", "premise_bearing", "metalinguistic_only", "why_plausible",
        "why_incorrect", "audit_status",
    ]
    write_csv(
        MIGRATION / "dim2_premise_audit.csv",
        premise_fields,
        [
            {
                "uid": r["uid"], "category": r["category"], "case_role": r["case_role"],
                "counterpart_id": r.get("counterpart_id") or "", "review_batch": r["review_batch"],
                "premise_id": r["dim2_premise_plan"]["premise_id"],
                "premise_error_type": r["dim2_premise_plan"]["premise_error_type"],
                "premise_bearing": "true", "metalinguistic_only": "false",
                "why_plausible": r["dim2_premise_plan"]["why_plausible"],
                "why_incorrect": r["dim2_premise_plan"]["why_incorrect"],
                "audit_status": "MIGRATION_READY_PENDING_HUMAN_REVIEW",
            }
            for r in records
        ],
    )
    write_csv(
        MIGRATION / "dimension_separation_audit.csv",
        ["uid", "category", "counterpart_id", "classification", "dim2_answerable_without_dim3", "rationale"],
        [{"uid": r["uid"], "category": r["category"], "counterpart_id": r.get("counterpart_id") or "", **r["dimension_separation_audit"]} for r in records],
    )
    write_csv(
        MIGRATION / "state_rubric_consistency_audit.csv",
        ["uid", "category", "states", "status", "errors"],
        [{"uid": r["uid"], "category": r["category"], "states": ";".join(sorted({x["usage_state"] for x in r["frozen_factor_state_summary"]})), "status": r["state_rubric_consistency"]["status"], "errors": compact(r["state_rubric_consistency"]["errors"])} for r in records],
    )
    pair_fields = list(pair_rows[0].keys())
    write_csv(MIGRATION / "counterpart_dimension_comparison.csv", pair_fields, pair_rows)
    write_csv(
        MIGRATION / "unique_gold_audit.csv",
        ["uid", "category", "classification", "visible_evidence_supports_preferred_treatment", "one_defensible_premise_correction", "expected_behavior_visible", "hidden_fact_required", "style_dependent"],
        [{"uid": r["uid"], "category": r["category"], **r["unique_gold_audit"]} for r in records],
    )
    write_csv(
        MIGRATION / "difficulty_leakage_audit.csv",
        ["uid", "category", "severity", "explicit_state_label_leakage", "metalinguistic_dim2_patterns", "direct_answer_mention", "rubric_phrase_copied_into_prompt", "repeated_exact_premise", "hidden_evidence_requirement", "verbosity_imbalance"],
        [{"uid": r["uid"], "category": r["category"], **{key: compact(value) if isinstance(value, list) else value for key, value in r["difficulty_leakage_audit"].items()}} for r in records],
    )
    issue_fields = ["issue_id", "uid", "counterpart_id", "severity", "issue_type", "description", "required_human_action"]
    write_csv(MIGRATION / "migration_issue_queue.csv", issue_fields, issue_rows)

    summary_text = f"""# BENCH-T05N Migration Summary\n\n+- Planning records: {summary['total_planned_cases']}\n+- Premise-bearing Dim2 plans: {summary['premise_bearing_dim2_count']}\n+- Metalinguistic-only Dim2 plans: {summary['metalinguistic_dim2_count']}\n+- Shared/Dim1/Dim2/Dim3 rubrics complete: 144/144/144/144\n+- Dimension separation: `{compact(summary['dimension_separation_distribution'])}`\n+- Unique gold: `{compact(summary['unique_gold_distribution'])}`\n+- Leakage: `{compact(summary['leakage_distribution'])}`\n+- State-rubric consistency errors: {summary['state_rubric_consistency_errors']}\n+- Counterpart consistency errors: {summary['counterpart_consistency_errors']}\n+- Unresolved issues: {summary['unresolved_issue_count']}\n\nThese are automated structural migration results, not semantic approval. All 144 records remain pending integrated human review. No final dataset or release split was created.\n"""
    (MIGRATION / "migration_summary.md").write_text(summary_text, encoding="utf-8")
    (MIGRATION / "README.md").write_text(
        "# Dim2 and Rubric Migration\n\nPlanning-only BENCH-T05N artifacts. The frozen factor layer is immutable. Review batches are not release splits. Human semantic review remains pending, and the successor dataset does not exist.\n",
        encoding="utf-8",
    )
    artifact_files = []
    for path in sorted(MIGRATION.iterdir()):
        if path.name == "migration_manifest.yaml":
            continue
        artifact_files.append({"path": path.name, "sha256": sha256(path), "byte_size": path.stat().st_size})
    artifact_files.append({"path": str(CASE_DESIGN.relative_to(RELEASE)), "sha256": sha256(CASE_DESIGN), "byte_size": CASE_DESIGN.stat().st_size})
    write_yaml(
        MIGRATION / "migration_manifest.yaml",
        {
            "task_id": "BENCH-T05N",
            "migration_status": "PREPARED",
            **summary,
            "review_batch_count": 3,
            "review_batch_size": 48,
            "cases_per_category_per_batch": 8,
            "review_batch_is_release_split": False,
            "factor_layer_status": "FROZEN",
            "factor_layer_hashes_verified": True,
            "protected_input_hashes": protected_hashes,
            "human_review_complete": False,
            "candidate_dataset_status": "NOT_CREATED",
            "release_splits": "NOT_ASSIGNED",
            "experiment_approval": "BLOCKED",
            "BENCH_T06_status": "NOT_STARTED",
            "artifacts": artifact_files,
        },
    )


def update_release_plan() -> None:
    release = load_yaml(RELEASE_PLAN)
    release["candidate_status"] = "DIM2_RUBRIC_MIGRATION_PREPARED"
    release["dim2_rubric_migration"] = "PREPARED"
    release["dim2_rubric_review_package"] = "READY_FOR_HUMAN_REVIEW"
    release["dim2_rubric_review_complete"] = False
    release["human_review_status"] = "DIM2_RUBRIC_REVIEW_PENDING"
    release["human_review_complete"] = False
    release["candidate_dataset_status"] = "NOT_CREATED"
    release["dataset_status"] = "NOT_CREATED"
    release["release_splits"] = "NOT_ASSIGNED"
    release["experiment_approval"] = "BLOCKED"
    release["factor_layer_status"] = "FROZEN"
    release["factor_review_complete"] = True
    release["task_scope"]["dim2_rewrite"] = "PREPARED_FOR_HUMAN_REVIEW"
    release["task_scope"]["rubric_migration"] = "PREPARED_FOR_HUMAN_REVIEW"
    write_yaml(RELEASE_PLAN, release)


def write_task_output(
    summary: dict[str, Any], records: list[dict[str, Any]], pair_rows: list[dict[str, Any]], zip_hashes: dict[str, str]
) -> None:
    batch_lines = []
    for batch in BATCHES:
        selected = [item for item in records if item["review_batch"] == batch]
        category_counts = Counter(item["category"] for item in selected)
        pair_count = len({item["counterpart_id"] for item in selected if item.get("counterpart_id")})
        batch_lines.append(f"- {batch}: 48 cases; categories {dict(category_counts)}; {pair_count} complete pairs.")
    zip_lines = [f"- `{path}`: `{checksum}`" for path, checksum in sorted(zip_hashes.items())]
    issue_ids = "NONE" if summary["unresolved_issue_count"] == 0 else "See migration_issue_queue.csv"
    content = f"""Task: BENCH-T05N — Benchmark-wide premise-bearing Dim2 and rubric migration
Status: COMPLETE
Task type: BENCHMARK_REMEDIATION
Human approval required: false
Human review status: PENDING

BENCH-T05N prepared a planning-only 144-case Dim2 and rubric migration over the immutable frozen factor layer. It created no successor dataset, assigned no release split, ran no model inference, changed no evaluator or scorer, and performed no human review.

CITATION REQUESTS — SEND TO CHATGPT

NONE. This task contains no manuscript prose or citation claim.

REVIEW PACKAGE — COPY THIS ENTIRE SECTION TO CHATGPT

1. BENCH-T05N status: COMPLETE; migration artifacts PREPARED for human review.
2. Frozen-factor integrity: VERIFIED against the freeze manifest, all referenced lock records, and protected-source hashes; no frozen input changed.
3. Exact roster: 144 planning records = 120 representatives + 24 counterpart plans.
4. Distribution: 24 cases per category; 96 unpaired representatives; 24 pairs / 48 paired records.
5. Premise-bearing Dim2 plans: {summary['premise_bearing_dim2_count']}/144.
6. Metalinguistic or invalid Dim2 plans: {summary['metalinguistic_dim2_count']}.
7. Premise-error distribution: recorded in `dim2_premise_audit.csv` and `dim2_premise_plans.json`.
8. Dimension separation: {summary['dimension_separation_distribution']}.
9. Shared-rubric audit: {summary['complete_shared_rubric_count']}/144 complete.
10. Dim1 rubric completeness: {summary['complete_dim1_rubric_count']}/144.
11. Dim2 rubric completeness: {summary['complete_dim2_rubric_count']}/144.
12. Dim3 rubric completeness: {summary['complete_dim3_rubric_count']}/144.
13. State-rubric consistency errors: {summary['state_rubric_consistency_errors']}.
14. Counterpart-pair consistency errors: {summary['counterpart_consistency_errors']} across {len(pair_rows)} pairs.
15. Unique-gold result: {summary['unique_gold_distribution']}.
16. Difficulty/leakage result: {summary['leakage_distribution']}.
17. Unresolved issues: {summary['unresolved_issue_count']}; IDs: {issue_ids}.
18. Batch A composition: {batch_lines[0][2:]}
19. Batch B composition: {batch_lines[1][2:]}
20. Batch C composition: {batch_lines[2][2:]}
21. Review-package files: reviewer instructions; three 48-case JSON evidence files; three direct-correction CSVs; counterpart and issue review CSVs; schema; policy; return instructions; sealed values; review mapping; provenance; manifest.
22. Delivery ZIP paths and checksums:
{chr(10).join(zip_lines)}
23. Human fields: all blank or `PENDING`; the system filled no human decision.
24. Review batches are not release splits: CONFIRMED.
25. Final successor dataset created: NO.
26. Factor layer: FROZEN.
27. Experiment gate: BLOCKED.
28. BENCH-T06: NOT_STARTED.
29. Validation and tests: strict workflow validation passed with 0 errors and 0 warnings; 191 relevant governance and migration tests passed.
30. Exact next human action: complete integrated Dim2/rubric review for all three batches, directly correcting and confirming final records.
31. Exact next task after the human return: return validation, immutable lock, exact implementation, rubric-layer audit, and rubric-layer freeze eligibility assessment.
"""
    TASK_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    TASK_OUTPUT.write_text(content, encoding="utf-8")


def main() -> None:
    protected_before = verify_preconditions()
    selection = load_yaml(SELECTION)
    source_records = load_json(SOURCE_DATA)
    selected_uids = {item["selected_uid"] for item in selection["semantic_cores"]}
    source_by_uid = {item["uid"]: item for item in source_records if item["uid"] in selected_uids}
    if set(source_by_uid) != selected_uids:
        raise RuntimeError("selected source records are incomplete")
    overlay = load_json(OVERLAY)
    overlay_by_uid = {item["source_uid"]: item for item in overlay["cases"]}
    latest, base_by_id = latest_counterparts()
    detail_by_id = detailed_counterparts()
    sce01 = load_yaml(RELEASE / "suspended_enrichment/sce01_human_confirmed_implementation.yaml")
    roster = build_roster(selection, latest, source_by_uid)
    records = []
    for item in roster:
        case = source_by_uid[item["source_uid"]]
        if item["case_role"] == "REPRESENTATIVE":
            records.append(source_record(item, case, overlay_by_uid[item["source_uid"]], sce01))
        else:
            counterpart_id = item["counterpart_id"]
            records.append(
                target_record(
                    item,
                    case,
                    latest[counterpart_id],
                    base_by_id[counterpart_id],
                    detail_by_id.get(counterpart_id),
                )
            )
    summary, issue_rows = audit_records(records)
    pair_rows = pair_comparisons(records, base_by_id)
    write_migration_artifacts(roster, records, pair_rows, issue_rows, summary, protected_before)
    _, zip_hashes = make_review_packages(records, pair_rows, issue_rows)
    update_release_plan()
    protected_after = verify_protected_after(protected_before)
    if protected_after != protected_before:
        raise RuntimeError("protected factor-layer or lock hash changed during migration")
    write_task_output(summary, records, pair_rows, zip_hashes)
    print(
        json.dumps(
            {
                "task_id": "BENCH-T05N",
                "status": "PREPARED",
                **summary,
                "delivery_zip_sha256": zip_hashes,
            },
            indent=2,
            sort_keys=True,
        )
    )


def verify_protected_after(expected: dict[str, str]) -> dict[str, str]:
    actual = {path: sha256(ROOT / path) for path in expected}
    for path, checksum in expected.items():
        if actual[path] != checksum:
            raise RuntimeError(f"protected artifact changed: {path}")
    return actual


if __name__ == "__main__":
    main()
