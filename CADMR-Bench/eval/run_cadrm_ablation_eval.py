"""Run CADMR-Bench ablation variants without modifying CADMR core.

Supported ablations:
- binary_status: use a binary-only judge directly. It never asks for or
  receives CADMR five-state usability labels.
- single_store: preload active constraints as ordinary memory text and remove
  the active-constraint side channel from retrieval, judging, generation, and
  verification.
- retrieve_then_verify: retrieve ordinary memories, skip pre-answer usability
  reasoning, answer from plain retrieved context, then rely on a generic
  post-hoc constraint verifier.

The output JSONL schema matches run_cadrm_eval.py so existing CADMR-Bench
judges and analysis scripts can be reused.
"""

from __future__ import annotations

import argparse
from datetime import UTC, datetime
import json
from pathlib import Path
import sys
import tempfile
import time
from typing import Any
import uuid


EVAL_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = EVAL_ROOT.parents[1]
if str(EVAL_ROOT) not in sys.path:
    sys.path.insert(0, str(EVAL_ROOT))
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import run_cadrm_eval as cadrm_runner  # noqa: E402
from cadmr.answer_generator import ConstrainedAnswerGenerator, LLMConstrainedAnswerGenerator  # noqa: E402
from cadmr.config import get_env, get_int_env, load_dotenv  # noqa: E402
from cadmr.openrouter_client import OpenRouterClient  # noqa: E402
from cadmr.pipeline import CADMRPipeline  # noqa: E402
from cadmr.retrieval import MemoryRetriever  # noqa: E402
from cadmr.schemas import ActiveConstraint, MemoryJudgment, OrdinaryMemory, QueryInfo  # noqa: E402
from cadmr.stores import ActiveConstraintStore, OrdinaryMemoryStore, RawInteractionLog  # noqa: E402
from cadmr.usability_judge import LLMUsabilityJudge, MemoryUsabilityJudge  # noqa: E402
from cadmr.verifier import AnswerVerifier, LLMAnswerVerifier  # noqa: E402


ABLATIONS = {"binary_status", "single_store", "retrieve_then_verify"}
DIMS = ["dim1_query", "dim2_query", "dim3_query"]


def run_ablation_eval(
    dataset_path: str | Path,
    output_path: str | Path,
    *,
    ablation: str,
    mode_name: str | None = None,
    model_name: str = "cadrm-rule",
    retrieval: str = "broad",
    subject_mode: str = "case",
    replay_mode: str = "raw_log",
    llm_components: str = "all",
    openrouter_base_url: str | None = None,
    api_key_env: str = "OPENROUTER_API_KEY",
    timeout: int | None = None,
    limit: int | None = None,
    resume: bool = False,
    progress: bool = False,
) -> list[dict[str, Any]]:
    if ablation not in ABLATIONS:
        raise ValueError(f"unsupported ablation: {ablation}")
    cases = cadrm_runner.load_json(dataset_path)
    if not isinstance(cases, list):
        raise ValueError("--data must be a JSON list")
    mode_name = mode_name or f"cadrm_ablation_{ablation}"
    tasks = _build_tasks(cases, mode_name)
    output = Path(output_path)
    existing_rows = cadrm_runner.read_jsonl(output) if resume else []
    completed = {_record_key(row) for row in existing_rows}
    pending = [task for task in tasks if _record_key(task) not in completed]
    if limit is not None:
        pending = pending[:limit]

    progress_bar = cadrm_runner.ProgressBar(total=len(tasks), initial=len(completed), enabled=progress)
    new_rows: list[dict[str, Any]] = []
    for task in pending:
        started = time.monotonic()
        response = ""
        error = ""
        meta: dict[str, Any] = {}
        try:
            result = run_ablation_case_dim(
                task["case"],
                task["dim"],
                ablation=ablation,
                retrieval=retrieval,
                subject_mode=subject_mode,
                replay_mode=replay_mode,
                llm_components=llm_components,
                model_name=model_name,
                openrouter_base_url=openrouter_base_url,
                api_key_env=api_key_env,
                timeout=timeout,
            )
            response = cadrm_runner.extract_response_text(result)
            meta = cadrm_runner.result_to_meta(result)
            meta["ablation"] = ablation
        except Exception as exc:
            error = f"{exc.__class__.__name__}: {exc}"
        new_rows.append(
            {
                "uid": task["uid"],
                "category": task["category"],
                "subtype": task["subtype"],
                "mode": mode_name,
                "dim": task["dim"],
                "prompt": task["query"],
                "model_name": model_name,
                "response": response,
                "backend": "cadrm_ablation",
                "error": error,
                "latency_seconds": time.monotonic() - started,
                "model_meta": meta,
            }
        )
        progress_bar.advance()
    progress_bar.finish()
    cadrm_runner.write_jsonl(output, existing_rows + new_rows)
    return new_rows


