import hashlib
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
ADOPTION = ROOT / (
    "writing/sections/10_appendix/long30_construction_details/"
    "human_adoption/working_draft_adoption"
)
HUMAN_ADOPTION = ADOPTION.parent
APPENDIX_B = ROOT / (
    "writing/sections/10_appendix/draft_parts/"
    "APPENDIX-B-LONG30-CONSTRUCTION-DETAILS.md"
)
APPENDIX_E = ROOT / (
    "writing/sections/10_appendix/draft_parts/"
    "APPENDIX-E-LONG30-RELEASE-STATISTICS.md"
)
MERGED = ROOT / "writing/sections/10_appendix/merged_draft.md"
FINAL = ROOT / "writing/sections/10_appendix/final.md"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def current_appendix_revision() -> dict:
    tasks = yaml.safe_load((ROOT / "writing/task_registry.yaml").read_text(encoding="utf-8"))["tasks"]
    return next(
        task
        for task in tasks
        if task.get("task_id") == "PAPER-REVIEWER-REMEDIATION-20260809-R1-APPENDIX"
        and task.get("status") == "REVISION_REQUIRED"
        and task.get("human_approval") == "PENDING"
    )


def test_appendix_b_diff_is_exactly_the_authorized_status_line():
    manifest = yaml.safe_load((ADOPTION / "manifest.yaml").read_text(encoding="utf-8"))
    source = HUMAN_ADOPTION / "appendix_b_long30_human_adopted.md"
    source_text = source.read_text(encoding="utf-8")
    working_text = APPENDIX_B.read_text(encoding="utf-8")
    task_registry = yaml.safe_load(
        (ROOT / "writing/task_registry.yaml").read_text(encoding="utf-8")
    )
    task = next(
        item
        for item in task_registry["tasks"]
        if item["task_id"]
        == "REAL-HUMAN-APPENDIX-B-LONG30-WORKING-DRAFT-ADOPTION"
    )

    expected = source_text.replace(
        task["appendix_b_status_old"], task["appendix_b_status_final"], 1
    )
    assert source_text.count(task["appendix_b_status_old"]) == 1
    assert working_text == expected
    assert digest(source) == manifest["appendix_b_source_sha256"]
    assert digest(APPENDIX_B) == manifest["appendix_b_working_sha256"]
    assert manifest["appendix_b_only_status_line_changed"] is True
    assert manifest["scientific_wording_changed"] is False


def test_appendix_e_is_preserved_byte_identically():
    manifest = yaml.safe_load((ADOPTION / "manifest.yaml").read_text(encoding="utf-8"))

    assert digest(APPENDIX_E) == "b43105f78a540308ffc80ff15eb0eb4a6d697ffdc1ca3d4687729101748b7b6a"
    assert digest(APPENDIX_E) == manifest["appendix_e_source_sha256"]
    assert manifest["appendix_e_preserved_byte_identically"] is True


def test_canonical_appendix_is_b_then_e_and_byte_identical():
    manifest = yaml.safe_load((ADOPTION / "manifest.yaml").read_text(encoding="utf-8"))
    current_adoption = yaml.safe_load(
        (
            ROOT
            / "writing/sections/03_cadmr_bench/modeling_metrics_revision_r1/"
            "human_adoption/working_draft_adoption_candidate/working_draft_adoption/manifest.yaml"
        ).read_text(encoding="utf-8")
    )
    historical_snapshot = ROOT / (
        "writing/sections/03_cadmr_bench/v29_successor_revision_candidate/"
        "working_draft_adoption/predecessor/appendix_final.md"
    )
    combined = historical_snapshot.read_text(encoding="utf-8")

    assert MERGED.read_bytes() == FINAL.read_bytes()
    assert current_adoption["combined_appendix_sha256"] == "706477945840d4f157075cf1e561a68ed52c6f4011ca42cd937bba5707f2d1a8"
    revision = current_appendix_revision()
    assert digest(MERGED) == revision["candidate_sha256"]
    assert digest(ROOT / revision["output_path"]) == revision["candidate_sha256"]
    assert digest(historical_snapshot) == current_adoption["combined_appendix_sha256"]
    for source in [APPENDIX_B, APPENDIX_E]:
        for paragraph in source.read_text(encoding="utf-8").split("\n\n"):
            paragraph = paragraph.strip()
            if paragraph and not paragraph.startswith("#") and not paragraph.startswith("Status:"):
                assert paragraph in combined
    assert manifest["merged_and_final_byte_identical"] is True
    assert manifest["canonical_order"] == ["APPENDIX_B", "APPENDIX_E"]


def test_adoption_stops_before_final_approval_and_overleaf():
    manifest = yaml.safe_load((ADOPTION / "manifest.yaml").read_text(encoding="utf-8"))
    state = yaml.safe_load(
        (ROOT / "writing/sections/10_appendix/section_state.yaml").read_text(encoding="utf-8")
    )

    assert manifest["task_status"] == "COMPLETE"
    assert manifest["human_approval"] == "APPROVED"
    assert manifest["section_status"] == "WORKING_DRAFT_APPROVED"
    assert manifest["working_draft_approval"] == "APPROVED"
    assert manifest["final_approval"] == "PENDING"
    assert manifest["preview_export_ready"] is False
    assert manifest["overleaf_ready"] is False
    assert manifest["section03_modified"] is False
    assert manifest["section04_modified"] is False
    assert manifest["long_480_generated"] is False
    assert manifest["experiments_run"] is False
    assert state["status"] == "REVISION_REQUIRED"
    assert state["working_draft_approval"] == "PENDING"
    assert state["previous_status"] == "WORKING_DRAFT_APPROVED"
    assert state["final_approval"] == "PENDING"


def test_working_draft_adoption_checksums_are_valid():
    for line in (ADOPTION / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        expected, relative = line.split("  ", 1)
        assert digest(ADOPTION / relative) == expected
