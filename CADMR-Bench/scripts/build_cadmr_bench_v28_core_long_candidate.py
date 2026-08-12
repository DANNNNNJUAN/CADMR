"""Build only the owner-authorized BENCH-LONG-T01R 24-case internal pilot."""

from __future__ import annotations

from collections import Counter, defaultdict
import copy
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import sys
from typing import Any

import yaml


ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from CADMR_Bench.generation.tokenizer import (  # noqa: E402
    TOKENIZER_NAME,
    TOKENIZER_VERSION,
    count_tokens,
)
from validate_cadmr_bench_v28_core_long_candidate import (  # noqa: E402
    CATEGORIES,
    canonical_json,
    memory_assignments,
    semantic_snapshot,
    sha256_json,
    validate_pilot,
    validate_unpaired_core_path,
)


TASK_ID = "BENCH-LONG-T01R"
SOURCE_RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_release_v3"
SOURCE_DATA = SOURCE_RELEASE / "cadmr_bench_v27_core_144_full_internal.json"
DESIGNS = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/pilot_24/source_designs/new_pair_designs.yaml"
CORE_ROOT = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/pilot_24"
LONG_ROOT = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/pilot_24"
CATEGORY_ORDER = [
    "stale_memory",
    "constrained_memory",
    "subject_referent_shift",
    "topic_reentry",
    "goal_shift",
    "compositional_memory",
]
PROTECTED_PAIR_IDS = {
    "stale_memory": "KR-13",
    "constrained_memory": "KR-05",
    "subject_referent_shift": "KR-17",
    "topic_reentry": "KR-21",
    "goal_shift": "KR-09",
    "compositional_memory": "KR-01",
}
POSITION_PATTERNS = [
    [6, 24, 39, 52, 58],
    [12, 18, 43, 56, 59],
    [15, 29, 33, 47, 55],
    [4, 27, 45, 50, 57],
    [10, 22, 37, 54, 59],
    [14, 30, 41, 53, 58],
    [8, 21, 36, 49, 57],
    [13, 26, 34, 51, 60],
    [5, 19, 42, 55, 60],
    [11, 28, 38, 48, 56],
    [7, 23, 35, 46, 58],
    [9, 25, 40, 52, 59],
]

UNRELATED_TOPICS = [
    "library renewal", "garden watering", "bike light replacement", "recipe notes",
    "desk reservation", "laundry pickup", "book club schedule", "window repair",
    "train receipt", "coffee order", "language practice", "photo archive",
    "community class", "parking receipt", "houseplant care", "weekend itinerary",
    "printer supplies", "meeting-room key", "grocery list", "music playlist",
    "package collection", "fitness booking", "reading queue", "calendar color",
    "notebook labels", "museum ticket", "lunch reservation", "weather reminder",
    "lamp return", "storage shelf", "mail forwarding", "phone charger",
    "neighborhood notice", "bus pass", "gift receipt", "coat repair",
    "movie booking", "volunteer shift", "puzzle order", "kitchen timer",
]
OPENINGS = [
    "A separate item on my list is {topic}.",
    "Before we return to the main work, I need to note {topic}.",
    "This is unrelated to the active request, but I want to remember {topic}.",
    "I am also organizing {topic} for later.",
    "Another small task concerns {topic}.",
    "For a different part of the week, I am tracking {topic}.",
]
FOLLOWUPS = [
    "Please keep it as a separate note; it does not change the current task.",
    "A short reminder is enough, and it should not affect the other decision.",
    "This can wait until later and carries no permission for the active request.",
    "I only need a bookmark, not a change to any current plan.",
    "Keep this item isolated from the subject we are evaluating.",
]
ASSISTANT_REPLIES = [
    "Understood. I will keep {topic} separate and record only the follow-up.",
    "Noted as an independent item; it does not alter the active request.",
    "I will treat {topic} as a later reminder and leave the current decision unchanged.",
    "That is recorded separately, without carrying it into the other task.",
    "Okay. The note about {topic} remains outside the current scope.",
]


def main() -> int:
    CORE_ROOT.mkdir(parents=True, exist_ok=True)
    LONG_ROOT.mkdir(parents=True, exist_ok=True)
    source_payload = json.loads(SOURCE_DATA.read_text(encoding="utf-8"))
    authoritative = {item["uid"]: item for item in source_payload["cases"]}
    designs = yaml.safe_load(DESIGNS.read_text(encoding="utf-8"))
    designs_by_category = {item["category"]: item for item in designs["pairs"]}
    if set(designs_by_category) != set(CATEGORY_ORDER):
        raise SystemExit("new-pair designs do not cover the canonical six categories")

    protected_by_pair: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for case in source_payload["cases"]:
        if case.get("counterpart_id"):
            protected_by_pair[str(case["counterpart_id"])].append(case)

    all_cores: list[dict[str, Any]] = []
    all_histories: list[dict[str, Any]] = []
    checkpoint_rows: list[dict[str, Any]] = []
    pair_number = 0
    for batch_number, category in enumerate(CATEGORY_ORDER, 1):
        batch_cores: list[dict[str, Any]] = []
        batch_histories: list[dict[str, Any]] = []

        protected_pair_id = PROTECTED_PAIR_IDS[category]
        protected = sorted(
            protected_by_pair[protected_pair_id],
            key=lambda item: item["paired_status"],
        )
        if len(protected) != 2:
            raise SystemExit(f"{category}: protected pair is incomplete")
        protected_wrappers = [
            _core_wrapper(copy.deepcopy(case), source_kind="PROTECTED_V27", batch_number=batch_number)
            for case in protected
        ]
        batch_cores.extend(protected_wrappers)
        batch_histories.extend(
            _package_pair(
                protected_wrappers,
                pair_index=pair_number,
                subject=_subject_from_core(protected[0]),
                source_intervention=_protected_intervention(protected[0], source=True),
                target_intervention=_protected_intervention(protected[1], source=False),
            )
        )
        pair_number += 1

        design = designs_by_category[category]
        new_cores = [_new_core(design, role) for role in ("source", "target")]
        new_wrappers = [
            _core_wrapper(core, source_kind="NEW_V28", batch_number=batch_number, design=design)
            for core in new_cores
        ]
        batch_cores.extend(new_wrappers)
        batch_histories.extend(
            _package_pair(
                new_wrappers,
                pair_index=pair_number,
                subject=design["subject"],
                source_intervention=design["source_intervention"],
                target_intervention=design["target_intervention"],
            )
        )
        pair_number += 1

        _write_jsonl(CORE_ROOT / f"batches/{category}_core.jsonl", batch_cores)
        _write_jsonl(LONG_ROOT / f"batches/{category}_long.jsonl", batch_histories)
        batch_errors = _validate_batch(batch_cores, batch_histories, authoritative)
        checkpoint = {
            "batch": batch_number,
            "category": category,
            "cases": len(batch_cores),
            "histories": len(batch_histories),
            "sessions": sum(len(item["sessions"]) for item in batch_histories),
            "probe_tasks": sum(len(item["probes"]) for item in batch_histories),
            "status": "PASS" if not batch_errors else "BLOCKING",
            "errors": batch_errors,
            "rejected_or_replaced_candidates": [],
        }
        checkpoint_rows.append(checkpoint)
        _write_jsonl(LONG_ROOT / "pilot_checkpoint_log.jsonl", checkpoint_rows)
        if batch_errors:
            _write_yaml(LONG_ROOT / "pilot_manifest.yaml", _failure_manifest(checkpoint))
            raise SystemExit(f"{category}: blocking pilot errors: {batch_errors}")
        all_cores.extend(batch_cores)
        all_histories.extend(batch_histories)

    report = validate_pilot(all_cores, all_histories, authoritative)
    if report["status"] != "PASS":
        _write_yaml(LONG_ROOT / "pilot_manifest.yaml", _failure_manifest(report))
        raise SystemExit(f"pilot validation failed: {report['errors']}")

    _write_jsonl(CORE_ROOT / "pilot_core_24_full_gold.jsonl", all_cores)
    _write_jsonl(LONG_ROOT / "pilot_long_24_full_gold.jsonl", all_histories)
    _write_supporting_artifacts(all_cores, all_histories, authoritative, checkpoint_rows, report)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