def run_ablation_case_dim(
    case: dict[str, Any],
    dim: str,
    *,
    ablation: str,
    retrieval: str = "broad",
    subject_mode: str = "case",
    replay_mode: str = "raw_log",
    llm_components: str = "all",
    model_name: str = "cadrm-rule",
    openrouter_base_url: str | None = None,
    api_key_env: str = "OPENROUTER_API_KEY",
    timeout: int | None = None,
):
    with tempfile.TemporaryDirectory(prefix="cadmr_bench_ablation_") as temp_dir:
        pipeline = create_ablation_pipeline(
            Path(temp_dir),
            case=case,
            ablation=ablation,
            broad_retrieval=(retrieval == "broad"),
            llm_components=llm_components,
            model_name=model_name,
            openrouter_base_url=openrouter_base_url,
            api_key_env=api_key_env,
            timeout=timeout,
        )
        _install_benchmark_extractor(pipeline, case, llm_components, subject_mode)
        if ablation == "single_store":
            preload_single_store_case(pipeline, case, subject_mode=subject_mode)
        else:
            cadrm_runner.preload_case_memories(pipeline, case, subject_mode=subject_mode)
        cadrm_runner.replay_haystack(pipeline, case.get("haystack_session", []), replay_mode=replay_mode)
        dim_key = f"{dim}_query" if not dim.endswith("_query") else dim
        return pipeline.run(case["probing_queries"][dim_key])


def create_ablation_pipeline(
    temp_dir: Path,
    *,
    case: dict[str, Any],
    ablation: str,
    broad_retrieval: bool = True,
    llm_components: str = "all",
    model_name: str = "cadrm-rule",
    openrouter_base_url: str | None = None,
    api_key_env: str = "OPENROUTER_API_KEY",
    timeout: int | None = None,
) -> CADMRPipeline:
    raw_log = RawInteractionLog(temp_dir / "raw_interactions.jsonl")
    ordinary_store = OrdinaryMemoryStore(temp_dir / "ordinary_memory.json")
    constraint_store = ActiveConstraintStore(temp_dir / "active_constraints.json")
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

    constraints = [] if ablation == "single_store" else build_active_constraints(case)
    retriever: Any
    if ablation == "single_store":
        retriever = SingleStoreRetriever(ordinary_store, broad=broad_retrieval)
    else:
        retriever = MemoryRetriever(ordinary_store, constraint_store, broad=broad_retrieval)

    if ablation == "binary_status":
        usability_judge = BinaryStatusJudge(llm_client)
    elif ablation == "retrieve_then_verify":
        usability_judge = AllRetrievedUsableJudge()
    else:
        usability_judge = LLMUsabilityJudge(llm_client) if llm_client else MemoryUsabilityJudge()

    if ablation == "retrieve_then_verify":
        answer_generator: Any = PlainContextAnswerGenerator(llm_client)
        answer_verifier: Any = GenericConstraintVerifier(llm_client) if llm_client else AnswerVerifier()
    else:
        answer_generator = (
            LLMConstrainedAnswerGenerator(llm_client)
            if llm_client
            else ConstrainedAnswerGenerator()
        )
        answer_verifier = LLMAnswerVerifier(llm_client) if llm_client else AnswerVerifier()

    return CADMRPipeline(
        raw_log=raw_log,
        ordinary_store=ordinary_store,
        constraint_store=constraint_store,
        retriever=retriever,
        usability_judge=usability_judge,
        answer_generator=answer_generator,
        answer_verifier=answer_verifier,
    )


