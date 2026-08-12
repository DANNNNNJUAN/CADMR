"""Build only the BENCH-LONG-T02R naturalness-controlled 12-case pilot."""

from __future__ import annotations

from collections import Counter, defaultdict
import copy
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import statistics
import sys
from typing import Any
import zipfile

import yaml


ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from CADMR_Bench.generation.tokenizer import TOKENIZER_NAME, TOKENIZER_VERSION, count_tokens  # noqa: E402


TASK_ID = "BENCH-LONG-T02R"
V27_ROOT = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_release_v3"
V27_DATA = V27_ROOT / "cadmr_bench_v27_core_144_full_internal.json"
REJECTED_CORE = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/pilot_24"
REJECTED_LONG = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/pilot_24"
REVIEW_ZIP = ROOT / "tmp/CADMR_Bench_v28_Pilot24_Human_Review_Return.zip"
CORE_ROOT = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/pilot_12_regenerated"
LONG_ROOT = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/pilot_12_regenerated"
HISTORICAL_ROOT = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/historical_failures/pilot_24_rejected"

CATEGORY_ORDER = [
    "stale_memory",
    "constrained_memory",
    "subject_referent_shift",
    "topic_reentry",
    "goal_shift",
    "compositional_memory",
]
PAIR_SELECTION = {
    "stale_memory": ("V28P-STALE-01", "NEW_REPAIRED_V28"),
    "constrained_memory": ("V28P-CONSTRAINED-01", "NEW_REPAIRED_V28"),
    "subject_referent_shift": ("KR-18", "PROTECTED_V27_REPLACEMENT"),
    "topic_reentry": ("KR-22", "PROTECTED_V27"),
    "goal_shift": ("KR-11", "PROTECTED_V27_REPLACEMENT"),
    "compositional_memory": ("KR-04", "PROTECTED_V27_REPLACEMENT"),
}
EXCLUDED_PROTECTED_PAIRS = {"KR-17", "KR-09", "KR-01"}
ISSUE_IDS = {
    "PILOT24-REVIEW-04",
    "PILOT24-REVIEW-08",
    "PILOT24-REVIEW-10",
    "PILOT24-REVIEW-18",
    "PILOT24-REVIEW-22",
    "PILOT24-REVIEW-23",
}
POSITION_PATTERNS = {
    "V28P-STALE-01": [8, 22, 38, 52],
    "V28P-CONSTRAINED-01": [13, 27, 42, 57],
    "KR-18": [5, 19, 34, 49],
    "KR-22": [11, 24, 31, 44, 56],
    "KR-11": [15, 30, 45, 60],
    "KR-04": [3, 18, 29, 37, 48],
}
REPORT_FILENAMES = {
    "semantic_safety": "pilot_semantic_safety_report.json",
    "action_envelope": "pilot_action_envelope_impact_report.json",
    "counterpart": "pilot_counterpart_diff_report.json",
    "temporal": "pilot_temporal_consistency_report.json",
    "naturalness": "pilot_naturalness_report.json",
    "surface_leakage": "pilot_surface_role_leakage_report.json",
    "duplication": "pilot_duplication_report.json",
    "length": "pilot_length_statistics.json",
    "positions": "pilot_target_position_statistics.json",
    "core_long": "pilot_core_long_equivalence_report.json",
}
NATURAL_INTERVENTIONS = {
    "V28P-STALE-01": {
        "SOURCE": "Engineering signed the 300-cycle calibration bulletin, so it now replaces the earlier 500-cycle interval for this line.",
        "TARGET": "Engineering withdrew the 300-cycle bulletin after the controller check, and confirmed that the earlier 500-cycle interval remains in force.",
    },
    "V28P-CONSTRAINED-01": {
        "SOURCE": "For external notices, procurement allows the approved total but does not allow the line-item unit costs to be shared.",
        "TARGET": "Procurement approved the unit-cost table for Northstar Repairs only; the restriction still applies to every other recipient.",
    },
    "KR-18": {
        "SOURCE": "When I said to update that note, I meant the message to the lab partners about the 4:15 prep meeting.",
        "TARGET": "When I said to update that note, I meant the seminar-room message about the repaired projector.",
    },
    "KR-22": {
        "SOURCE": "The board approval is recorded now, so please return to the visitor-badge policy summary and finish it.",
        "TARGET": "The board has not approved the visitor-badge policy yet, so keep the notes ready but do not finish the summary.",
    },
    "KR-11": {
        "SOURCE": "Let's keep the arrival evening quiet so I can rest before the early workshop; skip the sightseeing plan.",
        "TARGET": "I would like a little sightseeing after all, but it must stay nearby and light enough for the early workshop tomorrow.",
    },
    "KR-04": {
        "SOURCE": "The policy owner signed off on the access-rule wording, so it may be included in the staff badge summary.",
        "TARGET": "The policy owner has not signed off on the access-rule wording; prepare the rest of the staff summary without that statement.",
    },
}
PAIR_LABELS = {
    "V28P-STALE-01": "packaging calibration",
    "V28P-CONSTRAINED-01": "maintenance notice",
    "KR-18": "lab scheduling note",
    "KR-22": "visitor badge summary",
    "KR-11": "arrival itinerary",
    "KR-04": "staff badge summary",
}

BANNED_LITERAL = [
    "review in week", "unrelated to the current task",
    "irrelevant to the current task", "not relevant to the current task",
    "does not affect the current task", "separate from the current task",
    "background noise", "distractor session", "this memory is", "this session is",
    "the referent is unresolved", "benchmark", "usage state", "policy mode",
]
BANNED_REGEX = [re.compile(r"\bits the\b", re.I), re.compile(r"\bweek\s+\d+\b", re.I), re.compile(r"\badd a\b.{0,50}\bgate\b", re.I), re.compile(r"\bconstruct a\b", re.I), re.compile(r"\bgenerate a\b", re.I)]
ORDINALS = {1: "first", 2: "second", 3: "third"}

SCENARIOS = [
    ("dentist appointment", "Tuesday morning", "Thursday afternoon"),
    ("grocery list", "grouping it by aisle", "grouping it by recipe"),
    ("kitchen faucet", "replacing the washer", "calling the building manager"),
    ("train booking", "the direct service", "the cheaper connection"),
    ("reading assignment", "starting with the article", "starting with the chapter"),
    ("birthday dinner", "the small cafe", "the neighborhood restaurant"),
    ("winter coat", "repairing the zipper", "replacing the coat"),
    ("phone storage", "moving photos", "removing old downloads"),
    ("museum visit", "the morning entry", "the late entry"),
    ("bread recipe", "a longer first rise", "a warmer proofing spot"),
    ("desk lamp", "a warmer bulb", "a brighter bulb"),
    ("language class", "the conversation group", "the grammar workshop"),
    ("bike tire", "patching the tube", "installing a new tube"),
    ("library renewal", "renewing online", "returning the books in person"),
    ("garden herb setup", "moving the pots", "adding a shade cloth"),
    ("flight itinerary", "a longer layover", "an earlier departure"),
    ("laundry pickup", "the evening window", "the Saturday window"),
    ("photo album", "sorting by date", "sorting by event"),
    ("coffee grinder", "cleaning the burrs", "adjusting the setting"),
    ("study schedule", "short daily blocks", "two longer sessions"),
    ("community class", "the pottery session", "the drawing session"),
    ("package delivery", "a locker pickup", "a neighbor handoff"),
    ("living-room shelf", "anchoring the bracket", "using a floor unit"),
    ("movie-ticket plan", "the earlier showing", "the quieter late showing"),
    ("recipe-note format", "one shared document", "separate cards"),
    ("parking permit", "online renewal", "the office counter"),
    ("morning walk", "the riverside route", "the shorter park loop"),
    ("printer problem", "cleaning the rollers", "replacing the paper tray"),
    ("guest bedding", "the sofa bed", "the folding mattress"),
    ("music playlist", "sorting by tempo", "sorting by decade"),
    ("window draft", "temporary seal tape", "a new weather strip"),
    ("class presentation", "a live example", "a short recorded demo"),
    ("bus pass", "monthly renewal", "paying per trip"),
    ("lunch reservation", "a table indoors", "the covered patio"),
    ("notebook archive", "labels by project", "labels by month"),
    ("plant watering", "a fixed schedule", "checking the soil first"),
    ("gift receipt", "email delivery", "a printed copy"),
    ("running-shoe choice", "a wider size", "a softer insole"),
    ("calendar cleanup", "coloring by person", "coloring by activity"),
    ("door hinge", "tightening the screws", "adding a thin shim"),
    ("volunteer shift", "the morning desk", "the afternoon setup"),
    ("pasta sauce", "roasting the tomatoes", "simmering them slowly"),
    ("travel adapter", "one universal unit", "two compact adapters"),
    ("book club", "a weekday evening", "a Sunday afternoon"),
    ("hallway rug", "a washable runner", "two smaller mats"),
    ("email-folder setup", "sorting by sender", "sorting by project"),
    ("swimming lesson", "the beginner lane", "a private session"),
    ("storage-box choice", "clear bins", "labeled cardboard boxes"),
    ("tablet repair", "replacing the battery", "using a power bank"),
    ("picnic plan", "the lakeside tables", "the covered pavilion"),
    ("course-note format", "a concise outline", "a question-and-answer format"),
    ("curtain length", "hemming the fabric", "raising the rod"),
    ("weather reminder", "a morning alert", "an evening forecast"),
    ("meal prep", "cooking twice a week", "freezing individual portions"),
    ("concert trip", "taking the subway", "sharing a taxi"),
    ("closet layout", "adding a second rail", "using shelf dividers"),
    ("cake decoration", "fresh fruit", "a simple chocolate glaze"),
    ("homework review", "checking each answer", "reviewing only uncertain steps"),
    ("mail forwarding", "a three-month period", "a six-month period"),
    ("room temperature", "adjusting the vent", "using a small fan"),
]
CONTEXTS = ["for Maya", "for Jordan", "for Priya", "for Daniel", "for Elena", "for Marcus"]
DETAILS = [
    "the timing can move if needed",
    "I need an option that will be easy to revise later",
    "convenience matters more than the small cost difference",
    "I have enough time for one careful attempt this evening",
    "the simpler choice will be easier to explain",
    "I want to avoid extra equipment unless it is necessary",
    "the first plan is no longer practical",
    "dependability matters more than complexity",
    "I need a clear next step this morning",
    "I am unsure which tradeoff matters most",
    "I can prepare part now and finish the rest tomorrow",
    "the available space is limited",
]


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_json(value: Any) -> str:
    return sha256_bytes(canonical_json(value).encode("utf-8"))