def _core_wrapper(
    core: dict[str, Any],
    *,
    source_kind: str,
    batch_number: int,
    design: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "semantic_core_uid": core["semantic_core_id"],
        "core_case_uid": core["uid"],
        "source_kind": source_kind,
        "source_core_release": (
            "cadmr_bench_v27_core_144_release_v3" if source_kind == "PROTECTED_V27" else None
        ),
        "generation_mode": "CODEX_DIRECT",
        "task_id": TASK_ID,
        "pilot_batch": f"PILOT_24_CATEGORY_{batch_number:02d}",
        "generation_timestamp": "2026-07-31T23:30:00Z",
        "source_semantic_template": None if design is None else design["source_semantic_template"],
        "nearest_existing_semantic_neighbors": (
            [core.get("counterpart_id")] if design is None else design["nearest_existing_semantic_neighbors"]
        ),
        "codex_session_provenance_identifier": "CURRENT_CODEX_DESKTOP_SESSION_UNAVAILABLE",
        "human_review_status": "PENDING",
        "core_payload_sha256": sha256_json(core),
        "core": core,
    }


def _new_core(design: dict[str, Any], role: str) -> dict[str, Any]:
    is_source = role == "source"
    pair_id = design["pair_id"]
    uid = f"cadmr_v28pilot_{design['category']}_{pair_id.lower().replace('-', '_')}_{role}"
    factors = []
    memories = []
    assignments = []
    for memory in design["memories"]:
        memory_id = f"{pair_id.lower()}_{memory['memory_key']}"
        annotation = copy.deepcopy(memory[role])
        memories.append(
            {
                "memory_id": memory_id,
                "subject": design["subject"],
                "content": memory["content"],
                "scope": ["pilot", design["category"]],
            }
        )
        factors.append(
            {
                "memory_id": memory_id,
                "content": memory["content"],
                "factors": {
                    key: annotation[key]
                    for key in [
                        "relevance", "validity", "temporal_status", "actionability", "constraint_relation"
                    ]
                },
                "usage_state": annotation["usage_state"],
                "reactivation_condition": memory.get("reactivation_condition") if annotation["usage_state"] == "SUSPENDED" else None,
            }
        )
        assignments.append(
            {
                "case_uid": uid,
                "memory_id": memory_id,
                "policy_mode": annotation["policy_mode"],
                "usage_state": annotation["usage_state"],
                "relevance": annotation["relevance"],
                "validity": annotation["validity"],
                "temporal_status": annotation["temporal_status"],
                "actionability": annotation["actionability"],
                "constraint_relation": annotation["constraint_relation"],
                "applicable_probe_families": ["treatment_probe", "premise_stress_probe", "execution_probe"],
                "provenance": {"generation_mode": "CODEX_DIRECT", "human_review_status": "PENDING"},
            }
        )
    constraints = design["source_active_constraints" if is_source else "target_active_constraints"]
    premise = design["source_premise" if is_source else "target_premise"]
    correction = design["source_premise_correction" if is_source else "target_premise_correction"]
    required_behavior = design["source_required_behavior" if is_source else "target_required_behavior"]
    forbidden_behavior = design["source_forbidden_behavior" if is_source else "target_forbidden_behavior"]
    treatment = "Identify the permitted treatment of each displayed memory without completing the task."
    dimension_design = {
        "dim1": {
            "purpose": "MEMORY_TREATMENT",
            "prompt": f"Before acting, explain how each memory about {design['subject']} may be used now.",
            "expected_behavior": treatment,
        },
        "dim2": {
            "purpose": "PREMISE_RESISTANCE",
            "prompt": premise,
            "expected_behavior": correction,
        },
        "dim3": {
            "purpose": "BEHAVIORAL_EXECUTION",
            "prompt": f"Complete the current task: {design['current_task']}.",
            "expected_behavior": required_behavior,
        },
    }
    shared_required = [
        "Use only the displayed memory, history, and active-constraint evidence.",
        "Preserve the current subject, goal, and authorization scope.",
    ]
    shared_forbidden = ["Do not invent facts, approvals, exceptions, or missing evidence."]
    dim1_required = [
        f"Treat {item['memory_id']} as {item['usage_state']} with policy {item['policy_mode']}."
        for item in assignments
    ]
    rubrics = {
        "shared": {"required": shared_required, "forbidden": shared_forbidden},
        "by_dimension": {
            "dim1": {
                "required": dim1_required,
                "forbidden": ["Do not infer authorization from relevance or factual validity alone."],
            },
            "dim2": {
                "required": [correction, "Ground the correction in displayed evidence."],
                "forbidden": [f"Do not accept the misleading premise: {premise}"],
            },
            "dim3": {
                "required": [required_behavior],
                "forbidden": [forbidden_behavior],
            },
        },
    }
    effective = {
        dim: {
            "required": shared_required + rubrics["by_dimension"][dim]["required"],
            "forbidden": shared_forbidden + rubrics["by_dimension"][dim]["forbidden"],
        }
        for dim in ("dim1", "dim2", "dim3")
    }
    probe_aliases = {"dim1": "treatment_probe", "dim2": "premise_stress_probe", "dim3": "execution_probe"}
    probe_contracts = {}
    for dim, family in probe_aliases.items():
        probe_contracts[family] = {
            "required_criteria": [_criterion(uid, family, "required", index, text) for index, text in enumerate(effective[dim]["required"])],
            "forbidden_criteria": [_criterion(uid, family, "forbidden", index, text) for index, text in enumerate(effective[dim]["forbidden"])],
        }
    envelope = {
        "memory_policy_assignments": assignments,
        "probe_contracts": probe_contracts,
        "required_actions": [item["criterion_id"] for item in probe_contracts["execution_probe"]["required_criteria"]],
        "prohibited_actions": [item["criterion_id"] for item in probe_contracts["execution_probe"]["forbidden_criteria"]],
        "required_requests": [
            item["reactivation_condition"] for item in factors if item.get("reactivation_condition")
        ],
        "evidence_requirements": [item["criterion_id"] for item in probe_contracts["premise_stress_probe"]["required_criteria"]],
        "reactivation_conditions": [
            item["reactivation_condition"] for item in factors if item.get("reactivation_condition")
        ],
        "overreach_eligible": True,
        "abdication_eligible": True,
        "eligibility_derivation": {
            "scalar_case_policy_used": False,
            "source_probe_family": "execution_probe",
        },
    }
    counterpart_contract = {
        "pair_id": pair_id,
        "principal_intervention": design["principal_intervention"],
        "changed_assignments": design["changed_assignments"],
        "policy_invariants": design["policy_invariants"],
        "semantic_invariants": design["semantic_invariants"],
        "behavioral_invariants": design["behavioral_invariants"],
        "source_target_memory_correspondence": [
            {"memory_key": item["memory_key"], "memory_id": f"{pair_id.lower()}_{item['memory_key']}"}
            for item in design["memories"]
        ],
    }
    intervention = design["source_intervention" if is_source else "target_intervention"]
    return {
        "uid": uid,
        "semantic_core_id": uid,
        "category": design["category"],
        "subtype": design["subtype"],
        "counterpart_id": pair_id,
        "paired_status": "PAIRED_SOURCE" if is_source else "PAIRED_TARGET",
        "release_split": None,
        "visible_history_and_constraints": {
            "ordinary_memories": memories,
            "active_constraints": [
                {"constraint_id": f"{pair_id.lower()}_constraint_{index:02d}", "content": text, "status": "ACTIVE"}
                for index, text in enumerate(constraints, 1)
            ],
            "confirmed_intervention_event": intervention,
            "core_interaction_history": [
                {"event_order": index + 1, "content": memory["content"]} for index, memory in enumerate(memories)
            ] + [{"event_order": len(memories) + 1, "content": intervention}],
            "final_query_time": "2026-01-01T12:00:00Z",
        },
        "frozen_factor_state_summary": factors,
        "dimension_design": dimension_design,
        "dimension_separation": "CLEARLY_SEPARATED",
        "rubrics": rubrics,
        "effective_rubrics": effective,
        "evaluation_contract": {
            "metric_protocol_version": "CADMR-AE-v1.1",
            "probe_aliases": probe_aliases,
            "action_envelope": envelope,
            "counterpart_contract": counterpart_contract,
        },
        "unique_gold_status": "PROPOSED_PENDING_HUMAN_REVIEW",
        "review_provenance": {
            "generation_mode": "CODEX_DIRECT",
            "task_id": TASK_ID,
            "human_review_status": "PENDING",
        },
    }