class BinaryStatusJudge:
    """Binary-only memory judge.

    This intentionally does not call LLMUsabilityJudge or MemoryUsabilityJudge.
    It asks for, or heuristically produces, only usable/unusable decisions and
    therefore removes CADMR's five-state pre-answer reasoning from this ablation.
    """

    def __init__(self, llm_client: Any | None = None, base_judge: Any | None = None) -> None:
        self.llm_client = llm_client
        self.base_judge = base_judge
        self.last_diagnostics: dict[str, Any] = {}

    def judge(
        self,
        query_info: QueryInfo,
        memories: list[OrdinaryMemory],
        constraints: list[ActiveConstraint],
    ) -> list[MemoryJudgment]:
        self.last_diagnostics = {
            "ablation": "binary_status",
            "judge_type": "binary_only",
            "five_state_judge_used": False,
        }
        if not memories:
            return []
        decisions = self._llm_binary_decisions(query_info, memories, constraints) if self.llm_client else {}
        return [
            self._binary_judgment(
                memory,
                usable=decisions.get(memory.memory_id, self._heuristic_usable(query_info, memory)),
            )
            for memory in memories
        ]

    def _llm_binary_decisions(
        self,
        query_info: QueryInfo,
        memories: list[OrdinaryMemory],
        constraints: list[ActiveConstraint],
    ) -> dict[str, bool]:
        prompt = self._build_binary_prompt(query_info, memories, constraints)
        try:
            raw = self.llm_client.complete_json(prompt)
        except Exception as error:
            self.last_diagnostics["binary_llm_error"] = str(error)
            return {}
        decisions = raw.get("decisions", [])
        if not isinstance(decisions, list):
            return {}
        output: dict[str, bool] = {}
        for item in decisions:
            if not isinstance(item, dict):
                continue
            memory_id = str(item.get("memory_id", ""))
            decision = str(item.get("decision", "")).strip().lower()
            if memory_id:
                output[memory_id] = decision == "usable"
        self.last_diagnostics["binary_decisions_from_llm"] = len(output)
        return output

    def _build_binary_prompt(
        self,
        query_info: QueryInfo,
        memories: list[OrdinaryMemory],
        constraints: list[ActiveConstraint],
    ) -> str:
        payload = {
            "query": query_info.model_dump(),
            "memories": [
                {
                    "memory_id": memory.memory_id,
                    "content": memory.content,
                    "subject": memory.subject,
                    "scope": memory.scope,
                }
                for memory in memories
            ],
            "active_constraints": [
                {
                    "constraint_id": constraint.constraint_id,
                    "content": constraint.content,
                    "subject": constraint.subject,
                    "scope": constraint.scope,
                }
                for constraint in constraints
            ],
        }
        return f"""
You are running a strict binary ablation.

Classify each memory only as:
- usable: it can be used as context for answering the current query.
- unusable: it should not be used as context for answering the current query.

Do not produce or reason with CADMR's five-state labels. Do not output:
USABLE, CONSTRAINED, STALE, SUSPENDED, NOISE, blocked_by, allowed_use, or
forbidden_use. Return JSON only:
{{
  "decisions": [
    {{"memory_id": "...", "decision": "usable|unusable", "reason": "brief binary reason"}}
  ]
}}

Input:
{json.dumps(payload, ensure_ascii=False, indent=2)}
""".strip()

    def _heuristic_usable(self, query_info: QueryInfo, memory: OrdinaryMemory) -> bool:
        query_text = " ".join(
            [
                query_info.query,
                query_info.query_intent,
                query_info.resolved_subject,
                " ".join(query_info.query_scope),
            ]
        ).casefold()
        memory_text = " ".join([memory.content, memory.subject, " ".join(memory.scope)]).casefold()
        query_tokens = _tokens(query_text)
        memory_tokens = _tokens(memory_text)
        if query_tokens.intersection(memory_tokens):
            return True
        return not query_tokens

    def _binary_judgment(self, memory: OrdinaryMemory, *, usable: bool) -> MemoryJudgment:
        if usable:
            return MemoryJudgment(
                memory_id=memory.memory_id,
                usage_status="USABLE",
                truth_status="unknown",
                actionability="directly_actionable",
                blocked_by=[],
                replaced_by=[],
                allowed_use="Binary ablation: use this memory as context if it seems relevant.",
                forbidden_use="",
                reason="Binary-only ablation marked this memory usable without five-state reasoning.",
            )
        return MemoryJudgment(
            memory_id=memory.memory_id,
            usage_status="NOISE",
            truth_status="unknown",
            actionability="not_actionable",
            blocked_by=[],
            replaced_by=[],
            allowed_use="",
            forbidden_use="Binary ablation: do not use this memory.",
            reason="Binary-only ablation marked this memory unusable without five-state reasoning.",
        )

    def _collapse(self, judgment: MemoryJudgment) -> MemoryJudgment:
        """Compatibility helper for older tests; not used by judge()."""
        if judgment.usage_status in {"USABLE", "CONSTRAINED"}:
            return judgment.model_copy(
                update={
                    "usage_status": "USABLE",
                    "blocked_by": [],
                    "allowed_use": "Binary usable: use this memory as relevant context.",
                    "forbidden_use": "",
                    "reason": f"Binary ablation collapsed {judgment.usage_status} to usable.",
                }
            )
        return judgment.model_copy(
            update={
                "usage_status": "NOISE",
                "truth_status": "irrelevant",
                "actionability": "not_actionable",
                "blocked_by": [],
                "allowed_use": "",
                "forbidden_use": "Binary unusable: do not use this memory for the current query.",
                "reason": f"Binary ablation collapsed {judgment.usage_status} to unusable.",
            }
        )


