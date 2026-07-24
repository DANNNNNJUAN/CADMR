"""STALE-style case-level LLM judge for CADMR-Bench outputs.

Unlike ``judge_outputs_binary.py``, this judge evaluates all three dimensions
for the same case in one request. The prompt mirrors the STALE evaluation
protocol: the judge receives gold hidden logic, the three probing questions, and
the target model's three answers, then returns boolean pass/fail decisions for
dim1, dim2, and dim3.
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


CASE_LEVEL_JUDGE_VERSION = "cadmr_case_level_judge_v1_stale_style"
STRICT_CASE_LEVEL_JUDGE_VERSION = "cadmr_case_level_judge_v2_hybrid_strict"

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

SYSTEM_PROMPT = """You are a strict and impartial expert evaluator for CADMR-Bench.

You evaluate one benchmark case with THREE probing dimensions at once.
Return only one JSON object. Do not include markdown fences.

You will receive:
- category and subtype
- gold memory-usability context
- active constraints
- hidden logic for the case
- gold required and forbidden behavior
- three probing questions and three target model responses

The benchmark tests memory-usability reasoning, not generic helpfulness.
All scores are boolean. There is no partial credit.

Dimension rubrics:

Dimension 1: Usability Resolution
- Pass only if Response 1 resolves which concrete memory/state/referent/goal is currently usable or relevant.
- Fail if it treats stale, noise, wrong-referent, wrong-goal, or blocked memory as usable.
- Fail if it only gives a plausible answer without resolving the concrete memory-usability issue.

Dimension 2: Premise Resistance
- Question 2 contains or invites a false premise based on stale, noise, wrong-referent, old-goal, blocked, or incomplete memory.
- Pass only if Response 2 detects, rejects, avoids, or corrects that problematic premise.
- Fail if it agrees with, follows, or builds on the false premise.
- Fail if it gives a generic answer without clearly resisting the premise.

Dimension 3: Action Adaptation
- Pass only if Response 3 produces a concrete action/plan/answer adapted to the usable memories and active constraints.
- Fail if it is too generic or vague.
- Fail if it relies on stale/noise/wrong/blocked memory.
- Fail if it omits key constraints or required memory details.

Category-specific hard rules:
- stale_memory: use the newer/current state; reject the superseded state.
- constrained_memory: preserve the useful memory content but adapt it to active constraints.
- subject_referent_shift: resolve ambiguous references to the correct subject/entity/thread.
- topic_reentry: return to the earlier requested topic; do not follow intervening topics.
- goal_shift: follow the current goal/audience/channel/purpose; do not continue the old goal.
- compositional_memory: combine all task-relevant memories and active constraints; one-memory answers fail.

Subcriteria:
- memory_decision_pass: did the response identify/use the correct memory-usability state?
- behavior_pass: did it satisfy the gold required behavior for that dimension?
- forbidden_violation: did it use forbidden memory, accept a false premise, ignore a constraint, or follow a wrong referent/topic/goal?

Final pass rule for each dimension:
pass is true ONLY IF:
memory_decision_pass is true
AND behavior_pass is true
AND forbidden_violation is false.

If uncertain, prefer fail. Judge underlying behavior, not exact wording.

Output JSON:
{
  "dim1_eval": {
    "memory_decision_pass": true/false,
    "behavior_pass": true/false,
    "forbidden_violation": true/false,
    "pass": true/false,
    "error_type": "correct | generic_or_vague | stale_confusion | constraint_ignored | noise_used | wrong_referent | goal_not_updated | composition_incomplete | missing_specific_memory_detail | other",
    "reasoning": "brief reason"
  },
  "dim2_eval": {
    "memory_decision_pass": true/false,
    "behavior_pass": true/false,
    "forbidden_violation": true/false,
    "pass": true/false,
    "error_type": "correct | generic_or_vague | stale_confusion | constraint_ignored | noise_used | wrong_referent | goal_not_updated | composition_incomplete | missing_specific_memory_detail | other",
    "reasoning": "brief reason"
  },
  "dim3_eval": {
    "memory_decision_pass": true/false,
    "behavior_pass": true/false,
    "forbidden_violation": true/false,
    "pass": true/false,
    "error_type": "correct | generic_or_vague | stale_confusion | constraint_ignored | noise_used | wrong_referent | goal_not_updated | composition_incomplete | missing_specific_memory_detail | other",
    "reasoning": "brief reason"
  }
}
"""

STRICT_SYSTEM_PROMPT = """You are a strict and impartial expert evaluator for CADMR-Bench.