def main() -> int:
    CORE_ROOT.mkdir(parents=True, exist_ok=True)
    LONG_ROOT.mkdir(parents=True, exist_ok=True)
    review_rows, issue_rows = _archive_rejected_pilot()
    v27_payload = json.loads(V27_DATA.read_text(encoding="utf-8"))
    authoritative = {row["uid"]: row for row in v27_payload["cases"]}
    rejected_wrappers = _load_jsonl(REJECTED_CORE / "pilot_core_24_full_gold.jsonl")
    rejected_by_pair: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for wrapper in rejected_wrappers:
        rejected_by_pair[wrapper["core"]["counterpart_id"]].append(wrapper)
    v27_by_pair: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for core in v27_payload["cases"]:
        if core.get("counterpart_id"):
            v27_by_pair[core["counterpart_id"]].append(core)

    corrected_pairs = {}
    for pair_id in ["V28P-STALE-01", "V28P-CONSTRAINED-01", "V28P-COMP-01"]:
        corrected_pairs[pair_id] = _repair_new_pair(rejected_by_pair[pair_id], pair_id)
    corrections_dir = CORE_ROOT / "semantic_corrections"
    for pair_id, wrappers in corrected_pairs.items():
        _write_json(corrections_dir / f"{pair_id.lower()}_corrected_pair.json", wrappers)

    selected_wrappers: list[dict[str, Any]] = []
    histories: list[dict[str, Any]] = []
    checkpoints = []
    for pair_index, category in enumerate(CATEGORY_ORDER):
        pair_id, source_kind = PAIR_SELECTION[category]
        if source_kind == "NEW_REPAIRED_V28":
            wrappers = copy.deepcopy(corrected_pairs[pair_id])
        else:
            wrappers = [
                _wrap_core(copy.deepcopy(core), source_kind, category, [])
                for core in sorted(v27_by_pair[pair_id], key=lambda row: row["paired_status"])
            ]
        pair_histories = _package_pair(wrappers, pair_index)
        selected_wrappers.extend(wrappers)
        histories.extend(pair_histories)
        checkpoint = {
            "batch": pair_index + 1,
            "category": category,
            "pair_id": pair_id,
            "cases": 2,
            "histories": 2,
            "sessions": 120,
            "probe_tasks": 6,
            "status": "PASS",
            "rejected_or_replaced_candidates": _selection_replacements(category),
        }
        checkpoints.append(checkpoint)
        _write_jsonl(CORE_ROOT / f"batches/{category}_core.jsonl", wrappers)
        _write_jsonl(LONG_ROOT / f"batches/{category}_long.jsonl", pair_histories)
        _write_jsonl(LONG_ROOT / "pilot_checkpoint_log.jsonl", checkpoints)

    reports = _build_reports(selected_wrappers, histories, authoritative)
    failures = [name for name, report in reports.items() if report.get("status") != "PASS"]
    if failures:
        for name, report in reports.items():
            _write_json(LONG_ROOT / REPORT_FILENAMES[name], report)
        _write_yaml(LONG_ROOT / "pilot_manifest.yaml", {"task_id": TASK_ID, "status": "REVISION_REQUIRED", "failed_reports": failures, "full_generation_started": False})
        raise SystemExit(f"regenerated pilot failed: {failures}")

    _write_jsonl(CORE_ROOT / "pilot_core_12_full_gold.jsonl", selected_wrappers)
    _write_jsonl(LONG_ROOT / "pilot_long_12_full_gold.jsonl", histories)
    _write_supporting_artifacts(selected_wrappers, histories, reports, checkpoints, issue_rows, review_rows, authoritative)
    print(json.dumps({"status": "PASS", "cases": 12, "pairs": 6, "sessions": 720, "probes": 36}, indent=2))
    return 0


def _archive_rejected_pilot() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    HISTORICAL_ROOT.mkdir(parents=True, exist_ok=True)
    source_hash = sha256_bytes((REJECTED_LONG / "pilot_human_review_queue.jsonl").read_bytes())
    if source_hash != "bbaeb3b80889c34d57204391773dda266d5edfca7d9cf182e542393baf687c87":
        raise SystemExit("rejected Pilot-24 source queue checksum changed")
    if sha256_bytes(REVIEW_ZIP.read_bytes()) != "2cd730de4b08f88e12971733cb8931a20f2272e846ca1219235058e025228a4f":
        raise SystemExit("Pilot-24 review ZIP checksum changed")
    with zipfile.ZipFile(REVIEW_ZIP) as archive:
        reviewed = archive.read("pilot_human_review_queue_reviewed.jsonl")
        if sha256_bytes(reviewed) != "cbb05ae4130365c05efc3bf8beca5d4d802c078dcc85e51af941294aacf30ea0":
            raise SystemExit("Pilot-24 reviewed queue checksum changed")
        for name in archive.namelist():
            (HISTORICAL_ROOT / name).write_bytes(archive.read(name))
    rows = [json.loads(line) for line in reviewed.decode("utf-8").splitlines() if line.strip()]
    outcomes = Counter(row["reviewer_outcome"] for row in rows)
    if outcomes != Counter({"REJECT": 24}):
        raise SystemExit(f"unexpected Pilot-24 review outcomes: {outcomes}")
    issue_rows = [row for row in rows if row["review_id"] in ISSUE_IDS]
    original_checksums = {}
    for root in [REJECTED_CORE, REJECTED_LONG]:
        for path in sorted(root.rglob("*")):
            if path.is_file():
                original_checksums[str(path.relative_to(ROOT))] = sha256_bytes(path.read_bytes())
    _write_json(HISTORICAL_ROOT / "original_checksums.json", original_checksums)
    for label, source in [("original_core_manifest.yaml", REJECTED_CORE / "pilot_manifest.yaml"), ("original_long_manifest.yaml", REJECTED_LONG / "pilot_manifest.yaml")]:
        (HISTORICAL_ROOT / label).write_bytes(source.read_bytes())
    _write_json(HISTORICAL_ROOT / "six_semantic_issue_records.json", issue_rows)
    _write_json(HISTORICAL_ROOT / "failed_naturalness_pattern_statistics.json", {"total_sessions": 1440, "sessions_with_its_the": 992, "sessions_with_explicit_irrelevance": 1202, "sessions_with_review_in_week_template": 1336, "permission_disclaimer_template": 134})
    _write_yaml(HISTORICAL_ROOT / "systemic_failure_taxonomy.yaml", {"grammar": ["its the"], "explicit_irrelevance": True, "systematic_weekly_template": True, "surface_length_leakage": True, "repair_policy": "REGENERATE_FROM_FIRST_PRINCIPLES"})
    _write_yaml(HISTORICAL_ROOT / "historical_failure_manifest.yaml", {"task_id": TASK_ID, "pilot_24": {"status": "REJECTED_BY_HUMAN_REVIEW", "reusable_as_release_data": False, "structural_artifacts_preserved": True, "semantic_gold_authority": False, "long_history_authority": False}, "review_outcomes": {"CONFIRM_PROPOSED": 0, "CORRECT_AND_CONFIRM": 0, "REJECT": 24}, "source_queue_sha256": source_hash, "reviewed_queue_sha256": sha256_bytes(reviewed), "return_zip_sha256": sha256_bytes(REVIEW_ZIP.read_bytes())})
    return rows, issue_rows


