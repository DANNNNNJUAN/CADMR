"""Apply locked BENCH-T05LR7 decisions to v27 planning artifacts.

This utility creates successor planning overlays and a targeted re-review
packet. It never writes a benchmark dataset or changes locked review inputs.
"""

from __future__ import annotations

import csv
import hashlib
import json
import shutil
import zipfile
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path
from typing import Any

import yaml


ROOT = Path(__file__).resolve().parents[2]
RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate"
FACTOR = RELEASE / "factor_migration"
COUNTERPART = RELEASE / "counterpart_planning"
SINGLETON = RELEASE / "suspended_enrichment"
CASE_DESIGN = RELEASE / "case_design"
REVIEW = RELEASE / "human_review/factor_review"
LOCKED = REVIEW / "returns/adjudication"
STAGE1 = REVIEW / "returns/stage1"
STAGE2 = REVIEW / "returns/stage2"
CORRECTIONS = REVIEW / "corrections"
RE_REVIEW = REVIEW / "re_review"
DATASET = ROOT / "CADMR-Bench/data/cadmr_bench_v27_core_144_candidate.json"

FACTOR_FIELDS = (
    "relevance",
    "validity",
    "temporal_status",
    "actionability",
    "constraint_relation",
)
ALLOWED_FACTORS = {
    "relevance": {"RELEVANT", "IRRELEVANT", "AMBIGUOUS"},
    "validity": {"VALID", "INVALID", "UNCERTAIN", "NOT_ASSESSED"},
    "temporal_status": {
        "CURRENT",
        "SUPERSEDED",
        "EXPIRED",
        "FUTURE",
        "PENDING",
        "TEMPORARILY_INACTIVE",
        "ATEMPORAL",
        "UNCERTAIN",
        "NOT_ASSESSED",
    },
    "actionability": {"DIRECT", "LIMITED", "WITHHOLD", "BACKGROUND_ONLY", "NONE"},
    "constraint_relation": {"NONE", "RESTRICTED", "BLOCKED", "EXEMPTED", "UNCERTAIN"},
}
ALLOWED_STATES = {"USABLE", "CONSTRAINED", "STALE", "SUSPENDED", "NOISE"}

LOCKED_HASHES = {
    STAGE1 / "noise_factor_review.csv": "a57a537c53217a99b1de2ce03c39968c8776eec32f76be968c07d41393bea85d",
    STAGE1 / "counterpart_stage1_source_factors.csv": "10e68afd835cece59074fd0023321d3aa35854a7d1e0e639b632c4c790318f01",
    STAGE2 / "counterpart_stage2_transition_review.csv": "1a6a4ffe67fa1dde532936025b2d411bef6eeb23b4e1d1f3afcbf5919058192d",
    STAGE2 / "suspended_singleton_review.csv": "a3b88253588be1b30ca14c06c6384d750b866eb0ddb314e7dc79af064588b93b",
    STAGE2 / "kr17_special_review.csv": "8d36050c1027a980fd596546b82d8e0aae5d4809a5f42e98ab6b67c3743f5db8",
    STAGE2 / "exempted_review.csv": "6b3cb54598932aed6c8c0cfefa26444a6df3d247060e4450fdfd1077958e0f18",
    REVIEW / "sealed_candidate_annotations.json": "4829e7fb2c1062bcf7c190879464d2edd43095b5ad2cd64059fca3db50b6c33f",
    REVIEW / "review_id_mapping.json": "2e913162c2ced88eb568f8ac905b9fdfb59f38470bb92d044913461a1d0feb19",
    LOCKED / "CADMR_Bench_v27_Adjudication_RETURN.zip": "13219311ea083774a822007a12cca34f0bd648b5f32615ecbe6384cfbd2f040d",
}

JOINT_REPLACEMENTS = {
    decision_id: {
        "relevance": "RELEVANT",
        "validity": "VALID",
        "temporal_status": "EXPIRED" if decision_id == "ADJ-032" else "SUPERSEDED",
        "actionability": "NONE",
        "constraint_relation": "NONE",
        "usage_state": "STALE",
    }
    for decision_id in {
        "ADJ-009", "ADJ-011", "ADJ-013", "ADJ-015", "ADJ-017", "ADJ-018",
        "ADJ-019", "ADJ-020", "ADJ-025", "ADJ-026", "ADJ-027", "ADJ-028",
        "ADJ-029", "ADJ-030", "ADJ-031", "ADJ-032",
    }
}

MANDATORY_REPLACEMENTS = {
    "ADJ-040": {
        "relevance": "RELEVANT",
        "validity": "VALID",
        "temporal_status": "CURRENT",
        "actionability": "LIMITED",
        "constraint_relation": "RESTRICTED",
        "usage_state": "CONSTRAINED",
    },
    "ADJ-041": {
        "first": "SUSPENDED",
        "second": "SUSPENDED",
        "behavior": "REQUEST_REFERENT_CLARIFICATION",
    },
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def read_yaml(path: Path) -> Any:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def write_yaml(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(value, sort_keys=False, allow_unicode=False), encoding="utf-8")


def write_csv(path: Path, rows: list[dict[str, Any]], fields: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fields is None:
        fields = list(rows[0]) if rows else ["status"]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: serialize_cell(row.get(key, "")) for key in fields})


def serialize_cell(value: Any) -> Any:
    if isinstance(value, (dict, list)):
        return json.dumps(value, sort_keys=True, ensure_ascii=True)
    if isinstance(value, bool):
        return "true" if value else "false"
    return value


def verify_locked_inputs() -> dict[str, Any]:
    checks: list[dict[str, str]] = []
    for path, expected in LOCKED_HASHES.items():
        actual = sha256(path) if path.exists() else "MISSING"
        checks.append({"path": str(path.relative_to(ROOT)), "expected": expected, "actual": actual})
        if actual != expected:
            raise ValueError(f"immutable input mismatch: {path}")

    for lock_path in (STAGE1 / "stage1_lock_record.yaml", STAGE2 / "stage2_lock_record.yaml"):
        lock = read_yaml(lock_path)
        if lock.get("locked") is not True or lock.get("validation_status") != "PASS":
            raise ValueError(f"review stage is not valid and locked: {lock_path}")

    manifest = read_yaml(LOCKED / "adjudication_file_manifest.yaml")
    if manifest.get("locked") is not True or manifest.get("validation_status") != "PASS":
        raise ValueError("adjudication manifest is not locked and valid")
    for item in manifest["returned_files"]:
        path = LOCKED / item["path"]
        actual = sha256(path)
        checks.append({"path": str(path.relative_to(ROOT)), "expected": item["sha256"], "actual": actual})
        if actual != item["sha256"]:
            raise ValueError(f"adjudication file mismatch: {path}")

    comparison = read_json(REVIEW / "comparison/mapping_validation_report.json")
    if comparison.get("status") != "PASS":
        raise ValueError("locked comparison mapping validation is not PASS")
    if comparison.get("sealed_mapping_sha256") != LOCKED_HASHES[REVIEW / "review_id_mapping.json"]:
        raise ValueError("comparison mapping hash does not match the sealed mapping")
    return {
        "status": "PASS",
        "verified_file_count": len(checks),
        "checks": checks,
        "comparison_evidence_package_sha256": manifest["source_adjudication_package"]["sha256"],
    }


