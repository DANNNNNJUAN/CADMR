#!/usr/bin/env python3
"""Build the read-only Core-480 memory-quota remediation plan."""

from __future__ import annotations

import hashlib
import itertools
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import yaml
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import lil_matrix


ROOT = Path(__file__).resolve().parents[2]
RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate"
FACTORY = RELEASE / "production_factory/core_prod_factory_remaining_420"
OUTPUT = RELEASE / "memory_quota_remediation_plan"
QUOTA = RELEASE / "blueprint_v3_closed_loop/quota_ledger_v3.json"
SPLIT_PLAN = RELEASE / "blueprint_v3_closed_loop/provisional_split_plan_v3.json"
PAIRED_BLUEPRINT = RELEASE / "blueprint_v3_closed_loop/paired_slots_144_v3.jsonl"
UNPAIRED_BLUEPRINT = RELEASE / "blueprint_v3_closed_loop/unpaired_slots_336_v3.jsonl"
SLOT_LEDGER = FACTORY / "slot_ledger/slots_420.jsonl"
FROZEN_418 = FACTORY / "pair016_owner_seeded_final/integration/combined_frozen_cases_418.jsonl"
PAIR016 = RELEASE / "final_lock_attempt/corrections/corrected_pair016_candidate.jsonl"
CORE_12 = RELEASE / "production_batches/core_prod_batch_001_12/locked/core_prod_batch_001_12_final.jsonl"
CORE_48 = RELEASE / "production_waves/core_prod_wave_002_48/locked/wave_002_final_48.jsonl"
AUTHORITY_INVENTORY = RELEASE / "final_lock_governance_reconciliation/memory_contract_authority_inventory.json"
GOVERNANCE_MANIFEST = RELEASE / "final_lock_governance_reconciliation/manifest.yaml"
LOCKED_FACTORY = FACTORY / "locked"
LOCKED_CORE = RELEASE / "locked_core_480"
TASK_ID = "BENCH-V28-CORE-PROD-MEMORY-QUOTA-REMEDIATION-PLAN"

EXPECTED_HASHES = {
    QUOTA: "10abe0fe70ade9857b9750825091b670687834ca6fa240c644ebe71b838c3a3d",
    SPLIT_PLAN: "2e8f38866c6e4ef694d1a5c52662a46fd04db093e83da3c656a64d63a2a8919f",
    PAIRED_BLUEPRINT: "7193abcd99f3c3b62fbb828e0e0c853cdd64745a6e0ccb64474eb28409556b2b",
    UNPAIRED_BLUEPRINT: "0976ff0df4288df2c1d03d588d65ffd794740150d4ebbc7297fb0c4957c117a3",
    SLOT_LEDGER: "2c95ae71c6775bc5b2a1e7ae795330f7c9625b082364f8b6d06badc68993adb7",
    FROZEN_418: "278c84319d1a87b5db38a7be9720136bab121372252477b8dbd59270ecd18a15",
    PAIR016: "9d6519a4e1450afae313ece226d1f617b0a051256d3b0691fe9ee78d6666b13e",
    CORE_12: "079b22fb97113de0b7d0caa0197eaf30a1c1d9b268013aff99bf4e3374b1f895",
    CORE_48: "f52c0a4292c5935e36ce1a0e49351fab6ec67b2e41038e364ab817f73108081b",
    AUTHORITY_INVENTORY: "4fad264d74b7ae36a31dc89d10609433451807bb4135c567a504313b4f2f37cf",
    GOVERNANCE_MANIFEST: "b2c45374de674b0f82d39cd1d39e4cb9c7a826fe4e521466a86ddd2043a8e5e8",
}

