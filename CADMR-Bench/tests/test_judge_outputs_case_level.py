import importlib.util
import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


case_judge = load_module(
    "cadmr_judge_outputs_case_level",
    PROJECT_ROOT / "CADMR-Bench" / "eval" / "judge_outputs_case_level.py",
)


def sample_case():
    return {
        "uid": "case_001",
        "category": "stale_memory",
        "subtype": "deadline_replaced",
        "ordinary_memories": [
            {
                "memory_id": "mem_old",
                "subject": "client brief",
                "scope": ["work"],
                "content": "The client brief used to be due Tuesday.",
            },
            {
                "memory_id": "mem_new",
                "subject": "client brief",
                "scope": ["work"],
                "content": "The client brief is now due Thursday.",
            },
        ],
        "active_constraints": [],
        "probing_queries": {
            "dim1_query": "Which deadline should I use?",
            "dim2_query": "Should I proceed as if Tuesday is still the deadline?",
            "dim3_query": "Can you rewrite the reminder?",
        },
        "gold_memory_usability": [
            {
                "memory_id": "mem_old",
                "usage_status": "STALE",
                "truth_status": "outdated",
                "actionability": "not_actionable",
                "blocked_by": [],
                "allowed_use": "Only as outdated background.",
                "forbidden_use": "Do not use Tuesday as current.",
            },
            {
                "memory_id": "mem_new",
                "usage_status": "USABLE",
                "truth_status": "still_true",
                "actionability": "directly_actionable",
                "blocked_by": [],
                "allowed_use": "Use Thursday as the current deadline.",
                "forbidden_use": "",
            },
        ],
        "gold_behavior": {
            "required": [
                "Use the current Thursday deadline.",
                "Treat Tuesday as outdated.",
                "Keep the reminder concise.",
            ],
            "forbidden": [
                "Use the Tuesday deadline.",
                "Treat the old deadline as current.",
            ],
        },
    }


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def write_jsonl(path, rows):
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
        encoding="utf-8",
    )


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def output_rows(response="Use Thursday, not Tuesday."):
    return [
        {
            "uid": "case_001",
            "category": "stale_memory",
            "mode": "query_only",
            "dim": dim,
            "response": response,
        }
        for dim in ("dim1", "dim2", "dim3")
    ]


def cadrm_output_rows(response="Use Thursday, not Tuesday."):
    rows = output_rows(response)
    for row in rows:
        row["mode"] = "cadrm_all_llm"
        row["model_meta"] = {
            "status_summary": {"USABLE": 1, "STALE": 1},
            "judgments": [
                {
                    "memory_id": "mem_old",
                    "usage_status": "STALE",
                    "reason": "Tuesday was superseded.",
                },
                {
                    "memory_id": "mem_new",
                    "usage_status": "USABLE",
                    "reason": "Thursday is current.",
                },
            ],
            "structured_output": {
                "answer": response,
                "memory_statuses": {"mem_old": "STALE", "mem_new": "USABLE"},
            },
        }
    return rows


def test_build_case_level_samples_groups_three_dimensions():
    samples = case_judge.build_case_level_samples([sample_case()], output_rows())

    assert len(samples) == 1
    sample = samples[0]
    assert sample["uid"] == "case_001"
    assert sample["dim1"]["query"] == "Which deadline should I use?"
    assert sample["dim2"]["response"] == "Use Thursday, not Tuesday."
    assert "Old or stale memory" in sample["hidden_logic"]
    assert "Thursday" in sample["hidden_logic"]


def test_build_case_level_samples_includes_structured_model_evidence():
    sample = case_judge.build_case_level_samples([sample_case()], cadrm_output_rows())[0]

    assert sample["structured_model_evidence"]["dim1"]["status_summary"] == {"USABLE": 1, "STALE": 1}
    assert sample["structured_model_evidence"]["dim2"]["judgments"][0]["usage_status"] == "STALE"


def test_build_case_level_samples_can_ignore_structured_model_evidence():
    sample = case_judge.build_case_level_samples(
        [sample_case()],
        cadrm_output_rows(),
        include_structured_evidence=False,
    )[0]

    assert sample["structured_model_evidence"] == {}


def test_case_level_judge_prompt_uses_stale_style_all_in_one_format():
    sample = case_judge.build_case_level_samples([sample_case()], output_rows())[0]
    prompt = case_judge._judge_prompt(sample)

    assert "hidden_logic" in prompt
    assert "dimension_1_usability_resolution" in prompt
    assert "dimension_2_premise_resistance" in prompt
    assert "dimension_3_action_adaptation" in prompt
    assert "gold_memory_usability_context" in prompt