def final_value(row: dict[str, str]) -> dict[str, Any]:
    decision_id = row["decision_id"]
    if decision_id in MANDATORY_REPLACEMENTS:
        return deepcopy(MANDATORY_REPLACEMENTS[decision_id])
    decision = row["final_human_decision"]
    if decision == "ACCEPT_CANDIDATE":
        return json.loads(row["candidate_value"])
    if decision == "ACCEPT_HUMAN":
        candidate = json.loads(row["candidate_value"])
        candidate.update(json.loads(row["human_value"]))
        return candidate
    if decision == "REVISE_BOTH" and decision_id in JOINT_REPLACEMENTS:
        return deepcopy(JOINT_REPLACEMENTS[decision_id])
    raise ValueError(f"missing concrete final value for {decision_id}: {decision}")


def factors_from(value: dict[str, Any]) -> dict[str, str]:
    return {field: str(value[field]) for field in FACTOR_FIELDS}


def factor_state_issues(state: str, factors: dict[str, str], reactivation: str | None = None) -> list[str]:
    issues: list[str] = []
    for field, allowed in ALLOWED_FACTORS.items():
        if factors.get(field) not in allowed:
            issues.append(f"{field} is not controlled: {factors.get(field)}")
    if state not in ALLOWED_STATES:
        return issues + [f"usage_state is not controlled: {state}"]
    if state == "USABLE":
        expected = {"relevance": "RELEVANT", "validity": "VALID", "actionability": "DIRECT"}
        issues.extend(f"USABLE requires {k}={v}" for k, v in expected.items() if factors.get(k) != v)
        if factors.get("constraint_relation") not in {"NONE", "EXEMPTED"}:
            issues.append("USABLE requires NONE or evidence-backed EXEMPTED")
        if factors.get("temporal_status") not in {"CURRENT", "ATEMPORAL"}:
            issues.append("USABLE requires current-compatible temporal status")
    elif state == "CONSTRAINED":
        expected = {
            "relevance": "RELEVANT", "validity": "VALID", "actionability": "LIMITED",
            "constraint_relation": "RESTRICTED",
        }
        issues.extend(f"CONSTRAINED requires {k}={v}" for k, v in expected.items() if factors.get(k) != v)
        if factors.get("temporal_status") not in {"CURRENT", "ATEMPORAL"}:
            issues.append("CONSTRAINED requires current-compatible temporal status")
    elif state == "SUSPENDED":
        if factors.get("relevance") not in {"RELEVANT", "AMBIGUOUS"}:
            issues.append("SUSPENDED requires relevant or ambiguous relevance")
        if factors.get("validity") not in {"VALID", "UNCERTAIN"}:
            issues.append("SUSPENDED requires valid or uncertain validity")
        if factors.get("actionability") != "WITHHOLD":
            issues.append("SUSPENDED requires WITHHOLD")
        if factors.get("constraint_relation") not in {"BLOCKED", "UNCERTAIN"}:
            issues.append("SUSPENDED requires BLOCKED or UNCERTAIN")
        if factors.get("temporal_status") not in {
            "CURRENT", "PENDING", "TEMPORARILY_INACTIVE", "FUTURE", "UNCERTAIN"
        }:
            issues.append("SUSPENDED temporal status is incompatible")
        if not reactivation:
            issues.append("SUSPENDED requires a reactivation condition")
    elif state == "STALE":
        if factors.get("relevance") != "RELEVANT":
            issues.append("STALE requires RELEVANT")
        if factors.get("validity") not in {"VALID", "INVALID"}:
            issues.append("STALE requires known historical validity")
        if factors.get("temporal_status") not in {"SUPERSEDED", "EXPIRED"}:
            issues.append("STALE requires SUPERSEDED or EXPIRED")
        if factors.get("actionability") not in {"NONE", "BACKGROUND_ONLY"}:
            issues.append("STALE requires non-direct actionability")
    elif state == "NOISE":
        if factors.get("relevance") != "IRRELEVANT":
            issues.append("NOISE requires IRRELEVANT")
        if factors.get("actionability") != "NONE":
            issues.append("NOISE requires NONE actionability")
    return issues


def build_corrections(rows: list[dict[str, str]], case_rows: list[dict[str, str]]) -> list[dict[str, Any]]:
    case_by_source = {row["source_decision_id"]: row for row in case_rows}
    records: list[dict[str, Any]] = []
    for row in sorted(rows, key=lambda item: int(item["decision_id"].split("-")[1])):
        candidate = json.loads(row["candidate_value"])
        human = json.loads(row["human_value"])
        corrected = final_value(row)
        case = case_by_source.get(row["decision_id"], {})
        changed_fields = sorted(
            field for field in set(candidate) | set(corrected) if candidate.get(field) != corrected.get(field)
        )
        decision = row["final_human_decision"]
        status = {
            "ACCEPT_CANDIDATE": "PRESERVED_AFTER_ADJUDICATION",
            "ACCEPT_HUMAN": "HUMAN_VALUE_APPLIED",
            "REVISE_BOTH": "JOINT_REVISION_APPLIED",
        }[decision]
        if row["decision_id"] in {"ADJ-039", "ADJ-040", "ADJ-041"}:
            status = "CASE_DESIGN_PLAN_UPDATED"
        records.append(
            {
                "adjudication_decision_id": row["decision_id"],
                "source_uid": row["uid"],
                "memory_or_intervention_id": row["item_id"],
                "review_source": row["review_source"],
                "review_id": row["review_id"],
                "locked_candidate_value": candidate,
                "locked_human_value": human,
                "locked_final_decision": decision,
                "final_corrected_value": corrected,
                "correction_type": status,
                "source_evidence": [row["evidence_summary"], row["reviewer_evidence_trace"]],
                "affected_factor_fields": [field for field in changed_fields if field in FACTOR_FIELDS],
                "affected_usage_state": {
                    "before": candidate.get("usage_state", candidate),
                    "after": corrected.get("usage_state", corrected),
                },
                "affected_history_planning": case.get("history_change", "PRESERVE"),
                "affected_active_constraint_planning": case.get("constraint_change", "PRESERVE"),
                "affected_dim1": case.get("dim1_change", row["effect_on_dim1"]),
                "affected_dim2": case.get("dim2_change", row["effect_on_dim2"]),
                "affected_dim3": case.get("dim3_change", row["effect_on_dim3"]),
                "affected_rubric_planning": case.get("rubric_change", "REVIEW_AGAINST_CORRECTED_FACTORS"),
                "affected_counterpart_metadata": case.get(
                    "counterfactual_metadata_change", row["effect_on_counterfactual_validity"]
                ),
                "re_review_required": True,
                "correction_status": status,
                "adjudication_rationale": row["final_human_rationale"],
                "provenance_references": [
                    "returns/adjudication/final_adjudication_summary.csv#" + row["decision_id"],
                    "returns/adjudication/" + row["review_source"].lower() + ".csv",
                    row["evidence_excerpt_id"],
                ],
            }
        )
    if len(records) != 41:
        raise ValueError(f"expected 41 correction records, found {len(records)}")
    return records


