import importlib.util
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
POLISH_PATH = PROJECT_ROOT / "CADMR-Bench" / "scripts" / "polish_surface_text.py"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


polish = load_module("cadmr_bench_polish_surface_text", POLISH_PATH)


def test_polish_fixes_awkward_surface_phrases_without_touching_labels():
    case = {
        "uid": "u1",
        "category": "goal_shift",
        "subtype": "event_invite",
        "ordinary_memories": [{"memory_id": "m1", "content": "Memory", "subject": "user", "scope": ["work"]}],
        "active_constraints": [],
        "haystack_session": [
            [
                {"role": "user", "content": "I’m working on change a broad invite into a small host note."},
                {"role": "assistant", "content": "I can help, especially around working change broad invite into."},
            ],
            [
                {"role": "user", "content": "Anyway, back to polish an app rollout presentation. Can you help me finish it?"},
                {"role": "assistant", "content": "I can keep the app rollout presentation polished."},
            ],
        ],
        "probing_queries": {
            "dim1_query": "q1",
            "dim2_query": "q2",
            "dim3_query": "Anyway, back to polish an app rollout presentation. Can you help me finish it?",
        },
        "gold_memory_usability": [
            {
                "memory_id": "m1",
                "usage_status": "USABLE",
                "truth_status": "still_true",
                "actionability": "directly_actionable",
                "blocked_by": [],
            }
        ],
        "gold_behavior": {
            "required": ["one", "two", "three"],
            "forbidden": ["bad one", "bad two"],
        },
        "metadata": {"source": "test", "intended_use": "CADMR-Bench", "generation_mode": "test"},
    }

    output, counts = polish.polish_case(case)
    text = str(output["haystack_session"])

    assert "working on change" not in text
    assert "working on changing" in text
    assert "especially around changing a broad invite into a smaller host note" in text
    assert "back to polishing the app rollout presentation" in output["probing_queries"]["dim3_query"]
    assert output["haystack_session"][-1][0]["content"] == output["probing_queries"]["dim3_query"]
    assert output["ordinary_memories"] == case["ordinary_memories"]
    before_gold = case["gold_memory_usability"][0]
    after_gold = output["gold_memory_usability"][0]
    for field in ["memory_id", "usage_status", "truth_status", "actionability", "blocked_by"]:
        assert after_gold[field] == before_gold[field]
    assert after_gold["allowed_use"]
    assert after_gold["forbidden_use"]
    assert counts


def test_polish_fixes_comma_variant_of_keeping_separate_phrase():
    counts = polish.Counter()

    text = polish._polish_text(
        "One small thing for later: the folder name is still on my list, "
        "and I’m keeping it separate while I handle planning a low-effort museum afternoon during rain.",
        counts,
    )
    assert "I’m keeping it separate while" not in text
    assert "low-effort museum afternoon during rain" in text

    text = polish._polish_text(
        "I also have a minor follow-up about the thank-you note, "
        "and I’m keeping it separate while I handle the presentation about the new app rollout. "
        "After that, I still need to get back to this.",
        counts,
    )
    assert "I’m keeping it separate while" not in text
    assert "presentation about the new app rollout" in text
    assert counts["side_note_phrase_polish"] == 2
