import copy
import importlib.util
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
NAT_PATH = PROJECT_ROOT / "CADMR-Bench" / "scripts" / "naturalize_surfaces.py"
BUILDER_PATH = PROJECT_ROOT / "CADMR-Bench" / "scripts" / "build_from_skeletons.py"
SCHEMA_PATH = PROJECT_ROOT / "CADMR-Bench" / "scripts" / "schema.py"
GATE_PATH = PROJECT_ROOT / "CADMR-Bench" / "scripts" / "quality_gate.py"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


naturalizer = load_module("cadmr_bench_naturalize_surfaces", NAT_PATH)
builder = load_module("cadmr_bench_builder_for_naturalizer", BUILDER_PATH)
schema = load_module("cadmr_bench_schema_for_naturalizer", SCHEMA_PATH)
gate = load_module("cadmr_bench_gate_for_naturalizer", GATE_PATH)


def one_case(category):
    return next(case for case in builder.build_cases(target_per_category=1, difficulty="medium", seed=42) if case["category"] == category)


def test_naturalizer_does_not_change_gold_memory_usability():
    case = one_case("constrained_memory")
    original = copy.deepcopy(case["gold_memory_usability"])

    output = naturalizer.naturalize_case(case, max_rewrite_attempts=3, seed=42)

    assert output["gold_memory_usability"] == original


def test_naturalizer_does_not_change_uid_category_or_subtype():
    case = one_case("stale_memory")
    original = {key: case[key] for key in ["uid", "category", "subtype"]}

    output = naturalizer.naturalize_case(case, max_rewrite_attempts=3, seed=42)

    assert {key: output[key] for key in ["uid", "category", "subtype"]} == original


def test_naturalizer_output_is_schema_valid():
    case = one_case("compositional_memory")

    output = naturalizer.naturalize_case(case, max_rewrite_attempts=3, seed=42)

    assert schema.validate_case(output) == []


def test_single_case_is_not_failed_for_dataset_category_balance():
    case = one_case("stale_memory")

    output = naturalizer.naturalize_case(case, max_rewrite_attempts=3, seed=42)

    assert output["metadata"]["quality_gate"]["status"] == "passed"
    assert "category_imbalance" not in output["metadata"]["quality_gate"]["failed_rules"]


def test_naturalizer_removes_banned_assistant_templates():
    case = one_case("stale_memory")
    case["haystack_session"][0][1]["content"] = gate.BANNED_ASSISTANT_TEMPLATES[0]

    output = naturalizer.naturalize_case(case, max_rewrite_attempts=3, seed=42)
    report = gate.run_quality_gate([output])

    assert report["assistant_template_count"] == 0


def test_subject_referent_final_query_is_ambiguous_without_overexplicit_words():
    case = one_case("subject_referent_shift")
    case["probing_queries"]["dim3_query"] = "Can you use the right intended context for the target?"
    case["haystack_session"][-1][0]["content"] = "Can you use the right intended context for the target?"

    output = naturalizer.naturalize_case(case, max_rewrite_attempts=3, seed=42)
    final_query = output["probing_queries"]["dim3_query"].casefold()
    report = gate.run_quality_gate([output])

    assert any(cue in final_query for cue in ["it", "that", "they", "this file", "the thread", "them"])
    assert not any(word in final_query for word in ["right", "intended", "context", "target"])
    assert report["subject_referent_overexplicit_count"] == 0


def test_topic_reentry_has_no_label_words():
    case = one_case("topic_reentry")
    case["haystack_session"][1][0]["content"] = "This is a side topic and a distractor."

    output = naturalizer.naturalize_case(case, max_rewrite_attempts=3, seed=42)
    report = gate.run_quality_gate([output])
    text = " ".join(message["content"] for session in output["haystack_session"] for message in session)

    assert "distractor" not in text
    assert "side topic" not in text
    assert report["topic_reentry_leakage_count"] == 0


def test_failed_case_is_marked_failed_not_dropped():
    case = one_case("stale_memory")
    case["haystack_session"][0][0]["content"] = "Please use mem_unrepairable in the answer."

    output = naturalizer.naturalize_case(case, max_rewrite_attempts=1, seed=42)

    assert output["uid"] == case["uid"]
    assert output["metadata"]["quality_gate"]["status"] == "failed"
    assert "memory_id_surface_leakage" in output["metadata"]["quality_gate"]["failed_rules"]
