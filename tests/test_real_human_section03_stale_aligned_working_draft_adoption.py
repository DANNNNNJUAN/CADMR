import hashlib
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
ADOPTION = ROOT / (
    "writing/sections/03_cadmr_bench/long30_evidence_rebase/"
    "stale_aligned_statistics_relocation/human_adoption/working_draft_adoption"
)
HUMAN_ADOPTION = ADOPTION.parent
SECTION03 = ROOT / "writing/sections/03_cadmr_bench/final.md"
MERGED = ROOT / "writing/sections/03_cadmr_bench/merged_draft.md"
APPENDIX_E = ROOT / (
    "writing/sections/10_appendix/draft_parts/"
    "APPENDIX-E-LONG30-RELEASE-STATISTICS.md"
)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_section03_is_promoted_byte_identically():
    manifest = yaml.safe_load((ADOPTION / "manifest.yaml").read_text(encoding="utf-8"))
    accepted = HUMAN_ADOPTION / "section03_stale_aligned_human_adopted.md"
    current_adoption = yaml.safe_load(
        (
            ROOT
            / "writing/sections/03_cadmr_bench/modeling_metrics_revision_r1/"
            "human_adoption/working_draft_adoption_candidate/working_draft_adoption/manifest.yaml"
        ).read_text(encoding="utf-8")
    )

    assert digest(accepted) == manifest["section03_source_sha256"]
    assert digest(MERGED) == current_adoption["section03_merged_sha256"]
    assert digest(SECTION03) == current_adoption["section03_final_sha256"]
    assert manifest["section03_promoted_byte_identically"] is True


def test_appendix_e_diff_is_exactly_the_authorized_status_line():
    manifest = yaml.safe_load((ADOPTION / "manifest.yaml").read_text(encoding="utf-8"))
    accepted = HUMAN_ADOPTION / "appendix_e_long30_human_adopted.md"
    old_text = accepted.read_text(encoding="utf-8")
    current_text = APPENDIX_E.read_text(encoding="utf-8")

    expected = old_text.replace(
        manifest["appendix_e_status_old"], manifest["appendix_e_status_final"], 1
    )
    assert old_text.count(manifest["appendix_e_status_old"]) == 1
    assert current_text == expected
    assert digest(accepted) == manifest["appendix_e_source_sha256"]
    assert digest(APPENDIX_E) == manifest["appendix_e_adopted_sha256"]
    assert manifest["appendix_e_only_status_line_changed"] is True
    assert manifest["scientific_wording_changed"] is False


def test_adoption_stops_before_final_approval_and_overleaf():
    manifest = yaml.safe_load((ADOPTION / "manifest.yaml").read_text(encoding="utf-8"))
    state = yaml.safe_load(
        (ROOT / "writing/sections/03_cadmr_bench/section_state.yaml").read_text(encoding="utf-8")
    )

    assert manifest["task_status"] == "COMPLETE"
    assert manifest["human_approval"] == "APPROVED"
    assert manifest["section_status"] == "WORKING_DRAFT_APPROVED"
    assert manifest["working_draft_approval"] == "APPROVED"
    assert manifest["final_approval"] == "PENDING"
    assert manifest["preview_export_ready"] is False
    assert manifest["overleaf_ready"] is False
    assert manifest["section04_modified"] is False
    assert manifest["long_480_generated"] is False
    assert manifest["experiments_run"] is False
    assert state["status"] == "WORKING_DRAFT_APPROVED"
    assert state["working_draft_approval"] == "APPROVED"
    assert state["final_approval"] == "PENDING"


def test_working_draft_adoption_checksums_are_valid():
    for line in (ADOPTION / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        expected, relative = line.split("  ", 1)
        assert digest(ADOPTION / relative) == expected
