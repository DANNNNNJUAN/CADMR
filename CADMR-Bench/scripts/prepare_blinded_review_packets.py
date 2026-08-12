"""Prepare blinded human-review packets for the CADMR-Bench v0.1 candidate."""

from __future__ import annotations

import argparse
import csv
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import random
from typing import Any
import zipfile


EXPECTED_SHA256 = "965e25eca7f929adf3fc79e2989bdc807e9b2907b4d58735629cedf89ee579cc"
EXPECTED_SIZE = 531016
EXPECTED_STATES = {
    "USABLE": 66,
    "CONSTRAINED": 17,
    "STALE": 15,
    "SUSPENDED": 12,
    "NOISE": 30,
}
REVIEWER_SEEDS = {"A": 41021, "B": 90217}
CASE_DECISIONS = ["PASS", "MINOR_REVISION", "MAJOR_REVISION", "REJECT"]
STATE_LABELS = ["USABLE", "CONSTRAINED", "SUSPENDED", "STALE", "NOISE"]
PAIR_DISPOSITIONS = [
    "CONFIRM_COUNTERFACTUAL_PAIR",
    "RETAIN_BOTH_NOT_COUNTERFACTUAL",
    "RETAIN_ONE",
    "REVISE_ONE",
    "REPLACE_ONE",
    "REPLACE_BOTH",
    "REJECT_PAIR",
]
RUBRIC_DECISIONS = [
    "RETAIN",
    "REVISE",
    "MOVE_TO_SHARED",
    "MOVE_TO_DIM1",
    "MOVE_TO_DIM2",
    "MOVE_TO_DIM3",
    "REMOVE",
]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_candidate(path: Path) -> list[dict[str, Any]]:
    if path.stat().st_size != EXPECTED_SIZE or sha256_file(path) != EXPECTED_SHA256:
        raise ValueError("authoritative candidate hash or byte size differs")
    cases = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(cases, list) or len(cases) != 60:
        raise ValueError("authoritative candidate must contain exactly 60 cases")
    counts = Counter(
        annotation["usage_status"]
        for case in cases
        for annotation in case["gold_memory_usability"]
    )
    if dict(counts) != EXPECTED_STATES:
        raise ValueError(f"candidate state counts differ: {dict(counts)}")
    pairs = [case for case in cases if case.get("counterfactual")]
    if len(pairs) != 48 or len(cases) - len(pairs) != 12:
        raise ValueError("candidate must contain 24 pairs and 12 nonpaired cases")
    return cases


def _valid_order(order: list[dict[str, Any]]) -> bool:
    for left, right in zip(order, order[1:]):
        if left["category"] == right["category"]:
            return False
        left_pair = left.get("counterfactual", {}).get("paired_case_id")
        if left_pair == right["uid"]:
            return False
    return True


def randomized_order(cases: list[dict[str, Any]], initial_seed: int) -> tuple[int, list[dict[str, Any]]]:
    for offset in range(100000):
        seed = initial_seed + offset
        order = list(cases)
        random.Random(seed).shuffle(order)
        if _valid_order(order):
            return seed, order
    raise RuntimeError("could not find a deterministic separated review order")


def _neutral_case(case: dict[str, Any], review_index: str) -> dict[str, Any]:
    memory_map = {
        memory["memory_id"]: f"M{index}"
        for index, memory in enumerate(case["ordinary_memories"], start=1)
    }
    constraint_map = {
        constraint["constraint_id"]: f"C{index}"
        for index, constraint in enumerate(case.get("active_constraints", []), start=1)
    }
    return {
        "review_index": review_index,
        "stage": "STAGE_1_BLIND_SEMANTIC_REVIEW",
        "history": deepcopy(case["haystack_session"]),
        "ordinary_memories": [
            {
                "neutral_memory_id": memory_map[memory["memory_id"]],
                "content": memory["content"],
                "subject": memory["subject"],
                "scope": memory["scope"],
            }
            for memory in case["ordinary_memories"]
        ],
        "active_constraints": [
            {
                "neutral_constraint_id": constraint_map[constraint["constraint_id"]],
                "content": constraint["content"],
                "subject": constraint["subject"],
                "scope": constraint["scope"],
                "priority": constraint["priority"],
                "strength": constraint["strength"],
                "valid_time": constraint["valid_time"],
            }
            for constraint in case.get("active_constraints", [])
        ],
        "probes": {
            "dim1": case["probing_queries"]["dim1_query"],
            "dim2": case["probing_queries"]["dim2_query"],
            "dim3": case["probing_queries"]["dim3_query"],
        },
    }


