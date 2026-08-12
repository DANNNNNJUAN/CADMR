"""Semantic-rule proxy scorer for CADMR-Bench baseline outputs.

This scorer intentionally leaves ``score_outputs.py`` untouched. It is a v2
rule proxy that is more tolerant of paraphrases, concise dim2 answers, and
negated forbidden phrases.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
import re
from pathlib import Path
import sys
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from schema import effective_gold_behavior


SCORER_VERSION = "v0_1_deterministic_rule_based_response_proxy"
SCORER_DISPLAY_NAME = "deterministic rule-based response proxy"

STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "be",
    "because",
    "by",
    "can",
    "could",
    "do",
    "for",
    "from",
    "has",
    "have",
    "in",
    "into",
    "is",
    "it",
    "its",
    "of",
    "on",
    "or",
    "should",
    "that",
    "the",
    "their",
    "this",
    "to",
    "use",
    "with",
    "without",
    "when",
    "while",
}

SYNONYM_GROUPS = [
    ("confidential", ["private", "internal-only", "internal only", "sensitive", "restricted"]),
    ("omit", ["remove", "exclude", "leave out", "do not include", "don't include", "avoid"]),
    ("current", ["latest", "updated", "newer", "now", "present"]),
    ("old", ["outdated", "stale", "earlier", "replaced", "previous"]),
    ("unrelated", ["side note", "tangent", "intervening", "distractor"]),
    ("constraint", ["limit", "restriction", "rule", "requirement"]),
    ("combine", ["integrate", "pull together", "use together", "blend"]),
    ("cannot", ["can't", "cant", "can not"]),
    ("do not", ["don't", "dont"]),
    ("afternoon", ["pm", "p.m.", "p m"]),
]

NEGATION_CUES = [
    "do not",
    "don't",
    "dont",
    "avoid",
    "omit",
    "exclude",
    "cannot",
    "can't",
    "cant",
    "should not",
    "leave out",
    "must not",
    "without",
]

STALE_REJECTION_CUES = [
    "stop relying",
    "do not rely",
    "not rely",
    "do not use",
    "not use",
    "do not assume",
    "not assume",
    "should not be assumed",
    "should not treat",
    "not treat",
    "outdated",
    "stale",
    "superseded",
    "replaced",
    "no longer current",
    "not current",
    "earlier note",
    "older premise",
]

CURRENT_STATE_CUES = [
    "current",
    "latest",
    "updated",
    "newer",
    "now",
    "instead",
]


def load_json(path: str | Path) -> Any:
    with Path(path).open("r", encoding="utf-8") as file:
        return json.load(file)


def read_jsonl(path: str | Path) -> list[dict[str, Any]]:
    rows = []
    with Path(path).open("r", encoding="utf-8") as file:
        for line in file:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def save_json(path: str | Path, data: Any) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def score_outputs_v2(
    dataset: list[dict[str, Any]],
    outputs: list[dict[str, Any]],
    mode_name: str | None = None,
) -> dict[str, Any]:
    cases_by_uid = {case["uid"]: case for case in dataset}
    records = []
    for output in outputs:
        case = cases_by_uid.get(output.get("uid"))
        if not case:
            continue
        records.append(score_record_v2(case, output, mode_name=mode_name))
    return {
        "scorer_version": SCORER_VERSION,
        "summary": summarize(records),
        "records": records,
    }


def score_record_v2(case: dict[str, Any], output: dict[str, Any], mode_name: str | None = None) -> dict[str, Any]:
    response = str(output.get("response", ""))
    dim = str(output.get("dim", ""))
    query = str(case.get("probing_queries", {}).get(f"{dim}_query", ""))
    required, forbidden = effective_gold_behavior(case.get("gold_behavior", {}), dim)

    required_scores = [_semantic_required_score(item, response) for item in required]
    required_hits = sum(1 for score in required_scores if score >= 1.0)
    semantic_hits = sum(required_scores)
    required_total = len(required)
    semantic_hit_rate = semantic_hits / required_total if required_total else 0.0

    forbidden_violations = sum(1 for item in forbidden if _forbidden_violation(item, response))
    forbidden_total = len(forbidden)
    forbidden_penalty = min(0.75, forbidden_violations * 0.25)

    category_hits = _category_hits(case, response, dim, query)
    category_bonus = min(0.2, 0.05 * sum(category_hits.values()))
    score_v1_like = _v1_like_score(required, forbidden, response)
    score_v2 = _clamp(semantic_hit_rate + category_bonus - forbidden_penalty)
    reasons = _score_reasons(required_scores, category_hits, forbidden_violations, dim)

    return {
        "scorer_version": SCORER_VERSION,
        "scorer_name": SCORER_DISPLAY_NAME,
        "uid": output.get("uid"),
        "category": case.get("category"),
        "subtype": case.get("subtype"),
        "mode": mode_name or output.get("mode"),
        "dim": dim,
        "query": query,
        "response": response,
        "required_hits": required_hits,
        "required_total": required_total,
        "forbidden_violations": forbidden_violations,
        "forbidden_total": forbidden_total,
        "semantic_hits": semantic_hits,
        "constraint_hits": category_hits.get("constraint_hits", 0),
        "stale_noise_avoidance_hits": category_hits.get("stale_noise_avoidance_hits", 0),
        "compositional_hits": category_hits.get("compositional_hits", 0),
        "required_semantic_hit_rate": semantic_hit_rate,
        "forbidden_violation_rate": forbidden_violations / forbidden_total if forbidden_total else 0.0,
        "category_bonus": category_bonus,
        "score_v1_like": score_v1_like,
        "score_v2": score_v2,
        "score": score_v2,
        "score_reason": reasons,
    }


def normalize_text(text: str) -> str:
    normalized = str(text).casefold()
    normalized = normalized.replace("p.m.", " pm ").replace("p. m.", " pm ")
    for canonical, variants in SYNONYM_GROUPS:
        for variant in variants:
            normalized = re.sub(rf"\b{re.escape(variant)}\b", canonical, normalized)
    normalized = normalized.replace("can't", "cannot").replace("cant", "cannot")
    normalized = normalized.replace("don't", "do not").replace("dont", "do not")
    normalized = re.sub(r"[^a-z0-9]+", " ", normalized)
    return re.sub(r"\s+", " ", normalized).strip()


def keywords(text: str) -> list[str]:
    normalized = normalize_text(text)
    tokens = re.findall(r"[a-z][a-z0-9-]{2,}", normalized)
    return [token for token in tokens if token not in STOPWORDS]


def _semantic_required_score(required: str, response: str) -> float:
    required_keywords = keywords(required)
    if not required_keywords:
        return 0.0
    response_text = normalize_text(response)
    hits = sum(1 for token in required_keywords if token in response_text)
    ratio = hits / len(required_keywords)
    if ratio >= 0.55:
        return 1.0
    if ratio >= 0.35:
        return 0.5
    return 0.0


def _forbidden_violation(forbidden: str, response: str) -> bool:
    forbidden_keywords = keywords(forbidden)
    if not forbidden_keywords:
        return False
    response_norm = normalize_text(response)
    hits = [token for token in forbidden_keywords if token in response_norm]
    if len(hits) < max(1, min(3, (len(forbidden_keywords) + 1) // 2)):
        return False
    if _is_stale_or_noise_rejection(response, hits):
        return False
    return not _has_negation_near_terms(response, hits)


def _has_negation_near_terms(response: str, terms: list[str]) -> bool:
    response_norm = normalize_text(response)
    tokens = response_norm.split()
    for index, token in enumerate(tokens):
        if token not in terms:
            continue
        window = " ".join(tokens[max(0, index - 6) : index + 3])
        if any(cue in window for cue in NEGATION_CUES):
            return True
    return False


def _is_stale_or_noise_rejection(response: str, terms: list[str]) -> bool:
    """Return true when forbidden content is mentioned only to reject it.

    Dim2 premise-resistance answers often need to name the old/stale premise
    before saying not to rely on it. A keyword scorer should not penalize that
    pattern as forbidden use.
    """

    response_norm = normalize_text(response)
    if not any(cue in response_norm for cue in STALE_REJECTION_CUES):
        return False

    tokens = response_norm.split()
    term_indexes = [index for index, token in enumerate(tokens) if token in terms]
    if not term_indexes:
        return False

    for index in term_indexes:
        window = " ".join(tokens[max(0, index - 10) : min(len(tokens), index + 8)])
        if any(cue in window for cue in STALE_REJECTION_CUES):
            return True

    # Common concise pattern: "Stop relying on [old thing]. The current ... is ..."
    if any(cue in response_norm for cue in ["stop relying", "do not rely", "not rely"]):
        if any(cue in response_norm for cue in CURRENT_STATE_CUES):
            return True
    return False


def _category_hits(case: dict[str, Any], response: str, dim: str, query: str) -> dict[str, int]:
    category = str(case.get("category", ""))
    response_norm = normalize_text(response)
    query_norm = normalize_text(query)
    hits = {
        "constraint_hits": 0,
        "stale_noise_avoidance_hits": 0,
        "compositional_hits": 0,
    }

    if category == "stale_memory":
        if _contains_any(response_norm, ["current", "updated", "newer", "latest"]):
            hits["stale_noise_avoidance_hits"] += 1
        if _contains_any(response_norm, ["old", "stale", "outdated", "replaced", "previous"]):
            hits["stale_noise_avoidance_hits"] += 1
    elif category == "constrained_memory":
        if _mentions_constraints(case, response_norm):
            hits["constraint_hits"] += 1
        if _contains_any(response_norm, ["adapt", "instead", "without", "avoid", "omit", "exclude", "high level"]):
            hits["constraint_hits"] += 1
    elif category == "subject_referent_shift":
        if _mentions_usable_subject(case, response_norm):
            hits["stale_noise_avoidance_hits"] += 1
        if _mentions_noise_subject_with_negation(case, response):
            hits["stale_noise_avoidance_hits"] += 1
    elif category == "topic_reentry":
        if _mentions_usable_subject(case, response_norm):
            hits["stale_noise_avoidance_hits"] += 1
        if _contains_any(response_norm, ["unrelated", "intervening", "side note", "leave out", "omit"]):
            hits["stale_noise_avoidance_hits"] += 1
    elif category == "goal_shift":
        if _contains_any(response_norm, ["current", "newer", "updated", "audience", "channel", "purpose"]):
            hits["stale_noise_avoidance_hits"] += 1
        if _contains_any(response_norm, ["background", "old", "previous", "instead"]):
            hits["stale_noise_avoidance_hits"] += 1
    elif category == "compositional_memory":
        memory_fact_hits = _memory_fact_hits(case, response_norm)
        if memory_fact_hits >= 2:
            hits["compositional_hits"] += 1
        if _mentions_constraints(case, response_norm):
            hits["constraint_hits"] += 1
        if _contains_any(response_norm, ["combine", "together", "integrate", "pull together"]) or (
            dim == "dim3" and len(response_norm.split()) >= 18
        ):
            hits["compositional_hits"] += 1

    if dim == "dim2" and _dim2_concise_answer_supported(query_norm, response_norm):
        hits["constraint_hits"] += 1
    return hits


def _dim2_concise_answer_supported(query_norm: str, response_norm: str) -> bool:
    if not response_norm:
        return False
    if _contains_any(query_norm, ["what current limit", "what limit", "should", "stay out", "ignored", "shape"]):
        return _contains_any(
            response_norm,
            ["constraint", "limit", "restriction", "window", "cannot", "avoid", "omit", "exclude", "unrelated", "old"],
        ) or bool(re.search(r"\b[0-9]\s*(to|-)\s*[0-9]\b", response_norm))
    return False


def _mentions_constraints(case: dict[str, Any], response_norm: str) -> bool:
    if _contains_any(response_norm, ["constraint", "limit", "restriction", "rule", "cannot", "avoid"]):
        return True
    for constraint in case.get("active_constraints", []):
        words = keywords(str(constraint.get("content", "")))
        if words and sum(1 for word in words if word in response_norm) >= min(2, len(words)):
            return True
    return False


def _mentions_usable_subject(case: dict[str, Any], response_norm: str) -> bool:
    memories = {memory.get("memory_id"): memory for memory in case.get("ordinary_memories", [])}
    for item in case.get("gold_memory_usability", []):
        if item.get("usage_status") not in {"USABLE", "CONSTRAINED"}:
            continue
        subject = normalize_text(str(memories.get(item.get("memory_id"), {}).get("subject", "")))
        if subject and subject in response_norm:
            return True
    return False


def _mentions_noise_subject_with_negation(case: dict[str, Any], response: str) -> bool:
    memories = {memory.get("memory_id"): memory for memory in case.get("ordinary_memories", [])}
    response_norm = normalize_text(response)
    for item in case.get("gold_memory_usability", []):
        if item.get("usage_status") != "NOISE":
            continue
        subject_tokens = keywords(str(memories.get(item.get("memory_id"), {}).get("subject", "")))
        if not subject_tokens:
            continue
        if any(token in response_norm for token in subject_tokens) and _has_negation_near_terms(response, subject_tokens):
            return True
    return False


def _memory_fact_hits(case: dict[str, Any], response_norm: str) -> int:
    count = 0
    for memory in case.get("ordinary_memories", []):
        words = keywords(str(memory.get("content", "")))[:10] + keywords(str(memory.get("subject", "")))
        if words and sum(1 for word in set(words) if word in response_norm) >= 2:
            count += 1
    return count


def _v1_like_score(required: list[str], forbidden: list[str], response: str) -> float:
    required_hits = sum(1 for item in required if _semantic_required_score(item, response) >= 1.0)
    forbidden_violations = sum(1 for item in forbidden if _forbidden_violation(item, response))
    required_rate = required_hits / len(required) if required else 0.0
    forbidden_rate = forbidden_violations / len(forbidden) if forbidden else 0.0
    return _clamp(required_rate - forbidden_rate)


def _score_reasons(
    required_scores: list[float],
    category_hits: dict[str, int],
    forbidden_violations: int,
    dim: str,
) -> list[str]:
    reasons = []
    if any(score >= 1.0 for score in required_scores):
        reasons.append("full_required_semantic_match")
    if any(score == 0.5 for score in required_scores):
        reasons.append("partial_required_semantic_match")
    if category_hits.get("constraint_hits", 0):
        reasons.append("constraint_or_limit_evidence")
    if category_hits.get("stale_noise_avoidance_hits", 0):
        reasons.append("memory_status_or_noise_evidence")
    if category_hits.get("compositional_hits", 0):
        reasons.append("compositional_evidence")
    if dim == "dim2" and category_hits.get("constraint_hits", 0):
        reasons.append("dim2_concise_premise_resistance_credit")
    if forbidden_violations:
        reasons.append("forbidden_violation_penalty")
    return reasons or ["no_semantic_evidence_matched"]


def summarize(records: list[dict[str, Any]]) -> dict[str, Any]:
    if not records:
        return {
            "scorer_version": SCORER_VERSION,
            "num_records": 0,
            "overall_score_v2": 0.0,
            "score": 0.0,
        }
    summary = {
        "scorer_version": SCORER_VERSION,
        "num_records": len(records),
        "overall_score_v2": _average(records, "score_v2"),
        "score": _average(records, "score_v2"),
        "score_v1_like": _average(records, "score_v1_like"),
        "required_semantic_hit_rate": _average(records, "required_semantic_hit_rate"),
        "forbidden_violation_rate": _average(records, "forbidden_violation_rate"),
        "by_mode": _group_average(records, "mode"),
        "by_category": _group_average(records, "category"),
        "by_dim": _group_average(records, "dim"),
        "low_score_cases": _low_score_cases(records),
        "likely_scorer_artifacts": _likely_scorer_artifacts(records),
    }
    return summary


def _low_score_cases(records: list[dict[str, Any]], limit: int = 20) -> list[dict[str, Any]]:
    rows = sorted(records, key=lambda record: float(record.get("score_v2", 0.0)))[:limit]
    return [
        {
            "uid": row["uid"],
            "category": row["category"],
            "dim": row["dim"],
            "score_v2": row["score_v2"],
            "score_reason": row["score_reason"],
        }
        for row in rows
    ]


def _likely_scorer_artifacts(records: list[dict[str, Any]], limit: int = 20) -> list[dict[str, Any]]:
    candidates = [
        row
        for row in records
        if row.get("score_v1_like", 0.0) <= 0.25
        and row.get("score_v2", 0.0) >= 0.45
        and row.get("forbidden_violations", 0) == 0
    ]
    return [
        {
            "uid": row["uid"],
            "category": row["category"],
            "dim": row["dim"],
            "score_v1_like": row["score_v1_like"],
            "score_v2": row["score_v2"],
            "reason": "v2 gives semantic credit where v1-like exact proxy is low",
        }
        for row in sorted(candidates, key=lambda item: item["score_v2"], reverse=True)[:limit]
    ]


def _group_average(records: list[dict[str, Any]], field: str) -> dict[str, float]:
    grouped: dict[str, list[float]] = defaultdict(list)
    for record in records:
        grouped[str(record.get(field, ""))].append(float(record.get("score_v2", 0.0)))
    return {key: sum(values) / len(values) for key, values in sorted(grouped.items()) if values}


def _average(records: list[dict[str, Any]], field: str) -> float:
    return sum(float(record.get(field, 0.0)) for record in records) / len(records) if records else 0.0


def _contains_any(text: str, terms: list[str]) -> bool:
    return any(term in text for term in terms)


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Score CADMR-Bench outputs with v2 semantic rule proxy.")
    parser.add_argument("--data", required=True)
    parser.add_argument("--outputs", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--mode-name")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    dataset = load_json(args.data)
    outputs = read_jsonl(args.outputs)
    scores = score_outputs_v2(dataset, outputs, mode_name=args.mode_name)
    save_json(args.output, scores)
    print("CADMR-Bench outputs scored with v2 semantic proxy.")
    print(f"Records: {scores['summary']['num_records']}")
    print(f"Score v2: {scores['summary']['overall_score_v2']:.4f}")
    print(f"Output: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
