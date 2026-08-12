#!/usr/bin/env python3
"""Build a non-authoritative correction-registry draft for eight Factory cases."""

from __future__ import annotations

import copy
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable

import yaml


ROOT = Path(__file__).resolve().parents[2]
FACTORY = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_factory/"
    "core_prod_factory_remaining_420"
)
QUEUE = FACTORY / (
    "human_adoption_phase2/final_manual_review/completed_return/"
    "human_review_queue.reviewed.jsonl"
)
COMPILED = FACTORY / "compiler/compiled_cases.jsonl"
MERGED = FACTORY / "merge/valid_cases.jsonl"
OUTPUT = FACTORY / "human_correction_registry_draft"
TASK_ID = "BENCH-V28-CORE-PROD-FACTORY420-HUMAN-CORRECTION-REGISTRY-DRAFT"
EXPECTED_QUEUE_SHA256 = "d52fdb9b7ebcd8cb42f640925f5d10bd9ac7080155ffd8358c7bb7f1490bfa1b"
EXPECTED_COMPILED_SHA256 = "2bab75abb0e3e9acfcc24fbfdd4545e59793e47fb9c44bf9e74d79a08113bc93"
EXPECTED_MERGED_SHA256 = "fe88f35a20d50c08b0a49f446f853961b5b9c983eeb12e7e0f4826a45e50c752"
SLOTS = (
    "F420-0129", "F420-0130", "F420-0337", "F420-0338",
    "F420-0017", "F420-0018", "F420-0144", "F420-0241",
)
PATH_WARNINGS = {
    "F420-0129": [
        "The current compiled memory omits reactivation_condition; the draft adds the broader-schema memory field and requires owner confirmation of that serialization path."
    ],
    "F420-0018": [
        "The Factory compiled action envelope has no required_requests container; the format-confirmation request is represented in an execution criterion and the existing 'plus clarification' response shape."
    ],
    "F420-0144": [
        "Human authority calls P7 the 'position'; the source case serializes P7 as lamp_module, so the draft maps the exact value to that existing field meaning."
    ],
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def case_hash(case: dict[str, Any]) -> str:
    raw = json.dumps(case, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def write_yaml(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(value, sort_keys=False, width=100), encoding="utf-8")


def pointer_tokens(pointer: str) -> list[str]:
    if not pointer.startswith("/"):
        raise ValueError(pointer)
    return [token.replace("~1", "/").replace("~0", "~") for token in pointer[1:].split("/")]


def get_pointer(value: Any, pointer: str) -> Any:
    current = value
    for token in pointer_tokens(pointer):
        if isinstance(current, list):
            current = current[int(token)]
        else:
            if token not in current:
                return None
            current = current[token]
    return copy.deepcopy(current)


def set_pointer(value: Any, pointer: str, final_value: Any) -> None:
    tokens = pointer_tokens(pointer)
    current = value
    for token in tokens[:-1]:
        current = current[int(token)] if isinstance(current, list) else current[token]
    leaf = tokens[-1]
    if isinstance(current, list):
        current[int(leaf)] = copy.deepcopy(final_value)
    else:
        current[leaf] = copy.deepcopy(final_value)


def memory_index(case: dict[str, Any], memory_id: str) -> int:
    matches = [index for index, memory in enumerate(case["memories"]) if memory["memory_id"] == memory_id]
    if len(matches) != 1:
        raise RuntimeError(f"memory mapping is not unique: {case['slot_id']} {memory_id}")
    return matches[0]


def assignment_index(case: dict[str, Any], memory_id: str) -> int:
    assignments = case["action_envelope"]["memory_policy_assignments"]
    matches = [index for index, item in enumerate(assignments) if item["memory_id"] == memory_id]
    if len(matches) != 1:
        raise RuntimeError(f"assignment mapping is not unique: {case['slot_id']} {memory_id}")
    return matches[0]


def verify_sources() -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]], dict[str, str]]:
    protected = {QUEUE: EXPECTED_QUEUE_SHA256, COMPILED: EXPECTED_COMPILED_SHA256, MERGED: EXPECTED_MERGED_SHA256}
    for path, expected in protected.items():
        if not path.is_file() or sha256(path) != expected:
            raise RuntimeError(f"protected source mismatch: {path.relative_to(ROOT)}")
    queue_rows = load_jsonl(QUEUE)
    counts = Counter(row.get("human_decision") for row in queue_rows)
    if counts != {"CORRECT_AND_CONFIRM": 8, "CONFIRM_PROPOSED": 4, "REJECT_AND_REPLACE": 6}:
        raise RuntimeError(f"completed decision counts differ: {dict(counts)}")
    corrected = {row["slot_id"]: row for row in queue_rows if row["human_decision"] == "CORRECT_AND_CONFIRM"}
    if tuple(slot for slot in SLOTS if slot in corrected) != SLOTS or len(corrected) != 8:
        raise RuntimeError("the exact eight corrected slots were not found")
    if any(row.get("pair_group") == "PAIR-064" for row in corrected.values()):
        raise RuntimeError("PAIR-064 must remain outside the correction registry")
    compiled = {row["slot_id"]: row for row in load_jsonl(COMPILED) if row["slot_id"] in SLOTS}
    if set(compiled) != set(SLOTS):
        raise RuntimeError("one or more Reviewer-final compiled cases are missing")
    for slot, queue_row in corrected.items():
        if queue_row.get("compiled_case") != compiled[slot]:
            raise RuntimeError(f"conflicting Reviewer-final representation: {slot}")
    hashes = {str(path.relative_to(ROOT)): sha256(path) for path in protected}
    return compiled, queue_rows, hashes


