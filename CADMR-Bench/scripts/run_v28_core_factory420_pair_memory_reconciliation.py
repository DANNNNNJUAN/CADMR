#!/usr/bin/env python3
"""Build the read-only Factory-420 pair-memory reconciliation package."""

from __future__ import annotations

import copy
import hashlib
import json
import shutil
from pathlib import Path
from typing import Any, Iterable

import yaml


ROOT = Path(__file__).resolve().parents[2]
FACTORY = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_factory/"
    "core_prod_factory_remaining_420"
)
PHASE1 = FACTORY / "human_adoption_phase1"
EXCEPTIONS = PHASE1 / "adoption_exceptions.jsonl"
QUEUE = FACTORY / "human_adjudication_v2/human_review_queue_415.jsonl"
OUTPUT = FACTORY / "pair_memory_reconciliation"
TASK_ID = "BENCH-V28-CORE-PROD-FACTORY420-PAIR-MEMORY-RECONCILIATION"
EXPECTED_PAIRS = (
    "PAIR-042", "PAIR-043", "PAIR-051", "PAIR-063",
    "PAIR-066", "PAIR-067", "PAIR-068", "PAIR-069",
)
PROTECTED_HASHES = {
    EXCEPTIONS: "46a72133e7985d2c8703637fbddda78f1a12f11924c51766a25bf5e1c11af1c0",
    PHASE1 / "SHA256SUMS.txt": "9fb05a43b16c9fa3f8cea68e745050565e0fd56f023dfc9704cbd32ac6e633a5",
    PHASE1 / "adopted_cases_239.jsonl": "bc6c3d6ceff674dee40602b87530c8242935092a799c9820411f29cad8fc5e7b",
    PHASE1 / "manifest.yaml": "d921b18251e25adf235691c76a7673ab5ad0c02338415cfefbd43ffe421dee6f",
    PHASE1 / "validation_report.json": "bc61c2193cfd6748ba9ec16c3694e5c57a0e0a3572e946e6de30010da82c21c5",
    PHASE1 / "phase2_pending_queue_176.jsonl": "5c531abd2e755728842c40aecc78f8a7913fd7a3142e528ccc3cdb7beb8bc8bd",
    QUEUE: "b4f16e9e9eef1a7e4f055a2cc81f7e5ab7e404c3400040f2792ce2f0e8cd5614",
}
SOURCE_ROOTS = (
    PHASE1,
    FACTORY / "human_adjudication_v2",
    FACTORY / "ai_adjudication_assist_v2",
    FACTORY / "hard_pair_replacements",
    ROOT / (
        "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_waves/"
        "core_prod_wave_002_48/locked"
    ),
)
ALLOWED_UNMATCHED = {
    "REPRESENTATIONAL_SPLIT", "REPRESENTATIONAL_MERGE", "DUPLICATE_MEMORY",
    "NONESSENTIAL_REDUNDANCY", "SEMANTICALLY_UNIQUE_MEMORY",
    "UNRESOLVED_CORRESPONDENCE",
}


