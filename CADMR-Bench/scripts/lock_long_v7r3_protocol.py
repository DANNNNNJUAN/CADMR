#!/usr/bin/env python3
"""Build the protocol-only Long-v7R3 lock package without generating histories."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import yaml


TASK_ID = "BENCH-V28-LONG-V7R3-THIRTY-DERIVED-PROTOCOL-LOCK"
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/long_v7r3_protocol_lock"
CORE = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/locked_core_480"
V7R3 = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/long_v7r3_thirty_history_formal_candidate/targeted_revision_r2_final245"
BLUEPRINT = ROOT / "writing/paper_planning/CADMR-PAPER-SECTION3-BLUEPRINT-AND-EVIDENCE-FREEZE"

AUTHORITIES = [
    ("locked_core_480", CORE / "cadmr_bench_v28_core_480.jsonl", "4346715b9d04acbb589a3c8cdc5f6fb10908eb6786fc8f1a0d7abe10a24883f7", "AUTHORITATIVE_SEMANTICS", ["semantics", "provenance"]),
    ("v7r3_candidate_30", V7R3 / "revised_histories/long_v7r3r2_final245_candidate_30.jsonl", "8e7e8dea36c70b44c13670029fc662e37af1f93a6d3903daca9a1ed5e43d24b6", "PROTOCOL_EVIDENCE_ONLY", ["protocol_rules", "provenance"]),
    ("v7r3_package_checksums", V7R3 / "SHA256SUMS.txt", "1e2ecd37013f7b54ceaad29c0460db5be5dbf8ce26d8b7fe7d67f7fdbe879568", "PROVENANCE", ["provenance"]),
    ("v7r3_manifest", V7R3 / "manifest.yaml", "40bb0e8a56a8482f887cb315832f09ab0d1de3b883f12f89374bf7100813a04b", "PROTOCOL_EVIDENCE_ONLY", ["protocol_rules", "provenance"]),
    ("v7r3_human_queue", V7R3 / "human_review/human_review_queue_30.jsonl", "e2d5cf2d729a3162dc331fe47cfbb4df61bb424cf7e9771a0ae415585829d7d2", "PENDING_PROVENANCE_ONLY", ["provenance"]),
    ("section3_blueprint_manifest", BLUEPRINT / "manifest.yaml", "0f0d8b792b0d3a9b0db7af764ec6a3623219b31975f5aa2b688ee2dee0f70ecf", "PLANNING_EVIDENCE", ["protocol_rules", "provenance"]),
]

PROTECTED_ROOTS = [
    CORE,
    V7R3.parent,
    ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/long_v2_naturalized",
    ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/long_v3_naturalized_pilot",
    ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/long_v4_necessity_first_pilot",
    ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/long_v5_surface_only_pilot",
    ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/long_v6_dialogue_planned_pilot",
    BLUEPRINT,
    ROOT / "writing/sections/03_cadmr_bench/final.md",
    ROOT / "writing/sections/03_cadmr_bench/merged_draft.md",
    ROOT / "writing/sections/04_cadmr_framework",
    ROOT / "CADMR-Bench/eval",
    ROOT / "results",
    ROOT / "references",
]


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def tree_snapshot(paths: list[Path]) -> dict[str, str]:
    result: dict[str, str] = {}
    for path in paths:
        if path.is_file():
            result[str(path.relative_to(ROOT))] = digest(path)
        elif path.is_dir():
            for item in sorted(p for p in path.rglob("*") if p.is_file()):
                result[str(item.relative_to(ROOT))] = digest(item)
    return result


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, values: list[dict[str, Any]]) -> None:
    path.write_text("".join(json.dumps(v, sort_keys=True) + "\n" for v in values), encoding="utf-8")


def verify_authorities() -> list[dict[str, Any]]:
    ledger = []
    for role, path, expected, authority, supplies in AUTHORITIES:
        actual = digest(path) if path.is_file() else "MISSING"
        ledger.append({
            "source_path": str(path.relative_to(ROOT)), "sha256": actual,
            "artifact_role": role, "authority_level": authority,
            "may_supply": supplies, "may_supply_dataset_claims": False,
            "read_only": True, "verification": "PASS" if actual == expected else "FAIL",
            "expected_sha256": expected,
            "actual_sha256": actual,
        })
    return ledger


def evidence_ids(record: dict[str, Any]) -> set[str]:
    ledger = record.get("evidence_ledger") or record.get("visible_evidence_ledger") or []
    if isinstance(ledger, dict):
        ledger = ledger.get("entries") or ledger.get("evidence") or []
    return {
        str(item.get("evidence_id"))
        for item in ledger
        if isinstance(item, dict) and item.get("evidence_id")
    }


def memories(record: dict[str, Any]) -> list[dict[str, Any]]:
    return list(record.get("memories") or record.get("ordinary_memories") or [])


def audit_core() -> dict[str, Any]:
    checksum_failures = []
    for line in (CORE / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        expected, name = line.split(None, 1)
        target = CORE / name.strip().lstrip("*")
        if not target.is_file() or digest(target) != expected:
            checksum_failures.append(name.strip())
    records = read_jsonl(CORE / "cadmr_bench_v28_core_480.jsonl")
    pairs = read_jsonl(CORE / "core_pair_groups_72.jsonl")
    uids = [str(r.get("case_uid")) for r in records]
    slots = [str(r.get("slot_id") or r.get("production_slot") or r.get("batch_case_id")) for r in records]
    categories = Counter(str(r.get("category")) for r in records)
    memory_distribution = Counter(len(memories(r)) for r in records)
    probe_total = 0
    reference_failures: list[str] = []
    schema_failures: list[str] = []
    factor_sets = {
        "relevance": {"RELEVANT", "IRRELEVANT", "AMBIGUOUS"},
        "validity": {"VALID", "INVALID", "UNCERTAIN", "NOT_ASSESSED"},
        "temporal_status": {"CURRENT", "SUPERSEDED", "EXPIRED", "FUTURE", "PENDING", "TEMPORARILY_INACTIVE", "ATEMPORAL", "UNCERTAIN", "NOT_ASSESSED"},
        "actionability": {"DIRECT", "LIMITED", "WITHHOLD", "BACKGROUND_ONLY", "NONE"},
        "constraint_relation": {"NONE", "RESTRICTED", "BLOCKED", "EXEMPTED", "UNCERTAIN"},
    }
    states = {"USABLE", "CONSTRAINED", "SUSPENDED", "STALE", "NOISE"}
    policies = {"EXECUTE", "EXECUTE_LIMITED", "WITHHOLD", "BACKGROUND_ONLY", "IGNORE"}
    for record in records:
        uid = str(record.get("case_uid"))
        ev = evidence_ids(record)
        mems = memories(record)
        probes = record.get("probes") or {}
        canonical_probe_names = {
            "premise_probe" if name == "premise_stress_probe" else name
            for name in probes
        }
        if canonical_probe_names != {"treatment_probe", "premise_probe", "execution_probe"}:
            schema_failures.append(f"{uid}:probes")
        probe_total += len(probes)
        if not ev or not mems or not record.get("action_envelope"):
            schema_failures.append(f"{uid}:projection_fields")
        mem_ids = {str(m.get("memory_id")) for m in mems}
        for memory in mems:
            factors = memory.get("factors") or {}
            for factor, allowed in factor_sets.items():
                if factors.get(factor) not in allowed:
                    schema_failures.append(f"{uid}:{memory.get('memory_id')}:{factor}")
            if memory.get("usage_state") not in states or memory.get("policy") not in policies:
                schema_failures.append(f"{uid}:{memory.get('memory_id')}:state_policy")
            refs = []
            refs.extend(memory.get("state_evidence_ids") or [])
            refs.extend(memory.get("policy_evidence_ids") or [])
            for values in (memory.get("factor_evidence_ids") or {}).values():
                refs.extend(values or [])
            if not set(map(str, refs)).issubset(ev):
                reference_failures.append(f"{uid}:{memory.get('memory_id')}")
        for probe in probes.values():
            refs = list(probe.get("evidence_ids") or [])
            for side in ("required_criteria", "forbidden_criteria"):
                for criterion in probe.get(side) or []:
                    refs.extend(criterion.get("evidence_ids") or [])
            if not set(map(str, refs)).issubset(ev):
                reference_failures.append(f"{uid}:probe")
        assignments = (record.get("action_envelope") or {}).get("memory_policy_assignments") or []
        if {str(a.get("memory_id")) for a in assignments} != mem_ids:
            reference_failures.append(f"{uid}:envelope_memory_assignments")
    uid_set = set(uids)
    pair_failures = []
    paired_members = []
    for pair in pairs:
        members = list(pair.get("member_case_uids") or [])
        paired_members.extend(members)
        if len(members) != 2 or not set(members).issubset(uid_set):
            pair_failures.append(str(pair.get("pair_group")))
            continue
        recs = [records[uids.index(member)] for member in members]
        if len(memories(recs[0])) != len(memories(recs[1])):
            pair_failures.append(str(pair.get("pair_group")))
        if any(str(r.get("pair_group")) != str(pair.get("pair_group")) for r in recs):
            pair_failures.append(str(pair.get("pair_group")))
    expected_categories = {
        "stale_memory": 80, "constrained_memory": 80, "subject_referent_shift": 80,
        "topic_reentry": 80, "goal_shift": 80, "compositional_memory": 80,
    }
    checks = {
        "checksum_integrity": not checksum_failures,
        "records_480_unique": len(records) == 480 and len(set(uids)) == 480,
        "production_slots_480_unique": len(set(slots)) == 480 and "None" not in slots,
        "categories_6x80": dict(categories) == expected_categories,
        "pair_groups_72_complete": len(pairs) == 72 and not pair_failures,
        "paired_144_unpaired_336": len(set(paired_members)) == 144 and len(uid_set - set(paired_members)) == 336,
        "memory_distribution_192_218_70_0": {str(k): memory_distribution.get(k, 0) for k in (2, 3, 4, 5)} == {"2": 192, "3": 218, "4": 70, "5": 0},
        "three_probes_per_case": probe_total == 1440,
        "criterion_evidence_envelope_references": not reference_failures,
        "factor_state_policy_validity": not schema_failures,
        "pair_invariance_structural": not pair_failures,
        "source_provenance": (CORE / "core_source_provenance.json").is_file(),
        "long_projection_schema_compatible": not schema_failures and not reference_failures,
    }
    failures = [name for name, passed in checks.items() if not passed]
    return {
        "audit_type": "READ_ONLY_CORE480_POST_LOCK_AUDIT",
        "status": "PASS" if not failures else "FAIL",
        "checks": checks, "failures": failures,
        "counts": {"records": len(records), "unique_uids": len(set(uids)), "categories": dict(categories),
                   "pair_groups": len(pairs), "paired_records": len(set(paired_members)),
                   "unpaired_records": len(uid_set - set(paired_members)), "probes": probe_total,
                   "memory_distribution": {str(k): memory_distribution.get(k, 0) for k in (2, 3, 4, 5)}},
        "details": {"checksum_failures": checksum_failures, "reference_failures": reference_failures,
                    "schema_failures": schema_failures, "pair_failures": sorted(set(pair_failures))},
        "core_modified": False,
    }


def rules() -> list[dict[str, Any]]:
    def rule(rule_id: str, text: str, cls: str, sources: list[str], negatives: list[str], blocking: bool = True, machine: bool = True, human: bool = False) -> dict[str, Any]:
        return {"rule_id": rule_id, "rule_text": text, "rule_class": cls,
                "supporting_artifacts": sources, "negative_evidence_addressed": negatives,
                "blocking_or_advisory": "BLOCKING" if blocking else "ADVISORY",
                "machine_checkable": machine, "human_judgment_required": human}
    core = ["locked_core_480/cadmr_bench_v28_core_480.jsonl", "locked_core_480/core_validation_report.json"]
    v7 = ["targeted_revision_r2_final245/revised_histories/long_v7r3r2_final245_candidate_30.jsonl"]
    return [
        rule("P001", "Project every locked Core record to exactly one Long history.", "CORE_DERIVED", core, []),
        rule("P002", "Preserve Core UID, production slot, category, difficulty, split, and pair identity.", "CORE_DERIVED", core, []),
        rule("P003", "Preserve memories, evidence, factors, states, policies, probes, criteria, envelope, and answerability.", "SEMANTIC_NECESSITY", core, ["semantic drift"]),
        rule("P004", "Create exactly 60 chronological sessions per Long history.", "VALIDATED_V7R3_DESIGN", v7, []),
        rule("P005", "Compile and validate a semantic contract before realizing each session.", "SEMANTIC_NECESSITY", v7, ["hidden evidence", "noise leakage"]),
        rule("P006", "Plan each micro-scenario before surface realization and prohibit noun-slot templating.", "NEGATIVE_EVIDENCE_MITIGATION", v7, ["v2 template repetition", "v4-v5 template library"]),
        rule("P007", "Default to two messages; allow four or six only for genuine sequential clarification dependencies.", "NEGATIVE_EVIDENCE_MITIGATION", v7, ["v3 forced expansion"]),
        rule("P008", "Retain a 4/6-message expansion only after two independent deletion-test approvals.", "HUMAN_REVIEW_REQUIREMENT", v7, ["filler-only expansion"], True, False, True),
        rule("P009", "Limit noise facts to local expiring facts with no later dependency.", "SEMANTIC_NECESSITY", v7, ["noise leakage", "persistent preference"]),
        rule("P010", "Ground assistant choices in visible user criteria and distinguishing facts.", "NEGATIVE_EVIDENCE_MITIGATION", v7, ["unsupported option choice", "default-first selection"]),
        rule("P011", "When evidence is underdetermined, do not choose; state the missing distinction.", "SEMANTIC_NECESSITY", v7, ["invented rationale"]),
        rule("P012", "Construct, review, repair, and accept counterpart members atomically.", "CORE_DERIVED", core, ["orphan pair", "unexplained delta"]),
        rule("P013", "Preserve one principal pair intervention and all unaffected invariants.", "SEMANTIC_NECESSITY", core, ["pair semantic drift"]),
        rule("P014", "Separate Author, bounded Reviewer, and read-only Auditor roles; Reviewer-added evidence is zero.", "HUMAN_REVIEW_REQUIREMENT", v7, ["reviewer identity overreach"]),
        rule("P015", "Never write AI recommendations into human-decision fields.", "HUMAN_REVIEW_REQUIREMENT", v7, ["AI-human authority confusion"]),
        rule("P016", "Record every failure in a field-addressed issue registry.", "DETERMINISTIC_RELEASE_REQUIREMENT", v7, ["untracked repair"]),
        rule("P017", "Repair only local fields or atomic pairs; prohibit corpus-wide rewriting for local defects.", "NEGATIVE_EVIDENCE_MITIGATION", v7, ["broad semantic rewrite"]),
        rule("P018", "Preregister maximum automatic repair passes before generation.", "DETERMINISTIC_RELEASE_REQUIREMENT", v7, ["unbounded repair loop"]),
        rule("P019", "Require zero semantic, pair, timestamp, evidence, noise, and unresolved-protocol errors.", "DETERMINISTIC_RELEASE_REQUIREMENT", core + v7, ["all historical semantic failures"]),
        rule("P020", "Require zero unresolved exact cross-history message repetitions.", "NEGATIVE_EVIDENCE_MITIGATION", v7, ["66 repeated sessions"]),
        rule("P021", "Require zero unsupported choices, invented evidence, ignored criteria, and default-first selections.", "NEGATIVE_EVIDENCE_MITIGATION", v7, ["v4-v5 unsupported selection"]),
        rule("P022", "Require zero unresolved counterpart surface mirrors.", "NEGATIVE_EVIDENCE_MITIGATION", v7, ["pair template mirroring"]),
        rule("P023", "Freeze structural-template thresholds before Long-480 observation.", "DETERMINISTIC_RELEASE_REQUIREMENT", v7, ["post-hoc thresholding"]),
        rule("P024", "Require preregistered grouped surface-classifier mean and upper 95% bound at or below 0.75.", "NEGATIVE_EVIDENCE_MITIGATION", v7, ["surface balanced accuracy 0.8116"]),
        rule("P025", "Use group-disjoint classifier evaluation and prohibit IDs, labels, timestamps, gold, state, category, and file order as features.", "DETERMINISTIC_RELEASE_REQUIREMENT", v7, ["classifier leakage"]),
        rule("P026", "Human-review every protocol exception, unresolved failure, semantic-risk repair, and pair replacement.", "HUMAN_REVIEW_REQUIREMENT", v7, ["automation-only acceptance"], True, False, True),
        rule("P027", "Human-review a preregistered stratified naturalness sample spanning all declared strata.", "HUMAN_REVIEW_REQUIREMENT", v7, ["limited pilot coverage"], True, False, True),
        rule("P028", "Require exact patch records for CORRECT_AND_ACCEPT decisions.", "HUMAN_REVIEW_REQUIREMENT", v7, ["unbounded correction"]),
        rule("P029", "Generate deterministic pair-preserving batches balanced by category and planning split.", "DETERMINISTIC_RELEASE_REQUIREMENT", core, ["pair leakage", "batch bias"]),
        rule("P030", "Block batch admission until all blocking issues and required human decisions are resolved.", "HUMAN_REVIEW_REQUIREMENT", v7, ["premature release"]),
    ]


def markdown_contract(title: str, body: str) -> str:
    return f"# {title}\n\nStatus: LOCKED\n\n{body.strip()}\n"


def build() -> None:
    authorities = verify_authorities()
    failed_authorities = [row for row in authorities if row["verification"] != "PASS"]
    if failed_authorities:
        OUT.mkdir(parents=True, exist_ok=True)
        write_jsonl(OUT / "source_authority_ledger.jsonl", authorities)
        blocking = [f"{row['artifact_role']}: expected {row['expected_sha256']}, actual {row['actual_sha256']}" for row in failed_authorities]
        failure = {
            "task_id": TASK_ID,
            "task_status": "PROTOCOL_LOCK_AUTHORITY_HASH_FAILURE",
            "protocol_status": "NOT_LOCKED",
            "long_dataset_status": "NOT_GENERATED",
            "blocking_fields": blocking,
            "human_decisions_modified": 0,
            "generated_long_histories": 0,
            "manuscript_modified": False,
        }
        write_json(OUT / "protocol_readiness_report.json", failure)
        (OUT / "manifest.yaml").write_text(yaml.safe_dump(failure, sort_keys=False), encoding="utf-8")
        files = sorted(p for p in OUT.iterdir() if p.is_file() and p.name != "SHA256SUMS.txt")
        (OUT / "SHA256SUMS.txt").write_text("".join(f"{digest(path)}  {path.name}\n" for path in files), encoding="utf-8")
        raise SystemExit("PROTOCOL_LOCK_AUTHORITY_HASH_FAILURE")
    before = tree_snapshot(PROTECTED_ROOTS)
    audit = audit_core()
    if audit["status"] != "PASS":
        OUT.mkdir(parents=True, exist_ok=True)
        write_json(OUT / "core_post_lock_audit_report.json", audit)
        raise SystemExit("PROTOCOL_LOCK_BLOCKED_BY_CORE_AUDIT")
    OUT.mkdir(parents=True, exist_ok=True)
    rule_ledger = rules()
    write_jsonl(OUT / "source_authority_ledger.jsonl", authorities)
    write_jsonl(OUT / "protocol_rule_ledger.jsonl", rule_ledger)
    write_json(OUT / "core_post_lock_audit_report.json", audit)
    negatives = [
        {"failure_id": "N01", "source": "long_v2_naturalized/pilot_audit/audit_report.json", "finding": "template repetition and low-value expansion", "mitigations": ["P006", "P007", "P008", "P020"]},
        {"failure_id": "N02", "source": "long_v3_naturalized_pilot/expansion_function_report.json", "finding": "forced multi-turn and mirrored expansion", "mitigations": ["P007", "P008", "P022"]},
        {"failure_id": "N03", "source": "long_v4_necessity_first_pilot/counterpart_surface_similarity_report.json", "finding": "cross-history template library and unsupported selection", "mitigations": ["P006", "P010", "P011", "P022"]},
        {"failure_id": "N04", "source": "long_v5_surface_only_pilot/unsupported_claim_report.json", "finding": "unsupported assistant claims and reusable response skeletons", "mitigations": ["P006", "P010", "P011", "P021"]},
        {"failure_id": "N05", "source": "long_v6_dialogue_planned_pilot/deletion_test_report.json", "finding": "dialogue planning still requires necessity and evidence gates", "mitigations": ["P005", "P007", "P008"]},
        {"failure_id": "N06", "source": "targeted_revision_r2_final245/human_review/independent_post_generation_review.json", "finding": "66 repeated noise sessions and grouped surface balanced accuracy 0.8116", "mitigations": ["P020", "P023", "P024", "P025"]},
    ]
    write_jsonl(OUT / "negative_evidence_ledger.jsonl", negatives)

    projection = """