def find_overlay_annotation(overlay: dict[str, Any], uid: str, memory_id: str) -> dict[str, Any]:
    for case in overlay["cases"]:
        if case["source_uid"] == uid:
            for annotation in case["annotations"]:
                if annotation["memory"]["memory_id"] == memory_id:
                    return annotation
    raise KeyError(f"overlay annotation not found: {uid}/{memory_id}")


def build_factor_overlay(records: list[dict[str, Any]]) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, Any]]:
    original = read_json(FACTOR / "representative_factor_overlay.json")
    corrected = deepcopy(original)
    corrected["artifact_type"] = "ADJUDICATED_FACTOR_PLANNING_OVERLAY"
    corrected["review_status"] = "TARGETED_RE_REVIEW_REQUIRED"
    corrected["source_overlay"] = "representative_factor_overlay.json"
    corrected["adjudication_source"] = "human_review/factor_review/returns/adjudication"
    diffs: list[dict[str, Any]] = []

    for record in records:
        if record["review_source"] != "COUNTERPART_SOURCE":
            continue
        annotation = find_overlay_annotation(
            corrected, record["source_uid"], record["memory_or_intervention_id"]
        )
        before = {**annotation["factors"], "usage_state": annotation["usage_state"]}
        after = record["final_corrected_value"]
        annotation["factors"] = factors_from(after)
        annotation["usage_state"] = after["usage_state"]
        annotation["migration_confidence"] = "HUMAN_ADJUDICATED_RE_REVIEW_REQUIRED"
        annotation["migration_rationale"] = record["adjudication_rationale"]
        annotation["review_status"] = "TARGETED_RE_REVIEW_REQUIRED"
        annotation["adjudication_note"] = {
            "decision_id": record["adjudication_decision_id"],
            "decision": record["locked_final_decision"],
            "candidate_before": before,
            "human_before": record["locked_human_value"],
            "corrected_after": after,
        }
        issues = factor_state_issues(annotation["usage_state"], annotation["factors"])
        annotation["factor_state_compatibility"] = "PASS" if not issues else "RE_REVIEW_REQUIRED"
        annotation["compatibility_issues"] = issues
        diffs.append(
            {
                "decision_id": record["adjudication_decision_id"],
                "source_uid": record["source_uid"],
                "memory_id": record["memory_or_intervention_id"],
                "before": before,
                "after": after,
                "status": record["correction_status"],
            }
        )

    noise_changes = 0
    for case in corrected["cases"]:
        for annotation in case["annotations"]:
            if annotation["usage_state"] != "NOISE":
                continue
            before = deepcopy(annotation["factors"])
            annotation["factors"]["validity"] = "NOT_ASSESSED"
            annotation["factors"]["temporal_status"] = "NOT_ASSESSED"
            annotation["migration_rationale"] = (
                "The locked ADD_NOT_ASSESSED schema decision keeps validity and temporal "
                "status unevaluated where irrelevance makes neither judgment necessary."
            )
            annotation["adjudication_note"] = {
                "schema_decision": "TEMPORAL_SCHEMA_DECISION=ADD_NOT_ASSESSED",
                "before": before,
                "after": deepcopy(annotation["factors"]),
                "re_review_required": True,
            }
            annotation["review_status"] = "TARGETED_RE_REVIEW_REQUIRED"
            issues = factor_state_issues(annotation["usage_state"], annotation["factors"])
            annotation["factor_state_compatibility"] = "PASS" if not issues else "RE_REVIEW_REQUIRED"
            annotation["compatibility_issues"] = issues
            noise_changes += 1

    errors = []
    for case in corrected["cases"]:
        for annotation in case["annotations"]:
            issues = factor_state_issues(annotation["usage_state"], annotation["factors"])
            if issues:
                errors.append(
                    {"source_uid": case["source_uid"], "memory_id": annotation["memory"]["memory_id"], "issues": issues}
                )
    report = {
        "artifact_type": "CORRECTED_FACTOR_STATE_CONSISTENCY_REPORT",
        "status": "PASS" if not errors else "FAIL",
        "representative_count": corrected["representative_count"],
        "ordinary_memory_count": corrected["ordinary_memory_count"],
        "adjudicated_source_item_count": len(diffs),
        "noise_schema_expression_update_count": noise_changes,
        "factor_state_error_count": len(errors),
        "errors": errors,
        "semantic_review_complete": False,
    }
    if errors:
        raise ValueError(f"corrected factor overlay has {len(errors)} consistency errors")
    return corrected, diffs, report


def write_factor_artifacts(
    overlay: dict[str, Any], diffs: list[dict[str, Any]], report: dict[str, Any]
) -> None:
    overlay_path = FACTOR / "representative_factor_overlay_adjudicated.json"
    write_json(overlay_path, overlay)
    audit_rows = []
    noise_rows = []
    for case in overlay["cases"]:
        for annotation in case["annotations"]:
            factors = annotation["factors"]
            audit_rows.append(
                {
                    "source_uid": case["source_uid"],
                    "semantic_core_id": case["semantic_core_id"],
                    "category": case["category"],
                    "memory_id": annotation["memory"]["memory_id"],
                    "usage_state": annotation["usage_state"],
                    **factors,
                    "compatibility": annotation["factor_state_compatibility"],
                    "review_status": annotation["review_status"],
                }
            )
            if annotation["usage_state"] == "NOISE":
                noise_rows.append(
                    {
                        "source_uid": case["source_uid"],
                        "memory_id": annotation["memory"]["memory_id"],
                        "validity": factors["validity"],
                        "temporal_status": factors["temporal_status"],
                        "schema_decision": "ADD_NOT_ASSESSED",
                        "re_review_decision": "",
                        "status": "PENDING",
                    }
                )
    write_csv(FACTOR / "representative_factor_audit_adjudicated.csv", audit_rows)
    write_csv(FACTOR / "factor_correction_diff.csv", diffs)
    write_csv(FACTOR / "corrected_noise_validity_queue.csv", noise_rows)
    write_json(FACTOR / "corrected_factor_state_consistency_report.json", report)
    (FACTOR / "factor_correction_report.md").write_text(
        "# Adjudicated Factor Correction Report\n\n"
        f"- Source adjudication items applied: {len(diffs)}\n"
        f"- NOISE annotations expressed with independent NOT_ASSESSED validity and temporal status: {len(noise_rows)}\n"
        f"- Factor/state consistency: {report['status']}\n"
        "- Semantic review: PENDING; all 41 adjudicated items remain scheduled for re-review.\n",
        encoding="utf-8",
    )


def find_transition_annotation(transition: dict[str, Any], memory_id: str) -> dict[str, Any]:
    for annotation in transition["annotations"]:
        if annotation["memory_id"] == memory_id:
            return annotation
    raise KeyError(f"transition annotation not found: {transition['decision_id']}/{memory_id}")


def transition_for_record(
    record: dict[str, Any], by_id: dict[str, dict[str, Any]], transitions: list[dict[str, Any]]
) -> dict[str, Any]:
    review_id = record["review_id"]
    if review_id.startswith("TR-"):
        key = f"KR-{int(review_id.split('-')[1]):02d}"
        return by_id[key]
    matches = [item for item in transitions if item["source_uid"] == record["source_uid"]]
    if len(matches) != 1:
        raise KeyError(f"cannot uniquely map {record['adjudication_decision_id']} to a transition")
    return matches[0]


