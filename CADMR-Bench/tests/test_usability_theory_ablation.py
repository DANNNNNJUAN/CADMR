import importlib.util
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = PROJECT_ROOT / "CADMR-Bench" / "eval" / "run_usability_theory_ablation.py"
spec = importlib.util.spec_from_file_location("usability_theory_ablation", MODULE_PATH)
module = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(module)


def sample_case():
    return {
        "uid": "u1",
        "gold_memory_usability": [
            {"memory_id": "m1", "usage_status": "STALE"},
            {"memory_id": "m2", "usage_status": "CONSTRAINED"},
        ],
    }


def attributes(**overrides):
    value = {
        "evidence_support": "SUPPORTED",
        "validity": "VALID",
        "relevance": "RELEVANT",
        "permission": "PERMITTED",
        "actionability": "DIRECT",
        "temporal_status": "CURRENT",
        "reason_codes": [],
    }
    value.update(overrides)
    return value


def test_summary_reports_state_metrics_false_usable_and_attribute_consistency():
    rows = [
        {
            "uid": "u1",
            "mode": "attr_norm",
            "response": "answer",
            "error": "",
            "model_meta": {
                "judgments": [
                    {
                        "memory_id": "m1",
                        "usage_status": "STALE",
                        "attributes": attributes(
                            validity="INVALIDATED",
                            permission="PROHIBITED",
                            actionability="CONTEXT_ONLY",
                            temporal_status="SUPERSEDED",
                        ),
                    },
                    {
                        "memory_id": "m2",
                        "usage_status": "USABLE",
                        "attributes": attributes(),
                    },
                ],
                "judge_diagnostics": {
                    "logical_conflict_count": 0,
                    "attribute_fallback_count": 0,
                },
                "verify_result": {"verifier_type": "noop", "pass": True},
            },
        }
    ]

    summary = module.summarize_mode([sample_case()], rows)

    assert summary["five_state"]["accuracy"] == 0.5
    assert summary["five_state"]["false_usable_rate"] == 0.5
    assert summary["five_state"]["confusion_matrix"]["CONSTRAINED"]["USABLE"] == 1
    assert summary["attributes"]["derived_status_consistency_rate"] == 1.0
    assert summary["answer_layer"]["answer_correctness"] is None
    assert summary["answer_layer"]["answer_correctness_source"] == "not_available"


def test_summary_reports_verifier_and_revision_rates():
    rows = [
        {
            "uid": "u1",
            "mode": "attr_norm_verify",
            "error": "",
            "model_meta": {
                "judgments": [],
                "verify_result": {
                    "verifier_type": "llm",
                    "pass": True,
                    "violations": [],
                    "revision_attempted": True,
                },
            },
        }
    ]

    summary = module.summarize_mode([sample_case()], rows)

    assert summary["answer_layer"]["answer_correctness"] == 1.0
    assert summary["answer_layer"]["answer_correctness_source"] == "internal_verifier_proxy"
    assert summary["answer_layer"]["revision_trigger_rate"] == 1.0
    assert summary["answer_layer"]["revision_success_rate"] == 1.0


def test_all_four_modes_are_fixed_and_ordered():
    assert module.MODES == ["direct_5", "attr_raw", "attr_norm", "attr_norm_verify"]


def test_extract_shared_cache_keys_each_case_dimension_and_memory():
    rows = [
        {
            "uid": "u1",
            "dim": "dim2",
            "model_meta": {
                "judgments": [
                    {"memory_id": "m1", "usage_status": "USABLE", "attributes": attributes()}
                ]
            },
        }
    ]

    cache = module.extract_shared_judgment_cache(rows)

    assert cache[("u1", "dim2")]["m1"]["attributes"]["validity"] == "VALID"


def test_extract_shared_answer_cache():
    cache = module.extract_shared_answer_cache(
        [{"uid": "u1", "dim": "dim2", "response": "same starting answer"}]
    )

    assert cache == {("u1", "dim2"): "same starting answer"}


def test_seed_equivalent_case_judgments_reuses_only_unchanged_cases(tmp_path):
    control_outputs = tmp_path / "control.jsonl"
    candidate_outputs = tmp_path / "candidate.jsonl"
    control_judgments = tmp_path / "control_judgments.jsonl"
    candidate_judgments = tmp_path / "candidate_judgments.jsonl"
    module.cadrm_runner.write_jsonl(
        control_outputs,
        [
            {"uid": "same", "dim": "dim1", "response": "a"},
            {"uid": "changed", "dim": "dim1", "response": "before"},
        ],
    )
    module.cadrm_runner.write_jsonl(
        candidate_outputs,
        [
            {"uid": "same", "dim": "dim1", "response": "a"},
            {"uid": "changed", "dim": "dim1", "response": "after"},
        ],
    )
    module.cadrm_runner.write_jsonl(
        control_judgments,
        [
            {"uid": "same", "mode": "attr_norm"},
            {"uid": "changed", "mode": "attr_norm"},
        ],
    )

    count = module.seed_equivalent_case_judgments(
        control_outputs_path=control_outputs,
        candidate_outputs_path=candidate_outputs,
        control_judgments_path=control_judgments,
        candidate_judgments_path=candidate_judgments,
        candidate_mode="attr_norm_verify",
    )

    rows = module.cadrm_runner.read_jsonl(candidate_judgments)
    assert count == 1
    assert rows == [{"uid": "same", "mode": "attr_norm_verify"}]
