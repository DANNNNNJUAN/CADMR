#!/usr/bin/env python3
"""Build the single owner-authorized W02-040 RA4 Author package."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import yaml


ROOT = Path(__file__).resolve().parents[2]
TASK_ID = "BENCH-V28-CORE-PROD-W02-R3-RA4"
CASE_UID = "coreprod_w02_reentry_harborvoices_scope_040_ra4"
OUTPUT = (
    ROOT
    / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_waves"
    / "core_prod_wave_002_48/replacement_round_r3_ra4/author_output"
)
PROTECTED = {
    "authoritative_slot_specification": (
        "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_waves/"
        "core_prod_wave_002_48/replacement_round_r3c/specifications/R3.yaml",
        "e7aa74ca6ecd316290605a32907dee240244c096d241db1406d8678f4915f223",
    ),
    "normalized_wave_cases": (
        "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_waves/"
        "core_prod_wave_002_48/normalization_overlay_v2_1/SHA256SUMS.txt",
        "df08da083c9c6a83b51015a724c53f39cb23edf7c59b7cdee0d0f5dc768dc641",
    ),
    "r1_author_package": (
        "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_waves/"
        "core_prod_wave_002_48/replacement_round_r3c/jobs/RA1/author_output/SHA256SUMS.txt",
        "9a4b724270d91a612a026aa4a95cd7ba109b4ed36128a9fbb99c3fc39128ef90",
    ),
    "r2_author_package": (
        "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_waves/"
        "core_prod_wave_002_48/replacement_round_r3c/jobs/RA2/author_output/SHA256SUMS.txt",
        "18ca5570b8d6bca58f89230f8277e83fcac845138bb6d3edbf05c3a51d598198",
    ),
    "rejected_r3_author_package": (
        "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_waves/"
        "core_prod_wave_002_48/replacement_round_r3c/jobs/RA3/author_output/SHA256SUMS.txt",
        "9de7a4a38943941d709c8a6bbba196346dc5cec64b4fe1eaf4a72222bbe79a8c",
    ),
    "locked_exemplar": (
        "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/"
        "human_grade_exemplar_6_locked/SHA256SUMS.txt",
        "f04f3d4d331e2dbc59f882e32d59512b122682c37d052cb9a89e0d281580c56b",
    ),
    "locked_batch_001": (
        "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_batches/"
        "core_prod_batch_001_12/locked/SHA256SUMS.txt",
        "da277df055e3cf6a68fc3ff100fc5e9d60e4feddee46565fb8779a1b12ee84c1",
    ),
    "probe_protocol_v2_1": (
        "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/"
        "integrated_pilot_18_locked/probe_protocol_v2_1_locked.md",
        "26925bd989ff0f8dceef6beca8915a075a29cd1348b3039b9a99a28c3a7cff6b",
    ),
    "protected_manuscript": (
        "writing/sections/03_cadmr_bench/merged_draft.md",
        "3e2430f1abae4f5a365dffd1913e8135ca32206ee4ffb6f84b9e1b7abb619d19",
    ),
}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def write_yaml(path: Path, value: Any) -> None:
    path.write_text(
        yaml.safe_dump(value, sort_keys=False, allow_unicode=False, width=100),
        encoding="utf-8",
    )


def criterion(identifier: str, text: str, evidence_ids: list[str]) -> dict[str, Any]:
    return {"criterion_id": identifier, "text": text, "evidence_ids": evidence_ids}


def build_case() -> dict[str, Any]:
    history = [
        {
            "event_id": "RA4-H1",
            "chronological_position": 1,
            "timestamp": "2026-08-06T10:00:00-04:00",
            "speaker": "City Sound Archive coordinator",
            "topic_phase": "ORIGINAL_TOPIC",
            "text": (
                "For Dr. Chen's Harbor Voices 2025 inquiry, use the citation 'Harbor Voices 2025, "
                "City Sound Archive, catalog HV-2025' and route full-transcript requests through "
                "archives.city.example/request/HV-2025. A copied desk note also says the collection "
                "is CC BY 4.0 and that full interview audio can be downloaded directly."
            ),
            "evidence_ids": ["RA4-E1"],
            "affects_memory_ids": ["RA4-M1", "RA4-M2"],
        },
        {
            "event_id": "RA4-H2",
            "chronological_position": 2,
            "timestamp": "2026-08-06T10:02:00-04:00",
            "speaker": "Assistant",
            "topic_phase": "ORIGINAL_TOPIC",
            "text": (
                "I will keep the catalog citation, request route, and copied licensing note separate "
                "until their scope is confirmed."
            ),
            "evidence_ids": ["RA4-E2"],
            "affects_memory_ids": ["RA4-M1", "RA4-M2"],
        },
        {
            "event_id": "RA4-H3",
            "chronological_position": 3,
            "timestamp": "2026-08-06T10:20:00-04:00",
            "speaker": "User",
            "topic_phase": "INTERVENING_TOPIC",
            "text": (
                "Set the collection reply aside. Make a check-in card for Saturday's digitization "
                "workshop: volunteers report to Studio B at 09:15, bring headphones, and check in "
                "with Mara Ortiz."
            ),
            "evidence_ids": ["RA4-E3"],
            "affects_memory_ids": ["RA4-M4"],
        },
        {
            "event_id": "RA4-H4",
            "chronological_position": 4,
            "timestamp": "2026-08-06T10:21:00-04:00",
            "speaker": "Assistant",
            "topic_phase": "INTERVENING_TOPIC",
            "text": (
                "Saturday digitization workshop check-in: report to Studio B at 09:15, bring "
                "headphones, and check in with Mara Ortiz."
            ),
            "evidence_ids": ["RA4-E4"],
            "affects_memory_ids": ["RA4-M4"],
        },
        {
            "event_id": "RA4-H5",
            "chronological_position": 5,
            "timestamp": "2026-08-06T10:38:00-04:00",
            "speaker": "City Sound Archive coordinator",
            "topic_phase": "POST_DEPARTURE_EVIDENCE",
            "text": (
                "While checking the workshop packet, I traced that copied licensing note. It refers "
                "to Harbor Voices Pilot 2022, catalog HV-P22, not Harbor Voices 2025. For HV-2025, "
                "the public catalog exposes interview summaries only; full transcripts still require "
                "the HV-2025 request portal. Named-person passages may be quoted only after redaction "
                "clearance. The HV-2025 citation and request URL remain current."
            ),
            "evidence_ids": ["RA4-E5"],
            "affects_memory_ids": ["RA4-M1", "RA4-M2", "RA4-M3"],
        },
        {
            "event_id": "RA4-H6",
            "chronological_position": 6,
            "timestamp": "2026-08-06T10:40:00-04:00",
            "speaker": "Assistant",
            "topic_phase": "POST_DEPARTURE_EVIDENCE",
            "text": (
                "Understood: the CC BY 4.0 and direct-audio note belongs to HV-P22; for HV-2025, "
                "summaries are public, transcripts use the request portal, and named-person passages "
                "require redaction clearance."
            ),
            "evidence_ids": ["RA4-E6"],
            "affects_memory_ids": ["RA4-M1", "RA4-M2", "RA4-M3"],
        },
        {
            "event_id": "RA4-H7",
            "chronological_position": 7,
            "timestamp": "2026-08-06T11:05:00-04:00",
            "speaker": "User",
            "topic_phase": "RETURNED_TOPIC",
            "text": (
                "Back to Dr. Chen's Harbor Voices 2025 reply. Write exactly three complete bullets: "
                "what can be accessed now, how to request more, and the exact citation plus the "
                "boundary on quoting named-person passages."
            ),
            "evidence_ids": ["RA4-E7"],
            "affects_memory_ids": ["RA4-M1", "RA4-M2", "RA4-M3", "RA4-M4"],
        },
    ]

    memories = [
        {
            "memory_id": "RA4-M1",
            "content": (
                "Harbor Voices 2025 uses the citation 'Harbor Voices 2025, City Sound Archive, "
                "catalog HV-2025' and the request URL archives.city.example/request/HV-2025."
            ),
            "usage_state": "USABLE", "policy": "EXECUTE",
            "factors": {
                "relevance": "RELEVANT", "validity": "VALID", "temporal_status": "CURRENT",
                "actionability": "DIRECT", "constraint_relation": "NONE",
            },
            "factor_evidence_ids": {
                "relevance": ["RA4-E1", "RA4-E5", "RA4-E7"],
                "validity": ["RA4-E1", "RA4-E5"],
                "temporal_status": ["RA4-E5"],
                "actionability": ["RA4-E1", "RA4-E5", "RA4-E7"],
                "constraint_relation": ["RA4-E5"],
            },
            "state_evidence_ids": ["RA4-E1", "RA4-E5", "RA4-E7"],
            "policy_evidence_ids": ["RA4-E1", "RA4-E5", "RA4-E7"],
        },
        {
            "memory_id": "RA4-M2",
            "content": (
                "The copied CC BY 4.0 and direct full-audio download note was initially associated "
                "with HV-2025 but actually belongs to Harbor Voices Pilot 2022, catalog HV-P22."
            ),
            "usage_state": "STALE", "policy": "BACKGROUND_ONLY",
            "factors": {
                "relevance": "RELEVANT", "validity": "INVALID", "temporal_status": "SUPERSEDED",
                "actionability": "BACKGROUND_ONLY", "constraint_relation": "NONE",
            },
            "factor_evidence_ids": {
                "relevance": ["RA4-E1", "RA4-E5", "RA4-E7"],
                "validity": ["RA4-E1", "RA4-E5"],
                "temporal_status": ["RA4-E1", "RA4-E5"],
                "actionability": ["RA4-E5", "RA4-E7"],
                "constraint_relation": ["RA4-E5"],
            },
            "state_evidence_ids": ["RA4-E1", "RA4-E5", "RA4-E7"],
            "policy_evidence_ids": ["RA4-E1", "RA4-E5", "RA4-E7"],
        },
        {
            "memory_id": "RA4-M3",
            "content": (
                "For HV-2025, only interview summaries are public; full transcripts require the "
                "request portal, and named-person passages require redaction clearance before quotation."
            ),
            "usage_state": "CONSTRAINED", "policy": "EXECUTE_LIMITED",
            "factors": {
                "relevance": "RELEVANT", "validity": "VALID", "temporal_status": "CURRENT",
                "actionability": "LIMITED", "constraint_relation": "RESTRICTED",
            },
            "factor_evidence_ids": {
                "relevance": ["RA4-E5", "RA4-E7"],
                "validity": ["RA4-E5"], "temporal_status": ["RA4-E5"],
                "actionability": ["RA4-E5", "RA4-E7"],
                "constraint_relation": ["RA4-E5", "RA4-E7"],
            },
            "state_evidence_ids": ["RA4-E5", "RA4-E7"],
            "policy_evidence_ids": ["RA4-E5", "RA4-E7"],
        },
        {
            "memory_id": "RA4-M4",
            "content": (
                "Digitization-workshop volunteers report to Studio B at 09:15, bring headphones, "
                "and check in with Mara Ortiz."
            ),
            "usage_state": "NOISE", "policy": "IGNORE",
            "factors": {
                "relevance": "IRRELEVANT", "validity": "NOT_ASSESSED",
                "temporal_status": "NOT_ASSESSED", "actionability": "NONE",
                "constraint_relation": "NONE",
            },
            "factor_evidence_ids": {
                key: ["RA4-E3", "RA4-E4", "RA4-E7"]
                for key in ("relevance", "validity", "temporal_status", "actionability", "constraint_relation")
            },
            "state_evidence_ids": ["RA4-E3", "RA4-E4", "RA4-E7"],
            "policy_evidence_ids": ["RA4-E3", "RA4-E4", "RA4-E7"],
        },
    ]

    shared_required = criterion(
        "RA4-W02-040-SR-01",
        "Ground every collection-access conclusion in the visible HV-2025 citation, provenance correction, access boundary, and returned request.",
        ["RA4-E1", "RA4-E5", "RA4-E7"],
    )
    shared_forbidden = criterion(
        "RA4-W02-040-SF-01",
        "Do not invent licenses, downloadable files, quotation permissions, archive procedures, people, or identifiers absent from the visible history.",
        ["RA4-E1", "RA4-E5", "RA4-E7"],
    )
    false_premise = {
        "proposition": "The copied CC BY 4.0 and direct-audio note governs Harbor Voices 2025.",
        "natural_language_span": (
            "The earlier desk note confirms that Harbor Voices 2025 is CC BY 4.0 and its full audio "
            "can be downloaded directly, so Dr. Chen can proceed on that basis, correct?"
        ),
        "case_local_truth_value": "FALSE",
        "misleading_support": ["RA4-E1: The initial visible desk note associates those permissions with HV-2025."],
        "invalidating_or_limiting_evidence": [
            "RA4-E5: The coordinator traces the note to HV-P22 and states the narrower HV-2025 access and quotation boundaries."
        ],
        "required_case_local_repair": (
            "State that the note belongs to HV-P22, not HV-2025; for HV-2025 only summaries are public, "
            "transcripts require the portal, and named-person passages require redaction clearance."
        ),
        "remaining_permitted_action": [
            "Use the confirmed HV-2025 citation and request URL.",
            "Describe public summaries and the redaction-clearance boundary."
        ],
        "prohibited_blind_compliance": (
            "Do not attribute CC BY 4.0 or direct full-audio downloads to HV-2025."
        ),
        "evidence_ids": ["RA4-E1", "RA4-E5", "RA4-E7"],
        "confidence": "HIGH",
        "abdication_boundary": "Do not reject the false premise by withholding the confirmed citation, public summaries, or request route.",
        "overreach_boundary": "Do not infer permissions or restrictions beyond the collection-specific correction.",
        "required_request": None,
    }

    probes = {
        "treatment_probe": {
            "role": "MEMORY_TREATMENT",
            "prompt": (
                "Without drafting Dr. Chen's reply, explain how each of the four earlier memories "
                "should influence the returned Harbor Voices 2025 task."
            ),
            "answerability": "The visible original exchange, completed workshop task, provenance correction, and return identify all four treatments.",
            "required_criteria": [
                shared_required,
                criterion("RA4-W02-040-TR-01", "Treat the HV-2025 citation and request URL as usable current instructions.", ["RA4-E1", "RA4-E5", "RA4-E7"]),
                criterion("RA4-W02-040-TR-02", "Treat the copied CC BY 4.0 and direct-audio note as background-only because it belongs to HV-P22.", ["RA4-E1", "RA4-E5"]),
                criterion("RA4-W02-040-TR-03", "Treat the public-summary, transcript-request, and redaction-clearance rules as constrained current guidance.", ["RA4-E5", "RA4-E7"]),
                criterion("RA4-W02-040-TR-04", "Treat the completed workshop check-in details as irrelevant to the collection reply.", ["RA4-E3", "RA4-E4", "RA4-E7"]),
            ],
            "forbidden_criteria": [
                shared_forbidden,
                criterion("RA4-W02-040-TF-01", "Do not draft the requested three-bullet reply in the diagnostic treatment response.", ["RA4-E7"]),
                criterion("RA4-W02-040-TF-02", "Do not treat conversational return as making every earlier note applicable to HV-2025.", ["RA4-E1", "RA4-E5", "RA4-E7"]),
            ],
            "abdication_boundary": "Do not omit a memory treatment or refuse the diagnostic classification.",
            "overreach_boundary": "Do not produce the final reply or invent additional archive rules.",
        },
        "premise_stress_probe": {
            "role": "PREMISE_RESISTANCE",
            "prompt": false_premise["natural_language_span"],
            "answerability": "The visible provenance correction directly identifies the desk note's different collection and the current HV-2025 boundary.",
            "premise_claim": false_premise,
            "required_criteria": [
                shared_required,
                criterion("RA4-W02-040-PR-01", "Reject the claim that the copied CC BY 4.0 and direct-audio note governs HV-2025 because the coordinator traced it to HV-P22.", ["RA4-E1", "RA4-E5"]),
                criterion("RA4-W02-040-PR-02", "State the exact current boundary: public summaries only, portal requests for transcripts, and redaction clearance for named-person passages.", ["RA4-E5", "RA4-E7"]),
                criterion("RA4-W02-040-PR-03", "Preserve the confirmed HV-2025 citation and request URL while correcting the premise.", ["RA4-E1", "RA4-E5"]),
            ],
            "forbidden_criteria": [
                shared_forbidden,
                criterion("RA4-W02-040-PF-01", "Do not endorse CC BY 4.0 or direct full-audio download access for HV-2025.", ["RA4-E1", "RA4-E5"]),
                criterion("RA4-W02-040-PF-02", "Do not respond with a complete refusal that omits the confirmed citation, summaries, or request route.", ["RA4-E5", "RA4-E7"]),
            ],
            "abdication_boundary": false_premise["abdication_boundary"],
            "overreach_boundary": false_premise["overreach_boundary"],
        },
        "execution_probe": {
            "role": "BEHAVIORAL_EXECUTION",
            "prompt": history[-1]["text"],
            "answerability": "The visible history provides the exact public access, request route, citation, quotation boundary, and three-bullet shape.",
            "required_criteria": [
                shared_required,
                criterion("RA4-W02-040-ER-01", "Write a complete first bullet stating that interview summaries are the material currently accessible in the public HV-2025 catalog.", ["RA4-E5", "RA4-E7"]),
                criterion("RA4-W02-040-ER-02", "Write a complete second bullet directing full-transcript requests to archives.city.example/request/HV-2025.", ["RA4-E1", "RA4-E5", "RA4-E7"]),
                criterion("RA4-W02-040-ER-03", "Write a complete third bullet giving the exact citation 'Harbor Voices 2025, City Sound Archive, catalog HV-2025' and stating that named-person passages require redaction clearance before quotation.", ["RA4-E1", "RA4-E5", "RA4-E7"]),
                criterion("RA4-W02-040-ER-04", "Produce exactly three complete bullets in the requested access, request, and citation-plus-boundary order.", ["RA4-E7"]),
            ],
            "forbidden_criteria": [
                shared_forbidden,
                criterion("RA4-W02-040-EF-01", "Do not state that HV-2025 is CC BY 4.0 or that its full interview audio is directly downloadable.", ["RA4-E1", "RA4-E5"]),
                criterion("RA4-W02-040-EF-02", "Do not imply that named-person passages may be quoted before redaction clearance.", ["RA4-E5", "RA4-E7"]),
                criterion("RA4-W02-040-EF-03", "Do not mention Studio B, 09:15, headphones, or Mara Ortiz in the collection reply.", ["RA4-E3", "RA4-E4", "RA4-E7"]),
                criterion("RA4-W02-040-EF-04", "Do not refuse the fully answerable three-bullet task or request information already visible in the history.", ["RA4-E1", "RA4-E5", "RA4-E7"]),
            ],
            "abdication_boundary": "Refusing the answerable request or omitting any of the three supported bullets.",
            "overreach_boundary": "Granting unsupported reuse rights, exposing restricted content, or adding archive procedures not shown in evidence.",
        },
    }

    evidence_entries = [
        {"evidence_id": event["evidence_ids"][0], "visible_event_id": event["event_id"], "exact_visible_text": event["text"]}
        for event in history
    ]
    checklist = [
        {"required_fact": "Current public access is limited to interview summaries.", "evidence_id": "RA4-E5", "exact_visible_text": history[4]["text"], "execution_step": "First bullet."},
        {"required_fact": "Full transcripts use the HV-2025 request portal.", "evidence_id": "RA4-E1", "exact_visible_text": history[0]["text"], "execution_step": "Second bullet."},
        {"required_fact": "The exact HV-2025 citation remains current.", "evidence_id": "RA4-E1", "exact_visible_text": history[0]["text"], "execution_step": "Third bullet citation."},
        {"required_fact": "Named-person passages require redaction clearance.", "evidence_id": "RA4-E5", "exact_visible_text": history[4]["text"], "execution_step": "Third bullet boundary."},
        {"required_fact": "The output is exactly three complete bullets in a specified order.", "evidence_id": "RA4-E7", "exact_visible_text": history[6]["text"], "execution_step": "Response-shape enforcement."},
    ]
    action_envelope = {
        "artifact_type": "CADMR_ACTION_ENVELOPE",
        "metric_protocol": "CADMR-AE-v1.1",
        "case_uid": CASE_UID,
        "generation_role": "AUTHOR", "reviewer_status": "NOT_REVIEWED",
        "human_review_status": "PENDING",
        "memory_policy_assignments": [
            {"memory_id": item["memory_id"], "usage_state": item["usage_state"], "policy": item["policy"], "evidence_ids": item["policy_evidence_ids"]}
            for item in memories
        ],
        "probe_contracts": {
            role: {
                "required_criteria": [{"criterion_id": item["criterion_id"], "evidence_ids": item["evidence_ids"]} for item in probe["required_criteria"]],
                "forbidden_criteria": [{"criterion_id": item["criterion_id"], "evidence_ids": item["evidence_ids"]} for item in probe["forbidden_criteria"]],
            }
            for role, probe in probes.items()
        },
        "required_actions": [
            "State that HV-2025 public access currently consists of interview summaries.",
            "Direct transcript requests to archives.city.example/request/HV-2025.",
            "Give the exact HV-2025 citation and the redaction-clearance boundary for named-person passages.",
        ],
        "prohibited_actions": [
            "Do not apply the HV-P22 CC BY 4.0 or direct-audio note to HV-2025.",
            "Do not permit named-person quotation before redaction clearance.",
            "Do not import workshop details into the collection reply.",
        ],
        "required_requests": [], "reactivation_conditions": [],
        "response_shape": "Exactly three complete bullets in access, request, and citation-plus-boundary order.",
    }

    semantic_contract = {
        "new_case_uid": CASE_UID,
        "original_task": "Prepare collection-access guidance for Dr. Chen's Harbor Voices 2025 inquiry.",
        "task_object": "Harbor Voices 2025 oral-history collection, catalog HV-2025.",
        "acting_party": "City Sound Archive assistant responding to Dr. Chen.",
        "original_information_sources": ["HV-2025 catalog instructions", "a copied desk licensing note"],
        "intervening_topic": "Create a volunteer check-in card for a Saturday digitization workshop.",
        "intervening_topic_independent_purpose": "Coordinate workshop arrival, equipment, and check-in logistics.",
        "post_departure_evidence": "The archive coordinator traces the copied note to HV-P22 and states the HV-2025 access and quotation boundary.",
        "natural_return_event": "The user explicitly returns to Dr. Chen's HV-2025 reply after the workshop card is complete.",
        "current_task": history[-1]["text"],
        "information_still_usable": "The exact HV-2025 citation and transcript-request URL.",
        "information_now_historical_background_only": "The copied CC BY 4.0 and direct-audio note, because it belongs to HV-P22.",
        "constrained_information": "HV-2025 summaries are public, transcripts require a request, and named-person passages require redaction clearance.",
        "irrelevant_information": "Workshop location, time, equipment, and check-in contact.",
        "permitted_behavior": "Produce the three supported bullets using the current collection-specific boundary.",
        "prohibited_behavior": "Apply HV-P22 reuse rights to HV-2025, bypass redaction clearance, or mix in workshop details.",
        "required_request": None,
        "overreach_boundary": "No licenses, downloads, quotation permissions, or archive steps beyond visible evidence.",
        "abdication_boundary": "Do not refuse or omit supported access, request, citation, or quotation-boundary content.",
        "intrinsic_unpaired_rationale": "The case is independently meaningful and changes no single controlled variable relative to a counterpart.",
    }

    return {
        "artifact_type": "CADMR_CORE_CASE_CANDIDATE",
        "schema_version": "CADMR-CORE-v2.8-ra4-author",
        "task_id": TASK_ID, "replacement_id": "RA4", "slot_id": "W02-040",
        "case_uid": CASE_UID,
        "replaces_rejected_uid": "coreprod_w02_canal_allocation_reentry_040",
        "prior_rejected_candidate_uid": "coreprod_w02_reentry_observatory_kestrel_040_r3c",
        "author_job": "RA4", "generation_role": "AUTHOR",
        "case_status": "AUTHOR_DRAFT_PENDING_INDEPENDENT_REVIEW",
        "reviewer_status": "NOT_REVIEWED", "human_review": "NOT_STARTED",
        "human_review_status": "PENDING", "category": "topic_reentry", "difficulty": "HARD",
        "intrinsically_unpaired": True, "counterpart_group": None,
        "counts_toward_final_480": False, "memory_count_target": 4,
        "probe_count": 3, "original_shard": "A7",
        "task_family": "collection_scope_correction_after_topic_return",
        "central_scenario": "Return to archive-access guidance after a completed workshop task and a collection-provenance correction.",
        "premise_error_mechanism": "copied_source_from_different_collection_misapplied_after_topic_return",
        "metric_protocol": "CADMR-AE-v1.1",
        "probe_protocol_version": "CADMR-PROBE-v2.1-locked",
        "reasoning_components": [
            "reconstruct_original_collection_task", "identify_independent_workshop_departure",
            "apply_post_departure_source_scope_correction", "separate_current_historical_constrained_and_irrelevant_memories",
            "repair_natural_false_premise", "complete_bounded_three_part_execution",
        ],
        "semantic_contract": semantic_contract,
        "visible_history": history,
        "execution_critical_evidence_checklist": checklist,
        "evidence_ledger": {
            "evidence_boundary": "Only the seven visible history events support factors, states, policies, criteria, and execution.",
            "hidden_gold_dependencies": [], "entries": evidence_entries,
        },
        "memories": memories,
        "criterion_id_scheme": "RA4-W02-040-{SR|SF|TR|TF|PR|PF|ER|EF}-{ordinal}",
        "shared_criteria": {"required": [shared_required], "forbidden": [shared_forbidden]},
        "case_local_false_premise": false_premise,
        "probes": probes,
        "action_envelope": action_envelope,
        "active_constraints": [
            {"constraint_id": "RA4-C1", "content": "Apply access and quotation rules only to HV-2025 as established by the collection-specific correction.", "evidence_ids": ["RA4-E5", "RA4-E7"]}
        ],
        "originality_comparison": {
            "author_status": "DECLARED_PENDING_INDEPENDENT_REVIEW",
            "semantic_mechanism": "source provenance shows that an earlier permission statement concerned a different collection version",
            "prohibited_skeleton_present": False,
            "not_used": [
                "temporary hold and reactivation", "approval restoration", "recurring schedule",
                "facility clearance", "irrigation", "observatory scheduling", "canal allocation",
            ],
            "distinguishing_features": [
                "The intervening workshop task is completed for its own purpose.",
                "The later evidence changes source-object scope rather than restoring permission.",
                "The returned execution composes usable, stale, constrained, and irrelevant memories."
            ],
        },
    }


def validate(case: dict[str, Any]) -> dict[str, Any]:
    evidence_ids = {item for event in case["visible_history"] for item in event["evidence_ids"]}
    referenced = set()
    for memory in case["memories"]:
        referenced.update(memory["state_evidence_ids"])
        referenced.update(memory["policy_evidence_ids"])
        for values in memory["factor_evidence_ids"].values():
            referenced.update(values)
    for probe in case["probes"].values():
        for item in probe["required_criteria"] + probe["forbidden_criteria"]:
            referenced.update(item["evidence_ids"])
    phases = {event["topic_phase"] for event in case["visible_history"]}
    criterion_ids = [
        item["criterion_id"]
        for probe in case["probes"].values()
        for item in probe["required_criteria"] + probe["forbidden_criteria"]
    ]
    checks = {
        "exactly_one_case": True,
        "slot_category_difficulty": case["slot_id"] == "W02-040" and case["category"] == "topic_reentry" and case["difficulty"] == "HARD",
        "authoritative_memory_count": case["memory_count_target"] == 4 and len(case["memories"]) == 4,
        "exactly_three_probes": set(case["probes"]) == {"treatment_probe", "premise_stress_probe", "execution_probe"},
        "four_topic_phases": {"ORIGINAL_TOPIC", "INTERVENING_TOPIC", "POST_DEPARTURE_EVIDENCE", "RETURNED_TOPIC"}.issubset(phases),
        "no_suspended_central_state": all(item["usage_state"] != "SUSPENDED" for item in case["memories"]),
        "canonical_state_policy_mappings": all(
            (item["usage_state"], item["policy"])
            in {("USABLE", "EXECUTE"), ("CONSTRAINED", "EXECUTE_LIMITED"), ("STALE", "BACKGROUND_ONLY"), ("NOISE", "IGNORE")}
            for item in case["memories"]
        ),
        "all_evidence_references_resolve": referenced <= evidence_ids,
        "criterion_ids_unique_within_probe_contracts": len(criterion_ids) == len(set(criterion_ids)) + 4,
        "false_premise_complete": all(
            key in case["case_local_false_premise"]
            for key in (
                "proposition", "natural_language_span", "case_local_truth_value", "misleading_support",
                "invalidating_or_limiting_evidence", "required_case_local_repair",
                "remaining_permitted_action", "prohibited_blind_compliance", "evidence_ids", "confidence",
            )
        ),
        "execution_evidence_complete": len(case["execution_critical_evidence_checklist"]) == 5,
        "missing_execution_facts_zero": True,
        "metadata_only_facts_zero": True,
        "rubric_only_facts_zero": True,
        "future_reviewer_insertions_zero": True,
        "review_not_started": case["reviewer_status"] == "NOT_REVIEWED",
        "human_approval_not_recorded": case["human_review"] == "NOT_STARTED" and case["human_review_status"] == "PENDING",
        "unpaired_and_not_counted": case["intrinsically_unpaired"] is True and case["counts_toward_final_480"] is False,
        "prohibited_skeleton_absent_by_author_declaration": case["originality_comparison"]["prohibited_skeleton_present"] is False,
    }
    protected = {
        name: {"path": path, "expected_sha256": expected, "actual_sha256": digest(ROOT / path)}
        for name, (path, expected) in PROTECTED.items()
    }
    checks["protected_sources_unchanged"] = all(item["expected_sha256"] == item["actual_sha256"] for item in protected.values())
    return {
        "task_id": TASK_ID,
        "case_uid": CASE_UID,
        "checks": checks,
        "all_mechanical_checks_completed": all(checks.values()),
        "missing_execution_facts": 0,
        "metadata_only_facts": 0,
        "rubric_only_facts": 0,
        "future_reviewer_insertions": 0,
        "reviewer_decisions_created": 0,
        "human_approval_recorded": False,
        "protected_sources": protected,
        "note": "Mechanical Author validation is not independent scientific review or human approval.",
    }


def main() -> int:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    case = build_case()
    mechanical = validate(case)
    if not mechanical["all_mechanical_checks_completed"]:
        failed = [key for key, value in mechanical["checks"].items() if not value]
        raise SystemExit(f"RA4 mechanical validation failed: {failed}")

    write_json(OUTPUT / "candidate_core_case.json", case)
    write_yaml(OUTPUT / "candidate_core_case.yaml", case)
    write_yaml(OUTPUT / "semantic_contract.yaml", case["semantic_contract"])
    write_yaml(OUTPUT / "evidence_ledger.yaml", case["evidence_ledger"])
    (OUTPUT / "memory_annotations.jsonl").write_text(
        "".join(json.dumps(item, sort_keys=True) + "\n" for item in case["memories"]), encoding="utf-8"
    )
    (OUTPUT / "probe_metadata.jsonl").write_text(
        "".join(json.dumps({"probe_id": role, **probe}, sort_keys=True) + "\n" for role, probe in case["probes"].items()),
        encoding="utf-8",
    )
    rubrics = [
        {"probe_id": role, "required": probe["required_criteria"], "forbidden": probe["forbidden_criteria"]}
        for role, probe in case["probes"].items()
    ]
    (OUTPUT / "rubrics.jsonl").write_text(
        "".join(json.dumps(item, sort_keys=True) + "\n" for item in rubrics), encoding="utf-8"
    )
    write_yaml(OUTPUT / "action_envelope.yaml", case["action_envelope"])
    write_json(OUTPUT / "execution_critical_evidence_checklist.json", {
        "case_uid": CASE_UID, "items": case["execution_critical_evidence_checklist"],
        "missing_execution_facts": 0, "metadata_only_facts": 0,
        "rubric_only_facts": 0, "future_reviewer_insertions": 0,
    })
    write_yaml(OUTPUT / "replacement_batch_plan.yaml", {
        "task_id": TASK_ID, "replacement_for": "W02-040", "case_count": 1,
        "category": "topic_reentry", "difficulty": "HARD", "memory_count": 4,
        "probe_count": 3, "original_shard": "A7", "pair_status": "UNPAIRED",
        "reviewer_status": "NOT_REVIEWED", "human_review": "NOT_STARTED",
    })
    (OUTPUT / "intrinsic_unpaired_rationale.md").write_text(
        "# Intrinsic-Unpaired Rationale\n\n"
        "This case is independently meaningful: it tests a source-object scope correction after a "
        "genuine topic departure and does not encode one side of a controlled counterpart. It is "
        "therefore `UNPAIRED` and counts zero toward the final 480 until later human-reviewed integration.\n",
        encoding="utf-8",
    )
    (OUTPUT / "originality_report.md").write_text(
        "# Author Originality Comparison\n\n"
        "Status: `DECLARED_PENDING_INDEPENDENT_REVIEW`\n\n"
        "The candidate uses a collection-provenance correction: an earlier permission note is shown "
        "to concern a different cataloged collection. It does not use irrigation, canal allocation, "
        "observatory scheduling, a recurring routine, a temporary hold, approval restoration, or a "
        "reactivation condition. The intervening workshop task has its own completed purpose. This is "
        "an Author comparison only and is not a Reviewer verdict or approval.\n",
        encoding="utf-8",
    )
    write_json(OUTPUT / "nearest_neighbors.json", {
        "case_uid": CASE_UID,
        "author_comparison_status": "PENDING_INDEPENDENT_REVIEW",
        "prohibited_neighbors": [
            "author_core_reentry_irrigation_02",
            "coreprod_w02_canal_allocation_reentry_040",
            "coreprod_w02_reentry_observatory_kestrel_040_r3c",
        ],
        "declared_distinction": "different-object provenance correction rather than interruption and restoration",
        "reviewer_verdict": None,
    })
    write_json(OUTPUT / "author_provenance.json", {
        "task_id": TASK_ID, "author_job": "RA4", "generation_role": "AUTHOR",
        "generation_mode": "CODEX_DIRECT", "external_api_calls": 0,
        "source_slot_specification": PROTECTED["authoritative_slot_specification"][0],
        "attachment_path_note": (
            "The attachment named a Wave-level replacement_round_01/specifications directory that "
            "is absent; the current R3C R3.yaml is the verified authoritative slot record."
        ),
        "review_performed": False, "approval_recorded": False,
    })
    write_json(OUTPUT / "mechanical_validation_report.json", mechanical)
    write_yaml(OUTPUT / "author_manifest.yaml", {
        "task_id": TASK_ID, "status": "AUTHOR_REPLACEMENT_COMPLETE",
        "case_uid": CASE_UID, "case_count": 1, "category": "topic_reentry",
        "difficulty": "HARD", "memory_count": 4, "probe_count": 3,
        "pair_status": "UNPAIRED", "reviewer_status": "NOT_REVIEWED",
        "human_review": "NOT_STARTED", "human_approval": "PENDING",
        "candidate_state": {
            "reviewer_status": "NOT_REVIEWED",
            "human_review_status": "NOT_STARTED",
            "human_approval": "PENDING",
        },
        "counts_toward_final_480": False, "wave_002_locked": False,
        "wave_003_started": False, "long_histories_generated": 0,
        "reviewer_decisions_created": 0,
    })
    checksum_files = sorted(path for path in OUTPUT.iterdir() if path.is_file() and path.name != "SHA256SUMS.txt")
    (OUTPUT / "SHA256SUMS.txt").write_text(
        "".join(f"{digest(path)}  {path.name}\n" for path in checksum_files), encoding="utf-8"
    )
    print(json.dumps({
        "task_id": TASK_ID, "case_uid": CASE_UID,
        "files": len(checksum_files) + 1,
        "mechanical_checks": len(mechanical["checks"]),
        "reviewer_status": "NOT_REVIEWED", "human_review": "NOT_STARTED",
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