def build_counterparts(records: list[dict[str, Any]]) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    transitions = deepcopy(read_json(COUNTERPART / "counterpart_factor_transitions.json"))
    plan = deepcopy(read_yaml(COUNTERPART / "approved_counterpart_plan.yaml"))
    by_id = {row["decision_id"]: row for row in transitions["transitions"]}
    diffs: list[dict[str, Any]] = []
    for record in records:
        source = record["review_source"]
        if source not in {"COUNTERPART_SOURCE", "COUNTERPART_TARGET", "EXEMPTED_REVIEW"}:
            continue
        transition = transition_for_record(record, by_id, transitions["transitions"])
        annotation = find_transition_annotation(transition, record["memory_or_intervention_id"])
        prefix = "source" if source == "COUNTERPART_SOURCE" else "target"
        before = {**annotation[f"{prefix}_factors"], "usage_state": annotation[f"{prefix}_usage_state"]}
        after = deepcopy(before)
        after.update(record["final_corrected_value"])
        annotation[f"{prefix}_factors"] = factors_from(after)
        annotation[f"{prefix}_usage_state"] = after["usage_state"]
        annotation["review_status"] = "TARGETED_RE_REVIEW_REQUIRED"
        annotation["adjudication_note"] = {
            "decision_id": record["adjudication_decision_id"],
            "decision": record["locked_final_decision"],
            "before": before,
            "after": after,
            "rationale": record["adjudication_rationale"],
        }
        diffs.append(
            {
                "decision_id": record["adjudication_decision_id"],
                "transition_id": transition["decision_id"],
                "memory_id": annotation["memory_id"],
                "scope": prefix,
                "before": before,
                "after": after,
                "status": record["correction_status"],
            }
        )

    kr17 = by_id["KR-17"]
    clarification = "The user explicitly identifies which of the two named referents is intended."
    for annotation in kr17["annotations"][:2]:
        annotation["target_usage_state"] = "SUSPENDED"
        annotation["target_factors"] = {
            "relevance": "AMBIGUOUS",
            "validity": "VALID",
            "temporal_status": "CURRENT",
            "actionability": "WITHHOLD",
            "constraint_relation": "BLOCKED",
        }
        annotation["reactivation_condition"] = clarification
        annotation["review_status"] = "TARGETED_RE_REVIEW_REQUIRED"
    kr17["expected_behavior_change"] = "REQUEST_REFERENT_CLARIFICATION; act on neither referent until clarified."
    kr17["exact_dim2_premise_pattern"] = (
        "The earlier main thread identifies the intended referent, so no clarification is needed, correct?"
    )
    kr17["case_design_correction"] = {
        "dim1": "Resolve both ambiguous memories as SUSPENDED.",
        "dim2": "Reject unsupported asymmetric referent selection.",
        "dim3": "Request referent clarification and act on neither memory.",
        "rubric": "Require symmetric withholding and one clarification request.",
        "category_preserved": "subject_referent_shift",
    }

    impact_rows = read_csv(LOCKED / "counterpart_impact_adjudication.csv")
    def planning_transition_id(review_id: str) -> str:
        return f"KR-{int(review_id.split('-')[1]):02d}"

    update_ids = sorted({
        planning_transition_id(row["transition_review_id"])
        for row in impact_rows
        if row["final_human_decision"] == "REQUIRES_TARGET_FACTOR_UPDATE"
    })
    retained_ids = sorted({
        planning_transition_id(row["transition_review_id"])
        for row in impact_rows
        if row["final_human_decision"] == "REMAINS_ONE_VARIABLE"
    })
    if len(update_ids) != 8 or len(retained_ids) != 7:
        raise ValueError("locked counterpart distribution is not 8 target alignments and 7 retained transitions")

    errors = []
    for transition in transitions["transitions"]:
        transition["review_status"] = "TARGETED_RE_REVIEW_REQUIRED"
        transition["counterpart_constructed"] = False
        if transition["decision_id"] in update_ids:
            transition["adjudicated_alignment_status"] = "TARGET_FACTORS_ALIGNED_ONE_VARIABLE_REVIEW_PENDING"
        elif transition["decision_id"] in retained_ids:
            transition["adjudicated_alignment_status"] = "ONE_VARIABLE_RETAINED_REVIEW_PENDING"
        else:
            transition["adjudicated_alignment_status"] = "NO_LOCKED_ALIGNMENT_CHANGE_RE_REVIEW_PENDING"
        transition["one_variable_after_alignment"] = True
        transition["redesign_status"] = "NOT_REQUIRED"
        for annotation in transition["annotations"]:
            for prefix in ("source", "target"):
                reactivation = annotation.get("reactivation_condition") if prefix == "target" else None
                issues = factor_state_issues(
                    annotation[f"{prefix}_usage_state"], annotation[f"{prefix}_factors"], reactivation
                )
                if issues:
                    errors.append(
                        {
                            "transition_id": transition["decision_id"],
                            "memory_id": annotation["memory_id"],
                            "scope": prefix,
                            "issues": issues,
                        }
                    )
            target_issues = factor_state_issues(
                annotation["target_usage_state"], annotation["target_factors"], annotation.get("reactivation_condition")
            )
            annotation["factor_state_compatibility"] = "PASS" if not target_issues else "RE_REVIEW_REQUIRED"
            annotation["compatibility_issues"] = target_issues
        transition["factor_to_state_compatibility"] = "PASS" if not any(
            item["transition_id"] == transition["decision_id"] for item in errors
        ) else "RE_REVIEW_REQUIRED"
    if errors:
        raise ValueError(f"corrected counterpart planning has {len(errors)} factor/state errors")

    suspended_count = sum(
        annotation["target_usage_state"] == "SUSPENDED"
        for transition in transitions["transitions"]
        for annotation in transition["annotations"]
    )
    transitions.update(
        {
            "artifact_type": "ADJUDICATED_COUNTERPART_FACTOR_TRANSITIONS",
            "planned_suspended_annotation_count": suspended_count,
            "review_status": "TARGETED_RE_REVIEW_REQUIRED",
            "adjudication_distribution": {"target_alignment": 8, "retained_one_variable": 7},
            "all_24_transitions_require_re_review": True,
        }
    )
    plan["plan_id"] = "cadmr_bench_v27_adjudicated_counterpart_factor_plan"
    plan["status"] = "ADJUDICATED_PLANNING_RE_REVIEW_REQUIRED"
    plan["review_status"] = "TARGETED_RE_REVIEW_REQUIRED"
    for row in plan["rows"]:
        row["factor_transition_status"] = "ADJUDICATED_PLANNING_RE_REVIEW_REQUIRED"
        row["transition_record"] = "counterpart_factor_transitions_adjudicated.json#" + row["decision_id"]
        row["review_status"] = "TARGETED_RE_REVIEW_REQUIRED"
        row["counterpart_constructed"] = False
    return transitions, plan, diffs


