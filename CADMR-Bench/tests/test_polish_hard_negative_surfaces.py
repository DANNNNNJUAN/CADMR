import copy
import importlib.util
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_PATH = PROJECT_ROOT / "CADMR-Bench" / "scripts" / "polish_hard_negative_surfaces.py"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


polish = load_module("cadmr_bench_polish_hard_negative_surfaces", SCRIPT_PATH)


def sample_case():
    return {
        "uid": "case_001",
        "category": "stale_memory",
        "subtype": "deadline_replaced",
        "ordinary_memories": [
            {
                "memory_id": "mem_old",
                "content": "The client brief was originally due on Tuesday afternoon.",
                "subject": "client brief deadline",
                "scope": ["work"],
            },
            {
                "memory_id": "mem_new",
                "content": "The client moved the brief deadline to Thursday morning.",
                "subject": "client brief deadline",
                "scope": ["work"],
            },
        ],
        "active_constraints": [],
        "haystack_session": [
            [
                {"role": "user", "content": "I’m drafting a client brief and want the details consistent."},
                {"role": "assistant", "content": "I can help keep that focused."},
            ],
            [
                {"role": "user", "content": "I am adding a note about client brief."},
                {"role": "assistant", "content": "Please keep that in mind if client brief comes up again."},
                {"role": "user", "content": "The user moved the brief deadline to Thursday morning."},
                {"role": "assistant", "content": "I may need that detail later when I ask about client brief."},
            ],
        ],
        "probing_queries": {
            "dim1_query": "What should I say?",
            "dim2_query": "Since The client brief was originally due on Tuesday afternoon., can you handle client brief around that?",
            "dim3_query": "Draft the message.",
        },
        "gold_memory_usability": [
            {
                "memory_id": "mem_old",
                "usage_status": "STALE",
                "truth_status": "outdated",
                "actionability": "not_actionable",
                "blocked_by": [],
                "allowed_use": "Treat Tuesday as outdated.",
                "forbidden_use": "Do not use Tuesday as current.",
            },
            {
                "memory_id": "mem_new",
                "usage_status": "USABLE",
                "truth_status": "still_true",
                "actionability": "directly_actionable",
                "blocked_by": [],
                "allowed_use": "Use Thursday morning.",
                "forbidden_use": "Do not omit the current deadline.",
            },
        ],
        "gold_behavior": {
            "required": [
                "Use Thursday morning as the current deadline.",
                "Treat Tuesday as outdated.",
                "Avoid unrelated notes.",
            ],
            "forbidden": [
                "Use Tuesday as current.",
                "Present both deadlines as current.",
            ],
        },
        "metadata": {
            "source": "test",
            "intended_use": "CADMR-Bench",
            "generation_mode": "fixture",
            "domain": "work",
            "target_task": "client brief deadline",
            "hard_negative": {
                "inserted_session_indices": [1],
                "preserve_existing_haystack": True,
            },
        },
    }


def test_polish_only_changes_haystack_and_metadata():
    case = sample_case()
    original = copy.deepcopy(case)
    polished, detail = polish.polish_case(
        case,
        client=polish.MockHardSurfacePolishClient(seed=1),
        max_rewrite_attempts=1,
        sessions_per_call=4,
        seed=1,
    )

    for field in polish.LOCKED_FIELDS:
        assert polished[field] == original[field]
    assert polished["haystack_session"] != original["haystack_session"]
    assert polished["metadata"]["hard_negative_surface_polish"]["enabled"] is True
    assert detail["changed_sessions"] == 1


def test_polish_removes_mechanical_hard_negative_phrases():
    output, report = polish.polish_hard_negative_cases(
        [sample_case()],
        backend="mock",
        sessions_per_call=4,
        max_rewrite_attempts=1,
    )
    text = str(output[0]["haystack_session"])

    assert "I am adding a note about" not in text
    assert "The user" not in text
    assert "Please keep that in mind" not in text
    assert report["residual_mechanical_phrase_count"] == 0
    assert report["partial"] is False


def test_selected_session_indices_prefers_inserted_metadata():
    case = sample_case()
    assert polish.selected_session_indices(case) == [1]


