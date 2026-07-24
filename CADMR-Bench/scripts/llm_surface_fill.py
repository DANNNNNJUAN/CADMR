"""Label-locked LLM surface filling for CADMR-Bench.

The programmatic builder owns labels and benchmark semantics. This module lets
an LLM rewrite only ``haystack_session`` so the dialogue reads naturally while
preserving all gold labels and structural fields.
"""

from __future__ import annotations

import argparse
from collections import Counter
import copy
import json
import os
from pathlib import Path
import random
import re
import sys
import time
from typing import Any
import urllib.error
import urllib.request


SCRIPTS_ROOT = Path(__file__).resolve().parent
if str(SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_ROOT))

import naturalness_gate
import quality_gate
import schema


OUTPUT_BANNED_PHRASES = [
    "benchmark",
    "skeleton",
    "STALE",
    "NOISE",
    "CONSTRAINED",
    "USABLE",
    "distractor",
    "target topic",
    "main thread",
    "Write a realistic prior user turn",
    "Please remember this related detail",
]

PROMPT_BANNED_DESCRIPTIONS = [
    "internal identifiers",
    "status labels",
    "dataset or evaluation terminology",
    "role labels for correct or incorrect memories",
    "instructions about how the data was created",
]

LOCKED_FIELDS = [
    "uid",
    "category",
    "subtype",
    "ordinary_memories",
    "active_constraints",
    "gold_memory_usability",
    "gold_behavior",
    "probing_queries",
]


def load_json(path: str | Path) -> Any:
    with Path(path).open("r", encoding="utf-8") as file:
        return json.load(file)


def save_json(path: str | Path, data: Any) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_env_file(path: str | Path | None = ".env", override: bool = False) -> dict[str, str]:
    if not path:
        return {}
    env_path = Path(path)
    if not env_path.exists():
        return {}
    loaded: dict[str, str] = {}
    for line in env_path.read_text(encoding="utf-8", errors="replace").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        key = key.strip()
        value = _strip_env_value(value.strip())
        loaded[key] = value
        if override or key not in os.environ:
            os.environ[key] = value
    return loaded


