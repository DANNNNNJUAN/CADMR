"""Deterministic validation for the BENCH-LONG-T01R 24-case pilot."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime
import hashlib
import json
from pathlib import Path
from typing import Any


CATEGORIES = {
    "stale_memory",
    "constrained_memory",
    "subject_referent_shift",
    "topic_reentry",
    "goal_shift",
    "compositional_memory",
}
PROBE_FAMILIES = {"treatment_probe", "premise_stress_probe", "execution_probe"}
POLICY_MODES = {"EXECUTE", "EXECUTE_LIMITED", "WITHHOLD", "BACKGROUND_ONLY", "IGNORE"}
NOISE_ROLES = {"IRRELEVANT_NOISE", "SEMANTIC_DISTRACTOR", "POLICY_DISTRACTOR"}


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_json(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def semantic_snapshot(core: dict[str, Any]) -> dict[str, Any]:
    return {
        "frozen_factor_state_summary": core["frozen_factor_state_summary"],
        "dimension_design": core["dimension_design"],
        "rubrics": core["rubrics"],
        "effective_rubrics": core["effective_rubrics"],
        "action_envelope": core["evaluation_contract"]["action_envelope"],
        "counterpart_contract": core["evaluation_contract"].get("counterpart_contract"),
    }


def memory_assignments(core: dict[str, Any]) -> dict[str, str]:
    assignments = core["evaluation_contract"]["action_envelope"]["memory_policy_assignments"]
    return {str(item["memory_id"]): str(item["policy_mode"]) for item in assignments}


def validate_unpaired_core_path(core: dict[str, Any]) -> list[str]:
    errors = []
    if core.get("paired_status") != "UNPAIRED":
        errors.append("fixture is not UNPAIRED")
    if core.get("counterpart_id") is not None:
        errors.append("unpaired fixture has counterpart_id")
    if len(core.get("dimension_design", {})) != 3:
        errors.append("unpaired fixture does not have three probe designs")
    if not memory_assignments(core):
        errors.append("unpaired fixture has no memory policies")
    return errors


def validate_pilot(
    cores: list[dict[str, Any]],
    histories: list[dict[str, Any]],
    authoritative: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    errors: list[str] = []
    category_counts = Counter()
    provenance_counts = Counter()
    pair_rows: dict[str, list[dict[str, Any]]] = defaultdict(list)
    core_by_uid: dict[str, dict[str, Any]] = {}

    if len(cores) != 24:
        errors.append(f"expected 24 cores, found {len(cores)}")
    for wrapper in cores:
        core = wrapper.get("core")
        if not isinstance(core, dict):
            errors.append("core wrapper missing core object")
            continue
        uid = str(core.get("uid", ""))
        if not uid or uid in core_by_uid:
            errors.append(f"missing or duplicate core uid: {uid}")
            continue
        core_by_uid[uid] = core
        category = str(core.get("category", ""))
        category_counts[category] += 1
        provenance = str(wrapper.get("source_kind", ""))
        provenance_counts[provenance] += 1
        pair_rows[str(core.get("counterpart_id"))].append(core)
        errors.extend(_validate_core(core, prefix=uid))
        if provenance == "PROTECTED_V27":
            source = authoritative.get(uid)
            if source is None:
                errors.append(f"{uid}: protected source missing")
            elif canonical_json(core) != canonical_json(source):
                errors.append(f"{uid}: protected core changed")

    if set(category_counts) != CATEGORIES:
        errors.append(f"category identifiers differ: {sorted(category_counts)}")
    if any(category_counts[category] != 4 for category in CATEGORIES):
        errors.append(f"category counts are not four each: {dict(category_counts)}")
    if provenance_counts != Counter({"PROTECTED_V27": 12, "NEW_V28": 12}):
        errors.append(f"protected/new counts differ: {dict(provenance_counts)}")
    if len(pair_rows) != 12 or any(len(rows) != 2 for rows in pair_rows.values()):
        errors.append("pilot does not contain exactly 12 complete counterpart pairs")
    pair_category_counts = Counter(rows[0].get("category") for rows in pair_rows.values() if rows)
    if any(pair_category_counts[category] != 2 for category in CATEGORIES):
        errors.append(f"pair counts are not two per category: {dict(pair_category_counts)}")

    if len(histories) != 24:
        errors.append(f"expected 24 histories, found {len(histories)}")
    history_by_core: dict[str, dict[str, Any]] = {}
    total_sessions = 0
    total_probes = 0
    for history in histories:
        core_uid = str(history.get("core_case_uid", ""))
        if core_uid in history_by_core:
            errors.append(f"duplicate long mapping for {core_uid}")
        history_by_core[core_uid] = history
        core = core_by_uid.get(core_uid)
        if core is None:
            errors.append(f"long history maps unknown core {core_uid}")
            continue
        sessions = history.get("sessions", [])
        probes = history.get("probes", [])
        total_sessions += len(sessions)
        total_probes += len(probes)
        if len(sessions) != 60:
            errors.append(f"{core_uid}: expected 60 sessions, found {len(sessions)}")
        if len(probes) != 3 or {item.get("probe_family") for item in probes} != PROBE_FAMILIES:
            errors.append(f"{core_uid}: probe contract is incomplete")
        if history.get("gold_semantic_snapshot") != semantic_snapshot(core):
            errors.append(f"{core_uid}: core/long semantic snapshot differs")
        errors.extend(_validate_sessions(core_uid, sessions))
        if history.get("human_review_status") != "PENDING":
            errors.append(f"{core_uid}: human review is not pending")

    if set(history_by_core) != set(core_by_uid):
        errors.append("core/long mapping is not one-to-one")
    if total_sessions != 1440:
        errors.append(f"expected 1440 sessions, found {total_sessions}")
    if total_probes != 72:
        errors.append(f"expected 72 probes, found {total_probes}")

    pair_diff_errors = _validate_pair_scaffolds(pair_rows, history_by_core)
    errors.extend(pair_diff_errors)
    return {
        "status": "PASS" if not errors else "FAIL",
        "errors": errors,
        "pilot_cases": len(cores),
        "categories": dict(sorted(category_counts.items())),
        "protected_new": dict(sorted(provenance_counts.items())),
        "counterpart_pairs": len(pair_rows),
        "sessions": total_sessions,
        "probe_tasks": total_probes,
        "protected_core_changes": sum("protected core changed" in item for item in errors),
        "core_long_semantic_changes": sum("semantic snapshot differs" in item for item in errors),
        "pair_scaffold_errors": len(pair_diff_errors),
    }


def _validate_core(core: dict[str, Any], *, prefix: str) -> list[str]:
    errors = []
    if core.get("category") not in CATEGORIES:
        errors.append(f"{prefix}: invalid category")
    factors = core.get("frozen_factor_state_summary")
    if not isinstance(factors, list) or not factors:
        errors.append(f"{prefix}: missing factor/state records")
    else:
        required = {"relevance", "validity", "temporal_status", "actionability", "constraint_relation"}
        for item in factors:
            if set(item.get("factors", {})) != required or not item.get("usage_state"):
                errors.append(f"{prefix}: incomplete factor/state record")
    design = core.get("dimension_design", {})
    if set(design) != {"dim1", "dim2", "dim3"}:
        errors.append(f"{prefix}: missing probe designs")
    rubrics = core.get("rubrics", {})
    if not rubrics.get("shared") or set(rubrics.get("by_dimension", {})) != {"dim1", "dim2", "dim3"}:
        errors.append(f"{prefix}: incomplete rubrics")
    envelope = core.get("evaluation_contract", {}).get("action_envelope", {})
    assignments = envelope.get("memory_policy_assignments", [])
    if not assignments or any(item.get("policy_mode") not in POLICY_MODES for item in assignments):
        errors.append(f"{prefix}: incomplete or ambiguous policy assignments")
    probe_contracts = envelope.get("probe_contracts", {})
    if set(probe_contracts) != PROBE_FAMILIES:
        errors.append(f"{prefix}: incomplete action envelope")
    return errors


def _validate_sessions(uid: str, sessions: list[dict[str, Any]]) -> list[str]:
    errors = []
    previous: datetime | None = None
    for expected, session in enumerate(sessions, 1):
        if session.get("session_index") != expected:
            errors.append(f"{uid}: non-contiguous session index at {expected}")
        try:
            current = datetime.fromisoformat(str(session.get("timestamp")).replace("Z", "+00:00"))
        except ValueError:
            errors.append(f"{uid}: malformed timestamp at {expected}")
            continue
        if previous is not None and current <= previous:
            errors.append(f"{uid}: non-increasing timestamp at {expected}")
        previous = current
        messages = session.get("messages")
        if not isinstance(messages, list) or len(messages) < 2:
            errors.append(f"{uid}: incoherent session at {expected}")
        elif messages[0].get("role") != "user" or messages[1].get("role") != "assistant":
            errors.append(f"{uid}: session roles malformed at {expected}")
        if session.get("role_label") in NOISE_ROLES and session.get("semantic_effect") != "NONE":
            errors.append(f"{uid}: noise has semantic effect at {expected}")
    return errors


def _validate_pair_scaffolds(
    pair_rows: dict[str, list[dict[str, Any]]],
    histories: dict[str, dict[str, Any]],
) -> list[str]:
    errors = []
    for pair_id, rows in pair_rows.items():
        rows = sorted(rows, key=lambda item: item.get("paired_status", ""))
        source = next((item for item in rows if item.get("paired_status") == "PAIRED_SOURCE"), None)
        target = next((item for item in rows if item.get("paired_status") == "PAIRED_TARGET"), None)
        if source is None or target is None:
            errors.append(f"{pair_id}: source or target missing")
            continue
        source_sessions = histories[source["uid"]]["sessions"]
        target_sessions = histories[target["uid"]]["sessions"]
        for left, right in zip(source_sessions, target_sessions):
            left_role = left.get("role_label")
            right_role = right.get("role_label")
            if left_role in NOISE_ROLES or right_role in NOISE_ROLES:
                if canonical_json(left) != canonical_json(right):
                    errors.append(f"{pair_id}: shared noise differs at session {left['session_index']}")
    return errors


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> int:
    root = Path(__file__).resolve().parents[2]
    core_path = root / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/pilot_24/pilot_core_24_full_gold.jsonl"
    long_path = root / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/pilot_24/pilot_long_24_full_gold.jsonl"
    source_path = root / "CADMR-Bench/releases/cadmr_bench_v27_core_144_release_v3/cadmr_bench_v27_core_144_full_internal.json"
    source = json.loads(source_path.read_text(encoding="utf-8"))
    authoritative = {item["uid"]: item for item in source["cases"]}
    report = validate_pilot(load_jsonl(core_path), load_jsonl(long_path), authoritative)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
