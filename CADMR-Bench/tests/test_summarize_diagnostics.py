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


summarizer = load_module(
    "cadmr_eval_diagnostics_summarizer",
    PROJECT_ROOT / "CADMR-Bench" / "eval" / "summarize_diagnostics.py",
)


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def write_jsonl(path, rows):
    with path.open("w", encoding="utf-8") as file:
        for row in rows:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")


def make_diagnostics_dir(tmp_path):
    diagnostics_dir = tmp_path / "diagnostics"
    diagnostics_dir.mkdir()
    write_json(
        diagnostics_dir / "diagnostics_summary.json",
        {
            "overall_mode_scores": {
                "query_only": 0.1,
                "full_haystack": 0.2,
                "gold_memory_oracle": 0.4,
            },
            "dim_scores_by_mode": {"full_haystack": {"dim2": 0.05}},
            "category_scores_by_mode": {"full_haystack": {"compositional_memory": 0.1}},
            "dim2_full_haystack_average": 0.05,
            "top_gap_average": 0.3,
            "failure_type_counts": {"over_accepts_false_premise": 2},
            "gap_reason_counts": {"retrieval_or_memory_selection_failure": 1},
            "hardest_categories": [{"category": "compositional_memory", "score": 0.1}],
            "easiest_categories": [{"category": "topic_reentry", "score": 0.3}],
            "scorer_miss_candidate_count": 1,
            "recommended_next_actions": ["improve scorer or add human judge"],
        },
    )
    dim2_row = {
        "uid": "case_dim2",
        "category": "constrained_memory",
        "subtype": "constraint",
        "dim": "dim2",
        "dim2_query": "What should be resisted?",
        "full_response": "Use the note directly.",
        "oracle_response": "Use it only within the current limit.",
        "likely_failure_type": "over_accepts_false_premise",
    }
    gap_row = {
        "uid": "case_gap",
        "category": "goal_shift",
        "subtype": "audience_shift",
        "dim": "dim1",
        "query": "What goal applies?",
        "full_response": "Use the old goal.",
        "oracle_response": "Use the current goal.",
        "gap": 0.6,
        "likely_gap_reason": "retrieval_or_memory_selection_failure",
    }
    hard_rows = [
        {
            "uid": f"hard_{category}",
            "category": category,
            "subtype": "hard",
            "dim": "dim3",
            "query": "What should be done?",
            "full_response": "A partial answer.",
            "score": 0.0,
            "failure_notes": ["no required behavior matched by rule scorer"],
        }
        for category in ["compositional_memory", "goal_shift", "constrained_memory"]
    ]
    scorer_row = {
        "uid": "case_scorer",
        "category": "stale_memory",
        "subtype": "update",
        "dim": "dim1",
        "query": "Which memory is current?",
        "full_response": "The newer detail should drive the answer.",
    }
    write_jsonl(diagnostics_dir / "dim2_low_score_cases.jsonl", [dim2_row])
    write_jsonl(diagnostics_dir / "full_vs_oracle_gap_cases.jsonl", [gap_row])
    write_jsonl(diagnostics_dir / "hardest_category_cases.jsonl", hard_rows)
    write_jsonl(diagnostics_dir / "scorer_miss_candidates.jsonl", [scorer_row])
    (diagnostics_dir / "human_review_sample.md").write_text("# sample\n\nQuery:\n...", encoding="utf-8")
    return diagnostics_dir


def test_summarize_diagnostics_writes_markdown_report(tmp_path):
    diagnostics_dir = make_diagnostics_dir(tmp_path)
    output_path = diagnostics_dir / "diagnostics_report.md"

    summarizer.summarize_diagnostics(diagnostics_dir, output_path)

    text = output_path.read_text(encoding="utf-8")
    assert "# CADMR-Bench Diagnostics Report" in text
    assert "## Executive Summary" in text
    assert "## Dim2 Premise Resistance Diagnosis" in text
    assert "## Full vs Oracle Gap Diagnosis" in text
    assert "## Scorer Reliability" in text


def test_frozen_dataset_hash_is_unchanged():
    digest = hashlib.sha256(DATA_PATH.read_bytes()).hexdigest()

    assert digest == EXPECTED_DATA_SHA256