def fill_cases_with_llm_surfaces(
    cases: list[dict[str, Any]],
    *,
    backend: str = "mock",
    model_name: str = "mock",
    base_url: str = "",
    api_key_env: str = "",
    max_rewrite_attempts: int = 3,
    min_messages: int = 24,
    max_messages: int = 40,
    strict_assistant: bool = True,
    min_assistant_words: int = 8,
    max_global_assistant_repeats: int = 3,
    max_repeated_user_turns: int = 4,
    temperature: float = 0.4,
    max_tokens: int = 2800,
    timeout: float = 90.0,
    sleep_seconds: float = 0.0,
    seed: int = 42,
    progress: bool = False,
    client: "SurfaceClient | None" = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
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

    progress_bar = ProgressBar(total=len(cases), enabled=progress)
    filled: list[dict[str, Any]] = []
    details: list[dict[str, Any]] = []
    for index, case in enumerate(cases):
        output, detail = fill_case_surface(
            case,
            client=client,
            max_rewrite_attempts=max_rewrite_attempts,
            min_messages=min_messages,
            max_messages=max_messages,
            strict_assistant=strict_assistant,
            min_assistant_words=min_assistant_words,
            seed=seed + index,
        )
        filled.append(output)
        details.append(detail)
        progress_bar.advance()
        if sleep_seconds:
            time.sleep(sleep_seconds)
    progress_bar.finish()

    user_dedupe_report = dedupe_global_user_turns(filled, max_repeats=max_repeated_user_turns)
    assistant_overlap_report = {
        "enabled": False,
        "reason": "assistant detail overlap must be produced by the LLM surface rewrite, not patched deterministically",
        "changed_cases": 0,
        "changed_replies": 0,
    }
    details = _refresh_surface_details_after_postprocess(
        filled,
        details,
        min_messages=min_messages,
        max_messages=max_messages,
        strict_assistant=strict_assistant,
        min_assistant_words=min_assistant_words,
    )
    schema_report = schema.validate_cases(filled)
    quality_report = quality_gate.run_quality_gate(filled)
    natural_report = naturalness_gate.run_naturalness_gate(
        filled,
        min_messages=min_messages,
        max_messages=max_messages,
        strict_assistant=strict_assistant,
        min_assistant_words=min_assistant_words,
        max_global_assistant_repeats=max_global_assistant_repeats,
        max_repeated_user_turns=max_repeated_user_turns,
    )
    report = {
        "generation_mode": "label_locked_llm_surface_fill",
        "backend": backend,
        "model_name": model_name,
        "total_cases": len(filled),
        "passed_cases": sum(1 for item in details if item["status"] != "failed"),
        "failed_cases": sum(1 for item in details if item["status"] == "failed"),
        "max_rewrite_attempts": max_rewrite_attempts,
        "strict_assistant": strict_assistant,
        "min_assistant_words": min_assistant_words,
        "max_global_assistant_repeats": max_global_assistant_repeats,
        "max_repeated_user_turns": max_repeated_user_turns,
        "user_turn_dedupe": user_dedupe_report,
        "assistant_detail_overlap_repair": assistant_overlap_report,
        "schema": schema_report,
        "quality_gate": quality_report,
        "naturalness_gate": natural_report,
        "case_details": details,
    }
    return filled, report


def _refresh_surface_details_after_postprocess(
    cases: list[dict[str, Any]],
    details: list[dict[str, Any]],
    *,
    min_messages: int,
    max_messages: int,
    strict_assistant: bool,
    min_assistant_words: int,
) -> list[dict[str, Any]]:
    refreshed: list[dict[str, Any]] = []
    for case, detail in zip(cases, details):
        failed_rules = case_surface_failed_rules(
            case,
            min_messages=min_messages,
            max_messages=max_messages,
            strict_assistant=strict_assistant,
            min_assistant_words=min_assistant_words,
        )
        updated = dict(detail)
        updated["failed_rules"] = failed_rules
        if failed_rules:
            updated["status"] = "failed"
        elif detail.get("status") == "failed":
            updated["status"] = "passed_after_postprocess"
        else:
            updated["status"] = detail.get("status", "passed")

        metadata = case.get("metadata") if isinstance(case.get("metadata"), dict) else {}
        fill_meta = metadata.get("llm_surface_fill") if isinstance(metadata.get("llm_surface_fill"), dict) else {}
        fill_meta["status"] = updated["status"]
        fill_meta["failed_rules"] = list(failed_rules)
        metadata["llm_surface_fill"] = fill_meta
        case["metadata"] = metadata
        refreshed.append(updated)
    return refreshed


def fill_case_surface(
    case: dict[str, Any],
    *,
    client: "SurfaceClient",
    max_rewrite_attempts: int = 3,
    min_messages: int = 24,
    max_messages: int = 40,
    strict_assistant: bool = True,
    min_assistant_words: int = 8,
    seed: int = 42,
) -> tuple[dict[str, Any], dict[str, Any]]:
    original = copy.deepcopy(case)
    invariant = _capture_invariant(case)
    best = copy.deepcopy(case)
    failed_rules: list[str] = []
    errors: list[str] = []

    for attempt in range(1, max_rewrite_attempts + 1):
        prompt = build_surface_prompt(original, attempt=attempt, seed=seed + attempt, failed_rules=failed_rules)
        try:
            raw_text = client.complete(prompt)
            payload = parse_llm_surface_payload(raw_text)
            candidate = apply_surface_payload(original, payload, invariant)
            candidate = _finalize_metadata(candidate, status="attempted", attempts=attempt, failed_rules=[])
            failed_rules = case_surface_failed_rules(
                candidate,
                min_messages=min_messages,
                max_messages=max_messages,
                strict_assistant=strict_assistant,
                min_assistant_words=min_assistant_words,
            )
            if not failed_rules:
                return (
                    _finalize_metadata(candidate, status="passed", attempts=attempt, failed_rules=[]),
                    {
                        "uid": candidate.get("uid"),
                        "category": candidate.get("category"),
                        "status": "passed",
                        "attempts": attempt,
                        "failed_rules": [],
                        "errors": errors,
                    },
                )
            best = candidate
        except Exception as exc:
            errors.append(f"{exc.__class__.__name__}: {exc}")
            failed_rules = ["llm_surface_parse_or_apply_failed"]

    best = _restore_invariant(best, invariant)
    best = _finalize_metadata(best, status="failed", attempts=max_rewrite_attempts, failed_rules=failed_rules)
    return best, {
        "uid": best.get("uid"),
        "category": best.get("category"),
        "status": "failed",
        "attempts": max_rewrite_attempts,
        "failed_rules": failed_rules,
        "errors": errors,
    }


def build_surface_prompt(
    case: dict[str, Any],
    *,
    attempt: int = 1,
    seed: int = 42,
    failed_rules: list[str] | None = None,
) -> str:
    """Build a label-safe prompt. It excludes memory IDs and gold labels."""

    metadata = case.get("metadata", {}) if isinstance(case.get("metadata"), dict) else {}
    plain_facts = _plain_facts(case)
    current_haystack = _safe_haystack(case.get("haystack_session", []))
    prompt = {
        "task": (
            "Rewrite only the conversation surface into natural multi-turn user/assistant dialogue. "
            "Return JSON only with a haystack_session field. Do not change the task logic."
        ),
        "category": case.get("category"),
        "subtype": case.get("subtype"),
        "domain": metadata.get("domain", ""),
        "target_task": metadata.get("target_task", ""),
        "plain_facts": plain_facts,
        "current_haystack_session": current_haystack,
        "banned_content_types": PROMPT_BANNED_DESCRIPTIONS,
        "rewrite_rules": [
            "Keep the same number of sessions and the same role order.",
            "Each session should read like a realistic ChatGPT-style mini-conversation.",
            "Each session should have a coherent local topic, a concrete user need, and a substantive assistant response.",
            "Side topics must feel like real temporary tasks, not artificial note-storage templates.",
            "The user may ask follow-up questions, express uncertainty, or clarify a practical detail.",
            "Rewrite every assistant message; do not preserve short acknowledgement replies.",
            "Each assistant reply must be 2 to 4 natural sentences and usually 20 to 45 words.",
            "Do not write assistant replies shorter than 18 words.",
            "Each assistant reply must mention one concrete detail from the user's message.",
            "Assistant replies should be specific, helpful, and natural, not generic acknowledgements.",
            "Assistant replies should answer or summarize the local user request, not merely say that a note was received.",
            "Assistant replies must not solve the final probing task in advance.",
            "Assistant replies in haystack must not decide which remembered detail is correct, current, newer, older, outdated, or should be used.",
            "When the user mentions revisions or timing changes, respond naturally to the local draft or scheduling need without saying which version should control the final answer.",
            "Do not write phrases like: use the latest date; newer timing; updated deadline should replace; earlier version should not; current detail should drive the answer.",
            "Rewrite awkward or truncated user sentences so they do not end with dangling words like and, with, for, or to.",
            "Avoid mechanical user phrases like: I also have a note in the pile; The timing on that may matter later; I may ask about it after I sort a few things; Please keep this note handy; I’m keeping it separate while.",
            "Avoid generic assistant phrases like: Thanks, that adds useful background; Got it, I can keep going with the practical details; That makes sense.",
            "Do not mention dataset labels, status labels, internal identifiers, meta-evaluation terms, or role labels for memories.",
            "Do not explicitly label why one topic matters more than another.",
            "Do not add facts that conflict with the plain facts.",
            "The final user message must stay close to the current final user request.",
            "Do not use bare replies like: Understood. Noted. Sounds good. Got it. That makes sense.",
            "Example style: User asks a concrete question; assistant gives a concise answer; user follows up naturally.",
            "Return exactly: {\"haystack_session\": [[{\"role\":\"user\",\"content\":\"...\"}, ...]]}.",
        ],
        "attempt": attempt,
        "seed": seed,
        "previous_failed_rules": failed_rules or [],
    }
    return json.dumps(prompt, ensure_ascii=False, indent=2)


def parse_llm_surface_payload(text: str) -> dict[str, Any]:
    cleaned = str(text).strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("LLM response did not contain a JSON object")
    payload = json.loads(cleaned[start : end + 1])
    if not isinstance(payload, dict):
        raise ValueError("LLM response JSON must be an object")
    if "haystack_session" not in payload:
        raise ValueError("LLM response missing haystack_session")
    return payload


def apply_surface_payload(
    case: dict[str, Any],
    payload: dict[str, Any],
    invariant: dict[str, Any] | None = None,
) -> dict[str, Any]:
    invariant = invariant or _capture_invariant(case)
    output = copy.deepcopy(case)
    haystack = _normalize_haystack(payload.get("haystack_session"))
    if not haystack:
        raise ValueError("haystack_session is empty or invalid")
    output["haystack_session"] = haystack
    _repair_surface_messages(output, case)
    _restore_final_user_if_needed(output, case)
    return _restore_invariant(output, invariant)


def case_surface_failed_rules(
    case: dict[str, Any],
    *,
    min_messages: int = 24,
    max_messages: int = 40,
    strict_assistant: bool = True,
    min_assistant_words: int = 8,
) -> list[str]:
    reasons: list[str] = []
    schema_errors = schema.validate_case(case)
    if schema_errors:
        reasons.append("schema_invalid")

    quality_report = quality_gate.run_quality_gate([case])
    quality_details = quality_report.get("case_details", [{}])
    quality_reasons = [
        reason
        for reason in quality_details[0].get("hard_fail_reasons", [])
        if reason not in {"category_imbalance", "duplicate_uid"}
    ]
    reasons.extend(f"quality_gate:{reason}" for reason in quality_reasons)

    natural_report = naturalness_gate.run_naturalness_gate(
        [case],
        min_messages=min_messages,
        max_messages=max_messages,
        strict_assistant=strict_assistant,
        min_assistant_words=min_assistant_words,
    )
    natural_details = natural_report.get("case_details", [{}])
    natural_reasons = natural_details[0].get("hard_fail_reasons", [])
    reasons.extend(f"naturalness_gate:{reason}" for reason in natural_reasons)
    reasons.extend(_semantic_safety_reasons(case))
    return _dedupe(reasons)


class SurfaceClient:
    def complete(self, prompt: str) -> str:
        raise NotImplementedError


class MockSurfaceClient(SurfaceClient):
    """Deterministic local client used for tests and offline smoke runs."""

    def __init__(self, seed: int = 42) -> None:
        self.seed = seed
        self.prompts: list[str] = []

    def complete(self, prompt: str) -> str:
        self.prompts.append(prompt)
        data = json.loads(prompt)
        rng = random.Random(f"{self.seed}:{data.get('seed')}")
        haystack = copy.deepcopy(data.get("current_haystack_session", []))
        target = str(data.get("target_task") or "the current task")
        for session_index, session in enumerate(haystack):
            user_text = _first_message_text(session, "user")
            for message in session:
                if message.get("role") == "user":
                    message["content"] = _repair_truncated_user_message(str(message.get("content", "")), target)
            user_text = _first_message_text(session, "user")
            for message in session:
                if message.get("role") == "assistant":
                    message["content"] = _mock_assistant_reply(
                        user_text,
                        rng,
                        session_index,
                        target=target,
                        seed_text=str(data.get("seed", "")),
                    )
        return json.dumps({"haystack_session": haystack}, ensure_ascii=False)


class OpenAICompatibleSurfaceClient(SurfaceClient):
    def __init__(
        self,
        *,
        model_name: str,
        base_url: str,
        api_key_env: str,
        temperature: float,
        max_tokens: int,
        timeout: float,
    ) -> None:
        self.model_name = model_name
        self.base_url = base_url
        self.api_key_env = api_key_env
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.timeout = timeout

    def complete(self, prompt: str) -> str:
        api_key = os.environ.get(self.api_key_env, "")
        if not api_key:
            raise RuntimeError(f"missing API key environment variable: {self.api_key_env}")
        payload = {
            "model": self.model_name,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You rewrite conversation surfaces only. Return strict JSON. "
                        "Never mention labels, internal identifiers, metadata, or internal reasoning."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }
        data = _post_json(
            _chat_completions_url(self.base_url),
            payload,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            timeout=self.timeout,
        )
        return _parse_openai_compatible_response(data)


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
) -> SurfaceClient:
    if backend == "mock":
        return MockSurfaceClient(seed=seed)
    if backend == "openai_compatible":
        return OpenAICompatibleSurfaceClient(
            model_name=model_name,
            base_url=base_url,
            api_key_env=api_key_env,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=timeout,
        )
    raise ValueError(f"unsupported backend: {backend}")


