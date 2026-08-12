from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".codex" / "skills" / "scientific-writing-workflow" / "SKILL.md"


def test_skill_exists_and_has_real_frontmatter():
    text = SKILL.read_text(encoding="utf-8")

    assert "name: scientific-writing-workflow" in text
    assert "description: Manage CADMR scientific paper writing" in text
    assert "[TODO:" not in text


def test_skill_defines_required_modes_and_safety_rules():
    text = SKILL.read_text(encoding="utf-8")

    for mode in [
        "INITIALIZE_PAPER",
        "PAPER_STATUS",
        "START_SECTION",
        "COMPLETE_TASK",
        "MERGE_SECTION",
        "REVIEW_SECTION",
        "REVISE_SECTION",
        "APPROVE_SECTION",
        "EXPORT_SECTION",
        "REVIEW_PACKAGE",
        "FULL_PAPER_AUDIT",
    ]:
        assert mode in text
    assert "Do not run experiments" in text
    assert "Do not invent" in text
    assert "Do not create `main.tex`" in text
    assert "--review-outcome" in text
    assert "approve-section --section" in text
    assert "[@mem0; @amem; @rmm]" in text
    assert "\\\\cite{mem0,amem,rmm}" in text
