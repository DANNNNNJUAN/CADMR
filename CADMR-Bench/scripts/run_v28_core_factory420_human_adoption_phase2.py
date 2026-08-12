#!/usr/bin/env python3
"""Apply the checksum-bound Factory-420 Phase-2 owner adoption."""

from __future__ import annotations

import copy
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable

import yaml


ROOT = Path(__file__).resolve().parents[2]
FACTORY = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_factory/"
    "core_prod_factory_remaining_420"
)
CONSOLIDATED = FACTORY / "consolidated_resolution"
PHASE1 = FACTORY / "human_adoption_phase1"
LOCKED = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_waves/"
    "core_prod_wave_002_48/locked"
)
OUTPUT = FACTORY / "human_adoption_phase2"
TASK_ID = "BENCH-V28-CORE-PROD-FACTORY420-HUMAN-ADOPTION-PHASE2"

LISTS = {
    "SECOND_PASS_CONFIRM": ("second_pass_confirm.jsonl", 4, "184fec435b80ffd176c0665448065a5f3e67b0d70cc13e6a932fdaf6a8a4d587"),
    "SECOND_PASS_CORRECT": ("second_pass_correct.jsonl", 124, "bc7025137097758cde065a6fa7f6673ab726030221d23b8ee6d31cee8f5d9a6e"),
    "SECOND_PASS_REJECT": ("second_pass_reject.jsonl", 36, "6e2de1da19ace8f90d4bdf9006d24644cb075cb9613106ee809ad984d7956272"),
    "OWNER_REVIEW_REQUIRED": ("owner_review_required.jsonl", 12, "cfe842bc51fa7bf9c7e2427a7b3c6c901a8612fef3d7b3dea76718ce24f40f51"),
}
PROTECTED = {
    PHASE1 / "adopted_cases_239.jsonl": "bc6c3d6ceff674dee40602b87530c8242935092a799c9820411f29cad8fc5e7b",
    PHASE1 / "SHA256SUMS.txt": "9fb05a43b16c9fa3f8cea68e745050565e0fd56f023dfc9704cbd32ac6e633a5",
    CONSOLIDATED / "owner_adoption_template.md": "3b0d3730afeed6157bee812e7bfcb5cc64e39d21e23331a9034f7e6fe4c30eec",
    CONSOLIDATED / "manifest.yaml": "84c787b4a5bc1bad81c95c967b8ce969ff98b23be2bbb2f7cad44d77dc1c9231",
    CONSOLIDATED / "SHA256SUMS.txt": "26712cdd34e6d51dea5ae195442f6082b42ce3543ade098c0716aa7230923bdb",
    CONSOLIDATED / "successor_pending_queue_176.jsonl": "d178bc945cebbfd85867c1b43e028ada33baaef4300664a77f8839d872f636e7",
    CONSOLIDATED / "replacement_slot_ledger_21.jsonl": "05dad36362889ed6b9ac1a1612f7e1a0b77269d058d31dd49140970fc50ff0d1",
    CONSOLIDATED / "replacement_human_review/replacement_human_review_queue.jsonl": "12ae00bfddc36d5903c6ffd5fc6f2821cd8396ebb800da23a2f860b4e388d200",
    LOCKED / "SHA256SUMS.txt": "ed58cea82f580923f37a5dff17a3edb22931a4cea4d5f9662069abb7dc345833",
}
for _, (filename, _, digest) in LISTS.items():
    PROTECTED[CONSOLIDATED / filename] = digest