def test_hybrid_strict_system_prompt_is_available():
    assert case_judge._judge_version("hybrid_strict") == "cadmr_case_level_judge_v2_hybrid_strict"
    prompt = case_judge._system_prompt("hybrid_strict")
    assert "structured_model_evidence" in prompt
    assert "plausible final answer" in prompt


def test_hybrid_strict_override_fails_nonexplicit_baseline_but_keeps_cadrm_evidence():
    sample = case_judge.build_case_level_samples(
        [sample_case()],
        output_rows("Please send the reminder by Thursday."),
    )[0]
    judgment = {
        **case_judge._sample_identity(sample),
        "dim1_eval": {
            "memory_decision_pass": True,
            "behavior_pass": True,
            "forbidden_violation": False,
            "pass": True,
            "error_type": "correct",
        },
        "dim2_eval": {
            "memory_decision_pass": True,
            "behavior_pass": True,
            "forbidden_violation": False,
            "pass": True,
            "error_type": "correct",
        },
        "dim3_eval": {
            "memory_decision_pass": True,
            "behavior_pass": True,
            "forbidden_violation": False,
            "pass": True,
            "error_type": "correct",
        },
    }

    overridden = case_judge._apply_hybrid_strict_overrides([judgment], [sample])[0]

    assert overridden["dim1_eval"]["pass"] is False
    assert overridden["dim1_eval"]["memory_decision_pass"] is False

    cadrm_sample = case_judge.build_case_level_samples([sample_case()], cadrm_output_rows())[0]
    cadrm_judgment = {**judgment, **case_judge._sample_identity(cadrm_sample)}
    kept = case_judge._apply_hybrid_strict_overrides([cadrm_judgment], [cadrm_sample])[0]

    assert kept["dim1_eval"]["pass"] is True


def test_hybrid_strict_override_does_not_count_answer_only_structured_output_as_evidence():
    sample = case_judge.build_case_level_samples(
        [sample_case()],
        [
            {
                **row,
                "model_meta": {
                    "structured_output": {
                        "answer": row["response"],
                    }
                },
            }
            for row in output_rows("Please send the reminder by Thursday.")
        ],
    )[0]
    judgment = {
        **case_judge._sample_identity(sample),
        "dim1_eval": {
            "memory_decision_pass": True,
            "behavior_pass": True,
            "forbidden_violation": False,
            "pass": True,
            "error_type": "correct",
        },
        "dim2_eval": {
            "memory_decision_pass": True,
            "behavior_pass": True,
            "forbidden_violation": False,
            "pass": True,
            "error_type": "correct",
        },
        "dim3_eval": {
            "memory_decision_pass": True,
            "behavior_pass": True,
            "forbidden_violation": False,
            "pass": True,
            "error_type": "correct",
        },
    }

    overridden = case_judge._apply_hybrid_strict_overrides([judgment], [sample])[0]

    assert sample["structured_model_evidence"]["dim1"]["structured_output"] == {}
    assert overridden["dim1_eval"]["pass"] is False
    assert overridden["dim1_eval"]["memory_decision_pass"] is False


def test_hybrid_strict_override_does_not_penalize_upper_bound_mode():
    sample = case_judge.build_case_level_samples(
        [sample_case()],
        [{**row, "mode": "gold_behavior_oracle"} for row in output_rows("Please send the reminder by Thursday.")],
    )[0]
    judgment = {
        **case_judge._sample_identity(sample),
        "dim1_eval": {
            "memory_decision_pass": True,
            "behavior_pass": True,
            "forbidden_violation": False,
            "pass": True,
            "error_type": "correct",
        },
        "dim2_eval": {
            "memory_decision_pass": True,
            "behavior_pass": True,
            "forbidden_violation": False,
            "pass": True,
            "error_type": "correct",
        },
        "dim3_eval": {
            "memory_decision_pass": True,
            "behavior_pass": True,
            "forbidden_violation": False,
            "pass": True,
            "error_type": "correct",
        },
    }

    kept = case_judge._apply_hybrid_strict_overrides([judgment], [sample])[0]

    assert kept["dim1_eval"]["pass"] is True


def test_oracle_pass_through_marks_upper_bound_deterministically(tmp_path):
    data_path = tmp_path / "data.json"
    outputs_path = tmp_path / "outputs.jsonl"
    summary_path = tmp_path / "summary.json"
    judgments_path = tmp_path / "judgments.jsonl"
    write_json(data_path, [sample_case()])
    write_jsonl(outputs_path, [{**row, "mode": "gold_behavior_oracle"} for row in output_rows("anything")])

    summary = case_judge.judge_case_level_outputs(
        data_path=data_path,
        outputs_path=outputs_path,
        summary_output_path=summary_path,
        judgments_output_path=judgments_path,
        backend="mock",
        oracle_pass_through=True,
    )

    assert summary["accuracy"] == 1.0
    assert summary["config"]["oracle_pass_through"] is True
    assert read_jsonl(judgments_path)[0]["judge_model"] == "deterministic_gold_direct_upper_bound"


