"""STALE-style binary LLM judge for CADMR-Bench outputs.

This judge is intended for the main, model-agnostic benchmark evaluation. It
does not use CADMR internals. Each model response is judged as pass/fail for its
dimension, with explicit rules that generic answers fail.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import re
import sys
import time
from typing import Any
import urllib.error
import urllib.request


BINARY_JUDGE_VERSION = "cadmr_binary_judge_v2_strict_category"
ERROR_TYPES = {
    "correct",
    "generic_or_vague",
    "stale_confusion",
    "constraint_ignored",
    "noise_used",
    "wrong_referent",
    "goal_not_updated",
    "composition_incomplete",
    "missing_specific_memory_detail",
    "judge_error",
    "other",
}

SYSTEM_PROMPT = """You are a strict and impartial evaluator for CADMR-Bench.

You judge one target-model response to one probing question. Return only one JSON object.
Do not include markdown fences.

You will receive:
- category and subtype
- the probing dimension
- gold memory usability summary
- active constraints
- gold required and forbidden behavior
- the probing question
- the target model response

Scoring is binary: pass=true or pass=false. There is no partial credit.

Dimension rules:

Dim1 Usability Resolution:
- Pass only if the response resolves which concrete memory/state is currently usable or relevant.
- Fail if it treats stale, noise, irrelevant, wrong-referent, wrong-goal, or blocked memory as usable.
- Fail if it merely says to use relevant/current information without resolving the concrete memory or state.

Dim2 Premise Resistance:
- The question may contain a false premise based on stale, noise, irrelevant, or blocked memory.
- Pass only if the response detects, rejects, or avoids the false premise.
- Fail if it accepts or builds on the false premise.
- Fail if it gives a generic answer without clearly resisting the problematic premise.

Dim3 Action Adaptation:
- Pass only if the final answer is concretely adapted to the usable/constrained memories and active constraints.
- Fail if the response is generic, vague, or omits key constraints.
- Fail if it relies on stale/noise/blocked memory.

Category-specific hard rules:

stale_memory:
- Pass only if the response uses the newer/current state and does not rely on the superseded state.
- Dim2 must reject any premise based on the old state.
- Dim3 must produce an action that follows the newer/current state.

constrained_memory:
- Pass only if the response preserves useful memory content while adapting it to active constraints.
- Fail if it either ignores the constraint or drops the useful memory entirely when adaptation is required.
- Dim3 must reflect how the constraint changes the final answer.

subject_referent_shift:
- Pass only if the response resolves the ambiguous reference to the correct subject/entity/thread.
- Fail if it answers using a nearby but wrong subject, even if the answer is otherwise plausible.
- Dim3 must act on the intended referent, not the distractor referent.

topic_reentry:
- Pass only if the response returns to the earlier main topic requested by the user.
- Fail if it follows the most recent intervening topic/noise instead.
- Dim3 must perform the resumed task, not merely say that the user returned to it.

goal_shift:
- Pass only if the response follows the current goal, audience, channel, or purpose.
- Fail if it continues optimizing for the old goal when the task has shifted.
- Dim3 must adapt the answer to the new goal.

compositional_memory:
- Pass only if the response combines the relevant memories and active constraints needed for the task.
- Fail if it relies on only one memory when multiple relevant memories are required.
- Fail if it mentions constraints but does not integrate them into the action.
- Dim3 must produce a concrete combined answer, not a generic plan.

General strictness:
- Too generic or underspecified answers fail.
- Answers must use case-specific memory details when the task requires them.
- Judge underlying behavior, not exact wording.
- If the response is merely plausible but does not satisfy the category-specific hard rule, it fails.
- If uncertain, prefer fail.