One locked Core record maps to one Long history and one production slot. Each
history has exactly 60 chronological sessions. Core UID, category, difficulty,
planning split, pair identity, memories, visible evidence, factors, states,
policies, temporal relations, probes, criteria, action envelope, and execution
answerability are immutable. Long may add contextual distance, interaction
volume, local irrelevant conversation, and surface diversity only.
"""
    (OUT / "core_to_long_projection_contract.md").write_text(markdown_contract("Core-to-Long Projection Contract", projection), encoding="utf-8")
    session_schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema", "title": "Long session semantic contract", "type": "object", "additionalProperties": False,
        "required": ["history_uid", "session_id", "session_index", "session_role", "role_label", "semantic_effect", "visible_fact_ids", "memory_ids_touched", "authority_effect", "constraint_effect", "referent_effect", "temporal_effect", "reactivation_effect", "later_dependency_ids", "allowed_local_facts", "forbidden_implications", "message_necessity_class"],
        "properties": {
            "history_uid": {"type": "string", "minLength": 1}, "session_id": {"type": "string", "minLength": 1}, "session_index": {"type": "integer", "minimum": 1, "maximum": 60},
            "session_role": {"type": "string", "minLength": 1}, "role_label": {"type": "string", "minLength": 1}, "semantic_effect": {"type": "string", "minLength": 1},
            "visible_fact_ids": {"type": "array", "items": {"type": "string"}}, "memory_ids_touched": {"type": "array", "items": {"type": "string"}},
            "authority_effect": {"type": "string"}, "constraint_effect": {"type": "string"}, "referent_effect": {"type": "string"}, "temporal_effect": {"type": "string"}, "reactivation_effect": {"type": "string"},
            "later_dependency_ids": {"type": "array", "items": {"type": "string"}}, "allowed_local_facts": {"type": "array", "items": {"type": "string"}}, "forbidden_implications": {"type": "array", "items": {"type": "string"}},
            "message_necessity_class": {"enum": ["TWO", "FOUR", "SIX"]},
        },
    }
    write_json(OUT / "session_semantic_contract.schema.json", session_schema)
    (OUT / "micro_scenario_generation_contract.md").write_text(markdown_contract("Micro-Scenario-First Generation", "Plan purpose, user act, response function, visible facts, decision criterion, determinacy, permitted conclusion, prohibited claims, expiration, later relation, template risk, and pair relation before dialogue. The plan constrains meaning and is never a sentence template."), encoding="utf-8")
    (OUT / "message_necessity_and_deletion_contract.md").write_text(markdown_contract("Message Necessity and Deletion Tests", "Use 2 messages by default. Use 4 only for one necessary clarification dependency and 6 only for two sequential dependencies. Keep an expansion only when two independent Reviewers agree that deletion creates material ambiguity or an incorrect interpretation. Disagreement collapses to 2 messages. No message-count quotas are allowed."), encoding="utf-8")
    (OUT / "noise_session_contract.md").write_text(markdown_contract("Noise Session Contract", "IRRELEVANT_NOISE/NONE facts are local and expire at session end. They may not persist, affect evidence, authority, constraints, referents, reactivation, temporal truth, probes, answerability, execution, or later sessions, and may not invent reasons, criteria, costs, safety, or reliability claims."), encoding="utf-8")
    (OUT / "counterpart_atomic_contract.md").write_text(markdown_contract("Counterpart Atomic Contract", "Construct, review, repair, select, and accept both members atomically. Preserve one principal intervention, authorized dependent deltas, unaffected memories, evidence, constraints, temporal relations, answerability, difficulty, and output. Require semantic correspondence without surface mirroring or orphan members."), encoding="utf-8")
    (OUT / "author_reviewer_auditor_contract.md").write_text(markdown_contract("Author Reviewer Auditor Separation", "The Author constructs plans and dialogue. The independent Reviewer may make bounded semantic-preserving repairs and must add zero evidence. The read-only Auditor evaluates Reviewer-final output and cannot modify candidates or human fields. AI outputs are advisory only."), encoding="utf-8")
    (OUT / "issue_registry_and_repair_contract.md").write_text(markdown_contract("Issue Registry and Targeted Repair", "Every issue records history, session, pair, validator, class, severity, field, evidence, permitted scope, attempts, and status. Allowed scopes are LOCAL_DETERMINISTIC_REPAIR, SESSION_LEVEL_SEMANTIC_PRESERVING_REWRITE, and PAIR_ATOMIC_REPLACEMENT. Maximum automatic passes: two local/session passes or three fresh pair attempts. Unresolved issues block release."), encoding="utf-8")
    (OUT / "human_review_contract.md").write_text(markdown_contract("Human Review Contract", "Review all protocol exceptions, unresolved validator failures, semantic-risk repairs, and pair replacements. Also review at least 96 stratified session cards from at least 48 histories across every category, split, pair status, message count present, noise status, similarity stratum, and temporal position. Decisions are ACCEPT, CORRECT_AND_ACCEPT, or REJECT_AND_REPLACE. Corrections require exact patches. AI never fills human fields."), encoding="utf-8")
    (OUT / "batch_generation_contract.md").write_text(markdown_contract("Batch Generation Contract", "Use deterministic pair-preserving batches balanced by category and planning split. Execute semantic contracts, micro-scenario plans, dialogue, Author review, independent Reviewer, read-only Auditor, validators, targeted repair, and human review in order. A batch enters a candidate release only after every blocker and required human decision is resolved. A local batch failure never triggers corpus-wide rewriting."), encoding="utf-8")

    validators = [
        ("schema", "BLOCKING", 0), ("core_projection", "BLOCKING", 0), ("counts_ids", "BLOCKING", 0), ("chronology", "BLOCKING", 0),
        ("temporal_anchors", "BLOCKING", 0), ("semantic_invariance", "BLOCKING", 0), ("evidence_traceability", "BLOCKING", 0),
        ("factor_state_policy", "BLOCKING", 0), ("probe_truth", "BLOCKING", 0), ("action_envelope", "BLOCKING", 0),
        ("pair_invariance", "BLOCKING", 0), ("pair_completeness", "BLOCKING", 0), ("noise_leakage", "BLOCKING", 0),
        ("unsupported_claims", "BLOCKING", 0), ("criterion_adherence", "BLOCKING", 0), ("exact_duplicates", "BLOCKING", 0),
        ("near_duplicate_slot_substitution", "BLOCKING", 0), ("structural_templates", "BLOCKING", 0), ("deletion_tests", "BLOCKING", 0),
        ("pair_surface_mirroring", "BLOCKING", 0), ("spelling_sentence_completeness", "BLOCKING", 0), ("references_checksums", "BLOCKING", 0),
    ]
    registry = [{"validator_id": name, "inputs": ["locked Core", "candidate batch", "protocol metadata"], "output_schema": {"status": "PASS|FAIL", "findings": "array"}, "blocking_threshold": threshold, "advisory_threshold": None, "deterministic_seed": 20260805, "failure_behavior": "FAIL_CLOSED", "automated_repair_allowed": name in {"schema", "spelling_sentence_completeness"}, "severity": severity} for name, severity, threshold in validators]
    write_json(OUT / "validator_registry.json", {"schema_version": "1.0.0", "validators": registry})
    (OUT / "validator_contract.md").write_text(markdown_contract("Deterministic Validator Contract", "All validators have frozen inputs, outputs, thresholds, seed, fail-closed behavior, and repair permissions in validator_registry.json. Thresholds may not change after observing Long-480 results. Any blocking failure prevents batch or release admission."), encoding="utf-8")
    classifier = {
        "prediction_target": "TARGET_EVIDENCE_OR_CONTEXT_UPDATE_OR_REACTIVATION versus all other sessions",
        "grouping_unit": "history; counterpart members share a super-group",
        "features": {"allowed": ["word TF-IDF 1-2 grams", "character TF-IDF 3-5 grams from dialogue text"], "prohibited": ["case UID", "slot", "pair ID", "timestamps", "labels", "gold", "memory states", "category", "file order"]},
        "split_policy": "5-fold stratified group-disjoint evaluation repeated for each fixed seed; no pair crosses folds",
        "seeds": [17, 29, 43, 71, 101], "classifier": "logistic regression, C=1.0, class_weight=balanced, max_iter=2000", "hyperparameter_tuning": "FORBIDDEN",
        "aggregation": "mean balanced accuracy over all folds and seeds", "confidence_interval": "95% history-supergroup bootstrap, 2000 resamples, seed 20260805",
        "pass_rule": "mean balanced accuracy <= 0.75 AND upper 95% bootstrap bound <= 0.75", "group_disjoint": True, "post_observation_tuning": "FORBIDDEN",
    }
    write_json(OUT / "surface_classifier_preregistration.json", classifier)
    (OUT / "surface_classifier_preregistration.md").write_text(markdown_contract("Grouped Surface Classifier Preregistration", "Target, grouping, features, prohibited leakage fields, fixed model, seeds, aggregation, confidence interval, and pass rule are frozen in surface_classifier_preregistration.json. The classifier measures target-role surface predictability rather than legitimate category labels."), encoding="utf-8")

    spec = {
        "protocol_id": "CADMR-V28-LONG-PROTOCOL-v1", "status": "LOCKED", "task_id": TASK_ID,
        "projection": "ONE_CORE_RECORD_TO_ONE_LONG_HISTORY", "sessions_per_history": 60,
        "message_counts": [2, 4, 6], "default_messages": 2,
        "hard_gates": {"unresolved_exact_cross_history_message_repetition": 0, "unsupported_assistant_choices": 0, "invented_evidence_or_constraints": 0, "ignored_explicit_user_criteria": 0, "default_first_option_selection": 0, "unresolved_pair_surface_mirroring": 0, "semantic_invariance_errors": 0, "pair_invariance_errors": 0, "timestamp_semantic_errors": 0, "noise_leakage_cases": 0, "unresolved_protocol_issues": 0, "human_decisions_inferred_from_AI": 0, "surface_classifier_balanced_accuracy_max": 0.75},
        "automatic_repair_limits": {"local_or_session_passes": 2, "fresh_pair_attempts": 3},
        "long_dataset_status": "NOT_GENERATED", "human_decisions_modified": 0,
    }
    write_json(OUT / "protocol_specification.yaml", spec)
    (OUT / "protocol_specification.md").write_text(markdown_contract("CADMR-Bench v28 Long Construction Protocol", projection + "\nThe locked protocol consists of the session, planning, necessity, noise, pair, role-separation, repair, validator, classifier, human-review, and batch contracts in this directory. The thirty histories are evidence only and are not a dataset release."), encoding="utf-8")

    after = tree_snapshot(PROTECTED_ROOTS)
    if before != after:
        raise SystemExit("PROTOCOL_LOCK_REVISION_REQUIRED: protected source changed")
    readiness = {
        "task_id": TASK_ID, "task_status": "LONG_V7R3_DERIVED_PROTOCOL_LOCKED", "protocol_status": "LOCKED",
        "authority_hashes": "PASS", "core_post_lock_audit": "PASS", "rules_with_sources": len(rule_ledger),
        "known_v2_v6_failure_classes_covered": len(negatives), "validator_contract": "LOCKED",
        "surface_classifier": "PREREGISTERED", "human_review_contract": "LOCKED",
        "source_immutability": "PASS", "long_dataset_status": "NOT_GENERATED",
        "section03_evidence_bounded_drafting": "READY", "human_decisions_modified": 0,
    }
    write_json(OUT / "protocol_readiness_report.json", readiness)
    write_json(OUT / "section03_evidence_readiness.json", {"status": "READY", "authorized_next_task": "PAPER-SECTION03-EVIDENCE-BOUNDED-DRAFT-COMPLETION", "long_protocol": "LOCKED", "long_dataset": "NOT_GENERATED", "manuscript_modified_by_protocol_task": False})
    manifest = {**readiness, "release_id": "cadmr_bench_v28_long_v7r3_protocol_lock", "schema_version": "CADMR-V28-LONG-PROTOCOL-v1", "thirty_history_role": "PROTOCOL_EVIDENCE_ONLY", "generated_long_histories": 0, "experiments_run": False, "results_modified": False, "citations_modified": False, "bibliography_modified": False, "manuscript_modified": False}
    (OUT / "manifest.yaml").write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")
    files = sorted(p for p in OUT.iterdir() if p.is_file() and p.name != "SHA256SUMS.txt")
    (OUT / "SHA256SUMS.txt").write_text("".join(f"{digest(path)}  {path.name}\n" for path in files), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--build", action="store_true")
    args = parser.parse_args()
    if not args.build:
        parser.error("--build is required")
    build()
    print(f"{TASK_ID}: LONG_V7R3_DERIVED_PROTOCOL_LOCKED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
