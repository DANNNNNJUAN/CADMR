"""Materialize the owner-approved R1-R5 manuscript revision.

This script performs only deterministic document assembly. It does not alter
the approved candidate sources, scientific claims, benchmark artifacts, or
evaluation results.
"""

from __future__ import annotations

import hashlib
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
PACKAGE = Path(__file__).resolve().parent

EXPECTED_SOURCE_HASHES = {
    "section03_revision_candidate.md": "ff1c66048abd58d0103db3b52580c340a58c8194c63e6720b32c3048158e1eb8",
    "section04_revision_candidate.md": "685bdb28e0274f9168054929372d4d880d4dac39654b7db9a43d1bcc320b13cd",
    "appendices_c_d_candidate.md": "cbd5b41154b181908c88abf8dd9dd6319100b2dbaaac8f88d873d006855d6415",
    "appendix_e5_replacement_candidate.md": "941fdc2b559e61ba200db821b404b169330535b1ab0e8e7a47e9335a0758bab8",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verified_source(name: str) -> str:
    path = PACKAGE / name
    actual = sha256(path)
    expected = EXPECTED_SOURCE_HASHES[name]
    if actual != expected:
        raise RuntimeError(f"Source hash mismatch for {name}: {actual} != {expected}")
    return path.read_text(encoding="utf-8")


def clean_candidate(text: str, *, drop_citation_requests: bool = True) -> str:
    lines = [
        line
        for line in text.splitlines()
        if line != "Status: REVISION CANDIDATE - HUMAN REVIEW PENDING"
    ]
    cleaned = "\n".join(lines).strip() + "\n"
    if drop_citation_requests and "\n## Citation Requests\n" in cleaned:
        cleaned = cleaned.split("\n## Citation Requests\n", 1)[0].rstrip() + "\n"
    return cleaned


def write_canonical(relative_path: str, text: str) -> None:
    path = ROOT / relative_path
    path.write_text(text, encoding="utf-8")


def build_appendix() -> str:
    current_path = ROOT / "writing/sections/10_appendix/final.md"
    current = current_path.read_text(encoding="utf-8")
    appendix_c_marker = "# Appendix C. CADMR Data Model and Retrieval Details"
    appendix_e_marker = "# Appendix E. CADMR-AE-v1.2 Candidate Evaluation Protocol"
    e5_marker = "## E.5 Repeat Judgment and Adjudication"
    e6_marker = "## E.6 Candidate Reporting Boundary"
    if appendix_e_marker not in current or e5_marker not in current or e6_marker not in current:
        raise RuntimeError("Canonical appendix markers are missing")

    appendix_before_e, appendix_e = current.split(appendix_e_marker, 1)
    appendix_b = (
        appendix_before_e.split(appendix_c_marker, 1)[0]
        if appendix_c_marker in appendix_before_e
        else appendix_before_e
    )
    appendix_e = appendix_e_marker + appendix_e
    e_prefix, e_tail = appendix_e.split(e5_marker, 1)
    _, e_suffix = e_tail.split(e6_marker, 1)

    appendices_c_d = clean_candidate(
        verified_source("appendices_c_d_candidate.md"),
        drop_citation_requests=True,
    )
    e5_source = clean_candidate(
        verified_source("appendix_e5_replacement_candidate.md"),
        drop_citation_requests=False,
    )
    e5 = e5_source.split(e5_marker, 1)[1].strip()

    combined = (
        appendix_b.rstrip()
        + "\n\n"
        + appendices_c_d.rstrip()
        + "\n\n"
        + e_prefix.rstrip()
        + "\n\n"
        + e5_marker
        + "\n\n"
        + e5
        + "\n\n"
        + e6_marker
        + e_suffix
    )
    old_request = (
        "## Citation Requests\n\n"
        "None. This appendix documents checksum-bound repository contracts and does not\n"
        "introduce new literature-dependent claims."
    )
    new_request = (
        "## Citation Requests\n\n"
        "The LLM-judge reliability statements in E.5 use the verified primary sources\n"
        "`[@llm_as_judge_mtbench]`, `[@g_eval]`, and `[@closer_llm_evaluation]`."
    )
    if old_request in combined:
        combined = combined.replace(old_request, new_request)
    elif new_request not in combined:
        raise RuntimeError("Expected Appendix citation-request block is missing")
    return combined.rstrip() + "\n"


def main() -> None:
    section03 = clean_candidate(verified_source("section03_revision_candidate.md"))
    section04 = clean_candidate(verified_source("section04_revision_candidate.md"))
    appendix = build_appendix()

    for relative_path in (
        "writing/sections/03_cadmr_bench/final.md",
        "writing/sections/03_cadmr_bench/merged_draft.md",
    ):
        write_canonical(relative_path, section03)
    for relative_path in (
        "writing/sections/04_cadmr_framework/final.md",
        "writing/sections/04_cadmr_framework/merged_draft.md",
    ):
        write_canonical(relative_path, section04)
    for relative_path in (
        "writing/sections/10_appendix/final.md",
        "writing/sections/10_appendix/merged_draft.md",
    ):
        write_canonical(relative_path, appendix)


if __name__ == "__main__":
    main()