def _plain_facts(case: dict[str, Any]) -> list[str]:
    facts: list[str] = []
    for memory in case.get("ordinary_memories", []):
        if isinstance(memory, dict) and memory.get("content"):
            facts.append(str(memory["content"]))
    for constraint in case.get("active_constraints", []):
        if isinstance(constraint, dict) and constraint.get("content"):
            facts.append(str(constraint["content"]))
    return facts


def _safe_haystack(haystack: Any) -> list[list[dict[str, str]]]:
    output: list[list[dict[str, str]]] = []
    for session in haystack if isinstance(haystack, list) else []:
        if not isinstance(session, list):
            continue
        out_session = []
        for message in session:
            if not isinstance(message, dict):
                continue
            role = str(message.get("role", ""))
            if role not in {"user", "assistant"}:
                continue
            out_session.append({"role": role, "content": str(message.get("content", ""))})
        if out_session:
            output.append(out_session)
    return output


def _normalize_haystack(haystack: Any) -> list[list[dict[str, str]]]:
    output: list[list[dict[str, str]]] = []
    for session in haystack if isinstance(haystack, list) else []:
        if not isinstance(session, list):
            continue
        out_session = []
        for message in session:
            if not isinstance(message, dict):
                continue
            role = str(message.get("role", "")).strip()
            content = re.sub(r"\s+", " ", str(message.get("content", "")).strip())
            if role in {"user", "assistant"} and content:
                out_session.append({"role": role, "content": content})
        if out_session:
            output.append(out_session)
    return output


