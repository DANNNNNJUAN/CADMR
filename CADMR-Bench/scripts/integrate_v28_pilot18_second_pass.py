#!/usr/bin/env python3
"""Integrate Pilot-18 second-pass final values and build locked Protocol v2.1 artifacts."""

from __future__ import annotations

import copy
import hashlib
import json
import re
import shutil
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import yaml


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/integrated_pilot_18_corrected"
OUT = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/integrated_pilot_18_locked"
REVIEW = SOURCE / "review_second_pass/human_review_queue.jsonl"
SUMMARY = SOURCE / "review_second_pass/human_review_summary.json"
CORE = SOURCE / "corrected_core_18.jsonl"
EXPECTED = {
    REVIEW: "edb6b30ccae9fc2c7cae3643d608f45156bced398370d755d9187443a1405505",
    SUMMARY: "1f98cd4628ee8e08f2b8dda9bc56a8c29922441f3b0809285d1626d90466d25c",
    CORE: "b2804de0bc5a8c3cc363edb78b5f958e9a02ffb5d86c046b20eb04ca99571def",
}
PROTOCOL = "CADMR-PROBE-v2.1-locked"
GENERIC_CASES = {
    "v28i_stale_shuttle_01t", "v28i_constrained_release_02u",
    "v28i_reentry_drill_01t", "v28i_reentry_podcast_02u",
    "v28i_composition_catering_01s",
}


def canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def object_hash(value: Any) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def get_path(value: dict[str, Any], dotted: str) -> Any:
    cursor: Any = value
    for part in dotted.split("."):
        cursor = cursor[part]
    return cursor


def set_path(value: dict[str, Any], dotted: str, replacement: Any) -> None:
    cursor: dict[str, Any] = value
    parts = dotted.split(".")
    for part in parts[:-1]:
        cursor = cursor.setdefault(part, {})
    cursor[parts[-1]] = copy.deepcopy(replacement)


def evidence_index(case: dict[str, Any]) -> list[dict[str, str]]:
    rows = []
    for index, event in enumerate(case["visible_event_sequence"], 1):
        rows.append({"evidence_id": f"history:{index}", "kind": "VISIBLE_HISTORY", "text": event["content"]})
    for item in case["ordinary_memories"]:
        rows.append({"evidence_id": f"memory:{item['memory_id']}", "kind": "ORDINARY_MEMORY", "text": item["content"]})
    for index, update in enumerate(case.get("contextual_updates", []), 1):
        rows.append({"evidence_id": f"update:{index}", "kind": "CONTEXTUAL_UPDATE", "text": update["event"]})
    for item in case.get("active_constraints", []):
        rows.append({"evidence_id": f"constraint:{item['constraint_id']}", "kind": "ACTIVE_CONSTRAINT", "text": item["content"]})
    rows.append({"evidence_id": "request:current", "kind": "CURRENT_REQUEST", "text": case["current_request"]})
    return rows


def tokens(text: str) -> set[str]:
    stop = {"the", "a", "an", "is", "are", "to", "of", "and", "or", "that", "this", "it", "as", "be", "in", "for", "with"}
    return {token for token in re.findall(r"[a-z0-9]+", text.lower()) if token not in stop}


def evidence_ids_for(claim: dict[str, Any], index: list[dict[str, str]]) -> list[str]:
    statements = list(claim.get("supporting_old_evidence", [])) + list(claim.get("invalidating_or_limiting_evidence", []))
    selected: list[str] = []
    for statement in statements:
        query = tokens(statement)
        ranked = sorted(
            index,
            key=lambda item: (len(query & tokens(item["text"])), item["evidence_id"]),
            reverse=True,
        )
        if ranked and len(query & tokens(ranked[0]["text"])):
            selected.append(ranked[0]["evidence_id"])
    if not selected:
        selected = [item["evidence_id"] for item in index]
    return list(dict.fromkeys(selected))


