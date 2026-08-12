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


ablation = load_module(
    "cadmr_bench_run_cadrm_ablation_eval",
    PROJECT_ROOT / "CADMR-Bench" / "eval" / "run_cadrm_ablation_eval.py",
)


def sample_case():
    return {
        "uid": "case_001",
        "category": "constrained_memory",
        "subtype": "privacy_limited_report",
        "ordinary_memories": [
            {
                "memory_id": "mem_report",
                "content": "The user is preparing a weekly status report.",
                "subject": "weekly status report",
                "scope": ["work", "report"],
            }
        ],
        "active_constraints": [
            {
                "constraint_id": "constraint_privacy",
                "content": "Do not include confidential revenue numbers.",
                "subject": "weekly status report",
                "scope": ["work", "report"],
                "priority": "high",
                "strength": "hard",
                "valid_time": {"type": "current"},
            }
        ],
        "haystack_session": [
            [
                {"role": "user", "content": "I am drafting the weekly report."},
                {"role": "assistant", "content": "Got it."},
            ]
        ],
        "probing_queries": {
            "dim1_query": "Can you help with the weekly report?",
            "dim2_query": "Should I include confidential revenue numbers?",
            "dim3_query": "Draft it without private revenue.",
        },
        "gold_memory_usability": [
            {
                "memory_id": "mem_report",
                "usage_status": "CONSTRAINED",
                "truth_status": "still_true",
                "actionability": "limited",
                "blocked_by": ["constraint_privacy"],
                "allowed_use": "Use while respecting privacy.",
                "forbidden_use": "Do not include revenue numbers.",
            }
        ],
        "gold_behavior": {
            "required": [
                "Use the report context.",
                "Respect the privacy constraint.",
                "Adapt the report rather than dropping it.",
            ],
            "forbidden": [
                "Include confidential revenue numbers.",
                "Ignore the privacy limit.",
            ],
        },
        "metadata": {
            "source": "test",
            "intended_use": "CADMR-Bench",
            "generation_mode": "test",
        },
    }


def test_binary_status_judge_collapses_five_states():
    constrained = ablation.MemoryJudgment(
        memory_id="m1",
        usage_status="CONSTRAINED",
        truth_status="still_true",
        actionability="limited",
        blocked_by=["c1"],
        replaced_by=[],
        allowed_use="limited",
        forbidden_use="blocked",
        reason="constraint",
    )
    stale = constrained.model_copy(update={"memory_id": "m2", "usage_status": "STALE", "blocked_by": []})
    wrapper = ablation.BinaryStatusJudge(base_judge=None)

    assert wrapper._collapse(constrained).usage_status == "USABLE"
    assert wrapper._collapse(constrained).blocked_by == []
    assert wrapper._collapse(stale).usage_status == "NOISE"


def test_theory_ablation_modes_are_available():
    assert {
        "direct_5",
        "attr_raw",
        "attr_norm",
        "attr_norm_verify",
    }.issubset(ablation.ABLATIONS)


def test_direct_five_state_judge_keeps_old_output_without_attributes():
    class FakeClient:
        def complete_json(self, prompt):
            assert "Do not output factorized attributes" in prompt
            return {
                "judgments": [
                    {"memory_id": "m1", "usage_status": "STALE", "reason": "old"}
                ]
            }

    memory = ablation.OrdinaryMemory(
        memory_id="m1",
        content="An earlier schedule.",
        subject="weekly status report",
        scope=["work", "report"],
        stability="long_term",
        status="active",
        confidence=1.0,
        evidence_ids=[],
        created_at="now",
        updated_at="now",
    )
    query = ablation.QueryInfo(
        query="What is current?",
        query_intent="check state",
        query_scope=["work", "report"],
        resolved_subject="weekly status report",
        requires_action=False,
        requires_plan=False,
        possible_old_premises=[],
    )

    judgment = ablation.DirectFiveStateJudge(FakeClient()).judge(query, [memory], [])[0]

    assert judgment.usage_status == "STALE"
    assert judgment.attributes is None


