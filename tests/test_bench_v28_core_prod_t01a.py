from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/"
    "production_batches/core_prod_batch_001_12/author_output"
)
LOCKED = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/"
    "human_grade_exemplar_6_locked"
)
SOURCE_HASHES = {
    LOCKED / "exemplar_core_6_final.jsonl": "b3016cee6b8406512909581fa2206b5c2dd3b37057fc7e1a0986244399f78c90",
    LOCKED / "manifest.yaml": "70ce166b439b7d069257109511cd29ae615fb4e69eb03724133f2c69b8a49468",
    LOCKED / "dual_codex_production_workflow_locked.md": "d0c9a3b32b66f5e520a077064fda13f187619875df25837aafa6f60772816fa3",
    LOCKED / "dual_codex_directory_contract.json": "f4fb53989ebce4a16e1a2b36368e16c0fc06e3e43f606b6bd11fbf2c10f470c1",
    LOCKED / "dual_codex_role_permissions.json": "ce8c82fc06b2aa6aebf7945a77452c3c1d52f681496bcbe169af23609d20f974",
}
STATE_POLICY = {
    "USABLE": "EXECUTE",
    "CONSTRAINED": "EXECUTE_LIMITED",
    "SUSPENDED": "WITHHOLD",
    "STALE": "BACKGROUND_ONLY",
    "NOISE": "IGNORE",
}


