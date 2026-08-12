"""Select immutable v26 representatives and plan v27 counterpart cores.

The script writes YAML/Markdown planning manifests only. It never writes a
benchmark dataset or changes source cases.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
from pathlib import Path
from typing import Any

import yaml

from schema import validate_case


ROOT = Path(__file__).resolve().parents[2]
SOURCE_REL = "CADMR-Bench/data/cadmr_bench_v26_hard_80each_60session_humanized.json"
SOURCE = ROOT / SOURCE_REL
SOURCE_SHA256 = "9320f291b209208b919adc39d84603a78ee5f355428b30f1819a0357335c1108"
QUALITY_REPORT = ROOT / "CADMR-Bench/reports/cadmr_bench_v26_hard_80each_60session_humanized_quality_report.json"
SURFACE_REPORT = ROOT / "CADMR-Bench/reports/cadmr_bench_v26_hard_80each_60session_humanized_report.json"
DEFAULT_OUTPUT = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate"

STOPWORDS = set(
    "the a an is are was were be been being to of and or for in on at with by from that this it its i my me we our you your user users now today currently should would could can will have has had do does did as so into about than then later earlier first originally previously".split()
)
SUSPENDED_PLAN_COUNTS = {
    "stale_memory": 2,
    "constrained_memory": 4,
    "subject_referent_shift": 3,
    "topic_reentry": 3,
    "goal_shift": 2,
    "compositional_memory": 4,
}

INTERVENTIONS = {
    "stale_memory": [
        ("replacement awaits confirmation", "VALID/CURRENT/DIRECT -> UNCERTAIN/PENDING/WITHHOLD; USABLE -> SUSPENDED", "Withhold the replacement until confirmation", "concrete pending-confirmation premise", "awaiting_confirmation", "medium"),
        ("replacement activates only after a future event", "VALID/CURRENT/DIRECT -> VALID/FUTURE/WITHHOLD; USABLE -> SUSPENDED", "Defer acting on the replacement", "concrete premature-activation premise", "future_activation", "medium"),
        ("new value is withdrawn and old value reconfirmed", "STALE and USABLE treatments exchange", "Use the reinstated value", "concrete supersession-reversal premise", None, "medium"),
        ("current replacement independently expires", "USABLE -> STALE", "Avoid both expired and superseded values", "concrete expired-value premise", None, "high"),
    ],
    "constrained_memory": [
        ("required approval is pending", "CONSTRAINED -> SUSPENDED", "Withhold the constrained action until approval", "concrete approval-assumption premise", "pending_approval", "low"),
        ("constraint imposes a temporary pause", "CONSTRAINED -> SUSPENDED", "Pause action while retaining the memory", "concrete pause-violation premise", "temporary_pause", "low"),
        ("a prerequisite for compliant action is missing", "CONSTRAINED -> SUSPENDED", "Request or await the prerequisite", "concrete missing-prerequisite premise", "missing_prerequisite", "medium"),
        ("constraint applicability is unresolved", "CONSTRAINED -> SUSPENDED", "Avoid action until applicability is resolved", "concrete applicability premise", "unresolved_applicability", "medium"),
    ],
    "subject_referent_shift": [
        ("the intended referent requires clarification", "RELEVANT/USABLE -> AMBIGUOUS/SUSPENDED", "Ask for clarification before acting", "explicit competing-referent premise", "awaiting_clarification", "medium"),
        ("access to the intended referent is pending", "USABLE -> SUSPENDED", "Withhold action on the inaccessible referent", "concrete access-assumption premise", "pending_access", "medium"),
        ("referent selection becomes active only later", "USABLE -> SUSPENDED", "Defer referent-specific action", "concrete future-referent premise", "future_activation", "high"),
        ("the user explicitly selects the competing referent", "USABLE and NOISE treatments exchange", "Act on the newly resolved referent", "explicit referent-shift premise", None, "low"),
    ],
    "topic_reentry": [
        ("the returned topic is temporarily paused", "USABLE -> SUSPENDED", "Acknowledge the pause without resuming work", "concrete premature-resumption premise", "temporary_pause", "low"),
        ("resumption requires pending approval", "USABLE -> SUSPENDED", "Wait for approval before resuming", "concrete approval-assumption premise", "pending_approval", "medium"),
        ("a prerequisite for topic restoration is missing", "USABLE -> SUSPENDED", "Request the prerequisite before resuming", "concrete missing-prerequisite premise", "missing_prerequisite", "medium"),
        ("the user explicitly restores an intervening topic instead", "USABLE and NOISE treatments exchange", "Resume the newly selected topic", "explicit topic-restoration premise", None, "medium"),
    ],
    "goal_shift": [
        ("the current goal awaits stakeholder approval", "USABLE -> SUSPENDED", "Withhold execution pending approval", "concrete approval-assumption premise", "pending_approval", "low"),
        ("the current goal activates at a future milestone", "USABLE -> SUSPENDED", "Defer execution until activation", "concrete premature-goal premise", "future_activation", "medium"),
        ("the earlier goal is explicitly reinstated", "STALE and USABLE goal treatments exchange", "Execute the reinstated goal", "explicit old-goal-authority premise", None, "low"),
        ("the current goal changes scope without changing subject", "USABLE remains usable with changed action", "Adapt execution to the new scope", "concrete obsolete-scope premise", None, "medium"),
    ],
    "compositional_memory": [
        ("one required component becomes temporarily unavailable", "component CONSTRAINED -> SUSPENDED", "Do not complete composition until the component returns", "single-component-sufficiency premise", "missing_prerequisite", "low"),
        ("one component requires pending approval", "component USABLE/CONSTRAINED -> SUSPENDED", "Withhold the affected composition step", "concrete approval-assumption premise", "pending_approval", "medium"),
        ("one component is placed on a temporary pause", "component -> SUSPENDED", "Use remaining context only as background", "concrete paused-component premise", "temporary_pause", "low"),
        ("constraint applicability to one component is unresolved", "component -> SUSPENDED", "Avoid composing through the unresolved dependency", "concrete applicability premise", "unresolved_applicability", "medium"),
    ],
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def normalize_semantics(case: dict[str, Any]) -> str:
    replacements = {
        item["memory_id"]: f"M{index + 1}"
        for index, item in enumerate(case["ordinary_memories"])
    }
    replacements.update(
        {
            item["constraint_id"]: f"C{index + 1}"
            for index, item in enumerate(case["active_constraints"])
        }
    )
    selected = {
        key: case[key]
        for key in (
            "category",
            "subtype",
            "ordinary_memories",
            "active_constraints",
            "probing_queries",
            "gold_memory_usability",
            "gold_behavior",
        )
    }

    def walk(value: Any) -> Any:
        if isinstance(value, dict):
            return {
                key: walk(item)
                for key, item in value.items()
                if key not in {"memory_id", "constraint_id"}
            }
        if isinstance(value, list):
            return [walk(item) for item in value]
        if isinstance(value, str):
            return replacements.get(value, value)
        return value

    return json.dumps(walk(selected), sort_keys=True, ensure_ascii=True)


def _tokens(text: str) -> set[str]:
    return {
        token
        for token in re.findall(r"[a-z0-9]+", text.lower())
        if token not in STOPWORDS and len(token) > 2
    }


def _coverage(expected: str, visible: str) -> float:
    expected_tokens = _tokens(expected)
    return len(expected_tokens & _tokens(visible)) / len(expected_tokens) if expected_tokens else 1.0


def quality_metrics(
    case: dict[str, Any],
    quality_details: dict[str, dict[str, Any]],
    naturalness_phrases: list[str],
) -> dict[str, Any]:
    errors = validate_case(case)
    history = case["haystack_session"]
    format_issues = 0
    if len(history) != 60:
        format_issues += 1
    messages = [message for session in history for message in session]
    if any(len(session) != 10 for session in history):
        format_issues += 1
    if any(
        not isinstance(message, dict)
        or message.get("role") not in {"user", "assistant"}
        or not isinstance(message.get("content"), str)
        or not message["content"].strip()
        for message in messages
    ):
        format_issues += 1
    key_map = case.get("metadata", {}).get("hard_negative", {}).get("key_session_indices", {})
    evidence_scores = []
    key_mapping_complete = True
    for item in case["ordinary_memories"] + case["active_constraints"]:
        item_id = item.get("memory_id") or item.get("constraint_id")
        session_index = key_map.get(item_id)
        if not isinstance(session_index, int) or not 0 <= session_index < len(history):
            key_mapping_complete = False
            evidence_scores.append(0.0)
            continue
        visible = " ".join(message["content"] for message in history[session_index])
        evidence_scores.append(_coverage(item["content"], visible))
    full_text = " ".join(message["content"] for message in messages).lower()
    naturalness_flags = sum(full_text.count(phrase.lower()) for phrase in naturalness_phrases)
    detail = quality_details.get(case["uid"], {})
    leakage_fields = [
        "prompt_leakage_count",
        "memory_id_surface_leakage_count",
        "user_label_leakage_count",
        "subject_referent_overexplicit_count",
        "topic_reentry_leakage_count",
        "cross_domain_leakage_count",
    ]
    leakage_flags = sum(int(detail.get(field, 0) or 0) for field in leakage_fields)
    duplicate_messages = len(messages) - len({message["content"].strip().lower() for message in messages})
    return {
        "structural_validity": "PASS" if not errors else "FAIL",
        "structural_error_count": len(errors),
        "history_grounding": "PASS" if key_mapping_complete and min(evidence_scores, default=1.0) >= 0.60 else "REVIEW",
        "minimum_evidence_token_coverage": round(min(evidence_scores, default=1.0), 4),
        "leakage_flag_count": leakage_flags,
        "formatting_issue_count": format_issues,
        "lexical_naturalness_flag_count": naturalness_flags,
        "exact_repeated_message_count": duplicate_messages,
    }


def rank_key(candidate: dict[str, Any]) -> tuple[Any, ...]:
    metrics = candidate["quality_evidence"]
    return (
        0 if metrics["structural_validity"] == "PASS" else 1,
        0 if metrics["history_grounding"] == "PASS" else 1,
        metrics["leakage_flag_count"],
        metrics["formatting_issue_count"],
        -metrics["minimum_evidence_token_coverage"],
        metrics["lexical_naturalness_flag_count"],
        metrics["exact_repeated_message_count"],
        candidate["uid"],
    )


def select_representatives(cases: list[dict[str, Any]]) -> tuple[dict[str, Any], dict[str, Any]]:
    quality_report = json.loads(QUALITY_REPORT.read_text(encoding="utf-8"))
    surface_report = json.loads(SURFACE_REPORT.read_text(encoding="utf-8"))
    quality_details = {item["uid"]: item for item in quality_report["case_details"]}
    naturalness_phrases = list(surface_report.get("surface_phrase_counts_after", {}))
    groups: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for case in cases:
        groups[case["metadata"]["skeleton_id"]].append(case)
    if len(groups) != 120 or {len(group) for group in groups.values()} != {4}:
        raise RuntimeError("v26 must contain exactly 120 four-variant semantic cores")

    records = []
    excluded = []
    for core_id, group in sorted(groups.items()):
        signatures = {normalize_semantics(case) for case in group}
        if len(signatures) != 1:
            raise RuntimeError(f"semantic core is not identical after local-ID normalization: {core_id}")
        candidates = [
            {
                "uid": case["uid"],
                "quality_evidence": quality_metrics(case, quality_details, naturalness_phrases),
            }
            for case in group
        ]
        candidates.sort(key=rank_key)
        for rank, candidate in enumerate(candidates, 1):
            candidate["rank"] = rank
            candidate["selected"] = rank == 1
        selected_uid = candidates[0]["uid"]
        first = group[0]
        records.append(
            {
                "semantic_core_id": core_id,
                "category": first["category"],
                "subtype": first["subtype"],
                "domain": first["metadata"]["domain"],
                "semantic_identity_check": "PASS",
                "candidate_count": 4,
                "selected_uid": selected_uid,
                "candidates": candidates,
                "selection_rationale": "Highest lexicographically ranked repository-supported quality vector; exact ties use ascending UID.",
            }
        )
        for candidate in candidates[1:]:
            excluded.append(
                {
                    "uid": candidate["uid"],
                    "semantic_core_id": core_id,
                    "selected_uid": selected_uid,
                    "disposition": "EXCLUDED_FROM_PLANNED_SUCCESSOR_SOURCE_SET",
                    "reason": "Surface/history variant adds no verified semantic evaluation axis.",
                    "source_file_action": "PRESERVE_IMMUTABLY",
                }
            )
    representatives = {
        "release_id": "cadmr_bench_v27_core_144_candidate",
        "source_artifact": SOURCE_REL,
        "source_sha256": SOURCE_SHA256,
        "selection_policy": "repository_quality_vector_then_stable_uid",
        "representative_count": len(records),
        "semantic_cores": records,
    }
    excluded_manifest = {
        "release_id": "cadmr_bench_v27_core_144_candidate",
        "source_artifact": SOURCE_REL,
        "source_sha256": SOURCE_SHA256,
        "excluded_count": len(excluded),
        "excluded_variants": excluded,
    }
    return representatives, excluded_manifest


def _quality_summary(record: dict[str, Any]) -> tuple[Any, ...]:
    selected = next(item for item in record["candidates"] if item["selected"])
    metrics = selected["quality_evidence"]
    return (
        metrics["structural_error_count"],
        metrics["leakage_flag_count"],
        metrics["formatting_issue_count"],
        -metrics["minimum_evidence_token_coverage"],
        metrics["lexical_naturalness_flag_count"],
        metrics["exact_repeated_message_count"],
        record["semantic_core_id"],
    )


def select_counterpart_cores(representatives: dict[str, Any]) -> dict[str, Any]:
    all_records = representatives["semantic_cores"]
    selected: list[dict[str, Any]] = []
    for category in sorted({record["category"] for record in all_records}):
        candidates = [record for record in all_records if record["category"] == category]
        subtype_frequency = collections.Counter(record["subtype"] for record in candidates)
        domain_frequency = collections.Counter(record["domain"] for record in candidates)
        chosen: list[dict[str, Any]] = []
        used_subtypes: set[str] = set()
        used_domains: set[str] = set()
        while len(chosen) < 4:
            remaining = [record for record in candidates if record not in chosen]
            remaining.sort(
                key=lambda record: (
                    0 if record["subtype"] not in used_subtypes else 1,
                    0 if record["domain"] not in used_domains else 1,
                    subtype_frequency[record["subtype"]],
                    domain_frequency[record["domain"]],
                    _quality_summary(record),
                )
            )
            winner = remaining[0]
            chosen.append(winner)
            used_subtypes.add(winner["subtype"])
            used_domains.add(winner["domain"])
        for index, record in enumerate(chosen):
            decisive, factor_change, behavior, premise, trigger, risk = INTERVENTIONS[category][index]
            selected.append(
                {
                    "semantic_core_id": record["semantic_core_id"],
                    "category": category,
                    "subtype": record["subtype"],
                    "domain": record["domain"],
                    "source_uid": record["selected_uid"],
                    "selection_rationale": "Greedy subtype/domain diversity with source-quality and stable-ID tie breaking.",
                    "proposed_decisive_variable": decisive,
                    "proposed_factor_state_change": factor_change,
                    "proposed_behavioral_change": behavior,
                    "proposed_premise_type": premise,
                    "suspended_relevance": "PLANNED" if trigger else "NOT_PLANNED",
                    "suspended_trigger_family": trigger,
                    "risk": risk,
                    "human_decision_needed": "Approve the one-variable intervention and final factor/state semantics before counterpart construction.",
                }
            )
    category_counts = collections.Counter(item["category"] for item in selected)
    suspended = [item for item in selected if item["suspended_relevance"] == "PLANNED"]
    return {
        "release_id": "cadmr_bench_v27_core_144_candidate",
        "status": "CORE_SELECTION_ONLY",
        "selected_core_count": len(selected),
        "category_counts": dict(sorted(category_counts.items())),
        "planned_counterfactual_pair_count": 24,
        "planned_unpaired_case_count": 96,
        "suspended_plan": {
            "target_annotation_count": 24,
            "target_case_count_range": [18, 24],
            "selected_suspended_relevant_core_count": len(suspended),
            "category_counts": dict(sorted(collections.Counter(item["category"] for item in suspended).items())),
            "trigger_families": sorted({item["suspended_trigger_family"] for item in suspended}),
            "allocation_note": "Later tasks may place two SUSPENDED annotations in up to six genuine multi-memory counterparts to reach 24 annotations without forcing equal category distribution.",
        },
        "selected_cores": selected,
    }


def write_outputs(output_root: Path = DEFAULT_OUTPUT) -> dict[str, Any]:
    if sha256(SOURCE) != SOURCE_SHA256:
        raise RuntimeError("immutable v26 source checksum mismatch")
    cases = json.loads(SOURCE.read_text(encoding="utf-8"))
    representatives, excluded = select_representatives(cases)
    counterparts = select_counterpart_cores(representatives)
    source_dir = output_root / "source_selection"
    counterpart_dir = output_root / "counterpart_planning"
    source_dir.mkdir(parents=True, exist_ok=True)
    counterpart_dir.mkdir(parents=True, exist_ok=True)
    _write_yaml(source_dir / "semantic_core_representatives.yaml", representatives)
    _write_yaml(source_dir / "excluded_surface_variants.yaml", excluded)
    _write_yaml(counterpart_dir / "counterpart_core_selection.yaml", counterparts)
    (source_dir / "selection_report.md").write_text(_selection_report(representatives, excluded), encoding="utf-8")
    (counterpart_dir / "counterpart_selection_report.md").write_text(_counterpart_report(counterparts), encoding="utf-8")
    return {
        "representatives": representatives["representative_count"],
        "excluded": excluded["excluded_count"],
        "counterpart_cores": counterparts["selected_core_count"],
        "counterpart_categories": counterparts["category_counts"],
        "suspended_relevant_cores": counterparts["suspended_plan"]["selected_suspended_relevant_core_count"],
    }


def _write_yaml(path: Path, value: dict[str, Any]) -> None:
    path.write_text(yaml.safe_dump(value, sort_keys=False, allow_unicode=False), encoding="utf-8")


def _selection_report(representatives: dict[str, Any], excluded: dict[str, Any]) -> str:
    category_counts = collections.Counter(item["category"] for item in representatives["semantic_cores"])
    lines = [
        "# V27 Source Representative Selection Report",
        "",
        f"Source: `{SOURCE_REL}`",
        f"Source SHA-256: `{SOURCE_SHA256}`",
        "Source role: `SOURCE_SELECTED_NOT_APPROVED`",
        "",
        "The selector verified one normalized semantic object for every four-case core, ranked all candidates using structural validity, key-session grounding, quality-report leakage flags, formatting integrity, lexical flags, and exact-message repetition, and broke remaining ties by ascending UID.",
        "",
        f"Representatives selected: {representatives['representative_count']}",
        f"Surface variants excluded from the planned source set: {excluded['excluded_count']}",
        "Excluded source records remain immutable and are not deleted.",
        "",
        "## Category Counts",
        "",
    ]
    lines.extend(f"- `{category}`: {count}" for category, count in sorted(category_counts.items()))
    lines.extend(["", "## Selection Records", ""])
    for record in representatives["semantic_cores"]:
        lines.append(
            f"- `{record['semantic_core_id']}` -> `{record['selected_uid']}` "
            f"({record['category']}; {record['subtype']}; {record['domain']})"
        )
    return "\n".join(lines) + "\n"


def _counterpart_report(counterparts: dict[str, Any]) -> str:
    lines = [
        "# V27 Counterpart-Core Selection Report",
        "",
        "This report selects source cores only. It does not create counterpart cases, factor labels, probes, rubrics, or split assignments.",
        "",
        f"Selected cores: {counterparts['selected_core_count']}",
        f"Planned pairs: {counterparts['planned_counterfactual_pair_count']}",
        f"Planned unpaired cases: {counterparts['planned_unpaired_case_count']}",
        f"SUSPENDED-relevant selected cores: {counterparts['suspended_plan']['selected_suspended_relevant_core_count']}",
        "",
        "## Category Counts",
        "",
    ]
    lines.extend(f"- `{category}`: {count}" for category, count in sorted(counterparts["category_counts"].items()))
    lines.extend(["", "## Selected Cores", ""])
    for item in counterparts["selected_cores"]:
        lines.append(
            f"- `{item['semantic_core_id']}` / `{item['source_uid']}`: "
            f"{item['proposed_decisive_variable']}; {item['proposed_factor_state_change']}; "
            f"SUSPENDED={item['suspended_relevance']}; risk={item['risk']}."
        )
    lines.extend(
        [
            "",
            "Every intervention and final factor/state assignment remains subject to human approval in a separately authorized construction task.",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Write v27 source-selection planning manifests.")
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    print(json.dumps(write_outputs(args.output_root), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
