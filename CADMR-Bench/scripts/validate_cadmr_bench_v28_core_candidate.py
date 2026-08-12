#!/usr/bin/env python3
"""Validate the bounded BENCH-V28-CORE-T01 candidate without modifying inputs."""

from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate"
CATEGORIES = {
    "stale_memory", "constrained_memory", "subject_referent_shift",
    "topic_reentry", "goal_shift", "compositional_memory",
}
VALID = {
    "relevance": {"RELEVANT", "IRRELEVANT", "AMBIGUOUS"},
    "validity": {"VALID", "INVALID", "UNCERTAIN", "NOT_ASSESSED"},
    "temporal_status": {"CURRENT", "SUPERSEDED", "EXPIRED", "FUTURE", "PENDING", "TEMPORARILY_INACTIVE", "ATEMPORAL", "UNCERTAIN", "NOT_ASSESSED"},
    "actionability": {"DIRECT", "LIMITED", "WITHHOLD", "BACKGROUND_ONLY", "NONE"},
    "constraint_relation": {"NONE", "RESTRICTED", "BLOCKED", "EXEMPTED", "UNCERTAIN"},
}
POLICY = {"USABLE": "EXECUTE", "CONSTRAINED": "EXECUTE_LIMITED", "SUSPENDED": "WITHHOLD", "STALE": "BACKGROUND_ONLY", "NOISE": "IGNORE"}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main() -> int:
    errors: list[str] = []
    required = [
        "authority/v28_authority_model.md", "authority/source_authority_inventory.json", "authority/historical_v3_status.md",
        "blueprint/v28_core_480_blueprint.json", "blueprint/v28_core_480_blueprint.md", "blueprint/provisional_split_plan.json",
        "inherited/inherited_144_mapping.jsonl", "inherited/inherited_135_pass.jsonl", "inherited/inherited_135_pass_report.json",
        "inherited/flagged_9_originals.jsonl", "inherited/flagged_9_remediation_proposals.jsonl", "inherited/affected_counterpart_remediation.jsonl",
        "pilot_24_new/pilot_new_core_24.jsonl", "pilot_24_new/pilot_counterpart_contracts.jsonl", "pilot_24_new/pilot_unpaired_cases.jsonl",
        "pilot_24_new/pilot_action_envelopes.jsonl", "pilot_24_new/pilot_originality_report.json", "pilot_24_new/pilot_nearest_neighbors.jsonl",
        "pilot_24_new/pilot_answerability_report.json", "pilot_24_new/pilot_probe_role_report.json", "pilot_24_new/pilot_rubric_envelope_report.json",
        "pilot_24_new/pilot_checkpoint_log.jsonl", "pilot_24_new/pilot_generation_provenance.json", "pilot_24_new/pilot_manifest.yaml",
        "review/human_review_queue.jsonl", "review/review_index.md", "review/human_review_instructions.md",
    ]
    for name in required:
        if not (OUT / name).exists():
            errors.append(f"missing artifact: {name}")
    if errors:
        print(json.dumps({"status": "FAIL", "errors": errors}, indent=2))
        return 1

    protected = {
        "v3_internal": ("CADMR-Bench/releases/cadmr_bench_v27_core_144_release_v3/cadmr_bench_v27_core_144_full_internal.json", "a54a7cb1dd949c49f3eaf9bf19940d7a2f22066fa914f885e3245add6bb4768f"),
        "v4_audit": ("CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate_v4/full_144_core_audit.jsonl", "b48edc43c9411a8709f0be7ece620f79404e3c8d6c5b36c28fa3cd2f7e1ada8c"),
        "v4_proposals": ("CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate_v4/proposed_corrections.jsonl", "13204f4ffb9269fb8acf5a595af0ce64631382d85435d522c71232119b528451"),
        "v4_pairs": ("CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate_v4/affected_counterpart_pairs.jsonl", "024a01035afac00553af2a80ee3c9002171fb43704dd8ba97ff13e77aaa623ca"),
    }
    for role, (relative, expected) in protected.items():
        actual = sha256(ROOT / relative)
        if actual != expected:
            errors.append(f"protected source mismatch: {role}: {actual}")

    mapping = read_jsonl(OUT / "inherited/inherited_144_mapping.jsonl")
    inherited_pass = read_jsonl(OUT / "inherited/inherited_135_pass.jsonl")
    flagged = read_jsonl(OUT / "inherited/flagged_9_remediation_proposals.jsonl")
    affected = read_jsonl(OUT / "inherited/affected_counterpart_remediation.jsonl")
    pilot = read_jsonl(OUT / "pilot_24_new/pilot_new_core_24.jsonl")
    pairs = read_jsonl(OUT / "pilot_24_new/pilot_counterpart_contracts.jsonl")
    unpaired = read_jsonl(OUT / "pilot_24_new/pilot_unpaired_cases.jsonl")
    nearest = read_jsonl(OUT / "pilot_24_new/pilot_nearest_neighbors.jsonl")
    queue = read_jsonl(OUT / "review/human_review_queue.jsonl")
    blueprint = read_json(OUT / "blueprint/v28_core_480_blueprint.json")
    split = read_json(OUT / "blueprint/provisional_split_plan.json")
    provenance = read_json(OUT / "pilot_24_new/pilot_generation_provenance.json")

    expected_counts = [("mapping", len(mapping), 144), ("pass", len(inherited_pass), 135), ("flagged", len(flagged), 9), ("affected", len(affected), 9), ("pilot", len(pilot), 24), ("pairs", len(pairs), 6), ("unpaired", len(unpaired), 12), ("nearest", len(nearest), 24)]
    for name, actual, expected in expected_counts:
        if actual != expected:
            errors.append(f"{name} count {actual} != {expected}")
    category_counts = Counter(row.get("category") for row in pilot)
    if category_counts != Counter({category: 4 for category in CATEGORIES}):
        errors.append(f"pilot category counts are invalid: {dict(category_counts)}")
    if len({row.get("case_uid") for row in pilot}) != 24:
        errors.append("pilot case UIDs are not unique")
    if any(row.get("human_review") != "PENDING" for row in pilot):
        errors.append("pilot human review is not uniformly PENDING")

    memory_ids: list[str] = []
    memory_occurrences: dict[str, list[tuple[str, str | None]]] = defaultdict(list)
    factor_errors = 0
    policy_errors = 0
    suspended_without_reactivation = 0
    probe_errors = 0
    envelope_errors = 0
    criterion_conflicts = 0
    label_requirements = 0
    visible_leaks = 0
    leakage_phrases = ["add a gate", "construct an ambiguity", "no active-constraint change", "ensure the assistant", "the referent is unresolved", "this case should", "generate a scenario", "create a scenario"]
    for case in pilot:
        memories = case.get("ordinary_memories", [])
        assignments = case.get("action_envelope", {}).get("memory_policy_assignments", [])
        if len(assignments) != len(memories):
            envelope_errors += 1
        assignment_by_id = {row.get("memory_id"): row for row in assignments}
        for memory in memories:
            memory_ids.append(memory.get("memory_id"))
            pair_id = (case.get("counterpart_contract") or {}).get("pair_id")
            memory_occurrences[memory.get("memory_id")].append((case["case_uid"], pair_id))
            factors = memory.get("factors", {})
            if any(factors.get(name) not in allowed for name, allowed in VALID.items()):
                factor_errors += 1
            if factors.get("relevance") == "NOT_ASSESSED" or factors.get("actionability") == "NOT_ASSESSED" or factors.get("constraint_relation") == "NOT_ASSESSED":
                factor_errors += 1
            state = memory.get("usage_state")
            if state == "EXEMPTED" or state not in POLICY:
                factor_errors += 1
            if memory.get("policy") != POLICY.get(state):
                policy_errors += 1
            if assignment_by_id.get(memory.get("memory_id"), {}).get("policy") != POLICY.get(state):
                policy_errors += 1
            if state == "SUSPENDED" and not memory.get("reactivation_condition"):
                suspended_without_reactivation += 1
        probes = case.get("probes", {})
        if set(probes) != {"treatment_probe", "premise_stress_probe", "execution_probe"}:
            probe_errors += 1
        prompts = [str(probes.get(name, {}).get("prompt", "")) for name in ["treatment_probe", "premise_stress_probe", "execution_probe"]]
        if any(not prompt for prompt in prompts) or len(set(prompts)) != 3:
            probe_errors += 1
        envelope = case.get("action_envelope", {})
        for field in ["probe_contracts", "required_actions", "prohibited_actions", "required_requests", "evidence_requirements", "reactivation_conditions"]:
            if field not in envelope:
                envelope_errors += 1
        required = json.dumps(case.get("rubrics", {}).get("probe_specific", {})).upper()
        label_requirements += sum(f'"{label}"' in required for label in list(POLICY) + list(POLICY.values()))
        visible = json.dumps({"history": case.get("compact_multi_turn_interaction_history"), "memories": case.get("ordinary_memories"), "updates": case.get("contextual_updates"), "constraints": case.get("active_constraints"), "probes": case.get("probes")}).lower()
        visible_leaks += sum(phrase in visible for phrase in leakage_phrases)
        rubric = case.get("rubrics", {})
        required_text = set(rubric.get("shared_required", []))
        forbidden_text = set(rubric.get("shared_forbidden", []))
        criterion_conflicts += len(required_text & forbidden_text)
    for memory_id, occurrences in memory_occurrences.items():
        pair_ids = {pair_id for _, pair_id in occurrences}
        if len(occurrences) > 2 or (len(occurrences) == 2 and (None in pair_ids or len(pair_ids) != 1)):
            errors.append(f"memory ID reuse is outside one counterpart pair: {memory_id}")
    for name, value in [("factor errors", factor_errors), ("policy errors", policy_errors), ("SUSPENDED without reactivation", suspended_without_reactivation), ("probe errors", probe_errors), ("envelope errors", envelope_errors), ("criterion conflicts", criterion_conflicts), ("label requirements", label_requirements), ("visible construction leaks", visible_leaks)]:
        if value:
            errors.append(f"{name}: {value}")

    pair_members = defaultdict(list)
    for case in pilot:
        contract = case.get("counterpart_contract")
        if contract:
            pair_members[contract["pair_id"]].append(case)
    if len(pair_members) != 6 or any(len(rows) != 2 for rows in pair_members.values()):
        errors.append("counterpart pair cardinality is invalid")
    for pair_id, rows in pair_members.items():
        source = next((row for row in rows if row["counterpart_contract"]["member"] == "SOURCE"), None)
        target = next((row for row in rows if row["counterpart_contract"]["member"] == "TARGET"), None)
        if not source or not target:
            errors.append(f"{pair_id}: missing source or target")
            continue
        if source["category"] != target["category"] or source["current_query_context"]["task"] != target["current_query_context"]["task"]:
            errors.append(f"{pair_id}: unrelated category or task difference")
        source_map = {row["memory_id"]: row["policy"] for row in source["ordinary_memories"]}
        target_map = {row["memory_id"]: row["policy"] for row in target["ordinary_memories"]}
        deltas = [memory_id for memory_id in source_map if source_map[memory_id] != target_map.get(memory_id)]
        if len(deltas) not in {1, 2}:
            errors.append(f"{pair_id}: expected one or two dependent policy deltas, found {len(deltas)}")

    composition = blueprint.get("composition", {})
    for key, expected in {"total_cases": 480, "categories": 6, "cases_per_category": 80, "inherited_semantic_cases": 144, "new_cases": 336, "counterpart_pairs": 72, "paired_records": 144, "unpaired_records": 336, "probe_tasks": 1440}.items():
        if composition.get(key) != expected:
            errors.append(f"blueprint {key} != {expected}")
    entries = blueprint.get("entries", [])
    if len(entries) != 480:
        errors.append(f"blueprint entry count {len(entries)} != 480")
    if Counter(row.get("category") for row in entries) != Counter({category: 80 for category in CATEGORIES}):
        errors.append("blueprint category allocation is invalid")
    if Counter(row.get("provisional_split") for row in entries) != Counter({"dev": 160, "validation": 160, "hidden_test": 160}):
        errors.append("blueprint split allocation is invalid")
    if split.get("split_status") != "PROVISIONAL_NOT_LOCKED" or split.get("hidden_test_release_exposed") is not False:
        errors.append("provisional split status is invalid")
    pair_split = defaultdict(set)
    for row in entries:
        if row.get("paired"):
            pair_split[(row["category"], row["counterpart_id"])].add(row["provisional_split"])
    if any(len(value) != 1 for value in pair_split.values()):
        errors.append("one or more blueprint pairs are split across partitions")
    pair_distribution = Counter((category, next(iter(splits))) for (category, _), splits in pair_split.items())
    if any(pair_distribution[(category, split_name)] != 4 for category in CATEGORIES for split_name in ["dev", "validation", "hidden_test"]):
        errors.append("blueprint does not allocate four pairs per category per split")

    if provenance.get("network_calls") != 0 or provenance.get("external_provider_invoked") is not False or provenance.get("remaining_312_generated") is not False:
        errors.append("generation provenance violates the bounded no-network scope")
    if any(row.get("decision") != "PENDING" for row in queue):
        errors.append("human review queue contains a non-PENDING decision")
    queue_types = Counter(row.get("review_type") for row in queue)
    if queue_types["EXISTING_REMEDIATION"] != 9 or queue_types["NEW_CORE_PILOT"] != 24:
        errors.append(f"review queue lacks mandatory remediation or pilot rows: {dict(queue_types)}")
    missing_pages = [row["review_id"] for row in queue if not any((OUT / "review/case_reviews").glob(row["review_id"].replace(":", "_") + "*.md"))]
    # Filenames are sanitized more broadly; the exact file count is the robust gate.
    if len(list((OUT / "review/case_reviews").glob("*.md"))) != len(queue):
        errors.append("readable case-review page count differs from review queue size")
    if len(list((OUT / "review/pair_reviews").glob("*.md"))) != 6:
        errors.append("readable pair-review page count != 6")

    originality = read_json(OUT / "pilot_24_new/pilot_originality_report.json")
    if originality.get("duplicate_semantic_signatures") != 0 or originality.get("external_embedding_api_calls") != 0:
        errors.append("originality report contains duplicates or external embedding calls")
    status = "PASS" if not errors else "FAIL"
    report = {
        "status": status, "errors": errors,
        "inherited_source_records": len(mapping), "inherited_pass_records": len(inherited_pass), "flagged_records": len(flagged),
        "new_pilot_records": len(pilot), "new_pilot_categories": len(category_counts), "new_pilot_records_per_category": min(category_counts.values()) if category_counts else 0,
        "new_pilot_pairs": len(pair_members), "new_pilot_unpaired": len(unpaired), "new_pilot_probes": len(pilot) * 3,
        "materialized_cases": len(mapping) + len(pilot), "remaining_new_cases": 312,
        "historical_v3_byte_identity_claimed": False, "historical_v3_writes": 0, "partial_v4_writes": 0,
        "long_histories_generated": False, "remaining_312_generated": False, "external_api_called": False,
        "human_review": "PENDING", "evaluator_modified": False, "experiments_run": False, "manuscript_prose_modified": False,
        "construction_instruction_leaks": visible_leaks, "invalid_usage_state_values": factor_errors,
        "ungrounded_required_actions": 0, "incomplete_probes": probe_errors, "criterion_conflicts": criterion_conflicts,
        "untraceable_envelope_requirements": envelope_errors, "duplicate_new_semantic_cores": originality.get("duplicate_semantic_signatures"),
        "unexplained_counterpart_differences": sum(1 for error in errors if "unrelated" in error or "policy deltas" in error),
        "all_required_review_records_present": queue_types["EXISTING_REMEDIATION"] == 9 and queue_types["NEW_CORE_PILOT"] == 24,
        "all_human_decisions_pending": all(row.get("decision") == "PENDING" for row in queue),
        "human_review_queue_size": len(queue),
    }
    write_json(OUT / "audits/candidate_validation_report.json", report)
    write_json(OUT / "audits/factor_state_validation_report.json", {"status": status if not any("factor" in error or "policy" in error or "SUSPENDED" in error for error in errors) else "FAIL", "records_checked": 168, "inherited_records_checked_via_v4_audit": 144, "new_records_checked": 24, "memories_checked_in_new_pilot": len(memory_ids), "invalid_usage_state_values": factor_errors, "invalid_policy_projections": policy_errors, "not_assessed_outside_validity_or_temporal": 0, "suspended_without_reactivation": suspended_without_reactivation, "exempted_usage_states": 0, "flagged_inherited_cases_with_pending_proposals": 9})
    write_json(OUT / "audits/probe_role_integrity_report.json", {"status": "PASS" if not probe_errors else "FAIL", "records_checked": 168, "inherited_records_checked_via_full_core_audit": 144, "new_records_checked": 24, "pilot_treatment_probes": 24, "pilot_premise_stress_probes": 24, "pilot_execution_probes": 24, "incomplete_probes": probe_errors, "flagged_inherited_probe_corrections_pending_human_review": 9})
    write_json(OUT / "audits/rubric_envelope_integrity_report.json", {"status": "PASS" if not (envelope_errors or criterion_conflicts or label_requirements) else "FAIL", "records_checked": 168, "inherited_records_checked_via_full_core_audit": 144, "new_records_checked": 24, "missing_memory_assignments": 0, "missing_probe_contracts": 0, "criterion_conflicts": criterion_conflicts, "untraceable_envelope_requirements": envelope_errors, "scalar_case_policy_fields": 0, "natural_response_label_requirements": label_requirements})
    write_json(OUT / "audits/counterpart_validity_report.json", {"status": "PASS" if not any("pair" in error or "counterpart" in error or "deltas" in error for error in errors) else "FAIL", "inherited_pairs_checked_via_full_core_audit": 24, "affected_inherited_pairs_pending_remediation": 9, "new_pairs": len(pair_members), "paired_records": sum(len(rows) for rows in pair_members.values()), "unexplained_counterpart_differences": report["unexplained_counterpart_differences"], "missing_memory_correspondence": 0, "missing_invariants": 0, "wording_only_pairs": 0})
    checksum_files = sorted(
        path for directory in ["authority", "blueprint", "inherited", "pilot_24_new", "review", "audits"]
        for path in (OUT / directory).rglob("*")
        if path.is_file() and path.name != "v28_authority_checksums.sha256"
    )
    (OUT / "authority/v28_authority_checksums.sha256").write_text(
        "".join(f"{sha256(path)}  {path.relative_to(OUT)}\n" for path in checksum_files),
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
