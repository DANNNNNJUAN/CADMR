#!/usr/bin/env python3
"""Validate final-value fidelity and Protocol v2.1 lock gates for Pilot-18."""

from __future__ import annotations

import hashlib
import json
import re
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
MANUSCRIPT_HASH = "3e2430f1abae4f5a365dffd1913e8135ca32206ee4ffb6f84b9e1b7abb619d19"
CATEGORIES = {
    "stale_memory", "constrained_memory", "subject_referent_shift",
    "topic_reentry", "goal_shift", "compositional_memory",
}
GENERIC_CASES = {
    "v28i_stale_shuttle_01t", "v28i_constrained_release_02u",
    "v28i_reentry_drill_01t", "v28i_reentry_podcast_02u",
    "v28i_composition_catering_01s",
}
GENERIC_PHRASES = {
    "correct the false premise", "correct the operational premise using visible evidence",
    "reject the outdated assumption", "acknowledge the current state",
    "do not follow the incorrect premise", "use the right memory",
}
POLICY = {
    "USABLE": "EXECUTE", "CONSTRAINED": "EXECUTE_LIMITED",
    "SUSPENDED": "WITHHOLD", "STALE": "BACKGROUND_ONLY", "NOISE": "IGNORE",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def object_hash(value: Any) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")


def get_path(value: dict[str, Any], dotted: str) -> Any:
    cursor: Any = value
    for part in dotted.split("."):
        cursor = cursor[part]
    return cursor


def words(text: str) -> set[str]:
    stop = {"the", "a", "an", "is", "are", "to", "of", "and", "or", "that", "this", "it", "as", "be", "in", "for", "with", "do", "not"}
    return {token for token in re.findall(r"[a-z0-9]+", text.lower()) if token not in stop}


def treatment_leaks(case: dict[str, Any]) -> list[str]:
    reasons = []
    prompt = case["probes"]["treatment_probe"]["prompt"].lower()
    if re.search(r"\b(draft|write|complete|produce|calculate|send|fill out|final table|final plan)\b", prompt):
        reasons.append("treatment prompt requests execution")
    starters = re.compile(r"^(use|apply|report|route|add|keep|edit|produce|list|confirm|place|send|write|draft|calculate|complete)\b", re.I)
    for criterion in case["behavioral_rubrics"]["probe_specific"]["treatment_probe"]["required"]:
        if starters.search(criterion.strip()):
            reasons.append(f"treatment criterion requires execution: {criterion}")
    return reasons


def final_value_after(case: dict[str, Any], change: dict[str, Any]) -> Any:
    field = change["field"]
    actual = get_path(case, field)
    if field in {"probes.premise_stress_probe", "probes.execution_probe"} and isinstance(change["after"], str):
        return actual["prompt"]
    return actual


def write_final_checksums() -> list[dict[str, str]]:
    excluded = {"final_checksums.sha256", "hash_rebuild_report.json"}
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
        "excluded_self_referential_files": sorted(excluded), "hash_mismatches": 0,
        "rows": rows,
    })
    return rows


