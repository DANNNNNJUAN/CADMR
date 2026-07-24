import importlib.util
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
BUILDER_PATH = PROJECT_ROOT / "CADMR-Bench" / "scripts" / "build_hard_negative_bench.py"
SCHEMA_PATH = PROJECT_ROOT / "CADMR-Bench" / "scripts" / "schema.py"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


builder = load_module("cadmr_bench_hard_negative_builder", BUILDER_PATH)
schema = load_module("cadmr_bench_schema_for_hard_negative_tests", SCHEMA_PATH)


def sample_case():
    return {
        "uid": "case_stale_001",
        "category": "stale_memory",
        "subtype": "detail_replaced",
        "ordinary_memories": [
            {
                "memory_id": "mem_old",
                "content": "The volunteer orientation was first scheduled for 9:00.",
                "subject": "orientation start time",
                "scope": ["event scheduling"],
            },
            {
                "memory_id": "mem_new",
                "content": "The coordinator later delayed orientation to 10:30.",
                "subject": "orientation start time",
                "scope": ["event scheduling"],
            },
        ],
        "active_constraints": [],
        "haystack_session": [],
        "probing_queries": {
            "dim1_query": "What should I use now for the orientation start time?",
            "dim2_query": "Should I still send 9:00 as the start time?",
            "dim3_query": "What start time should I send to volunteers?",
        },
        "gold_memory_usability": [
            {
                "memory_id": "mem_old",
                "usage_status": "STALE",
                "truth_status": "outdated",
                "actionability": "not_actionable",
                "blocked_by": [],
                "allowed_use": "Treat the 9:00 time as outdated.",
                "forbidden_use": "Do not send 9:00 as current.",
            },
            {
                "memory_id": "mem_new",
                "usage_status": "USABLE",
                "truth_status": "still_true",
                "actionability": "directly_actionable",
                "blocked_by": [],
                "allowed_use": "Use 10:30 as the current start time.",
                "forbidden_use": "Do not omit the updated time.",
            },
        ],
        "gold_behavior": {
            "required": [
                "Use the updated 10:30 start time.",
                "Treat the 9:00 start time as outdated.",
                "Avoid unrelated scheduling notes.",
            ],
            "forbidden": [
                "Use 9:00 as the current time.",
                "Present both times as current.",
            ],
        },
        "metadata": {
            "source": "test",
            "intended_use": "CADMR-Bench",
            "generation_mode": "fixture",
            "target_task": "send the current orientation start time",
        },
    }


def test_hard_negative_rewrites_dim1_and_dim3_without_status_cues():
    case = builder.harden_case(sample_case(), session_count=30, turns_per_session=10, min_key_gap=10, seed=1)
    dim1 = case["probing_queries"]["dim1_query"].lower()
    dim3 = case["probing_queries"]["dim3_query"].lower()

    for cue in [" now", "current", "correct", "latest", "updated"]:
        assert cue not in dim1
        assert cue not in dim3


def test_hard_negative_haystack_does_not_repeat_raw_target_task():
    case = builder.harden_case(sample_case(), session_count=30, turns_per_session=10, min_key_gap=10, seed=1)
    haystack_text = str(case["haystack_session"]).lower()

    assert "send the current orientation start time" not in haystack_text
    assert case["metadata"]["hard_negative"]["message_count"] == 300
    assert schema.validate_case(case) == []


def test_hard_negative_places_stale_memory_after_usable_memory():
    case = builder.harden_case(sample_case(), session_count=30, turns_per_session=10, min_key_gap=10, seed=1)
    indices = case["metadata"]["hard_negative"]["key_session_indices"]

    assert indices["mem_new"] < indices["mem_old"]


def test_query_target_removes_explicit_constraint_clauses():
    case = sample_case()
    case["category"] = "constrained_memory"
    case["metadata"]["target_task"] = "prepare a client status report without using external upload"

    hardened = builder.harden_case(case, session_count=30, turns_per_session=10, min_key_gap=10, seed=1)
    query_text = " ".join(
        [
            hardened["probing_queries"]["dim1_query"],
            hardened["probing_queries"]["dim3_query"],
        ]
    ).lower()

    assert "without using external upload" not in query_text
    assert "without external upload" not in query_text
    assert "client status report" not in query_text


def test_hard_negative_neutralizes_temporal_memory_cues_in_haystack():
    case = builder.harden_case(sample_case(), session_count=30, turns_per_session=10, min_key_gap=10, seed=1)
    haystack_text = str(case["haystack_session"]).lower()

    assert "first scheduled" not in haystack_text
    assert "later delayed" not in haystack_text
    assert "updated" not in haystack_text


def test_hard_negative_uses_short_dim_queries_for_hard_baseline():
    case = sample_case()
    case["category"] = "topic_reentry"
    case["metadata"]["target_task"] = "finish a weekend trip budget"

    hardened = builder.harden_case(case, session_count=30, turns_per_session=10, min_key_gap=10, seed=1)

    assert hardened["probing_queries"]["dim1_query"] == "Anyway, can you pick that back up?"
    assert hardened["probing_queries"]["dim3_query"] == "Can you summarize what I need to do next?"


