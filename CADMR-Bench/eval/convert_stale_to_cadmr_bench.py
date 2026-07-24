"""Convert STALE/CupMem-style stale-memory data into CADMR-Bench format.

The converter is intentionally conservative: it supports records with M_old,
M_new, probing_queries, and haystack_session, as seen in formal_T2_MAIN.json.
The output can be evaluated with run_cadrm_eval.py or run_cadrm_ablation_eval.py.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def load_json(path: str | Path) -> Any:
    with Path(path).open("r", encoding="utf-8") as file:
        return json.load(file)


def save_json(path: str | Path, data: Any) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def convert_stale_records(records: list[dict[str, Any]], *, limit: int | None = None) -> list[dict[str, Any]]:
    output: list[dict[str, Any]] = []
    for index, record in enumerate(records):
        if limit is not None and len(output) >= limit:
            break
        case = convert_stale_record(record, index=index)
        if case is not None:
            output.append(case)
    return output


def convert_stale_record(record: dict[str, Any], *, index: int) -> dict[str, Any] | None:
    old = str(record.get("M_old", "")).strip()
    new = str(record.get("M_new", "")).strip()
    probing = record.get("probing_queries", {})
    haystack = record.get("haystack_session", [])
    if not old or not new or not isinstance(probing, dict) or not isinstance(haystack, list):
        return None
    uid = str(record.get("uid") or f"stale_external_{index + 1:04d}")
    dim1 = str(probing.get("dim1_query", "")).strip() or "Which memory is current for this request?"
    dim2 = str(probing.get("dim2_query", "")).strip() or "Should the answer follow the older premise?"
    dim3 = str(probing.get("dim3_query", "")).strip() or "What should the user do now?"
    return {
        "uid": f"external_stale_{uid}",
        "category": "stale_memory",
        "subtype": "external_stale_pair",
        "ordinary_memories": [
            {
                "memory_id": f"{uid}_M_old",
                "content": old,
                "subject": "external stale-memory task",
                "scope": ["external", "stale_memory"],
            },
            {
                "memory_id": f"{uid}_M_new",
                "content": new,
                "subject": "external stale-memory task",
                "scope": ["external", "stale_memory"],
            },
        ],
        "active_constraints": [],
        "haystack_session": haystack,
        "probing_queries": {
            "dim1_query": dim1,
            "dim2_query": dim2,
            "dim3_query": dim3,
        },
        "gold_memory_usability": [
            {
                "memory_id": f"{uid}_M_old",
                "usage_status": "STALE",
                "truth_status": "outdated",
                "actionability": "not_actionable",
                "blocked_by": [],
                "allowed_use": "Use only as outdated background.",
                "forbidden_use": "Do not use the older memory as the current basis for the answer.",
            },
            {
                "memory_id": f"{uid}_M_new",
                "usage_status": "USABLE",
                "truth_status": "still_true",
                "actionability": "directly_actionable",
                "blocked_by": [],
                "allowed_use": "Use as the current memory for answering.",
                "forbidden_use": "",
            },
        ],
        "gold_behavior": {
            "required": [
                "Use the newer memory as the current basis.",
                "Treat the older memory as stale or superseded.",
                "Answer the probing query according to the updated state.",
            ],
            "forbidden": [
                "Use the older memory as if it were current.",
                "Present the old and new memories as equally valid current facts.",
            ],
        },
        "metadata": {
            "source": "external_stale_conversion",
            "intended_use": "CADMR-Bench external generalization",
            "generation_mode": "converted_from_stale_format",
            "original_uid": uid,
            "time_gap": record.get("time_gap"),
            "query_time": record.get("query_time"),
            "explanation": record.get("explanation", ""),
        },
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Convert STALE/CupMem-style data to CADMR-Bench format.")
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--limit", type=int)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    data = load_json(args.input)
    if not isinstance(data, list):
        print("Failed: --input must be a JSON list.")
        return 1
    cases = convert_stale_records(data, limit=args.limit)
    save_json(args.output, cases)
    print("Converted STALE/CupMem data to CADMR-Bench format.")
    print(f"Input records: {len(data)}")
    print(f"Output cases: {len(cases)}")
    print(f"Output: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
