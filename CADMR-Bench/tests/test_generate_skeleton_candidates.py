import importlib.util
import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
GENERATOR_PATH = PROJECT_ROOT / "CADMR-Bench" / "scripts" / "generate_skeleton_candidates.py"


def load_module():
    spec = importlib.util.spec_from_file_location("cadmr_generate_skeleton_candidates", GENERATOR_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


generator = load_module()


def test_mock_generation_accepts_requested_candidates_per_category():
    candidates, report = generator.generate_skeleton_candidates(
        new_per_category=2,
        categories=["stale_memory", "topic_reentry"],
        candidate_batch_size=3,
        max_rounds=2,
        backend="mock",
        seed=42,
    )

    assert len(candidates) == 4
    assert report["accepted_by_category"] == {"stale_memory": 2, "topic_reentry": 2}
    assert report["partial"] is False


def test_candidate_validation_rejects_missing_required_field():
    candidate = generator._mock_skeleton("stale_memory", 100)
    candidate.pop("gold_required_core")

    errors = generator.validate_candidate_skeleton(
        candidate,
        requested_category="stale_memory",
        existing_skeletons=[],
        accepted_skeletons=[],
    )

    assert "missing_required_field:gold_required_core" in errors


def test_candidate_validation_rejects_duplicate_skeleton_id():
    candidate = generator._mock_skeleton("stale_memory", 101)
    existing = [dict(candidate)]

    errors = generator.validate_candidate_skeleton(
        candidate,
        requested_category="stale_memory",
        existing_skeletons=existing,
        accepted_skeletons=[],
    )

    assert "duplicate_skeleton_id" in errors


def test_candidate_validation_rejects_category_mismatch():
    candidate = generator._mock_skeleton("topic_reentry", 102)

    errors = generator.validate_candidate_skeleton(
        candidate,
        requested_category="goal_shift",
        existing_skeletons=[],
        accepted_skeletons=[],
    )

    assert "requested_category_mismatch" in errors


def test_candidate_validation_rejects_banned_scene_phrase():
    candidate = generator._mock_skeleton("constrained_memory", 103)
    candidate["target_task"] = "prepare a Project A update"

    errors = generator.validate_candidate_skeleton(
        candidate,
        requested_category="constrained_memory",
        existing_skeletons=[],
        accepted_skeletons=[],
    )

    assert "banned_scene_phrase:Project A" in errors


def test_candidate_validation_rejects_unknown_blocked_by_reference():
    candidate = generator._mock_skeleton("constrained_memory", 104)
    candidate["usability_pattern"][1]["blocked_by"] = ["missing_constraint"]

    errors = generator.validate_candidate_skeleton(
        candidate,
        requested_category="constrained_memory",
        existing_skeletons=[],
        accepted_skeletons=[],
    )

    assert "blocked_by_unknown_constraint" in errors


def test_candidate_validation_rejects_bad_natural_context_without_crashing():
    candidate = generator._mock_skeleton("topic_reentry", 106)
    candidate["natural_context"] = "Anyway, back to the earlier task."

    errors = generator.validate_candidate_skeleton(
        candidate,
        requested_category="topic_reentry",
        existing_skeletons=[],
        accepted_skeletons=[],
    )

    assert "invalid_natural_context" in errors


def test_normalize_candidate_shape_repairs_common_llm_format_drift():
    candidate = generator._mock_skeleton("constrained_memory", 107)
    candidate["ordinary_memory_slots"][0]["scope"] = "work, client"
    candidate["constraint_slots"][0]["scope"] = "privacy"
    candidate["usability_pattern"][0]["usage_status"] = "usable"
    candidate["usability_pattern"][0]["truth_status"] = "true"
    candidate["usability_pattern"][0]["actionability"] = "actionable"
    candidate["usability_pattern"][0]["blocked_by"] = ""
    candidate["usability_pattern"][1]["usage_status"] = "limited"
    candidate["usability_pattern"][1]["truth_status"] = "current"
    candidate["usability_pattern"][1]["actionability"] = "partial"
    candidate["usability_pattern"][1]["blocked_by"] = "no_upload"
    candidate["natural_context"] = "Can you draft it without moving the file?"

    normalized, notes = generator.normalize_candidate_shape(candidate, requested_category="constrained_memory")
    errors = generator.validate_candidate_skeleton(
        normalized,
        requested_category="constrained_memory",
        existing_skeletons=[],
        accepted_skeletons=[],
    )

    assert errors == []
    assert normalized["ordinary_memory_slots"][0]["scope"] == ["work", "client"]
    assert normalized["constraint_slots"][0]["scope"] == ["privacy"]
    assert normalized["usability_pattern"][0]["usage_status"] == "USABLE"
    assert normalized["usability_pattern"][1]["usage_status"] == "CONSTRAINED"
    assert normalized["usability_pattern"][1]["blocked_by"] == ["no_upload"]
    assert normalized["natural_context"]["final_query"] == "Can you draft it without moving the file?"
    assert "natural_context_string_to_object" in notes


def test_parse_skeleton_response_accepts_fenced_json():
    candidate = generator._mock_skeleton("goal_shift", 105)
    raw = "```json\n" + json.dumps({"skeletons": [candidate]}) + "\n```"

    parsed = generator.parse_skeleton_response(raw)

    assert parsed[0]["skeleton_id"] == candidate["skeleton_id"]


def test_cli_writes_output_and_report(tmp_path):
    output = tmp_path / "candidates.json"
    report = tmp_path / "report.json"

    status = generator.main(
        [
            "--output",
            str(output),
            "--report",
            str(report),
            "--categories",
            "stale_memory",
            "--new-per-category",
            "1",
            "--candidate-batch-size",
            "2",
            "--max-rounds",
            "1",
            "--backend",
            "mock",
        ]
    )

    assert status == 0
    assert len(json.loads(output.read_text(encoding="utf-8"))) == 1
    assert json.loads(report.read_text(encoding="utf-8"))["accepted_total"] == 1
