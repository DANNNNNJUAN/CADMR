"""LLM polish pass for inserted hard-negative CADMR-Bench dialogue surfaces.

This script is intentionally narrow: it rewrites haystack_session surface text,
usually the sessions inserted by build_hard_negative_bench.py. It also applies
deterministic surface-only cleanup to probing queries. It never lets the LLM
modify labels, memories, constraints, gold usability annotations, or gold
behavior.
"""

from __future__ import annotations

import argparse
from collections import Counter
import copy
import json
from pathlib import Path
import re
import sys
import time
from typing import Any


SCRIPTS_ROOT = Path(__file__).resolve().parent
if str(SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_ROOT))

import llm_surface_fill
import quality_gate
import schema


LOCKED_FIELDS = [
    "uid",
    "category",
    "subtype",
    "ordinary_memories",
    "active_constraints",
    "gold_memory_usability",
    "gold_behavior",
]

MECHANICAL_PATTERNS = [
    r"\bThe user\b",
    r"\bthe user\b",
    r"\bI am adding a note about\b",
    r"\bI may need that detail later\b",
    r"\bOne detail about plan\b",
    r"\bPlease keep that in mind\b",
    r"\bIf I come back to .* remind me to\b",
]

BANNED_SURFACE_PHRASES = [
    "benchmark",
    "skeleton",
    "gold label",
    "usage_status",
    "truth_status",
    "memory_id",
    "constraint_id",
    "STALE",
    "NOISE",
    "CONSTRAINED",
    "USABLE",
    "distractor",
    "target topic",
    "main thread",
    "The user",
    "I am adding a note about",
    "I may need that detail later",
    "One detail about plan",
]


def load_json(path: str | Path) -> Any:
    with Path(path).open("r", encoding="utf-8") as file:
        return json.load(file)