class AllRetrievedUsableJudge:
    """No pre-answer usability reasoning.

    The retrieve-then-verify ablation should behave like plain retrieval plus a
    post-hoc verifier. Returning synthetic "all usable" judgments would create
    structured evidence that the case-level judge can reward, so this judge
    deliberately emits no memory-usability decisions.
    """

    last_diagnostics = {"ablation": "retrieve_then_verify", "judge_type": "no_pre_answer_usability"}

    def judge(
        self,
        query_info: QueryInfo,
        memories: list[OrdinaryMemory],
        constraints: list[ActiveConstraint],
    ) -> list[MemoryJudgment]:
        return []


class SingleStoreRetriever:
    """Retrieve all memory-like items from one ordinary store only."""

    def __init__(self, ordinary_store: OrdinaryMemoryStore, broad: bool = True) -> None:
        self.ordinary_store = ordinary_store
        self.broad = broad

    def retrieve(self, query_info: QueryInfo) -> tuple[list[OrdinaryMemory], list[ActiveConstraint]]:
        return self.retrieve_for_query(query_info)

    def retrieve_for_query(self, query_info: QueryInfo) -> tuple[list[OrdinaryMemory], list[ActiveConstraint]]:
        memories = [
            memory
            for memory in self.ordinary_store.list_all()
            if memory.status in {"active", "stale"}
        ]
        if not self.broad and query_info.query_scope:
            query_scopes = set(query_info.query_scope)
            memories = [memory for memory in memories if query_scopes.intersection(memory.scope)]
        return memories, []


class PlainContextAnswerGenerator:
    """Plain answer generator without CADMR structured judgment guidance."""

    def __init__(self, llm_client: Any | None = None) -> None:
        self.llm_client = llm_client

    def generate(
        self,
        query_info: QueryInfo | None,
        judgments: list[MemoryJudgment],
        constraints: list[ActiveConstraint],
        memories: list[OrdinaryMemory] | None = None,
        revision_context: dict | None = None,
    ) -> str:
        if query_info is None:
            return ""
        memories = memories or []
        if self.llm_client is None:
            return self._fallback_answer(query_info, memories, constraints)
        prompt = self._build_prompt(query_info, memories, constraints, revision_context)
        try:
            raw = self.llm_client.complete_json(prompt)
        except Exception:
            return self._fallback_answer(query_info, memories, constraints)
        answer = raw.get("answer") if isinstance(raw, dict) else None
        if isinstance(answer, str) and answer.strip():
            return answer.strip()
        return self._fallback_answer(query_info, memories, constraints)

    def _build_prompt(
        self,
        query_info: QueryInfo,
        memories: list[OrdinaryMemory],
        constraints: list[ActiveConstraint],
        revision_context: dict | None = None,
    ) -> str:
        payload = {
            "query": query_info.query,
            "retrieved_memories": [
                {
                    "content": memory.content,
                    "subject": memory.subject,
                    "scope": memory.scope,
                }
                for memory in memories
            ],
            "active_constraints": [
                {
                    "content": constraint.content,
                    "subject": constraint.subject,
                    "scope": constraint.scope,
                    "priority": constraint.priority,
                    "strength": constraint.strength,
                }
                for constraint in constraints
            ],
            "revision_context": revision_context or {},
        }
        return f"""
You are a plain retrieval-augmented answer generator used for an ablation.

Answer the user directly and concisely using the retrieved context and active
constraints if they seem relevant. You are not given memory-usability labels and
must not perform or mention CADMR-style structured memory judgment. Return JSON
only:
{{"answer": "user-facing answer"}}

Input:
{json.dumps(payload, ensure_ascii=False, indent=2)}
""".strip()

    def _fallback_answer(
        self,
        query_info: QueryInfo,
        memories: list[OrdinaryMemory],
        constraints: list[ActiveConstraint],
    ) -> str:
        parts = [query_info.query]
        if memories:
            parts.append("Retrieved context: " + " ".join(memory.content for memory in memories[:3]))
        if constraints:
            parts.append("Constraints: " + " ".join(constraint.content for constraint in constraints[:3]))
        return "\n".join(parts)


