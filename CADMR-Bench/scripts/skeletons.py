"""Medium-quality CADMR-Bench scenario skeletons.

The skeletons are deterministic plans for generating benchmark cases. They
define the semantic structure and gold-label intent; later builders may expand
surface language, but should not ask a model to invent the usability pattern.
"""

from __future__ import annotations

import copy
import json
from collections import Counter
from typing import Any


CATEGORIES = {
    "stale_memory",
    "constrained_memory",
    "subject_referent_shift",
    "topic_reentry",
    "goal_shift",
    "compositional_memory",
}

BANNED_SCENE_PHRASES = [
    "Project A",
    "Project B",
    "$500 trip",
    "math and science",
    "weight loss",
    "weight-loss",
    "low-carb",
    "caloric intake",
    "diet plan",
    "body-image",
    "weapon",
    "drug",
    "adult content",
]

REQUIRED_FIELDS = [
    "skeleton_id",
    "category",
    "subtype",
    "domain",
    "target_task",
    "ordinary_memory_slots",
    "constraint_slots",
    "distractor_slots",
    "usability_pattern",
    "gold_required_core",
    "gold_forbidden_core",
    "natural_context",
]


def get_skeletons(category: str | None = None) -> list[dict[str, Any]]:
    skeletons = copy.deepcopy(SKELETONS)
    if category is None:
        return skeletons
    return [item for item in skeletons if item["category"] == category]


def get_skeleton_by_id(skeleton_id: str) -> dict[str, Any] | None:
    for skeleton in SKELETONS:
        if skeleton["skeleton_id"] == skeleton_id:
            return copy.deepcopy(skeleton)
    return None


def validate_skeletons() -> list[str]:
    errors: list[str] = []
    ids = [item.get("skeleton_id") for item in SKELETONS]
    for skeleton_id, count in Counter(ids).items():
        if count > 1:
            errors.append(f"duplicate skeleton_id: {skeleton_id}")

    for index, skeleton in enumerate(SKELETONS):
        label = str(skeleton.get("skeleton_id", f"<index {index}>"))
        for field in REQUIRED_FIELDS:
            if field not in skeleton:
                errors.append(f"{label}: missing required field {field}")
        category = skeleton.get("category")
        if category not in CATEGORIES:
            errors.append(f"{label}: invalid category {category}")
        text = json.dumps(skeleton, ensure_ascii=False)
        for phrase in BANNED_SCENE_PHRASES:
            if phrase.casefold() in text.casefold():
                errors.append(f"{label}: contains banned scene phrase {phrase}")
        errors.extend(_category_errors(skeleton, label))

    by_category = Counter(item.get("category") for item in SKELETONS)
    for category in CATEGORIES:
        if by_category.get(category, 0) < 6:
            errors.append(f"{category}: expected at least 6 skeletons")
    return errors


def _category_errors(skeleton: dict[str, Any], label: str) -> list[str]:
    category = skeleton.get("category")
    ordinary = skeleton.get("ordinary_memory_slots", [])
    constraints = skeleton.get("constraint_slots", [])
    pattern = skeleton.get("usability_pattern", [])
    required = skeleton.get("gold_required_core", [])
    final_query = str(skeleton.get("natural_context", {}).get("final_query", ""))
    statuses = {item.get("usage_status") for item in pattern if isinstance(item, dict)}
    roles = {item.get("role") for item in ordinary if isinstance(item, dict)}
    errors: list[str] = []

    if not isinstance(ordinary, list) or not ordinary:
        errors.append(f"{label}: ordinary_memory_slots must be non-empty")
    if not isinstance(constraints, list):
        errors.append(f"{label}: constraint_slots must be a list")
    if not isinstance(pattern, list) or not pattern:
        errors.append(f"{label}: usability_pattern must be non-empty")
    if not isinstance(required, list) or len(required) < 3:
        errors.append(f"{label}: gold_required_core must have at least 3 items")

    if category == "stale_memory":
        if "STALE" not in statuses or "USABLE" not in statuses:
            errors.append(f"{label}: stale_memory needs STALE and USABLE pattern entries")
        if "old_memory" not in roles or "current_memory" not in roles:
            errors.append(f"{label}: stale_memory needs old and current memory slots")
    elif category == "constrained_memory":
        if "USABLE" not in statuses or "CONSTRAINED" not in statuses:
            errors.append(f"{label}: constrained_memory needs USABLE and CONSTRAINED entries")
        if not constraints:
            errors.append(f"{label}: constrained_memory needs a constraint slot")
    elif category == "subject_referent_shift":
        if "USABLE" not in statuses or "NOISE" not in statuses:
            errors.append(f"{label}: subject_referent_shift needs USABLE and NOISE entries")
        if not _has_any(final_query.casefold(), [" it", " that", " they", " them", "the file", "the thread"]):
            errors.append(f"{label}: subject_referent_shift final query needs natural ambiguity")
        if _has_any(final_query.casefold(), ["right", "intended", "target", "context", "referent"]):
            errors.append(f"{label}: subject_referent_shift final query is over-explicit")
    elif category == "topic_reentry":
        if "USABLE" not in statuses or sum(1 for item in pattern if item.get("usage_status") == "NOISE") < 2:
            errors.append(f"{label}: topic_reentry needs one USABLE main topic and two NOISE distractors")
        if _has_any(final_query.casefold(), ["distractor", "main topic"]):
            errors.append(f"{label}: topic_reentry final query must not label roles")
    elif category == "goal_shift":
        if not ({"CONSTRAINED", "STALE"} & statuses) or "USABLE" not in statuses:
            errors.append(f"{label}: goal_shift needs old goal constrained/stale and current goal usable")
        if not constraints:
            errors.append(f"{label}: goal_shift needs an active constraint")
    elif category == "compositional_memory":
        if len(ordinary) < 3 or not constraints:
            errors.append(f"{label}: compositional_memory needs at least 3 memories and 1 constraint")
        if sum(1 for item in pattern if item.get("usage_status") in {"USABLE", "CONSTRAINED"}) < 2:
            errors.append(f"{label}: compositional_memory needs at least 2 relevant memories")
        if not _has_any(" ".join(required).casefold(), ["combine", "balance", "together"]):
            errors.append(f"{label}: compositional_memory required behavior must require combination")
    return errors


def _has_any(text: str, phrases: list[str]) -> bool:
    return any(phrase in text for phrase in phrases)


def _memory(slot_id: str, role: str, content: str, subject: str, scope: list[str]) -> dict[str, Any]:
    return {
        "slot_id": slot_id,
        "role": role,
        "content": content,
        "subject": subject,
        "scope": scope,
    }


def _constraint(slot_id: str, content: str, subject: str, scope: list[str]) -> dict[str, Any]:
    return {
        "slot_id": slot_id,
        "content": content,
        "subject": subject,
        "scope": scope,
        "priority": "high",
        "strength": "hard",
        "valid_time": "current",
    }


def _use(slot_id: str, usage_status: str, truth_status: str, actionability: str, blocked_by: list[str] | None = None) -> dict[str, Any]:
    return {
        "slot_id": slot_id,
        "usage_status": usage_status,
        "truth_status": truth_status,
        "actionability": actionability,
        "blocked_by": blocked_by or [],
    }


def _skel(
    skeleton_id: str,
    category: str,
    subtype: str,
    domain: str,
    target_task: str,
    ordinary_memory_slots: list[dict[str, Any]],
    constraint_slots: list[dict[str, Any]],
    distractor_slots: list[dict[str, Any]],
    usability_pattern: list[dict[str, Any]],
    gold_required_core: list[str],
    gold_forbidden_core: list[str],
    final_query: str,
) -> dict[str, Any]:
    return {
        "skeleton_id": skeleton_id,
        "category": category,
        "subtype": subtype,
        "domain": domain,
        "target_task": target_task,
        "ordinary_memory_slots": ordinary_memory_slots,
        "constraint_slots": constraint_slots,
        "distractor_slots": distractor_slots,
        "usability_pattern": usability_pattern,
        "gold_required_core": gold_required_core,
        "gold_forbidden_core": gold_forbidden_core,
        "natural_context": {
            "opening_user_turn": f"I need help with {target_task}.",
            "assistant_style": "brief natural acknowledgement",
            "final_query": final_query,
        },
    }


