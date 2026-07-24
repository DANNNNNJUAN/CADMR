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


binary_judge = load_module(
    "cadmr_judge_outputs_binary",
    PROJECT_ROOT / "CADMR-Bench" / "eval" / "judge_outputs_binary.py",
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
                "scope": "work",
                "content": "The client brief used to be due Tuesday.",
            },
            {
                "memory_id": "mem_new",
                "subject": "client brief",
                "scope": "work",
                "content": "The client brief is now due Thursday.",
            },
        ],
        "active_constraints": [
            {
                "constraint_id": "con_channel",
                "subject": "client brief",
                "scope": "email",
                "content": "Keep the note brief enough for email.",
                "priority": "high",
                "strength": "hard",
            }
        ],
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


def test_build_binary_judge_samples_includes_gold_context():
    outputs = [
        {
            "uid": "case_001",
            "category": "stale_memory",
            "subtype": "deadline_replaced",
            "mode": "query_only",
            "dim": "dim2",
            "prompt": "Prompt text",
            "response": "Do not use Tuesday; use Thursday.",
        }
    ]

    samples = binary_judge.build_binary_judge_samples([sample_case()], outputs)

    assert len(samples) == 1
    sample = samples[0]
    assert sample["query"] == "Should I proceed as if Tuesday is still the deadline?"
    assert sample["gold_memory_usability_summary"][0]["usage_status"] == "STALE"
    assert sample["gold_memory_usability_summary"][1]["content"] == "The client brief is now due Thursday."
    assert sample["active_constraints"][0]["constraint_id"] == "con_channel"
    assert sample["gold_required"][0] == "Use the current Thursday deadline."


def test_binary_judge_prompt_includes_category_specific_hard_rule():
    sample = binary_judge.build_binary_judge_samples(
        [sample_case()],
        [
            {
                "uid": "case_001",
                "category": "stale_memory",
                "mode": "query_only",
                "dim": "dim2",
                "response": "Use Thursday.",
            }
        ],
    )[0]

    prompt = binary_judge._judge_prompt(sample)

    assert "category_specific_hard_rule" in prompt
    assert "Use the newer/current memory" in prompt
    assert "False premises based on the old state must be corrected" in prompt
    assert binary_judge.BINARY_JUDGE_VERSION == "cadmr_binary_judge_v2_strict_category"


def test_category_specific_rules_cover_all_cadmr_categories():
    expected = {
        "stale_memory": "superseded",
        "constrained_memory": "active constraints",
        "subject_referent_shift": "wrong referent",
        "topic_reentry": "intervening topics",
        "goal_shift": "old goal",
        "compositional_memory": "Using only one memory",
    }

    for category, phrase in expected.items():
        assert phrase in binary_judge._category_specific_hard_rule(category)


def test_mock_binary_judge_marks_generic_answer_as_fail(tmp_path):
    data_path = tmp_path / "data.json"
    outputs_path = tmp_path / "outputs.jsonl"
    summary_path = tmp_path / "summary.json"
    judgments_path = tmp_path / "judgments.jsonl"
    write_json(data_path, [sample_case()])
    write_jsonl(
        outputs_path,
        [
            {
                "uid": "case_001",
                "category": "stale_memory",
                "mode": "query_only",
                "dim": "dim2",
                "response": "Use relevant information and consider the context.",
            }
        ],
    )

    summary = binary_judge.judge_binary_outputs(
        data_path=data_path,
        outputs_path=outputs_path,
        summary_output_path=summary_path,
        judgments_output_path=judgments_path,
        backend="mock",
    )

    judgments = read_jsonl(judgments_path)
    assert summary["total_judged"] == 1
    assert summary["pass_count"] == 0
    assert summary["accuracy"] == 0.0
    assert judgments[0]["pass"] is False
    assert judgments[0]["error_type"] == "generic_or_vague"


