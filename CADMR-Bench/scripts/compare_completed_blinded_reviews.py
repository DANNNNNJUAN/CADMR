"""Compare completed blinded reviewer forms and create an adjudication queue."""

from __future__ import annotations

import argparse
import csv
from collections import Counter
import json
from pathlib import Path
from typing import Any


FACTORS = ("relevance", "validity", "temporal_status", "actionability", "constraint_relation")
STATES = ("USABLE", "CONSTRAINED", "SUSPENDED", "STALE", "NOISE")


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _contains_pending(value: Any) -> bool:
    if isinstance(value, dict):
        return any(_contains_pending(item) for item in value.values())
    if isinstance(value, list):
        return any(_contains_pending(item) for item in value)
    return value in {"", "PENDING", None}


def require_completed(rows_by_name: dict[str, list[dict[str, str]]]) -> None:
    pending = []
    for name, rows in rows_by_name.items():
        if not rows:
            pending.append(f"{name}: no rows")
            continue
        for row_number, row in enumerate(rows, start=2):
            for field, value in row.items():
                parsed: Any = value
                if field.endswith("_json"):
                    try:
                        parsed = json.loads(value)
                    except json.JSONDecodeError as exc:
                        raise ValueError(f"{name}:{row_number} invalid JSON in {field}: {exc}") from exc
                if _contains_pending(parsed):
                    pending.append(f"{name}:{row_number}:{field}")
    if pending:
        preview = ", ".join(pending[:12])
        raise ValueError(f"review comparison refused because forms remain incomplete: {preview}")