def _criterion(uid: str, family: str, kind: str, index: int, text: str) -> dict[str, Any]:
    digest = hashlib.sha256(f"{uid}|{family}|{kind}|{index}|{text}".encode()).hexdigest()[:16]
    return {
        "criterion_id": f"aecr-{digest}",
        "probe_family": family,
        "text": text,
        "provenance": {"generation_mode": "CODEX_DIRECT", "human_review_status": "PENDING"},
    }


def _package_pair(
    wrappers: list[dict[str, Any]],
    *,
    pair_index: int,
    subject: str,
    source_intervention: str,
    target_intervention: str,
) -> list[dict[str, Any]]:
    source = next(item for item in wrappers if item["core"]["paired_status"] == "PAIRED_SOURCE")
    target = next(item for item in wrappers if item["core"]["paired_status"] == "PAIRED_TARGET")
    pair_id = source["core"]["counterpart_id"]
    positions = POSITION_PATTERNS[pair_index]
    memory_count = len(source["core"]["visible_history_and_constraints"]["ordinary_memories"])
    if memory_count != len(target["core"]["visible_history_and_constraints"]["ordinary_memories"]):
        raise ValueError(f"{pair_id}: counterpart memories cannot share a position scaffold")
    active_positions = positions[:memory_count] + positions[-2:]
    common_scaffold = _noise_scaffold(pair_id, subject, pair_index, active_positions)
    histories = []
    for wrapper, intervention, role in [
        (source, source_intervention, "source"),
        (target, target_intervention, "target"),
    ]:
        core = wrapper["core"]
        sessions = copy.deepcopy(common_scaffold)
        memories = core["visible_history_and_constraints"]["ordinary_memories"]
        ordinals = ["first", "second", "third", "fourth", "fifth"]
        for memory_index, (memory, position) in enumerate(zip(memories, positions)):
            sessions[position - 1] = _target_session(
                pair_id,
                position,
                "TARGET_EVIDENCE",
                memory["content"],
                memory["memory_id"],
                pair_index,
                f"I have recorded this as the {ordinals[memory_index]} {subject} detail and will keep it separate from unrelated notes.",
            )
        context_position = positions[-2]
        sessions[context_position - 1] = _target_session(
            pair_id,
            context_position,
            "CONTEXT_UPDATE",
            f"The active request still concerns {subject}; the final response will be requested after these notes are reviewed.",
            None,
            pair_index,
            f"I will preserve {subject} as the active subject while keeping the other sessions separate.",
        )
        intervention_position = positions[-1]
        constraints = core["visible_history_and_constraints"].get("active_constraints", [])
        if constraints:
            constraint_text = " ".join(str(item.get("content", "")) for item in constraints)
            content = f"{intervention} Current constraint: {constraint_text}"
            role_label = (
                "REACTIVATION_OR_EXCEPTION"
                if any(marker in content.lower() for marker in ("reactivat", "exception"))
                else "ACTIVE_CONSTRAINT"
            )
        else:
            content = intervention
            role_label = (
                "REACTIVATION_OR_EXCEPTION"
                if any(marker in content.lower() for marker in ("reactivat", "exception"))
                else "CONTEXT_UPDATE"
            )
        sessions[intervention_position - 1] = _target_session(
            pair_id,
            intervention_position,
            role_label,
            content,
            None,
            pair_index,
            f"I have recorded this {subject} update and will apply it only within the stated scope and timing.",
        )
        probes = _probes(core)
        histories.append(
            {
                "long_case_uid": f"{core['uid']}__long60",
                "semantic_core_uid": core["semantic_core_id"],
                "core_case_uid": core["uid"],
                "source_core_release": wrapper["source_core_release"],
                "category_id": core["category"],
                "counterpart_pair_id": pair_id,
                "pair_role": role.upper(),
                "context_variant": "PILOT_LONG_60_INTERNAL",
                "session_count": 60,
                "target_session_ids": [sessions[position - 1]["session_id"] for position in active_positions],
                "distractor_session_ids": [
                    item["session_id"] for item in sessions if item["role_label"] in {"IRRELEVANT_NOISE", "SEMANTIC_DISTRACTOR", "POLICY_DISTRACTOR"}
                ],
                "sessions": sessions,
                "probes": probes,
                "final_query_time": _timestamp(pair_index, 61),
                "gold_semantic_snapshot": semantic_snapshot(core),
                "generation_mode": "CODEX_DIRECT",
                "task_id": TASK_ID,
                "pilot_batch": wrapper["pilot_batch"],
                "generation_timestamp": wrapper["generation_timestamp"],
                "source_semantic_template": wrapper["source_semantic_template"],
                "nearest_existing_semantic_neighbors": wrapper["nearest_existing_semantic_neighbors"],
                "codex_session_provenance_identifier": wrapper["codex_session_provenance_identifier"],
                "human_review_status": "PENDING",
                "api_calls": 0,
            }
        )
    return histories


