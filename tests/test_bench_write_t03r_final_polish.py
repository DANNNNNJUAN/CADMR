import json
import re
from pathlib import Path

import yaml

from scripts import paper_workflow


ROOT = Path(__file__).resolve().parents[1]
SECTION = ROOT / "writing/sections/03_cadmr_bench/section_draft.md"
RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_release_v3"


def _prose_words(text: str) -> int:
    prose = "\n".join(
        line for line in text.splitlines()
        if not line.startswith("#") and not line.lstrip().startswith("|")
    )
    return len(re.findall(r"\b[\w’-]+\b", prose))


def test_t03r_contract_is_registered_and_owner_scoped():
    registry = yaml.safe_load((ROOT / "writing/task_registry.yaml").read_text())
    tasks = registry["tasks"]
    task = next(item for item in tasks if item["task_id"] == "BENCH-WRITE-T03R")
    assert task["task_type"] == "SECTION_EDITORIAL_REVISION"
    assert task["dependencies"] == ["BENCH-WRITE-T02R", "BENCH-T06R3", "EVAL-T01R"]
    assert task["human_approval"] == "PENDING"
    assert "may not modify the dataset" in task["owner_authorization"]


def test_final_section_structure_word_count_and_targeted_revisions():
    text = SECTION.read_text(encoding="utf-8")
    assert re.findall(r"^## (3\.\d+ .+)$", text, flags=re.MULTILINE) == [
        "3.1 Task Formulation and Memory Usability",
        "3.2 Benchmark Construction",
        "3.3 Probe and Counterpart Design",
        "3.4 Compositional Action-Envelope Evaluation",
        "3.5 Dataset Statistics and Quality Control",
    ]
    assert 1900 <= _prose_words(text) <= 2100
    assert len(re.findall(r"^\|.*\|\n\|[-:| ]+\|", text, flags=re.MULTILINE)) == 3
    required = [
        "The five factors jointly determine a per-memory usage state, which in turn defines the corresponding behavioral policy.",
        "CADMR does not require systems to expose this internal representation.",
        "Response-only systems are evaluated through structured judgments of their behavioral envelopes and per-memory treatments",
        "For validity and temporal status, `NOT_ASSESSED` indicates",
        "within an explicitly delimited scope",
        "Each case includes shared criteria that apply across probes and probe-specific criteria",
        "These measures separate exact compliance from diagnostic credit.",
        "The benchmark specification is independent of any particular model, judge, or inference procedure.",
    ]
    assert all(phrase in text for phrase in required)
    forbidden = [
        "The factor combination resolves to a per-memory usage state and behavioral policy.",
        "within the active restriction or exception",
        "evaluator is not yet implemented",
        "experiments remain blocked",
        "pending gate",
        "remediation",
        "first benchmark",
        "state-of-the-art",
    ]
    assert all(phrase.lower() not in text.lower() for phrase in forbidden)


def test_final_section_preserves_scientific_boundaries():
    text = SECTION.read_text(encoding="utf-8")
    assert "**Validity** asks whether its propositional content remains supported" in text
    assert "**Temporal status** locates that content in the interaction timeline" in text
    assert "For validity and temporal status, `NOT_ASSESSED` indicates" in text
    assert "governed by an exemption that applies only to a particular use" in text
    assert "`CONSTRAINED` preserves an explicit boundary while permitting useful limited action" in text
    assert "`SUSPENDED` is stronger" in text
    assert "Formal metric definitions and evaluator implementation are provided in the Experimental Setup section." in text
    assert "These totals describe benchmark composition rather than system performance." in text


def test_final_numerical_and_table_reports_pass():
    stats = json.loads((RELEASE / "release_statistics.json").read_text())
    numerical = json.loads(
        (ROOT / "writing/sections/03_cadmr_bench/final_numerical_consistency_report.json").read_text()
    )
    tables = json.loads(
        (ROOT / "writing/sections/03_cadmr_bench/final_table_consistency_report.json").read_text()
    )
    assert numerical["status"] == "PASS"
    assert numerical["mismatch_count"] == 0
    assert numerical["checks"]["total_cases"] == stats["summary"]["total_cases"] == 144
    assert numerical["checks"]["memory_annotations"] == stats["summary"]["memory_annotations"] == 351
    assert numerical["checks"]["suspended_annotations"] == stats["coverage"]["suspended_annotations"] == 19
    assert tables["status"] == "PASS"
    assert tables["main_text_table_count"] == 3
    assert tables["mismatch_count"] == 0


def test_final_preview_and_human_approval_artifacts_match():
    approval = ROOT / "writing/sections/03_cadmr_bench/section_human_approval_version.md"
    assert approval.read_text(encoding="utf-8") == SECTION.read_text(encoding="utf-8")
    assert (ROOT / "writing/sections/03_cadmr_bench/final.md").read_text(encoding="utf-8") == SECTION.read_text(encoding="utf-8")
    assert (ROOT / "writing/sections/03_cadmr_bench/merged_draft.md").read_text(encoding="utf-8") == SECTION.read_text(encoding="utf-8")
    tex = (ROOT / "overleaf_preview/sections/03_cadmr_bench.tex").read_text(encoding="utf-8")
    assert "INTERNAL PREVIEW - NOT FOR SUBMISSION" in tex
    assert tex.count("\\input{tables/") == 3
    assert not paper_workflow.MARKDOWN_CITATION_PATTERN.search(tex)


def test_t03r_human_review_approves_only_the_working_draft():
    sections = yaml.safe_load((ROOT / "writing/section_registry.yaml").read_text())["sections"]
    section = next(item for item in sections if item["section_id"] == "03_cadmr_bench")
    approval_task = next(item for item in yaml.safe_load((ROOT / "writing/task_registry.yaml").read_text())["tasks"] if item["task_id"] == "BENCH-T10")
    if approval_task["status"] == "COMPLETE":
        assert section["status"] == "WORKING_DRAFT_APPROVED"
        assert section["writing_status"] == "WORKING_DRAFT_APPROVED"
        assert section["human_approval"] == "WORKING_DRAFT_APPROVED"
        assert section["working_draft_approval"] == "APPROVED"
    else:
        assert section["status"] == "READY_FOR_HUMAN_APPROVAL"
        assert section["writing_status"] == "READY_FOR_HUMAN_APPROVAL"
        assert section["human_approval"] == "PENDING"
        assert section["working_draft_approval"] == "PENDING"
    assert section["visible_subsection_limit"] == 5
    assert section["final_approval"] == "PENDING"
    assert section["overleaf_ready"] is False


def test_t03r_approval_supersedes_obsolete_placeholders_and_records_history():
    tasks = yaml.safe_load((ROOT / "writing/task_registry.yaml").read_text())["tasks"]
    by_id = {item["task_id"]: item for item in tasks}
    for task_id in ["BENCH-T07", "BENCH-T08", "BENCH-T09"]:
        assert by_id[task_id]["lifecycle_status"] == "SUPERSEDED_BY_BENCH-WRITE-T03R"
    assert by_id["BENCH-T10"]["dependencies"] == ["BENCH-WRITE-T03R"]
    assert by_id["BENCH-T10"]["status"] == "COMPLETE"
    assert by_id["BENCH-T10"]["human_approval"] == "APPROVED"
    history = ROOT / "writing/history/BENCH-T10-HUMAN-APPROVAL-2026-07-31.md"
    assert history.exists()
    assert "Final approval: `PENDING`" in history.read_text(encoding="utf-8")
