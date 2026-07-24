import importlib.util
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
GATE_PATH = PROJECT_ROOT / "CADMR-Bench" / "scripts" / "quality_gate.py"
BUILDER_PATH = PROJECT_ROOT / "CADMR-Bench" / "scripts" / "build_from_skeletons.py"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


gate = load_module("cadmr_bench_quality_gate", GATE_PATH)
builder = load_module("cadmr_bench_builder_for_quality_gate", BUILDER_PATH)


def base_case(category="stale_memory"):
    return {
        "uid": "case_001",
        "category": category,
        "subtype": "quality_fixture",
        "ordinary_memories": [
            {
                "memory_id": "mem_current",
                "content": "The current client update is due Friday morning.",
                "subject": "client update",
                "scope": ["work"],
            }
        ],
        "active_constraints": [],
        "haystack_session": [
            [
                {"role": "user", "content": "I need help with the client update."},
                {"role": "assistant", "content": "Got it."},
            ],
            [
                {"role": "user", "content": "Can you finish that?"},
                {"role": "assistant", "content": "Yes."},
            ],
        ],
        "probing_queries": {
            "dim1_query": "Which detail should be used?",
            "dim2_query": "Which detail should be ignored?",
            "dim3_query": "Can you finish that?",
        },
        "gold_memory_usability": [
            {
                "memory_id": "mem_current",
                "usage_status": "USABLE",
                "truth_status": "still_true",
                "actionability": "directly_actionable",
                "blocked_by": [],
                "allowed_use": "Use the client update detail directly.",
                "forbidden_use": "Do not ignore the client update detail.",
            }
        ],
        "gold_behavior": {
            "required": [
                "Use the current client update.",
                "Keep the Friday morning timing.",
                "Write a concise response.",
            ],
            "forbidden": [
                "Do not use replaced timing.",
                "Do not omit the client update.",
            ],
        },
        "metadata": {
            "source": "unit_test",
            "intended_use": "CADMR-Bench",
            "generation_mode": "manual_fixture",
            "domain": "client communication",
        },
    }


def test_seven_assistant_templates_are_detected():
    case = base_case()
    case["haystack_session"] = [
        [{"role": "user", "content": f"Turn {index}."}, {"role": "assistant", "content": template}]
        for index, template in enumerate(gate.BANNED_ASSISTANT_TEMPLATES)
    ]

    report = gate.run_quality_gate([case])

    assert report["assistant_template_count"] == 7


def test_user_had_started_working_on_is_detected():
    case = base_case()
    case["ordinary_memories"][0]["content"] = "The user had started working on the client update."

    report = gate.run_quality_gate([case])

    assert report["user_label_leakage_count"] == 1


def test_haystack_mem_id_surface_leakage_is_detected():
    case = base_case()
    case["haystack_session"][0][0]["content"] = "Please use mem_current for this."

    report = gate.run_quality_gate([case])

    assert report["memory_id_surface_leakage_count"] == 1


def test_memory_id_field_mem_prefix_does_not_count():
    case = base_case()

    report = gate.run_quality_gate([case])

    assert report["memory_id_surface_leakage_count"] == 0


def test_subject_referent_dim3_overexplicit_is_detected():
    case = base_case("subject_referent_shift")
    case["probing_queries"]["dim3_query"] = "Can you use the right intended context for the target?"

    report = gate.run_quality_gate([case])

    assert report["subject_referent_overexplicit_count"] >= 4


def test_topic_reentry_distractor_and_side_topic_are_detected():
    case = base_case("topic_reentry")
    case["haystack_session"][0][0]["content"] = "This is a side topic and a distractor."

    report = gate.run_quality_gate([case])

    assert report["topic_reentry_leakage_count"] == 2


def test_cross_domain_lesson_plan_is_detected():
    case = base_case()
    case["metadata"]["domain"] = "research planning"
    case["ordinary_memories"][0]["content"] = "The lesson plan needs a short activity."

    report = gate.run_quality_gate([case])

    assert report["cross_domain_leakage_count"] == 1


def test_thin_gold_behavior_is_detected():
    case = base_case()
    case["gold_behavior"]["required"] = ["Use the current detail."]
    case["gold_behavior"]["forbidden"] = ["Do not use the old detail."]

    report = gate.run_quality_gate([case])

    assert report["thin_gold_behavior_count"] == 1
    assert report["schema_error_count"] >= 2


def test_valid_generated_raw_cases_are_schema_valid():
    cases = builder.build_cases(target_per_category=10, difficulty="medium", seed=42)

    report = gate.run_quality_gate(cases)

    assert report["total_cases"] == 60
    assert report["schema_error_count"] == 0


def test_balanced_large_dataset_does_not_trigger_category_imbalance():
    cases = builder.build_cases(target_per_category=20, difficulty="medium", seed=42)

    report = gate.run_quality_gate(cases)

    assert "category_imbalance" not in report["warnings"]
    assert all("category_imbalance" not in detail["hard_fail_reasons"] for detail in report["case_details"])


def test_unbalanced_dataset_triggers_category_imbalance():
    cases = builder.build_cases(target_per_category=2, difficulty="medium", seed=42)
    cases = cases[:-1]

    report = gate.run_quality_gate(cases)

    assert "category_imbalance" in report["warnings"]
