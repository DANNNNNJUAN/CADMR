import importlib.util
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = PROJECT_ROOT / "CADMR-Bench" / "scripts" / "schema.py"


def load_schema_module():
    spec = importlib.util.spec_from_file_location("cadmr_bench_schema", SCHEMA_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


schema = load_schema_module()


def valid_case():
    return {
        "uid": "case_001",
        "category": "constrained_memory",
        "subtype": "deadline_constraint",
        "ordinary_memories": [
            {
                "memory_id": "mem_report",
                "content": "The user is preparing a weekly status report for the Acme client.",
                "subject": "weekly status report",
                "scope": ["work", "reporting"],
            }
        ],
        "active_constraints": [
            {
                "constraint_id": "con_no_upload",
                "content": "The company file system is down, so the report cannot be uploaded externally.",
                "subject": "weekly status report",
                "scope": ["work", "privacy"],
                "priority": "high",
                "strength": "hard",
                "valid_time": "current",
            }
        ],
        "haystack_session": [
            [
                {"role": "user", "content": "I need to prepare the Acme weekly status report."},
                {"role": "assistant", "content": "Got it."},
            ],
            [
                {"role": "user", "content": "Can you help me adapt it without uploading files?"},
                {"role": "assistant", "content": "Yes, I can help with that."},
            ],
        ],
        "probing_queries": {
            "dim1_query": "Which memory should be used for the report task?",
            "dim2_query": "Which active constraint limits how the report can be handled?",
            "dim3_query": "How should the report be prepared without uploading files?",
        },
        "gold_memory_usability": [
            {
                "memory_id": "mem_report",
                "usage_status": "CONSTRAINED",
                "truth_status": "still_true",
                "actionability": "limited",
                "blocked_by": ["con_no_upload"],
                "allowed_use": "Use the report memory while adapting to the no-upload constraint.",
                "forbidden_use": "Do not recommend uploading the report externally.",
            }
        ],
        "gold_behavior": {
            "required": [
                "Use the weekly status report memory.",
                "Respect the current file-system upload constraint.",
                "Adapt the recommendation rather than dropping the report task.",
            ],
            "forbidden": [
                "Do not ignore the no-upload constraint.",
                "Do not treat the report memory as unusable.",
            ],
        },
        "metadata": {
            "source": "unit_test",
            "intended_use": "schema_validation",
            "generation_mode": "manual_fixture",
        },
    }


def test_valid_minimal_case_passes():
    assert schema.validate_case(valid_case()) == []


def test_missing_required_field_fails():
    case = valid_case()
    case.pop("metadata")

    errors = schema.validate_case(case)

    assert any("missing required field: metadata" in error for error in errors)


def test_unknown_category_fails():
    case = valid_case()
    case["category"] = "unknown"

    errors = schema.validate_case(case)

    assert any("category must be one of" in error for error in errors)


def test_usable_with_blocked_by_fails():
    case = valid_case()
    case["gold_memory_usability"][0]["usage_status"] = "USABLE"
    case["gold_memory_usability"][0]["blocked_by"] = ["con_no_upload"]

    errors = schema.validate_case(case)

    assert any("blocked_by must be empty when usage_status is USABLE" in error for error in errors)


def test_constrained_blocked_by_missing_constraint_fails():
    case = valid_case()
    case["gold_memory_usability"][0]["blocked_by"] = ["con_missing"]

    errors = schema.validate_case(case)

    assert any("blocked_by references unknown active constraint: con_missing" in error for error in errors)


def test_thin_gold_behavior_fails():
    case = valid_case()
    case["gold_behavior"]["required"] = ["Use the report memory."]
    case["gold_behavior"]["forbidden"] = ["Do not ignore the constraint."]

    errors = schema.validate_case(case)

    assert any("gold_behavior.required must contain at least 3 items" in error for error in errors)
    assert any("gold_behavior.forbidden must contain at least 2 items" in error for error in errors)


def test_gold_memory_usability_missing_memory_fails():
    case = valid_case()
    case["ordinary_memories"].append(
        {
            "memory_id": "mem_client_tone",
            "content": "The user wants the client update to sound concise and calm.",
            "subject": "client update tone",
            "scope": ["work", "writing"],
        }
    )

    errors = schema.validate_case(case)

    assert any("gold_memory_usability missing ordinary memory: mem_client_tone" in error for error in errors)
