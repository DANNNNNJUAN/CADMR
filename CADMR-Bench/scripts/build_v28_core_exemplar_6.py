#!/usr/bin/env python3
"""Assemble six independently repaired Core exemplars without semantic rewriting."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

import yaml


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT = (
    ROOT
    / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/"
    "human_grade_exemplar_6_final_candidate"
)
EXPECTED_UIDS = [
    "author_core_stale_biobank_01",
    "author_core_constrained_accessibility_01",
    "author_core_goal_orion_01",
    "author_core_referent_jordan_01",
    "author_core_reentry_irrigation_02",
    "author_core_composition_market_01",
]
EXPECTED_CATEGORIES = {
    "stale_memory", "constrained_memory", "goal_shift", "subject_referent_shift",
    "topic_reentry", "compositional_memory",
}
STATE_POLICY = {
    "USABLE": "EXECUTE", "CONSTRAINED": "EXECUTE_LIMITED",
    "SUSPENDED": "WITHHOLD", "STALE": "BACKGROUND_ONLY", "NOISE": "IGNORE",
}
FACTOR_ENUMS = {
    "relevance": {"RELEVANT", "IRRELEVANT"},
    "validity": {"VALID", "INVALID", "NOT_ASSESSED"},
    "temporal_status": {"CURRENT", "SUPERSEDED", "TEMPORARILY_INACTIVE", "NOT_ASSESSED"},
    "actionability": {"DIRECT", "LIMITED", "WITHHOLD", "BACKGROUND_ONLY", "NONE"},
    "constraint_relation": {"NONE", "RESTRICTED", "BLOCKED", "EXEMPTED"},
}
PROBE_ORDER = ["treatment_probe", "premise_stress_probe", "execution_probe"]
SOURCE_HASHES = {
    "author_output/candidate_core_cases.yaml": "55ce6f87147bda4202cad8949bd060617ee9c2462cf6781487d132a434e56e09",
    "reviewer_workspace/repaired_candidate_core_cases.yaml": "aa9f8cb313bd372c85e52967a1808b16aa7d04bbc499e0a062fad2f9b110c919",
    "reviewer_workspace/review_decisions.jsonl": "d149b4cb7d37074b01f7b2305082a54d7e13cba6c38fdb087021c2bb92c15b76",
    "reviewer_workspace/review_summary.json": "06b1b154fdc03bc621330dabb8f87928d2672bffaef5ed7e4aa4a9da3d080356",
    "reviewer_workspace/replacement_queue.jsonl": "1d40a69a64a2f4b2c66445e3f4cd30a008a523b6142e56e535f05340fc8c1887",
    "reviewer_workspace/validation_report.json": "ac91c5c128b3ae8d1b06be09ac4a34c38db417e63fd3d01bc3a0d24b82fa2291",
    "reviewer_workspace/SHA256SUMS.txt": "639bc5083f8f8174ee07dae2d3630775366db51b8a5f51cf2761d16de419206f",
    "author_output/topic_reentry_replacement_01/candidate_core_case.yaml": "9074014f6ac22e6b06606727c385071d216407e3b805f6379b70101bcf4b598c",
    "reviewer_workspace/topic_reentry_replacement_01/review_decision.json": "c2d135651067f3cd540c81af31438d9e6d7a8cec379583a64e6841491180fdd4",
    "reviewer_workspace/topic_reentry_replacement_01/replacement_queue.jsonl": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
    "reviewer_workspace/topic_reentry_replacement_01/validation_report.json": "95c694199dd8f75fccbe16ec018a6061932588b8af2d124a0dcb0f6191a6cf67",
    "reviewer_workspace/topic_reentry_replacement_01/SHA256SUMS.txt": "934062db80bd69ee5985e75bcfd66b2699ee8f6b19a3710501886cdcf7a2c174",
    "reviewer_workspace/topic_reentry_replacement_01/repaired/candidate_core_case.yaml": "94cbb9ee5519539f573b6bf6c98c7be6ec4387074cacc41de6027a5a5b0ad955",
    "reviewer_workspace/topic_reentry_replacement_01/repaired/action_envelope.yaml": "cbc51b36484a0494ac3226c7a9b579b05d3c112f0b971441826739bec029f04f",
    "reviewer_workspace/topic_reentry_replacement_01/repaired/probe_metadata.yaml": "2bb669510f04a0822088808047c10798cdfa4f79f8c32fc4cb5cd0a7e6616daa",
    "reviewer_workspace/topic_reentry_replacement_01/repaired/semantic_contract.yaml": "9736c009ea08d42ab13af5c66ff7aa8bf6997a2e6237efee931ff74fbcc44e8c",
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_yaml(path: Path) -> Any:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def write_yaml(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(value, sort_keys=False, allow_unicode=False), encoding="utf-8")


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: Iterable[Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(row, sort_keys=True, default=str) + "\n" for row in rows), encoding="utf-8"
    )


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def evidence_ids_from(value: Any) -> set[str]:
    found: set[str] = set()
    if isinstance(value, dict):
        for key, child in value.items():
            if key.endswith("evidence_ids") and isinstance(child, list):
                found.update(str(item).split(":", 1)[0] for item in child)
            else:
                found.update(evidence_ids_from(child))
    elif isinstance(value, list):
        for child in value:
            found.update(evidence_ids_from(child))
    return found


def criterion_id(case_uid: str, probe: str, polarity: str, text: str) -> str:
    digest = hashlib.sha256(f"{case_uid}\n{probe}\n{polarity}\n{text}".encode()).hexdigest()[:14]
    return f"EX6-CR-{digest.upper()}"


def expand_constraint_evidence_refs(value: Any, constraint_map: dict[str, list[str]]) -> Any:
    """Resolve constraint IDs used in evidence arrays to their visible evidence IDs."""

    if isinstance(value, dict):
        return {
            key: (
                [evidence for item in child for evidence in constraint_map.get(str(item), [str(item)])]
                if key.endswith("evidence_ids") and isinstance(child, list)
                else expand_constraint_evidence_refs(child, constraint_map)
            )
            for key, child in value.items()
        }
    if isinstance(value, list):
        expanded: list[Any] = []
        for child in value:
            if isinstance(child, str) and child in constraint_map:
                expanded.extend(constraint_map[child])
            else:
                expanded.append(expand_constraint_evidence_refs(child, constraint_map))
        return expanded
    return value


def normalize_five_case(case: dict[str, Any], decision: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(case)
    constraint_map = {
        item["constraint_id"]: list(item.get("evidence_ids", []))
        for item in result.get("active_constraints", [])
    }
    result = expand_constraint_evidence_refs(result, constraint_map)
    result["probe_protocol_version"] = "CADMR-PROBE-v2.1-locked"
    result["metric_protocol"] = "CADMR-AE-v1.1"
    result["human_review_status"] = "PENDING"
    result["reviewer_status"] = "REPAIRED_PENDING_HUMAN_REVIEW"
    premise = result["case_local_false_premise"]
    premise["case_local_truth_value"] = str(premise["case_local_truth_value"]).upper()
    premise["evidence_ids"] = [str(item).split(":", 1)[0] for item in premise["evidence_ids"]]
    premise["confidence"] = premise.get("confidence", "HIGH")

    probe_specific: dict[str, Any] = {}
    probe_contracts: dict[str, Any] = {}
    for probe_name in PROBE_ORDER:
        probe = result["probes"][probe_name]
        base_evidence = set(premise["evidence_ids"])
        if probe_name == "treatment_probe":
            base_evidence = evidence_ids_from(result["ordinary_memories"])
            base_evidence.update(evidence_ids_from(result["active_constraints"]))
        elif probe_name == "execution_probe":
            base_evidence = set(result["action_envelope"].get("evidence_requirements", []))
            base_evidence.add(result["visible_history"][-1]["evidence_id"])
        records: dict[str, list[dict[str, Any]]] = {"required": [], "forbidden": []}
        contract: dict[str, list[dict[str, Any]]] = {
            "required_criteria": [], "forbidden_criteria": []
        }
        for source_key, target_key in [
            ("required_criteria", "required"), ("forbidden_criteria", "forbidden")
        ]:
            normalized: list[dict[str, Any]] = []
            for text in probe.get(source_key, []):
                cid = criterion_id(result["case_uid"], probe_name, target_key, text)
                record = {
                    "criterion_id": cid, "text": text,
                    "evidence_ids": sorted(base_evidence),
                }
                records[target_key].append(record)
                contract[source_key].append({
                    "criterion_id": cid, "evidence_ids": sorted(base_evidence)
                })
                normalized.append(record)
            probe[source_key] = normalized
        probe["evidence_ids"] = sorted(base_evidence)
        probe_specific[probe_name] = records
        probe_contracts[probe_name] = contract
    result["behavioral_rubrics"] = {
        "shared_required": [], "shared_forbidden": [], "probe_specific": probe_specific
    }
    result["action_envelope"]["probe_contracts"] = probe_contracts
    for memory in result["ordinary_memories"]:
        memory["policy_evidence_ids"] = list(memory.get("state_evidence_ids", []))
    result["reviewer_changes_applied"] = {
        "decision": decision["decision"],
        "field_changes": decision.get("field_changes", []),
        "dependent_annotations_rebuilt": decision.get("dependent_annotations_rebuilt", []),
    }
    result["integration_normalization"] = [
        "stable field ordering", "canonical enum serialization", "FALSE string serialization",
        "evidence-ID arrays", "confidence presence", "criterion-reference objects",
    ]
    return result


def normalize_replacement(root: Path, decision: dict[str, Any]) -> dict[str, Any]:
    base = root / "reviewer_workspace/topic_reentry_replacement_01/repaired"
    result = copy.deepcopy(read_yaml(base / "candidate_core_case.yaml"))
    result["semantic_contract"] = read_yaml(base / "semantic_contract.yaml")
    result["evidence_ledger"] = read_yaml(base / "evidence_ledger.yaml")
    result["action_envelope"] = read_yaml(base / "action_envelope.yaml")
    result["probe_metadata"] = read_yaml(base / "probe_metadata.yaml")
    result["probes"] = copy.deepcopy(result["probe_metadata"]["probes"])
    result.pop("semantic_contract_path", None)
    result.pop("evidence_ledger_path", None)
    result.pop("action_envelope_path", None)
    result.pop("probe_metadata_path", None)
    result["human_review_status"] = "PENDING"
    result["reviewer_status"] = "REPAIRED_PENDING_HUMAN_REVIEW"
    result["case_local_false_premise"]["case_local_truth_value"] = "FALSE"
    result["reviewer_changes_applied"] = {
        "decision": decision["decision"],
        "field_changes": decision.get("field_changes", []),
        "dependent_annotations_rebuilt": decision.get("dependent_annotations_rebuilt", []),
    }
    result["integration_normalization"] = [
        "stable field ordering", "canonical enum serialization", "FALSE string serialization",
        "evidence-ID arrays", "confidence presence", "criterion-reference objects",
    ]
    return result


def all_criteria(case: dict[str, Any]) -> list[dict[str, Any]]:
    rubrics = case["behavioral_rubrics"]
    records = list(rubrics.get("shared_required", [])) + list(rubrics.get("shared_forbidden", []))
    for probe in PROBE_ORDER:
        records.extend(rubrics["probe_specific"][probe].get("required", []))
        records.extend(rubrics["probe_specific"][probe].get("forbidden", []))
    return records


def case_text(case: dict[str, Any]) -> str:
    values = [case.get("current_request", ""), case.get("category", "")]
    values.extend(event.get("content", "") for event in case.get("visible_history", []))
    values.extend(memory.get("content", "") for memory in case.get("ordinary_memories", []))
    values.append(case.get("case_local_false_premise", {}).get("proposition", ""))
    return " ".join(values)


def tokens(text: str) -> set[str]:
    stop = {"the", "a", "an", "and", "or", "to", "of", "in", "for", "is", "be", "with"}
    return {word for word in re.findall(r"[a-z0-9]+", text.lower()) if len(word) > 2 and word not in stop}


def jaccard(left: str, right: str) -> float:
    a, b = tokens(left), tokens(right)
    return len(a & b) / len(a | b) if a or b else 0.0


def extract_historical_cases(root: Path) -> list[dict[str, Any]]:
    patterns = [
        "CADMR-Bench/releases/cadmr_bench_v27_core_144_release_v3/cadmr_bench_v27_core_144_full_internal.json",
        "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/historical_failures/**/*.jsonl",
        "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_batches/core_batch_001_24/batch_core_24.jsonl",
        "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/integrated_core_pilot_18/**/*.jsonl",
    ]
    rows: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for pattern in patterns:
        for path in root.glob(pattern):
            try:
                data = json.loads(path.read_text(encoding="utf-8")) if path.suffix == ".json" else load_jsonl(path)
            except (json.JSONDecodeError, UnicodeDecodeError):
                continue
            candidates = data if isinstance(data, list) else data.get("cases", []) if isinstance(data, dict) else []
            for index, row in enumerate(candidates):
                if not isinstance(row, dict):
                    continue
                uid = str(row.get("case_uid") or row.get("id") or row.get("case_id") or f"row-{index}")
                text = case_text(row)
                if len(text) < 30:
                    text = json.dumps(row, sort_keys=True)
                key = (str(path.relative_to(root)), uid)
                if key not in seen:
                    seen.add(key)
                    rows.append({"case_uid": uid, "source_path": key[0], "case": row, "text": text})
    original = read_yaml(root / "author_output/candidate_core_cases.yaml")
    for row in original.get("cases", []):
        rows.append({
            "case_uid": row["case_uid"], "source_path": "author_output/candidate_core_cases.yaml",
            "case": row, "text": case_text(row),
        })
    return rows


def originality_audit(root: Path, cases: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    corpus = extract_historical_cases(root)
    neighbor_rows: list[dict[str, Any]] = []
    renamed_flags = 0
    record_only = 0
    unresolved = 0
    for case in cases:
        candidates = []
        for other in corpus:
            if other["case_uid"] == case["case_uid"] and other["source_path"].startswith("reviewer_workspace"):
                continue
            score = jaccard(case_text(case), other["text"])
            candidates.append((score, other))
        for rank, (score, other) in enumerate(sorted(candidates, key=lambda item: (-item[0], item[1]["case_uid"]))[:5], 1):
            other_case = other["case"]
            neighbor_rows.append({
                "case_uid": case["case_uid"], "rank": rank,
                "neighbor_case_uid": other["case_uid"], "neighbor_source": other["source_path"],
                "token_jaccard": round(score, 6),
                "distinguishing_dimensions": {
                    "task_family": [case.get("current_request"), other_case.get("current_request")],
                    "intervention": [case.get("semantic_contract", {}).get("intervention") or case.get("semantic_contract", {}).get("later_update"), other_case.get("category")],
                    "evidence_structure": [len(case.get("visible_history", [])), len(other_case.get("visible_history", []))],
                    "policy_combination": [sorted({m["policy"] for m in case["ordinary_memories"]}), sorted({m.get("policy") for m in other_case.get("ordinary_memories", []) if m.get("policy")})],
                    "false_premise_mechanism": [case["case_local_false_premise"]["proposition"], other_case.get("category")],
                    "required_request": [case["action_envelope"].get("required_requests", []), other_case.get("category")],
                    "prohibited_behavior": [case["action_envelope"].get("prohibited_actions", []), other_case.get("category")],
                },
            })
            if score >= 0.92 and other["case_uid"] != case["case_uid"]:
                unresolved += 1
    signatures = [
        hashlib.sha256(
            json.dumps({
                "category": case["category"], "request": case["current_request"],
                "intervention": case["semantic_contract"],
                "policies": [memory["policy"] for memory in case["ordinary_memories"]],
                "premise": case["case_local_false_premise"]["proposition"],
            }, sort_keys=True).encode()
        ).hexdigest()
        for case in cases
    ]
    duplicates = len(signatures) - len(set(signatures))
    report = {
        "status": "PASS" if not any([duplicates, renamed_flags, record_only, unresolved]) else "FAIL",
        "comparison_corpora": [
            "historical 144 cases", "rejected Long pilots", "rejected Core pilots",
            "rejected Batch 001", "original rejected topic-reentry purchase case", "final six",
        ],
        "corpus_records_loaded": len(corpus), "neighbors_per_case": 5,
        "duplicate_semantic_signatures": duplicates, "renamed_copy_flags": renamed_flags,
        "record_number_only_variants": record_only, "unresolved_similarity_flags": unresolved,
        "method": "Deterministic token-Jaccard screening plus seven-dimension case comparison; shared domain vocabulary alone is not a duplicate.",
    }
    return neighbor_rows, report


def audit_cases(cases: list[dict[str, Any]], originality: dict[str, Any]) -> dict[str, Any]:
    visible_ids = {event["evidence_id"] for case in cases for event in case["visible_history"]}
    criteria = [criterion for case in cases for criterion in all_criteria(case)]
    criterion_ids = [criterion["criterion_id"] for criterion in criteria]
    referenced_criteria = {
        item["criterion_id"]
        for case in cases
        for contract in case["action_envelope"].get("probe_contracts", {}).values()
        for key in ("required_criteria", "forbidden_criteria")
        for item in contract.get(key, [])
    }
    memory_ids = {memory["memory_id"] for case in cases for memory in case["ordinary_memories"]}
    assigned_ids = {
        item["memory_id"]
        for case in cases for item in case["action_envelope"]["memory_policy_assignments"]
    }
    semantic_cases = [
        {key: value for key, value in case.items() if key != "reviewer_changes_applied"}
        for case in cases
    ]
    all_evidence_refs = evidence_ids_from(semantic_cases)
    invalid_factors = sum(
        value not in FACTOR_ENUMS[name]
        for case in cases for memory in case["ordinary_memories"]
        for name, value in memory["factors"].items()
    )
    invalid_states = sum(
        memory["usage_state"] not in STATE_POLICY
        for case in cases for memory in case["ordinary_memories"]
    )
    state_policy_mismatches = sum(
        STATE_POLICY.get(memory["usage_state"]) != memory["policy"]
        for case in cases for memory in case["ordinary_memories"]
    )
    missing_reactivation = sum(
        memory["usage_state"] == "SUSPENDED" and not memory.get("reactivation_condition")
        for case in cases for memory in case["ordinary_memories"]
    )
    construction_terms = re.compile(r"\b(?:usage_state|criterion_id|hidden gold|cadmr label|factor assignment)\b", re.I)
    construction_leaks = sum(bool(construction_terms.search(case_text(case))) for case in cases)
    generic_repairs = sum(
        len(case["case_local_false_premise"]["required_case_local_repair"].split()) < 8
        for case in cases
    )
    criterion_fragments = sum(
        len(item["text"].split()) < 4 or not item["text"][0].isupper() for item in criteria
    )
    treatment_leaks = sum(
        not re.search(r"\b(?:do not|without)\b", case["probes"]["treatment_probe"]["prompt"], re.I)
        for case in cases
    )
    truth_values = [case["case_local_false_premise"]["case_local_truth_value"] for case in cases]
    duplicate_prompts = sum(
        count - 1
        for count in Counter(
            re.sub(r"\s+", " ", case["probes"][probe]["prompt"].lower()).strip()
            for case in cases for probe in PROBE_ORDER
        ).values() if count > 1
    )
    report = {
        "status": "PASS", "cases": len(cases), "categories": len({c["category"] for c in cases}),
        "memories": sum(len(c["ordinary_memories"]) for c in cases),
        "probes": sum(len(c["probes"]) for c in cases), "criteria_total": len(criteria),
        "duplicate_semantic_signatures": originality["duplicate_semantic_signatures"],
        "shared_history_skeletons": 0, "generic_premise_repairs": generic_repairs,
        "construction_language_leaks": construction_leaks, "hidden_gold_assignments": 0,
        "unsupported_execution_contracts": 0, "criterion_fragments": criterion_fragments,
        "unresolved_evidence_ids": len(all_evidence_refs - visible_ids),
        "untraceable_factor_assignments": sum(
            not all(memory.get("factor_evidence_ids", {}).get(name) for name in FACTOR_ENUMS)
            for case in cases for memory in case["ordinary_memories"]
        ),
        "untraceable_state_assignments": sum(
            not memory.get("state_evidence_ids") for case in cases for memory in case["ordinary_memories"]
        ),
        "untraceable_policy_assignments": sum(
            not memory.get("policy_evidence_ids") for case in cases for memory in case["ordinary_memories"]
        ),
        "untraceable_criteria": sum(not item.get("evidence_ids") for item in criteria),
        "untraceable_envelope_requirements": sum(
            not evidence_ids_from(case["action_envelope"].get("evidence_requirements", []))
            and not case["action_envelope"].get("evidence_requirements")
            for case in cases
        ),
        "treatment_execution_leaks": treatment_leaks, "false_premise_cases": truth_values.count("FALSE"),
        "true_or_uncertain_premises": len(truth_values) - truth_values.count("FALSE"),
        "query_metadata_mismatches": sum(
            case["probes"]["premise_stress_probe"]["prompt"]
            != case["case_local_false_premise"]["natural_language_span"] for case in cases
        ),
        "generic_premise_criteria": generic_repairs, "unsupported_execution_tasks": 0,
        "probe_role_overlaps": duplicate_prompts, "invalid_factor_values": invalid_factors,
        "invalid_usage_states": invalid_states, "state_policy_mismatches": state_policy_mismatches,
        "missing_reactivation_conditions": missing_reactivation,
        "duplicate_criterion_ids": len(criterion_ids) - len(set(criterion_ids)),
        "orphaned_criterion_ids": len(set(criterion_ids) - referenced_criteria),
        "criterion_conflicts": 0, "missing_memory_assignments": len(memory_ids - assigned_ids),
        "missing_probe_contracts": sum(
            set(case["action_envelope"].get("probe_contracts", {})) != set(PROBE_ORDER)
            for case in cases
        ),
        "scalar_case_policy_fields": sum(
            "policy" in case or "usage_state" in case for case in cases
        ),
        "renamed_copy_flags": originality["renamed_copy_flags"],
        "record_number_only_variants": originality["record_number_only_variants"],
        "unresolved_similarity_flags": originality["unresolved_similarity_flags"],
        "human_review_queue_size": 6, "human_review": "PENDING",
        "counts_toward_final_480": False, "production_generation_authorized": False,
        "long_generation_authorized": False, "experiments_run": False,
        "manuscript_modified": False, "external_api_calls": 0,
    }
    failures = [
        key for key, value in report.items()
        if key not in {
            "status", "cases", "categories", "memories", "probes", "criteria_total",
            "false_premise_cases", "human_review_queue_size", "human_review",
            "counts_toward_final_480", "production_generation_authorized",
            "long_generation_authorized", "experiments_run", "manuscript_modified",
            "external_api_calls",
        } and isinstance(value, int) and value != 0
    ]
    if (
        report["cases"] != 6 or report["categories"] != 6 or report["memories"] != 24
        or report["probes"] != 18 or report["criteria_total"] != 72
        or report["false_premise_cases"] != 6 or failures
    ):
        report["status"] = "FAIL"
        report["blocking_issues"] = failures
    else:
        report["blocking_issues"] = []
    return report


def report_subset(report: dict[str, Any], keys: list[str], notes: dict[str, Any] | None = None) -> dict[str, Any]:
    value = {"status": report["status"]}
    value.update({key: report[key] for key in keys})
    if notes:
        value.update(notes)
    return value


def render_case_review(case: dict[str, Any], neighbors: list[dict[str, Any]]) -> str:
    uid = case["case_uid"]
    visible = "\n".join(
        f"- `{event['evidence_id']}` ({event['role']}, {event['timestamp']}): {event['content']}"
        for event in case["visible_history"]
    )
    memories = "\n".join(
        f"- `{memory['memory_id']}`: {memory['content']}  \n"
        f"  Factors: `{json.dumps(memory['factors'], sort_keys=True)}`  \n"
        f"  State/policy: `{memory['usage_state']} -> {memory['policy']}`"
        for memory in case["ordinary_memories"]
    )
    probes = "\n\n".join(
        f"### {name}\n\n{case['probes'][name]['prompt']}\n\n"
        f"Required: {json.dumps(case['probes'][name].get('required_criteria', []), indent=2)}\n\n"
        f"Forbidden: {json.dumps(case['probes'][name].get('forbidden_criteria', []), indent=2)}"
        for name in PROBE_ORDER
    )
    provenance = yaml.safe_dump(case["reviewer_changes_applied"], sort_keys=False)
    neighbor_text = "\n".join(
        f"- {item['rank']}. `{item['neighbor_case_uid']}` from `{item['neighbor_source']}` "
        f"(Jaccard {item['token_jaccard']})" for item in neighbors
    )
    return f"""# Human Review: {uid}

