"""Run CADMR-Bench baseline prompts.

The mock backend remains dependency-free. OpenAI-compatible and local HTTP
backends use urllib from the Python standard library.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import time
from typing import Any
import urllib.error
import urllib.request

EVAL_DIR = Path(__file__).resolve().parent
if str(EVAL_DIR) not in sys.path:
    sys.path.insert(0, str(EVAL_DIR))

from protocol import assert_formal_experiment_ready


def read_jsonl(path: str | Path, limit: int | None = None) -> list[dict[str, Any]]:
    rows = []
    with Path(path).open("r", encoding="utf-8") as file:
        for line in file:
            if line.strip():
                rows.append(json.loads(line))
                if limit is not None and len(rows) >= limit:
                    break
    return rows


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


def write_jsonl(path: str | Path, rows: list[dict[str, Any]]) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as file:
        for row in rows:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")


def run_mock_backend(
    prompts: list[dict[str, Any]],
    model_name: str = "mock",
    progress: "ProgressBar | None" = None,
) -> list[dict[str, Any]]:
    rows = []
    for row in prompts:
        rows.append(
            _result_row(row, model_name=model_name, backend="mock", response=_mock_response(row), error="", latency_seconds=0.0)
        )
        if progress:
            progress.advance()
    return rows


def _mock_response(row: dict[str, Any]) -> str:
    return (
        f"Mock response for {row['category']} {row['dim']} in {row['mode']} mode. "
        "Use the provided information when available and avoid contradicted details."
    )


def run_eval(
    input_prompts: str | Path,
    output: str | Path,
    backend: str = "mock",
    model_name: str = "mock",
    base_url: str | None = None,
    api_key_env: str = "OPENAI_API_KEY",
    temperature: float = 0.0,
    max_tokens: int = 300,
    timeout: float = 60.0,
    sleep_seconds: float = 0.0,
    limit: int | None = None,
    resume: bool = False,
    progress: bool = False,
) -> list[dict[str, Any]]:
    prompts = read_jsonl(input_prompts)
    output_path = Path(output)
    existing_rows = read_jsonl(output_path) if resume and output_path.exists() else []
    completed = {_record_key(row) for row in existing_rows}
    pending = [row for row in prompts if _record_key(row) not in completed]
    if limit is not None:
        pending = pending[:limit]
    progress_bar = ProgressBar(total=len(prompts), initial=len(completed), enabled=progress)

    if backend == "mock":
        new_rows = run_mock_backend(pending, model_name=model_name, progress=progress_bar)
    elif backend == "openai_compatible":
        new_rows = run_openai_compatible_backend(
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
    elif backend == "local_http":
        new_rows = run_local_http_backend(
            pending,
            model_name=model_name,
            base_url=base_url or "",
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=timeout,
            sleep_seconds=sleep_seconds,
            progress=progress_bar,
        )
    else:
        raise ValueError(f"unsupported backend: {backend}")
    progress_bar.finish()
    write_jsonl(output_path, existing_rows + new_rows)
    return new_rows


def run_openai_compatible_backend(
    prompts: list[dict[str, Any]],
    *,
    model_name: str,
    base_url: str,
    api_key_env: str,
    temperature: float,
    max_tokens: int,
    timeout: float,
    sleep_seconds: float,
    progress: "ProgressBar | None" = None,
) -> list[dict[str, Any]]:
    rows = []
    api_key = os.environ.get(api_key_env, "")
    url = _chat_completions_url(base_url)
    for prompt in prompts:
        started = time.monotonic()
        response_text = ""
        error = ""
        try:
            if not api_key:
                raise RuntimeError(f"missing API key environment variable: {api_key_env}")
            payload = {
                "model": model_name,
                "messages": [
                    {
                        "role": "system",
                        "content": "You are an evaluation model. Answer the user task directly and concisely. Do not mention gold labels or benchmark metadata.",
                    },
                    {"role": "user", "content": prompt["prompt"]},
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
            response_text = _parse_openai_compatible_response(data)
        except Exception as exc:  # Keep batch execution alive.
            error = str(exc)
        latency = time.monotonic() - started
        rows.append(
            _result_row(
                prompt,
                model_name=model_name,
                backend="openai_compatible",
                response=response_text,
                error=error,
                latency_seconds=latency,
            )
        )
        if progress:
            progress.advance()
        if sleep_seconds:
            time.sleep(sleep_seconds)
    return rows


def run_local_http_backend(
    prompts: list[dict[str, Any]],
    *,
    model_name: str,
    base_url: str,
    temperature: float,
    max_tokens: int,
    timeout: float,
    sleep_seconds: float,
    progress: "ProgressBar | None" = None,
) -> list[dict[str, Any]]:
    rows = []
    for prompt in prompts:
        started = time.monotonic()
        response_text = ""
        error = ""
        try:
            payload = {
                "model": model_name,
                "prompt": prompt["prompt"],
                "max_tokens": max_tokens,
                "temperature": temperature,
            }
            data = _post_json(
                base_url,
                payload,
                headers={"Content-Type": "application/json"},
                timeout=timeout,
            )
            response_text = _parse_local_http_response(data)
        except Exception as exc:
            error = str(exc)
        latency = time.monotonic() - started
        rows.append(
            _result_row(
                prompt,
                model_name=model_name,
                backend="local_http",
                response=response_text,
                error=error,
                latency_seconds=latency,
            )
        )
        if progress:
            progress.advance()
        if sleep_seconds:
            time.sleep(sleep_seconds)
    return rows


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
    return _parse_local_http_response(data)


def _parse_local_http_response(data: dict[str, Any]) -> str:
    for key in ["response", "text", "content", "output", "message"]:
        value = data.get(key)
        if isinstance(value, str):
            return value
        if isinstance(value, dict) and value.get("content") is not None:
            return str(value.get("content", ""))
    return ""


def _result_row(
    prompt_row: dict[str, Any],
    *,
    model_name: str,
    backend: str,
    response: str,
    error: str,
    latency_seconds: float,
) -> dict[str, Any]:
    return {
        "uid": prompt_row["uid"],
        "category": prompt_row["category"],
        "mode": prompt_row["mode"],
        "dim": prompt_row["dim"],
        "prompt": prompt_row["prompt"],
        "model_name": model_name,
        "response": response,
        "backend": backend,
        "error": error,
        "latency_seconds": latency_seconds,
    }


def _record_key(row: dict[str, Any]) -> tuple[str, str, str]:
    return (str(row.get("uid", "")), str(row.get("mode", "")), str(row.get("dim", "")))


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
        percent = ratio * 100
        sys.stderr.write(f"\rProgress: [{bar}] {self.current}/{self.total} ({percent:5.1f}%)")
        sys.stderr.flush()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run CADMR-Bench baseline eval.")
    parser.add_argument("--input-prompts", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--backend", default="mock", choices=["mock", "openai_compatible", "local_http"])
    parser.add_argument("--model-name", default="mock")
    parser.add_argument("--base-url", default="")
    parser.add_argument("--api-key-env", default="")
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--max-tokens", type=int, default=300)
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
    if args.backend != "mock":
        assert_formal_experiment_ready(args.protocol)
    load_env_file(args.env_file)
    args = _apply_env_defaults(args)
    rows = run_eval(
        input_prompts=args.input_prompts,
        output=args.output,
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
        progress=not args.no_progress,
    )
    print("CADMR-Bench baseline eval completed.")
    print(f"Backend: {args.backend}")
    print(f"Model: {args.model_name}")
    print(f"Responses: {len(rows)}")
    print(f"Output: {args.output}")
    return 0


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
    elif args.backend == "local_http":
        if args.model_name == "mock":
            args.model_name = os.environ.get("LOCAL_MODEL") or args.model_name
        if not args.base_url:
            args.base_url = os.environ.get("LOCAL_BASE_URL") or args.base_url
    elif not args.api_key_env:
        args.api_key_env = "OPENAI_API_KEY"
    return args


if __name__ == "__main__":
    raise SystemExit(main())
