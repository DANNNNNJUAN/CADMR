import hashlib
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "writing/sections/10_appendix/long30_construction_details"
DRAFT = ROOT / (
    "writing/sections/10_appendix/draft_parts/"
    "APPENDIX-B-LONG30-CONSTRUCTION-DETAILS.md"
)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_appendix_b_is_evidence_bounded_and_complete():
    text = DRAFT.read_text(encoding="utf-8")
    manifest = yaml.safe_load((PACKAGE / "manifest.yaml").read_text(encoding="utf-8"))

    for heading in [
        "## B.1 Authority and Projection Boundary",
        "## B.2 Session Semantic Contracts",
        "## B.3 Global Planning and Micro-Scenarios",
        "## B.4 Message Necessity and Deletion Tests",
        "## B.5 Noise-Session Non-Persistence",
        "## B.6 Role Separation, Repair, and Admission",
        "## CITATION REQUESTS — SEND TO CHATGPT",
    ]:
        assert heading in text
    for required_term in [
        "information_release_map",
        "planned_message_count",
        "deletion_test_contract",
        "zero added evidence",
        "AI judgments remain advisory",
    ]:
        assert required_term in text
    adoption_manifest = PACKAGE / "human_adoption/working_draft_adoption/manifest.yaml"
    if adoption_manifest.is_file():
        adopted = yaml.safe_load(adoption_manifest.read_text(encoding="utf-8"))
        assert digest(DRAFT) == adopted["appendix_b_working_sha256"]
    else:
        assert digest(DRAFT) == manifest["draft_sha256"]
    assert manifest["citation_requests"] == 0


def test_release_statistics_remain_in_appendix_e_only():
    text = DRAFT.read_text(encoding="utf-8")
    for release_statistic in [
        "1,800 sessions",
        "3,960 messages",
        "1,646",
        "0.683684",
        "55-entry",
        "79 canonical memory assignments",
    ]:
        assert release_statistic not in text


def test_all_six_review_units_remain_pending():
    queue = [
        json.loads(line)
        for line in (PACKAGE / "human_review/human_review_queue.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line
    ]
    manifest = yaml.safe_load((PACKAGE / "manifest.yaml").read_text(encoding="utf-8"))

    assert [row["review_unit_id"] for row in queue] == [
        "APP-B-L30-01",
        "APP-B-L30-02",
        "APP-B-L30-03",
        "APP-B-L30-04",
        "APP-B-L30-05",
        "APP-B-L30-06",
    ]
    assert all(row["human_decision"] == "PENDING" for row in queue)
    assert manifest["human_review_completed"] == 0
    assert manifest["human_review_pending"] == 6
    assert manifest["all_human_decisions_pending"] is True


def test_protected_sources_remain_checksum_bound():
    manifest = yaml.safe_load((PACKAGE / "manifest.yaml").read_text(encoding="utf-8"))
    tasks = yaml.safe_load((ROOT / "writing/task_registry.yaml").read_text(encoding="utf-8"))["tasks"]
    for relative, expected in manifest["source_hashes"].items():
        actual = digest(ROOT / relative)
        if actual != expected:
            assert relative == "writing/sections/03_cadmr_bench/final.md"
            historical_snapshot = ROOT / (
                "writing/sections/03_cadmr_bench/long30_evidence_rebase/"
                "stale_aligned_statistics_relocation/section03_stale_aligned_revision.md"
            )
            assert digest(historical_snapshot) == expected
            revision = next(
                task for task in tasks
                if task.get("task_id") == "PAPER-REVIEWER-REMEDIATION-20260809-R1-SECTION03"
            )
            assert actual == revision["candidate_sha256"]
            assert digest(ROOT / revision["output_path"]) == revision["candidate_sha256"]
        else:
            assert actual == expected
    assert manifest["section03_modified"] is False
    assert manifest["appendix_e_modified"] is False
    assert manifest["section04_modified"] is False
    assert manifest["dataset_or_results_modified"] is False
    assert manifest["long_480_generated"] is False
    assert manifest["experiments_run"] is False
    assert manifest["overleaf_ready"] is False


def test_appendix_b_checksums_are_valid():
    for line in (PACKAGE / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        expected, relative = line.split("  ", 1)
        path = ROOT / relative if relative.startswith("writing/") else PACKAGE / relative
        if (
            relative
            == "writing/sections/10_appendix/draft_parts/APPENDIX-B-LONG30-CONSTRUCTION-DETAILS.md"
            and (PACKAGE / "human_adoption/working_draft_adoption/manifest.yaml").is_file()
        ):
            path = PACKAGE / "human_adoption/appendix_b_long30_human_adopted.md"
        assert digest(path) == expected
