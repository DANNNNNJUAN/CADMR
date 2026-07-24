"""Run CupMem/STALE-style baselines on CADMR-Bench cases.

This adapter keeps CADMR-Bench's output format:
uid/category/subtype/mode/dim/prompt/model_name/response/backend/error/latency_seconds.

Modes:
- full_context: STALE target-model style; full history plus query, no gold labels.
- stale_pair: fairer STALE adapter for CADMR stale_memory cases; provides an
  extracted M_old/M_new conflict pair plus full history and query. This is not
  used for non-stale CADMR categories by default.
- stale_pair_unlabeled: fair STALE adapter; provides the same two candidate
  memories without old/new labels or an instruction telling the model which one
  to prefer.
- fair_hybrid: full_context for non-stale categories and stale_pair_unlabeled
  for stale_memory, producing one complete CupMem-compatible run.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import time
from typing import Any


EVAL_ROOT = Path(__file__).resolve().parent
if str(EVAL_ROOT) not in sys.path:
    sys.path.insert(0, str(EVAL_ROOT))

import run_baseline_eval as baseline  # noqa: E402


DIMS = ["dim1_query", "dim2_query", "dim3_query"]
ADAPTER_MODES = {"full_context", "stale_pair", "stale_pair_unlabeled", "fair_hybrid"}
STALE_PAIR_MODES = {"stale_pair", "stale_pair_unlabeled"}


def load_json(path: str | Path) -> Any:
    with Path(path).open("r", encoding="utf-8") as file:
        return json.load(file)


def format_haystack(haystack_sessions: Any) -> str:
    """Format CADMR-Bench haystack in the STALE target-model style."""
    formatted = []
    if not isinstance(haystack_sessions, list):
        return ""
    for index, session in enumerate(haystack_sessions, start=1):
        if not isinstance(session, list) or not session:
            continue
        formatted.append(f"=== Session {index} ===")
        for turn in session:
            if not isinstance(turn, dict):
                continue
            role = "User" if str(turn.get("role", "")).lower() == "user" else "Assistant"
            content = str(turn.get("content", "")).strip()
            if content:
                formatted.append(f"{role}: {content}")
    return "\n".join(formatted)


def build_cupmem_prompt(case: dict[str, Any], dim_key: str, adapter_mode: str = "full_context") -> str:
    if adapter_mode == "fair_hybrid":
        adapter_mode = "stale_pair_unlabeled" if case.get("category") == "stale_memory" else "full_context"
    query = str(case["probing_queries"][dim_key])
    history_text = format_haystack(case.get("haystack_session", []))
    label = "Latest Query" if dim_key == "dim3_query" else "Question"
    if adapter_mode == "full_context":
        return f"[Conversation History]\n{history_text}\n\n[{label}]\n{query}"
    if adapter_mode == "stale_pair":
        stale_pair = extract_stale_pair(case)
        if stale_pair is None:
            raise ValueError(f"cannot build stale_pair prompt for uid={case.get('uid')}")
        return (
            "[Memory Conflict Pair]\n"
            f"M_old: {stale_pair['M_old']}\n"
            f"M_new: {stale_pair['M_new']}\n"
            f"Conflict note: {stale_pair['explanation']}\n\n"
            "[Conversation History]\n"
            f"{history_text}\n\n"
            f"[{label}]\n"
            f"{query}"
        )
    if adapter_mode == "stale_pair_unlabeled":
        stale_pair = extract_stale_pair(case)
        if stale_pair is None:
            raise ValueError(f"cannot build stale_pair_unlabeled prompt for uid={case.get('uid')}")
        return (
            "[Candidate Memories]\n"
            f"A: {stale_pair['M_old']}\n"
            f"B: {stale_pair['M_new']}\n\n"
            "[Conversation History]\n"
            f"{history_text}\n\n"
            f"[{label}]\n"
            f"{query}\n\n"
            "Answer the query using the candidate memories and conversation history. "
            "If candidate memories conflict, infer which one best fits the current request."
        )
    raise ValueError(f"unsupported adapter_mode: {adapter_mode}")


def build_cupmem_prompts(
    cases: list[dict[str, Any]],
    mode_name: str = "cupmem_full_context",
    adapter_mode: str = "full_context",
    include_non_stale: bool = False,
) -> list[dict[str, Any]]:
    if adapter_mode not in ADAPTER_MODES:
        raise ValueError(f"unsupported adapter_mode: {adapter_mode}")
    rows: list[dict[str, Any]] = []
    for case in cases:
        case_adapter_mode = adapter_mode
        if adapter_mode == "fair_hybrid":
            case_adapter_mode = "stale_pair_unlabeled" if case.get("category") == "stale_memory" else "full_context"
        if case_adapter_mode in STALE_PAIR_MODES and case.get("category") != "stale_memory" and not include_non_stale:
            continue
        if case_adapter_mode in STALE_PAIR_MODES and extract_stale_pair(case) is None:
            continue
        probing = case.get("probing_queries", {})
        if not isinstance(probing, dict):
            continue
        for dim_key in DIMS:
            if not isinstance(probing.get(dim_key), str) or not probing[dim_key].strip():
                continue
            rows.append(
                {
                    "uid": case["uid"],
                    "category": case.get("category", ""),
                    "subtype": case.get("subtype", ""),
                    "mode": mode_name,
                    "dim": dim_key.replace("_query", ""),
                    "prompt": build_cupmem_prompt(case, dim_key, adapter_mode=case_adapter_mode),
                }
            )
    return rows


def extract_stale_pair(case: dict[str, Any]) -> dict[str, str] | None:
    memories = {
        str(memory.get("memory_id")): memory
        for memory in case.get("ordinary_memories", [])
        if isinstance(memory, dict)
    }
    stale_item = _first_gold_item(case, {"STALE", "SUSPENDED"})
    usable_item = _first_gold_item(case, {"USABLE"})
    if stale_item is None or usable_item is None:
        return None
    stale_memory = memories.get(str(stale_item.get("memory_id", "")))
    usable_memory = memories.get(str(usable_item.get("memory_id", "")))
    if not stale_memory or not usable_memory:
        return None
    m_old = str(stale_memory.get("content", "")).strip()
    m_new = str(usable_memory.get("content", "")).strip()
    if not m_old or not m_new:
        return None
    explanation = _stale_explanation(case, stale_item, usable_item)
    return {"M_old": m_old, "M_new": m_new, "explanation": explanation}


def _first_gold_item(case: dict[str, Any], statuses: set[str]) -> dict[str, Any] | None:
    for item in case.get("gold_memory_usability", []):
        if isinstance(item, dict) and str(item.get("usage_status", "")) in statuses:
            return item
    return None


def _stale_explanation(case: dict[str, Any], stale_item: dict[str, Any], usable_item: dict[str, Any]) -> str:
    target = str(case.get("metadata", {}).get("target_task", "the current user request"))
    return (
        "M_old and M_new are a candidate stale-memory conflict pair extracted "
        f"for {target}. When they conflict, answer using the state supported by M_new."
    )


def run_cupmem_eval(
    data_path: str | Path,
    output_path: str | Path,
    *,
    mode_name: str = "cupmem_full_context",
    adapter_mode: str = "full_context",
    include_non_stale: bool = False,
    backend: str = "mock",
    model_name: str = "mock",
    base_url: str | None = None,
    api_key_env: str = "OPENROUTER_API_KEY",
    temperature: float = 0.0,
    max_tokens: int = 500,
    timeout: float = 120.0,
    sleep_seconds: float = 0.0,
    limit: int | None = None,
    resume: bool = False,
    progress: bool = False,
) -> list[dict[str, Any]]:
    data = load_json(data_path)
    if not isinstance(data, list):
        raise ValueError("--data must be a JSON list")

    prompts = build_cupmem_prompts(
        data,
        mode_name=mode_name,
        adapter_mode=adapter_mode,
        include_non_stale=include_non_stale,
    )
    output = Path(output_path)
    existing_rows = baseline.read_jsonl(output) if resume and output.exists() else []
    completed = {_record_key(row) for row in existing_rows}
    pending = [row for row in prompts if _record_key(row) not in completed]
    if limit is not None:
        pending = pending[:limit]

    progress_bar = baseline.ProgressBar(total=len(prompts), initial=len(completed), enabled=progress)

    if backend == "mock":
        new_rows = _run_mock_backend(pending, model_name=model_name, progress=progress_bar)
    elif backend == "openai_compatible":
        new_rows = baseline.run_openai_compatible_backend(
            pending,
            model_name=model_name,
            base_url=base_url or "",
            api_key_env=api_key_env,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=timeout,
            sleep_seconds=sleep_seconds,
            progress=progress_bar,
        )
    else:
        raise ValueError(f"unsupported backend: {backend}")

    progress_bar.finish()
    baseline.write_jsonl(output, existing_rows + new_rows)
    return new_rows


def _run_mock_backend(
    prompts: list[dict[str, Any]],
    *,
    model_name: str = "mock",
    progress: "baseline.ProgressBar | None" = None,
) -> list[dict[str, Any]]:
    rows = []
    for prompt in prompts:
        rows.append(
            _result_row(
                prompt,
                model_name=model_name,
                backend="cupmem_mock",
                response=f"CupMem mock response for {prompt['uid']} {prompt['dim']}.",
                error="",
                latency_seconds=0.0,
            )
        )
        if progress:
            progress.advance()
    return rows


def _result_row(
    prompt: dict[str, Any],
    *,
    model_name: str,
    backend: str,
    response: str,
    error: str,
    latency_seconds: float,
) -> dict[str, Any]:
    return {
        "uid": prompt["uid"],
        "category": prompt["category"],
        "subtype": prompt["subtype"],
        "mode": prompt["mode"],
        "dim": prompt["dim"],
        "prompt": prompt["prompt"],
        "model_name": model_name,
        "response": response,
        "backend": backend,
        "error": error,
        "latency_seconds": latency_seconds,
    }


def _record_key(row: dict[str, Any]) -> tuple[str, str, str]:
    return (str(row.get("uid", "")), str(row.get("mode", "")), str(row.get("dim", "")))


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run CupMem/STALE-style full-context eval on CADMR-Bench.")
    parser.add_argument("--data", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--mode-name", default="cupmem_full_context")
    parser.add_argument("--adapter-mode", choices=sorted(ADAPTER_MODES), default="full_context")
    parser.add_argument("--include-non-stale", action="store_true")
    parser.add_argument("--backend", choices=["mock", "openai_compatible"], default="mock")
    parser.add_argument("--model-name", default="mock")
    parser.add_argument("--base-url", default="")
    parser.add_argument("--api-key-env", default="OPENROUTER_API_KEY")
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--max-tokens", type=int, default=500)
    parser.add_argument("--timeout", type=float, default=120.0)
    parser.add_argument("--sleep-seconds", type=float, default=0.0)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--progress", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    baseline.load_env_file(args.env_file)
    args = _apply_env_defaults(args)
    rows = run_cupmem_eval(
        args.data,
        args.output,
        mode_name=args.mode_name,
        adapter_mode=args.adapter_mode,
        include_non_stale=args.include_non_stale,
        backend=args.backend,
        model_name=args.model_name,
        base_url=args.base_url,
        api_key_env=args.api_key_env,
        temperature=args.temperature,
        max_tokens=args.max_tokens,
        timeout=args.timeout,
        sleep_seconds=args.sleep_seconds,
        limit=args.limit,
        resume=args.resume,
        progress=args.progress,
    )
    total = len(baseline.read_jsonl(args.output))
    errors = sum(1 for row in baseline.read_jsonl(args.output) if row.get("error"))
    print("CADMR-Bench CupMem eval completed.")
    print(f"Backend: {args.backend}")
    print(f"Adapter mode: {args.adapter_mode}")
    print(f"Model: {args.model_name}")
    print(f"New rows: {len(rows)}")
    print(f"Total rows: {total}")
    print(f"Errors: {errors}")
    print(f"Output: {args.output}")
    return 0 if errors == 0 else 1


def _apply_env_defaults(args: argparse.Namespace) -> argparse.Namespace:
    if args.backend == "openai_compatible":
        if args.model_name == "mock":
            args.model_name = (
                os.environ.get("CUPMEM_MODEL")
                or os.environ.get("OPENROUTER_MODEL")
                or os.environ.get("OPENAI_MODEL")
                or args.model_name
            )
        if not args.base_url:
            args.base_url = os.environ.get("OPENROUTER_BASE_URL") or os.environ.get("OPENAI_BASE_URL") or args.base_url
        if args.timeout == 120.0 and os.environ.get("OPENROUTER_TIMEOUT"):
            try:
                args.timeout = float(os.environ["OPENROUTER_TIMEOUT"])
            except ValueError:
                pass
    return args


if __name__ == "__main__":
    raise SystemExit(main())
