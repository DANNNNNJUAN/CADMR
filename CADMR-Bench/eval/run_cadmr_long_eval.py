"""Run current five-state CADMR on adapted Long histories.

Each history is ingested once through the CADMR write path. The resulting raw
interaction, ordinary-memory, and active-constraint stores are cached. Every
probe receives an independent rehydration of that same pre-probe snapshot.
Scorer-only gold fields are never read or preloaded.
"""

from __future__ import annotations

import argparse
from datetime import UTC, datetime, timedelta
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import time
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import run_cadrm_eval as base_runner  # noqa: E402
from cadmr.config import get_env, get_int_env, load_dotenv  # noqa: E402
from cadmr.schemas import ActiveConstraint, OrdinaryMemory, RawInteraction  # noqa: E402


DIMS = ("dim1", "dim2", "dim3")
SNAPSHOT_SCHEMA = "CADMR-LONG-HISTORY-SNAPSHOT-v2"
BANNED_MODEL_INPUT_KEYS = {
    "factor",
    "factors",
    "usage_state",
    "usage_status",
    "policy",
    "gold_behavior",
    "gold_memory_usability",
    "action_envelope",
    "rubric",
    "rubrics",
}


def load_cases(path: str | Path) -> list[dict[str, Any]]:
    value = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(value, list) or any(not isinstance(row, dict) for row in value):
        raise ValueError("--data must be a JSON list of objects")
    return value


def run_cadmr_long_eval(
    data_path: str | Path,
    output_path: str | Path,
    *,
    cache_dir: str | Path,
    mode_name: str = "cadrm",
    model_name: str = "cadrm-rule",
    retrieval: str = "broad",
    subject_mode: str = "case",
    llm_components: str = "none",
    openrouter_base_url: str | None = None,
    api_key_env: str = "OPENROUTER_API_KEY",
    timeout: int | None = None,
    limit_histories: int | None = None,
    resume: bool = False,
    progress: bool = False,
) -> list[dict[str, Any]]:
    cases = load_cases(data_path)
    if limit_histories is not None:
        cases = cases[:limit_histories]
    output = Path(output_path)
    existing = base_runner.read_jsonl(output) if resume else []
    completed = {base_runner._record_key(row) for row in existing}
    cache_root = Path(cache_dir)
    cache_root.mkdir(parents=True, exist_ok=True)
    progress_bar = base_runner.ProgressBar(total=len(cases) * 3, initial=len(completed), enabled=progress)

    new_rows: list[dict[str, Any]] = []
    for case in cases:
        pending_dims = [
            dim for dim in DIMS if (str(case["uid"]), mode_name, dim) not in completed
        ]
        if not pending_dims:
            continue
        snapshot = load_or_build_history_snapshot(
            case,
            cache_root=cache_root,
            model_name=model_name,
            retrieval=retrieval,
            subject_mode=subject_mode,
            llm_components=llm_components,
            openrouter_base_url=openrouter_base_url,
            api_key_env=api_key_env,
            timeout=timeout,
        )
        snapshot_sha = _sha256_json(snapshot)
        for dim in pending_dims:
            started = time.monotonic()
            response = ""
            error = ""
            meta: dict[str, Any] = {}
            try:
                result = run_probe_from_snapshot(
                    case,
                    dim,
                    snapshot,
                    model_name=model_name,
                    retrieval=retrieval,
                    subject_mode=subject_mode,
                    llm_components=llm_components,
                    openrouter_base_url=openrouter_base_url,
                    api_key_env=api_key_env,
                    timeout=timeout,
                )
                response = base_runner.extract_response_text(result)
                meta = base_runner.result_to_meta(result)
                meta["history_snapshot_sha256"] = snapshot_sha
                meta["history_replay_count"] = 1
                meta["probe_snapshot_isolated"] = True
            except Exception as exc:  # Keep smoke runs inspectable.
                error = f"{exc.__class__.__name__}: {exc}"
            new_rows.append(
                {
                    "uid": str(case["uid"]),
                    "category": str(case.get("category", "")),
                    "subtype": str(case.get("subtype", "")),
                    "mode": mode_name,
                    "dim": dim,
                    "prompt": str(case["probing_queries"][f"{dim}_query"]),
                    "model_name": model_name,
                    "response": response,
                    "backend": "cadrm_long_snapshot_pipeline",
                    "error": error,
                    "latency_seconds": time.monotonic() - started,
                    "model_meta": meta,
                }
            )
            progress_bar.advance()
    progress_bar.finish()
    base_runner.write_jsonl(output, existing + new_rows)
    return new_rows


def load_or_build_history_snapshot(
    case: dict[str, Any],
    *,
    cache_root: Path,
    model_name: str,
    retrieval: str,
    subject_mode: str,
    llm_components: str,
    openrouter_base_url: str | None,
    api_key_env: str,
    timeout: int | None,
) -> dict[str, Any]:
    contract = _snapshot_contract(case, model_name, retrieval, subject_mode, llm_components)
    cache_path = cache_root / f"{_safe_name(str(case['uid']))}.json"
    if cache_path.exists():
        cached = json.loads(cache_path.read_text(encoding="utf-8"))
        if cached.get("contract") == contract:
            _assert_no_gold_keys(cached.get("model_state", {}))
            return cached
    snapshot = build_history_snapshot(
        case,
        model_name=model_name,
        retrieval=retrieval,
        subject_mode=subject_mode,
        llm_components=llm_components,
        openrouter_base_url=openrouter_base_url,
        api_key_env=api_key_env,
        timeout=timeout,
    )
    cache_path.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return snapshot