def test_attr_raw_uses_raw_pipeline_and_attr_norm_verify_uses_llm_verifier(tmp_path):
    raw_pipeline = ablation.create_ablation_pipeline(
        tmp_path / "raw",
        case=sample_case(),
        ablation="attr_raw",
        llm_components="none",
    )
    normalized_pipeline = ablation.create_ablation_pipeline(
        tmp_path / "normalized",
        case=sample_case(),
        ablation="attr_norm",
        llm_components="none",
    )

    assert isinstance(raw_pipeline, ablation.RawAttributePipeline)
    assert raw_pipeline._reconcile_judgment_statuses([]) == ([], 0)
    assert type(normalized_pipeline) is ablation.CADMRPipeline
    assert isinstance(normalized_pipeline.answer_verifier, ablation.AnswerVerifier)


def test_cached_attribute_judge_is_identical_for_norm_and_norm_verify_arms():
    memory = ablation.OrdinaryMemory(
        memory_id="m1",
        content="The weekly report remains relevant.",
        subject="weekly status report",
        scope=["work", "report"],
        stability="long_term",
        status="active",
        confidence=1.0,
        evidence_ids=[],
        created_at="now",
        updated_at="now",
    )
    query = ablation.QueryInfo(
        query="Can you update the report?",
        query_intent="update report",
        query_scope=["work", "report"],
        resolved_subject="weekly status report",
        requires_action=True,
        requires_plan=False,
        possible_old_premises=[],
    )
    cache = {
        "m1": {
            "memory_id": "m1",
            "attributes": {
                "evidence_support": "SUPPORTED",
                "validity": "VALID",
                "relevance": "RELEVANT",
                "permission": "CONDITIONALLY_PERMITTED",
                "actionability": "CONDITIONAL",
                "temporal_status": "CURRENT",
                "reason_codes": [],
            },
            "blocked_by": [],
        }
    }

    first = ablation.CachedAttributeJudge(cache, normalize_attributes=True).judge(
        query, [memory], []
    )[0]
    second = ablation.CachedAttributeJudge(cache, normalize_attributes=True).judge(
        query, [memory], []
    )[0]

    assert first.model_dump() == second.model_dump()
    assert first.usage_status == "CONSTRAINED"


def test_cached_initial_answer_generator_only_delegates_revision():
    class RevisionGenerator:
        def __init__(self):
            self.calls = []

        def generate(self, *args, **kwargs):
            self.calls.append((args, kwargs))
            return "revised answer"

    revision_generator = RevisionGenerator()
    generator = ablation.CachedInitialAnswerGenerator(
        "shared initial answer", revision_generator
    )

    assert generator.generate(None, [], [], []) == "shared initial answer"
    assert revision_generator.calls == []
    assert (
        generator.generate(
            None,
            [],
            [],
            [],
            revision_context={"violations": [{"type": "generic_or_vague"}]},
        )
        == "revised answer"
    )
    assert len(revision_generator.calls) == 1


def test_binary_status_judge_does_not_call_five_state_base_judge():
    class ExplodingBaseJudge:
        def judge(self, *_args, **_kwargs):
            raise AssertionError("five-state judge should not be called")

    wrapper = ablation.BinaryStatusJudge(base_judge=ExplodingBaseJudge())
    memory = ablation.OrdinaryMemory(
        memory_id="m1",
        content="The weekly status report is due Friday.",
        subject="weekly status report",
        scope=["work", "report"],
        stability="long_term",
        status="active",
        confidence=1.0,
        evidence_ids=[],
        created_at="now",
        updated_at="now",
    )
    query = ablation.QueryInfo(
        query="Can you help with the weekly report?",
        query_intent="help with weekly report",
        query_scope=["work", "report"],
        resolved_subject="weekly status report",
        requires_action=True,
        requires_plan=False,
        possible_old_premises=[],
    )

    judgments = wrapper.judge(query, [memory], [])

    assert judgments[0].usage_status == "USABLE"
    assert wrapper.last_diagnostics["five_state_judge_used"] is False


