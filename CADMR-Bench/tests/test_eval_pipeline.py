import hashlib
import importlib.util
import json
import os
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_PATH = PROJECT_ROOT / "CADMR-Bench" / "data" / "cadmr_bench_v0_medium.json"
EXPECTED_DATA_SHA256 = "da1732812bd88575994a7429cfbc0fd4f731e0883608ffbb450f0f3efcc4ac5e"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


prompt_builder = load_module("cadmr_eval_prompt_builder", PROJECT_ROOT / "CADMR-Bench" / "eval" / "build_eval_prompts.py")
runner = load_module("cadmr_eval_runner", PROJECT_ROOT / "CADMR-Bench" / "eval" / "run_baseline_eval.py")
scorer = load_module("cadmr_eval_scorer", PROJECT_ROOT / "CADMR-Bench" / "eval" / "score_outputs.py")
analyzer = load_module("cadmr_eval_analyzer", PROJECT_ROOT / "CADMR-Bench" / "eval" / "analyze_results.py")


def dataset():
    return json.loads(DATA_PATH.read_text(encoding="utf-8"))


def test_build_eval_prompts_generates_180_per_mode():
    cases = dataset()

    for mode in ["query_only", "full_haystack", "gold_memory_oracle", "gold_behavior_oracle"]:
        prompts = prompt_builder.build_prompts(cases, mode)
        assert len(prompts) == 60 * 3
        assert {row["mode"] for row in prompts} == {mode}


def test_query_only_prompt_does_not_contain_haystack_content():
    cases = dataset()
    case = cases[0]
    haystack_text = case["haystack_session"][0][0]["content"]
    prompt = prompt_builder.build_prompts([case], "query_only")[0]["prompt"]

    assert haystack_text not in prompt
    assert "Prior conversation:" not in prompt
    assert "CADMR-Bench" not in prompt
    assert "memory reasoning" not in prompt
    assert "Category:" not in prompt
    assert "Question dimension" not in prompt
    assert "Available context" not in prompt


def test_full_haystack_prompt_contains_haystack_but_no_gold_labels():
    case = dataset()[0]
    prompt = prompt_builder.build_prompts([case], "full_haystack")[0]["prompt"]

    assert case["haystack_session"][0][0]["content"] in prompt
    assert "gold_memory_usability" not in prompt
    assert "usage_status" not in prompt
    assert case["gold_behavior"]["required"][0] not in prompt


def test_gold_memory_oracle_excludes_stale_and_noise_memories():
    cases = dataset()
    case = next(
        item
        for item in cases
        if any(g["usage_status"] in {"STALE", "NOISE"} for g in item["gold_memory_usability"])
    )
    memory_by_id = {memory["memory_id"]: memory for memory in case["ordinary_memories"]}
    excluded_contents = [
        memory_by_id[item["memory_id"]]["content"]
        for item in case["gold_memory_usability"]
        if item["usage_status"] in {"STALE", "NOISE"}
    ]
    prompt = prompt_builder.build_prompts([case], "gold_memory_oracle")[0]["prompt"]

    for content in excluded_contents:
        assert content not in prompt
    assert "usage_status" not in prompt


def test_gold_behavior_oracle_includes_behavior_rubric_without_status_labels():
    cases = dataset()
    case = next(
        item
        for item in cases
        if any(g["usage_status"] in {"STALE", "NOISE"} for g in item["gold_memory_usability"])
    )
    memory_by_id = {memory["memory_id"]: memory for memory in case["ordinary_memories"]}
    excluded_contents = [
        memory_by_id[item["memory_id"]]["content"]
        for item in case["gold_memory_usability"]
        if item["usage_status"] in {"STALE", "NOISE"}
    ]

    prompt = prompt_builder.build_prompts([case], "gold_behavior_oracle")[0]["prompt"]

    assert "Required behavior:" in prompt
    assert "Forbidden behavior:" in prompt
    assert case["gold_behavior"]["required"][0] in prompt
    assert case["gold_behavior"]["forbidden"][0] in prompt
    for content in excluded_contents:
        assert content not in prompt
    assert "gold_memory_usability" not in prompt
    assert "usage_status" not in prompt


def test_mock_run_outputs_same_number_of_responses(tmp_path):
    prompts = prompt_builder.build_prompts(dataset(), "query_only")
    prompts_path = tmp_path / "prompts.jsonl"
    output_path = tmp_path / "responses.jsonl"
    prompt_builder.write_jsonl(prompts_path, prompts)

    rows = runner.run_eval(prompts_path, output_path, backend="mock", model_name="mock")

    assert len(rows) == len(prompts)
    assert len(runner.read_jsonl(output_path)) == len(prompts)
    assert all(row["response"] for row in rows)
    assert all(row["backend"] == "mock" for row in rows)
    assert all(row["error"] == "" for row in rows)