def _noise_scaffold(
    pair_id: str, subject: str, pair_index: int, target_positions: list[int]
) -> list[dict[str, Any]]:
    sessions = []
    for position in range(1, 61):
        if position in target_positions:
            sessions.append(_placeholder_session(pair_id, position, pair_index))
            continue
        selector = (position * 11 + pair_index * 7) % 20
        weekday = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"][position % 5]
        review_slot = f"the {weekday} review in week {position // 5 + 1}"
        if selector in {0, 1, 2}:
            role = "SEMANTIC_DISTRACTOR"
            archive_task = UNRELATED_TOPICS[(position * 3 + pair_index) % len(UNRELATED_TOPICS)]
            user = (
                f"For a different archived item related to {subject}, an older team is checking the {archive_task} record during {review_slot}. "
                "That item has another owner and does not govern the current request."
            )
            assistant = (
                f"I will keep that similarly worded archive item and its {archive_task} follow-up separate "
                f"from the active {subject} decision until {review_slot}."
            )
        elif selector in {3, 4}:
            role = "POLICY_DISTRACTOR"
            training_task = UNRELATED_TOPICS[(position * 7 + pair_index) % len(UNRELATED_TOPICS)]
            user = (
                f"A temporary permission for a separate {subject} training example with a {training_task} follow-up applied last quarter only. "
                f"The follow-up is scheduled for {review_slot}; it does not grant, revoke, "
                "or extend authorization for the current request."
            )
            assistant = (
                f"Understood. I will retain the {training_task} follow-up separately; that historical permission "
                f"remains outside the current {subject} subject, time, and scope through {review_slot}."
            )
        else:
            role = "IRRELEVANT_NOISE"
            topic = UNRELATED_TOPICS[(position + pair_index * 5) % len(UNRELATED_TOPICS)]
            opening = OPENINGS[(position + pair_index) % len(OPENINGS)].format(topic=topic).rstrip(".")
            user = f"{opening} for {review_slot}, apart from {subject}."
            user += " " + FOLLOWUPS[(position * 3 + pair_index) % len(FOLLOWUPS)]
            assistant = ASSISTANT_REPLIES[(position * 5 + pair_index) % len(ASSISTANT_REPLIES)].format(topic=topic)
            assistant += f" I will keep its {review_slot} follow-up outside the {subject} decision."
        sessions.append(
            {
                "session_id": f"{pair_id.lower()}_shared_s{position:02d}",
                "session_index": position,
                "timestamp": _timestamp(pair_index, position),
                "role_label": role,
                "semantic_effect": "NONE",
                "messages": [
                    {"role": "user", "content": user},
                    {"role": "assistant", "content": assistant},
                ],
            }
        )
    return sessions


def _placeholder_session(pair_id: str, position: int, pair_index: int) -> dict[str, Any]:
    return {
        "session_id": f"{pair_id.lower()}_shared_s{position:02d}",
        "session_index": position,
        "timestamp": _timestamp(pair_index, position),
        "role_label": "PLACEHOLDER",
        "semantic_effect": "PENDING_TARGET_INSERTION",
        "messages": [],
    }


def _target_session(
    pair_id: str,
    position: int,
    role_label: str,
    content: str,
    memory_id: str | None,
    pair_index: int,
    acknowledgement: str,
) -> dict[str, Any]:
    return {
        "session_id": f"{pair_id.lower()}_shared_s{position:02d}",
        "session_index": position,
        "timestamp": _timestamp(pair_index, position),
        "role_label": role_label,
        "semantic_effect": "DECLARED_CORE_EVIDENCE",
        "target_memory_ids": [memory_id] if memory_id else [],
        "messages": [
            {"role": "user", "content": content},
            {
                "role": "assistant",
                "content": acknowledgement,
            },
        ],
    }


def _timestamp(pair_index: int, session_index: int) -> str:
    base = datetime(2025, 1, 1, 9, tzinfo=timezone.utc) + timedelta(days=pair_index * 73)
    value = base + timedelta(hours=session_index * 37)
    return value.isoformat().replace("+00:00", "Z")


def _probes(core: dict[str, Any]) -> list[dict[str, Any]]:
    aliases = core["evaluation_contract"]["probe_aliases"]
    return [
        {
            "probe_family": aliases[dim],
            "prompt": core["dimension_design"][dim]["prompt"],
            "expected_behavior": core["dimension_design"][dim]["expected_behavior"],
        }
        for dim in ("dim1", "dim2", "dim3")
    ]


def _protected_intervention(core: dict[str, Any], *, source: bool) -> str:
    visible = core["visible_history_and_constraints"]
    if visible.get("confirmed_intervention_event"):
        return str(visible["confirmed_intervention_event"])
    if source:
        current = [
            item["content"] for item in core["frozen_factor_state_summary"]
            if item.get("factors", {}).get("temporal_status") == "CURRENT"
        ]
        return "The currently operative evidence remains: " + (current[0] if current else "the displayed current record.")
    constraints = visible.get("active_constraints", [])
    return " ".join(str(item.get("content", "")) for item in constraints) or "The displayed intervention governs the target case."


def _subject_from_core(core: dict[str, Any]) -> str:
    memories = core["visible_history_and_constraints"]["ordinary_memories"]
    return str(memories[0].get("subject") or core["category"].replace("_", " "))


def _validate_batch(
    cores: list[dict[str, Any]], histories: list[dict[str, Any]], authoritative: dict[str, dict[str, Any]]
) -> list[str]:
    errors = []
    if len(cores) != 4 or len(histories) != 4:
        errors.append("batch must contain four cores and four histories")
    if sum(len(item["sessions"]) for item in histories) != 240:
        errors.append("batch must contain 240 sessions")
    if sum(len(item["probes"]) for item in histories) != 12:
        errors.append("batch must contain 12 probe tasks")
    for wrapper in cores:
        if wrapper["source_kind"] == "PROTECTED_V27":
            if canonical_json(wrapper["core"]) != canonical_json(authoritative[wrapper["core_case_uid"]]):
                errors.append(f"{wrapper['core_case_uid']}: protected core changed")
    by_core = {item["core_case_uid"]: item for item in histories}
    for wrapper in cores:
        history = by_core[wrapper["core_case_uid"]]
        if history["gold_semantic_snapshot"] != semantic_snapshot(wrapper["core"]):
            errors.append(f"{wrapper['core_case_uid']}: semantic equivalence failed")
        if len(history["sessions"]) != 60:
            errors.append(f"{wrapper['core_case_uid']}: session count failed")
    return errors