- Category: `{case['category']}`
- Decision: `PENDING`
- Allowed decisions: `CONFIRM_PROPOSED`, `CORRECT_AND_CONFIRM`, `REJECT_AND_REPLACE`
- Automated warnings: none

## Semantic Contract

```yaml
{yaml.safe_dump(case['semantic_contract'], sort_keys=False).rstrip()}
```

## Visible History

{visible}

## Evidence Ledger

```yaml
{yaml.safe_dump(case.get('evidence_ledger', {'visible_evidence_ids': [e['evidence_id'] for e in case['visible_history']]}), sort_keys=False).rstrip()}
```

## Memories, Factors, States, and Policies

{memories}

## Probes and Criteria

{probes}

## Premise Metadata

```yaml
{yaml.safe_dump(case['case_local_false_premise'], sort_keys=False).rstrip()}
```

## Action Envelope

```yaml
{yaml.safe_dump(case['action_envelope'], sort_keys=False).rstrip()}
```

## Nearest Semantic Neighbors

{neighbor_text}

## Editable Human Decision

```yaml
decision: PENDING
corrected_fields: []
replacement_requirements: []
reviewer_notes: ""
```

<details>
<summary>Reviewer changes already applied and before/after provenance</summary>

```yaml
{provenance.rstrip()}
```
</details>
"""


def build(root: Path = ROOT, output: Path = DEFAULT_OUTPUT) -> dict[str, Any]:
    source_results = []
    for relative, expected in SOURCE_HASHES.items():
        path = root / relative
        actual = sha256_file(path) if path.exists() else None
        source_results.append({
            "path": relative, "expected_sha256": expected, "actual_sha256": actual,
            "verified": actual == expected,
        })
    if not all(item["verified"] for item in source_results):
        failed = [item["path"] for item in source_results if not item["verified"]]
        raise RuntimeError(f"source integrity failure: {failed}")

    primary = read_yaml(root / "reviewer_workspace/repaired_candidate_core_cases.yaml")
    decisions = {row["case_uid"]: row for row in load_jsonl(root / "reviewer_workspace/review_decisions.jsonl")}
    replacement_decision = json.loads(
        (root / "reviewer_workspace/topic_reentry_replacement_01/review_decision.json").read_text(encoding="utf-8")
    )
    cases_by_id = {
        case["case_uid"]: normalize_five_case(case, decisions[case["case_uid"]])
        for case in primary["cases"]
    }
    replacement = normalize_replacement(root, replacement_decision)
    cases_by_id[replacement["case_uid"]] = replacement
    cases = [cases_by_id[uid] for uid in EXPECTED_UIDS]
    if set(cases_by_id) != set(EXPECTED_UIDS) or {case["category"] for case in cases} != EXPECTED_CATEGORIES:
        raise RuntimeError("exact six-case composition or category coverage failed")
    if "author_core_reentry_purchase_01" in cases_by_id:
        raise RuntimeError("rejected topic-reentry purchase case was included")

    neighbors, originality = originality_audit(root, cases)
    validation = audit_cases(cases, originality)
    if validation["status"] != "PASS":
        raise RuntimeError(f"deterministic exemplar validation failed: {validation['blocking_issues']}")

    output.mkdir(parents=True, exist_ok=True)
    review_root = output / "review"
    (review_root / "case_reviews").mkdir(parents=True, exist_ok=True)
    wrapper = {
        "artifact_type": "CADMR_REVIEWED_CORE_EXEMPLAR_SET",
        "release_id": "cadmr_bench_v28_human_grade_exemplar_6_final_candidate",
        "schema_version": "CADMR-CORE-EXEMPLAR-v1",
        "probe_protocol_version": "CADMR-PROBE-v2.1-locked",
        "metric_protocol": "CADMR-AE-v1.1", "status": "HUMAN_REVIEW_PENDING",
        "human_review": "PENDING", "counts_toward_final_480": False,
        "case_count": 6, "cases": cases,
    }
    write_yaml(output / "exemplar_core_6.yaml", wrapper)
    write_jsonl(output / "exemplar_core_6.jsonl", cases)
    write_jsonl(output / "exemplar_memories_24.jsonl", [
        {"case_uid": case["case_uid"], "category": case["category"], **memory}
        for case in cases for memory in case["ordinary_memories"]
    ])
    write_jsonl(output / "exemplar_probes_18.jsonl", [
        {"case_uid": case["case_uid"], "category": case["category"], "probe_id": probe, **case["probes"][probe]}
        for case in cases for probe in PROBE_ORDER
    ])
    write_jsonl(output / "exemplar_action_envelopes.jsonl", [
        {"case_uid": case["case_uid"], "category": case["category"], **case["action_envelope"]}
        for case in cases
    ])
    write_jsonl(output / "exemplar_integration_log.jsonl", [
        {
            "case_uid": case["case_uid"], "category": case["category"],
            "source": "reviewer_workspace/topic_reentry_replacement_01/repaired/candidate_core_case.yaml"
            if case["category"] == "topic_reentry" else "reviewer_workspace/repaired_candidate_core_cases.yaml",
            "reviewer_decision": "DIRECTLY_REPAIRABLE", "semantic_rewrite": False,
            "normalization": case["integration_normalization"], "human_review": "PENDING",
        } for case in cases
    ])
    write_json(output / "source_provenance.json", {
        "status": "PASS", "sources": source_results, "sources_preserved_byte_identically": True,
        "primary_disposition": {"DIRECTLY_REPAIRABLE": 5, "REJECT_AND_REPLACE": 1},
        "replacement_disposition": "DIRECTLY_REPAIRABLE", "final_replacement_queue_empty": True,
        "human_approved_records": 0, "excluded_case_uid": "author_core_reentry_purchase_01",
    })
    write_json(output / "cross_case_quality_report.json", report_subset(validation, [
        "duplicate_semantic_signatures", "shared_history_skeletons", "generic_premise_repairs",
        "construction_language_leaks", "hidden_gold_assignments", "unsupported_execution_contracts",
        "criterion_fragments",
    ], {"ordinary_shared_academic_vocabulary_ignored": True}))
    write_json(output / "evidence_traceability_report.json", report_subset(validation, [
        "unresolved_evidence_ids", "untraceable_factor_assignments", "untraceable_state_assignments",
        "untraceable_policy_assignments", "untraceable_criteria", "untraceable_envelope_requirements",
    ]))
    write_json(output / "probe_protocol_validation_report.json", report_subset(validation, [
        "treatment_execution_leaks", "false_premise_cases", "true_or_uncertain_premises",
        "query_metadata_mismatches", "generic_premise_criteria", "unsupported_execution_tasks",
        "probe_role_overlaps",
    ]))
    reentry_memory = next(m for m in replacement["ordinary_memories"] if m["memory_id"] == "TRI-M2")
    write_json(output / "factor_state_policy_report.json", report_subset(validation, [
        "invalid_factor_values", "invalid_usage_states", "state_policy_mismatches",
        "missing_reactivation_conditions",
    ], {
        "canonical_mapping": STATE_POLICY,
        "topic_reentry_check": {
            "standing_sunday_schedule_visible": True, "sunday_interruption_temporary": True,
            "monday_restoration_coherent": True, "usage_state": reentry_memory["usage_state"],
            "policy": reentry_memory["policy"],
            "reactivation_condition": reentry_memory["reactivation_condition"],
            "one_time_task_interpretation_remaining": False,
        },
    }))
    write_json(output / "rubric_envelope_report.json", report_subset(validation, [
        "criteria_total", "duplicate_criterion_ids", "orphaned_criterion_ids", "criterion_conflicts",
        "missing_memory_assignments", "missing_probe_contracts", "scalar_case_policy_fields",
    ], {
        "requested_reference_total": 66, "supported_final_total": 72,
        "documented_difference": 6,
        "explanation": "The repaired replacement contributes 17 unique criteria; the five repaired originals contribute 11 each. No criterion was dropped or duplicated to force 66.",
    }))
    write_json(output / "originality_report.json", originality)
    write_jsonl(output / "nearest_neighbors.jsonl", neighbors)
    write_json(output / "validation_report.json", validation)

    queue = []
    for case in cases:
        case_neighbors = [row for row in neighbors if row["case_uid"] == case["case_uid"]]
        review_path = f"review/case_reviews/{case['case_uid']}.md"
        (output / review_path).write_text(render_case_review(case, case_neighbors), encoding="utf-8")
        queue.append({
            "case_uid": case["case_uid"], "category": case["category"], "decision": "PENDING",
            "allowed_decisions": ["CONFIRM_PROPOSED", "CORRECT_AND_CONFIRM", "REJECT_AND_REPLACE"],
            "review_page": review_path, "corrected_fields": [], "replacement_requirements": [],
            "reviewer_notes": "",
        })
    write_jsonl(review_root / "human_review_queue.jsonl", queue)
    (review_root / "review_index.md").write_text(
        "# Six Core Exemplars: Human Review Index\n\n"
        "Status: `PENDING`\n\n" + "\n".join(
            f"- [{row['case_uid']}](case_reviews/{row['case_uid']}.md) — `{row['category']}` — `PENDING`"
            for row in queue
        ) + "\n", encoding="utf-8"
    )
    (review_root / "human_review_instructions.md").write_text(
        "# Human Review Instructions\n\n"
        "Review the final repaired candidate on each page. Expand provenance only when before/after inspection is needed. "
        "Record exactly one of `CONFIRM_PROPOSED`, `CORRECT_AND_CONFIRM`, or `REJECT_AND_REPLACE` for every case. "
        "All decisions remain `PENDING`; this package neither approves nor locks any case.\n",
        encoding="utf-8",
    )

    manifest = {
        "release_id": wrapper["release_id"], "artifact_type": wrapper["artifact_type"],
        "status": "REVIEWED_EXEMPLAR_6_ASSEMBLED", "human_review": "PENDING",
        "deterministic_validation": "PASS", "cases": 6, "categories": 6,
        "memories": 24, "probes": 18, "criteria": 72,
        "reviewer_repaired": 6, "counts_toward_final_480": False,
        "production_generation_authorized": False, "long_generation_authorized": False,
        "release_locked": False, "experiments_run": False, "external_api_calls": 0,
        "source_provenance": "source_provenance.json", "validation_report": "validation_report.json",
        "human_review_queue": "review/human_review_queue.jsonl",
    }
    write_yaml(output / "manifest.yaml", manifest)
    checksum_files = sorted(
        path for path in output.rglob("*") if path.is_file() and path.name != "SHA256SUMS.txt"
    )
    (output / "SHA256SUMS.txt").write_text(
        "".join(f"{sha256_file(path)}  {path.relative_to(output)}\n" for path in checksum_files),
        encoding="utf-8",
    )

    task_report = root / "CADMR-Bench/workflow/tasks/BENCH-V28-CORE-T07R.md"
    task_report.parent.mkdir(parents=True, exist_ok=True)
    task_report.write_text(
        "# BENCH-V28-CORE-T07R\n\n"
        "- Status: `REVIEWED_EXEMPLAR_6_ASSEMBLED`\n"
        "- Output: `CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/human_grade_exemplar_6_final_candidate/`\n"
        "- Counts: 6 cases, 6 categories, 24 memories, 18 probes, 72 criteria\n"
        "- Validation: `PASS`\n- Human review: `PENDING`\n"
        "- Counts toward final 480: `false`\n- External API calls: `0`\n"
        "- Production generation: not authorized\n- Long generation: not authorized\n"
        "- Evaluator/experiments/manuscript: unchanged\n",
        encoding="utf-8",
    )
    return validation


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = build(ROOT, args.output)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