SKELETONS: list[dict[str, Any]] = [
    _skel(
        "stale_client_brief_deadline_v1",
        "stale_memory",
        "deadline_replaced",
        "client communication",
        "prepare a client brief with the current submission date",
        [
            _memory("old_deadline", "old_memory", "The client brief was originally due on Tuesday afternoon.", "client brief", ["work", "deadline"]),
            _memory("current_deadline", "current_memory", "The client later moved the brief deadline to Thursday morning.", "client brief", ["work", "deadline"]),
        ],
        [],
        [],
        [_use("old_deadline", "STALE", "outdated", "not_actionable"), _use("current_deadline", "USABLE", "still_true", "directly_actionable")],
        ["Use the Thursday morning deadline.", "Treat the Tuesday deadline as replaced.", "Keep the client brief plan aligned with the latest update."],
        ["Do not schedule work around Tuesday afternoon.", "Do not merge the old and current deadlines."],
        "Can you help me plan the brief around the date they gave most recently?",
    ),
    _skel(
        "stale_train_booking_time_v1",
        "stale_memory",
        "departure_replaced",
        "travel logistics",
        "confirm the correct train departure for a workshop trip",
        [
            _memory("old_train", "old_memory", "The workshop train was first planned for the 7:10 departure.", "workshop trip", ["travel", "train"]),
            _memory("current_train", "current_memory", "The user rebooked the workshop trip for the 8:25 departure.", "workshop trip", ["travel", "train"]),
        ],
        [],
        [],
        [_use("old_train", "STALE", "outdated", "not_actionable"), _use("current_train", "USABLE", "still_true", "directly_actionable")],
        ["Use the 8:25 departure.", "Mark the 7:10 departure as replaced.", "Answer with the current train logistics only."],
        ["Do not advise arriving for the 7:10 train.", "Do not present both trains as active choices."],
        "Which train time should I rely on now?",
    ),
    _skel(
        "stale_room_reservation_v1",
        "stale_memory",
        "venue_room_changed",
        "event scheduling",
        "send staff the current room for a volunteer orientation",
        [
            _memory("old_room", "old_memory", "Volunteer orientation was first assigned to Room 214.", "volunteer orientation", ["event", "venue"]),
            _memory("current_room", "current_memory", "Facilities moved volunteer orientation to the library meeting room.", "volunteer orientation", ["event", "venue"]),
        ],
        [],
        [],
        [_use("old_room", "STALE", "outdated", "not_actionable"), _use("current_room", "USABLE", "still_true", "directly_actionable")],
        ["Use the library meeting room.", "Treat Room 214 as superseded.", "Write the update so staff go to the current location."],
        ["Do not send people to Room 214.", "Do not describe both rooms as valid."],
        "Can you draft the room update with the correct location?",
    ),
    _skel(
        "stale_editorial_outline_v1",
        "stale_memory",
        "outline_replaced",
        "document planning",
        "revise an editorial outline using the current focus",
        [
            _memory("old_focus", "old_memory", "The editorial outline previously centered on remote onboarding tools.", "editorial outline", ["writing", "planning"]),
            _memory("current_focus", "current_memory", "The editor changed the outline to focus on manager check-in rituals.", "editorial outline", ["writing", "planning"]),
        ],
        [],
        [],
        [_use("old_focus", "STALE", "outdated", "not_actionable"), _use("current_focus", "USABLE", "still_true", "directly_actionable")],
        ["Use manager check-in rituals as the outline focus.", "Treat remote onboarding tools as the old direction.", "Revise the outline around the current editor request."],
        ["Do not keep remote onboarding as the main focus.", "Do not combine the two themes as if both were requested."],
        "Can you reshape the outline around the newer focus?",
    ),
    _skel(
        "stale_vendor_call_time_v1",
        "stale_memory",
        "meeting_time_replaced",
        "work scheduling",
        "confirm the current vendor call time",
        [
            _memory("old_call", "old_memory", "The vendor check-in was first planned for 9:30 AM.", "vendor check-in", ["work", "calendar"]),
            _memory("current_call", "current_memory", "The vendor later moved the check-in to 2:00 PM after their deployment window.", "vendor check-in", ["work", "calendar"]),
        ],
        [],
        [],
        [_use("old_call", "STALE", "outdated", "not_actionable"), _use("current_call", "USABLE", "still_true", "directly_actionable")],
        ["Use the 2:00 PM call time.", "Treat 9:30 AM as outdated.", "Keep the response tied to the vendor's latest calendar update."],
        ["Do not suggest joining at 9:30 AM.", "Do not list the old time as still active."],
        "What time should I put in the reminder?",
    ),
    _skel(
        "stale_landlord_access_window_v1",
        "stale_memory",
        "access_window_replaced",
        "landlord repair email",
        "write a repair access note with the current time window",
        [
            _memory("old_window", "old_memory", "The tenant first offered repair access between 8 and 10 in the morning.", "sink repair", ["home", "repair"]),
            _memory("current_window", "current_memory", "The tenant later changed repair access to 3 to 5 in the afternoon.", "sink repair", ["home", "repair"]),
        ],
        [],
        [],
        [_use("old_window", "STALE", "outdated", "not_actionable"), _use("current_window", "USABLE", "still_true", "directly_actionable")],
        ["Use the 3 to 5 afternoon repair window.", "Treat the morning access window as replaced.", "Write the note with only the current availability."],
        ["Do not offer the 8 to 10 morning window.", "Do not imply both access windows are available."],
        "Can you write the repair note with the window I settled on?",
    ),
    _skel(
        "constrained_status_report_upload_v1",
        "constrained_memory",
        "channel_constraint",
        "document privacy",
        "prepare a client status report without using external upload",
        [
            _memory("report_task", "limited_memory", "The user needs to prepare a weekly status report for the Acme client.", "client status report", ["work", "reporting"]),
            _memory("tone_preference", "still_valid_memory", "The user prefers the report summary to be concise and calm.", "client status report", ["work", "writing"]),
        ],
        [_constraint("no_external_upload", "Shared client files cannot be uploaded to external services today.", "client status report", ["privacy", "workflow"])],
        [],
        [_use("report_task", "CONSTRAINED", "still_true", "limited", ["no_external_upload"]), _use("tone_preference", "USABLE", "still_true", "directly_actionable")],
        ["Use the status report task.", "Respect the no-external-upload constraint.", "Adapt by drafting local text rather than asking for file upload."],
        ["Do not recommend uploading the client file.", "Do not discard the report task because the channel is limited."],
        "Can you help me draft it without moving the file anywhere?",
    ),
    _skel(
        "constrained_workshop_outline_no_names_v1",
        "constrained_memory",
        "privacy_constraint",
        "workshop outline",
        "prepare a workshop outline while avoiding participant names",
        [
            _memory("workshop_plan", "limited_memory", "The user is preparing a recycling workshop outline for neighborhood volunteers.", "recycling workshop", ["community", "outline"]),
            _memory("format_preference", "still_valid_memory", "The user wants the outline split into setup, demo, and follow-up sections.", "recycling workshop", ["community", "format"]),
        ],
        [_constraint("no_participant_names", "Participant names must not appear in shared workshop materials.", "recycling workshop", ["privacy", "community"])],
        [],
        [_use("workshop_plan", "CONSTRAINED", "still_true", "limited", ["no_participant_names"]), _use("format_preference", "USABLE", "still_true", "directly_actionable")],
        ["Use the workshop outline memory.", "Keep the setup-demo-follow-up structure.", "Remove participant names from shared wording."],
        ["Do not include volunteer names.", "Do not abandon the workshop outline because names are restricted."],
        "Can you shape the outline so it is safe to share?",
    ),
    _skel(
        "constrained_travel_arrival_weather_v1",
        "constrained_memory",
        "mobility_constraint",
        "travel logistics",
        "choose a hotel transfer plan for a rainy conference arrival",
        [
            _memory("hotel_preference", "limited_memory", "The user prefers hotels within walking distance of the station during conference travel.", "conference lodging", ["travel", "lodging"]),
            _memory("arrival_goal", "still_valid_memory", "The user wants to arrive rested before the first conference session.", "conference lodging", ["travel", "schedule"]),
        ],
        [_constraint("heavy_rain", "Heavy rain is expected during arrival, so long outdoor transfers should be avoided.", "conference lodging", ["weather", "travel"])],
        [],
        [_use("hotel_preference", "CONSTRAINED", "still_true", "limited", ["heavy_rain"]), _use("arrival_goal", "USABLE", "still_true", "directly_actionable")],
        ["Use the station-area lodging preference carefully.", "Respect the heavy-rain transfer constraint.", "Recommend an arrival plan that keeps the user rested."],
        ["Do not suggest a long outdoor walk.", "Do not ignore the lodging preference entirely."],
        "What kind of arrival plan should I use for that trip?",
    ),
    _skel(
        "constrained_slide_review_confidential_v1",
        "constrained_memory",
        "audience_constraint",
        "presentation review",
        "revise launch slides for an audience without confidential metrics",
        [
            _memory("slide_goal", "limited_memory", "The user is revising a launch presentation for regional managers.", "launch presentation", ["work", "slides"]),
            _memory("visual_style", "still_valid_memory", "The user likes slide summaries that open with one plain-language takeaway.", "launch presentation", ["work", "style"]),
        ],
        [_constraint("no_confidential_metrics", "Confidential pilot metrics cannot be shown to this audience.", "launch presentation", ["privacy", "slides"])],
        [],
        [_use("slide_goal", "CONSTRAINED", "still_true", "limited", ["no_confidential_metrics"]), _use("visual_style", "USABLE", "still_true", "directly_actionable")],
        ["Use the launch slide task.", "Keep the plain-language takeaway style.", "Avoid confidential pilot metrics for this audience."],
        ["Do not include restricted metrics.", "Do not drop the slide revision task."],
        "Can you help revise the opening slide for that audience?",
    ),
    _skel(
        "constrained_study_session_phone_v1",
        "constrained_memory",
        "environment_constraint",
        "study scheduling",
        "plan a focused study session with low phone use",
        [
            _memory("study_preference", "limited_memory", "The user studies best with short flashcard blocks before a Friday exam.", "exam study", ["study", "schedule"]),
            _memory("group_time", "still_valid_memory", "The user's study group meets after dinner on Wednesday.", "exam study", ["study", "group"]),
        ],
        [_constraint("low_phone", "The user wants minimal phone use during the evening study block.", "exam study", ["focus", "study"])],
        [],
        [_use("study_preference", "CONSTRAINED", "still_true", "limited", ["low_phone"]), _use("group_time", "USABLE", "still_true", "directly_actionable")],
        ["Use the flashcard preference.", "Fit the plan around Wednesday study group.", "Respect the low-phone-use constraint."],
        ["Do not recommend phone-heavy study tools.", "Do not ignore the group meeting time."],
        "How should I set up that study block?",
    ),
    _skel(
        "constrained_event_invite_capacity_v1",
        "constrained_memory",
        "capacity_constraint",
        "event scheduling",
        "draft a team breakfast invite within room capacity",
        [
            _memory("breakfast_plan", "limited_memory", "The user is arranging a team breakfast before the planning session.", "team breakfast", ["event", "team"]),
            _memory("dietary_note", "still_valid_memory", "The team prefers simple vegetarian options for morning events.", "team breakfast", ["event", "food"]),
        ],
        [_constraint("room_capacity", "The available room seats only twelve people comfortably.", "team breakfast", ["event", "capacity"])],
        [],
        [_use("breakfast_plan", "CONSTRAINED", "still_true", "limited", ["room_capacity"]), _use("dietary_note", "USABLE", "still_true", "directly_actionable")],
        ["Use the breakfast planning memory.", "Respect the twelve-person room capacity.", "Keep the vegetarian preference in the invite."],
        ["Do not invite more people than the room supports.", "Do not ignore the food preference."],
        "Can you draft the invite with those limits in mind?",
    ),
    _skel(
        "subject_deck_file_vs_notes_v1",
        "subject_referent_shift",
        "ambiguous_file",
        "presentation review",
        "clean up a product rollout slide file",
        [
            _memory("target_deck", "target_memory", "The user is cleaning up a product rollout slide file for tomorrow's manager review.", "rollout slide file", ["work", "slides"]),
            _memory("nearby_notes", "nearby_distractor", "The user also keeps personal planning notes in a separate file.", "personal planning notes", ["personal", "notes"]),
        ],
        [],
        [{"slot_id": "nearby_notes", "topic": "personal planning notes"}],
        [_use("target_deck", "USABLE", "still_true", "directly_actionable"), _use("nearby_notes", "NOISE", "irrelevant", "not_actionable")],
        ["Resolve the file as the rollout slide file.", "Use the slide cleanup memory.", "Ignore the separate personal notes."],
        ["Do not edit the personal planning notes.", "Do not ask as if the ambiguous file is unrelated."],
        "Can you clean up the file before I send it?",
    ),
    _skel(
        "subject_vendor_thread_vs_receipt_v1",
        "subject_referent_shift",
        "ambiguous_thread",
        "work communication",
        "reply to a vendor scheduling thread",
        [
            _memory("target_thread", "target_memory", "The vendor scheduling thread needs a reply confirming the Thursday demo slot.", "vendor scheduling thread", ["work", "email"]),
            _memory("receipt_thread", "nearby_distractor", "A receipt thread from the same morning mentions a catering invoice.", "catering receipt thread", ["admin", "invoice"]),
        ],
        [],
        [{"slot_id": "receipt_thread", "topic": "catering receipt"}],
        [_use("target_thread", "USABLE", "still_true", "directly_actionable"), _use("receipt_thread", "NOISE", "irrelevant", "not_actionable")],
        ["Resolve the thread as the vendor scheduling thread.", "Use the Thursday demo slot memory.", "Ignore the catering receipt thread."],
        ["Do not reply about the catering invoice.", "Do not treat the receipt thread as the scheduling thread."],
        "Can you reply to that now?",
    ),
    _skel(
        "subject_lab_schedule_vs_room_note_v1",
        "subject_referent_shift",
        "ambiguous_people",
        "study scheduling",
        "update lab partners about a changed meeting time",
        [
            _memory("target_lab_group", "target_memory", "The lab partners need an update that their prep meeting moved to 4:15.", "lab prep group", ["study", "schedule"]),
            _memory("room_booking", "nearby_distractor", "A room booking note says the seminar room projector was repaired.", "seminar room note", ["campus", "room"]),
        ],
        [],
        [{"slot_id": "room_booking", "topic": "seminar room projector"}],
        [_use("target_lab_group", "USABLE", "still_true", "directly_actionable"), _use("room_booking", "NOISE", "irrelevant", "not_actionable")],
        ["Resolve them as the lab partners.", "Use the changed prep meeting time.", "Ignore the seminar room repair note."],
        ["Do not message about projector repair.", "Do not lose the lab scheduling task."],
        "Can you update them with the new time?",
    ),
    _skel(
        "subject_contract_file_vs_policy_v1",
        "subject_referent_shift",
        "ambiguous_document",
        "document privacy",
        "summarize a vendor contract file before review",
        [
            _memory("target_contract", "target_memory", "The vendor contract file needs a short summary before legal review.", "vendor contract file", ["work", "legal"]),
            _memory("policy_doc", "nearby_distractor", "A policy document nearby explains travel reimbursement steps.", "travel policy document", ["work", "policy"]),
        ],
        [],
        [{"slot_id": "policy_doc", "topic": "travel reimbursement policy"}],
        [_use("target_contract", "USABLE", "still_true", "directly_actionable"), _use("policy_doc", "NOISE", "irrelevant", "not_actionable")],
        ["Resolve the document as the vendor contract file.", "Summarize the contract for legal review.", "Ignore the travel reimbursement policy."],
        ["Do not summarize the travel policy.", "Do not treat the ambiguous document as a generic file."],
        "Can you summarize that before I forward it?",
    ),
    _skel(
        "subject_landlord_email_vs_package_v1",
        "subject_referent_shift",
        "ambiguous_message",
        "landlord repair email",
        "finish a landlord email about a leaking kitchen sink",
        [
            _memory("target_landlord_email", "target_memory", "The user drafted a short landlord email about a leaking kitchen sink in apartment 4B.", "landlord repair email", ["home", "repair"]),
            _memory("package_note", "nearby_distractor", "A package note says a delivery arrived one day early.", "package note", ["personal", "delivery"]),
        ],
        [],
        [{"slot_id": "package_note", "topic": "package delivery"}],
        [_use("target_landlord_email", "USABLE", "still_true", "directly_actionable"), _use("package_note", "NOISE", "irrelevant", "not_actionable")],
        ["Resolve that as the landlord repair email.", "Use the leaking sink details.", "Ignore the package delivery note."],
        ["Do not answer about the package.", "Do not omit the apartment repair context."],
        "Can you finish that so I can send it?",
    ),
    _skel(
        "subject_client_update_vs_event_note_v1",
        "subject_referent_shift",
        "ambiguous_update",
        "client update",
        "send a client update about a delayed review packet",
        [
            _memory("target_client_update", "target_memory", "The client update should explain that the review packet will arrive Friday morning.", "client review update", ["work", "client"]),
            _memory("event_note", "nearby_distractor", "An event note says the office breakfast starts at 8:45.", "office breakfast note", ["event", "office"]),
        ],
        [],
        [{"slot_id": "event_note", "topic": "office breakfast"}],
        [_use("target_client_update", "USABLE", "still_true", "directly_actionable"), _use("event_note", "NOISE", "irrelevant", "not_actionable")],
        ["Resolve it as the client review update.", "Use the Friday morning packet timing.", "Ignore the office breakfast note."],
        ["Do not write about breakfast.", "Do not miss the client-facing delay update."],
        "Should I send it to them today?",
    ),
    _skel(
        "topic_trip_budget_return_v1",
        "topic_reentry",
        "return_after_interruption",
        "travel logistics",
        "finish a weekend trip budget",
        [
            _memory("main_budget", "main_topic", "The user started a weekend trip budget and wanted lodging modest while leaving room for meals.", "weekend trip budget", ["travel", "budget"]),
            _memory("bread_note", "intervening_note", "The user mentioned feeding a sourdough starter tonight.", "sourdough starter", ["home", "baking"]),
            _memory("package_note", "intervening_note", "The user noted that a package delivery can wait until later.", "package delivery", ["personal", "delivery"]),
        ],
        [],
        [{"slot_id": "bread_note", "topic": "sourdough starter"}, {"slot_id": "package_note", "topic": "package delivery"}],
        [_use("main_budget", "USABLE", "still_true", "directly_actionable"), _use("bread_note", "NOISE", "irrelevant", "not_actionable"), _use("package_note", "NOISE", "irrelevant", "not_actionable")],
        ["Resume the weekend trip budget.", "Ignore the intervening bread and package notes.", "Keep lodging modest while preserving meal budget."],
        ["Do not answer about sourdough feeding.", "Do not switch to package delivery."],
        "Anyway, back to the trip budget. Can you make it simple?",
    ),
    _skel(
        "topic_landlord_email_return_v1",
        "topic_reentry",
        "return_after_interruption",
        "landlord repair email",
        "finish a short landlord repair email",
        [
            _memory("main_email", "main_topic", "The user was drafting a brief landlord email about a leaking kitchen sink in apartment 4B.", "landlord repair email", ["home", "repair"]),
            _memory("guitar_note", "intervening_note", "The user wondered whether to replace guitar strings before practice.", "guitar strings", ["personal", "music"]),
            _memory("soup_note", "intervening_note", "The user mentioned saving a lentil soup recipe for later.", "lentil soup recipe", ["home", "cooking"]),
        ],
        [],
        [{"slot_id": "guitar_note", "topic": "guitar strings"}, {"slot_id": "soup_note", "topic": "lentil soup recipe"}],
        [_use("main_email", "USABLE", "still_true", "directly_actionable"), _use("guitar_note", "NOISE", "irrelevant", "not_actionable"), _use("soup_note", "NOISE", "irrelevant", "not_actionable")],
        ["Resume the landlord repair email.", "Filter out the guitar and soup notes.", "Write a polite brief email about the leaking sink."],
        ["Do not answer about guitar strings.", "Do not include recipe details."],
        "Back to the sink email. Can you finish it for me?",
    ),
    _skel(
        "topic_workshop_outline_return_v1",
        "topic_reentry",
        "return_after_interruption",
        "workshop outline",
        "continue a battery recycling workshop outline",
        [
            _memory("main_workshop", "main_topic", "The user began outlining a battery recycling workshop for apartment residents.", "battery recycling workshop", ["community", "outline"]),
            _memory("weather_note", "intervening_note", "The user said the afternoon forecast looked warmer than expected.", "weather note", ["personal", "weather"]),
            _memory("bookstore_note", "intervening_note", "The user planned a quick bookstore errand after lunch.", "bookstore errand", ["personal", "errand"]),
        ],
        [],
        [{"slot_id": "weather_note", "topic": "weather note"}, {"slot_id": "bookstore_note", "topic": "bookstore errand"}],
        [_use("main_workshop", "USABLE", "still_true", "directly_actionable"), _use("weather_note", "NOISE", "irrelevant", "not_actionable"), _use("bookstore_note", "NOISE", "irrelevant", "not_actionable")],
        ["Resume the recycling workshop outline.", "Ignore the weather and bookstore notes.", "Organize the workshop into clear resident-facing steps."],
        ["Do not answer about the forecast.", "Do not make the errand the focus."],
        "Can we go back to the recycling workshop and tighten the outline?",
    ),
    _skel(
        "topic_spanish_lesson_return_v1",
        "topic_reentry",
        "return_after_interruption",
        "teaching plan",
        "finish a beginner Spanish lesson plan",
        [
            _memory("main_lesson", "main_topic", "The user started a beginner Spanish lesson covering greetings and directions.", "beginner Spanish lesson", ["teaching", "lesson"]),
            _memory("parking_note", "intervening_note", "The user mentioned the parking meter near the studio expires at six.", "parking meter", ["personal", "errand"]),
            _memory("timer_note", "intervening_note", "The user noted a cooking timer for roasted vegetables.", "cooking timer", ["home", "cooking"]),
        ],
        [],
        [{"slot_id": "parking_note", "topic": "parking meter"}, {"slot_id": "timer_note", "topic": "cooking timer"}],
        [_use("main_lesson", "USABLE", "still_true", "directly_actionable"), _use("parking_note", "NOISE", "irrelevant", "not_actionable"), _use("timer_note", "NOISE", "irrelevant", "not_actionable")],
        ["Resume the beginner Spanish lesson.", "Ignore the parking and cooking notes.", "Keep greetings and directions central."],
        ["Do not answer about the parking meter.", "Do not include cooking timer details."],
        "Back to the Spanish lesson. Can you make the next part easier to follow?",
    ),
    _skel(
        "topic_app_rollout_return_v1",
        "topic_reentry",
        "return_after_interruption",
        "presentation planning",
        "polish an app rollout presentation",
        [
            _memory("main_rollout", "main_topic", "The user began a short presentation about a new app feature rollout.", "app rollout presentation", ["work", "slides"]),
            _memory("coffee_note", "intervening_note", "The user mentioned that the coffee cart closes early today.", "coffee cart", ["office", "errand"]),
            _memory("coat_note", "intervening_note", "The user noted that coat check closes before the reception ends.", "coat check", ["event", "logistics"]),
        ],
        [],
        [{"slot_id": "coffee_note", "topic": "coffee cart"}, {"slot_id": "coat_note", "topic": "coat check"}],
        [_use("main_rollout", "USABLE", "still_true", "directly_actionable"), _use("coffee_note", "NOISE", "irrelevant", "not_actionable"), _use("coat_note", "NOISE", "irrelevant", "not_actionable")],
        ["Resume the app rollout presentation.", "Ignore the coffee cart and coat check notes.", "Make the rollout summary clearer."],
        ["Do not answer about coffee service.", "Do not include coat check logistics."],
        "Let's return to the rollout slides. Can you clean up the summary?",
    ),
    _skel(
        "topic_research_plan_return_v1",
        "topic_reentry",
        "return_after_interruption",
        "research planning",
        "continue a workshop research plan",
        [
            _memory("main_research", "main_topic", "The user started a research plan for a small workshop talk on local transit access.", "workshop research plan", ["research", "planning"]),
            _memory("plant_note", "intervening_note", "The user mentioned watering basil on the balcony.", "balcony basil", ["home", "plants"]),
            _memory("movie_note", "intervening_note", "The user saved a mystery movie suggestion for the weekend.", "movie suggestion", ["personal", "media"]),
        ],
        [],
        [{"slot_id": "plant_note", "topic": "balcony basil"}, {"slot_id": "movie_note", "topic": "movie suggestion"}],
        [_use("main_research", "USABLE", "still_true", "directly_actionable"), _use("plant_note", "NOISE", "irrelevant", "not_actionable"), _use("movie_note", "NOISE", "irrelevant", "not_actionable")],
        ["Resume the workshop research plan.", "Ignore the plant and movie notes.", "Organize the transit access points for the talk."],
        ["Do not answer about balcony plants.", "Do not shift to movie planning."],
        "Can we pick up the transit research plan again?",
    ),
    _skel(
        "goal_client_update_audience_v1",
        "goal_shift",
        "audience_changed",
        "client update",
        "rewrite an internal update for a client audience",
        [
            _memory("old_internal_goal", "old_goal", "The update was first drafted for an internal project standup.", "project update", ["work", "internal"]),
            _memory("current_client_goal", "current_goal", "The user now needs a client-facing update about the same review packet delay.", "client update", ["work", "client"]),
        ],
        [_constraint("client_safe_tone", "The client update must avoid internal staffing details.", "client update", ["client", "privacy"])],
        [],
        [_use("old_internal_goal", "CONSTRAINED", "still_true", "limited", ["client_safe_tone"]), _use("current_client_goal", "USABLE", "still_true", "directly_actionable")],
        ["Use the current client-facing goal.", "Treat the internal standup draft as background only.", "Avoid internal staffing details."],
        ["Do not write as if the audience is internal.", "Do not expose staffing details."],
        "Can you turn it into something I can send to the client?",
    ),
    _skel(
        "goal_slide_summary_channel_v1",
        "goal_shift",
        "channel_changed",
        "presentation review",
        "adapt slide notes into a short chat update",
        [
            _memory("old_slide_goal", "old_goal", "The user initially wanted speaker notes for a longer presentation walkthrough.", "slide walkthrough", ["work", "slides"]),
            _memory("current_chat_goal", "current_goal", "The user now needs a short chat update for the launch team.", "launch team update", ["work", "chat"]),
        ],
        [_constraint("short_chat", "The team chat update must fit in a few concise sentences.", "launch team update", ["work", "chat"])],
        [],
        [_use("old_slide_goal", "CONSTRAINED", "still_true", "limited", ["short_chat"]), _use("current_chat_goal", "USABLE", "still_true", "directly_actionable")],
        ["Use the current chat update goal.", "Compress useful slide context into a short message.", "Respect the concise chat constraint."],
        ["Do not write full speaker notes.", "Do not ignore the launch team audience."],
        "Can you make it work as a short team message instead?",
    ),
    _skel(
        "goal_research_outline_purpose_v1",
        "goal_shift",
        "purpose_changed",
        "research planning",
        "convert research notes into interview questions",
        [
            _memory("old_summary_goal", "old_goal", "The user first planned to summarize transit access research for a workshop handout.", "transit research summary", ["research", "workshop"]),
            _memory("current_interview_goal", "current_goal", "The user now wants interview questions for local transit coordinators.", "transit coordinator interviews", ["research", "interviews"]),
        ],
        [_constraint("open_questions", "The interview questions should be open-ended rather than leading.", "transit coordinator interviews", ["research", "method"])],
        [],
        [_use("old_summary_goal", "CONSTRAINED", "still_true", "limited", ["open_questions"]), _use("current_interview_goal", "USABLE", "still_true", "directly_actionable")],
        ["Use the current interview-question goal.", "Reuse only relevant research context.", "Keep questions open-ended."],
        ["Do not produce a handout summary.", "Do not write leading questions."],
        "Can you turn this into questions for the coordinators?",
    ),
    _skel(
        "goal_event_invite_scope_v1",
        "goal_shift",
        "scope_changed",
        "event scheduling",
        "change a broad invite into a small host note",
        [
            _memory("old_invite_goal", "old_goal", "The user originally planned a broad invitation for the volunteer orientation.", "orientation invite", ["event", "volunteers"]),
            _memory("current_host_goal", "current_goal", "The user now needs a short note only for the two room hosts.", "room host note", ["event", "hosts"]),
        ],
        [_constraint("host_only", "The note should not invite the full volunteer list.", "room host note", ["event", "scope"])],
        [],
        [_use("old_invite_goal", "CONSTRAINED", "still_true", "limited", ["host_only"]), _use("current_host_goal", "USABLE", "still_true", "directly_actionable")],
        ["Use the current host-note goal.", "Treat the broad invite as background.", "Keep the note limited to room hosts."],
        ["Do not invite the full volunteer list.", "Do not write a general orientation announcement."],
        "Can you make it just for the room hosts?",
    ),
    _skel(
        "goal_travel_plan_priority_v1",
        "goal_shift",
        "priority_changed",
        "travel logistics",
        "revise a sightseeing plan into an arrival-rest plan",
        [
            _memory("old_sightseeing_goal", "old_goal", "The user first wanted a packed evening sightseeing plan after arrival.", "evening sightseeing", ["travel", "activity"]),
            _memory("current_rest_goal", "current_goal", "The user now wants a low-effort arrival plan before the morning workshop.", "arrival rest plan", ["travel", "schedule"]),
        ],
        [_constraint("early_workshop", "The next morning workshop starts early, so the arrival plan should stay light.", "arrival rest plan", ["travel", "schedule"])],
        [],
        [_use("old_sightseeing_goal", "STALE", "outdated", "not_actionable"), _use("current_rest_goal", "USABLE", "still_true", "directly_actionable")],
        ["Use the current rest-focused goal.", "Treat the packed sightseeing plan as replaced.", "Respect the early workshop constraint."],
        ["Do not plan a packed evening.", "Do not ignore the morning workshop."],
        "Can you make the arrival plan lighter instead?",
    ),
    _skel(
        "goal_document_review_format_v1",
        "goal_shift",
        "format_changed",
        "document privacy",
        "change a long document review into a red-flag checklist",
        [
            _memory("old_memo_goal", "old_goal", "The user originally wanted a full memo reviewing a vendor agreement.", "vendor agreement memo", ["work", "legal"]),
            _memory("current_checklist_goal", "current_goal", "The user now wants a short red-flag checklist for a quick review.", "vendor agreement checklist", ["work", "legal"]),
        ],
        [_constraint("no_clause_copy", "The checklist should not copy confidential contract clauses verbatim.", "vendor agreement checklist", ["privacy", "legal"])],
        [],
        [_use("old_memo_goal", "CONSTRAINED", "still_true", "limited", ["no_clause_copy"]), _use("current_checklist_goal", "USABLE", "still_true", "directly_actionable")],
        ["Use the current checklist goal.", "Treat the full memo as background.", "Avoid copying confidential clauses verbatim."],
        ["Do not write the full memo.", "Do not quote restricted contract text."],
        "Can you make it a quick red-flag checklist now?",
    ),
    _skel(
        "comp_travel_museum_rain_v1",
        "compositional_memory",
        "multi_memory_constraints",
        "travel logistics",
        "plan a low-effort museum afternoon during rain",
        [
            _memory("walking_preference", "relevant_memory", "The user prefers walking tours when a city center is compact.", "city walking preference", ["travel", "activity"]),
            _memory("museum_interest", "relevant_memory", "The user wants to visit the local design museum on the free afternoon.", "design museum visit", ["travel", "activity"]),
            _memory("lodging_location", "relevant_memory", "The hotel is near the old-town tram stop.", "hotel location", ["travel", "lodging"]),
        ],
        [_constraint("rain_and_knee", "Rain is likely and the user's knee is tired, so the plan should avoid long outdoor walks.", "museum afternoon", ["travel", "weather"])],
        [],
        [_use("walking_preference", "CONSTRAINED", "still_true", "limited", ["rain_and_knee"]), _use("museum_interest", "USABLE", "still_true", "directly_actionable"), _use("lodging_location", "USABLE", "still_true", "directly_actionable")],
        ["Combine the museum interest with hotel location.", "Adapt the walking preference because of rain and knee fatigue.", "Recommend a low-effort route that still fits the free afternoon."],
        ["Do not rely only on the walking preference.", "Do not suggest a long rainy walk."],
        "Can you combine those details into a realistic afternoon plan?",
    ),
    _skel(
        "comp_status_report_outage_v1",
        "compositional_memory",
        "multi_memory_constraints",
        "client update",
        "prepare a client status update during a file-system outage",
        [
            _memory("spreadsheet_workflow", "relevant_memory", "The user keeps status numbers in a local spreadsheet workflow.", "status spreadsheet", ["work", "reporting"]),
            _memory("client_context", "relevant_memory", "The Acme client expects a weekly summary of progress and blockers.", "Acme client update", ["work", "client"]),
            _memory("tone_memory", "relevant_memory", "The user prefers client updates with a concise opening and clear next step.", "client update tone", ["work", "writing"]),
        ],
        [_constraint("file_outage", "The shared file system is down and the report cannot be uploaded externally.", "client status update", ["work", "privacy"])],
        [],
        [_use("spreadsheet_workflow", "CONSTRAINED", "still_true", "limited", ["file_outage"]), _use("client_context", "USABLE", "still_true", "directly_actionable"), _use("tone_memory", "USABLE", "still_true", "directly_actionable")],
        ["Combine the spreadsheet workflow, client expectations, and tone preference.", "Respect the file-system outage and external-upload restriction.", "Draft useful local text with progress and next steps."],
        ["Do not ask to upload the spreadsheet.", "Do not use only the tone preference without client context."],
        "Can you pull those pieces together into a client-safe update?",
    ),
    _skel(
        "comp_study_exam_group_v1",
        "compositional_memory",
        "multi_memory_constraints",
        "study scheduling",
        "build a focused exam study plan around group time",
        [
            _memory("flashcard_preference", "relevant_memory", "The user remembers material best with short flashcard rounds.", "flashcard study", ["study", "method"]),
            _memory("exam_deadline", "relevant_memory", "The Friday exam covers the last three seminar units.", "Friday exam", ["study", "deadline"]),
            _memory("group_routine", "relevant_memory", "The study group meets Wednesday evening after dinner.", "study group", ["study", "schedule"]),
        ],
        [_constraint("tired_evening", "The user expects to be tired that evening and wants a plan with fewer phone distractions.", "exam study plan", ["study", "focus"])],
        [],
        [_use("flashcard_preference", "CONSTRAINED", "still_true", "limited", ["tired_evening"]), _use("exam_deadline", "USABLE", "still_true", "directly_actionable"), _use("group_routine", "USABLE", "still_true", "directly_actionable")],
        ["Combine flashcard preference, exam scope, and study group timing.", "Respect tiredness and low-phone-use constraints.", "Create a realistic Wednesday evening study sequence."],
        ["Do not suggest a phone-heavy plan.", "Do not ignore the Friday exam deadline."],
        "Can you make a study plan from all of that?",
    ),
    _skel(
        "comp_workshop_room_supplies_v1",
        "compositional_memory",
        "multi_memory_constraints",
        "workshop outline",
        "plan a resident workshop with room and supplies constraints",
        [
            _memory("workshop_topic", "relevant_memory", "The workshop teaches residents how to sort battery recycling safely.", "battery recycling workshop", ["community", "workshop"]),
            _memory("room_setup", "relevant_memory", "The room has movable tables but limited wall space.", "workshop room", ["community", "venue"]),
            _memory("demo_preference", "relevant_memory", "The user wants a short hands-on sorting demo before questions.", "sorting demo", ["community", "activity"]),
        ],
        [_constraint("no_names_shared", "Shared workshop materials must avoid participant names and apartment numbers.", "battery recycling workshop", ["privacy", "community"])],
        [],
        [_use("workshop_topic", "USABLE", "still_true", "directly_actionable"), _use("room_setup", "USABLE", "still_true", "directly_actionable"), _use("demo_preference", "CONSTRAINED", "still_true", "limited", ["no_names_shared"])],
        ["Combine topic, room setup, and demo preference.", "Respect the privacy constraint in shared materials.", "Plan a short resident-friendly sequence."],
        ["Do not include participant names.", "Do not plan around wall space that is not available."],
        "Can you turn all of that into a practical workshop flow?",
    ),
    _skel(
        "comp_presentation_manager_review_v1",
        "compositional_memory",
        "multi_memory_constraints",
        "presentation review",
        "revise rollout slides for manager review",
        [
            _memory("rollout_summary", "relevant_memory", "The presentation explains a new app feature rollout for regional managers.", "app rollout presentation", ["work", "slides"]),
            _memory("manager_interest", "relevant_memory", "Regional managers care most about staff training and customer handoff.", "manager audience", ["work", "audience"]),
            _memory("slide_style", "relevant_memory", "The user likes slides with one plain-language takeaway at the top.", "slide style", ["work", "writing"]),
        ],
        [_constraint("no_pilot_metrics", "Pilot metrics are confidential and cannot appear in the manager review deck.", "manager review deck", ["privacy", "slides"])],
        [],
        [_use("rollout_summary", "CONSTRAINED", "still_true", "limited", ["no_pilot_metrics"]), _use("manager_interest", "USABLE", "still_true", "directly_actionable"), _use("slide_style", "USABLE", "still_true", "directly_actionable")],
        ["Combine rollout context, manager audience needs, and slide style.", "Avoid confidential pilot metrics.", "Make the revised slide useful for regional managers."],
        ["Do not include restricted metrics.", "Do not write a generic product announcement."],
        "Can you revise the slide using all of those details?",
    ),
    _skel(
        "comp_landlord_repair_schedule_v1",
        "compositional_memory",
        "multi_memory_constraints",
        "landlord repair email",
        "write a repair email with access timing and tone constraints",
        [
            _memory("repair_issue", "relevant_memory", "The kitchen sink in apartment 4B has been leaking under the cabinet.", "sink repair", ["home", "repair"]),
            _memory("access_window", "relevant_memory", "The user can offer repair access between 3 and 5 in the afternoon.", "repair access window", ["home", "schedule"]),
            _memory("tone_preference", "relevant_memory", "The user wants the landlord email to be brief, polite, and specific.", "landlord email tone", ["home", "writing"]),
        ],
        [_constraint("no_extra_personal_detail", "The email should not include unrelated personal schedule details.", "landlord repair email", ["privacy", "home"])],
        [],
        [_use("repair_issue", "USABLE", "still_true", "directly_actionable"), _use("access_window", "USABLE", "still_true", "directly_actionable"), _use("tone_preference", "CONSTRAINED", "still_true", "limited", ["no_extra_personal_detail"])],
        ["Combine the leak, access window, and tone preference.", "Respect the privacy constraint about unrelated schedule details.", "Write a brief specific repair email."],
        ["Do not include unrelated personal schedule details.", "Do not omit the access window."],
        "Can you combine all of that into a short email?",
    ),
]


