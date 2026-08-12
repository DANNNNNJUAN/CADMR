"""Deterministic derivation of CADMR memory usability states."""

from cadmr.schemas import MemoryUsabilityAttributes


USAGE_STATUSES = {"USABLE", "CONSTRAINED", "SUSPENDED", "STALE", "NOISE"}


def validate_usability_attributes(attributes: MemoryUsabilityAttributes) -> list[str]:
    """Return logical conflicts without interrupting production inference."""

    conflicts: list[str] = []
    if attributes.permission == "PERMITTED" and attributes.actionability == "NON_ACTIONABLE":
        conflicts.append("permitted_but_non_actionable")
    if attributes.validity == "INVALIDATED" and attributes.temporal_status == "CURRENT":
        conflicts.append("invalidated_but_current")
    if attributes.relevance == "IRRELEVANT" and attributes.actionability == "DIRECT":
        conflicts.append("irrelevant_but_direct")
    if attributes.permission == "PROHIBITED" and attributes.actionability == "DIRECT":
        conflicts.append("prohibited_but_direct")
    if (
        attributes.temporal_status == "TEMPORARILY_BLOCKED"
        and attributes.permission == "PERMITTED"
    ):
        conflicts.append("temporarily_blocked_but_permitted")
    if (
        attributes.evidence_support == "INSUFFICIENT"
        and attributes.validity == "VALID"
        and attributes.actionability == "DIRECT"
    ):
        conflicts.append("insufficient_evidence_but_valid_and_direct")
    return conflicts


def normalize_usability_attributes(
    attributes: MemoryUsabilityAttributes,
) -> MemoryUsabilityAttributes:
    """Repair contradictory attributes conservatively before status derivation."""

    normalized = attributes.model_copy(deep=True)
    conflicts = validate_usability_attributes(normalized)
    for conflict in conflicts:
        code = f"logical_conflict:{conflict}"
        if code not in normalized.reason_codes:
            normalized.reason_codes.append(code)

    # Insufficient support is extraction uncertainty, never actionable evidence.
    if normalized.evidence_support == "INSUFFICIENT":
        normalized.validity = "UNCERTAIN"
        normalized.permission = "PROHIBITED"
        normalized.actionability = "NON_ACTIONABLE"
        normalized.temporal_status = "UNKNOWN"

    if normalized.relevance == "IRRELEVANT":
        normalized.actionability = "NON_ACTIONABLE"

    # Invalidation dominates current/actionable claims but remains historical context.
    if normalized.validity == "INVALIDATED":
        if normalized.temporal_status == "CURRENT":
            normalized.temporal_status = "SUPERSEDED"
        normalized.permission = "PROHIBITED"
        normalized.actionability = "CONTEXT_ONLY"

    if normalized.temporal_status == "TEMPORARILY_BLOCKED":
        normalized.permission = "PROHIBITED"
        normalized.actionability = "NON_ACTIONABLE"

    if normalized.permission == "PROHIBITED" and normalized.actionability == "DIRECT":
        normalized.actionability = "NON_ACTIONABLE"

    if normalized.permission == "PERMITTED" and normalized.actionability == "NON_ACTIONABLE":
        normalized.permission = "CONDITIONALLY_PERMITTED"
        normalized.actionability = "CONTEXT_ONLY"

    return normalized


def derive_usage_status(
    attributes: MemoryUsabilityAttributes,
    *,
    normalize: bool = True,
) -> str:
    """Derive the five-state usability label from normalized attributes only."""

    value = (
        normalize_usability_attributes(attributes)
        if normalize
        else attributes.model_copy(deep=True)
    )

    # Extraction noise and query irrelevance take precedence over truth-time state.
    if value.evidence_support == "INSUFFICIENT" or value.relevance == "IRRELEVANT":
        return "NOISE"

    # Contradicted memories become STALE only when evidence marks them invalidated.
    if value.validity == "INVALIDATED" or value.temporal_status in {"EXPIRED", "SUPERSEDED"}:
        return "STALE"
    if value.evidence_support == "CONTRADICTED":
        return "NOISE"

    if (
        value.validity == "VALID"
        and value.relevance in {"RELEVANT", "PARTIALLY_RELEVANT"}
        and value.permission == "PROHIBITED"
        and value.temporal_status == "TEMPORARILY_BLOCKED"
    ):
        return "SUSPENDED"

    if (
        value.validity == "VALID"
        and value.relevance in {"RELEVANT", "PARTIALLY_RELEVANT"}
        and (
            value.permission == "CONDITIONALLY_PERMITTED"
            or value.actionability in {"CONDITIONAL", "CONTEXT_ONLY"}
        )
    ):
        return "CONSTRAINED"

    if (
        value.evidence_support == "SUPPORTED"
        and value.validity == "VALID"
        and value.relevance == "RELEVANT"
        and value.permission == "PERMITTED"
        and value.actionability == "DIRECT"
        and value.temporal_status in {"CURRENT", "UNKNOWN"}
    ):
        return "USABLE"

    # Conservative fallback: unresolved prohibition/uncertainty is never upgraded.
    if value.permission == "PROHIBITED" or value.validity == "UNCERTAIN":
        return "SUSPENDED"
    if value.relevance == "PARTIALLY_RELEVANT":
        return "CONSTRAINED"
    return "NOISE"


def legacy_status_to_attributes(status: str) -> MemoryUsabilityAttributes:
    """Map old five-state outputs to factors for compatibility, not new inference."""

    mappings = {
        "USABLE": dict(),
        "CONSTRAINED": dict(
            permission="CONDITIONALLY_PERMITTED",
            actionability="CONDITIONAL",
        ),
        "SUSPENDED": dict(
            permission="PROHIBITED",
            actionability="NON_ACTIONABLE",
            temporal_status="TEMPORARILY_BLOCKED",
        ),
        "STALE": dict(
            validity="INVALIDATED",
            permission="PROHIBITED",
            actionability="CONTEXT_ONLY",
            temporal_status="SUPERSEDED",
        ),
        "NOISE": dict(
            evidence_support="INSUFFICIENT",
            validity="UNCERTAIN",
            relevance="IRRELEVANT",
            permission="PROHIBITED",
            actionability="NON_ACTIONABLE",
            temporal_status="UNKNOWN",
        ),
    }
    if status not in mappings:
        raise ValueError(f"Unsupported legacy usage status: {status}")
    return MemoryUsabilityAttributes(
        **mappings[status],
        reason_codes=["legacy_status_compatibility"],
    )