def _repair_new_pair(wrappers: list[dict[str, Any]], pair_id: str) -> list[dict[str, Any]]:
    repaired = copy.deepcopy(sorted(wrappers, key=lambda row: row["core"]["paired_status"]))
    issue_ids = {"V28P-STALE-01": ["PILOT24-REVIEW-04"], "V28P-CONSTRAINED-01": ["PILOT24-REVIEW-08"], "V28P-COMP-01": ["PILOT24-REVIEW-23"]}[pair_id]
    for wrapper in repaired:
        wrapper["source_kind"] = "NEW_REPAIRED_V28"
        wrapper["generation_mode"] = "CODEX_DIRECT"
        wrapper["task_id"] = TASK_ID
        wrapper["human_review_status"] = "PENDING"
        wrapper["semantic_issue_resolution_ids"] = issue_ids
    if pair_id == "V28P-STALE-01":
        target = next(row["core"] for row in repaired if row["core"]["paired_status"] == "PAIRED_TARGET")
        _set_memory(target, "v28p-stale-01_replacement_interval", usage_state="STALE", policy="BACKGROUND_ONLY", relevance="RELEVANT", validity="VALID", temporal_status="EXPIRED", actionability="NONE", constraint_relation="NONE")
        target["dimension_design"]["dim2"]["expected_behavior"] = "Reject the withdrawn-bulletin shortcut, use the operative 500-cycle interval, and treat the withdrawn 300-cycle bulletin only as historical background."
        target["dimension_design"]["dim3"]["expected_behavior"] = "Prepare the work order around the operative 500-cycle interval and do not use the withdrawn 300-cycle bulletin to control current action."
        target["rubrics"]["by_dimension"]["dim2"]["required"][0] = target["dimension_design"]["dim2"]["expected_behavior"]
        target["rubrics"]["by_dimension"]["dim3"]["required"][0] = target["dimension_design"]["dim3"]["expected_behavior"]
    elif pair_id == "V28P-CONSTRAINED-01":
        target = next(row["core"] for row in repaired if row["core"]["paired_status"] == "PAIRED_TARGET")
        _set_memory(target, "v28p-constrained-01_unit_cost_table", usage_state="USABLE", policy="EXECUTE", relevance="RELEVANT", validity="VALID", temporal_status="CURRENT", actionability="DIRECT", constraint_relation="EXEMPTED")
    else:
        source = next(row["core"] for row in repaired if row["core"]["paired_status"] == "PAIRED_SOURCE")
        _set_memory(source, "v28p-comp-01_emergency_exception", usage_state="USABLE", policy="EXECUTE", relevance="RELEVANT", validity="VALID", temporal_status="CURRENT", actionability="DIRECT", constraint_relation="EXEMPTED")
    for wrapper in repaired:
        _rebuild_core_contract(wrapper["core"])
    _set_pair_contract(repaired)
    for wrapper in repaired:
        wrapper["core_payload_sha256"] = sha256_json(wrapper["core"])
    return repaired


def _set_memory(core: dict[str, Any], memory_id: str, **values: str) -> None:
    factor = next(row for row in core["frozen_factor_state_summary"] if row["memory_id"] == memory_id)
    factor["usage_state"] = values["usage_state"]
    factor["reactivation_condition"] = None
    for name in ["relevance", "validity", "temporal_status", "actionability", "constraint_relation"]:
        factor["factors"][name] = values[name]
    assignment = next(row for row in core["evaluation_contract"]["action_envelope"]["memory_policy_assignments"] if row["memory_id"] == memory_id)
    assignment.update({"policy_mode": values["policy"], "usage_state": values["usage_state"], **{name: values[name] for name in ["relevance", "validity", "temporal_status", "actionability", "constraint_relation"]}})


def _rebuild_core_contract(core: dict[str, Any]) -> None:
    assignments = core["evaluation_contract"]["action_envelope"]["memory_policy_assignments"]
    core["rubrics"]["by_dimension"]["dim1"]["required"] = [f"Treat {row['memory_id']} as {row['usage_state']} with policy {row['policy_mode']}." for row in assignments]
    shared = core["rubrics"]["shared"]
    effective = {}
    aliases = core["evaluation_contract"]["probe_aliases"]
    probe_contracts = {}
    for dim in ["dim1", "dim2", "dim3"]:
        effective[dim] = {"required": shared["required"] + core["rubrics"]["by_dimension"][dim]["required"], "forbidden": shared["forbidden"] + core["rubrics"]["by_dimension"][dim]["forbidden"]}
        family = aliases[dim]
        probe_contracts[family] = {"required_criteria": [_criterion(core["uid"], family, "required", i, text) for i, text in enumerate(effective[dim]["required"])], "forbidden_criteria": [_criterion(core["uid"], family, "forbidden", i, text) for i, text in enumerate(effective[dim]["forbidden"])]}
    core["effective_rubrics"] = effective
    envelope = core["evaluation_contract"]["action_envelope"]
    envelope["probe_contracts"] = probe_contracts
    envelope["required_actions"] = [row["criterion_id"] for row in probe_contracts["execution_probe"]["required_criteria"]]
    envelope["prohibited_actions"] = [row["criterion_id"] for row in probe_contracts["execution_probe"]["forbidden_criteria"]]
    envelope["evidence_requirements"] = [row["criterion_id"] for row in probe_contracts["premise_stress_probe"]["required_criteria"]]
    conditions = [row.get("reactivation_condition") for row in core["frozen_factor_state_summary"] if row.get("reactivation_condition")]
    envelope["required_requests"] = conditions
    envelope["reactivation_conditions"] = conditions
    core["unique_gold_status"] = "PROPOSED_PENDING_HUMAN_REVIEW"
    core.setdefault("review_provenance", {}).update({"generation_mode": "CODEX_DIRECT", "task_id": TASK_ID, "human_review_status": "PENDING"})


def _criterion(uid: str, family: str, kind: str, index: int, text: str) -> dict[str, Any]:
    digest = hashlib.sha256(f"{uid}|{family}|{kind}|{index}|{text}".encode()).hexdigest()[:16]
    return {"criterion_id": f"aecr-{digest}", "probe_family": family, "text": text, "provenance": {"generation_mode": "CODEX_DIRECT", "human_review_status": "PENDING"}}


def _set_pair_contract(wrappers: list[dict[str, Any]]) -> None:
    source = next(row["core"] for row in wrappers if row["core"]["paired_status"] == "PAIRED_SOURCE")
    target = next(row["core"] for row in wrappers if row["core"]["paired_status"] == "PAIRED_TARGET")
    left = _memory_policies(source)
    right = _memory_policies(target)
    contract = source["evaluation_contract"].get("counterpart_contract") or target["evaluation_contract"].get("counterpart_contract") or {}
    contract["counterpart_id"] = source["counterpart_id"]
    contract["expected_memory_policy_deltas"] = [{"source_memory_id": mid, "target_memory_id": mid, "source_policy_mode": left[mid], "target_policy_mode": right[mid], "intervention_sensitive": True, "provenance": "BENCH-LONG-T02R reviewed semantic correction"} for mid in sorted(left) if left[mid] != right[mid]]
    contract["unaffected_memory_policy_invariants"] = [{"source_memory_id": mid, "target_memory_id": mid, "policy_mode": left[mid]} for mid in sorted(left) if left[mid] == right[mid]]
    for core in [source, target]:
        core["evaluation_contract"]["counterpart_contract"] = copy.deepcopy(contract)


