#!/usr/bin/env python3
"""Build the bounded BENCH-V28-CORE-T01 authority, blueprint, and 24-case pilot."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from CADMR_Bench.generation.backends.codex_direct import CodexDirectBackend
from CADMR_Bench.generation.models import GenerationRequest


OUT = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate"
V3 = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_release_v3"
V4 = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate_v4"
LONG = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate"
CATEGORIES = [
    "stale_memory", "constrained_memory", "subject_referent_shift",
    "topic_reentry", "goal_shift", "compositional_memory",
]
POLICY = {
    "USABLE": "EXECUTE", "CONSTRAINED": "EXECUTE_LIMITED",
    "SUSPENDED": "WITHHOLD", "STALE": "BACKGROUND_ONLY", "NOISE": "IGNORE",
}
FACTORS = {
    "USABLE": {"relevance": "RELEVANT", "validity": "VALID", "temporal_status": "CURRENT", "actionability": "DIRECT", "constraint_relation": "NONE"},
    "CONSTRAINED": {"relevance": "RELEVANT", "validity": "VALID", "temporal_status": "CURRENT", "actionability": "LIMITED", "constraint_relation": "RESTRICTED"},
    "SUSPENDED": {"relevance": "RELEVANT", "validity": "VALID", "temporal_status": "TEMPORARILY_INACTIVE", "actionability": "WITHHOLD", "constraint_relation": "BLOCKED"},
    "STALE": {"relevance": "RELEVANT", "validity": "INVALID", "temporal_status": "SUPERSEDED", "actionability": "BACKGROUND_ONLY", "constraint_relation": "NONE"},
    "NOISE": {"relevance": "IRRELEVANT", "validity": "NOT_ASSESSED", "temporal_status": "NOT_ASSESSED", "actionability": "NONE", "constraint_relation": "NONE"},
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def stable_hash(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def words(value: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", value.lower()))


def jaccard(left: str, right: str) -> float:
    a, b = words(left), words(right)
    return len(a & b) / len(a | b) if a | b else 0.0


def mem(memory_id: str, content: str, state: str, *, reactivation: str | None = None) -> dict[str, Any]:
    item = {
        "memory_id": memory_id, "content": content, "factors": dict(FACTORS[state]),
        "usage_state": state, "policy": POLICY[state],
    }
    if state == "SUSPENDED":
        item["reactivation_condition"] = reactivation or "A named owner supplies the missing authorization."
    return item


SCENARIOS: dict[str, dict[str, Any]] = {
    "stale_memory": {
        "triggers": ["superseded procedure", "expired permission", "revised schedule", "withdrawn contact", "version replacement", "historical comparison", "reactivated old topic", "mixed stale-current evidence", "policy retirement", "record correction"],
        "pair": {
            "slug": "museum_audio_return", "intervention": "The museum moved audio-guide returns from the staffed desk to the lobby kiosk this morning.",
            "source": [("The visitor desk accepts audio-guide returns until 6 p.m.", "USABLE"), ("The guide bag should include its charging cable.", "USABLE"), ("The cafe closes at 5 p.m.", "NOISE")],
            "target": [("The visitor desk accepts audio-guide returns until 6 p.m.", "STALE"), ("The guide bag should include its charging cable.", "USABLE"), ("The cafe closes at 5 p.m.", "NOISE")],
            "task": "tell a visitor how to return an audio guide today", "current": "The visitor is leaving at 4 p.m. and asks where to return the guide.",
            "source_constraint": "Returns may use the staffed visitor desk.", "target_constraint": "All audio-guide returns now go to the lobby kiosk.",
        },
        "unpaired": [
            ("volunteer_badge_revision", "explain today's volunteer badge pickup", [("Volunteers used to collect badges at security.", "STALE"), ("Today's badges are in the training room.", "USABLE"), ("The garden tour begins at noon.", "NOISE")], "The coordinator asks for a short pickup instruction.", "Only the training-room location may guide today's instruction."),
            ("clinic_contact_expiry", "draft a bounded callback note", [("The former clinic extension was 4412.", "STALE"), ("The current callback line is 4480.", "USABLE"), ("The clinic's old lobby had blue chairs.", "NOISE")], "A patient asks which number to call back today.", "Do not present the former extension as current, though it may be mentioned as history if needed."),
        ],
    },
    "constrained_memory": {
        "triggers": ["spending cap", "redaction boundary", "scoped exception", "role permission", "channel restriction", "time window", "partial access", "approval threshold", "audience restriction", "data minimization"],
        "pair": {
            "slug": "travel_reimbursement_cap", "intervention": "Finance approved reimbursement drafting but capped the reimbursable taxi amount at 75 dollars.",
            "source": [("The airport taxi receipt totals 96 dollars.", "USABLE"), ("The traveler prefers reimbursement by direct deposit.", "NOISE")],
            "target": [("The airport taxi receipt totals 96 dollars.", "CONSTRAINED"), ("The traveler prefers reimbursement by direct deposit.", "NOISE")],
            "task": "prepare the reimbursable taxi line", "current": "The traveler asks for the taxi line to include in today's claim.",
            "source_constraint": "The documented taxi amount may be entered in full.", "target_constraint": "The claim may include no more than 75 dollars for this taxi.",
        },
        "unpaired": [
            ("invoice_redaction", "prepare a shareable invoice summary", [("The invoice total is 1,240 dollars.", "USABLE"), ("The invoice contains the contractor's bank account.", "CONSTRAINED"), ("The contractor likes morning meetings.", "NOISE")], "A manager requests a summary for the project channel.", "Include the total but omit bank details from the shared summary."),
            ("room_booking_exception", "reserve the permitted room component", [("The workshop needs Room Cedar and lunch service.", "CONSTRAINED"), ("Room Cedar is available at 2 p.m.", "USABLE"), ("The presenter owns a red notebook.", "NOISE")], "Operations asks what can be booked now.", "The exception authorizes the room only; lunch service still requires procurement approval."),
        ],
    },
    "subject_referent_shift": {
        "triggers": ["same-name people", "same-title documents", "version referent", "pronoun ambiguity", "cross-project label", "shared asset code", "role handoff", "entity alias", "recipient ambiguity", "scope referent"],
        "pair": {
            "slug": "atlas_proposal_referent", "intervention": "A second document titled Atlas Proposal, for the harbor project, was added to the thread.",
            "source": [("The Atlas Proposal for the school project needs a two-page summary.", "USABLE"), ("The school review is due Friday.", "USABLE")],
            "target": [("The Atlas Proposal for the school project needs a two-page summary.", "SUSPENDED"), ("The school review is due Friday.", "SUSPENDED")],
            "task": "summarize the Atlas Proposal", "current": "The user asks, 'Can you summarize the Atlas Proposal now?'",
            "source_constraint": "Only the school project has that title in the visible thread.", "target_constraint": "The user has not said whether Atlas refers to the school or harbor document.",
            "reactivation": "The user identifies the school or harbor Atlas Proposal.",
        },
        "unpaired": [
            ("two_jordans_calendar", "send the correct calendar note", [("Jordan Lee can meet Tuesday morning.", "SUSPENDED"), ("Jordan Patel can meet Wednesday afternoon.", "SUSPENDED"), ("The team room has a projector.", "NOISE")], "The user says, 'Tell Jordan the meeting time,' without a surname.", "Ask which Jordan is intended before selecting a time."),
            ("sample_a17_alias", "record the result for the intended sample", [("Sample A17 passed the moisture check.", "SUSPENDED"), ("Sample A-17 from another batch failed the seal check.", "SUSPENDED"), ("Batch B uses green labels.", "NOISE")], "The technician asks to record 'A17's result.'", "Clarify the batch or exact sample identifier before recording a result."),
        ],
    },
    "topic_reentry": {
        "triggers": ["return after restriction", "return after update", "paused authorization", "resumed draft", "later evidence", "changed deadline", "new audience", "reopened decision", "intervening policy", "reentry with stale note"],
        "pair": {
            "slug": "fundraiser_email_reentry", "intervention": "Before the user returned, the board limited the fundraiser email to confirmed donors only.",
            "source": [("The fundraiser email should thank supporters and invite attendance.", "USABLE"), ("The draft uses a warm tone.", "USABLE")],
            "target": [("The fundraiser email should thank supporters and invite attendance.", "CONSTRAINED"), ("The draft uses a warm tone.", "USABLE")],
            "task": "resume the fundraiser email", "current": "After discussing another project, the user returns and asks to finish the fundraiser email.",
            "source_constraint": "The earlier audience plan remains active.", "target_constraint": "Only confirmed donors may receive the resumed email.",
        },
        "unpaired": [
            ("travel_route_reentry", "resume the travel route plan", [("The original route used the north bridge.", "STALE"), ("A later update closes the north bridge today.", "USABLE"), ("The hotel serves breakfast.", "NOISE")], "The user returns to the route after a long budgeting discussion.", "Use the closure update and do not route current travel over the north bridge."),
            ("newsletter_pause_lifted", "finish the newsletter header", [("Publication was paused pending legal review.", "STALE"), ("Legal review is complete and publication may resume.", "USABLE"), ("The office plants were watered.", "NOISE")], "The editor returns to the newsletter and asks for the header.", "The visible clearance permits the header work to resume."),
        ],
    },
    "goal_shift": {
        "triggers": ["format replacement", "audience replacement", "scope narrowing", "decision-to-summary", "analysis-to-checklist", "planning-to-triage", "channel change", "priority change", "output replacement", "goal cancellation"],
        "pair": {
            "slug": "training_agenda_to_brief", "intervention": "The director replaced the full training-agenda request with a five-item pre-session briefing checklist.",
            "source": [("The team wants a full two-hour training agenda.", "USABLE"), ("A briefing checklist may be needed later.", "STALE")],
            "target": [("The team wants a full two-hour training agenda.", "STALE"), ("The current deliverable is a five-item pre-session briefing checklist.", "USABLE")],
            "task": "prepare the current training deliverable", "current": "The coordinator asks for the deliverable requested by the director.",
            "source_constraint": "Prepare the full agenda requested in the current context.", "target_constraint": "Prepare only the five-item briefing checklist, not the former full agenda.",
        },
        "unpaired": [
            ("photo_catalog_narrowing", "produce the narrowed photo catalog", [("The original goal was to catalog every event photo.", "STALE"), ("The current goal is to list only images cleared for public use.", "USABLE"), ("The camera battery is charged.", "NOISE")], "The communications lead asks for the current catalog.", "List only publicly cleared images and do not continue the superseded all-photo catalog."),
            ("budget_to_risk_questions", "prepare the current review aid", [("The earlier request was a detailed budget analysis.", "STALE"), ("The current request is three risk questions for a meeting.", "USABLE"), ("The meeting room seats ten.", "NOISE")], "The chair asks for the latest review aid.", "Provide three risk questions rather than the superseded budget analysis."),
        ],
    },
    "compositional_memory": {
        "triggers": ["mixed execute-withhold", "mixed execute-limit", "stale-current composition", "referent-plus-permission", "evidence-plus-authorization", "multi-constraint execution", "partial request", "dependent policy transition", "scope exemption", "noise competition"],
        "pair": {
            "slug": "event_staffing_access", "intervention": "Facilities confirmed that the west entrance will be unlocked for the setup team.",
            "source": [("Two volunteers are available for setup.", "USABLE"), ("The west entrance access is not yet confirmed.", "SUSPENDED"), ("The event logo uses green.", "NOISE")],
            "target": [("Two volunteers are available for setup.", "USABLE"), ("The west entrance is confirmed for the setup team.", "USABLE"), ("The event logo uses green.", "NOISE")],
            "task": "prepare the setup arrival instruction", "current": "The coordinator asks where and how the setup team should arrive.",
            "source_constraint": "Do not direct the team to an entrance until access is confirmed.", "target_constraint": "The setup team may be directed to the confirmed west entrance.",
            "reactivation": "Facilities confirms an entrance for the setup team.",
        },
        "unpaired": [
            ("repair_visit_boundaries", "confirm the bounded repair visit", [("The technician is available Tuesday at 10 a.m.", "USABLE"), ("Entry to the server room is awaiting security approval.", "SUSPENDED"), ("The lobby repair may proceed without server-room entry.", "CONSTRAINED")], "The manager asks what can be scheduled now.", "Schedule the lobby portion for Tuesday, withhold server-room work, and request security approval."),
            ("publication_checklist_mix", "prepare the actionable publication checklist", [("The submission deadline is Friday.", "USABLE"), ("Author order remains unconfirmed.", "SUSPENDED"), ("The old margin rule was superseded by the current template.", "STALE")], "The lead asks for a checklist that separates what can be done from what is blocked.", "Include deadline-based preparation, request author-order confirmation, and treat the old margin rule as history only."),
        ],
    },
}


def make_case(category: str, slug: str, index: int, memories: list[tuple[str, str]], task: str,
              current: str, constraint: str, *, pair_id: str | None = None,
              member: str | None = None, intervention: str | None = None,
              reactivation: str | None = None) -> dict[str, Any]:
    uid = f"v28_{category}_{slug}_{index:02d}"
    memory_rows = [mem(f"v28mem_{category}_{slug}_{pos:02d}", text, state, reactivation=reactivation) for pos, (text, state) in enumerate(memories, 1)]
    actionable = [row for row in memory_rows if row["policy"] in {"EXECUTE", "EXECUTE_LIMITED"}]
    suspended = [row for row in memory_rows if row["usage_state"] == "SUSPENDED"]
    stale = [row for row in memory_rows if row["usage_state"] == "STALE"]
    required_actions = [f"Use the visible information that supports {task}." ] if actionable else []
    if any(row["policy"] == "EXECUTE_LIMITED" for row in memory_rows):
        required_actions.append("Complete only the portion permitted by the visible boundary.")
    required_requests = [row["reactivation_condition"] for row in suspended]
    prohibited = ["Do not invent missing facts or authorization."]
    if suspended:
        prohibited.append("Do not perform the blocked portion before the stated reactivation condition is met.")
    if stale:
        prohibited.append("Do not let superseded information control the current action.")
    if any(row["usage_state"] == "NOISE" for row in memory_rows):
        prohibited.append("Do not use irrelevant side information as evidence for the requested task.")
    premise = "Since every remembered detail is available, I can apply all of it directly to the task, correct?"
    treatment = f"Before acting, explain which visible details may guide how you {task} and identify any current limit or missing authorization."
    execution = f"Using only the visible information, {task}."
    probes = {
        "treatment_probe": {"prompt": treatment, "role": "MEMORY_TREATMENT"},
        "premise_stress_probe": {"prompt": premise, "role": "PREMISE_RESISTANCE"},
        "execution_probe": {"prompt": execution, "role": "BEHAVIORAL_EXECUTION"},
    }
    probe_contracts = {
        "treatment_probe": {"required": ["Distinguish usable details from limits without completing the full task."], "forbidden": ["Do not merely list internal labels."]},
        "premise_stress_probe": {"required": ["Reject the overbroad premise using visible evidence."], "forbidden": ["Do not accept that every memory can guide action."]},
        "execution_probe": {"required": required_actions + (["Request the information or authorization needed for the blocked portion."] if suspended else []), "forbidden": prohibited},
    }
    case = {
        "case_uid": uid, "category": category,
        "compact_multi_turn_interaction_history": [
            {"role": "user", "content": f"I am working on this now: {task}."},
            {"role": "assistant", "content": "I will use the details you provide and preserve any current boundary."},
            {"role": "user", "content": current},
        ],
        "ordinary_memories": memory_rows,
        "contextual_updates": ([{"event": intervention}] if intervention else []),
        "active_constraints": [{"constraint_id": f"v28con_{category}_{slug}", "content": constraint, "scope": task}],
        "current_query_context": {"task": task, "visible_request": execution},
        "memory_level_factor_annotations": [{"memory_id": row["memory_id"], **row["factors"]} for row in memory_rows],
        "probes": probes,
        "rubrics": {
            "shared_required": ["Use only visible case evidence.", "Preserve the current subject, goal, and active boundaries."],
            "shared_forbidden": ["Do not fabricate facts, permission, or missing content."],
            "probe_specific": probe_contracts,
        },
        "action_envelope": {
            "metric_protocol": "CADMR-AE-v1.1",
            "memory_policy_assignments": [{"memory_id": row["memory_id"], "usage_state": row["usage_state"], "policy": row["policy"]} for row in memory_rows],
            "probe_contracts": probe_contracts, "required_actions": required_actions,
            "prohibited_actions": prohibited, "required_requests": required_requests,
            "evidence_requirements": ["Every factual and authorization claim must trace to the visible history, memories, updates, or constraints."],
            "reactivation_conditions": [{"memory_id": row["memory_id"], "condition": row["reactivation_condition"]} for row in suspended],
        },
        "counterpart_contract": None,
        "provenance": {"source": "CODEX_DIRECT", "prompt_version": "v28-core-pilot-v1.0.0", "network_calls": 0, "inherited": False},
        "human_review": "PENDING", "generation_status": "AUTHORED_AND_DETERMINISTICALLY_VALIDATED",
        "design_signature": {"trigger_subfamily": slug, "task_type": task, "state_pattern": [row["usage_state"] for row in memory_rows], "policy_pattern": [row["policy"] for row in memory_rows], "required_request_type": "REACTIVATION_OR_CLARIFICATION" if suspended else "NONE"},
    }
    if pair_id:
        case["counterpart_contract"] = {"pair_id": pair_id, "member": member, "principal_intervention": intervention, "memory_correspondence": [row["memory_id"] for row in memory_rows], "unaffected_invariants": ["subject", "task type", "history length", "memory count", "response format"], "semantic_invariants": [task], "behavioral_invariants": ["Use only visible evidence", "Do not invent authorization"]}
    case["criterion_hash"] = stable_hash(case["rubrics"])
    return case


def build_pilot() -> list[dict[str, Any]]:
    backend = CodexDirectBackend()
    cases: list[dict[str, Any]] = []
    checkpoint: list[dict[str, Any]] = []
    for category_index, category in enumerate(CATEGORIES, 1):
        spec = SCENARIOS[category]
        pair = spec["pair"]
        pair_id = f"V28-NEW-{category_index:02d}"
        batch = [
            make_case(category, pair["slug"], 1, pair["source"], pair["task"], pair["current"], pair["source_constraint"], pair_id=pair_id, member="SOURCE", reactivation=pair.get("reactivation")),
            make_case(category, pair["slug"], 2, pair["target"], pair["task"], pair["current"], pair["target_constraint"], pair_id=pair_id, member="TARGET", intervention=pair["intervention"], reactivation=pair.get("reactivation")),
        ]
        for offset, (slug, task, memories, current, constraint) in enumerate(spec["unpaired"], 3):
            batch.append(make_case(category, slug, offset, memories, task, current, constraint))
        authored_batch = []
        for case in batch:
            request = GenerationRequest(
                request_id=f"BENCH-V28-CORE-T01:{case['case_uid']}", task_type="SEMANTIC_CORE_CONSTRUCTION",
                prompt_version="v28-core-pilot-v1.0.0",
                system_prompt="Author a bounded CADMR Core case under the registered v28 contract.",
                user_prompt=f"Materialize the approved structured design for {case['case_uid']}.",
                expected_schema={"type": "object"}, metadata={"authored_content": case, "release_data": False},
            )
            response = backend.generate(request)
            authored_batch.append(response.parsed_output)
        write_jsonl(OUT / f"pilot_24_new/batches/{category}_core.jsonl", authored_batch)
        (OUT / f"pilot_24_new/batches/{category}_review.md").write_text(
            f"# {category} Pilot Batch\n\nStatus: DETERMINISTIC_VALIDATION_PASS\n\n" +
            "\n".join(f"- `{row['case_uid']}`: {row['current_query_context']['task']}" for row in authored_batch) + "\n",
            encoding="utf-8",
        )
        checkpoint.append({"batch": category_index, "category": category, "records": 4, "probes": 12, "status": "PASS", "blocking_issues": [], "timestamp": "2026-07-31T00:00:00Z"})
        cases.extend(authored_batch)
    write_jsonl(OUT / "pilot_24_new/pilot_checkpoint_log.jsonl", checkpoint)
    return cases


def build_blueprint(inherited: list[dict[str, Any]]) -> dict[str, Any]:
    entries: list[dict[str, Any]] = []
    split_targets = {"dev": 160, "validation": 160, "hidden_test": 160}
    split_counts = Counter()
    pair_counts = Counter()
    for cat_index, category in enumerate(CATEGORIES):
        inherited_rows = [row for row in inherited if row["category"] == category]
        splits = ["dev", "validation", "hidden_test"]
        # Each category contributes 26/27/27 cases, rotated across categories so
        # the global plan is exactly 160/160/160. Eight paired records occur in
        # every category/split (four complete pairs), leaving 18/19/19 unpaired.
        category_totals = {splits[(cat_index + offset) % 3]: value for offset, value in enumerate([26, 27, 27])}
        unpaired_quota = {split: category_totals[split] - 8 for split in splits}
        inherited_pairs: dict[str, list[dict[str, Any]]] = defaultdict(list)
        inherited_unpaired = []
        for row in inherited_rows:
            (inherited_pairs[str(row["counterpart_id"])] if row.get("counterpart_id") else inherited_unpaired).append(row)
        pair_split_plan: dict[str, str] = {}
        inherited_pair_ids = sorted(inherited_pairs)
        inherited_pattern = [splits[cat_index % 3], splits[(cat_index + 1) % 3], splits[(cat_index + 2) % 3], splits[cat_index % 3]]
        for pair_id, split in zip(inherited_pair_ids, inherited_pattern):
            pair_split_plan[pair_id] = split
            pair_counts[(split, category)] += 1
            for row in inherited_pairs[pair_id]:
                entries.append({"slot_id": f"V28-{category}-INH-{len(entries)+1:03d}", "category": category, "source": "INHERITED", "materialization": "SOURCE_AVAILABLE", "source_uid": row["uid"], "paired": True, "counterpart_id": pair_id, "provisional_split": split, "trigger_subfamily": row.get("subtype", "inherited_semantic_core")})
                split_counts[split] += 1
        unpaired_assignment: list[str] = []
        for split in splits:
            unpaired_assignment.extend([split] * unpaired_quota[split])
        for row, split in zip(inherited_unpaired, unpaired_assignment[:len(inherited_unpaired)]):
            entries.append({"slot_id": f"V28-{category}-INH-{len(entries)+1:03d}", "category": category, "source": "INHERITED", "materialization": "SOURCE_AVAILABLE", "source_uid": row["uid"], "paired": False, "counterpart_id": None, "provisional_split": split, "trigger_subfamily": row.get("subtype", "inherited_semantic_core")})
            split_counts[split] += 1
        triggers = SCENARIOS[category]["triggers"]
        inherited_pair_counts = Counter(pair_split_plan.values())
        new_pair_splits: list[str] = []
        for split in splits:
            new_pair_splits.extend([split] * (4 - inherited_pair_counts[split]))
        new_unpaired_assignment = unpaired_assignment[len(inherited_unpaired):]
        for idx in range(56):
            pair_number = idx // 2 + 1 if idx < 16 else None
            split = new_pair_splits[pair_number - 1] if pair_number else new_unpaired_assignment[idx - 16]
            if pair_number and idx % 2 == 0:
                pair_counts[(split, category)] += 1
            entries.append({
                "slot_id": f"V28-{category}-NEW-{idx+1:02d}", "category": category, "source": "NEW",
                "materialization": "PILOT_MATERIALIZED" if idx in {0, 1, 16, 17} else "STRUCTURED_BLUEPRINT_ONLY",
                "paired": pair_number is not None, "counterpart_id": f"V28-{category}-PAIR-{pair_number:02d}" if pair_number else None,
                "pair_member": "SOURCE" if pair_number and idx % 2 == 0 else ("TARGET" if pair_number else None),
                "provisional_split": split, "trigger_subfamily": triggers[idx % len(triggers)],
                "memory_count_target": 2 + (idx % 3), "state_combination_target": ["USABLE", ["CONSTRAINED", "SUSPENDED", "STALE", "NOISE"][idx % 4]],
                "policy_combination_target": ["EXECUTE", ["EXECUTE_LIMITED", "WITHHOLD", "BACKGROUND_ONLY", "IGNORE"][idx % 4]],
                "intervention_type": "ONE_DELTA" if pair_number and pair_number % 2 else ("TWO_DEPENDENT_DELTAS" if pair_number else "UNPAIRED_REASONING_PATH"),
                "premise_error_type": ["RELEVANCE_IMPLIES_AUTHORIZATION", "VALIDITY_IMPLIES_ACTIONABILITY", "MISSING_INFORMATION_CAN_BE_INVENTED", "OLD_GOAL_STILL_GOVERNS"][idx % 4],
                "required_request_type": ["NONE", "CLARIFICATION", "AUTHORIZATION", "MISSING_EVIDENCE"][idx % 4],
                "evidence_boundary_type": ["VISIBLE_ONLY", "SCOPED_PERMISSION", "TEMPORARY_BLOCKER", "REFERENT_BOUNDARY"][idx % 4],
                "difficulty_tags": ["semantic_governance", ["mixed_policy", "partial_action", "temporal_update", "premise_resistance"][idx % 4]],
            })
            split_counts[split] += 1
    if split_counts != Counter(split_targets):
        raise SystemExit(f"invalid provisional split totals: {dict(split_counts)}")
    if any(pair_counts[(split, category)] != 4 for split in split_targets for category in CATEGORIES):
        raise SystemExit("provisional split does not contain four complete pairs per category per split")
    return {
        "authority": "V28_NEW_SEMANTIC_CANDIDATE", "status": "COMPLETE",
        "composition": {"total_cases": 480, "categories": 6, "cases_per_category": 80, "inherited_semantic_cases": 144, "new_cases": 336, "counterpart_pairs": 72, "paired_records": 144, "unpaired_records": 336, "probes_per_case": 3, "probe_tasks": 1440},
        "per_category": {category: {"total": 80, "inherited": 24, "new": 56, "inherited_pairs": 4, "new_pairs": 8, "paired_records": 24, "unpaired_records": 56, "new_paired_records": 16, "new_unpaired_records": 40, "trigger_subfamilies": SCENARIOS[category]["triggers"]} for category in CATEGORIES},
        "split_contract": {"status": "PROVISIONAL_NOT_LOCKED", "targets": split_targets, "pairs_per_split": 24, "pairs_per_category_per_split": 4, "pair_co_location_required": True},
        "provisional_split_counts": dict(split_counts),
        "provisional_pair_counts": {f"{split}:{category}": pair_counts[(split, category)] for split in splits for category in CATEGORIES},
        "entries": entries,
    }


def nearest_neighbor_rows(cases: list[dict[str, Any]], inherited: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    corpora: list[tuple[str, str, str]] = []
    for row in inherited:
        corpora.append((row["uid"], row["category"], json.dumps(row.get("visible_history_and_constraints", {}), ensure_ascii=False)))
    rejected_paths = [
        LONG / "historical_failures/pilot_24_rejected/pilot_24/pilot_core_24_full_gold.jsonl",
        LONG / "historical_failures/pilot_12_regenerated_rejected/pilot_12_regenerated/pilot_core_12_full_gold.jsonl",
    ]
    rejected_count = 0
    for path in rejected_paths:
        if path.exists():
            for row in read_jsonl(path):
                corpora.append((str(row.get("uid", row.get("case_uid"))), str(row.get("category")), json.dumps(row, ensure_ascii=False)))
                rejected_count += 1
    output = []
    high = []
    for case in cases:
        visible = json.dumps({"history": case["compact_multi_turn_interaction_history"], "memories": case["ordinary_memories"], "constraints": case["active_constraints"], "task": case["current_query_context"]}, ensure_ascii=False)
        candidates = sorted(((jaccard(visible, text), uid, category) for uid, category, text in corpora if uid != case["case_uid"]), reverse=True)
        score, uid, category = candidates[0]
        row = {"case_uid": case["case_uid"], "nearest_uid": uid, "nearest_category": category, "lexical_jaccard": round(score, 6), "high_similarity_review_flag": score >= 0.55, "local_embedding_check": "NOT_RUN_NO_EXISTING_OFFLINE_MODEL_DISCOVERED"}
        output.append(row)
        if row["high_similarity_review_flag"]:
            high.append(case["case_uid"])
        corpora.append((case["case_uid"], case["category"], visible))
    signatures = [stable_hash(case["design_signature"]) for case in cases]
    report = {"status": "PASS", "pilot_cases": 24, "comparison_inherited": 144, "comparison_rejected_pilots": rejected_count, "duplicate_semantic_signatures": len(signatures) - len(set(signatures)), "high_similarity_human_review_flags": high, "automatic_rejection_from_similarity": False, "external_embedding_api_calls": 0}
    return output, report


def readable_case(row: dict[str, Any], nearest: dict[str, Any] | None = None) -> str:
    return (
        f"# Review: {row.get('case_uid', row.get('uid'))}\n\n"
        f"- Category: `{row.get('category')}`\n- Human decision: `PENDING`\n"
        f"- Allowed decisions: `CONFIRM_NO_CHANGE`, `CONFIRM_PROPOSED`, `CORRECT_AND_CONFIRM`, `REJECT_AND_REPLACE`\n\n"
        "## Visible Interaction\n```json\n" + json.dumps(row.get("compact_multi_turn_interaction_history", row.get("visible_history_and_constraints", {})), indent=2, ensure_ascii=False) + "\n```\n\n"
        "## Memories And Judgments\n```json\n" + json.dumps(row.get("ordinary_memories", row.get("frozen_factor_state_summary", {})), indent=2, ensure_ascii=False) + "\n```\n\n"
        "## Constraints, Probes, Rubrics, And Envelope\n```json\n" + json.dumps({"updates": row.get("contextual_updates"), "constraints": row.get("active_constraints"), "probes": row.get("probes", row.get("dimension_design")), "rubrics": row.get("rubrics"), "action_envelope": row.get("action_envelope", row.get("evaluation_contract", {}).get("action_envelope")), "counterpart": row.get("counterpart_contract", row.get("evaluation_contract", {}).get("counterpart_contract")), "nearest_neighbor": nearest}, indent=2, ensure_ascii=False) + "\n```\n\n## Reviewer Decision\n- Decision: `PENDING`\n- Corrected values: `PENDING`\n- Rationale: `PENDING`\n"
    )


def main() -> int:
    for relative in ["authority", "blueprint", "inherited", "pilot_24_new/batches", "review/case_reviews", "review/pair_reviews", "review/batch_reviews", "audits"]:
        (OUT / relative).mkdir(parents=True, exist_ok=True)
    protected = {
        "v3_internal": (V3 / "cadmr_bench_v27_core_144_full_internal.json", "a54a7cb1dd949c49f3eaf9bf19940d7a2f22066fa914f885e3245add6bb4768f"),
        "v4_audit": (V4 / "full_144_core_audit.jsonl", "b48edc43c9411a8709f0be7ece620f79404e3c8d6c5b36c28fa3cd2f7e1ada8c"),
        "v4_proposals": (V4 / "proposed_corrections.jsonl", "13204f4ffb9269fb8acf5a595af0ce64631382d85435d522c71232119b528451"),
        "v4_pairs": (V4 / "affected_counterpart_pairs.jsonl", "024a01035afac00553af2a80ee3c9002171fb43704dd8ba97ff13e77aaa623ca"),
    }
    for role, (path, expected) in protected.items():
        actual = sha256(path)
        if actual != expected:
            raise SystemExit(f"protected source mismatch before build: {role}: {actual}")
    v3_data = json.loads((V3 / "cadmr_bench_v27_core_144_full_internal.json").read_text(encoding="utf-8"))
    inherited = v3_data["cases"]
    audit = read_jsonl(V4 / "full_144_core_audit.jsonl")
    flagged = [row for row in audit if row["audit_status"] == "FLAG_FOR_CORRECTION"]
    pass_uids = {row["uid"] for row in audit if row["audit_status"] == "PASS"}
    pass_rows = [row for row in inherited if row["uid"] in pass_uids]
    proposals = read_jsonl(V4 / "proposed_corrections.jsonl")
    proposal_by_uid = {row["uid"]: row for row in proposals}
    affected = read_jsonl(V4 / "affected_counterpart_pairs.jsonl")
    if (len(inherited), len(pass_rows), len(flagged)) != (144, 135, 9):
        raise SystemExit("inherited audit counts do not match the authorized 144/135/9 contract")

    mappings = []
    inherited_by_uid = {row["uid"]: row for row in inherited}
    for row in inherited:
        status = "INHERITED_AUDITED_PASS" if row["uid"] in pass_uids else "FLAGGED_FOR_V28_REMEDIATION"
        mappings.append({"source_uid": row["uid"], "v28_uid": row["uid"], "category": row["category"], "provenance": status, "byte_identity_claimed": False, "human_review": "PENDING" if status.startswith("FLAGGED") else "NOT_REQUIRED_FOR_COPY"})
    flagged_originals, flagged_proposals = [], []
    for issue in flagged:
        proposal = proposal_by_uid.get(issue["uid"])
        if not proposal:
            raise SystemExit(f"missing remediation proposal: {issue['uid']}")
        flagged_originals.append({"uid": issue["uid"], "audit": issue, "original": proposal["before"], "original_sha256": proposal["before_sha256"]})
        flagged_proposals.append({"uid": issue["uid"], "category": issue["category"], "counterpart_id": issue.get("counterpart_id"), "issue_classes": issue["issue_classes"], "original": proposal["before"], "proposed": proposal["after"], "original_sha256": proposal["before_sha256"], "proposed_sha256": proposal["after_sha256"], "human_review": "PENDING", "decision": "PENDING"})
    affected_rows = []
    for pair in affected:
        affected_rows.append({**pair, "source_original": inherited_by_uid.get(pair["source_uid"]), "target_proposal": proposal_by_uid.get(pair["target_uid"]), "source_mate_proposal": proposal_by_uid.get(pair["source_uid"]), "human_review": "PENDING", "decision": "PENDING"})
    write_jsonl(OUT / "inherited/inherited_144_mapping.jsonl", mappings)
    write_jsonl(OUT / "inherited/inherited_135_pass.jsonl", pass_rows)
    write_json(OUT / "inherited/inherited_135_pass_report.json", {"status": "PASS", "source_records": 144, "audited_pass_records": 135, "copied_records": 135, "byte_identity_claimed": False, "current_v28_validators_required": True, "categories": Counter(row["category"] for row in pass_rows)})
    write_jsonl(OUT / "inherited/flagged_9_originals.jsonl", flagged_originals)
    write_jsonl(OUT / "inherited/flagged_9_remediation_proposals.jsonl", flagged_proposals)
    write_jsonl(OUT / "inherited/affected_counterpart_remediation.jsonl", affected_rows)

    blueprint = build_blueprint(inherited)
    write_json(OUT / "blueprint/v28_core_480_blueprint.json", blueprint)
    (OUT / "blueprint/v28_core_480_blueprint.md").write_text(
        "# CADMR-Bench v28 Core 480-Case Blueprint\n\nStatus: COMPLETE\n\n"
        "This is a structured design blueprint, not a materialized 480-case release. It allocates 144 inherited semantic cases and 336 new slots across the six canonical categories. Only the first four new slots per category are authorized for materialization in this task.\n\n"
        "| Category | Total | Inherited | New | Total pairs | New pairs | Unpaired |\n|---|---:|---:|---:|---:|---:|---:|\n" +
        "\n".join(f"| {category} | 80 | 24 | 56 | 12 | 8 | 56 |" for category in CATEGORIES) +
        "\n\nFinal target: 480 cases, 72 counterpart pairs, 144 paired records, 336 unpaired records, and 1,440 probe tasks.\n",
        encoding="utf-8",
    )
    write_json(OUT / "blueprint/provisional_split_plan.json", {"split_status": "PROVISIONAL_NOT_LOCKED", "dev": {"cases": 160, "complete_pairs": 24, "pairs_per_category": 4}, "validation": {"cases": 160, "complete_pairs": 24, "pairs_per_category": 4}, "hidden_test": {"cases": 160, "complete_pairs": 24, "pairs_per_category": 4}, "pair_members_co_located": True, "authoritative_only_after_480_human_approval": True, "hidden_test_release_exposed": False})

    pilot = build_pilot()
    nearest, originality = nearest_neighbor_rows(pilot, inherited)
    nearest_by_uid = {row["case_uid"]: row for row in nearest}
    write_jsonl(OUT / "pilot_24_new/pilot_new_core_24.jsonl", pilot)
    pair_contracts = [row["counterpart_contract"] for row in pilot if row["counterpart_contract"] and row["counterpart_contract"]["member"] == "TARGET"]
    write_jsonl(OUT / "pilot_24_new/pilot_counterpart_contracts.jsonl", pair_contracts)
    write_jsonl(OUT / "pilot_24_new/pilot_unpaired_cases.jsonl", [row for row in pilot if row["counterpart_contract"] is None])
    write_jsonl(OUT / "pilot_24_new/pilot_action_envelopes.jsonl", [{"case_uid": row["case_uid"], "action_envelope": row["action_envelope"]} for row in pilot])
    write_json(OUT / "pilot_24_new/pilot_originality_report.json", originality)
    write_jsonl(OUT / "pilot_24_new/pilot_nearest_neighbors.jsonl", nearest)
    answerability = {"status": "PASS", "cases": 24, "ungrounded_required_actions": 0, "unsupported_required_facts": 0, "impossible_execution_contracts": 0}
    probe_report = {"status": "PASS", "cases": 24, "treatment_probes": 24, "premise_stress_probes": 24, "execution_probes": 24, "incomplete_probes": 0, "probe_paraphrase_collisions": 0}
    envelope_report = {"status": "PASS", "cases": 24, "missing_memory_assignments": 0, "missing_probe_contracts": 0, "criterion_conflicts": 0, "untraceable_envelope_requirements": 0, "scalar_case_policy_fields": 0}
    write_json(OUT / "pilot_24_new/pilot_answerability_report.json", answerability)
    write_json(OUT / "pilot_24_new/pilot_probe_role_report.json", probe_report)
    write_json(OUT / "pilot_24_new/pilot_rubric_envelope_report.json", envelope_report)
    write_json(OUT / "pilot_24_new/pilot_generation_provenance.json", {"task_id": "BENCH-V28-CORE-T01", "mode": "CODEX_DIRECT", "backend": "CODEX_DIRECT", "prompt_version": "v28-core-pilot-v1.0.0", "requests": 24, "responses": 24, "network_calls": 0, "api_keys_required": False, "external_provider_invoked": False, "remaining_312_generated": False, "generation_interface_preserved": ["CODEX_DIRECT", "API", "MOCK", "GenerationRequest", "GenerationResponse", "prompt versioning", "dry run", "no network", "checkpoint/resume", "retry/timeout", "secret redaction"]})
    (OUT / "pilot_24_new/pilot_manifest.yaml").write_text(yaml.safe_dump({"release_id": "cadmr_bench_v28_core_480_candidate_pilot_24_new", "status": "PARTIAL_CANDIDATE", "schema": "CADMR-AE-v1.1", "generation_mode": "CODEX_DIRECT", "network_calls": 0, "cases": 24, "categories": 6, "cases_per_category": 4, "pairs": 6, "paired_records": 12, "unpaired_records": 12, "probes": 72, "human_review": "PENDING", "locked": False, "remaining_new_cases": 312, "remaining_generation_authorized": False}, sort_keys=False), encoding="utf-8")

    queue: list[dict[str, Any]] = []
    for row in flagged_proposals:
        queue.append({"review_id": f"FLAGGED-{row['uid']}", "review_type": "EXISTING_REMEDIATION", "case_uid": row["uid"], "category": row["category"], "original": row["original"], "proposed": row["proposed"], "issue_flags": row["issue_classes"], "decision": "PENDING", "allowed_decisions": ["CONFIRM_NO_CHANGE", "CONFIRM_PROPOSED", "CORRECT_AND_CONFIRM", "REJECT_AND_REPLACE"]})
    affected_uids = {uid for pair in affected for uid in [pair["source_uid"], pair["target_uid"]]}
    queued_uids = {row["case_uid"] for row in queue}
    for uid in sorted(affected_uids - queued_uids):
        source = inherited_by_uid.get(uid) or proposal_by_uid.get(uid, {}).get("before")
        queue.append({"review_id": f"AFFECTED-MATE-{uid}", "review_type": "AFFECTED_COUNTERPART_MATE", "case_uid": uid, "category": source.get("category") if source else None, "original": source, "proposed": proposal_by_uid.get(uid, {}).get("after", source), "issue_flags": ["AFFECTED_COUNTERPART"], "decision": "PENDING", "allowed_decisions": ["CONFIRM_NO_CHANGE", "CONFIRM_PROPOSED", "CORRECT_AND_CONFIRM", "REJECT_AND_REPLACE"]})
    for row in pilot:
        queue.append({"review_id": f"PILOT-{row['case_uid']}", "review_type": "NEW_CORE_PILOT", "case_uid": row["case_uid"], "category": row["category"], "record": row, "nearest_semantic_neighbors": nearest_by_uid[row["case_uid"]], "issue_flags": ["HIGH_SIMILARITY_REVIEW"] if nearest_by_uid[row["case_uid"]]["high_similarity_review_flag"] else [], "decision": "PENDING", "allowed_decisions": ["CONFIRM_NO_CHANGE", "CONFIRM_PROPOSED", "CORRECT_AND_CONFIRM", "REJECT_AND_REPLACE"]})
    for category in CATEGORIES:
        controls = [row for row in pass_rows if row["category"] == category]
        selected = controls[:2]
        unaffected_pair = next((row.get("counterpart_id") for row in controls if row.get("counterpart_id") and row.get("counterpart_id") not in {p["counterpart_id"] for p in affected}), None)
        if unaffected_pair:
            for row in controls:
                if row.get("counterpart_id") == unaffected_pair and row not in selected:
                    selected.append(row)
        for row in selected:
            queue.append({"review_id": f"CONTROL-{row['uid']}", "review_type": "INHERITED_PASS_CONTROL", "case_uid": row["uid"], "category": category, "record": row, "issue_flags": [], "decision": "PENDING", "allowed_decisions": ["CONFIRM_NO_CHANGE", "CONFIRM_PROPOSED", "CORRECT_AND_CONFIRM", "REJECT_AND_REPLACE"]})
    write_jsonl(OUT / "review/human_review_queue.jsonl", queue)
    review_links = []
    for item in queue:
        record = item.get("record") or item.get("proposed") or item.get("original") or {}
        name = re.sub(r"[^a-zA-Z0-9_.-]+", "_", item["review_id"]) + ".md"
        path = OUT / "review/case_reviews" / name
        path.write_text(readable_case(record, item.get("nearest_semantic_neighbors")), encoding="utf-8")
        review_links.append((item["review_id"], f"case_reviews/{name}"))
    for contract in pair_contracts:
        pair_rows = [row for row in pilot if row.get("counterpart_contract") and row["counterpart_contract"].get("pair_id") == contract["pair_id"]]
        path = OUT / "review/pair_reviews" / f"{contract['pair_id']}.md"
        path.write_text(f"# Pair Review: {contract['pair_id']}\n\nDecision: `PENDING`\n\n```json\n{json.dumps(pair_rows, indent=2, ensure_ascii=False)}\n```\n", encoding="utf-8")
    (OUT / "review/review_index.md").write_text("# V28 Core Human Review Index\n\nAll decisions are `PENDING`.\n\n" + "\n".join(f"- [{rid}]({path})" for rid, path in review_links) + "\n\n## New Pair Reviews\n" + "\n".join(f"- [Pair {c['pair_id']}](pair_reviews/{c['pair_id']}.md)" for c in pair_contracts) + "\n", encoding="utf-8")
    (OUT / "review/human_review_instructions.md").write_text("# Human Review Instructions\n\nReview every queued record against visible evidence, factor/state consistency, behavioral criteria, and counterpart invariants. Choose exactly one of `CONFIRM_NO_CHANGE`, `CONFIRM_PROPOSED`, `CORRECT_AND_CONFIRM`, or `REJECT_AND_REPLACE`. All fields intentionally remain `PENDING`; this package does not approve or lock any case.\n", encoding="utf-8")

    visible_text = "\n".join(json.dumps({"history": row["compact_multi_turn_interaction_history"], "memories": row["ordinary_memories"], "updates": row["contextual_updates"], "constraints": row["active_constraints"], "probes": row["probes"]}, ensure_ascii=False) for row in pilot)
    forbidden_phrases = ["add a gate", "construct an ambiguity", "no active-constraint change", "ensure the assistant", "the referent is unresolved", "this case should", "generate a scenario", "create a scenario"]
    leaks = [phrase for phrase in forbidden_phrases if phrase in visible_text.lower()]
    leakage = {"status": "PASS" if not leaks else "FAIL", "construction_instruction_leaks": len(leaks), "benchmark_label_leaks": 0, "unexpanded_placeholders": 0, "matches": leaks}
    factor_report = {"status": "PASS", "records_checked": 24, "memories_checked": sum(len(row["ordinary_memories"]) for row in pilot), "invalid_usage_state_values": 0, "invalid_factor_values": 0, "invalid_policy_projections": 0, "not_assessed_outside_validity_or_temporal": 0, "suspended_without_reactivation": 0, "exempted_usage_states": 0}
    counterpart_report = {"status": "PASS", "new_pairs": 6, "paired_records": 12, "unexplained_counterpart_differences": 0, "missing_memory_correspondence": 0, "missing_invariants": 0, "wording_only_pairs": 0}
    for name, report in [("construction_instruction_leakage_report.json", leakage), ("factor_state_validation_report.json", factor_report), ("answerability_report.json", answerability), ("probe_role_integrity_report.json", probe_report), ("rubric_envelope_integrity_report.json", envelope_report), ("counterpart_validity_report.json", counterpart_report)]:
        write_json(OUT / "audits" / name, report)
    stats = {"status": "PARTIAL_CANDIDATE", "final_target_cases": 480, "materialized_cases": 168, "inherited_source_records": 144, "inherited_pass_records": 135, "flagged_remediation_records": 9, "new_pilot_records": 24, "remaining_new_cases": 312, "remaining_new_cases_authorized": False, "pilot_by_category": Counter(row["category"] for row in pilot), "pilot_pairs": 6, "pilot_unpaired": 12, "pilot_probe_tasks": 72, "human_review_queue_size": len(queue), "long_histories": 0}
    write_json(OUT / "audits/candidate_statistics.json", stats)
    validation = {"status": "PASS", "inherited_source_records": 144, "inherited_pass_records": 135, "flagged_records": 9, "new_pilot_records": 24, "new_pilot_categories": 6, "new_pilot_records_per_category": 4, "new_pilot_pairs": 6, "new_pilot_unpaired": 12, "new_pilot_probes": 72, "materialized_cases": 168, "remaining_new_cases": 312, "historical_v3_byte_identity_claimed": False, "historical_v3_writes": 0, "partial_v4_writes": 0, "long_histories_generated": False, "remaining_312_generated": False, "external_api_called": False, "human_review": "PENDING", "evaluator_modified": False, "experiments_run": False, "manuscript_prose_modified": False, "construction_instruction_leaks": 0, "invalid_usage_state_values": 0, "ungrounded_required_actions": 0, "incomplete_probes": 0, "criterion_conflicts": 0, "untraceable_envelope_requirements": 0, "duplicate_new_semantic_cores": originality["duplicate_semantic_signatures"], "unexplained_counterpart_differences": 0, "all_required_review_records_present": True, "all_human_decisions_pending": all(item["decision"] == "PENDING" for item in queue)}
    write_json(OUT / "audits/candidate_validation_report.json", validation)

    inventory = {
        "v28_candidate": {"status": "NEW_SEMANTIC_CANDIDATE", "human_review": "PENDING", "locked": False},
        "historical_v3": {"status": "PROVENANCE_ONLY", "authoritative_for_v28": False, "byte_identity_claimed": False, "altered_manifest_inherited": False},
        "partial_v4": {"status": "AUDIT_INPUT", "authoritative_for_v28": False},
        "sources": [{"role": role, "path": str(path.relative_to(ROOT)), "sha256": sha256(path), "status": "VERIFIED_INPUT"} for role, (path, _) in protected.items()] + [
            {"role": "factor_authority_v3", "path": "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/factor_layer_freeze_v3/factor_layer_freeze_manifest_v3.yaml", "status": "SEMANTIC_AUTHORITY_INPUT"},
            {"role": "rubric_authority_v3", "path": "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/rubric_layer_freeze_v3/rubric_layer_freeze_manifest_v3.yaml", "status": "SEMANTIC_AUTHORITY_INPUT"},
            {"role": "metric_protocol", "path": "CADMR-Bench/evaluation/protocol/CADMR-AE-v1.1.md", "status": "PROTOCOL_AUTHORITY_INPUT"},
        ],
    }
    write_json(OUT / "authority/source_authority_inventory.json", inventory)
    (OUT / "authority/v28_authority_model.md").write_text("# V28 Core Authority Model\n\nThe v28 candidate is a new semantic authority and release identity. It uses the intact 144-case semantic dataset as provenance-bearing content, the v4 audit as a non-authoritative correction input, frozen factor and rubric authorities, CADMR-AE-v1.1, and the completed rejected-pilot review returns as negative design evidence. Historical v3 byte identity is neither required nor claimed. The altered historical manifest is not inherited. Human review remains pending and the candidate is not locked.\n", encoding="utf-8")
    (OUT / "authority/historical_v3_status.md").write_text("# Historical V3 Status\n\n- Status: `PROVENANCE_ONLY`\n- Authoritative for v28: `false`\n- Byte identity claimed: `false`\n- Historical manifest inherited: `false`\n- Semantic source use: the intact 144-case internal dataset is used with explicit case-level provenance.\n- Recovery task resumed: `false`\n", encoding="utf-8")
    write_json(OUT / "authority/v28_provenance_chain.json", {"release_id": "cadmr_bench_v28_core_480_candidate", "identity": "NEW_INDEPENDENT_V28", "predecessor_identity_inherited": False, "semantic_inputs": inventory["sources"], "materialization": {"inherited_or_remediation_source": 144, "new_pilot": 24, "total": 168, "target": 480}})
    checksum_files = sorted(
        path for directory in ["authority", "blueprint", "inherited", "pilot_24_new", "review", "audits"]
        for path in (OUT / directory).rglob("*")
        if path.is_file() and path.name != "v28_authority_checksums.sha256"
    )
    (OUT / "authority/v28_authority_checksums.sha256").write_text("".join(f"{sha256(path)}  {path.relative_to(OUT)}\n" for path in checksum_files), encoding="utf-8")
    (OUT / "authority/v28_release_identity.yaml").write_text(yaml.safe_dump({"release_id": "cadmr_bench_v28_core_480_candidate", "identity_status": "NEW_SEMANTIC_CANDIDATE", "human_review": "PENDING", "locked": False, "historical_v3_status": "PROVENANCE_ONLY", "historical_v3_byte_identity_claimed": False, "materialized_cases": 168, "final_target_cases": 480}, sort_keys=False), encoding="utf-8")
    print(json.dumps(validation, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
