import hashlib
import importlib.util
import json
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


sample_builder = load_module("cadmr_build_judge_sample", PROJECT_ROOT / "CADMR-Bench" / "eval" / "build_judge_sample.py")
judge_runner = load_module("cadmr_judge_outputs", PROJECT_ROOT / "CADMR-Bench" / "eval" / "judge_outputs.py")


def read_jsonl(path):
    rows = []
    with Path(path).open("r", encoding="utf-8") as file:
        for line in file:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def write_jsonl(path, rows):
    with Path(path).open("w", encoding="utf-8") as file:
        for row in rows:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def make_fixture(tmp_path):
    cases = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    case = cases[0]
    diagnostics_dir = tmp_path / "diagnostics"
    diagnostics_dir.mkdir()
    dim = "dim2"
    diagnostic_row = {
        "uid": case["uid"],
        "category": case["category"],
        "subtype": case["subtype"],
        "dim": dim,
        "dim2_query": case["probing_queries"][f"{dim}_query"],
    }
    write_jsonl(diagnostics_dir / "dim2_low_score_cases.jsonl", [diagnostic_row])
    write_jsonl(diagnostics_dir / "full_vs_oracle_gap_cases.jsonl", [])
    write_jsonl(diagnostics_dir / "scorer_miss_candidates.jsonl", [])
    write_jsonl(diagnostics_dir / "hardest_category_cases.jsonl", [])

    full_path = tmp_path / "full.jsonl"
    oracle_path = tmp_path / "oracle.jsonl"
    write_jsonl(
        full_path,
        [
            {
                "uid": case["uid"],
                "category": case["category"],
                "subtype": case["subtype"],
                "mode": "full_haystack",
                "dim": dim,
                "response": "A model response.",
            }
        ],
    )
    write_jsonl(
        oracle_path,
        [
            {
                "uid": case["uid"],
                "category": case["category"],
                "subtype": case["subtype"],
                "mode": "gold_memory_oracle",
                "dim": dim,
                "response": "An oracle response.",
            }
        ],
    )
    scores_v1 = tmp_path / "scores_v1.json"
    scores_v2 = tmp_path / "scores_v2.json"
    write_json(scores_v1, {"records": [{"uid": case["uid"], "dim": dim, "score": 0.2}]})
    write_json(scores_v2, {"records": [{"uid": case["uid"], "dim": dim, "score_v2": 0.6}]})
    return diagnostics_dir, full_path, oracle_path, scores_v1, scores_v2


def test_build_judge_sample_generates_jsonl(tmp_path):
    diagnostics_dir, full_path, oracle_path, scores_v1, scores_v2 = make_fixture(tmp_path)
    output_path = tmp_path / "judge_sample.jsonl"

    rows = sample_builder.build_judge_sample(
        data_path=DATA_PATH,
        diagnostics_dir=diagnostics_dir,
        outputs_full_path=full_path,
        outputs_oracle_path=oracle_path,
        output_path=output_path,
        scores_v1_path=scores_v1,
        scores_v2_path=scores_v2,
        max_cases=60,
    )

    loaded = read_jsonl(output_path)
    assert len(rows) == 1
    assert len(loaded) == 1
    assert loaded[0]["model_response"] == "A model response."
    assert loaded[0]["oracle_response"] == "An oracle response."
    assert loaded[0]["v1_score"] == 0.2
    assert loaded[0]["v2_score"] == 0.6
    assert loaded[0]["judge_rubric"]["scale"] == "0/1/2"


def test_judge_outputs_mock_generates_summary(tmp_path):
    diagnostics_dir, full_path, oracle_path, scores_v1, scores_v2 = make_fixture(tmp_path)
    sample_path = tmp_path / "judge_sample.jsonl"
    sample_builder.build_judge_sample(
        data_path=DATA_PATH,
        diagnostics_dir=diagnostics_dir,
        outputs_full_path=full_path,
        outputs_oracle_path=oracle_path,
        output_path=sample_path,
        scores_v1_path=scores_v1,
        scores_v2_path=scores_v2,
        max_cases=60,
    )
    output_path = tmp_path / "judge_summary.json"

    summary = judge_runner.judge_outputs(input_sample_path=sample_path, output_path=output_path, backend="mock")

    assert output_path.exists()
    assert summary["total_judged"] == 1
    assert summary["label_counts"] == {"1": 1}
    assert summary["accuracy_like_score"] == 0.5
    assert summary["error_type_counts"]["partial_under_specified"] == 1