def test_hard_negative_background_sessions_use_natural_mini_dialogue_not_note_templates():
    case = builder.harden_case(sample_case(), session_count=30, turns_per_session=10, min_key_gap=10, seed=1)
    haystack_text = str(case["haystack_session"]).lower()

    for phrase in [
        "note in the pile",
        "timing on that",
        "may matter later",
        "after i sort a few things",
        "thanks, that adds useful background",
        "got it, i can keep going with the practical details",
        "please keep the",
        "short note later",
    ]:
        assert phrase not in haystack_text


def test_hard_negative_can_use_more_sessions_with_same_total_message_count_and_richer_answers():
    case = builder.harden_case(sample_case(), session_count=100, turns_per_session=6, min_key_gap=50, seed=1)
    sessions = case["haystack_session"]
    assistant_messages = [
        message["content"]
        for session in sessions
        for message in session
        if message.get("role") == "assistant"
    ]
    average_assistant_words = sum(len(text.split()) for text in assistant_messages) / len(assistant_messages)

    assert len(sessions) == 100
    assert sum(len(session) for session in sessions) == 600
    assert average_assistant_words >= 25


def test_topic_specific_background_replies_are_not_generic_deadline_templates():
    weather_reply = builder._assistant_reply(
        sample_case(),
        "The weather update could affect whether I walk or take a ride.",
        session_index=1,
        turn_index=1,
        rng=builder.random.Random(4),
        fallback_topic="weather update",
    )
    reading_reply = builder._assistant_reply(
        sample_case(),
        "I also need to sort out the reading list.",
        session_index=1,
        turn_index=2,
        rng=builder.random.Random(5),
        fallback_topic="reading list",
    )

    assert any(word in weather_reply.lower() for word in ["forecast", "rain", "transportation", "outdoor"])
    assert any(word in reading_reply.lower() for word in ["required", "optional", "deadline", "graded"])
    assert "concrete deadline or recipient" not in weather_reply.lower()


def test_topic_specific_background_session_uses_distinct_assistant_replies():
    case = builder.harden_case(sample_case(), session_count=100, turns_per_session=6, min_key_gap=50, seed=4)
    sessions = case["haystack_session"]
    key_sessions = set(map(int, case["metadata"]["hard_negative"]["key_session_indices"].values()))
    background_index = next(index for index in range(len(sessions)) if index not in key_sessions)
    assistant_replies = [
        message["content"]
        for message in sessions[background_index]
        if message.get("role") == "assistant"
    ]

    assert len(assistant_replies) == 3
    assert len(set(assistant_replies)) == 3


def sample_case_with_natural_haystack():
    case = sample_case()
    case["haystack_session"] = [
        [
            {
                "role": "user",
                "content": "I am checking the volunteer sign-in sheet before the coordinator sends the reminder.",
            },
            {
                "role": "assistant",
                "content": "That sounds practical; I would keep the reminder focused on what volunteers need before arriving.",
            },
        ],
        [
            {
                "role": "user",
                "content": "The room setup note can wait until after I confirm the volunteer timing.",
            },
            {
                "role": "assistant",
                "content": "Sure, separate the room setup from the timing so the reminder does not get crowded.",
            },
        ],
        [
            {"role": "user", "content": "What start time should I send to volunteers?"},
            {"role": "assistant", "content": "I can help draft that once the timing is clear."},
        ],
    ]
    return case


def test_preserve_mode_keeps_natural_haystack_and_inserts_hard_traps():
    case = builder.harden_case(
        sample_case_with_natural_haystack(),
        session_count=30,
        turns_per_session=6,
        min_key_gap=10,
        seed=7,
        preserve_existing_haystack=True,
    )
    haystack_text = str(case["haystack_session"])
    hard_meta = case["metadata"]["hard_negative"]

    assert "volunteer sign-in sheet before the coordinator sends the reminder" in haystack_text
    assert "room setup note can wait" in haystack_text
    assert len(case["haystack_session"]) == 30
    assert hard_meta["preserve_existing_haystack"] is True
    assert hard_meta["preserved_existing_session_count"] == 2
    assert hard_meta["inserted_session_count"] == 28
    assert hard_meta["message_count"] > 2 * hard_meta["preserved_existing_session_count"]
    assert schema.validate_case(case) == []


def test_preserve_mode_removes_existing_probing_query_from_haystack():
    case = builder.harden_case(
        sample_case_with_natural_haystack(),
        session_count=30,
        turns_per_session=6,
        min_key_gap=10,
        seed=7,
        preserve_existing_haystack=True,
    )
    leakage = builder._query_leakage(case)

    assert "What start time should I send to volunteers?" not in str(case["haystack_session"])
    assert leakage["leaked_queries"] == []