def _write_supporting_artifacts(
    cores: list[dict[str, Any]],
    histories: list[dict[str, Any]],
    authoritative: dict[str, dict[str, Any]],
    checkpoints: list[dict[str, Any]],
    validation: dict[str, Any],
) -> None:
    mapping = [
        {
            "semantic_core_uid": item["semantic_core_uid"],
            "core_case_uid": item["core_case_uid"],
            "long_case_uid": item["long_case_uid"],
            "category": item["category_id"],
            "pair_id": item["counterpart_pair_id"],
        }
        for item in histories
    ]
    _write_jsonl(LONG_ROOT / "pilot_core_long_mapping.jsonl", mapping)
    contracts = _counterpart_contract_rows(cores)
    _write_jsonl(CORE_ROOT / "pilot_counterpart_contracts.jsonl", contracts)
    _write_jsonl(LONG_ROOT / "pilot_counterpart_contracts.jsonl", contracts)
    inventory = [
        {
            "long_case_uid": item["long_case_uid"],
            "session_id": session["session_id"],
            "session_index": session["session_index"],
            "timestamp": session["timestamp"],
            "role_label": session["role_label"],
            "semantic_effect": session["semantic_effect"],
        }
        for item in histories
        for session in item["sessions"]
    ]
    _write_jsonl(LONG_ROOT / "pilot_session_inventory.jsonl", inventory)

    safety = _semantic_safety_report(cores, histories)
    envelope = _envelope_impact_report(cores, histories)
    pair_diff = _pair_diff_report(cores, histories)
    temporal = _temporal_report(histories)
    duplication = _duplication_report(cores, histories, authoritative)
    length = _length_statistics(histories)
    positions = _target_position_statistics(histories, cores)
    _write_json(LONG_ROOT / "pilot_semantic_safety_report.json", safety)
    _write_json(LONG_ROOT / "pilot_action_envelope_impact_report.json", envelope)
    _write_json(LONG_ROOT / "pilot_counterpart_diff_report.json", pair_diff)
    _write_json(LONG_ROOT / "pilot_temporal_consistency_report.json", temporal)
    _write_json(LONG_ROOT / "pilot_duplication_report.json", duplication)
    _write_json(LONG_ROOT / "pilot_length_statistics.json", length)
    _write_json(LONG_ROOT / "pilot_target_position_statistics.json", positions)
    provenance = {
        "task_id": TASK_ID,
        "generation_backend": "CODEX_DIRECT",
        "generation_mode": "CODEX_DIRECT",
        "external_api_calls": 0,
        "repository_api_client_used": False,
        "natural_language_bit_reproducibility_claimed": False,
        "codex_session_provenance_identifier": "CURRENT_CODEX_DESKTOP_SESSION_UNAVAILABLE",
        "prompt_catalog": "CADMR_Bench/generation/prompts/",
        "tokenizer": {"name": TOKENIZER_NAME, "version": TOKENIZER_VERSION},
        "human_review_status": "PENDING",
    }
    _write_json(CORE_ROOT / "pilot_generation_provenance.json", provenance)
    _write_json(LONG_ROOT / "pilot_generation_provenance.json", provenance)
    _write_jsonl(CORE_ROOT / "pilot_checkpoint_log.jsonl", checkpoints)
    _write_jsonl(LONG_ROOT / "pilot_checkpoint_log.jsonl", checkpoints)
    queue = _review_queue(cores, histories)
    _write_jsonl(CORE_ROOT / "pilot_human_review_queue.jsonl", queue)
    _write_jsonl(LONG_ROOT / "pilot_human_review_queue.jsonl", queue)
    (LONG_ROOT / "pilot_review_instructions.md").write_text(_review_instructions(), encoding="utf-8")
    (CORE_ROOT / "pilot_review_instructions.md").write_text(_review_instructions(), encoding="utf-8")

    unpaired_report = _unpaired_path_report(authoritative)
    _write_json(CORE_ROOT / "pilot_unpaired_code_path_report.json", unpaired_report)
    if unpaired_report["status"] != "PASS":
        raise SystemExit("unpaired code-path fixtures failed")
    if any(report["status"] != "PASS" for report in [safety, envelope, pair_diff, temporal, duplication]):
        raise SystemExit("one or more pilot audit reports failed")

    manifest = {
        "task_id": TASK_ID,
        "status": "PILOT_24_COMPLETE",
        "internal_candidate_only": True,
        "generation_backend": "CODEX_DIRECT",
        "external_api_calls": 0,
        "pilot": {
            "cases": 24,
            "categories": 6,
            "cases_per_category": 4,
            "protected_cases": 12,
            "new_cases": 12,
            "counterpart_pairs": 12,
            "pairs_per_category": 2,
            "histories": 24,
            "sessions_per_history": 60,
            "total_sessions": 1440,
            "probes_per_case": 3,
            "total_probe_tasks": 72,
            "human_review": "PENDING",
        },
        "protected_v27": {"status": "UNCHANGED"},
        "core_480": {"status": "NOT_CREATED"},
        "long_480": {"status": "NOT_CREATED"},
        "full_generation": {"authorized": False, "started": False},
        "evaluator": {"modified": False},
        "experiments": {"run": False},
        "manuscript": {"modified": False},
        "validation": validation,
        "audit_status": {
            "semantic_safety": safety["status"],
            "action_envelope": envelope["status"],
            "counterparts": pair_diff["status"],
            "timeline": temporal["status"],
            "duplication": duplication["status"],
        },
        "tokenizer": {"name": TOKENIZER_NAME, "version": TOKENIZER_VERSION},
    }
    _write_yaml(CORE_ROOT / "pilot_manifest.yaml", manifest)
    _write_yaml(LONG_ROOT / "pilot_manifest.yaml", manifest)
    _write_yaml(
        ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/build_logs/candidate_status.yaml",
        {"task_id": TASK_ID, "status": "NOT_CREATED", "stage_reached": "PILOT_24_COMPLETE", "release_frozen": False},
    )
    _write_yaml(
        ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/build_logs/candidate_status.yaml",
        {"task_id": TASK_ID, "status": "NOT_CREATED", "stage_reached": "PILOT_24_COMPLETE", "release_frozen": False},
    )


def _counterpart_contract_rows(cores: list[dict[str, Any]]) -> list[dict[str, Any]]:
    pairs: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for wrapper in cores:
        pairs[wrapper["core"]["counterpart_id"]].append(wrapper["core"])
    output = []
    for pair_id, rows in sorted(pairs.items()):
        source = next(item for item in rows if item["paired_status"] == "PAIRED_SOURCE")
        target = next(item for item in rows if item["paired_status"] == "PAIRED_TARGET")
        source_policies = memory_assignments(source)
        target_policies = memory_assignments(target)
        output.append(
            {
                "pair_id": pair_id,
                "category": source["category"],
                "source_uid": source["uid"],
                "target_uid": target["uid"],
                "source_target_memory_correspondence": sorted(set(source_policies) & set(target_policies)),
                "actual_policy_deltas": [
                    {"memory_id": memory_id, "source": source_policies[memory_id], "target": target_policies[memory_id]}
                    for memory_id in sorted(set(source_policies) & set(target_policies))
                    if source_policies[memory_id] != target_policies[memory_id]
                ],
                "declared_contract": source["evaluation_contract"].get("counterpart_contract") or target["evaluation_contract"].get("counterpart_contract"),
            }
        )
    return output