def build_history_snapshot(
    case: dict[str, Any],
    *,
    model_name: str,
    retrieval: str,
    subject_mode: str,
    llm_components: str,
    openrouter_base_url: str | None,
    api_key_env: str,
    timeout: int | None,
) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="cadmr_long_ingest_") as temp_dir:
        pipeline = base_runner.create_pipeline(
            Path(temp_dir),
            broad_retrieval=(retrieval == "broad"),
            llm_components=llm_components,
            model_name=model_name,
            openrouter_base_url=openrouter_base_url,
            api_key_env=api_key_env,
            timeout=timeout,
        )
        replay_visible_history_once(
            pipeline,
            case.get("haystack_session", []),
            case.get("session_timestamps", []),
        )
        model_state = {
            "raw_interactions": [row.model_dump(mode="json") for row in pipeline.raw_log.list_all()],
            "ordinary_memories": [row.model_dump(mode="json") for row in pipeline.ordinary_store.list_all()],
            "active_constraints": [row.model_dump(mode="json") for row in pipeline.constraint_store.list_all()],
        }
    _assert_no_gold_keys(model_state)
    return {
        "schema_version": SNAPSHOT_SCHEMA,
        "contract": _snapshot_contract(case, model_name, retrieval, subject_mode, llm_components),
        "model_state": model_state,
        "audit": {
            "history_replay_count": 1,
            "source_sessions": len(case.get("haystack_session", [])),
            "source_messages": sum(len(session) for session in case.get("haystack_session", [])),
            "gold_fields_read": 0,
            "gold_fields_preloaded": 0,
        },
    }


def replay_visible_history_once(
    pipeline: Any,
    haystack_session: Any,
    session_timestamps: Any,
) -> None:
    if not isinstance(haystack_session, list):
        raise ValueError("haystack_session must be a list")
    if not isinstance(session_timestamps, list) or len(session_timestamps) != len(haystack_session):
        raise ValueError("session_timestamps must align one-to-one with haystack_session")
    message_index = 0
    for session_index, session in enumerate(haystack_session):
        if not isinstance(session, list):
            raise ValueError("each haystack session must be a list")
        session_time = _parse_timestamp(str(session_timestamps[session_index]))
        for turn_index, message in enumerate(session):
            if not isinstance(message, dict):
                continue
            role = str(message.get("role", "")).strip()
            content = str(message.get("content", "")).strip()
            if role not in {"user", "assistant"} or not content:
                continue
            timestamp = (session_time + timedelta(microseconds=turn_index)).isoformat()
            interaction_digest = hashlib.sha256(
                f"{message_index}\0{timestamp}\0{role}\0{content}".encode("utf-8")
            ).hexdigest()[:16]
            interaction = RawInteraction(
                interaction_id=f"long-replay-{message_index}-{interaction_digest}",
                timestamp=timestamp,
                speaker=role,
                text=content,
            )
            pipeline.raw_log.append(interaction)
            if role == "user":
                _run_write_path_only(pipeline, content, interaction)
            message_index += 1


def _run_write_path_only(pipeline: Any, content: str, interaction: RawInteraction) -> None:
    signals = pipeline.extractor.extract(content)
    decisions = pipeline.write_gate.decide_many(signals)
    for signal, decision in zip(signals, decisions, strict=True):
        if decision.decision == "WRITE_TO_ORDINARY_MEMORY":
            pipeline.ordinary_store.add(pipeline._signal_to_ordinary_memory(signal, interaction))
        elif decision.decision == "WRITE_TO_ACTIVE_CONSTRAINT":
            pipeline.constraint_store.add(pipeline._signal_to_active_constraint(signal, interaction))


def run_probe_from_snapshot(
    case: dict[str, Any],
    dim: str,
    snapshot: dict[str, Any],
    *,
    model_name: str,
    retrieval: str,
    subject_mode: str,
    llm_components: str,
    openrouter_base_url: str | None,
    api_key_env: str,
    timeout: int | None,
) -> Any:
    before = _sha256_json(snapshot)
    with tempfile.TemporaryDirectory(prefix="cadmr_long_probe_") as temp_dir:
        pipeline = base_runner.create_pipeline(
            Path(temp_dir),
            broad_retrieval=(retrieval == "broad"),
            llm_components=llm_components,
            model_name=model_name,
            openrouter_base_url=openrouter_base_url,
            api_key_env=api_key_env,
            timeout=timeout,
        )
        restore_snapshot(pipeline, snapshot)
        if llm_components == "none":
            pipeline.extractor = base_runner.BenchmarkQueryExtractor(
                scope=base_runner._case_scopes({"ordinary_memories": snapshot["model_state"]["ordinary_memories"]}),
                subject=base_runner._memory_subject({"subject": str(case["uid"])}, subject_mode),
            )
        else:
            pipeline.extractor = base_runner.AnswerTriggerFallbackExtractor(
                primary=pipeline.extractor,
                fallback=base_runner.BenchmarkQueryExtractor(subject=str(case["uid"])),
            )
        result = pipeline.run(str(case["probing_queries"][f"{dim}_query"]))
    if _sha256_json(snapshot) != before:
        raise RuntimeError("probe mutated the cached history snapshot")
    return result


