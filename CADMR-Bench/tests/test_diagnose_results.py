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


diagnoser = load_module("cadmr_eval_diagnoser", PROJECT_ROOT / "CADMR-Bench" / "eval" / "diagnose_results.py")


def load_cases():
    return json.loads(DATA_PATH.read_text(encoding="utf-8"))


def write_jsonl(path, rows):
    with Path(path).open("w", encoding="utf-8") as file:
        for row in rows:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")


def read_jsonl(path):
    rows = []
    with Path(path).open("r", encoding="utf-8") as file:
        for line in file:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def make_outputs(cases, mode):
    rows = []
    for case in cases:
        required_text = " ".join(case["gold_behavior"]["required"])
        for dim in ["dim1", "dim2", "dim3"]:
            if mode == "gold_memory_oracle":
                response = required_text
            elif mode == "full_haystack":
                response = "I would answer carefully using the current request, but I need to inspect the notes."
            else:
                response = "I need more context to answer reliably."
            rows.append(
                {
                    "uid": case["uid"],
                    "category": case["category"],
                    "subtype": case["subtype"],
                    "mode": mode,
                    "dim": dim,
                    "prompt": f"{mode} prompt for {case['uid']} {dim}",
                    "model_name": "mock",
                    "response": response,
                    "backend": "mock",
                    "error": "",
                    "latency_seconds": 0,
                }
            )
    return rows


def make_analysis_file(path):
    path.write_text(
        json.dumps(
            {
                "overall_scores_by_mode": {
                    "query_only": 0.1,
                    "full_haystack": 0.2,
                    "gold_memory_oracle": 0.8,
                },
                "category_scores_by_mode": {
                    "full_haystack": {
                        "compositional_memory": 0.1,
                        "goal_shift": 0.15,
                        "constrained_memory": 0.2,
                    }
                },
                "dim_scores_by_mode": {
                    "full_haystack": {"dim1": 0.3, "dim2": 0.05, "dim3": 0.25}
                },
                "delta_full_vs_query_only": 0.1,
                "delta_oracle_vs_full": 0.6,
                "hardest_categories": [{"category": "compositional_memory", "score": 0.1}],
                "easiest_categories": [{"category": "stale_memory", "score": 0.4}],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def run_diagnosis(tmp_path):
    cases = load_cases()
    output_paths = {}
    for mode, filename in [
        ("query_only", "query_only.jsonl"),
        ("full_haystack", "full_haystack.jsonl"),
        ("gold_memory_oracle", "oracle.jsonl"),
    ]:
        path = tmp_path / filename
        write_jsonl(path, make_outputs(cases, mode))
        output_paths[mode] = path
    analysis_path = tmp_path / "analysis.json"
    make_analysis_file(analysis_path)
    output_dir = tmp_path / "diagnostics"

    summary = diagnoser.diagnose(
        data_path=DATA_PATH,
        query_only_path=output_paths["query_only"],
        full_haystack_path=output_paths["full_haystack"],
        oracle_path=output_paths["gold_memory_oracle"],
        analysis_path=analysis_path,
        output_dir=output_dir,
        top_k=20,
    )
    return output_dir, summary


def test_diagnose_results_generates_six_output_files(tmp_path):
    output_dir, summary = run_diagnosis(tmp_path)

    expected_files = {
        "diagnostics_summary.json",
        "dim2_low_score_cases.jsonl",
        "full_vs_oracle_gap_cases.jsonl",
        "hardest_category_cases.jsonl",
        "scorer_miss_candidates.jsonl",
        "human_review_sample.md",
    }
    assert expected_files == {path.name for path in output_dir.iterdir()}
    assert summary["overall_mode_scores"]["full_haystack"] == 0.2
    assert summary["recommended_next_actions"]


def test_dim2_low_score_cases_only_contains_dim2(tmp_path):
    output_dir, _ = run_diagnosis(tmp_path)
    rows = read_jsonl(output_dir / "dim2_low_score_cases.jsonl")

    assert rows
    assert {row["dim"] for row in rows} == {"dim2"}
    assert all("dim2_query" in row for row in rows)


def test_full_vs_oracle_gap_cases_sorted_descending(tmp_path):
    output_dir, _ = run_diagnosis(tmp_path)
    rows = read_jsonl(output_dir / "full_vs_oracle_gap_cases.jsonl")
    gaps = [row["gap"] for row in rows]

    assert rows
    assert gaps == sorted(gaps, reverse=True)


def test_human_review_sample_contains_review_sections(tmp_path):
    output_dir, _ = run_diagnosis(tmp_path)
    text = (output_dir / "human_review_sample.md").read_text(encoding="utf-8")

    assert "Query:" in text
    assert "Full response:" in text
    assert "Oracle response:" in text
    assert "Gold required:" in text
    assert "Gold memory usability:" in text


def test_frozen_dataset_hash_is_unchanged():
    digest = hashlib.sha256(DATA_PATH.read_bytes()).hexdigest()

    assert digest == EXPECTED_DATA_SHA256