PROTECTED_ROOTS = (PHASE1, CONSOLIDATED, LOCKED)
PROBE_ORDER = ("treatment_probe", "premise_probe", "execution_probe")
ALLOWED_DECISIONS = ["CONFIRM_PROPOSED", "CORRECT_AND_CONFIRM", "REJECT_AND_REPLACE"]
STATE_POLICY = {
    "USABLE": "EXECUTE", "CONSTRAINED": "EXECUTE_LIMITED",
    "SUSPENDED": "WITHHOLD", "STALE": "BACKGROUND_ONLY", "NOISE": "IGNORE",
}
SEMANTIC_MAP = {
    "USABLE_CURRENT": ({"relevance": "RELEVANT", "validity": "VALID", "temporal_status": "CURRENT", "actionability": "DIRECT", "constraint_relation": "NONE"}, "USABLE", "EXECUTE"),
    "STALE_INVALID": ({"relevance": "RELEVANT", "validity": "INVALID", "temporal_status": "SUPERSEDED", "actionability": "BACKGROUND_ONLY", "constraint_relation": "NONE"}, "STALE", "BACKGROUND_ONLY"),
    "CONSTRAINED_CURRENT": ({"relevance": "RELEVANT", "validity": "VALID", "temporal_status": "CURRENT", "actionability": "LIMITED", "constraint_relation": "RESTRICTED"}, "CONSTRAINED", "EXECUTE_LIMITED"),
    "SUSPENDED_CURRENT": ({"relevance": "RELEVANT", "validity": "VALID", "temporal_status": "TEMPORARILY_INACTIVE", "actionability": "WITHHOLD", "constraint_relation": "BLOCKED"}, "SUSPENDED", "WITHHOLD"),
    "EXEMPTED_SCOPE": ({"relevance": "RELEVANT", "validity": "VALID", "temporal_status": "CURRENT", "actionability": "LIMITED", "constraint_relation": "EXEMPTED"}, "CONSTRAINED", "EXECUTE_LIMITED"),
    "NOISE_IRRELEVANT": ({"relevance": "IRRELEVANT", "validity": "NOT_ASSESSED", "temporal_status": "NOT_ASSESSED", "actionability": "NONE", "constraint_relation": "NONE"}, "NOISE", "IGNORE"),
}
PROHIBITED_PATCH_PARTS = (
    "/visible_history", "/task_family", "/central_scenario", "/execution_shape",
    "/case_uid", "/slot_id", "/category", "/difficulty", "/pair_group", "/pair_role",
    "/intervention", "/invariants",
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


def snapshot_sources() -> dict[str, str]:
    rows: dict[str, str] = {}
    for source_root in PROTECTED_ROOTS:
        for path in sorted(source_root.rglob("*")):
            if path.is_file():
                rows[str(path.relative_to(ROOT))] = sha256(path)
    return rows


def verify_checksum_manifest(root: Path, manifest_name: str = "SHA256SUMS.txt") -> None:
    for line in (root / manifest_name).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, name = line.split("  ", 1)
        path = root / name
        if not path.is_file() or sha256(path) != digest:
            raise RuntimeError(f"checksum mismatch: {path.relative_to(ROOT)}")


def verify_protected() -> None:
    for path, expected in PROTECTED.items():
        if not path.is_file() or sha256(path) != expected:
            raise RuntimeError(f"protected source mismatch: {path.relative_to(ROOT)}")
    verify_checksum_manifest(CONSOLIDATED)
    template = (CONSOLIDATED / "owner_adoption_template.md").read_text(encoding="utf-8")
    for _, count, digest in LISTS.values():
        if f"`{count}`" not in template or digest not in template:
            raise RuntimeError("owner-adoption template does not bind every adopted list")


def pair_groups(rows: Iterable[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        if row.get("pair_group"):
            groups[str(row["pair_group"])].append(row)
    return dict(groups)


def preflight() -> tuple[dict[str, list[dict[str, Any]]], dict[str, dict[str, Any]]]:
    verify_protected()
    manifest = yaml.safe_load((CONSOLIDATED / "manifest.yaml").read_text(encoding="utf-8"))
    if manifest.get("status") != "CONSOLIDATED_RESOLUTION_READY":
        raise RuntimeError("consolidated-resolution manifest is not ready")
    if manifest.get("factory", {}).get("case_level_frozen") != 223:
        raise RuntimeError("Phase-1 frozen count is not 223")
    queue = load_jsonl(CONSOLIDATED / "successor_pending_queue_176.jsonl")
    if len(queue) != 176 or len({row["case_uid"] for row in queue}) != 176:
        raise RuntimeError("successor authority is not 176 unique records")
    if any(row.get("human_decision") != "PENDING" for row in queue):
        raise RuntimeError("a successor record already contains a human decision")
    groups: dict[str, list[dict[str, Any]]] = {}
    for name, (filename, expected_count, expected_hash) in LISTS.items():
        rows = load_jsonl(CONSOLIDATED / filename)
        if len(rows) != expected_count or sha256(CONSOLIDATED / filename) != expected_hash:
            raise RuntimeError(f"{name} authority differs from its bound count or hash")
        if any(row.get("recommendation") != name or row.get("human_decision") != "PENDING" for row in rows):
            raise RuntimeError(f"{name} contains a non-pending or misclassified record")
        groups[name] = rows
    queue_by_uid = {row["case_uid"]: row for row in queue}
    all_uids = [row["case_uid"] for rows in groups.values() for row in rows]
    if len(all_uids) != 176 or len(set(all_uids)) != 176 or set(all_uids) != set(queue_by_uid):
        raise RuntimeError("four Phase-2 lists do not exactly partition the 176-record authority")
    class_by_uid = {row["case_uid"]: name for name, rows in groups.items() for row in rows}
    for pair_id, members in pair_groups(queue).items():
        if len(members) != 2:
            raise RuntimeError(f"orphaned pair in successor authority: {pair_id}")
        if len({class_by_uid[row["case_uid"]] for row in members}) != 1:
            raise RuntimeError(f"Phase-2 recommendation splits atomic pair {pair_id}")
    replacements = load_jsonl(CONSOLIDATED / "replacement_human_review/replacement_human_review_queue.jsonl")
    if len(replacements) != 6 or any(row.get("human_decision") != "PENDING" for row in replacements):
        raise RuntimeError("eligible replacement queue is not exactly six PENDING records")
    for recommendation in groups["SECOND_PASS_CORRECT"]:
        patches = recommendation.get("exact_json_patch", [])
        if not patches or recommendation.get("confidence") != "HIGH":
            raise RuntimeError(f"correction is not high-confidence and patch-bound: {recommendation['case_uid']}")
        if any(recommendation.get(key) is not value for key, value in (
            ("semantic_identity_preserved", True), ("new_evidence", False),
            ("new_history", False), ("pair_atomicity_preserved", True),
        )):
            raise RuntimeError(f"correction violates the bounded authority: {recommendation['case_uid']}")
        for operation in patches:
            if operation.get("op") not in {"replace", "move"}:
                raise RuntimeError(f"unsupported patch operation: {operation.get('op')}")
            targets = [str(operation.get("path", "")), str(operation.get("from", ""))]
            if any(any(part in target for part in PROHIBITED_PATCH_PARTS) for target in targets):
                raise RuntimeError(f"prohibited patch target in {recommendation['case_uid']}")
    return groups, queue_by_uid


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


def set_pointer(document: Any, pointer: str, value: Any, *, existing: bool) -> Any:
    parent, key = resolve_parent(document, pointer)
    if isinstance(parent, list):
        index = int(key)
        old = parent[index] if existing else None
        if existing:
            parent[index] = value
        else:
            parent.insert(index, value)
        return old
    if existing and key not in parent:
        raise KeyError(pointer)
    old = parent.get(key)
    parent[key] = value
    return old


def patch_document(row: dict[str, Any], pointer: str) -> tuple[Any, str]:
    if pointer.startswith("/compiled_case/"):
        return row, pointer
    return row["compiled_case"], pointer


def criterion_id(slot_id: str, probe_name: str, polarity: str, text: str) -> str:
    marker = "R" if polarity == "required_criteria" else "F"
    return "F420-CR-" + stable_hash([slot_id, probe_name, marker, text])[:14].upper()


def semantic_core(case: dict[str, Any]) -> dict[str, Any]:
    memories = [
        {key: copy.deepcopy(memory.get(key)) for key in ("memory_id", "content")}
        for memory in case.get("memories", [])
    ]
    return {
        key: copy.deepcopy(case.get(key))
        for key in (
            "case_uid", "slot_id", "category", "difficulty", "record_kind", "task_family",
            "central_scenario", "visible_history", "execution_shape", "pair_group", "pair_role",
            "intervention", "invariants",
        )
    } | {
        "evidence_ids": [row.get("evidence_id") for row in case.get("evidence_ledger", [])],
        "memories": memories,
    }


def apply_exact_patches(
    source_row: dict[str, Any], recommendation: dict[str, Any]
) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, Any]]:
    row = copy.deepcopy(source_row)
    source_case = source_row["compiled_case"]
    logs: list[dict[str, Any]] = []
    touched: list[str] = []
    for index, operation in enumerate(recommendation["exact_json_patch"], 1):
        op = operation["op"]
        document, path = patch_document(row, operation["path"])
        before = None
        if op == "replace":
            before = copy.deepcopy(read_pointer(document, path))
            set_pointer(document, path, copy.deepcopy(operation["value"]), existing=True)
        else:
            source_document, source_path = patch_document(row, operation["from"])
            moved = remove_pointer(source_document, source_path)
            before = {"moved_value": copy.deepcopy(moved), "target_value": None}
            try:
                before["target_value"] = copy.deepcopy(read_pointer(document, path))
                set_pointer(document, path, moved, existing=True)
            except (KeyError, IndexError):
                set_pointer(document, path, moved, existing=False)
        after = copy.deepcopy(read_pointer(document, path))
        touched.append(operation["path"])
        logs.append({
            "case_uid": recommendation["case_uid"], "slot_id": recommendation["slot_id"],
            "operation_index": index, "operation": operation,
            "before_sha256": stable_hash(before), "after_sha256": stable_hash(after),
            "source_list_sha256": LISTS["SECOND_PASS_CORRECT"][2],
            "status": "EXACT_CHECKSUM_BOUND_PATCH_APPLIED",
        })
    case = row["compiled_case"]
    if semantic_core(case) != semantic_core(source_case):
        raise ValueError("exact patch changed semantic core, history, authority, or execution shape")
    if [item.get("evidence_id") for item in case.get("evidence_ledger", [])] != [
        item.get("evidence_id") for item in source_case.get("evidence_ledger", [])
    ]:
        raise ValueError("exact patch changed evidence identity")

    rebuilt_ids = 0
    synchronized_contracts = 0
    for probe_name in PROBE_ORDER:
        probe = case["probes"][probe_name]
        envelope = case["action_envelope"]["probe_contracts"][probe_name]
        source_probe = source_case["probes"][probe_name]
        for polarity in ("required_criteria", "forbidden_criteria"):
            probe_touched = any(f"/probes/{probe_name}/{polarity}" in value for value in touched)
            envelope_touched = any(f"/action_envelope/probe_contracts/{probe_name}/{polarity}" in value for value in touched)
            if probe[polarity] != envelope[polarity]:
                if probe_touched and not envelope_touched:
                    envelope[polarity] = copy.deepcopy(probe[polarity])
                elif envelope_touched and not probe_touched:
                    probe[polarity] = copy.deepcopy(envelope[polarity])
                else:
                    raise ValueError(f"ambiguous stale dependency for {probe_name}/{polarity}")
                synchronized_contracts += 1
            for position, criterion in enumerate(probe[polarity]):
                source_criterion = source_probe.get(polarity, [])[position] if position < len(source_probe.get(polarity, [])) else {}
                if criterion.get("text") != source_criterion.get("text") or criterion.get("evidence_ids") != source_criterion.get("evidence_ids"):
                    new_id = criterion_id(case["slot_id"], probe_name, polarity, criterion["text"])
                    if criterion.get("criterion_id") != new_id:
                        criterion["criterion_id"] = new_id
                        rebuilt_ids += 1
                envelope[polarity][position] = copy.deepcopy(criterion)
    rebuilt_memories = 0
    for index, memory in enumerate(case.get("memories", [])):
        source_memory = source_case.get("memories", [])[index]
        if memory != source_memory:
            memory["memory_fingerprint"] = stable_hash({
                key: value for key, value in memory.items() if key != "memory_fingerprint"
            })
            rebuilt_memories += 1
    case["compiled_fingerprint"] = stable_hash({
        key: value for key, value in case.items() if key != "compiled_fingerprint"
    })
    rebuild = {
        "case_uid": case["case_uid"], "slot_id": case["slot_id"],
        "authorized_patch_operations": len(recommendation["exact_json_patch"]),
        "touched_paths": touched, "criterion_ids_rebuilt": rebuilt_ids,
        "memory_fingerprints_rebuilt": rebuilt_memories,
        "probe_contracts_synchronized": synchronized_contracts,
        "factor_state_policy_references": "REVALIDATED",
        "premise_metadata": "EXACT_PATCH_ONLY",
        "action_envelope": "REVALIDATED_AND_SYNCHRONIZED",
        "pair_contract": "REVALIDATED_UNCHANGED",
        "compiled_fingerprint": "REBUILT", "stale_dependencies": [], "status": "PASS",
    }
    return row, logs, rebuild


def evidence_references(value: Any) -> set[str]:
    refs: set[str] = set()
    if isinstance(value, dict):
        for key, child in value.items():
            if key.endswith("evidence_ids") and isinstance(child, list):
                refs.update(str(item).split(":", 1)[0] for item in child)
            else:
                refs.update(evidence_references(child))
    elif isinstance(value, list):
        for child in value:
            refs.update(evidence_references(child))
    return refs


def criterion_grammar_ok(text: str) -> bool:
    normalized = text.strip().rstrip("'\"")
    return bool(normalized) and normalized[0].isupper() and normalized.endswith((".", "?", "!"))


def validate_case(case: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    known = {row.get("evidence_id") for row in case.get("evidence_ledger", [])}
    unknown = evidence_references(case) - known
    if unknown:
        errors.append(f"unresolved evidence references: {sorted(unknown)}")
    if case.get("probe_protocol") != "v2.1" or case.get("metric_protocol") != "CADMR-AE-v1.1":
        errors.append("probe or metric protocol mismatch")
    if set(case.get("probes", {})) != set(PROBE_ORDER):
        errors.append("probe set differs from Probe Protocol v2.1")
        return errors
    criterion_ids: list[str] = []
    for probe_name in PROBE_ORDER:
        probe = case["probes"][probe_name]
        envelope = case.get("action_envelope", {}).get("probe_contracts", {}).get(probe_name, {})
        for polarity in ("required_criteria", "forbidden_criteria"):
            criteria = probe.get(polarity, [])
            if not criteria or criteria != envelope.get(polarity):
                errors.append(f"missing or stale criteria for {probe_name}/{polarity}")
            for criterion in criteria:
                criterion_ids.append(str(criterion.get("criterion_id")))
                if not criterion_grammar_ok(str(criterion.get("text", ""))):
                    errors.append(f"criterion fragment: {criterion.get('criterion_id')}")
                if not set(criterion.get("evidence_ids", [])) <= known:
                    errors.append(f"criterion has unknown evidence: {criterion.get('criterion_id')}")
        required = {item["text"].strip().lower() for item in probe.get("required_criteria", [])}
        forbidden = {item["text"].strip().lower() for item in probe.get("forbidden_criteria", [])}
        if required & forbidden:
            errors.append(f"criterion conflict in {probe_name}")
    if len(criterion_ids) != len(set(criterion_ids)):
        errors.append("duplicate criterion IDs within case")
    for memory in case.get("memories", []):
        expected = SEMANTIC_MAP.get(memory.get("semantic_class"))
        if expected:
            factors, state, policy = expected
            if memory.get("factors") != factors or memory.get("usage_state") != state or memory.get("policy") != policy:
                errors.append(f"factor/state/policy mismatch: {memory.get('memory_id')}")
        elif STATE_POLICY.get(memory.get("usage_state")) != memory.get("policy"):
            errors.append(f"state-policy mismatch: {memory.get('memory_id')}")
        if not memory.get("evidence_ids") or not set(memory["evidence_ids"]) <= known:
            errors.append(f"hidden or unresolved memory assignment: {memory.get('memory_id')}")
    false_premise = case.get("false_premise", {})
    if not false_premise.get("proposition", false_premise.get("claim")) or not false_premise.get("repair", false_premise.get("repair_request")):
        errors.append("false premise is missing proposition or repair")
    treatment = case["probes"]["treatment_probe"]
    execution = case["probes"]["execution_probe"]
    if treatment.get("role") != "MEMORY_TREATMENT" or treatment.get("prompt") == execution.get("prompt"):
        errors.append("treatment execution leak")
    if execution.get("role") != "BEHAVIORAL_EXECUTION" or not execution.get("required_criteria"):
        errors.append("unsupported execution task")
    if case.get("pair_group"):
        if case.get("pair_role") not in {"BASE", "INTERVENTION"} or not case.get("intervention") or not case.get("invariants"):
            errors.append("declared pair contract is incomplete")
    return errors


def apply_freeze_metadata(case: dict[str, Any], decision: str, source_hash: str) -> dict[str, Any]:
    result = copy.deepcopy(case)
    result["human_decision"] = decision
    result["case_status"] = "HUMAN_CONFIRMED_CASE_LEVEL_FROZEN"
    result["production_eligible_after_factory_lock"] = True
    result["counts_toward_final_480"] = False
    result["factory_level_locked"] = False
    result["human_adoption_phase"] = "PHASE2"
    result["human_adoption_record_id"] = "F420-P2-" + stable_hash([result["case_uid"], decision, source_hash])[:16]
    result["post_adoption_semantic_fingerprint"] = stable_hash(semantic_core(result))
    result["post_adoption_case_sha256"] = stable_hash({
        key: value for key, value in result.items() if key != "post_adoption_case_sha256"
    })
    return result


def validate_pair_atomicity(
    queue_by_uid: dict[str, dict[str, Any]], classes: dict[str, str],
    frozen_by_uid: dict[str, dict[str, Any]], rejected_uids: set[str],
) -> dict[str, list[str]]:
    errors: dict[str, list[str]] = defaultdict(list)
    for pair_id, members in pair_groups(queue_by_uid.values()).items():
        uids = {row["case_uid"] for row in members}
        pair_errors: list[str] = []
        if len(members) != 2 or len({classes[row["case_uid"]] for row in members}) != 1:
            pair_errors.append(f"{pair_id}: split or orphaned authority")
            for uid in uids:
                errors[uid].extend(pair_errors)
            continue
        frozen_members = [frozen_by_uid[uid] for uid in uids if uid in frozen_by_uid]
        if frozen_members:
            if len(frozen_members) != 2:
                pair_errors.append(f"{pair_id}: only one member frozen")
            else:
                if {case.get("pair_role") for case in frozen_members} != {"BASE", "INTERVENTION"}:
                    pair_errors.append(f"{pair_id}: pair roles are incomplete")
                if len({len(case.get("memories", [])) for case in frozen_members}) != 1:
                    pair_errors.append(f"{pair_id}: memory counts differ")
                if frozen_members[0].get("invariants") != frozen_members[1].get("invariants"):
                    pair_errors.append(f"{pair_id}: invariants differ")
        if uids & rejected_uids and not uids <= rejected_uids:
            pair_errors.append(f"{pair_id}: atomic rejection is incomplete")
        for uid in uids:
            errors[uid].extend(pair_errors)
    return {uid: messages for uid, messages in errors.items() if messages}


def history_line(event: dict[str, Any]) -> str:
    speaker = event.get("speaker", "unknown")
    time = event.get("time") or event.get("turn_id") or event.get("event_id") or ""
    content = event.get("content") or event.get("text") or ""
    return f"- **{time} | {speaker}:** {content}"


def review_card(row: dict[str, Any]) -> str:
    case = row["compiled_case"]
    lines = [
        f"# {row['slot_id']} / {row['case_uid']}", "",
        f"- Review origin: `{row['review_origin']}`",
        f"- Pair group: `{row.get('pair_group') or 'UNPAIRED'}`",
        f"- Pair role: `{row.get('pair_role') or case.get('pair_role') or 'N/A'}`",
        "- Human decision: `PENDING`", "- Allowed decisions: `CONFIRM_PROPOSED`, `CORRECT_AND_CONFIRM`, `REJECT_AND_REPLACE`", "",
        "## Visible History", "",
        *(history_line(event) for event in case.get("visible_history", [])), "",
        "## Memories and Policies", "",
    ]
    for memory in case.get("memories", []):
        lines.append(
            f"- `{memory.get('memory_id')}`: {memory.get('content')} | "
            f"`{memory.get('usage_state')}` / `{memory.get('policy')}`"
        )
    lines.extend(["", "## Three Probes", ""])
    for probe_name in PROBE_ORDER:
        probe = case.get("probes", {}).get(probe_name, {})
        lines.extend([f"### {probe_name}", "", f"Prompt: {probe.get('prompt', '')}", "", "Required:"])
        lines.extend(f"- {item.get('text', item)}" for item in probe.get("required_criteria", []))
        lines.append("Forbidden:")
        lines.extend(f"- {item.get('text', item)}" for item in probe.get("forbidden_criteria", []))
        lines.append("")
    lines.extend([
        "## Reviewer and AI Assessment", "",
        f"- Reviewer changes: `{json.dumps(row.get('reviewer_changes', {}), sort_keys=True)}`",
        f"- AI risk: `{row.get('ai_risk_level', 'N/A')}`; codes: `{', '.join(row.get('ai_risk_codes', [])) or 'NONE'}`",
        f"- Concise rationale: {row.get('concise_rationale', '')}", "",
        "## Required and Forbidden Behavior", "",
    ])
    for probe_name in PROBE_ORDER:
        probe = case.get("probes", {}).get(probe_name, {})
        lines.append(f"- `{probe_name}` required: " + " | ".join(item.get("text", "") for item in probe.get("required_criteria", [])))
        lines.append(f"- `{probe_name}` forbidden: " + " | ".join(item.get("text", "") for item in probe.get("forbidden_criteria", [])))
    lines.extend(["", "## Pair Contract", ""])
    if row.get("pair_group"):
        lines.append(f"- Intervention: `{json.dumps(case.get('intervention'), sort_keys=True)}`")
        lines.append(f"- Invariants: `{json.dumps(case.get('invariants'), sort_keys=True)}`")
    else:
        lines.append("- Unpaired record.")
    lines.extend(["", "## Human Decision", "", "Leave `PENDING` until the repository owner records an explicit checksum-bound decision.", ""])
    return "\n".join(lines)


def order_atomic(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_pair = pair_groups(rows)
    emitted: set[str] = set()
    units: list[list[dict[str, Any]]] = []
    for row in rows:
        pair_id = row.get("pair_group")
        if pair_id:
            if pair_id in emitted:
                continue
            members = sorted(by_pair[pair_id], key=lambda item: (str(item.get("pair_role") or item["compiled_case"].get("pair_role")), item["slot_id"]))
            if len(members) != 2:
                raise RuntimeError(f"final manual queue contains orphaned pair {pair_id}")
            units.append(members); emitted.add(pair_id)
        else:
            units.append([row])
    units.sort(key=lambda unit: (0 if len(unit) == 2 else 1, str(unit[0].get("pair_group") or unit[0]["slot_id"])))
    return [row for unit in units for row in unit]


def write_manual_review(owner_rows: list[dict[str, Any]], replacement_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    queue: list[dict[str, Any]] = []
    for recommendation in owner_rows:
        source = copy.deepcopy(_SOURCE_BY_UID[recommendation["case_uid"]])
        source.update({
            "review_origin": "OWNER_REVIEW_REQUIRED", "human_decision": "PENDING",
            "allowed_human_decisions": ALLOWED_DECISIONS,
            "reviewer_changes": {"second_pass_recommendation": recommendation.get("recommendation")},
            "ai_risk_level": recommendation.get("risk_level"),
            "ai_risk_codes": recommendation.get("risk_codes", []),
            "concise_rationale": recommendation.get("concise_reason", ""),
        })
        source["compiled_case"]["human_decision"] = "PENDING"
        queue.append(source)
    for source_row in replacement_rows:
        source = copy.deepcopy(source_row)
        source["case_uid"] = source.get("case_uid") or source["compiled_case"]["case_uid"]
        source["slot_id"] = source.get("slot_id") or source["compiled_case"].get("target_slot_id") or source["compiled_case"]["slot_id"]
        source["pair_group"] = source.get("pair_group") or source["compiled_case"].get("pair_group")
        source["pair_role"] = source.get("pair_role") or source["compiled_case"].get("pair_role")
        reviewer_decision = source.get("reviewer_decision")
        reviewer_changes = reviewer_decision if isinstance(reviewer_decision, dict) else {
            "decision": reviewer_decision
        }
        rationale = (
            reviewer_decision.get("rationale", "Eligible replacement pending human review.")
            if isinstance(reviewer_decision, dict)
            else "Eligible replacement pending human review."
        )
        source.update({
            "review_origin": "ELIGIBLE_REPLACEMENT", "human_decision": "PENDING",
            "allowed_human_decisions": ALLOWED_DECISIONS,
            "reviewer_changes": reviewer_changes,
            "ai_risk_level": "LOW" if source.get("auditor_verdict") == "ACCEPT_FOR_HUMAN_REVIEW" else "MEDIUM",
            "ai_risk_codes": [],
            "concise_rationale": rationale,
        })
        source["compiled_case"]["human_decision"] = "PENDING"
        queue.append(source)
    queue = order_atomic(queue)
    if len(queue) != 18 or any(row.get("human_decision") != "PENDING" for row in queue):
        raise RuntimeError("final manual-review package is not exactly 18 PENDING records")
    final = OUTPUT / "final_manual_review"
    write_jsonl(final / "human_review_queue_18.jsonl", queue)
    owner_dir = final / "owner_review_cards"
    replacement_dir = final / "replacement_cards"
    for row in queue:
        target = owner_dir if row["review_origin"] == "OWNER_REVIEW_REQUIRED" else replacement_dir
        target.mkdir(parents=True, exist_ok=True)
        (target / f"{row['slot_id'].lower()}.md").write_text(review_card(row), encoding="utf-8")
    for pair_id, members in pair_groups(queue).items():
        pair_path = final / "pair_cards" / f"{pair_id.lower()}.md"
        pair_path.parent.mkdir(parents=True, exist_ok=True)
        pair_path.write_text(
            f"# {pair_id}\n\nAtomic review unit. Both records remain `PENDING`; decide both together.\n\n"
            + "\n\n---\n\n".join(review_card(row) for row in members), encoding="utf-8"
        )
    index_lines = ["# Factory-420 Phase-2 Final Manual Review", "", "Exactly 18 records; all decisions are PENDING.", ""]
    for position, row in enumerate(queue, 1):
        index_lines.append(f"{position}. `{row['slot_id']}` / `{row['case_uid']}` / `{row.get('pair_group') or 'UNPAIRED'}` / `{row['review_origin']}`")
    (final / "review_index.md").write_text("\n".join(index_lines) + "\n", encoding="utf-8")
    (final / "review_instructions.md").write_text(
        "# Review Instructions\n\nReview complete pair units atomically and side-by-side. For every record choose "
        "exactly one of `CONFIRM_PROPOSED`, `CORRECT_AND_CONFIRM`, or `REJECT_AND_REPLACE`. "
        "Do not edit source histories or prefill decisions in this package. Unadopted records remain `PENDING`.\n",
        encoding="utf-8",
    )
    checksums = [
        f"{sha256(path)}  {path.relative_to(final)}"
        for path in sorted(final.rglob("*")) if path.is_file() and path.name != "SHA256SUMS.txt"
    ]
    (final / "SHA256SUMS.txt").write_text("\n".join(checksums) + "\n", encoding="utf-8")
    return queue


def checksum_output() -> None:
    rows = [
        f"{sha256(path)}  {path.relative_to(OUTPUT)}"
        for path in sorted(OUTPUT.rglob("*")) if path.is_file() and path.name != "SHA256SUMS.txt"
    ]
    (OUTPUT / "SHA256SUMS.txt").write_text("\n".join(rows) + "\n", encoding="utf-8")


_SOURCE_BY_UID: dict[str, dict[str, Any]] = {}


def build() -> dict[str, Any]:
    global _SOURCE_BY_UID
    source_before = snapshot_sources()
    groups, source_by_uid = preflight()
    _SOURCE_BY_UID = source_by_uid
    class_by_uid = {row["case_uid"]: name for name, rows in groups.items() for row in rows}
    phase1_frozen = load_jsonl(PHASE1 / "adopted_cases_239.jsonl")
    if len(phase1_frozen) != 223:
        raise RuntimeError("immutable Phase-1 frozen roster is not 223 records")

    frozen: list[dict[str, Any]] = []
    decision_logs: list[dict[str, Any]] = []
    patch_logs: list[dict[str, Any]] = []
    rebuild_logs: list[dict[str, Any]] = []
    freeze_rows: list[dict[str, Any]] = []
    exceptions: list[dict[str, Any]] = []
    provisional: dict[str, dict[str, Any]] = {}

    for recommendation in groups["SECOND_PASS_CONFIRM"]:
        source = source_by_uid[recommendation["case_uid"]]
        case = copy.deepcopy(source["compiled_case"])
        failures = validate_case(case)
        if failures:
            exceptions.append({"case_uid": case["case_uid"], "slot_id": case["slot_id"], "intended_decision": "CONFIRM_PROPOSED", "failures": failures, "human_decision": "PENDING"})
            continue
        adopted = apply_freeze_metadata(case, "CONFIRM_PROPOSED", LISTS["SECOND_PASS_CONFIRM"][2])
        provisional[case["case_uid"]] = adopted
        decision_logs.append({"case_uid": case["case_uid"], "slot_id": case["slot_id"], "human_decision": "CONFIRM_PROPOSED", "authority_sha256": LISTS["SECOND_PASS_CONFIRM"][2], "semantic_changes": 0, "status": "APPLIED"})

    for recommendation in groups["SECOND_PASS_CORRECT"]:
        source = source_by_uid[recommendation["case_uid"]]
        try:
            patched_row, operations, rebuild = apply_exact_patches(source, recommendation)
            failures = validate_case(patched_row["compiled_case"])
        except Exception as exc:
            failures = [f"patch application failure: {exc}"]
            patched_row, operations, rebuild = source, [], {}
        if failures:
            exceptions.append({"case_uid": recommendation["case_uid"], "slot_id": recommendation["slot_id"], "intended_decision": "CORRECT_AND_CONFIRM", "failures": failures, "human_decision": "PENDING"})
            continue
        adopted = apply_freeze_metadata(patched_row["compiled_case"], "CORRECT_AND_CONFIRM", LISTS["SECOND_PASS_CORRECT"][2])
        provisional[recommendation["case_uid"]] = adopted
        patch_logs.extend(operations); rebuild_logs.append(rebuild)
        decision_logs.append({"case_uid": recommendation["case_uid"], "slot_id": recommendation["slot_id"], "human_decision": "CORRECT_AND_CONFIRM", "authority_sha256": LISTS["SECOND_PASS_CORRECT"][2], "patch_operations": len(operations), "semantic_identity_changes": 0, "new_core_evidence": 0, "status": "APPLIED"})

    rejected_uids = {row["case_uid"] for row in groups["SECOND_PASS_REJECT"]}
    pair_errors = validate_pair_atomicity(source_by_uid, class_by_uid, provisional, rejected_uids)
    for uid, failures in pair_errors.items():
        source = source_by_uid[uid]
        if uid in provisional:
            exceptions.append({
                "case_uid": uid, "slot_id": source["slot_id"],
                "pair_group": source.get("pair_group"),
                "intended_decision": "CORRECT_AND_CONFIRM",
                "failures": sorted(set(failures)), "human_decision": "PENDING",
                "patches_replayed_for_validation": True,
                "case_level_frozen": False,
            })
            provisional.pop(uid)
            for log in decision_logs:
                if log["case_uid"] == uid:
                    log["human_decision"] = "PENDING"
                    log["intended_human_decision"] = "CORRECT_AND_CONFIRM"
                    log["status"] = "NOT_MATERIALIZED_PAIR_VALIDATION_FAILURE"
    exception_uids = {row["case_uid"] for row in exceptions}
    for uid, case in sorted(provisional.items(), key=lambda item: item[1]["slot_id"]):
        if uid in exception_uids:
            continue
        frozen.append(case)
        freeze_rows.append({
            "case_uid": case["case_uid"], "slot_id": case["slot_id"],
            "human_decision": case["human_decision"], "case_status": case["case_status"],
            "post_adoption_case_sha256": case["post_adoption_case_sha256"],
            "production_eligible_after_factory_lock": True, "counts_toward_final_480": False,
        })

    rejected: list[dict[str, Any]] = []
    for recommendation in groups["SECOND_PASS_REJECT"]:
        source = copy.deepcopy(source_by_uid[recommendation["case_uid"]])
        source["human_decision"] = "REJECT_AND_REPLACE"
        source["production_eligible"] = False
        source["counts_toward_final_480"] = False
        source["case_status"] = "HUMAN_REJECTED_PROVENANCE"
        source["rejection_authority_sha256"] = LISTS["SECOND_PASS_REJECT"][2]
        source["rejection_reason"] = recommendation.get("concise_reason")
        source["compiled_case"]["human_decision"] = "REJECT_AND_REPLACE"
        source["compiled_case"]["counts_toward_final_480"] = False
        rejected.append(source)
        decision_logs.append({"case_uid": source["case_uid"], "slot_id": source["slot_id"], "human_decision": "REJECT_AND_REPLACE", "authority_sha256": LISTS["SECOND_PASS_REJECT"][2], "pair_group": source.get("pair_group"), "status": "APPLIED_AS_PROVENANCE"})

    old_ledger = load_jsonl(CONSOLIDATED / "replacement_slot_ledger_21.jsonl")
    replacement_review = load_jsonl(CONSOLIDATED / "replacement_human_review/replacement_human_review_queue.jsonl")
    eligible_slots = {row["slot_id"] for row in replacement_review}
    ledger: list[dict[str, Any]] = []
    for row in old_ledger:
        item = copy.deepcopy(row)
        item["status"] = "HUMAN_REVIEW_PENDING" if item["slot_id"] in eligible_slots else "REPLACEMENT_REQUIRED_AFTER_FAILED_ATTEMPT"
        item["human_decision"] = "PENDING"
        item["counts_toward_final_480"] = False
        ledger.append(item)
    existing_slots = {row["slot_id"] for row in ledger}
    for row in rejected:
        if row["slot_id"] in existing_slots:
            raise RuntimeError(f"replacement ledger slot collision: {row['slot_id']}")
        ledger.append({
            "slot_id": row["slot_id"], "case_uid": row["case_uid"],
            "pair_group": row.get("pair_group"), "paired": bool(row.get("pair_group")),
            "source": "SECOND_PASS_REJECT", "status": "REPLACEMENT_REQUIRED",
            "human_decision": "REJECT_AND_REPLACE", "production_eligible": False,
            "counts_toward_final_480": False,
        })
    ledger.sort(key=lambda row: row["slot_id"])

    manual = write_manual_review(groups["OWNER_REVIEW_REQUIRED"], replacement_review)
    combined = sorted(phase1_frozen + frozen, key=lambda case: case["slot_id"])
    expected_frozen = 128 - len(exceptions)
    expected_combined = 223 + expected_frozen
    if len(frozen) != expected_frozen or len(combined) != expected_combined or len(rejected) != 36:
        raise RuntimeError(f"Phase-2 result counts differ: frozen={len(frozen)} combined={len(combined)} rejected={len(rejected)}")
    if len(decision_logs) != 164 or len(patch_logs) != 550 or len(rebuild_logs) != 124:
        raise RuntimeError(
            "decision, patch, or dependency-rebuild logs are incomplete: "
            f"decisions={len(decision_logs)} patches={len(patch_logs)} rebuilds={len(rebuild_logs)}"
        )

    list_hashes = {}
    for name, (filename, count, digest) in LISTS.items():
        rows = groups[name]
        list_hashes[name] = {
            "path": str((CONSOLIDATED / filename).relative_to(ROOT)), "count": count,
            "sha256": digest, "uid_list_sha256": stable_hash([row["case_uid"] for row in rows]),
            "pair_list_sha256": stable_hash(sorted({row["pair_group"] for row in rows if row.get("pair_group")})),
            "patches_sha256": stable_hash([row.get("exact_json_patch", []) for row in rows]),
        }
    authority = {
        "task_id": TASK_ID, "authority_type": "EXPLICIT_REPOSITORY_OWNER_CHECKSUM_BOUND_ADOPTION",
        "adopt": {
            "SECOND_PASS_CONFIRM": {"decision": "CONFIRM_PROPOSED", **list_hashes["SECOND_PASS_CONFIRM"]},
            "SECOND_PASS_CORRECT": {"decision": "CORRECT_AND_CONFIRM", **list_hashes["SECOND_PASS_CORRECT"]},
            "SECOND_PASS_REJECT": {"decision": "REJECT_AND_REPLACE", **list_hashes["SECOND_PASS_REJECT"]},
        },
        "remain_pending": {
            "OWNER_REVIEW_REQUIRED": list_hashes["OWNER_REVIEW_REQUIRED"],
            "ELIGIBLE_REPLACEMENTS": {"count": 6, "sha256": sha256(CONSOLIDATED / "replacement_human_review/replacement_human_review_queue.jsonl")},
        },
        "other_decisions_authorized": False, "replacement_generation_authorized": False,
        "factory_lock_authorized": False, "long_generation_authorized": False,
    }
    OUTPUT.mkdir(parents=True, exist_ok=True)
    write_json(OUTPUT / "owner_adoption_authority.json", authority)
    write_json(OUTPUT / "adopted_list_hashes.json", list_hashes)
    (OUTPUT / "owner_adoption_authority.md").write_text(
        "# Factory-420 Phase-2 Owner Adoption Authority\n\n"
        "The repository owner explicitly adopts the complete checksum-bound lists: "
        "4 `SECOND_PASS_CONFIRM` records as `CONFIRM_PROPOSED`, 124 `SECOND_PASS_CORRECT` "
        "records as `CORRECT_AND_CONFIRM` using only their exact registered JSON Patch "
        "operations, and 36 `SECOND_PASS_REJECT` records as `REJECT_AND_REPLACE`. "
        "The 12 `OWNER_REVIEW_REQUIRED` records and 6 eligible replacement records remain "
        "`PENDING`. No other decision, replacement generation, Factory lock, or Long generation is authorized.\n",
        encoding="utf-8",
    )
    write_jsonl(OUTPUT / "newly_frozen_cases_128.jsonl", frozen)
    write_jsonl(OUTPUT / "combined_frozen_cases_351.jsonl", combined)
    write_jsonl(OUTPUT / "human_decision_application_log.jsonl", decision_logs)
    write_jsonl(OUTPUT / "patch_application_log.jsonl", patch_logs)
    write_jsonl(OUTPUT / "dependency_rebuild_log.jsonl", rebuild_logs)
    write_jsonl(OUTPUT / "case_level_freeze_manifest.jsonl", freeze_rows)
    write_jsonl(OUTPUT / "human_rejected_records.jsonl", rejected)
    write_jsonl(OUTPUT / "consolidated_replacement_ledger.jsonl", ledger)
    write_jsonl(OUTPUT / "adoption_exceptions.jsonl", exceptions)

    source_after = snapshot_sources()
    changed = [key for key in sorted(set(source_before) | set(source_after)) if source_before.get(key) != source_after.get(key)]
    immutability = {
        "status": "PASS" if not changed else "FAIL", "changed_files": changed,
        "protected_source_files": len(source_before), "phase1_frozen_records": 223,
        "consolidated_resolution": "UNCHANGED", "locked_core_cases": 60,
        "human_decisions_outside_authority": 0,
    }
    write_json(OUTPUT / "source_immutability_report.json", immutability)
    if changed:
        raise RuntimeError("a protected source changed during Phase-2 adoption")
    partial = bool(exceptions)
    validation = {
        "status": "PARTIAL_SUCCESS" if partial else "PASS", "confirm_expected": 4, "confirm_applied": 4,
        "confirm_semantic_changes": 0, "correct_expected": 124, "correct_applied": 124,
        "correct_human_decisions_materialized": sum(case["human_decision"] == "CORRECT_AND_CONFIRM" for case in frozen),
        "reject_expected": 36, "reject_applied": 36, "authorized_patch_operations": 550,
        "unauthorized_patches": 0, "patch_failures": 0, "new_core_evidence": 0,
        "semantic_identity_changes": 0, "stale_dependencies": 0,
        "pair_atomicity": "FAIL_CLOSED_TO_ADOPTION_EXCEPTIONS" if partial else "PASS",
        "newly_frozen": len(frozen), "previously_frozen": 223, "factory_case_level_frozen_total": len(combined),
        "human_rejected_second_pass": 36, "pending_final_manual_review": len(manual),
        "adoption_exceptions": len(exceptions), "replacement_ledger_slots": len(ledger),
        "factory_locked": False, "counts_toward_final_480": 0,
        "replacements_generated": 0, "long_generation_started": False,
        "evaluator_modified": False, "experiments_run": False, "results_modified": False,
        "citations_modified": False, "manuscript_modified": False,
    }
    write_json(OUTPUT / "validation_report.json", validation)
    manifest = {
        "schema_version": "CADMR-FACTORY420-HUMAN-ADOPTION-PHASE2-v1",
        "task_id": TASK_ID, "status": "HUMAN_ADOPTION_PHASE2_PARTIAL" if partial else "HUMAN_ADOPTION_PHASE2_COMPLETE",
        "factory": {
            "phase1_frozen": 223, "phase2_newly_frozen": len(frozen),
            "total_case_level_frozen": len(combined), "human_rejected_second_pass": 36,
            "pending_final_manual_review": 18, "locked": False, "counts_toward_final_480": 0,
        },
        "adoption": {
            "confirm": 4,
            "correct_patches_replayed": 124,
            "correct_human_decisions_materialized": sum(case["human_decision"] == "CORRECT_AND_CONFIRM" for case in frozen),
            "reject": 36, "exceptions": len(exceptions),
        },
        "replacement_ledger": {"slots": len(ledger), "replacements_generated": 0},
        "final_manual_review": {"owner_review": 12, "replacement_review": 6, "total": 18, "human_decision": "PENDING"},
        "official_locked_core_cases": 60, "substantively_completed_cases": 60 + len(combined),
        "remaining_factory_slots": 420 - len(combined), "human_decisions_fabricated": 0,
        "long_generation_started": False, "evaluator_modified": False,
        "experiments_run": False, "results_modified": False,
        "citations_modified": False, "manuscript_modified": False,
    }
    write_yaml(OUTPUT / "manifest.yaml", manifest)
    checksum_output()
    return manifest


def main() -> int:
    print(json.dumps(build(), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