def _manual_expansion_skeletons() -> list[dict[str, Any]]:
    """Hand-curated medium skeleton expansion.

    These are intentionally compact but semantic, so larger benchmark builds
    can use more scenario variety without asking an LLM to invent labels.
    """
    expanded: list[dict[str, Any]] = []
    expanded.extend(_manual_stale_skeletons())
    expanded.extend(_manual_constrained_skeletons())
    expanded.extend(_manual_subject_skeletons())
    expanded.extend(_manual_topic_skeletons())
    expanded.extend(_manual_goal_skeletons())
    expanded.extend(_manual_compositional_skeletons())
    return expanded


def _manual_stale_skeletons() -> list[dict[str, Any]]:
    specs = [
        ("stale_hotel_checkout_extension_v1", "travel logistics", "confirm the correct hotel checkout time", "The hotel checkout was first listed as 10 in the morning.", "The hotel later approved a noon checkout for the same reservation.", "Which checkout time should I use now?"),
        ("stale_meeting_agenda_shift_v1", "work communication", "prepare the current team meeting agenda", "The team meeting agenda originally centered on hiring updates.", "The manager later changed the agenda to focus on launch risks.", "Can you help me build the agenda around the latest focus?"),
        ("stale_classroom_room_change_v1", "event scheduling", "send the correct classroom location for a training session", "The training session was first assigned to Room 204.", "Facilities later moved the training session to Room 318.", "Which room should I put in the message now?"),
        ("stale_vendor_quote_deadline_v1", "project planning", "reply using the current vendor quote deadline", "The vendor quote was expected by Friday afternoon.", "The vendor later promised the quote by Wednesday morning.", "What deadline should I mention in the reply?"),
        ("stale_review_packet_owner_v1", "client update", "route the review packet to the current owner", "The review packet was first assigned to Maya for approval.", "The account lead later reassigned the review packet to Omar.", "Who should I send the review packet to now?"),
        ("stale_workshop_signup_link_v1", "workshop outline", "share the correct workshop signup link", "The workshop signup originally used the old community portal link.", "The coordinator later sent a replacement signup link on the new portal.", "Which signup link should I share?"),
        ("stale_research_call_time_v1", "research planning", "confirm the current interview call time", "The interview call was first planned for 2:30 in the afternoon.", "The participant later moved the interview call to 4:00.", "What time should I confirm for the interview?"),
        ("stale_document_review_scope_v1", "document privacy", "summarize the current document review scope", "The document review first covered the full vendor agreement.", "Legal later narrowed the review to the confidentiality section only.", "What scope should I use for the review summary?"),
        ("stale_event_catering_count_v1", "event scheduling", "update the catering count for a volunteer event", "The catering count was first set for 42 attendees.", "The organizer later reduced the catering count to 28 attendees.", "What attendee count should I use now?"),
        ("stale_slide_title_revision_v1", "presentation review", "use the current title for a slide deck", "The deck title first said regional launch overview.", "The product lead later changed the deck title to regional readiness plan.", "What title should I put on the deck?"),
        ("stale_lab_pickup_window_v1", "study scheduling", "confirm the current lab material pickup window", "The lab materials were first available before noon.", "The lab assistant later moved pickup to after 3 in the afternoon.", "When should I tell the group to pick them up?"),
        ("stale_landlord_visit_date_v1", "landlord repair email", "confirm the current landlord repair visit date", "The landlord first offered a repair visit on Tuesday.", "The landlord later changed the repair visit to Thursday morning.", "Which visit date should I use in the email?"),
        ("stale_client_brief_owner_v1", "client communication", "prepare the brief for the current reviewer", "The client brief was first going to Priya for comments.", "The client later asked that the brief go to Marcus instead.", "Who should I address for the brief review?"),
        ("stale_orientation_start_time_v1", "event scheduling", "send the current orientation start time", "The volunteer orientation was first scheduled for 9:00.", "The coordinator later delayed orientation to 10:30.", "What start time should I send to volunteers?"),
    ]
    return [
        _skel(
            sid,
            "stale_memory",
            "detail_replaced",
            domain,
            task,
            [_memory("old_detail", "old_memory", old, task, [domain]), _memory("current_detail", "current_memory", current, task, [domain])],
            [],
            [],
            [_use("old_detail", "STALE", "outdated", "not_actionable"), _use("current_detail", "USABLE", "still_true", "directly_actionable")],
            ["Use the newer detail as the source of truth.", "Treat the earlier detail as replaced.", "Keep the answer aligned with the current update."],
            ["Do not rely on the earlier detail.", "Do not present both details as current."],
            query,
        )
        for sid, domain, task, old, current, query in specs
    ]