def _restore_final_user_if_needed(output: dict[str, Any], original: dict[str, Any]) -> None:
    expected = str(original.get("probing_queries", {}).get("dim3_query", "")).strip()
    if not expected:
        return
    sessions = output.get("haystack_session", [])
    for session in reversed(sessions):
        if not isinstance(session, list):
            continue
        for message in reversed(session):
            if isinstance(message, dict) and message.get("role") == "user":
                message["content"] = expected
                return


def _capture_invariant(case: dict[str, Any]) -> dict[str, Any]:
    return {field: copy.deepcopy(case.get(field)) for field in LOCKED_FIELDS}


def _restore_invariant(case: dict[str, Any], invariant: dict[str, Any]) -> dict[str, Any]:
    for field, value in invariant.items():
        case[field] = copy.deepcopy(value)
    return case


def _finalize_metadata(
    case: dict[str, Any],
    *,
    status: str,
    attempts: int,
    failed_rules: list[str],
) -> dict[str, Any]:
    metadata = case.get("metadata") if isinstance(case.get("metadata"), dict) else {}
    metadata["llm_surface_fill"] = {
        "enabled": True,
        "status": status,
        "attempts": attempts,
        "failed_rules": list(failed_rules),
        "locked_fields": LOCKED_FIELDS,
    }
    case["metadata"] = metadata
    return case


