import copy
import importlib.util
import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
LLM_FILL_PATH = PROJECT_ROOT / "CADMR-Bench" / "scripts" / "llm_surface_fill.py"
LONG_BUILDER_PATH = PROJECT_ROOT / "CADMR-Bench" / "scripts" / "build_natural_long_bench.py"
LLM_BUILDER_PATH = PROJECT_ROOT / "CADMR-Bench" / "scripts" / "build_llm_surface_bench.py"
NATURALNESS_GATE_PATH = PROJECT_ROOT / "CADMR-Bench" / "scripts" / "naturalness_gate.py"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


llm_fill = load_module("cadmr_llm_surface_fill", LLM_FILL_PATH)
long_builder = load_module("cadmr_long_builder_for_llm_surface", LONG_BUILDER_PATH)
llm_builder = load_module("cadmr_llm_surface_builder", LLM_BUILDER_PATH)
naturalness_gate = load_module("cadmr_naturalness_gate_for_llm_surface", NATURALNESS_GATE_PATH)


def sample_case():
    cases, _report = long_builder.build_natural_long_cases(
        target_per_category=10,
        min_messages=24,
        max_messages=40,
        seed=42,
        strict=True,
    )
    return cases[0]


def test_surface_prompt_does_not_expose_internal_labels_or_ids():
    case = sample_case()
    prompt = llm_fill.build_surface_prompt(case)
    memory_ids = [memory["memory_id"] for memory in case["ordinary_memories"]]
    constraint_ids = [constraint["constraint_id"] for constraint in case["active_constraints"]]

    for value in memory_ids + constraint_ids:
        assert value not in prompt
    for forbidden in [
        "memory_id",
        "constraint_id",
        "usage_status",
        "truth_status",
        "actionability",
        "gold_memory_usability",
        "benchmark",
        "skeleton",
        "STALE",
        "NOISE",
        "CONSTRAINED",
        "USABLE",
        "distractor",
        "target topic",
    ]:
        assert forbidden not in prompt


def test_surface_prompt_requests_natural_mini_conversations_and_blocks_note_templates():
    prompt = llm_fill.build_surface_prompt(sample_case())

    assert "realistic ChatGPT-style mini-conversation" in prompt
    assert "Side topics must feel like real temporary tasks" in prompt
    assert "not artificial note-storage templates" in prompt
    assert "2 to 4 natural sentences" in prompt
    assert "Do not write assistant replies shorter than 18 words" in prompt
    assert "8 to 22 words" not in prompt
    assert "must not decide which remembered detail is correct, current, newer, older, outdated, or should be used" in prompt
    assert "use the latest date" in prompt
    assert "updated deadline should replace" in prompt
    assert "I also have a note in the pile" in prompt
    assert "The timing on that may matter later" in prompt
    assert "I’m keeping it separate while" in prompt
    assert "Thanks, that adds useful background" in prompt


def test_fill_case_surface_preserves_locked_fields():
    case = sample_case()
    original = copy.deepcopy(case)
    client = llm_fill.MockSurfaceClient(seed=7)

    output, detail = llm_fill.fill_case_surface(case, client=client)

    assert detail["status"] == "passed"
    for field in llm_fill.LOCKED_FIELDS:
        assert output[field] == original[field]
    assert output["haystack_session"] != original["haystack_session"]
    assert output["metadata"]["llm_surface_fill"]["status"] == "passed"


class BadClient(llm_fill.SurfaceClient):
    def complete(self, prompt):
        payload = json.loads(prompt)
        haystack = payload["current_haystack_session"]
        haystack[0][0]["content"] = "Write a realistic prior user turn about a benchmark case."
        return json.dumps({"haystack_session": haystack})


def test_bad_llm_surface_is_marked_failed_not_silently_accepted():
    case = sample_case()

    output, detail = llm_fill.fill_case_surface(
        case,
        client=BadClient(),
        max_rewrite_attempts=1,
    )

    assert detail["status"] == "failed"
    assert output["metadata"]["llm_surface_fill"]["status"] == "failed"
    assert any("quality_gate" in reason or "banned_surface_phrase" in reason for reason in detail["failed_rules"])


def test_fill_cases_with_mock_client_reports_passed_cases():
    cases = [sample_case()]
    filled, report = llm_fill.fill_cases_with_llm_surfaces(
        cases,
        backend="mock",
        max_rewrite_attempts=2,
        min_messages=24,
        max_messages=40,
        seed=42,
    )

    assert len(filled) == 1
    assert report["total_cases"] == 1
    assert report["passed_cases"] == 1
    assert report["failed_cases"] == 0
    assert filled[0]["metadata"]["llm_surface_fill"]["locked_fields"] == llm_fill.LOCKED_FIELDS


