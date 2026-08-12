import csv
import hashlib
import json
import subprocess
import sys
import zipfile
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate"
PACKET = RELEASE / "human_review/factor_review"
STAGE1_ZIP = ROOT / "CADMR_Bench_v27_Factor_Reviewer_Stage1.zip"
STAGE2_ZIP = ROOT / "CADMR_Bench_v27_Factor_Reviewer_Stage2.zip"
COMBINED_ZIP = ROOT / "CADMR_Bench_v27_Factor_Reviewer.zip"

STAGE1_FILES = [
    "reviewer_instructions_stage1.md",
    "blinded_noise_cases.json",
    "noise_factor_review.csv",
    "counterpart_stage1_source_factors.csv",
    "review_schema.json",
    "acceptance_policy.md",
    "stage1_return_instructions.md",
]
STAGE2_FILES = [
    "reviewer_instructions_stage2.md",
    "counterpart_stage2_transition_review.csv",
    "suspended_singleton_review.csv",
    "kr17_special_review.csv",
    "exempted_review.csv",
    "review_schema.json",
    "acceptance_policy.md",
    "stage2_return_instructions.md",
]

SUBSTANTIVE_HASHES = {
    "blinded_noise_cases.json": "7466e57d2048226b42aba4e34d2ae313602a431f1baee2d71b9727e7dacf417d",
    "noise_factor_review.csv": "9c74752c94422a33a2c882bfe8d2fb7d111d764b83ef38ef0a6000c7adc07b81",
    "counterpart_stage1_source_factors.csv": "e2fef67e4458ec75e318fdfebee6027b23d7b90fb8cf783f342f6cc1136fa128",
    "counterpart_stage2_transition_review.csv": "aea41467840ccdd9f4b69a321e0d4ace7e13986312a2cd26343747f19cb7bb6a",
    "suspended_singleton_review.csv": "54baf7b7f0dd5f415c5acf260e6c0d81f10481e9e5d72ac107d88f4ddb4af7eb",
    "kr17_special_review.csv": "f30685f6268c4fddf4471bef9b9c22f4d592887a145eae975e0322c6db36347e",
    "exempted_review.csv": "351e983a0f6e48d322f840576e445f897eff2d699fc118b7144c787f58be0daf",
    "sealed_candidate_annotations.json": "4829e7fb2c1062bcf7c190879464d2edd43095b5ad2cd64059fca3db50b6c33f",
    "review_id_mapping.json": "2e913162c2ced88eb568f8ac905b9fdfb59f38470bb92d044913461a1d0feb19",
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_rows(path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def write_rows(path, rows):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def test_stage_archives_are_exactly_separated():
    with zipfile.ZipFile(STAGE1_ZIP) as archive:
        assert archive.namelist() == STAGE1_FILES
    with zipfile.ZipFile(STAGE2_ZIP) as archive:
        assert archive.namelist() == STAGE2_FILES
    sealed = {"sealed_candidate_annotations.json", "review_id_mapping.json"}
    assert sealed.isdisjoint(STAGE1_FILES)
    assert sealed.isdisjoint(STAGE2_FILES)
    assert "counterpart_stage2_transition_review.csv" not in STAGE1_FILES
    assert "noise_factor_review.csv" not in STAGE2_FILES
    assert "counterpart_stage1_source_factors.csv" not in STAGE2_FILES


def test_stage_counts_and_blank_human_fields_are_preserved():
    noise = read_rows(PACKET / "noise_factor_review.csv")
    stage1 = read_rows(PACKET / "counterpart_stage1_source_factors.csv")
    stage2 = read_rows(PACKET / "counterpart_stage2_transition_review.csv")
    singletons = read_rows(PACKET / "suspended_singleton_review.csv")
    kr17 = read_rows(PACKET / "kr17_special_review.csv")
    exempted = read_rows(PACKET / "exempted_review.csv")
    assert (len(noise), len(stage1), len(stage2), len(singletons), len(kr17), len(exempted)) == (
        60,
        24,
        24,
        6,
        1,
        4,
    )
    for row in noise:
        assert all(
            row[field] == ""
            for field in (
                "is_irrelevant",
                "irrelevance_cause",
                "reviewed_validity",
                "reviewed_temporal_status",
                "reviewed_usage_state",
                "evidence_trace",
                "reviewer_confidence",
                "decision",
            )
        )
    for row in stage1:
        assert all(
            row[field] == ""
            for field in (
                "source_memory_factor_decisions_json",
                "source_memory_state_decisions_json",
                "source_evidence_trace",
                "reviewer_confidence",
                "stage1_decision",
            )
        )


def test_substantive_inputs_and_original_combined_zip_are_unchanged():
    for filename, expected in SUBSTANTIVE_HASHES.items():
        assert digest(PACKET / filename) == expected
    assert digest(COMBINED_ZIP) == "7176cb0f166d061bc23f4571536f557ea2272b3f85ace10f36ec72a2e833d060"


def test_lock_template_is_unpopulated_and_combined_zip_is_deprecated():
    record = yaml.safe_load((PACKET / "stage1_lock_record_template.yaml").read_text())
    assert record == {
        "reviewer_id": None,
        "packet_sha256": None,
        "returned_file_paths": [],
        "returned_file_sha256": {},
        "submission_timestamp": None,
        "validation_status": "PENDING",
        "locked": False,
        "lock_timestamp": None,
        "notes": None,
    }
    manifest = yaml.safe_load((PACKET / "internal_distribution_manifest.yaml").read_text())
    assert manifest["visibility"] == "NOT FOR REVIEWER DISTRIBUTION"
    assert manifest["combined_zip"]["status"] == "DEPRECATED_FOR_REVIEW_DISTRIBUTION"


def test_validator_accepts_complete_structural_return_without_mutation(tmp_path):
    noise_rows = read_rows(PACKET / "noise_factor_review.csv")
    for row in noise_rows:
        row.update(
            {
                "is_irrelevant": "YES",
                "irrelevance_cause": "TOPIC",
                "reviewed_validity": "NOT_ASSESSED",
                "reviewed_temporal_status": "NOT_ASSESSED",
                "reviewed_usage_state": "NOISE",
                "evidence_trace": "Visible context evidence recorded for validator test.",
                "reviewer_confidence": "HIGH",
                "decision": "PASS",
            }
        )
    counterpart_rows = read_rows(PACKET / "counterpart_stage1_source_factors.csv")
    for row in counterpart_rows:
        labels = row["source_memory_labels"].split(";")
        row["source_memory_factor_decisions_json"] = json.dumps(
            [
                {
                    "memory_label": label,
                    "relevance": "RELEVANT",
                    "validity": "VALID",
                    "temporal_status": "CURRENT",
                    "actionability": "DIRECT",
                    "constraint_relation": "NONE",
                }
                for label in labels
            ]
        )
        row["source_memory_state_decisions_json"] = json.dumps(
            [{"memory_label": label, "usage_state": "USABLE"} for label in labels]
        )
        row["source_evidence_trace"] = "Visible context evidence recorded for validator test."
        row["reviewer_confidence"] = "HIGH"
        row["stage1_decision"] = "PASS"

    noise_path = tmp_path / "noise_factor_review.csv"
    counterpart_path = tmp_path / "counterpart_stage1_source_factors.csv"
    write_rows(noise_path, noise_rows)
    write_rows(counterpart_path, counterpart_rows)
    before = (digest(noise_path), digest(counterpart_path))
    completed = subprocess.run(
        [
            sys.executable,
            str(PACKET / "validate_stage1_return.py"),
            "--noise",
            str(noise_path),
            "--counterpart",
            str(counterpart_path),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stdout
    assert json.loads(completed.stdout)["validation_status"] == "PASS"
    assert before == (digest(noise_path), digest(counterpart_path))


def test_validator_rejects_current_blank_templates():
    completed = subprocess.run(
        [
            sys.executable,
            str(PACKET / "validate_stage1_return.py"),
            "--noise",
            str(PACKET / "noise_factor_review.csv"),
            "--counterpart",
            str(PACKET / "counterpart_stage1_source_factors.csv"),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 1
    report = json.loads(completed.stdout)
    assert report["validation_status"] == "FAIL"
    assert report["error_count"] > 0


def test_workflow_gates_and_progress_remain_closed():
    tasks = yaml.safe_load((ROOT / "writing/task_registry.yaml").read_text())["tasks"]
    mr7_applied = any(task["task_id"] == "BENCH-T05MR7" and task["status"] in {"IN_PROGRESS", "COMPLETE"} for task in tasks)
    t05n_applied = any(task["task_id"] == "BENCH-T05N" and task["status"] in {"IN_PROGRESS", "COMPLETE"} for task in tasks)
    t05o_applied = any(task["task_id"] == "BENCH-T05O" and task["status"] in {"IN_PROGRESS", "COMPLETE"} for task in tasks)
    release = yaml.safe_load((RELEASE / "release_plan.yaml").read_text())
    assert release["factor_review_status"] == "RE_REVIEW_LOCKED_COUNTERPART_REVISION_REQUIRED"
    assert release["dataset_status"] == "NOT_CREATED"
    assert release["human_review_status"] == ("FACTOR_AND_RUBRIC_LAYERS_COMPLETE" if t05o_applied else "DIM2_RUBRIC_REVIEW_PENDING" if t05n_applied else "FACTOR_LAYER_COMPLETE" if mr7_applied else "ADJUDICATION_LOCKED")
    assert release["experiment_approval"] == "BLOCKED"
    assert next(task for task in tasks if task["task_id"] == "BENCH-T05M")["status"] in {"IN_PROGRESS", "COMPLETE"}
    assert next(task for task in tasks if task["task_id"] == "BENCH-T06")["status"] == "NOT_STARTED"
    assert next(task for task in tasks if task["task_id"] == "BENCH-T05LR2")["task_type"] == "HUMAN_REVIEW_PREPARATION"
    paper = yaml.safe_load((ROOT / "writing/paper_state.yaml").read_text())
    assert paper["overall_progress_percent"] == 20.5