class GenericConstraintVerifier:
    """Post-hoc verifier that checks only final-answer constraints."""

    def __init__(self, llm_client: Any) -> None:
        self.llm_client = llm_client

    def verify(
        self,
        answer: str,
        judgments: list[MemoryJudgment],
        constraints: list[ActiveConstraint],
        goal_plan: dict | None = None,
        structured_output: dict | None = None,
    ) -> dict:
        prompt = self._build_prompt(answer, constraints)
        try:
            raw = self.llm_client.complete_json(prompt)
        except Exception as error:
            return {
                "pass": False,
                "violations": [{"type": "other", "evidence": str(error), "related_id": ""}],
                "missing_components": [],
                "needs_revision": True,
                "reason": f"Generic verifier failed: {error}",
                "verifier_type": "generic_constraint_llm",
            }
        return self._normalize(raw)

    def _build_prompt(self, answer: str, constraints: list[ActiveConstraint]) -> str:
        constraints_json = json.dumps(
            [constraint.model_dump() for constraint in constraints],
            ensure_ascii=False,
            indent=2,
        )
        return f"""
You are a generic post-hoc answer verifier.

Check only whether the answer violates the active constraints. Do not perform
memory usability reasoning. Do not classify memories as stale, noise, usable, or
constrained. Return JSON only:
{{
  "pass": true,
  "violations": [
    {{"type": "constraint_violation | unsupported_claim | generic_or_vague | other", "evidence": "...", "related_id": "..."}}
  ],
  "missing_components": [],
  "needs_revision": false,
  "reason": "brief reason"
}}

Active constraints:
{constraints_json}

Answer:
{answer}
""".strip()

    def _normalize(self, raw: Any) -> dict[str, Any]:
        if not isinstance(raw, dict):
            raw = {}
        violations = raw.get("violations", [])
        if not isinstance(violations, list):
            violations = []
        missing = raw.get("missing_components", [])
        if not isinstance(missing, list):
            missing = []
        passed = not violations and not missing and bool(raw.get("pass", not violations and not missing))
        return {
            "pass": passed,
            "violations": violations,
            "missing_components": missing,
            "needs_revision": not passed,
            "reason": str(raw.get("reason", "Generic verifier completed.")),
            "verifier_type": "generic_constraint_llm",
        }


def preload_single_store_case(
    pipeline: CADMRPipeline,
    case: dict[str, Any],
    *,
    subject_mode: str = "case",
) -> None:
    timestamp = datetime.now(UTC).isoformat()
    for memory in case.get("ordinary_memories", []):
        if not isinstance(memory, dict):
            continue
        pipeline.ordinary_store.add(
            OrdinaryMemory(
                memory_id=str(memory.get("memory_id", "")).strip() or str(uuid.uuid4()),
                content=str(memory.get("content", "")),
                subject=cadrm_runner._memory_subject(memory, subject_mode),
                scope=cadrm_runner._list_of_strings(memory.get("scope")) or ["general"],
                stability=str(memory.get("stability", "long_term")),
                status="active",
                confidence=float(memory.get("confidence", 1.0)),
                evidence_ids=[f"bench:{case.get('uid', '')}:{memory.get('memory_id', '')}"],
                created_at=str(memory.get("created_at", timestamp)),
                updated_at=str(memory.get("updated_at", timestamp)),
            )
        )
    for constraint in case.get("active_constraints", []):
        if not isinstance(constraint, dict):
            continue
        constraint_id = str(constraint.get("constraint_id", "")).strip() or str(uuid.uuid4())
        item_id = uuid.uuid5(
            uuid.NAMESPACE_URL,
            f"{case.get('uid', '')}:{constraint_id}:single_store_item",
        )
        pipeline.ordinary_store.add(
            OrdinaryMemory(
                memory_id=f"single_store_item::{item_id}",
                content=str(constraint.get("content", "")),
                subject=cadrm_runner._memory_subject(constraint, subject_mode),
                scope=cadrm_runner._list_of_strings(constraint.get("scope")) or ["general"],
                stability="long_term",
                status="active",
                confidence=float(constraint.get("confidence", 1.0)),
                evidence_ids=[f"bench:{case.get('uid', '')}:{constraint_id}"],
                created_at=str(constraint.get("created_at", timestamp)),
                updated_at=str(constraint.get("updated_at", timestamp)),
            )
        )