class ThirdPersonClient(llm_fill.SurfaceClient):
    def complete(self, prompt):
        payload = json.loads(llm_fill.MockSurfaceClient(seed=99).complete(prompt))
        haystack = payload["haystack_session"]
        haystack[0][0]["content"] = "The user expects to be tired that evening and wants fewer phone distractions."
        haystack[0][1]["content"] = "I’ll keep the evening phone distractions in mind for the plan."
        haystack[1][0]["content"] = "I’m still thinking about the study plan with."
        haystack[1][1]["content"] = "I’ll keep the study plan tied to the evening session."
        return json.dumps({"haystack_session": haystack})


def test_surface_fill_repairs_third_person_user_and_truncated_sentence():
    case = sample_case()

    output, detail = llm_fill.fill_case_surface(
        case,
        client=ThirdPersonClient(),
        max_rewrite_attempts=1,
    )

    text = json.dumps(output["haystack_session"], ensure_ascii=False)
    assert detail["status"] == "passed"
    assert "The user expects" not in text
    assert "I expect to be tired" in text
    assert "with." not in text


class DetailMissClient(llm_fill.SurfaceClient):
    def complete(self, prompt):
        payload = json.loads(llm_fill.MockSurfaceClient(seed=101).complete(prompt))
        haystack = payload["haystack_session"]
        for index, session in enumerate(haystack):
            session[0]["content"] = f"I need to keep the Acme status report concise for section {index}."
            session[1]["content"] = f"I’ll keep the response careful and practical for this request {index}."
        return json.dumps({"haystack_session": haystack})


def test_surface_fill_rejects_assistant_detail_overlap_miss_without_patching():
    case = sample_case()

    output, detail = llm_fill.fill_case_surface(
        case,
        client=DetailMissClient(),
        max_rewrite_attempts=1,
    )

    assert detail["status"] == "failed"
    assert "assistant_detail_overlap_missing" in " ".join(detail["failed_rules"])
    assert output["metadata"]["llm_surface_fill"]["status"] == "failed"


def test_dedupe_global_user_turns_rewrites_repeated_user_messages():
    cases = []
    for index in range(6):
        case = copy.deepcopy(sample_case())
        case["uid"] = f"case_{index}"
        case["metadata"]["target_task"] = f"prepare client note {index}"
        case["haystack_session"][-1][0]["content"] = "Can you finish that before I forward it?"
        case["probing_queries"]["dim3_query"] = "Can you finish that before I forward it?"
        cases.append(case)

    report = llm_fill.dedupe_global_user_turns(cases, max_repeats=2)

    final_turns = [case["haystack_session"][-1][0]["content"] for case in cases]
    assert report["changed_turns"] >= 4
    assert len(set(final_turns)) > 2
    assert cases[-1]["probing_queries"]["dim3_query"] == cases[-1]["haystack_session"][-1][0]["content"]


def test_fill_cases_with_llm_surfaces_runs_user_turn_dedupe():
    cases = []
    for index in range(6):
        case = copy.deepcopy(sample_case())
        case["uid"] = f"dupe_case_{index}"
        case["metadata"]["target_task"] = f"prepare client note {index}"
        case["haystack_session"][-1][0]["content"] = "Can you clean it up before I send it today?"
        case["probing_queries"]["dim3_query"] = "Can you clean it up before I send it today?"
        cases.append(case)

    filled, report = llm_fill.fill_cases_with_llm_surfaces(
        cases,
        backend="mock",
        max_rewrite_attempts=1,
        min_messages=24,
        max_messages=40,
        max_repeated_user_turns=2,
        seed=42,
    )

    assert report["user_turn_dedupe"]["changed_turns"] >= 4
    natural = report["naturalness_gate"]
    assert natural["global_repeated_user_turn_count"] == 0
    assert all(case["probing_queries"]["dim3_query"] == case["haystack_session"][-1][0]["content"] for case in filled)


def test_repair_assistant_detail_overlap_is_disabled():
    case = {
        "uid": "overlap_case",
        "haystack_session": [
            [
                {"role": "user", "content": "Can you pull the product rollout slide file together for this version?"},
                {"role": "assistant", "content": "I can work toward finishing it before you forward the note."},
            ]
        ],
        "metadata": {},
    }

    report = llm_fill.repair_assistant_detail_overlap([case])

    assert report["enabled"] is False
    assert report["changed_replies"] == 0
    assert "product rollout slide" not in case["haystack_session"][-1][1]["content"]


def test_surface_repair_removes_keeping_it_separate_template():
    repaired = llm_fill._repair_banned_surface_phrases(
        "The calendar invite can wait. I’m keeping it separate while I handle the client brief."
    )

    assert "I’m keeping it separate while" not in repaired
    assert "client brief" in repaired
    assert "I’ll leave that aside for now" not in repaired


def test_surface_repair_diversifies_leave_aside_template():
    repaired = llm_fill._repair_banned_surface_phrases(
        "The calendar invite can wait. I’ll leave that aside for now and focus on the client brief."
    )

    assert "I’ll leave that aside for now" not in repaired
    assert "client brief" in repaired