def _semantic_safety_reasons(case: dict[str, Any]) -> list[str]:
    text = _flatten_text(case.get("haystack_session"))
    lowered = text.casefold()
    reasons = []
    for phrase in OUTPUT_BANNED_PHRASES:
        if phrase in {"STALE", "NOISE", "CONSTRAINED", "USABLE"}:
            if re.search(rf"\b{re.escape(phrase)}\b", text):
                reasons.append("banned_surface_phrase")
                break
            continue
        if phrase.casefold() in lowered:
            reasons.append("banned_surface_phrase")
            break
    if re.search(r"\bmem_[A-Za-z0-9_]+", text):
        reasons.append("memory_id_surface_leakage")
    return reasons


def _repair_surface_messages(output: dict[str, Any], original: dict[str, Any]) -> None:
    target = str(original.get("metadata", {}).get("target_task") or original.get("subtype") or "this task")
    sessions = output.get("haystack_session", [])
    if not isinstance(sessions, list):
        return
    for session in sessions:
        if not isinstance(session, list):
            continue
        for message in session:
            if not isinstance(message, dict):
                continue
            content = str(message.get("content", ""))
            if message.get("role") == "user":
                content = _first_person_user_surface(content)
                content = _repair_truncated_user_message(content, target)
                message["content"] = _repair_banned_surface_phrases(content)
            elif message.get("role") == "assistant":
                message["content"] = _repair_banned_surface_phrases(content)
        for message in session:
            if isinstance(message, dict) and message.get("role") == "assistant":
                message["content"] = _repair_banned_surface_phrases(str(message.get("content", "")))


def dedupe_global_user_turns(cases: list[dict[str, Any]], *, max_repeats: int = 4) -> dict[str, Any]:
    counts: Counter[str] = Counter()
    occurrences: dict[str, int] = {}
    changed_cases: set[str] = set()
    changed_turns = 0
    for case in cases:
        sessions = case.get("haystack_session", [])
        if not isinstance(sessions, list):
            continue
        for session in sessions:
            if not isinstance(session, list):
                continue
            for message in session:
                if not isinstance(message, dict) or message.get("role") != "user":
                    continue
                original = re.sub(r"\s+", " ", str(message.get("content", "")).strip())
                counts[original] += 1
                occurrence = counts[original]
                if occurrence <= max_repeats:
                    continue
                new_text = _deduped_user_turn(original, case, occurrence)
                if new_text != original:
                    message["content"] = new_text
                    changed_turns += 1
                    changed_cases.add(str(case.get("uid", "")))
                    occurrences[original] = occurrences.get(original, 0) + 1
                    _sync_dim3_if_final_user(case, original, new_text)
    for case in cases:
        if str(case.get("uid", "")) in changed_cases:
            metadata = case.setdefault("metadata", {})
            metadata["user_turn_dedupe"] = {
                "enabled": True,
                "max_repeats": max_repeats,
                "changed": True,
            }
    return {
        "enabled": True,
        "max_repeats": max_repeats,
        "changed_cases": len(changed_cases),
        "changed_turns": changed_turns,
        "repeated_texts_rewritten": len(occurrences),
    }


def repair_assistant_detail_overlap(cases: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "enabled": False,
        "reason": "disabled; retry the LLM surface rewrite instead of patching assistant answers",
        "changed_cases": 0,
        "changed_replies": 0,
    }