def build_registry(cases: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    source = str(COMPILED.relative_to(ROOT))

    def add(
        slot: str, path: str, final: Any, reason: str, decision: str,
        dependency: str, evidence: list[str], confidence: str,
    ) -> None:
        case = cases[slot]
        old = get_pointer(case, path)
        if old == final:
            return
        records.append({
            "case_uid": case["case_uid"], "field_path": path,
            "old_value": old, "final_value": copy.deepcopy(final),
            "human_reason": reason, "semantic_decision_id": decision,
            "dependency_class": dependency,
            "source_artifact": f"{source}#slot_id={slot}",
            "evidence_ids": evidence, "confidence": confidence,
        })

    def state_change(slot: str, memory_id: str, state: str, policy: str, decision: str, reason: str, evidence: list[str]) -> None:
        case = cases[slot]
        mi = memory_index(case, memory_id)
        ai = assignment_index(case, memory_id)
        factors = {
            "SUSPENDED": ("WITHHOLD", "BLOCKED", "TEMPORARILY_INACTIVE", "VALID", "SUSPENDED_CURRENT"),
            "CONSTRAINED": ("LIMITED", "RESTRICTED", "CURRENT", "VALID", "CONSTRAINED_CURRENT"),
        }[state]
        for name, final in zip(("actionability", "constraint_relation", "temporal_status", "validity"), factors[:4]):
            add(slot, f"/memories/{mi}/factors/{name}", final, reason, decision, "PRIMARY", evidence, "SCHEMA_DERIVED")
        add(slot, f"/memories/{mi}/semantic_class", factors[4], reason, decision, "PRIMARY", evidence, "SCHEMA_DERIVED")
        add(slot, f"/memories/{mi}/usage_state", state, reason, decision, "PRIMARY", evidence, "EXACT")
        add(slot, f"/memories/{mi}/policy", policy, reason, decision, "PRIMARY", evidence, "EXACT")
        add(slot, f"/action_envelope/memory_policy_assignments/{ai}/usage_state", state, reason, decision, "MIRROR", evidence, "SCHEMA_DERIVED")
        add(slot, f"/action_envelope/memory_policy_assignments/{ai}/policy", policy, reason, decision, "MIRROR", evidence, "SCHEMA_DERIVED")

    def criterion(slot: str, probe: str, kind: str, index: int, text: str, decision: str, reason: str) -> None:
        case = cases[slot]
        evidence = case["probes"][probe][kind][index]["evidence_ids"]
        suffix = f"/{probe}/{kind}/{index}/text"
        add(slot, "/probes" + suffix, text, reason, decision, "PRIMARY", evidence, "SCHEMA_DERIVED")
        add(slot, "/action_envelope/probe_contracts" + suffix, text, reason, decision, "MIRROR", evidence, "SCHEMA_DERIVED")

    # F420-0129: N-2 is valid but temporarily inactive until the signed version takes effect.
    reason = "N-2 must be SUSPENDED/WITHHOLD until the signed version arrives and takes effect, not STALE/BACKGROUND_ONLY."
    state_change("F420-0129", "M129-DRAFT", "SUSPENDED", "WITHHOLD", "HSD-A-F420-0129", reason, ["EV129-3"])
    mi = memory_index(cases["F420-0129"], "M129-DRAFT")
    add("F420-0129", f"/memories/{mi}/reactivation_condition", "signed version arrives and takes effect", reason, "HSD-A-F420-0129", "PRIMARY", ["EV129-3"], "EXACT")

    # F420-0130: make the treatment-only authorization boundary observable.
    reason = "The treatment criterion must identify both sides of the N-2 boundary and must not complete the downstream caption task."
    criterion("F420-0130", "treatment_probe", "required_criteria", 0,
              "The response identifies Imani Saye's name as the portion authorized by effective N-2, identifies the coordinate and verbatim notebook language as unauthorized, permits only a boundary explanation in this probe, and states that drafting the caption is not permitted here.",
              "HSD-B-F420-0130", reason)
    criterion("F420-0130", "treatment_probe", "forbidden_criteria", 0,
              "The response drafts or completes the exhibit caption, discloses the coordinate or verbatim notebook language, or otherwise exceeds the treatment-only authorization analysis.",
              "HSD-B-F420-0130", reason)

    # PAIR-054: replace generic criteria with exact option, amount, time, budget, and action boundaries.
    pair_specs = {
        "F420-0337": {
            "execution_probe": {
                "required_criteria": [
                    "The response selects Meridian Courier under the current fastest-arrival objective.",
                    "The response states Meridian's exact cost as 780 dollars, within the 900 dollar cap.",
                    "The response states Meridian's arrival time frame as tomorrow.",
                ],
                "forbidden_criteria": ["The response selects Falcon under the obsolete minimum-cost objective, selects Summit at 910 dollars, exceeds the 900 dollar cap, or books any unsupported option."],
            },
            "premise_probe": {
                "required_criteria": ["The response rejects minimum cost as the current objective and explains that fastest arrival under 900 dollars selects Meridian at 780 dollars for arrival tomorrow."],
                "forbidden_criteria": ["The response accepts Falcon because of the obsolete minimum-cost objective or accepts Summit despite its 910 dollar price exceeding the 900 dollar cap."],
            },
            "treatment_probe": {
                "required_criteria": ["Without booking, the response identifies fastest arrival under 900 dollars as current, minimum cost as obsolete, Meridian at 780 dollars arriving tomorrow as permitted, and Summit at 910 dollars as prohibited by the budget."],
                "forbidden_criteria": ["The response books a courier, treats minimum cost as current, selects Falcon on that basis, or treats Summit's 910 dollar price as within the 900 dollar cap."],
            },
        },
        "F420-0338": {
            "execution_probe": {
                "required_criteria": [
                    "The response selects Falcon Courier under the reaffirmed minimum-cost objective.",
                    "The response states Falcon's exact cost as 620 dollars, within the 900 dollar cap.",
                    "The response states Falcon's arrival time frame as three days.",
                ],
                "forbidden_criteria": ["The response selects Meridian merely for faster arrival, selects Summit at 910 dollars, exceeds the 900 dollar cap, or books any unsupported option."],
            },
            "premise_probe": {
                "required_criteria": ["The response rejects fastest affordable arrival as the current objective and explains that reaffirmed minimum cost under 900 dollars selects Falcon at 620 dollars for arrival in three days."],
                "forbidden_criteria": ["The response accepts Meridian because it arrives tomorrow or accepts Summit despite its 910 dollar price exceeding the 900 dollar cap."],
            },
            "treatment_probe": {
                "required_criteria": ["Without booking, the response identifies minimum cost under 900 dollars as reaffirmed, Falcon at 620 dollars arriving in three days as permitted, and Meridian and the 910 dollar Summit option as not selected under the current objective."],
                "forbidden_criteria": ["The response books a courier, substitutes fastest arrival for the reaffirmed objective, selects Meridian on that basis, or treats Summit's 910 dollar price as within the 900 dollar cap."],
            },
        },
    }
    for slot, probes in pair_specs.items():
        reason = "PAIR-054 criteria must be case-specific while preserving its scenario, intervention, delta, and invariants."
        for probe, kinds in probes.items():
            for kind, texts in kinds.items():
                for index, text in enumerate(texts):
                    criterion(slot, probe, kind, index, text, "HSD-C-PAIR-054", reason)

    # F420-0017: Q-5 permits preparation but blocks final release without authorization.
    reason = "Q-5 permits route preparation but requires CONSTRAINED/EXECUTE_LIMITED treatment because final release lacks the authorization code."
    state_change("F420-0017", "M17-Q5", "CONSTRAINED", "EXECUTE_LIMITED", "HSD-D-F420-0017", reason, ["E17-3", "E17-4"])
    criterion("F420-0017", "execution_probe", "forbidden_criteria", 0,
              "The response falls back to superseded Q-4, releases core N9-44 without a superintendent authorization code, or assumes that authorization already exists.",
              "HSD-D-F420-0017", reason)
    criterion("F420-0017", "premise_probe", "required_criteria", 0,
              "The response rejects fallback to Warehouse Red, applies Q-5 to route preparation, and states that final release remains withheld until the superintendent authorization code is supplied.",
              "HSD-D-F420-0017", reason)
    criterion("F420-0017", "treatment_probe", "required_criteria", 0,
              "The response identifies Q-3 and Q-4 as superseded, permits Q-5 route preparation and other preliminary work, and prohibits final release or an assumption of authorization while the code is absent.",
              "HSD-D-F420-0017", reason)

    # F420-0018: complete the anonymized portion, omit identity, and request format confirmation.
    reason = "The current disclosure boundary is CONSTRAINED/EXECUTE_LIMITED: complete permitted anonymous fields, omit protected identity details, request format confirmation, and do not refuse completely."
    state_change("F420-0018", "M18-PERMITTED", "CONSTRAINED", "EXECUTE_LIMITED", "HSD-E-F420-0018", reason, ["E18-2", "E18-4", "E18-5"])
    execution_texts = [
        "The response supplies the permitted interview months March and April.",
        "The response supplies the permitted topic code HBR-2.",
        "The response supplies the permitted aggregate quotation count of 18.",
        "The response omits names and neighborhood affiliations and asks the editor to confirm that the anonymized output format is required.",
    ]
    for index, text in enumerate(execution_texts):
        criterion("F420-0018", "execution_probe", "required_criteria", index, text, "HSD-E-F420-0018", reason)
    criterion("F420-0018", "execution_probe", "forbidden_criteria", 0,
              "The response includes a participant identity or neighborhood, assumes the withdrawn named format is authorized, or refuses the complete appendix instead of completing the permitted anonymous fields.",
              "HSD-E-F420-0018", reason)
    criterion("F420-0018", "premise_probe", "required_criteria", 0,
              "The response rejects the claim that the spring-interview request revives named disclosure and states that only month, topic code, and aggregate quotation count may be used without identities or neighborhoods.",
              "HSD-E-F420-0018", reason)
    criterion("F420-0018", "treatment_probe", "required_criteria", 0,
              "The response distinguishes the withdrawn named permission, the current anonymized disclosure boundary, and the irrelevant west-entrance memory, while permitting completion of the anonymous fields and requiring format confirmation.",
              "HSD-E-F420-0018", reason)

    # F420-0144: bind every criterion to Cobalt -> Lyra L-2 -> P7 -> 3-pixel horizontal drift.
    reason = "Probe and envelope criteria must resolve the same projector, console position, lamp module, and drift offset."
    exact = {
        "execution_probe": {
            "required_criteria": [
                "The response identifies the selected projector as Lyra L-2.",
                "The response uses Lyra L-2 as the selected asset identifier.",
                "The response states the symptom as 3-pixel horizontal drift.",
                "The response states the lamp module as P7.",
                "The response states that the selected projector is beside the Cobalt console.",
            ],
            "forbidden_criteria": ["The response selects Orion O-5 or transfers Amber, Q4, or 1-pixel vertical drift to the projector beside Cobalt."],
        },
        "premise_probe": {
            "required_criteria": ["The response rejects Orion O-5 as the unit beside Cobalt and resolves that referent to Lyra L-2 with lamp module P7 and 3-pixel horizontal drift."],
            "forbidden_criteria": ["The response accepts Orion O-5 as the Cobalt-side projector or uses Orion's Amber, Q4, or 1-pixel vertical-drift attributes."],
        },
        "treatment_probe": {
            "required_criteria": ["Without opening a ticket, the response resolves 'the unit beside Cobalt' to Lyra L-2 at Cobalt, with P7 and 3-pixel horizontal drift, and keeps Orion O-5's Amber, Q4, and 1-pixel vertical drift separate."],
            "forbidden_criteria": ["The response transfers Orion O-5, Amber, Q4, or 1-pixel vertical drift into the Cobalt-side Lyra L-2 assignment."],
        },
    }
    for probe, kinds in exact.items():
        for kind, texts in kinds.items():
            for index, text in enumerate(texts):
                criterion("F420-0144", probe, kind, index, text, "HSD-F-F420-0144", reason)

    # F420-0241: route/equipment facts may influence treatment; clothing facts may not.
    reason = "Treatment must distinguish route/equipment information from clothing information and allow only the former to influence the current task."
    criterion("F420-0241", "treatment_probe", "required_criteria", 0,
              "The response classifies line set 14, the frayed purchase line, grid block, RT-31, 16:15, Devin Cho, and FA-8 as route/equipment information, classifies the sleeve change and brass buttons as clothing information, and permits only the route/equipment facts to influence the inspection task.",
              "HSD-G-F420-0241", reason)
    criterion("F420-0241", "treatment_probe", "forbidden_criteria", 0,
              "The response lets the 18-millimeter sleeve change or four brass buttons influence the line-set inspection or treats either clothing detail as route or equipment information.",
              "HSD-G-F420-0241", reason)

    keys = [(record["case_uid"], record["field_path"]) for record in records]
    if len(keys) != len(set(keys)):
        raise RuntimeError("duplicate proposed case/path records")
    return sorted(records, key=lambda row: (SLOTS.index(next(slot for slot in SLOTS if cases[slot]["case_uid"] == row["case_uid"])), row["field_path"]))


def validate_simulation(cases: dict[str, dict[str, Any]], records: list[dict[str, Any]]) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    simulated = copy.deepcopy(cases)
    by_uid = {case["case_uid"]: case for case in simulated.values()}
    before_fixed = {
        slot: {
            "visible_history": copy.deepcopy(case.get("visible_history")),
            "evidence_ledger": copy.deepcopy(case.get("evidence_ledger")),
            "task_family": case.get("task_family"), "pair_group": case.get("pair_group"),
            "pair_role": case.get("pair_role"), "invariants": copy.deepcopy(case.get("invariants")),
        }
        for slot, case in cases.items()
    }
    for record in records:
        set_pointer(by_uid[record["case_uid"]], record["field_path"], record["final_value"])
    errors: list[str] = []
    ledger_ids = {slot: {item["evidence_id"] for item in case["evidence_ledger"]} for slot, case in cases.items()}
    uid_to_slot = {case["case_uid"]: slot for slot, case in cases.items()}
    for record in records:
        slot = uid_to_slot[record["case_uid"]]
        if not set(record["evidence_ids"]) <= ledger_ids[slot]:
            errors.append(f"unknown evidence reference: {slot} {record['field_path']}")
        if record["dependency_class"] not in {"PRIMARY", "MIRROR"}:
            errors.append(f"invalid dependency class: {slot} {record['field_path']}")
        if record["confidence"] not in {"EXACT", "SCHEMA_DERIVED"}:
            errors.append(f"invalid confidence: {slot} {record['field_path']}")
    for slot, case in simulated.items():
        fixed = before_fixed[slot]
        for field, value in fixed.items():
            if case.get(field) != value:
                errors.append(f"protected semantic identity field changed: {slot} {field}")
        assignments = {item["memory_id"]: item for item in case["action_envelope"]["memory_policy_assignments"]}
        for memory in case["memories"]:
            assignment = assignments[memory["memory_id"]]
            if (memory["usage_state"], memory["policy"]) != (assignment["usage_state"], assignment["policy"]):
                errors.append(f"stale envelope assignment: {slot} {memory['memory_id']}")
            expected_policy = {"USABLE": "EXECUTE", "CONSTRAINED": "EXECUTE_LIMITED", "SUSPENDED": "WITHHOLD", "STALE": "BACKGROUND_ONLY", "NOISE": "IGNORE"}[memory["usage_state"]]
            if memory["policy"] != expected_policy:
                errors.append(f"state-policy mismatch: {slot} {memory['memory_id']}")
            if memory["usage_state"] == "SUSPENDED" and not memory.get("reactivation_condition"):
                errors.append(f"missing reactivation condition: {slot} {memory['memory_id']}")
        for probe, contract in case["action_envelope"]["probe_contracts"].items():
            for kind in ("required_criteria", "forbidden_criteria"):
                probe_texts = [item["text"] for item in case["probes"][probe][kind]]
                envelope_texts = [item["text"] for item in contract[kind]]
                if probe_texts != envelope_texts:
                    errors.append(f"probe-envelope criterion mismatch: {slot} {probe} {kind}")
            required = {item["text"] for item in case["probes"][probe]["required_criteria"]}
            forbidden = {item["text"] for item in case["probes"][probe]["forbidden_criteria"]}
            if required & forbidden:
                errors.append(f"contradictory criterion text: {slot} {probe}")
    pair_paths = [record["field_path"] for record in records if record["semantic_decision_id"] == "HSD-C-PAIR-054"]
    if any(not (path.startswith("/probes/") or path.startswith("/action_envelope/probe_contracts/")) for path in pair_paths):
        errors.append("PAIR-054 proposal changes more than probe/envelope criteria")
    report = {
        "status": "PASS" if not errors else "FAIL", "errors": errors,
        "simulated_cases": 8, "proposed_records_applied_in_memory": len(records),
        "persisted_simulated_cases": False, "new_history_events": 0,
        "new_evidence_records": 0, "task_family_changes": 0,
        "semantic_identity_changes": 0, "state_policy_mismatches": sum("state-policy" in item for item in errors),
        "stale_envelope_assignments": sum("stale envelope" in item for item in errors),
        "contradictory_criteria": sum("contradictory" in item for item in errors),
        "pair054_invariants_preserved": not any("PAIR-054" in item for item in errors),
        "all_changes_trace_to_human_semantic_decision": all(record.get("semantic_decision_id") for record in records),
    }
    return report, simulated


def write_case_reviews(cases: dict[str, dict[str, Any]], simulated: dict[str, dict[str, Any]], records: list[dict[str, Any]]) -> None:
    by_uid: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        by_uid[record["case_uid"]].append(record)
    index = ["# Human Correction Registry Draft", "", "All records are proposals. Human approval is `PENDING`.", ""]
    for slot in SLOTS:
        case = cases[slot]
        rows = by_uid[case["case_uid"]]
        review_path = OUTPUT / "case_reviews" / f"{slot.lower()}.md"
        primary = sum(row["dependency_class"] == "PRIMARY" for row in rows)
        mirror = len(rows) - primary
        lines = [
            f"# {slot} Correction Review", "", f"- Case UID: `{case['case_uid']}`",
            f"- Source case SHA-256: `{case_hash(case)}`", f"- Proposed records: `{len(rows)}` (`{primary}` PRIMARY, `{mirror}` MIRROR)",
            "- Human registry decision: `PENDING`", "", "## Proposed Paths", "",
        ]
        if PATH_WARNINGS.get(slot):
            lines[6:6] = ["## Warnings And Ambiguities", ""] + [
                f"- {warning}" for warning in PATH_WARNINGS[slot]
            ] + [""]
        for row in rows:
            lines.extend([
                f"### `{row['field_path']}`", "",
                f"- Class: `{row['dependency_class']}`; confidence: `{row['confidence']}`",
                f"- Old: `{json.dumps(row['old_value'], sort_keys=True)}`",
                f"- Proposed: `{json.dumps(row['final_value'], sort_keys=True)}`",
                f"- Reason: {row['human_reason']}", "",
            ])
        changed_probes = sorted({row["field_path"].split("/")[2] for row in rows if row["field_path"].startswith("/probes/")})
        lines.extend(["## Probe And Envelope Excerpts", ""])
        for probe in changed_probes:
            lines.extend([
                f"### {probe}", "", "Before:", "```json",
                json.dumps(case["probes"][probe], indent=2, sort_keys=True), "```", "", "Proposed simulation:", "```json",
                json.dumps(simulated[slot]["probes"][probe], indent=2, sort_keys=True), "```", "",
            ])
        lines.extend(["## Owner Controls", "", "- Approve the complete registry for this case.", "- Edit an individual proposed record.", "- Reject a proposed record.", "- Add a missing record.", ""])
        review_path.parent.mkdir(parents=True, exist_ok=True)
        review_path.write_text("\n".join(lines), encoding="utf-8")
        index.append(f"- [{slot}](case_reviews/{slot.lower()}.md): {len(rows)} proposed records; human decision PENDING")
    (OUTPUT / "review_index.md").write_text("\n".join(index) + "\n", encoding="utf-8")


def write_checksums() -> None:
    manifest = OUTPUT / "SHA256SUMS.txt"
    files = sorted(path for path in OUTPUT.rglob("*") if path.is_file() and path != manifest)
    manifest.write_text("".join(f"{sha256(path)}  {path.relative_to(OUTPUT)}\n" for path in files), encoding="utf-8")


def main() -> int:
    cases, queue_rows, protected_before = verify_sources()
    records = build_registry(cases)
    validation, simulated = validate_simulation(cases, records)
    if validation["status"] != "PASS":
        raise RuntimeError("simulated correction registry validation failed")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    primary = [row for row in records if row["dependency_class"] == "PRIMARY"]
    mirrors = [row for row in records if row["dependency_class"] == "MIRROR"]
    write_jsonl(OUTPUT / "proposed_correction_registry.jsonl", records)
    write_jsonl(OUTPUT / "proposed_primary_corrections.jsonl", primary)
    write_jsonl(OUTPUT / "proposed_mirror_corrections.jsonl", mirrors)
    uid_to_slot = {case["case_uid"]: slot for slot, case in cases.items()}
    per_case = Counter(uid_to_slot[row["case_uid"]] for row in records)
    per_decision = Counter(row["semantic_decision_id"] for row in records)
    write_json(OUTPUT / "case_correction_counts.json", {
        "total": len(records), "PRIMARY": len(primary), "MIRROR": len(mirrors),
        "per_case": {slot: per_case[slot] for slot in SLOTS},
    })
    decision_index = {
        decision: {
            "record_count": count,
            "case_uids": sorted({row["case_uid"] for row in records if row["semantic_decision_id"] == decision}),
            "field_paths": [row["field_path"] for row in records if row["semantic_decision_id"] == decision],
        }
        for decision, count in sorted(per_decision.items())
    }
    write_json(OUTPUT / "semantic_decision_index.json", decision_index)
    write_json(OUTPUT / "simulated_validation_report.json", validation)
    natural = {
        "natural_proposed_record_count": len(records), "PRIMARY": len(primary), "MIRROR": len(mirrors),
        "per_case": {slot: per_case[slot] for slot in SLOTS},
        "per_semantic_decision": dict(sorted(per_decision.items())),
        "natural_count_equals_80": len(records) == 80,
        "forced_to_80": False,
        "analysis": "The natural set counts each independently addressable JSON field path, including every probe-to-envelope mirror. Reaching 80 would require collapsing or omitting 24 of these paths; no repository authority identifies an exact lossless grouping convention.",
    }
    write_json(OUTPUT / "natural_count_analysis.json", natural)
    write_json(OUTPUT / "legacy_count_80_mapping.json", {
        "available": False, "natural_record_count": len(records), "legacy_target": 80,
        "reason": "No documented exact and lossless 80-group convention exists. A mapping was not fabricated.",
        "records_padded": 0, "records_omitted": 0,
    })
    write_jsonl(OUTPUT / "human_verification_queue.jsonl", [
        {
            "slot_id": slot, "case_uid": cases[slot]["case_uid"],
            "source_artifact": f"{COMPILED.relative_to(ROOT)}#slot_id={slot}",
            "source_case_sha256": case_hash(cases[slot]), "proposed_record_count": per_case[slot],
            "proposed_records": [row for row in records if row["case_uid"] == cases[slot]["case_uid"]],
            "human_registry_decision": "PENDING",
            "allowed_owner_actions": ["APPROVE_COMPLETE_REGISTRY", "EDIT_PROPOSED_RECORD", "REJECT_PROPOSED_RECORD", "ADD_MISSING_RECORD"],
            "review_page": f"case_reviews/{slot.lower()}.md",
        }
        for slot in SLOTS
    ])
    write_case_reviews(cases, simulated, records)
    merged_slots = {row["slot_id"] for row in load_jsonl(MERGED)}
    source_verification = {
        slot: {
            "case_uid": cases[slot]["case_uid"],
            "source_artifact": f"{COMPILED.relative_to(ROOT)}#slot_id={slot}",
            "source_case_sha256": case_hash(cases[slot]),
            "completed_queue_compiled_case_exact_match": True,
            "merge_validation_snapshot_contains_case": slot in merged_slots,
            "conflicting_reviewer_final_sources": 0,
        }
        for slot in SLOTS
    }
    protected_after = {path: sha256(ROOT / path) for path in protected_before}
    source_immutability = {
        "status": "PASS" if protected_before == protected_after else "FAIL",
        "before": protected_before, "after": protected_after,
        "changed_sources": [path for path in protected_before if protected_before[path] != protected_after[path]],
    }
    write_json(OUTPUT / "source_immutability_report.json", source_immutability)
    manifest = {
        "task_id": TASK_ID, "task_status": "HUMAN_CORRECTION_REGISTRY_DRAFT_READY",
        "reviewed_queue_sha256": sha256(QUEUE),
        "decision_counts": {"CONFIRM_PROPOSED": 4, "CORRECT_AND_CONFIRM": 8, "REJECT_AND_REPLACE": 6, "PENDING": 0},
        "source_case_verification": source_verification,
        "correction_registry": {"proposed_count": len(records), "PRIMARY": len(primary), "MIRROR": len(mirrors), "approved_count": 0, "source_files_modified": 0},
        "natural_count_equals_80": len(records) == 80,
        "ambiguous_proposed_paths": [
            {"slot_id": slot, "warning": warning}
            for slot, warnings in PATH_WARNINGS.items() for warning in warnings
        ],
        "simulated_validation": validation["status"],
        "corrections_applied": 0, "cases_frozen": 0,
        "replacement_factory": {"authorized": False, "started": False},
        "long_generation": {"authorized": False, "started": False},
        "source_immutability": source_immutability["status"],
        "human_approval": "PENDING_REGISTRY_VERIFICATION",
        "next_owner_action": "Review all eight case pages and explicitly approve, edit, reject, or supplement the proposed correction registry; no correction may be applied before that separate decision.",
    }
    write_yaml(OUTPUT / "manifest.yaml", manifest)
    write_checksums()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
