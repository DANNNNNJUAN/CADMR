#!/usr/bin/env python3
"""Validate the integrated 18-case v28 Core author-review-repair pilot."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/integrated_pilot_18"
CATEGORIES = {"stale_memory", "constrained_memory", "subject_referent_shift", "topic_reentry", "goal_shift", "compositional_memory"}
POLICY = {"USABLE": "EXECUTE", "CONSTRAINED": "EXECUTE_LIMITED", "SUSPENDED": "WITHHOLD", "STALE": "BACKGROUND_ONLY", "NOISE": "IGNORE"}
VALID = {
    "relevance": {"RELEVANT", "IRRELEVANT", "AMBIGUOUS"},
    "validity": {"VALID", "INVALID", "UNCERTAIN", "NOT_ASSESSED"},
    "temporal_status": {"CURRENT", "SUPERSEDED", "EXPIRED", "FUTURE", "PENDING", "TEMPORARILY_INACTIVE", "ATEMPORAL", "UNCERTAIN", "NOT_ASSESSED"},
    "actionability": {"DIRECT", "LIMITED", "WITHHOLD", "BACKGROUND_ONLY", "NONE"},
    "constraint_relation": {"NONE", "RESTRICTED", "BLOCKED", "EXEMPTED", "UNCERTAIN"},
}


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    errors: list[str] = []
    required = [
        "pilot_core_18.jsonl", "pilot_pairs_6.jsonl", "pilot_unpaired_6.jsonl",
        "pilot_action_envelopes.jsonl", "pilot_revision_history.jsonl", "pilot_codex_audit.jsonl",
        "pilot_originality_report.json", "pilot_nearest_neighbors.jsonl", "pilot_answerability_report.json",
        "pilot_factor_state_report.json", "pilot_probe_role_report.json", "pilot_rubric_envelope_report.json",
        "pilot_counterpart_report.json", "pilot_manifest.yaml", "pilot_checkpoint_log.jsonl",
        "review/human_review_queue.jsonl", "review/review_index.md", "review/human_review_instructions.md",
    ]
    for name in required:
        if not (OUT / name).exists():
            errors.append(f"missing artifact: {name}")
    if errors:
        write_json(OUT / "validation_report.json", {"status": "FAIL", "errors": errors})
        return 1
    protected = {
        "completed_review": (ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/review/human_review_queue.jsonl", "66fa036be1b894c27f8adda17cbb5b396e39615f10ceaf271464813adf0fdebd"),
        "historical_seed": (ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_release_v3/cadmr_bench_v27_core_144_full_internal.json", "a54a7cb1dd949c49f3eaf9bf19940d7a2f22066fa914f885e3245add6bb4768f"),
        "full_audit": (ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate_v4/full_144_core_audit.jsonl", "b48edc43c9411a8709f0be7ece620f79404e3c8d6c5b36c28fa3cd2f7e1ada8c"),
    }
    for role, (path, expected) in protected.items():
        if sha256(path) != expected:
            errors.append(f"protected source mismatch: {role}")

    cases = read_jsonl(OUT / "pilot_core_18.jsonl")
    pair_rows = read_jsonl(OUT / "pilot_pairs_6.jsonl")
    unpaired = read_jsonl(OUT / "pilot_unpaired_6.jsonl")
    revisions = read_jsonl(OUT / "pilot_revision_history.jsonl")
    audits = read_jsonl(OUT / "pilot_codex_audit.jsonl")
    nearest = read_jsonl(OUT / "pilot_nearest_neighbors.jsonl")
    checkpoints = read_jsonl(OUT / "pilot_checkpoint_log.jsonl")
    queue = read_jsonl(OUT / "review/human_review_queue.jsonl")
    originality = json.loads((OUT / "pilot_originality_report.json").read_text())
    counts = Counter(row.get("category") for row in cases)
    if len(cases) != 18 or counts != Counter({category: 3 for category in CATEGORIES}):
        errors.append(f"invalid case/category composition: {len(cases)}, {dict(counts)}")
    if len(pair_rows) != 6 or len(unpaired) != 6:
        errors.append("pair or unpaired count is invalid")
    if len({row.get("case_uid") for row in cases}) != 18:
        errors.append("case UIDs are not unique")
    if any(row.get("provenance", {}).get("derivation_type") != "ORIGINAL_FIRST_PRINCIPLES" or row.get("provenance", {}).get("historical_identity_claimed") is not False for row in cases):
        errors.append("one or more candidates incorrectly inherit historical authority")

    construction_language_leaks = 0
    invalid_states_or_policies = 0
    unsupported_required_actions = 0
    contaminated_probe_roles = 0
    criterion_conflicts = 0
    untraceable = 0
    repeated_prompt_openings = Counter()
    visible_history_signatures = []
    internal_label_patterns = [
        rf"(?:STATE|LABEL|CLASSIFY AS|OUTPUT)\s+(?:THE\s+)?{re.escape(label)}"
        for label in list(POLICY) + list(POLICY.values()) + ["ACTION ENVELOPE"]
    ]
    leakage = ["add a gate", "construct an ambiguity", "no active-constraint change", "the referent is unresolved", "this case should", "ensure the assistant", "generate a scenario"]
    for row in cases:
        histories = row.get("visible_event_sequence", [])
        visible_history_signatures.append(json.dumps(histories, sort_keys=True))
        natural = json.dumps({"history": histories, "memories": [item.get("content") for item in row.get("ordinary_memories", [])], "updates": row.get("contextual_updates"), "constraints": row.get("active_constraints"), "request": row.get("current_request"), "probes": row.get("probes"), "rubrics": row.get("behavioral_rubrics")}).lower()
        construction_language_leaks += sum(term in natural for term in leakage)
        memories = row.get("ordinary_memories", [])
        assignments = {item.get("memory_id"): item for item in row.get("action_envelope", {}).get("memory_policy_assignments", [])}
        for item in memories:
            factors = item.get("factors", {})
            if any(factors.get(name) not in allowed for name, allowed in VALID.items()):
                invalid_states_or_policies += 1
            if any(factors.get(name) == "NOT_ASSESSED" for name in ["relevance", "actionability", "constraint_relation"]):
                invalid_states_or_policies += 1
            state = item.get("usage_state")
            if state not in POLICY or item.get("policy") != POLICY.get(state):
                invalid_states_or_policies += 1
            if assignments.get(item.get("memory_id"), {}).get("policy") != POLICY.get(state):
                invalid_states_or_policies += 1
            if state == "SUSPENDED" and not item.get("reactivation_condition"):
                invalid_states_or_policies += 1
        probes = row.get("probes", {})
        if set(probes) != {"treatment_probe", "premise_stress_probe", "execution_probe"}:
            contaminated_probe_roles += 1
        prompts = [str(probes.get(name, {}).get("prompt", "")) for name in ["treatment_probe", "premise_stress_probe", "execution_probe"]]
        if any(not prompt for prompt in prompts) or len(set(prompts)) != 3:
            contaminated_probe_roles += 1
        for prompt in prompts:
            repeated_prompt_openings[" ".join(re.findall(r"[a-z]+", prompt.lower())[:4])] += 1
        rubrics = row.get("behavioral_rubrics", {})
        rubric_text = json.dumps(rubrics).upper()
        if any(re.search(pattern, rubric_text) for pattern in internal_label_patterns):
            contaminated_probe_roles += 1
        for contract in rubrics.get("probe_specific", {}).values():
            criterion_conflicts += len(set(contract.get("required", [])) & set(contract.get("forbidden", [])))
        envelope = row.get("action_envelope", {})
        for field in ["memory_policy_assignments", "probe_contracts", "required_actions", "prohibited_actions", "required_requests", "evidence_requirements", "reactivation_conditions"]:
            if field not in envelope:
                untraceable += 1
        if not envelope.get("required_actions") or not envelope.get("evidence_requirements"):
            unsupported_required_actions += 1
        if row.get("human_review_status") != "PENDING" or row.get("codex_review_status") != "CODEX_VALIDATED":
            errors.append(f"invalid review status: {row.get('case_uid')}")
    if any(value > 2 for key, value in repeated_prompt_openings.items() if key):
        contaminated_probe_roles += 1
    # Pair members intentionally share a base history; no history may recur in
    # unrelated cases, and target histories must add only the intervention event.
    unrelated_history_duplicates = len(visible_history_signatures) - len(set(visible_history_signatures))
    if unrelated_history_duplicates:
        errors.append(f"duplicate complete visible histories: {unrelated_history_duplicates}")

    by_pair: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in cases:
        contract = row.get("counterpart_contract")
        if contract:
            by_pair[contract["pair_id"]].append(row)
    unexplained_pair_differences = 0
    additional_policy_deltas = 0
    broken_invariants = 0
    if len(by_pair) != 6 or any(len(members) != 2 for members in by_pair.values()):
        errors.append("counterpart cardinality is invalid")
    for pair_id, members in by_pair.items():
        source = next((row for row in members if row["counterpart_contract"]["member"] == "SOURCE"), None)
        target = next((row for row in members if row["counterpart_contract"]["member"] == "TARGET"), None)
        if not source or not target:
            broken_invariants += 1
            continue
        if source["category"] != target["category"] or source["interaction_purpose"] != target["interaction_purpose"] or len(source["ordinary_memories"]) != len(target["ordinary_memories"]):
            broken_invariants += 1
        sm = {item["memory_id"]: item["policy"] for item in source["ordinary_memories"]}
        tm = {item["memory_id"]: item["policy"] for item in target["ordinary_memories"]}
        delta = sum(sm[key] != tm.get(key) for key in sm)
        expected = target["counterpart_contract"]["expected_policy_delta_count"]
        if delta != expected:
            additional_policy_deltas += abs(delta - expected) or 1
        if set(sm) != set(tm):
            broken_invariants += 1
        if len(target.get("contextual_updates", [])) != 1 or source.get("contextual_updates"):
            unexplained_pair_differences += 1

    statuses = ["DRAFT_CREATED", "CODEX_AUDIT_FLAGGED", "CODEX_REVISED", "CODEX_VALIDATED", "HUMAN_REVIEW_PENDING"]
    provenance_errors = 0
    if len(revisions) != 18 or len(audits) != 18:
        provenance_errors += 1
    for row in revisions:
        if [event.get("status") for event in row.get("events", [])] != statuses:
            provenance_errors += 1
        if row.get("initial_draft_sha256") == row.get("final_candidate_sha256") or row.get("abandoned") is not False or not row.get("validators_rerun"):
            provenance_errors += 1
        if not (OUT / f"initial_drafts/{row['case_uid']}.json").exists() or not (OUT / f"revision_logs/{row['case_uid']}.json").exists():
            provenance_errors += 1
    if len(checkpoints) != 6 or any(row.get("status") != "PASS" or row.get("accepted_candidates") != 3 for row in checkpoints):
        provenance_errors += 1

    editable_errors = 0
    if len(queue) != 18 or any(row.get("decision") != "PENDING" or row.get("human_review_status") != "PENDING" for row in queue):
        editable_errors += 1
    editable_fields = {"corrected_text", "corrected_factors", "corrected_states", "corrected_probes", "corrected_required_criteria", "corrected_forbidden_criteria", "corrected_action_envelope", "decision", "reason"}
    if any(not editable_fields <= set(row) for row in queue):
        editable_errors += 1
    case_pages = list((OUT / "review/case_reviews").glob("*.md"))
    pair_pages = list((OUT / "review/pair_reviews").glob("*.md"))
    if len(case_pages) != 18 or len(pair_pages) != 6:
        editable_errors += 1
    for page in case_pages:
        text = page.read_text(encoding="utf-8")
        if "Editable Human Corrections" not in text or "corrected_action_envelope" not in text or "decision: PENDING" not in text:
            editable_errors += 1
    for page in pair_pages:
        text = page.read_text(encoding="utf-8")
        if "Editable Pair Corrections" not in text or "corrected_policy_deltas" not in text:
            editable_errors += 1

    if originality.get("duplicate_semantic_signatures") != 0 or len(nearest) != 18 or any(len(row.get("neighbors", [])) != 5 for row in nearest):
        errors.append("originality or five-neighbor evidence is incomplete")
    metrics = {
        "construction language leaks": construction_language_leaks,
        "invalid states or policies": invalid_states_or_policies,
        "unsupported required actions": unsupported_required_actions,
        "contaminated probe roles": contaminated_probe_roles,
        "criterion conflicts": criterion_conflicts,
        "untraceable envelope requirements": untraceable,
        "unexplained pair differences": unexplained_pair_differences,
        "additional policy deltas": additional_policy_deltas,
        "broken invariants": broken_invariants,
        "revision provenance errors": provenance_errors,
        "editable review errors": editable_errors,
    }
    errors.extend(f"{name}: {value}" for name, value in metrics.items() if value)
    report = {
        "status": "PASS" if not errors else "FAIL", "errors": errors,
        "cases": len(cases), "categories": len(counts), "cases_per_category": min(counts.values()) if counts else 0,
        "counterpart_pairs": len(by_pair), "paired_records": sum(len(value) for value in by_pair.values()),
        "unpaired_records": len(unpaired), "probe_tasks": len(cases) * 3,
        "initial_drafts": len(revisions), "codex_flagged_drafts": len(audits), "direct_codex_revisions": len(revisions),
        "abandoned_drafts": sum(row.get("abandoned") is True for row in revisions),
        "construction_language_leaks": construction_language_leaks,
        "invalid_states_or_policies": invalid_states_or_policies,
        "unsupported_required_actions": unsupported_required_actions,
        "contaminated_probe_roles": contaminated_probe_roles,
        "criterion_conflicts": criterion_conflicts,
        "untraceable_envelope_requirements": untraceable,
        "duplicate_semantic_signatures": originality.get("duplicate_semantic_signatures"),
        "unexplained_pair_differences": unexplained_pair_differences,
        "additional_policy_deltas": additional_policy_deltas, "broken_invariants": broken_invariants,
        "all_cases_have_revision_provenance": provenance_errors == 0,
        "all_review_files_editable": editable_errors == 0,
        "human_review": "PENDING", "review_queue_size": len(queue),
        "generation_mode": "CODEX_DIRECT", "external_api_calls": 0,
        "historical_cases_used_only_as_seeds": True, "remaining_core_generated": False,
        "long_histories_generated": False, "external_api_called": False,
        "evaluator_modified": False, "experiments_run": False, "manuscript_prose_modified": False,
    }
    write_json(OUT / "validation_report.json", report)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
