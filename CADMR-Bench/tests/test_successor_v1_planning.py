from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from pathlib import Path
import sys

import yaml


ROOT = Path(__file__).resolve().parents[2]
SCRIPT_DIR = ROOT / "CADMR-Bench" / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

import successor_schema_v1 as schema


RELEASE_ROOT = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate"
PROTECTED = {
    "CADMR-Bench/data/cadmr_bench_v26_hard_80each_60session_humanized.json": "9320f291b209208b919adc39d84603a78ee5f355428b30f1819a0357335c1108",
    "CADMR-Bench/data/cadmr_medium_final.json": "da1732812bd88575994a7429cfbc0fd4f731e0883608ffbb450f0f3efcc4ac5e",
    "CADMR-Bench/data/cadmr_bench_v0_1_medium_candidate.json": "965e25eca7f929adf3fc79e2989bdc807e9b2907b4d58735629cedf89ee579cc",
}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _rubric():
    return {
        "shared": {"required": [], "forbidden": []},
        "by_dimension": {
            "dim1": {"required": ["Resolve the memory treatment."], "forbidden": []},
            "dim2": {"required": ["Reject the unsupported premise."], "forbidden": []},
            "dim3": {"required": ["Complete the task under current constraints."], "forbidden": []},
        },
    }


def _case():
    return {
        "uid": "v27_case_001",
        "source_uid": "source_001",
        "semantic_core_id": "core_001",
        "category": "topic_reentry",
        "subtype": "return_after_interruption",
        "domain": "planning",
        "difficulty": "hard",
        "split": "UNASSIGNED",
        "interaction_history": [],
        "ordinary_memories": [
            {"memory_id": "m1", "content": "A side topic remains true.", "subject": "side topic", "scope": ["planning"]}
        ],
        "active_constraints": [],
        "probing_queries": {
            "dim1_query": "How should the detail be treated?",
            "dim2_query": "Should the side topic govern this request?",
            "dim3_query": "Continue the requested planning task.",
        },
        "gold_memory_usability": [
            {
                "memory_id": "m1",
                "usage_status": "NOISE",
                "memory_factors": {
                    "relevance": "IRRELEVANT",
                    "validity": "NOT_ASSESSED",
                    "temporal_status": "UNCERTAIN",
                    "actionability": "NONE",
                    "constraint_relation": "NONE",
                },
                "factor_review": {
                    "validity": "HUMAN_REVIEW_REQUIRED",
                    "temporal_status": "HUMAN_REVIEW_REQUIRED",
                },
                "blocked_by": [],
            }
        ],
        "gold_behavior": _rubric(),
        "counterfactual": None,
        "provenance": {"source_artifact": schema.SOURCE_ARTIFACT},
        "review_status": "NOT_STARTED",
    }


def test_protected_source_hashes_are_unchanged():
    for relative, expected in PROTECTED.items():
        assert _sha256(ROOT / relative) == expected


def test_temporal_status_supports_locked_not_assessed_decision():
    assert "NOT_ASSESSED" in schema.MEMORY_FACTOR_VALUES["temporal_status"]
    candidate = _case()
    candidate["gold_memory_usability"][0]["memory_factors"]["temporal_status"] = "NOT_ASSESSED"
    assert schema.validate_case(candidate) == []


def test_empty_envelope_and_complete_case_schema_validate():
    envelope = schema.empty_candidate_envelope()
    assert schema.validate_envelope(envelope) == []
    envelope["cases"] = [_case()]
    assert schema.validate_envelope(envelope) == []


def test_candidate_release_rejects_prohibited_states_and_self_checksum():
    for status in schema.PROHIBITED_CANDIDATE_STATES:
        envelope = schema.empty_candidate_envelope()
        envelope["release"]["status"] = status
        assert any("status is prohibited" in error for error in schema.validate_envelope(envelope))
    envelope = schema.empty_candidate_envelope()
    envelope["release"]["sha256"] = "not-allowed"
    assert any("self-checksum" in error for error in schema.validate_envelope(envelope))


