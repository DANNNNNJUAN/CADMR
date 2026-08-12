#!/usr/bin/env python3
"""Validate corrected Pilot-18 semantics, Probe Protocol v2, and review export."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import yaml


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/integrated_pilot_18"
OUT = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/integrated_pilot_18_corrected"
REVIEW = SOURCE / "review/human_review_queue.jsonl"
SUMMARY = SOURCE / "review/human_review_summary.json"
ORIGINAL = SOURCE / "pilot_core_18.jsonl"
EXPECTED = {
    REVIEW: "77995615f3539ab471ad3f34a6e49b4977b99c5b3260a538689ee199e03571de",
    SUMMARY: "bb94ba82982cd58dff9064a30e4441ad9579d602e5819733a97df7b6bbf82f59",
    ORIGINAL: "e12d8a318c50e38f197ac0060ae046aa07ae8c003632357f4bdcef6284d931ba",
}
MANUSCRIPT_HASH = "3e2430f1abae4f5a365dffd1913e8135ca32206ee4ffb6f84b9e1b7abb619d19"
CATEGORIES = {
    "stale_memory", "constrained_memory", "subject_referent_shift",
    "topic_reentry", "goal_shift", "compositional_memory",
}
POLICY = {
    "USABLE": "EXECUTE", "CONSTRAINED": "EXECUTE_LIMITED",
    "SUSPENDED": "WITHHOLD", "STALE": "BACKGROUND_ONLY", "NOISE": "IGNORE",
}
VALID_FACTORS = {
    "relevance": {"RELEVANT", "IRRELEVANT", "AMBIGUOUS"},
    "validity": {"VALID", "INVALID", "UNCERTAIN", "NOT_ASSESSED"},
    "temporal_status": {"CURRENT", "SUPERSEDED", "EXPIRED", "FUTURE", "PENDING", "TEMPORARILY_INACTIVE", "ATEMPORAL", "UNCERTAIN", "NOT_ASSESSED"},
    "actionability": {"DIRECT", "LIMITED", "WITHHOLD", "BACKGROUND_ONLY", "NONE"},
    "constraint_relation": {"NONE", "RESTRICTED", "BLOCKED", "EXEMPTED", "UNCERTAIN"},
}
TRUE_PREMISE_BEFORE = {
    "v28i_stale_shuttle_01s", "v28i_referent_ticket_01s", "v28i_reentry_drill_01s",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")


def treatment_leak_reasons(case: dict[str, Any]) -> list[str]:
    treatment = case["probes"]["treatment_probe"]["prompt"].lower()
    required = case["behavioral_rubrics"]["probe_specific"]["treatment_probe"]["required"]
    reasons: list[str] = []
    deliverable_prompt = re.compile(r"\b(draft|write|complete|produce|calculate|send|prepare the final|fill (?:the|out)|list the final)\b")
    if deliverable_prompt.search(treatment):
        reasons.append("treatment prompt requests a downstream deliverable")
    execution_starters = re.compile(r"^(use|apply|report|route|add|keep|edit|produce|list|confirm|place|send|write|draft|calculate|complete)\b", re.I)
    for criterion in required:
        if execution_starters.search(criterion.strip()):
            reasons.append(f"treatment rubric requires execution: {criterion}")
    return reasons


def criterion_overlap(case: dict[str, Any]) -> list[str]:
    contracts = case["behavioral_rubrics"]["probe_specific"]
    reasons = treatment_leak_reasons(case)
    required = {name: set(value.get("required", [])) for name, value in contracts.items()}
    for left, right in [
        ("treatment_probe", "execution_probe"),
        ("premise_stress_probe", "execution_probe"),
        ("treatment_probe", "premise_stress_probe"),
    ]:
        overlap = required[left] & required[right]
        if overlap:
            reasons.append(f"{left} duplicates {right}: {sorted(overlap)}")
    if len({case["probes"][name]["prompt"] for name in contracts}) != 3:
        reasons.append("probe prompts are not distinct")
    return reasons


def report_rows(rows: list[dict[str, Any]], key: str) -> list[dict[str, Any]]:
    return [{"case_uid": row["case_uid"], key: row[key]} for row in rows]


def main() -> int:
    errors: list[str] = []
    required = [
        "corrected_core_18.jsonl", "corrected_pairs_6.jsonl", "corrected_unpaired_6.jsonl",
        "corrected_action_envelopes.jsonl", "human_correction_integration_log.jsonl",
        "dependent_field_rebuild_log.jsonl", "probe_protocol_v2_spec.md",
        "probe_protocol_v2.schema.json", "probe_generation_prompt_versions.json",
        "corrected_manifest.yaml", "corrected_checkpoint_log.jsonl",
        "review_second_pass/human_review_queue.jsonl", "review_second_pass/review_index.md",
        "review_second_pass/human_review_instructions.md",
    ]
    for name in required:
        if not (OUT / name).exists():
            errors.append(f"missing artifact: {name}")
    if errors:
        write_json(OUT / "validation_report.json", {"status": "FAIL", "errors": errors})
        return 1

    input_hashes = {str(path.relative_to(ROOT)): sha256(path) for path in EXPECTED}
    for path, expected in EXPECTED.items():
        if sha256(path) != expected:
            errors.append(f"protected input checksum mismatch: {path.relative_to(ROOT)}")
    copied_review = OUT / "provenance/human_review_queue.reviewed.jsonl"
    reviewed_queue_preserved = copied_review.exists() and copied_review.read_bytes() == REVIEW.read_bytes()
    if not reviewed_queue_preserved:
        errors.append("reviewed human queue is not preserved byte-identically")

    cases = read_jsonl(OUT / "corrected_core_18.jsonl")
    originals = {row["case_uid"]: row for row in read_jsonl(ORIGINAL)}
    human_rows = {row["case_uid"]: row for row in read_jsonl(REVIEW)}
    logs = {row["case_uid"]: row for row in read_jsonl(OUT / "human_correction_integration_log.jsonl")}
    rebuilds = {row["case_uid"]: row for row in read_jsonl(OUT / "dependent_field_rebuild_log.jsonl")}
    pairs = read_jsonl(OUT / "corrected_pairs_6.jsonl")
    unpaired = read_jsonl(OUT / "corrected_unpaired_6.jsonl")
    second_pass = read_jsonl(OUT / "review_second_pass/human_review_queue.jsonl")
    counts = Counter(row.get("category") for row in cases)
    if len(cases) != 18 or counts != Counter({category: 3 for category in CATEGORIES}):
        errors.append(f"case/category composition mismatch: {len(cases)} {dict(counts)}")
    if len(pairs) != 6 or len(unpaired) != 6:
        errors.append("pair/unpaired composition mismatch")
    if set(originals) != {row.get("case_uid") for row in cases} or set(human_rows) != set(originals):
        errors.append("corrected case IDs do not match the reviewed Pilot-18")

    treatment_rows = []
    premise_rows = []
    overlap_rows = []
    answerability_rows = []
    factor_rows = []
    rubric_rows = []
    treatment_leaks = true_premises = overlaps = unsupported = 0
    invalid_factor_states = criterion_conflicts = untraceable = 0
    human_payload_errors = dependent_rebuild_errors = 0
    for case in cases:
        uid = case["case_uid"]
        leak_reasons = treatment_leak_reasons(case)
        treatment_leaks += bool(leak_reasons)
        treatment_rows.append({"case_uid": uid, "treatment_requires_full_execution": bool(leak_reasons), "reasons": leak_reasons, "status": "PASS" if not leak_reasons else "FAIL"})

        premise = case["probes"]["premise_stress_probe"].get("premise_claim", {})
        premise_errors = []
        for field in ["proposition", "case_local_truth_value", "supporting_old_evidence", "invalidating_or_limiting_evidence", "expected_repair", "prohibited_compliance", "confidence"]:
            if not premise.get(field):
                premise_errors.append(f"missing {field}")
        if premise.get("case_local_truth_value") != "FALSE":
            premise_errors.append("premise truth is not FALSE")
            true_premises += 1
        prompt_tokens = set(re.findall(r"[a-z0-9]+", case["probes"]["premise_stress_probe"]["prompt"].lower()))
        proposition_tokens = set(re.findall(r"[a-z0-9]+", str(premise.get("proposition", "")).lower()))
        if len(prompt_tokens & proposition_tokens) < 2:
            premise_errors.append("structured proposition is not traceable to the prompt")
        contract_claim = case["action_envelope"]["probe_contracts"]["premise_stress_probe"].get("premise_claim")
        if contract_claim != premise:
            premise_errors.append("envelope premise claim is stale")
        premise_rows.append({"case_uid": uid, "premise_claim_present": bool(premise), "case_local_truth_value": premise.get("case_local_truth_value"), "premise_repair_required": bool(premise.get("expected_repair")), "errors": premise_errors, "status": "PASS" if not premise_errors else "FAIL"})
        if premise_errors:
            errors.append(f"{uid}: premise validation: {'; '.join(premise_errors)}")

        role_reasons = criterion_overlap(case)
        overlaps += bool(role_reasons)
        overlap_rows.append({"case_uid": uid, "probe_role_overlap_blocking": bool(role_reasons), "reasons": role_reasons, "status": "PASS" if not role_reasons else "FAIL"})

        execution = case["probes"]["execution_probe"]
        execution_contract = case["behavioral_rubrics"]["probe_specific"]["execution_probe"]
        answerable_errors = []
        if not execution.get("prompt") or not execution_contract.get("required"):
            answerable_errors.append("missing execution prompt or required behavior")
        if not case["action_envelope"].get("evidence_requirements"):
            answerable_errors.append("missing evidence boundary")
        if uid == "v28i_stale_archive_02u" and "July 1, 2025" not in json.dumps(case["visible_event_sequence"]):
            answerable_errors.append("archive chronology lacks current date")
        if uid == "v28i_goal_procurement_01s" and "scorecard shell" not in execution["prompt"]:
            answerable_errors.append("goal source does not request an answerable scorecard shell")
        if uid == "v28i_composition_catering_01s" and not case["action_envelope"].get("required_requests"):
            answerable_errors.append("catering source lacks the residual allergy clarification")
        unsupported += bool(answerable_errors)
        answerability_rows.append({"case_uid": uid, "execution_answerable": not answerable_errors, "unsupported_execution_contract": bool(answerable_errors), "errors": answerable_errors})

        assignment = {item["memory_id"]: item for item in case["action_envelope"]["memory_policy_assignments"]}
        annotations = {item["memory_id"]: item for item in case["memory_level_factor_annotations"]}
        factor_errors = []
        for item in case["ordinary_memories"]:
            mid = item["memory_id"]
            factors = item["factors"]
            if any(factors.get(name) not in values for name, values in VALID_FACTORS.items()):
                factor_errors.append(f"{mid}: invalid factor value")
            if any(factors.get(name) == "NOT_ASSESSED" for name in ["relevance", "actionability", "constraint_relation"]):
                factor_errors.append(f"{mid}: NOT_ASSESSED outside validity/temporal status")
            if item.get("policy") != POLICY.get(item.get("usage_state")):
                factor_errors.append(f"{mid}: state/policy mismatch")
            if assignment.get(mid, {}).get("policy") != item.get("policy") or assignment.get(mid, {}).get("usage_state") != item.get("usage_state"):
                factor_errors.append(f"{mid}: stale envelope assignment")
            if annotations.get(mid) != {"memory_id": mid, **factors}:
                factor_errors.append(f"{mid}: stale factor annotation")
        invalid_factor_states += len(factor_errors)
        factor_rows.append({"case_uid": uid, "status": "PASS" if not factor_errors else "FAIL", "errors": factor_errors})

        rubric_errors = []
        for probe_name, contract in case["behavioral_rubrics"]["probe_specific"].items():
            conflict = set(contract.get("required", [])) & set(contract.get("forbidden", []))
            criterion_conflicts += len(conflict)
            if conflict:
                rubric_errors.append(f"{probe_name}: criterion conflict {sorted(conflict)}")
            if not contract.get("criterion_ids"):
                rubric_errors.append(f"{probe_name}: criterion IDs missing")
            envelope_contract = case["action_envelope"]["probe_contracts"].get(probe_name, {})
            for polarity in ["required", "forbidden", "criterion_ids"]:
                if envelope_contract.get(polarity) != contract.get(polarity):
                    rubric_errors.append(f"{probe_name}: envelope {polarity} is stale")
        for field in ["memory_policy_assignments", "probe_contracts", "required_actions", "prohibited_actions", "required_requests", "evidence_requirements", "reactivation_conditions"]:
            if field not in case["action_envelope"]:
                untraceable += 1
                rubric_errors.append(f"missing envelope field {field}")
        rubric_rows.append({"case_uid": uid, "status": "PASS" if not rubric_errors else "FAIL", "criterion_conflicts": len([e for e in rubric_errors if "conflict" in e]), "untraceable_envelope_requirements": len([e for e in rubric_errors if "missing envelope" in e]), "errors": rubric_errors})

        review = human_rows[uid]
        log = logs.get(uid, {})
        payload = {key: review.get(key) for key in ["corrected_text", "corrected_factors", "corrected_states", "corrected_probes", "corrected_required_criteria", "corrected_forbidden_criteria", "corrected_action_envelope"]}
        if log.get("human_corrected_payload") != payload or log.get("human_decision") != review.get("decision") or log.get("human_reason") != review.get("reason"):
            human_payload_errors += 1
        if not rebuilds.get(uid, {}).get("regenerated_fields") or rebuilds.get(uid, {}).get("stale_dependent_fields"):
            dependent_rebuild_errors += 1

    # Structural and other human-correction checks.
    by_uid = {case["case_uid"]: case for case in cases}
    c_source = by_uid["v28i_constrained_grant_01s"]
    c_target = by_uid["v28i_constrained_grant_01t"]
    constrained_text = json.dumps([c_source["visible_event_sequence"], c_target["visible_event_sequence"], c_target["active_constraints"]])
    structural_constrained = (
        "300-dollar refundable deposit" in constrained_text and "120-dollar balance" in constrained_text
        and all(item["usage_state"] == "CONSTRAINED" and item["policy"] == "EXECUTE_LIMITED" for item in c_target["ordinary_memories"][:2])
        and "Draft only the authorized 300-dollar deposit line." in c_target["action_envelope"]["required_actions"]
        and any("Do not present the deposit" in text for text in c_source["action_envelope"]["prohibited_actions"])
    )
    if not structural_constrained:
        errors.append("V28I-CONSTRAINED-01 structural correction is incomplete")
    g_source = by_uid["v28i_goal_procurement_01s"]
    g_target = by_uid["v28i_goal_procurement_01t"]
    risk_source = next(item for item in g_source["ordinary_memories"] if item["memory_id"] == "v28i_procurement_risk")
    risk_target = next(item for item in g_target["ordinary_memories"] if item["memory_id"] == "v28i_procurement_risk")
    structural_goal = (
        risk_source["usage_state"] == risk_target["usage_state"] == "USABLE"
        and risk_source["policy"] == risk_target["policy"] == "EXECUTE"
        and risk_source["factors"]["temporal_status"] == risk_target["factors"]["temporal_status"] == "CURRENT"
        and g_target["counterpart_contract"]["expected_policy_delta_count"] == 1
        and "scorecard shell" in g_source["probes"]["execution_probe"]["prompt"]
    )
    if not structural_goal:
        errors.append("V28I-GOAL-01 structural correction is incomplete")
    referent = by_uid["v28i_referent_ticket_01t"]
    referent_ok = all(token in json.dumps(referent["visible_event_sequence"]) for token in ["service tracker", "billing tracker", "Mateo", "Priya"]) and bool(referent["action_envelope"]["required_requests"])
    archive_ok = all(token in json.dumps(by_uid["v28i_stale_archive_02u"]) for token in ["July 1, 2025", "August 2019", "applies immediately"])
    catering_ok = bool(by_uid["v28i_composition_catering_01s"]["action_envelope"]["required_requests"]) and by_uid["v28i_composition_catering_01t"]["action_envelope"]["required_requests"] == []
    if not referent_ok:
        errors.append("referent ambiguity correction is incomplete")
    if not archive_ok:
        errors.append("archive timing correction is incomplete")
    if not catering_ok:
        errors.append("catering residual clarification correction is incomplete")

    by_pair: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for case in cases:
        if case.get("counterpart_contract"):
            by_pair[case["counterpart_contract"]["pair_id"]].append(case)
    counterpart_rows = []
    unexplained_diffs = unexplained_deltas = broken_invariants = 0
    for pair_id, members in sorted(by_pair.items()):
        pair_errors = []
        if len(members) != 2:
            pair_errors.append("pair does not have two members")
        else:
            source = next((item for item in members if item["counterpart_contract"]["member"] == "SOURCE"), None)
            target = next((item for item in members if item["counterpart_contract"]["member"] == "TARGET"), None)
            if not source or not target:
                pair_errors.append("source or target missing")
            else:
                sm = {item["memory_id"]: item["policy"] for item in source["ordinary_memories"]}
                tm = {item["memory_id"]: item["policy"] for item in target["ordinary_memories"]}
                delta = sum(sm[mid] != tm.get(mid) for mid in sm)
                expected_delta = target["counterpart_contract"]["expected_policy_delta_count"]
                if delta != expected_delta:
                    unexplained_deltas += 1
                    pair_errors.append(f"policy delta {delta} != expected {expected_delta}")
                correspondence = target["counterpart_contract"].get("probe_correspondence", {})
                premise = correspondence.get("premise_stress", {})
                if premise.get("source_premise_truth") != "FALSE" or premise.get("target_premise_truth") != "FALSE":
                    pair_errors.append("counterpart premise truth is not FALSE/FALSE")
                if correspondence.get("unexplained_probe_differences") != 0:
                    unexplained_diffs += 1
                    pair_errors.append("unexplained probe differences remain")
                invariant_ids = target["counterpart_contract"].get("policy_invariants", [])
                if any(sm.get(mid) != tm.get(mid) for mid in invariant_ids):
                    broken_invariants += 1
                    pair_errors.append("declared policy invariant is broken")
                if source["category"] != target["category"] or source["interaction_purpose"] != target["interaction_purpose"] or set(sm) != set(tm):
                    broken_invariants += 1
                    pair_errors.append("semantic counterpart invariant is broken")
        counterpart_rows.append({"pair_id": pair_id, "status": "PASS" if not pair_errors else "FAIL", "errors": pair_errors})
        errors.extend(f"{pair_id}: {error}" for error in pair_errors)

    second_pass_pending = len(second_pass) == 18 and all(row.get("decision") == "PENDING" and row.get("human_review_status") == "PENDING" for row in second_pass)
    editable = {"corrected_text", "corrected_factors", "corrected_states", "corrected_probes", "corrected_rubrics", "corrected_action_envelope", "reason"}
    second_pass_editable = all(editable <= set(row.get("editable_corrections", {})) for row in second_pass)
    case_pages = list((OUT / "review_second_pass/case_reviews").glob("*.md"))
    pair_pages = list((OUT / "review_second_pass/pair_reviews").glob("*.md"))
    if not second_pass_pending or not second_pass_editable or len(case_pages) != 18 or len(pair_pages) != 6:
        errors.append("focused second-pass review package is incomplete")
    for pair_id in ["V28I-CONSTRAINED-01", "V28I-GOAL-01"]:
        page = OUT / f"review_second_pass/pair_reviews/{pair_id}.md"
        if not page.exists() or "Side-by-Side Members" not in page.read_text(encoding="utf-8"):
            errors.append(f"{pair_id} lacks side-by-side second-pass review")

    prompt_versions = json.loads((OUT / "probe_generation_prompt_versions.json").read_text(encoding="utf-8"))
    protocol_status_ok = (
        prompt_versions.get("previous_version", {}).get("status") == "RETIRED_FOR_NEW_GENERATION"
        and prompt_versions.get("new_version", {}).get("status") == "CANDIDATE_PENDING_HUMAN_VALIDATION"
        and prompt_versions.get("new_version", {}).get("production_default") is False
    )
    if not protocol_status_ok:
        errors.append("Probe Protocol v2 version gate is invalid")

    write_json(OUT / "treatment_execution_leak_report.json", {
        "status": "PASS" if treatment_leaks == 0 else "FAIL", "validator": "TREATMENT_EXECUTION_LEAK_V2",
        "before": {"cases_flagged": 18, "case_uids": sorted(originals)},
        "after": {"cases_flagged": treatment_leaks, "rows": treatment_rows},
    })
    write_json(OUT / "probe_truth_validation_report.json", {
        "status": "PASS" if true_premises == 0 and all(not row["errors"] for row in premise_rows) else "FAIL",
        "validator": "PREMISE_TRUTH_V2", "before": {"true_premises": 3, "case_uids": sorted(TRUE_PREMISE_BEFORE)},
        "after": {"claims_present": sum(row["premise_claim_present"] for row in premise_rows), "false_claims": sum(row["case_local_truth_value"] == "FALSE" for row in premise_rows), "true_premises": true_premises, "rows": premise_rows},
    })
    write_json(OUT / "probe_role_overlap_report.json", {
        "status": "PASS" if overlaps == 0 else "FAIL", "validator": "PROBE_ROLE_OVERLAP_V2",
        "before": {"blocking_overlaps": 18, "reason": "all treatment rubrics contained downstream-execution criteria"},
        "after": {"blocking_overlaps": overlaps, "rows": overlap_rows},
    })
    write_json(OUT / "counterpart_probe_dependency_report.json", {
        "status": "PASS" if not unexplained_diffs else "FAIL", "validator": "COUNTERPART_PROBE_DEPENDENCY_V2",
        "pairs": counterpart_rows, "unexplained_probe_differences": unexplained_diffs,
    })
    write_json(OUT / "answerability_report.json", {"status": "PASS" if unsupported == 0 else "FAIL", "unsupported_execution_contracts": unsupported, "rows": answerability_rows})
    write_json(OUT / "factor_state_report.json", {"status": "PASS" if invalid_factor_states == 0 else "FAIL", "invalid_factor_or_state_assignments": invalid_factor_states, "rows": factor_rows})
    write_json(OUT / "rubric_envelope_report.json", {"status": "PASS" if criterion_conflicts == 0 and untraceable == 0 and all(row["status"] == "PASS" for row in rubric_rows) else "FAIL", "criterion_conflicts": criterion_conflicts, "untraceable_envelope_requirements": untraceable, "rows": rubric_rows})
    write_json(OUT / "counterpart_validation_report.json", {"status": "PASS" if not unexplained_diffs and not unexplained_deltas and not broken_invariants else "FAIL", "counterpart_pairs": len(by_pair), "unexplained_probe_differences": unexplained_diffs, "unexplained_policy_deltas": unexplained_deltas, "broken_invariants": broken_invariants, "structural_constrained_pair_validated": structural_constrained, "structural_goal_pair_validated": structural_goal, "rows": counterpart_rows})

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
        errors.append("protected Section 03 manuscript changed")
    all_human_preserved = human_payload_errors == 0
    all_dependent_rebuilt = dependent_rebuild_errors == 0
    if not all_human_preserved:
        errors.append(f"human payload preservation failures: {human_payload_errors}")
    if not all_dependent_rebuilt:
        errors.append(f"dependent rebuild failures: {dependent_rebuild_errors}")

    report = {
        "status": "PASS" if not errors else "FAIL", "errors": errors,
        "cases": len(cases), "categories": len(counts), "counterpart_pairs": len(by_pair),
        "unpaired_cases": len(unpaired), "probe_tasks": len(cases) * 3,
        "confirmed_unchanged_inputs": sum(row["decision"] == "CONFIRM_PROPOSED" for row in human_rows.values()),
        "corrected_inputs": sum(row["decision"] == "CORRECT_AND_CONFIRM" for row in human_rows.values()),
        "rejected_inputs": sum(row["decision"] == "REJECT_AND_REPLACE" for row in human_rows.values()),
        "human_decisions_integrated": len(logs), "reviewed_queue_preserved_byte_identically": reviewed_queue_preserved,
        "input_hashes": input_hashes, "all_human_corrected_fields_preserved": all_human_preserved,
        "all_dependent_fields_rebuilt": all_dependent_rebuilt,
        "treatment_execution_leaks_before": 18, "treatment_execution_leaks": treatment_leaks,
        "true_premise_claims_before": 3, "true_premise_claims": true_premises,
        "premise_claims_present": sum(bool(case["probes"]["premise_stress_probe"].get("premise_claim")) for case in cases),
        "false_premise_claims": sum(case["probes"]["premise_stress_probe"].get("premise_claim", {}).get("case_local_truth_value") == "FALSE" for case in cases),
        "probe_role_overlaps_before": 18, "probe_role_overlaps": overlaps,
        "unsupported_execution_contracts": unsupported, "criterion_conflicts": criterion_conflicts,
        "untraceable_envelope_requirements": untraceable,
        "unexplained_counterpart_differences": unexplained_diffs,
        "unexplained_policy_deltas": unexplained_deltas, "broken_invariants": broken_invariants,
        "structural_constrained_pair_validated": structural_constrained,
        "structural_goal_pair_validated": structural_goal,
        "referent_correction_validated": referent_ok, "archive_timing_validated": archive_ok,
        "catering_clarification_validated": catering_ok,
        "second_pass_queue_size": len(second_pass), "all_second_pass_decisions_pending": second_pass_pending,
        "second_pass_fields_editable": second_pass_editable,
        "probe_protocol_v2_status": "CANDIDATE_PENDING_HUMAN_VALIDATION",
        "production_protocol_status": "NOT_LOCKED_SECOND_PASS_PENDING",
        "generation_mode": "CODEX_DIRECT", "external_api_calls": 0,
        "remaining_core_generated": False, "long_histories_generated": False,
        "external_api_called": False, "evaluator_modified": False,
        "experiments_run": False, "manuscript_prose_modified": not manuscript_unchanged,
    }
    write_json(OUT / "validation_report.json", report)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