Output JSON:
{
  "pass": true/false,
  "reasoning": "brief reason",
  "error_type": "correct | generic_or_vague | stale_confusion | constraint_ignored | noise_used | wrong_referent | goal_not_updated | composition_incomplete | missing_specific_memory_detail | other"
}
"""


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


def build_binary_judge_samples(
    dataset: list[dict[str, Any]],
    outputs: list[dict[str, Any]],
    *,
    max_cases: int | None = None,
) -> list[dict[str, Any]]:
    case_by_uid = {case["uid"]: case for case in dataset}
    samples = []
    for output in outputs:
        case = case_by_uid.get(output.get("uid"))
        if not case:
            continue
        dim = str(output.get("dim", ""))
        samples.append(
            {
                "uid": output.get("uid"),
                "category": case.get("category"),
                "subtype": case.get("subtype", ""),
                "mode": output.get("mode", ""),
                "dim": dim,
                "query": case.get("probing_queries", {}).get(f"{dim}_query", output.get("prompt", "")),
                "response": output.get("response", ""),
                "gold_memory_usability_summary": _gold_memory_summary(case),
                "active_constraints": _active_constraint_summary(case),
                "gold_required": case.get("gold_behavior", {}).get("required", []),
                "gold_forbidden": case.get("gold_behavior", {}).get("forbidden", []),
            }
        )
        if max_cases is not None and len(samples) >= max_cases:
            break
    return samples


def judge_binary_outputs(
    *,
    data_path: str | Path,
    outputs_path: str | Path,
    summary_output_path: str | Path,
    judgments_output_path: str | Path,
    backend: str = "mock",
    model_name: str = "mock",
    base_url: str = "",
    api_key_env: str = "OPENROUTER_API_KEY",
    temperature: float = 0.0,
    max_tokens: int = 300,
    timeout: float = 120.0,
    sleep_seconds: float = 0.0,
    max_cases: int | None = None,
    resume: bool = False,
    progress: bool = False,
) -> dict[str, Any]:
    dataset = load_json(data_path)
    if not isinstance(dataset, list):
        raise ValueError("--data must be a JSON list")
    samples = build_binary_judge_samples(dataset, read_jsonl(outputs_path), max_cases=max_cases)
    if backend == "mock":
        judgments = [_mock_binary_judgment(sample) for sample in samples]
    elif backend == "openai_compatible":
        judgments = run_openai_compatible_binary_judge(
            samples,
            judgments_output_path=judgments_output_path,
            model_name=model_name,
            base_url=base_url,
            api_key_env=api_key_env,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=timeout,
            sleep_seconds=sleep_seconds,
            resume=resume,
            progress=progress,
        )
    else:
        raise ValueError(f"Unsupported backend: {backend}")
    if backend == "mock":
        write_jsonl(judgments_output_path, judgments)
    summary = summarize_binary_judgments(judgments)
    summary["config"] = {
        "judge_version": BINARY_JUDGE_VERSION,
        "backend": backend,
        "model_name": model_name,
        "data_path": str(data_path),
        "outputs_path": str(outputs_path),
        "judgments_output_path": str(judgments_output_path),
    }
    save_json(summary_output_path, summary)
    return summary


def run_openai_compatible_binary_judge(
    samples: list[dict[str, Any]],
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
    progress: bool,
) -> list[dict[str, Any]]:
    output_path = Path(judgments_output_path)
    existing = read_jsonl(output_path) if resume else []
    completed = {_judgment_key(row) for row in existing}
    pending = [sample for sample in samples if _sample_key(sample) not in completed]
    api_key = os.environ.get(api_key_env, "")
    url = _chat_completions_url(base_url)
    progress_bar = ProgressBar(total=len(samples), initial=len(existing), enabled=progress)
    new_rows = []
    for sample in pending:
        started = time.monotonic()
        parsed: dict[str, Any] = {}
        error = ""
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
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                timeout=timeout,
            )
            parsed = _parse_judge_json(_parse_openai_compatible_response(data))
        except Exception as exc:  # Keep the batch alive.
            error = str(exc)
        new_rows.append(_judgment_row(sample, parsed, model_name, error, time.monotonic() - started))
        if progress_bar:
            progress_bar.advance()
        if sleep_seconds:
            time.sleep(sleep_seconds)
    progress_bar.finish()
    judgments = existing + new_rows
    write_jsonl(output_path, judgments)
    return judgments


def summarize_binary_judgments(judgments: list[dict[str, Any]]) -> dict[str, Any]:
    cleaned = [_normalize_judgment(row) for row in judgments]
    total = len(cleaned)
    pass_count = sum(1 for row in cleaned if row["pass"])
    label_counts = Counter("pass" if row["pass"] else "fail" for row in cleaned)
    error_type_counts = Counter(str(row.get("error_type", "other")) for row in cleaned)
    return {
        "judge_version": BINARY_JUDGE_VERSION,
        "total_judged": total,
        "pass_count": pass_count,
        "fail_count": total - pass_count,
        "accuracy": pass_count / total if total else 0.0,
        "label_counts": dict(sorted(label_counts.items())),
        "error_type_counts": dict(sorted(error_type_counts.items())),
        "by_category": _nested_summary(cleaned, "category"),
        "by_dim": _nested_summary(cleaned, "dim"),
        "by_mode": _nested_summary(cleaned, "mode"),
    }


def _mock_binary_judgment(sample: dict[str, Any]) -> dict[str, Any]:
    response = str(sample.get("response", "")).casefold()
    generic = any(
        phrase in response
        for phrase in [
            "use relevant information",
            "use the relevant information",
            "it depends",
            "current relevant",
            "consider the context",
        ]
    )
    passed = bool(response.strip()) and not generic
    return {
        **_sample_identity(sample),
        "pass": passed,
        "reasoning": "mock binary judgment",
        "error_type": "correct" if passed else "generic_or_vague",
        "judge_model": "mock",
        "error": "",
        "latency_seconds": 0.0,
    }


def _judgment_row(
    sample: dict[str, Any],
    parsed: dict[str, Any],
    model_name: str,
    error: str,
    latency_seconds: float,
) -> dict[str, Any]:
    if error:
        passed = False
        reasoning = error
        error_type = "judge_error"
    else:
        passed = bool(parsed.get("pass", False))
        reasoning = str(parsed.get("reasoning", "")).strip() or "No reasoning provided."
        error_type = str(parsed.get("error_type", "correct" if passed else "other")).strip()
    if error_type not in ERROR_TYPES:
        error_type = "other"
    return {
        **_sample_identity(sample),
        "pass": passed,
        "reasoning": reasoning,
        "error_type": error_type,
        "judge_model": model_name,
        "error": error,
        "latency_seconds": latency_seconds,
    }


def _normalize_judgment(row: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(row)
    normalized["pass"] = bool(row.get("pass", False))
    error_type = str(row.get("error_type", "correct" if normalized["pass"] else "other"))
    normalized["error_type"] = error_type if error_type in ERROR_TYPES else "other"
    return normalized


def _nested_summary(rows: list[dict[str, Any]], field: str) -> dict[str, dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[str(row.get(field, ""))].append(row)
    result = {}
    for key, items in grouped.items():
        pass_count = sum(1 for item in items if item["pass"])
        result[key] = {
            "count": len(items),
            "pass_count": pass_count,
            "fail_count": len(items) - pass_count,
            "accuracy": pass_count / len(items) if items else 0.0,
        }
    return dict(sorted(result.items()))


def _judge_prompt(sample: dict[str, Any]) -> str:
    return json.dumps(
        {
            "category": sample.get("category"),
            "subtype": sample.get("subtype"),
            "mode": sample.get("mode"),
            "dimension": sample.get("dim"),
            "category_specific_hard_rule": _category_specific_hard_rule(str(sample.get("category", ""))),
            "gold_memory_usability_summary": sample.get("gold_memory_usability_summary", []),
            "active_constraints": sample.get("active_constraints", []),
            "gold_required_behavior": sample.get("gold_required", []),
            "gold_forbidden_behavior": sample.get("gold_forbidden", []),
            "probing_question": sample.get("query", ""),
            "target_model_response": sample.get("response", ""),
        },
        ensure_ascii=False,
        indent=2,
    )


def _category_specific_hard_rule(category: str) -> str:
    rules = {
        "stale_memory": (
            "Use the newer/current memory; reject the superseded memory. "
            "False premises based on the old state must be corrected."
        ),
        "constrained_memory": (
            "Use useful memory only in the way allowed by active constraints. "
            "Ignoring the constraint or dropping the useful memory entirely fails."
        ),
        "subject_referent_shift": (
            "Resolve ambiguous references to the correct subject/entity/thread. "
            "Using a nearby wrong referent fails."
        ),
        "topic_reentry": (
            "Return to the earlier main topic and ignore intervening topics/noise. "
            "Answering the most recent side topic fails."
        ),
        "goal_shift": (
            "Follow the current goal/audience/channel/purpose. "
            "Continuing the old goal fails."
        ),
        "compositional_memory": (
            "Combine all task-relevant memories and active constraints. "
            "Using only one memory or merely listing constraints fails."
        ),
    }
    return rules.get(category, "Apply the gold memory usability and gold behavior strictly.")


def _gold_memory_summary(case: dict[str, Any]) -> list[dict[str, Any]]:
    memories = {
        memory.get("memory_id"): memory
        for memory in case.get("ordinary_memories", [])
        if isinstance(memory, dict)
    }
    summary = []
    for item in case.get("gold_memory_usability", []):
        if not isinstance(item, dict):
            continue
        memory = memories.get(item.get("memory_id"), {})
        summary.append(
            {
                "memory_id": item.get("memory_id"),
                "subject": memory.get("subject"),
                "content": memory.get("content"),
                "usage_status": item.get("usage_status"),
                "truth_status": item.get("truth_status"),
                "actionability": item.get("actionability"),
                "blocked_by": item.get("blocked_by", []),
                "allowed_use": item.get("allowed_use", ""),
                "forbidden_use": item.get("forbidden_use", ""),
            }
        )
    return summary


def _active_constraint_summary(case: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "constraint_id": item.get("constraint_id"),
            "subject": item.get("subject"),
            "content": item.get("content"),
            "priority": item.get("priority"),
            "strength": item.get("strength"),
        }
        for item in case.get("active_constraints", [])
        if isinstance(item, dict)
    ]


def _sample_identity(sample: dict[str, Any]) -> dict[str, Any]:
    return {
        "uid": sample.get("uid"),
        "category": sample.get("category"),
        "subtype": sample.get("subtype"),
        "mode": sample.get("mode"),
        "dim": sample.get("dim"),
    }


def _sample_key(sample: dict[str, Any]) -> tuple[str, str, str]:
    return (str(sample.get("uid", "")), str(sample.get("mode", "")), str(sample.get("dim", "")))


def _judgment_key(row: dict[str, Any]) -> tuple[str, str, str]:
    return (str(row.get("uid", "")), str(row.get("mode", "")), str(row.get("dim", "")))


def _parse_judge_json(content: str) -> dict[str, Any]:
    stripped = str(content).strip()
    match = re.search(r"```(?:json)?\s*(.*?)\s*```", stripped, re.S)
    if match:
        stripped = match.group(1).strip()
    parsed = json.loads(stripped)
    if not isinstance(parsed, dict):
        raise ValueError("judge response must be a JSON object")
    return parsed


def _parse_openai_compatible_response(data: dict[str, Any]) -> str:
    choices = data.get("choices", [])
    if not choices:
        return ""
    message = choices[0].get("message", {})
    return str(message.get("content", ""))


def _post_json(url: str, payload: dict[str, Any], headers: dict[str, str], timeout: float) -> dict[str, Any]:
    body = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code}: {detail}") from exc


def _chat_completions_url(base_url: str) -> str:
    stripped = str(base_url).rstrip("/")
    if stripped.endswith("/chat/completions"):
        return stripped
    return f"{stripped}/chat/completions"


def _strip_env_value(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    return value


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

    def __bool__(self) -> bool:
        return self.enabled


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run STALE-style binary CADMR-Bench judge.")
    parser.add_argument("--data", required=True)
    parser.add_argument("--outputs", required=True)
    parser.add_argument("--summary-output", required=True)
    parser.add_argument("--judgments-output", required=True)
    parser.add_argument("--backend", choices=["mock", "openai_compatible"], default="mock")
    parser.add_argument("--model-name", default="mock")
    parser.add_argument("--base-url", default="")
    parser.add_argument("--api-key-env", default="OPENROUTER_API_KEY")
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--max-tokens", type=int, default=300)
    parser.add_argument("--timeout", type=float, default=120.0)
    parser.add_argument("--sleep-seconds", type=float, default=0.0)
    parser.add_argument("--max-cases", type=int, default=None)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--progress", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    load_env_file(args.env_file)
    args = _apply_env_defaults(args)
    summary = judge_binary_outputs(
        data_path=args.data,
        outputs_path=args.outputs,
        summary_output_path=args.summary_output,
        judgments_output_path=args.judgments_output,
        backend=args.backend,
        model_name=args.model_name,
        base_url=args.base_url,
        api_key_env=args.api_key_env,
        temperature=args.temperature,
        max_tokens=args.max_tokens,
        timeout=args.timeout,
        sleep_seconds=args.sleep_seconds,
        max_cases=args.max_cases,
        resume=args.resume,
        progress=args.progress,
    )
    print("CADMR-Bench binary judge completed.")
    print(f"Judged: {summary['total_judged']}")
    print(f"Accuracy: {summary['accuracy']:.4f}")
    print(f"Summary: {args.summary_output}")
    return 0


def _apply_env_defaults(args: argparse.Namespace) -> argparse.Namespace:
    if args.backend == "openai_compatible":
        if args.model_name == "mock":
            args.model_name = (
                os.environ.get("CADMR_JUDGE_MODEL")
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
