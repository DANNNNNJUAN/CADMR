from cadmr.schemas import MemoryJudgment, MemoryUsabilityAttributes


def test_attribute_defaults_are_safe_and_independent():
    first = MemoryUsabilityAttributes()
    second = MemoryUsabilityAttributes()

    first.reason_codes.append("first")

    assert second.reason_codes == []


def test_old_memory_judgment_json_remains_compatible():
    judgment = MemoryJudgment(
        memory_id="m1",
        usage_status="USABLE",
        truth_status="still_true",
        actionability="actionable",
        blocked_by=[],
        replaced_by=[],
        allowed_use="Use it.",
        forbidden_use="",
        reason="Legacy record.",
    )

    assert judgment.attributes is None
