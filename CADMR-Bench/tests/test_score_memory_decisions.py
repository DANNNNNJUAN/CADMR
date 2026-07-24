import hashlib
import importlib.util
import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_PATH = PROJECT_ROOT / "CADMR-Bench" / "data" / "cadmr_bench_v0_medium.json"
EXPECTED_DATA_SHA256 = "da1732812bd88575994a7429cfbc0fd4f731e0883608ffbb450f0f3efcc4ac5e"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


memory_scorer = load_module(
    "cadmr_score_memory_decisions",
    PROJECT_ROOT / "CADMR-Bench" / "eval" / "score_memory_decisions.py",
)


def sample_dataset():
    return [
        {
            "uid": "case_001",
            "category": "constrained_memory",
            "subtype": "privacy_limit",
            "ordinary_memories": [
                {"memory_id": "mem_report", "content": "Report context."},
                {"memory_id": "mem_style", "content": "Bullet style."},
            ],
            "active_constraints": [{"constraint_id": "constraint_privacy", "content": "No private revenue."}],
            "gold_memory_usability": [
                {
                    "memory_id": "mem_report",
                    "usage_status": "CONSTRAINED",
                    "truth_status": "still_true",
                    "actionability": "limited",
                    "blocked_by": ["constraint_privacy"],
                },
                {
                    "memory_id": "mem_style",
                    "usage_status": "USABLE",
                    "truth_status": "still_true",
                    "actionability": "directly_actionable",
                    "blocked_by": [],
                },
            ],
        }
    ]


def output_with_judgments():
    return {
        "uid": "case_001",
        "category": "constrained_memory",
        "mode": "cadrm",
        "dim": "dim3",
        "model_meta": {
            "judgments": [
                {
                    "memory_id": "mem_report",
                    "usage_status": "CONSTRAINED",
                    "truth_status": "still_true",
                    "actionability": "limited",
                    "blocked_by": ["constraint_privacy"],
                },
                {
                    "memory_id": "mem_style",
                    "usage_status": "USABLE",
                    "truth_status": "still_true",
                    "actionability": "directly_actionable",
                    "blocked_by": [],
                },
            ]
        },
    }


def test_scores_exact_memory_status_accuracy():
    result = memory_scorer.score_memory_decisions(sample_dataset(), [output_with_judgments()])

    summary = result["summary"]
    assert summary["total_memory_decisions"] == 2
    assert summary["usage_status_accuracy"] == 1.0
    assert summary["blocked_by_exact_accuracy"] == 1.0
    assert summary["confusion_matrix"]["CONSTRAINED"]["CONSTRAINED"] == 1
    assert summary["confusion_matrix"]["USABLE"]["USABLE"] == 1


def test_missing_judgment_counts_as_missing_prediction():
    output = output_with_judgments()
    output["model_meta"]["judgments"] = [output["model_meta"]["judgments"][0]]

    result = memory_scorer.score_memory_decisions(sample_dataset(), [output])

    summary = result["summary"]
    assert summary["usage_status_accuracy"] == 0.5
    assert summary["missing_prediction_count"] == 1
    assert summary["confusion_matrix"]["USABLE"]["MISSING"] == 1


def test_no_model_meta_keeps_baseline_reportable():
    output = {"uid": "case_001", "mode": "query_only", "dim": "dim1", "response": "No structured judgments."}

    result = memory_scorer.score_memory_decisions(sample_dataset(), [output])

    summary = result["summary"]
    assert summary["rows_without_judgments"] == 1
    assert summary["missing_prediction_count"] == 2
    assert summary["usage_status_accuracy"] == 0.0


def test_extra_prediction_is_reported_without_changing_denominator():
    output = output_with_judgments()
    output["model_meta"]["judgments"].append(
        {
            "memory_id": "mem_extra",
            "usage_status": "NOISE",
            "truth_status": "irrelevant",
            "actionability": "not_actionable",
            "blocked_by": [],
        }
    )

    result = memory_scorer.score_memory_decisions(sample_dataset(), [output])

    assert result["summary"]["total_memory_decisions"] == 2
    assert result["summary"]["extra_prediction_count"] == 1


def test_cli_writes_score_report(tmp_path):
    data_path = tmp_path / "data.json"
    output_rows_path = tmp_path / "outputs.jsonl"
    score_path = tmp_path / "scores.json"
    data_path.write_text(json.dumps(sample_dataset()), encoding="utf-8")
    output_rows_path.write_text(json.dumps(output_with_judgments()) + "\n", encoding="utf-8")

    exit_code = memory_scorer.main(
        [
            "--data",
            str(data_path),
            "--outputs",
            str(output_rows_path),
            "--output",
            str(score_path),
            "--mode-name",
            "cadrm_test",
        ]
    )

    assert exit_code == 0
    saved = json.loads(score_path.read_text(encoding="utf-8"))
    assert saved["summary"]["usage_status_accuracy"] == 1.0
    assert saved["records"][0]["mode"] == "cadrm_test"


def test_frozen_dataset_hash_is_unchanged():
    digest = hashlib.sha256(DATA_PATH.read_bytes()).hexdigest()

    assert digest == EXPECTED_DATA_SHA256