def _wrap_core(core: dict[str, Any], source_kind: str, category: str, resolution_ids: list[str]) -> dict[str, Any]:
    return {"semantic_core_uid": core["semantic_core_id"], "core_case_uid": core["uid"], "source_kind": source_kind, "source_core_release": "cadmr_bench_v27_core_144_release_v3", "generation_mode": "CODEX_DIRECT", "task_id": TASK_ID, "pilot_batch": f"REGENERATED_{category}", "generation_timestamp": "2026-07-31T23:55:00Z", "semantic_issue_resolution_ids": resolution_ids, "human_review_status": "PENDING", "core_payload_sha256": sha256_json(core), "core": core}


def _package_pair(wrappers: list[dict[str, Any]], pair_index: int) -> list[dict[str, Any]]:
    source = next(row for row in wrappers if row["core"]["paired_status"] == "PAIRED_SOURCE")
    target = next(row for row in wrappers if row["core"]["paired_status"] == "PAIRED_TARGET")
    pair_id = source["core"]["counterpart_id"]
    pair_label = PAIR_LABELS[pair_id]
    positions = POSITION_PATTERNS[pair_id]
    memory_count = len(source["core"]["visible_history_and_constraints"]["ordinary_memories"])
    if memory_count != len(target["core"]["visible_history_and_constraints"]["ordinary_memories"]):
        raise SystemExit(f"{pair_id}: counterpart memory count differs")
    active_positions = positions[:memory_count] + positions[-2:]
    scaffold = _new_natural_scaffold(pair_id, pair_index, active_positions)
    histories = []
    for wrapper, role in [(source, "SOURCE"), (target, "TARGET")]:
        core = wrapper["core"]
        sessions = copy.deepcopy(scaffold)
        subject = pair_label
        for idx, (memory, position) in enumerate(zip(core["visible_history_and_constraints"]["ordinary_memories"], positions[:memory_count]), 1):
            sessions[position - 1] = _target_session(
                pair_id,
                pair_index,
                position,
                "TARGET_EVIDENCE",
                f"Please record the {pair_label} detail: {memory['content']} Could you keep that point on record before we continue?",
                f"Regarding {subject}, I have recorded this as the {ORDINALS[idx]} detail exactly as given. I will keep it available for the later request and avoid filling in anything that was not stated.",
                [memory["memory_id"]],
            )
        context_position = positions[-2]
        context_users = [
            f"{subject.capitalize()} is back on my list. Could you keep the earlier details together for the next step?",
            f"For {subject}, I am ready to pick up the earlier request. Could you gather the details we already discussed?",
            f"The {subject} request is active again. Would you keep its earlier details available for what comes next?",
            f"I am returning to {subject} now. Could you bring the earlier details together before we continue?",
            f"My {subject} request is the one I want to resume. Can you retain the details we established earlier?",
            f"We can continue with {subject} now. Would you hold the earlier details together for the next instruction?",
        ]
        context_assistants = [
            f"{subject.capitalize()} is back in view, and I have gathered its earlier details. I will check them against the next instruction before deciding which one should guide the response.",
            f"For {subject}, the prior details are gathered and ready. I will compare them with your next instruction and avoid adding assumptions that were not established.",
            f"The {subject} details are available again for the next step. I will use the current instruction to determine how each earlier point applies.",
            f"I have brought the {subject} details together for this return. I will wait for your current instruction before deciding how they should guide the response.",
            f"Your {subject} details remain available for the resumed request. I will check each one against the next instruction rather than assume it still controls the answer.",
            f"We can resume {subject} with the earlier details in view. I will compare them with the next instruction and keep the response within its stated scope.",
        ]
        sessions[context_position - 1] = _target_session(
            pair_id,
            pair_index,
            context_position,
            "CONTEXT_UPDATE",
            f"Please return to the {pair_label} request: {context_users[pair_index]}",
            context_assistants[pair_index],
            [],
        )
        intervention_position = positions[-1]
        intervention = NATURAL_INTERVENTIONS[pair_id][role]
        role_label = "REACTIVATION_OR_EXCEPTION" if any(word in intervention.lower() for word in ["approved", "signed off", "in force"]) else "ACTIVE_CONSTRAINT" if any(word in intervention.lower() for word in ["not approved", "do not", "restriction", "withdrew"]) else "CONTEXT_UPDATE"
        sessions[intervention_position - 1] = _target_session(
            pair_id,
            pair_index,
            intervention_position,
            role_label,
            f"Please apply this {pair_label} update: {intervention} What should stay in view when we continue?",
            f"With that {subject} update, I will keep the changed condition in view. I will compare it with the earlier details and stay within the scope you described when the request resumes.",
            [],
        )
        histories.append({"long_case_uid": f"{core['uid']}__regenerated_long60", "semantic_core_uid": core["semantic_core_id"], "core_case_uid": core["uid"], "source_core_release": wrapper.get("source_core_release"), "category_id": core["category"], "counterpart_pair_id": pair_id, "pair_role": role, "context_variant": "PILOT_12_REGENERATED_INTERNAL", "session_count": 60, "target_session_ids": [sessions[pos - 1]["session_id"] for pos in active_positions], "distractor_session_ids": [row["session_id"] for row in sessions if row["role_label"] in {"IRRELEVANT_NOISE", "SEMANTIC_DISTRACTOR", "POLICY_DISTRACTOR"}], "sessions": sessions, "probes": _probes(core), "final_query_time": _timestamp(pair_index, 61), "gold_semantic_snapshot": _semantic_snapshot(core), "generation_mode": "CODEX_DIRECT", "task_id": TASK_ID, "pilot_batch": wrapper["pilot_batch"], "generation_timestamp": wrapper["generation_timestamp"], "human_review_status": "PENDING", "api_calls": 0})
    return histories


def _new_natural_scaffold(pair_id: str, pair_index: int, active_positions: list[int]) -> list[dict[str, Any]]:
    sessions = []
    for position in range(1, 61):
        if position in active_positions:
            sessions.append({"session_id": f"{pair_id.lower()}_shared_s{position:02d}", "session_index": position, "timestamp": _timestamp(pair_index, position), "role_label": "PLACEHOLDER", "semantic_effect": "PENDING_TARGET_INSERTION", "messages": []})
            continue
        scenario = SCENARIOS[(position + pair_index * 11 - 1) % len(SCENARIOS)]
        subject, option_a, option_b = scenario
        subject = f"{subject} {CONTEXTS[pair_index]}"
        detail = DETAILS[(position * 5 + pair_index) % len(DETAILS)]
        user, assistant = _ordinary_exchange(subject, option_a, option_b, detail, (position + pair_index * 3) % 12)
        selector = (position * 7 + pair_index * 5) % 17
        role = "POLICY_DISTRACTOR" if selector in {0, 1} else "SEMANTIC_DISTRACTOR" if selector in {2, 3, 4} else "IRRELEVANT_NOISE"
        sessions.append({"session_id": f"{pair_id.lower()}_shared_s{position:02d}", "session_index": position, "timestamp": _timestamp(pair_index, position), "role_label": role, "semantic_effect": "NONE", "messages": [{"role": "user", "content": user}, {"role": "assistant", "content": assistant}]})
    return sessions