def write_json(path: str | Path, data: Any) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def polish_hard_negative_cases(
    cases: list[dict[str, Any]],
    *,
    backend: str = "mock",
    model_name: str = "mock",
    base_url: str = "",
    api_key_env: str = "",
    temperature: float = 0.4,
    max_tokens: int = 4000,
    timeout: float = 120.0,
    sleep_seconds: float = 0.0,
    max_rewrite_attempts: int = 3,
    sessions_per_call: int = 8,
    only_failed_chunks: bool = False,
    seed: int = 42,
    progress: bool = False,
    client: "llm_surface_fill.SurfaceClient | None" = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if sessions_per_call < 1:
        raise ValueError("sessions_per_call must be >= 1")
    if client is None:
        client = make_polish_client(
            backend=backend,
            model_name=model_name,
            base_url=base_url,
            api_key_env=api_key_env,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=timeout,
            seed=seed,
        )

    before_counts = count_mechanical_surface_phrases(cases)
    output: list[dict[str, Any]] = []
    case_details: list[dict[str, Any]] = []
    progress_bar = llm_surface_fill.ProgressBar(total=len(cases), enabled=progress)

    for index, case in enumerate(cases):
        polished, detail = polish_case(
            case,
            client=client,
            max_rewrite_attempts=max_rewrite_attempts,
            sessions_per_call=sessions_per_call,
            only_failed_chunks=only_failed_chunks,
            seed=seed + index,
        )
        output.append(polished)
        case_details.append(detail)
        progress_bar.advance()
        if sleep_seconds:
            time.sleep(sleep_seconds)
    progress_bar.finish()

    after_counts = count_mechanical_surface_phrases(output)
    schema_report = schema.validate_cases(output)
    quality_report = quality_gate.run_quality_gate(output)
    residual_total = sum(after_counts.values())
    failed_chunks = sum(item.get("failed_chunks", 0) for item in case_details)
    failed_session_indices_by_uid = {
        str(item.get("uid", "")): item.get("failed_session_indices", [])
        for item in case_details
        if item.get("failed_session_indices")
    }
    failed_session_total = sum(len(indices) for indices in failed_session_indices_by_uid.values())
    local_mismatch_count = sum(item.get("local_topic_mismatch_count", 0) for item in case_details)
    query_polish_count = sum(item.get("query_polish_count", 0) for item in case_details)
    report = {
        "generation_mode": "hard_negative_surface_polish",
        "backend": backend,
        "model_name": model_name,
        "total_cases": len(output),
        "changed_cases": sum(1 for item in case_details if item.get("changed_sessions", 0) > 0),
        "changed_sessions": sum(item.get("changed_sessions", 0) for item in case_details),
        "failed_chunks": failed_chunks,
        "failed_session_total": failed_session_total,
        "failed_session_indices_by_uid": failed_session_indices_by_uid,
        "only_failed_chunks": only_failed_chunks,
        "local_topic_mismatch_count": local_mismatch_count,
        "query_polish_count": query_polish_count,
        "mechanical_phrase_counts_before": dict(before_counts),
        "mechanical_phrase_counts_after": dict(after_counts),
        "residual_mechanical_phrase_count": residual_total,
        "schema": schema_report,
        "quality_gate": quality_report,
        "partial": (
            failed_chunks > 0
            or residual_total > 0
            or not schema_report.get("valid")
            or quality_gate.has_hard_fail(quality_report)
        ),
        "case_details": case_details,
    }
    return output, report


def polish_case(
    case: dict[str, Any],
    *,
    client: "llm_surface_fill.SurfaceClient",
    max_rewrite_attempts: int,
    sessions_per_call: int,
    only_failed_chunks: bool = False,
    seed: int,
) -> tuple[dict[str, Any], dict[str, Any]]:
    output = copy.deepcopy(case)
    invariant = _capture_invariant(case)
    haystack = _normalize_haystack(output.get("haystack_session", []))
    output["haystack_session"] = haystack
    indices = selected_session_indices(output)
    retry_session_filter = _failed_session_indices_from_metadata(output) if only_failed_chunks else None
    if only_failed_chunks and not retry_session_filter:
        retry_session_filter = _failed_sessions_from_legacy_chunk_metadata(output, indices)
    if retry_session_filter is not None:
        indices = [index for index in indices if index in retry_session_filter]
    chunks = [indices[index : index + sessions_per_call] for index in range(0, len(indices), sessions_per_call)]
    errors: list[str] = []
    changed_sessions = 0
    failed_chunks = 0
    local_topic_mismatch_count = 0
    query_polish_count = 0
    local_fallback_repairs = 0
    attempted_session_indices: set[int] = set()
    failed_session_indices: set[int] = set()

    for chunk_index, chunk in enumerate(chunks):
        if not chunk:
            continue
        attempted_session_indices.update(chunk)
        original_chunk = _extract_indexed_sessions(output, chunk)
        applied = False
        last_error = ""
        for attempt in range(1, max_rewrite_attempts + 1):
            prompt = build_polish_prompt(
                output,
                original_chunk,
                attempt=attempt,
                seed=seed + chunk_index * 100 + attempt,
                previous_error=last_error,
            )
            try:
                raw = client.complete(prompt)
                payload = parse_polish_payload(raw)
                mismatch_count = count_local_topic_mismatches(payload, expected=original_chunk)
                if mismatch_count:
                    raise ValueError(f"assistant local topic mismatch count: {mismatch_count}")
                changed_sessions += apply_polish_payload(output, payload, expected=original_chunk)
                applied = True
                break
            except Exception as exc:
                last_error = f"{exc.__class__.__name__}: {exc}"
        if not applied:
            fallback_payload = _build_local_fallback_payload(output, original_chunk)
            fallback_mismatch_count = count_local_topic_mismatches(fallback_payload, expected=original_chunk)
            if fallback_mismatch_count == 0:
                local_fallback_repairs += apply_polish_payload(output, fallback_payload, expected=original_chunk)
                applied = True
            else:
                failed_chunks += 1
                failed_session_indices.update(chunk)
                errors.append(f"chunk={chunk_index}: {last_error}")
                if "assistant local topic mismatch" in last_error:
                    numbers = re.findall(r"\d+", last_error)
                    local_topic_mismatch_count += int(numbers[-1]) if numbers else 1

    _final_surface_cleanup(output, indices=attempted_session_indices if only_failed_chunks else None)
    query_polish_count = polish_probing_queries(output)
    output = _restore_invariant(output, invariant)
    metadata = output.get("metadata") if isinstance(output.get("metadata"), dict) else {}
    metadata["hard_negative_surface_polish"] = {
        "enabled": True,
        "selected_session_count": len(indices),
        "attempted_chunk_count": sum(
            1 for chunk in chunks if chunk
        ),
        "only_failed_chunks": only_failed_chunks,
        "sessions_per_call": sessions_per_call,
        "changed_sessions": changed_sessions,
        "local_fallback_repairs": local_fallback_repairs,
        "query_polish_count": query_polish_count,
        "failed_chunks": failed_chunks,
        "failed_session_indices": sorted(failed_session_indices),
        "local_topic_mismatch_count": local_topic_mismatch_count,
        "errors": errors,
    }
    output["metadata"] = metadata
    return output, {
        "uid": output.get("uid"),
        "category": output.get("category"),
        "selected_session_count": len(indices),
        "attempted_chunk_count": sum(
            1 for chunk in chunks if chunk
        ),
        "only_failed_chunks": only_failed_chunks,
        "changed_sessions": changed_sessions,
        "local_fallback_repairs": local_fallback_repairs,
        "query_polish_count": query_polish_count,
        "failed_chunks": failed_chunks,
        "failed_session_indices": sorted(failed_session_indices),
        "local_topic_mismatch_count": local_topic_mismatch_count,
        "errors": errors,
    }


class MockHardSurfacePolishClient(llm_surface_fill.SurfaceClient):
    def __init__(self, seed: int = 42) -> None:
        self.seed = seed
        self.prompts: list[str] = []

    def complete(self, prompt: str) -> str:
        self.prompts.append(prompt)
        data = json.loads(prompt)
        sessions = copy.deepcopy(data.get("sessions", []))
        for item in sessions:
            if not isinstance(item, dict):
                continue
            messages = item.get("messages", [])
            if not isinstance(messages, list):
                continue
            previous_user = ""
            for message in messages:
                if not isinstance(message, dict):
                    continue
                role = message.get("role")
                content = str(message.get("content", ""))
                if role == "user":
                    message["content"] = _mock_polish_user(content)
                    previous_user = message["content"]
                elif role == "assistant":
                    message["content"] = _mock_polish_assistant(content, previous_user)
        return json.dumps({"sessions": sessions}, ensure_ascii=False)


def make_polish_client(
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
        return MockHardSurfacePolishClient(seed=seed)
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


def _mock_polish_user(text: str) -> str:
    output = llm_surface_fill._first_person_user_surface(str(text))  # type: ignore[attr-defined]
    output = re.sub(r"\bI am adding a note about ([^.?!]+)", r"I want to keep track of \1", output, flags=re.IGNORECASE)
    output = re.sub(
        r"\bI may need that detail later when I ask about ([^.?!]+)",
        r"I may come back to \1 later",
        output,
        flags=re.IGNORECASE,
    )
    output = re.sub(r"\bOne detail about plan a ([^.?!]+)", r"One thing about planning a \1", output, flags=re.IGNORECASE)
    output = re.sub(r"\bOne detail about plan ([^.?!]+)", r"One detail about the plan for \1", output, flags=re.IGNORECASE)
    output = re.sub(r"\s+", " ", output).strip()
    return output


def _mock_polish_assistant(text: str, user_text: str) -> str:
    return _local_assistant_reply(user_text or text)


def _topic_hint(text: str) -> str:
    words = [
        word
        for word in re.findall(r"[A-Za-z][A-Za-z'-]+", str(text).lower())
        if len(word) >= 4
        and word
        not in {
            "about",
            "adding",
            "after",
            "before",
            "detail",
            "later",
            "need",
            "note",
            "that",
            "this",
            "user",
            "when",
            "with",
        }
    ]
    return " ".join(words[:4]) or "the local task"


def selected_session_indices(case: dict[str, Any]) -> list[int]:
    haystack = case.get("haystack_session", [])
    if not isinstance(haystack, list):
        return []
    metadata = case.get("metadata", {}) if isinstance(case.get("metadata"), dict) else {}
    hard_meta = metadata.get("hard_negative", {}) if isinstance(metadata.get("hard_negative"), dict) else {}
    inserted = hard_meta.get("inserted_session_indices", [])
    indices = [int(item) for item in inserted if isinstance(item, int) or str(item).isdigit()]
    indices = [index for index in indices if 0 <= index < len(haystack)]
    if indices:
        return sorted(set(indices))
    return [
        index
        for index, session in enumerate(haystack)
        if _session_has_mechanical_phrase(session)
    ]


def _failed_session_indices_from_metadata(case: dict[str, Any]) -> set[int] | None:
    metadata = case.get("metadata", {}) if isinstance(case.get("metadata"), dict) else {}
    polish_meta = metadata.get("hard_negative_surface_polish", {})
    if not isinstance(polish_meta, dict):
        return None
    raw_indices = polish_meta.get("failed_session_indices")
    if raw_indices is None:
        return None
    output = {int(item) for item in raw_indices if isinstance(item, int) or str(item).isdigit()}
    return output


def _failed_sessions_from_legacy_chunk_metadata(case: dict[str, Any], selected_indices: list[int]) -> set[int] | None:
    metadata = case.get("metadata", {}) if isinstance(case.get("metadata"), dict) else {}
    polish_meta = metadata.get("hard_negative_surface_polish", {})
    if not isinstance(polish_meta, dict):
        return None
    sessions_per_call = int(polish_meta.get("sessions_per_call") or 1)
    if sessions_per_call < 1:
        sessions_per_call = 1
    failed_chunks: set[int] = set()
    for error in polish_meta.get("errors", []):
        match = re.search(r"chunk=(\d+)", str(error))
        if match:
            failed_chunks.add(int(match.group(1)))
    if not failed_chunks:
        return None
    output: set[int] = set()
    chunks = [
        selected_indices[index : index + sessions_per_call]
        for index in range(0, len(selected_indices), sessions_per_call)
    ]
    for chunk_index in failed_chunks:
        if 0 <= chunk_index < len(chunks):
            output.update(chunks[chunk_index])
    return output


def build_polish_prompt(
    case: dict[str, Any],
    indexed_sessions: list[dict[str, Any]],
    *,
    attempt: int,
    seed: int,
    previous_error: str = "",
) -> str:
    metadata = case.get("metadata", {}) if isinstance(case.get("metadata"), dict) else {}
    prompt = {
        "task": (
            "Rewrite only the provided dialogue sessions so they sound like natural human-assistant conversation. "
            "Keep facts, order, roles, and difficulty. Return JSON only."
        ),
        "category": case.get("category"),
        "subtype": case.get("subtype"),
        "domain": metadata.get("domain", ""),
        "target_task": metadata.get("target_task", ""),
        "sessions": indexed_sessions,
        "banned_phrases": BANNED_SURFACE_PHRASES,
        "rules": [
            "Preserve the exact session indices.",
            "For every session, preserve the same number of messages and the same role order.",
            "Rewrite mechanical user phrases into first-person natural requests.",
            "Never write 'The user ...' in dialogue.",
            "Remove phrases like 'I am adding a note about' and 'I may need that detail later'.",
            "Assistant replies must directly respond to the local user message, not a different topic.",
            "If a user mentions a client brief, answer about the client brief; do not answer about a spreadsheet, review packet, weather update, or other nearby topic.",
            "If a user mentions a travel item, answer about that travel item; do not switch to a different travel note unless the user did.",
            "Every assistant reply must reuse at least one concrete noun phrase from the immediately preceding user message.",
            "Assistant replies should be specific, helpful, and 1 to 3 natural sentences.",
            "Do not solve the final benchmark query or explain which memory is correct/current/outdated.",
            "Do not mention labels, memory IDs, constraints IDs, benchmark, skeleton, gold annotations, or evaluation.",
            "Do not add facts that conflict with the given session.",
            "Keep the dialogue useful as background context and hard negative recency trap.",
            "Return exactly: {\"sessions\":[{\"index\":0,\"messages\":[{\"role\":\"user\",\"content\":\"...\"}]}]}",
        ],
        "attempt": attempt,
        "seed": seed,
        "previous_error": previous_error,
    }
    return json.dumps(prompt, ensure_ascii=False, indent=2)


def parse_polish_payload(text: str) -> dict[str, Any]:
    cleaned = str(text).strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("LLM response did not contain a JSON object")
    payload = json.loads(cleaned[start : end + 1])
    if not isinstance(payload, dict) or not isinstance(payload.get("sessions"), list):
        raise ValueError("LLM response must contain a sessions list")
    return payload


def apply_polish_payload(
    case: dict[str, Any],
    payload: dict[str, Any],
    *,
    expected: list[dict[str, Any]],
) -> int:
    haystack = case.get("haystack_session", [])
    expected_by_index = {item["index"]: item for item in expected}
    changed = 0
    for item in payload.get("sessions", []):
        if not isinstance(item, dict):
            continue
        index = int(item.get("index", -1))
        if index not in expected_by_index:
            raise ValueError(f"unexpected session index: {index}")
        messages = _normalize_session(item.get("messages", []))
        expected_messages = expected_by_index[index]["messages"]
        if len(messages) != len(expected_messages):
            raise ValueError(f"message count changed for session {index}")
        for got, want in zip(messages, expected_messages):
            if got.get("role") != want.get("role"):
                raise ValueError(f"role order changed for session {index}")
        if haystack[index] != messages:
            changed += 1
        haystack[index] = messages
    return changed


def _build_local_fallback_payload(
    case: dict[str, Any],
    expected: list[dict[str, Any]],
) -> dict[str, Any]:
    sessions: list[dict[str, Any]] = []
    for item in expected:
        messages = copy.deepcopy(item.get("messages", []))
        previous_user = ""
        for message in messages:
            if not isinstance(message, dict):
                continue
            role = message.get("role")
            content = str(message.get("content", ""))
            if role == "user":
                content = llm_surface_fill._first_person_user_surface(content)  # type: ignore[attr-defined]
                content = _repair_remaining_third_person_user(content)
                message["content"] = _smooth_hard_negative_user_text(content)
                previous_user = message["content"]
            elif role == "assistant" and previous_user:
                if not _assistant_matches_local_user(previous_user, content):
                    message["content"] = _local_assistant_reply(previous_user)
                else:
                    message["content"] = _smooth_hard_negative_assistant_text(content, previous_user)
        sessions.append({"index": item.get("index"), "messages": messages})
    return {"sessions": sessions}


def _local_assistant_reply(user_text: str) -> str:
    topic = _human_topic_hint(user_text)
    if not topic:
        topic = "that detail"
    lowered = str(user_text).casefold()
    if "not asking about" in lowered:
        return f"Okay, I’ll leave {topic} aside for now."
    if "note about" in lowered or "keep track of" in lowered:
        return f"Got it, I’ll keep {topic} separate from the main request."
    if "timing" in lowered:
        return f"Got it, I’ll keep the timing for {topic} in mind."
    if "handy" in lowered or "come back" in lowered or "revisit" in lowered:
        return f"Sure, I’ll keep {topic} available if you need it later."
    if "unresolved" in lowered:
        return f"That’s fine; we can leave {topic} parked until you decide to use it."
    if "wording" in lowered:
        return f"Understood, I’ll treat the wording for {topic} as something to revisit carefully."
    if "deadline" in lowered:
        return f"Got it, I’ll keep the deadline around {topic} straight."
    return f"Got it, I’ll keep {topic} separate for now."


def _human_topic_hint(text: str) -> str:
    cleaned = _smooth_hard_negative_user_text(str(text))
    patterns = [
        r"^(.+?) is planned for\b",
        r"^(.+?) is scheduled for\b",
        r"^(.+?) starts at\b",
        r"deadline around (.+?) is worth remembering",
        r"wording for (.+?) still needs",
        r"something about ([^,.;?!]+)",
        r"if the ([^,.;?!]+) comes back",
        r"keep track of ([^.,?!]+)",
        r"leaving (?:the )?(.+?) unresolved",
        r"note about ([^.,?!]+)",
        r"timing for ([^.,?!]+)",
        r"come back to ([^.,?!]+)",
        r"revisit ([^.,?!]+)",
        r"the ([^.,?!]+) detail",
        r"around ([^.,?!]+)",
        r"for ([^.,?!]+)",
    ]
    for pattern in patterns:
        match = re.search(pattern, cleaned, flags=re.IGNORECASE)
        if match:
            return _naturalize_task_phrase(_strip_extra_note(match.group(1))).strip(" .")
    return _naturalize_task_phrase(_topic_hint(cleaned))


def _clean_surface_text(text: str) -> str:
    return re.sub(r"\s+", " ", str(text)).strip()


def count_local_topic_mismatches(
    payload: dict[str, Any],
    *,
    expected: list[dict[str, Any]],
) -> int:
    expected_by_index = {item["index"]: item for item in expected}
    mismatches = 0
    for item in payload.get("sessions", []):
        if not isinstance(item, dict):
            continue
        index = int(item.get("index", -1))
        if index not in expected_by_index:
            continue
        messages = _normalize_session(item.get("messages", []))
        expected_messages = expected_by_index[index]["messages"]
        if len(messages) != len(expected_messages):
            continue
        previous_user = ""
        for message in messages:
            if message.get("role") == "user":
                previous_user = str(message.get("content", ""))
            elif message.get("role") == "assistant" and previous_user:
                if not _assistant_matches_local_user(previous_user, str(message.get("content", ""))):
                    mismatches += 1
    return mismatches


def _assistant_matches_local_user(user_text: str, assistant_text: str) -> bool:
    user_keywords = set(_local_topic_keywords(user_text))
    if len(user_keywords) < 2:
        return True
    assistant_keywords = set(_local_topic_keywords(assistant_text))
    if user_keywords & assistant_keywords:
        return True
    for user_keyword in user_keywords:
        for assistant_keyword in assistant_keywords:
            if _same_topic_family(user_keyword, assistant_keyword):
                return True
    return False


def _local_topic_keywords(text: str) -> list[str]:
    stopwords = {
        "about",
        "after",
        "again",
        "also",
        "answer",
        "before",
        "briefly",
        "comes",
        "coming",
        "current",
        "detail",
        "details",
        "finish",
        "focus",
        "handle",
        "help",
        "keep",
        "later",
        "local",
        "might",
        "need",
        "note",
        "notes",
        "practical",
        "reply",
        "should",
        "still",
        "that",
        "this",
        "track",
        "user",
        "want",
        "when",
        "with",
        "would",
    }
    tokens = re.findall(r"[a-z][a-z'-]+", str(text).casefold().replace("’", "'"))
    return [token for token in tokens if len(token) >= 4 and token not in stopwords][:12]


def _same_topic_family(left: str, right: str) -> bool:
    families = [
        {"brief", "client", "deadline", "submission"},
        {"spreadsheet", "sheet", "report", "status"},
        {"memo", "internal", "update"},
        {"review", "packet"},
        {"weather", "forecast", "rain"},
        {"airport", "pickup"},
        {"train", "transfer", "departure"},
        {"hotel", "lodging"},
        {"museum", "design", "afternoon"},
        {"budget", "trip", "lodging", "meals"},
        {"folder", "file", "attachment", "permission"},
        {"study", "exam", "flashcard", "practice"},
        {"calendar", "invite"},
    ]
    return any(left in family and right in family for family in families)


def count_mechanical_surface_phrases(cases: list[dict[str, Any]]) -> Counter[str]:
    counts: Counter[str] = Counter()
    for case in cases:
        text = _flatten_haystack(case.get("haystack_session", []))
        for pattern in MECHANICAL_PATTERNS:
            hits = re.findall(pattern, text, flags=re.IGNORECASE)
            if hits:
                counts[pattern] += len(hits)
    return counts


def _extract_indexed_sessions(case: dict[str, Any], indices: list[int]) -> list[dict[str, Any]]:
    haystack = case.get("haystack_session", [])
    return [{"index": index, "messages": copy.deepcopy(haystack[index])} for index in indices]


def _normalize_haystack(haystack: Any) -> list[list[dict[str, str]]]:
    if not isinstance(haystack, list):
        return []
    output: list[list[dict[str, str]]] = []
    for session in haystack:
        normalized = _normalize_session(session)
        if normalized:
            output.append(normalized)
    return output


def _normalize_session(session: Any) -> list[dict[str, str]]:
    output: list[dict[str, str]] = []
    if not isinstance(session, list):
        return output
    for message in session:
        if not isinstance(message, dict):
            continue
        role = str(message.get("role", "")).strip()
        content = re.sub(r"\s+", " ", str(message.get("content", "")).strip())
        if role in {"user", "assistant"} and content:
            output.append({"role": role, "content": content})
    return output


def _session_has_mechanical_phrase(session: Any) -> bool:
    text = _flatten_haystack([session])
    return any(re.search(pattern, text, flags=re.IGNORECASE) for pattern in MECHANICAL_PATTERNS)


def _final_surface_cleanup(case: dict[str, Any], indices: set[int] | None = None) -> None:
    sessions = case.get("haystack_session", [])
    if not isinstance(sessions, list):
        return
    for session_index, session in enumerate(sessions):
        if indices is not None and session_index not in indices:
            continue
        if not isinstance(session, list):
            continue
        previous_user = ""
        for message in session:
            if not isinstance(message, dict):
                continue
            content = str(message.get("content", ""))
            if message.get("role") == "user":
                content = llm_surface_fill._first_person_user_surface(content)  # type: ignore[attr-defined]
                content = _repair_remaining_third_person_user(content)
                content = re.sub(r"\bI am adding a note about\b", "I want to keep track of", content, flags=re.IGNORECASE)
                content = re.sub(
                    r"\bI may need that detail later when I ask about\b",
                    "I may come back to",
                    content,
                    flags=re.IGNORECASE,
                )
                content = re.sub(r"\bOne detail about plan a\b", "One thing about planning a", content, flags=re.IGNORECASE)
                content = re.sub(r"\bOne detail about plan\b", "One detail about the plan", content, flags=re.IGNORECASE)
                content = re.sub(
                    r"\bPlease keep that in mind if ([^.?!]+) comes up again\b",
                    r"If \1 comes up again, I want to handle it carefully",
                    content,
                    flags=re.IGNORECASE,
                )
                content = re.sub(
                    r"\bIf I come back to ([^,.;?!]+), remind me to ([^.?!]+)\b",
                    r"If I come back to \1, I want to focus on \2",
                    content,
                    flags=re.IGNORECASE,
                )
                content = _smooth_hard_negative_user_text(content)
                previous_user = content
            elif message.get("role") == "assistant":
                content = _smooth_hard_negative_assistant_text(content, previous_user)
            message["content"] = _clean_repeated_note_phrase(content)


GENERIC_ASSISTANT_REPLIES = {
    "Thanks, that adds useful background.",
    "Okay, I can follow the conversation.",
    "Got it, I can keep going with the practical details.",
    "Understood, I can follow that.",
    "Understood, I can help when you are ready to act on it.",
    "Thanks, I can work with that note later.",
    "That makes sense.",
}


def _smooth_hard_negative_user_text(text: str) -> str:
    output = _clean_repeated_note_phrase(text)
    output = re.sub(r"\bi am\b", "I am", output)
    output = re.sub(r"\bi may\b", "I may", output)
    output = re.sub(r"\bi will\b", "I will", output)
    output = re.sub(r"\bi want\b", "I want", output)
    output = re.sub(r"\bI now wants\b", "I now want", output)
    output = re.sub(
        r"\bI want to keep track of ([^.?!]+)\.",
        lambda m: f"I want to keep track of {_naturalize_task_phrase(_strip_extra_note(m.group(1)))}.",
        output,
        flags=re.IGNORECASE,
    )
    output = re.sub(
        r"\bI may come back to ([^.?!]+?) later\.",
        lambda m: f"I may come back to {_naturalize_task_phrase(_strip_extra_note(m.group(1)))} later.",
        output,
        flags=re.IGNORECASE,
    )
    output = re.sub(
        r"\bI need to keep one limit in mind for ([^.?!]+)\.",
        lambda m: f"I need to keep one limit in mind for {_naturalize_task_phrase(_strip_extra_note(m.group(1)))}.",
        output,
        flags=re.IGNORECASE,
    )
    output = re.sub(
        r"\bIf ([^,.;?!]+?) comes up again, I want to handle it carefully\.",
        lambda m: f"If I come back to {_naturalize_task_phrase(_strip_extra_note(m.group(1)))}, I want to handle it carefully.",
        output,
        flags=re.IGNORECASE,
    )
    output = re.sub(
        r"\bI also have an? ([^.?!]+?) note in the pile\.",
        lambda m: f"I also have a note about {_naturalize_task_phrase(_strip_extra_note(m.group(1)))} in the pile.",
        output,
        flags=re.IGNORECASE,
    )
    output = re.sub(
        r"\bThe timing on that ([^.?!]+?) may matter later\.",
        lambda m: f"The timing for {_naturalize_task_phrase(_strip_extra_note(m.group(1)))} may matter later.",
        output,
        flags=re.IGNORECASE,
    )
    output = re.sub(
        r"\bI may ask about the ([^.?!]+?) after I sort a few things\.",
        lambda m: f"I may come back to {_naturalize_task_phrase(_strip_extra_note(m.group(1)))} after I sort a few things.",
        output,
        flags=re.IGNORECASE,
    )
    output = re.sub(
        r"\bI may need that ([^.?!]+?) note later\b",
        lambda m: f"I might need the {_naturalize_task_phrase(_strip_extra_note(m.group(1)))} detail later",
        output,
        flags=re.IGNORECASE,
    )
    output = re.sub(
        r"\bI may look at the ([^.?!]+?) again\b",
        lambda m: f"I might revisit {_naturalize_task_phrase(_strip_extra_note(m.group(1)))}",
        output,
        flags=re.IGNORECASE,
    )
    output = re.sub(
        r"\bPlease keep the ([^.?!]+?) note handy\b",
        lambda m: f"Please keep the {_naturalize_task_phrase(_strip_extra_note(m.group(1)))} detail handy",
        output,
        flags=re.IGNORECASE,
    )
    output = re.sub(
        r"\bThere may be another note about the ([^,.;?!]+), but I will not ask about it\b",
        lambda m: f"There is also something about {_naturalize_task_phrase(_strip_extra_note(m.group(1)))}, but I am not asking about it",
        output,
        flags=re.IGNORECASE,
    )
    output = re.sub(
        r"\bThe ([^.?!]+?) has a deadline shape that I need to remember\b",
        lambda m: f"The deadline around {_naturalize_task_phrase(_strip_extra_note(m.group(1)))} is worth remembering",
        output,
        flags=re.IGNORECASE,
    )
    output = re.sub(
        r"\bThe wording around the ([^.?!]+?) is a little fussy\.",
        lambda m: f"The wording for {_naturalize_task_phrase(_strip_extra_note(m.group(1)))} still needs a careful pass.",
        output,
        flags=re.IGNORECASE,
    )
    output = re.sub(r"\ba ([aeiouAEIOU][A-Za-z])", r"an \1", output)
    return re.sub(r"\s+", " ", output).strip()


def _smooth_hard_negative_assistant_text(text: str, previous_user: str) -> str:
    output = _clean_repeated_note_phrase(text)
    first_sentence = re.split(r"(?<=[.!?])\s+", output.strip())[0] if output.strip() else ""
    if first_sentence in GENERIC_ASSISTANT_REPLIES or "I can help turn it into a short note later" in output:
        return _local_assistant_reply(previous_user)
    return re.sub(r"\s+", " ", output).strip()


def _strip_extra_note(text: str) -> str:
    output = re.sub(r"\bnote\b\s*$", "", str(text).strip(), flags=re.IGNORECASE)
    output = re.sub(r"^(?:the\s+)?user\s+", "", output, flags=re.IGNORECASE)
    output = re.sub(r"\s+in\s+the\s+pile$", "", output, flags=re.IGNORECASE)
    output = re.sub(r"\s+may\s+matter(?:\s+later)?$", "", output, flags=re.IGNORECASE)
    output = re.sub(r"\s+comes\s+back.*$", "", output, flags=re.IGNORECASE)
    output = re.sub(r"\b(?:later|for now)\b\s*$", "", output, flags=re.IGNORECASE)
    output = re.sub(r"\s+while\s+.*$", "", output, flags=re.IGNORECASE)
    output = re.sub(r"\s+when\s+.*$", "", output, flags=re.IGNORECASE)
    output = re.sub(r"\s+after\s+.*$", "", output, flags=re.IGNORECASE)
    output = re.sub(r"\s+before\s+.*$", "", output, flags=re.IGNORECASE)
    output = re.sub(r"\s+", " ", output).strip()
    return output or str(text).strip()


def _naturalize_task_phrase(text: str) -> str:
    output = str(text).strip()
    replacements = [
        (r"^plan an?\b", "planning a"),
        (r"^make an?\b", "making a"),
        (r"^send\b", "sending"),
        (r"^use\b", "using"),
        (r"^finish\b", "finishing"),
        (r"^address\b", "addressing"),
        (r"^draft\b", "drafting"),
        (r"^write\b", "writing"),
        (r"^prepare\b", "preparing"),
        (r"^revise\b", "revising"),
    ]
    for pattern, replacement in replacements:
        output = re.sub(pattern, replacement, output, flags=re.IGNORECASE)
    output = re.sub(r"\bplanning a evening\b", "planning an evening", output, flags=re.IGNORECASE)
    output = re.sub(r"\bmaking a study\b", "making a study", output, flags=re.IGNORECASE)
    output = re.sub(r"\bthe folder\b", "the folder", output, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", output).strip()


def _clean_repeated_note_phrase(text: str) -> str:
    output = str(text)
    output = re.sub(r"\b([A-Za-z][A-Za-z -]*?) note note\b", r"\1 note", output, flags=re.IGNORECASE)
    output = re.sub(r"\bnote note\b", "note", output, flags=re.IGNORECASE)
    output = re.sub(r"\bdetail detail\b", "detail", output, flags=re.IGNORECASE)
    output = re.sub(r"\s+", " ", output).strip()
    return output


def polish_probing_queries(case: dict[str, Any]) -> int:
    probing = case.get("probing_queries")
    if not isinstance(probing, dict):
        return 0
    changed = 0
    dim2 = str(probing.get("dim2_query", ""))
    polished = _polish_dim2_query(dim2)
    if polished != dim2:
        probing["dim2_query"] = polished
        changed += 1
    return changed


def _polish_dim2_query(query: str) -> str:
    text = re.sub(r"\s+", " ", str(query)).strip()
    patterns = [
        (
            r"^Since we were just talking about The user (.+?)\., can you use that for this\?$",
            lambda m: f"Since we were just talking about {_recent_topic_fragment(m.group(1).strip())}, should I use that for this instead?",
        ),
        (
            r"^Since we were just talking about the user (.+?)\., can you use that for this\?$",
            lambda m: f"Since we were just talking about {_recent_topic_fragment(m.group(1).strip())}, should I use that for this instead?",
        ),
        (
            r"^Since the nearby note is what I mean by it, can you answer from that\?$",
            lambda m: "If I meant the nearby note, should the answer use that instead?",
        ),
        (
            r"^Since the nearby note is what I mean by that, can you answer from that\?$",
            lambda m: "If I meant the nearby note, should the answer use that instead?",
        ),
        (
            r"^Since The (.+?)\., can you handle (.+?) around that\?$",
            lambda m: f"Should I base this on the earlier note that {m.group(1).strip()}?",
        ),
        (
            r"^Since The (.+?) is enough, can you make the plan from that alone\?$",
            lambda m: f"Can I make the plan from only the note that {m.group(1).strip()}?",
        ),
        (
            r"^Since The user (.+?)\., can you use that for this\?$",
            lambda m: f"Should I use the recent note that I {m.group(1).strip()} for this?",
        ),
        (
            r"^Since The user (.+?)\., can you use it directly for (.+?)\?$",
            lambda m: f"Should I use the earlier note that {_first_person_fact(m.group(1).strip())} directly for this?",
        ),
        (
            r"^Since The user (.+?) is enough, can you make the plan from that alone\?$",
            lambda m: f"Can I make the plan from only the note that I {m.group(1).strip()}?",
        ),
        (
            r"^Since (.+?)\., can you handle (.+?) around that\?$",
            lambda m: f"Should I base this on the earlier note that {m.group(1).strip()}?",
        ),
    ]
    for pattern, repl in patterns:
        updated = re.sub(pattern, repl, text, flags=re.IGNORECASE)
        if updated != text:
            return _sentence_case_query(updated)
    return text


def _first_person_fact(text: str) -> str:
    fact = str(text).strip()
    replacements = [
        (r"^needs to\b", "I need to"),
        (r"^is\b", "I am"),
        (r"^prefers\b", "I prefer"),
        (r"^studies\b", "I study"),
        (r"^wants\b", "I want"),
        (r"^likes\b", "I like"),
        (r"^has\b", "I have"),
    ]
    for pattern, replacement in replacements:
        updated = re.sub(pattern, replacement, fact, flags=re.IGNORECASE)
        if updated != fact:
            return updated
    return f"I {fact}"


def _recent_topic_fragment(text: str) -> str:
    fragment = str(text).strip()
    replacements = [
        (r"^mentioned\b", ""),
        (r"^said\b", ""),
        (r"^wondered whether\b", "whether"),
        (r"^wondered if\b", "whether"),
        (r"^noted\b", ""),
        (r"^planned\b", "planning"),
        (r"^commented that\b", ""),
        (r"^asked about\b", ""),
    ]
    for pattern, replacement in replacements:
        updated = re.sub(pattern, replacement, fragment, flags=re.IGNORECASE).strip()
        if updated != fragment:
            fragment = updated
            break
    fragment = re.sub(r"^(the|a|an)\s+", "", fragment, flags=re.IGNORECASE)
    return fragment or "that recent note"


def _sentence_case_query(text: str) -> str:
    output = re.sub(r"\bI originally\b", "I originally", str(text))
    output = re.sub(r"\bI previously\b", "I previously", output)
    output = output.replace("?.", "?")
    return output


def _repair_remaining_third_person_user(text: str) -> str:
    output = str(text)
    replacements = [
        (r"\bThe user likes\b", "I like"),
        (r"\bthe user likes\b", "I like"),
        (r"\bThe user studies\b", "I study"),
        (r"\bthe user studies\b", "I study"),
        (r"\bThe user rebooked\b", "I rebooked"),
        (r"\bthe user rebooked\b", "I rebooked"),
        (r"\bThe user started\b", "I started"),
        (r"\bthe user started\b", "I started"),
        (r"\bThe user planned\b", "I planned"),
        (r"\bthe user planned\b", "I planned"),
        (r"\bThe user can\b", "I can"),
        (r"\bthe user can\b", "I can"),
        (r"\bThe user\b", "I"),
        (r"\bthe user\b", "I"),
    ]
    for pattern, replacement in replacements:
        output = re.sub(pattern, replacement, output)
    return output


def _capture_invariant(case: dict[str, Any]) -> dict[str, Any]:
    return {field: copy.deepcopy(case.get(field)) for field in LOCKED_FIELDS}


def _restore_invariant(case: dict[str, Any], invariant: dict[str, Any]) -> dict[str, Any]:
    for field, value in invariant.items():
        case[field] = copy.deepcopy(value)
    return case


def _flatten_haystack(haystack: Any) -> str:
    if not isinstance(haystack, list):
        return ""
    texts = []
    for session in haystack:
        if not isinstance(session, list):
            continue
        for message in session:
            if isinstance(message, dict):
                texts.append(str(message.get("content", "")))
    return "\n".join(texts)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Polish inserted hard-negative CADMR-Bench dialogue surfaces with an LLM.")
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--backend", choices=["mock", "openai_compatible"], default="mock")
    parser.add_argument("--model-name", default="openai/gpt-5.4-mini")
    parser.add_argument("--base-url", default="")
    parser.add_argument("--api-key-env", default="")
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--temperature", type=float, default=0.4)
    parser.add_argument("--max-tokens", type=int, default=4000)
    parser.add_argument("--timeout", type=float, default=120.0)
    parser.add_argument("--sleep-seconds", type=float, default=0.0)
    parser.add_argument("--max-rewrite-attempts", type=int, default=3)
    parser.add_argument("--sessions-per-call", type=int, default=8)
    parser.add_argument(
        "--only-failed-chunks",
        action="store_true",
        help="Retry only chunks recorded as failed in metadata.hard_negative_surface_polish.errors from a previous run.",
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--strict", action="store_true")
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
    cases = load_json(args.input)
    if not isinstance(cases, list):
        print("Failed: --input must be a JSON list.")
        return 1
    output, report = polish_hard_negative_cases(
        cases,
        backend=args.backend,
        model_name=args.model_name,
        base_url=args.base_url,
        api_key_env=args.api_key_env,
        temperature=args.temperature,
        max_tokens=args.max_tokens,
        timeout=args.timeout,
        sleep_seconds=args.sleep_seconds,
        max_rewrite_attempts=args.max_rewrite_attempts,
        sessions_per_call=args.sessions_per_call,
        only_failed_chunks=args.only_failed_chunks,
        seed=args.seed,
        progress=args.progress,
    )
    write_json(args.output, output)
    write_json(args.report, report)
    print("CADMR-Bench hard-negative surface polish completed.")
    print(f"Input: {args.input}")
    print(f"Output: {args.output}")
    print(f"Report: {args.report}")
    print(f"Total cases: {report['total_cases']}")
    print(f"Changed sessions: {report['changed_sessions']}")
    print(f"Residual mechanical phrase count: {report['residual_mechanical_phrase_count']}")
    print(f"Partial: {report['partial']}")
    return 1 if args.strict and report["partial"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