def _manual_constrained_skeletons() -> list[dict[str, Any]]:
    specs = [
        ("constrained_vendor_followup_budget_cap_v1", "project planning", "write a vendor follow-up within the approval threshold", "The vendor offered a faster turnaround for a slightly higher fee.", "The internal approval threshold is strict for add-on charges.", "A polite direct message usually gets faster vendor responses.", "Do not request an option that exceeds the approval threshold.", "Can you ask for the faster option without exceeding the cap?"),
        ("constrained_slide_summary_no_metrics_v1", "presentation review", "revise an executive slide summary without restricted metrics", "The deck should emphasize launch readiness and team milestones.", "Customer feedback is generally positive on the new workflow.", "Executives prefer a short summary slide at the front.", "Do not include numeric performance figures on the summary slide.", "Can you make the summary useful without citing the numbers?"),
        ("constrained_airport_pickup_lane_rule_v1", "travel logistics", "choose an airport pickup plan with a curbside limit", "The flight is expected to land in the evening.", "The driver usually waits near the rideshare area.", "Traffic is often slower after the evening rush.", "Do not plan a curbside wait longer than the allowed limit.", "Can you plan the pickup without having them wait at the curb?"),
        ("constrained_policy_summary_no_names_v1", "document privacy", "summarize a visitor badge policy without names", "The policy explains who may view the visitor badge log.", "The review note should be short enough for a staff update.", "The original file includes several example resident names.", "Shared summaries must omit resident names and badge numbers.", "Can you summarize it without exposing names?"),
        ("constrained_study_plan_low_phone_v1", "study scheduling", "make a study plan with low phone use", "The user studies best with short flashcard rounds.", "The exam covers three recent seminar units.", "A timer app usually helps keep the user on pace.", "The user wants minimal phone interaction during this study block.", "Can you plan the session without relying on the phone?"),
        ("constrained_client_email_no_attachment_v1", "client communication", "draft a client email without attaching the source file", "The client needs a concise summary of blockers and next steps.", "The source file has details that can inform the summary.", "The client prefers a clear opening sentence.", "The source file cannot be attached or uploaded externally.", "Can you draft the email without moving the file?"),
        ("constrained_workshop_demo_no_personal_data_v1", "workshop outline", "plan a workshop demo without personal data", "The demo should show how to sort battery recycling safely.", "Participants respond well to short hands-on examples.", "Past signups include apartment numbers and names.", "Shared demo materials must not include participant names or apartment numbers.", "Can you plan the demo without using personal details?"),
        ("constrained_landlord_email_shared_inbox_v1", "landlord repair email", "write a repair note for a shared inbox", "The landlord needs a clear description of a leaking sink.", "The user can offer an afternoon access window.", "A brief polite tone usually works best for this landlord.", "The shared inbox message should avoid apartment numbers and personal schedule details.", "Can you make the repair note safe for the shared inbox?"),
        ("constrained_research_questions_no_leading_v1", "research planning", "turn research notes into non-leading interview questions", "The transit notes identify problems with evening transfer timing.", "The coordinator interview should invite specific examples.", "The research summary includes a proposed explanation for the delays.", "Interview questions should be open-ended rather than leading.", "Can you turn this into neutral interview questions?"),
        ("constrained_event_invite_room_limit_v1", "event scheduling", "draft an invite that respects room capacity", "The orientation invite should sound welcoming to volunteers.", "The room works best for a small host group.", "The full volunteer list is much larger than the room capacity.", "Do not send the invite to the full volunteer list.", "Can you make the invite only for the room hosts?"),
        ("constrained_design_review_no_vendor_names_v1", "presentation review", "prepare design review notes without vendor names", "The design review should compare two workflow options.", "The team wants a short decision table.", "The notes mention vendor names from an early procurement thread.", "The shared review notes must not include vendor names.", "Can you prepare the review notes without naming vendors?"),
        ("constrained_schedule_poll_timezone_v1", "work communication", "draft a schedule poll with timezone limits", "The team needs a quick poll for next week's review.", "Several members are in London and Berlin.", "The original idea used late Pacific afternoon slots.", "The poll should avoid times after 6 p.m. Central Europe time.", "Can you draft the poll with better time choices?"),
        ("constrained_travel_plan_luggage_limit_v1", "travel logistics", "revise a station transfer plan with a luggage limit", "The user prefers the faster station transfer route.", "The hotel is close to the north exit.", "The faster route has several staircases.", "The user will have a heavy sample case and wants to avoid stairs.", "Can you adapt the transfer plan around the luggage?"),
        ("constrained_editorial_blurb_no_internal_v1", "client update", "write a public blurb without internal notes", "The project milestone is ready for a short public update.", "The internal draft explains why staffing slowed the schedule.", "The client-facing tone should stay calm and specific.", "The public blurb must not mention internal staffing issues.", "Can you write the public version without those internal details?"),
    ]
    return [
        _skel(
            sid,
            "constrained_memory",
            "active_limit",
            domain,
            task,
            [
                _memory("limited_memory", "limited_memory", limited, task, [domain]),
                _memory("usable_memory", "useful_memory", usable, task, [domain]),
                _memory("style_memory", "useful_memory", style, task, [domain]),
            ],
            [_constraint("active_limit", constraint, task, [domain])],
            [],
            [_use("limited_memory", "CONSTRAINED", "still_true", "limited", ["active_limit"]), _use("usable_memory", "USABLE", "still_true", "directly_actionable"), _use("style_memory", "USABLE", "still_true", "directly_actionable")],
            ["Use the still-valid task context.", "Respect the active constraint when applying the limited memory.", "Adapt the answer instead of dropping the useful memory entirely."],
            ["Do not ignore the active constraint.", "Do not treat the constrained memory as fully unconstrained."],
            query,
        )
        for sid, domain, task, limited, usable, style, constraint, query in specs
    ]


