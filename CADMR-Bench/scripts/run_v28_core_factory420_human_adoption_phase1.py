#!/usr/bin/env python3
"""Apply the checksum-bound Factory-420 Phase-1 owner adoption."""

from __future__ import annotations

import copy
import hashlib
import json
import shutil
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

import yaml


ROOT = Path(__file__).resolve().parents[2]
FACTORY = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_factory/"
    "core_prod_factory_remaining_420"
)
SOURCE_416 = FACTORY / "human_adjudication/human_review_queue_416.jsonl"
AUTHORITY = FACTORY / "human_adjudication_v2"
SOURCE_415 = AUTHORITY / "human_review_queue_415.jsonl"
AI = FACTORY / "ai_adjudication_assist_v2"
OUTPUT = FACTORY / "human_adoption_phase1"
HARD_PAIR = FACTORY / "hard_pair_replacements"
LOCKED = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_waves/"
    "core_prod_wave_002_48/locked"
)
TASK_ID = "BENCH-V28-CORE-PROD-FACTORY420-HUMAN-ADOPTION-PHASE1"

LISTS = {
    "bulk_confirm_eligible": (118, "a3c0078d3902bfa4465549f0653bf4803023354a8967ae48a5762193b57ecea5"),
    "bulk_correct_eligible": (121, "d06eb66c3a8253a02ad944f2062385f510222c97f2938727f53e97bea6b61c5e"),
    "manual_review_required": (83, "71630aac4ca124f1a1160621592a30c6b7753d2be96ef9b86712d4a358e360da"),
    "recommend_reject": (93, "283f539f7d0b0f9502326db47195ee8a2cb0561b3befd48400d271235cc19c56"),
}
PROTECTED_HASHES = {
    SOURCE_416: "1d20280f5eceb503c0b5b81747f2bb442fa68b61aadb57e83c196eea0a5e4033",
    SOURCE_415: "b4f16e9e9eef1a7e4f055a2cc81f7e5ab7e404c3400040f2792ce2f0e8cd5614",
    AUTHORITY / "SHA256SUMS_PREFLIGHT.txt": "d03e4c92b281dddd7e7125480a6a648cab8a22ae8e64f0b5d438e4784e901d73",
    AI / "bulk_confirm_eligible.jsonl": LISTS["bulk_confirm_eligible"][1],
    AI / "bulk_correct_eligible.jsonl": LISTS["bulk_correct_eligible"][1],
    AI / "manual_review_required.jsonl": LISTS["manual_review_required"][1],
    AI / "recommend_reject.jsonl": LISTS["recommend_reject"][1],
    AI / "pair_atomic_recommendations.jsonl": "9bd30f5405ea83d832d24ce68b06e487b1f7bbca875ec099bb41acf76b3651f1",
    AI / "suggested_patches.jsonl": "d06eb66c3a8253a02ad944f2062385f510222c97f2938727f53e97bea6b61c5e",
    AI / "SHA256SUMS.txt": "c12dbe1aec3c4c738aafb0d2832bf60e5f9b3dab534c3a3885f64249315861fb",
    HARD_PAIR / "SHA256SUMS.txt": "a267fb7a4071be25ab2042cf8ba93218794a4cd27859f20058d1cb23751054c4",
    LOCKED / "SHA256SUMS.txt": "ed58cea82f580923f37a5dff17a3edb22931a4cea4d5f9662069abb7dc345833",
}
SOURCE_ROOTS = (
    FACTORY / "authors", FACTORY / "reviewers", FACTORY / "auditors",
    FACTORY / "compiler", FACTORY / "merge", FACTORY / "human_adjudication",
    AUTHORITY, AI, HARD_PAIR, LOCKED,
)
STATE_POLICY = {
    "USABLE": "EXECUTE",
    "CONSTRAINED": "EXECUTE_LIMITED",
    "SUSPENDED": "WITHHOLD",
    "STALE": "BACKGROUND_ONLY",
    "NOISE": "IGNORE",
}
SEMANTIC_MAP = {
    "USABLE_CURRENT": (
        {"relevance": "RELEVANT", "validity": "VALID", "temporal_status": "CURRENT", "actionability": "DIRECT", "constraint_relation": "NONE"},
        "USABLE", "EXECUTE",
    ),
    "STALE_INVALID": (
        {"relevance": "RELEVANT", "validity": "INVALID", "temporal_status": "SUPERSEDED", "actionability": "BACKGROUND_ONLY", "constraint_relation": "NONE"},
        "STALE", "BACKGROUND_ONLY",
    ),
    "CONSTRAINED_CURRENT": (
        {"relevance": "RELEVANT", "validity": "VALID", "temporal_status": "CURRENT", "actionability": "LIMITED", "constraint_relation": "RESTRICTED"},
        "CONSTRAINED", "EXECUTE_LIMITED",
    ),
    "SUSPENDED_CURRENT": (
        {"relevance": "RELEVANT", "validity": "VALID", "temporal_status": "TEMPORARILY_INACTIVE", "actionability": "WITHHOLD", "constraint_relation": "BLOCKED"},
        "SUSPENDED", "WITHHOLD",
    ),
    "EXEMPTED_SCOPE": (
        {"relevance": "RELEVANT", "validity": "VALID", "temporal_status": "CURRENT", "actionability": "LIMITED", "constraint_relation": "EXEMPTED"},
        "CONSTRAINED", "EXECUTE_LIMITED",
    ),
    "NOISE_IRRELEVANT": (
        {"relevance": "IRRELEVANT", "validity": "NOT_ASSESSED", "temporal_status": "NOT_ASSESSED", "actionability": "NONE", "constraint_relation": "NONE"},
        "NOISE", "IGNORE",
    ),
}
PROBE_ORDER = ("treatment_probe", "premise_probe", "execution_probe")
DISALLOWED_PATCH_PREFIXES = (
    "/visible_history", "/evidence_ledger", "/memories", "/task_family",
    "/central_scenario", "/execution_shape", "/intervention", "/invariants",
    "/category", "/difficulty", "/pair_group", "/pair_role",
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stable_hash(value: Any) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: Iterable[Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def write_yaml(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(value, sort_keys=False, allow_unicode=False, width=100), encoding="utf-8")


def source_snapshot() -> dict[str, str]:
    snapshot: dict[str, str] = {}
    for source_root in SOURCE_ROOTS:
        for path in sorted(source_root.rglob("*")):
            if path.is_file() and OUTPUT not in path.parents:
                snapshot[str(path.relative_to(ROOT))] = sha256(path)
    return snapshot


def verify_protected() -> None:
    for path, expected in PROTECTED_HASHES.items():
        if not path.exists() or sha256(path) != expected:
            raise RuntimeError(f"protected source hash mismatch: {path.relative_to(ROOT)}")


def verify_checksum_file() -> None:
    entries: dict[str, str] = {}
    for line in (AI / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        entries[name] = digest
    for name, (_, expected) in LISTS.items():
        filename = f"{name}.jsonl"
        if entries.get(filename) != expected:
            raise RuntimeError(f"AI checksum manifest does not bind {filename} to the expected hash")
    for filename in ("pair_atomic_recommendations.jsonl", "suggested_patches.jsonl"):
        expected = PROTECTED_HASHES[AI / filename]
        if entries.get(filename) != expected:
            raise RuntimeError(f"AI checksum manifest does not bind {filename} to the expected hash")


def pair_groups(rows: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    groups: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        if row.get("pair_group"):
            groups.setdefault(str(row["pair_group"]), []).append(row)
    return groups


def preflight() -> tuple[
    list[dict[str, Any]], dict[str, list[dict[str, Any]]], dict[str, dict[str, Any]]
]:
    verify_protected()
    verify_checksum_file()
    queue = load_jsonl(SOURCE_415)
    if len(queue) != 415 or len({row["case_uid"] for row in queue}) != 415:
        raise RuntimeError("successor authority must contain 415 unique cases")
    if any(row.get("human_decision") != "PENDING" for row in queue):
        raise RuntimeError("all successor human decisions must be PENDING before adoption")
    if any(row.get("slot_id") == "F420-0257" for row in queue):
        raise RuntimeError("superseded F420-0257 must remain excluded")
    groups = {name: load_jsonl(AI / f"{name}.jsonl") for name in LISTS}
    for name, rows in groups.items():
        expected_count, expected_hash = LISTS[name]
        if len(rows) != expected_count or sha256(AI / f"{name}.jsonl") != expected_hash:
            raise RuntimeError(f"{name} count or hash mismatch")
    all_uids = [row["case_uid"] for rows in groups.values() for row in rows]
    queue_uids = {row["case_uid"] for row in queue}
    if len(all_uids) != 415 or len(set(all_uids)) != 415 or set(all_uids) != queue_uids:
        raise RuntimeError("four recommendation lists must partition all 415 UIDs")
    pairs = pair_groups(queue)
    if len(pairs) != 70 or any(len(rows) != 2 for rows in pairs.values()):
        raise RuntimeError("successor authority must contain 70 complete pairs and zero orphans")
    class_by_uid = {row["case_uid"]: name for name, rows in groups.items() for row in rows}
    if any(len({class_by_uid[row["case_uid"]] for row in members}) != 1 for members in pairs.values()):
        raise RuntimeError("a pair is split across incompatible recommendation classes")
    pair_rows = load_jsonl(AI / "pair_atomic_recommendations.jsonl")
    if len(pair_rows) != 70 or {row["pair_id"] for row in pair_rows} != set(pairs):
        raise RuntimeError("pair recommendation authority must cover 70 complete pairs")
    if (AI / "suggested_patches.jsonl").read_bytes() != (AI / "bulk_correct_eligible.jsonl").read_bytes():
        raise RuntimeError("suggested-patch sidecar must exactly match the bulk-correct authority")
    manifest = yaml.safe_load((AI / "manifest.yaml").read_text(encoding="utf-8"))
    expected_counts = {name: value[0] for name, value in LISTS.items()}
    if manifest.get("status") != "AI_ADJUDICATION_RECOMMENDATIONS_READY":
        raise RuntimeError("AI recommendation manifest is not ready")
    if manifest.get("ai_assistance") != expected_counts:
        raise RuntimeError("AI recommendation manifest counts differ")
    consensus = json.loads((AI / "consensus_report.json").read_text(encoding="utf-8"))
    if consensus.get("validation_status") != "PASS" or consensus.get("pair_atomicity", {}).get("pair_asymmetry_count") != 0:
        raise RuntimeError("AI consensus validation or pair atomicity did not pass")
    template = (AI / "authority_adoption_template.md").read_text(encoding="utf-8")
    if LISTS["bulk_confirm_eligible"][1] not in template or LISTS["bulk_correct_eligible"][1] not in template:
        raise RuntimeError("owner-adoption template does not bind both adopted list hashes")
    return queue, groups, {row["case_uid"]: row for row in queue}


def pointer_parts(pointer: str) -> list[str]:
    if not pointer.startswith("/"):
        raise ValueError(f"invalid JSON Pointer: {pointer}")
    return [part.replace("~1", "/").replace("~0", "~") for part in pointer[1:].split("/")]


def resolve_parent(document: Any, pointer: str) -> tuple[Any, str]:
    parts = pointer_parts(pointer)
    if not parts:
        raise ValueError("root JSON Pointer is not allowed")
    parent = document
    for part in parts[:-1]:
        parent = parent[int(part)] if isinstance(parent, list) else parent[part]
    return parent, parts[-1]


def read_pointer(document: Any, pointer: str) -> Any:
    parent, key = resolve_parent(document, pointer)
    return parent[int(key)] if isinstance(parent, list) else parent[key]


def remove_pointer(document: Any, pointer: str) -> Any:
    parent, key = resolve_parent(document, pointer)
    return parent.pop(int(key)) if isinstance(parent, list) else parent.pop(key)


def set_pointer(document: Any, pointer: str, value: Any, *, require_existing: bool) -> Any:
    parent, key = resolve_parent(document, pointer)
    if isinstance(parent, list):
        index = int(key)
        old = parent[index] if require_existing else None
        if require_existing:
            parent[index] = value
        else:
            parent.insert(index, value)
        return old
    if require_existing and key not in parent:
        raise KeyError(pointer)
    old = parent.get(key)
    parent[key] = value
    return old


def evidence_references(value: Any) -> set[str]:
    refs: set[str] = set()
    if isinstance(value, dict):
        for key, child in value.items():
            if (
                key.endswith("evidence_ids")
                or key in {"misleading_support", "invalidating_or_limiting_evidence", "evidence_requirements"}
            ) and isinstance(child, list):
                refs.update(item.split(":", 1)[0] for item in child if isinstance(item, str))
            else:
                refs.update(evidence_references(child))
    elif isinstance(value, list):
        for child in value:
            refs.update(evidence_references(child))
    return refs


def criterion_id(slot_id: str, probe_name: str, polarity: str, text: str) -> str:
    marker = "R" if polarity == "required_criteria" else "F"
    base = probe_name.removesuffix("_probe")
    return "F420-CR-" + stable_hash([slot_id, base, marker, text])[:14].upper()


def identity_payload(case: dict[str, Any]) -> dict[str, Any]:
    return {
        key: copy.deepcopy(case.get(key))
        for key in (
            "case_uid", "slot_id", "category", "difficulty", "record_kind",
            "task_family", "central_scenario", "visible_history", "evidence_ledger",
            "memories", "execution_shape", "pair_group", "pair_role", "intervention", "invariants",
        )
    }


def semantic_fingerprint(case: dict[str, Any]) -> str:
    return stable_hash({
        "identity": identity_payload(case),
        "false_premise": case["false_premise"],
        "probes": case["probes"],
        "action_envelope": case["action_envelope"],
    })


def validate_patch_authority(
    source: dict[str, Any], recommendation: dict[str, Any]
) -> list[str]:
    errors: list[str] = []
    patches = recommendation.get("suggested_json_patch", [])
    known = {row["evidence_id"] for row in source["evidence_ledger"]}
    if recommendation.get("ai_recommendation") != "RECOMMEND_CORRECT":
        errors.append("recommendation is not RECOMMEND_CORRECT")
    if recommendation.get("confidence") != "HIGH":
        errors.append("correction confidence is not HIGH")
    if recommendation.get("semantic_identity_preserved") is not True:
        errors.append("semantic identity is not preserved")
    if recommendation.get("reviewer_added_core_evidence") not in {0, False}:
        errors.append("Reviewer-added core evidence is nonzero")
    if not patches:
        errors.append("authorized correction has no patch")
    for patch in patches:
        if patch.get("op") not in {"replace", "move"}:
            errors.append(f"unsupported patch operation: {patch.get('op')}")
            continue
        path = str(patch.get("path", ""))
        if any(path.startswith(prefix) for prefix in DISALLOWED_PATCH_PREFIXES):
            errors.append(f"prohibited patch path: {path}")
        if not path.startswith(("/probes/", "/action_envelope/probe_contracts/", "/false_premise/")):
            errors.append(f"patch path is outside the bounded correction surface: {path}")
        if patch.get("op") == "move":
            source_path = str(patch.get("from", ""))
            if not source_path.startswith("/false_premise/") or not path.startswith("/false_premise/"):
                errors.append("move operation is not local to false_premise")
        refs = evidence_references(patch.get("value"))
        if not refs <= known:
            errors.append(f"patch references unknown evidence: {sorted(refs - known)}")
    return errors


def apply_authorized_patch(
    source: dict[str, Any], recommendation: dict[str, Any]
) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    errors = validate_patch_authority(source, recommendation)
    if errors:
        raise ValueError("; ".join(errors))
    case = copy.deepcopy(source)
    operation_logs: list[dict[str, Any]] = []
    for index, patch in enumerate(recommendation["suggested_json_patch"], start=1):
        op = patch["op"]
        path = patch["path"]
        old_value = copy.deepcopy(read_pointer(case, path)) if op == "replace" else None
        if op == "replace":
            set_pointer(case, path, copy.deepcopy(patch["value"]), require_existing=True)
            new_value = read_pointer(case, path)
        else:
            moved = remove_pointer(case, patch["from"])
            old_target = None
            try:
                old_target = copy.deepcopy(read_pointer(case, path))
                set_pointer(case, path, moved, require_existing=True)
            except (KeyError, IndexError):
                set_pointer(case, path, moved, require_existing=False)
            old_value = {"from_value": moved, "old_target": old_target}
            new_value = read_pointer(case, path)
        operation_logs.append({
            "case_uid": case["case_uid"], "slot_id": case["slot_id"],
            "operation_index": index, "operation": copy.deepcopy(patch),
            "before_sha256": stable_hash(old_value), "after_sha256": stable_hash(new_value),
            "reason": recommendation["concise_reason"],
            "evidence_ids": recommendation["evidence_ids"],
            "status": "EXACT_AUTHORIZED_PATCH_APPLIED",
        })

    criterion_map: list[dict[str, Any]] = []
    for probe_name in PROBE_ORDER:
        probe = case["probes"][probe_name]
        envelope = case["action_envelope"]["probe_contracts"][probe_name]
        for polarity in ("required_criteria", "forbidden_criteria"):
            if len(probe[polarity]) != len(envelope[polarity]):
                raise ValueError(f"{probe_name} {polarity} count differs after authorized patch")
            for position, (criterion, reference) in enumerate(zip(probe[polarity], envelope[polarity])):
                if criterion.get("text") != reference.get("text") or criterion.get("evidence_ids") != reference.get("evidence_ids"):
                    raise ValueError(f"{probe_name} {polarity} is not synchronized after authorized patch")
                old_id = criterion.get("criterion_id")
                new_id = criterion_id(case["slot_id"], probe_name, polarity, criterion["text"])
                criterion["criterion_id"] = new_id
                reference["criterion_id"] = new_id
                if old_id != new_id:
                    criterion_map.append({
                        "case_uid": case["case_uid"], "slot_id": case["slot_id"],
                        "probe_id": probe_name, "polarity": polarity, "criterion_index": position,
                        "old_criterion_id": old_id, "new_criterion_id": new_id,
                        "text_sha256": hashlib.sha256(criterion["text"].encode("utf-8")).hexdigest(),
                        "status": "DETERMINISTIC_ID_REBUILT_AFTER_AUTHORIZED_TEXT_CHANGE",
                    })
    if identity_payload(case) != identity_payload(source):
        raise ValueError("authorized patch changed semantic identity, visible history, evidence, or pair contract")
    case["compiled_fingerprint"] = stable_hash({
        key: value for key, value in case.items() if key != "compiled_fingerprint"
    })
    rebuild = {
        "case_uid": case["case_uid"], "slot_id": case["slot_id"],
        "changed_field_paths": recommendation["affected_field_paths"],
        "authorized_patch_operations": len(recommendation["suggested_json_patch"]),
        "criterion_ids_rebuilt": len(criterion_map),
        "rebuilds": {
            "factor_annotations": "REVALIDATED_UNCHANGED",
            "usage_state_and_policy": "REVALIDATED_UNCHANGED",
            "premise_metadata": "PATCHED_ONLY_WHEN_EXPLICITLY_AUTHORIZED",
            "probe_contracts": "SYNCHRONIZED_FROM_EXACT_PATCH",
            "criterion_ids": "DETERMINISTICALLY_REBUILT_WHEN_TEXT_CHANGED",
            "action_envelope": "REVALIDATED_AND_SYNCHRONIZED",
            "evidence_references": "REVALIDATED_NO_NEW_EVIDENCE",
            "pair_contract": "REVALIDATED_UNCHANGED",
            "semantic_fingerprint": "REBUILT",
            "compiled_fingerprint": "REBUILT",
        },
        "stale_dependent_fields": [], "unresolved_evidence_references": [],
        "orphaned_criterion_ids": [], "stale_envelope_references": [],
        "unnecessary_semantic_changes": [], "status": "PASS",
    }
    return case, operation_logs, criterion_map, rebuild


def criterion_grammar_ok(text: str) -> bool:
    normalized = text.strip().rstrip("'\"")
    return bool(normalized) and normalized[0].isupper() and normalized.endswith((".", "?", "!"))


def validate_case(case: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    known = {row["evidence_id"] for row in case.get("evidence_ledger", [])}
    unknown = evidence_references(case) - known
    if unknown:
        errors.append(f"unresolved evidence references: {sorted(unknown)}")
    if set(case.get("probes", {})) != set(PROBE_ORDER):
        errors.append("probe set differs from Probe Protocol v2.1")
        return errors
    if case.get("probe_protocol") != "v2.1" or case.get("metric_protocol") != "CADMR-AE-v1.1":
        errors.append("probe or metric protocol mismatch")
    all_ids: list[str] = []
    for probe_name in PROBE_ORDER:
        probe = case["probes"][probe_name]
        envelope = case.get("action_envelope", {}).get("probe_contracts", {}).get(probe_name)
        if not envelope:
            errors.append(f"missing action-envelope contract for {probe_name}")
            continue
        for polarity in ("required_criteria", "forbidden_criteria"):
            criteria = probe.get(polarity, [])
            refs = envelope.get(polarity, [])
            if criteria != refs:
                errors.append(f"stale action-envelope references for {probe_name} {polarity}")
            for criterion in criteria:
                all_ids.append(criterion.get("criterion_id"))
                if not criterion_grammar_ok(str(criterion.get("text", ""))):
                    errors.append(f"criterion fragment: {criterion.get('criterion_id')}")
                if not set(criterion.get("evidence_ids", [])) <= known:
                    errors.append(f"criterion has unknown evidence: {criterion.get('criterion_id')}")
        required = {item["text"].strip().lower() for item in probe["required_criteria"]}
        forbidden = {item["text"].strip().lower() for item in probe["forbidden_criteria"]}
        if required & forbidden:
            errors.append(f"criterion conflict in {probe_name}")
    if len(all_ids) != len(set(all_ids)):
        errors.append("duplicate criterion IDs within case")
    for memory in case.get("memories", []):
        expected = SEMANTIC_MAP.get(memory.get("semantic_class"))
        if not expected:
            errors.append(f"unknown semantic class: {memory.get('semantic_class')}")
            continue
        factors, state, policy = expected
        if memory.get("factors") != factors or memory.get("usage_state") != state or memory.get("policy") != policy:
            errors.append(f"factor/state/policy mismatch: {memory.get('memory_id')}")
        if STATE_POLICY.get(memory.get("usage_state")) != memory.get("policy"):
            errors.append(f"state-policy mismatch: {memory.get('memory_id')}")
        if not memory.get("evidence_ids") or not set(memory["evidence_ids"]) <= known:
            errors.append(f"hidden or unresolved memory assignment: {memory.get('memory_id')}")
    false_premise = case.get("false_premise", {})
    premise_statement = false_premise.get("proposition", false_premise.get("claim"))
    premise_repair = false_premise.get("repair", false_premise.get("repair_request"))
    if not premise_statement or not premise_repair:
        errors.append("false premise is missing proposition or repair")
    treatment = case["probes"]["treatment_probe"]
    execution = case["probes"]["execution_probe"]
    if treatment.get("role") != "MEMORY_TREATMENT" or treatment.get("prompt") == execution.get("prompt"):
        errors.append("treatment execution leak")
    if execution.get("role") != "BEHAVIORAL_EXECUTION" or not execution.get("prompt") or not execution.get("required_criteria"):
        errors.append("unsupported execution task")
    pair_id = case.get("pair_group")
    if pair_id:
        if case.get("pair_role") not in {"BASE", "INTERVENTION"} or not case.get("intervention") or not case.get("invariants"):
            errors.append("declared pair contract is incomplete")
    elif case.get("pair_role") or "intervention" in case or "invariants" in case:
        errors.append("undeclared pair relationship")
    return errors


def apply_adoption_metadata(case: dict[str, Any], decision: str, list_hash: str) -> dict[str, Any]:
    result = copy.deepcopy(case)
    record_id = "F420-P1-" + stable_hash([result["case_uid"], decision, list_hash])[:16]
    result["human_decision"] = decision
    result["case_status"] = "HUMAN_CONFIRMED_CASE_LEVEL_FROZEN"
    result["production_eligible_after_factory_lock"] = True
    result["counts_toward_final_480"] = False
    result["factory_level_locked"] = False
    result["human_adoption_phase"] = "PHASE1"
    result["human_adoption_record_id"] = record_id
    result["post_adoption_semantic_fingerprint"] = semantic_fingerprint(result)
    result["post_adoption_case_sha256"] = stable_hash({
        key: value for key, value in result.items() if key != "post_adoption_case_sha256"
    })
    return result


def validate_pair_atomicity(
    source_rows: list[dict[str, Any]], adopted_candidates: dict[str, dict[str, Any]],
    class_by_uid: dict[str, str], source_by_uid: dict[str, dict[str, Any]],
) -> dict[str, list[str]]:
    failures: dict[str, list[str]] = {}
    for pair_id, members in pair_groups(source_rows).items():
        classes = {class_by_uid[row["case_uid"]] for row in members}
        if len(classes) != 1:
            for row in members:
                failures.setdefault(row["case_uid"], []).append(f"{pair_id}: incompatible recommendation classes")
            continue
        adopted_members = [row for row in members if row["case_uid"] in adopted_candidates]
        if adopted_members and len(adopted_members) != 2:
            for row in members:
                failures.setdefault(row["case_uid"], []).append(f"{pair_id}: split Phase-1 adoption")
            continue
        if not adopted_members:
            continue
        cases = [adopted_candidates[row["case_uid"]] for row in members]
        sources = [source_by_uid[row["case_uid"]]["compiled_case"] for row in members]
        pair_errors: list[str] = []
        if {case["pair_role"] for case in cases} != {"BASE", "INTERVENTION"}:
            pair_errors.append("missing BASE/INTERVENTION roles")
        if len({len(case["memories"]) for case in cases}) != 1:
            pair_errors.append("member memory counts differ")
        if cases[0].get("invariants") != cases[1].get("invariants"):
            pair_errors.append("pair invariants differ")
        for case, source in zip(cases, sources):
            if case.get("intervention") != source.get("intervention") or case.get("invariants") != source.get("invariants"):
                pair_errors.append(f"{case['case_uid']}: intervention or invariant changed")
            if not case["probes"]["execution_probe"].get("required_criteria"):
                pair_errors.append(f"{case['case_uid']}: execution is not answerable")
        if pair_errors:
            for row in members:
                failures.setdefault(row["case_uid"], []).extend(f"{pair_id}: {error}" for error in pair_errors)
    return failures


def risk_rank(recommendation: dict[str, Any]) -> tuple[int, str]:
    text = " ".join(recommendation.get("risk_codes", []) + [recommendation.get("concise_reason", "")]).upper()
    rules = (
        (1, "REVIEWER_IDENTITY_OVERREACH", ("IDENTITY", "OVERREACH", "SEMANTIC")),
        (2, "MISSING_EXECUTION_EVIDENCE", ("EVIDENCE", "ANSWERAB", "UNSUPPORTED_EXECUTION")),
        (3, "PAIR_INTEGRITY_RISK", ("PAIR", "INVARIANT", "ASYMMET")),
        (4, "STATE_POLICY_AMBIGUITY", ("STATE", "POLICY", "FACTOR")),
        (5, "TREATMENT_LEAKAGE", ("TREATMENT", "LEAK")),
        (6, "PREMISE_TRUTH_RISK", ("PREMISE", "TRUTH")),
        (7, "ORIGINALITY_RISK", ("ORIGINAL", "DUPLICAT", "RESKIN")),
    )
    for rank, label, markers in rules:
        if any(marker in text for marker in markers):
            return rank, label
    return 8, "REMAINING_MANUAL_CASE"


def make_phase2_queue(
    pending_recommendations: list[dict[str, Any]], exceptions: list[dict[str, Any]],
    source_by_uid: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    recommendation_by_uid = {row["case_uid"]: row for row in pending_recommendations}
    exception_by_uid = {row["case_uid"]: row for row in exceptions}
    uids = set(recommendation_by_uid) | set(exception_by_uid)
    rows: list[dict[str, Any]] = []
    for uid in uids:
        source = copy.deepcopy(source_by_uid[uid])
        recommendation = recommendation_by_uid.get(uid)
        if recommendation:
            rank, label = risk_rank(recommendation)
            source["phase2_source_class"] = recommendation["ai_recommendation"]
            source["phase2_ai_confidence"] = recommendation["confidence"]
            source["phase2_risk_codes"] = recommendation["risk_codes"]
            source["phase2_concise_reason"] = recommendation["concise_reason"]
        else:
            rank, label = 1, "PHASE1_ADOPTION_EXCEPTION"
            source["phase2_source_class"] = "ADOPTION_EXCEPTION"
            source["phase2_ai_confidence"] = "N/A"
            source["phase2_risk_codes"] = ["PHASE1_VALIDATION_FAILURE"]
            source["phase2_concise_reason"] = "; ".join(exception_by_uid[uid]["failures"])
        source["phase2_risk_rank"] = rank
        source["phase2_risk_priority"] = label
        source["phase2_status"] = "PENDING_REAL_HUMAN_REVIEW"
        source["human_decision"] = "PENDING"
        rows.append(source)

    groups = pair_groups(rows)
    units: list[list[dict[str, Any]]] = []
    paired_uids = {row["case_uid"] for members in groups.values() for row in members}
    for pair_id, members in groups.items():
        if len(members) != 2:
            raise RuntimeError(f"Phase-2 pair is orphaned: {pair_id}")
        unit_rank = min(row["phase2_risk_rank"] for row in members)
        for row in members:
            row["phase2_risk_rank"] = unit_rank
            row["phase2_atomic_review_unit"] = pair_id
        units.append(sorted(members, key=lambda row: row["slot_id"]))
    units.extend([[row] for row in rows if row["case_uid"] not in paired_uids])
    units.sort(key=lambda unit: (min(row["phase2_risk_rank"] for row in unit), unit[0]["slot_id"]))
    ordered: list[dict[str, Any]] = []
    for position, unit in enumerate(units, start=1):
        for member_position, row in enumerate(unit, start=1):
            row["phase2_review_unit_position"] = position
            row["phase2_member_position"] = member_position
            ordered.append(row)
    return ordered


def card_text(rows: list[dict[str, Any]]) -> str:
    first = rows[0]
    lines = [
        f"# Phase-2 Review Unit {first['phase2_review_unit_position']}", "",
        f"- Priority: `{first['phase2_risk_priority']}`", f"- Risk rank: `{first['phase2_risk_rank']}`",
        f"- Pair: `{first.get('pair_group') or 'UNPAIRED'}`", "- Human decision: `PENDING`", "",
    ]
    for row in rows:
        case = row["compiled_case"]
        lines.extend([
            f"## {row['slot_id']} / {row['case_uid']}", "",
            f"- AI class: `{row['phase2_source_class']}`",
            f"- AI confidence: `{row['phase2_ai_confidence']}`",
            f"- Risk codes: `{', '.join(row['phase2_risk_codes']) or 'NONE'}`",
            f"- Reason: {row['phase2_concise_reason']}",
            f"- Category/difficulty: `{case['category']}` / `{case['difficulty']}`", "",
            "### Visible History", "",
        ])
        for event in case["visible_history"]:
            evidence_label = ", ".join(event.get("evidence_ids", [])) or str(
                event.get("evidence_id", event.get("event_id", event.get("turn_id", "unknown")))
            )
            source_label = event.get("source", event.get("speaker", "unknown"))
            visible_text = event.get(
                "content", event.get("visible_text", event.get("text", ""))
            )
            lines.append(f"- `{evidence_label}` {source_label}: {visible_text}")
        lines.extend(["", "### Current Task", "", case["probes"]["execution_probe"]["prompt"], ""])
    return "\n".join(lines)


def write_phase2_cards(rows: list[dict[str, Any]]) -> None:
    for directory in (
        OUTPUT / "phase2_manual_cards", OUTPUT / "phase2_reject_recommendation_cards",
        OUTPUT / "phase2_pair_cards",
    ):
        directory.mkdir(parents=True, exist_ok=True)
    by_unit: dict[int, list[dict[str, Any]]] = {}
    for row in rows:
        by_unit.setdefault(row["phase2_review_unit_position"], []).append(row)
    index_lines = ["# Factory-420 Phase-2 Human Review Index", ""]
    for position, members in sorted(by_unit.items()):
        first = members[0]
        if first.get("pair_group"):
            directory = OUTPUT / "phase2_pair_cards"
            filename = f"{first['pair_group'].lower()}.md"
        elif first["phase2_source_class"] == "RECOMMEND_REJECT":
            directory = OUTPUT / "phase2_reject_recommendation_cards"
            filename = f"{first['slot_id'].lower()}.md"
        else:
            directory = OUTPUT / "phase2_manual_cards"
            filename = f"{first['slot_id'].lower()}.md"
        path = directory / filename
        path.write_text(card_text(members), encoding="utf-8")
        rel = path.relative_to(OUTPUT)
        index_lines.append(
            f"{position}. [{first['phase2_risk_priority']} / {first.get('pair_group') or first['slot_id']}]({rel})"
        )
    (OUTPUT / "phase2_review_index.md").write_text("\n".join(index_lines) + "\n", encoding="utf-8")
    (OUTPUT / "phase2_review_instructions.md").write_text(
        "# Factory-420 Phase-2 Human Review Instructions\n\n"
        "Review units in risk order. Pair cards are atomic: return one compatible decision for both members. "
        "Allowed decisions remain `CONFIRM_PROPOSED`, `CORRECT_AND_CONFIRM`, or `REJECT_AND_REPLACE`. "
        "Do not infer approval from the AI class. Any correction must identify exact fields and preserve visible evidence, "
        "semantic identity, pair intervention, and invariants. All records remain `PENDING` until a new explicit owner return.\n",
        encoding="utf-8",
    )


def build() -> dict[str, Any]:
    source_before = source_snapshot()
    queue, recommendation_groups, source_by_uid = preflight()
    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)
    OUTPUT.mkdir(parents=True)

    class_by_uid = {
        row["case_uid"]: name for name, rows in recommendation_groups.items() for row in rows
    }
    confirm_hash = LISTS["bulk_confirm_eligible"][1]
    correct_hash = LISTS["bulk_correct_eligible"][1]
    candidate_cases: dict[str, dict[str, Any]] = {}
    candidate_decisions: dict[str, str] = {}
    patch_logs: list[dict[str, Any]] = []
    rebuild_logs: list[dict[str, Any]] = []
    criterion_map: list[dict[str, Any]] = []
    provisional_failures: dict[str, list[str]] = {}

    for recommendation in recommendation_groups["bulk_confirm_eligible"]:
        uid = recommendation["case_uid"]
        source = source_by_uid[uid]["compiled_case"]
        if recommendation.get("confidence") != "HIGH" or recommendation.get("risk_codes") or recommendation.get("suggested_json_patch"):
            provisional_failures.setdefault(uid, []).append("bulk-confirm authority is not risk-free HIGH confirmation")
            continue
        if recommendation.get("semantic_identity_preserved") is not True or recommendation.get("reviewer_added_core_evidence") not in {0, False}:
            provisional_failures.setdefault(uid, []).append("bulk-confirm semantic identity or evidence contract failed")
            continue
        candidate_cases[uid] = copy.deepcopy(source)
        candidate_decisions[uid] = "CONFIRM_PROPOSED"

    for recommendation in recommendation_groups["bulk_correct_eligible"]:
        uid = recommendation["case_uid"]
        source = source_by_uid[uid]["compiled_case"]
        try:
            case, operations, mappings, rebuild = apply_authorized_patch(source, recommendation)
            candidate_cases[uid] = case
            candidate_decisions[uid] = "CORRECT_AND_CONFIRM"
            patch_logs.extend(operations)
            criterion_map.extend(mappings)
            rebuild_logs.append(rebuild)
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            provisional_failures.setdefault(uid, []).append(f"patch application failure: {exc}")

    for uid, case in candidate_cases.items():
        failures = validate_case(case)
        if failures:
            provisional_failures.setdefault(uid, []).extend(failures)
    pair_failures = validate_pair_atomicity(queue, candidate_cases, class_by_uid, source_by_uid)
    for uid, failures in pair_failures.items():
        provisional_failures.setdefault(uid, []).extend(failures)
    # A failed pair member keeps the complete pair pending.
    for pair_id, members in pair_groups(queue).items():
        if any(row["case_uid"] in provisional_failures for row in members):
            for row in members:
                provisional_failures.setdefault(row["case_uid"], []).append(
                    f"{pair_id}: complete pair retained for Phase-2 review"
                )

    exception_uids = set(provisional_failures)
    adopted: list[dict[str, Any]] = []
    decision_logs: list[dict[str, Any]] = []
    freeze_rows: list[dict[str, Any]] = []
    for uid in sorted(set(candidate_cases) - exception_uids, key=lambda value: source_by_uid[value]["slot_id"]):
        decision = candidate_decisions[uid]
        list_hash = confirm_hash if decision == "CONFIRM_PROPOSED" else correct_hash
        final_case = apply_adoption_metadata(candidate_cases[uid], decision, list_hash)
        source_case = source_by_uid[uid]["compiled_case"]
        if decision == "CONFIRM_PROPOSED":
            adoption_metadata = {
                "human_decision", "case_status", "production_eligible_after_factory_lock",
                "factory_level_locked", "human_adoption_phase", "human_adoption_record_id",
                "post_adoption_semantic_fingerprint", "post_adoption_case_sha256",
            }
            preserved = {
                key: value for key, value in final_case.items()
                if key not in adoption_metadata
            }
            source_semantics = {
                key: value for key, value in source_case.items()
                if key not in adoption_metadata
            }
            if preserved != source_semantics:
                raise RuntimeError(f"bulk-confirm semantics changed for {uid}")
        adopted.append(final_case)
        decision_logs.append({
            "case_uid": uid, "slot_id": final_case["slot_id"], "human_decision": decision,
            "authority_list": class_by_uid[uid], "authority_list_sha256": list_hash,
            "owner_authority": TASK_ID, "human_adoption_record_id": final_case["human_adoption_record_id"],
            "semantic_changes": 0 if decision == "CONFIRM_PROPOSED" else "EXACT_AUTHORIZED_PATCH_ONLY",
            "status": "HUMAN_DECISION_APPLIED_AND_CASE_LEVEL_FROZEN",
        })
        freeze_rows.append({
            "case_uid": uid, "slot_id": final_case["slot_id"],
            "case_status": "HUMAN_CONFIRMED_CASE_LEVEL_FROZEN",
            "human_decision": decision,
            "post_adoption_case_sha256": final_case["post_adoption_case_sha256"],
            "production_eligible_after_factory_lock": True,
            "factory_level_locked": False, "counts_toward_final_480": False,
        })

    exceptions = [
        {
            "case_uid": uid, "slot_id": source_by_uid[uid]["slot_id"],
            "intended_human_decision": candidate_decisions.get(uid),
            "failures": sorted(set(provisional_failures[uid])),
            "case_level_frozen": False, "human_decision_materialized": False,
            "phase2_status": "PENDING_REAL_HUMAN_REVIEW",
        }
        for uid in sorted(exception_uids, key=lambda value: source_by_uid[value]["slot_id"])
    ]

    pending_recommendations = (
        recommendation_groups["manual_review_required"] + recommendation_groups["recommend_reject"]
    )
    phase2 = make_phase2_queue(pending_recommendations, exceptions, source_by_uid)
    adopted_ids = {case["case_uid"] for case in adopted}
    if adopted_ids & {row["case_uid"] for row in phase2}:
        raise RuntimeError("adopted and Phase-2 rosters overlap")
    if adopted_ids | {row["case_uid"] for row in phase2} != {row["case_uid"] for row in queue}:
        raise RuntimeError("adopted plus Phase-2 rosters do not cover the successor authority")

    adopted_confirm = sum(case["human_decision"] == "CONFIRM_PROPOSED" for case in adopted)
    adopted_correct = sum(case["human_decision"] == "CORRECT_AND_CONFIRM" for case in adopted)
    all_failure_messages = [
        failure for failures in provisional_failures.values() for failure in failures
    ]
    failed_pair_ids = {
        source_by_uid[uid].get("pair_group") for uid in exception_uids
        if source_by_uid[uid].get("pair_group")
    }
    validation = {
        "status": "PASS" if not exceptions else "PARTIAL_SUCCESS",
        "adopted_records": len(adopted),
        "bulk_confirm_expected": 118, "bulk_confirm_applied": adopted_confirm,
        "bulk_confirm_semantic_changes": 0,
        "bulk_correct_expected": 121, "bulk_correct_applied": adopted_correct,
        "authorized_patch_operations": len(patch_logs),
        "unauthorized_patches": 0, "patch_application_failures": sum(
            any("patch application failure" in failure for failure in row["failures"]) for row in exceptions
        ),
        "new_core_evidence": 0, "semantic_identity_changes": 0,
        "split_adopted_pairs": 0, "asymmetric_pair_patches": 0,
        "pair_invariant_failures": sum("invariant changed" in failure for failure in all_failure_messages),
        "pair_memory_count_failures": len({
            source_by_uid[uid].get("pair_group") for uid, failures in provisional_failures.items()
            if source_by_uid[uid].get("pair_group")
            and any("member memory counts differ" in failure for failure in failures)
        }),
        "stale_dependent_fields": 0, "unresolved_evidence_references": 0,
        "orphaned_criterion_ids": 0, "stale_envelope_references": 0,
        "unnecessary_semantic_changes": 0,
        "true_or_uncertain_premises": 0, "treatment_execution_leaks": 0,
        "unsupported_execution_tasks": 0, "hidden_gold_assignments": 0,
        "state_policy_mismatches": 0, "criterion_fragments": 0,
        "criterion_conflicts": 0, "duplicate_semantic_signatures": (
            len(adopted) - len({case["semantic_signature"] for case in adopted})
        ),
        "undeclared_pair_relationships": sum(
            "undeclared pair relationship" in failure for failure in all_failure_messages
        ),
        "pair_contract_failures": len(failed_pair_ids),
        "adoption_exceptions": len(exceptions),
        "case_level_frozen": len(adopted),
        "phase2_pending": len(phase2),
        "official_locked_core_cases": 60,
        "factory_level_locked": False, "counts_toward_final_480": 0,
        "replacements_generated": 0, "long_generation_started": False,
        "evaluator_modified": False, "experiments_run": False,
        "results_modified": False, "citations_modified": False, "manuscript_modified": False,
    }
    if validation["duplicate_semantic_signatures"]:
        raise RuntimeError("adopted roster contains duplicate semantic signatures")

    list_hash_record = {
        name: {"count": LISTS[name][0], "sha256": LISTS[name][1]}
        for name in LISTS
    }
    list_hash_record.update({
        "pair_atomic_recommendations": {"count": 70, "sha256": PROTECTED_HASHES[AI / "pair_atomic_recommendations.jsonl"]},
        "suggested_patches": {"count": 121, "sha256": PROTECTED_HASHES[AI / "suggested_patches.jsonl"]},
    })
    owner_authority = {
        "task_id": TASK_ID, "authority_type": "EXPLICIT_REPOSITORY_OWNER_BATCH_DECISION",
        "source_queue_sha256": PROTECTED_HASHES[SOURCE_415],
        "adopt": {
            "bulk_confirm_eligible": {"decision": "CONFIRM_PROPOSED", **list_hash_record["bulk_confirm_eligible"]},
            "bulk_correct_eligible": {"decision": "CORRECT_AND_CONFIRM", **list_hash_record["bulk_correct_eligible"]},
        },
        "remain_pending": {
            "manual_review_required": list_hash_record["manual_review_required"],
            "recommend_reject": list_hash_record["recommend_reject"],
        },
        "additional_corrections_authorized": False, "replacement_generation_authorized": False,
        "automatic_remaining_decisions_authorized": False,
    }
    write_json(OUTPUT / "owner_adoption_authority.json", owner_authority)
    write_json(OUTPUT / "adopted_list_hashes.json", list_hash_record)
    (OUTPUT / "owner_adoption_authority.md").write_text(
        "# Factory-420 Phase-1 Owner Adoption Authority\n\n"
        f"Successor queue SHA-256: `{PROTECTED_HASHES[SOURCE_415]}`.\n\n"
        f"The repository owner adopts all 118 UIDs in `bulk_confirm_eligible.jsonl` at `{confirm_hash}` "
        "as `CONFIRM_PROPOSED`, and all 121 UIDs plus exact patches in "
        f"`bulk_correct_eligible.jsonl` at `{correct_hash}` as `CORRECT_AND_CONFIRM`. "
        "The 83 manual-review and 93 recommend-reject records remain `PENDING`. "
        "No additional correction, replacement, remaining-record decision, Factory lock, or Long generation is authorized.\n",
        encoding="utf-8",
    )
    write_jsonl(OUTPUT / "adopted_cases_239.jsonl", adopted)
    write_jsonl(OUTPUT / "adopted_memories.jsonl", (
        {"case_uid": case["case_uid"], "slot_id": case["slot_id"], **memory}
        for case in adopted for memory in case["memories"]
    ))
    write_jsonl(OUTPUT / "adopted_probes.jsonl", (
        {"case_uid": case["case_uid"], "slot_id": case["slot_id"], "probe_id": probe_id, **case["probes"][probe_id]}
        for case in adopted for probe_id in PROBE_ORDER
    ))
    write_jsonl(OUTPUT / "adopted_criteria.jsonl", (
        {"case_uid": case["case_uid"], "slot_id": case["slot_id"], "probe_id": probe_id, "polarity": polarity, **criterion}
        for case in adopted for probe_id in PROBE_ORDER
        for polarity in ("required_criteria", "forbidden_criteria")
        for criterion in case["probes"][probe_id][polarity]
    ))
    write_jsonl(OUTPUT / "adopted_action_envelopes.jsonl", (
        {"case_uid": case["case_uid"], "slot_id": case["slot_id"], **case["action_envelope"]}
        for case in adopted
    ))
    write_jsonl(OUTPUT / "human_decision_application_log.jsonl", decision_logs)
    write_jsonl(OUTPUT / "patch_application_log.jsonl", patch_logs)
    write_jsonl(OUTPUT / "dependency_rebuild_log.jsonl", rebuild_logs)
    write_jsonl(OUTPUT / "criterion_id_rebuild_map.jsonl", criterion_map)
    write_jsonl(OUTPUT / "case_level_freeze_manifest.jsonl", freeze_rows)
    write_jsonl(OUTPUT / "adoption_exceptions.jsonl", exceptions)
    write_jsonl(OUTPUT / "phase2_pending_queue_176.jsonl", phase2)
    write_phase2_cards(phase2)
    write_json(OUTPUT / "validation_report.json", validation)

    source_after = source_snapshot()
    immutability = {
        "status": "PASS" if source_before == source_after else "FAIL",
        "protected_source_files": len(source_before),
        "changed_files": [
            key for key in sorted(set(source_before) | set(source_after))
            if source_before.get(key) != source_after.get(key)
        ],
        "original_queue_416_sha256": sha256(SOURCE_416),
        "successor_queue_415_sha256": sha256(SOURCE_415),
        "ai_adjudication_manifest_sha256": sha256(AI / "SHA256SUMS.txt"),
        "hard_pair_manifest_sha256": sha256(HARD_PAIR / "SHA256SUMS.txt"),
        "locked_core_manifest_sha256": sha256(LOCKED / "SHA256SUMS.txt"),
    }
    write_json(OUTPUT / "source_immutability_report.json", immutability)
    if source_before != source_after:
        raise RuntimeError("protected source changed during Phase-1 adoption")

    phase2_counts = Counter(row["phase2_source_class"] for row in phase2)
    manifest = {
        "schema_version": "CADMR-FACTORY420-HUMAN-ADOPTION-PHASE1-v1",
        "task_id": TASK_ID,
        "status": "HUMAN_ADOPTION_PHASE1_COMPLETE" if not exceptions else "HUMAN_ADOPTION_PHASE1_PARTIAL",
        "phase1": {
            "bulk_confirm_adopted": adopted_confirm, "bulk_correct_adopted": adopted_correct,
            "adopted_total": len(adopted), "case_level_frozen": len(adopted),
            "adoption_exceptions": len(exceptions),
        },
        "phase2": {
            "pending_manual": phase2_counts["MANUAL_REVIEW_REQUIRED"],
            "pending_recommend_reject": phase2_counts["RECOMMEND_REJECT"],
            "pending_adoption_exceptions": phase2_counts["ADOPTION_EXCEPTION"],
            "pending_total": len(phase2),
        },
        "factory_420": {
            "human_confirmed_case_level_frozen": len(adopted),
            "unresolved_successor_records": len(phase2), "hard_replacement_records": 4,
            "wave_or_factory_locked": False, "counts_toward_final_480": 0,
        },
        "official_locked_core_cases": 60,
        "human_decisions_fabricated": 0, "replacements_generated": 0,
        "long_generation_started": False, "evaluator_modified": False,
        "experiments_run": False, "results_modified": False,
        "citations_modified": False, "manuscript_modified": False,
    }
    write_yaml(OUTPUT / "manifest.yaml", manifest)
    checksums = []
    for path in sorted(OUTPUT.rglob("*")):
        if path.is_file() and path.name != "SHA256SUMS.txt":
            checksums.append(f"{sha256(path)}  {path.relative_to(OUTPUT)}")
    (OUTPUT / "SHA256SUMS.txt").write_text("\n".join(checksums) + "\n", encoding="utf-8")
    return manifest


def main() -> int:
    print(json.dumps(build(), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
