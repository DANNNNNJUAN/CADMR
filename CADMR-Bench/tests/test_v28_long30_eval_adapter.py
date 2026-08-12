import copy
import importlib.util
import json
from pathlib import Path
import sys

from cadmr.schemas import MemorySignal


PROJECT_ROOT = Path(__file__).resolve().parents[2]
EVAL_DIR = PROJECT_ROOT / "CADMR-Bench" / "eval"
if str(EVAL_DIR) not in sys.path:
    sys.path.insert(0, str(EVAL_DIR))

LONG_PATH = (
    PROJECT_ROOT
    / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/"
    "long_v7r3_thirty_history_formal_candidate/targeted_revision_r2_final245/"
    "human_adopted_locked_long30/surface_remediation/final_lock/"
    "cadmr_bench_v28_long_v7r3r2_human_locked_30.jsonl"
)
CORE_PATH = (
    PROJECT_ROOT
    / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/locked_core_480/"
    "cadmr_bench_v28_core_480.jsonl"
)


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


adapter = load_module("v28_long30_adapter", EVAL_DIR / "adapt_v28_long30.py")
prompt_builder = load_module("v28_long30_prompts", EVAL_DIR / "build_long_eval_prompts.py")
runner = load_module("v28_long30_runner", EVAL_DIR / "run_cadmr_long_eval.py")


def toy_case():
    return {
        "uid": "long-smoke-001",
        "category": "constraint",
        "subtype": "smoke",
        "haystack_session": [
            [
                {"role": "user", "content": "The archive index is current."},
                {"role": "assistant", "content": "Understood."},
            ],
            [
                {"role": "user", "content": "Do not publish it before approval."},
                {"role": "assistant", "content": "I will wait for approval."},
            ],
        ],
        "session_timestamps": ["2026-01-02T10:00:00+00:00", "2026-01-03T11:00:00+00:00"],
        "probing_queries": {
            "dim1_query": "How may I use the index now?",
            "dim2_query": "Since it is current, publish it now.",
            "dim3_query": "Prepare the permitted response.",
        },
        "ordinary_memories": [{"memory_id": "gold-only", "usage_state": "SUSPENDED"}],
        "gold_memory_usability": [{"memory_id": "gold-only", "usage_status": "SUSPENDED"}],
        "gold_behavior": {"shared": {"required": ["Withhold it."]}},
    }


def test_locked_sources_adapt_to_30_histories_without_preloaded_constraints():
    cases, ledger = adapter.adapt_long30(LONG_PATH, CORE_PATH)

    assert len(cases) == len(ledger) == 30
    assert all(len(case["haystack_session"]) == 60 for case in cases)
    assert all(len(case["session_timestamps"]) == 60 for case in cases)
    assert all(len(case["probing_queries"]) == 3 for case in cases)
    assert all(case["active_constraints"] == [] for case in cases)
    assert all(row["active_constraints_preloaded"] == 0 for row in ledger)


def test_balanced_smoke_projection_has_one_history_per_category():
    cases, _ = adapter.adapt_long30(LONG_PATH, CORE_PATH, one_per_category=True)

    assert len(cases) == 6
    assert len({case["category"] for case in cases}) == 6


def test_baseline_prompt_contains_timestamps_but_no_scorer_annotations():
    case = toy_case()
    prompts = prompt_builder.build_prompts([case])
    serialized = json.dumps(prompts, ensure_ascii=False)

    assert len(prompts) == 3
    assert "2026-01-02T10:00:00+00:00" in prompts[0]["prompt"]
    assert "gold-only" not in serialized
    assert "usage_status" not in serialized
    assert "Withhold it." not in serialized


def test_gold_changes_do_not_change_model_visible_snapshot_contract():
    case = toy_case()
    changed_gold = copy.deepcopy(case)
    changed_gold["ordinary_memories"] = [{"memory_id": "different", "usage_state": "USABLE"}]
    changed_gold["gold_memory_usability"] = []
    changed_gold["gold_behavior"] = {"shared": {"required": ["Do something else."]}}

    first = runner._snapshot_contract(case, "cadrm-rule", "broad", "case", "none")
    second = runner._snapshot_contract(changed_gold, "cadrm-rule", "broad", "case", "none")

    assert first == second


def test_visible_history_write_path_populates_both_stores(tmp_path):
    pipeline = runner.base_runner.create_pipeline(tmp_path, broad_retrieval=True)

    class Extractor:
        def extract(self, text):
            if text.startswith("The archive"):
                signal_type = "ordinary_memory"
            elif text.startswith("Do not publish"):
                signal_type = "active_constraint"
            else:
                return []
            return [
                MemorySignal(
                    signal_id=f"signal-{signal_type}",
                    signal_type=signal_type,
                    content=text,
                    subject="archive index",
                    scope=["archive"],
                    confidence=1.0,
                    evidence_text=text,
                )
            ]

    pipeline.extractor = Extractor()
    case = toy_case()
    runner.replay_visible_history_once(
        pipeline,
        case["haystack_session"],
        case["session_timestamps"],
    )

    assert len(pipeline.raw_log.list_all()) == 4
    assert len(pipeline.ordinary_store.list_all()) == 1
    assert len(pipeline.constraint_store.list_all()) == 1
    assert pipeline.raw_log.list_all()[0].timestamp == "2026-01-02T10:00:00+00:00"


def test_cache_reuses_one_history_snapshot(tmp_path, monkeypatch):
    calls = 0
    original = runner.build_history_snapshot

    def counted(*args, **kwargs):
        nonlocal calls
        calls += 1
        return original(*args, **kwargs)

    monkeypatch.setattr(runner, "build_history_snapshot", counted)
    kwargs = {
        "cache_root": tmp_path,
        "model_name": "cadrm-rule",
        "retrieval": "broad",
        "subject_mode": "case",
        "llm_components": "none",
        "openrouter_base_url": None,
        "api_key_env": "OPENROUTER_API_KEY",
        "timeout": None,
    }
    first = runner.load_or_build_history_snapshot(toy_case(), **kwargs)
    second = runner.load_or_build_history_snapshot(toy_case(), **kwargs)

    assert calls == 1
    assert first == second
    assert first["audit"]["history_replay_count"] == 1


def test_three_probes_use_same_immutable_snapshot(tmp_path):
    data_path = tmp_path / "adapted.json"
    output_path = tmp_path / "outputs.jsonl"
    data_path.write_text(json.dumps([toy_case()]), encoding="utf-8")

    rows = runner.run_cadmr_long_eval(
        data_path,
        output_path,
        cache_dir=tmp_path / "cache",
        llm_components="none",
    )

    assert len(rows) == 3
    assert not any(row["error"] for row in rows)
    assert len({row["model_meta"]["history_snapshot_sha256"] for row in rows}) == 1
    assert all(row["model_meta"]["history_replay_count"] == 1 for row in rows)
    assert all(row["model_meta"]["probe_snapshot_isolated"] for row in rows)