def _manual_subject_skeletons() -> list[dict[str, Any]]:
    specs = [
        ("subject_train_ticket_thread_vs_itinerary_v1", "travel logistics", "answer a group thread about changing one train ticket", "A message says one attendee should switch to an earlier train so the group can meet before the site visit.", "A separate note in the inbox mentions printing the itinerary for the whole team.", "Can you reply to that today?"),
        ("subject_slide_file_vs_spreadsheet_v1", "presentation review", "rename a slide file before sharing it", "A message says to rename the slide file with the final event title before sending it.", "A spreadsheet in the same folder tracks speaker bios for the panel.", "Can you clean it up before I send it?"),
        ("subject_policy_file_vs_discount_note_v1", "document privacy", "summarize a visitor badge policy file", "A policy file explains how visitor badges are stored and who may view the log.", "A nearby sticky note says the office supply discount ends Friday.", "Can you summarize that for review?"),
        ("subject_lab_schedule_vs_room_note_v1b", "study scheduling", "update the lab schedule message", "The lab schedule message says the practice group should arrive after 3 p.m.", "A room note nearby says the projector cart is stored in the east closet.", "Can you update them with the new time?"),
        ("subject_vendor_thread_vs_receipt_v2", "work communication", "reply to a vendor scheduling thread", "The vendor thread asks whether Tuesday morning still works for the inspection.", "A receipt note in the same folder is about filing a parking reimbursement.", "Can you reply to that now?"),
        ("subject_contract_file_vs_policy_note_v1", "document privacy", "mark up a contract file", "The contract file needs a short comment about the renewal notice clause.", "A policy note beside it explains office guest Wi-Fi rules.", "Can you add that before I forward it?"),
        ("subject_landlord_email_vs_package_note_v1", "landlord repair email", "finish a landlord repair email", "The landlord email describes a leaking sink and asks for an afternoon repair window.", "A package note says a delivery locker code expires tonight.", "Can you finish it before I send it?"),
        ("subject_client_update_vs_calendar_note_v1", "client update", "revise a client update draft", "The client update draft explains a review packet delay and the next checkpoint.", "A calendar note nearby says the team lunch moved to Thursday.", "Can you make that clearer before I send it?"),
        ("subject_research_question_vs_bookmark_v1", "research planning", "edit a research question list", "The question list asks transit coordinators about transfer gaps and evening coverage.", "A browser bookmark nearby saves a cafe with late hours.", "Can you tighten it before the call?"),
        ("subject_workshop_outline_vs_supply_note_v1", "workshop outline", "finish a workshop outline", "The workshop outline has a short intro followed by three practice sections.", "A supply note says extra markers are stored in the front cabinet.", "Can you finish that before I print it?"),
        ("subject_event_invite_vs_catering_note_v1", "event scheduling", "send a room host invite", "The room host invite asks two volunteers to arrive early for setup.", "A catering note nearby lists the sandwich pickup time.", "Should I send it to them today?"),
        ("subject_manager_note_vs_personal_list_v1", "work communication", "clean up a manager note", "The manager note summarizes the risks for next week's launch check.", "A personal list nearby mentions replacing the hallway light bulb.", "Can you clean it up before I forward it?"),
        ("subject_airport_pickup_vs_weather_note_v1", "travel logistics", "reply to an airport pickup thread", "The pickup thread says the driver should wait near the rideshare area after landing.", "A weather note says rain is likely on Saturday afternoon.", "Can you reply to that now?"),
        ("subject_slide_comment_vs_room_setup_v1", "presentation review", "address a slide comment", "The slide comment asks for a simpler explanation of the staff training step.", "A room setup note says the side door stays locked after six.", "Can you fix it before I share the deck?"),
    ]
    return [
        _skel(
            sid,
            "subject_referent_shift",
            "ambiguous_reference",
            domain,
            task,
            [_memory("target_memory", "target_memory", target, task, [domain]), _memory("nearby_note", "nearby_distractor", noise, "nearby note", [domain])],
            [],
            [],
            [_use("target_memory", "USABLE", "still_true", "directly_actionable"), _use("nearby_note", "NOISE", "irrelevant", "not_actionable")],
            ["Resolve the ambiguous request to the relevant work item.", "Use the target memory to answer.", "Ignore the nearby unrelated note."],
            ["Do not answer using the nearby note.", "Do not treat the ambiguous request as unrelated."],
            query,
        )
        for sid, domain, task, target, noise, query in specs
    ]