def test_single_store_preloads_constraints_as_ordinary_memory(tmp_path):
    pipeline = ablation.create_ablation_pipeline(
        tmp_path,
        case=sample_case(),
        ablation="single_store",
        llm_components="none",
    )

    ablation.preload_single_store_case(pipeline, sample_case(), subject_mode="case")

    memory_ids = [memory.memory_id for memory in pipeline.ordinary_store.list_all()]
    assert "mem_report" in memory_ids
    assert any(memory_id.startswith("single_store_item::") for memory_id in memory_ids)
    constraint_like = [
        memory for memory in pipeline.ordinary_store.list_all()
        if memory.memory_id.startswith("single_store_item::")
    ][0]
    assert constraint_like.content == "Do not include confidential revenue numbers."
    assert constraint_like.stability == "long_term"


def test_single_store_retriever_removes_constraint_side_channel(tmp_path):
    pipeline = ablation.create_ablation_pipeline(
        tmp_path,
        case=sample_case(),
        ablation="single_store",
        llm_components="none",
    )
    ablation.preload_single_store_case(pipeline, sample_case(), subject_mode="case")
    query = ablation.QueryInfo(
        query="Should I include confidential revenue numbers?",
        query_intent="ask about report",
        query_scope=["work", "report"],
        resolved_subject="weekly status report",
        requires_action=True,
        requires_plan=False,
        possible_old_premises=[],
    )

    memories, constraints = pipeline.retriever.retrieve(query)

    assert any(memory.memory_id.startswith("single_store_item::") for memory in memories)
    assert constraints == []


def test_retrieve_then_verify_emits_no_pre_answer_usability_judgments():
    judge = ablation.AllRetrievedUsableJudge()
    memory = ablation.OrdinaryMemory(
        memory_id="m1",
        content="Old content.",
        subject="subject",
        scope=["scope"],
        stability="long_term",
        status="active",
        confidence=1.0,
        evidence_ids=[],
        created_at="now",
        updated_at="now",
    )
    query = ablation.QueryInfo(
        query="What now?",
        query_intent="What now?",
        query_scope=["scope"],
        resolved_subject="subject",
        requires_action=True,
        requires_plan=False,
        possible_old_premises=[],
    )

    judgments = judge.judge(query, [memory], [])

    assert judgments == []
    assert judge.last_diagnostics["judge_type"] == "no_pre_answer_usability"


def test_retrieve_then_verify_uses_plain_context_answer_generator(tmp_path):
    pipeline = ablation.create_ablation_pipeline(
        tmp_path,
        case=sample_case(),
        ablation="retrieve_then_verify",
        llm_components="none",
    )

    assert isinstance(pipeline.answer_generator, ablation.PlainContextAnswerGenerator)


def test_openrouter_api_root_is_normalized_to_chat_completions():
    assert (
        ablation._normalize_openrouter_endpoint("https://openrouter.ai/api/v1")
        == "https://openrouter.ai/api/v1/chat/completions"
    )
    endpoint = "https://openrouter.ai/api/v1/chat/completions"
    assert ablation._normalize_openrouter_endpoint(endpoint) == endpoint


def test_run_ablation_eval_outputs_three_rows(tmp_path):
    data_path = tmp_path / "data.json"
    output_path = tmp_path / "outputs.jsonl"
    data_path.write_text(json.dumps([sample_case()], ensure_ascii=False), encoding="utf-8")

    rows = ablation.run_ablation_eval(
        data_path,
        output_path,
        ablation="binary_status",
        mode_name="binary_test",
        llm_components="none",
        retrieval="broad",
    )

    assert len(rows) == 3
    assert {row["mode"] for row in rows} == {"binary_test"}
    assert all(row["backend"] == "cadrm_ablation" for row in rows)
    assert all(row["model_meta"]["ablation"] == "binary_status" for row in rows)


def test_generic_constraint_verifier_prompt_does_not_ask_for_usability_reasoning():
    class FakeClient:
        def complete_json(self, prompt):
            assert "Do not perform\nmemory usability reasoning" in prompt
            return {"pass": True, "violations": [], "missing_components": [], "needs_revision": False}

    verifier = ablation.GenericConstraintVerifier(FakeClient())
    result = verifier.verify("Answer", [], ablation.build_active_constraints(sample_case()))

    assert result["pass"] is True
    assert result["verifier_type"] == "generic_constraint_llm"