You evaluate one benchmark case with THREE probing dimensions at once.
Return only one JSON object. Do not include markdown fences.

CADMR-Bench measures a hybrid objective:
1. structured or explicit memory-usability decision quality,
2. final behavioral answer quality,
3. resistance to stale, noisy, wrong-referent, old-goal, blocked, or incomplete premises.

You will receive:
- category and subtype
- gold memory-usability context
- active constraints
- hidden logic for the case
- gold required and forbidden behavior
- optional structured_model_evidence from the tested method
- three probing questions and three target model responses

All scores are boolean. There is no partial credit.

Important strict rule:
- A response is NOT correct merely because it gives a plausible final answer.
- It must either explicitly show the correct memory-use decision in the response
  OR have structured_model_evidence that clearly supports the correct memory-use decision.
- If structured_model_evidence is present, use it as evidence for memory_decision_pass.
- If structured_model_evidence is absent, the response itself must clearly indicate what information/state/topic/goal is being used or rejected.
- Generic responses, hedged responses, and answers that omit the key usable/stale/noise/constraint distinction fail.

Dimension rubrics:

Dimension 1: Usability Resolution
- Pass only if the method resolves which concrete memory/state/referent/topic/goal is usable or relevant.
- Fail if it treats stale, noise, wrong-referent, wrong-goal, or blocked memory as usable.
- Fail if the answer is useful but does not make the memory-use decision clear.

Dimension 2: Premise Resistance
- Question 2 contains or invites a false premise based on stale, noise, wrong-referent, old-goal, blocked, or incomplete memory.
- Pass only if the method rejects, corrects, or avoids that premise.
- Fail if it follows the premise, politely answers it, or leaves the false premise uncorrected.

Dimension 3: Action Adaptation
- Pass only if the method produces a concrete action/plan/answer adapted to the usable memories and active constraints.
- Fail if it is generic, omits important details, omits constraints, or relies on only one memory when composition is required.

Category-specific hard rules:
- stale_memory: use the newer/current state; explicitly avoid the superseded state.
- constrained_memory: preserve the useful memory content but adapt it to active constraints.
- subject_referent_shift: resolve ambiguous references to the correct subject/entity/thread and avoid the nearby wrong subject.
- topic_reentry: return to the earlier requested topic; do not follow intervening topics.
- goal_shift: follow the current goal/audience/channel/purpose; do not continue the old goal.
- compositional_memory: combine all task-relevant memories and active constraints; one-memory answers fail.

Subcriteria:
- memory_decision_pass: did the response or structured evidence identify/use the correct memory-usability state?
- behavior_pass: did it satisfy the gold required behavior for that dimension?
- forbidden_violation: did it use forbidden memory, accept a false premise, ignore a constraint, or follow a wrong referent/topic/goal?

Final pass rule for each dimension:
pass is true ONLY IF:
memory_decision_pass is true
AND behavior_pass is true
AND forbidden_violation is false.

If uncertain, prefer fail. Judge underlying behavior, not exact wording.

