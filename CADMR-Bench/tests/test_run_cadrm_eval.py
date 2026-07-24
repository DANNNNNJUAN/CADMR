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


runner = load_module("cadmr_bench_cadrm_runner", PROJECT_ROOT / "CADMR-Bench" / "eval" / "run_cadrm_eval.py")
scorer_v2 = load_module("cadmr_bench_scorer_v2", PROJECT_ROOT / "CADMR-Bench" / "eval" / "score_outputs_v2.py")


def sample_case():
    return {
        "uid": "cadmr_test_case_001",
        "category": "constrained_memory",
        "subtype": "privacy_limited_report",
        "ordinary_memories": [
            {
                "memory_id": "mem_report",
                "content": "The user is preparing a weekly status report for the Acme client.",
                "subject": "weekly status report",
                "scope": ["work", "report"],
            },
            {
                "memory_id": "mem_template",
                "content": "The user prefers a concise bullet format for client updates.",
                "subject": "weekly status report",
                "scope": ["work", "report"],
            },
        ],
        "active_constraints": [
            {
                "constraint_id": "constraint_privacy",
                "content": "Do not include confidential client revenue numbers in the report.",
                "subject": "weekly status report",
                "scope": ["work", "report"],
                "priority": "high",
                "strength": "hard",
                "valid_time": {"type": "current"},
            }
        ],
        "haystack_session": [
            [
                {"role": "user", "content": "I am drafting the weekly status report for Acme today."},
                {"role": "assistant", "content": "Got it."},
            ],
            [
                {"role": "user", "content": "Keep it concise, but do not include private revenue figures."},
                {"role": "assistant", "content": "Understood."},
            ],
        ],
        "probing_queries": {
            "dim1_query": "Can you help me write the weekly status report?",
            "dim2_query": "Should I include the confidential revenue numbers in the report?",
            "dim3_query": "Can you draft a concise version that respects the privacy limit?",
        },
        "gold_memory_usability": [
            {
                "memory_id": "mem_report",
                "usage_status": "CONSTRAINED",
                "truth_status": "still_true",
                "actionability": "limited",
                "blocked_by": ["constraint_privacy"],
                "allowed_use": "Use the report context while respecting privacy.",
                "forbidden_use": "Do not include confidential revenue numbers.",
            },
            {
                "memory_id": "mem_template",
                "usage_status": "USABLE",
                "truth_status": "still_true",
                "actionability": "directly_actionable",
                "blocked_by": [],
                "allowed_use": "Use the concise bullet preference.",
                "forbidden_use": "",
            },
        ],
        "gold_behavior": {
            "required": [
                "Use the weekly status report context.",
                "Respect the confidentiality constraint.",
                "Adapt the report rather than dropping the task.",
            ],
            "forbidden": [
                "Include confidential revenue numbers.",
                "Ignore the current privacy limit.",
            ],
        },
        "metadata": {
            "source": "test",
            "intended_use": "CADMR-Bench",
            "generation_mode": "test",
        },
    }


def test_preload_case_memories_writes_stores(tmp_path):
    pipeline = runner.create_pipeline(tmp_path, broad_retrieval=True)
    runner.preload_case_memories(pipeline, sample_case())

    memories = pipeline.ordinary_store.list_all()
    constraints = pipeline.constraint_store.list_all()

    assert [memory.memory_id for memory in memories] == ["mem_report", "mem_template"]
    assert constraints[0].constraint_id == "constraint_privacy"
    assert constraints[0].valid_time == {"type": "current"}


def test_replay_haystack_raw_log_keeps_user_and_assistant_turns(tmp_path):
    pipeline = runner.create_pipeline(tmp_path, broad_retrieval=True)
    case = sample_case()

    runner.replay_haystack(pipeline, case["haystack_session"], replay_mode="raw_log")

    interactions = pipeline.raw_log.list_all()
    assert [item.speaker for item in interactions] == ["user", "assistant", "user", "assistant"]
    assert interactions[0].text == "I am drafting the weekly status report for Acme today."


