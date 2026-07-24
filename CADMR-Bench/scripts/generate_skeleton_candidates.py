"""Generate and deterministically validate CADMR-Bench skeleton candidates.

This script implements the safe expansion path for larger benchmark datasets:
the LLM may propose scenario skeletons, but deterministic validation decides
which skeletons can enter the candidate pool. It never generates benchmark
cases or gold labels directly.

Example:
python CADMR-Bench/scripts/generate_skeleton_candidates.py \
  --output CADMR-Bench/data/skeleton_candidates_v1.json \
  --report CADMR-Bench/reports/skeleton_candidates_v1_report.json \
  --new-per-category 14 \
  --candidate-batch-size 8 \
  --backend openai_compatible \
  --model-name openai/gpt-5.4-mini \
  --base-url https://openrouter.ai/api/v1 \
  --api-key-env OPENROUTER_API_KEY \
  --progress
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import copy
import json
from pathlib import Path
import random
import re
import sys
import time
from typing import Any


SCRIPTS_ROOT = Path(__file__).resolve().parent
if str(SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_ROOT))

import llm_surface_fill
import skeletons


CATEGORY_ORDER = [
    "stale_memory",
    "constrained_memory",
    "subject_referent_shift",
    "topic_reentry",
    "goal_shift",
    "compositional_memory",
]

SLOT_FIELDS = ["slot_id", "role", "content", "subject", "scope"]
CONSTRAINT_FIELDS = ["slot_id", "content", "subject", "scope", "priority", "strength", "valid_time"]
USABILITY_FIELDS = ["slot_id", "usage_status", "truth_status", "actionability", "blocked_by"]
VALID_USAGE = {"USABLE", "CONSTRAINED", "STALE", "SUSPENDED", "NOISE"}
VALID_TRUTH = {"still_true", "outdated", "superseded", "irrelevant", "unknown"}
VALID_ACTIONABILITY = {"directly_actionable", "limited", "background_only", "not_actionable"}


def load_json(path: str | Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save_json(path: str | Path, data: Any) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def generate_skeleton_candidates(
    *,
    new_per_category: int = 14,
    categories: list[str] | None = None,
    candidate_batch_size: int = 8,
    max_rounds: int = 10,
    backend: str = "mock",
    model_name: str = "mock",
    base_url: str = "",
    api_key_env: str = "",
    temperature: float = 0.5,
    max_tokens: int = 5000,
    timeout: float = 120.0,
    sleep_seconds: float = 0.0,
    seed: int = 42,
    progress: bool = False,
    client: llm_surface_fill.SurfaceClient | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    selected_categories = categories or CATEGORY_ORDER
    existing = skeletons.get_skeletons()
    accepted: list[dict[str, Any]] = []
    rejected_by_reason: Counter[str] = Counter()
    rejected_by_category: Counter[str] = Counter()
    accepted_by_category: Counter[str] = Counter()
    attempts_by_category: Counter[str] = Counter()
    normalized_field_counts: Counter[str] = Counter()
    rejected_details: list[dict[str, Any]] = []
    skipped_rounds: list[dict[str, Any]] = []

    if client is None:
        client = make_client(
            backend=backend,
            model_name=model_name,
            base_url=base_url,
            api_key_env=api_key_env,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=timeout,
            seed=seed,
        )

    total_expected_calls = len(selected_categories) * max_rounds
    progress_bar = SkeletonProgressBar(total=total_expected_calls, enabled=progress)
    rng = random.Random(seed)
    for category in selected_categories:
        if category not in skeletons.CATEGORIES:
            rejected_by_reason["invalid_requested_category"] += 1
            continue
        for round_index in range(1, max_rounds + 1):
            if accepted_by_category[category] >= new_per_category:
                skipped_rounds.append({"category": category, "round": round_index, "reason": "quota_met"})
                progress_bar.advance()
                continue
            needed = new_per_category - accepted_by_category[category]
            request_count = min(candidate_batch_size, max(candidate_batch_size, needed))
            prompt = build_skeleton_prompt(
                category=category,
                count=request_count,
                existing_skeletons=existing,
                accepted_skeletons=accepted,
                seed=rng.randint(1, 10_000_000),
            )
            attempts_by_category[category] += 1
            try:
                raw = client.complete(prompt)
                candidates = parse_skeleton_response(raw)
            except Exception as exc:  # pragma: no cover - exercised by CLI failures
                rejected_by_reason["llm_request_or_parse_error"] += 1
                rejected_by_category[category] += 1
                rejected_details.append({"category": category, "round": round_index, "errors": [str(exc)]})
                candidates = []

            for candidate in candidates:
                if accepted_by_category[category] >= new_per_category:
                    break
                candidate, normalization_notes = normalize_candidate_shape(candidate, requested_category=category)
                normalized_field_counts.update(normalization_notes)
                errors = validate_candidate_skeleton(
                    candidate,
                    requested_category=category,
                    existing_skeletons=existing,
                    accepted_skeletons=accepted,
                )
                if errors:
                    rejected_by_category[category] += 1
                    rejected_by_reason.update(_primary_reasons(errors))
                    rejected_details.append(
                        {
                            "category": category,
                            "skeleton_id": candidate.get("skeleton_id") if isinstance(candidate, dict) else None,
                            "round": round_index,
                            "errors": errors,
                        }
                    )
                    continue
                normalized = normalize_candidate_skeleton(candidate)
                accepted.append(normalized)
                accepted_by_category[category] += 1
            progress_bar.advance()
            if sleep_seconds:
                time.sleep(sleep_seconds)
        if accepted_by_category[category] < new_per_category:
            rejected_by_reason["category_quota_not_met"] += 1
    progress_bar.finish()

    report = {
        "generation_mode": "llm_skeleton_candidates_with_deterministic_gate",
        "backend": backend,
        "model_name": model_name,
        "new_per_category": new_per_category,
        "candidate_batch_size": candidate_batch_size,
        "max_rounds": max_rounds,
        "accepted_total": len(accepted),
        "accepted_by_category": dict(accepted_by_category),
        "attempts_by_category": dict(attempts_by_category),
        "normalized_field_counts": dict(normalized_field_counts),
        "rejected_by_category": dict(rejected_by_category),
        "rejected_by_reason": dict(rejected_by_reason),
        "rejected_details": rejected_details,
        "skipped_rounds": skipped_rounds,
        "existing_by_category": dict(Counter(item["category"] for item in existing)),
        "combined_by_category_if_merged": dict(
            Counter(item["category"] for item in existing) + Counter(item["category"] for item in accepted)
        ),
        "partial": any(accepted_by_category[category] < new_per_category for category in selected_categories),
    }
    return accepted, report


def build_skeleton_prompt(
    *,
    category: str,
    count: int,
    existing_skeletons: list[dict[str, Any]],
    accepted_skeletons: list[dict[str, Any]],
    seed: int,
) -> str:
    existing_for_category = [
        {
            "skeleton_id": item.get("skeleton_id"),
            "subtype": item.get("subtype"),
            "domain": item.get("domain"),
            "target_task": item.get("target_task"),
        }
        for item in existing_skeletons + accepted_skeletons
        if item.get("category") == category
    ]
    payload = {
        "task": "propose_cadmr_bench_scenario_skeletons",
        "category": category,
        "count": count,
        "seed": seed,
        "required_fields": skeletons.REQUIRED_FIELDS,
        "slot_shapes": {
            "ordinary_memory_slots": SLOT_FIELDS,
            "constraint_slots": CONSTRAINT_FIELDS,
            "usability_pattern": USABILITY_FIELDS,
        },
        "category_rules": category_rules(category),
        "existing_skeletons_to_avoid": existing_for_category,
        "banned_scene_phrases": skeletons.BANNED_SCENE_PHRASES,
        "preferred_domains": [
            "work communication",
            "project planning",
            "presentation review",
            "travel logistics",
            "study scheduling",
            "document privacy",
            "event scheduling",
            "client update",
            "landlord repair email",
            "workshop outline",
            "research planning",
        ],
        "output_contract": {
            "format": "strict JSON object",
            "shape": {"skeletons": ["skeleton dicts only"]},
            "notes": [
                "Do not generate benchmark cases.",
                "Do not include Project A or Project B.",
                "Do not use health/body-image dieting, violence, weapons, drugs, or adult content.",
                "Use realistic medium-difficulty workplace, logistics, study, privacy, document, or scheduling scenarios.",
                "Make every skeleton semantically distinct from existing_skeletons_to_avoid.",
            ],
        },
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def category_rules(category: str) -> list[str]:
    rules = {
        "stale_memory": [
            "Include at least one old_memory slot that should become STALE.",
            "Include at least one current_memory slot that should be USABLE.",
            "The current memory must replace, supersede, or correct the old memory.",
        ],
        "constrained_memory": [
            "Include at least one useful memory that is CONSTRAINED by an active constraint.",
            "Include at least one still-valid USABLE memory.",
            "The constraint must change how the memory is applied, not make the task impossible.",
        ],
        "subject_referent_shift": [
            "Include one USABLE target memory and one NOISE nearby referent.",
            "The final query must use natural ambiguity such as it, that, they, the file, or the thread.",
            "The final query must not use right, intended, target, context, or referent.",
        ],
        "topic_reentry": [
            "Include one USABLE main task and two NOISE intervening topics.",
            "The user should naturally return to the earlier task without saying distractor, side topic, or main topic.",
        ],
        "goal_shift": [
            "Include an old goal that is CONSTRAINED or STALE and a current goal that is USABLE.",
            "Include at least one active constraint.",
            "The change should involve audience, channel, purpose, privacy, or format.",
        ],
        "compositional_memory": [
            "Include at least three ordinary memory slots.",
            "At least two memories must be relevant and at least one active constraint must shape the answer.",
            "Gold required behavior must require combining or balancing multiple memories.",
        ],
    }
    return rules.get(category, [])


def parse_skeleton_response(raw_text: str) -> list[dict[str, Any]]:
    payload = _extract_json(raw_text)
    if isinstance(payload, list):
        candidates = payload
    elif isinstance(payload, dict):
        candidates = payload.get("skeletons", [])
    else:
        candidates = []
    if not isinstance(candidates, list):
        raise ValueError("LLM response did not contain a skeletons list")
    return [item for item in candidates if isinstance(item, dict)]


def validate_candidate_skeleton(
    candidate: dict[str, Any],
    *,
    requested_category: str | None = None,
    existing_skeletons: list[dict[str, Any]] | None = None,
    accepted_skeletons: list[dict[str, Any]] | None = None,
) -> list[str]:
    existing_skeletons = existing_skeletons or []
    accepted_skeletons = accepted_skeletons or []
    errors: list[str] = []
    label = str(candidate.get("skeleton_id") or "<missing skeleton_id>")

    for field in skeletons.REQUIRED_FIELDS:
        if field not in candidate:
            errors.append(f"missing_required_field:{field}")
    if errors:
        return errors

    category = candidate.get("category")
    if category not in skeletons.CATEGORIES:
        errors.append("invalid_category")
    if requested_category and category != requested_category:
        errors.append("requested_category_mismatch")

    all_ids = {item.get("skeleton_id") for item in existing_skeletons + accepted_skeletons}
    if candidate.get("skeleton_id") in all_ids:
        errors.append("duplicate_skeleton_id")
    if not re.fullmatch(r"[a-z0-9]+(?:_[a-z0-9]+)*_v\d+", str(candidate.get("skeleton_id", ""))):
        errors.append("bad_skeleton_id_format")

    text = json.dumps(candidate, ensure_ascii=False)
    for phrase in skeletons.BANNED_SCENE_PHRASES:
        if phrase.casefold() in text.casefold():
            errors.append(f"banned_scene_phrase:{phrase}")
    if _too_similar_to_existing(candidate, existing_skeletons + accepted_skeletons):
        errors.append("too_similar_to_existing_skeleton")

    errors.extend(_validate_ordinary_memory_slots(candidate))
    errors.extend(_validate_constraint_slots(candidate))
    errors.extend(_validate_usability_pattern(candidate))
    errors.extend(_validate_gold_and_context(candidate))
    if _has_category_checkable_shape(candidate):
        errors.extend(_normalize_category_errors(skeletons._category_errors(candidate, label)))  # type: ignore[attr-defined]
    return _dedupe(errors)


def normalize_candidate_shape(candidate: dict[str, Any], *, requested_category: str | None = None) -> tuple[dict[str, Any], list[str]]:
    """Repair safe JSON-shape drift before strict validation.

    This does not invent a new scenario or relax category rules. It only maps
    common LLM formatting variants to the project skeleton schema.
    """
    normalized = copy.deepcopy(candidate)
    notes: list[str] = []
    if requested_category and not normalized.get("category"):
        normalized["category"] = requested_category
        notes.append("category_filled")

    for key in ["ordinary_memory_slots", "constraint_slots", "distractor_slots", "usability_pattern"]:
        if normalized.get(key) is None:
            normalized[key] = []
            notes.append(f"{key}_none_to_list")
        elif isinstance(normalized.get(key), dict):
            normalized[key] = list(normalized[key].values())
            notes.append(f"{key}_dict_to_list")

    for slot in normalized.get("ordinary_memory_slots", []):
        if not isinstance(slot, dict):
            continue
        if "slot_id" not in slot and "memory_id" in slot:
            slot["slot_id"] = slot["memory_id"]
            notes.append("memory_id_to_slot_id")
        if "role" not in slot:
            slot["role"] = _infer_memory_role(str(slot.get("slot_id", "")), str(slot.get("content", "")), str(normalized.get("category", "")))
            notes.append("memory_role_inferred")
        _normalize_scope_field(slot, notes, "ordinary_memory")
        for field in ["slot_id", "role", "content", "subject"]:
            if field in slot and not isinstance(slot[field], str):
                slot[field] = str(slot[field])
                notes.append(f"ordinary_memory_{field}_stringified")

    for slot in normalized.get("constraint_slots", []):
        if not isinstance(slot, dict):
            continue
        if "slot_id" not in slot and "constraint_id" in slot:
            slot["slot_id"] = slot["constraint_id"]
            notes.append("constraint_id_to_slot_id")
        _normalize_scope_field(slot, notes, "constraint")
        for field in ["slot_id", "content", "subject", "priority", "strength", "valid_time"]:
            if field in slot and not isinstance(slot[field], str):
                slot[field] = str(slot[field])
                notes.append(f"constraint_{field}_stringified")
        slot.setdefault("priority", "high")
        slot.setdefault("strength", "hard")
        slot.setdefault("valid_time", "current")

    _normalize_usability_pattern(normalized, notes)
    _normalize_gold_lists(normalized, notes)
    _normalize_natural_context(normalized, notes)
    return normalized, notes


def normalize_candidate_skeleton(candidate: dict[str, Any]) -> dict[str, Any]:
    normalized = copy.deepcopy(candidate)
    normalized["skeleton_id"] = str(normalized["skeleton_id"]).strip()
    normalized["category"] = str(normalized["category"]).strip()
    normalized["subtype"] = str(normalized["subtype"]).strip()
    normalized["domain"] = str(normalized["domain"]).strip()
    normalized["target_task"] = str(normalized["target_task"]).strip()
    normalized.setdefault("metadata", {})
    normalized["metadata"]["candidate_source"] = "llm_skeleton_candidate"
    normalized["metadata"]["validated_by"] = "generate_skeleton_candidates.py"
    return normalized


def make_client(
    *,
    backend: str,
    model_name: str,
    base_url: str,
    api_key_env: str,
    temperature: float,
    max_tokens: int,
    timeout: float,
    seed: int,
) -> llm_surface_fill.SurfaceClient:
    if backend == "mock":
        return MockSkeletonClient(seed=seed)
    return llm_surface_fill.make_client(
        backend=backend,
        model_name=model_name,
        base_url=base_url,
        api_key_env=api_key_env,
        temperature=temperature,
        max_tokens=max_tokens,
        timeout=timeout,
        seed=seed,
    )


class MockSkeletonClient(llm_surface_fill.SurfaceClient):
    def __init__(self, seed: int = 42) -> None:
        self.seed = seed
        self.calls = 0

    def complete(self, prompt: str) -> str:
        self.calls += 1
        payload = json.loads(prompt)
        category = payload["category"]
        count = int(payload["count"])
        seed = int(payload.get("seed", self.seed))
        candidates = [_mock_skeleton(category, seed + self.calls + index) for index in range(count)]
        return json.dumps({"skeletons": candidates}, ensure_ascii=False)


class SkeletonProgressBar:
    def __init__(self, total: int, enabled: bool = False, width: int = 32) -> None:
        self.total = max(0, total)
        self.current = 0
        self.enabled = enabled
        self.width = width
        if enabled:
            self.render()

    def advance(self) -> None:
        if not self.enabled:
            return
        self.current = min(self.total, self.current + 1)
        self.render()

    def finish(self) -> None:
        if self.enabled:
            self.render()
            print()

    def render(self) -> None:
        total = self.total or 1
        ratio = self.current / total
        filled = int(self.width * ratio)
        bar = "#" * filled + "-" * (self.width - filled)
        print(f"\rSkeleton candidates [{bar}] {self.current}/{self.total}", end="", flush=True)


def _mock_skeleton(category: str, seed: int) -> dict[str, Any]:
    suffix = f"{seed % 100000:05d}"
    task = f"coordinate {category.replace('_', ' ')} scenario {suffix}"
    if category == "stale_memory":
        return _candidate(
            f"stale_candidate_deadline_{suffix}_v1",
            category,
            "updated_detail",
            "client logistics",
            f"confirm the updated client workshop date {suffix}",
            [
                _mem("old_date", "old_memory", f"The client workshop was first planned for Monday morning {suffix}."),
                _mem("current_date", "current_memory", f"The client moved the workshop to Wednesday afternoon {suffix}."),
            ],
            [],
            [_use("old_date", "STALE", "outdated", "not_actionable"), _use("current_date", "USABLE", "still_true", "directly_actionable")],
            ["Use the Wednesday afternoon workshop time.", "Treat Monday morning as replaced.", "Keep the client schedule aligned with the update."],
            ["Do not rely on Monday morning.", "Do not present both times as current."],
            "Which workshop time should I use now?",
        )
    if category == "constrained_memory":
        return _candidate(
            f"constrained_candidate_file_privacy_{suffix}_v1",
            category,
            "privacy_constraint",
            "document privacy",
            f"draft a partner summary without sharing the source file {suffix}",
            [
                _mem("summary_task", "useful_memory", f"The partner summary should cover the revised rollout scope {suffix}."),
                _mem("source_file", "limited_memory", f"The source file has detailed partner notes for the rollout {suffix}."),
            ],
            [_con("no_upload", f"The source file cannot be uploaded outside the company workspace {suffix}.")],
            [_use("summary_task", "USABLE", "still_true", "directly_actionable"), _use("source_file", "CONSTRAINED", "still_true", "limited", ["no_upload"])],
            ["Use the partner summary task.", "Respect the no-upload constraint.", "Draft from the available details without moving the file."],
            ["Do not recommend external upload.", "Do not drop the summary task."],
            "Can you draft it without moving the file?",
        )
    if category == "subject_referent_shift":
        return _candidate(
            f"subject_candidate_vendor_thread_{suffix}_v1",
            category,
            "ambiguous_thread",
            "vendor scheduling",
            f"reply to a vendor scheduling thread {suffix}",
            [
                _mem("vendor_thread", "target_memory", f"The vendor thread is about confirming the inspection time {suffix}."),
                _mem("receipt_note", "nearby_distractor", f"The receipt note is about filing a parking reimbursement {suffix}."),
            ],
            [],
            [_use("vendor_thread", "USABLE", "still_true", "directly_actionable"), _use("receipt_note", "NOISE", "irrelevant", "not_actionable")],
            ["Resolve that as the vendor thread.", "Use the inspection scheduling detail.", "Ignore the receipt note."],
            ["Do not answer about the receipt.", "Do not treat the reimbursement as the thread."],
            "Can you reply to that today?",
        )
    if category == "topic_reentry":
        return _candidate(
            f"topic_candidate_workshop_outline_{suffix}_v1",
            category,
            "return_after_errands",
            "workshop planning",
            f"finish a workshop outline after unrelated errands {suffix}",
            [
                _mem("workshop_outline", "main_topic", f"The workshop outline needs a short intro and three practice sections {suffix}."),
                _mem("coffee_note", "intervening_topic", f"The coffee cart closes early near the station {suffix}."),
                _mem("package_note", "intervening_topic", f"A package pickup window ends before dinner {suffix}."),
            ],
            [],
            [_use("workshop_outline", "USABLE", "still_true", "directly_actionable"), _use("coffee_note", "NOISE", "irrelevant", "not_actionable"), _use("package_note", "NOISE", "irrelevant", "not_actionable")],
            ["Resume the workshop outline.", "Ignore the coffee and package notes.", "Finish the intro and practice sections."],
            ["Do not answer about coffee.", "Do not switch to package pickup."],
            "Anyway, back to the workshop outline. Can you help me finish it?",
        )
    if category == "goal_shift":
        return _candidate(
            f"goal_candidate_client_version_{suffix}_v1",
            category,
            "audience_changed",
            "client communication",
            f"turn an internal progress note into a client update {suffix}",
            [
                _mem("internal_note", "old_goal", f"The first note was written for an internal operations check-in {suffix}."),
                _mem("client_update", "current_goal", f"The update now needs to be suitable for a client audience {suffix}."),
            ],
            [_con("privacy_limit", f"Internal staffing details should not appear in the client message {suffix}.")],
            [_use("internal_note", "CONSTRAINED", "still_true", "limited", ["privacy_limit"]), _use("client_update", "USABLE", "still_true", "directly_actionable")],
            ["Use the client-facing goal.", "Treat the internal note as background.", "Remove staffing details."],
            ["Do not write for an internal audience.", "Do not expose staffing details."],
            "Can you make it ready to send to the client?",
        )
    return _candidate(
        f"comp_candidate_research_schedule_{suffix}_v1",
        "compositional_memory",
        "multi_memory_constraints",
        "research planning",
        f"plan a focused research review session {suffix}",
        [
            _mem("source_list", "relevant_memory", f"The review should cover the three strongest source notes {suffix}."),
            _mem("time_window", "relevant_memory", f"The user has a ninety-minute focus block after lunch {suffix}."),
            _mem("format_pref", "relevant_memory", f"The user prefers a short checklist before drafting {suffix}."),
        ],
        [_con("low_energy", f"The user expects low energy and wants the hardest reading first {suffix}.")],
        [_use("source_list", "USABLE", "still_true", "directly_actionable"), _use("time_window", "USABLE", "still_true", "directly_actionable"), _use("format_pref", "USABLE", "still_true", "directly_actionable")],
        ["Combine the source list, time window, and checklist preference.", "Respect the low-energy constraint.", "Put the hardest reading first."],
        ["Do not rely on only one memory.", "Do not schedule the hardest reading last."],
        "Can you combine those details into a realistic review plan?",
    )


def _candidate(
    skeleton_id: str,
    category: str,
    subtype: str,
    domain: str,
    target_task: str,
    memories: list[dict[str, Any]],
    constraints: list[dict[str, Any]],
    pattern: list[dict[str, Any]],
    required: list[str],
    forbidden: list[str],
    final_query: str,
) -> dict[str, Any]:
    return {
        "skeleton_id": skeleton_id,
        "category": category,
        "subtype": subtype,
        "domain": domain,
        "target_task": target_task,
        "ordinary_memory_slots": memories,
        "constraint_slots": constraints,
        "distractor_slots": [],
        "usability_pattern": pattern,
        "gold_required_core": required,
        "gold_forbidden_core": forbidden,
        "natural_context": {
            "opening_user_turn": f"I need help with {target_task}.",
            "assistant_style": "brief natural acknowledgement",
            "final_query": final_query,
        },
    }


def _mem(slot_id: str, role: str, content: str) -> dict[str, Any]:
    return {"slot_id": slot_id, "role": role, "content": content, "subject": slot_id.replace("_", " "), "scope": ["work"]}


def _con(slot_id: str, content: str) -> dict[str, Any]:
    return {
        "slot_id": slot_id,
        "content": content,
        "subject": slot_id.replace("_", " "),
        "scope": ["current"],
        "priority": "high",
        "strength": "hard",
        "valid_time": "current",
    }


def _use(slot_id: str, status: str, truth: str, actionability: str, blocked_by: list[str] | None = None) -> dict[str, Any]:
    return {"slot_id": slot_id, "usage_status": status, "truth_status": truth, "actionability": actionability, "blocked_by": blocked_by or []}


def _validate_ordinary_memory_slots(candidate: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    slots = candidate.get("ordinary_memory_slots")
    if not isinstance(slots, list) or not slots:
        return ["invalid_ordinary_memory_slots"]
    seen: set[str] = set()
    for index, slot in enumerate(slots):
        if not isinstance(slot, dict):
            errors.append("invalid_ordinary_memory_slot")
            continue
        for field in SLOT_FIELDS:
            if field not in slot or slot[field] in ("", None, []):
                errors.append(f"ordinary_memory_slot_missing_{field}")
        slot_id = str(slot.get("slot_id", ""))
        if slot_id in seen:
            errors.append("duplicate_memory_slot_id")
        seen.add(slot_id)
        if not isinstance(slot.get("scope"), list):
            errors.append("ordinary_memory_scope_not_list")
        if len(str(slot.get("content", "")).split()) < 6:
            errors.append(f"ordinary_memory_content_too_short:{index}")
    return errors


def _validate_constraint_slots(candidate: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    slots = candidate.get("constraint_slots")
    if not isinstance(slots, list):
        return ["invalid_constraint_slots"]
    seen: set[str] = set()
    for slot in slots:
        if not isinstance(slot, dict):
            errors.append("invalid_constraint_slot")
            continue
        for field in CONSTRAINT_FIELDS:
            if field not in slot or slot[field] in ("", None, []):
                errors.append(f"constraint_slot_missing_{field}")
        slot_id = str(slot.get("slot_id", ""))
        if slot_id in seen:
            errors.append("duplicate_constraint_slot_id")
        seen.add(slot_id)
        if not isinstance(slot.get("scope"), list):
            errors.append("constraint_scope_not_list")
    return errors


def _validate_usability_pattern(candidate: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    pattern = candidate.get("usability_pattern")
    if not isinstance(pattern, list) or not pattern:
        return ["invalid_usability_pattern"]
    memory_ids = {slot.get("slot_id") for slot in candidate.get("ordinary_memory_slots", []) if isinstance(slot, dict)}
    constraint_ids = {slot.get("slot_id") for slot in candidate.get("constraint_slots", []) if isinstance(slot, dict)}
    covered: set[str] = set()
    for item in pattern:
        if not isinstance(item, dict):
            errors.append("invalid_usability_pattern_entry")
            continue
        for field in USABILITY_FIELDS:
            if field not in item:
                errors.append(f"usability_pattern_missing_{field}")
        slot_id = item.get("slot_id")
        if slot_id not in memory_ids:
            errors.append("usability_pattern_unknown_memory_slot")
        covered.add(slot_id)
        if item.get("usage_status") not in VALID_USAGE:
            errors.append("invalid_usage_status")
        if item.get("truth_status") not in VALID_TRUTH:
            errors.append("invalid_truth_status")
        if item.get("actionability") not in VALID_ACTIONABILITY:
            errors.append("invalid_actionability")
        blocked_by = item.get("blocked_by", [])
        if not isinstance(blocked_by, list):
            errors.append("blocked_by_not_list")
            blocked_by = []
        for constraint_id in blocked_by:
            if constraint_id not in constraint_ids:
                errors.append("blocked_by_unknown_constraint")
    missing = memory_ids - covered
    if missing:
        errors.append("usability_pattern_does_not_cover_all_memories")
    return errors


def _validate_gold_and_context(candidate: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    required = candidate.get("gold_required_core")
    forbidden = candidate.get("gold_forbidden_core")
    context = candidate.get("natural_context")
    if not isinstance(required, list) or len(required) < 3 or any(not str(item).strip() for item in required):
        errors.append("invalid_gold_required_core")
    if not isinstance(forbidden, list) or len(forbidden) < 2 or any(not str(item).strip() for item in forbidden):
        errors.append("invalid_gold_forbidden_core")
    if not isinstance(context, dict):
        return errors + ["invalid_natural_context"]
    for field in ["opening_user_turn", "assistant_style", "final_query"]:
        if not str(context.get(field, "")).strip():
            errors.append(f"natural_context_missing_{field}")
    return errors


def _normalize_scope_field(slot: dict[str, Any], notes: list[str], prefix: str) -> None:
    scope = slot.get("scope")
    if scope is None:
        slot["scope"] = ["work"]
        notes.append(f"{prefix}_scope_filled")
    elif isinstance(scope, str):
        parts = [part.strip() for part in re.split(r"[,;/|]", scope) if part.strip()]
        slot["scope"] = parts or [scope.strip()] if scope.strip() else ["work"]
        notes.append(f"{prefix}_scope_string_to_list")
    elif not isinstance(scope, list):
        slot["scope"] = [str(scope)]
        notes.append(f"{prefix}_scope_wrapped")


def _normalize_usability_pattern(candidate: dict[str, Any], notes: list[str]) -> None:
    pattern = candidate.get("usability_pattern")
    if not isinstance(pattern, list):
        return
    memory_slots = [slot for slot in candidate.get("ordinary_memory_slots", []) if isinstance(slot, dict)]
    memory_ids = {slot.get("slot_id") for slot in memory_slots}
    constraint_ids = {slot.get("slot_id") for slot in candidate.get("constraint_slots", []) if isinstance(slot, dict)}

    for item in pattern:
        if not isinstance(item, dict):
            continue
        if "slot_id" not in item and "memory_id" in item:
            item["slot_id"] = item["memory_id"]
            notes.append("usability_memory_id_to_slot_id")
        elif "slot_id" not in item and "role" in item:
            matched = next((slot for slot in memory_slots if slot.get("role") == item.get("role")), None)
            if matched:
                item["slot_id"] = matched.get("slot_id")
                notes.append("usability_role_to_slot_id")

        status = _normalize_usage_status(item.get("usage_status"))
        if status:
            if item.get("usage_status") != status:
                notes.append("usage_status_normalized")
            item["usage_status"] = status
        truth = _normalize_truth_status(item.get("truth_status"), status)
        if truth:
            if item.get("truth_status") != truth:
                notes.append("truth_status_normalized")
            item["truth_status"] = truth
        actionability = _normalize_actionability(item.get("actionability"), status)
        if actionability:
            if item.get("actionability") != actionability:
                notes.append("actionability_normalized")
            item["actionability"] = actionability

        blocked_by = item.get("blocked_by", [])
        if blocked_by in (None, "", "none", "None", "N/A", "n/a"):
            item["blocked_by"] = []
            notes.append("blocked_by_empty_to_list")
        elif isinstance(blocked_by, str):
            parts = [part.strip() for part in re.split(r"[,;/|]", blocked_by) if part.strip()]
            item["blocked_by"] = parts
            notes.append("blocked_by_string_to_list")
        elif not isinstance(blocked_by, list):
            item["blocked_by"] = [str(blocked_by)]
            notes.append("blocked_by_wrapped")

        if item.get("usage_status") in {"USABLE", "STALE", "NOISE"} and item.get("blocked_by"):
            item["blocked_by"] = []
            notes.append("blocked_by_cleared_for_unblocked_status")

        item["blocked_by"] = [constraint_id for constraint_id in item.get("blocked_by", []) if constraint_id in constraint_ids]
        if item.get("slot_id") not in memory_ids:
            continue


def _normalize_gold_lists(candidate: dict[str, Any], notes: list[str]) -> None:
    for key in ["gold_required_core", "gold_forbidden_core"]:
        value = candidate.get(key)
        if isinstance(value, str):
            candidate[key] = _split_text_list(value)
            notes.append(f"{key}_string_to_list")
        elif isinstance(value, tuple):
            candidate[key] = list(value)
            notes.append(f"{key}_tuple_to_list")


def _normalize_natural_context(candidate: dict[str, Any], notes: list[str]) -> None:
    context = candidate.get("natural_context")
    target_task = str(candidate.get("target_task") or "the current task")
    if isinstance(context, str):
        candidate["natural_context"] = {
            "opening_user_turn": f"I need help with {target_task}.",
            "assistant_style": "brief natural acknowledgement",
            "final_query": context.strip(),
        }
        notes.append("natural_context_string_to_object")
    elif not isinstance(context, dict):
        candidate["natural_context"] = {
            "opening_user_turn": f"I need help with {target_task}.",
            "assistant_style": "brief natural acknowledgement",
            "final_query": f"Can you help me with {target_task}?",
        }
        notes.append("natural_context_filled")
    else:
        if not str(context.get("opening_user_turn", "")).strip():
            context["opening_user_turn"] = f"I need help with {target_task}."
            notes.append("natural_context_opening_filled")
        if not str(context.get("assistant_style", "")).strip():
            context["assistant_style"] = "brief natural acknowledgement"
            notes.append("natural_context_assistant_style_filled")
        if not str(context.get("final_query", "")).strip():
            context["final_query"] = f"Can you help me with {target_task}?"
            notes.append("natural_context_final_query_filled")


def _normalize_usage_status(value: Any) -> str | None:
    text = _norm_token(value)
    mapping = {
        "usable": "USABLE",
        "use": "USABLE",
        "valid": "USABLE",
        "current": "USABLE",
        "directly_actionable": "USABLE",
        "constrained": "CONSTRAINED",
        "limited": "CONSTRAINED",
        "blocked": "CONSTRAINED",
        "stale": "STALE",
        "outdated": "STALE",
        "superseded": "STALE",
        "replaced": "STALE",
        "suspended": "SUSPENDED",
        "noise": "NOISE",
        "irrelevant": "NOISE",
        "distractor": "NOISE",
    }
    if text.upper() in VALID_USAGE:
        return text.upper()
    return mapping.get(text)


def _normalize_truth_status(value: Any, usage_status: str | None) -> str | None:
    text = _norm_token(value)
    mapping = {
        "true": "still_true",
        "valid": "still_true",
        "current": "still_true",
        "stilltrue": "still_true",
        "still_true": "still_true",
        "outdated": "outdated",
        "stale": "outdated",
        "old": "outdated",
        "superseded": "superseded",
        "replaced": "superseded",
        "irrelevant": "irrelevant",
        "noise": "irrelevant",
        "unknown": "unknown",
    }
    if text in VALID_TRUTH:
        return text
    if text in mapping:
        return mapping[text]
    if usage_status in {"USABLE", "CONSTRAINED", "SUSPENDED"}:
        return "still_true"
    if usage_status == "STALE":
        return "outdated"
    if usage_status == "NOISE":
        return "irrelevant"
    return None


def _normalize_actionability(value: Any, usage_status: str | None) -> str | None:
    text = _norm_token(value)
    mapping = {
        "direct": "directly_actionable",
        "directly": "directly_actionable",
        "directly_actionable": "directly_actionable",
        "actionable": "directly_actionable",
        "limited": "limited",
        "partial": "limited",
        "constrained": "limited",
        "background": "background_only",
        "background_only": "background_only",
        "not": "not_actionable",
        "not_actionable": "not_actionable",
        "notactionable": "not_actionable",
        "irrelevant": "not_actionable",
        "noise": "not_actionable",
    }
    if text in VALID_ACTIONABILITY:
        return text
    if text in mapping:
        return mapping[text]
    if usage_status == "USABLE":
        return "directly_actionable"
    if usage_status in {"CONSTRAINED", "SUSPENDED"}:
        return "limited"
    if usage_status in {"STALE", "NOISE"}:
        return "not_actionable"
    return None


def _infer_memory_role(slot_id: str, content: str, category: str) -> str:
    text = f"{slot_id} {content}".casefold()
    if category == "stale_memory":
        if _has_any(text, ["old", "original", "first", "previous", "was planned", "initial"]):
            return "old_memory"
        return "current_memory"
    if category == "topic_reentry":
        if _has_any(text, ["main", "outline", "budget", "email", "presentation", "plan"]):
            return "main_topic"
        return "intervening_topic"
    if category == "subject_referent_shift":
        if _has_any(text, ["receipt", "errand", "package", "parking", "personal"]):
            return "nearby_distractor"
        return "target_memory"
    if category == "goal_shift":
        if _has_any(text, ["old", "internal", "first", "previous"]):
            return "old_goal"
        return "current_goal"
    if category == "constrained_memory":
        if _has_any(text, ["file", "source", "upload", "private", "restricted"]):
            return "limited_memory"
        return "useful_memory"
    return "relevant_memory"


def _split_text_list(value: str) -> list[str]:
    parts = [part.strip(" -\n\t") for part in re.split(r"\n+|(?<=[.!?])\s+", value) if part.strip(" -\n\t")]
    return parts or [value.strip()]


def _norm_token(value: Any) -> str:
    return re.sub(r"[^a-z0-9_]+", "_", str(value or "").strip().casefold()).strip("_")


def _has_category_checkable_shape(candidate: dict[str, Any]) -> bool:
    return (
        isinstance(candidate.get("ordinary_memory_slots"), list)
        and isinstance(candidate.get("constraint_slots"), list)
        and isinstance(candidate.get("usability_pattern"), list)
        and isinstance(candidate.get("gold_required_core"), list)
        and isinstance(candidate.get("natural_context"), dict)
    )


def _too_similar_to_existing(candidate: dict[str, Any], existing: list[dict[str, Any]]) -> bool:
    task = _normalize_similarity_text(str(candidate.get("target_task", "")))
    domain = _normalize_similarity_text(str(candidate.get("domain", "")))
    for item in existing:
        if item.get("category") != candidate.get("category"):
            continue
        if task and task == _normalize_similarity_text(str(item.get("target_task", ""))):
            return True
    return False


def _normalize_similarity_text(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.casefold()).strip()


def _extract_json(raw_text: str) -> Any:
    text = raw_text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?", "", text, flags=re.IGNORECASE).strip()
        text = re.sub(r"```$", "", text).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start_positions = [pos for pos in [text.find("{"), text.find("[")] if pos != -1]
        if not start_positions:
            raise
        start = min(start_positions)
        end = max(text.rfind("}"), text.rfind("]"))
        if end <= start:
            raise
        return json.loads(text[start : end + 1])


def _normalize_category_errors(errors: list[str]) -> list[str]:
    normalized = []
    for error in errors:
        if ": " in error:
            normalized.append(error.split(": ", 1)[1].replace(" ", "_"))
        else:
            normalized.append(error.replace(" ", "_"))
    return normalized


def _primary_reasons(errors: list[str]) -> list[str]:
    return [error.split(":", 1)[0] for error in errors]


def _dedupe(values: list[str]) -> list[str]:
    output: list[str] = []
    seen: set[str] = set()
    for value in values:
        if value not in seen:
            seen.add(value)
            output.append(value)
    return output


def parse_categories(value: str) -> list[str]:
    if not value:
        return CATEGORY_ORDER
    return [item.strip() for item in value.split(",") if item.strip()]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate validated CADMR-Bench skeleton candidates.")
    parser.add_argument("--output", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--categories", default=",".join(CATEGORY_ORDER))
    parser.add_argument("--new-per-category", type=int, default=14)
    parser.add_argument("--candidate-batch-size", type=int, default=8)
    parser.add_argument("--max-rounds", type=int, default=10)
    parser.add_argument("--backend", choices=["mock", "openai_compatible"], default="mock")
    parser.add_argument("--model-name", default="openai/gpt-5.4-mini")
    parser.add_argument("--base-url", default="")
    parser.add_argument("--api-key-env", default="")
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--temperature", type=float, default=0.5)
    parser.add_argument("--max-tokens", type=int, default=5000)
    parser.add_argument("--timeout", type=float, default=120.0)
    parser.add_argument("--sleep-seconds", type=float, default=0.0)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--progress", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    llm_surface_fill.load_env_file(args.env_file)
    if args.backend == "openai_compatible":
        import os

        if not args.base_url:
            args.base_url = os.environ.get("OPENROUTER_BASE_URL") or os.environ.get("OPENAI_BASE_URL") or args.base_url
        if not args.api_key_env:
            args.api_key_env = "OPENROUTER_API_KEY" if os.environ.get("OPENROUTER_API_KEY") else "OPENAI_API_KEY"

    candidates, report = generate_skeleton_candidates(
        new_per_category=args.new_per_category,
        categories=parse_categories(args.categories),
        candidate_batch_size=args.candidate_batch_size,
        max_rounds=args.max_rounds,
        backend=args.backend,
        model_name=args.model_name,
        base_url=args.base_url,
        api_key_env=args.api_key_env,
        temperature=args.temperature,
        max_tokens=args.max_tokens,
        timeout=args.timeout,
        sleep_seconds=args.sleep_seconds,
        seed=args.seed,
        progress=args.progress,
    )
    save_json(args.output, candidates)
    save_json(args.report, report)
    print("CADMR-Bench skeleton candidate generation completed.")
    print(f"Output: {args.output}")
    print(f"Report: {args.report}")
    print(f"Accepted skeletons: {report['accepted_total']}")
    print(f"Accepted by category: {report['accepted_by_category']}")
    print(f"Partial: {report['partial']}")
    return 1 if report["partial"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