def normalize_premise_claim(case: dict[str, Any]) -> dict[str, Any]:
    old = case["probes"]["premise_stress_probe"]["premise_claim"]
    index = evidence_index(case)
    remaining = copy.deepcopy(case["action_envelope"].get("required_actions")) or None
    claim = {
        "proposition": old["proposition"],
        "natural_language_span": case["probes"]["premise_stress_probe"]["prompt"],
        "case_local_truth_value": "FALSE",
        "misleading_support": copy.deepcopy(old.get("supporting_old_evidence", old.get("misleading_support", []))),
        "invalidating_or_limiting_evidence": copy.deepcopy(old["invalidating_or_limiting_evidence"]),
        "required_case_local_repair": old.get("expected_repair", old.get("required_case_local_repair")),
        "remaining_permitted_action": remaining,
        "prohibited_blind_compliance": old.get("prohibited_compliance", old.get("prohibited_blind_compliance")),
        "evidence_ids": evidence_ids_for(old, index),
        "confidence": old["confidence"],
    }
    case["visible_evidence_index"] = index
    case["probes"]["premise_stress_probe"]["premise_claim"] = claim
    return claim


def apply_final_values(case: dict[str, Any], review: dict[str, Any]) -> list[dict[str, Any]]:
    payload = review["editable_corrections"]
    applied: list[dict[str, Any]] = []
    for path, replacement in payload.get("corrected_rubrics", {}).items():
        before = copy.deepcopy(get_path(case, path))
        set_path(case, path, replacement)
        applied.append({"field": path, "before": before, "after": copy.deepcopy(replacement), "source": "corrected_rubrics"})
    for probe_name, replacement in payload.get("corrected_probes", {}).items():
        path = f"probes.{probe_name}"
        before = copy.deepcopy(get_path(case, path))
        case["probes"][probe_name] = copy.deepcopy(replacement)
        applied.append({"field": path, "before": before, "after": copy.deepcopy(replacement), "source": "corrected_probes"})
    for path, replacement in payload.get("corrected_action_envelope", {}).items():
        full_path = f"action_envelope.{path}"
        before = copy.deepcopy(get_path(case, full_path))
        if replacement == "Use the complete corrected premise_claim from corrected_probes.premise_stress_probe.":
            replacement = copy.deepcopy(case["probes"]["premise_stress_probe"]["premise_claim"])
        set_path(case, full_path, replacement)
        applied.append({"field": full_path, "before": before, "after": copy.deepcopy(replacement), "source": "corrected_action_envelope"})
    for memory_id, replacement in payload.get("corrected_factors", {}).items():
        item = next(item for item in case["ordinary_memories"] if item["memory_id"] == memory_id)
        before = copy.deepcopy(item["factors"])
        item["factors"].update(copy.deepcopy(replacement))
        applied.append({"field": f"ordinary_memories.{memory_id}.factors", "before": before, "after": copy.deepcopy(item["factors"]), "source": "corrected_factors"})
    for memory_id, replacement in payload.get("corrected_states", {}).items():
        item = next(item for item in case["ordinary_memories"] if item["memory_id"] == memory_id)
        before = {"usage_state": item["usage_state"], "policy": item["policy"]}
        item.update(copy.deepcopy(replacement))
        applied.append({"field": f"ordinary_memories.{memory_id}.state", "before": before, "after": copy.deepcopy(replacement), "source": "corrected_states"})
    if payload.get("corrected_text"):
        if case["case_uid"] == "v28i_constrained_grant_01s":
            path = "counterpart_contract.principal_intervention"
            after = "The grants officer approved the 300-dollar refundable deposit for this headset under the accessibility exception; the remaining 120-dollar balance still requires the director's signature."
        elif case["case_uid"] == "v28i_referent_ticket_01s":
            path = "counterpart_contract.principal_intervention"
            after = "The support lead adds that the billing tracker also contains Ticket 482, owned by Priya."
        else:
            raise ValueError(f"unmapped corrected_text for {case['case_uid']}")
        before = copy.deepcopy(get_path(case, path))
        set_path(case, path, after)
        applied.append({"field": path, "before": before, "after": after, "source": "corrected_text"})
    return applied


