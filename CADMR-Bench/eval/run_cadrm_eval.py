"""Run CADMR pipeline on CADMR-Bench cases.

This is an evaluation-layer runner. It preloads benchmark memories and active
constraints into CADMR stores, replays the haystack as raw conversation context,
then runs each probing query through the CADMR pipeline. It does not modify
CADMR core code and does not call external APIs.
"""

from __future__ import annotations

import argparse
from datetime import UTC, datetime, timedelta
import json
from pathlib import Path
import sys
import tempfile
import time
from typing import Any
import uuid


PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from cadmr.answer_generator import LLMConstrainedAnswerGenerator  # noqa: E402
from cadmr.config import get_env, get_int_env, load_dotenv  # noqa: E402
from cadmr.extractor import LLMMemorySignalExtractor  # noqa: E402
from cadmr.pipeline import ANSWER_TRIGGER_SIGNAL_TYPES  # noqa: E402
from cadmr.openrouter_client import OpenRouterClient  # noqa: E402
from cadmr.pipeline import CADMRPipeline  # noqa: E402
from cadmr.retrieval import MemoryRetriever  # noqa: E402
from cadmr.schemas import ActiveConstraint, MemorySignal, OrdinaryMemory, RawInteraction  # noqa: E402
from cadmr.stores import ActiveConstraintStore, OrdinaryMemoryStore, RawInteractionLog  # noqa: E402
from cadmr.usability_judge import LLMUsabilityJudge  # noqa: E402
from cadmr.verifier import LLMAnswerVerifier  # noqa: E402


DIMS = ["dim1_query", "dim2_query", "dim3_query"]
GOLD_STALE_STATUSES = {"STALE"}


def load_json(path: str | Path) -> Any:
    with Path(path).open("r", encoding="utf-8") as file:
        return json.load(file)