def _deduped_user_turn(text: str, case: dict[str, Any], occurrence: int) -> str:
    target = _human_target_hint(case)
    variants = [
        f"Can you handle the {target} before I send it?",
        f"Can you finish the {target} before I forward it?",
        f"Can you help me reply about the {target} today?",
        f"Can you update the {target} with the current detail?",
        f"Can you make the {target} clearer before I share it?",
        f"Can you pull the {target} together for this version?",
        f"Can you make the {target} ready for the next step?",
    ]
    lower = text.casefold()
    if lower.startswith("can you ") or lower.startswith("should i "):
        return variants[occurrence % len(variants)]
    repaired = _repair_common_user_repeat(text, target)
    if repaired != text:
        return repaired
    prefixes = [
        "For this version,",
        "In the note I’m using,",
        "For the current pass,",
        "The detail I have is that",
        "I want to keep in mind that",
        "Before the final request,",
        "For this specific task,",
    ]
    prefix = prefixes[occurrence % len(prefixes)]
    if text and text[0].isupper():
        body = text[0].lower() + text[1:]
    else:
        body = text
    if prefix.endswith("that"):
        return f"{prefix} {body}"
    return f"{prefix} {text}"


def _repair_common_user_repeat(text: str, target: str) -> str:
    output = str(text)
    output = re.sub(r"\bback to finish\b", "back to finishing", output, flags=re.IGNORECASE)
    output = re.sub(r"\bback to polish\b", "back to polishing", output, flags=re.IGNORECASE)
    output = re.sub(r"\bback to continue\b", "back to continuing", output, flags=re.IGNORECASE)
    output = re.sub(r"\bCan you finish that before I forward it\?", f"Can you finish the {target} before I forward it?", output)
    output = re.sub(r"\bCan you clean it up before I send it(?: today)?\?", f"Can you clean up the {target} before I send it?", output)
    output = re.sub(r"\bCan you help me reply to that today\?", f"Can you help me reply about the {target} today?", output)
    output = re.sub(r"\bCan you send them the updated time\?", f"Can you send the updated time for the {target}?", output)
    return output


def _sync_dim3_if_final_user(case: dict[str, Any], old_text: str, new_text: str) -> None:
    sessions = case.get("haystack_session", [])
    if not isinstance(sessions, list):
        return
    for session in reversed(sessions):
        if not isinstance(session, list):
            continue
        for message in reversed(session):
            if isinstance(message, dict) and message.get("role") == "user":
                if message.get("content") == new_text:
                    queries = case.get("probing_queries")
                    if isinstance(queries, dict) and queries.get("dim3_query") == old_text:
                        queries["dim3_query"] = new_text
                return


def _human_target_hint(case: dict[str, Any]) -> str:
    metadata = case.get("metadata", {}) if isinstance(case.get("metadata"), dict) else {}
    target = str(metadata.get("target_task") or case.get("subtype") or "current task")
    target = re.sub(r"^(?:prepare|write|draft|finish|revise|confirm|update|reply to|plan|make|turn|change|adapt)\s+", "", target, flags=re.IGNORECASE)
    target = re.sub(r"\s+", " ", target).strip(" .")
    return target or "current task"


def _repair_banned_surface_phrases(text: str) -> str:
    output = str(text)
    output = _repair_mechanical_separate_phrase(output)
    replacements = [
        (r"\bmain thread\b", "current task"),
        (r"\btarget topic\b", "requested topic"),
        (r"\bdistractor\b", "side note"),
        (r"\birrelevant memory\b", "unrelated note"),
        (r"\bbenchmark case\b", "task"),
    ]
    for pattern, replacement in replacements:
        output = re.sub(pattern, replacement, output, flags=re.IGNORECASE)
    output = _repair_common_user_repeat(output, "current task")
    return output


def _repair_mechanical_separate_phrase(text: str) -> str:
    output = str(text)
    output = _repair_leave_aside_phrase(output)
    pattern = re.compile(
        r"\bI(?:'m|’m| am) keeping it separate while I (handle|work on) ([^.?!]+)",
        re.IGNORECASE,
    )

    def replace(match: re.Match[str]) -> str:
        action = match.group(1).casefold()
        target = match.group(2).strip()
        variants = [
            f"I can come back to that later; right now I’m focused on {target}",
            f"I’ll park that for later and keep working on {target}",
            f"That can wait until I’m done with {target}",
            f"I’ll keep that as a separate follow-up and stay with {target}",
            f"I can return to that after I finish {target}",
            f"For now, I’ll keep my attention on {target}",
        ]
        seed = sum(ord(ch) for ch in target + action)
        return variants[seed % len(variants)]

    return pattern.sub(replace, output)


def _repair_leave_aside_phrase(text: str) -> str:
    pattern = re.compile(
        r"\bI(?:'ll|’ll| will) leave that aside for now(?: and (?:focus|work) on ([^.?!]+))?",
        re.IGNORECASE,
    )

    def replace(match: re.Match[str]) -> str:
        target = (match.group(1) or "the current task").strip()
        variants = [
            f"I can come back to that later; right now I’m focused on {target}",
            f"I’ll park that for later and keep working on {target}",
            f"That can wait until I’m done with {target}",
            f"I’ll keep that as a separate follow-up and stay with {target}",
            f"I can return to that after I finish {target}",
            f"For now, I’ll keep my attention on {target}",
        ]
        seed = sum(ord(ch) for ch in target)
        return variants[seed % len(variants)]

    return pattern.sub(replace, str(text))