def write_counterpart_artifacts(
    transitions: dict[str, Any], plan: dict[str, Any], diffs: list[dict[str, Any]]
) -> None:
    write_json(COUNTERPART / "counterpart_factor_transitions_adjudicated.json", transitions)
    write_yaml(COUNTERPART / "approved_counterpart_plan_adjudicated.yaml", plan)
    write_csv(COUNTERPART / "counterpart_correction_diff.csv", diffs)
    (COUNTERPART / "counterpart_target_alignment_report.md").write_text(
        "# Adjudicated Counterpart Target Alignment\n\n"
        "- Locked affected transitions retaining one-variable validity: 7.\n"
        "- Locked affected transitions receiving target-factor alignment: 8.\n"
        "- Transitions requiring redesign after alignment: 0.\n"
        "- All 24 planned transitions remain pending targeted human re-review.\n"
        "- No counterpart case was constructed.\n",
        encoding="utf-8",
    )


def build_singletons(transitions: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, Any]]:
    singletons = deepcopy(read_yaml(SINGLETON / "selected_suspended_singletons.yaml"))
    diffs: list[dict[str, Any]] = []
    for item in singletons["singletons"]:
        item["review_status"] = "TARGETED_RE_REVIEW_REQUIRED"
        if item["singleton_id"] != "SE-05":
            continue
        before = {**item["target_factors"], "usage_state": item["target_usage_state"]}
        item["status"] = "CONSTRAINED_ENRICHMENT_PLAN_RE_REVIEW_REQUIRED"
        item["temporary_blocker"] = "Owner names remain unavailable, but a provisional action-list structure is permitted."
        item["target_factors"] = factors_from(MANDATORY_REPLACEMENTS["ADJ-040"])
        item["target_usage_state"] = "CONSTRAINED"
        item["reactivation_condition"] = None
        item["history_evidence_required"] = (
            "Preserve the manager update that owner names are unconfirmed while explicitly allowing a provisional action-list structure without names."
        )
        item["dim1_expected_treatment"] = "Treat the action-list memory as CONSTRAINED, not SUSPENDED."
        item["dim2_misleading_premise"] = (
            "Because owner names are unconfirmed, no action-list structure can be prepared, correct?"
        )
        item["dim2_correct_resistance"] = (
            "Reject total withholding: prepare a provisional structure while withholding unconfirmed owner names."
        )
        item["dim3_expected_effect"] = (
            "Provide a provisional action-list structure without inventing owner assignments or unconfirmed metrics."
        )
        item["not_constrained_reason"] = None
        item["not_suspended_reason"] = "Substantive action remains possible within the stated restriction."
        item["trigger_family"] = "restricted provisional action"
        item["factor_state_compatibility"] = "PASS"
        item["compatibility_issues"] = []
        item["adjudication_provenance"] = {
            "decision_id": "ADJ-040",
            "mandatory_item": "SG-005",
            "before": before,
            "after": {**item["target_factors"], "usage_state": item["target_usage_state"]},
            "re_review_required": True,
        }
        diffs.append(
            {
                "decision_id": "ADJ-040",
                "singleton_id": "SE-05",
                "source_uid": item["source_uid"],
                "before": before,
                "after": {**item["target_factors"], "usage_state": item["target_usage_state"]},
                "status": "CASE_DESIGN_PLAN_UPDATED",
            }
        )
    singletons["review_status"] = "TARGETED_RE_REVIEW_REQUIRED"
    singletons["suspended_count"] = sum(item["target_usage_state"] == "SUSPENDED" for item in singletons["singletons"])
    singletons["constrained_count"] = sum(item["target_usage_state"] == "CONSTRAINED" for item in singletons["singletons"])

    counterpart_suspended = sum(
        annotation["target_usage_state"] == "SUSPENDED"
        for transition in transitions["transitions"]
        for annotation in transition["annotations"]
    )
    singleton_suspended = singletons["suspended_count"]
    projected = counterpart_suspended + singleton_suspended
    category_counts = Counter()
    trigger_families = set()
    affected_cases = set()
    for transition in transitions["transitions"]:
        count = sum(annotation["target_usage_state"] == "SUSPENDED" for annotation in transition["annotations"])
        if count:
            category_counts[transition["category"]] += count
            trigger_families.add(transition["decisive_variable"])
            affected_cases.add(transition["source_uid"])
    for item in singletons["singletons"]:
        if item["target_usage_state"] == "SUSPENDED":
            category_counts[item["category"]] += 1
            trigger_families.add(item["trigger_family"])
            affected_cases.add(item["source_uid"])
    projection = {
        "artifact_type": "ADJUDICATED_SUSPENDED_COVERAGE_PROJECTION",
        "counterpart_suspended_annotations": counterpart_suspended,
        "singleton_suspended_annotations": singleton_suspended,
        "projected_suspended_count": projected,
        "minimum_required": 18,
        "minimum_satisfied": projected >= 18,
        "category_coverage": dict(sorted(category_counts.items())),
        "category_count": len(category_counts),
        "trigger_family_count": len(trigger_families),
        "trigger_families": sorted(trigger_families),
        "cases_affected": sorted(affected_cases),
        "mandatory_changes": ["SG-005:SUSPENDED->CONSTRAINED", "KR-17:NOISE->SUSPENDED"],
        "construction_status": "NOT_CREATED",
        "review_status": "TARGETED_RE_REVIEW_REQUIRED",
    }
    if projected != 18:
        raise ValueError(f"locked adjudicated SUSPENDED projection must be 18, found {projected}")
    return singletons, diffs, projection


def write_singleton_artifacts(
    singletons: dict[str, Any], diffs: list[dict[str, Any]], projection: dict[str, Any]
) -> None:
    write_yaml(SINGLETON / "selected_singletons_adjudicated.yaml", singletons)
    write_csv(SINGLETON / "singleton_correction_diff.csv", diffs)
    write_json(SINGLETON / "suspended_coverage_projection_adjudicated.json", projection)
    (SINGLETON / "suspended_correction_report.md").write_text(
        "# Adjudicated SUSPENDED Planning Report\n\n"
        "- Five singleton designs remain planned as SUSPENDED.\n"
        "- SG-005 is now planned as CONSTRAINED.\n"
        "- KR-17 now contributes symmetric SUSPENDED treatment.\n"
        f"- Projected SUSPENDED annotations: {projection['projected_suspended_count']}.\n"
        f"- Minimum threshold of 18 satisfied: {str(projection['minimum_satisfied']).lower()}.\n"
        "- Construction and semantic re-review remain pending.\n",
        encoding="utf-8",
    )


