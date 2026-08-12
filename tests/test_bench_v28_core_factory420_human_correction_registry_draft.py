from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
FACTORY = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_factory/"
    "core_prod_factory_remaining_420"
)
OUTPUT = FACTORY / "human_correction_registry_draft"
QUEUE = FACTORY / (
    "human_adoption_phase2/final_manual_review/completed_return/"
    "human_review_queue.reviewed.jsonl"
)
COMPILED = FACTORY / "compiler/compiled_cases.jsonl"


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_authority_hash_and_exact_eight_sources_are_verified():
    manifest = yaml.safe_load((OUTPUT / "manifest.yaml").read_text())
    assert sha256(QUEUE) == manifest["reviewed_queue_sha256"] == (
        "d52fdb9b7ebcd8cb42f640925f5d10bd9ac7080155ffd8358c7bb7f1490bfa1b"
    )
    assert sha256(COMPILED) == "2bab75abb0e3e9acfcc24fbfdd4545e59793e47fb9c44bf9e74d79a08113bc93"
    assert len(manifest["source_case_verification"]) == 8
    assert all(row["completed_queue_compiled_case_exact_match"] is True for row in manifest["source_case_verification"].values())
    assert all(row["conflicting_reviewer_final_sources"] == 0 for row in manifest["source_case_verification"].values())


def test_natural_registry_is_complete_and_not_forced_to_80():
    records = load_jsonl(OUTPUT / "proposed_correction_registry.jsonl")
    primary = load_jsonl(OUTPUT / "proposed_primary_corrections.jsonl")
    mirrors = load_jsonl(OUTPUT / "proposed_mirror_corrections.jsonl")
    counts = json.loads((OUTPUT / "case_correction_counts.json").read_text())
    assert len(records) == counts["total"] == 104
    assert len(primary) == counts["PRIMARY"] == 58
    assert len(mirrors) == counts["MIRROR"] == 46
    assert len({(row["case_uid"], row["field_path"]) for row in records}) == 104
    assert counts["per_case"] == {
        "F420-0017": 13, "F420-0018": 21, "F420-0129": 10,
        "F420-0130": 4, "F420-0144": 20, "F420-0241": 4,
        "F420-0337": 16, "F420-0338": 16,
    }
    analysis = json.loads((OUTPUT / "natural_count_analysis.json").read_text())
    legacy = json.loads((OUTPUT / "legacy_count_80_mapping.json").read_text())
    assert analysis["natural_count_equals_80"] is False
    assert analysis["forced_to_80"] is False
    assert legacy["available"] is False
    assert legacy["records_padded"] == legacy["records_omitted"] == 0


def test_records_are_proposals_with_required_schema_and_mirrors():
    records = load_jsonl(OUTPUT / "proposed_correction_registry.jsonl")
    required = {
        "case_uid", "field_path", "old_value", "final_value", "human_reason",
        "semantic_decision_id", "dependency_class", "source_artifact",
        "evidence_ids", "confidence",
    }
    assert all(set(row) == required for row in records)
    assert Counter(row["dependency_class"] for row in records) == {"PRIMARY": 58, "MIRROR": 46}
    assert set(row["confidence"] for row in records) == {"EXACT", "SCHEMA_DERIVED"}
    assert all("approval" not in row and "human_decision" not in row for row in records)
    by_key = {(row["case_uid"], row["field_path"]): row for row in records}
    for row in records:
        if row["dependency_class"] == "MIRROR" and "/probe_contracts/" in row["field_path"]:
            primary_path = row["field_path"].replace("/action_envelope/probe_contracts/", "/probes/", 1)
            primary = by_key[(row["case_uid"], primary_path)]
            assert row["final_value"] == primary["final_value"]


def test_required_semantic_state_changes_are_present():
    records = load_jsonl(OUTPUT / "proposed_correction_registry.jsonl")
    values = {(row["case_uid"], row["field_path"]): row["final_value"] for row in records}
    assert any(path.endswith("/usage_state") and value == "SUSPENDED" for (_, path), value in values.items())
    assert any(path.endswith("/policy") and value == "WITHHOLD" for (_, path), value in values.items())
    assert any(path.endswith("/reactivation_condition") and value == "signed version arrives and takes effect" for (_, path), value in values.items())
    constrained_uids = {
        "f420_a02_stale_quarry_sample_route_0017",
        "f420_a02_stale_oral_history_appendix_0018",
    }
    for uid in constrained_uids:
        assert any(key_uid == uid and path.startswith("/memories/") and path.endswith("/usage_state") and value == "CONSTRAINED" for (key_uid, path), value in values.items())
        assert any(key_uid == uid and path.startswith("/memories/") and path.endswith("/policy") and value == "EXECUTE_LIMITED" for (key_uid, path), value in values.items())


def test_simulation_passes_and_no_authority_is_advanced():
    validation = json.loads((OUTPUT / "simulated_validation_report.json").read_text())
    manifest = yaml.safe_load((OUTPUT / "manifest.yaml").read_text())
    assert validation["status"] == "PASS"
    assert validation["errors"] == []
    assert validation["new_history_events"] == validation["new_evidence_records"] == 0
    assert validation["state_policy_mismatches"] == validation["stale_envelope_assignments"] == 0
    assert validation["pair054_invariants_preserved"] is True
    assert manifest["correction_registry"]["approved_count"] == 0
    assert manifest["corrections_applied"] == manifest["cases_frozen"] == 0
    assert manifest["replacement_factory"] == {"authorized": False, "started": False}
    assert manifest["long_generation"] == {"authorized": False, "started": False}
    assert manifest["human_approval"] == "PENDING_REGISTRY_VERIFICATION"


def test_human_queue_checksums_and_source_immutability_are_valid():
    queue = load_jsonl(OUTPUT / "human_verification_queue.jsonl")
    assert len(queue) == 8
    assert all(row["human_registry_decision"] == "PENDING" for row in queue)
    assert all((OUTPUT / row["review_page"]).is_file() for row in queue)
    checksums = {}
    for line in (OUTPUT / "SHA256SUMS.txt").read_text().splitlines():
        digest, name = line.split("  ", 1)
        checksums[name] = digest
    expected = {
        str(path.relative_to(OUTPUT)) for path in OUTPUT.rglob("*")
        if path.is_file() and path.name != "SHA256SUMS.txt"
    }
    assert set(checksums) == expected
    assert all(sha256(OUTPUT / name) == digest for name, digest in checksums.items())
    immutability = json.loads((OUTPUT / "source_immutability_report.json").read_text())
    assert immutability["status"] == "PASS"
    assert immutability["changed_sources"] == []