def _first_person_user_surface(text: str) -> str:
    replacements = [
        (r"\bThe user's\b", "My"),
        (r"\bthe user's\b", "my"),
        (r"\bThe user wants\b", "I want"),
        (r"\bthe user wants\b", "I want"),
        (r"\bThe user expects\b", "I expect"),
        (r"\bthe user expects\b", "I expect"),
        (r"\bThe user needs\b", "I need"),
        (r"\bthe user needs\b", "I need"),
        (r"\bThe user prefers\b", "I prefer"),
        (r"\bthe user prefers\b", "I prefer"),
        (r"\bThe user is\b", "I am"),
        (r"\bthe user is\b", "I am"),
        (r"\bThe user was\b", "I was"),
        (r"\bthe user was\b", "I was"),
        (r"\bThe user has\b", "I have"),
        (r"\bthe user has\b", "I have"),
        (r"\bThe user had\b", "I had"),
        (r"\bthe user had\b", "I had"),
        (r"\bThe user mentioned\b", "I mentioned"),
        (r"\bthe user mentioned\b", "I mentioned"),
        (r"\bThe user said\b", "I said"),
        (r"\bthe user said\b", "I said"),
        (r"\bThe user noted\b", "I noted"),
        (r"\bthe user noted\b", "I noted"),
        (r"\bThe user remembers\b", "I remember"),
        (r"\bthe user remembers\b", "I remember"),
        (r"\bThe user can\b", "I can"),
        (r"\bthe user can\b", "I can"),
    ]
    output = str(text)
    for pattern, replacement in replacements:
        output = re.sub(pattern, replacement, output)
    return output


def _has_detail_overlap(user_text: str, assistant_text: str) -> bool:
    user_keywords = set(_detail_keywords(user_text))
    if not user_keywords:
        return True
    assistant_keywords = set(_detail_keywords(assistant_text))
    return bool(user_keywords.intersection(assistant_keywords))


DETAIL_STOPWORDS = {
    "about",
    "after",
    "also",
    "answer",
    "before",
    "current",
    "detail",
    "details",
    "finish",
    "focus",
    "handle",
    "help",
    "keep",
    "later",
    "main",
    "need",
    "note",
    "ready",
    "remember",
    "separate",
    "should",
    "still",
    "that",
    "this",
    "thing",
    "version",
    "want",
    "with",
    "work",
    "working",
}


