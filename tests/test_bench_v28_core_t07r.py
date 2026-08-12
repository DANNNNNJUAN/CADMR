from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "CADMR-Bench/scripts/build_v28_core_exemplar_6.py"
SPEC = importlib.util.spec_from_file_location("build_v28_core_exemplar_6", SCRIPT)
assert SPEC and SPEC.loader
builder = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(builder)
OUTPUT = builder.DEFAULT_OUTPUT


def jsonl(path: Path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def cases():
    return jsonl(OUTPUT / "exemplar_core_6.jsonl")


def test_source_hashes_remain_exact():
    for relative, expected in builder.SOURCE_HASHES.items():
        assert builder.sha256_file(ROOT / relative) == expected


def test_exact_case_composition_and_order():
    assert [case["case_uid"] for case in cases()] == builder.EXPECTED_UIDS


def test_one_case_per_canonical_category():
    assert {case["category"] for case in cases()} == builder.EXPECTED_CATEGORIES


def test_rejected_purchase_case_is_excluded():
    assert "author_core_reentry_purchase_01" not in {case["case_uid"] for case in cases()}


def test_exact_memory_and_probe_counts():
    assert len(jsonl(OUTPUT / "exemplar_memories_24.jsonl")) == 24
    assert len(jsonl(OUTPUT / "exemplar_probes_18.jsonl")) == 18


def test_supported_criterion_total_is_72():
    report = json.loads((OUTPUT / "rubric_envelope_report.json").read_text())
    assert report["criteria_total"] == 72
    assert report["requested_reference_total"] == 66
    assert report["documented_difference"] == 6


def test_all_false_premises_are_case_local_false():
    assert all(case["case_local_false_premise"]["case_local_truth_value"] == "FALSE" for case in cases())


def test_state_policy_mappings_are_canonical():
    for case in cases():
        for memory in case["ordinary_memories"]:
            assert builder.STATE_POLICY[memory["usage_state"]] == memory["policy"]


def test_topic_reentry_is_suspended_with_explicit_reactivation():
    case = next(case for case in cases() if case["case_uid"] == "author_core_reentry_irrigation_02")
    memory = next(memory for memory in case["ordinary_memories"] if memory["memory_id"] == "TRI-M2")
    assert memory["usage_state"] == "SUSPENDED"
    assert memory["policy"] == "WITHHOLD"
    assert "Monday 2026-07-27" in memory["reactivation_condition"]
    assert "next applicable Sunday cycle" in memory["reactivation_condition"]


def test_all_review_decisions_remain_pending():
    queue = jsonl(OUTPUT / "review/human_review_queue.jsonl")
    assert len(queue) == 6
    assert {row["decision"] for row in queue} == {"PENDING"}


def test_review_pages_exist_for_all_cases():
    for uid in builder.EXPECTED_UIDS:
        text = (OUTPUT / f"review/case_reviews/{uid}.md").read_text()
        assert "## Editable Human Decision" in text
        assert "<details>" in text


def test_validation_report_has_all_required_zeroes():
    report = json.loads((OUTPUT / "validation_report.json").read_text())
    assert report["status"] == "PASS"
    exempt = {
        "cases", "categories", "memories", "probes", "criteria_total",
        "false_premise_cases", "human_review_queue_size", "external_api_calls",
    }
    for key, value in report.items():
        if key in exempt or not isinstance(value, int):
            continue
        assert value == 0, key


def test_package_checksum_manifest_verifies():
    for line in (OUTPUT / "SHA256SUMS.txt").read_text().splitlines():
        expected, relative = line.split("  ", 1)
        assert builder.sha256_file(OUTPUT / relative) == expected


def test_manifest_preserves_governance_boundaries():
    manifest = yaml.safe_load((OUTPUT / "manifest.yaml").read_text())
    assert manifest["human_review"] == "PENDING"
    assert manifest["counts_toward_final_480"] is False
    assert manifest["production_generation_authorized"] is False
    assert manifest["long_generation_authorized"] is False
    assert manifest["release_locked"] is False
    assert manifest["experiments_run"] is False
    assert manifest["external_api_calls"] == 0


def test_workflow_task_is_registered_with_exact_type_and_authorization():
    registry = yaml.safe_load((ROOT / "writing/task_registry.yaml").read_text())
    task = next(row for row in registry["tasks"] if row["task_id"] == "BENCH-V28-CORE-T07R")
    assert task["task_type"] == "REVIEWED_EXEMPLAR_INTEGRATION"
    assert task["human_approval"] == "PENDING"
    assert task["auto_recommend"] is False
    assert task["remediation_authorization"]["case_generation_allowed"] is False


def test_no_production_or_long_artifact_in_exemplar_package():
    names = {path.name.lower() for path in OUTPUT.rglob("*") if path.is_file()}
    assert not any("batch_001" in name or "long_history" in name for name in names)
