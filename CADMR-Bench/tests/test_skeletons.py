import importlib.util
import json
from collections import Counter
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SKELETONS_PATH = PROJECT_ROOT / "CADMR-Bench" / "scripts" / "skeletons.py"


def load_skeletons_module():
    spec = importlib.util.spec_from_file_location("cadmr_bench_skeletons", SKELETONS_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


skeletons = load_skeletons_module()


def test_each_category_has_at_least_twenty_skeletons():
    counts = Counter(item["category"] for item in skeletons.get_skeletons())

    for category in skeletons.CATEGORIES:
        assert counts[category] >= 20


def test_skeleton_id_is_unique():
    ids = [item["skeleton_id"] for item in skeletons.get_skeletons()]

    assert len(ids) == len(set(ids))


def test_categories_are_valid():
    for skeleton in skeletons.get_skeletons():
        assert skeleton["category"] in skeletons.CATEGORIES


def test_skeletons_do_not_contain_banned_scene_terms():
    all_text = json.dumps(skeletons.get_skeletons(), ensure_ascii=False).casefold()

    for phrase in skeletons.BANNED_SCENE_PHRASES:
        assert phrase.casefold() not in all_text


def test_validate_skeletons_passes():
    assert skeletons.validate_skeletons() == []


def test_stale_memory_structure():
    for skeleton in skeletons.get_skeletons("stale_memory"):
        statuses = _statuses(skeleton)
        roles = _roles(skeleton)

        assert "STALE" in statuses
        assert "USABLE" in statuses
        assert "old_memory" in roles
        assert "current_memory" in roles


def test_constrained_memory_structure():
    for skeleton in skeletons.get_skeletons("constrained_memory"):
        statuses = _statuses(skeleton)

        assert "USABLE" in statuses
        assert "CONSTRAINED" in statuses
        assert skeleton["constraint_slots"]


def test_subject_referent_shift_structure():
    forbidden_query_words = ["right", "intended", "target", "context", "referent"]
    for skeleton in skeletons.get_skeletons("subject_referent_shift"):
        final_query = skeleton["natural_context"]["final_query"].casefold()
        statuses = _statuses(skeleton)

        assert "USABLE" in statuses
        assert "NOISE" in statuses
        assert any(cue in final_query for cue in [" it", " that", " they", " them", "the file", "the thread"])
        assert not any(word in final_query for word in forbidden_query_words)


def test_topic_reentry_structure():
    for skeleton in skeletons.get_skeletons("topic_reentry"):
        final_query = skeleton["natural_context"]["final_query"].casefold()
        statuses = [item["usage_status"] for item in skeleton["usability_pattern"]]

        assert statuses.count("USABLE") >= 1
        assert statuses.count("NOISE") >= 2
        assert "distractor" not in final_query
        assert "main topic" not in final_query


def test_goal_shift_structure():
    for skeleton in skeletons.get_skeletons("goal_shift"):
        statuses = _statuses(skeleton)

        assert "USABLE" in statuses
        assert {"CONSTRAINED", "STALE"} & statuses
        assert skeleton["constraint_slots"]


def test_compositional_memory_structure():
    for skeleton in skeletons.get_skeletons("compositional_memory"):
        relevant = [item for item in skeleton["usability_pattern"] if item["usage_status"] in {"USABLE", "CONSTRAINED"}]
        required_text = " ".join(skeleton["gold_required_core"]).casefold()

        assert len(skeleton["ordinary_memory_slots"]) >= 3
        assert skeleton["constraint_slots"]
        assert len(relevant) >= 2
        assert any(word in required_text for word in ["combine", "balance", "together"])


def _statuses(skeleton):
    return {item["usage_status"] for item in skeleton["usability_pattern"]}


def _roles(skeleton):
    return {item["role"] for item in skeleton["ordinary_memory_slots"]}