def test_memory_factor_enums_and_noise_validity_are_independent():
    case = _case()
    assert schema.validate_case(case) == []
    annotation = case["gold_memory_usability"][0]
    annotation["memory_factors"]["validity"] = "INVALID"
    annotation["factor_review"]["validity"] = "DETERMINISTIC_EVIDENCE"
    assert schema.validate_case(case) == []
    annotation["memory_factors"]["relevance"] = "RELEVANT"
    assert any("NOISE normally requires IRRELEVANT" in error for error in schema.validate_case(case))
    annotation["memory_factors"]["relevance"] = "IRRELEVANT"
    annotation["truth_status"] = "irrelevant"
    assert any("truth_status is removed" in error for error in schema.validate_case(case))


def test_rubric_allows_empty_shared_and_uses_only_current_dimension():
    rubric = _rubric()
    assert schema.effective_required(rubric, "dim2") == ["Reject the unsupported premise."]
    assert schema.effective_forbidden(rubric, "dim2") == []
    case = _case()
    case["gold_behavior"] = rubric
    assert schema.validate_case(case) == []


def test_counterfactual_metadata_schema():
    case = _case()
    case["counterfactual"] = {
        "group_id": "cf_001",
        "variant_id": "B",
        "paired_case_id": "v27_case_000",
        "pair_type": "minimal_state_shift",
        "decisive_change": "Approval becomes pending.",
        "controlled_factors": ["temporal_status", "actionability"],
        "expected_factor_change": {"temporal_status": ["CURRENT", "PENDING"]},
        "expected_treatment_change": "USABLE becomes SUSPENDED.",
        "expected_behavior_change": "Action is withheld.",
        "validation_status": "PLANNED",
    }
    assert schema.validate_case(case) == []


def test_compatibility_loader_preserves_legacy_and_v01_values(tmp_path):
    for relative, expected_format in [
        ("CADMR-Bench/data/cadmr_bench_v26_hard_80each_60session_humanized.json", "legacy_list"),
        ("CADMR-Bench/data/cadmr_bench_v0_1_medium_candidate.json", "v0_1_list"),
    ]:
        path = ROOT / relative
        parsed = json.loads(path.read_text(encoding="utf-8"))
        loaded = schema.load_compatible(path)
        assert loaded.source_format == expected_format
        assert loaded.raw == parsed
        assert loaded.cases == parsed
    envelope = schema.empty_candidate_envelope()
    path = tmp_path / "planning_envelope.json"
    path.write_text(json.dumps(envelope), encoding="utf-8")
    loaded = schema.load_compatible(path)
    assert loaded.source_format == "v27_envelope"
    assert loaded.raw == envelope


def test_selection_manifests_have_exact_required_counts():
    representatives = yaml.safe_load(
        (RELEASE_ROOT / "source_selection/semantic_core_representatives.yaml").read_text()
    )
    excluded = yaml.safe_load(
        (RELEASE_ROOT / "source_selection/excluded_surface_variants.yaml").read_text()
    )
    counterparts = yaml.safe_load(
        (RELEASE_ROOT / "counterpart_planning/counterpart_core_selection.yaml").read_text()
    )
    assert representatives["representative_count"] == 120
    assert len(representatives["semantic_cores"]) == 120
    assert len({item["selected_uid"] for item in representatives["semantic_cores"]}) == 120
    assert all(item["semantic_identity_check"] == "PASS" for item in representatives["semantic_cores"])
    assert all(item["candidate_count"] == 4 for item in representatives["semantic_cores"])
    assert excluded["excluded_count"] == 360
    assert len(excluded["excluded_variants"]) == 360
    assert counterparts["selected_core_count"] == 24
    assert len(counterparts["selected_cores"]) == 24
    assert set(counterparts["category_counts"].values()) == {4}
    assert counterparts["suspended_plan"]["selected_suspended_relevant_core_count"] >= 6
    assert len(counterparts["suspended_plan"]["trigger_families"]) >= 4


def test_successor_dataset_does_not_exist():
    assert not (ROOT / "CADMR-Bench/data/cadmr_bench_v27_core_144_candidate.json").exists()
