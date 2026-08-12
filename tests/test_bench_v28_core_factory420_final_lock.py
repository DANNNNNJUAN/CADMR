import hashlib
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate"
OUTPUT = RELEASE / "final_lock_attempt"


def load_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def sha256(path: Path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_pair016_authority_and_exact_changes():
    authority = json.loads((OUTPUT / "authority/pair016_human_authority.json").read_text())
    assert authority["queue_sha256"] == "e1dee9f746a6982759929026b950d50b223017b04ae4addc62a2d97072c47cc8"
    assert authority["decision"] == "CORRECT_AND_CONFIRM"
    assert authority["atomic"] is True and authority["pending"] == 0
    changes = load_jsonl(OUTPUT / "corrections/authorized_field_changes_4.jsonl")
    assert len(changes) == 4
    assert sum(row["change_class"] == "AUTHORIZED_PROMPT_TEXT" for row in changes) == 2
    assert sum(row["change_class"] == "AUTHORIZED_CRITERION_TEXT" for row in changes) == 1
    assert sum(row["change_class"] == "AUTHORIZED_ENVELOPE_MIRROR" for row in changes) == 1


def test_dependency_rebuild_and_pair_validation_pass():
    rebuilds = load_jsonl(OUTPUT / "corrections/criterion_id_rebuild_map.jsonl")
    assert len(rebuilds) == 1
    row = rebuilds[0]
    assert row["old_criterion_id"] != row["new_criterion_id"]
    assert row["probe_reference_rebuilt"] is True
    assert row["envelope_reference_rebuilt"] is True
    assert row["orphaned_criterion_ids"] == 0
    correction = json.loads((OUTPUT / "corrections/correction_validation_report.json").read_text())
    assert correction["authorized_field_changes"] == 4
    assert correction["unauthorized_field_changes"] == 0
    assert correction["new_history_events"] == correction["new_evidence_items"] == 0
    pair = json.loads((OUTPUT / "validation/pair016_validation_report.json").read_text())
    assert pair["status"] == "PASS"
    assert all(value == 0 for key, value in pair.items() if key not in {"status", "reviewer_added_core_evidence"})
    assert pair["reviewer_added_core_evidence"] == 0


def test_factory_prelock_composition_and_exact_blockers():
    composition = json.loads((OUTPUT / "validation/factory_composition_prelock_report.json").read_text())
    assert composition["factory_records"] == composition["unique_production_slots"] == 420
    assert composition["unresolved_slots"] == composition["duplicate_slots"] == 0
    assert composition["pair_groups"] == 72
    assert composition["paired_records"] == 144
    assert composition["unpaired_records"] == 276
    assert composition["categories"] == {
        "compositional_memory": 70, "constrained_memory": 70, "goal_shift": 70,
        "stale_memory": 70, "subject_referent_shift": 70, "topic_reentry": 70,
    }
    failures = load_jsonl(OUTPUT / "validation/factor_state_policy_failures.jsonl")
    assert {row["slot_id"] for row in failures} == {"F420-0269", "F420-0270"}
    assert {row["memory_id"] for row in failures} == {
        "A1-M0269-OTHER", "A1-M0269-BARRIER", "A1-M0270-OTHER",
    }


def test_fail_closed_without_locked_release():
    manifest = yaml.safe_load((OUTPUT / "manifest.yaml").read_text())
    assert manifest["task_status"] == "REVISION_REQUIRED"
    assert manifest["factory"]["locked"] is False
    assert manifest["core480"]["locked"] is False
    assert manifest["locked_factory_output_created"] is False
    assert manifest["locked_core_output_created"] is False
    for key in (
        "long_generation_started", "evaluator_modified", "experiments_run", "results_modified",
        "citations_modified", "bibliography_modified", "manuscript_modified",
        "human_approval_fabricated",
    ):
        assert manifest[key] is False


def test_source_immutability_and_checksums():
    queue = RELEASE / (
        "production_factory/core_prod_factory_remaining_420/pair016_owner_seeded_final/"
        "human_review/human_review_queue.jsonl"
    )
    frozen = RELEASE / (
        "production_factory/core_prod_factory_remaining_420/pair016_owner_seeded_final/"
        "integration/combined_frozen_cases_418.jsonl"
    )
    assert sha256(queue) == "e1dee9f746a6982759929026b950d50b223017b04ae4addc62a2d97072c47cc8"
    assert sha256(frozen) == "278c84319d1a87b5db38a7be9720136bab121372252477b8dbd59270ecd18a15"
    immutability = json.loads((OUTPUT / "source_immutability_report.json").read_text())
    assert immutability["source_files_modified"] == 0
    assert immutability["protected_files_modified"] == 0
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