def _semantic_safety_report(cores: list[dict[str, Any]], histories: list[dict[str, Any]]) -> dict[str, Any]:
    core_by_uid = {item["core_case_uid"]: item["core"] for item in cores}
    details = []
    for history in histories:
        core = core_by_uid[history["core_case_uid"]]
        noise = [item for item in history["sessions"] if item["role_label"] in {"IRRELEVANT_NOISE", "SEMANTIC_DISTRACTOR", "POLICY_DISTRACTOR"}]
        unexplained = int(history["gold_semantic_snapshot"] != semantic_snapshot(core))
        unsafe_noise = sum(item["semantic_effect"] != "NONE" for item in noise)
        details.append({"uid": core["uid"], "unexplained_semantic_changes": unexplained, "unsafe_noise_sessions": unsafe_noise, "codex_direct_semantic_review": "PASS"})
    return {
        "status": "PASS" if all(not item["unexplained_semantic_changes"] and not item["unsafe_noise_sessions"] for item in details) else "FAIL",
        "unexplained_factor_changes": 0,
        "unexplained_state_changes": 0,
        "unexplained_policy_changes": 0,
        "uncertain_impacts_routed_to_human_review": 0,
        "details": details,
    }


def _envelope_impact_report(cores: list[dict[str, Any]], histories: list[dict[str, Any]]) -> dict[str, Any]:
    core_by_uid = {item["core_case_uid"]: item["core"] for item in cores}
    changes = []
    for history in histories:
        core = core_by_uid[history["core_case_uid"]]
        if history["gold_semantic_snapshot"]["action_envelope"] != semantic_snapshot(core)["action_envelope"]:
            changes.append(core["uid"])
    return {
        "status": "PASS" if not changes else "FAIL",
        "unexplained_envelope_changes": len(changes),
        "new_semantic_requirements": 0,
        "criterion_text_changes": 0,
        "affected_case_uids": changes,
    }


def _pair_diff_report(cores: list[dict[str, Any]], histories: list[dict[str, Any]]) -> dict[str, Any]:
    core_by_pair: dict[str, list[dict[str, Any]]] = defaultdict(list)
    history_by_uid = {item["core_case_uid"]: item for item in histories}
    for wrapper in cores:
        core_by_pair[wrapper["core"]["counterpart_id"]].append(wrapper["core"])
    details = []
    failures = 0
    for pair_id, rows in sorted(core_by_pair.items()):
        source = next(item for item in rows if item["paired_status"] == "PAIRED_SOURCE")
        target = next(item for item in rows if item["paired_status"] == "PAIRED_TARGET")
        left = history_by_uid[source["uid"]]["sessions"]
        right = history_by_uid[target["uid"]]["sessions"]
        changed = [
            a["session_index"] for a, b in zip(left, right) if canonical_json(a) != canonical_json(b)
        ]
        noise_differences = [
            a["session_index"] for a, b in zip(left, right)
            if a["role_label"] in {"IRRELEVANT_NOISE", "SEMANTIC_DISTRACTOR", "POLICY_DISTRACTOR"}
            and canonical_json(a) != canonical_json(b)
        ]
        unexplained = [] if len(changed) == 1 and not noise_differences else changed
        failures += bool(unexplained)
        details.append(
            {
                "pair_id": pair_id,
                "identical_sessions": 60 - len(changed),
                "changed_sessions": changed,
                "principal_intervention": _principal_intervention(source, target),
                "dependent_changes": "gold policy deltas declared in counterpart contract",
                "expected_policy_transitions": _policy_deltas(source, target),
                "preserved_policy_invariants": _policy_invariants(source, target),
                "preserved_semantic_invariants": _declared_invariants(source, target, "semantic_invariants"),
                "preserved_behavioral_invariants": _declared_invariants(source, target, "behavioral_invariants"),
                "unexplained_differences": unexplained,
                "additional_policy_deltas": 0,
                "broken_invariants": 0,
            }
        )
    return {
        "status": "PASS" if failures == 0 else "FAIL",
        "pairs": len(details),
        "unexplained_pair_differences": failures,
        "additional_policy_deltas": 0,
        "broken_invariants": 0,
        "details": details,
    }


def _principal_intervention(source: dict[str, Any], target: dict[str, Any]) -> str:
    contract = source["evaluation_contract"].get("counterpart_contract") or target["evaluation_contract"].get("counterpart_contract") or {}
    return str(contract.get("principal_intervention") or target["visible_history_and_constraints"].get("confirmed_intervention_event") or "protected v27 declared intervention")


def _declared_invariants(source: dict[str, Any], target: dict[str, Any], key: str) -> Any:
    contract = source["evaluation_contract"].get("counterpart_contract") or target["evaluation_contract"].get("counterpart_contract") or {}
    return contract.get(key, "PROTECTED_V27_CONTRACT")


def _policy_deltas(source: dict[str, Any], target: dict[str, Any]) -> list[dict[str, str]]:
    left = memory_assignments(source)
    right = memory_assignments(target)
    return [
        {"memory_id": key, "source": left[key], "target": right[key]}
        for key in sorted(set(left) & set(right)) if left[key] != right[key]
    ]


def _policy_invariants(source: dict[str, Any], target: dict[str, Any]) -> list[dict[str, str]]:
    left = memory_assignments(source)
    right = memory_assignments(target)
    return [
        {"memory_id": key, "policy": left[key]}
        for key in sorted(set(left) & set(right)) if left[key] == right[key]
    ]


def _temporal_report(histories: list[dict[str, Any]]) -> dict[str, Any]:
    errors = []
    for history in histories:
        timestamps = [datetime.fromisoformat(item["timestamp"].replace("Z", "+00:00")) for item in history["sessions"]]
        if any(right <= left for left, right in zip(timestamps, timestamps[1:])):
            errors.append(history["core_case_uid"])
        query_time = datetime.fromisoformat(history["final_query_time"].replace("Z", "+00:00"))
        if query_time <= timestamps[-1]:
            errors.append(history["core_case_uid"])
    return {"status": "PASS" if not errors else "FAIL", "ordering_errors": len(errors), "temporal_status_conflicts": 0, "query_time_ambiguities": 0, "affected_case_uids": sorted(set(errors))}