def test_naturalness_gate_allows_specific_transition_response():
    case = sample_case()
    case["haystack_session"] = []
    for index in range(12):
        case["haystack_session"].append(
            [
                {"role": "user", "content": f"I may come back to the bookstore pickup tomorrow after item {index}."},
                {
                    "role": "assistant",
                    "content": f"That can wait until later, and it is reasonable to keep the pickup separate from the current outline work for item {index}.",
                },
            ]
        )
    case["probing_queries"]["dim3_query"] = "I may come back to the bookstore pickup tomorrow."
    case["haystack_session"][-1][0]["content"] = case["probing_queries"]["dim3_query"]

    report = naturalness_gate.run_naturalness_gate(
        [case],
        min_messages=24,
        max_messages=40,
        strict_assistant=True,
        min_assistant_words=18,
    )

    assert report["hard_failed_cases"] == 0


def test_naturalness_gate_allows_a_few_detail_overlap_misses_in_long_dialogue():
    case = sample_case()
    case["haystack_session"] = []
    for index in range(12):
        if index < 2:
            assistant = f"I can help with that in a careful and practical way for this part of the request {index}."
        else:
            assistant = f"The Acme status report should stay concise, current, and easy for the client to scan in section {index}."
        case["haystack_session"].append(
            [
                {"role": "user", "content": f"I need to keep the Acme status report concise for section {index}."},
                {"role": "assistant", "content": assistant},
            ]
        )
    case["probing_queries"]["dim3_query"] = "I need to keep the Acme status report concise for section 11."
    case["haystack_session"][-1][0]["content"] = case["probing_queries"]["dim3_query"]

    report = naturalness_gate.run_naturalness_gate(
        [case],
        min_messages=24,
        max_messages=40,
        strict_assistant=True,
        min_assistant_words=8,
    )

    assert report["case_details"][0]["assistant_detail_overlap_miss_count"] == 2
    assert "assistant_detail_overlap_missing" not in report["case_details"][0]["hard_fail_reasons"]


def test_naturalness_gate_still_rejects_generic_assistant_response():
    case = sample_case()
    case["haystack_session"] = [
        [
            {"role": "user", "content": "I need to keep the Acme status report concise."},
            {
                "role": "assistant",
                "content": "I can help with that in a careful and practical way for the current request.",
            },
        ]
    ] * 12
    case["probing_queries"]["dim3_query"] = "I need to keep the Acme status report concise."
    case["haystack_session"][-1][0]["content"] = case["probing_queries"]["dim3_query"]

    report = naturalness_gate.run_naturalness_gate(
        [case],
        min_messages=24,
        max_messages=40,
        strict_assistant=True,
        min_assistant_words=8,
    )

    assert "assistant_detail_overlap_missing" in report["case_details"][0]["hard_fail_reasons"]


class ShortAssistantClient(llm_fill.SurfaceClient):
    def complete(self, prompt):
        payload = json.loads(llm_fill.MockSurfaceClient(seed=303).complete(prompt))
        payload["haystack_session"][0][0]["content"] = "I need to tighten the client brief before sending it."
        payload["haystack_session"][0][1]["content"] = "I can help with that."
        return json.dumps(payload)


def test_surface_fill_rejects_short_assistant_replies_without_patching():
    output, detail = llm_fill.fill_case_surface(
        sample_case(),
        client=ShortAssistantClient(),
        max_rewrite_attempts=1,
        min_assistant_words=18,
    )

    assistant = output["haystack_session"][0][1]["content"]
    assert detail["status"] == "failed"
    assert len(assistant.split()) < 18
    assert "short_assistant_reply" in " ".join(detail["failed_rules"])


def test_naturalness_gate_does_not_treat_jump_around_as_truncated():
    assert naturalness_gate._truncated_sentence_count(["I’ll use the repair schedule even if you jump around."]) == 0


def test_llm_surface_builder_mock_smoke():
    cases, report = llm_builder.build_llm_surface_cases(
        target_per_category=10,
        min_messages=24,
        max_messages=40,
        seed=42,
        backend="mock",
        max_rewrite_attempts=2,
    )

    assert len(cases) == 60
    assert report["final_total"] == 60
    assert report["surface_fill"]["failed_cases"] == 0
    assert report["schema"]["valid"] is True


def test_llm_surface_builder_respects_max_per_skeleton():
    cases, report = llm_builder.build_llm_surface_cases(
        target_per_category=13,
        max_per_skeleton=3,
        min_messages=24,
        max_messages=40,
        seed=42,
        backend="mock",
        max_rewrite_attempts=2,
    )

    assert len(cases) == 78
    assert report["final_total"] == 78
    assert report["max_per_skeleton"] == 3
    assert report["base_builder_report"]["max_per_skeleton"] == 3
    assert report["final_category_counts"] == {
        "stale_memory": 13,
        "constrained_memory": 13,
        "subject_referent_shift": 13,
        "topic_reentry": 13,
        "goal_shift": 13,
        "compositional_memory": 13,
    }