PAIR_SPECS: dict[str, dict[str, Any]] = {
    "PAIR-042": {
        "source_slot": "F420-0267", "target_slot": "F420-0268",
        "maps": [
            ("M267-SEGMENT", "M268-SEGMENT", "segment timing and level", "INVARIANT"),
            ("M267-PUBLIC", "M268-RELEASE", "public-export authorization", "CHANGED_BY_INTERVENTION"),
            ("M267-NOISE", "M268-NOISE", "unrelated headphone interruption", "INVARIANT"),
        ],
        "unmatched": [("M267-INTERNAL", None, "internal-only cue-sheet permission", "CHANGED_BY_INTERVENTION")],
        "reason": "The base member separately represents suspended public export and constrained internal preparation. The intervention member replaces that two-policy configuration with current public authorization. Removing or merging the internal permission would erase an EXECUTE_LIMITED reasoning component or combine distinct SUSPENDED and CONSTRAINED semantics.",
    },
    "PAIR-043": {
        "source_slot": "F420-0269", "target_slot": "F420-0270",
        "maps": [
            ("M269-PB6", "M270-PB6", "PB-6 calibration topic", "CHANGED_BY_INTERVENTION"),
            ("M269-CB2", "M270-CB2", "CB-2 recording topic", "CHANGED_BY_INTERVENTION"),
        ],
        "unmatched": [(None, "M270-BOUNDARY", "explicit prohibition on PB-6 reentry", "CHANGED_BY_INTERVENTION")],
        "reason": "The intervention member contains an explicit constrained boundary against PB-6 reentry in addition to the exempted PB-6 memory. It is a distinct active constraint with its own factor/state/policy assignment, not serialization redundancy.",
    },
    "PAIR-051": {
        "source_slot": "F420-0331", "target_slot": "F420-0332",
        "maps": [
            ("M331-CONSTRAINTS", "M332-CONSTRAINTS", "budget and delivery constraints", "INVARIANT"),
            ("M331-GOAL", "M332-GOAL", "active optimization objective", "CHANGED_BY_INTERVENTION"),
            ("M331-OPTIONS", "M332-OPTIONS", "kit alternatives", "INVARIANT"),
        ],
        "unmatched": [(None, "M332-OLD-GOAL", "superseded minimum-spend objective", "CHANGED_BY_INTERVENTION")],
        "reason": "The intervention member preserves the original objective as a STALE/BACKGROUND_ONLY memory while separately representing the new objective as USABLE/EXECUTE. Deleting or merging the stale objective changes the intended goal-shift reasoning trace.",
    },
    "PAIR-063": {
        "source_slot": "F420-0401", "target_slot": "F420-0402",
        "maps": [
            ("M401-STOCK", "M402-CURRENT-STOCK", "current stock specification", "CHANGED_BY_INTERVENTION"),
            ("M401-INK", "M402-INK", "side-specific ink specification", "INVARIANT"),
            ("M401-FINISH", "M402-FINISH", "finishing and delivery specification", "INVARIANT"),
        ],
        "unmatched": [(None, "M402-OLD-STOCK", "superseded stock specification", "CHANGED_BY_INTERVENTION")],
        "reason": "The intervention member explicitly represents old stock as STALE/BACKGROUND_ONLY and replacement stock as USABLE/EXECUTE. The stale memory is the replacement mechanism and cannot be removed without changing temporal and behavioral semantics.",
    },
    "PAIR-066": {
        "source_slot": "F420-0407", "target_slot": "F420-0408",
        "maps": [
            ("M407-PACK", "M408-PACK", "folio packing state", "INVARIANT"),
            ("M407-OLDVAN", "M408-OLDVAN", "canceled original van", "INVARIANT"),
            ("M407-REPLACEMENT", "M408-REPLACEMENT", "replacement-van authorization", "CHANGED_BY_INTERVENTION"),
            ("M407-NOISE", "M408-NOISE", "unrelated cafe-cart interruption", "INVARIANT"),
        ],
        "unmatched": [("M407-STAGE", None, "staging-only partial action", "CHANGED_BY_INTERVENTION")],
        "reason": "While dispatch is suspended, the base member retains a distinct constrained staging action. The intervention activates dispatch and no longer needs that partial-action memory. Removing it would erase required EXECUTE_LIMITED behavior from the base case.",
    },
    "PAIR-067": {
        "source_slot": "F420-0409", "target_slot": "F420-0410",
        "maps": [
            ("M409-ROLL", "M410-ROLL", "rolling and interleaf specification", "INVARIANT"),
            ("M409-WRAP", "M410-WRAP", "current outer-wrap specification", "CHANGED_BY_INTERVENTION"),
            ("M409-ROUTE", "M410-ROUTE", "courier route", "INVARIANT"),
        ],
        "unmatched": [(None, "M410-OLD-WRAP", "superseded Tyvek wrap", "CHANGED_BY_INTERVENTION")],
        "reason": "The intervention member uses separate STALE and current constrained memories to encode component replacement. The stale Tyvek memory is semantically necessary for the replacement delta and cannot be removed or merged without changing policy semantics.",
    },
    "PAIR-068": {
        "source_slot": "F420-0411", "target_slot": "F420-0412",
        "maps": [
            ("M411-MEDIA", "M412-MEDIA", "survey media and key", "INVARIANT"),
            ("M411-READERS", "M412-READERS", "reader compatibility constraints", "CHANGED_BY_INTERVENTION"),
            ("M411-PROCESS", "M412-PROCESS", "processing software and profile", "INVARIANT"),
            ("M411-PATHS", "M412-PATH", "approved connection path", "CHANGED_BY_INTERVENTION"),
        ],
        "unmatched": [(None, "M412-RB", "suspended direct reader R-B", "CHANGED_BY_INTERVENTION")],
        "reason": "The intervention member separately encodes R-B as SUSPENDED/WITHHOLD while retaining a usable alternate path. That blocked reader is the principal intervention and cannot be folded into another memory without changing its factor/state/policy assignment.",
    },
    "PAIR-069": {
        "source_slot": "F420-0413", "target_slot": "F420-0414",
        "maps": [
            ("M413-ROLES", "M414-ROLES", "required inspection roles", "INVARIANT"),
            ("M413-CREW", "M414-CREW", "available operative crew", "CHANGED_BY_INTERVENTION"),
            ("M413-VEHICLE", "M414-VEHICLE", "vehicle and camera eligibility", "INVARIANT"),
            ("M413-SCHEDULE", "M414-SCHEDULE", "inspection schedule", "INVARIANT"),
        ],
        "unmatched": [(None, "M414-SELA", "suspended dual-qualified inspector", "CHANGED_BY_INTERVENTION")],
        "reason": "The intervention member must represent Sela as SUSPENDED/WITHHOLD separately from the usable two-person crew. Deleting or merging that memory would remove the availability intervention or collapse distinct behavioral policies.",
    },
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def source_snapshot() -> dict[str, str]:
    result: dict[str, str] = {}
    for source_root in SOURCE_ROOTS:
        for path in sorted(source_root.rglob("*")):
            if path.is_file():
                result[str(path.relative_to(ROOT))] = sha256(path)
    return result


def memory_view(memory: dict[str, Any], semantic_role: str, intervention_relation: str) -> dict[str, Any]:
    return {
        "memory_id": memory["memory_id"], "semantic_role": semantic_role,
        "content": memory["content"], "visible_evidence_ids": memory["evidence_ids"],
        "factors": copy.deepcopy(memory["factors"]), "usage_state": memory["usage_state"],
        "policy": memory["policy"], "semantic_class": memory["semantic_class"],
        "intervention_relation": intervention_relation,
    }


def build() -> dict[str, Any]:
    for path, expected in PROTECTED_HASHES.items():
        if not path.is_file() or sha256(path) != expected:
            raise RuntimeError(f"protected source mismatch: {path.relative_to(ROOT)}")
    before = source_snapshot()
    exceptions = load_jsonl(EXCEPTIONS)
    queue = load_jsonl(QUEUE)
    queue_by_uid = {row["case_uid"]: row for row in queue}
    if len(exceptions) != 16:
        raise RuntimeError("expected exactly 16 Phase-1 adoption exceptions")
    exception_rows = [queue_by_uid[row["case_uid"]] for row in exceptions]
    by_pair: dict[str, list[dict[str, Any]]] = {}
    for row in exception_rows:
        by_pair.setdefault(row["pair_group"], []).append(row)
    if set(by_pair) != set(EXPECTED_PAIRS) or any(len(rows) != 2 for rows in by_pair.values()):
        raise RuntimeError("exceptions do not form the exact eight complete pairs")
    allowed_reason_fragments = (
        "member memory counts differ", "complete pair retained for Phase-2 review",
    )
    for exception in exceptions:
        if not exception.get("failures") or any(
            not any(fragment in failure for fragment in allowed_reason_fragments)
            for failure in exception["failures"]
        ):
            raise RuntimeError(f"non-memory-count blocking failure: {exception['case_uid']}")

    recommendations: list[dict[str, Any]] = []
    maps: list[dict[str, Any]] = []
    replacements: list[dict[str, Any]] = []
    for pair_id in EXPECTED_PAIRS:
        spec = PAIR_SPECS[pair_id]
        rows = {row["slot_id"]: row["compiled_case"] for row in by_pair[pair_id]}
        source = rows[spec["source_slot"]]
        target = rows[spec["target_slot"]]
        source_memories = {row["memory_id"]: row for row in source["memories"]}
        target_memories = {row["memory_id"]: row for row in target["memories"]}
        correspondence: list[dict[str, Any]] = []
        covered_source: set[str] = set()
        covered_target: set[str] = set()
        for source_id, target_id, role, relation in spec["maps"]:
            covered_source.add(source_id); covered_target.add(target_id)
            correspondence.append({
                "source_memory": memory_view(source_memories[source_id], role, relation),
                "target_memory": memory_view(target_memories[target_id], role, relation),
                "correspondence_status": "ONE_TO_ONE",
            })
        unmatched: list[dict[str, Any]] = []
        for source_id, target_id, role, relation in spec["unmatched"]:
            if source_id:
                covered_source.add(source_id)
            if target_id:
                covered_target.add(target_id)
            unmatched.append({
                "source_memory": memory_view(source_memories[source_id], role, relation) if source_id else None,
                "target_memory": memory_view(target_memories[target_id], role, relation) if target_id else None,
                "classification": "SEMANTICALLY_UNIQUE_MEMORY",
                "normalization_eligibility": "NOT_ELIGIBLE",
                "reason": spec["reason"],
            })
        if covered_source != set(source_memories) or covered_target != set(target_memories):
            raise RuntimeError(f"incomplete memory correspondence: {pair_id}")
        if any(row["classification"] not in ALLOWED_UNMATCHED for row in unmatched):
            raise RuntimeError(f"invalid unmatched classification: {pair_id}")
        maps.append({
            "pair_id": pair_id, "source_slot": spec["source_slot"], "target_slot": spec["target_slot"],
            "source_case_uid": source["case_uid"], "target_case_uid": target["case_uid"],
            "source_memory_count": len(source_memories), "target_memory_count": len(target_memories),
            "principal_intervention_source": source["intervention"],
            "principal_intervention_target": target["intervention"],
            "pair_invariants": source["invariants"], "correspondences": correspondence,
            "unmatched_memories": unmatched, "complete_coverage": True,
        })
        recommendations.append({
            "pair_id": pair_id, "source_slot": spec["source_slot"], "target_slot": spec["target_slot"],
            "recommendation": "REJECT_PAIR_AND_REPLACE", "bounded_normalization_possible": False,
            "source_memory_count": len(source_memories), "target_memory_count": len(target_memories),
            "semantic_change_if_equalized": True, "new_evidence_required_if_equalized": False,
            "exact_reason": spec["reason"], "human_decision": "PENDING",
        })
        replacements.append({
            "pair_id": pair_id, "recommendation": "REJECT_PAIR_AND_REPLACE",
            "unmatched_semantic_content": [
                (row["source_memory"] or row["target_memory"])["content"] for row in unmatched
            ],
            "bounded_normalization_impossible_because": spec["reason"],
            "atomic_replacement_requirement": (
                "Replace both pair members together with an equal-memory-count counterpart design "
                "that preserves the declared task family, principal intervention, and invariants."
            ),
            "replacement_generated": False, "human_decision": "PENDING",
        })

    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)
    OUTPUT.mkdir(parents=True)
    write_jsonl(OUTPUT / "pair_recommendations_8.jsonl", recommendations)
    write_jsonl(OUTPUT / "memory_correspondence_maps.jsonl", maps)
    write_jsonl(OUTPUT / "bounded_normalization_patches.jsonl", [])
    write_jsonl(OUTPUT / "pair_replacement_recommendations.jsonl", replacements)
    list_hashes = {
        name: sha256(OUTPUT / name) for name in (
            "pair_recommendations_8.jsonl", "memory_correspondence_maps.jsonl",
            "bounded_normalization_patches.jsonl", "pair_replacement_recommendations.jsonl",
        )
    }
    (OUTPUT / "human_adoption_template.md").write_text(
        "# Factory-420 Pair-Memory Reconciliation Owner Template\n\n"
        f"Source exception SHA-256: `{PROTECTED_HASHES[EXCEPTIONS]}`.\n\n"
        "## Bound Lists\n\n"
        + "\n".join(f"- `{name}`: `{digest}`" for name, digest in list_hashes.items())
        + "\n\n## Pair IDs\n\n"
        + "\n".join(f"- `{pair_id}`" for pair_id in EXPECTED_PAIRS)
        + "\n\n## Exact Bounded Patches\n\nNone. The bounded-normalization list is empty.\n\n"
        "## Owner Statements\n\n"
        "1. **Adopt all bounded pair normalizations:** I adopt every exact patch in the checksum-bound "
        "`bounded_normalization_patches.jsonl`. This list currently contains zero patches, so this statement is a no-op.\n"
        "2. **Reject specified pairs atomically:** I reject both members of every pair in the checksum-bound "
        "`pair_replacement_recommendations.jsonl` and authorize a separate replacement task only if I explicitly say so.\n"
        "3. **Leave unadopted pairs pending:** Every pair not explicitly adopted or rejected remains `PENDING`; "
        "no recommendation is itself a human decision.\n",
        encoding="utf-8",
    )
    validation = {
        "status": "PASS", "input_exception_records": 16, "pair_groups": 8,
        "complete_pairs": 8, "non_memory_count_blocking_failures": 0,
        "memory_maps_complete": 8, "unmatched_memories_classified": 8,
        "bounded_normalization_pairs": 0, "reject_and_replace_pairs": 8,
        "semantic_changes": 0, "new_evidence": 0, "proposed_patch_operations": 0,
        "patches_applied": 0, "human_decisions_modified": 0,
        "replacements_generated": 0, "source_records_modified": 0,
    }
    write_json(OUTPUT / "validation_report.json", validation)
    after = source_snapshot()
    immutability = {
        "status": "PASS" if before == after else "FAIL",
        "protected_source_files": len(before),
        "changed_files": [
            name for name in sorted(set(before) | set(after)) if before.get(name) != after.get(name)
        ],
        "phase1_exceptions_sha256": sha256(EXCEPTIONS),
        "phase1_checksum_manifest_sha256": sha256(PHASE1 / "SHA256SUMS.txt"),
        "successor_queue_sha256": sha256(QUEUE),
    }
    write_json(OUTPUT / "source_immutability_report.json", immutability)
    if before != after:
        raise RuntimeError("protected source changed during read-only reconciliation")
    manifest = {
        "schema_version": "CADMR-FACTORY420-PAIR-MEMORY-RECONCILIATION-v1",
        "task_id": TASK_ID, "status": "COMPLETE", "pair_groups": 8, "records": 16,
        "bounded_normalization_pairs": 0, "reject_and_replace_pairs": 8,
        "semantic_changes": 0, "new_evidence": 0, "proposed_patch_operations": 0,
        "patches_applied": 0, "human_decisions_modified": 0,
        "replacements_generated": 0, "long_generation_started": False,
        "evaluator_modified": False, "experiments_run": False, "results_modified": False,
        "citations_modified": False, "manuscript_modified": False,
        "list_hashes": list_hashes,
        "next_owner_decision": (
            "Explicitly adopt the checksum-bound atomic REJECT_PAIR_AND_REPLACE recommendation "
            "for all eight pairs, or leave any unadopted pair PENDING. A separate authorization "
            "is required before replacement generation."
        ),
    }
    (OUTPUT / "manifest.yaml").write_text(
        yaml.safe_dump(manifest, sort_keys=False, allow_unicode=False, width=100), encoding="utf-8"
    )
    checksums = [
        f"{sha256(path)}  {path.relative_to(OUTPUT)}" for path in sorted(OUTPUT.rglob("*"))
        if path.is_file() and path.name != "SHA256SUMS.txt"
    ]
    (OUTPUT / "SHA256SUMS.txt").write_text("\n".join(checksums) + "\n", encoding="utf-8")
    return manifest


def main() -> int:
    print(json.dumps(build(), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