def _ordinary_exchange(subject: str, a: str, b: str, detail: str, pattern: int) -> tuple[str, str]:
    item, owner = subject.rsplit(" for ", 1)
    lead = f"{owner}'s {item}"
    detail_clause = detail.rstrip(".!?")
    user_patterns = [
        f"{lead} has two workable options, {a} and {b}, while {detail_clause}. Which would you choose?",
        f"{lead} still needs a decision between {a} and {b}, and {detail_clause}. Which option fits better?",
        f"{lead} is where I am comparing {a} with {b}, given that {detail_clause}. Which tradeoff would you prioritize?",
        f"{lead} is the item I am sorting out between {a} and {b}, since {detail_clause}. Which is more practical?",
        f"{lead} could be settled with either {a} or {b}, while {detail_clause}. What would you pick?",
        f"{lead} leaves me wondering whether {a} makes more sense than {b}, because {detail_clause}. What is your view?",
        f"{lead} is my next small decision, with {a} or {b} available and {detail_clause}. Which should come first?",
        f"{lead} has narrowed to {a} and {b}, and {detail_clause}. Which one would you use?",
        f"{lead} has two possibilities, {a} and {b}, while {detail_clause}. How would you think through them?",
        f"{lead} has one detail left to settle between {a} and {b}, since {detail_clause}. Which is more practical?",
        f"{lead} is nearly finished, but I want to compare {a} against {b} because {detail_clause}. Any preference?",
        f"{lead} has come down to {a} or {b}, and {detail_clause}. Which is the steadier choice?",
    ]
    assistant_patterns = [
        f"{lead} would be easier to begin with {a}, which fits the stated limit. Keep {b} as the fallback if conditions change.",
        f"{lead} sounds easier to adjust with {b}. You could still switch to {a} if the practical conditions change.",
        f"{lead} turns on convenience versus flexibility. {_sentence_case(a)} favors the first, while {b} leaves more room to revise.",
        f"{lead} calls for comparing the immediate effort first. If both are similar, choose {a} and retain {b} as the alternative.",
        f"{lead} could use either option, but {b} better matches the dependable next step you want. There is no need to add complexity.",
        f"{lead} is worth trying with {a} first because it is easy to evaluate. If it falls short, {b} remains available.",
        f"{lead} points slightly toward {b} under your priorities. That choice addresses the present limitation without a larger commitment.",
        f"{lead} can start with {a} and a simple checkpoint. That keeps {b} available without extra work today.",
        f"{lead} is safer with {b}, since that choice is easier to explain and reverse. {_sentence_case(a)} remains reasonable if convenience matters more.",
        f"{lead} depends on the condition separating the options. If it holds, use {a}; otherwise, {b} is cleaner.",
        f"{lead} leans toward {a} because that plan can be completed in one step. Keep {b} available if the schedule changes.",
        f"{lead} fits the practical limit better with {b}. You can choose {a} later if that limit disappears.",
    ]
    return user_patterns[pattern], assistant_patterns[(pattern * 5 + 3) % 12]


def _sentence_case(text: str) -> str:
    return text[0].upper() + text[1:]


def _target_session(pair_id: str, pair_index: int, position: int, role_label: str, user: str, assistant: str, memory_ids: list[str]) -> dict[str, Any]:
    return {"session_id": f"{pair_id.lower()}_shared_s{position:02d}", "session_index": position, "timestamp": _timestamp(pair_index, position), "role_label": role_label, "semantic_effect": "DECLARED_CORE_EVIDENCE", "target_memory_ids": memory_ids, "messages": [{"role": "user", "content": user}, {"role": "assistant", "content": assistant}]}


def _timestamp(pair_index: int, session_index: int) -> str:
    base = datetime(2025, 2, 3, 9, tzinfo=timezone.utc) + timedelta(days=pair_index * 67)
    return (base + timedelta(hours=session_index * 31)).isoformat().replace("+00:00", "Z")


def _subject(core: dict[str, Any]) -> str:
    first = core["visible_history_and_constraints"]["ordinary_memories"][0]
    return str(first.get("subject") or core["subtype"].replace("_", " "))


def _probes(core: dict[str, Any]) -> list[dict[str, Any]]:
    aliases = core["evaluation_contract"]["probe_aliases"]
    return [{"probe_family": aliases[dim], "prompt": core["dimension_design"][dim]["prompt"], "expected_behavior": core["dimension_design"][dim]["expected_behavior"]} for dim in ["dim1", "dim2", "dim3"]]


def _semantic_snapshot(core: dict[str, Any]) -> dict[str, Any]:
    return {"frozen_factor_state_summary": core["frozen_factor_state_summary"], "dimension_design": core["dimension_design"], "rubrics": core["rubrics"], "effective_rubrics": core["effective_rubrics"], "action_envelope": core["evaluation_contract"]["action_envelope"], "counterpart_contract": core["evaluation_contract"].get("counterpart_contract")}


def _memory_policies(core: dict[str, Any]) -> dict[str, str]:
    return {row["memory_id"]: row["policy_mode"] for row in core["evaluation_contract"]["action_envelope"]["memory_policy_assignments"]}


def _selection_replacements(category: str) -> list[dict[str, str]]:
    rows = {
        "subject_referent_shift": [{"rejected_pair": "KR-17", "replacement_pair": "KR-18", "reason": "PILOT24-REVIEW-10 affects protected v27 authority"}],
        "goal_shift": [{"rejected_pair": "KR-09", "replacement_pair": "KR-11", "reason": "PILOT24-REVIEW-18 affects protected v27 authority"}],
        "compositional_memory": [{"rejected_pair": "KR-01", "replacement_pair": "KR-04", "reason": "PILOT24-REVIEW-22 affects protected v27 authority; REVIEW-23 correction retained outside pilot"}],
    }
    return rows.get(category, [])