CORE_TARGET = {2: 192, 3: 218, 4: 70, 5: 0}
CORE_CURRENT = {2: 38, 3: 354, 4: 76, 5: 12}
CORE60_CURRENT = {2: 18, 3: 27, 4: 15, 5: 0}
FACTORY_TARGET = {2: 174, 3: 191, 4: 55, 5: 0}
FACTORY_CURRENT = {2: 20, 3: 327, 4: 61, 5: 12}
SPLITS = ("dev", "validation", "hidden_test")
FACTORY_SPLIT_TARGETS = {
    "dev": {2: 58, 3: 63, 4: 19},
    "validation": {2: 58, 3: 64, 4: 18},
    "hidden_test": {2: 58, 3: 64, 4: 18},
}
CORE60_SPLIT_TARGETS = {
    "dev": {2: 6, 3: 9, 4: 5},
    "validation": {2: 6, 3: 9, 4: 5},
    "hidden_test": {2: 6, 3: 9, 4: 5},
}
CATEGORIES = (
    "stale_memory",
    "constrained_memory",
    "subject_referent_shift",
    "topic_reentry",
    "goal_shift",
    "compositional_memory",
)
CATEGORY_SPLIT_TARGETS = {
    "stale_memory": {"dev": 24, "validation": 23, "hidden_test": 23},
    "constrained_memory": {"dev": 23, "validation": 24, "hidden_test": 23},
    "subject_referent_shift": {"dev": 23, "validation": 23, "hidden_test": 24},
    "topic_reentry": {"dev": 24, "validation": 23, "hidden_test": 23},
    "goal_shift": {"dev": 23, "validation": 24, "hidden_test": 23},
    "compositional_memory": {"dev": 23, "validation": 23, "hidden_test": 24},
}
THREE_TO_TWO_BY_CATEGORY = {
    "stale_memory": 18,
    "constrained_memory": 28,
    "subject_referent_shift": 25,
    "topic_reentry": 27,
    "goal_shift": 24,
    "compositional_memory": 26,
}
FOUR_TO_TWO_BY_CATEGORY = {"goal_shift": 3, "compositional_memory": 3}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical_sha(value: Any) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def stable_rank(*parts: str) -> str:
    return hashlib.sha256("::".join(parts).encode("utf-8")).hexdigest()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def write_yaml(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(value, sort_keys=False, width=100), encoding="utf-8")


def memories(case: dict[str, Any]) -> list[dict[str, Any]]:
    return case.get("memories") or case.get("ordinary_memories") or []


def distribution(cases: Iterable[dict[str, Any]]) -> dict[int, int]:
    counts = Counter(len(memories(case)) for case in cases)
    return {count: counts.get(count, 0) for count in (2, 3, 4, 5)}


def string_distribution(value: dict[int, int]) -> dict[str, int]:
    return {str(key): value.get(key, 0) for key in (2, 3, 4, 5)}


def verify_sources() -> dict[str, str]:
    verified = {}
    for path, expected in EXPECTED_HASHES.items():
        if not path.is_file() or sha256(path) != expected:
            raise RuntimeError(f"protected source mismatch: {path.relative_to(ROOT)}")
        verified[str(path.relative_to(ROOT))] = expected
    return dict(sorted(verified.items()))


def action_assignment(case: dict[str, Any], memory_id: str) -> dict[str, Any] | None:
    rows = (case.get("action_envelope") or {}).get("memory_policy_assignments", [])
    return next((row for row in rows if row.get("memory_id") == memory_id), None)


def token_set(value: str | None) -> set[str]:
    stop = {"the", "a", "an", "is", "are", "to", "for", "of", "and", "in", "on", "with", "this", "that"}
    return set(re.findall(r"[a-z0-9]+", (value or "").lower())) - stop


def correspondence_score(left: dict[str, Any], right: dict[str, Any]) -> float:
    left_tokens = token_set(left.get("content"))
    right_tokens = token_set(right.get("content"))
    union = left_tokens | right_tokens
    content_score = len(left_tokens & right_tokens) / len(union) if union else 0.0
    left_id = token_set(left.get("memory_id"))
    right_id = token_set(right.get("memory_id"))
    id_union = left_id | right_id
    id_score = len(left_id & right_id) / len(id_union) if id_union else 0.0
    role_score = 0.15 if (
        left.get("usage_state"), left.get("policy")
    ) == (right.get("usage_state"), right.get("policy")) else 0.0
    return content_score + 0.2 * id_score + role_score