def restore_snapshot(pipeline: Any, snapshot: dict[str, Any]) -> None:
    _assert_no_gold_keys(snapshot.get("model_state", {}))
    state = snapshot["model_state"]
    for row in state.get("raw_interactions", []):
        pipeline.raw_log.append(RawInteraction.model_validate(row))
    for row in state.get("ordinary_memories", []):
        pipeline.ordinary_store.add(OrdinaryMemory.model_validate(row))
    for row in state.get("active_constraints", []):
        pipeline.constraint_store.add(ActiveConstraint.model_validate(row))


def _snapshot_contract(
    case: dict[str, Any], model_name: str, retrieval: str, subject_mode: str, llm_components: str
) -> dict[str, Any]:
    visible = {
        "uid": case.get("uid"),
        "category": case.get("category"),
        "subtype": case.get("subtype"),
        "haystack_session": case.get("haystack_session"),
        "session_timestamps": case.get("session_timestamps"),
        "probing_queries": case.get("probing_queries"),
    }
    return {
        "schema_version": SNAPSHOT_SCHEMA,
        "uid": str(case.get("uid", "")),
        "model_visible_sha256": _sha256_json(visible),
        "model_name": model_name,
        "retrieval": retrieval,
        "subject_mode": subject_mode,
        "llm_components": llm_components,
        "gold_to_model_input": "FORBIDDEN",
    }


def _assert_no_gold_keys(value: Any, path: str = "model_state") -> None:
    if isinstance(value, dict):
        for key, nested in value.items():
            lowered = str(key).casefold()
            if lowered in BANNED_MODEL_INPUT_KEYS:
                raise ValueError(f"gold-derived key leaked into {path}: {key}")
            _assert_no_gold_keys(nested, f"{path}.{key}")
    elif isinstance(value, list):
        for index, nested in enumerate(value):
            _assert_no_gold_keys(nested, f"{path}[{index}]")


def _sha256_json(value: Any) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _safe_name(value: str) -> str:
    return "".join(char if char.isalnum() or char in {"-", "_"} else "_" for char in value)


def _parse_timestamp(value: str) -> datetime:
    normalized = value.replace("Z", "+00:00")
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run current five-state CADMR on Long histories.")
    parser.add_argument("--data", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--cache-dir", required=True)
    parser.add_argument("--mode-name", default="cadrm")
    parser.add_argument("--model-name", default="cadrm-rule")
    parser.add_argument("--retrieval", choices=["broad", "scoped"], default="broad")
    parser.add_argument("--subject-mode", choices=["user", "case"], default="case")
    parser.add_argument("--llm-components", choices=["none", "all"], default="none")
    parser.add_argument("--openrouter-base-url")
    parser.add_argument("--api-key-env", default="OPENROUTER_API_KEY")
    parser.add_argument("--timeout", type=int)
    parser.add_argument("--limit-histories", type=int)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--progress", action="store_true")
    return parser.parse_args(argv)


def _apply_env_defaults(args: argparse.Namespace) -> argparse.Namespace:
    load_dotenv()
    if args.llm_components == "all":
        if args.model_name == "cadrm-rule":
            args.model_name = get_env("CADMR_MODEL") or get_env("OPENROUTER_MODEL") or args.model_name
        if not args.openrouter_base_url:
            args.openrouter_base_url = get_env("OPENROUTER_BASE_URL")
        if args.timeout is None:
            args.timeout = get_int_env("OPENROUTER_TIMEOUT")
    return args


def main(argv: list[str] | None = None) -> int:
    args = _apply_env_defaults(parse_args(argv))
    rows = run_cadmr_long_eval(
        args.data,
        args.output,
        cache_dir=args.cache_dir,
        mode_name=args.mode_name,
        model_name=args.model_name,
        retrieval=args.retrieval,
        subject_mode=args.subject_mode,
        llm_components=args.llm_components,
        openrouter_base_url=args.openrouter_base_url,
        api_key_env=args.api_key_env,
        timeout=args.timeout,
        limit_histories=args.limit_histories,
        resume=args.resume,
        progress=args.progress,
    )
    all_rows = base_runner.read_jsonl(args.output)
    errors = sum(bool(row.get("error")) for row in all_rows)
    print("CADMR Long-history smoke evaluation completed.")
    print(f"New rows: {len(rows)}")
    print(f"Total rows: {len(all_rows)}")
    print(f"Errors: {errors}")
    print(f"Output: {args.output}")
    return 0 if errors == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
