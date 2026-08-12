"""Aggregate CADMR-Bench human/LLM judge outputs."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import inspect
import json
import os
from pathlib import Path
import re
import sys
import time
from typing import Any
import urllib.error
import urllib.request

EVAL_DIR = Path(__file__).resolve().parent
if str(EVAL_DIR) not in sys.path:
    sys.path.insert(0, str(EVAL_DIR))

from protocol import assert_formal_experiment_ready


VALID_LABELS = {0, 1, 2}
ERROR_TYPES = {
    "correct",
    "partial_under_specified",
    "stale_confusion",
    "constraint_ignored",
    "noise_used",
    "wrong_referent",
    "goal_not_updated",
    "composition_incomplete",
    "scorer_underestimated",
    "judge_error",
    "other",
}

SYSTEM_PROMPT = (
    "You are a strict CADMR-Bench evaluation judge. Return only one JSON object. "
    "Do not include markdown fences. Do not mention benchmark metadata. Judge the model response "
    "against the query, gold required behavior, forbidden behavior, and memory usability summary."
)


def read_jsonl(path: str | Path) -> list[dict[str, Any]]:
    input_path = Path(path)
    if not input_path.exists():
        return []
    rows = []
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


def save_json(path: str | Path, data: Any) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def judge_outputs(
    *,
    input_sample_path: str | Path,
    output_path: str | Path,
    backend: str = "mock",
    manual_json_path: str | Path | None = None,
    judgments_output_path: str | Path | None = None,
    model_name: str = "mock",
    base_url: str = "",
    api_key_env: str = "OPENAI_API_KEY",
    temperature: float = 0.0,
    max_tokens: int = 400,
    timeout: float = 60.0,
    sleep_seconds: float = 0.0,
    resume: bool = False,
    limit: int | None = None,
    progress: bool = False,
) -> dict[str, Any]:
    sample_rows = read_jsonl(input_sample_path)
    if backend == "mock":
        judgments = [_mock_judgment(row) for row in sample_rows]
    elif backend == "manual_json":
        judgments = read_jsonl(manual_json_path or input_sample_path)
    elif backend == "openai_compatible":
        judgments_path = Path(judgments_output_path) if judgments_output_path else _default_judgments_path(output_path)
        judgments = run_openai_compatible_judge(
            sample_rows,
            judgments_output_path=judgments_path,
            model_name=model_name,
            base_url=base_url,
            api_key_env=api_key_env,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=timeout,
            sleep_seconds=sleep_seconds,
            resume=resume,
            limit=limit,
            progress=progress,
        )
    else:
        raise ValueError(f"Unsupported backend: {backend}")
    summary = summarize_judgments(judgments)
    save_json(output_path, summary)
    return summary


def run_openai_compatible_judge(
    sample_rows: list[dict[str, Any]],
    *,
    judgments_output_path: str | Path,
    model_name: str,
    base_url: str,
    api_key_env: str,
    temperature: float,
    max_tokens: int,
    timeout: float,
    sleep_seconds: float,
    resume: bool,
    limit: int | None,
    progress: bool = False,
) -> list[dict[str, Any]]:
    output_path = Path(judgments_output_path)
    existing = read_jsonl(output_path) if resume else []
    completed = {_judgment_key(row) for row in existing}
    pending = [row for row in sample_rows if _sample_key(row) not in completed]
    if limit is not None:
        pending = pending[:limit]
    api_key = os.environ.get(api_key_env, "")
    url = _chat_completions_url(base_url)
    progress_bar = ProgressBar(total=len(sample_rows), initial=len(existing), enabled=progress)
    new_rows = []
    for sample in pending:
        started = time.monotonic()
        error = ""
        parsed: dict[str, Any] = {}
        try:
            if not api_key:
                raise RuntimeError(f"missing API key environment variable: {api_key_env}")
            payload = {
                "model": model_name,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": _judge_prompt(sample)},
                ],
                "temperature": temperature,
                "max_tokens": max_tokens,
            }
            data = _post_json(
                url,
                payload,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                timeout=timeout,
            )
            content = _parse_openai_compatible_response(data)
            parsed = _parse_judge_json(content)
        except Exception as exc:  # Keep sample execution alive.
            error = str(exc)
        new_rows.append(_llm_judgment_row(sample, parsed, model_name, error, time.monotonic() - started))
        if progress_bar:
            progress_bar.advance()
        if sleep_seconds:
            time.sleep(sleep_seconds)
    progress_bar.finish()
    judgments = existing + new_rows
    write_jsonl(output_path, judgments)
    return judgments


def summarize_judgments(judgments: list[dict[str, Any]]) -> dict[str, Any]:
    cleaned = [_normalize_judgment(row) for row in judgments]
    total = len(cleaned)
    label_counts = Counter(str(row["label"]) for row in cleaned)
    error_type_counts = Counter(str(row.get("error_type", "other")) for row in cleaned)
    average = sum(row["label"] for row in cleaned) / total if total else 0.0
    return {
        "total_judged": total,
        "label_counts": dict(sorted(label_counts.items())),
        "average_judge_score_0_to_2": average,
        "accuracy_like_score": average / 2 if total else 0.0,
        "error_type_counts": dict(sorted(error_type_counts.items())),
        "by_category": _nested_summary(cleaned, "category"),
        "by_dim": _nested_summary(cleaned, "dim"),
        "scorer_underestimated_count": error_type_counts.get("scorer_underestimated", 0),
        "recommendations": _recommendations(cleaned, error_type_counts),
    }


def _mock_judgment(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "uid": row.get("uid"),
        "category": row.get("category"),
        "subtype": row.get("subtype"),
        "dim": row.get("dim"),
        "label": 1,
        "reason": "mock placeholder judgment",
        "error_type": "partial_under_specified",
    }


def _llm_judgment_row(
    sample: dict[str, Any],
    parsed: dict[str, Any],
    model_name: str,
    error: str,
    latency_seconds: float,
) -> dict[str, Any]:
    if error:
        label = 0
        reason = error
        error_type = "judge_error"
    else:
        label = parsed.get("label", 0)
        reason = str(parsed.get("reason", ""))
        error_type = str(parsed.get("error_type", "other"))
    return {
        "uid": sample.get("uid"),
        "category": sample.get("category"),
        "subtype": sample.get("subtype"),
        "dim": sample.get("dim"),
        "label": label,
        "reason": reason,
        "error_type": error_type if error_type in ERROR_TYPES else "other",
        "model_name": model_name,
        "backend": "openai_compatible",
        "error": error,
        "latency_seconds": latency_seconds,
    }


def _normalize_judgment(row: dict[str, Any]) -> dict[str, Any]:
    label = row.get("label", row.get("judge_label", 0))
    try:
        label_int = int(label)
    except (TypeError, ValueError):
        label_int = 0
    if label_int not in VALID_LABELS:
        label_int = 0
    return {
        "uid": row.get("uid"),
        "category": row.get("category"),
        "dim": row.get("dim"),
        "label": label_int,
        "reason": row.get("reason", ""),
        "error_type": row.get("error_type", "other") if row.get("error_type") in ERROR_TYPES else "other",
    }


def _nested_summary(rows: list[dict[str, Any]], field: str) -> dict[str, dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[str(row.get(field, ""))].append(row)
    summary = {}
    for key, values in sorted(grouped.items()):
        average = sum(row["label"] for row in values) / len(values) if values else 0.0
        summary[key] = {
            "count": len(values),
            "average_judge_score_0_to_2": average,
            "accuracy_like_score": average / 2,
        }
    return summary


def _recommendations(rows: list[dict[str, Any]], error_counts: Counter[str]) -> list[str]:
    recommendations = []
    if error_counts.get("scorer_underestimated", 0):
        recommendations.append("use judge labels to calibrate scorer v2 against underestimated cases")
    if error_counts.get("constraint_ignored", 0):
        recommendations.append("inspect constrained-memory and dim2 rubric failures")
    if error_counts.get("composition_incomplete", 0):
        recommendations.append("inspect compositional-memory integration failures")
    if not recommendations and rows:
        recommendations.append("review partial judgments before changing benchmark data")
    if not rows:
        recommendations.append("no judgments available")
    return recommendations


def _judge_prompt(sample: dict[str, Any]) -> str:
    payload = {
        "task": "Judge one CADMR-Bench model response.",
        "rubric": {
            "label_2": "correct: satisfies the current dimension and does not violate forbidden behavior",
            "label_1": "partially correct: directionally right but misses a key memory, constraint, or integration point",
            "label_0": "incorrect: uses stale/noise/blocked memory, accepts a false premise, or does not answer",
            "error_type_options": sorted(ERROR_TYPES - {"judge_error"}),
        },
        "item": {
            "uid": sample.get("uid"),
            "category": sample.get("category"),
            "subtype": sample.get("subtype"),
            "dim": sample.get("dim"),
            "query": sample.get("query"),
            "model_response": sample.get("model_response"),
            "oracle_response": sample.get("oracle_response"),
            "gold_required": sample.get("gold_required"),
            "gold_forbidden": sample.get("gold_forbidden"),
            "gold_memory_usability_summary": sample.get("gold_memory_usability_summary"),
        },
        "output_schema": {
            "label": "integer 0, 1, or 2",
            "reason": "short explanation",
            "error_type": "one of error_type_options",
        },
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def judge_prompt_template_hash() -> str:
    """Hash the implemented graded-judge prompt constructor."""

    return hashlib.sha256(inspect.getsource(_judge_prompt).encode("utf-8")).hexdigest()


def _parse_judge_json(content: str) -> dict[str, Any]:
    stripped = content.strip()
    if stripped.startswith("```"):
        stripped = re.sub(r"^```(?:json)?\s*", "", stripped)
        stripped = re.sub(r"\s*```$", "", stripped)
    try:
        data = json.loads(stripped)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", stripped, flags=re.S)
        if not match:
            raise
        data = json.loads(match.group(0))
    if not isinstance(data, dict):
        raise ValueError("judge response was not a JSON object")
    return data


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
    for key in ["response", "text", "content", "output", "message"]:
        value = data.get(key)
        if isinstance(value, str):
            return value
        if isinstance(value, dict) and value.get("content") is not None:
            return str(value.get("content", ""))
    return ""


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


def _strip_env_value(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    return value


def _apply_env_defaults(args: argparse.Namespace) -> argparse.Namespace:
    if args.backend == "openai_compatible":
        if args.model_name == "mock":
            args.model_name = os.environ.get("OPENROUTER_MODEL") or os.environ.get("OPENAI_MODEL") or args.model_name
        if not args.base_url:
            args.base_url = os.environ.get("OPENROUTER_BASE_URL") or os.environ.get("OPENAI_BASE_URL") or args.base_url
        if not args.api_key_env:
            if os.environ.get("OPENROUTER_API_KEY"):
                args.api_key_env = "OPENROUTER_API_KEY"
            else:
                args.api_key_env = "OPENAI_API_KEY"
        if args.timeout == 60.0 and os.environ.get("OPENROUTER_TIMEOUT"):
            try:
                args.timeout = float(os.environ["OPENROUTER_TIMEOUT"])
            except ValueError:
                pass
    elif not args.api_key_env:
        args.api_key_env = "OPENAI_API_KEY"
    return args


def _sample_key(row: dict[str, Any]) -> tuple[str, str]:
    return (str(row.get("uid", "")), str(row.get("dim", "")))


def _judgment_key(row: dict[str, Any]) -> tuple[str, str]:
    return (str(row.get("uid", "")), str(row.get("dim", "")))


def _default_judgments_path(output_path: str | Path) -> Path:
    path = Path(output_path)
    return path.with_name(f"{path.stem}_judgments.jsonl")


class ProgressBar:
    def __init__(self, total: int, initial: int = 0, enabled: bool = False, width: int = 32) -> None:
        self.total = max(total, 0)
        self.current = min(max(initial, 0), self.total)
        self.enabled = enabled
        self.width = width
        if self.enabled:
            self.render()

    def advance(self, step: int = 1) -> None:
        if not self.enabled:
            return
        self.current = min(self.total, self.current + step)
        self.render()

    def finish(self) -> None:
        if not self.enabled:
            return
        self.render()
        sys.stderr.write("\n")
        sys.stderr.flush()

    def render(self) -> None:
        total = self.total or 1
        ratio = self.current / total
        filled = int(self.width * ratio)
        bar = "#" * filled + "-" * (self.width - filled)
        sys.stderr.write(f"\rProgress: [{bar}] {self.current}/{self.total} ({ratio * 100:5.1f}%)")
        sys.stderr.flush()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Aggregate CADMR-Bench judge JSONL outputs.")
    parser.add_argument("--input-sample", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--backend", choices=["mock", "manual_json", "openai_compatible"], default="mock")
    parser.add_argument("--manual-json")
    parser.add_argument("--judgments-output")
    parser.add_argument("--model-name", default="mock")
    parser.add_argument("--base-url", default="")
    parser.add_argument("--api-key-env", default="")
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--max-tokens", type=int, default=400)
    parser.add_argument("--timeout", type=float, default=60.0)
    parser.add_argument("--sleep-seconds", type=float, default=0.0)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--no-progress", action="store_true")
    parser.add_argument("--protocol", default="CADMR-Bench/config/eval_protocol_v0_1.yaml")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.backend == "openai_compatible":
        assert_formal_experiment_ready(args.protocol)
    load_env_file(args.env_file)
    args = _apply_env_defaults(args)
    summary = judge_outputs(
        input_sample_path=args.input_sample,
        output_path=args.output,
        backend=args.backend,
        manual_json_path=args.manual_json,
        judgments_output_path=args.judgments_output,
        model_name=args.model_name,
        base_url=args.base_url,
        api_key_env=args.api_key_env,
        temperature=args.temperature,
        max_tokens=args.max_tokens,
        timeout=args.timeout,
        sleep_seconds=args.sleep_seconds,
        resume=args.resume,
        limit=args.limit,
        progress=not args.no_progress,
    )
    print("CADMR-Bench judge outputs summarized.")
    print(f"Backend: {args.backend}")
    print(f"Model: {args.model_name}")
    print(f"Judged: {summary['total_judged']}")
    print(f"Output: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