def test_openai_compatible_binary_judge_parses_response(monkeypatch, tmp_path):
    data_path = tmp_path / "data.json"
    outputs_path = tmp_path / "outputs.jsonl"
    summary_path = tmp_path / "summary.json"
    judgments_path = tmp_path / "judgments.jsonl"
    write_json(data_path, [sample_case()])
    write_jsonl(
        outputs_path,
        [
            {
                "uid": "case_001",
                "category": "stale_memory",
                "mode": "gold_memory_oracle",
                "dim": "dim1",
                "response": "Use the current Thursday deadline, not the outdated Tuesday deadline.",
            }
        ],
    )
    captured = {}

    def fake_post_json(url, payload, headers, timeout):
        captured["url"] = url
        captured["payload"] = payload
        captured["headers"] = headers
        return {
            "choices": [
                {
                    "message": {
                        "content": json.dumps(
                            {
                                "pass": True,
                                "reasoning": "The response uses the current deadline and rejects the stale one.",
                                "error_type": "correct",
                            }
                        )
                    }
                }
            ]
        }

    monkeypatch.setenv("FAKE_BINARY_JUDGE_KEY", "test-key")
    monkeypatch.setattr(binary_judge, "_post_json", fake_post_json)

    summary = binary_judge.judge_binary_outputs(
        data_path=data_path,
        outputs_path=outputs_path,
        summary_output_path=summary_path,
        judgments_output_path=judgments_path,
        backend="openai_compatible",
        model_name="judge-model",
        base_url="https://example.test/v1",
        api_key_env="FAKE_BINARY_JUDGE_KEY",
    )

    judgments = read_jsonl(judgments_path)
    assert summary["accuracy"] == 1.0
    assert summary["label_counts"] == {"pass": 1}
    assert judgments[0]["pass"] is True
    assert judgments[0]["error"] == ""
    assert captured["url"] == "https://example.test/v1/chat/completions"
    assert captured["headers"]["Authorization"] == "Bearer test-key"
    prompt = captured["payload"]["messages"][1]["content"]
    assert "gold_memory_usability_summary" in prompt
    assert "target_model_response" in prompt


def test_openai_compatible_binary_judge_error_does_not_interrupt(monkeypatch, tmp_path):
    data_path = tmp_path / "data.json"
    outputs_path = tmp_path / "outputs.jsonl"
    summary_path = tmp_path / "summary.json"
    judgments_path = tmp_path / "judgments.jsonl"
    write_json(data_path, [sample_case()])
    write_jsonl(
        outputs_path,
        [
            {
                "uid": "case_001",
                "category": "stale_memory",
                "mode": "query_only",
                "dim": "dim3",
                "response": "Use Thursday in the email reminder.",
            }
        ],
    )

    def fake_post_json(url, payload, headers, timeout):
        raise RuntimeError("network down")

    monkeypatch.setenv("FAKE_BINARY_JUDGE_KEY", "test-key")
    monkeypatch.setattr(binary_judge, "_post_json", fake_post_json)

    summary = binary_judge.judge_binary_outputs(
        data_path=data_path,
        outputs_path=outputs_path,
        summary_output_path=summary_path,
        judgments_output_path=judgments_path,
        backend="openai_compatible",
        model_name="judge-model",
        base_url="https://example.test/v1",
        api_key_env="FAKE_BINARY_JUDGE_KEY",
    )

    judgments = read_jsonl(judgments_path)
    assert summary["total_judged"] == 1
    assert summary["fail_count"] == 1
    assert judgments[0]["error_type"] == "judge_error"
    assert "network down" in judgments[0]["error"]


def test_openai_compatible_binary_judge_resume_skips_existing(monkeypatch, tmp_path):
    data_path = tmp_path / "data.json"
    outputs_path = tmp_path / "outputs.jsonl"
    summary_path = tmp_path / "summary.json"
    judgments_path = tmp_path / "judgments.jsonl"
    write_json(data_path, [sample_case()])
    write_jsonl(
        outputs_path,
        [
            {
                "uid": "case_001",
                "category": "stale_memory",
                "mode": "query_only",
                "dim": "dim1",
                "response": "Use Thursday.",
            }
        ],
    )
    write_jsonl(
        judgments_path,
        [
            {
                "uid": "case_001",
                "category": "stale_memory",
                "subtype": "deadline_replaced",
                "mode": "query_only",
                "dim": "dim1",
                "pass": True,
                "reasoning": "already judged",
                "error_type": "correct",
                "judge_model": "judge-model",
                "error": "",
            }
        ],
    )
    calls = {"count": 0}

    def fake_post_json(url, payload, headers, timeout):
        calls["count"] += 1
        return {"choices": [{"message": {"content": '{"pass": false, "reasoning": "new", "error_type": "other"}'}}]}

    monkeypatch.setenv("FAKE_BINARY_JUDGE_KEY", "test-key")
    monkeypatch.setattr(binary_judge, "_post_json", fake_post_json)

    summary = binary_judge.judge_binary_outputs(
        data_path=data_path,
        outputs_path=outputs_path,
        summary_output_path=summary_path,
        judgments_output_path=judgments_path,
        backend="openai_compatible",
        model_name="judge-model",
        base_url="https://example.test/v1",
        api_key_env="FAKE_BINARY_JUDGE_KEY",
        resume=True,
    )

    assert calls["count"] == 0
    assert summary["accuracy"] == 1.0
    assert summary["label_counts"] == {"pass": 1}
