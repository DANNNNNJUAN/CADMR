import pytest

from cadmr.schemas import MemoryUsabilityAttributes
from cadmr.usability_state import (
    derive_usage_status,
    legacy_status_to_attributes,
    normalize_usability_attributes,
    validate_usability_attributes,
)


@pytest.mark.parametrize(
    ("overrides", "expected"),
    [
        ({}, "USABLE"),
        (
            {"permission": "CONDITIONALLY_PERMITTED", "actionability": "CONDITIONAL"},
            "CONSTRAINED",
        ),
        (
            {
                "permission": "PROHIBITED",
                "actionability": "NON_ACTIONABLE",
                "temporal_status": "TEMPORARILY_BLOCKED",
            },
            "SUSPENDED",
        ),
        (
            {
                "validity": "INVALIDATED",
                "permission": "PROHIBITED",
                "actionability": "CONTEXT_ONLY",
                "temporal_status": "SUPERSEDED",
            },
            "STALE",
        ),
        (
            {
                "validity": "INVALIDATED",
                "permission": "PROHIBITED",
                "actionability": "CONTEXT_ONLY",
                "temporal_status": "EXPIRED",
            },
            "STALE",
        ),
        ({"relevance": "IRRELEVANT", "actionability": "NON_ACTIONABLE"}, "NOISE"),
        (
            {
                "evidence_support": "INSUFFICIENT",
                "validity": "UNCERTAIN",
                "permission": "PROHIBITED",
                "actionability": "NON_ACTIONABLE",
                "temporal_status": "UNKNOWN",
            },
            "NOISE",
        ),
    ],
)
def test_core_state_derivation(overrides, expected):
    assert derive_usage_status(MemoryUsabilityAttributes(**overrides)) == expected


def test_conflicting_attributes_cannot_become_usable():
    attributes = MemoryUsabilityAttributes(permission="PROHIBITED", actionability="DIRECT")

    assert "prohibited_but_direct" in validate_usability_attributes(attributes)
    normalized = normalize_usability_attributes(attributes)
    assert normalized.actionability == "NON_ACTIONABLE"
    assert derive_usage_status(attributes) != "USABLE"


def test_raw_ablation_can_skip_normalization_without_changing_default_behavior():
    attributes = MemoryUsabilityAttributes(
        permission="PERMITTED",
        actionability="NON_ACTIONABLE",
    )

    assert derive_usage_status(attributes) == "CONSTRAINED"
    assert derive_usage_status(attributes, normalize=False) == "NOISE"


@pytest.mark.parametrize(
    "status", ["USABLE", "CONSTRAINED", "SUSPENDED", "STALE", "NOISE"]
)
def test_legacy_status_round_trip(status):
    assert derive_usage_status(legacy_status_to_attributes(status)) == status