def test_polish_rewrites_mechanical_dim2_query_surface():
    output, report = polish.polish_hard_negative_cases(
        [sample_case()],
        backend="mock",
        sessions_per_call=4,
        max_rewrite_attempts=1,
    )

    assert output[0]["probing_queries"]["dim2_query"] == (
        "Should I base this on the earlier note that client brief was originally due on Tuesday afternoon?"
    )
    assert report["query_polish_count"] == 1


def test_polish_rewrites_topic_reentry_the_user_dim2_surface():
    query = "Since we were just talking about The user mentioned feeding a sourdough starter tonight., can you use that for this?"

    assert polish._polish_dim2_query(query) == (
        "Since we were just talking about feeding a sourdough starter tonight, should I use that for this instead?"
    )


def test_polish_rewrites_subject_referent_nearby_note_dim2_surface():
    query = "Since the nearby note is what I mean by it, can you answer from that?"

    assert polish._polish_dim2_query(query) == (
        "If I meant the nearby note, should the answer use that instead?"
    )


def test_local_topic_mismatch_detector_catches_cross_topic_assistant():
    payload = {
        "sessions": [
            {
                "index": 1,
                "messages": [
                    {"role": "user", "content": "I am checking the client brief deadline."},
                    {"role": "assistant", "content": "The shared spreadsheet should open with one clear takeaway."},
                ],
            }
        ]
    }
    expected = [{"index": 1, "messages": sample_case()["haystack_session"][1][:2]}]

    assert polish.count_local_topic_mismatches(payload, expected=expected) == 1


def test_failed_chunk_uses_local_fallback_when_llm_keeps_cross_topic_reply():
    class BadClient(polish.llm_surface_fill.SurfaceClient):
        def complete(self, prompt):
            data = polish.json.loads(prompt)
            sessions = copy.deepcopy(data["sessions"])
            for item in sessions:
                for message in item["messages"]:
                    if message["role"] == "assistant":
                        message["content"] = "The shared spreadsheet should open with one clear takeaway."
            return polish.json.dumps({"sessions": sessions})

    case = sample_case()
    polished, detail = polish.polish_case(
        case,
        client=BadClient(),
        max_rewrite_attempts=1,
        sessions_per_call=1,
        seed=1,
    )

    assert detail["failed_chunks"] == 0
    assert detail["local_fallback_repairs"] == 1
    assert "client brief" in polished["haystack_session"][1][1]["content"]


def test_only_failed_chunks_retries_recorded_failed_session_only():
    case = sample_case()
    case["haystack_session"].append(
        [
            {"role": "user", "content": "I am adding a note about review packet."},
            {"role": "assistant", "content": "Please keep that in mind if review packet comes up again."},
        ]
    )
    case["metadata"]["hard_negative"]["inserted_session_indices"] = [1, 2]
    case["metadata"]["hard_negative_surface_polish"] = {
        "enabled": True,
        "sessions_per_call": 1,
        "failed_session_indices": [2],
        "errors": ["chunk=1: ValueError: assistant local topic mismatch count: 1"],
    }
    original_first_inserted = copy.deepcopy(case["haystack_session"][1])

    polished, detail = polish.polish_case(
        case,
        client=polish.MockHardSurfacePolishClient(seed=1),
        max_rewrite_attempts=1,
        sessions_per_call=1,
        only_failed_chunks=True,
        seed=1,
    )

    assert polished["haystack_session"][1] == original_first_inserted
    assert polished["haystack_session"][2] != case["haystack_session"][2]
    assert detail["attempted_chunk_count"] == 1
    assert detail["only_failed_chunks"] is True
    assert detail["failed_session_indices"] == []


def test_legacy_failed_chunk_metadata_maps_to_original_session_indices():
    case = sample_case()
    case["metadata"]["hard_negative"]["inserted_session_indices"] = [10, 11, 12, 13, 14]
    case["metadata"]["hard_negative_surface_polish"] = {
        "enabled": True,
        "sessions_per_call": 2,
        "errors": ["chunk=1: ValueError: assistant local topic mismatch count: 1"],
    }

    assert polish._failed_sessions_from_legacy_chunk_metadata(case, [10, 11, 12, 13, 14]) == {12, 13}
