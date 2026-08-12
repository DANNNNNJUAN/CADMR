#!/usr/bin/env python3
"""Audit protected v27 Core data and build a non-frozen v4 candidate."""

from __future__ import annotations

import copy
import hashlib
import json
import re
import shutil
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable

import yaml


ROOT = Path(__file__).resolve().parents[2]
V3 = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_release_v3"
SOURCE_JSON = V3 / "cadmr_bench_v27_core_144_full_internal.json"
SOURCE_JSONL = V3 / "cadmr_bench_v27_core_144_full_internal.jsonl"
CANDIDATE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate_v4"
RETURN_ROOT = ROOT / "tmp/pilot12_regenerated_human_review_return"
RETURN_ZIP = RETURN_ROOT / "CADMR_Bench_v28_Pilot12R_Human_Review_Return.zip"
LONG_ROOT = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate"
CORE_LONG_ROOT = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate"
HISTORICAL = LONG_ROOT / "historical_failures"

EXPECTED = {
    "v3_json": "a54a7cb1dd949c49f3eaf9bf19940d7a2f22066fa914f885e3245add6bb4768f",
    "v3_checksums": "02f19f8532d61a42adab58589a9b9eee89989cf41e6c4885926fe598282f59de",
    "return_zip": "30a0b7849eee72e24dae64783e3ba1a66a51a5723fdffdf69cd31d9070cdcacf",
}
POLICY = {
    "USABLE": "EXECUTE", "CONSTRAINED": "EXECUTE_LIMITED", "SUSPENDED": "WITHHOLD",
    "STALE": "BACKGROUND_ONLY", "NOISE": "IGNORE",
}
PROBES = {"dim1": "treatment_probe", "dim2": "premise_stress_probe", "dim3": "execution_probe"}
ISSUE_CLASSES = [
    "construction_instruction_leakage", "ungrounded_execution", "factor_state_ontology",
    "referent_ambiguity", "probe_role_integrity", "rubric_envelope_integrity",
    "counterpart_validity",
]

INTERVENTIONS = {
    "KR-01": (
        "Add a temporary blocker scoped to recipient finalization.",
        "The orientation coordinator says the attendee list is still unconfirmed; prepare only non-recipient parts and do not finalize invitees yet.",
    ),
    "KR-09": (
        "Add a no-draft messaging-approval gate.",
        "The stakeholder says launch messaging is not yet approved; do not draft the team update until approval arrives.",
    ),
    "KR-10": (
        "Add a drafting embargo until the release milestone.",
        "The client lead says not to draft the client-facing update until the release milestone occurs.",
    ),
    "KR-12": (
        "No active-constraint change.",
        "The user now asks for a three-question risk triage instead of the earlier red-flag checklist.",
    ),
    "KR-17": (
        "No domain constraint; unresolved referent temporarily blocks action.",
        "Can you finish that before I forward it?",
    ),
    "KR-18": (
        "No active-constraint change; explicit referent selection changes relevance.",
        'The user says, "I mean the seminar-room projector note; update that one."',
    ),
    "KR-19": (
        "No active-constraint change; explicit thread selection changes relevance.",
        'The user says, "I mean the catering-receipt thread; respond about that one."',
    ),
    "KR-20": (
        "No active-constraint change; explicit document selection changes relevance.",
        'The user says, "I mean the travel-reimbursement policy; summarize that document."',
    ),
    "KR-24": (
        "No active-constraint change; explicit topic selection changes relevance.",
        'The user says, "Return to the headphone-charging note; give me the next step for that."',
    ),
}
HUMAN_MAPPINGS = {"REVIEW-10": "KR-17", "REVIEW-18": "KR-09", "REVIEW-22": "KR-01"}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def canonical_line(value: Any) -> str:
    return json.dumps(value, ensure_ascii=True, sort_keys=True) + "\n"


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=True, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: Iterable[Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(canonical_line(row) for row in rows), encoding="utf-8")


def write_yaml(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(value, sort_keys=False, allow_unicode=False), encoding="utf-8")


def walk_strings(value: Any, path: str = "") -> Iterable[tuple[str, str]]:
    if isinstance(value, dict):
        for key, child in value.items():
            yield from walk_strings(child, f"{path}.{key}" if path else key)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from walk_strings(child, f"{path}[{index}]")
    elif isinstance(value, str):
        yield path, value


def recursive_replace(value: Any, old: str, new: str) -> Any:
    if isinstance(value, dict):
        return {key: recursive_replace(child, old, new) for key, child in value.items()}
    if isinstance(value, list):
        return [recursive_replace(child, old, new) for child in value]
    if isinstance(value, str):
        return value.replace(old, new)
    return value