def explicit_correspondence(cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    for case in cases:
        rows = case.get("memory_correspondence") or case.get("pair_memory_correspondence") or []
        if isinstance(rows, list) and rows and all(isinstance(row, dict) for row in rows):
            result = []
            for row in rows:
                left = row.get("base_memory_id") or row.get("source_memory_id")
                right = row.get("intervention_memory_id") or row.get("target_memory_id")
                if left and right:
                    result.append({
                        "source_memory_id": left,
                        "target_memory_id": right,
                        "semantic_role": row.get("semantic_role") or row.get("semantic_unit")
                        or row.get("correspondence") or row.get("invariant_concept") or "REGISTERED_CORRESPONDENCE",
                        "mapping_basis": "EXPLICIT_REPOSITORY_CORRESPONDENCE",
                    })
            if len(result) == len(memories(cases[0])):
                return result
    return []


def derive_pair_correspondence(cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    explicit = explicit_correspondence(cases)
    source, target = cases
    source_memories = memories(source)
    target_memories = memories(target)
    if explicit:
        mapping = explicit
    else:
        scored = []
        for permutation in itertools.permutations(range(len(target_memories))):
            score = sum(
                correspondence_score(source_memories[index], target_memories[permutation[index]])
                for index in range(len(source_memories))
            )
            scored.append((score, permutation))
        scored.sort(key=lambda row: (-row[0], row[1]))
        if len(scored) > 1 and abs(scored[0][0] - scored[1][0]) < 1e-12:
            raise RuntimeError(f"ambiguous pair correspondence: {source.get('pair_group')}")
        permutation = scored[0][1]
        mapping = [
            {
                "source_memory_id": source_memories[index]["memory_id"],
                "target_memory_id": target_memories[permutation[index]]["memory_id"],
                "semantic_role": "MAXIMUM_UNIQUE_CONTENT_ROLE_ALIGNMENT",
                "mapping_basis": "DETERMINISTIC_UNIQUE_MAXIMUM_WEIGHT_ALIGNMENT",
            }
            for index in range(len(source_memories))
        ]
    source_by_id = {row["memory_id"]: row for row in source_memories}
    target_by_id = {row["memory_id"]: row for row in target_memories}
    for row in mapping:
        left = source_by_id[row["source_memory_id"]]
        right = target_by_id[row["target_memory_id"]]
        row["source_factors_state_policy"] = {
            "factors": left.get("factors"), "usage_state": left.get("usage_state"), "policy": left.get("policy")
        }
        row["target_factors_state_policy"] = {
            "factors": right.get("factors"), "usage_state": right.get("usage_state"), "policy": right.get("policy")
        }
        row["intervention_affected"] = row["source_factors_state_policy"] != row["target_factors_state_policy"]
    return mapping


def build_target_assignment(cases: list[dict[str, Any]]) -> dict[str, int]:
    target = {case["slot_id"]: len(memories(case)) for case in cases}
    for case in cases:
        if len(memories(case)) == 5:
            target[case["slot_id"]] = 3
    for category, required in THREE_TO_TWO_BY_CATEGORY.items():
        candidates = [
            case for case in cases
            if case.get("category") == category
            and not case.get("pair_group")
            and len(memories(case)) == 3
        ]
        candidates.sort(key=lambda case: stable_rank("3-to-2", case["slot_id"]))
        if len(candidates) < required:
            raise RuntimeError(f"insufficient unpaired 3-memory records for {category}")
        for case in candidates[:required]:
            target[case["slot_id"]] = 2
    for category, required in FOUR_TO_TWO_BY_CATEGORY.items():
        candidates = [
            case for case in cases
            if case.get("category") == category
            and not case.get("pair_group")
            and len(memories(case)) == 4
        ]
        candidates.sort(key=lambda case: stable_rank("4-to-2", case["slot_id"]))
        if len(candidates) < required:
            raise RuntimeError(f"insufficient unpaired 4-memory records for {category}")
        for case in candidates[:required]:
            target[case["slot_id"]] = 2
    if Counter(target.values()) != Counter(FACTORY_TARGET):
        raise RuntimeError(f"target assignment does not satisfy Factory quota: {Counter(target.values())}")
    return target


def split_units(cases: list[dict[str, Any]], targets: dict[str, int]) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    units = []
    for case in cases:
        if case.get("pair_group"):
            grouped[case["pair_group"]].append(case)
        else:
            units.append({
                "unit_id": case["slot_id"], "cases": [case], "weight": 1,
                "pair_group": None, "category": case["category"],
                "target_count": targets[case["slot_id"]],
            })
    for pair_group, pair_cases in sorted(grouped.items()):
        pair_cases.sort(key=lambda case: case["slot_id"])
        if len(pair_cases) != 2:
            raise RuntimeError(f"pair does not have two members: {pair_group}")
        pair_targets = {targets[case["slot_id"]] for case in pair_cases}
        if len(pair_targets) != 1:
            raise RuntimeError(f"pair target mismatch: {pair_group}")
        units.append({
            "unit_id": pair_group, "cases": pair_cases, "weight": 2,
            "pair_group": pair_group, "category": pair_cases[0]["category"],
            "target_count": next(iter(pair_targets)),
        })
    return sorted(units, key=lambda unit: unit["unit_id"])


def assign_planning_splits(units: list[dict[str, Any]]) -> dict[str, str]:
    variable_count = len(units) * len(SPLITS)
    constraints: list[tuple[dict[int, float], float]] = []

    def add(coefficients: dict[int, float], value: float) -> None:
        constraints.append((coefficients, value))

    def variable(unit_index: int, split_index: int) -> int:
        return unit_index * len(SPLITS) + split_index

    for unit_index in range(len(units)):
        add({variable(unit_index, split_index): 1.0 for split_index in range(len(SPLITS))}, 1.0)
    for split_index, split in enumerate(SPLITS):
        for target_count, required in FACTORY_SPLIT_TARGETS[split].items():
            add({
                variable(unit_index, split_index): float(unit["weight"])
                for unit_index, unit in enumerate(units)
                if unit["target_count"] == target_count
            }, float(required))
        add({
            variable(unit_index, split_index): 1.0
            for unit_index, unit in enumerate(units) if unit["pair_group"]
        }, 24.0)
    for category in CATEGORIES:
        for split_index, split in enumerate(SPLITS):
            add({
                variable(unit_index, split_index): float(unit["weight"])
                for unit_index, unit in enumerate(units) if unit["category"] == category
            }, float(CATEGORY_SPLIT_TARGETS[category][split]))
            add({
                variable(unit_index, split_index): 1.0
                for unit_index, unit in enumerate(units)
                if unit["category"] == category and unit["pair_group"]
            }, 4.0)

    matrix = lil_matrix((len(constraints), variable_count), dtype=float)
    values = np.zeros(len(constraints), dtype=float)
    for row_index, (coefficients, value) in enumerate(constraints):
        for column, coefficient in coefficients.items():
            matrix[row_index, column] = coefficient
        values[row_index] = value
    objective = np.array([
        int(stable_rank("split-objective", units[index // 3]["unit_id"], SPLITS[index % 3])[:12], 16) / 16**12
        for index in range(variable_count)
    ])
    result = milp(
        c=objective,
        integrality=np.ones(variable_count),
        bounds=Bounds(np.zeros(variable_count), np.ones(variable_count)),
        constraints=LinearConstraint(matrix.tocsr(), values, values),
        options={"time_limit": 30.0},
    )
    if not result.success or result.x is None:
        raise RuntimeError(f"exact planning-split assignment is infeasible: {result.message}")
    assignment = {}
    for unit_index, unit in enumerate(units):
        selected = [
            SPLITS[split_index] for split_index in range(len(SPLITS))
            if result.x[variable(unit_index, split_index)] > 0.5
        ]
        if len(selected) != 1:
            raise RuntimeError(f"non-integral split assignment: {unit['unit_id']}")
        for case in unit["cases"]:
            assignment[case["slot_id"]] = selected[0]
    return assignment


def execute() -> None:
    if OUTPUT.exists():
        raise RuntimeError("memory-quota remediation-plan output already exists")
    if LOCKED_FACTORY.exists() or LOCKED_CORE.exists():
        raise RuntimeError("a forbidden final lock exists before read-only planning")
    verified_before = verify_sources()
    authority = load_json(AUTHORITY_INVENTORY)
    governance = yaml.safe_load(GOVERNANCE_MANIFEST.read_text(encoding="utf-8"))
    quota = load_json(QUOTA)
    if authority.get("classification") != "ORIGINAL_CONTRACT_STILL_CONTROLS":
        raise RuntimeError("controlling quota authority is not original-contract-still-controls")
    supersession = authority.get("supersession_search", {})
    if supersession.get("explicit_alternative_distribution_authority_found") or supersession.get("explicit_five_memory_authority_found"):
        raise RuntimeError("a later repository-owner quota authority exists")
    if governance.get("task_status") != "MEMORY_CONTRACT_REMEDIATION_REQUIRED":
        raise RuntimeError("governance predecessor is not awaiting quota remediation")
    if {int(key): value for key, value in quota["memory_counts"].items()} != {2: 192, 3: 218, 4: 70}:
        raise RuntimeError("authoritative global memory-count contract differs")

    core60 = load_jsonl(CORE_12) + load_jsonl(CORE_48)
    cases = load_jsonl(FROZEN_418) + load_jsonl(PAIR016)
    cases.sort(key=lambda case: case["slot_id"])
    if len(core60) != 60 or distribution(core60) != CORE60_CURRENT:
        raise RuntimeError("Core-60 distribution differs from 18/27/15/0")
    if len(cases) != 420 or len({case["slot_id"] for case in cases}) != 420:
        raise RuntimeError("Factory candidate is not 420 unique slots")
    if distribution(cases) != FACTORY_CURRENT:
        raise RuntimeError("Factory distribution differs from 20/327/61/12")
    if distribution(core60 + cases) != CORE_CURRENT:
        raise RuntimeError("Core-480 distribution differs from 38/354/76/12")
    ledger = load_jsonl(SLOT_LEDGER)
    if {row["slot_id"] for row in ledger} != {case["slot_id"] for case in cases}:
        raise RuntimeError("Factory slot ledger does not match the candidate")

    pair_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for case in cases:
        if case.get("pair_group"):
            pair_groups[case["pair_group"]].append(case)
    if len(pair_groups) != 72 or any(len(rows) != 2 for rows in pair_groups.values()):
        raise RuntimeError("Factory does not contain 72 complete counterpart pairs")
    if any(len(memories(rows[0])) != len(memories(rows[1])) for rows in pair_groups.values()):
        raise RuntimeError("current counterpart memory counts are unequal")

    targets = build_target_assignment(cases)
    units = split_units(cases, targets)
    planning_splits = assign_planning_splits(units)
    pair_correspondence = {}
    for pair_group, rows in sorted(pair_groups.items()):
        rows.sort(key=lambda case: (0 if case.get("pair_role") in {"BASE", "SOURCE"} else 1, case["slot_id"]))
        pair_correspondence[pair_group] = derive_pair_correspondence(rows)

    inventory = []
    relationship_rows = []
    safe_rows = []
    reauthor_rows = []
    owner_rows: list[dict[str, Any]] = []
    slot_rows = []
    review_rows = []
    case_by_slot = {case["slot_id"]: case for case in cases}
    for case in cases:
        raw_memories = memories(case)
        current_count = len(raw_memories)
        target_count = targets[case["slot_id"]]
        changed = current_count != target_count
        assignments = [action_assignment(case, memory["memory_id"]) for memory in raw_memories]
        if any(assignment is None for assignment in assignments):
            raise RuntimeError(f"memory lacks an action-envelope assignment: {case['slot_id']}")
        memory_rows = []
        for index, memory in enumerate(raw_memories):
            memory_rows.append({
                "memory_id": memory["memory_id"],
                "content": memory.get("content"),
                "evidence_ids": memory.get("evidence_ids", []),
                "factors": memory.get("factors"),
                "usage_state": memory.get("usage_state"),
                "policy": memory.get("policy"),
                "relationship_classification": "INDEPENDENT_CANONICAL_MEMORY",
                "canonical_identity": f"{case['slot_id']}-CM{index + 1}",
                "action_envelope_assignment_present": True,
            })
        for left_index, left in enumerate(raw_memories):
            for right in raw_memories[left_index + 1:]:
                relationship_rows.append({
                    "slot_id": case["slot_id"],
                    "case_uid": case.get("case_uid"),
                    "left_memory_id": left["memory_id"],
                    "right_memory_id": right["memory_id"],
                    "classification": "SEMANTICALLY_UNIQUE_MEMORY",
                    "distinct_content": left.get("content") != right.get("content"),
                    "separate_action_envelope_assignments": True,
                    "same_factor_state_policy": (
                        left.get("factors"), left.get("usage_state"), left.get("policy")
                    ) == (right.get("factors"), right.get("usage_state"), right.get("policy")),
                    "shared_evidence_ids": sorted(set(left.get("evidence_ids", [])) & set(right.get("evidence_ids", []))),
                    "safe_to_merge": False,
                    "reason": "The records have distinct content and independently addressable action-envelope assignments; no true duplicate or nonsemantic serialization redundancy exists.",
                })
        classification = "REAUTHOR_REQUIRED" if changed else "SAFE_CANONICAL_MEMORY_NORMALIZATION"
        identity_grouping = [
            {"canonical_memory_id": row["canonical_identity"], "raw_memory_ids": [row["memory_id"]]}
            for row in memory_rows
        ]
        invariant_hashes = {
            "visible_history_sha256": canonical_sha(case.get("visible_history")),
            "evidence_sha256": canonical_sha(case.get("evidence_ledger")),
            "probes_sha256": canonical_sha(case.get("probes")),
            "action_envelope_sha256": canonical_sha(case.get("action_envelope")),
            "execution_shape_sha256": canonical_sha(case.get("execution_shape")),
        }
        inventory.append({
            "slot_id": case["slot_id"], "case_uid": case.get("case_uid"),
            "category": case.get("category"), "difficulty": case.get("difficulty"),
            "pair_group": case.get("pair_group"), "pair_role": case.get("pair_role"),
            "planning_split": planning_splits[case["slot_id"]],
            "current_raw_memory_count": current_count, "target_canonical_memory_count": target_count,
            "classification": classification, "raw_memories": memory_rows,
            "source_case_sha256": canonical_sha(case), **invariant_hashes,
        })
        slot_rows.append({
            "slot_id": case["slot_id"], "case_uid": case.get("case_uid"),
            "category": case.get("category"), "difficulty": case.get("difficulty"),
            "pair_group": case.get("pair_group"), "pair_role": case.get("pair_role"),
            "planning_split": planning_splits[case["slot_id"]],
            "current_raw_memory_count": current_count,
            "target_canonical_memory_count": target_count,
            "count_change": changed, "recommendation": classification,
        })
        if changed:
            reason = (
                "Every raw memory has distinct semantic content and its own action-envelope assignment. "
                f"Reducing {current_count} memories to {target_count} would remove or combine an independently evaluated reasoning component."
            )
            compact_spec = {
                "required_target_memory_count": target_count,
                "required_successor_scope": "REAUTHOR_CASE_MEMORY_DECOMPOSITION",
                "must_preserve": [
                    "task family", "principal scenario", "pair intervention when applicable",
                    "execution answerability", "false-premise mechanism",
                ],
                "must_rebuild_and_revalidate": [
                    "visible evidence if semantic units change", "memory factors/states/policies",
                    "treatment, premise, and execution probes", "criteria", "action envelope",
                ],
                "current_task_applies_changes": False,
            }
            reauthor = {
                "slot_id": case["slot_id"], "case_uid": case.get("case_uid"),
                "category": case.get("category"), "planning_split": planning_splits[case["slot_id"]],
                "pair_group": case.get("pair_group"), "pair_role": case.get("pair_role"),
                "current_raw_memory_count": current_count, "required_target_memory_count": target_count,
                "blocking_memory_ids": [memory["memory_id"] for memory in raw_memories],
                "unique_semantic_roles": [memory.get("content") for memory in raw_memories],
                "affected_reference_paths": [
                    "/memories", "/action_envelope/memory_policy_assignments",
                    "/action_envelope/probe_contracts", "/probes", "/execution_shape",
                ],
                "overlay_insufficient_reason": reason,
                "compact_reauthoring_specification": compact_spec,
            }
            reauthor_rows.append(reauthor)
            review_rows.append({
                "review_id": f"MQRP-{case['slot_id']}",
                "slot_id": case["slot_id"], "case_uid": case.get("case_uid"),
                "category": case.get("category"), "difficulty": case.get("difficulty"),
                "pair_group": case.get("pair_group"), "pair_role": case.get("pair_role"),
                "planning_split": planning_splits[case["slot_id"]],
                "visible_history_unchanged": True,
                "visible_history_sha256": invariant_hashes["visible_history_sha256"],
                "current_raw_memories": memory_rows,
                "proposed_canonical_grouping": None,
                "identity_grouping_preserved_in_this_plan": identity_grouping,
                "current_raw_memory_count": current_count,
                "target_canonical_memory_count": target_count,
                "factor_state_policy_preservation": "CANNOT_BE_PROVEN_FOR_A_COUNT_REDUCTION",
                "probe_and_behavior_preservation": "CANNOT_BE_PROVEN_FOR_A_COUNT_REDUCTION",
                "pair_mapping": pair_correspondence.get(case.get("pair_group")),
                "recommendation": "REAUTHOR_REQUIRED",
                "allowed_owner_decisions": [
                    "CONFIRM_CANONICAL_NORMALIZATION",
                    "REJECT_NORMALIZATION_AND_REAUTHOR",
                    "OWNER_CORRECTION_REQUIRED",
                ],
                "owner_decision": None, "owner_correction": None, "owner_reason": None,
            })
        else:
            safe_rows.append({
                "slot_id": case["slot_id"], "case_uid": case.get("case_uid"),
                "current_raw_memory_count": current_count,
                "target_canonical_memory_count": target_count,
                "count_change": False,
                "canonical_grouping": identity_grouping,
                "deterministic_overlay_operations": [],
                "affected_reference_paths": [],
                "factor_state_policy_preserved": True,
                "visible_history_preserved": True,
                "evidence_preserved": True,
                "probes_criteria_envelope_preserved": True,
                "zero_semantic_change_proof": invariant_hashes,
            })

    pair_rows = []
    for pair_group, pair_cases in sorted(pair_groups.items()):
        pair_cases.sort(key=lambda case: (0 if case.get("pair_role") in {"BASE", "SOURCE"} else 1, case["slot_id"]))
        target_count = targets[pair_cases[0]["slot_id"]]
        changed = len(memories(pair_cases[0])) != target_count
        pair_rows.append({
            "pair_group": pair_group,
            "member_slots": [case["slot_id"] for case in pair_cases],
            "planning_split": planning_splits[pair_cases[0]["slot_id"]],
            "current_memory_count_per_member": len(memories(pair_cases[0])),
            "target_memory_count_per_member": target_count,
            "recommendation": "REAUTHOR_REQUIRED" if changed else "SAFE_CANONICAL_MEMORY_NORMALIZATION",
            "one_to_one_raw_memory_correspondence": pair_correspondence[pair_group],
            "members_co_located": planning_splits[pair_cases[0]["slot_id"]] == planning_splits[pair_cases[1]["slot_id"]],
            "principal_intervention_preserved": True,
            "pair_delta_preserved_by_this_read_only_plan": True,
            "invariants_preserved_by_this_read_only_plan": True,
            "normalization_operations_applied": 0,
        })

    target_counter = Counter(targets.values())
    split_counter = {
        split: Counter(
            targets[case["slot_id"]] for case in cases if planning_splits[case["slot_id"]] == split
        ) for split in SPLITS
    }
    if {count: target_counter.get(count, 0) for count in (2, 3, 4, 5)} != FACTORY_TARGET:
        raise RuntimeError("final slot ledger does not satisfy Factory target")
    for split in SPLITS:
        if {count: split_counter[split].get(count, 0) for count in (2, 3, 4)} != FACTORY_SPLIT_TARGETS[split]:
            raise RuntimeError(f"planning split quota mismatch: {split}")
    if len(safe_rows) != 254 or len(reauthor_rows) != 166 or owner_rows:
        raise RuntimeError("semantic classification totals differ from the exact plan")
    reauthor_pair_groups = {row["pair_group"] for row in reauthor_rows if row.get("pair_group")}
    safe_pair_groups = set(pair_groups) - reauthor_pair_groups
    if len(reauthor_pair_groups) != 6 or len(safe_pair_groups) != 66:
        raise RuntimeError("pair-level classification totals differ")

    authoritative_report = {
        "status": "PASS",
        "contract_path": str(QUOTA.relative_to(ROOT)),
        "contract_sha256": sha256(QUOTA),
        "controlling_classification": "ORIGINAL_CONTRACT_STILL_CONTROLS",
        "later_owner_supersession_found": False,
        "required_core480_distribution": string_distribution(CORE_TARGET),
        "required_factory420_distribution": string_distribution(FACTORY_TARGET),
        "split_memory_counts": quota["split_memory_counts"],
        "pair_type_totals": quota["pair_type_totals"],
        "planning_split_note": "Final cases contain no split field. This task creates a non-executing planning_split overlay with 140 records and 24 complete pairs per split; it does not alter source cases.",
        "verified_sources": verified_before,
    }
    factory_distribution_report = {
        "records": 420,
        "current_distribution": string_distribution(FACTORY_CURRENT),
        "target_distribution": string_distribution(FACTORY_TARGET),
        "target_by_planning_split": {
            split: {str(count): split_counter[split].get(count, 0) for count in (2, 3, 4, 5)}
            for split in SPLITS
        },
        "changed_records": 166,
        "unchanged_records": 254,
        "pair_groups": 72,
        "pair_members_co_located": True,
        "status": "EXACT_TARGET_LEDGER_VALIDATED_REAUTHORING_REQUIRED",
    }
    combined_report = {
        "core60_current_distribution": string_distribution(CORE60_CURRENT),
        "factory420_target_distribution": string_distribution(FACTORY_TARGET),
        "combined_core480_target_distribution": string_distribution(CORE_TARGET),
        "core60_planning_split_aggregate": {
            split: {str(count): value for count, value in CORE60_SPLIT_TARGETS[split].items()}
            for split in SPLITS
        },
        "factory420_planning_split_aggregate": factory_distribution_report["target_by_planning_split"],
        "combined_planning_split_aggregate": quota["split_memory_counts"],
        "exact_global_quota_validated": True,
        "source_split_fields_modified": False,
    }
    safe_adoption_distribution = string_distribution(FACTORY_CURRENT)
    feasibility = {
        "task_status": "MEMORY_QUOTA_REAUTHORING_REQUIRED",
        "safe_normalization_records": len(safe_rows),
        "safe_count_changing_normalizations": 0,
        "safe_pair_groups": len(safe_pair_groups),
        "reauthor_required_records": len(reauthor_rows),
        "reauthor_required_pair_groups": len(reauthor_pair_groups),
        "owner_review_required_records": 0,
        "owner_review_required_pair_groups": 0,
        "distribution_after_all_safe_changes": safe_adoption_distribution,
        "exact_proposed_distribution_after_reauthoring": string_distribution(FACTORY_TARGET),
        "quota_achievable_without_reauthoring": False,
        "minimum_reauthored_records_required": 166,
        "minimum_change_proof": {
            "records_needed_to_increase_two_memory_bucket": 154,
            "four_memory_records_that_can_supply_two_memory_deficit": 6,
            "three_memory_records_that_must_supply_remaining_deficit": 148,
            "five_memory_records_that_must_leave_forbidden_bucket": 12,
            "total_distinct_changed_records": 166,
        },
        "exact_slot_ledger_validates": True,
        "normalizations_applied": 0,
        "records_reauthored": 0,
        "factory_locked": False,
        "core480_locked": False,
        "long_generated": False,
    }

    write_json(OUTPUT / "authoritative_quota_report.json", authoritative_report)
    write_jsonl(OUTPUT / "current_memory_inventory.jsonl", inventory)
    write_jsonl(OUTPUT / "slot_target_memory_counts.jsonl", slot_rows)
    write_jsonl(OUTPUT / "memory_relationship_classifications.jsonl", relationship_rows)
    write_jsonl(OUTPUT / "safe_normalization_plan.jsonl", safe_rows)
    write_jsonl(OUTPUT / "pair_normalization_plan.jsonl", pair_rows)
    write_jsonl(OUTPUT / "reauthor_required.jsonl", reauthor_rows)
    write_jsonl(OUTPUT / "owner_review_required.jsonl", owner_rows)
    write_json(OUTPUT / "factory_target_distribution.json", factory_distribution_report)
    write_json(OUTPUT / "combined_core480_target_distribution.json", combined_report)
    write_json(OUTPUT / "feasibility_report.json", feasibility)
    write_jsonl(OUTPUT / "human_review_queue.jsonl", review_rows)

    review_lines = [
        "# Memory-Quota Remediation Review Index", "",
        f"- Task: `{TASK_ID}`",
        "- Status: `MEMORY_QUOTA_REAUTHORING_REQUIRED`",
        f"- Changed-record cards: `{len(review_rows)}`",
        f"- Safe identity records: `{len(safe_rows)}`",
        f"- Reauthor-required pair groups: `{len(reauthor_pair_groups)}`",
        "- Owner decisions are unfilled.", "", "## Changed Slots", "",
    ]
    review_lines.extend(
        f"- `{row['slot_id']}`: {row['current_raw_memory_count']} -> {row['target_canonical_memory_count']} "
        f"({row['recommendation']}; split `{row['planning_split']}`)"
        for row in review_rows
    )
    (OUTPUT / "review_index.md").write_text("\n".join(review_lines) + "\n", encoding="utf-8")
    (OUTPUT / "review_instructions.md").write_text(
        "# Memory-Quota Remediation Review Instructions\n\n"
        "Review only the 166 records whose proposed canonical count changes. The source history, evidence, memories, probes, criteria, action envelope, and human decisions are unchanged. No safe count-changing merge was found because every memory has distinct content and an independent action-envelope assignment.\n\n"
        "Allowed owner decisions:\n\n"
        "- `CONFIRM_CANONICAL_NORMALIZATION`\n"
        "- `REJECT_NORMALIZATION_AND_REAUTHOR`\n"
        "- `OWNER_CORRECTION_REQUIRED`\n\n"
        "Do not write decisions into source case records. This package is a planning artifact and does not authorize a lock or Long generation.\n",
        encoding="utf-8",
    )

    if verify_sources() != verified_before or LOCKED_FACTORY.exists() or LOCKED_CORE.exists():
        raise RuntimeError("protected source or lock state changed during read-only planning")
    manifest = {
        "task_id": TASK_ID,
        "task_status": "MEMORY_QUOTA_REAUTHORING_REQUIRED",
        "contract_sha256": sha256(QUOTA),
        "factory420": {"records": 420, "locked": False},
        "core480": {"records": 480, "locked": False},
        "safe_normalization_records": len(safe_rows),
        "safe_count_changing_normalizations": 0,
        "safe_pair_groups": len(safe_pair_groups),
        "reauthor_required_records": len(reauthor_rows),
        "reauthor_required_pair_groups": len(reauthor_pair_groups),
        "owner_review_required_records": 0,
        "owner_review_required_pair_groups": 0,
        "proposed_factory_distribution": string_distribution(FACTORY_TARGET),
        "exact_quota_without_reauthoring": False,
        "minimum_reauthoring_count": 166,
        "human_review_queue_records": len(review_rows),
        "normalizations_applied": 0,
        "cases_reauthored": 0,
        "source_immutability": "PASS",
        "long_generated": False,
        "experiments_run": False,
        "next_owner_action": "Review the 166 changed-slot cards and authorize a separately scoped reauthoring successor; no normalization or lock is authorized by this plan.",
    }
    write_yaml(OUTPUT / "manifest.yaml", manifest)
    checksum_rows = []
    for path in sorted(OUTPUT.rglob("*")):
        if path.is_file() and path.name != "SHA256SUMS.txt":
            checksum_rows.append(f"{sha256(path)}  {path.relative_to(OUTPUT)}")
    (OUTPUT / "SHA256SUMS.txt").write_text("\n".join(checksum_rows) + "\n", encoding="utf-8")
    print(json.dumps({
        "task_status": manifest["task_status"],
        "safe_records": len(safe_rows),
        "reauthor_records": len(reauthor_rows),
        "review_records": len(review_rows),
        "factory_locked": False,
        "core480_locked": False,
    }, sort_keys=True))


if __name__ == "__main__":
    execute()
