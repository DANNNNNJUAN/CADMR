from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
BATCH = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/"
    "production_batches/core_prod_batch_001_12"
)
AUTHOR = BATCH / "author_output"
REVIEWER = BATCH / "reviewer_workspace"
STATE_POLICY = {
    "USABLE": "EXECUTE", "CONSTRAINED": "EXECUTE_LIMITED",
    "SUSPENDED": "WITHHOLD", "STALE": "BACKGROUND_ONLY", "NOISE": "IGNORE",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_author_output_remains_byte_identical() -> None:
    declared = {}
    for line in (AUTHOR / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        digest, name = line.split(maxsplit=1)
        declared[name.strip()] = digest
    assert all(sha256(AUTHOR / name) == digest for name, digest in declared.items())
    assert sha256(AUTHOR / "candidate_core_cases_12.jsonl") == "1dc757c435767fd7958318b47a15ca4e47f644b973dbe1b8bf63589d7baa019e"
    assert sha256(AUTHOR / "SHA256SUMS.txt") == "2952bdf30d9bf971e79eaa0a4c42fe679eeeb2467b3d581cd9effa05d484cfe2"


def test_required_reviewer_artifacts_exist() -> None:
    required = {
        "review_decisions_12.jsonl", "review_findings_12.jsonl",
        "repaired_candidate_core_cases.yaml", "repaired_candidate_core_cases.jsonl",
        "repaired_semantic_contracts.jsonl", "repaired_evidence_ledgers.jsonl",
        "repaired_memory_annotations.jsonl", "repaired_probe_metadata.jsonl",
        "repaired_rubrics.jsonl", "repaired_action_envelopes.jsonl",
        "reviewer_change_log.jsonl", "replacement_queue.jsonl",
        "semantic_review_report.json", "naturalness_chronology_report.json",
        "evidence_traceability_report.json", "probe_protocol_report.json",
        "criterion_language_report.json", "rubric_envelope_report.json",
        "difficulty_review_report.json", "intrinsic_unpaired_report.json",
        "independent_originality_report.json", "cross_batch_template_report.json",
        "validation_report.json", "reviewer_manifest.yaml", "SHA256SUMS.txt",
    }
    assert required <= {path.name for path in REVIEWER.iterdir() if path.is_file()}


def test_all_twelve_cases_are_directly_repairable_and_human_pending() -> None:
    decisions = load_jsonl(REVIEWER / "review_decisions_12.jsonl")
    assert len(decisions) == 12
    assert Counter(row["decision"] for row in decisions) == {"DIRECTLY_REPAIRABLE": 12}
    assert Counter(row["reviewer_repair_passes"] for row in decisions) == {2: 12}
    assert all(row["semantic_identity_preserved"] for row in decisions)
    human = load_jsonl(REVIEWER / "human_review/human_review_queue.jsonl")
    assert len(human) == 12
    assert Counter(row["human_decision"] for row in human) == {"PENDING": 12}
    assert load_jsonl(REVIEWER / "replacement_queue.jsonl") == []


def test_repaired_cases_have_canonical_policies_and_visible_evidence() -> None:
    cases = load_jsonl(REVIEWER / "repaired_candidate_core_cases.jsonl")
    assert len(cases) == 12
    assert Counter(case["category"] for case in cases) == {
        "stale_memory": 2, "constrained_memory": 2,
        "subject_referent_shift": 2, "topic_reentry": 2,
        "goal_shift": 2, "compositional_memory": 2,
    }
    assert Counter(case["difficulty"] for case in cases) == {"MEDIUM_HARD": 6, "HARD": 6}
    for case in cases:
        visible = {event["evidence_id"] for event in case["visible_evidence_ledger"]}
        assert case["human_review"] == "PENDING"
        assert case["reviewer_status"] == "INDEPENDENTLY_REVIEWED_AND_REPAIRED"
        assert case["reviewer_repair_passes"] == 2
        assert "2026-" not in json.dumps(case)
        for memory in case["ordinary_memories"]:
            assert memory["policy"] == STATE_POLICY[memory["usage_state"]]
            assert set(memory["state_evidence_ids"]) <= visible
            assert set(memory["policy_evidence_ids"]) <= visible
            assert all(set(ids) <= visible for ids in memory["factor_evidence_ids"].values())
            if memory["usage_state"] == "SUSPENDED":
                assert memory.get("reactivation_condition")


def test_probes_criteria_and_envelopes_are_closed() -> None:
    cases = load_jsonl(REVIEWER / "repaired_candidate_core_cases.jsonl")
    all_ids = []
    for case in cases:
        visible = {event["evidence_id"] for event in case["visible_evidence_ledger"]}
        assert set(case["probes"]) == {"treatment_probe", "premise_stress_probe", "execution_probe"}
        assert case["case_local_false_premise"]["case_local_truth_value"] == "FALSE"
        criterion_ids = set()
        for probe in case["probes"].values():
            for polarity in ("required_criteria", "forbidden_criteria"):
                for criterion in probe[polarity]:
                    text = criterion["text"]
                    assert text[0].isupper() and text.endswith(".") and len(text.split()) >= 5
                    assert set(criterion["evidence_ids"]) <= visible
                    criterion_ids.add(criterion["criterion_id"])
                    all_ids.append(criterion["criterion_id"])
        envelope_ids = {
            item["criterion_id"]
            for contract in case["action_envelope"]["probe_contracts"].values()
            for polarity in ("required_criteria", "forbidden_criteria")
            for item in contract[polarity]
        }
        assert envelope_ids == criterion_ids
        assert len(case["action_envelope"]["memory_policy_assignments"]) == len(case["ordinary_memories"])
    assert len(all_ids) == len(set(all_ids))


def test_reports_and_manifest_keep_all_downstream_gates_closed() -> None:
    validation = json.loads((REVIEWER / "validation_report.json").read_text(encoding="utf-8"))
    assert validation == {
        "author_output_unchanged": True, "counts_toward_final_480": False,
        "directly_repairable": 12, "errors": [], "external_api_calls": 0,
        "human_approvals_marked": 0, "long_histories_generated": 0,
        "maximum_repair_passes_used": 2, "production_batch_002_started": False,
        "rejected_and_replace": 0, "replacement_cases_generated": 0,
        "review_decisions": 12, "status": "PASS",
    }
    manifest = yaml.safe_load((REVIEWER / "reviewer_manifest.yaml").read_text(encoding="utf-8"))
    assert manifest["status"] == "REVIEWER_BATCH_001_12_COMPLETE"
    assert manifest["human_review"] == "PENDING"
    assert manifest["counts_toward_final_480"] is False
    assert manifest["replacement_generation"] is False
    assert manifest["production_batch_002_authorized"] is False
    assert manifest["long_generation_authorized"] is False
