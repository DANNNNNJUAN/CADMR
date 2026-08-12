import csv
import json
import re
from pathlib import Path

import yaml

from scripts import paper_workflow


ROOT = Path(__file__).resolve().parents[1]
SECTION = ROOT / "writing/sections/03_cadmr_bench/section_draft.md"
RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_release_v3"


def test_bench_write_t01r_contract_and_artifacts_are_complete():
    registry = yaml.safe_load((ROOT / "writing/task_registry.yaml").read_text())
    tasks = registry["tasks"]
    task = next(item for item in tasks if item["task_id"] == "BENCH-WRITE-T01R")
    assert task["dependencies"] == ["BENCH-T06R3", "EVAL-T01R"]
    assert task["human_approval"] == "PENDING"
    assert paper_workflow.benchmark_section_completion_issues(task, tasks, ROOT) == []


def test_bench_write_t01r_completion_does_not_approve_section():
    assert paper_workflow.BENCH_WRITE_T01R_OWNER_DECISION
    assert "approve the section" in paper_workflow.BENCH_WRITE_T01R_OWNER_DECISION
    sections = yaml.safe_load((ROOT / "writing/section_registry.yaml").read_text())["sections"]
    section = next(item for item in sections if item["section_id"] == "03_cadmr_bench")
    assert section["status"] in {
        "WORKING_DRAFT_COMPLETE", "TASK_DRAFTING", "HUMAN_REVIEW_PENDING",
        "FIVE_SUBSECTION_REVISION_COMPLETE", "READY_FOR_HUMAN_APPROVAL",
        "WORKING_DRAFT_APPROVED"
    }
    assert section["human_approval"] in {"PENDING", "WORKING_DRAFT_APPROVED"}
    assert section["working_draft_approval"] in {"PENDING", "APPROVED"}
    assert section["final_approval"] == "PENDING"
    assert section["overleaf_ready"] is False


def test_section_statistics_match_locked_release_and_csv_tables():
    stats = json.loads((RELEASE / "release_statistics.json").read_text())
    report = json.loads(
        (ROOT / "writing/sections/03_cadmr_bench/statistics_consistency_report.json").read_text()
    )
    assert report["status"] == "PASS"
    assert report["mismatch_count"] == 0
    assert report["checks"]["total_cases"] == stats["summary"]["total_cases"] == 144
    assert report["checks"]["memory_annotations"] == stats["summary"]["memory_annotations"] == 351
    table = ROOT / "writing/sections/03_cadmr_bench/tables/table_memory_policy_distribution.csv"
    with table.open(newline="", encoding="utf-8") as handle:
        rows = {row["policy_mode"]: int(row["count"]) for row in csv.DictReader(handle)}
    assert rows == stats["memory"]["policy_modes"] == report["checks"]["policy_counts"]


def test_current_section_terminology_claim_boundaries_and_word_count():
    text = SECTION.read_text(encoding="utf-8")
    prose = "\n".join(
        line for line in text.splitlines()
        if not line.startswith("#") and not line.lstrip().startswith("|")
    )
    words = re.findall(r"\b[\w’-]+\b", prose)
    assert 1900 <= len(words) <= 2200
    assert len(re.findall(r"^## ", text, flags=re.MULTILINE)) == 5
    assert len(re.findall(r"^\|.*\|\n\|[-:| ]+\|", text, flags=re.MULTILINE)) == 3
    forbidden = [
        "Dim1 Accuracy", "Dim2 Accuracy", "Dim3 Accuracy", "Overall average",
        "three evaluation dimensions", "dimension-weighted score",
        "Policy Mode Macro-F1", "first benchmark", "only benchmark",
        "state-of-the-art",
    ]
    assert all(term not in text for term in forbidden)
    internal = [
        "locked release", "final v3 semantics", "locked-authority restoration",
        "remediation", "pending gate", "internal release candidate",
        "evaluator is not yet implemented", "experiments remain blocked",
    ]
    assert all(term.lower() not in text.lower() for term in internal)
    assert "Formal metric definitions and evaluator implementation are provided in the Experimental Setup section." in text


def test_section_preview_has_balanced_braces_and_no_markdown_citations():
    tex = (ROOT / "overleaf_preview/sections/03_cadmr_bench.tex").read_text()
    assert "INTERNAL PREVIEW - NOT FOR SUBMISSION" in tex
    assert not paper_workflow.MARKDOWN_CITATION_PATTERN.search(tex)
    depth = 0
    escaped = False
    for char in tex:
        if char == "\\":
            escaped = not escaped
            continue
        if char == "{" and not escaped:
            depth += 1
        elif char == "}" and not escaped:
            depth -= 1
            assert depth >= 0
        escaped = False
    assert depth == 0
    assert tex.count("\\begin{longtable}") == tex.count("\\end{longtable}")
    inputs = re.findall(r"\\input\{tables/([^}]+)\}", tex)
    assert len(inputs) == 3
    for name in inputs:
        assert (ROOT / "overleaf_preview/tables" / name).exists()
        assert (ROOT / "writing/sections/03_cadmr_bench/tables" / name.replace(".tex", ".csv")).exists()


def test_bench_write_t02r_contract_and_artifacts_are_ready():
    registry = yaml.safe_load((ROOT / "writing/task_registry.yaml").read_text())
    tasks = registry["tasks"]
    task = next(item for item in tasks if item["task_id"] == "BENCH-WRITE-T02R")
    assert task["dependencies"] == ["BENCH-WRITE-T01R", "BENCH-T06R3", "EVAL-T01R"]
    assert task["human_approval"] == "PENDING"
    assert paper_workflow.benchmark_section_completion_issues(task, tasks, ROOT) == []


def test_five_subsection_main_tables_match_release_statistics():
    stats = json.loads((RELEASE / "release_statistics.json").read_text())
    table = ROOT / "writing/sections/03_cadmr_bench/tables/table_composition_review_main.csv"
    rows = list(csv.DictReader(table.open(newline="", encoding="utf-8")))
    by_measure = {row["Measure"]: row["Count"] for row in rows}
    summary = stats["summary"]
    assert by_measure["Memory annotations / single-state / mixed-state"] == (
        f"{summary['memory_annotations']} / {summary['single_state_cases']} / {summary['mixed_state_cases']}"
    )
    review = stats["human_review"]
    assert by_measure["Confirmed as proposed / corrected and confirmed / rejected"] == (
        f"{review['base_confirmed_as_proposed']} / {review['base_directly_corrected']} / {review['rejected']}"
    )