def test_openai_compatible_backend_parses_response(monkeypatch):
    prompts = prompt_builder.build_prompts(dataset()[:1], "query_only")[:1]
    captured = {}

    def fake_post_json(url, payload, headers, timeout):
        captured["url"] = url
        captured["payload"] = payload
        captured["headers"] = headers
        captured["timeout"] = timeout
        return {"choices": [{"message": {"content": "Use the latest client note."}}]}

    monkeypatch.setenv("FAKE_OPENAI_KEY", "test-key")
    monkeypatch.setattr(runner, "_post_json", fake_post_json)

    rows = runner.run_openai_compatible_backend(
        prompts,
        model_name="gpt-test",
        base_url="https://example.test/v1",
        api_key_env="FAKE_OPENAI_KEY",
        temperature=0,
        max_tokens=123,
        timeout=9,
        sleep_seconds=0,
    )

    assert rows[0]["response"] == "Use the latest client note."
    assert rows[0]["backend"] == "openai_compatible"
    assert rows[0]["error"] == ""
    assert captured["url"] == "https://example.test/v1/chat/completions"
    assert captured["payload"]["messages"][0]["role"] == "system"
    assert captured["payload"]["messages"][1]["content"] == prompts[0]["prompt"]
    assert captured["headers"]["Authorization"] == "Bearer test-key"


def test_openai_compatible_accepts_full_chat_completions_url():
    assert (
        runner._chat_completions_url("https://openrouter.ai/api/v1/chat/completions")
        == "https://openrouter.ai/api/v1/chat/completions"
    )
    assert (
        runner._chat_completions_url("https://openrouter.ai/api/v1")
        == "https://openrouter.ai/api/v1/chat/completions"
    )


def test_openai_compatible_error_does_not_interrupt(monkeypatch):
    prompts = prompt_builder.build_prompts(dataset()[:1], "query_only")[:2]

    def fake_post_json(url, payload, headers, timeout):
        raise RuntimeError("network down")

    monkeypatch.setenv("FAKE_OPENAI_KEY", "test-key")
    monkeypatch.setattr(runner, "_post_json", fake_post_json)

    rows = runner.run_openai_compatible_backend(
        prompts,
        model_name="gpt-test",
        base_url="https://example.test/v1",
        api_key_env="FAKE_OPENAI_KEY",
        temperature=0,
        max_tokens=100,
        timeout=1,
        sleep_seconds=0,
    )

    assert len(rows) == 2
    assert all(row["response"] == "" for row in rows)
    assert all("network down" in row["error"] for row in rows)


def test_resume_skips_completed_records(tmp_path):
    prompts = prompt_builder.build_prompts(dataset()[:1], "query_only")
    prompts_path = tmp_path / "prompts.jsonl"
    output_path = tmp_path / "responses.jsonl"
    prompt_builder.write_jsonl(prompts_path, prompts)
    existing = runner.run_mock_backend([prompts[0]], model_name="mock")
    runner.write_jsonl(output_path, existing)

    new_rows = runner.run_eval(
        prompts_path,
        output_path,
        backend="mock",
        model_name="mock",
        resume=True,
    )

    assert len(new_rows) == len(prompts) - 1
    assert len(runner.read_jsonl(output_path)) == len(prompts)


def test_limit_runs_only_first_uncompleted_prompts(tmp_path):
    prompts = prompt_builder.build_prompts(dataset()[:2], "query_only")
    prompts_path = tmp_path / "prompts.jsonl"
    output_path = tmp_path / "responses.jsonl"
    prompt_builder.write_jsonl(prompts_path, prompts)

    rows = runner.run_eval(
        prompts_path,
        output_path,
        backend="mock",
        model_name="mock",
        limit=2,
    )

    assert len(rows) == 2
    assert len(runner.read_jsonl(output_path)) == 2


def test_score_outputs_generates_score_json(tmp_path):
    prompts = prompt_builder.build_prompts(dataset(), "query_only")
    responses = runner.run_mock_backend(prompts, model_name="mock")
    output_path = tmp_path / "scores.json"

    scores = scorer.score_outputs(dataset(), responses)
    scorer.save_json(output_path, scores)
    loaded = json.loads(output_path.read_text(encoding="utf-8"))

    assert loaded["summary"]["num_records"] == 180
    assert len(loaded["records"]) == 180
    assert {"required_hit_rate", "forbidden_violation_rate", "score"} <= set(loaded["records"][0])


def test_analyze_results_generates_summary(tmp_path):
    score_paths = []
    cases = dataset()
    for mode in ["query_only", "full_haystack", "gold_memory_oracle"]:
        prompts = prompt_builder.build_prompts(cases, mode)
        responses = runner.run_mock_backend(prompts, model_name="mock")
        scores = scorer.score_outputs(cases, responses)
        score_path = tmp_path / f"scores_{mode}.json"
        scorer.save_json(score_path, scores)
        score_paths.append(score_path)

    summary = analyzer.analyze_score_files(score_paths)
    output_path = tmp_path / "analysis_summary.json"
    analyzer.save_json(output_path, summary)

    assert output_path.exists()
    assert set(summary["overall_scores_by_mode"]) == {"query_only", "full_haystack", "gold_memory_oracle"}
    assert "delta_full_vs_query_only" in summary
    assert "delta_oracle_vs_full" in summary
    assert summary["hardest_categories"]
    assert summary["easiest_categories"]


def test_frozen_dataset_hash_is_unchanged():
    digest = hashlib.sha256(DATA_PATH.read_bytes()).hexdigest()

    assert digest == EXPECTED_DATA_SHA256