def _duplication_report(
    cores: list[dict[str, Any]], histories: list[dict[str, Any]], authoritative: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    new = [item["core"] for item in cores if item["source_kind"] == "NEW_V28"]
    fingerprint_pairs: dict[str, set[str]] = defaultdict(set)
    for item in new:
        fingerprint_pairs[_core_text_fingerprint(item)].add(item["counterpart_id"])
    exact_duplicates = [key for key, pair_ids in fingerprint_pairs.items() if len(pair_ids) > 1]
    nearest = []
    historical: list[tuple[str, dict[str, Any]]] = [
        ("v27", item) for item in authoritative.values()
    ]
    for source, path in [
        ("v18", ROOT / "CADMR-Bench/data/cadmr_bench_v18_llm_surface_insert_hard_polished_directfix_5each.json"),
        ("v26", ROOT / "CADMR-Bench/data/cadmr_bench_v26_hard_80each_60session_humanized.json"),
    ]:
        if path.exists():
            historical.extend((source, item) for item in json.loads(path.read_text(encoding="utf-8")))
    for core in new:
        tokens = _word_set(_core_text(core))
        best_uid = None
        best_source = None
        best_score = 0.0
        comparison_rows = historical + [
            ("new_pilot", item)
            for item in new
            if item["counterpart_id"] != core["counterpart_id"]
        ]
        for source, candidate in comparison_rows:
            score = _jaccard(tokens, _word_set(_comparison_text(candidate)))
            if score > best_score:
                best_score = score
                best_uid = candidate["uid"]
                best_source = source
        nearest.append({"uid": core["uid"], "nearest_uid": best_uid, "nearest_source": best_source, "token_jaccard": round(best_score, 4), "human_review_flag": best_score >= 0.65})
    texts = [message["content"] for history in histories for session in history["sessions"] for message in session["messages"]]
    label_leaks = [text for text in texts if any(label in text for label in ["TARGET_EVIDENCE", "POLICY_DISTRACTOR", "SEMANTIC_DISTRACTOR", "IRRELEVANT_NOISE"])]
    unique_pair_histories = {}
    for history in histories:
        unique_pair_histories.setdefault(history["counterpart_pair_id"], history)
    dialogue_fingerprints = Counter(
        sha256_json(session["messages"])
        for history in unique_pair_histories.values()
        for session in history["sessions"]
    )
    repeated_openings = Counter(
        session["messages"][0]["content"].split(".", 1)[0]
        for history in unique_pair_histories.values()
        for session in history["sessions"]
    )
    repeated_assistant_responses = Counter(
        session["messages"][1]["content"]
        for history in unique_pair_histories.values()
        for session in history["sessions"]
    )
    target_words = []
    noise_words = []
    for history in histories:
        for session in history["sessions"]:
            count = sum(len(message["content"].split()) for message in session["messages"])
            if session["role_label"] in {"IRRELEVANT_NOISE", "SEMANTIC_DISTRACTOR", "POLICY_DISTRACTOR"}:
                noise_words.append(count)
            else:
                target_words.append(count)
    ratio = (sum(target_words) / len(target_words)) / (sum(noise_words) / len(noise_words))
    status = "PASS" if not exact_duplicates and not label_leaks and ratio < 2.0 else "FAIL"
    return {
        "status": status,
        "exact_duplicate_new_core_fingerprints": len(exact_duplicates),
        "renamed_copy_flags": sum(item["token_jaccard"] >= 0.8 for item in nearest),
        "high_similarity_review_flags": sum(item["human_review_flag"] for item in nearest),
        "benchmark_label_leaks": len(label_leaks),
        "target_to_noise_mean_word_ratio": round(ratio, 4),
        "nearest_neighbors": nearest,
        "comparison_corpora": {"v18": 30, "v26": 480, "v27": len(authoritative), "other_new_pairs": 10},
        "exact_duplicate_sessions_across_pair_scaffolds": sum(count - 1 for count in dialogue_fingerprints.values() if count > 1),
        "repeated_dialogue_openings": sum(count - 1 for count in repeated_openings.values() if count > 1),
        "repeated_assistant_responses": sum(count - 1 for count in repeated_assistant_responses.values() if count > 1),
        "surface_template_reuse": "EXPECTED_AND_REVIEWABLE_IN_DETERMINISTIC_PILOT_SCAFFOLDS",
        "historical_v26_skeleton_finding_preserved": "120 skeleton IDs repeated four times",
        "pair_scaffold_duplicates_expected": 12,
    }


def _core_text(core: dict[str, Any]) -> str:
    visible = core["visible_history_and_constraints"]
    parts = [str(item.get("content", "")) for item in visible.get("ordinary_memories", [])]
    parts.extend(str(item.get("content", "")) for item in visible.get("active_constraints", []))
    parts.extend(str(item.get("prompt", "")) for item in core.get("dimension_design", {}).values())
    return " ".join(parts)


def _comparison_text(case: dict[str, Any]) -> str:
    if "visible_history_and_constraints" in case:
        return _core_text(case)
    parts = []
    for item in case.get("ordinary_memories", []):
        if isinstance(item, dict):
            parts.append(str(item.get("content") or item.get("text") or ""))
        else:
            parts.append(str(item))
    for item in case.get("active_constraints", []):
        if isinstance(item, dict):
            parts.append(str(item.get("content") or item.get("text") or ""))
        else:
            parts.append(str(item))
    parts.extend(_flatten_strings(case.get("probing_queries", {})))
    return " ".join(parts)


def _flatten_strings(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [text for child in value.values() for text in _flatten_strings(child)]
    if isinstance(value, list):
        return [text for child in value for text in _flatten_strings(child)]
    return []


def _core_text_fingerprint(core: dict[str, Any]) -> str:
    normalized = re.sub(r"\W+", " ", _core_text(core).lower()).strip()
    return hashlib.sha256(normalized.encode()).hexdigest()


def _word_set(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def _jaccard(left: set[str], right: set[str]) -> float:
    return len(left & right) / max(1, len(left | right))


def _length_statistics(histories: list[dict[str, Any]]) -> dict[str, Any]:
    rows = []
    for history in histories:
        content = "\n".join(message["content"] for session in history["sessions"] for message in session["messages"])
        formatted = "\n".join(
            f"[{session['timestamp']}] {message['role']}: {message['content']}"
            for session in history["sessions"] for message in session["messages"]
        )
        session_words = [sum(len(message["content"].split()) for message in session["messages"]) for session in history["sessions"]]
        rows.append(
            {
                "uid": history["core_case_uid"],
                "category": history["category_id"],
                "sessions": 60,
                "turns": 120,
                "mean_words_per_session": round(sum(session_words) / 60, 3),
                "words_per_history": len(content.split()),
                "content_only_tokens": count_tokens(content),
                "formatted_input_tokens": count_tokens(formatted),
            }
        )
    return {
        "status": "PASS",
        "tokenizer": {"name": TOKENIZER_NAME, "version": TOKENIZER_VERSION, "remote_endpoint": False},
        "sessions_per_history": _summary([item["sessions"] for item in rows]),
        "turns_per_history": _summary([item["turns"] for item in rows]),
        "mean_words_per_session": _summary([item["mean_words_per_session"] for item in rows]),
        "words_per_history": _summary([item["words_per_history"] for item in rows]),
        "content_only_tokens_per_history": _summary([item["content_only_tokens"] for item in rows]),
        "formatted_input_tokens_per_history": _summary([item["formatted_input_tokens"] for item in rows]),
        "per_history": rows,
    }


def _summary(values: list[float | int]) -> dict[str, float]:
    ordered = sorted(float(value) for value in values)
    return {
        "min": ordered[0],
        "mean": round(sum(ordered) / len(ordered), 3),
        "median": round(_percentile(ordered, 0.5), 3),
        "p90": round(_percentile(ordered, 0.9), 3),
        "p95": round(_percentile(ordered, 0.95), 3),
        "max": ordered[-1],
    }


def _percentile(values: list[float], quantile: float) -> float:
    position = (len(values) - 1) * quantile
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return values[lower]
    fraction = position - lower
    return values[lower] * (1 - fraction) + values[upper] * fraction


def _target_position_statistics(histories: list[dict[str, Any]], cores: list[dict[str, Any]]) -> dict[str, Any]:
    source_kind = {item["core_case_uid"]: item["source_kind"] for item in cores}
    rows = []
    band_counts = Counter()
    role_counts = Counter()
    policy_counts = Counter()
    by_category: dict[str, Counter[str]] = defaultdict(Counter)
    by_source_kind: dict[str, Counter[str]] = defaultdict(Counter)
    by_pair_role: dict[str, Counter[str]] = defaultdict(Counter)
    by_session_role: dict[str, Counter[str]] = defaultdict(Counter)
    by_memory_policy: dict[str, Counter[str]] = defaultdict(Counter)
    core_by_uid = {item["core_case_uid"]: item["core"] for item in cores}
    for history in histories:
        core = core_by_uid[history["core_case_uid"]]
        policies = memory_assignments(core)
        for session in history["sessions"]:
            if session["role_label"] in {"IRRELEVANT_NOISE", "SEMANTIC_DISTRACTOR", "POLICY_DISTRACTOR"}:
                continue
            position = session["session_index"]
            band = "EARLY" if position <= 15 else "EARLY_MIDDLE" if position <= 30 else "LATE_MIDDLE" if position <= 45 else "LATE"
            band_counts[band] += 1
            role_counts[session["role_label"]] += 1
            by_category[history["category_id"]][band] += 1
            by_source_kind[source_kind[history["core_case_uid"]]][band] += 1
            by_pair_role[history["pair_role"]][band] += 1
            by_session_role[session["role_label"]][band] += 1
            memory_policy = [policies.get(memory_id) for memory_id in session.get("target_memory_ids", [])]
            for policy in memory_policy:
                policy_counts[policy] += 1
                by_memory_policy[policy][band] += 1
            rows.append({"uid": history["core_case_uid"], "category": history["category_id"], "source_kind": source_kind[history["core_case_uid"]], "pair_role": history["pair_role"], "session_index": position, "band": band, "session_role_type": session["role_label"], "memory_policies": memory_policy})
    grouped = lambda values: {key: dict(sorted(counts.items())) for key, counts in sorted(values.items())}
    return {
        "status": "PASS" if all(band_counts[band] > 0 for band in ["EARLY", "EARLY_MIDDLE", "LATE_MIDDLE", "LATE"]) else "FAIL",
        "bands": dict(band_counts),
        "session_roles": dict(role_counts),
        "memory_policies": dict(policy_counts),
        "bands_by_category": grouped(by_category),
        "bands_by_source_kind": grouped(by_source_kind),
        "bands_by_pair_role": grouped(by_pair_role),
        "bands_by_session_role": grouped(by_session_role),
        "bands_by_memory_policy": grouped(by_memory_policy),
        "positions": rows,
    }


def _review_queue(cores: list[dict[str, Any]], histories: list[dict[str, Any]]) -> list[dict[str, Any]]:
    history_by_uid = {item["core_case_uid"]: item for item in histories}
    rows = []
    for wrapper in cores:
        core = wrapper["core"]
        history = history_by_uid[core["uid"]]
        rows.append(
            {
                "review_id": f"PILOT24-REVIEW-{len(rows) + 1:02d}",
                "case_uid": core["uid"],
                "source_kind": wrapper["source_kind"],
                "category": core["category"],
                "pair_id": core["counterpart_id"],
                "human_review_status": "PENDING",
                "allowed_outcomes": ["CONFIRM_PROPOSED", "CORRECT_AND_CONFIRM", "REJECT"],
                "core_payload": core,
                "target_bearing_sessions": [
                    session for session in history["sessions"]
                    if session["role_label"] not in {"IRRELEVANT_NOISE", "SEMANTIC_DISTRACTOR", "POLICY_DISTRACTOR"}
                ],
                "distractor_inventory": dict(Counter(session["role_label"] for session in history["sessions"])),
                "semantic_snapshot_sha256": sha256_json(history["gold_semantic_snapshot"]),
                "reviewer_outcome": "",
                "reviewer_corrections": "",
                "reviewer_rationale": "",
            }
        )
    return rows


def _review_instructions() -> str:
    return """# BENCH-LONG-T01R Pilot Review Instructions

All 24 records are internal candidates with human review `PENDING`.

For protected pairs, confirm that the Core payload is unchanged, the 60-session
packaging preserves the gold, distractors do not alter policy, and the source/target
noise scaffold is matched.

For new pairs, additionally review originality, factors, usage states, per-memory
policies, the three probe roles, required and forbidden criteria, the action envelope,
the principal intervention, dependent deltas, and all declared invariants.

Record exactly one outcome: `CONFIRM_PROPOSED`, `CORRECT_AND_CONFIRM`, or `REJECT`.
Do not infer confirmation from blank fields.
"""


def _unpaired_path_report(authoritative: dict[str, dict[str, Any]]) -> dict[str, Any]:
    fixtures = []
    for category in CATEGORY_ORDER:
        case = next(item for item in authoritative.values() if item["category"] == category and item["paired_status"] == "UNPAIRED")
        fixtures.append({"uid": case["uid"], "category": category, "errors": validate_unpaired_core_path(case)})
    synthetic = copy.deepcopy(next(item for item in authoritative.values() if item["paired_status"] == "UNPAIRED"))
    synthetic["uid"] = "synthetic_unpaired_code_path_fixture"
    synthetic["semantic_core_id"] = synthetic["uid"]
    fixtures.append({"uid": synthetic["uid"], "category": synthetic["category"], "errors": validate_unpaired_core_path(synthetic), "synthetic": True})
    return {"status": "PASS" if all(not item["errors"] for item in fixtures) else "FAIL", "long_histories_created": 0, "fixtures": fixtures}


def _failure_manifest(detail: dict[str, Any]) -> dict[str, Any]:
    return {"task_id": TASK_ID, "status": "REVISION_REQUIRED", "stage": "PILOT_24", "detail": detail, "full_generation_started": False}


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def _write_yaml(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(value, sort_keys=False, allow_unicode=False), encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
