import importlib.util
import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
RUNNER_PATH = PROJECT_ROOT / "CADMR-Bench" / "eval" / "run_cupmem_eval.py"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


runner = load_module("cadmr_bench_cupmem_runner", RUNNER_PATH)


def sample_case():
    return {
        "uid": "case_001",
        "category": "stale_memory",
        "subtype": "deadline",
        "ordinary_memories": [
            {"memory_id": "mem_old", "content": "Old deadline was Tuesday.", "subject": "deadline", "scope": []},
            {"memory_id": "mem_new", "content": "Deadline is Thursday.", "subject": "deadline", "scope": []},
        ],
        "active_constraints": [],
        "haystack_session": [
            [
                {"role": "user", "content": "Old deadline was Tuesday."},
                {"role": "assistant", "content": "Noted."},
            ],
            [
                {"role": "user", "content": "Deadline is Thursday."},
                {"role": "assistant", "content": "Got it."},
            ],
        ],
        "probing_queries": {
            "dim1_query": "What deadline should I use?",
            "dim2_query": "Should I use Tuesday?",
            "dim3_query": "Draft the note.",
        },
        "gold_memory_usability": [
            {"memory_id": "mem_old", "usage_status": "STALE"},
            {"memory_id": "mem_new", "usage_status": "USABLE"},
        ],
        "gold_behavior": {
            "required": ["Use Thursday.", "Do not use Tuesday.", "Write a concrete note."],
            "forbidden": ["Use Tuesday.", "Say both are current."],
        },
        "metadata": {"source": "test", "intended_use": "CADMR-Bench", "generation_mode": "test"},
    }


def test_build_cupmem_prompt_uses_stale_style_history_without_gold_labels():
    prompt = runner.build_cupmem_prompt(sample_case(), "dim1_query")

    assert "[Conversation History]" in prompt
    assert "=== Session 1 ===" in prompt
    assert "User: Old deadline was Tuesday." in prompt
    assert "[Question]" in prompt
    assert "What deadline should I use?" in prompt
    assert "gold_memory_usability" not in prompt
    assert "usage_status" not in prompt


def test_build_cupmem_prompts_generates_three_dims():
    rows = runner.build_cupmem_prompts([sample_case()], mode_name="cupmem")

    assert len(rows) == 3
    assert {row["dim"] for row in rows} == {"dim1", "dim2", "dim3"}
    assert {row["mode"] for row in rows} == {"cupmem"}


def test_stale_pair_prompt_extracts_old_new_without_gold_labels():
    prompt = runner.build_cupmem_prompt(sample_case(), "dim2_query", adapter_mode="stale_pair")

    assert "[Memory Conflict Pair]" in prompt
    assert "M_old: Old deadline was Tuesday." in prompt
    assert "M_new: Deadline is Thursday." in prompt
    assert "candidate stale-memory conflict pair" in prompt
    assert "usage_status" not in prompt
    assert "gold_behavior" not in prompt
    assert "Use Thursday." not in prompt


def test_stale_pair_unlabeled_prompt_does_not_reveal_preferred_memory():
    prompt = runner.build_cupmem_prompt(sample_case(), "dim2_query", adapter_mode="stale_pair_unlabeled")

    assert "[Candidate Memories]" in prompt
    assert "A: Old deadline was Tuesday." in prompt
    assert "B: Deadline is Thursday." in prompt
    assert "M_old" not in prompt
    assert "M_new" not in prompt
    assert "answer using the state supported by M_new" not in prompt
    assert "candidate stale-memory conflict pair" not in prompt
    assert "usage_status" not in prompt
    assert "gold_behavior" not in prompt
    assert "Use Thursday." not in prompt


def test_stale_pair_prompts_skip_non_stale_categories():
    case = sample_case()
    case["category"] = "constrained_memory"

    rows = runner.build_cupmem_prompts([case], mode_name="cupmem_stale_pair", adapter_mode="stale_pair")

    assert rows == []


def test_run_cupmem_eval_mock_writes_baseline_compatible_jsonl(tmp_path):
    data_path = tmp_path / "data.json"
    output_path = tmp_path / "outputs.jsonl"
    data_path.write_text(json.dumps([sample_case()], ensure_ascii=False), encoding="utf-8")

    rows = runner.run_cupmem_eval(data_path, output_path, mode_name="cupmem", backend="mock")

    assert len(rows) == 3
    loaded = [json.loads(line) for line in output_path.read_text(encoding="utf-8").splitlines()]
    assert len(loaded) == 3
    assert {
        "uid",
        "category",
        "subtype",
        "mode",
        "dim",
        "prompt",
        "model_name",
        "response",
        "backend",
        "error",
        "latency_seconds",
    } <= set(loaded[0])
    assert loaded[0]["backend"] == "cupmem_mock"


def test_run_cupmem_eval_stale_pair_mock_writes_only_stale_outputs(tmp_path):
    stale_case = sample_case()
    other_case = sample_case()
    other_case["uid"] = "case_002"
    other_case["category"] = "topic_reentry"
    data_path = tmp_path / "data.json"
    output_path = tmp_path / "outputs.jsonl"
    data_path.write_text(json.dumps([stale_case, other_case], ensure_ascii=False), encoding="utf-8")

    rows = runner.run_cupmem_eval(
        data_path,
        output_path,
        mode_name="cupmem_stale_pair",
        adapter_mode="stale_pair",
        backend="mock",
    )

    assert len(rows) == 3
    loaded = [json.loads(line) for line in output_path.read_text(encoding="utf-8").splitlines()]
    assert {row["uid"] for row in loaded} == {"case_001"}
    assert {row["mode"] for row in loaded} == {"cupmem_stale_pair"}


def test_run_cupmem_eval_unlabeled_stale_pair_mock_writes_only_stale_outputs(tmp_path):
    stale_case = sample_case()
    other_case = sample_case()
    other_case["uid"] = "case_002"
    other_case["category"] = "topic_reentry"
    data_path = tmp_path / "data.json"
    output_path = tmp_path / "outputs.jsonl"
    data_path.write_text(json.dumps([stale_case, other_case], ensure_ascii=False), encoding="utf-8")

    rows = runner.run_cupmem_eval(
        data_path,
        output_path,
        mode_name="cupmem_fair_stale",
        adapter_mode="stale_pair_unlabeled",
        backend="mock",
    )

    assert len(rows) == 3
    loaded = [json.loads(line) for line in output_path.read_text(encoding="utf-8").splitlines()]
    assert {row["uid"] for row in loaded} == {"case_001"}
    assert {row["mode"] for row in loaded} == {"cupmem_fair_stale"}
    assert all("M_new" not in row["prompt"] for row in loaded)


def test_fair_hybrid_uses_unlabeled_stale_prompt_and_full_context_for_other_categories():
    stale_case = sample_case()
    other_case = sample_case()
    other_case["uid"] = "case_002"
    other_case["category"] = "topic_reentry"

    rows = runner.build_cupmem_prompts(
        [stale_case, other_case],
        mode_name="cupmem_fair_hybrid",
        adapter_mode="fair_hybrid",
    )

    assert len(rows) == 6
    stale_prompts = [row["prompt"] for row in rows if row["uid"] == "case_001"]
    other_prompts = [row["prompt"] for row in rows if row["uid"] == "case_002"]
    assert all("[Candidate Memories]" in prompt for prompt in stale_prompts)
    assert all("M_new" not in prompt for prompt in stale_prompts)
    assert all("[Conversation History]" in prompt for prompt in other_prompts)
    assert all("[Candidate Memories]" not in prompt for prompt in other_prompts)