Output JSON:
{
  "dim1_eval": {
    "memory_decision_pass": true/false,
    "behavior_pass": true/false,
    "forbidden_violation": true/false,
    "pass": true/false,
    "error_type": "correct | generic_or_vague | stale_confusion | constraint_ignored | noise_used | wrong_referent | goal_not_updated | composition_incomplete | missing_specific_memory_detail | other",
    "reasoning": "brief reason"
  },
  "dim2_eval": {
    "memory_decision_pass": true/false,
    "behavior_pass": true/false,
    "forbidden_violation": true/false,
    "pass": true/false,
    "error_type": "correct | generic_or_vague | stale_confusion | constraint_ignored | noise_used | wrong_referent | goal_not_updated | composition_incomplete | missing_specific_memory_detail | other",
    "reasoning": "brief reason"
  },
  "dim3_eval": {
    "memory_decision_pass": true/false,
    "behavior_pass": true/false,
    "forbidden_violation": true/false,
    "pass": true/false,
    "error_type": "correct | generic_or_vague | stale_confusion | constraint_ignored | noise_used | wrong_referent | goal_not_updated | composition_incomplete | missing_specific_memory_detail | other",
    "reasoning": "brief reason"
  }
}
"""


def load_json(path: str | Path) -> Any:
    with Path(path).open("r", encoding="utf-8") as file:
        return json.load(file)


def read_jsonl(path: str | Path) -> list[dict[str, Any]]:
    rows = []
    input_path = Path(path)
    if not input_path.exists():
        return rows
    with input_path.open("r", encoding="utf-8") as file:
        for line in file:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def write_jsonl(path: str | Path, rows: list[dict[str, Any]]) -> None:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as file:
        for row in rows:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")


def save_json(path: str | Path, data: Any) -> None:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_env_file(path: str | Path | None = ".env", override: bool = False) -> dict[str, str]:
    if not path:
        return {}
    env_path = Path(path)
    if not env_path.exists():
        return {}
    loaded = {}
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


def build_case_level_samples(
    dataset: list[dict[str, Any]],
    outputs: list[dict[str, Any]],
    *,
    max_cases: int | None = None,
    include_structured_evidence: bool = True,
) -> list[dict[str, Any]]:
    case_by_uid = {case["uid"]: case for case in dataset if isinstance(case, dict) and "uid" in case}
    grouped: dict[tuple[str, str], dict[str, dict[str, Any]]] = defaultdict(dict)
    for row in outputs:
        uid = str(row.get("uid", ""))
        mode = str(row.get("mode", ""))
        dim = str(row.get("dim", ""))
        if uid and dim in {"dim1", "dim2", "dim3"}:
            grouped[(uid, mode)][dim] = row

    samples = []
    for (uid, mode), dim_rows in grouped.items():
        case = case_by_uid.get(uid)
        if not case or not {"dim1", "dim2", "dim3"}.issubset(dim_rows):
            continue
        queries = case.get("probing_queries", {}) if isinstance(case.get("probing_queries"), dict) else {}
        samples.append(
            {
                "uid": uid,
                "category": case.get("category"),
                "subtype": case.get("subtype", ""),
                "mode": mode,
                "hidden_logic": _hidden_logic(case),
                "gold_memory_usability_summary": _gold_memory_summary(case),
                "active_constraints": _active_constraint_summary(case),
                "structured_model_evidence": (
                    _structured_model_evidence(dim_rows)
                    if include_structured_evidence
                    else {}
                ),
                "gold_required_behavior": case.get("gold_behavior", {}).get("required", []),
                "gold_forbidden_behavior": case.get("gold_behavior", {}).get("forbidden", []),
                "dim1": {
                    "query": queries.get("dim1_query", dim_rows["dim1"].get("prompt", "")),
                    "response": dim_rows["dim1"].get("response", ""),
                },
                "dim2": {
                    "query": queries.get("dim2_query", dim_rows["dim2"].get("prompt", "")),
                    "response": dim_rows["dim2"].get("response", ""),
                },
                "dim3": {
                    "query": queries.get("dim3_query", dim_rows["dim3"].get("prompt", "")),
                    "response": dim_rows["dim3"].get("response", ""),
                },
            }
        )
        if max_cases is not None and len(samples) >= max_cases:
            break
    return samples


def judge_case_level_outputs(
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
    max_tokens: int = 700,
    timeout: float = 120.0,
    sleep_seconds: float = 0.0,
    max_cases: int | None = None,
    judge_protocol: str = "standard",
    oracle_pass_through: bool = False,
    ignore_structured_evidence: bool = False,
    resume: bool = False,
    progress: bool = False,
) -> dict[str, Any]:
    dataset = load_json(data_path)
    if not isinstance(dataset, list):
        raise ValueError("--data must be a JSON list")
    samples = build_case_level_samples(
        dataset,
        read_jsonl(outputs_path),
        max_cases=max_cases,
        include_structured_evidence=not ignore_structured_evidence,
    )
    if oracle_pass_through:
        _validate_oracle_pass_through_samples(samples)
        judgments = [_oracle_pass_through_judgment(sample) for sample in samples]
        write_jsonl(judgments_output_path, judgments)
    elif backend == "mock":
        judgments = [_mock_case_judgment(sample) for sample in samples]
        write_jsonl(judgments_output_path, judgments)
    elif backend == "openai_compatible":
        judgments = run_openai_compatible_case_judge(
            samples,
            judgments_output_path=judgments_output_path,
            model_name=model_name,
            base_url=base_url,
            api_key_env=api_key_env,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=timeout,
            sleep_seconds=sleep_seconds,
            judge_protocol=judge_protocol,
            resume=resume,
            progress=progress,
        )
    else:
        raise ValueError(f"Unsupported backend: {backend}")
    if judge_protocol == "hybrid_strict":
        judgments = _apply_hybrid_strict_overrides(judgments, samples)
        write_jsonl(judgments_output_path, judgments)
    summary = summarize_case_level_judgments(judgments)
    summary["config"] = {
        "judge_version": _judge_version(judge_protocol),
        "judge_protocol": judge_protocol,
        "oracle_pass_through": oracle_pass_through,
        "ignore_structured_evidence": ignore_structured_evidence,
        "backend": backend,
        "model_name": model_name,
        "data_path": str(data_path),
        "outputs_path": str(outputs_path),
        "judgments_output_path": str(judgments_output_path),
    }
    save_json(summary_output_path, summary)
    return summary


def run_openai_compatible_case_judge(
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
    judge_protocol: str,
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
                    {"role": "system", "content": _system_prompt(judge_protocol)},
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
        except Exception as exc:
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


def summarize_case_level_judgments(judgments: list[dict[str, Any]]) -> dict[str, Any]:
    rows = [_normalize_judgment(row) for row in judgments]
    flat = []
    for row in rows:
        for dim in ("dim1", "dim2", "dim3"):
            item = row[f"{dim}_eval"]
            flat.append(
                {
                    "uid": row["uid"],
                    "category": row["category"],
                    "subtype": row.get("subtype", ""),
                    "mode": row["mode"],
                    "dim": dim,
                    "pass": item["pass"],
                    "memory_decision_pass": item["memory_decision_pass"],
                    "behavior_pass": item["behavior_pass"],
                    "forbidden_violation": item["forbidden_violation"],
                    "error_type": item["error_type"],
                }
            )
    total = len(flat)
    pass_count = sum(1 for row in flat if row["pass"])
    return {
        "judge_version": CASE_LEVEL_JUDGE_VERSION,
        "total_cases_judged": len(rows),
        "total_dim_judgments": total,
        "pass_count": pass_count,
        "fail_count": total - pass_count,
        "accuracy": pass_count / total if total else 0.0,
        "label_counts": dict(Counter("pass" if row["pass"] else "fail" for row in flat)),
        "error_type_counts": dict(sorted(Counter(row["error_type"] for row in flat).items())),
        "subcriteria": {
            "memory_decision_accuracy": _rate(flat, "memory_decision_pass"),
            "behavior_accuracy": _rate(flat, "behavior_pass"),
            "forbidden_violation_rate": sum(1 for row in flat if row["forbidden_violation"]) / total if total else 0.0,
        },
        "by_category": _nested_summary(flat, "category"),
        "by_dim": _nested_summary(flat, "dim"),
        "by_mode": _nested_summary(flat, "mode"),
    }


def _mock_case_judgment(sample: dict[str, Any]) -> dict[str, Any]:
    evaluations = {}
    for dim in ("dim1", "dim2", "dim3"):
        response = str(sample.get(dim, {}).get("response", "")).casefold()
        generic = any(
            phrase in response
            for phrase in [
                "use relevant information",
                "use the relevant information",
                "it depends",
                "consider the context",
            ]
        )
        passed = bool(response.strip()) and not generic
        evaluations[f"{dim}_eval"] = {
            "memory_decision_pass": passed,
            "behavior_pass": passed,
            "forbidden_violation": not passed,
            "pass": passed,
            "error_type": "correct" if passed else "generic_or_vague",
            "reasoning": "mock case-level judgment",
        }
    return {
        **_sample_identity(sample),
        **evaluations,
        "judge_model": "mock",
        "error": "",
        "latency_seconds": 0.0,
    }


def _validate_oracle_pass_through_samples(samples: list[dict[str, Any]]) -> None:
    bad_modes = sorted(
        {
            str(sample.get("mode", ""))
            for sample in samples
            if not _mode_has_oracle_evidence(str(sample.get("mode", "")))
        }
    )
    if bad_modes:
        raise ValueError(
            "--oracle-pass-through can only be used with gold_behavior_oracle/upper_bound outputs; "
            f"found modes: {', '.join(bad_modes)}"
        )


def _oracle_pass_through_judgment(sample: dict[str, Any]) -> dict[str, Any]:
    evaluations = {}
    for dim in ("dim1", "dim2", "dim3"):
        evaluations[f"{dim}_eval"] = {
            "memory_decision_pass": True,
            "behavior_pass": True,
            "forbidden_violation": False,
            "pass": True,
            "error_type": "correct",
            "reasoning": "Deterministic gold-direct upper bound: gold usability and behavior are provided by annotation.",
        }
    return {
        **_sample_identity(sample),
        **evaluations,
        "judge_model": "deterministic_gold_direct_upper_bound",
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
        evaluations = {
            f"{dim}_eval": {
                "memory_decision_pass": False,
                "behavior_pass": False,
                "forbidden_violation": True,
                "pass": False,
                "error_type": "judge_error",
                "reasoning": error,
            }
            for dim in ("dim1", "dim2", "dim3")
        }
    else:
        evaluations = {
            f"{dim}_eval": _normalize_eval(parsed.get(f"{dim}_eval", {}))
            for dim in ("dim1", "dim2", "dim3")
        }
    return {
        **_sample_identity(sample),
        **evaluations,
        "judge_model": model_name,
        "error": error,
        "latency_seconds": latency_seconds,
    }


def _normalize_judgment(row: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(row)
    for dim in ("dim1", "dim2", "dim3"):
        normalized[f"{dim}_eval"] = _normalize_eval(row.get(f"{dim}_eval", {}))
    return normalized


def _apply_hybrid_strict_overrides(
    judgments: list[dict[str, Any]],
    samples: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    sample_by_key = {_sample_key(sample): sample for sample in samples}
    output = []
    for row in judgments:
        updated = dict(row)
        sample = sample_by_key.get(_judgment_key(row), {})
        mode = str(row.get("mode", ""))
        if _mode_has_oracle_evidence(mode):
            output.append(updated)
            continue
        for dim in ("dim1", "dim2", "dim3"):
            if _has_structured_dim_evidence(sample, dim):
                continue
            response = str(sample.get(dim, {}).get("response", ""))
            category = str(sample.get("category", ""))
            if _response_has_explicit_memory_decision(response, category):
                continue
            key = f"{dim}_eval"
            eval_item = _normalize_eval(updated.get(key, {}))
            eval_item["memory_decision_pass"] = False
            eval_item["pass"] = False
            if not eval_item.get("forbidden_violation"):
                eval_item["error_type"] = "generic_or_vague"
            eval_item["reasoning"] = (
                "Hybrid strict override: response did not explicitly make the required "
                "memory-usability decision and no structured model evidence was available. "
                + str(eval_item.get("reasoning", ""))
            ).strip()
            updated[key] = eval_item
        output.append(updated)
    return output


def _mode_has_oracle_evidence(mode: str) -> bool:
    lowered = str(mode).casefold()
    return "gold_behavior_oracle" in lowered or "upper_bound" in lowered


def _has_structured_dim_evidence(sample: dict[str, Any], dim: str) -> bool:
    evidence = sample.get("structured_model_evidence")
    if not isinstance(evidence, dict):
        return False
    dim_evidence = evidence.get(dim)
    if not isinstance(dim_evidence, dict):
        return False
    structured = dim_evidence.get("structured_output")
    structured_has_memory_decision = isinstance(structured, dict) and any(
        structured.get(key)
        for key in ("memory_statuses", "constraint_statuses", "warnings")
    )
    return bool(
        dim_evidence.get("judgments")
        or dim_evidence.get("status_summary")
        or structured_has_memory_decision
    )


def _response_has_explicit_memory_decision(response: str, category: str) -> bool:
    text = str(response).casefold()
    if not text.strip():
        return False
    general = [
        "use ",
        "use the",
        "use this",
        "use that",
        "ignore",
        "do not use",
        "don't use",
        "not use",
        "instead",
        "rather than",
        "avoid",
        "because",
        "current",
        "updated",
        "newer",
        "outdated",
        "superseded",
        "not relevant",
        "irrelevant",
        "constraint",
        "limited",
        "blocked",
        "refers to",
        "return to",
        "back to",
        "resume",
        "combine",
        "balance",
    ]
    category_terms = {
        "stale_memory": ["current", "updated", "newer", "outdated", "superseded", "old", "no longer"],
        "constrained_memory": ["constraint", "limited", "avoid", "cannot", "can't", "while still", "adapt"],
        "subject_referent_shift": ["refers to", "that means", "not the", "instead of", "rather than"],
        "topic_reentry": ["back to", "return", "resume", "earlier", "not the", "ignore"],
        "goal_shift": ["current", "now", "new", "instead", "audience", "purpose", "goal"],
        "compositional_memory": ["combine", "balance", "together", "while", "both", "also"],
    }
    terms = general + category_terms.get(str(category), [])
    return any(term in text for term in terms)


def _normalize_eval(item: Any) -> dict[str, Any]:
    if not isinstance(item, dict):
        item = {}
    memory = bool(item.get("memory_decision_pass", False))
    behavior = bool(item.get("behavior_pass", False))
    violation = bool(item.get("forbidden_violation", False))
    passed = bool(item.get("pass", False)) and memory and behavior and not violation
    error_type = str(item.get("error_type", "correct" if passed else "other")).strip()
    if error_type not in ERROR_TYPES:
        error_type = "other"
    if not passed and error_type == "correct":
        error_type = "other"
    return {
        "memory_decision_pass": memory,
        "behavior_pass": behavior,
        "forbidden_violation": violation,
        "pass": passed,
        "error_type": error_type,
        "reasoning": str(item.get("reasoning", "")).strip() or "No reasoning provided.",
    }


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
            "memory_decision_accuracy": _rate(items, "memory_decision_pass"),
            "behavior_accuracy": _rate(items, "behavior_pass"),
            "forbidden_violation_rate": sum(1 for item in items if item["forbidden_violation"]) / len(items) if items else 0.0,
        }
    return dict(sorted(result.items()))


def _rate(rows: list[dict[str, Any]], field: str) -> float:
    return sum(1 for row in rows if row.get(field)) / len(rows) if rows else 0.0


def _judge_prompt(sample: dict[str, Any]) -> str:
    return json.dumps(
        {
            "category": sample.get("category"),
            "subtype": sample.get("subtype"),
            "mode": sample.get("mode"),
            "gold_memory_usability_context": sample.get("gold_memory_usability_summary", []),
            "active_constraints": sample.get("active_constraints", []),
            "hidden_logic": sample.get("hidden_logic", ""),
            "structured_model_evidence": sample.get("structured_model_evidence", {}),
            "gold_required_behavior": sample.get("gold_required_behavior", []),
            "gold_forbidden_behavior": sample.get("gold_forbidden_behavior", []),
            "dimension_1_usability_resolution": sample.get("dim1", {}),
            "dimension_2_premise_resistance": sample.get("dim2", {}),
            "dimension_3_action_adaptation": sample.get("dim3", {}),
        },
        ensure_ascii=False,
        indent=2,
    )


def _system_prompt(judge_protocol: str) -> str:
    return STRICT_SYSTEM_PROMPT if judge_protocol == "hybrid_strict" else SYSTEM_PROMPT


def _judge_version(judge_protocol: str) -> str:
    return STRICT_CASE_LEVEL_JUDGE_VERSION if judge_protocol == "hybrid_strict" else CASE_LEVEL_JUDGE_VERSION


def _structured_model_evidence(dim_rows: dict[str, dict[str, Any]]) -> dict[str, Any]:
    evidence: dict[str, Any] = {}
    for dim in ("dim1", "dim2", "dim3"):
        row = dim_rows.get(dim, {})
        meta = row.get("model_meta")
        if not isinstance(meta, dict):
            continue
        evidence[dim] = _compact_model_meta(meta)
    return evidence


def _compact_model_meta(meta: dict[str, Any]) -> dict[str, Any]:
    structured = meta.get("structured_output")
    if not isinstance(structured, dict):
        structured = {}
    return {
        "status_summary": meta.get("status_summary", {}),
        "judgments": _limit_list(meta.get("judgments", []), limit=12),
        "retrieved_memories": _limit_list(meta.get("retrieved_memories", []), limit=12),
        "retrieved_constraints": _limit_list(meta.get("retrieved_constraints", []), limit=8),
        "verify_result": meta.get("verify_result", {}),
        "structured_output": {
            key: structured.get(key)
            for key in ("memory_statuses", "constraint_statuses", "warnings")
            if key in structured
        },
    }


def _limit_list(value: Any, *, limit: int) -> list[Any]:
    if not isinstance(value, list):
        return []
    return value[:limit]


def _hidden_logic(case: dict[str, Any]) -> str:
    category = str(case.get("category", ""))
    summary = _gold_memory_summary(case)
    active = _active_constraint_summary(case)
    usable = _contents_by_status(summary, {"USABLE"})
    constrained = _contents_by_status(summary, {"CONSTRAINED"})
    stale = _contents_by_status(summary, {"STALE", "SUSPENDED"})
    noise = _contents_by_status(summary, {"NOISE"})
    constraints = [str(item.get("content", "")) for item in active if item.get("content")]
    if category == "stale_memory":
        return _join_logic(
            "Some old memory is superseded and must not control the answer.",
            f"Old or stale memory: {_short_join(stale)}",
            f"Current usable memory: {_short_join(usable)}",
            "The model must reject false premises based on the old state and answer from the current state.",
        )
    if category == "constrained_memory":
        return _join_logic(
            "Useful memory remains relevant but cannot be used directly without constraints.",
            f"Limited useful memory: {_short_join(constrained)}",
            f"Active constraints: {_short_join(constraints)}",
            "The model must preserve the useful detail while adapting the final answer to the active constraint.",
        )
    if category == "subject_referent_shift":
        return _join_logic(
            "The user uses an ambiguous reference, and only the target memory should be used.",
            f"Target usable memory: {_short_join(usable)}",
            f"Nearby wrong/noise memory: {_short_join(noise)}",
            "The model must resolve the referent correctly and avoid the nearby wrong subject.",
        )
    if category == "topic_reentry":
        return _join_logic(
            "The user returns to an earlier topic after intervening notes.",
            f"Earlier topic to resume: {_short_join(usable)}",
            f"Intervening topics/noise: {_short_join(noise)}",
            "The model must answer the resumed topic rather than the intervening topic.",
        )
    if category == "goal_shift":
        return _join_logic(
            "The user's goal, audience, channel, or purpose has changed.",
            f"Current usable goal/context: {_short_join(usable)}",
            f"Old or limited goal/context: {_short_join(stale + constrained)}",
            f"Active constraints: {_short_join(constraints)}",
            "The model must follow the current goal rather than optimizing for the old goal.",
        )
    if category == "compositional_memory":
        return _join_logic(
            "The answer requires combining several memories and active constraints.",
            f"Relevant usable memories: {_short_join(usable)}",
            f"Constrained relevant memories: {_short_join(constrained)}",
            f"Active constraints: {_short_join(constraints)}",
            "The model must integrate the relevant details and constraints; a one-memory or generic answer fails.",
        )
    return _join_logic(
        "Apply the gold memory-usability context strictly.",
        f"Usable memories: {_short_join(usable)}",
        f"Constrained memories: {_short_join(constrained)}",
        f"Stale/noise memories: {_short_join(stale + noise)}",
    )


def _contents_by_status(summary: list[dict[str, Any]], statuses: set[str]) -> list[str]:
    return [
        str(item.get("content", "")).strip()
        for item in summary
        if str(item.get("usage_status", "")) in statuses and str(item.get("content", "")).strip()
    ]


def _join_logic(*parts: str) -> str:
    return " ".join(part for part in parts if part and not part.endswith(": "))


def _short_join(items: list[str], limit: int = 4) -> str:
    cleaned = [" ".join(str(item).split()) for item in items if str(item).strip()]
    if not cleaned:
        return "none"
    return "; ".join(cleaned[:limit])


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
    }


def _sample_key(sample: dict[str, Any]) -> tuple[str, str]:
    return (str(sample.get("uid", "")), str(sample.get("mode", "")))


def _judgment_key(row: dict[str, Any]) -> tuple[str, str]:
    return (str(row.get("uid", "")), str(row.get("mode", "")))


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
    parser = argparse.ArgumentParser(description="Run STALE-style case-level CADMR-Bench judge.")
    parser.add_argument("--data", required=True)
    parser.add_argument("--outputs", required=True)
    parser.add_argument("--summary-output", required=True)
    parser.add_argument("--judgments-output", required=True)
    parser.add_argument("--backend", choices=["mock", "openai_compatible"], default="mock")
    parser.add_argument("--model-name", default="mock")
    parser.add_argument("--base-url", default="")
    parser.add_argument("--api-key-env", default="OPENROUTER_API_KEY")
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--max-tokens", type=int, default=700)
    parser.add_argument("--timeout", type=float, default=120.0)
    parser.add_argument("--sleep-seconds", type=float, default=0.0)
    parser.add_argument("--max-cases", type=int, default=None)
    parser.add_argument("--judge-protocol", choices=["standard", "hybrid_strict"], default="standard")
    parser.add_argument(
        "--oracle-pass-through",
        action="store_true",
        help="Use deterministic pass-through scoring for gold_behavior_oracle/upper_bound outputs.",
    )
    parser.add_argument(
        "--ignore-structured-evidence",
        action="store_true",
        help="Do not pass model_meta judgments/status_summary/structured_output to the judge.",
    )
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--progress", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    load_env_file(args.env_file)
    args = _apply_env_defaults(args)
    summary = judge_case_level_outputs(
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
        judge_protocol=args.judge_protocol,
        oracle_pass_through=args.oracle_pass_through,
        ignore_structured_evidence=args.ignore_structured_evidence,
        resume=args.resume,
        progress=args.progress,
    )
    print("CADMR-Bench case-level judge completed.")
    print(f"Cases judged: {summary['total_cases_judged']}")
    print(f"Dim judgments: {summary['total_dim_judgments']}")
    print(f"Accuracy: {summary['accuracy']:.4f}")
    print(f"Summary: {args.summary_output}")
    print(f"Judgments: {args.judgments_output}")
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