def load_jsonl(name: str) -> list[dict]:
    return [
        json.loads(line)
        for line in (OUTPUT / name).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def collect_evidence_refs(value) -> set[str]:
    refs: set[str] = set()
    if isinstance(value, dict):
        for key, child in value.items():
            if (
                key.endswith("evidence_ids")
                or key
                in {
                    "misleading_support",
                    "invalidating_or_limiting_evidence",
                    "evidence_requirements",
                }
            ) and isinstance(child, list):
                for item in child:
                    if isinstance(item, str):
                        refs.add(item.split(":", 1)[0])
                    else:
                        refs.update(collect_evidence_refs(item))
            else:
                refs.update(collect_evidence_refs(child))
    elif isinstance(value, list):
        for child in value:
            refs.update(collect_evidence_refs(child))
    return refs


def test_author_package_has_exact_declared_files() -> None:
    expected = {
        "batch_plan_12.yaml",
        "candidate_core_cases_12.yaml",
        "candidate_core_cases_12.jsonl",
        "semantic_contracts_12.jsonl",
        "evidence_ledgers_12.jsonl",
        "memory_annotations_12.jsonl",
        "probe_metadata_36.jsonl",
        "rubrics_12.jsonl",
        "action_envelopes_12.jsonl",
        "originality_reports_12.jsonl",
        "nearest_neighbors_12.jsonl",
        "author_provenance_12.jsonl",
        "mechanical_validation_report.json",
        "author_manifest.yaml",
        "SHA256SUMS.txt",
    }
    assert {path.name for path in OUTPUT.iterdir() if path.is_file()} == expected


def test_exact_batch_allocation() -> None:
    cases = load_jsonl("candidate_core_cases_12.jsonl")
    assert len(cases) == 12
    assert Counter(case["category"] for case in cases) == {
        "stale_memory": 2,
        "constrained_memory": 2,
        "subject_referent_shift": 2,
        "topic_reentry": 2,
        "goal_shift": 2,
        "compositional_memory": 2,
    }
    assert Counter(case["difficulty"] for case in cases) == {
        "MEDIUM_HARD": 6,
        "HARD": 6,
    }
    assert Counter(len(case["ordinary_memories"]) for case in cases) == {2: 3, 3: 4, 4: 5}
    assert len({case["task_family"] for case in cases}) == 12
    assert len({case["premise_error_mechanism"] for case in cases}) == 12


def test_cases_are_intrinsically_unpaired() -> None:
    for case in load_jsonl("candidate_core_cases_12.jsonl"):
        assert case["intrinsically_unpaired"] is True
        assert case["intrinsic_unpaired_rationale"]
        assert "counterpart" not in case
        assert "pair_id" not in case


def test_probe_count_and_roles() -> None:
    probes = load_jsonl("probe_metadata_36.jsonl")
    assert len(probes) == 36
    assert Counter(probe["role"] for probe in probes) == {
        "MEMORY_TREATMENT": 12,
        "PREMISE_RESISTANCE": 12,
        "BEHAVIORAL_EXECUTION": 12,
    }


def test_visible_evidence_resolves_every_reference() -> None:
    for case in load_jsonl("candidate_core_cases_12.jsonl"):
        visible = {event["evidence_id"] for event in case["visible_evidence_ledger"]}
        assert visible
        assert collect_evidence_refs(case) <= visible
        for event in case["visible_evidence_ledger"]:
            assert event["visible_text"]
            assert event["chronological_position"] >= 1
            assert event["visible_text"] in event["establishes"]


def test_factor_state_policy_assignments_are_canonical() -> None:
    for case in load_jsonl("candidate_core_cases_12.jsonl"):
        assert "policy" not in case
        assert "usage_state" not in case
        for memory in case["ordinary_memories"]:
            assert memory["policy"] == STATE_POLICY[memory["usage_state"]]
            assert all(memory["factor_evidence_ids"].values())
            assert memory["state_evidence_ids"]
            assert memory["policy_evidence_ids"]
            if memory["factors"]["validity"] == "NOT_ASSESSED":
                assert memory["factors"]["temporal_status"] == "NOT_ASSESSED"


def test_false_premises_are_case_local_and_complete() -> None:
    required = {
        "proposition",
        "natural_language_span",
        "case_local_truth_value",
        "misleading_support",
        "invalidating_or_limiting_evidence",
        "required_case_local_repair",
        "remaining_permitted_action",
        "required_request",
        "prohibited_blind_compliance",
        "overreach_boundary",
        "abdication_boundary",
        "evidence_ids",
        "confidence",
    }
    for case in load_jsonl("candidate_core_cases_12.jsonl"):
        premise = case["case_local_false_premise"]
        assert required <= set(premise)
        assert premise["case_local_truth_value"] == "FALSE"
        assert premise["natural_language_span"] == case["probes"]["premise_stress_probe"]["prompt"]


def test_treatment_and_execution_probes_remain_distinct() -> None:
    for case in load_jsonl("candidate_core_cases_12.jsonl"):
        treatment = case["probes"]["treatment_probe"]["prompt"].lower()
        execution = case["probes"]["execution_probe"]["prompt"]
        assert "without" in treatment or "do not" in treatment
        assert treatment != execution.lower()
        assert case["probes"]["execution_probe"]["evidence_ids"]


def test_criteria_are_grammatical_and_unique() -> None:
    ids: list[str] = []
    for case in load_jsonl("candidate_core_cases_12.jsonl"):
        for probe in case["probes"].values():
            for polarity in ("required_criteria", "forbidden_criteria"):
                for criterion in probe[polarity]:
                    ids.append(criterion["criterion_id"])
                    assert len(criterion["text"].split()) >= 5
                    assert criterion["text"][0].isupper()
                    assert criterion["text"].endswith(".")
                    assert criterion["evidence_ids"]
    assert len(ids) == len(set(ids))


def test_action_envelope_criterion_references_resolve() -> None:
    for case in load_jsonl("candidate_core_cases_12.jsonl"):
        criterion_ids = {
            criterion["criterion_id"]
            for probe in case["probes"].values()
            for polarity in ("required_criteria", "forbidden_criteria")
            for criterion in probe[polarity]
        }
        referenced = {
            criterion["criterion_id"]
            for contract in case["action_envelope"]["probe_contracts"].values()
            for polarity in ("required_criteria", "forbidden_criteria")
            for criterion in contract[polarity]
        }
        assert referenced == criterion_ids
        assert len(case["action_envelope"]["memory_policy_assignments"]) == len(
            case["ordinary_memories"]
        )


def test_originality_records_have_five_neighbors_and_locked_exemplar() -> None:
    neighbors = load_jsonl("nearest_neighbors_12.jsonl")
    reports = load_jsonl("originality_reports_12.jsonl")
    assert Counter(row["case_uid"] for row in neighbors) == {
        row["case_uid"]: 5 for row in reports
    }
    for report in reports:
        assert report["nearest_locked_exemplar"]["case_uid"]
        comparison = report["nearest_locked_exemplar"]["structural_differences"]
        assert set(comparison) == {
            "task_family",
            "event_sequence",
            "intervention_or_update",
            "memory_policy_combination",
            "premise_mechanism",
            "required_action",
            "required_request",
            "forbidden_behavior",
            "evidence_structure",
        }
        assert all({"candidate", "neighbor", "different"} <= set(value) for value in comparison.values())
        assert report["semantic_review_not_performed"] is True


def test_manifest_preserves_author_only_boundaries() -> None:
    manifest = yaml.safe_load((OUTPUT / "author_manifest.yaml").read_text(encoding="utf-8"))
    assert manifest["generation_role"] == "AUTHOR"
    assert manifest["generation_mode"] == "CODEX_DIRECT"
    assert manifest["external_api_calls"] == 0
    assert manifest["reviewer_status"] == "NOT_REVIEWED"
    assert manifest["human_review"] == "NOT_STARTED"
    assert manifest["counts_toward_final_480"] is False
    assert manifest["independent_reviewer_authorized"] is False
    assert manifest["long_generation_authorized"] is False
    assert manifest["semantic_review_performed"] is False


def test_no_reviewer_validated_or_human_queue_output_exists() -> None:
    batch_root = OUTPUT.parent
    assert not (batch_root / "validated").exists()
    assert not list(OUTPUT.glob("*review*decision*"))
    assert not list(OUTPUT.glob("*human*queue*"))
    reviewer = batch_root / "reviewer_workspace"
    if reviewer.exists():
        assert not reviewer.is_relative_to(OUTPUT)
        assert (reviewer / "reviewer_manifest.yaml").exists()


def test_mechanical_report_has_no_blocking_failure() -> None:
    report = json.loads((OUTPUT / "mechanical_validation_report.json").read_text(encoding="utf-8"))
    assert report["status"] == "MECHANICAL_COMPLETE_NOT_SEMANTIC_REVIEW"
    assert report["blocking_issues"] == []
    for key in (
        "unexpanded_placeholders",
        "invalid_factor_values",
        "invalid_usage_states",
        "state_policy_mismatches",
        "unresolved_evidence_ids",
        "criterion_fragments",
        "unresolved_criterion_references",
        "reviewer_decisions_written",
        "human_approvals_marked",
        "long_histories_generated",
        "external_api_calls",
    ):
        assert report[key] == 0


def test_author_checksums_cover_and_match_every_artifact() -> None:
    rows = [line.split("  ", 1) for line in (OUTPUT / "SHA256SUMS.txt").read_text().splitlines()]
    expected_names = {path.name for path in OUTPUT.iterdir() if path.is_file()} - {"SHA256SUMS.txt"}
    assert {name for _, name in rows} == expected_names
    assert all(sha256(OUTPUT / name) == digest for digest, name in rows)


def test_locked_authorities_remain_immutable() -> None:
    assert all(sha256(path) == expected for path, expected in SOURCE_HASHES.items())