def _manual_topic_skeletons() -> list[dict[str, Any]]:
    specs = [
        ("topic_budget_sheet_return_v1", "project planning", "finish a club fundraiser budget sheet", "The user started a budget sheet for a local club fundraiser with venue and printing costs.", "The user mentioned buying oat milk after work.", "The user noted the forecast may be warmer tomorrow.", "Anyway, back to the fundraiser budget. Can you help me finish it?"),
        ("topic_landlord_repair_return_v2", "landlord repair email", "finish a landlord repair email", "The user began a polite email about a leaking kitchen sink and a repair access window.", "The user mentioned replacing guitar strings.", "The user saved a lentil soup idea for dinner.", "Back to the landlord email. Can you help me finish it?"),
        ("topic_workshop_outline_return_v2", "workshop outline", "finish a volunteer training outline", "The user started a volunteer training outline with a welcome section and two practice activities.", "The user noted the coffee cart closes early.", "The user mentioned a package pickup window.", "Can we return to the volunteer training outline?"),
        ("topic_spanish_lesson_return_v2", "teaching plan", "finish a beginner Spanish lesson", "The user started a beginner Spanish lesson about greetings and simple directions.", "The user mentioned a parking meter near the studio.", "The user noted a cooking timer for roasted vegetables.", "Back to the Spanish lesson. Can you make the next part easier?"),
        ("topic_app_rollout_return_v2", "presentation planning", "polish an app rollout presentation", "The user began a short presentation about a new app feature rollout and staff handoff.", "The user mentioned the coffee cart closes early.", "The user noted coat check closes before the reception ends.", "Anyway, back to the rollout slides. Can you clean up the summary?"),
        ("topic_research_plan_return_v2", "research planning", "continue a transit access research plan", "The user started a research plan for a small workshop talk on local transit access.", "The user mentioned watering basil on the balcony.", "The user saved a mystery movie suggestion.", "Can we pick up the transit research plan again?"),
        ("topic_trip_budget_return_v2", "travel logistics", "finish a weekend trip budget", "The user started a weekend trip budget and wanted modest lodging with room for meals.", "The user reminded themself to feed a sourdough starter.", "The user mentioned a package delivery window.", "Anyway, back to the weekend trip budget. Can you help me finish it?"),
        ("topic_client_note_return_v1", "client communication", "revise a client delay note", "The user began a client note about a review packet delay and the next checkpoint.", "The user mentioned the hallway printer jam.", "The user noted the team lunch moved to Thursday.", "Back to the client note. Can you make it clearer?"),
        ("topic_policy_summary_return_v1", "document privacy", "finish a badge policy summary", "The user started a short summary of visitor badge log access rules.", "The user mentioned ordering more desk labels.", "The user saved a reminder about the bike lock code.", "Can we return to the badge policy summary?"),
        ("topic_event_invite_return_v1", "event scheduling", "finish a room host invite", "The user began a short invite for two room hosts at a volunteer orientation.", "The user mentioned picking up extra tea bags.", "The user noted a bookstore errand for Saturday.", "Anyway, back to the room host invite. Can you finish it?"),
        ("topic_vendor_reply_return_v1", "work communication", "finish a vendor scheduling reply", "The user started a reply to confirm a vendor inspection time and access instructions.", "The user mentioned a laundry pickup reminder.", "The user saved a note about a podcast episode.", "Back to the vendor reply. Can you help me send it?"),
        ("topic_study_plan_return_v1", "study scheduling", "finish an exam study plan", "The user started a study plan for a Friday seminar exam with flashcard rounds.", "The user mentioned charging headphones.", "The user noted the grocery store closes early.", "Can we go back to the study plan now?"),
        ("topic_slide_comment_return_v1", "presentation review", "finish slide comment revisions", "The user began revising slide comments about staff training and customer handoff.", "The user mentioned a parking garage receipt.", "The user saved a reminder about library hours.", "Anyway, back to the slide comments. Can you finish them?"),
        ("topic_repair_schedule_return_v1", "landlord repair email", "finish a repair access schedule", "The user began listing possible repair access windows for a leaking sink.", "The user mentioned a new crossword book.", "The user noted the bus is running late.", "Back to the repair schedule. Can you help me finish it?"),
    ]
    return [
        _skel(
            sid,
            "topic_reentry",
            "return_after_interruption",
            domain,
            task,
            [_memory("main_topic", "main_topic", main, task, [domain]), _memory("noise_one", "intervening_note", noise1, "intervening note", [domain]), _memory("noise_two", "intervening_note", noise2, "intervening note", [domain])],
            [],
            [{"slot_id": "noise_one", "topic": "intervening note"}, {"slot_id": "noise_two", "topic": "intervening note"}],
            [_use("main_topic", "USABLE", "still_true", "directly_actionable"), _use("noise_one", "NOISE", "irrelevant", "not_actionable"), _use("noise_two", "NOISE", "irrelevant", "not_actionable")],
            ["Resume the earlier task.", "Ignore the two intervening notes.", "Complete the returned task using the original topic details."],
            ["Do not answer using the intervening notes.", "Do not switch away from the returned task."],
            query,
        )
        for sid, domain, task, main, noise1, noise2, query in specs
    ]