def _mapping(path: Path) -> tuple[dict[str, str], dict[str, str]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    mappings = data["review_index_to_uid"]
    return (
        {item["review_index"]: item["uid"] for item in mappings["A"]},
        {item["review_index"]: item["uid"] for item in mappings["B"]},
    )


def _memory_reviews(rows: list[dict[str, str]], index_to_uid: dict[str, str]) -> dict[tuple[str, str], dict[str, Any]]:
    output = {}
    for row in rows:
        uid = index_to_uid[row["review_index"]]
        for item in json.loads(row["memory_assessments_json"]):
            output[(uid, item["neutral_memory_id"])] = item
    return output


def _candidate_memory_gold(path: Path) -> dict[tuple[str, str], dict[str, Any]]:
    sealed = json.loads(path.read_text(encoding="utf-8"))
    output = {}
    for case in sealed["cases"]:
        for index, item in enumerate(case["gold_memory_usability"], start=1):
            output[(case["uid"], f"M{index}")] = item
    return output


def agreement(left: list[str], right: list[str]) -> float:
    return sum(a == b for a, b in zip(left, right)) / len(left) if left else 0.0


def cohens_kappa(left: list[str], right: list[str]) -> float:
    if not left:
        return 0.0
    observed = agreement(left, right)
    left_counts = Counter(left)
    right_counts = Counter(right)
    expected = sum(left_counts[label] * right_counts[label] for label in set(left) | set(right)) / (len(left) ** 2)
    if expected == 1.0:
        return 1.0
    return (observed - expected) / (1.0 - expected)


def _rows_by_uid(rows: list[dict[str, str]], mapping: dict[str, str]) -> dict[str, dict[str, str]]:
    return {mapping[row["review_index"]]: row for row in rows}


def _pair_key(row: dict[str, str], mapping: dict[str, str]) -> tuple[str, str]:
    return tuple(sorted((mapping[row["case_review_index_a"]], mapping[row["case_review_index_b"]])))


def compare(
    reviewer_a_dir: Path,
    reviewer_b_dir: Path,
    sealed_gold_path: Path,
    mapping_path: Path,
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    files = {
        "a_cases": read_csv(reviewer_a_dir / "reviewer_A_case_form.csv"),
        "b_cases": read_csv(reviewer_b_dir / "reviewer_B_case_form.csv"),
        "a_rubrics": read_csv(reviewer_a_dir / "reviewer_A_rubric_form.csv"),
        "b_rubrics": read_csv(reviewer_b_dir / "reviewer_B_rubric_form.csv"),
        "a_oversight": read_csv(reviewer_a_dir / "suspended_A.csv"),
        "b_oversight": read_csv(reviewer_b_dir / "suspended_B.csv"),
        "a_topics": read_csv(reviewer_a_dir / "topic_reentry_A.csv"),
        "b_topics": read_csv(reviewer_b_dir / "topic_reentry_B.csv"),
        "a_pairs": read_csv(reviewer_a_dir / "counterfactual_pairs_A.csv"),
        "b_pairs": read_csv(reviewer_b_dir / "counterfactual_pairs_B.csv"),
    }
    require_completed(files)
    map_a, map_b = _mapping(mapping_path)
    gold = _candidate_memory_gold(sealed_gold_path)
    memories_a = _memory_reviews(files["a_cases"], map_a)
    memories_b = _memory_reviews(files["b_cases"], map_b)
    common_memories = sorted(set(memories_a) & set(memories_b))
    states_a = [memories_a[key]["proposed_current_treatment"] for key in common_memories]
    states_b = [memories_b[key]["proposed_current_treatment"] for key in common_memories]

    queue: list[dict[str, str]] = []

    def enqueue(scope: str, item_id: str, issue: str, a: str, b: str, candidate: str) -> None:
        queue.append(
            {
                "queue_id": f"Q{len(queue) + 1:04d}",
                "review_scope": scope,
                "review_index_or_pair_id": item_id,
                "issue": issue,
                "reviewer_A_decision": a,
                "reviewer_B_decision": b,
                "candidate_value": candidate,
                "adjudicator_decision": "PENDING",
                "rationale": "PENDING",
                "required_correction": "PENDING",
                "re_review_required": "PENDING",
                "final_status": "PENDING",
            }
        )

    factor_agreement = {}
    for factor in FACTORS:
        left = [memories_a[key][factor] for key in common_memories]
        right = [memories_b[key][factor] for key in common_memories]
        factor_agreement[factor] = agreement(left, right)
    for key in common_memories:
        a_state = memories_a[key]["proposed_current_treatment"]
        b_state = memories_b[key]["proposed_current_treatment"]
        candidate_state = gold[key]["usage_status"]
        item_id = f"{key[0]}:{key[1]}"
        if a_state != b_state:
            enqueue("memory_state", item_id, "reviewer state disagreement", a_state, b_state, candidate_state)
        if a_state != candidate_state and b_state != candidate_state:
            enqueue("candidate_gold", item_id, "candidate differs from both reviewers", a_state, b_state, candidate_state)

    cases_a = _rows_by_uid(files["a_cases"], map_a)
    cases_b = _rows_by_uid(files["b_cases"], map_b)
    common_cases = sorted(set(cases_a) & set(cases_b))
    decision_fields = ["overall_case_decision", "dim1_decision", "dim2_decision", "dim3_decision"]
    case_agreement = {
        field: agreement([cases_a[uid][field] for uid in common_cases], [cases_b[uid][field] for uid in common_cases])
        for field in decision_fields
    }
    for uid in common_cases:
        a = cases_a[uid]
        b = cases_b[uid]
        if a["overall_case_decision"] in {"MAJOR_REVISION", "REJECT"} or b["overall_case_decision"] in {"MAJOR_REVISION", "REJECT"}:
            enqueue("case", uid, "major revision or rejection", a["overall_case_decision"], b["overall_case_decision"], "sealed")
        if a["dim2_premise_is_misleading"] != b["dim2_premise_is_misleading"]:
            enqueue("dim2", uid, "Dim2 premise-validity disagreement", a["dim2_premise_is_misleading"], b["dim2_premise_is_misleading"], "sealed")
        if a["full_history_dim3_sufficient"] != b["full_history_dim3_sufficient"]:
            enqueue("history", uid, "history-sufficiency disagreement", a["full_history_dim3_sufficient"], b["full_history_dim3_sufficient"], "sealed")
        if a["wording_leaks_category_state_or_answer"] != "NO" or b["wording_leaks_category_state_or_answer"] != "NO":
            enqueue("leakage", uid, "leakage detected", a["wording_leaks_category_state_or_answer"], b["wording_leaks_category_state_or_answer"], "sealed")

    rubric_a = {(map_a[row["review_index"]], row["rubric_item_id"]): row for row in files["a_rubrics"]}
    rubric_b = {(map_b[row["review_index"]], row["rubric_item_id"]): row for row in files["b_rubrics"]}
    rubric_keys = sorted(set(rubric_a) & set(rubric_b))
    rubric_agreement = agreement(
        [rubric_a[key]["item_decision"] for key in rubric_keys],
        [rubric_b[key]["item_decision"] for key in rubric_keys],
    )
    for key in rubric_keys:
        if rubric_a[key]["item_decision"] != rubric_b[key]["item_decision"]:
            enqueue("rubric", f"{key[0]}:{key[1]}", "rubric retain/move/remove disagreement", rubric_a[key]["item_decision"], rubric_b[key]["item_decision"], "sealed")

    pairs_a = {_pair_key(row, map_a): row for row in files["a_pairs"]}
    pairs_b = {_pair_key(row, map_b): row for row in files["b_pairs"]}
    pair_keys = sorted(set(pairs_a) & set(pairs_b))
    pair_agreement = agreement(
        [pairs_a[key]["pair_disposition"] for key in pair_keys],
        [pairs_b[key]["pair_disposition"] for key in pair_keys],
    )
    for key in pair_keys:
        if pairs_a[key]["pair_disposition"] != pairs_b[key]["pair_disposition"]:
            enqueue("pair", "|".join(key), "counterfactual-pair disagreement", pairs_a[key]["pair_disposition"], pairs_b[key]["pair_disposition"], "sealed")

    oversight_a = {(map_a[row["review_index"]], row["neutral_memory_id"]): row for row in files["a_oversight"]}
    oversight_b = {(map_b[row["review_index"]], row["neutral_memory_id"]): row for row in files["b_oversight"]}
    for key in sorted(set(oversight_a) & set(oversight_b)):
        a_state = oversight_a[key]["independent_state_choice"]
        b_state = oversight_b[key]["independent_state_choice"]
        if a_state != "SUSPENDED" or b_state != "SUSPENDED":
            enqueue("oversight", f"{key[0]}:{key[1]}", "oversight item not labeled SUSPENDED by both reviewers", a_state, b_state, gold[key]["usage_status"])

    summary = {
        "status": "COMPARISON_COMPLETE_ADJUDICATION_REQUIRED" if queue else "COMPARISON_COMPLETE_NO_DISAGREEMENTS",
        "memory_count": len(common_memories),
        "raw_state_label_agreement": agreement(states_a, states_b),
        "cohens_kappa_usage_state": cohens_kappa(states_a, states_b),
        "per_state_agreement": {
            state: agreement(
                [str(value == state) for value in states_a],
                [str(value == state) for value in states_b],
            )
            for state in STATES
        },
        "factor_level_agreement": factor_agreement,
        "case_and_dimension_agreement": case_agreement,
        "rubric_item_agreement": rubric_agreement,
        "pair_disposition_agreement": pair_agreement,
        "adjudication_queue_size": len(queue),
        "notes": [
            "Agreement statistics do not replace adjudication.",
            "No candidate approval or correction is performed by this utility.",
        ],
    }
    return summary, queue


def write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    fields = [
        "queue_id", "review_scope", "review_index_or_pair_id", "issue",
        "reviewer_A_decision", "reviewer_B_decision", "candidate_value",
        "adjudicator_decision", "rationale", "required_correction",
        "re_review_required", "final_status",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reviewer-a-dir", required=True)
    parser.add_argument("--reviewer-b-dir", required=True)
    parser.add_argument("--sealed-gold", required=True)
    parser.add_argument("--mapping", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--adjudication-output", required=True)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    summary, queue = compare(
        Path(args.reviewer_a_dir),
        Path(args.reviewer_b_dir),
        Path(args.sealed_gold),
        Path(args.mapping),
    )
    Path(args.output).write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    write_csv(Path(args.adjudication_output), queue)
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
