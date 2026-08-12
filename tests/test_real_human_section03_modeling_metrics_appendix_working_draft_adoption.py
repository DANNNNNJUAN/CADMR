import hashlib
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / (
    "writing/sections/03_cadmr_bench/modeling_metrics_revision_r1/human_adoption/"
    "working_draft_adoption_candidate/working_draft_adoption"
)
CANDIDATE_ROOT = PACKAGE.parent
SECTION_MERGED = ROOT / "writing/sections/03_cadmr_bench/merged_draft.md"
SECTION_FINAL = ROOT / "writing/sections/03_cadmr_bench/final.md"
APPENDIX_MERGED = ROOT / "writing/sections/10_appendix/merged_draft.md"
APPENDIX_FINAL = ROOT / "writing/sections/10_appendix/final.md"
HISTORICAL_SNAPSHOTS = {
    "6cdc498fc96e0a9596d8a01e17d73cb18b9ee4695121dd2f459b151166d404de": (
        CANDIDATE_ROOT / "section03_modeling_metrics_human_adopted.md"
    ),
    "706477945840d4f157075cf1e561a68ed52c6f4011ca42cd937bba5707f2d1a8": ROOT
    / "writing/sections/03_cadmr_bench/v29_successor_revision_candidate/working_draft_adoption/predecessor/appendix_final.md",
}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def current_revision(section_id: str) -> dict:
    tasks = yaml.safe_load((ROOT / "writing/task_registry.yaml").read_text(encoding="utf-8"))["tasks"]
    return next(
        task
        for task in tasks
        if task.get("section_id") == section_id
        and task.get("task_type") == "SECTION_REVISION"
        and task.get("status") == "REVISION_REQUIRED"
        and task.get("human_approval") == "PENDING"
        and str(task.get("task_id", "")).startswith("PAPER-REVIEWER-REMEDIATION-20260809-R1")
    )


def test_section03_is_promoted_from_the_checksum_bound_candidate():
    candidate = CANDIDATE_ROOT / "section03_modeling_metrics_human_adopted.md"
    manifest = yaml.safe_load((PACKAGE / "manifest.yaml").read_text(encoding="utf-8"))

    assert digest(candidate) == "6cdc498fc96e0a9596d8a01e17d73cb18b9ee4695121dd2f459b151166d404de"
    assert digest(candidate) == manifest["section03_merged_sha256"]
    assert manifest["section03_promoted_byte_identically"] is True
    revision = current_revision("03_cadmr_bench")
    assert SECTION_MERGED.read_bytes() == SECTION_FINAL.read_bytes()
    assert digest(SECTION_MERGED) == revision["candidate_sha256"]
    assert digest(ROOT / revision["output_path"]) == revision["candidate_sha256"]
    assert "## 3.5" not in SECTION_FINAL.read_text(encoding="utf-8")


def test_appendix_composition_is_atomic_and_has_unique_numbering():
    manifest = yaml.safe_load((PACKAGE / "manifest.yaml").read_text(encoding="utf-8"))
    text = APPENDIX_MERGED.read_text(encoding="utf-8")
    headings = [line for line in text.splitlines() if line.startswith("#")]

    assert APPENDIX_MERGED.read_bytes() == APPENDIX_FINAL.read_bytes()
    revision = current_revision("10_appendix")
    assert digest(APPENDIX_MERGED) == revision["candidate_sha256"]
    assert digest(ROOT / revision["output_path"]) == revision["candidate_sha256"]
    assert manifest["combined_appendix_sha256"] == "706477945840d4f157075cf1e561a68ed52c6f4011ca42cd937bba5707f2d1a8"
    assert len(headings) == len(set(headings))
    for prefix, count in [("B", 7), ("C", 4), ("D", 7), ("E", 6)]:
        assert [line for line in headings if line.startswith(f"## {prefix}.")] == [
            next(line for line in headings if line.startswith(f"## {prefix}.{index} "))
            for index in range(1, count + 1)
        ]


def test_adoption_preserves_scope_and_approval_boundaries():
    manifest = yaml.safe_load((PACKAGE / "manifest.yaml").read_text(encoding="utf-8"))
    section_state = yaml.safe_load(
        (ROOT / "writing/sections/03_cadmr_bench/section_state.yaml").read_text(encoding="utf-8")
    )
    appendix_state = yaml.safe_load(
        (ROOT / "writing/sections/10_appendix/section_state.yaml").read_text(encoding="utf-8")
    )

    assert manifest["task_status"] == "COMPLETE"
    assert manifest["review_outcome"] == "PASS"
    assert manifest["approved_scientific_content_preserved"] is True
    assert manifest["scientific_semantics_changed"] is False
    assert manifest["data_or_citations_modified"] is False
    assert manifest["section03_5_status"] == "DEFERRED_UNTIL_LONG480"
    assert manifest["final_approval"] == "PENDING"
    assert manifest["overleaf_ready"] is False
    assert manifest["long_480_generated"] is False
    assert manifest["experiments_run"] is False
    assert section_state["status"] == "REVISION_REQUIRED"
    assert appendix_state["status"] == "REVISION_REQUIRED"
    assert section_state["previous_status"] == "WORKING_DRAFT_APPROVED"
    assert appendix_state["previous_status"] == "WORKING_DRAFT_APPROVED"


def test_adoption_checksums_are_valid_from_repository_root():
    for line in (PACKAGE / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        expected, relative = line.split("  ", 1)
        actual = digest(ROOT / relative)
        if actual != expected:
            section_id = "03_cadmr_bench" if "/03_cadmr_bench/" in relative else "10_appendix"
            revision = current_revision(section_id)
            assert digest(HISTORICAL_SNAPSHOTS[expected]) == expected
            assert actual == revision["candidate_sha256"]
        else:
            assert actual == expected