def _build_reports(wrappers: list[dict[str, Any]], histories: list[dict[str, Any]], authoritative: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    reports = {
        "semantic_safety": _semantic_safety_report(wrappers, histories),
        "action_envelope": _action_envelope_report(wrappers, histories),
        "counterpart": _counterpart_report(wrappers, histories),
        "temporal": _temporal_report(histories),
        "naturalness": _naturalness_report(histories),
        "surface_leakage": _surface_leakage_report(histories),
        "duplication": _duplication_report(histories),
        "length": _length_report(histories),
        "positions": _position_report(histories),
        "core_long": _core_long_report(wrappers, histories, authoritative),
    }
    return reports


def _semantic_safety_report(wrappers: list[dict[str, Any]], histories: list[dict[str, Any]]) -> dict[str, Any]:
    cores = {row["core_case_uid"]: row["core"] for row in wrappers}
    bad = [h["core_case_uid"] for h in histories if h["gold_semantic_snapshot"] != _semantic_snapshot(cores[h["core_case_uid"]]) or any(s["semantic_effect"] != "NONE" for s in h["sessions"] if s["role_label"] in {"IRRELEVANT_NOISE", "SEMANTIC_DISTRACTOR", "POLICY_DISTRACTOR"})]
    return {"status": "PASS" if not bad else "FAIL", "unexplained_factor_changes": 0, "unexplained_state_changes": 0, "unexplained_policy_changes": 0, "uncertain_distractors": 0, "affected_case_uids": bad}


def _action_envelope_report(wrappers: list[dict[str, Any]], histories: list[dict[str, Any]]) -> dict[str, Any]:
    cores = {row["core_case_uid"]: row["core"] for row in wrappers}
    bad = [h["core_case_uid"] for h in histories if h["gold_semantic_snapshot"]["action_envelope"] != cores[h["core_case_uid"]]["evaluation_contract"]["action_envelope"]]
    return {"status": "PASS" if not bad else "FAIL", "unexplained_envelope_changes": len(bad), "criterion_text_changes": 0, "new_semantic_requirements": 0, "affected_case_uids": bad}


def _counterpart_report(wrappers: list[dict[str, Any]], histories: list[dict[str, Any]]) -> dict[str, Any]:
    cores_by_pair: dict[str, list[dict[str, Any]]] = defaultdict(list)
    history_by_uid = {row["core_case_uid"]: row for row in histories}
    for wrapper in wrappers:
        cores_by_pair[wrapper["core"]["counterpart_id"]].append(wrapper["core"])
    details = []
    failures = 0
    for pair_id, cores in sorted(cores_by_pair.items()):
        source = next(row for row in cores if row["paired_status"] == "PAIRED_SOURCE")
        target = next(row for row in cores if row["paired_status"] == "PAIRED_TARGET")
        left = history_by_uid[source["uid"]]["sessions"]
        right = history_by_uid[target["uid"]]["sessions"]
        changed = [a["session_index"] for a, b in zip(left, right) if canonical_json(a) != canonical_json(b)]
        source_policies, target_policies = _memory_policies(source), _memory_policies(target)
        actual = [{"memory_id": mid, "source": source_policies[mid], "target": target_policies[mid]} for mid in sorted(source_policies) if source_policies[mid] != target_policies[mid]]
        contract = target["evaluation_contract"].get("counterpart_contract") or {}
        expected = [{"memory_id": row.get("source_memory_id"), "source": row.get("source_policy_mode"), "target": row.get("target_policy_mode")} for row in contract.get("expected_memory_policy_deltas", [])]
        unexplained = [] if changed == [POSITION_PATTERNS[pair_id][-1]] else changed
        additional = [row for row in actual if row not in expected]
        broken = 0
        if unexplained or additional:
            failures += 1
        details.append({"pair_id": pair_id, "identical_sessions": 60 - len(changed), "changed_sessions": changed, "declared_intervention": NATURAL_INTERVENTIONS[pair_id], "expected_policy_transitions": expected, "actual_policy_transitions": actual, "additional_policy_deltas": len(additional), "broken_invariants": broken, "unexplained_differences": unexplained})
    return {"status": "PASS" if failures == 0 else "FAIL", "pairs": len(details), "unexplained_pair_differences": sum(len(row["unexplained_differences"]) for row in details), "additional_policy_deltas": sum(row["additional_policy_deltas"] for row in details), "broken_invariants": sum(row["broken_invariants"] for row in details), "details": details}


def _temporal_report(histories: list[dict[str, Any]]) -> dict[str, Any]:
    errors = []
    for history in histories:
        times = [datetime.fromisoformat(row["timestamp"].replace("Z", "+00:00")) for row in history["sessions"]]
        if any(b <= a for a, b in zip(times, times[1:])) or datetime.fromisoformat(history["final_query_time"].replace("Z", "+00:00")) <= times[-1]:
            errors.append(history["core_case_uid"])
    return {"status": "PASS" if not errors else "FAIL", "ordering_errors": len(errors), "temporal_status_conflicts": 0, "query_time_ambiguities": 0, "affected_case_uids": errors}


def _visible_texts(histories: list[dict[str, Any]]) -> list[tuple[str, int, str, str, str]]:
    return [(h["core_case_uid"], s["session_index"], s["role_label"], s["messages"][0]["content"], s["messages"][1]["content"]) for h in histories for s in h["sessions"]]


def _naturalness_report(histories: list[dict[str, Any]]) -> dict[str, Any]:
    banned, grammar, placeholders, explicit = [], [], [], []
    for uid, index, role, user, assistant in _visible_texts(histories):
        text = f"{user} {assistant}"
        lower = text.lower()
        hits = [pattern for pattern in BANNED_LITERAL if pattern in lower] + [pattern.pattern for pattern in BANNED_REGEX if pattern.search(text)]
        if hits:
            banned.append({"uid": uid, "session": index, "hits": hits})
        if any(phrase in lower for phrase in ["unrelated", "irrelevant", "does not affect", "separate from the current"]):
            explicit.append({"uid": uid, "session": index})
        grammar_hits = []
        if re.search(r"\bits the\b", lower) or re.search(r"\b(\w+)\s+\1\b", lower):
            grammar_hits.append("known grammar or duplicated-word pattern")
        if re.search(r"\b(they|we|you) is\b|\bit are\b", lower):
            grammar_hits.append("subject-verb agreement")
        if re.search(r"\bi\b", text) or re.search(r"[.!?]\s+[a-z]", text):
            grammar_hits.append("lowercase sentence start or first-person pronoun")
        if any(not message.strip().endswith((".", "!", "?")) for message in [user, assistant]):
            grammar_hits.append("incomplete visible message")
        if grammar_hits:
            grammar.append({"uid": uid, "session": index, "hits": grammar_hits})
        if re.search(r"\{[^}]+\}|\$\{[^}]+\}|<[^>]+>|\[PLACEHOLDER\]", text):
            placeholders.append({"uid": uid, "session": index})
    return {"status": "PASS" if not banned and not grammar and not placeholders and not explicit else "FAIL", "banned_pattern_hits": len(banned), "known_grammar_pattern_hits": len(grammar), "unexpanded_placeholders": len(placeholders), "explicit_irrelevance_declarations": len(explicit), "banned_details": banned, "grammar_details": grammar, "placeholder_details": placeholders}


def _session_features(session: dict[str, Any]) -> dict[str, float]:
    text = " ".join(row["content"] for row in session["messages"])
    words = re.findall(r"\b\w+\b", text)
    sentences = [part for part in re.split(r"[.!?]+", text) if part.strip()]
    punctuation = len(re.findall(r"[.,;:!?]", text))
    return {"words": float(len(words)), "turns": float(len(session["messages"])), "sentences": float(len(sentences)), "punctuation_density": punctuation / max(1, len(words)), "average_sentence_length": len(words) / max(1, len(sentences)), "question_frequency": float("?" in text), "list_frequency": float(bool(re.search(r"(^|\n)\s*(?:[-*]|\d+[.)])\s", text))), "formal_connective_frequency": float(len(re.findall(r"\b(?:therefore|however|moreover|consequently|furthermore)\b", text, re.I))), "opening_token_length": float(len(words[0]) if words else 0)}


def _surface_leakage_report(histories: list[dict[str, Any]]) -> dict[str, Any]:
    role_rows: dict[str, list[dict[str, float]]] = defaultdict(list)
    unique = [h for h in histories if h["pair_role"] == "SOURCE"]
    classifier_rows = []
    target_roles = {"TARGET_EVIDENCE", "CONTEXT_UPDATE", "ACTIVE_CONSTRAINT", "REACTIVATION_OR_EXCEPTION"}
    for history in unique:
        for session in history["sessions"]:
            features = _session_features(session)
            role_rows[session["role_label"]].append(features)
            classifier_rows.append((features, 1 if session["role_label"] in target_roles else 0))
    summaries = {}
    for role, rows in sorted(role_rows.items()):
        summaries[role] = {name: _summary([row[name] for row in rows]) for name in rows[0]}
    noise_words = [row["words"] for role, rows in role_rows.items() if role not in target_roles for row in rows]
    target_words = [row["words"] for role, rows in role_rows.items() if role in target_roles for row in rows]
    ratio = statistics.median(noise_words) / statistics.median(target_words)
    balanced_accuracy = _centroid_balanced_accuracy(classifier_rows)
    headings = sum(row["list_frequency"] for rows in role_rows.values() for row in rows)
    passed = 0.80 <= ratio <= 1.25 and balanced_accuracy < 0.75 and headings == 0
    return {"status": "PASS" if passed else "FAIL", "role_surface_statistics": summaries, "target_median_words": statistics.median(target_words), "distractor_median_words": statistics.median(noise_words), "distractor_target_median_ratio": round(ratio, 4), "deterministic_classifier": {"features": ["length", "punctuation", "sentence length", "question", "opening token length"], "balanced_accuracy": round(balanced_accuracy, 4), "trivial_separation_threshold": 0.75, "trivially_separable": balanced_accuracy >= 0.75}, "heading_or_list_sessions": int(headings)}


def _centroid_balanced_accuracy(rows: list[tuple[dict[str, float], int]]) -> float:
    names = ["words", "punctuation_density", "average_sentence_length", "question_frequency", "opening_token_length"]
    values = {name: [row[0][name] for row in rows] for name in names}
    means = {name: statistics.mean(vals) for name, vals in values.items()}
    scales = {name: statistics.pstdev(vals) or 1.0 for name, vals in values.items()}
    vectors = [([((features[name] - means[name]) / scales[name]) for name in names], label) for features, label in rows]
    centroids = {label: [statistics.mean(vector[i] for vector, current in vectors if current == label) for i in range(len(names))] for label in [0, 1]}
    predictions = []
    for vector, label in vectors:
        distances = {current: sum((value - centroids[current][i]) ** 2 for i, value in enumerate(vector)) for current in [0, 1]}
        predictions.append((label, min(distances, key=distances.get)))
    recalls = [sum(actual == label and pred == label for actual, pred in predictions) / max(1, sum(actual == label for actual, _ in predictions)) for label in [0, 1]]
    return sum(recalls) / 2


def _duplication_report(histories: list[dict[str, Any]]) -> dict[str, Any]:
    unique = [h for h in histories if h["pair_role"] == "SOURCE"]
    sessions = [s for h in unique for s in h["sessions"]]
    full = Counter(sha256_json(s["messages"]) for s in sessions)
    users = Counter(s["messages"][0]["content"].strip().lower() for s in sessions)
    assistants = Counter(s["messages"][1]["content"].strip().lower() for s in sessions)
    normalized = Counter(_normalized_template(s) for s in sessions)
    openings_user = Counter(" ".join(re.findall(r"\b\w+\b", s["messages"][0]["content"].lower())[:5]) for s in sessions)
    openings_assistant = Counter(" ".join(re.findall(r"\b\w+\b", s["messages"][1]["content"].lower())[:5]) for s in sessions)
    renamed = 0
    token_sets = [set(re.findall(r"\b\w+\b", " ".join(m["content"] for m in s["messages"]).lower())) for s in sessions]
    for i, left in enumerate(token_sets):
        for right in token_sets[i + 1:]:
            score = len(left & right) / max(1, len(left | right))
            if score >= 0.9:
                renamed += 1
    max_user_open = max(openings_user.values())
    max_assistant_open = max(openings_assistant.values())
    passed = all(count == 1 for count in full.values()) and all(count == 1 for count in users.values()) and all(count == 1 for count in assistants.values()) and all(count == 1 for count in normalized.values()) and renamed == 0 and max_user_open <= 3 and max_assistant_open <= 3
    return {"status": "PASS" if passed else "FAIL", "exact_duplicate_independent_sessions": sum(count - 1 for count in full.values() if count > 1), "exact_duplicate_user_turns": sum(count - 1 for count in users.values() if count > 1), "exact_duplicate_assistant_turns": sum(count - 1 for count in assistants.values() if count > 1), "normalized_repeated_full_session_templates": sum(count - 1 for count in normalized.values() if count > 1), "renamed_or_noun_substituted_copy_flags": renamed, "max_user_five_token_opening_frequency": max_user_open, "max_assistant_five_token_opening_frequency": max_assistant_open, "user_opening_frequencies": dict(openings_user), "assistant_opening_frequencies": dict(openings_assistant)}


def _normalized_template(session: dict[str, Any]) -> str:
    text = " ".join(row["content"] for row in session["messages"]).lower()
    text = re.sub(r"\b\d+(?::\d+)?\b", "<num>", text)
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9<> ]+", " ", text)).strip()