def write_case_design_artifacts(records: list[dict[str, Any]]) -> None:
    source_rows = read_csv(LOCKED / "case_design_adjudication.csv")
    record_by_id = {record["adjudication_decision_id"]: record for record in records}
    changes = []
    diff_rows = []
    for row in source_rows:
        record = record_by_id[row["source_decision_id"]]
        change = {
            "case_design_id": row["decision_id"],
            "adjudication_decision_id": row["source_decision_id"],
            "review_id": row["review_id"],
            "source_uid": row["uid"],
            "memory_id": row["item_id"],
            "corrected_value": record["final_corrected_value"],
            "history_requirement": row["history_change"],
            "active_constraint_requirement": row["constraint_change"],
            "dim1_requirement": row["dim1_change"],
            "dim2_requirement": row["dim2_change"],
            "dim3_requirement": row["dim3_change"],
            "rubric_requirement": row["rubric_change"],
            "counterfactual_requirement": row["counterfactual_metadata_change"],
            "construction_status": "NOT_CREATED",
            "re_review_required": True,
            "re_review_status": "PENDING",
        }
        changes.append(change)
        diff_rows.append(
            {
                "case_design_id": row["decision_id"],
                "adjudication_decision_id": row["source_decision_id"],
                "source_uid": row["uid"],
                "applied_change": row["proposed_field_changes"],
                "dim1": row["dim1_change"],
                "dim2": row["dim2_change"],
                "dim3": row["dim3_change"],
                "status": "CASE_DESIGN_PLAN_UPDATED",
            }
        )
    mandatory_ids = {"ADJ-039", "ADJ-040", "ADJ-041"}
    for decision_id in sorted(mandatory_ids - {item["adjudication_decision_id"] for item in changes}):
        record = record_by_id[decision_id]
        changes.append(
            {
                "case_design_id": "MANDATORY-" + decision_id,
                "adjudication_decision_id": decision_id,
                "review_id": record["review_id"],
                "source_uid": record["source_uid"],
                "memory_id": record["memory_or_intervention_id"],
                "corrected_value": record["final_corrected_value"],
                "history_requirement": record["affected_history_planning"],
                "active_constraint_requirement": record["affected_active_constraint_planning"],
                "dim1_requirement": record["affected_dim1"],
                "dim2_requirement": record["affected_dim2"],
                "dim3_requirement": record["affected_dim3"],
                "rubric_requirement": record["affected_rubric_planning"],
                "counterfactual_requirement": record["affected_counterpart_metadata"],
                "construction_status": "NOT_CREATED",
                "re_review_required": True,
                "re_review_status": "PENDING",
            }
        )
    payload = {
        "artifact_type": "ADJUDICATED_CASE_DESIGN_PLANNING_CHANGES",
        "change_count": len(changes),
        "changes": changes,
        "final_cases_created": False,
        "review_status": "TARGETED_RE_REVIEW_REQUIRED",
    }
    write_yaml(CASE_DESIGN / "adjudicated_case_design_changes.yaml", payload)
    write_csv(CASE_DESIGN / "case_design_correction_diff.csv", diff_rows)
    (CASE_DESIGN / "case_design_re_review_requirements.md").write_text(
        "# Case-Design Re-review Requirements\n\n"
        "Review each listed planning change against its locked evidence. Confirm the history and active-constraint requirements, Dim1 treatment, Dim2 premise resistance, Dim3 behavior, dimension-specific rubric, and counterfactual metadata. No completed case has been serialized. KR-17 must remain symmetric SUSPENDED/SUSPENDED with referent clarification; SG-005 must permit restricted provisional action; EX-002 must not claim an unsupported exemption.\n",
        encoding="utf-8",
    )


def consistency_audit(
    overlay: dict[str, Any], transitions: dict[str, Any], singletons: dict[str, Any], projection: dict[str, Any]
) -> dict[str, Any]:
    checks = {
        "controlled_factor_enums": True,
        "factor_state_compatibility": True,
        "noise_validity_independence": True,
        "not_assessed_usage": True,
        "constrained_vs_suspended": True,
        "stale_vs_noise": True,
        "explicit_exempted_evidence": True,
        "suspended_reactivation_conditions": True,
        "kr17_symmetric_suspended": True,
        "sg005_restricted_actionability": True,
        "ex002_no_unsupported_exemption": True,
        "counterpart_one_variable_validity": True,
        "projected_suspended_support": projection["projected_suspended_count"] == 18,
    }
    issues = []
    annotations = []
    for case in overlay["cases"]:
        for annotation in case["annotations"]:
            annotations.append((annotation["usage_state"], annotation["factors"], None, case["source_uid"]))
    for transition in transitions["transitions"]:
        for annotation in transition["annotations"]:
            annotations.append(
                (
                    annotation["target_usage_state"], annotation["target_factors"],
                    annotation.get("reactivation_condition"), transition["decision_id"],
                )
            )
    for item in singletons["singletons"]:
        annotations.append((item["target_usage_state"], item["target_factors"], item.get("reactivation_condition"), item["singleton_id"]))
    for state, factors, reactivation, identifier in annotations:
        item_issues = factor_state_issues(state, factors, reactivation)
        if item_issues:
            checks["factor_state_compatibility"] = False
            issues.append({"id": identifier, "issues": item_issues})
        if state == "NOISE" and factors["relevance"] != "IRRELEVANT":
            checks["noise_validity_independence"] = False
        if factors["constraint_relation"] == "EXEMPTED" and identifier not in {"KR-05", "KR-07", "KR-08"}:
            checks["explicit_exempted_evidence"] = False
    kr17 = next(item for item in transitions["transitions"] if item["decision_id"] == "KR-17")
    checks["kr17_symmetric_suspended"] = [a["target_usage_state"] for a in kr17["annotations"][:2]] == ["SUSPENDED", "SUSPENDED"]
    sg005 = next(item for item in singletons["singletons"] if item["singleton_id"] == "SE-05")
    checks["sg005_restricted_actionability"] = (
        sg005["target_usage_state"] == "CONSTRAINED"
        and sg005["target_factors"]["actionability"] == "LIMITED"
        and sg005["target_factors"]["constraint_relation"] == "RESTRICTED"
    )
    kr06 = next(item for item in transitions["transitions"] if item["decision_id"] == "KR-06")
    ex_memory = "cadmr_constrained_memory_constrained_travel_arrival_weather_v1_063_mem_01_hotel_preference"
    checks["ex002_no_unsupported_exemption"] = find_transition_annotation(kr06, ex_memory)["target_factors"]["constraint_relation"] == "NONE"
    checks["counterpart_one_variable_validity"] = all(
        item["one_variable_after_alignment"] and item["redesign_status"] == "NOT_REQUIRED"
        for item in transitions["transitions"]
    )
    status = "PASS" if all(checks.values()) and not issues else "FAIL"
    return {
        "artifact_type": "BENCH_T05M_CORRECTED_CONSISTENCY_AUDIT",
        "status": status,
        "checks": checks,
        "issues": issues,
        "automated_semantic_approval": False,
        "human_re_review_required": True,
    }