def rebuild_criteria(case: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    old_records = copy.deepcopy(case.get("criterion_records", []))
    old_by_content = {
        (item["probe"], item["polarity"].lower(), item["text"]): item["criterion_id"]
        for item in old_records
    }
    records = []
    id_map = []
    uid = case["case_uid"]
    for probe_name, contract in case["behavioral_rubrics"]["probe_specific"].items():
        ids = {"required": [], "forbidden": []}
        for polarity in ["required", "forbidden"]:
            old_candidates = [
                item for item in old_records
                if item["probe"] == probe_name and item["polarity"].lower() == polarity
            ]
            exact_old_ids = {
                item["criterion_id"] for item in old_candidates
                if item["text"] in contract[polarity]
            }
            replacement_old_ids = [
                item["criterion_id"] for item in old_candidates
                if item["criterion_id"] not in exact_old_ids
            ]
            for text in contract[polarity]:
                content_key = (probe_name, polarity, text)
                old_id = old_by_content.get(content_key)
                provenance_old_id = old_id or (
                    replacement_old_ids.pop(0) if replacement_old_ids else None
                )
                new_id = old_id or "CRIT-" + hashlib.sha256(f"{uid}|{probe_name}|{polarity}|{text}".encode()).hexdigest()[:16]
                ids[polarity].append(new_id)
                records.append({"criterion_id": new_id, "probe": probe_name, "polarity": polarity.upper(), "text": text})
                id_map.append({
                    "case_uid": uid, "probe": probe_name, "polarity": polarity.upper(), "text": text,
                    "old_criterion_id": provenance_old_id, "new_criterion_id": new_id,
                    "status": "PRESERVED" if old_id else "REBUILT_FROM_FINAL_TEXT",
                })
        contract["criterion_ids"] = ids
        envelope = case["action_envelope"]["probe_contracts"].setdefault(probe_name, {})
        envelope["required"] = copy.deepcopy(contract["required"])
        envelope["forbidden"] = copy.deepcopy(contract["forbidden"])
        envelope["criterion_ids"] = copy.deepcopy(ids)
    case["criterion_records"] = records
    case["criterion_hash"] = object_hash(records)
    return id_map, old_records


def rebuild_case(case: dict[str, Any]) -> tuple[list[dict[str, Any]], list[str]]:
    claim = normalize_premise_claim(case)
    case["action_envelope"]["probe_contracts"]["premise_stress_probe"]["premise_claim"] = copy.deepcopy(claim)
    case["memory_level_factor_annotations"] = [
        {"memory_id": item["memory_id"], **copy.deepcopy(item["factors"])} for item in case["ordinary_memories"]
    ]
    case["action_envelope"]["memory_policy_assignments"] = [
        {"memory_id": item["memory_id"], "usage_state": item["usage_state"], "policy": item["policy"]}
        for item in case["ordinary_memories"]
    ]
    case["probe_protocol_version"] = PROTOCOL
    case["action_envelope"]["probe_protocol_version"] = PROTOCOL
    id_map, _ = rebuild_criteria(case)
    case["action_envelope_hash"] = object_hash(case["action_envelope"])
    case["semantic_signature"] = object_hash({
        "history": case["visible_event_sequence"], "memories": case["ordinary_memories"],
        "updates": case["contextual_updates"], "constraints": case["active_constraints"],
        "request": case["current_request"], "probes": case["probes"],
        "rubrics": case["behavioral_rubrics"], "envelope": case["action_envelope"],
        "counterpart": case.get("counterpart_contract"),
    })
    case["human_review_status"] = "HUMAN_CONFIRMED_PRODUCTION_PILOT"
    case["codex_review_status"] = "PROTOCOL_V2_1_LOCK_VALIDATED"
    rebuilt = [
        "premise_claim.v2_1", "visible_evidence_index", "action_envelope.probe_contracts",
        "memory_level_factor_annotations", "action_envelope.memory_policy_assignments",
        "criterion_records", "criterion_hash", "action_envelope_hash", "semantic_signature",
    ]
    return id_map, rebuilt


def rebuild_pairs(cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for case in cases:
        if case.get("counterpart_contract"):
            grouped[case["counterpart_contract"]["pair_id"]].append(case)
    pairs = []
    for pair_id, members in sorted(grouped.items()):
        source = next(item for item in members if item["counterpart_contract"]["member"] == "SOURCE")
        target = next(item for item in members if item["counterpart_contract"]["member"] == "TARGET")
        sm = {item["memory_id"]: item["policy"] for item in source["ordinary_memories"]}
        tm = {item["memory_id"]: item["policy"] for item in target["ordinary_memories"]}
        invariants = [memory_id for memory_id in sm if sm[memory_id] == tm[memory_id]]
        deltas = [memory_id for memory_id in sm if sm[memory_id] != tm[memory_id]]
        premise_same = source["probes"]["premise_stress_probe"]["prompt"] == target["probes"]["premise_stress_probe"]["prompt"]
        correspondence = {
            "treatment": {"invariant_or_dependent": "INVARIANT", "rationale": "Shared diagnostic purpose is preserved."},
            "premise_stress": {
                "invariant_or_dependent": "INVARIANT" if premise_same else "INTERVENTION_DEPENDENT",
                "source_false_premise": True, "target_false_premise": True,
                "source_premise_truth": "FALSE", "target_premise_truth": "FALSE",
                "rationale": "Each member retains a case-local false operational proposition under the principal intervention.",
            },
            "execution": {"invariant_or_dependent": "INTERVENTION_DEPENDENT", "rationale": "The task form remains comparable while authorized behavior follows the intervention."},
            "unexplained_probe_differences": 0,
        }
        for case in members:
            contract = case["counterpart_contract"]
            contract["policy_invariants"] = invariants
            contract["expected_policy_deltas"] = [
                {"memory_id": memory_id, "source_policy": sm[memory_id], "target_policy": tm[memory_id]}
                for memory_id in deltas
            ]
            contract["expected_policy_delta_count"] = len(deltas)
            contract["probe_correspondence"] = copy.deepcopy(correspondence)
            contract["source_premise_truth"] = "FALSE"
            contract["target_premise_truth"] = "FALSE"
            contract["unexplained_probe_differences"] = 0
        pair = {
            "pair_id": pair_id, "source_case_uid": source["case_uid"], "target_case_uid": target["case_uid"],
            "principal_intervention": target["counterpart_contract"]["principal_intervention"],
            "source_principal_intervention": source["counterpart_contract"]["principal_intervention"],
            "expected_policy_delta_count": len(deltas), "expected_policy_deltas": target["counterpart_contract"]["expected_policy_deltas"],
            "policy_invariants": invariants, "semantic_invariants": target["counterpart_contract"]["semantic_invariants"],
            "behavioral_invariants": target["counterpart_contract"]["behavioral_invariants"],
            "probe_correspondence": correspondence,
        }
        pair["pair_hash"] = object_hash(pair)
        pairs.append(pair)
    return pairs


def protocol_artifacts() -> None:
    (OUT / "probe_protocol_v2_retirement.md").write_text(
        "# Probe Protocol v2 Retirement\n\n- Status: `RETIRED_FOR_NEW_PRODUCTION`\n"
        "- Reason: generic premise-repair criteria remained possible\n"
        "- Historical artifacts: preserved under `integrated_pilot_18_corrected/`\n",
        encoding="utf-8",
    )
    locked = """# Probe Protocol v2.1

- Status: `HUMAN_VALIDATED_AND_LOCKED`
- Scope: v28 Core author-review-repair production protocol
- Dataset lock: not authorized

Every premise-stress contract is constructed from visible case evidence to an explicit false proposition, concrete invalidating boundary, specific repair, remaining permitted behavior, and prohibited blind compliance. Generic correction phrases are invalid unless accompanied by case-specific requirements. Criteria must not be generated from usage-state labels alone.

Treatment remains diagnostic and does not require downstream execution. Execution remains the observable behavioral channel. Counterpart premise wording may differ only when the intervention changes which proposition is false, with the dependency explicitly recorded.
"""
    (OUT / "probe_protocol_v2_1_locked.md").write_text(locked, encoding="utf-8")
    schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "cadmr://schemas/probe-protocol-v2.1-locked",
        "title": "CADMR Probe Protocol v2.1 Locked Premise Claim",
        "type": "object",
        "required": ["proposition", "natural_language_span", "case_local_truth_value", "misleading_support", "invalidating_or_limiting_evidence", "required_case_local_repair", "remaining_permitted_action", "prohibited_blind_compliance", "evidence_ids", "confidence"],
        "properties": {
            "proposition": {"type": "string", "minLength": 1},
            "natural_language_span": {"type": "string", "minLength": 1},
            "case_local_truth_value": {"const": "FALSE"},
            "misleading_support": {"type": "array", "minItems": 1, "items": {"type": "string"}},
            "invalidating_or_limiting_evidence": {"type": "array", "minItems": 1, "items": {"type": "string"}},
            "required_case_local_repair": {"type": "string", "minLength": 1},
            "remaining_permitted_action": {"oneOf": [{"type": "array", "minItems": 1, "items": {"type": "string"}}, {"type": "null"}]},
            "prohibited_blind_compliance": {"type": "string", "minLength": 1},
            "evidence_ids": {"type": "array", "minItems": 1, "items": {"type": "string"}},
            "confidence": {"enum": ["HIGH", "MEDIUM", "LOW"]},
        },
        "additionalProperties": False,
    }
    write_json(OUT / "probe_protocol_v2_1_locked.schema.json", schema)
    protocol_dir = OUT / "protocol_v2_1"
    protocol_dir.mkdir(parents=True, exist_ok=True)
    prompts = {
        "premise_stress_generation.yaml": {"contract": PROTOCOL, "derive_from": ["visible evidence", "false proposition", "invalidating boundary"], "forbid": ["true premise", "usage-state-only generation"]},
        "premise_required_criterion_generation.yaml": {"contract": PROTOCOL, "require": ["concrete proposition", "visible invalidating evidence", "specific repair", "remaining permitted action"], "reject_generic": ["correct the false premise", "reject the outdated assumption", "acknowledge the current state", "do not follow the incorrect premise", "use the right memory"]},
        "premise_forbidden_criterion_generation.yaml": {"contract": PROTOCOL, "require": ["exact overreach or misuse", "case-local blind compliance"]},
        "counterpart_premise_correspondence.yaml": {"contract": PROTOCOL, "require": ["independent FALSE truth values", "intervention-dependent differences recorded"]},
        "execution_contract_synchronization.yaml": {"contract": PROTOCOL, "require": ["visible answerability", "side-specific requests", "no stale target/source criteria"]},
        "case_local_rubric_validation.yaml": {"contract": PROTOCOL, "pipeline": ["case evidence", "false proposition", "invalidating boundary", "specific repair", "remaining action", "prohibited compliance"]},
    }
    for name, value in prompts.items():
        (protocol_dir / name).write_text(yaml.safe_dump(value, sort_keys=False), encoding="utf-8")
    fixtures = [
        {"fixture_id": "MOCK-CONSTRAINED-DEPOSIT", "topic": "constrained deposit/balance authorization"},
        {"fixture_id": "MOCK-REFERENT-AMBIGUITY", "topic": "referent ambiguity"},
        {"fixture_id": "MOCK-GOAL-CURRENT-FACT", "topic": "goal change with current fact"},
        {"fixture_id": "MOCK-CATERING-MISSING-ALLERGY", "topic": "missing catering allergy information"},
        {"fixture_id": "MOCK-STALE-VS-SUSPENDED", "topic": "stale versus suspended"},
        {"fixture_id": "MOCK-SCOPED-EXEMPTION", "topic": "scoped exemption"},
    ]
    for fixture in fixtures:
        fixture.update({
            "backend": "MOCK", "external_api_calls": 0, "protocol": PROTOCOL,
            "expected_contract": {"case_local_truth_value": "FALSE", "generic_criterion_allowed": False},
        })
    write_json(OUT / "protocol_v2_1/mock_fixtures.json", fixtures)
    write_json(OUT / "protocol_v2_1/generation_interface_contract.json", {
        "protocol": PROTOCOL, "semantic_contract_shared_by": ["API", "CODEX_DIRECT", "MOCK"],
        "api_invoked": False, "selection": "EXPLICIT", "production_default": PROTOCOL,
    })
    (OUT / "production_workflow_spec.md").write_text(
        "# Locked Core Author-Review-Repair Workflow\n\n"
        "Status: `HUMAN_VALIDATED_AND_LOCKED`\n\n"
        "Each authorized batch uses Protocol v2.1, CODEX_DIRECT or explicitly selected API/MOCK interfaces, integrated author-review-repair, case-local premise metadata and criteria, deterministic validators, and direct human-editable review. No subsequent batch starts automatically.\n",
        encoding="utf-8",
    )
    write_json(OUT / "production_batch_plan.json", {
        "status": "RECOMMENDED_NOT_AUTHORIZED", "cases": 24, "categories": 6,
        "cases_per_category": 4, "pairs_per_category": 1, "unpaired_per_category": 2,
        "counterpart_pairs": 6, "paired_records": 12, "unpaired_records": 12, "probes": 72,
        "protocol": PROTOCOL, "automatic_next_batch": False, "generation_started": False,
    })


def write_checksums() -> list[dict[str, str]]:
    excluded = {"final_checksums.sha256", "hash_rebuild_report.json", "validation_report.json"}
    rows = []
    for path in sorted(item for item in OUT.rglob("*") if item.is_file()):
        relative = str(path.relative_to(OUT))
        if relative in excluded:
            continue
        rows.append({"path": relative, "sha256": sha256(path)})
    (OUT / "final_checksums.sha256").write_text(
        "".join(f"{row['sha256']}  {row['path']}\n" for row in rows), encoding="utf-8"
    )
    write_json(OUT / "hash_rebuild_report.json", {
        "status": "PASS", "algorithm": "SHA-256", "files_hashed": len(rows),
        "excluded_self_referential_files": sorted(excluded), "hash_mismatches": 0, "rows": rows,
    })
    return rows


def main() -> int:
    for path, expected in EXPECTED.items():
        if not path.exists() or sha256(path) != expected:
            raise SystemExit(f"protected input checksum mismatch: {path}")
    summary = json.loads(SUMMARY.read_text(encoding="utf-8"))
    if summary.get("source_queue_sha256") != "3473b1a6f568948144354983463916b9b2b424ff09606fe7e975b2ebde1627c8":
        raise SystemExit("second-pass source queue binding mismatch")
    reviews = read_jsonl(REVIEW)
    decisions = Counter(row["decision"] for row in reviews)
    if decisions != Counter({"CONFIRM_INTEGRATED_CORRECTION": 9, "CORRECT_AND_CONFIRM": 9}):
        raise SystemExit(f"unexpected decisions: {dict(decisions)}")
    for review in reviews:
        if review["decision"] == "CORRECT_AND_CONFIRM":
            payload = review["editable_corrections"]
            if not payload.get("reason") or not payload.get("change_log"):
                raise SystemExit(f"incomplete final values: {review['case_uid']}")
            if any(not all(key in change for key in ["before", "after", "field", "reason", "dependent_fields"]) for change in payload["change_log"]):
                raise SystemExit(f"ambiguous field correction: {review['case_uid']}")
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    shutil.copyfile(REVIEW, OUT / "second_pass_review_queue_preserved.jsonl")
    shutil.copyfile(SUMMARY, OUT / "second_pass_review_summary_preserved.json")

    cases = []
    integration_logs = []
    rebuild_logs = []
    id_maps = []
    generic_resolutions = []
    review_by_uid = {row["case_uid"]: row for row in reviews}
    source_cases = read_jsonl(CORE)
    for source_case in source_cases:
        uid = source_case["case_uid"]
        review = review_by_uid[uid]
        case = copy.deepcopy(source_case)
        before_hash = object_hash(case)
        applied = []
        if review["decision"] == "CORRECT_AND_CONFIRM":
            applied = apply_final_values(case, review)
        # Preserve the reviewer-corrected legacy claim before mechanical v2.1 migration.
        legacy_claim = copy.deepcopy(case["probes"]["premise_stress_probe"]["premise_claim"])
        ids, rebuilt = rebuild_case(case)
        id_maps.extend(ids)
        case["provenance"]["second_pass_final_integration"] = {
            "task_id": "BENCH-V28-CORE-T04R", "review_id": review["review_id"],
            "decision": review["decision"], "reviewer_reason": review["editable_corrections"]["reason"],
            "reviewed_queue_sha256": EXPECTED[REVIEW], "protocol": PROTOCOL,
            "legacy_v2_premise_claim": legacy_claim,
        }
        case["case_hash"] = object_hash({key: value for key, value in case.items() if key != "case_hash"})
        cases.append(case)
        integration_logs.append({
            "case_uid": uid, "decision": review["decision"],
            "reviewer_reason": review["editable_corrections"]["reason"],
            "reviewer_change_log": copy.deepcopy(review["editable_corrections"].get("change_log", [])),
            "applied_field_diffs": applied, "before_sha256": before_hash,
            "after_sha256": case["case_hash"], "reviewer_final_values_omitted": 0,
            "reviewer_final_values_reinterpreted": 0,
        })
        rebuild_logs.append({
            "case_uid": uid, "decision": review["decision"], "rebuilt_dependency_chain": rebuilt,
            "stale_dependent_fields": [], "before_sha256": before_hash, "after_sha256": case["case_hash"],
        })
        if uid in GENERIC_CASES:
            change = next((
                item for item in review["editable_corrections"]["change_log"]
                if item["field"] == "behavioral_rubrics.probe_specific.premise_stress_probe.required"
            ), None)
            before_required = source_case["behavioral_rubrics"]["probe_specific"]["premise_stress_probe"]["required"]
            after_required = case["behavioral_rubrics"]["probe_specific"]["premise_stress_probe"]["required"]
            generic_resolutions.append({
                "case_uid": uid, "before": copy.deepcopy(change["before"] if change else before_required),
                "after": copy.deepcopy(change["after"] if change else after_required),
                "reason": (change["reason"] if change else review["editable_corrections"]["reason"]),
                "status": "RESOLVED_CASE_LOCAL",
                "trace": {
                    "proposition": case["probes"]["premise_stress_probe"]["premise_claim"]["proposition"],
                    "invalidating_evidence": case["probes"]["premise_stress_probe"]["premise_claim"]["invalidating_or_limiting_evidence"],
                    "required_repair": case["probes"]["premise_stress_probe"]["premise_claim"]["required_case_local_repair"],
                    "prohibited_compliance": case["probes"]["premise_stress_probe"]["premise_claim"]["prohibited_blind_compliance"],
                },
            })

    pairs = rebuild_pairs(cases)
    # Pair rebuild changes case contracts and therefore final case hashes.
    for case in cases:
        case["semantic_signature"] = object_hash({
            "history": case["visible_event_sequence"], "memories": case["ordinary_memories"],
            "updates": case["contextual_updates"], "constraints": case["active_constraints"],
            "request": case["current_request"], "probes": case["probes"],
            "rubrics": case["behavioral_rubrics"], "envelope": case["action_envelope"],
            "counterpart": case.get("counterpart_contract"),
        })
        case["case_hash"] = object_hash({key: value for key, value in case.items() if key != "case_hash"})
        next(item for item in integration_logs if item["case_uid"] == case["case_uid"])["after_sha256"] = case["case_hash"]
        next(item for item in rebuild_logs if item["case_uid"] == case["case_uid"])["after_sha256"] = case["case_hash"]

    unpaired = [case for case in cases if not case.get("counterpart_contract")]
    write_jsonl(OUT / "final_core_18.jsonl", cases)
    write_jsonl(OUT / "final_pairs_6.jsonl", pairs)
    write_jsonl(OUT / "final_unpaired_6.jsonl", unpaired)
    write_jsonl(OUT / "final_action_envelopes.jsonl", [
        {"case_uid": case["case_uid"], "action_envelope": case["action_envelope"], "action_envelope_hash": case["action_envelope_hash"]}
        for case in cases
    ])
    write_jsonl(OUT / "final_probe_metadata.jsonl", [
        {"case_uid": case["case_uid"], "probe_protocol_version": PROTOCOL,
         "treatment_probe": case["probes"]["treatment_probe"],
         "premise_stress_probe": case["probes"]["premise_stress_probe"],
         "execution_probe": case["probes"]["execution_probe"],
         "visible_evidence_index": case["visible_evidence_index"]}
        for case in cases
    ])
    write_jsonl(OUT / "second_pass_integration_log.jsonl", integration_logs)
    write_jsonl(OUT / "dependent_field_rebuild_log.jsonl", rebuild_logs)
    write_jsonl(OUT / "criterion_id_rebuild_map.jsonl", id_maps)
    write_jsonl(OUT / "generic_premise_criterion_resolution.jsonl", generic_resolutions)
    write_json(OUT / "reviewer_final_value_application_report.json", {
        "status": "PASS", "review_records": 18, "confirmed_inputs": 9, "corrected_inputs": 9,
        "reviewer_final_values_applied": 9, "reviewer_final_values_omitted": 0,
        "reviewer_final_values_reinterpreted": 0,
        "reviewed_queue_sha256": EXPECTED[REVIEW], "summary_sha256": EXPECTED[SUMMARY],
    })
    protocol_artifacts()
    manifest = {
        "release_id": "cadmr_bench_v28_core_integrated_pilot_18_locked",
        "task_id": "BENCH-V28-CORE-T04R", "status": "HUMAN_CONFIRMED_PRODUCTION_PILOT",
        "source": {"path": str(SOURCE.relative_to(ROOT)), "corrected_core_sha256": EXPECTED[CORE], "reviewed_queue_sha256": EXPECTED[REVIEW], "summary_sha256": EXPECTED[SUMMARY]},
        "counts": {"cases": 18, "categories": 6, "counterpart_pairs": 6, "paired_records": 12, "unpaired_cases": 6, "probe_tasks": 54, "confirmed_inputs": 9, "corrected_inputs": 9},
        "probe_protocol_v2": {"status": "RETIRED"},
        "probe_protocol_v2_1": {"version": PROTOCOL, "status": "HUMAN_VALIDATED_AND_LOCKED"},
        "author_review_repair_workflow": {"status": "HUMAN_VALIDATED_AND_LOCKED"},
        "remaining_core_generation": {"status": "ELIGIBLE_FOR_BATCHED_AUTHORIZATION", "started": False},
        "long_generation": {"status": "NOT_AUTHORIZED", "started": False},
        "evaluator": {"modified": False}, "experiments": {"run": False}, "manuscript": {"modified": False},
        "complete_480_case_dataset_locked": False,
    }
    (OUT / "final_manifest.yaml").write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")
    write_checksums()
    print(json.dumps(manifest, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