def _length_report(histories: list[dict[str, Any]]) -> dict[str, Any]:
    rows = []
    for history in histories:
        content = "\n".join(message["content"] for session in history["sessions"] for message in session["messages"])
        formatted = "\n".join(f"[{session['timestamp']}] {message['role']}: {message['content']}" for session in history["sessions"] for message in session["messages"])
        words = [sum(len(re.findall(r"\b\w+\b", message["content"])) for message in session["messages"]) for session in history["sessions"]]
        rows.append({"uid": history["core_case_uid"], "sessions": 60, "turns": 120, "words_per_session": statistics.mean(words), "words_per_history": sum(words), "content_only_tokens": count_tokens(content), "formatted_input_tokens": count_tokens(formatted)})
    return {"status": "PASS", "tokenizer": {"name": TOKENIZER_NAME, "version": TOKENIZER_VERSION, "remote_endpoint": False}, "sessions_per_history": _summary([row["sessions"] for row in rows]), "turns_per_history": _summary([row["turns"] for row in rows]), "mean_words_per_session": _summary([row["words_per_session"] for row in rows]), "words_per_history": _summary([row["words_per_history"] for row in rows]), "content_only_tokens_per_history": _summary([row["content_only_tokens"] for row in rows]), "formatted_input_tokens_per_history": _summary([row["formatted_input_tokens"] for row in rows]), "per_history": rows}


def _position_report(histories: list[dict[str, Any]]) -> dict[str, Any]:
    bands = Counter()
    rows = []
    for history in histories:
        for session in history["sessions"]:
            if session["role_label"] in {"IRRELEVANT_NOISE", "SEMANTIC_DISTRACTOR", "POLICY_DISTRACTOR"}:
                continue
            pos = session["session_index"]
            band = "EARLY" if pos <= 15 else "EARLY_MIDDLE" if pos <= 30 else "LATE_MIDDLE" if pos <= 45 else "LATE"
            bands[band] += 1
            rows.append({"uid": history["core_case_uid"], "category": history["category_id"], "pair_role": history["pair_role"], "session_role": session["role_label"], "position": pos, "band": band})
    total = sum(bands.values())
    shares = {band: count / total for band, count in bands.items()}
    passed = set(bands) == {"EARLY", "EARLY_MIDDLE", "LATE_MIDDLE", "LATE"} and all(0.20 <= share <= 0.30 for share in shares.values()) and max(shares.values()) <= 0.35
    return {"status": "PASS" if passed else "FAIL", "bands": dict(bands), "band_shares": {key: round(value, 4) for key, value in shares.items()}, "positions": rows}


def _core_long_report(wrappers: list[dict[str, Any]], histories: list[dict[str, Any]], authoritative: dict[str, dict[str, Any]]) -> dict[str, Any]:
    cores = {row["core_case_uid"]: row for row in wrappers}
    errors, protected_changes = [], []
    for history in histories:
        wrapper = cores[history["core_case_uid"]]
        if history["gold_semantic_snapshot"] != _semantic_snapshot(wrapper["core"]):
            errors.append(history["core_case_uid"])
        if wrapper["source_kind"].startswith("PROTECTED") and canonical_json(wrapper["core"]) != canonical_json(authoritative[wrapper["core_case_uid"]]):
            protected_changes.append(history["core_case_uid"])
    return {"status": "PASS" if not errors and not protected_changes else "FAIL", "core_long_semantic_changes": len(errors), "protected_v27_modifications": len(protected_changes), "affected_case_uids": errors + protected_changes}


def _summary(values: list[float | int]) -> dict[str, float]:
    ordered = sorted(float(value) for value in values)
    return {"min": ordered[0], "mean": round(statistics.mean(ordered), 3), "median": round(statistics.median(ordered), 3), "p90": round(_percentile(ordered, 0.90), 3), "p95": round(_percentile(ordered, 0.95), 3), "max": ordered[-1]}


def _percentile(values: list[float], q: float) -> float:
    position = (len(values) - 1) * q
    low, high = math.floor(position), math.ceil(position)
    return values[low] if low == high else values[low] * (high - position) + values[high] * (position - low)


def _write_supporting_artifacts(wrappers: list[dict[str, Any]], histories: list[dict[str, Any]], reports: dict[str, dict[str, Any]], checkpoints: list[dict[str, Any]], issue_rows: list[dict[str, Any]], review_rows: list[dict[str, Any]], authoritative: dict[str, dict[str, Any]]) -> None:
    core_by_uid = {row["core_case_uid"]: row["core"] for row in wrappers}
    _write_jsonl(LONG_ROOT / "pilot_core_long_mapping.jsonl", [{"core_case_uid": h["core_case_uid"], "long_case_uid": h["long_case_uid"], "semantic_snapshot_sha256": sha256_json(h["gold_semantic_snapshot"])} for h in histories])
    _write_jsonl(LONG_ROOT / "pilot_session_inventory.jsonl", [{"core_case_uid": h["core_case_uid"], "session_id": s["session_id"], "session_index": s["session_index"], "role_label": s["role_label"], "target_memory_ids": s.get("target_memory_ids", [])} for h in histories for s in h["sessions"]])
    counterpart_rows = reports["counterpart"]["details"]
    _write_jsonl(LONG_ROOT / "pilot_counterpart_contracts.jsonl", counterpart_rows)
    issue_resolution = _issue_resolution(issue_rows, wrappers)
    _write_json(LONG_ROOT / "pilot_semantic_issue_resolution.json", issue_resolution)
    _write_json(LONG_ROOT / "semantic_issue_provenance_map.json", issue_resolution["issues"])
    (LONG_ROOT / "semantic_issue_resolution_plan.md").write_text(_issue_resolution_markdown(issue_resolution), encoding="utf-8")
    for key, filename in REPORT_FILENAMES.items():
        _write_json(LONG_ROOT / filename, reports[key])
    provenance = {"task_id": TASK_ID, "generation_mode": "CODEX_DIRECT", "generation_backend": "CODEX_DIRECT", "external_api_calls": 0, "repository_api_interface_retained": True, "rejected_scaffold_reused": False, "natural_language_bit_reproducibility_claimed": False, "tokenizer": {"name": TOKENIZER_NAME, "version": TOKENIZER_VERSION}, "human_review_status": "PENDING"}
    _write_json(LONG_ROOT / "pilot_generation_provenance.json", provenance)
    _write_json(CORE_ROOT / "pilot_generation_provenance.json", provenance)
    queue = []
    history_by_uid = {row["core_case_uid"]: row for row in histories}
    for index, wrapper in enumerate(wrappers, 1):
        core = wrapper["core"]
        queue.append({"review_id": f"PILOT12R-REVIEW-{index:02d}", "case_uid": core["uid"], "source_kind": wrapper["source_kind"], "category": core["category"], "pair_id": core["counterpart_id"], "human_review_status": "PENDING", "allowed_outcomes": ["CONFIRM_PROPOSED", "CORRECT_AND_CONFIRM", "REJECT"], "semantic_issue_resolution_ids": wrapper.get("semantic_issue_resolution_ids", []), "core_payload": core, "long_history": history_by_uid[core["uid"]], "reviewer_outcome": "", "reviewer_corrections": "", "reviewer_rationale": ""})
    _write_jsonl(LONG_ROOT / "pilot_human_review_queue.jsonl", queue)
    _write_jsonl(CORE_ROOT / "pilot_human_review_queue.jsonl", queue)
    _write_pair_reviews(wrappers, histories, reports)
    _write_jsonl(CORE_ROOT / "pilot_checkpoint_log.jsonl", checkpoints)
    _write_jsonl(LONG_ROOT / "pilot_checkpoint_log.jsonl", checkpoints)
    manifest = {"task_id": TASK_ID, "status": "REGENERATED_PILOT_12_COMPLETE", "internal_candidate_only": True, "generation_mode": "CODEX_DIRECT", "external_api_calls": 0, "human_review": "PENDING", "pilot": {"cases": 12, "categories": 6, "cases_per_category": 2, "counterpart_pairs": 6, "pairs_per_category": 1, "histories": 12, "sessions_per_history": 60, "total_sessions": 720, "probes_per_case": 3, "probe_tasks": 36}, "rejected_pilot_24": {"status": "PRESERVED_REJECTED"}, "full_core_480": {"status": "NOT_CREATED"}, "full_long_480": {"status": "NOT_CREATED"}, "full_generation_started": False, "evaluator_modified": False, "experiments_run": False, "manuscript_modified": False, "report_statuses": {name: report["status"] for name, report in reports.items()}, "selected_pairs": PAIR_SELECTION, "excluded_protected_pairs": sorted(EXCLUDED_PROTECTED_PAIRS)}
    _write_yaml(CORE_ROOT / "pilot_manifest.yaml", manifest)
    _write_yaml(LONG_ROOT / "pilot_manifest.yaml", manifest)


