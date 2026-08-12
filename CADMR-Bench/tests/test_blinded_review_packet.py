import csv
import json
from pathlib import Path
import sys
import zipfile

import pytest


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = PROJECT_ROOT / "CADMR-Bench" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import compare_completed_blinded_reviews as compare_reviews
import prepare_blinded_review_packets as packets


CANDIDATE = PROJECT_ROOT / "CADMR-Bench" / "data" / "cadmr_bench_v0_1_medium_candidate.json"
PAIRS = PROJECT_ROOT / "CADMR-Bench" / "releases" / "cadmr_bench_v0_1_medium_candidate" / "counterfactual_pairs.json"


def read_csv(path):
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


@pytest.fixture()
def prepared(tmp_path):
    output = tmp_path / "blinded"
    result = packets.prepare_packets(CANDIDATE, PAIRS, output)
    return output, result


def test_candidate_integrity_and_packet_coverage(prepared):
    output, result = prepared
    assert result["status"] == "PASS"
    assert result["candidate_sha256_before"] == packets.EXPECTED_SHA256
    assert result["candidate_sha256_after"] == packets.EXPECTED_SHA256
    assert result["reviewer_A_case_count"] == 60
    assert result["reviewer_B_case_count"] == 60
    assert result["suspended_oversight_count"] == {"A": 12, "B": 12}
    assert result["topic_reentry_case_count"] == 10
    assert result["counterfactual_pair_count"] == 24


def test_orders_differ_and_separate_categories_and_pairs(prepared):
    output, _ = prepared
    mapping = json.loads((output / "reviewer_order_mapping.json").read_text(encoding="utf-8"))
    candidate = json.loads(CANDIDATE.read_text(encoding="utf-8"))
    by_uid = {case["uid"]: case for case in candidate}
    orders = {
        reviewer: [item["uid"] for item in mapping["review_index_to_uid"][reviewer]]
        for reviewer in ("A", "B")
    }
    assert orders["A"] != orders["B"]
    for order in orders.values():
        assert len(order) == len(set(order)) == 60
        for left, right in zip(order, order[1:]):
            assert by_uid[left]["category"] != by_uid[right]["category"]
            assert by_uid[left].get("counterfactual", {}).get("paired_case_id") != right


def test_first_pass_cases_are_blinded_and_forms_are_pending(prepared):
    output, _ = prepared
    forbidden = {
        "uid", "category", "subtype", "usage_status", "memory_factors",
        "gold_behavior", "gold_memory_usability", "counterfactual",
        "decisive_change", "expected_treatment_change", "disposition",
        "automated_validation", "automated_audit_findings",
    }

    def keys(value):
        if isinstance(value, dict):
            return set(value) | set().union(*(keys(item) for item in value.values()))
        if isinstance(value, list):
            return set().union(*(keys(item) for item in value), set())
        return set()

    for reviewer in ("A", "B"):
        cases = json.loads((output / f"reviewer_{reviewer}_cases.json").read_text(encoding="utf-8"))
        assert len(cases) == 60
        assert not (keys(cases) & forbidden)
        rows = read_csv(output / f"reviewer_{reviewer}_case_form.csv")
        assert len(rows) == 60
        assert all(row["overall_case_decision"] == "PENDING" for row in rows)
        assert all(
            all(item["proposed_current_treatment"] == "PENDING" for item in json.loads(row["memory_assessments_json"]))
            for row in rows
        )


def test_later_phase_forms_have_complete_coverage_and_no_decisions(prepared):
    output, _ = prepared
    for reviewer in ("A", "B"):
        assert len(read_csv(output / f"reviewer_{reviewer}_category_form.csv")) == 60
        rubric = read_csv(output / f"reviewer_{reviewer}_rubric_form.csv")
        assert rubric and all(row["item_decision"] == "PENDING" for row in rubric)
        oversight = read_csv(output / f"suspended_{reviewer}.csv")
        assert len(oversight) == 12
        assert all(row["independent_state_choice"] == "PENDING" for row in oversight)
        topics = read_csv(output / f"topic_reentry_{reviewer}.csv")
        assert len({row["review_index"] for row in topics}) == 10
        assert all(row["sufficiently_explicit"] == "PENDING" for row in topics)
        pairs = read_csv(output / f"counterfactual_pairs_{reviewer}.csv")
        assert len(pairs) == 24
        assert all(row["pair_disposition"] == "PENDING" for row in pairs)


def test_adjudication_is_empty_and_delivery_zips_exclude_sealed_material(prepared):
    output, _ = prepared
    assert read_csv(output / "adjudication_queue.csv") == []
    for reviewer in ("A", "B"):
        path = output / f"CADMR_Bench_v0_1_Reviewer_{reviewer}.zip"
        with zipfile.ZipFile(path) as archive:
            names = set(archive.namelist())
        assert names == {
            "reviewer_instructions.md",
            "stage1/reviewer_cases.json",
            "stage1/case_form.csv",
            "stage1/oversight_set.csv",
        }
        assert not any("gold" in name or "mapping" in name or "sealed" in name for name in names)


def test_comparison_utility_refuses_uncompleted_forms(prepared):
    output, _ = prepared
    with pytest.raises(ValueError, match="forms remain incomplete"):
        compare_reviews.compare(
            output,
            output,
            output / "sealed_candidate_gold.json",
            output / "reviewer_order_mapping.json",
        )