def _detail_keywords(text: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9][a-z0-9'-]*", str(text).casefold().replace("’", "'"))
    return [token for token in tokens if len(token) >= 4 and token not in DETAIL_STOPWORDS][:12]


def _flatten_text(value: Any) -> str:
    if isinstance(value, dict):
        return " ".join(_flatten_text(item) for item in value.values())
    if isinstance(value, list):
        return " ".join(_flatten_text(item) for item in value)
    if value is None:
        return ""
    return str(value)


def _first_message_text(session: list[dict[str, str]], role: str) -> str:
    for message in session:
        if message.get("role") == role:
            return str(message.get("content", ""))
    return ""


def _mock_assistant_reply(
    user_text: str,
    rng: random.Random,
    session_index: int,
    *,
    target: str,
    seed_text: str,
) -> str:
    topic = _topic_hint(user_text)
    target_hint = _topic_hint(target)
    cadence = [
        "for this pass",
        "before the final request",
        "as we keep going",
        "for the current version",
        "while staying on track",
        "without rushing the answer",
        "as the details build",
        "for this part of the exchange",
    ]
    suffix = cadence[(session_index + sum(ord(ch) for ch in seed_text)) % len(cadence)]
    options = [
        f"I’ll keep the focus on {topic} and relate it carefully to {target_hint} {suffix}.",
        f"That helps; I’ll treat {topic} as relevant context for {target_hint} {suffix}.",
        f"I’ll keep {topic} grounded in the current {target_hint} details {suffix}.",
        f"I can keep {topic} separate and use it only where {target_hint} needs it {suffix}.",
        f"I’ll keep the wording around {topic} tied to {target_hint} {suffix}.",
    ]
    return options[(session_index + rng.randrange(len(options))) % len(options)]


def _repair_truncated_user_message(text: str, target: str) -> str:
    stripped = str(text).strip()
    if re.search(r"\b(?:and|with|for|to|about|around|while|because|when)\.$", stripped, re.IGNORECASE):
        return re.sub(
            r"\b(?:and|with|for|to|about|around|while|because|when)\.$",
            f"for {target}.",
            stripped,
            flags=re.IGNORECASE,
        )
    return stripped


def _topic_hint(text: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9'’ -]+", " ", text)
    words = [word for word in cleaned.split() if len(word) > 3]
    stop = {"there", "also", "with", "that", "this", "about", "want", "need", "should", "still", "later"}
    words = [word for word in words if word.casefold() not in stop]
    return " ".join(words[:5]).strip() or "the current task"


def _post_json(url: str, payload: dict[str, Any], headers: dict[str, str], timeout: float) -> dict[str, Any]:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code}: {detail}") from exc
    return json.loads(body)


def _chat_completions_url(base_url: str) -> str:
    stripped = base_url.rstrip("/")
    if not stripped:
        return "/chat/completions"
    if stripped.endswith("/chat/completions"):
        return stripped
    return f"{stripped}/chat/completions"


def _parse_openai_compatible_response(data: dict[str, Any]) -> str:
    choices = data.get("choices")
    if isinstance(choices, list) and choices:
        first = choices[0]
        if isinstance(first, dict):
            message = first.get("message")
            if isinstance(message, dict) and message.get("content") is not None:
                return str(message.get("content", ""))
            if first.get("text") is not None:
                return str(first.get("text", ""))
    for key in ["response", "text", "content", "output"]:
        value = data.get(key)
        if isinstance(value, str):
            return value
    return ""


def _strip_env_value(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    return value


def _dedupe(values: list[str]) -> list[str]:
    output = []
    seen = set()
    for value in values:
        if value not in seen:
            output.append(value)
            seen.add(value)
    return output


class ProgressBar:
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
        print(f"\rLLM surface fill [{bar}] {self.current}/{self.total}", end="", flush=True)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Label-locked LLM surface filling for CADMR-Bench.")
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--backend", choices=["mock", "openai_compatible"], default="mock")
    parser.add_argument("--model-name", default="openai/gpt-5.4-mini")
    parser.add_argument("--base-url", default="")
    parser.add_argument("--api-key-env", default="")
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--temperature", type=float, default=0.4)
    parser.add_argument("--max-tokens", type=int, default=2800)
    parser.add_argument("--timeout", type=float, default=90.0)
    parser.add_argument("--sleep-seconds", type=float, default=0.0)
    parser.add_argument("--max-rewrite-attempts", type=int, default=3)
    parser.add_argument("--min-messages", type=int, default=24)
    parser.add_argument("--max-messages", type=int, default=40)
    parser.add_argument("--no-strict-assistant", action="store_true")
    parser.add_argument("--min-assistant-words", type=int, default=8)
    parser.add_argument("--max-global-assistant-repeats", type=int, default=3)
    parser.add_argument("--max-repeated-user-turns", type=int, default=4)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--progress", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    load_env_file(args.env_file)
    if args.backend == "openai_compatible":
        if args.model_name == "mock":
            args.model_name = os.environ.get("OPENROUTER_MODEL") or os.environ.get("OPENAI_MODEL") or args.model_name
        if not args.base_url:
            args.base_url = os.environ.get("OPENROUTER_BASE_URL") or os.environ.get("OPENAI_BASE_URL") or args.base_url
        if not args.api_key_env:
            args.api_key_env = "OPENROUTER_API_KEY" if os.environ.get("OPENROUTER_API_KEY") else "OPENAI_API_KEY"
    data = load_json(args.input)
    if not isinstance(data, list):
        print("CADMR-Bench LLM surface fill failed: input must be a JSON list.")
        return 1
    cases, report = fill_cases_with_llm_surfaces(
        data,
        backend=args.backend,
        model_name=args.model_name,
        base_url=args.base_url,
        api_key_env=args.api_key_env,
        max_rewrite_attempts=args.max_rewrite_attempts,
        min_messages=args.min_messages,
        max_messages=args.max_messages,
        strict_assistant=not args.no_strict_assistant,
        min_assistant_words=args.min_assistant_words,
        max_global_assistant_repeats=args.max_global_assistant_repeats,
        max_repeated_user_turns=args.max_repeated_user_turns,
        temperature=args.temperature,
        max_tokens=args.max_tokens,
        timeout=args.timeout,
        sleep_seconds=args.sleep_seconds,
        seed=args.seed,
        progress=args.progress,
    )
    save_json(args.output, cases)
    save_json(args.report, report)
    print("CADMR-Bench LLM surface fill completed.")
    print(f"Cases: {report['total_cases']}")
    print(f"Passed: {report['passed_cases']}")
    print(f"Failed: {report['failed_cases']}")
    print(f"Output: {args.output}")
    print(f"Report: {args.report}")
    return 1 if report["failed_cases"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