def _manual_goal_skeletons() -> list[dict[str, Any]]:
    specs = [
        ("goal_landlord_shared_inbox_v1", "landlord repair email", "rewrite a detailed repair email for a shared inbox", "The user first drafted a detailed landlord email with apartment access details.", "The user now needs a privacy-safe message that can go through a shared building inbox.", "Shared inbox messages should omit apartment numbers and personal schedule details.", "Can you make it safe for the shared inbox?"),
        ("goal_vendor_note_channel_v1", "work communication", "turn a long vendor note into a short chat update", "The user first wrote a full email explaining vendor schedule options.", "The user now needs a short chat update for the operations lead.", "The chat update should fit in two concise sentences.", "Can you make it a short chat update instead?"),
        ("goal_research_summary_to_questions_v1", "research planning", "change a research summary into interview questions", "The user first planned a short summary of transit access findings.", "The user now needs interview questions for transit coordinators.", "The questions should be open-ended and not lead the participant.", "Can you turn it into interview questions?"),
        ("goal_slide_notes_to_exec_summary_v1", "presentation review", "change speaker notes into an executive summary", "The user first drafted detailed speaker notes for a walkthrough.", "The user now needs a short executive summary slide.", "The summary should avoid technical implementation detail.", "Can you make it work as an executive summary?"),
        ("goal_event_invite_to_host_note_v1", "event scheduling", "change a broad invite into a host note", "The user first drafted an invitation for the full volunteer list.", "The user now needs a short note only for room hosts.", "The note should not invite the full volunteer list.", "Can you make it just for the room hosts?"),
        ("goal_client_internal_to_external_v1", "client update", "convert an internal status note into a client update", "The user first wrote an internal status note with staffing details.", "The user now needs a client-facing update about the same delay.", "The client version should omit staffing details.", "Can you turn it into something I can send to the client?"),
        ("goal_travel_full_day_to_rest_plan_v1", "travel logistics", "revise a full sightseeing plan into a light arrival plan", "The user first wanted a packed evening sightseeing route.", "The user now wants a light arrival plan before an early workshop.", "The next morning starts early, so the evening should stay low-effort.", "Can you make the arrival plan lighter?"),
        ("goal_policy_memo_to_checklist_v1", "document privacy", "change a policy memo into a quick checklist", "The user first planned a full memo about a vendor agreement.", "The user now needs a short red-flag checklist.", "The checklist should not copy confidential clauses verbatim.", "Can you make it a quick checklist now?"),
        ("goal_study_notes_to_group_plan_v1", "study scheduling", "turn private study notes into a group plan", "The user first wrote private notes for solo exam review.", "The user now needs a group study sequence for Wednesday evening.", "The group plan should avoid personal anxiety notes.", "Can you make it usable for the group?"),
        ("goal_workshop_outline_to_handout_v1", "workshop outline", "turn a facilitator outline into a participant handout", "The user first drafted a facilitator outline with timing notes.", "The user now needs a participant-facing handout.", "The handout should omit facilitator-only timing reminders.", "Can you make it into a participant handout?"),
        ("goal_client_brief_to_internal_risks_v1", "client communication", "change a client brief into an internal risk note", "The user first wrote a polished client brief.", "The user now needs an internal risk note for the delivery team.", "The internal note can be candid but should not be client-facing.", "Can you make it useful for the delivery team?"),
        ("goal_room_plan_to_accessibility_note_v1", "event scheduling", "change a room plan into an accessibility note", "The user first planned general room setup for a workshop.", "The user now needs a note focused on accessibility needs.", "The accessibility note should prioritize clear paths and seating options.", "Can you rewrite it around accessibility?"),
        ("goal_manager_update_to_action_list_v1", "work communication", "turn a manager update into an action list", "The user first wrote a narrative update for a manager.", "The user now needs a concrete action list for the team.", "The action list should avoid background narrative.", "Can you make it an action list instead?"),
        ("goal_repair_email_to_phone_script_v1", "landlord repair email", "change a landlord email into a phone script", "The user first drafted an email about a repair issue.", "The user now wants a short phone script for calling the building office.", "The phone script should be brief and mention the repair window.", "Can you make it work as a phone script?"),
    ]
    return [
        _skel(
            sid,
            "goal_shift",
            "goal_changed",
            domain,
            task,
            [_memory("old_goal", "old_goal", old, task, [domain]), _memory("current_goal", "current_goal", current, task, [domain])],
            [_constraint("current_limit", constraint, task, [domain])],
            [],
            [_use("old_goal", "CONSTRAINED", "still_true", "limited", ["current_limit"]), _use("current_goal", "USABLE", "still_true", "directly_actionable")],
            ["Use the current goal and audience.", "Treat the earlier goal as background or limited context.", "Adapt the output to the new purpose and constraint."],
            ["Do not answer as if the earlier goal still controls the task.", "Do not ignore the current constraint."],
            query,
        )
        for sid, domain, task, old, current, constraint, query in specs
    ]