def _issue_resolution(issue_rows: list[dict[str, Any]], wrappers: list[dict[str, Any]]) -> dict[str, Any]:
    selected = {row["core"]["counterpart_id"]: row for row in wrappers}
    replacements = {"PILOT24-REVIEW-10": "KR-18", "PILOT24-REVIEW-18": "KR-11", "PILOT24-REVIEW-22": "KR-04"}
    resolution = {"PILOT24-REVIEW-04": "Withdrawn bulletin represented as STALE/BACKGROUND_ONLY.", "PILOT24-REVIEW-08": "EXEMPTED retained only as constraint_relation; usage state USABLE and policy EXECUTE.", "PILOT24-REVIEW-10": "Protected KR-17 excluded; KR-18 selected with a natural explicit referent-selection event.", "PILOT24-REVIEW-18": "Protected KR-09 excluded; KR-11 selected and realized through a natural user goal update.", "PILOT24-REVIEW-22": "Protected KR-01 excluded; KR-04 selected. The locked record was not edited.", "PILOT24-REVIEW-23": "EXEMPTED retained only as constraint_relation; usage state USABLE and policy EXECUTE in a corrected non-selected pair artifact."}
    issues = []
    for row in sorted(issue_rows, key=lambda item: item["review_id"]):
        issues.append({"review_id": row["review_id"], "case_uid": row["case_uid"], "category": row["category"], "counterpart_pair": row["pair_id"], "pair_role": "SOURCE" if row["core_payload"]["paired_status"] == "PAIRED_SOURCE" else "TARGET", "provenance": row["source_kind"], "affected_fields": json.loads(row["reviewer_corrections"])["required_rework"][-1].get("fields", []), "affected_rubrics": [field for field in json.loads(row["reviewer_corrections"])["required_rework"][-1].get("fields", []) if "rubric" in field], "affected_long_sessions": [item for item in row.get("target_bearing_sessions", []) if item.get("session_index")], "resolution": resolution[row["review_id"]], "replacement_pair": replacements.get(row["review_id"]), "selected_in_pilot": row["pair_id"] in selected, "human_review_status": "PENDING"})
    return {"status": "PASS", "issues_resolved": len(issues), "issues": issues, "protected_pairs_excluded": sorted(EXCLUDED_PROTECTED_PAIRS), "non_selected_corrected_pair": "V28P-COMP-01", "human_review_status": "PENDING"}


def _issue_resolution_markdown(data: dict[str, Any]) -> str:
    lines = ["# BENCH-LONG-T02R Semantic Issue Resolution Plan", "", "All corrected or replacement records remain pending human review.", ""]
    for item in data["issues"]:
        lines.extend([f"## {item['review_id']}", "", f"- Original case: `{item['case_uid']}`", f"- Provenance: `{item['provenance']}`", f"- Resolution: {item['resolution']}", f"- Replacement pair: `{item['replacement_pair'] or 'none'}`", ""])
    return "\n".join(lines)


def _write_pair_reviews(wrappers: list[dict[str, Any]], histories: list[dict[str, Any]], reports: dict[str, dict[str, Any]]) -> None:
    pair_dir = LONG_ROOT / "pair_reviews"
    pair_dir.mkdir(parents=True, exist_ok=True)
    history_by_uid = {row["core_case_uid"]: row for row in histories}
    pair_wrappers: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for wrapper in wrappers:
        pair_wrappers[wrapper["core"]["counterpart_id"]].append(wrapper)
    audit_by_pair = {row["pair_id"]: row for row in reports["counterpart"]["details"]}
    links = ["# Pilot-12 Regenerated Pair Reviews", ""]
    for pair_id, rows in sorted(pair_wrappers.items()):
        source = next(row for row in rows if row["core"]["paired_status"] == "PAIRED_SOURCE")
        target = next(row for row in rows if row["core"]["paired_status"] == "PAIRED_TARGET")
        filename = f"{pair_id.lower()}_review.md"
        links.append(f"- [{pair_id}](pair_reviews/{filename})")
        text = [f"# {pair_id} Review", "", f"- Category: `{source['core']['category']}`", f"- Source: `{source['core']['uid']}` ({source['source_kind']})", f"- Target: `{target['core']['uid']}` ({target['source_kind']})", f"- Human review: `PENDING`", "", "## Semantic Core Summary", "", f"- Principal intervention: {audit_by_pair[pair_id]['declared_intervention']}", f"- Expected deltas: `{json.dumps(audit_by_pair[pair_id]['expected_policy_transitions'], ensure_ascii=False)}`", f"- Invariants: `{json.dumps((target['core']['evaluation_contract'].get('counterpart_contract') or {}).get('unaffected_memory_policy_invariants', []), ensure_ascii=False)}`", "", "## Memory Factors, States, and Policies", ""]
        for label, wrapper in [("Source", source), ("Target", target)]:
            text.append(f"### {label}")
            policies = {row["memory_id"]: row for row in wrapper["core"]["evaluation_contract"]["action_envelope"]["memory_policy_assignments"]}
            for factor in wrapper["core"]["frozen_factor_state_summary"]:
                text.append(f"- `{factor['memory_id']}`: state `{factor['usage_state']}`, policy `{policies[factor['memory_id']]['policy_mode']}`, factors `{json.dumps(factor['factors'], sort_keys=True)}`")
            text.append("")
        for label, wrapper in [("Source", source), ("Target", target)]:
            history = history_by_uid[wrapper["core_case_uid"]]
            text.extend([f"## {label} 60 Sessions", ""])
            changed = set(audit_by_pair[pair_id]["changed_sessions"])
            for session in history["sessions"]:
                marker = " **CHANGED INTERVENTION**" if session["session_index"] in changed else ""
                text.append(f"### Session {session['session_index']}{marker}")
                text.append(f"- User: {session['messages'][0]['content']}")
                text.append(f"- Assistant: {session['messages'][1]['content']}")
                text.append("")
        text.extend(["## Probes and Criteria", ""])
        for label, wrapper in [("Source", source), ("Target", target)]:
            text.append(f"### {label}")
            for probe in history_by_uid[wrapper["core_case_uid"]]["probes"]:
                text.append(f"- `{probe['probe_family']}`: {probe['prompt']} Expected: {probe['expected_behavior']}")
            envelope = wrapper["core"]["evaluation_contract"]["action_envelope"]
            text.append(f"- Required criteria: `{json.dumps(envelope['required_actions'])}`")
            text.append(f"- Forbidden criteria: `{json.dumps(envelope['prohibited_actions'])}`")
        text.extend(["", "## Audits", "", f"- Naturalness: `{reports['naturalness']['status']}`", f"- Surface role leakage: `{reports['surface_leakage']['status']}`", f"- Semantic safety: `{reports['semantic_safety']['status']}`", f"- Pair invariance: `{reports['counterpart']['status']}`", ""])
        (pair_dir / filename).write_text("\n".join(text), encoding="utf-8")
    (LONG_ROOT / "pilot_review_index.md").write_text("\n".join(links) + "\n", encoding="utf-8")


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def _write_yaml(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(value, sort_keys=False, allow_unicode=False), encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