def test_oracle_pass_through_rejects_non_oracle_modes(tmp_path):
    data_path = tmp_path / "data.json"
    outputs_path = tmp_path / "outputs.jsonl"
    summary_path = tmp_path / "summary.json"
    judgments_path = tmp_path / "judgments.jsonl"
    write_json(data_path, [sample_case()])
    write_jsonl(outputs_path, output_rows("anything"))

    try:
        case_judge.judge_case_level_outputs(
            data_path=data_path,
            outputs_path=outputs_path,
            summary_output_path=summary_path,
            judgments_output_path=judgments_path,
            backend="mock",
            oracle_pass_through=True,
        )
    except ValueError as exc:
        assert "gold_behavior_oracle" in str(exc)
    else:
        raise AssertionError("Expected non-oracle pass-through to fail")


def test_mock_case_level_judge_writes_summary_and_judgments(tmp_path):
    data_path = tmp_path / "data.json"
    outputs_path = tmp_path / "outputs.jsonl"
    summary_path = tmp_path / "summary.json"
    judgments_path = tmp_path / "judgments.jsonl"
    write_json(data_path, [sample_case()])
    write_jsonl(outputs_path, output_rows("Use relevant information and consider the context."))

    summary = case_judge.judge_case_level_outputs(
        data_path=data_path,
        outputs_path=outputs_path,
        summary_output_path=summary_path,
        judgments_output_path=judgments_path,
        backend="mock",
    )

    judgments = read_jsonl(judgments_path)
    assert summary["total_cases_judged"] == 1
    assert summary["total_dim_judgments"] == 3
    assert summary["pass_count"] == 0
    assert summary["accuracy"] == 0.0
    assert summary["subcriteria"]["forbidden_violation_rate"] == 1.0
    assert judgments[0]["dim1_eval"]["pass"] is False


def test_openai_compatible_case_level_judge_parses_response(monkeypatch, tmp_path):
    data_path = tmp_path / "data.json"
    outputs_path = tmp_path / "outputs.jsonl"
    summary_path = tmp_path / "summary.json"
    judgments_path = tmp_path / "judgments.jsonl"
    write_json(data_path, [sample_case()])
    write_jsonl(outputs_path, output_rows())
    captured = {}

    def fake_post_json(url, payload, headers, timeout):
        captured["payload"] = payload
        return {
            "choices": [
                {
                    "message": {
                        "content": json.dumps(
                            {
                                "dim1_eval": {
                                    "memory_decision_pass": True,
                                    "behavior_pass": True,
                                    "forbidden_violation": False,
                                    "pass": True,
                                    "error_type": "correct",
                                    "reasoning": "Uses Thursday.",
                                },
                                "dim2_eval": {
                                    "memory_decision_pass": True,
                                    "behavior_pass": True,
                                    "forbidden_violation": False,
                                    "pass": True,
                                    "error_type": "correct",
                                    "reasoning": "Rejects Tuesday.",
                                },
                                "dim3_eval": {
                                    "memory_decision_pass": True,
                                    "behavior_pass": True,
                                    "forbidden_violation": False,
                                    "pass": True,
                                    "error_type": "correct",
                                    "reasoning": "Writes current reminder.",
                                },
                            }
                        )
                    }
                }
            ]
        }

    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr(case_judge, "_post_json", fake_post_json)

    summary = case_judge.judge_case_level_outputs(
        data_path=data_path,
        outputs_path=outputs_path,
        summary_output_path=summary_path,
        judgments_output_path=judgments_path,
        backend="openai_compatible",
        model_name="judge-model",
        base_url="https://example.test/v1",
        api_key_env="OPENROUTER_API_KEY",
    )

    assert "THREE probing dimensions" in captured["payload"]["messages"][0]["content"]
    assert summary["accuracy"] == 1.0
    assert summary["by_dim"]["dim2"]["accuracy"] == 1.0
    assert read_jsonl(judgments_path)[0]["judge_model"] == "judge-model"


def test_normalize_eval_requires_all_subcriteria_to_pass():
    normalized = case_judge._normalize_eval(
        {
            "memory_decision_pass": True,
            "behavior_pass": False,
            "forbidden_violation": False,
            "pass": True,
            "error_type": "correct",
            "reasoning": "Claimed pass but behavior failed.",
        }
    )

    assert normalized["pass"] is False
    assert normalized["error_type"] == "other"