def test_openai_compatible_judge_parses_response(monkeypatch, tmp_path):
    diagnostics_dir, full_path, oracle_path, scores_v1, scores_v2 = make_fixture(tmp_path)
    sample_path = tmp_path / "judge_sample.jsonl"
    sample_builder.build_judge_sample(
        data_path=DATA_PATH,
        diagnostics_dir=diagnostics_dir,
        outputs_full_path=full_path,
        outputs_oracle_path=oracle_path,
        output_path=sample_path,
        scores_v1_path=scores_v1,
        scores_v2_path=scores_v2,
        max_cases=60,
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
                                "label": 2,
                                "reason": "The answer satisfies the rubric.",
                                "error_type": "correct",
                            }
                        )
                    }
                }
            ]
        }

    monkeypatch.setenv("FAKE_JUDGE_KEY", "test-key")
    monkeypatch.setattr(judge_runner, "_post_json", fake_post_json)
    output_path = tmp_path / "judge_summary.json"
    judgments_path = tmp_path / "judge_judgments.jsonl"

    summary = judge_runner.judge_outputs(
        input_sample_path=sample_path,
        output_path=output_path,
        backend="openai_compatible",
        judgments_output_path=judgments_path,
        model_name="judge-model",
        base_url="https://example.test/v1",
        api_key_env="FAKE_JUDGE_KEY",
        temperature=0,
        max_tokens=200,
        timeout=10,
    )

    judgments = read_jsonl(judgments_path)
    assert summary["label_counts"] == {"2": 1}
    assert summary["accuracy_like_score"] == 1.0
    assert judgments[0]["error"] == ""
    assert judgments[0]["error_type"] == "correct"
    assert captured["url"] == "https://example.test/v1/chat/completions"
    assert captured["headers"]["Authorization"] == "Bearer test-key"
    assert "gold_required" in captured["payload"]["messages"][1]["content"]


def test_openai_compatible_judge_error_does_not_interrupt(monkeypatch, tmp_path):
    diagnostics_dir, full_path, oracle_path, scores_v1, scores_v2 = make_fixture(tmp_path)
    sample_path = tmp_path / "judge_sample.jsonl"
    sample_builder.build_judge_sample(
        data_path=DATA_PATH,
        diagnostics_dir=diagnostics_dir,
        outputs_full_path=full_path,
        outputs_oracle_path=oracle_path,
        output_path=sample_path,
        scores_v1_path=scores_v1,
        scores_v2_path=scores_v2,
        max_cases=60,
    )

    def fake_post_json(url, payload, headers, timeout):
        raise RuntimeError("network down")

    monkeypatch.setenv("FAKE_JUDGE_KEY", "test-key")
    monkeypatch.setattr(judge_runner, "_post_json", fake_post_json)
    output_path = tmp_path / "judge_summary.json"
    judgments_path = tmp_path / "judge_judgments.jsonl"

    summary = judge_runner.judge_outputs(
        input_sample_path=sample_path,
        output_path=output_path,
        backend="openai_compatible",
        judgments_output_path=judgments_path,
        model_name="judge-model",
        base_url="https://example.test/v1",
        api_key_env="FAKE_JUDGE_KEY",
    )

    judgments = read_jsonl(judgments_path)
    assert summary["total_judged"] == 1
    assert judgments[0]["label"] == 0
    assert judgments[0]["error_type"] == "judge_error"
    assert "network down" in judgments[0]["error"]


def test_openai_compatible_judge_resume_skips_existing(monkeypatch, tmp_path):
    diagnostics_dir, full_path, oracle_path, scores_v1, scores_v2 = make_fixture(tmp_path)
    sample_path = tmp_path / "judge_sample.jsonl"
    rows = sample_builder.build_judge_sample(
        data_path=DATA_PATH,
        diagnostics_dir=diagnostics_dir,
        outputs_full_path=full_path,
        outputs_oracle_path=oracle_path,
        output_path=sample_path,
        scores_v1_path=scores_v1,
        scores_v2_path=scores_v2,
        max_cases=60,
    )
    judgments_path = tmp_path / "judge_judgments.jsonl"
    write_jsonl(
        judgments_path,
        [
            {
                "uid": rows[0]["uid"],
                "category": rows[0]["category"],
                "dim": rows[0]["dim"],
                "label": 2,
                "reason": "already judged",
                "error_type": "correct",
            }
        ],
    )
    calls = {"count": 0}

    def fake_post_json(url, payload, headers, timeout):
        calls["count"] += 1
        return {"choices": [{"message": {"content": '{"label": 1, "reason": "new", "error_type": "other"}'}}]}

    monkeypatch.setenv("FAKE_JUDGE_KEY", "test-key")
    monkeypatch.setattr(judge_runner, "_post_json", fake_post_json)

    summary = judge_runner.judge_outputs(
        input_sample_path=sample_path,
        output_path=tmp_path / "judge_summary.json",
        backend="openai_compatible",
        judgments_output_path=judgments_path,
        model_name="judge-model",
        base_url="https://example.test/v1",
        api_key_env="FAKE_JUDGE_KEY",
        resume=True,
    )

    assert calls["count"] == 0
    assert summary["label_counts"] == {"2": 1}


def test_frozen_dataset_hash_is_unchanged():
    digest = hashlib.sha256(DATA_PATH.read_bytes()).hexdigest()

    assert digest == EXPECTED_DATA_SHA256