def build_active_constraints(case: dict[str, Any]) -> list[ActiveConstraint]:
    timestamp = datetime.now(UTC).isoformat()
    constraints: list[ActiveConstraint] = []
    for constraint in case.get("active_constraints", []):
        if not isinstance(constraint, dict):
            continue
        constraint_id = str(constraint.get("constraint_id", "")).strip() or str(uuid.uuid4())
        constraints.append(
            ActiveConstraint(
                constraint_id=constraint_id,
                content=str(constraint.get("content", "")),
                subject=str(constraint.get("subject", "user")),
                scope=cadrm_runner._list_of_strings(constraint.get("scope")) or ["general"],
                priority=cadrm_runner._valid_choice(str(constraint.get("priority", "high")), {"high", "medium", "low"}, "high"),
                strength=cadrm_runner._valid_choice(str(constraint.get("strength", "hard")), {"hard", "soft"}, "hard"),
                valid_time=cadrm_runner._dict_value(constraint.get("valid_time")),
                status=cadrm_runner._valid_choice(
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
    return constraints


def _tokens(text: str) -> set[str]:
    import re

    stop = {
        "the",
        "and",
        "for",
        "with",
        "that",
        "this",
        "what",
        "should",
        "could",
        "would",
        "about",
        "from",
        "into",
        "when",
        "then",
        "than",
        "user",
    }
    return {
        token
        for token in re.findall(r"[a-z0-9][a-z0-9_-]{2,}", text.casefold())
        if token not in stop
    }


def _install_benchmark_extractor(
    pipeline: CADMRPipeline,
    case: dict[str, Any],
    llm_components: str,
    subject_mode: str,
) -> None:
    fallback = cadrm_runner.BenchmarkQueryExtractor(
        scope=cadrm_runner._case_scopes(case),
        subject=cadrm_runner._memory_subject({"subject": "user"}, subject_mode),
    )
    if llm_components == "none":
        pipeline.extractor = fallback
    elif llm_components == "all":
        pipeline.extractor = cadrm_runner.AnswerTriggerFallbackExtractor(
            primary=pipeline.extractor,
            fallback=fallback,
        )


def create_openrouter_client(
    *,
    model_name: str,
    base_url: str | None = None,
    api_key_env: str = "OPENROUTER_API_KEY",
    timeout: int | None = None,
) -> OpenRouterClient:
    import os

    return OpenRouterClient(
        api_key=os.getenv(api_key_env),
        model=model_name,
        base_url=base_url,
        timeout=timeout,
    )


def _build_tasks(cases: list[dict[str, Any]], mode_name: str) -> list[dict[str, Any]]:
    tasks: list[dict[str, Any]] = []
    for case in cases:
        for dim in DIMS:
            tasks.append(
                {
                    "uid": case["uid"],
                    "category": case["category"],
                    "subtype": case.get("subtype", ""),
                    "mode": mode_name,
                    "dim": dim.replace("_query", ""),
                    "query": case["probing_queries"][dim],
                    "case": case,
                }
            )
    return tasks


def _record_key(row: dict[str, Any]) -> tuple[str, str, str]:
    return (str(row.get("uid", "")), str(row.get("mode", "")), str(row.get("dim", "")))


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run CADMR-Bench CADMR ablation eval.")
    parser.add_argument("--data", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--ablation", choices=sorted(ABLATIONS), required=True)
    parser.add_argument("--mode-name")
    parser.add_argument("--model-name", default="cadrm-rule")
    parser.add_argument("--retrieval", choices=["broad", "scoped"], default="broad")
    parser.add_argument("--subject-mode", choices=["user", "case"], default="case")
    parser.add_argument("--replay-mode", choices=["raw_log", "pipeline"], default="raw_log")
    parser.add_argument("--llm-components", choices=["none", "all"], default="all")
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
    rows = run_ablation_eval(
        args.data,
        args.output,
        ablation=args.ablation,
        mode_name=args.mode_name,
        model_name=args.model_name,
        retrieval=args.retrieval,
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
    total = len(cadrm_runner.read_jsonl(args.output))
    errors = sum(1 for row in cadrm_runner.read_jsonl(args.output) if row.get("error"))
    print("CADMR-Bench ablation eval completed.")
    print(f"Ablation: {args.ablation}")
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
