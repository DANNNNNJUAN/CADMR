from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys

import pytest
import yaml


PROJECT_ROOT = Path(__file__).resolve().parents[2]
BENCH_ROOT = PROJECT_ROOT / "CADMR-Bench"
SCRIPTS_DIR = BENCH_ROOT / "scripts"
EVAL_DIR = BENCH_ROOT / "eval"
for path in (SCRIPTS_DIR, EVAL_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import build_eval_prompts
import build_successor_v0_1 as builder
import prediction_schema
import protocol
import run_hybrid_behavior_eval
import schema
import score_outputs_v2


SOURCE_PATH = BENCH_ROOT / "data" / "cadmr_medium_final.json"
CANDIDATE_PATH = BENCH_ROOT / "data" / "cadmr_bench_v0_1_medium_candidate.json"
RELEASE_DIR = BENCH_ROOT / "releases" / "cadmr_bench_v0_1_medium_candidate"
PROTOCOL_PATH = BENCH_ROOT / "config" / "eval_protocol_v0_1.yaml"
SOURCE_SHA256 = "da1732812bd88575994a7429cfbc0fd4f731e0883608ffbb450f0f3efcc4ac5e"


def load_candidate():
    return json.loads(CANDIDATE_PATH.read_text(encoding="utf-8"))


def test_frozen_v0_integrity_and_successor_identity():
    assert SOURCE_PATH.stat().st_size == 289970
    assert hashlib.sha256(SOURCE_PATH.read_bytes()).hexdigest() == SOURCE_SHA256
    cases = load_candidate()
    assert len(cases) == 60
    assert Counter(case["category"] for case in cases) == {
        "stale_memory": 10,
        "constrained_memory": 10,
        "subject_referent_shift": 10,
        "topic_reentry": 10,
        "goal_shift": 10,
        "compositional_memory": 10,
    }
    assert all(
        case["metadata"]["release"]["schema_version"] == schema.SUCCESSOR_SCHEMA_VERSION
        for case in cases
    )


def test_successor_schema_rubrics_and_factorized_annotations_are_valid():
    cases = load_candidate()
    result = schema.validate_cases(cases)
    assert result == {"valid": True, "num_cases": 60, "errors": []}
    for case in cases:
        assert set(case["gold_behavior"]) == {"shared", "by_dimension"}
        assert set(case["gold_behavior"]["by_dimension"]) == {"dim1", "dim2", "dim3"}
        for annotation in case["gold_memory_usability"]:
            assert set(annotation["memory_factors"]) == set(schema.FACTOR_VALUES)
            assert "truth_status" not in annotation
            assert "actionability" not in annotation
            assert schema.usage_status_from_factors(annotation["memory_factors"]) == annotation["usage_status"]


def test_legacy_flat_rubric_adapter_remains_explicit_and_readable():
    legacy = {"required": ["old required"], "forbidden": ["old forbidden"]}
    adapted = schema.adapt_legacy_gold_behavior(legacy)
    for dim in schema.DIMENSIONS:
        assert schema.effective_gold_behavior(adapted, dim) == (["old required"], ["old forbidden"])


def test_all_dim2_probes_are_concrete_and_non_metalinguistic():
    cases = load_candidate()
    audit = builder.audit_candidate(cases, json.loads((RELEASE_DIR / "counterfactual_pairs.json").read_text()))
    assert audit["criteria"]["all_dim2_concrete"]
    assert audit["criteria"]["no_dim2_metalinguistic"]
    assert audit["criteria"]["no_direct_probe_labels"]
    assert audit["premise_failures"] == []
    assert audit["metalinguistic_dim2_cases"] == []


def test_topic_reentry_histories_contain_all_memory_evidence_before_final_query():
    for case in load_candidate():
        if case["category"] != "topic_reentry":
            continue
        visible = builder.normalized(
            " ".join(message["content"] for session in case["haystack_session"][:-1] for message in session)
        )
        assert all(builder.normalized(memory["content"]) in visible for memory in case["ordinary_memories"])


def test_state_coverage_and_suspended_subtypes_meet_contract():
    cases = load_candidate()
    counts = Counter(
        annotation["usage_status"]
        for case in cases
        for annotation in case["gold_memory_usability"]
    )
    assert counts == {"USABLE": 66, "NOISE": 30, "CONSTRAINED": 17, "STALE": 15, "SUSPENDED": 12}
    suspended_cases = [
        case for case in cases
        if any(item["usage_status"] == "SUSPENDED" for item in case["gold_memory_usability"])
    ]
    assert len({case["category"] for case in suspended_cases}) >= 3
    assert len({case["subtype"] for case in suspended_cases}) >= 4


def test_counterfactual_pairs_and_similarity_are_fully_declared():
    cases = load_candidate()
    pairs = json.loads((RELEASE_DIR / "counterfactual_pairs.json").read_text(encoding="utf-8"))
    assert len(pairs) == 24
    assert sum("counterfactual" in case for case in cases) == 48
    assert sum("counterfactual" not in case for case in cases) == 12
    assert all(pair["disposition"] == "RETAIN_AS_COUNTERFACTUAL_PAIR" for pair in pairs)
    assert all(pair["decisive_change"] and pair["expected_treatment_change"] for pair in pairs)
    similarity = json.loads((RELEASE_DIR / "similarity_report.json").read_text(encoding="utf-8"))
    assert similarity["intended_pair_count"] == 24
    assert similarity["accidental_exact_case_duplicates"] == []
    assert similarity["accidental_exact_probe_set_duplicates"] == []
    assert similarity["all_high_similarity_pairs_accounted_for"]


def test_prompt_diversity_and_quality_gate_pass():
    audit = json.loads((RELEASE_DIR / "quality_report.json").read_text(encoding="utf-8"))
    assert audit["audit_status"] == "AUTOMATED_AUDIT_PASS"
    assert audit["unique_normalized_final_queries"] == 60
    assert audit["duplicate_probe_sets"] == []
    assert audit["repeated_probe_sentences"] == []
    assert audit["surface_quality_gate"]["hard_failed_cases"] == 0
    for category in Counter(case["category"] for case in load_candidate()):
        dim1 = {case["metadata"]["prompt_families"]["dim1"] for case in load_candidate() if case["category"] == category}
        dim2 = {case["metadata"]["prompt_families"]["dim2"] for case in load_candidate() if case["category"] == category}
        assert len(dim1) >= 4
        assert len(dim2) >= 4


def test_oracle_prompt_exposes_only_current_dimension_rubric():
    case = load_candidate()[0]
    prompt = build_eval_prompts.build_prompt(
        case,
        "dim2_query",
        "gold_behavior_oracle",
        case["probing_queries"]["dim2_query"],
    )
    dim2_item = case["gold_behavior"]["by_dimension"]["dim2"]["required"][0]
    dim1_item = case["gold_behavior"]["by_dimension"]["dim1"]["required"][0]
    dim3_item = case["gold_behavior"]["by_dimension"]["dim3"]["required"][0]
    assert dim2_item in prompt
    assert dim1_item not in prompt
    assert dim3_item not in prompt


def _prediction_records(cases, condition="query_only"):
    return [
        {
            "uid": case["uid"],
            "condition": condition,
            "responses": {"dim1": "", "dim2": "", "dim3": ""},
            "structured_judgments": [],
            "model_meta": {"model_id": "fixture"},
        }
        for case in cases
    ]


def test_prediction_completeness_accepts_empty_responses_and_rejects_bad_uid_sets():
    cases = load_candidate()
    uids = {case["uid"] for case in cases}
    records = _prediction_records(cases)
    assert prediction_schema.validate_prediction_records(records, uids)["valid"]
    assert not prediction_schema.validate_prediction_records(records[:-1], uids)["valid"]
    duplicate = deepcopy(records)
    duplicate.append(deepcopy(records[0]))
    assert not prediction_schema.validate_prediction_records(duplicate, uids)["valid"]
    unknown = deepcopy(records)
    unknown[0]["uid"] = "unknown"
    assert not prediction_schema.validate_prediction_records(unknown, uids)["valid"]


def test_legacy_prediction_adapter_rejects_inconsistent_repeated_judgments():
    rows = [
        {
            "uid": "case",
            "condition": "query_only",
            "dim": dim,
            "response": "",
            "structured_judgments": [{"memory_id": "m1", "usage_status": status}],
        }
        for dim, status in (("dim1", "USABLE"), ("dim2", "STALE"), ("dim3", "USABLE"))
    ]
    with pytest.raises(ValueError, match="inconsistent repeated judgments"):
        prediction_schema.adapt_legacy_rows(rows)


def test_response_scorer_and_judge_sample_use_current_dimension_only():
    case = load_candidate()[0]
    record = score_outputs_v2.score_record_v2(
        case,
        {"uid": case["uid"], "mode": "query_only", "dim": "dim2", "response": ""},
    )
    shared = len(case["gold_behavior"]["shared"]["required"])
    dim2 = len(case["gold_behavior"]["by_dimension"]["dim2"]["required"])
    assert record["required_total"] == shared + dim2
    sample = run_hybrid_behavior_eval.build_first_screen_judge_sample(
        dataset=[case],
        outputs=[{"uid": case["uid"], "dim": "dim2", "response": ""}],
        score_records=[record],
        max_cases=1,
        low_threshold=1.0,
    )[0]
    assert sample["gold_required"] == schema.effective_gold_behavior(case["gold_behavior"], "dim2")[0]


def test_unresolved_judge_protocol_blocks_formal_experiments():
    data = yaml.safe_load(PROTOCOL_PATH.read_text(encoding="utf-8"))
    assert data["judge"]["status"] == "HUMAN_SELECTION_REQUIRED"
    assert protocol.formal_experiment_gate_issues(data)
    with pytest.raises(RuntimeError, match="formal experiment refused"):
        protocol.assert_formal_experiment_ready(PROTOCOL_PATH)


def test_manifest_checksum_and_human_review_packet_are_complete_and_pending():
    manifest = yaml.safe_load((RELEASE_DIR / "manifest.yaml").read_text(encoding="utf-8"))
    assert manifest["sha256"] == hashlib.sha256(CANDIDATE_PATH.read_bytes()).hexdigest()
    assert manifest["byte_size"] == CANDIDATE_PATH.stat().st_size
    assert manifest["audit_status"] == "AUTOMATED_AUDIT_PASS"
    assert manifest["human_review_status"] == "PENDING"
    assert manifest["experiment_approval"] == "BLOCKED"
    assert manifest["candidate_status"] == "CANDIDATE_READY_FOR_HUMAN_REVIEW"
    packet = json.loads((RELEASE_DIR / "human_review" / "cases_for_review.json").read_text(encoding="utf-8"))
    assert len(packet) == 60
    for name in ("reviewer_a.yaml", "reviewer_b.yaml"):
        form = yaml.safe_load((RELEASE_DIR / "human_review" / name).read_text(encoding="utf-8"))
        assert len(form["cases"]) == 60
        assert all(all(value == "PENDING" for key, value in item.items() if key != "uid") for item in form["cases"])
    adjudication = yaml.safe_load((RELEASE_DIR / "human_review" / "adjudication.yaml").read_text(encoding="utf-8"))
    assert adjudication["status"] == "PENDING"
    assert all(item["decision"] == "PENDING" and item["notes"] is None for item in adjudication["cases"])