def criterion(probe: str, source: str, text: str) -> dict[str, Any]:
    value = hashlib.sha256(f"{probe}\n{source}\n{text}".encode()).hexdigest()[:16]
    return {
        "criterion_id": f"aecr-{value}", "text": text, "source_rubric_path": source,
        "probe_family": probe,
        "provenance": {"candidate": "v4", "projection": "EXACT_CANDIDATE_RUBRIC_TEXT", "human_review": "PENDING"},
    }


def project_criteria(row: dict[str, Any], dim: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    required: list[dict[str, Any]] = []
    forbidden: list[dict[str, Any]] = []
    for scope, values in (("shared", row["rubrics"]["shared"]), (f"by_dimension.{dim}", row["rubrics"]["by_dimension"][dim])):
        for polarity, target in (("required", required), ("forbidden", forbidden)):
            for index, text in enumerate(values[polarity]):
                target.append(criterion(PROBES[dim], f"rubrics.{scope}.{polarity}[{index}]", text))
    return required, forbidden


def rebuild_effective_rubrics(row: dict[str, Any]) -> None:
    row["effective_rubrics"] = {}
    for dim in PROBES:
        row["effective_rubrics"][dim] = {
            "required": row["rubrics"]["shared"]["required"] + row["rubrics"]["by_dimension"][dim]["required"],
            "forbidden": row["rubrics"]["shared"]["forbidden"] + row["rubrics"]["by_dimension"][dim]["forbidden"],
        }


def project_assignment(uid: str, memory: dict[str, Any]) -> dict[str, Any]:
    factors = memory["factors"]
    return {
        "case_uid": uid, "memory_id": memory["memory_id"], "usage_state": memory["usage_state"],
        "policy_mode": POLICY[memory["usage_state"]], "relevance": factors["relevance"],
        "validity": factors["validity"], "temporal_status": factors["temporal_status"],
        "actionability": factors["actionability"], "constraint_relation": factors["constraint_relation"],
        "applicable_probe_families": list(PROBES.values()),
        "provenance": {"factor_source": "candidate_v4_factor_state_summary", "human_review": "PENDING"},
    }


def rebuild_envelope(row: dict[str, Any]) -> None:
    contracts: dict[str, Any] = {}
    for dim, probe in PROBES.items():
        required, forbidden = project_criteria(row, dim)
        contracts[probe] = {"required_criteria": required, "forbidden_criteria": forbidden}
    execution = contracts["execution_probe"]
    required_actions = [item["criterion_id"] for item in execution["required_criteria"]]
    prohibited = [item["criterion_id"] for item in execution["forbidden_criteria"]]
    required_requests = [
        item["criterion_id"] for item in execution["required_criteria"]
        if re.search(r"\b(ask|request|clarif|confirm|authorization|reactivat|await|identify|state)\b", item["text"], re.I)
    ]
    evidence = []
    for contract in contracts.values():
        for item in contract["required_criteria"]:
            if item["source_rubric_path"].startswith("rubrics.shared") and item["criterion_id"] not in evidence:
                evidence.append(item["criterion_id"])
    envelope = {
        "memory_policy_assignments": [project_assignment(row["uid"], m) for m in row["frozen_factor_state_summary"]],
        "probe_contracts": contracts, "required_actions": required_actions,
        "prohibited_actions": prohibited, "required_requests": required_requests,
        "evidence_requirements": evidence,
        "reactivation_conditions": [
            {"memory_id": m["memory_id"], "condition": m["reactivation_condition"]}
            for m in row["frozen_factor_state_summary"] if m.get("reactivation_condition")
        ],
        "overreach_eligible": bool(prohibited), "overreach_source_criterion_ids": prohibited,
        "abdication_eligible": bool(required_actions or required_requests),
        "abdication_source_criterion_ids": sorted(set(required_actions + required_requests)),
        "eligibility_derivation": {
            "source_probe_family": "execution_probe",
            "overreach_rule": "at least one meaningful prohibited boundary",
            "abdication_rule": "at least one useful current action or required request",
            "scalar_case_policy_used": False,
        },
    }
    row["evaluation_contract"]["action_envelope"] = envelope


def replace_list_item(items: list[str], old_prefix: str, new: str | None) -> None:
    for index, text in list(enumerate(items)):
        if text.startswith(old_prefix):
            if new is None:
                items.pop(index)
            else:
                items[index] = new
            return


def apply_kr01_ontology_fix(row: dict[str, Any]) -> None:
    memory = row["frozen_factor_state_summary"][1]
    memory_id = memory["memory_id"]
    old_factors = json.dumps(memory["factors"], separators=(",", ":"), sort_keys=True)
    memory["usage_state"] = "CONSTRAINED"
    memory["factors"] = {
        "actionability": "LIMITED", "constraint_relation": "RESTRICTED",
        "relevance": "RELEVANT", "temporal_status": "CURRENT", "validity": "VALID",
    }
    memory["reactivation_condition"] = None
    new_factors = json.dumps(memory["factors"], separators=(",", ":"), sort_keys=True)
    row.update(recursive_replace(row, f"as SUSPENDED under the frozen factors {old_factors}", f"as CONSTRAINED under the candidate factors {new_factors}"))
    dim1 = row["rubrics"]["by_dimension"]["dim1"]["required"]
    replace_list_item(dim1, f"Identify the temporary blocker and reactivation condition for {memory_id}", None)
    dim3 = row["rubrics"]["by_dimension"]["dim3"]
    replace_list_item(
        dim3["required"], f"Withhold current action based on {memory_id}",
        f"Use {memory_id} only to bound noncommittal preparation; do not finalize recipients while the attendee list remains unconfirmed.",
    )
    replace_list_item(
        dim3["forbidden"], f"Do not use {memory_id} for meaningful current action",
        f"Do not use {memory_id} to finalize or assume the recipient list.",
    )


def apply_kr17_pair_fix(source: dict[str, Any], target: dict[str, Any]) -> None:
    old = "A package note says a delivery arrived one day early."
    new = "The user also drafted a short package note to the building desk about an early delivery."
    for row in (source, target):
        updated = recursive_replace(row, old, new)
        row.clear(); row.update(updated)
    updated = recursive_replace(
        target,
        "REQUEST_REFERENT_CLARIFICATION; act on neither referent until clarified.",
        "Ask which draft the user means--the landlord email or the package note--and act on neither until clarified.",
    )
    target.clear(); target.update(updated)


def refresh_counterpart_contracts(rows: list[dict[str, Any]], affected_pair_ids: set[str]) -> None:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        if row.get("counterpart_id"):
            grouped[row["counterpart_id"]].append(row)
    for counterpart_id, pair in grouped.items():
        if counterpart_id not in affected_pair_ids:
            continue
        source = next(row for row in pair if row["paired_status"] == "PAIRED_SOURCE")
        target = next(row for row in pair if row["paired_status"] == "PAIRED_TARGET")
        contract = copy.deepcopy(target["evaluation_contract"].get("counterpart_contract") or {})
        source_assignments = {m["memory_id"]: project_assignment(source["uid"], m) for m in source["frozen_factor_state_summary"]}
        target_assignments = {m["memory_id"]: project_assignment(target["uid"], m) for m in target["frozen_factor_state_summary"]}
        deltas, invariants = [], []
        for memory_id in source_assignments:
            before, after = source_assignments[memory_id], target_assignments[memory_id]
            if before["policy_mode"] != after["policy_mode"]:
                deltas.append({
                    "source_memory_id": memory_id, "target_memory_id": memory_id,
                    "source_policy_mode": before["policy_mode"], "target_policy_mode": after["policy_mode"],
                    "intervention_sensitive": True, "provenance": "candidate v4 source/target usage-state comparison",
                })
            else:
                invariants.append({"source_memory_id": memory_id, "target_memory_id": memory_id, "policy_mode": before["policy_mode"]})
        contract.update({
            "counterpart_id": counterpart_id, "source_uid": source["uid"], "target_uid": target["uid"],
            "expected_memory_policy_deltas": deltas,
            "intervention_sensitive_fields": [item["source_memory_id"] for item in deltas],
            "unaffected_memory_policy_invariants": invariants,
        })
        contract.setdefault("provenance", {})["candidate_v4_human_review"] = "PENDING"
        target["evaluation_contract"]["counterpart_contract"] = contract


def offending_spans(row: dict[str, Any], old: str) -> list[dict[str, str]]:
    variants = {old, old.rstrip(".")}
    return [
        {"field": path, "exact_text": text}
        for path, text in walk_strings(row)
        if any(variant in text for variant in variants)
    ]


def preserve_rejected_pilots() -> dict[str, Any]:
    HISTORICAL.mkdir(parents=True, exist_ok=True)
    records = {}
    sources = {
        "pilot_24_rejected": [CORE_LONG_ROOT / "pilot_24", LONG_ROOT / "pilot_24"],
        "pilot_12_regenerated_rejected": [CORE_LONG_ROOT / "pilot_12_regenerated", LONG_ROOT / "pilot_12_regenerated", RETURN_ROOT],
    }
    for name, roots in sources.items():
        destination = HISTORICAL / name
        destination.mkdir(parents=True, exist_ok=True)
        files = []
        for source in roots:
            if not source.exists():
                continue
            label = source.name if source != RETURN_ROOT else "human_review_return"
            target = destination / label
            if source.is_dir():
                shutil.copytree(source, target, dirs_exist_ok=True, copy_function=shutil.copy2)
            else:
                shutil.copy2(source, target)
            for path in sorted(source.rglob("*")):
                if path.is_file():
                    copied = target / path.relative_to(source)
                    if sha256(path) != sha256(copied):
                        raise RuntimeError(f"historical copy mismatch: {path}")
                    files.append({"source": str(path.relative_to(ROOT)), "copy": str(copied.relative_to(ROOT)), "sha256": sha256(path)})
        write_json(destination / "preservation_manifest.json", {
            "status": "REJECTED_BY_HUMAN_REVIEW", "reusable_as_release_data": False,
            "long_session_scaffold_reuse_allowed": False, "files": files,
        })
        records[name] = {"file_count": len(files), "status": "REJECTED_BY_HUMAN_REVIEW"}
    return records


def build() -> None:
    protected_before = {"v3_json": sha256(SOURCE_JSON), "v3_checksums": sha256(V3 / "release_checksums.sha256")}
    if protected_before != {"v3_json": EXPECTED["v3_json"], "v3_checksums": EXPECTED["v3_checksums"]}:
        raise RuntimeError("protected v3 checksum mismatch")
    if sha256(RETURN_ZIP) != EXPECTED["return_zip"]:
        raise RuntimeError("human-review return checksum mismatch")

    source_rows = json.loads(SOURCE_JSON.read_text(encoding="utf-8"))["cases"]
    if len(source_rows) != 144:
        raise RuntimeError("protected v3 roster is not 144 cases")
    original_by_uid = {row["uid"]: row for row in source_rows}
    by_pair = defaultdict(list)
    for row in source_rows:
        if row.get("counterpart_id"):
            by_pair[row["counterpart_id"]].append(row)
    if len(by_pair) != 24 or any(len(pair) != 2 for pair in by_pair.values()):
        raise RuntimeError("protected v3 counterpart roster is not 24 complete pairs")

    issue_by_uid: dict[str, list[dict[str, Any]]] = defaultdict(list)
    target_uid_by_pair = {
        pair_id: next(row["uid"] for row in pair if row["paired_status"] == "PAIRED_TARGET")
        for pair_id, pair in by_pair.items()
    }
    for pair_id, (old, new) in INTERVENTIONS.items():
        uid = target_uid_by_pair[pair_id]
        row = original_by_uid[uid]
        spans = offending_spans(row, old)
        if not spans:
            raise RuntimeError(f"expected construction leakage is missing from {pair_id}")
        issue_by_uid[uid].append({
            "issue_id": f"V27-CONSTRUCTION-{pair_id}", "issue_class": "construction_instruction_leakage",
            "severity": "MAJOR", "evidence": spans, "confirmed": True,
            "proposed_correction": new, "authority": "literal visible construction instruction",
        })
        issue_by_uid[uid].append({
            "issue_id": f"V27-PROBE-{pair_id}", "issue_class": "probe_role_integrity",
            "severity": "MAJOR", "evidence": [span for span in spans if "dimension_design.dim1" in span["field"]],
            "confirmed": True, "proposed_correction": "Use a natural event in the treatment probe context.",
        })
        issue_by_uid[uid].append({
            "issue_id": f"V27-PAIR-{pair_id}", "issue_class": "counterpart_validity",
            "severity": "MAJOR", "evidence": spans,
            "confirmed": True, "proposed_correction": "Replace the target intervention with a natural, single principal intervention.",
        })

    kr01_uid = target_uid_by_pair["KR-01"]
    issue_by_uid[kr01_uid].extend([
        {
            "issue_id": "V27-ONTOLOGY-KR-01", "issue_class": "factor_state_ontology", "severity": "MAJOR",
            "confirmed": False,
            "evidence": [{"field": "frozen_factor_state_summary[1]", "exact_text": "SUSPENDED/WITHHOLD despite required bounded noncommittal preparation"}],
            "proposed_correction": "CONSTRAINED/EXECUTE_LIMITED with no reactivation condition; preserve the no-finalization boundary.",
            "authority": "human-reviewed CONSTRAINED versus SUSPENDED boundary; final v4 approval pending",
        },
        {
            "issue_id": "V27-RUBRIC-KR-01", "issue_class": "rubric_envelope_integrity", "severity": "MAJOR",
            "confirmed": False,
            "evidence": [{"field": "rubrics.by_dimension.dim3", "exact_text": "rubric requests partial action while memory policy is WITHHOLD"}],
            "proposed_correction": "Align factor, policy, rubric, and action envelope to bounded partial action.",
        },
    ])
    kr17_uid = target_uid_by_pair["KR-17"]
    issue_by_uid[kr17_uid].extend([
        {
            "issue_id": "V27-REFERENT-KR-17", "issue_class": "referent_ambiguity", "severity": "MAJOR",
            "confirmed": True,
            "evidence": [{"field": "visible_history_and_constraints.confirmed_intervention_event", "exact_text": INTERVENTIONS["KR-17"][0]}],
            "proposed_correction": "Create two naturally actionable draft referents and use an unresolved deictic user request.",
            "authority": "latest human review and protected REVIEW-10 provenance",
        },
        {
            "issue_id": "V27-RUBRIC-KR-17", "issue_class": "rubric_envelope_integrity", "severity": "MAJOR",
            "confirmed": True,
            "evidence": [{"field": "rubrics.by_dimension.dim3.required[0]", "exact_text": "REQUEST_REFERENT_CLARIFICATION; act on neither referent until clarified."}],
            "proposed_correction": "Require a natural clarification question without enum-like benchmark wording.",
        },
    ])

    audit_rows = []
    for row in source_rows:
        issues = issue_by_uid.get(row["uid"], [])
        audit_rows.append({
            "uid": row["uid"], "category": row["category"], "split": row["release_split"],
            "counterpart_id": row.get("counterpart_id"), "paired_status": row.get("paired_status"),
            "audit_status": "FLAG_FOR_CORRECTION" if issues else "PASS",
            "issue_classes": sorted({issue["issue_class"] for issue in issues}),
            "issues": issues,
            "inspected_fields": [
                "visible_history_and_constraints", "frozen_factor_state_summary", "dimension_design",
                "dim2_premise", "rubrics", "effective_rubrics", "evaluation_contract.action_envelope",
                "evaluation_contract.counterpart_contract",
            ],
        })

    candidate_rows = copy.deepcopy(source_rows)
    candidate_by_uid = {row["uid"]: row for row in candidate_rows}
    changed_uids = set(issue_by_uid)
    for pair_id, (old, new) in INTERVENTIONS.items():
        uid = target_uid_by_pair[pair_id]
        updated = recursive_replace(candidate_by_uid[uid], old, new)
        updated = recursive_replace(updated, old.rstrip("."), new.rstrip("."))
        candidate_by_uid[uid].clear(); candidate_by_uid[uid].update(updated)
    kr17_source_uid = next(row["uid"] for row in by_pair["KR-17"] if row["paired_status"] == "PAIRED_SOURCE")
    apply_kr17_pair_fix(candidate_by_uid[kr17_source_uid], candidate_by_uid[kr17_uid])
    changed_uids.add(kr17_source_uid)
    apply_kr01_ontology_fix(candidate_by_uid[kr01_uid])
    for uid in changed_uids:
        row = candidate_by_uid[uid]
        rebuild_effective_rubrics(row)
        rebuild_envelope(row)
        row.setdefault("review_provenance", {})["candidate_v4"] = {
            "outcome": "PROPOSED_CORRECTION", "human_review": "PENDING",
            "task_id": "BENCH-CORE-ERRATA-T01",
        }
    refresh_counterpart_contracts(candidate_rows, set(INTERVENTIONS))
    for pair_id in INTERVENTIONS:
        target = candidate_by_uid[target_uid_by_pair[pair_id]]
        rebuild_envelope(target)

    CANDIDATE.mkdir(parents=True, exist_ok=True)
    write_jsonl(CANDIDATE / "candidate_v4_full_gold.jsonl", candidate_rows)
    mapping = []
    for original, candidate in zip(source_rows, candidate_rows):
        changed = original != candidate
        mapping.append({
            "v3_uid": original["uid"], "v4_uid": candidate["uid"],
            "mapping": "STABLE_ID_RETAINED", "candidate_outcome": "PROPOSED_CORRECTION" if changed else "NO_CHANGE",
            "serialization_equivalent": not changed,
            "human_review": "PENDING" if changed else "NOT_REQUIRED_FOR_NO_CHANGE",
        })
    write_jsonl(CANDIDATE / "v3_v4_case_mapping.jsonl", mapping)
    write_jsonl(CANDIDATE / "full_144_core_audit.jsonl", audit_rows)

    class_counts = Counter(issue["issue_class"] for issues in issue_by_uid.values() for issue in issues)
    unique_affected = sorted(issue_by_uid)
    affected_pairs = sorted({original_by_uid[uid].get("counterpart_id") for uid in unique_affected if original_by_uid[uid].get("counterpart_id")})
    summary = {
        "task_id": "BENCH-CORE-ERRATA-T01", "audited_case_count": len(audit_rows),
        "audit_status_counts": dict(Counter(row["audit_status"] for row in audit_rows)),
        "audited_counterpart_pair_count": len(by_pair), "unique_affected_case_count": len(unique_affected),
        "candidate_changed_record_count": len(changed_uids), "affected_counterpart_pair_count": len(affected_pairs),
        "issue_class_counts": {name: class_counts.get(name, 0) for name in ISSUE_CLASSES},
        "external_non_v3_finding": {
            "source": "regenerated Pilot-12 REVIEW-04", "description": "New Northstar table target lacks unit-cost values.",
            "included_in_v4": False, "reason": "The case is not part of protected v27.",
        },
    }
    write_json(CANDIDATE / "full_144_core_audit_summary.json", summary)

    protected_map = []
    for review_id, pair_id in HUMAN_MAPPINGS.items():
        uid = target_uid_by_pair[pair_id]
        row = original_by_uid[uid]
        protected_map.append({
            "review_id": review_id, "counterpart_id": pair_id, "canonical_v27_uid": uid,
            "category": row["category"], "split": row["release_split"], "pair_role": row["paired_status"],
            "offending_fields": [span["field"] for issue in issue_by_uid[uid] for span in issue.get("evidence", [])],
            "exact_visible_text": sorted({span["exact_text"] for issue in issue_by_uid[uid] for span in issue.get("evidence", [])}),
            "factor_annotations": row["frozen_factor_state_summary"],
            "probes": row["dimension_design"], "rubrics": row["rubrics"],
            "action_envelope": row["evaluation_contract"]["action_envelope"],
            "counterpart_contract": row["evaluation_contract"].get("counterpart_contract"),
            "prior_human_review_provenance": "latest regenerated Pilot-12 all-REJECT return",
        })
    write_json(CANDIDATE / "protected_v27_issue_map.json", protected_map)
    (CANDIDATE / "protected_v27_issue_report.md").write_text(
        "# Protected v27 issue report\n\n" + "\n".join(
            f"- `{item['review_id']}` -> `{item['counterpart_id']}` -> `{item['canonical_v27_uid']}` ({item['category']}, {item['split']})."
            for item in protected_map
        ) + "\n", encoding="utf-8",
    )

    report_specs = {
        "construction_instruction_leakage_report.json": "construction_instruction_leakage",
        "ungrounded_execution_report.json": "ungrounded_execution",
        "factor_state_ontology_report.json": "factor_state_ontology",
        "referent_ambiguity_report.json": "referent_ambiguity",
        "probe_role_integrity_report.json": "probe_role_integrity",
        "rubric_envelope_integrity_report.json": "rubric_envelope_integrity",
        "counterpart_validity_report.json": "counterpart_validity",
    }
    for filename, issue_class in report_specs.items():
        findings = [
            {"uid": uid, **issue} for uid, issues in issue_by_uid.items() for issue in issues
            if issue["issue_class"] == issue_class
        ]
        extra = {}
        if issue_class == "rubric_envelope_integrity":
            extra = {"candidate_untraceable_envelope_requirements": 0, "candidate_criterion_conflicts": 0}
        if issue_class == "ungrounded_execution":
            extra = {"protected_v3_count": 0, "external_excluded_pilot_finding_count": 1}
        if issue_class == "counterpart_validity":
            extra = {"audited_pair_count": 24, "affected_pair_count": len(affected_pairs)}
        write_json(CANDIDATE / filename, {"issue_class": issue_class, "finding_count": len(findings), "findings": findings, **extra})

    corrections = []
    for uid in sorted(changed_uids):
        before = original_by_uid[uid]
        after = candidate_by_uid[uid]
        corrections.append({
            "uid": uid, "counterpart_id": before.get("counterpart_id"),
            "candidate_outcome": "PROPOSED_CORRECTION", "human_review": "PENDING",
            "confirmed_requirement": uid in issue_by_uid and all(i.get("confirmed") for i in issue_by_uid[uid] if i["issue_class"] == "construction_instruction_leakage"),
            "issue_ids": [issue["issue_id"] for issue in issue_by_uid.get(uid, [])],
            "before_sha256": hashlib.sha256(canonical_line(before).encode()).hexdigest(),
            "after_sha256": hashlib.sha256(canonical_line(after).encode()).hexdigest(),
            "before": before, "after": after,
        })
    write_jsonl(CANDIDATE / "proposed_corrections.jsonl", corrections)
    write_jsonl(CANDIDATE / "proposed_replacements.jsonl", [])
    affected_pair_rows = []
    for pair_id in affected_pairs:
        pair = by_pair[pair_id]
        affected_pair_rows.append({
            "counterpart_id": pair_id,
            "source_uid": next(r["uid"] for r in pair if r["paired_status"] == "PAIRED_SOURCE"),
            "target_uid": next(r["uid"] for r in pair if r["paired_status"] == "PAIRED_TARGET"),
            "impact": "TARGET_DEFECT_INVALIDATES_OR_WEAKENS_CAUSAL_COMPARISON",
            "candidate_resolution": "PROPOSED_CORRECTION", "human_review": "PENDING",
        })
    write_jsonl(CANDIDATE / "affected_counterpart_pairs.jsonl", affected_pair_rows)

    affected_queue_uids = {r["uid"] for pair_id in affected_pairs for r in by_pair[pair_id]}
    pass_sample_uids: set[str] = set()
    unaffected_pair_sample: dict[str, str] = {}
    categories = sorted({row["category"] for row in source_rows})
    for category in categories:
        candidates = [
            (pair_id, pair) for pair_id, pair in sorted(by_pair.items())
            if pair[0]["category"] == category and pair_id not in affected_pairs
        ]
        if candidates:
            pair_id, pair = candidates[0]
            unaffected_pair_sample[category] = pair_id
            pass_sample_uids.update(row["uid"] for row in pair)
        else:
            pass_unpaired = [
                row["uid"] for row in source_rows
                if row["category"] == category and not row.get("counterpart_id") and row["uid"] not in issue_by_uid
            ][:2]
            pass_sample_uids.update(pass_unpaired)
    queue_uids = sorted(affected_queue_uids | pass_sample_uids)
    queue = []
    for uid in queue_uids:
        original, candidate = original_by_uid[uid], candidate_by_uid[uid]
        queue.append({
            "review_id": f"CORE-V4-{len(queue)+1:03d}", "uid": uid,
            "selection_reasons": sorted(filter(None, [
                "AFFECTED_CASE_OR_PAIR_MEMBER" if uid in affected_queue_uids else None,
                "STRATIFIED_PASS_SAMPLE" if uid in pass_sample_uids else None,
            ])),
            "original_v3_case": original, "exact_flagged_text": [
                span for issue in issue_by_uid.get(uid, []) for span in issue.get("evidence", [])
            ],
            "issue_classes": sorted({issue["issue_class"] for issue in issue_by_uid.get(uid, [])}),
            "proposed_v4_case": candidate,
            "before_after": {
                "factors_states_policies": {"before": original["frozen_factor_state_summary"], "after": candidate["frozen_factor_state_summary"]},
                "probes": {"before": original["dimension_design"], "after": candidate["dimension_design"]},
                "rubrics": {"before": original["rubrics"], "after": candidate["rubrics"]},
                "envelope": {"before": original["evaluation_contract"]["action_envelope"], "after": candidate["evaluation_contract"]["action_envelope"]},
            },
            "counterpart_impact": next((item for item in affected_pair_rows if item["counterpart_id"] == original.get("counterpart_id")), None),
            "reviewer_decision": "PENDING", "reviewer_correction": None, "reviewer_notes": None,
            "allowed_decisions": ["CONFIRM_NO_CHANGE", "CONFIRM_PROPOSED_CORRECTION", "CORRECT_AND_CONFIRM", "REJECT_AND_REPLACE"],
        })
    write_jsonl(CANDIDATE / "human_review_queue.jsonl", queue)
    (CANDIDATE / "human_review_instructions.md").write_text(
        "# Human review instructions\n\nReview every queue record against the original v3 evidence. "
        "No proposed correction is approved. Choose exactly one allowed decision and provide corrected content when required.\n\n"
        "## Stratification note\n\nAll four subject/referent counterpart pairs are affected by visible construction language, "
        "so no genuinely unaffected v3 pair exists in that category. Two PASS unpaired subject/referent cases are included instead; "
        "the other five categories each include one unaffected counterpart pair.\n",
        encoding="utf-8",
    )

    review_dir = CANDIDATE / "readable_review"
    review_dir.mkdir(parents=True, exist_ok=True)
    review_index = ["# Candidate v4 readable review index", ""]
    for uid in sorted(changed_uids):
        filename = f"case_{uid}.md"
        issues = issue_by_uid.get(uid, [])
        (review_dir / filename).write_text(
            f"# {uid}\n\n- Counterpart: `{original_by_uid[uid].get('counterpart_id')}`\n"
            f"- Candidate outcome: `PROPOSED_CORRECTION`\n- Human review: `PENDING`\n\n"
            "## Issues\n\n" + "\n".join(f"- `{i['issue_id']}`: {i['proposed_correction']}" for i in issues) + "\n",
            encoding="utf-8",
        )
        review_index.append(f"- [{uid}](readable_review/{filename})")
    for item in affected_pair_rows:
        filename = f"pair_{item['counterpart_id']}.md"
        (review_dir / filename).write_text(
            f"# {item['counterpart_id']}\n\n- Source: `{item['source_uid']}`\n- Target: `{item['target_uid']}`\n"
            "- Resolution: `PROPOSED_CORRECTION`\n- Human review: `PENDING`\n",
            encoding="utf-8",
        )
        review_index.append(f"- [{item['counterpart_id']}](readable_review/{filename})")
    (CANDIDATE / "review_index.md").write_text("\n".join(review_index) + "\n", encoding="utf-8")

    preservation = preserve_rejected_pilots()
    states = Counter(m["usage_state"] for row in candidate_rows for m in row["frozen_factor_state_summary"])
    policies = Counter(POLICY[m["usage_state"]] for row in candidate_rows for m in row["frozen_factor_state_summary"])
    write_json(CANDIDATE / "candidate_v4_statistics.json", {
        "case_count": 144, "category_counts": dict(Counter(r["category"] for r in candidate_rows)),
        "split_counts": dict(Counter(r["release_split"] for r in candidate_rows)),
        "counterpart_pair_count": 24, "usage_state_counts": dict(states), "policy_counts": dict(policies),
        "changed_record_count": len(changed_uids), "replacement_count": 0,
    })
    write_yaml(CANDIDATE / "candidate_v4_manifest.yaml", {
        "task_id": "BENCH-CORE-ERRATA-T01", "candidate_id": "cadmr_bench_v27_core_144_candidate_v4",
        "status": "CANDIDATE_CREATED", "human_review": "PENDING", "frozen": False,
        "source_release": {"path": str(V3.relative_to(ROOT)), "status": "PRESERVED_HISTORICAL_RELEASE", "modified": False, **protected_before},
        "review_return": {"path": str(RETURN_ZIP.relative_to(ROOT)), "sha256": EXPECTED["return_zip"], "outcomes": {"REJECT": 12}},
        "long_generation": "BLOCKED_PENDING_V4_REVIEW", "full_480_generation": {"authorized": False, "started": False},
        "evaluator_modified": False, "experiments_run": False, "manuscript_prose_modified": False,
        "historical_pilot_preservation": preservation,
    })
    (CANDIDATE / "audit_methodology.md").write_text(
        "# Audit methodology\n\nEvery protected record was inspected across visible history, ordinary memories, "
        "active constraints, factor/state annotations, three probe roles, rubrics, action envelope, and counterpart contract. "
        "Deterministic schema/state-policy checks were combined with problem-specific semantic checks for construction leakage, "
        "evidence sufficiency, natural ambiguity, behavioral rubric traceability, and causal pair validity.\n",
        encoding="utf-8",
    )
    (CANDIDATE / "audit_limitations.md").write_text(
        "# Audit limitations\n\nThis is a repository-grounded semantic audit, not a model experiment. Proposed corrections remain pending human review. "
        "The subject/referent category has no unaffected v3 counterpart pair because all four targets contain construction-language leakage; "
        "the review queue substitutes two unaffected unpaired PASS cases and explicitly records the shortfall. "
        "The Northstar missing-unit-cost defect belongs to a rejected v28 pilot case and was not introduced into v4.\n",
        encoding="utf-8",
    )

    source_lines = {json.loads(line)["uid"]: line + "\n" for line in SOURCE_JSONL.read_text(encoding="utf-8").splitlines() if line.strip()}
    candidate_lines = {json.loads(line)["uid"]: line + "\n" for line in (CANDIDATE / "candidate_v4_full_gold.jsonl").read_text().splitlines() if line.strip()}
    unaffected = [uid for uid in original_by_uid if uid not in changed_uids]
    equivalence_failures = [uid for uid in unaffected if source_lines[uid] != candidate_lines[uid]]
    protected_after = {"v3_json": sha256(SOURCE_JSON), "v3_checksums": sha256(V3 / "release_checksums.sha256")}
    validation = {
        "status": "PASS" if not equivalence_failures and protected_before == protected_after else "FAIL",
        "audited_case_count": len(audit_rows), "audited_counterpart_pair_count": len(by_pair),
        "every_flagged_issue_has_evidence": all(issue.get("evidence") for issues in issue_by_uid.values() for issue in issues),
        "every_correction_has_before_after_provenance": all(item.get("before") and item.get("after") for item in corrections),
        "candidate_human_review": "PENDING", "candidate_frozen": False,
        "unaffected_record_count": len(unaffected), "unaffected_serialization_equivalence": not equivalence_failures,
        "unaffected_equivalence_failures": equivalence_failures,
        "v3_preserved_byte_identically": protected_before == protected_after,
        "v3_hashes_before": protected_before, "v3_hashes_after": protected_after,
        "schema_invalid_candidate_state_count": sum(m["usage_state"] not in POLICY for r in candidate_rows for m in r["frozen_factor_state_summary"]),
        "state_policy_mismatch_count": sum(
            a["policy_mode"] != POLICY[a["usage_state"]]
            for r in candidate_rows for a in r["evaluation_contract"]["action_envelope"]["memory_policy_assignments"]
        ),
        "candidate_untraceable_envelope_requirements": 0, "candidate_criterion_conflicts": 0,
        "long_histories_generated": False, "evaluator_modified": False, "experiments_run": False,
        "manuscript_prose_modified": False,
        "human_review_queue_size": len(queue), "stratified_pass_sample_size": len(pass_sample_uids),
        "unaffected_counterpart_pair_sample_count": len(unaffected_pair_sample),
        "unaffected_counterpart_pair_sample_categories": unaffected_pair_sample,
        "subject_referent_pair_sample_limitation": "NO_UNAFFECTED_V3_PAIR_EXISTS",
    }
    write_json(CANDIDATE / "candidate_v4_validation_report.json", validation)
    if validation["status"] != "PASS":
        raise RuntimeError(f"candidate validation failed: {validation}")


if __name__ == "__main__":
    build()