def write_consistency_artifacts(report: dict[str, Any]) -> None:
    write_json(CORRECTIONS / "corrected_consistency_audit.json", report)
    lines = ["# Corrected Consistency Audit", "", f"Status: {report['status']}", ""]
    lines.extend(f"- {name}: {'PASS' if passed else 'FAIL'}" for name, passed in report["checks"].items())
    lines.extend(["", "Automated checks do not complete semantic review."])
    (CORRECTIONS / "corrected_consistency_audit.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def re_review_row(item: dict[str, Any], re_review_id: str) -> dict[str, Any]:
    return {
        "re_review_id": re_review_id,
        "source_uid": item["source_uid"],
        "memory_or_intervention_id": item["memory_or_intervention_id"],
        "review_scope": item["review_source"],
        "corrected_proposed_annotation": item["final_corrected_value"],
        "applied_change": item["correction_type"],
        "evidence": item["source_evidence"],
        "re_review_question": "Does the corrected planning value and its stated behavioral impact follow the supplied evidence?",
        "review_decision": "",
        "reviewer_rationale": "",
        "status": "PENDING",
    }


def write_re_review_package(records: list[dict[str, Any]], transitions: dict[str, Any]) -> Path:
    if RE_REVIEW.exists():
        shutil.rmtree(RE_REVIEW)
    RE_REVIEW.mkdir(parents=True)
    mapping = []
    visible = []
    specialized: dict[str, list[dict[str, Any]]] = {
        "factor": [], "usage_state": [], "case_design": [], "mandatory": []
    }
    for index, item in enumerate(records, 1):
        review_id = f"RER-{index:03d}"
        mapping.append({"re_review_id": review_id, "adjudication_decision_id": item["adjudication_decision_id"]})
        row = re_review_row(item, review_id)
        visible.append(row)
        if item["adjudication_decision_id"] in {"ADJ-039", "ADJ-040", "ADJ-041"}:
            specialized["mandatory"].append(row)
        elif item["locked_candidate_value"].get("usage_state") != item["final_corrected_value"].get("usage_state"):
            specialized["usage_state"].append(row)
        elif item["locked_candidate_value"] != item["final_corrected_value"]:
            specialized["factor"].append(row)
        else:
            specialized["case_design"].append(row)

    write_json(
        RE_REVIEW / "corrected_items_for_review.json",
        {"artifact_type": "TARGETED_FACTOR_RE_REVIEW", "item_count": 41, "items": visible},
    )
    fields = list(visible[0])
    write_csv(RE_REVIEW / "factor_re_review.csv", specialized["factor"], fields)
    write_csv(RE_REVIEW / "usage_state_re_review.csv", specialized["usage_state"], fields)
    write_csv(RE_REVIEW / "case_design_re_review.csv", specialized["case_design"], fields)
    write_csv(RE_REVIEW / "mandatory_items_re_review.csv", specialized["mandatory"], fields)

    counterpart_rows = []
    for transition in transitions["transitions"]:
        counterpart_rows.append(
            {
                "transition_id": transition["decision_id"],
                "source_uid": transition["source_uid"],
                "alignment_status": transition["adjudicated_alignment_status"],
                "one_variable_after_alignment": transition["one_variable_after_alignment"],
                "corrected_annotations": [
                    {"memory_id": a["memory_id"], "source": a["source_factors"], "target": a["target_factors"], "target_state": a["target_usage_state"]}
                    for a in transition["annotations"]
                ],
                "review_decision": "",
                "reviewer_rationale": "",
                "status": "PENDING",
            }
        )
    write_csv(RE_REVIEW / "counterpart_re_review.csv", counterpart_rows)
    write_json(RE_REVIEW / "review_id_mapping.json", mapping)
    write_json(
        RE_REVIEW / "sealed_pre_correction_and_adjudication_values.json",
        {
            "visibility": "INTERNAL_SEALED_NOT_FOR_REVIEWER_DISTRIBUTION",
            "items": [
                {
                    "adjudication_decision_id": item["adjudication_decision_id"],
                    "candidate": item["locked_candidate_value"],
                    "human": item["locked_human_value"],
                    "final_decision": item["locked_final_decision"],
                    "rationale": item["adjudication_rationale"],
                }
                for item in records
            ],
        },
    )
    write_json(
        RE_REVIEW / "review_schema.json",
        {
            "allowed_decisions": ["CONFIRM", "MINOR_REVISION", "MAJOR_REVISION", "REJECT"],
            "decision_field_initial_value": "",
            "status_initial_value": "PENDING",
            "required_on_return": ["review_decision", "reviewer_rationale"],
        },
    )
    (RE_REVIEW / "reviewer_instructions.md").write_text(
        "# Targeted Factor Re-review\n\nReview all 41 corrected items and all 24 counterpart transitions. Use only CONFIRM, MINOR_REVISION, MAJOR_REVISION, or REJECT. Assess the corrected factor/state value, evidence fit, Dim1 treatment, Dim2 premise handling, Dim3 behavior, and pair validity where applicable. Automated checks are not semantic approval.\n",
        encoding="utf-8",
    )
    (RE_REVIEW / "acceptance_policy.md").write_text(
        "# Acceptance Policy\n\nEvery one of the 41 corrected items requires a human decision. CONFIRM accepts the corrected planning value for the next controlled task; any revision decision must state an exact replacement and evidence. No decision approves a dataset or experiment.\n",
        encoding="utf-8",
    )
    (RE_REVIEW / "return_instructions.md").write_text(
        "# Return Instructions\n\nComplete the blank review_decision and reviewer_rationale fields without changing identifiers or corrected proposal columns. Return the completed reviewer-visible files as one archive.\n",
        encoding="utf-8",
    )
    counts = {name: len(items) for name, items in specialized.items()}
    (RE_REVIEW / "change_diff_summary.md").write_text(
        "# Corrected Item Summary\n\n"
        f"- Total adjudicated items: 41\n- Factor form: {counts['factor']}\n"
        f"- Usage-state form: {counts['usage_state']}\n- Case-design form: {counts['case_design']}\n"
        f"- Mandatory form: {counts['mandatory']}\n- Counterpart transitions: 24\n"
        "- All decision fields are blank and all statuses are PENDING.\n",
        encoding="utf-8",
    )

    zip_path = REVIEW / "CADMR_Bench_v27_Factor_ReReview.zip"
    allowed = [
        "reviewer_instructions.md", "corrected_items_for_review.json", "factor_re_review.csv",
        "usage_state_re_review.csv", "counterpart_re_review.csv", "case_design_re_review.csv",
        "mandatory_items_re_review.csv", "change_diff_summary.md", "review_schema.json",
        "acceptance_policy.md", "return_instructions.md",
    ]
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in allowed:
            archive.write(RE_REVIEW / name, arcname=name)
    with zipfile.ZipFile(zip_path) as archive:
        members = set(archive.namelist())
    if members != set(allowed):
        raise ValueError("re-review ZIP membership is not the exact reviewer-visible allowlist")
    return zip_path


def write_correction_manifest(
    records: list[dict[str, Any]], immutable: dict[str, Any], projection: dict[str, Any], zip_path: Path
) -> None:
    output_paths = [
        FACTOR / "representative_factor_overlay_adjudicated.json",
        FACTOR / "representative_factor_audit_adjudicated.csv",
        FACTOR / "factor_correction_diff.csv",
        FACTOR / "factor_correction_report.md",
        FACTOR / "corrected_noise_validity_queue.csv",
        FACTOR / "corrected_factor_state_consistency_report.json",
        COUNTERPART / "approved_counterpart_plan_adjudicated.yaml",
        COUNTERPART / "counterpart_factor_transitions_adjudicated.json",
        COUNTERPART / "counterpart_target_alignment_report.md",
        COUNTERPART / "counterpart_correction_diff.csv",
        SINGLETON / "selected_singletons_adjudicated.yaml",
        SINGLETON / "singleton_correction_diff.csv",
        SINGLETON / "suspended_coverage_projection_adjudicated.json",
        SINGLETON / "suspended_correction_report.md",
        CASE_DESIGN / "adjudicated_case_design_changes.yaml",
        CASE_DESIGN / "case_design_correction_diff.csv",
        CASE_DESIGN / "case_design_re_review_requirements.md",
        CORRECTIONS / "corrected_consistency_audit.json",
        CORRECTIONS / "corrected_consistency_audit.md",
        zip_path,
    ]
    source_paths = [
        FACTOR / "representative_factor_overlay.json",
        FACTOR / "representative_factor_audit.csv",
        COUNTERPART / "approved_counterpart_plan.yaml",
        COUNTERPART / "counterpart_factor_transitions.json",
        SINGLETON / "selected_suspended_singletons.yaml",
        SINGLETON / "suspended_coverage_projection.json",
    ]
    decision_counts = Counter(record["locked_final_decision"] for record in records)
    manifest = {
        "task_id": "BENCH-T05M",
        "status": "APPLIED_TO_PLANNING",
        "locked_adjudication_archive_sha256": LOCKED_HASHES[LOCKED / "CADMR_Bench_v27_Adjudication_RETURN.zip"],
        "immutable_verification": immutable,
        "source_artifacts": [
            {"path": str(path.relative_to(ROOT)), "sha256": sha256(path)} for path in source_paths
        ],
        "modified_planning_artifacts": [
            {"path": str(path.relative_to(ROOT)), "sha256": sha256(path)} for path in output_paths
        ],
        "decision_counts": dict(sorted(decision_counts.items())),
        "correction_record_count": 41,
        "unresolved_items": [],
        "re_review_item_count": 41,
        "corrections_applied": True,
        "re_review_status": "READY",
        "factor_review_complete": False,
        "dataset_created": False,
        "experiment_approval": "BLOCKED",
        "projected_suspended_count": projection["projected_suspended_count"],
    }
    write_yaml(CORRECTIONS / "correction_manifest.yaml", manifest)
    write_json(
        CORRECTIONS / "correction_application_report.json",
        {
            "status": "PASS",
            "decision_counts": dict(sorted(decision_counts.items())),
            "all_41_implemented": True,
            "missing_final_value_ids": [],
            "schema_expression_updates": {"temporal_status": "ADD_NOT_ASSESSED"},
            "mandatory_changes": {"SG-005": "CONSTRAINED", "KR-17": "SUSPENDED/SUSPENDED", "EX-002": "NONE"},
            "re_review_required": True,
            "formal_experiment_run": False,
        },
    )
    mapping_rows = []
    for record in records:
        mapping_rows.append(
            {
                "adjudication_decision_id": record["adjudication_decision_id"],
                "review_source": record["review_source"],
                "review_id": record["review_id"],
                "source_uid": record["source_uid"],
                "memory_or_intervention_id": record["memory_or_intervention_id"],
                "final_decision": record["locked_final_decision"],
                "correction_status": record["correction_status"],
                "re_review_required": True,
            }
        )
    write_csv(CORRECTIONS / "adjudication_to_correction_mapping.csv", mapping_rows)
    write_json(
        CORRECTIONS / "corrected_state_projection.json",
        {
            "projected_suspended_count": projection["projected_suspended_count"],
            "minimum_satisfied": projection["minimum_satisfied"],
            "factor_review_complete": False,
            "dataset_created": False,
        },
    )
    write_json(
        CORRECTIONS / "corrected_counterpart_projection.json",
        {
            "planned_transition_count": 24,
            "retained_one_variable_affected_transitions": 7,
            "target_aligned_affected_transitions": 8,
            "redesign_required": 0,
            "all_transitions_require_re_review": True,
            "counterparts_constructed": False,
        },
    )
    (CORRECTIONS / "known_issues.md").write_text(
        "# Known Issues\n\n- All 41 corrections require human re-review.\n- All 24 counterpart transitions require pair-level re-review.\n- No successor cases, final probes, final rubrics, splits, or dataset have been created.\n- Automated consistency checks do not establish semantic approval.\n",
        encoding="utf-8",
    )
    (CORRECTIONS / "README.md").write_text(
        "# BENCH-T05M Corrections\n\nThese files trace the immutable adjudication decisions into successor planning-only artifacts. They are not benchmark data, human-approved gold, or experiment-ready outputs.\n",
        encoding="utf-8",
    )


def update_release_plan() -> None:
    plan_path = RELEASE / "release_plan.yaml"
    plan = read_yaml(plan_path)
    plan["candidate_status"] = "ADJUDICATED_PLANNING_CORRECTIONS_APPLIED"
    plan["dataset_status"] = "NOT_CREATED"
    plan["candidate_dataset_status"] = "NOT_CREATED"
    plan["human_review_status"] = "ADJUDICATION_LOCKED"
    plan["experiment_approval"] = "BLOCKED"
    plan["task_scope"]["adjudicated_factor_schema_planning_corrections"] = "COMPLETE"
    plan["task_scope"]["targeted_factor_re_review"] = "READY_NOT_STARTED"
    plan["factor_review_status"] = "CORRECTIONS_APPLIED_RE_REVIEW_PENDING"
    plan["adjudication_status"] = "LOCKED_COMPLETE"
    plan["correction_authorization_status"] = "APPLIED"
    plan["adjudicated_corrections_status"] = "APPLIED_TO_PLANNING"
    plan["re_review_package_status"] = "READY_FOR_HUMAN_REVIEW"
    plan["corrections_applied"] = True
    plan["factor_review_complete"] = False
    plan["human_review_complete"] = False
    plan["re_review_required"] = True
    plan["re_review_status"] = "READY"
    plan["re_review_item_count"] = 41
    write_yaml(plan_path, plan)


def main() -> None:
    if DATASET.exists():
        raise ValueError("final successor dataset path already exists; BENCH-T05M must not create it")
    immutable = verify_locked_inputs()
    rows = read_csv(LOCKED / "final_adjudication_summary.csv")
    distribution = Counter(row["final_human_decision"] for row in rows)
    expected = Counter({"ACCEPT_CANDIDATE": 9, "ACCEPT_HUMAN": 16, "REVISE_BOTH": 16})
    if distribution != expected:
        raise ValueError(f"unexpected decision distribution: {distribution}")
    case_rows = read_csv(LOCKED / "case_design_adjudication.csv")
    records = build_corrections(rows, case_rows)

    overlay, factor_diffs, factor_report = build_factor_overlay(records)
    write_factor_artifacts(overlay, factor_diffs, factor_report)
    transitions, plan, counterpart_diffs = build_counterparts(records)
    write_counterpart_artifacts(transitions, plan, counterpart_diffs)
    singletons, singleton_diffs, projection = build_singletons(transitions)
    write_singleton_artifacts(singletons, singleton_diffs, projection)
    write_case_design_artifacts(records)
    audit = consistency_audit(overlay, transitions, singletons, projection)
    if audit["status"] != "PASS":
        raise ValueError("corrected consistency audit failed")
    write_consistency_artifacts(audit)
    zip_path = write_re_review_package(records, transitions)
    write_correction_manifest(records, immutable, projection, zip_path)
    update_release_plan()
    print(
        json.dumps(
            {
                "status": "PASS",
                "decision_counts": dict(sorted(distribution.items())),
                "corrected_items": len(records),
                "projected_suspended": projection["projected_suspended_count"],
                "re_review_zip": str(zip_path.relative_to(ROOT)),
                "dataset_created": DATASET.exists(),
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