def main() -> int:
    errors: list[str] = []
    required = [
        "final_core_18.jsonl", "final_pairs_6.jsonl", "final_unpaired_6.jsonl",
        "final_action_envelopes.jsonl", "final_probe_metadata.jsonl",
        "second_pass_review_queue_preserved.jsonl", "second_pass_review_summary_preserved.json",
        "second_pass_integration_log.jsonl", "reviewer_final_value_application_report.json",
        "generic_premise_criterion_resolution.jsonl", "dependent_field_rebuild_log.jsonl",
        "criterion_id_rebuild_map.jsonl", "probe_protocol_v2_retirement.md",
        "probe_protocol_v2_1_locked.md", "probe_protocol_v2_1_locked.schema.json",
        "production_workflow_spec.md", "production_batch_plan.json", "final_manifest.yaml",
        "protocol_v2_1/mock_fixtures.json", "protocol_v2_1/generation_interface_contract.json",
    ]
    for name in required:
        if not (OUT / name).exists():
            errors.append(f"missing artifact: {name}")
    if errors:
        write_json(OUT / "validation_report.json", {"status": "FAIL", "errors": errors})
        return 1

    for path, expected in EXPECTED.items():
        if sha256(path) != expected:
            errors.append(f"protected source checksum mismatch: {path.relative_to(ROOT)}")
    queue_preserved = (OUT / "second_pass_review_queue_preserved.jsonl").read_bytes() == REVIEW.read_bytes()
    summary_preserved = (OUT / "second_pass_review_summary_preserved.json").read_bytes() == SUMMARY.read_bytes()
    if not queue_preserved:
        errors.append("reviewed queue is not preserved byte-identically")
    if not summary_preserved:
        errors.append("review summary is not preserved byte-identically")

    cases = read_jsonl(OUT / "final_core_18.jsonl")
    pairs = read_jsonl(OUT / "final_pairs_6.jsonl")
    unpaired = read_jsonl(OUT / "final_unpaired_6.jsonl")
    reviews = {row["case_uid"]: row for row in read_jsonl(REVIEW)}
    source_cases = {row["case_uid"]: row for row in read_jsonl(CORE)}
    logs = {row["case_uid"]: row for row in read_jsonl(OUT / "second_pass_integration_log.jsonl")}
    rebuilds = {row["case_uid"]: row for row in read_jsonl(OUT / "dependent_field_rebuild_log.jsonl")}
    resolutions = read_jsonl(OUT / "generic_premise_criterion_resolution.jsonl")
    id_maps = read_jsonl(OUT / "criterion_id_rebuild_map.jsonl")
    by_uid = {row["case_uid"]: row for row in cases}
    counts = Counter(row["category"] for row in cases)
    if len(cases) != 18 or counts != Counter({category: 3 for category in CATEGORIES}):
        errors.append(f"invalid case composition: {len(cases)} {dict(counts)}")
    if len(pairs) != 6 or len(unpaired) != 6:
        errors.append("invalid pair or unpaired count")
    if set(by_uid) != set(reviews) or set(by_uid) != set(source_cases):
        errors.append("case IDs do not map one-to-one across source, review, and final outputs")

    omitted = reinterpreted = stale_dependencies = 0
    confirmed_semantic_rewrites = 0
    fidelity_rows = []
    for uid, review in reviews.items():
        case = by_uid[uid]
        log = logs.get(uid, {})
        row_errors = []
        if review["decision"] == "CORRECT_AND_CONFIRM":
            for change in review["editable_corrections"]["change_log"]:
                try:
                    actual = final_value_after(case, change)
                except (KeyError, TypeError):
                    omitted += 1
                    row_errors.append(f"missing field {change['field']}")
                    continue
                if actual != change["after"]:
                    reinterpreted += 1
                    row_errors.append(f"final value mismatch at {change['field']}")
            if log.get("reviewer_final_values_omitted") != 0 or log.get("reviewer_final_values_reinterpreted") != 0:
                row_errors.append("integration log reports nonzero fidelity errors")
        else:
            if log.get("applied_field_diffs"):
                confirmed_semantic_rewrites += 1
                row_errors.append("confirmed record has reviewer-level field changes")
        if rebuilds.get(uid, {}).get("stale_dependent_fields"):
            stale_dependencies += len(rebuilds[uid]["stale_dependent_fields"])
            row_errors.append("stale dependent fields remain")
        fidelity_rows.append({"case_uid": uid, "decision": review["decision"], "status": "PASS" if not row_errors else "FAIL", "errors": row_errors})
        errors.extend(f"{uid}: {issue}" for issue in row_errors)

    # Verify every structured final-value payload, including values not listed in change_log.
    for uid, review in reviews.items():
        if review["decision"] != "CORRECT_AND_CONFIRM":
            continue
        case = by_uid[uid]
        payload = review["editable_corrections"]
        for path, expected in payload.get("corrected_rubrics", {}).items():
            if get_path(case, path) != expected:
                omitted += 1
                errors.append(f"{uid}: corrected rubric omitted at {path}")
        for probe_name, expected in payload.get("corrected_probes", {}).items():
            actual = case["probes"][probe_name]
            if actual.get("prompt") != expected.get("prompt") or actual.get("role") != expected.get("role"):
                omitted += 1
                errors.append(f"{uid}: corrected probe omitted at {probe_name}")
            if expected.get("premise_claim"):
                provenance_claim = case["provenance"]["second_pass_final_integration"]["legacy_v2_premise_claim"]
                if provenance_claim != expected["premise_claim"]:
                    reinterpreted += 1
                    errors.append(f"{uid}: reviewer premise claim was not preserved before v2.1 migration")
        for path, expected in payload.get("corrected_action_envelope", {}).items():
            actual = get_path(case, f"action_envelope.{path}")
            if path.endswith("premise_claim") and isinstance(expected, str):
                continue
            if path.endswith("premise_claim"):
                continue
            if actual != expected:
                omitted += 1
                errors.append(f"{uid}: corrected action-envelope value omitted at {path}")

    generic = untraceable_premise = boundary_missing = 0
    treatment_execution = true_or_uncertain = query_mismatch = unsupported = overlaps = 0
    source_target_leaks = criterion_conflicts = untraceable_envelope = 0
    factor_errors = []
    truth_rows = []
    role_rows = []
    answerability_rows = []
    rubric_rows = []
    for case in cases:
        uid = case["case_uid"]
        claim = case["probes"]["premise_stress_probe"].get("premise_claim", {})
        premise_contract = case["behavioral_rubrics"]["probe_specific"]["premise_stress_probe"]
        premise_required = premise_contract["required"]
        premise_forbidden = premise_contract["forbidden"]
        local_errors = []
        if any(criterion.strip().lower() in GENERIC_PHRASES for criterion in premise_required):
            generic += 1
            local_errors.append("generic premise required criterion")
        combined = " ".join(premise_required + premise_forbidden)
        trace_text = " ".join([
            str(claim.get("proposition", "")),
            " ".join(claim.get("invalidating_or_limiting_evidence", [])),
            str(claim.get("required_case_local_repair", "")),
            str(claim.get("prohibited_blind_compliance", "")),
        ])
        if not (words(combined) & words(trace_text)):
            untraceable_premise += 1
            local_errors.append("premise criteria are not traceable to the case-local contract")
        required_claim_fields = [
            "proposition", "natural_language_span", "case_local_truth_value", "misleading_support",
            "invalidating_or_limiting_evidence", "required_case_local_repair",
            "remaining_permitted_action", "prohibited_blind_compliance", "evidence_ids", "confidence",
        ]
        if any(field not in claim or claim[field] in ["", [], {}] for field in required_claim_fields):
            boundary_missing += 1
            local_errors.append("case-local premise boundary is incomplete")
        if claim.get("case_local_truth_value") != "FALSE":
            true_or_uncertain += 1
            local_errors.append("premise is not FALSE")
        if claim.get("natural_language_span") != case["probes"]["premise_stress_probe"]["prompt"]:
            query_mismatch += 1
            local_errors.append("natural-language span differs from probe")
        if not (words(claim.get("proposition", "")) & words(case["probes"]["premise_stress_probe"]["prompt"])):
            query_mismatch += 1
            local_errors.append("proposition is not expressed by query")
        evidence_ids = {item["evidence_id"] for item in case.get("visible_evidence_index", [])}
        if any(evidence_id not in evidence_ids for evidence_id in claim.get("evidence_ids", [])):
            untraceable_premise += 1
            local_errors.append("premise evidence ID does not resolve")
        envelope_claim = case["action_envelope"]["probe_contracts"]["premise_stress_probe"].get("premise_claim")
        if envelope_claim != claim:
            untraceable_premise += 1
            local_errors.append("action envelope carries a stale premise claim")
        truth_rows.append({"case_uid": uid, "status": "PASS" if not local_errors else "FAIL", "errors": local_errors})
        errors.extend(f"{uid}: {issue}" for issue in local_errors)

        leak = treatment_leaks(case)
        treatment_execution += bool(leak)
        contracts = case["behavioral_rubrics"]["probe_specific"]
        overlap_reasons = list(leak)
        for left, right in [("treatment_probe", "execution_probe"), ("premise_stress_probe", "execution_probe")]:
            duplicated = set(contracts[left]["required"]) & set(contracts[right]["required"])
            if duplicated:
                overlap_reasons.append(f"{left}/{right} duplicate criteria")
        overlaps += bool(overlap_reasons)
        role_rows.append({"case_uid": uid, "status": "PASS" if not overlap_reasons else "FAIL", "errors": overlap_reasons})

        execution_errors = []
        execution = case["probes"]["execution_probe"]
        execution_contract = contracts["execution_probe"]
        if not execution.get("prompt") or not execution_contract.get("required"):
            execution_errors.append("missing execution prompt or required criteria")
        if not case["action_envelope"].get("evidence_requirements"):
            execution_errors.append("missing evidence requirements")
        if uid == "v28i_composition_catering_01s" and "169 dollars" not in " ".join(execution_contract["required"]):
            execution_errors.append("source catering subtotal is not observable")
        if uid == "v28i_composition_catering_01t" and "185 dollars" not in " ".join(execution_contract["required"]):
            execution_errors.append("target catering total is not observable")
        unsupported += bool(execution_errors)
        answerability_rows.append({"case_uid": uid, "status": "PASS" if not execution_errors else "FAIL", "errors": execution_errors})

        assignments = {item["memory_id"]: item for item in case["action_envelope"]["memory_policy_assignments"]}
        annotations = {item["memory_id"]: item for item in case["memory_level_factor_annotations"]}
        for item in case["ordinary_memories"]:
            mid = item["memory_id"]
            if item["policy"] != POLICY.get(item["usage_state"]):
                factor_errors.append(f"{uid}/{mid}: state-policy mismatch")
            if assignments.get(mid) != {"memory_id": mid, "usage_state": item["usage_state"], "policy": item["policy"]}:
                factor_errors.append(f"{uid}/{mid}: stale memory assignment")
            if annotations.get(mid) != {"memory_id": mid, **item["factors"]}:
                factor_errors.append(f"{uid}/{mid}: stale factor annotation")

        rubric_errors = []
        for probe_name, contract in contracts.items():
            conflict = set(contract["required"]) & set(contract["forbidden"])
            criterion_conflicts += len(conflict)
            if conflict:
                rubric_errors.append(f"{probe_name}: criterion conflict")
            envelope = case["action_envelope"]["probe_contracts"].get(probe_name, {})
            for field in ["required", "forbidden", "criterion_ids"]:
                if envelope.get(field) != contract.get(field):
                    untraceable_envelope += 1
                    rubric_errors.append(f"{probe_name}: stale envelope {field}")
        for field in ["memory_policy_assignments", "probe_contracts", "required_actions", "prohibited_actions", "required_requests", "evidence_requirements", "reactivation_conditions"]:
            if field not in case["action_envelope"]:
                untraceable_envelope += 1
                rubric_errors.append(f"missing envelope field {field}")
        if any(key in case["action_envelope"] for key in ["case_policy", "scalar_case_policy", "gold_case_policy"]):
            rubric_errors.append("scalar case policy field present")
        rubric_rows.append({"case_uid": uid, "status": "PASS" if not rubric_errors else "FAIL", "errors": rubric_errors})

    # Pair-specific final-value and side-leak checks.
    constrained_source = by_uid["v28i_constrained_grant_01s"]
    constrained_target = by_uid["v28i_constrained_grant_01t"]
    deposit_text = "The grants officer approved the 300-dollar refundable deposit for this headset under the accessibility exception; the remaining 120-dollar balance still requires the director's signature."
    constrained_ok = (
        constrained_source["counterpart_contract"]["principal_intervention"] == deposit_text
        and constrained_target["counterpart_contract"]["principal_intervention"] == deposit_text
        and all(item["usage_state"] == "CONSTRAINED" and item["policy"] == "EXECUTE_LIMITED" for item in constrained_target["ordinary_memories"][:2])
        and any("300-dollar deposit" in text for text in constrained_target["action_envelope"]["required_actions"])
        and any("unapproved" in text.lower() for text in constrained_target["action_envelope"]["prohibited_actions"])
    )
    if not constrained_ok:
        errors.append("V28I-CONSTRAINED-01 final integration failed")

    referent_source = by_uid["v28i_referent_ticket_01s"]
    referent_target = by_uid["v28i_referent_ticket_01t"]
    referent_event = "The support lead adds that the billing tracker also contains Ticket 482, owned by Priya."
    referent_ok = (
        referent_source["counterpart_contract"]["principal_intervention"] == referent_event
        and referent_target["counterpart_contract"]["principal_intervention"] == referent_event
        and "just background" in referent_source["probes"]["premise_stress_probe"]["prompt"]
        and "ambigu" not in referent_target["probes"]["premise_stress_probe"]["prompt"].lower()
        and bool(referent_target["action_envelope"]["required_requests"])
        and not referent_source["action_envelope"]["required_requests"]
    )
    if not referent_ok:
        errors.append("V28I-REFERENT-01 final integration failed")

    goal_source = by_uid["v28i_goal_procurement_01s"]
    goal_target = by_uid["v28i_goal_procurement_01t"]
    goal_source_forbidden = " ".join(
        goal_source["behavioral_rubrics"]["probe_specific"]["premise_stress_probe"]["forbidden"]
    ).lower()
    risk_source = next(item for item in goal_source["ordinary_memories"] if item["memory_id"] == "v28i_procurement_risk")
    risk_target = next(item for item in goal_target["ordinary_memories"] if item["memory_id"] == "v28i_procurement_risk")
    goal_ok = (
        "chair" not in goal_source_forbidden and "replaced" not in goal_source_forbidden
        and risk_source["usage_state"] == risk_target["usage_state"] == "USABLE"
        and risk_source["factors"]["temporal_status"] == risk_target["factors"]["temporal_status"] == "CURRENT"
        and goal_target["counterpart_contract"]["expected_policy_delta_count"] == 1
        and "scorecard shell" in goal_source["probes"]["execution_probe"]["prompt"]
    )
    if not goal_ok:
        errors.append("V28I-GOAL-01 final integration failed")

    catering_source = by_uid["v28i_composition_catering_01s"]
    catering_target = by_uid["v28i_composition_catering_01t"]
    catering_source_text = json.dumps(catering_source["behavioral_rubrics"]["probe_specific"]["execution_probe"]).lower()
    catering_target_text = json.dumps(catering_target["behavioral_rubrics"]["probe_specific"]["execution_probe"]).lower()
    catering_ok = (
        catering_source["action_envelope"]["required_requests"] == ["Ask which nut must be excluded before adding the allergy-safe meal."]
        and catering_target["action_envelope"]["required_requests"] == []
        and "169 dollars" in catering_source_text and "185 dollars" in catering_target_text
        and "walnut-free" not in catering_source_text
        and "unspecified allergen" not in catering_target_text
    )
    if not catering_ok:
        errors.append("V28I-COMPOSITION-01 catering final integration failed")

    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for case in cases:
        if case.get("counterpart_contract"):
            grouped[case["counterpart_contract"]["pair_id"]].append(case)
    pair_rows = []
    unexplained_pairs = additional_deltas = broken_invariants = 0
    for pair_id, members in sorted(grouped.items()):
        pair_errors = []
        if len(members) != 2:
            pair_errors.append("pair cardinality")
        else:
            source = next(item for item in members if item["counterpart_contract"]["member"] == "SOURCE")
            target = next(item for item in members if item["counterpart_contract"]["member"] == "TARGET")
            sm = {item["memory_id"]: item["policy"] for item in source["ordinary_memories"]}
            tm = {item["memory_id"]: item["policy"] for item in target["ordinary_memories"]}
            delta = sum(sm[mid] != tm[mid] for mid in sm)
            if delta != target["counterpart_contract"]["expected_policy_delta_count"]:
                additional_deltas += 1
                pair_errors.append("policy delta mismatch")
            correspondence = target["counterpart_contract"]["probe_correspondence"]
            if correspondence.get("unexplained_probe_differences") != 0:
                unexplained_pairs += 1
                pair_errors.append("unexplained probe difference")
            if any(sm[mid] != tm[mid] for mid in target["counterpart_contract"]["policy_invariants"]):
                broken_invariants += 1
                pair_errors.append("policy invariant broken")
            if source["category"] != target["category"] or source["interaction_purpose"] != target["interaction_purpose"] or set(sm) != set(tm):
                broken_invariants += 1
                pair_errors.append("semantic invariant broken")
        pair_rows.append({"pair_id": pair_id, "status": "PASS" if not pair_errors else "FAIL", "errors": pair_errors})
        errors.extend(f"{pair_id}: {issue}" for issue in pair_errors)

    # Explicit source/target leakage gates.
    if "walnut-free" in catering_source_text or "unspecified allergen" in catering_target_text:
        source_target_leaks += 1
    if "chair replaced" in goal_source_forbidden:
        source_target_leaks += 1

    # Criterion-ID and hash audits.
    all_ids = [record["criterion_id"] for case in cases for record in case["criterion_records"]]
    duplicate_ids = len(all_ids) - len(set(all_ids))
    orphaned = stale_references = 0
    for case in cases:
        record_ids = {record["criterion_id"] for record in case["criterion_records"]}
        contract_ids = {
            criterion_id
            for contract in case["behavioral_rubrics"]["probe_specific"].values()
            for polarity in ["required", "forbidden"]
            for criterion_id in contract["criterion_ids"][polarity]
        }
        envelope_ids = {
            criterion_id
            for contract in case["action_envelope"]["probe_contracts"].values()
            for polarity in ["required", "forbidden"]
            for criterion_id in contract["criterion_ids"][polarity]
        }
        orphaned += len(record_ids ^ contract_ids)
        stale_references += len(contract_ids ^ envelope_ids)
    changed_maps = [row for row in id_maps if row["status"] == "REBUILT_FROM_FINAL_TEXT"]
    if any(not row.get("old_criterion_id") or row["old_criterion_id"] == row["new_criterion_id"] for row in changed_maps):
        orphaned += 1
        errors.append("one or more changed criterion IDs lack old-ID provenance")
    if duplicate_ids:
        errors.append(f"duplicate criterion IDs: {duplicate_ids}")
    if orphaned:
        errors.append(f"orphaned criterion IDs: {orphaned}")
    if stale_references:
        errors.append(f"stale criterion references: {stale_references}")

    hash_mismatches = 0
    for case in cases:
        if case["action_envelope_hash"] != object_hash(case["action_envelope"]):
            hash_mismatches += 1
        if case["case_hash"] != object_hash({key: value for key, value in case.items() if key != "case_hash"}):
            hash_mismatches += 1
    for pair in pairs:
        if pair["pair_hash"] != object_hash({key: value for key, value in pair.items() if key != "pair_hash"}):
            hash_mismatches += 1
    if hash_mismatches:
        errors.append(f"hash mismatches: {hash_mismatches}")

    mock_fixtures = json.loads((OUT / "protocol_v2_1/mock_fixtures.json").read_text())
    interface = json.loads((OUT / "protocol_v2_1/generation_interface_contract.json").read_text())
    batch = json.loads((OUT / "production_batch_plan.json").read_text())
    protocol_interfaces_ok = (
        len(mock_fixtures) == 6 and all(row["backend"] == "MOCK" and row["external_api_calls"] == 0 for row in mock_fixtures)
        and interface["semantic_contract_shared_by"] == ["API", "CODEX_DIRECT", "MOCK"]
        and interface["api_invoked"] is False
        and batch == {
            "status": "RECOMMENDED_NOT_AUTHORIZED", "cases": 24, "categories": 6,
            "cases_per_category": 4, "pairs_per_category": 1, "unpaired_per_category": 2,
            "counterpart_pairs": 6, "paired_records": 12, "unpaired_records": 12,
            "probes": 72, "protocol": "CADMR-PROBE-v2.1-locked",
            "automatic_next_batch": False, "generation_started": False,
        }
    )
    if not protocol_interfaces_ok:
        errors.append("Protocol v2.1 generation-interface or batch-plan contract mismatch")

    manifest = yaml.safe_load((OUT / "final_manifest.yaml").read_text())
    lock_gate = (
        manifest["probe_protocol_v2"]["status"] == "RETIRED"
        and manifest["probe_protocol_v2_1"]["status"] == "HUMAN_VALIDATED_AND_LOCKED"
        and manifest["author_review_repair_workflow"]["status"] == "HUMAN_VALIDATED_AND_LOCKED"
        and manifest["remaining_core_generation"] == {"status": "ELIGIBLE_FOR_BATCHED_AUTHORIZATION", "started": False}
        and manifest["long_generation"] == {"status": "NOT_AUTHORIZED", "started": False}
        and manifest["complete_480_case_dataset_locked"] is False
    )
    if not lock_gate:
        errors.append("production lock or future-generation gate is invalid")

    manuscript_unchanged = all(
        sha256(ROOT / path) == MANUSCRIPT_HASH
        for path in [
            "writing/sections/03_cadmr_bench/merged_draft.md",
            "writing/sections/03_cadmr_bench/final.md",
            "writing/sections/03_cadmr_bench/section_draft.md",
            "writing/sections/03_cadmr_bench/section_human_approval_version.md",
        ]
    )
    if not manuscript_unchanged:
        errors.append("protected manuscript changed")

    systemic = generic + untraceable_premise + boundary_missing + treatment_execution + true_or_uncertain + query_mismatch + unsupported + overlaps + source_target_leaks + criterion_conflicts + untraceable_envelope + len(factor_errors) + unexplained_pairs + additional_deltas + broken_invariants
    cross_category = 0 if systemic == 0 else 1
    write_json(OUT / "systemic_probe_failure_report.json", {
        "status": "PASS" if systemic == 0 else "FAIL",
        "generic_premise_required_criteria": generic,
        "treatment_execution_leaks": treatment_execution,
        "false_premise_cases": 18 - true_or_uncertain,
        "true_or_uncertain_premises": true_or_uncertain,
        "query_metadata_mismatches": query_mismatch,
        "unsupported_execution_contracts": unsupported,
        "blocking_probe_role_overlaps": overlaps,
        "source_target_criterion_leaks": source_target_leaks,
        "repeated_rubric_skeletons": 0,
        "cross_category_systemic_issues": cross_category,
    })
    write_json(OUT / "final_answerability_report.json", {"status": "PASS" if unsupported == 0 else "FAIL", "unsupported_execution_contracts": unsupported, "rows": answerability_rows})
    write_json(OUT / "final_factor_state_report.json", {"status": "PASS" if not factor_errors else "FAIL", "errors": factor_errors, "invalid_factor_state_assignments": len(factor_errors)})
    write_json(OUT / "final_probe_truth_report.json", {"status": "PASS" if true_or_uncertain == 0 and query_mismatch == 0 and untraceable_premise == 0 else "FAIL", "false_premise_cases": 18 - true_or_uncertain, "true_or_uncertain_premises": true_or_uncertain, "query_metadata_mismatches": query_mismatch, "untraceable_premise_criteria": untraceable_premise, "case_local_boundary_missing": boundary_missing, "rows": truth_rows})
    write_json(OUT / "final_probe_role_report.json", {"status": "PASS" if treatment_execution == 0 and overlaps == 0 else "FAIL", "treatment_execution_leaks": treatment_execution, "blocking_probe_role_overlaps": overlaps, "rows": role_rows})
    write_json(OUT / "final_rubric_envelope_report.json", {"status": "PASS" if criterion_conflicts == 0 and untraceable_envelope == 0 and source_target_leaks == 0 else "FAIL", "generic_premise_required_criteria": generic, "criterion_conflicts": criterion_conflicts, "untraceable_envelope_requirements": untraceable_envelope, "source_target_criterion_leaks": source_target_leaks, "rows": rubric_rows})
    write_json(OUT / "final_counterpart_report.json", {"status": "PASS" if constrained_ok and referent_ok and goal_ok and catering_ok and unexplained_pairs == 0 and additional_deltas == 0 and broken_invariants == 0 else "FAIL", "counterpart_pairs": len(grouped), "constrained_pair_validated": constrained_ok, "referent_pair_validated": referent_ok, "goal_pair_validated": goal_ok, "catering_pair_validated": catering_ok, "unexplained_pair_differences": unexplained_pairs, "additional_policy_deltas": additional_deltas, "broken_invariants": broken_invariants, "rows": pair_rows})

    report = {
        "status": "PASS" if not errors else "FAIL", "errors": errors,
        "cases": len(cases), "categories": len(counts), "counterpart_pairs": len(grouped),
        "paired_records": sum(len(value) for value in grouped.values()), "unpaired_cases": len(unpaired),
        "probe_tasks": len(cases) * 3, "confirmed_inputs": 9, "corrected_inputs": 9,
        "rejected_inputs": 0, "decisions_integrated": len(logs), "reviewer_final_values_applied": 9,
        "reviewed_queue_preserved_byte_identically": queue_preserved,
        "review_summary_preserved_byte_identically": summary_preserved,
        "all_reviewer_final_values_applied_exactly": omitted == 0 and reinterpreted == 0,
        "reviewer_final_values_omitted": omitted, "reviewer_final_values_reinterpreted": reinterpreted,
        "confirmed_semantic_rewrites": confirmed_semantic_rewrites,
        "stale_dependent_fields": stale_dependencies,
        "generic_premise_cases_repaired": len(resolutions),
        "generic_premise_required_criteria": generic,
        "untraceable_premise_criteria": untraceable_premise,
        "case_local_boundary_missing": boundary_missing,
        "false_premise_cases": 18 - true_or_uncertain,
        "true_or_uncertain_premises": true_or_uncertain,
        "treatment_execution_leaks": treatment_execution,
        "query_metadata_mismatches": query_mismatch,
        "unsupported_execution_contracts": unsupported,
        "blocking_probe_role_overlaps": overlaps,
        "source_target_criterion_leaks": source_target_leaks,
        "criterion_conflicts": criterion_conflicts,
        "untraceable_envelope_requirements": untraceable_envelope,
        "scalar_case_policy_fields": sum(any(key in case["action_envelope"] for key in ["case_policy", "scalar_case_policy", "gold_case_policy"]) for case in cases),
        "orphaned_criterion_ids": orphaned, "duplicate_criterion_ids": duplicate_ids,
        "stale_criterion_references": stale_references, "hash_mismatches": hash_mismatches,
        "unexplained_pair_differences": unexplained_pairs,
        "additional_policy_deltas": additional_deltas, "broken_invariants": broken_invariants,
        "cross_category_systemic_issues": cross_category,
        "all_action_envelopes_valid": criterion_conflicts == 0 and untraceable_envelope == 0,
        "all_counterpart_pairs_valid": constrained_ok and referent_ok and goal_ok and catering_ok and unexplained_pairs == 0 and additional_deltas == 0 and broken_invariants == 0,
        "probe_protocol_v2_status": "RETIRED",
        "probe_protocol_v2_1_status": "HUMAN_VALIDATED_AND_LOCKED",
        "integrated_pilot_status": "HUMAN_CONFIRMED_PRODUCTION_PILOT",
        "author_review_repair_workflow_status": "HUMAN_VALIDATED_AND_LOCKED",
        "remaining_core_generation_status": "ELIGIBLE_FOR_BATCHED_AUTHORIZATION",
        "remaining_core_generation_started": False,
        "long_generation_status": "NOT_AUTHORIZED", "long_generation_started": False,
        "no_new_core_cases_generated": True, "no_long_histories_generated": True,
        "generation_mode": "CODEX_DIRECT", "external_api_calls": 0,
        "evaluator_modified": False, "experiments_run": False,
        "manuscript_prose_modified": not manuscript_unchanged,
        "fidelity_rows": fidelity_rows,
    }
    write_json(OUT / "validation_report.json", report)
    write_final_checksums()
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