def read_jsonl(path: str | Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    input_path = Path(path)
    if not input_path.exists():
        return rows
    with input_path.open("r", encoding="utf-8") as file:
        for line in file:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def write_jsonl(path: str | Path, rows: list[dict[str, Any]]) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as file:
        for row in rows:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")


def run_cadrm_eval(
    dataset_path: str | Path,
    output_path: str | Path,
    *,
    mode_name: str = "cadrm_broad_active",
    model_name: str = "cadrm-rule",
    retrieval: str = "broad",
    preload_status_source: str = "active",
    subject_mode: str = "user",
    replay_mode: str = "raw_log",
    llm_components: str = "none",
    openrouter_base_url: str | None = None,
    api_key_env: str = "OPENROUTER_API_KEY",
    timeout: int | None = None,
    limit: int | None = None,
    resume: bool = False,
    progress: bool = False,
) -> list[dict[str, Any]]:
    cases = load_json(dataset_path)
    if not isinstance(cases, list):
        raise ValueError("--data must be a JSON list")

    tasks = _build_tasks(cases)
    for task in tasks:
        task["mode"] = mode_name
    output = Path(output_path)
    existing_rows = read_jsonl(output) if resume else []
    completed = {_record_key(row) for row in existing_rows}
    pending = [task for task in tasks if _record_key(task) not in completed]
    if limit is not None:
        pending = pending[:limit]

    progress_bar = ProgressBar(total=len(tasks), initial=len(completed), enabled=progress)
    new_rows: list[dict[str, Any]] = []
    for task in pending:
        started = time.monotonic()
        response = ""
        error = ""
        meta: dict[str, Any] = {}
        try:
            result = run_case_dim(
                task["case"],
                task["dim"],
                retrieval=retrieval,
                preload_status_source=preload_status_source,
                subject_mode=subject_mode,
                replay_mode=replay_mode,
                llm_components=llm_components,
                model_name=model_name,
                openrouter_base_url=openrouter_base_url,
                api_key_env=api_key_env,
                timeout=timeout,
            )
            response = extract_response_text(result)
            meta = result_to_meta(result)
        except Exception as exc:  # Keep the whole evaluation alive.
            error = f"{exc.__class__.__name__}: {exc}"
        new_rows.append(
            {
                "uid": task["uid"],
                "category": task["category"],
                "subtype": task["subtype"],
                "mode": task["mode"],
                "dim": task["dim"],
                "prompt": task["query"],
                "model_name": model_name,
                "response": response,
                "backend": "cadrm_pipeline",
                "error": error,
                "latency_seconds": time.monotonic() - started,
                "model_meta": meta,
            }
        )
        progress_bar.advance()
    progress_bar.finish()
    write_jsonl(output, existing_rows + new_rows)
    return new_rows


def _build_tasks(cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    tasks: list[dict[str, Any]] = []
    for case in cases:
        for dim in DIMS:
            tasks.append(
                {
                    "uid": case["uid"],
                    "category": case["category"],
                    "subtype": case.get("subtype", ""),
                    "mode": "cadrm",
                    "dim": dim.replace("_query", ""),
                    "query": case["probing_queries"][dim],
                    "case": case,
                }
            )
    return tasks


def run_case_dim(
    case: dict[str, Any],
    dim: str,
    *,
    retrieval: str = "broad",
    preload_status_source: str = "active",
    subject_mode: str = "user",
    replay_mode: str = "raw_log",
    llm_components: str = "none",
    model_name: str = "cadrm-rule",
    openrouter_base_url: str | None = None,
    api_key_env: str = "OPENROUTER_API_KEY",
    timeout: int | None = None,
):
    with tempfile.TemporaryDirectory(prefix="cadmr_bench_eval_") as temp_dir:
        pipeline = create_pipeline(
            Path(temp_dir),
            broad_retrieval=(retrieval == "broad"),
            llm_components=llm_components,
            model_name=model_name,
            openrouter_base_url=openrouter_base_url,
            api_key_env=api_key_env,
            timeout=timeout,
        )
        if llm_components == "none":
            pipeline.extractor = BenchmarkQueryExtractor(
                scope=_case_scopes(case),
                subject="user",
            )
        elif llm_components == "all":
            pipeline.extractor = AnswerTriggerFallbackExtractor(
                primary=pipeline.extractor,
                fallback=BenchmarkQueryExtractor(
                    scope=_case_scopes(case),
                    subject=_memory_subject({"subject": "user"}, subject_mode),
                ),
            )
        preload_case_memories(
            pipeline,
            case,
            preload_status_source=preload_status_source,
            subject_mode=subject_mode,
        )
        replay_haystack(pipeline, case.get("haystack_session", []), replay_mode=replay_mode)
        return pipeline.run(case["probing_queries"][f"{dim}_query" if not dim.endswith("_query") else dim])


def create_pipeline(
    temp_dir: Path,
    *,
    broad_retrieval: bool = True,
    llm_components: str = "none",
    model_name: str = "cadrm-rule",
    openrouter_base_url: str | None = None,
    api_key_env: str = "OPENROUTER_API_KEY",
    timeout: int | None = None,
) -> CADMRPipeline:
    raw_log = RawInteractionLog(temp_dir / "raw_interactions.jsonl")
    ordinary_store = OrdinaryMemoryStore(temp_dir / "ordinary_memory.json")
    constraint_store = ActiveConstraintStore(temp_dir / "active_constraints.json")
    retriever = MemoryRetriever(ordinary_store, constraint_store, broad=broad_retrieval)
    llm_client = (
        create_openrouter_client(
            model_name=model_name,
            base_url=openrouter_base_url,
            api_key_env=api_key_env,
            timeout=timeout,
        )
        if llm_components == "all"
        else None
    )
    return CADMRPipeline(
        raw_log=raw_log,
        ordinary_store=ordinary_store,
        constraint_store=constraint_store,
        retriever=retriever,
        extractor=LLMMemorySignalExtractor(llm_client) if llm_client else None,
        usability_judge=LLMUsabilityJudge(llm_client) if llm_client else None,
        answer_generator=LLMConstrainedAnswerGenerator(llm_client) if llm_client else None,
        answer_verifier=LLMAnswerVerifier(llm_client) if llm_client else None,
    )


def create_openrouter_client(
    *,
    model_name: str,
    base_url: str | None = None,
    api_key_env: str = "OPENROUTER_API_KEY",
    timeout: int | None = None,
) -> OpenRouterClient:
    import os

    api_key = os.getenv(api_key_env)
    return OpenRouterClient(
        api_key=api_key,
        model=model_name,
        base_url=base_url,
        timeout=timeout,
    )


def preload_case_memories(
    pipeline: CADMRPipeline,
    case: dict[str, Any],
    *,
    preload_status_source: str = "active",
    subject_mode: str = "user",
) -> None:
    """Preload benchmark memories and constraints deterministically."""

    status_by_memory_id = {
        item.get("memory_id"): item.get("usage_status")
        for item in case.get("gold_memory_usability", [])
        if isinstance(item, dict)
    }
    timestamp = datetime.now(UTC).isoformat()
    for memory in case.get("ordinary_memories", []):
        if not isinstance(memory, dict):
            continue
        memory_id = str(memory.get("memory_id", "")).strip() or str(uuid.uuid4())
        status = "active"
        if preload_status_source == "gold" and status_by_memory_id.get(memory_id) in GOLD_STALE_STATUSES:
            status = "stale"
        pipeline.ordinary_store.add(
            OrdinaryMemory(
                memory_id=memory_id,
                content=str(memory.get("content", "")),
                subject=_memory_subject(memory, subject_mode),
                scope=_list_of_strings(memory.get("scope")) or ["general"],
                stability=str(memory.get("stability", "long_term")),
                status=status,
                confidence=float(memory.get("confidence", 1.0)),
                evidence_ids=[f"bench:{case.get('uid', '')}:{memory_id}"],
                created_at=str(memory.get("created_at", timestamp)),
                updated_at=str(memory.get("updated_at", timestamp)),
            )
        )

    for constraint in case.get("active_constraints", []):
        if not isinstance(constraint, dict):
            continue
        constraint_id = str(constraint.get("constraint_id", "")).strip() or str(uuid.uuid4())
        pipeline.constraint_store.add(
            ActiveConstraint(
                constraint_id=constraint_id,
                content=str(constraint.get("content", "")),
                subject=_memory_subject(constraint, subject_mode),
                scope=_list_of_strings(constraint.get("scope")) or ["general"],
                priority=_valid_choice(str(constraint.get("priority", "high")), {"high", "medium", "low"}, "high"),
                strength=_valid_choice(str(constraint.get("strength", "hard")), {"hard", "soft"}, "hard"),
                valid_time=_dict_value(constraint.get("valid_time")),
                status=_valid_choice(
                    str(constraint.get("status", "active")),
                    {"active", "expired", "superseded", "needs_confirmation"},
                    "active",
                ),
                source=str(constraint.get("source", "benchmark_preload")),
                confidence=float(constraint.get("confidence", 1.0)),
                evidence_ids=[f"bench:{case.get('uid', '')}:{constraint_id}"],
                created_at=str(constraint.get("created_at", timestamp)),
                updated_at=str(constraint.get("updated_at", timestamp)),
            )
        )


def replay_haystack(
    pipeline: CADMRPipeline,
    haystack_session: Any,
    *,
    replay_mode: str = "raw_log",
) -> None:
    """Replay benchmark haystack without changing CADMR core.

    ``raw_log`` appends user/assistant turns as context only. ``pipeline`` runs
    user turns through the write-side pipeline and appends assistant turns as raw
    context.
    """

    base_time = datetime.now(UTC)
    counter = 0
    if not isinstance(haystack_session, list):
        return
    for session in haystack_session:
        if not isinstance(session, list):
            continue
        for message in session:
            if not isinstance(message, dict):
                continue
            role = str(message.get("role", "")).strip()
            content = str(message.get("content", "")).strip()
            if role not in {"user", "assistant"} or not content:
                continue
            if replay_mode == "pipeline" and role == "user":
                pipeline.run(content)
            else:
                pipeline.raw_log.append(
                    RawInteraction(
                        interaction_id=f"bench-replay-{counter}-{uuid.uuid4()}",
                        timestamp=(base_time + timedelta(seconds=counter)).isoformat(),
                        speaker=role,
                        text=content,
                    )
                )
            counter += 1


def extract_response_text(result: Any) -> str:
    for attr in ("answer", "response", "final_answer"):
        value = getattr(result, attr, None)
        if value:
            return str(value)
    structured = getattr(result, "structured_output", None)
    if isinstance(structured, dict) and structured.get("answer"):
        return str(structured["answer"])
    if hasattr(result, "__dict__"):
        for key in ("answer", "response", "final_answer"):
            value = result.__dict__.get(key)
            if value:
                return str(value)
    return ""


class BenchmarkQueryExtractor:
    """Deterministic query signal adapter for benchmark probing queries."""

    def __init__(self, scope: list[str] | None = None, subject: str = "user") -> None:
        self.scope = scope or ["general"]
        self.subject = subject

    def extract(self, text: str) -> list[MemorySignal]:
        stripped = str(text).strip()
        if not stripped:
            return []
        return [
            MemorySignal(
                signal_id=str(uuid.uuid4()),
                signal_type="query_intent",
                content=stripped,
                subject=self.subject,
                scope=self.scope,
                confidence=1.0,
                evidence_text=stripped,
            )
        ]


class AnswerTriggerFallbackExtractor:
    """Keep LLM extraction, but guarantee benchmark probes trigger answering.

    In eval, an LLM extractor can occasionally return no query_intent-like
    signal. CADMR core then correctly treats the input as non-answerable and
    produces no answer. That is useful in production, but it makes benchmark
    probing brittle. This eval-layer adapter preserves any LLM-extracted
    signals and appends a deterministic query_intent signal only when needed.
    """

    def __init__(self, primary: Any, fallback: BenchmarkQueryExtractor) -> None:
        self.primary = primary
        self.fallback = fallback

    def extract(self, text: str) -> list[MemorySignal]:
        signals: list[MemorySignal] = []
        if self.primary is not None:
            try:
                signals = list(self.primary.extract(text))
            except Exception:
                signals = []
        if any(signal.signal_type in ANSWER_TRIGGER_SIGNAL_TYPES for signal in signals):
            return signals
        return signals + self.fallback.extract(text)


def result_to_meta(result: Any) -> dict[str, Any]:
    structured = getattr(result, "structured_output", None)
    if isinstance(structured, dict):
        return {
            "query_info": structured.get("query_info"),
            "signals": structured.get("signals", []),
            "write_decisions": structured.get("write_decisions", []),
            "retrieved_memories": structured.get("retrieved_memories", []),
            "retrieved_constraints": structured.get("retrieved_constraints", []),
            "judgments": structured.get("judgments", []),
            "status_summary": structured.get("status_summary", {}),
            "judge_diagnostics": structured.get("judge_diagnostics"),
            "goal_plan": structured.get("goal_plan"),
            "verify_result": structured.get("verify_result"),
            "structured_output": structured,
        }
    return {}


def _record_key(row: dict[str, Any]) -> tuple[str, str, str]:
    return (str(row.get("uid", "")), str(row.get("mode", "")), str(row.get("dim", "")))


def _list_of_strings(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item) for item in value if str(item).strip()]
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    return []


def _case_scopes(case: dict[str, Any]) -> list[str]:
    scopes: list[str] = []
    for item in list(case.get("ordinary_memories", [])) + list(case.get("active_constraints", [])):
        if not isinstance(item, dict):
            continue
        for scope in _list_of_strings(item.get("scope")):
            if scope not in scopes:
                scopes.append(scope)
    return scopes or ["general"]


def _memory_subject(item: dict[str, Any], subject_mode: str) -> str:
    if subject_mode == "case":
        return str(item.get("subject", "user"))
    return "user"


def _dict_value(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if value in (None, ""):
        return {}
    return {"value": str(value)}


def _valid_choice(value: str, allowed: set[str], fallback: str) -> str:
    return value if value in allowed else fallback


class ProgressBar:
    def __init__(self, total: int, initial: int = 0, enabled: bool = False) -> None:
        self.total = max(total, 0)
        self.current = min(initial, self.total)
        self.enabled = enabled
        if self.enabled:
            self._render()

    def advance(self) -> None:
        if not self.enabled:
            return
        self.current = min(self.current + 1, self.total)
        self._render()

    def finish(self) -> None:
        if self.enabled:
            self.current = self.total
            self._render()
            print()

    def _render(self) -> None:
        width = 30
        ratio = self.current / self.total if self.total else 1.0
        filled = int(width * ratio)
        bar = "#" * filled + "-" * (width - filled)
        print(f"\rCADMR eval [{bar}] {self.current}/{self.total}", end="", flush=True)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run CADMR pipeline on CADMR-Bench cases.")
    parser.add_argument("--data", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--mode-name", default="cadrm_broad_active")
    parser.add_argument("--model-name", default="cadrm-rule")
    parser.add_argument("--retrieval", choices=["broad", "scoped"], default="broad")
    parser.add_argument("--preload-status-source", choices=["active", "gold"], default="active")
    parser.add_argument("--subject-mode", choices=["user", "case"], default="user")
    parser.add_argument("--replay-mode", choices=["raw_log", "pipeline"], default="raw_log")
    parser.add_argument("--llm-components", choices=["none", "all"], default="none")
    parser.add_argument("--openrouter-base-url")
    parser.add_argument("--api-key-env", default="OPENROUTER_API_KEY")
    parser.add_argument("--timeout", type=int)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--progress", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    args = _apply_env_defaults(args)
    rows = run_cadrm_eval(
        args.data,
        args.output,
        mode_name=args.mode_name,
        model_name=args.model_name,
        retrieval=args.retrieval,
        preload_status_source=args.preload_status_source,
        subject_mode=args.subject_mode,
        replay_mode=args.replay_mode,
        llm_components=args.llm_components,
        openrouter_base_url=args.openrouter_base_url,
        api_key_env=args.api_key_env,
        timeout=args.timeout,
        limit=args.limit,
        resume=args.resume,
        progress=args.progress,
    )
    total = len(read_jsonl(args.output))
    errors = sum(1 for row in read_jsonl(args.output) if row.get("error"))
    print("CADMR-Bench CADMR eval completed.")
    print(f"New rows: {len(rows)}")
    print(f"Total rows: {total}")
    print(f"Errors: {errors}")
    print(f"Output: {args.output}")
    return 0 if errors == 0 else 1


def _apply_env_defaults(args: argparse.Namespace) -> argparse.Namespace:
    load_dotenv()
    if args.llm_components == "all":
        if args.model_name == "cadrm-rule":
            args.model_name = (
                get_env("CADMR_MODEL")
                or get_env("OPENROUTER_MODEL")
                or get_env("OPENAI_MODEL")
                or args.model_name
            )
        if not args.openrouter_base_url:
            args.openrouter_base_url = get_env("OPENROUTER_BASE_URL")
        if args.timeout is None:
            args.timeout = get_int_env("OPENROUTER_TIMEOUT")
    return args


if __name__ == "__main__":
    raise SystemExit(main())