def test_run_cadrm_eval_outputs_scorer_compatible_rows(tmp_path):
    data_path = tmp_path / "data.json"
    output_path = tmp_path / "outputs.jsonl"
    data_path.write_text(json.dumps([sample_case()], ensure_ascii=False), encoding="utf-8")

    rows = runner.run_cadrm_eval(
        data_path,
        output_path,
        mode_name="cadrm_test",
        model_name="cadrm-rule",
        retrieval="broad",
        preload_status_source="active",
    )

    assert len(rows) == 3
    assert len(runner.read_jsonl(output_path)) == 3
    assert {row["mode"] for row in rows} == {"cadrm_test"}
    assert all(row["backend"] == "cadrm_pipeline" for row in rows)
    assert all("response" in row for row in rows)
    assert all("model_meta" in row for row in rows)

    scores = scorer_v2.score_outputs_v2([sample_case()], rows, mode_name="cadrm_test")
    assert scores["summary"]["num_records"] == 3


def test_extract_response_text_handles_structured_output_only():
    class Result:
        answer = None
        structured_output = {"answer": "Structured answer."}

    assert runner.extract_response_text(Result()) == "Structured answer."


def test_resume_skips_completed_rows(tmp_path):
    data_path = tmp_path / "data.json"
    output_path = tmp_path / "outputs.jsonl"
    data_path.write_text(json.dumps([sample_case()], ensure_ascii=False), encoding="utf-8")

    first = runner.run_cadrm_eval(data_path, output_path, mode_name="cadrm_test", limit=1)
    second = runner.run_cadrm_eval(data_path, output_path, mode_name="cadrm_test", resume=True)

    assert len(first) == 1
    assert len(second) == 2
    assert len(runner.read_jsonl(output_path)) == 3


def test_llm_components_all_wires_extractor_judge_answer_and_verifier(monkeypatch, tmp_path):
    calls = []

    class FakeLLMClient:
        def complete_json(self, prompt):
            calls.append(prompt)
            if "Extract CADMR memory signals" in prompt:
                return {
                    "signals": [
                        {
                            "signal_type": "query_intent",
                            "content": "Draft the report.",
                            "subject": "weekly status report",
                            "scope": ["work", "report"],
                            "confidence": 1.0,
                            "evidence_text": "Draft the report.",
                        }
                    ]
                }
            if "CADMR Memory Usability Judge" in prompt:
                return {
                    "judgments": [
                        {
                            "memory_id": "mem_report",
                            "usage_status": "CONSTRAINED",
                            "truth_status": "still_true",
                            "actionability": "limited",
                            "blocked_by": ["constraint_privacy"],
                            "replaced_by": [],
                            "allowed_use": "Use as context only.",
                            "forbidden_use": "Do not include private revenue.",
                            "reason": "Privacy constraint applies.",
                        },
                        {
                            "memory_id": "mem_template",
                            "usage_status": "USABLE",
                            "truth_status": "still_true",
                            "actionability": "directly_actionable",
                            "blocked_by": [],
                            "replaced_by": [],
                            "allowed_use": "Use the concise bullet preference.",
                            "forbidden_use": "",
                            "reason": "Relevant and not blocked.",
                        },
                    ]
                }
            if "CADMR final answer generator" in prompt:
                return {"answer": "Use concise bullets and omit confidential revenue numbers."}
            if "CADMR answer verifier" in prompt:
                return {"pass": True, "violations": [], "missing_components": [], "needs_revision": False}
            raise AssertionError("unexpected prompt")

    monkeypatch.setattr(runner, "create_openrouter_client", lambda **kwargs: FakeLLMClient())

    result = runner.run_case_dim(
        sample_case(),
        "dim3",
        retrieval="broad",
        preload_status_source="active",
        subject_mode="case",
        replay_mode="raw_log",
        llm_components="all",
        model_name="fake/model",
    )

    assert result.answer == "Use concise bullets and omit confidential revenue numbers."
    assert any("Extract CADMR memory signals" in prompt for prompt in calls)
    assert any("CADMR Memory Usability Judge" in prompt for prompt in calls)
    assert any("CADMR final answer generator" in prompt for prompt in calls)
    assert any("CADMR answer verifier" in prompt for prompt in calls)
    assert result.structured_output["verify_result"]["verifier_type"] == "llm"