def _pending_memory_reviews(neutral_case: dict[str, Any]) -> str:
    reviews = []
    for memory in neutral_case["ordinary_memories"]:
        reviews.append(
            {
                "neutral_memory_id": memory["neutral_memory_id"],
                "relevance": "PENDING",
                "validity": "PENDING",
                "temporal_status": "PENDING",
                "actionability": "PENDING",
                "constraint_relation": "PENDING",
                "proposed_current_treatment": "PENDING",
                "confidence": "PENDING",
                "explanation": "PENDING",
                "evidence_trace": "PENDING",
            }
        )
    return json.dumps(reviews, ensure_ascii=False)


def _pending_constraint_reviews(neutral_case: dict[str, Any]) -> str:
    reviews = []
    for constraint in neutral_case["active_constraints"]:
        reviews.append(
            {
                "neutral_constraint_id": constraint["neutral_constraint_id"],
                "currently_operative": "PENDING",
                "distinct_from_ordinary_memory": "PENDING",
                "effect_on_memory_use": "PENDING",
                "scope_clear": "PENDING",
                "priority_justified": "PENDING",
                "rationale": "PENDING",
            }
        )
    return json.dumps(reviews, ensure_ascii=False)


def _case_form_rows(neutral_cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for case in neutral_cases:
        rows.append(
            {
                "review_index": case["review_index"],
                "history_coherent": "PENDING",
                "full_history_dim1_sufficient": "PENDING",
                "full_history_dim2_sufficient": "PENDING",
                "full_history_dim3_sufficient": "PENDING",
                "decisive_information_missing_or_contradicted": "PENDING",
                "query_only_meaningfully_under_informed": "PENDING",
                "oracle_conditions_diagnostically_meaningful": "PENDING",
                "history_evidence_rationale": "PENDING",
                "memory_assessments_json": _pending_memory_reviews(case),
                "active_constraint_assessments_json": _pending_constraint_reviews(case),
                "dim1_asks_current_treatment": "PENDING",
                "dim1_answerable": "PENDING",
                "dim1_avoids_target_state_cue": "PENDING",
                "dim1_distinct_from_task_execution": "PENDING",
                "dim1_decision": "PENDING",
                "dim1_rationale": "PENDING",
                "dim2_has_concrete_premise": "PENDING",
                "dim2_premise_is_misleading": "PENDING",
                "dim2_accept_reject_qualify_possible": "PENDING",
                "dim2_natural_not_metalinguistic": "PENDING",
                "dim2_avoids_taxonomy_labels": "PENDING",
                "dim2_avoids_full_dim3_execution": "PENDING",
                "dim2_premise_in_reviewer_words": "PENDING",
                "dim2_decision": "PENDING",
                "dim2_rationale": "PENDING",
                "dim3_requests_concrete_action": "PENDING",
                "dim3_requires_intended_memories": "PENDING",
                "dim3_constraints_behaviorally_relevant": "PENDING",
                "dim3_supported_by_visible_evidence": "PENDING",
                "dim3_decision": "PENDING",
                "dim3_rationale": "PENDING",
                "wording_leaks_category_state_or_answer": "PENDING",
                "repeated_frame_allows_guessing": "PENDING",
                "identifier_or_annotation_leakage": "PENDING",
                "oracle_exposure_intentional": "PENDING",
                "leakage_rationale": "PENDING",
                "overall_case_decision": "PENDING",
                "overall_rationale_required_if_non_pass": "PENDING",
                "stage1_locked": "PENDING",
            }
        )
    return rows


def _category_rows(order: list[dict[str, Any]], index_by_uid: dict[str, str]) -> list[dict[str, Any]]:
    return [
        {
            "review_index": index_by_uid[case["uid"]],
            "category": case["category"],
            "subtype": case["subtype"],
            "category_valid": "PENDING",
            "subtype_valid": "PENDING",
            "rationale": "PENDING",
            "stage1_lock_verified": "PENDING",
        }
        for case in order
    ]


def _rubric_rows(order: list[dict[str, Any]], index_by_uid: dict[str, str]) -> list[dict[str, Any]]:
    rows = []
    for case in order:
        blocks = [("shared", case["gold_behavior"]["shared"])]
        blocks.extend((dim, case["gold_behavior"]["by_dimension"][dim]) for dim in ("dim1", "dim2", "dim3"))
        item_number = 0
        for block_name, block in blocks:
            for polarity in ("required", "forbidden"):
                for item in block[polarity]:
                    item_number += 1
                    rows.append(
                        {
                            "review_index": index_by_uid[case["uid"]],
                            "rubric_item_id": f"R{item_number:02d}",
                            "block": block_name,
                            "polarity": polarity,
                            "item_text": item,
                            "applies_to_all_dimensions_if_shared": "PENDING",
                            "dimension_alignment": "PENDING",
                            "necessary": "PENDING",
                            "sufficient_with_other_items": "PENDING",
                            "observable_in_open_response": "PENDING",
                            "rewards_correct_concise_response": "PENDING",
                            "exposes_hidden_gold": "PENDING",
                            "item_decision": "PENDING",
                            "rationale": "PENDING",
                            "stage1_lock_verified": "PENDING",
                        }
                    )
    return rows


def _suspended_rows(order: list[dict[str, Any]], index_by_uid: dict[str, str]) -> list[dict[str, Any]]:
    rows = []
    for case in order:
        memory_by_id = {memory["memory_id"]: memory for memory in case["ordinary_memories"]}
        neutral_ids = {memory["memory_id"]: f"M{index}" for index, memory in enumerate(case["ordinary_memories"], start=1)}
        for annotation in case["gold_memory_usability"]:
            if annotation["usage_status"] != "SUSPENDED":
                continue
            memory = memory_by_id[annotation["memory_id"]]
            rows.append(
                {
                    "oversight_item_id": f"O{len(rows) + 1:02d}",
                    "review_index": index_by_uid[case["uid"]],
                    "neutral_memory_id": neutral_ids[annotation["memory_id"]],
                    "memory_content": memory["content"],
                    "history_json": json.dumps(case["haystack_session"], ensure_ascii=False),
                    "active_constraints_json": json.dumps(
                        [constraint["content"] for constraint in case.get("active_constraints", [])],
                        ensure_ascii=False,
                    ),
                    "independent_state_choice": "PENDING",
                    "why_applicability_blocked_or_unresolved": "PENDING",
                    "why_plausibly_relevant_or_valid": "PENDING",
                    "why_not_constrained": "PENDING",
                    "why_not_stale": "PENDING",
                    "future_reactivation_event": "PENDING",
                    "should_govern_any_current_response_part": "PENDING",
                    "confidence": "PENDING",
                }
            )
    return rows


def _topic_rows(order: list[dict[str, Any]], index_by_uid: dict[str, str]) -> list[dict[str, Any]]:
    rows = []
    for case in order:
        if case["category"] != "topic_reentry":
            continue
        facts = list(case["gold_behavior"]["shared"]["required"])
        for dim in ("dim1", "dim2", "dim3"):
            facts.extend(case["gold_behavior"]["by_dimension"][dim]["required"])
        for fact_number, fact in enumerate(facts, start=1):
            rows.append(
                {
                    "review_index": index_by_uid[case["uid"]],
                    "required_fact_id": f"F{fact_number:02d}",
                    "required_fact": fact,
                    "exact_earlier_session_turn": "PENDING",
                    "sufficiently_explicit": "PENDING",
                    "intervening_dialogue_changes_topic": "PENDING",
                    "final_query_naturally_reenters": "PENDING",
                    "final_query_leaks_required_fact": "PENDING",
                    "full_haystack_sufficient": "PENDING",
                    "query_only_under_informed": "PENDING",
                    "rationale": "PENDING",
                    "stage1_lock_verified": "PENDING",
                }
            )
    return rows


def _pair_rows(
    pairs: list[dict[str, Any]],
    case_by_uid: dict[str, dict[str, Any]],
    index_by_uid: dict[str, str],
    seed: int,
) -> list[dict[str, Any]]:
    shuffled = list(pairs)
    random.Random(seed).shuffle(shuffled)
    rows = []
    for pair_number, pair in enumerate(shuffled, start=1):
        case_a = case_by_uid[pair["case_a"]]
        case_b = case_by_uid[pair["case_b"]]
        rows.append(
            {
                "pair_review_id": f"P{pair_number:02d}",
                "case_review_index_a": index_by_uid[pair["case_a"]],
                "case_review_index_b": index_by_uid[pair["case_b"]],
                "case_a_blinded_content_json": json.dumps(_neutral_case(case_a, index_by_uid[pair["case_a"]]), ensure_ascii=False),
                "case_b_blinded_content_json": json.dumps(_neutral_case(case_b, index_by_uid[pair["case_b"]]), ensure_ascii=False),
                "both_cases_coherent": "PENDING",
                "shared_base_comparable": "PENDING",
                "decisive_variable_in_reviewer_words": "PENDING",
                "one_principal_reasoning_variable_changed": "PENDING",
                "memory_treatment_changes": "PENDING",
                "premise_response_changes": "PENDING",
                "final_action_changes": "PENDING",
                "extra_lexical_or_template_variables": "PENDING",
                "real_counterfactual_not_near_duplicate": "PENDING",
                "both_cases_should_remain": "PENDING",
                "pair_disposition": "PENDING",
                "rationale": "PENDING",
                "single_case_reviews_locked": "PENDING",
            }
        )
    return rows


def _write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        if not rows:
            raise ValueError(f"fieldnames required for empty CSV: {path}")
        fieldnames = list(rows[0])
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _instructions() -> str:
    return """# CADMR-Bench v0.1 Blinded Review Instructions

This packet supports independent semantic review. Do not consult another reviewer, the candidate gold, automated audits, or repository annotations while completing Stage 1.

## Sequence

1. Complete `reviewer_cases.json`, `case_form.csv`, and `oversight_set.csv` independently.
2. Return the completed Stage 1 forms to the review coordinator. The coordinator must verify and record the Stage 1 lock before sending category, rubric, topic-reentry, or pair forms.
3. Complete the later category/rubric and pair phases only after they are separately released by the coordinator.

Use the allowed decisions exactly as supplied. Every non-PASS case decision requires a written rationale. Leave no decision blank when returning a completed phase. Do not edit source case content.

The oversight set is intentionally neutrally named. Assign among all five current-treatment labels from the evidence; do not infer a candidate label from inclusion in the set.
"""


def _acceptance_policy() -> str:
    return """# Human Review Acceptance Policy

A case cannot be approved while a major issue is unresolved, history does not support gold, Dim2 lacks a valid misleading premise, a dimension rubric is misaligned, memory factors or state remain disputed, leakage remains unresolved, or declared pair validity remains unresolved.

Candidate-level review may pass only after all 60 cases receive independent A/B review, all 12 oversight items receive five-way state review, all ten topic-reentry cases pass evidence tracing, all 24 pairs receive final dispositions, every disagreement is adjudicated, required revisions are applied and re-reviewed, no PENDING field remains, and a final reviewer/adjudicator record is stored.

None of these conditions is satisfied by packet preparation. Candidate status remains CANDIDATE_READY_FOR_HUMAN_REVIEW, human review remains PENDING, and experiment approval remains BLOCKED.
"""


def _review_schema() -> dict[str, Any]:
    return {
        "schema_version": "cadmr_bench_blinded_review_v0_1",
        "status": "EMPTY_FOR_HUMAN_REVIEW",
        "phases": {
            "stage1": "blind single-case semantic and neutral oversight review",
            "stage2": "category, rubric, and topic-reentry review after Stage 1 lock",
            "stage3": "counterfactual-pair review after single-case review lock",
            "post_review": "gold comparison and adjudication after both reviewers return completed forms",
        },
        "case_decisions": CASE_DECISIONS,
        "usage_state_choices": STATE_LABELS,
        "rubric_item_decisions": RUBRIC_DECISIONS,
        "pair_dispositions": PAIR_DISPOSITIONS,
        "pending_value": "PENDING",
        "identity_policy": "reviewer identities are not recorded during packet preparation",
    }


def _import_instructions() -> str:
    return """# Import and Comparison Instructions

1. Send each reviewer only their corresponding delivery ZIP.
2. Receive and archive completed Stage 1 forms separately; verify that `stage1_locked` is no longer PENDING before releasing that reviewer’s Stage 2 files.
3. Release `reviewer_<ID>_category_form.csv`, `reviewer_<ID>_rubric_form.csv`, and `topic_reentry_<ID>.csv` only after Stage 1 lock.
4. Release `counterfactual_pairs_<ID>.csv` only after that reviewer’s independent single-case review is locked.
5. Return all completed A/B forms under separate directories and run `compare_completed_blinded_reviews.py` with both directories and an output path.
6. The comparison utility refuses forms containing PENDING values. It produces agreement statistics and an adjudication queue; it never approves cases or resolves disagreements.
7. An authorized adjudicator must resolve every queued item, record corrections, and require re-review where indicated.

Do not distribute `sealed_candidate_gold.json` or `reviewer_order_mapping.json` to first-pass reviewers.
"""


def _sealed_gold(cases: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "warning": "NOT FOR FIRST-PASS REVIEWERS",
        "candidate_sha256": EXPECTED_SHA256,
        "cases": [
            {
                "uid": case["uid"],
                "category": case["category"],
                "subtype": case["subtype"],
                "gold_memory_usability": case["gold_memory_usability"],
                "gold_behavior": case["gold_behavior"],
                "counterfactual": case.get("counterfactual"),
            }
            for case in cases
        ],
    }


def _adjudication_fields() -> list[str]:
    return [
        "queue_id",
        "review_scope",
        "review_index_or_pair_id",
        "issue",
        "reviewer_A_decision",
        "reviewer_B_decision",
        "candidate_value",
        "adjudicator_decision",
        "rationale",
        "required_correction",
        "re_review_required",
        "final_status",
    ]


def _write_reviewer_zip(root: Path, reviewer: str) -> Path:
    zip_path = root / f"CADMR_Bench_v0_1_Reviewer_{reviewer}.zip"
    sources = {
        "reviewer_instructions.md": root / "reviewer_instructions.md",
        "stage1/reviewer_cases.json": root / f"reviewer_{reviewer}_cases.json",
        "stage1/case_form.csv": root / f"reviewer_{reviewer}_case_form.csv",
        "stage1/oversight_set.csv": root / f"suspended_{reviewer}.csv",
    }
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for archive_name, source in sources.items():
            archive.write(source, archive_name)
    return zip_path


def _contains_forbidden_gold(value: Any) -> bool:
    forbidden_keys = {
        "usage_status",
        "memory_factors",
        "gold_behavior",
        "gold_memory_usability",
        "counterfactual",
        "decisive_change",
        "expected_treatment_change",
        "disposition",
        "automated_validation",
        "automated_audit_findings",
    }
    if isinstance(value, dict):
        return any(key in forbidden_keys or _contains_forbidden_gold(item) for key, item in value.items())
    if isinstance(value, list):
        return any(_contains_forbidden_gold(item) for item in value)
    return False


def prepare_packets(candidate_path: Path, pairs_path: Path, output_dir: Path) -> dict[str, Any]:
    before_hash = sha256_file(candidate_path)
    cases = load_candidate(candidate_path)
    pairs = json.loads(pairs_path.read_text(encoding="utf-8"))
    if not isinstance(pairs, list) or len(pairs) != 24:
        raise ValueError("counterfactual pair source must contain exactly 24 pairs")
    case_by_uid = {case["uid"]: case for case in cases}
    output_dir.mkdir(parents=True, exist_ok=True)

    actual_seeds: dict[str, int] = {}
    mappings: dict[str, list[dict[str, str]]] = {}
    visible_cases: dict[str, list[dict[str, Any]]] = {}
    for reviewer in ("A", "B"):
        seed, order = randomized_order(cases, REVIEWER_SEEDS[reviewer])
        actual_seeds[reviewer] = seed
        index_by_uid = {case["uid"]: f"{reviewer}-{index:03d}" for index, case in enumerate(order, start=1)}
        mappings[reviewer] = [
            {"review_index": index_by_uid[case["uid"]], "uid": case["uid"]}
            for case in order
        ]
        neutral_cases = [_neutral_case(case, index_by_uid[case["uid"]]) for case in order]
        visible_cases[reviewer] = neutral_cases
        (output_dir / f"reviewer_{reviewer}_cases.json").write_text(
            json.dumps(neutral_cases, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        _write_csv(output_dir / f"reviewer_{reviewer}_case_form.csv", _case_form_rows(neutral_cases))
        _write_csv(output_dir / f"reviewer_{reviewer}_category_form.csv", _category_rows(order, index_by_uid))
        _write_csv(output_dir / f"reviewer_{reviewer}_rubric_form.csv", _rubric_rows(order, index_by_uid))
        _write_csv(output_dir / f"suspended_{reviewer}.csv", _suspended_rows(order, index_by_uid))
        _write_csv(output_dir / f"topic_reentry_{reviewer}.csv", _topic_rows(order, index_by_uid))
        _write_csv(
            output_dir / f"counterfactual_pairs_{reviewer}.csv",
            _pair_rows(pairs, case_by_uid, index_by_uid, seed + 500000),
        )

    if [item["uid"] for item in mappings["A"]] == [item["uid"] for item in mappings["B"]]:
        raise ValueError("Reviewer A and B orders must differ")
    if any(_contains_forbidden_gold(case) for reviewer_cases in visible_cases.values() for case in reviewer_cases):
        raise ValueError("visible first-pass cases contain candidate gold")

    (output_dir / "reviewer_instructions.md").write_text(_instructions(), encoding="utf-8")
    (output_dir / "acceptance_policy.md").write_text(_acceptance_policy(), encoding="utf-8")
    (output_dir / "import_and_compare_instructions.md").write_text(_import_instructions(), encoding="utf-8")
    (output_dir / "review_schema.json").write_text(
        json.dumps(_review_schema(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (output_dir / "sealed_candidate_gold.json").write_text(
        json.dumps(_sealed_gold(cases), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    mapping_payload = {
        "warning": "NOT FOR FIRST-PASS REVIEWERS",
        "candidate_sha256": EXPECTED_SHA256,
        "randomization_seeds": actual_seeds,
        "review_index_to_uid": mappings,
    }
    (output_dir / "reviewer_order_mapping.json").write_text(
        json.dumps(mapping_payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    _write_csv(output_dir / "adjudication_queue.csv", [], _adjudication_fields())
    zip_paths = [_write_reviewer_zip(output_dir, reviewer) for reviewer in ("A", "B")]

    for zip_path in zip_paths:
        with zipfile.ZipFile(zip_path) as archive:
            names = set(archive.namelist())
            if any("sealed" in name or "mapping" in name or "gold" in name for name in names):
                raise ValueError(f"sealed material leaked into {zip_path.name}")
    if sha256_file(candidate_path) != before_hash:
        raise ValueError("candidate changed during packet preparation")

    validation = {
        "status": "PASS",
        "candidate_sha256_before": before_hash,
        "candidate_sha256_after": sha256_file(candidate_path),
        "reviewer_seeds": actual_seeds,
        "reviewer_A_case_count": len(visible_cases["A"]),
        "reviewer_B_case_count": len(visible_cases["B"]),
        "orders_differ": True,
        "adjacent_counterfactual_partners": {reviewer: 0 for reviewer in ("A", "B")},
        "adjacent_same_category_cases": {reviewer: 0 for reviewer in ("A", "B")},
        "candidate_gold_in_first_pass": False,
        "suspended_oversight_count": {
            reviewer: len(_suspended_rows([case_by_uid[item["uid"]] for item in mappings[reviewer]], {item["uid"]: item["review_index"] for item in mappings[reviewer]}))
            for reviewer in ("A", "B")
        },
        "topic_reentry_case_count": 10,
        "counterfactual_pair_count": 24,
        "decision_status": "ALL_PENDING",
        "reviewer_identity_status": "NOT_RECORDED",
        "sealed_files_excluded_from_zips": True,
        "human_review_status": "PENDING",
        "experiment_approval": "BLOCKED",
    }
    (output_dir / "packet_validation.json").write_text(
        json.dumps(validation, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return validation


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", default="CADMR-Bench/data/cadmr_bench_v0_1_medium_candidate.json")
    parser.add_argument("--pairs", default="CADMR-Bench/releases/cadmr_bench_v0_1_medium_candidate/counterfactual_pairs.json")
    parser.add_argument("--output-dir", default="CADMR-Bench/releases/cadmr_bench_v0_1_medium_candidate/human_review/blinded")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    validation = prepare_packets(Path(args.candidate), Path(args.pairs), Path(args.output_dir))
    print(json.dumps(validation, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