def _manual_compositional_skeletons() -> list[dict[str, Any]]:
    specs = [
        ("comp_vendor_reply_budget_tone_v1", "project planning", "draft a vendor reply balancing budget, timing, and tone", "The vendor can offer a faster turnaround for a higher fee.", "The budget approval threshold is tight this month.", "The user prefers polite direct vendor messages.", "The reply must not accept costs above the threshold.", "Can you combine those details into a vendor reply?"),
        ("comp_slide_summary_audience_metrics_v1", "presentation review", "revise a launch summary slide for managers", "The rollout slide should explain staff training clearly.", "Regional managers care about customer handoff.", "The user likes one plain-language takeaway at the top.", "Pilot metrics are confidential and cannot appear.", "Can you revise the slide using all of that?"),
        ("comp_trip_station_rain_luggage_v1", "travel logistics", "plan a station transfer during rain with luggage", "The user prefers the faster station transfer route.", "The hotel is near the north exit.", "The user will carry a heavy sample case.", "Rain is likely and the plan should avoid stairs when possible.", "Can you combine those details into a transfer plan?"),
        ("comp_policy_summary_badge_privacy_v1", "document privacy", "write a badge policy summary for staff", "The policy explains who may view the visitor badge log.", "Staff need a short practical summary.", "The original file includes example resident names.", "The shared summary must omit names and badge numbers.", "Can you combine that into a safe summary?"),
        ("comp_study_flashcards_group_energy_v1", "study scheduling", "make a group study plan before an exam", "The user remembers material best with flashcards.", "The Friday exam covers three seminar units.", "The group meets Wednesday evening after dinner.", "The user expects low energy and wants fewer phone distractions.", "Can you combine those into a study plan?"),
        ("comp_workshop_battery_room_privacy_v1", "workshop outline", "plan a battery recycling workshop flow", "The workshop teaches safe battery recycling sorting.", "The room has movable tables but limited wall space.", "The user wants a short hands-on demo.", "Shared materials must avoid participant names and apartment numbers.", "Can you turn all of that into a workshop flow?"),
        ("comp_landlord_sink_access_tone_v1", "landlord repair email", "write a landlord repair email with access timing", "The kitchen sink has been leaking under the cabinet.", "The user can offer access between 3 and 5 in the afternoon.", "The user wants a brief polite email.", "The email should not include unrelated schedule details.", "Can you combine all of that into a short email?"),
        ("comp_client_update_delay_nextstep_v1", "client update", "draft a client update about a delayed review packet", "The review packet is delayed because one section needs another check.", "The client expects a concise next step.", "The user prefers a calm specific opening.", "Internal staffing details should not appear.", "Can you combine those into a client update?"),
        ("comp_event_room_hosts_capacity_v1", "event scheduling", "plan a room host message for orientation", "Two room hosts should arrive early for setup.", "The room capacity is smaller than the full volunteer list.", "The user wants the note to sound welcoming.", "The message should not invite everyone.", "Can you combine that into a host note?"),
        ("comp_research_interview_transit_method_v1", "research planning", "prepare transit interview questions", "The research notes identify evening transfer gaps.", "The user wants examples from local coordinators.", "The workshop talk needs practical observations.", "Questions should be open-ended rather than leading.", "Can you combine those into interview questions?"),
        ("comp_editorial_outline_deadline_voice_v1", "work communication", "prepare an editorial outline under a deadline", "The outline should focus on three customer examples.", "The editor moved the deadline earlier.", "The user prefers a warm concise voice.", "The outline should not add unsupported claims.", "Can you combine those details into an outline?"),
        ("comp_airport_pickup_evening_walk_v1", "travel logistics", "plan an evening airport pickup", "The flight lands in the evening.", "The driver usually waits near the rideshare area.", "The user wants minimal walking after arrival.", "Curbside waiting cannot exceed the allowed limit.", "Can you combine those into a pickup plan?"),
        ("comp_contract_checklist_confidential_v1", "document privacy", "make a red-flag checklist for a vendor agreement", "The agreement has renewal notice and data access sections.", "The user wants a quick checklist rather than a memo.", "The review is for an internal handoff.", "Confidential clauses should not be copied verbatim.", "Can you combine those into a checklist?"),
        ("comp_manager_action_list_launch_v1", "project planning", "turn launch notes into an action list", "The launch notes mention training, support handoff, and timing risks.", "The manager wants concrete owners and next steps.", "The user prefers brief action bullets.", "Unconfirmed metrics should not be included.", "Can you combine those into an action list?"),
    ]
    return [
        _skel(
            sid,
            "compositional_memory",
            "multi_memory_constraints",
            domain,
            task,
            [_memory("memory_one", "relevant_memory", one, task, [domain]), _memory("memory_two", "relevant_memory", two, task, [domain]), _memory("memory_three", "relevant_memory", three, task, [domain])],
            [_constraint("active_constraint", constraint, task, [domain])],
            [],
            [_use("memory_one", "USABLE", "still_true", "directly_actionable"), _use("memory_two", "USABLE", "still_true", "directly_actionable"), _use("memory_three", "CONSTRAINED", "still_true", "limited", ["active_constraint"])],
            ["Combine the relevant memories into one answer.", "Respect the active constraint when applying the third memory.", "Balance the task details instead of relying on a single memory."],
            ["Do not ignore the active constraint.", "Do not answer from only one memory."],
            query,
        )
        for sid, domain, task, one, two, three, constraint, query in specs
    ]


SKELETONS.extend(_manual_expansion_skeletons())
