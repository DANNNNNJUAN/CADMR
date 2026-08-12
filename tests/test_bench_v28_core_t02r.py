from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/integrated_pilot_18"


def jsonl(relative: str) -> list[dict]:
    return [json.loads(line) for line in (OUT / relative).read_text(encoding="utf-8").splitlines() if line.strip()]


def sha256(relative: str) -> str:
    return hashlib.sha256((ROOT / relative).read_bytes()).hexdigest()


def test_completed_62_record_review_is_registered_failure_evidence() -> None:
    review = [json.loads(line) for line in (ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/review/human_review_queue.jsonl").read_text().splitlines() if line]
    assert len(review) == 62
    assert Counter(row["decision"] for row in review) == Counter(REJECT_AND_REPLACE=62)
    assert all(row["review_status"] == "FINAL_HUMAN_SEMANTIC_DECISION" for row in review)
    assert all(row["reviewer_role"] == "HUMAN_SEMANTIC_REVIEWER" for row in review)
    assert all(row["reviewer_rationale"] and row["required_revision"] for row in review)
    assert sha256("CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/review/human_review_queue.jsonl") == "66fa036be1b894c27f8adda17cbb5b396e39615f10ceaf271464813adf0fdebd"


def test_integrated_pilot_has_exact_composition() -> None:
    cases = jsonl("pilot_core_18.jsonl")
    assert len(cases) == 18
    assert Counter(row["category"] for row in cases) == Counter({
        "stale_memory": 3, "constrained_memory": 3, "subject_referent_shift": 3,
        "topic_reentry": 3, "goal_shift": 3, "compositional_memory": 3,
    })
    assert len(jsonl("pilot_pairs_6.jsonl")) == 6
    assert len(jsonl("pilot_unpaired_6.jsonl")) == 6
    assert sum(len(row["probes"]) for row in cases) == 54
    assert all(row["human_review_status"] == "PENDING" for row in cases)
    assert all(row["provenance"]["derivation_type"] == "ORIGINAL_FIRST_PRINCIPLES" for row in cases)
    assert all(row["provenance"]["historical_source_uid"] is None for row in cases)


def test_every_case_has_initial_draft_direct_revision_and_status_chain() -> None:
    histories = jsonl("pilot_revision_history.jsonl")
    audits = jsonl("pilot_codex_audit.jsonl")
    assert len(histories) == len(audits) == 18
    expected = ["DRAFT_CREATED", "CODEX_AUDIT_FLAGGED", "CODEX_REVISED", "CODEX_VALIDATED", "HUMAN_REVIEW_PENDING"]
    for row in histories:
        assert [event["status"] for event in row["events"]] == expected
        assert row["initial_draft_sha256"] != row["final_candidate_sha256"]
        assert row["abandoned"] is False
        assert row["validators_rerun"]
        assert (OUT / f"initial_drafts/{row['case_uid']}.json").exists()
        assert (OUT / f"revision_logs/{row['case_uid']}.json").exists()
    assert all(row["initial_status"] == "CODEX_AUDIT_FLAGGED" for row in audits)
    assert all(row["final_status"] == "CODEX_VALIDATED" and not row["unresolved_codex_issues"] for row in audits)


def test_counterpart_pairs_isolate_expected_policy_deltas() -> None:
    cases = jsonl("pilot_core_18.jsonl")
    pairs = defaultdict(list)
    for row in cases:
        if row["counterpart_contract"]:
            pairs[row["counterpart_contract"]["pair_id"]].append(row)
    assert len(pairs) == 6
    for members in pairs.values():
        assert len(members) == 2
        source = next(row for row in members if row["counterpart_contract"]["member"] == "SOURCE")
        target = next(row for row in members if row["counterpart_contract"]["member"] == "TARGET")
        assert source["category"] == target["category"]
        assert source["interaction_purpose"] == target["interaction_purpose"]
        sm = {item["memory_id"]: item["policy"] for item in source["ordinary_memories"]}
        tm = {item["memory_id"]: item["policy"] for item in target["ordinary_memories"]}
        assert set(sm) == set(tm)
        assert sum(sm[key] != tm[key] for key in sm) == target["counterpart_contract"]["expected_policy_delta_count"]


def test_originality_and_validation_reports_pass() -> None:
    originality = json.loads((OUT / "pilot_originality_report.json").read_text())
    assert originality["duplicate_semantic_signatures"] == 0
    assert originality["neighbors_per_case"] == 5
    assert originality["external_embedding_api_calls"] == 0
    neighbors = jsonl("pilot_nearest_neighbors.jsonl")
    assert len(neighbors) == 18
    assert all(len(row["neighbors"]) == 5 for row in neighbors)
    report = json.loads((OUT / "validation_report.json").read_text())
    assert report["status"] == "PASS"
    for field in [
        "construction_language_leaks", "invalid_states_or_policies",
        "unsupported_required_actions", "contaminated_probe_roles",
        "criterion_conflicts", "untraceable_envelope_requirements",
        "duplicate_semantic_signatures", "unexplained_pair_differences",
        "additional_policy_deltas", "broken_invariants",
    ]:
        assert report[field] == 0


def test_review_files_preserve_completed_first_pass_snapshot() -> None:
    queue = jsonl("review/human_review_queue.jsonl")
    assert len(queue) == 18
    editable = {"corrected_text", "corrected_factors", "corrected_states", "corrected_probes", "corrected_required_criteria", "corrected_forbidden_criteria", "corrected_action_envelope", "decision", "reason"}
    assert all(editable <= set(row) for row in queue)
    assert Counter(row["decision"] for row in queue) == Counter(CORRECT_AND_CONFIRM=13, CONFIRM_PROPOSED=5)
    assert all(row["human_review_status"] == "COMPLETED" for row in queue)
    assert sha256("CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/integrated_pilot_18/review/human_review_queue.jsonl") == "77995615f3539ab471ad3f34a6e49b4977b99c5b3260a538689ee199e03571de"
    assert len(list((OUT / "review/case_reviews").glob("*.md"))) == 18
    assert len(list((OUT / "review/pair_reviews").glob("*.md"))) == 6
    assert all("Editable Human Corrections" in path.read_text() for path in (OUT / "review/case_reviews").glob("*.md"))


def test_scope_and_workflow_state_remain_bounded() -> None:
    report = json.loads((OUT / "validation_report.json").read_text())
    assert report["generation_mode"] == "CODEX_DIRECT"
    assert report["external_api_calls"] == 0
    assert report["remaining_core_generated"] is False
    assert report["long_histories_generated"] is False
    assert report["evaluator_modified"] is False
    assert report["experiments_run"] is False
    assert report["manuscript_prose_modified"] is False
    assert sha256("writing/sections/03_cadmr_bench/merged_draft.md") == "3e2430f1abae4f5a365dffd1913e8135ca32206ee4ffb6f84b9e1b7abb619d19"
    tasks = yaml.safe_load((ROOT / "writing/task_registry.yaml").read_text())["tasks"]
    task = next(row for row in tasks if row["task_id"] == "BENCH-V28-CORE-T02R")
    assert task["task_type"] == "CORE_AUTHORING_AND_REVISION"
    assert task["status"] == "INTEGRATED_CORE_PILOT_18_COMPLETE"
    assert task["human_approval"] == "PENDING"
    assert task["remaining_core_generation"] == {"authorized": False, "started": False}
    assert task["long_generation"] == {"authorized": False, "started": False}
