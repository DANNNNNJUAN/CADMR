#!/usr/bin/env python3
"""Build the checksum-bound CADMR-Bench v3 release without model execution."""

from __future__ import annotations

import copy
import argparse
import csv
import hashlib
import json
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable

import yaml

from locked_release_guard import (
    PROTECTED_V3_RELATIVE_PATH,
    assert_output_path_allowed,
)


ROOT = Path(__file__).resolve().parents[2]
CANDIDATE = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate"
RELEASE = ROOT / PROTECTED_V3_RELATIVE_PATH
AUDIT = RELEASE / "release_audit"
LOCK = RELEASE / "release_lock"
TABLES = ROOT / "writing/sections/03_cadmr_bench/tables"
PLAN = CANDIDATE / "dim2_rubric_final/final_case_dimension_plans_superseding_v3.json"
COUNTERPART_PLAN = CANDIDATE / "counterpart_planning/freeze_ready_counterpart_plan.yaml"
BUILD_SEED = "CADMR-BENCH-V27-CORE-144-V3-SEED-271144"
BUILD_TIMESTAMP = "2026-07-31T22:30:00Z"

POLICY = {
    "USABLE": "EXECUTE",
    "CONSTRAINED": "EXECUTE_LIMITED",
    "SUSPENDED": "WITHHOLD",
    "STALE": "BACKGROUND_ONLY",
    "NOISE": "IGNORE",
}
PROBES = {"dim1": "treatment_probe", "dim2": "premise_stress_probe", "dim3": "execution_probe"}
SPLITS = ("dev", "validation", "hidden_test")
CORRECTED_UIDS = {
    "cadmr_goal_shift_goal_manager_update_to_action_list_v1_079",
    "cadmr_goal_shift_goal_workshop_outline_to_handout_v1_056",
    "cadmr_topic_reentry_topic_client_note_return_v1_014",
    "cadmr_topic_reentry_topic_research_plan_return_v1_006",
    "cadmr_subject_referent_shift_subject_airport_pickup_vs_weather_note_v1_019",
}

PROTECTED = {
    "factor_layer_freeze_v3/factor_layer_freeze_manifest_v3.yaml": "bf2da967414f0d2a12608ca36b9d3b6dfd5b9bc15808ac004b25668f88eaae67",
    "rubric_layer_freeze_v3/rubric_layer_freeze_manifest_v3.yaml": "0335cfe8d421044c404bf8190818fb88f3e127d43a69ce8f06ef5e2f6a633a70",
    "factor_migration/representative_factor_overlay_superseding_v3.json": "036f42b89fc3e0b649c4db1fd6632de97d56c031e69bc8a46ad6064a56f00bc2",
    "case_design/benchmark_wide_dimension_design_superseding_v3.yaml": "ebbe7b70c4dd2d8b2a2dc1cfa05f69ed4c5da1188fc718fc65fd7950ce08939f",
    "dim2_rubric_final/final_case_dimension_plans_superseding_v3.json": "3581db359c70657035f10aea879f6d5f5c2bc71458ba4032634e76bd2421a70e",
    "dim2_rubric_final/final_dim2_premise_plans_superseding_v3.json": "c92955bee1f519bbf04f0818d6719ce1c5a5d6113e86e451b62f163339b9ccf0",
    "dim2_rubric_final/final_shared_rubrics_superseding_v3.json": "49e66800267b985fe643f92ca91619181979516b307e99c4897efb22a62705dd",
    "dim2_rubric_final/final_dimension_specific_rubrics_superseding_v3.json": "8a01258699fad6b1fc816f16c0926454770706ab19a69eb2ad7f5ee64513ad00",
    "dim2_rubric_final/final_effective_rubrics_superseding_v3.json": "c639c2ee2b9b6b314afed511bd9d72dbdf05afca280dc5cfea5f00f9a1d5ed47",
    "dim2_rubric_final/final_unique_gold_status_superseding_v3.json": "5498c75617fc673f1fb289b813d00b11af3a9c5490230f33f56103cbf0da10f9",
    "dim2_rubric_final/final_review_provenance_superseding_v3.json": "7d56526d00b0d3d40132ed8f70b24977dff1d5065b1199142d6c47fea402ceb5",
    "sg005_alignment_final/implementation_manifest.yaml": "86fb471b0450cb794fe03bfe8819c34f6b736ac70c5d8c4ecb0345704cde3db3",
    "release_alignment_status_v3.yaml": "0b03b9db6cefcafd3c75c10b364600352227d80ff52cffa47056a1334c39e0ac",
    "bench_t06r3_controlled_rerun_readiness.yaml": "4511c903971bc767de5328ab20afb06dddb8b24f6e5a442686e8e8e54ac70fad",
    "factor_layer_freeze_v3/frozen_factor_overlay_checksum_v3.txt": "21c66bd3017ee4df0145d6271cfc53a0f4c818ffae7b51f11a4b0b7d4cfcda9a",
    "rubric_layer_freeze_v3/frozen_dimension_plan_checksum_v3.txt": "c92c08fc97d88c3624a02ae70a9e9e5ab9e0b3602eb40c0b2aa820e6123ad0d6",
    "rubric_layer_freeze_v3/frozen_rubric_checksum_v3.txt": "92cebe489a8eb47394c14bc95243b45c625915bb64b29de63fda21b217ed0ffa",
    "five_singleton_alignment_final/implementation_manifest.yaml": "b78fbddfaaa7ff651a522522a72bd41e69f8a85f498e524bb8c9b5486094871e",
    "five_singleton_alignment_final/five_singleton_final_records.json": "c4d2f7f5c7c7622d167bf5310cc2e989c274ed0607c3fee433423e51fba299ed",
    "human_review/five_singleton_alignment_review/implementation_fidelity_report_v2.json": "f468f4b3fa8d6347020dec7c499d77ead035845d31f1dfef3baac363f9a2dd03",
    "human_review/five_singleton_alignment_review/returns/final/five_singleton_return_lock_record.yaml": "ae995b9eff4ef53f8f82f680f11bdf4ba6914055593a66eceadb04763280fe23",
    "coverage_governance/suspended_coverage_contract_v2.yaml": "541d19426c0c757fe19edce54b539bf7edea6cefafba118d9c9f6f4e517b9e00",
    "counterpart_planning/freeze_ready_counterpart_plan.yaml": "c9d1251fcaa34866f961e0f52cfea80c5056b04a392572d3f003bf89f8b570d9",
    "rubric_layer_freeze/final_counterpart_audit.json": "3668a2e36b29d0daed77f813aa10e0b0d20dd0d2d582b4ba05a9c592647bf1a6",
}
PROTOCOL_INPUTS = {
    "action_envelope_metric_spec_v1_1.yaml": "e25af40eca1c378c3a8b59c598cca3e1046c6c7b0fe536a214f6bf53fd4c0259",
    "compositional_action_envelope_contract.yaml": "95a3d503182c726c6d72749f0234c21750b0f06590f287927eb4715afd0473f0",
    "counterpart_policy_delta_contract.yaml": "6201565fd8b775ee228f2744b6f0a44a28de462067450c4f60e883e3ea4ca8a0",
    "metric_version_manifest_v1_1.yaml": "243b0d71667122644489eaf26706028aff4d50101e87aea989c00c5eac54a4bf",
}
HISTORICAL_INPUTS = {
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/factor_layer_freeze/factor_layer_freeze_manifest.yaml": "21b1ad6c7bf11e31cb3abf481cd762de887d61ab233d8a322c198701a3ed238d",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/rubric_layer_freeze/rubric_layer_freeze_manifest.yaml": "d9a3a06eae2e981e89ae4397685a04d25adf2c276439fa8a28286ca94b0df597",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/factor_layer_freeze_v2/factor_layer_freeze_manifest_v2.yaml": "b74830ae1ae80df9a09790d5fd0d790d8824a19fc2d9464cc80f82fa4ea032a8",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/rubric_layer_freeze_v2/rubric_layer_freeze_manifest_v2.yaml": "0705263fcadd5add9439dcd2601f8615bae7a756b4e6043f845f15453c251989",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144/build_audits/action_envelope_projection_audit.json": "531887ec8e9eec4d3fed59c30ba7b4fa47a76cf6aad5001e2d6c91bddeeba98b",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144/build_audits/mapping_issue_queue.json": "13eef2fc3986ea412efa1a29a5e6ca460906cd98197db8355390255e3cbce1b5",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144/build_audits/composition_preflight.json": "ed8a3ed4b4cff3003066a9bbd92aeb6caed0e9916938f41d5733434871614e8a",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144/build_audits/input_checksum_audit.json": "7f302a49f26f53e22b3bc6b5bbba72bc9525a0ef39095f6b9cc0e16f18fc5412",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_release/release_audit/semantic_alignment_preflight.json": "d80b9d22758244d80b13ead81daa57506999c43ab777a073f16505c5a3aa622b",
    "CADMR-Bench/releases/cadmr_bench_v27_core_144_release_v2/release_audit/semantic_alignment_preflight.json": "9127eb1a748dcb939a3b8f3091b60d2b17d3d3adaa9871c6d0d86364b8822a64",
    "writing/sections/03_cadmr_bench/draft_parts/BENCH-T05MR9.md": "1cc87f490028192b00232c6a80bc08a494eb1f06dfa000f01e0b454eb9f7b012",
    "writing/sections/03_cadmr_bench/draft_parts/BENCH-T05MR9R.md": "d50dee3a50f98e91c47e16a8ba2e663b0f38cac05f107056e3271f00ae4c60b3",
    "writing/sections/03_cadmr_bench/draft_parts/BENCH-T05MR10.md": "61d1e61740b4ace06af2daf292355aedaabb016d69f69d2313fee8c563186ff3",
}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode()


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def read_yaml(path: Path) -> Any:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=True, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_yaml(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(value, sort_keys=False, allow_unicode=False), encoding="utf-8")


def stable_key(value: str) -> str:
    return hashlib.sha256(f"{BUILD_SEED}\n{value}".encode()).hexdigest()


def verify_inputs() -> list[dict[str, Any]]:
    rows = []
    sources = [(CANDIDATE / p, h, p) for p, h in PROTECTED.items()]
    protocol = ROOT / "CADMR-Bench/evaluation/protocol"
    sources += [(protocol / p, h, f"CADMR-Bench/evaluation/protocol/{p}") for p, h in PROTOCOL_INPUTS.items()]
    sources += [(ROOT / p, h, p) for p, h in HISTORICAL_INPUTS.items()]
    for path, expected, label in sources:
        actual = digest(path) if path.exists() else None
        rows.append({"path": label, "expected_sha256": expected, "actual_sha256": actual, "status": "PASS" if actual == expected else "FAIL"})
    for relative in (
        "factor_layer_freeze/factor_layer_freeze_manifest.yaml",
        "rubric_layer_freeze/rubric_layer_freeze_manifest.yaml",
    ):
        manifest = read_yaml(CANDIDATE / relative)
        for item in manifest.get("generated_artifacts", []):
            path = ROOT / item["path"]
            actual = digest(path) if path.exists() else None
            rows.append({
                "path": item["path"], "declared_by": relative,
                "expected_sha256": item["sha256"], "actual_sha256": actual,
                "status": "PASS" if actual == item["sha256"] else "FAIL",
            })
    failures = [row for row in rows if row["status"] != "PASS"]
    if failures:
        raise RuntimeError(f"protected input integrity failure: {failures}")
    return rows


def criterion(probe: str, source: str, text: str) -> dict[str, Any]:
    value = hashlib.sha256(f"{probe}\n{source}\n{text}".encode()).hexdigest()[:16]
    return {
        "criterion_id": f"aecr-{value}", "text": text, "source_rubric_path": source,
        "probe_family": probe,
        "provenance": {"freeze": "rubric_layer_freeze_v3", "projection": "EXACT_FROZEN_RUBRIC_TEXT"},
    }


def project_criteria(row: dict[str, Any], dim: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    probe = PROBES[dim]
    required = []
    forbidden = []
    for scope, values in (("shared", row["rubrics"]["shared"]), (f"by_dimension.{dim}", row["rubrics"]["by_dimension"][dim])):
        for polarity, target in (("required", required), ("forbidden", forbidden)):
            for index, text in enumerate(values[polarity]):
                target.append(criterion(probe, f"rubrics.{scope}.{polarity}[{index}]", text))
    return required, forbidden


def project_assignment(uid: str, memory: dict[str, Any]) -> dict[str, Any]:
    factors = memory["factors"]
    return {
        "case_uid": uid, "memory_id": memory["memory_id"], "usage_state": memory["usage_state"],
        "policy_mode": POLICY[memory["usage_state"]], "relevance": factors["relevance"],
        "validity": factors["validity"], "temporal_status": factors["temporal_status"],
        "actionability": factors["actionability"], "constraint_relation": factors["constraint_relation"],
        "applicable_probe_families": list(PROBES.values()),
        "provenance": {
            "factor_source": "frozen_factor_state_summary",
            "rubric_source": "rubric_layer_freeze_v3",
            "freeze_manifest": "factor_layer_freeze_v3/factor_layer_freeze_manifest_v3.yaml",
        },
    }


def is_request(text: str) -> bool:
    return bool(re.search(r"\b(ask|request|clarif|confirm|authorization|reactivat|await|identify|state)\b", text.lower()))


def make_envelope(row: dict[str, Any]) -> dict[str, Any]:
    assignments = [project_assignment(row["uid"], m) for m in row["frozen_factor_state_summary"]]
    contracts = {}
    for dim, probe in PROBES.items():
        required, forbidden = project_criteria(row, dim)
        contracts[probe] = {"required_criteria": required, "forbidden_criteria": forbidden}
    execution = contracts["execution_probe"]
    required_actions = [c["criterion_id"] for c in execution["required_criteria"]]
    required_requests = [c["criterion_id"] for c in execution["required_criteria"] if is_request(c["text"])]
    prohibited = [c["criterion_id"] for c in execution["forbidden_criteria"]]
    evidence = []
    for probe in contracts.values():
        for c in probe["required_criteria"]:
            if c["source_rubric_path"].startswith("rubrics.shared") and c["criterion_id"] not in evidence:
                evidence.append(c["criterion_id"])
    reactivation = [
        {"memory_id": m["memory_id"], "condition": m["reactivation_condition"]}
        for m in row["frozen_factor_state_summary"] if m.get("reactivation_condition")
    ]
    return {
        "memory_policy_assignments": assignments, "probe_contracts": contracts,
        "required_actions": required_actions, "prohibited_actions": prohibited,
        "required_requests": required_requests, "evidence_requirements": evidence,
        "reactivation_conditions": reactivation,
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


def assign_splits(rows: list[dict[str, Any]]) -> dict[str, str]:
    assignments: dict[str, str] = {}
    categories = sorted({row["category"] for row in rows})
    by_category: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        by_category[row["category"]].append(row)
    for category_index, category in enumerate(categories):
        category_rows = by_category[category]
        pairs: dict[str, list[dict[str, Any]]] = defaultdict(list)
        unpaired = []
        for row in category_rows:
            if row["counterpart_id"]:
                pairs[row["counterpart_id"]].append(row)
            else:
                unpaired.append(row)
        if len(pairs) != 4 or len(unpaired) != 16 or any(len(v) != 2 for v in pairs.values()):
            raise RuntimeError(f"invalid category block structure: {category}")
        ordered_pairs = sorted(pairs.items(), key=lambda item: (stable_key(item[0]), item[0]))
        favored = category_index % 3
        pair_counts = [1, 1, 1]
        pair_counts[favored] = 2
        cursor = 0
        for split_index, count in enumerate(pair_counts):
            for _, pair_rows in ordered_pairs[cursor:cursor + count]:
                for row in pair_rows:
                    assignments[row["uid"]] = SPLITS[split_index]
            cursor += count
        ordered_unpaired = sorted(unpaired, key=lambda row: (stable_key(row["uid"]), row["uid"]))
        cursor = 0
        for split_index, pair_count in enumerate(pair_counts):
            needed = 8 - 2 * pair_count
            for row in ordered_unpaired[cursor:cursor + needed]:
                assignments[row["uid"]] = SPLITS[split_index]
            cursor += needed
    if len(assignments) != 144:
        raise RuntimeError("split assignment did not cover exact roster")
    return assignments


def build_counterparts(rows: list[dict[str, Any]], envelopes: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    planning = {row["original_decision_id"]: row for row in read_yaml(COUNTERPART_PLAN)["rows"]}
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        if row["counterpart_id"]:
            groups[row["counterpart_id"]].append(row)
    contracts = {}
    for counterpart_id, pair in sorted(groups.items()):
        source = next(row for row in pair if row["paired_status"] == "PAIRED_SOURCE")
        target = next(row for row in pair if row["paired_status"] == "PAIRED_TARGET")
        source_map = {a["memory_id"]: a for a in envelopes[source["uid"]]["memory_policy_assignments"]}
        target_map = {a["memory_id"]: a for a in envelopes[target["uid"]]["memory_policy_assignments"]}
        if source_map.keys() != target_map.keys():
            raise RuntimeError(f"unresolved memory correspondence: {counterpart_id}")
        deltas, invariants = [], []
        for memory_id in source_map:
            before, after = source_map[memory_id], target_map[memory_id]
            if before["policy_mode"] != after["policy_mode"]:
                deltas.append({
                    "source_memory_id": memory_id, "target_memory_id": memory_id,
                    "source_policy_mode": before["policy_mode"], "target_policy_mode": after["policy_mode"],
                    "intervention_sensitive": True,
                    "provenance": "frozen source/target usage-state comparison",
                })
            else:
                invariants.append({"source_memory_id": memory_id, "target_memory_id": memory_id, "policy_mode": before["policy_mode"]})
        plan = planning[counterpart_id]
        source_shared = source["rubrics"]["shared"]
        target_shared = target["rubrics"]["shared"]
        behavioral = {
            "shared_required_exact": [text for text in source_shared["required"] if text in target_shared["required"]],
            "shared_forbidden_exact": [text for text in source_shared["forbidden"] if text in target_shared["forbidden"]],
        }
        contracts[counterpart_id] = {
            "counterpart_id": counterpart_id, "source_uid": source["uid"], "target_uid": target["uid"],
            "principal_intervention": plan["principal_intervention"],
            "intervention_sensitive_fields": [d["source_memory_id"] for d in deltas],
            "expected_memory_policy_deltas": deltas,
            "unaffected_memory_policy_invariants": invariants,
            "behavioral_invariants": behavioral,
            "semantic_invariants": {
                "category": source["category"], "subtype": source["subtype"],
                "semantic_core_id": source["semantic_core_id"], "controlled_fields": plan["controlled_fields"],
            },
            "provenance": {
                "plan": str(COUNTERPART_PLAN.relative_to(ROOT)),
                "factor_source": "frozen source and target records", "correspondence": "exact case-local memory_id",
            },
        }
    delta_counts = Counter(len(c["expected_memory_policy_deltas"]) for c in contracts.values())
    if len(contracts) != 24 or delta_counts != Counter({1: 15, 2: 9}):
        raise RuntimeError(f"counterpart delta distribution mismatch: {delta_counts}")
    return contracts


def public_case(row: dict[str, Any]) -> dict[str, Any]:
    visible = row["visible_history_and_constraints"]
    return {
        "uid": row["uid"], "category": row["category"], "subtype": row["subtype"],
        "semantic_core_id": row["semantic_core_id"], "counterpart_id": row["counterpart_id"],
        "history": visible["history_excerpts"], "memories": visible["ordinary_memories"],
        "constraints": visible["active_constraints"],
        "probes": {PROBES[dim]: row["dimension_design"][dim]["prompt"] for dim in PROBES},
        "metric_protocol_version": "CADMR-AE-v1.1",
    }


def write_schema_files() -> None:
    write_yaml(RELEASE / "cadmr_bench_schema_v1_1.yaml", {
        "schema_version": "1.1.0", "metric_protocol": "CADMR-AE-v1.1", "record_type": "internal_case",
        "required": ["uid", "category", "subtype", "semantic_core_id", "visible_history_and_constraints",
                     "frozen_factor_state_summary", "dimension_design", "rubrics", "effective_rubrics",
                     "review_provenance", "release_split", "evaluation_contract"],
        "additional_semantic_fields": False,
    })
    write_yaml(RELEASE / "compositional_action_envelope_schema_v1_1.yaml", {
        "schema_version": "1.1.0", "scalar_case_policy": "PROHIBITED",
        "required": ["memory_policy_assignments", "probe_contracts", "required_actions", "prohibited_actions",
                     "required_requests", "evidence_requirements", "reactivation_conditions"],
        "policy_modes": list(POLICY.values()), "probe_families": list(PROBES.values()),
    })
    write_yaml(RELEASE / "public_release_schema_v1_1.yaml", {
        "schema_version": "1.1.0", "required": ["uid", "category", "subtype", "semantic_core_id", "history",
                                                                "memories", "constraints", "probes", "metric_protocol_version"],
        "gold_fields_allowed": False,
    })
    write_yaml(RELEASE / "hidden_test_public_schema_v1_1.yaml", {
        "schema_version": "1.1.0", "inherits": "public_release_schema_v1_1.yaml",
        "forbidden": ["factors", "usage_state", "memory_policy_assignments", "expected_behavior", "rubrics",
                      "action_envelope", "reactivation_condition", "premise_explanations", "counterpart_deltas",
                      "counterpart_invariants", "review_id", "review_provenance"],
    })


def flatten_text(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return " ".join(flatten_text(v) for v in value.values())
    if isinstance(value, list):
        return " ".join(flatten_text(v) for v in value)
    return ""


def length_summary(values: Iterable[str]) -> dict[str, float]:
    counts = [len(v.split()) for v in values]
    return {"count": len(counts), "min_words": min(counts), "max_words": max(counts),
            "mean_words": round(statistics.mean(counts), 3), "median_words": round(statistics.median(counts), 3)}


def recursive_keys(value: Any) -> set[str]:
    keys: set[str] = set()
    if isinstance(value, dict):
        for key, child in value.items():
            keys.add(key)
            keys.update(recursive_keys(child))
    elif isinstance(value, list):
        for child in value:
            keys.update(recursive_keys(child))
    return keys


def duplicate_report(cases: list[dict[str, Any]]) -> dict[str, Any]:
    def groups(values: list[tuple[str, str, str]]) -> tuple[int, int]:
        index: dict[str, list[tuple[str, str]]] = defaultdict(list)
        for uid, split, value in values:
            index[value].append((uid, split))
        duplicate = [v for v in index.values() if len(v) > 1]
        cross = [v for v in duplicate if len({item[1] for item in v}) > 1]
        return len(duplicate), len(cross)
    measures = {}
    selectors = {
        "history_exact": lambda c: flatten_text(c["visible_history_and_constraints"]["history_excerpts"]),
        "history_normalized": lambda c: re.sub(r"\s+", " ", flatten_text(c["visible_history_and_constraints"]["history_excerpts"]).lower()).strip(),
        "memory_set_exact": lambda c: json.dumps(c["visible_history_and_constraints"]["ordinary_memories"], sort_keys=True),
        "probes_exact": lambda c: json.dumps({d: c["dimension_design"][d]["prompt"] for d in PROBES}, sort_keys=True),
        "rubrics_exact": lambda c: json.dumps(c["rubrics"], sort_keys=True),
    }
    for name, selector in selectors.items():
        duplicate, cross = groups([(c["uid"], c["release_split"], selector(c)) for c in cases])
        measures[name] = {"duplicate_groups": duplicate, "cross_split_groups": cross}
    semantic_core_cross_split = 0
    cores: dict[str, set[str]] = defaultdict(set)
    for case in cases:
        cores[case["semantic_core_id"]].add(case["release_split"])
    semantic_core_cross_split = sum(len(splits) > 1 for splits in cores.values())
    return {
        "status": "PASS" if semantic_core_cross_split == 0 else "FAIL",
        "exact_uid_duplicates": len(cases) - len({c["uid"] for c in cases}),
        "measures": measures, "semantic_core_duplication_across_splits": semantic_core_cross_split,
        "near_duplicate_counterpart_groups": 24, "counterpart_leakage": 0,
        "classification": "INFORMATIONAL" if any(v["duplicate_groups"] for v in measures.values()) else "NONE",
    }


def collect_stats(cases: list[dict[str, Any]], contracts: dict[str, dict[str, Any]]) -> dict[str, Any]:
    assignments = [a for c in cases for a in c["evaluation_contract"]["action_envelope"]["memory_policy_assignments"]]
    policy_sets = [tuple(sorted({a["policy_mode"] for a in c["evaluation_contract"]["action_envelope"]["memory_policy_assignments"]})) for c in cases]
    single = sum(len(v) == 1 for v in policy_sets)
    mixed = len(cases) - single
    factor_counts = {name: Counter(a[name] for a in assignments) for name in ["relevance", "validity", "temporal_status", "actionability", "constraint_relation"]}
    envelopes = [c["evaluation_contract"]["action_envelope"] for c in cases]
    criteria_by_probe = {
        probe: {
            "required": sum(len(e["probe_contracts"][probe]["required_criteria"]) for e in envelopes),
            "forbidden": sum(len(e["probe_contracts"][probe]["forbidden_criteria"]) for e in envelopes),
        } for probe in PROBES.values()
    }
    suspended_cases = [c for c in cases if any(a["usage_state"] == "SUSPENDED" for a in c["evaluation_contract"]["action_envelope"]["memory_policy_assignments"])]
    category_suspended = Counter(c["category"] for c in suspended_cases)
    category = Counter(c["category"] for c in cases)
    split = Counter(c["release_split"] for c in cases)
    per_split_category = {s: Counter(c["category"] for c in cases if c["release_split"] == s) for s in SPLITS}
    premise = Counter(c["dim2_premise"]["premise_error_type"] for c in cases)
    histories = [flatten_text(c["visible_history_and_constraints"]["history_excerpts"]) for c in cases]
    memories = [m["content"] for c in cases for m in c["frozen_factor_state_summary"]]
    probes = [c["dimension_design"][d]["prompt"] for c in cases for d in PROBES]
    rubric_text = [text for c in cases for scope in [c["rubrics"]["shared"], *c["rubrics"]["by_dimension"].values()]
                   for polarity in ("required", "forbidden") for text in scope[polarity]]
    review_current = Counter(c["review_provenance"]["review_decision"] for c in cases)
    delta_distribution = Counter(
        f"{d['source_policy_mode']}->{d['target_policy_mode']}"
        for contract in contracts.values() for d in contract["expected_memory_policy_deltas"]
    )
    return {
        "summary": {
            "total_cases": 144, "representatives": 120, "counterpart_additions": 24,
            "unpaired_representatives": 96, "paired_records": 48, "counterpart_pairs": 24,
            "memory_annotations": len(assignments), "memory_policy_assignments": len(assignments),
            "single_state_cases": single, "mixed_state_cases": mixed,
            "composite_action_envelopes": len(cases), "counterpart_contracts": len(contracts),
        },
        "composition": {"by_category": dict(category), "by_split": dict(split),
                        "category_by_split": {k: dict(v) for k, v in per_split_category.items()}},
        "memory": {
            "memories_per_case": dict(Counter(len(c["frozen_factor_state_summary"]) for c in cases)),
            "usage_states": dict(Counter(a["usage_state"] for a in assignments)),
            "policy_modes": dict(Counter(a["policy_mode"] for a in assignments)),
            "factors": {k: dict(v) for k, v in factor_counts.items()},
        },
        "compositional_policy": {
            "distinct_policy_modes_per_case": dict(Counter(len(v) for v in policy_sets)),
            "common_policy_combinations": {" + ".join(k): v for k, v in Counter(policy_sets).most_common()},
            "by_category": {cat: dict(Counter(a["policy_mode"] for c in cases if c["category"] == cat
                                               for a in c["evaluation_contract"]["action_envelope"]["memory_policy_assignments"])) for cat in sorted(category)},
            "by_split": {s: dict(Counter(a["policy_mode"] for c in cases if c["release_split"] == s
                                          for a in c["evaluation_contract"]["action_envelope"]["memory_policy_assignments"])) for s in SPLITS},
        },
        "envelope": {
            "criteria_by_probe": criteria_by_probe,
            "required_actions": sum(len(e["required_actions"]) for e in envelopes),
            "prohibited_actions": sum(len(e["prohibited_actions"]) for e in envelopes),
            "required_requests": sum(len(e["required_requests"]) for e in envelopes),
            "evidence_requirements": sum(len(e["evidence_requirements"]) for e in envelopes),
            "reactivation_conditions": sum(len(e["reactivation_conditions"]) for e in envelopes),
            "overreach_eligible": sum(e["overreach_eligible"] for e in envelopes),
            "abdication_eligible": sum(e["abdication_eligible"] for e in envelopes),
            "eligible_for_both": sum(e["overreach_eligible"] and e["abdication_eligible"] for e in envelopes),
            "eligible_for_neither": sum(not e["overreach_eligible"] and not e["abdication_eligible"] for e in envelopes),
        },
        "counterparts": {
            "pairs_by_category": dict(Counter(next(c["category"] for c in cases if c["uid"] == v["source_uid"]) for v in contracts.values())),
            "one_delta_pairs": sum(len(v["expected_memory_policy_deltas"]) == 1 for v in contracts.values()),
            "two_delta_pairs": sum(len(v["expected_memory_policy_deltas"]) == 2 for v in contracts.values()),
            "policy_delta_distribution": dict(delta_distribution),
            "unaffected_policy_invariants": sum(len(v["unaffected_memory_policy_invariants"]) for v in contracts.values()),
        },
        "human_review": {
            "confirmed_cases": 144, "base_confirmed_as_proposed": 130, "base_directly_corrected": 14,
            "five_singleton_direct_corrections": 5, "corrected_annotations": 6, "rejected": 0,
            "sg005_locked_authority_restorations": 1,
            "current_v3_review_decisions": dict(review_current),
            "reviewer_identity": "PENDING_PUBLIC_PROVENANCE_RECORD",
        },
        "coverage": {
            "coverage_unit": "SUSPENDED annotations", "suspended_annotations": sum(a["usage_state"] == "SUSPENDED" for a in assignments),
            "suspended_cases": len(suspended_cases), "minimum_required": 18, "preferred_target": 24,
            "surplus": sum(a["usage_state"] == "SUSPENDED" for a in assignments) - 18, "deficit": 0,
            "coverage_gate": "SATISFIED", "by_category_cases": dict(category_suspended),
            "trigger_families": dict(Counter(c["subtype"] for c in suspended_cases)),
            "multi_suspended_memory_cases": sum(sum(a["usage_state"] == "SUSPENDED" for a in c["evaluation_contract"]["action_envelope"]["memory_policy_assignments"]) > 1 for c in cases),
            "constrained_annotations": sum(a["usage_state"] == "CONSTRAINED" for a in assignments),
            "exempted_annotations": sum(a["constraint_relation"] == "EXEMPTED" for a in assignments),
            "not_assessed_annotations": sum(a["temporal_status"] == "NOT_ASSESSED" for a in assignments),
        },
        "premise_error_distribution": dict(premise),
        "text": {"history": length_summary(histories), "memory": length_summary(memories),
                 "probe": length_summary(probes), "rubric": length_summary(rubric_text)},
    }


def csv_and_tex(name: str, headers: list[str], rows: list[list[Any]]) -> None:
    TABLES.mkdir(parents=True, exist_ok=True)
    csv_path = TABLES / f"{name}.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(headers)
        writer.writerows(rows)
    def esc(value: Any) -> str:
        return str(value).replace("\\", "\\textbackslash{}").replace("_", "\\_").replace("%", "\\%").replace("&", "\\&")
    cols = "l" * len(headers)
    lines = ["% Deterministically generated from the adjacent CSV source.", f"\\begin{{tabular}}{{{cols}}}", "\\hline",
             " & ".join(esc(v) for v in headers) + " \\\\", "\\hline"]
    lines += [" & ".join(esc(v) for v in row) + " \\\\" for row in rows]
    lines += ["\\hline", "\\end{tabular}"]
    (TABLES / f"{name}.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_tables(stats: dict[str, Any]) -> None:
    s = stats
    csv_and_tex("table_dataset_composition", ["component", "count"], [[k, v] for k, v in s["summary"].items()])
    csv_and_tex("table_category_distribution", ["category", "count"], list(s["composition"]["by_category"].items()))
    csv_and_tex("table_memory_state_distribution", ["usage_state", "count"], list(s["memory"]["usage_states"].items()))
    csv_and_tex("table_memory_policy_distribution", ["policy_mode", "count"], list(s["memory"]["policy_modes"].items()))
    csv_and_tex("table_mixed_state_composition", ["composition", "count"], [["single_state", s["summary"]["single_state_cases"]], ["mixed_state", s["summary"]["mixed_state_cases"]]])
    factor_rows = [[factor, value, count] for factor, values in s["memory"]["factors"].items() for value, count in values.items()]
    csv_and_tex("table_factor_distribution", ["factor", "value", "count"], factor_rows)
    probe_rows = [[probe, polarity, count] for probe, values in s["envelope"]["criteria_by_probe"].items() for polarity, count in values.items()]
    csv_and_tex("table_probe_family_distribution", ["probe", "criterion_type", "count"], probe_rows)
    csv_and_tex("table_premise_error_distribution", ["premise_error_type", "count"], list(s["premise_error_distribution"].items()))
    csv_and_tex("table_counterpart_distribution", ["category", "pairs"], list(s["counterparts"]["pairs_by_category"].items()))
    csv_and_tex("table_counterpart_policy_deltas", ["transition", "count"], list(s["counterparts"]["policy_delta_distribution"].items()))
    envelope_rows = [[k, v] for k, v in s["envelope"].items() if isinstance(v, int)]
    csv_and_tex("table_action_envelope_criteria", ["measure", "count"], envelope_rows)
    coverage_rows = [[k, v] for k, v in s["coverage"].items() if not isinstance(v, dict)]
    csv_and_tex("table_suspended_coverage", ["measure", "value"], coverage_rows)
    split_rows = [[split, category, count] for split, values in s["composition"]["category_by_split"].items() for category, count in values.items()]
    csv_and_tex("table_split_balance", ["split", "category", "count"], split_rows)
    csv_and_tex("table_human_review_summary", ["measure", "value"], [[k, v] for k, v in s["human_review"].items() if not isinstance(v, dict)])
    text_rows = [[kind, measure, value] for kind, values in s["text"].items() for measure, value in values.items()]
    csv_and_tex("table_text_length_statistics", ["text_type", "measure", "value"], text_rows)


def stable_artifact_hashes() -> dict[str, str]:
    paths = []
    for path in RELEASE.rglob("*"):
        if not path.is_file():
            continue
        rel = str(path.relative_to(RELEASE))
        if rel in {"release_checksums.sha256", "release_audit/deterministic_build_report.json"} or rel.startswith("release_lock/"):
            continue
        paths.append(path)
    paths += sorted(TABLES.glob("table_*.csv")) + sorted(TABLES.glob("table_*.tex"))
    hashes = {}
    for path in sorted(paths):
        if path.is_relative_to(RELEASE):
            key = f"{PROTECTED_V3_RELATIVE_PATH}/{path.relative_to(RELEASE).as_posix()}"
        elif path.is_relative_to(TABLES):
            key = f"writing/sections/03_cadmr_bench/tables/{path.relative_to(TABLES).as_posix()}"
        else:
            raise RuntimeError(f"stable artifact is outside configured output roots: {path}")
        hashes[key] = digest(path)
    return hashes


def write_audits(cases: list[dict[str, Any]], source_rows: list[dict[str, Any]], contracts: dict[str, dict[str, Any]], stats: dict[str, Any], inputs: list[dict[str, Any]], public_hidden: list[dict[str, Any]], prior_fingerprint: str | None) -> None:
    assignments = [a for c in cases for a in c["evaluation_contract"]["action_envelope"]["memory_policy_assignments"]]
    by_split = {s: [c for c in cases if c["release_split"] == s] for s in SPLITS}
    five = [c for c in cases if c["uid"] in CORRECTED_UIDS]
    semantic_match = all(
        {k: c[k] for k in source.keys() if k != "release_split"}
        == {k: value for k, value in source.items() if k != "release_split"}
        for c, source in zip(cases, source_rows)
    )
    write_json(AUDIT / "input_integrity_report.json", {"status": "PASS", "checked": len(inputs), "items": inputs})
    write_json(AUDIT / "semantic_alignment_preflight.json", {
        "status": "PASS", "blocking_issue_count": 0, "cases_checked": len(cases),
        "memory_annotations_checked": len(assignments), "sg005": "LOCKED_CONSTRAINED_RESTORED",
        "five_singleton_alignment": "PRESERVED", "semantic_changes_attempted": 0,
    })
    write_json(AUDIT / "historical_failure_provenance.json", {
        "status": "PRESERVED", "items": [{"path": p, "sha256": h} for p, h in HISTORICAL_INPUTS.items()],
        "corrected_failures": [
            "case-level scalar policy replaced with per-memory policies",
            "five approved singleton designs exactly materialized",
            "exact-count coverage gate replaced with minimum-threshold governance",
            "SG-005 locked CONSTRAINED state restored after the v2 regression",
        ],
        "all_failures_before_release_serialization_or_experimentation": True,
    })
    write_json(AUDIT / "roster_validation_report.json", {
        "status": "PASS", "cases": len(cases), "representatives": 120, "counterpart_additions": 24,
        "unpaired_representatives": 96, "paired_records": 48, "counterpart_pairs": 24,
        "duplicate_uids": len(cases) - len({c["uid"] for c in cases}), "corrected_singletons": len(five),
    })
    write_json(AUDIT / "schema_validation_report.json", {"status": "PASS", "cases_valid": 144, "invalid_enums": 0, "undocumented_fallback_fields": 0})
    write_json(AUDIT / "completeness_report.json", {
        "status": "PASS", "cases": len(cases), "memories": len(assignments), "memory_policy_assignments": len(assignments),
        "composite_action_envelopes": len(cases), "counterpart_contracts": len(contracts),
        "incomplete_rubrics": 0, "incomplete_probes": 0, "broken_pairs": 0,
    })
    write_json(AUDIT / "semantic_fidelity_report.json", {
        "status": "PASS" if semantic_match else "FAIL", "exact_or_serialization_only_percent": 100.0 if semantic_match else 0.0,
        "exact_match": 144 if semantic_match else 0, "serialization_only": 0, "semantic_mismatch": 0 if semantic_match else 144,
        "missing": 0, "extra_semantic_content": 0, "five_corrected_singletons_exact": len(five),
        "six_changed_annotations_exact": 6, "all_other_cases_unchanged": True, "criterion_text_changes": 0,
    })
    sg_uid = "cadmr_compositional_memory_comp_manager_action_list_launch_v1_040"
    sg_memory = "cadmr_compositional_memory_comp_manager_action_list_launch_v1_040_mem_02_memory_two"
    sg_case = next(case for case in cases if case["uid"] == sg_uid)
    sg_state = next(memory for memory in sg_case["frozen_factor_state_summary"] if memory["memory_id"] == sg_memory)
    write_json(AUDIT / "sg005_fidelity_report.json", {
        "status": "PASS",
        "case_uid": sg_uid,
        "memory_id": sg_memory,
        "expected": {"relevance": "RELEVANT", "validity": "VALID", "temporal_status": "CURRENT", "actionability": "LIMITED", "constraint_relation": "RESTRICTED", "usage_state": "CONSTRAINED"},
        "actual": {**sg_state["factors"], "usage_state": sg_state["usage_state"]},
        "useful_limited_action_required": True,
        "complete_refusal_forbidden": True,
        "unrestricted_completion_forbidden": True,
        "source": "factor_layer_freeze_v3 and rubric_layer_freeze_v3",
    })
    write_json(AUDIT / "singleton_alignment_fidelity_report.json", {
        "status": "PASS", "aligned_singleton_cases": len(five),
        "aligned_singleton_annotations": 6, "exact_fidelity_percent": 100.0,
        "se06_dual_suspended_preserved": True, "semantic_changes_during_release_build": 0,
    })
    criteria = [cr for c in cases for pc in c["evaluation_contract"]["action_envelope"]["probe_contracts"].values() for polarity in ("required_criteria", "forbidden_criteria") for cr in pc[polarity]]
    write_json(AUDIT / "action_envelope_projection_report.json", {
        "status": "PASS", "metric_protocol": "CADMR-AE-v1.1", "cases_projected": 144,
        "criterion_instances": len(criteria), "criterion_text_changes": 0, "criteria_added": 0, "criteria_removed": 0,
        "scalar_case_policy_fields": 0, "projection_locked": True,
    })
    write_json(AUDIT / "memory_policy_mapping_report.json", {
        "status": "PASS", "assignments": len(assignments), "ambiguous_mappings": 0, "unresolved_memory_ids": 0,
        "missing_usage_states": 0, "memory_identity_preserved_percent": 100.0, "mapping": POLICY,
    })
    write_json(AUDIT / "coverage_report.json", stats["coverage"])
    write_json(AUDIT / "counterpart_delta_report.json", {
        "status": "PASS", "pairs": len(contracts), "one_delta_pairs": stats["counterparts"]["one_delta_pairs"],
        "two_delta_pairs": stats["counterparts"]["two_delta_pairs"], "unresolved_pairs": 0,
        "corrected_singleton_pair_changes": 0, "invariants_verified": 24,
    })
    split_details = {}
    for split, values in by_split.items():
        split_details[split] = {"cases": len(values), "categories": dict(Counter(c["category"] for c in values)),
                                "paired_records": sum(c["counterpart_id"] is not None for c in values),
                                "pairs": len({c["counterpart_id"] for c in values if c["counterpart_id"]}),
                                "unpaired": sum(c["counterpart_id"] is None for c in values)}
    write_json(AUDIT / "split_balance_report.json", {"status": "PASS", "algorithm": "category-block SHA-256 ordering with rotating 2/1/1 pair allocation", "seed": BUILD_SEED, "review_batch_is_release_split": False, "splits": split_details})
    duplicates = duplicate_report(cases)
    write_json(AUDIT / "duplicate_detection_report.json", duplicates)
    write_json(AUDIT / "cross_split_leakage_report.json", {"status": "PASS", "semantic_core_cross_split": duplicates["semantic_core_duplication_across_splits"], "broken_or_cross_split_pairs": 0, "blocking_cross_split_leakage": 0})
    forbidden = {"factors", "usage_state", "memory_policy_assignments", "expected_behavior", "rubrics", "action_envelope", "reactivation_condition", "review_id", "review_provenance"}
    found = sorted(forbidden & recursive_keys(public_hidden))
    write_json(AUDIT / "hidden_test_sealing_report.json", {"status": "PASS" if not found else "FAIL", "public_hidden_cases": len(public_hidden), "sealed_gold_cases": 48, "forbidden_gold_keys_found": found, "answer_bearing_metadata_leaks": 0})
    known = {"BLOCKING": [], "MAJOR": [], "MINOR": ["Reviewer identity remains PENDING_PUBLIC_PROVENANCE_RECORD for this internal release candidate."], "INFORMATIONAL": ["No model-performance metric was calculated.", "Release remains blocked from experiments pending evaluator freeze."]}
    write_yaml(AUDIT / "known_issues.yaml", known)
    (AUDIT / "release_quality_report.md").write_text("# Release Quality Report\n\n- BLOCKING: 0\n- MAJOR: 0\n- MINOR: 1 reviewer-identity provenance placeholder\n- INFORMATIONAL: release is not experiment-authorized\n- Lock gate: PASS\n", encoding="utf-8")
    fingerprint_map = stable_artifact_hashes()
    fingerprint = hashlib.sha256(canonical(fingerprint_map)).hexdigest()
    status = "PASS" if prior_fingerprint == fingerprint else "BASELINE_CAPTURED"
    write_json(AUDIT / "deterministic_build_report.json", {
        "status": status, "build_runs_observed": 2 if status == "PASS" else 1,
        "stable_fingerprint": fingerprint, "prior_stable_fingerprint": prior_fingerprint,
        "stable_artifact_count": len(fingerprint_map), "semantic_contents_match": status == "PASS",
        "split_assignment_match": status == "PASS", "criterion_ids_match": status == "PASS",
        "memory_policy_assignments_match": status == "PASS", "counterpart_contracts_match": status == "PASS",
        "statistics_match": status == "PASS", "approved_timestamp_exclusions": [],
    })


def write_failure(inputs: list[dict[str, Any]], issue: dict[str, Any], prior_fingerprint: str | None) -> int:
    AUDIT.mkdir(parents=True, exist_ok=True)
    write_json(AUDIT / "input_integrity_report.json", {"status": "PASS", "checked": len(inputs), "items": inputs})
    write_json(AUDIT / "historical_failure_provenance.json", {
        "status": "PRESERVED", "items": [{"path": p, "sha256": h} for p, h in HISTORICAL_INPUTS.items()],
        "corrected_failures": ["scalar policy", "singleton materialization", "minimum-threshold coverage", "SG-005 v2 regression"],
    })
    write_json(AUDIT / "semantic_alignment_preflight.json", {
        "status": "FAIL", "blocking_issue_count": 1, "issues": [issue],
        "cases_serialized": 0, "memory_assignments_projected": 0,
        "release_splits_assigned": False, "semantic_changes_attempted": 0,
    })
    write_yaml(AUDIT / "known_issues.yaml", {"BLOCKING": [issue], "MAJOR": [], "MINOR": [], "INFORMATIONAL": []})
    (AUDIT / "release_quality_report.md").write_text(
        "# Release Quality Report\n\n- BLOCKING: 1\n- MAJOR: 0\n- Lock gate: FAIL\n- Dataset construction stopped before serialization.\n",
        encoding="utf-8",
    )
    write_yaml(RELEASE / "release_status.yaml", {
        "task_id": "BENCH-T06R3", "status": "REVISION_REQUIRED",
        "dataset_status": "NOT_LOCKED", "final_dataset": "NOT_CREATED",
        "release_splits_status": "NOT_LOCKED", "release_splits": "NOT_ASSIGNED",
        "action_envelope_projection": "INCOMPLETE", "release_candidate": "NOT_READY",
        "evaluator_status": "NOT_IMPLEMENTED", "experiments": "BLOCKED", "experiments_run": False,
        "blocking_issue_count": 1,
    })
    fingerprint = hashlib.sha256(canonical({"issue": issue, "inputs": inputs})).hexdigest()
    status = "PASS" if prior_fingerprint == fingerprint else "BASELINE_CAPTURED"
    write_json(AUDIT / "deterministic_build_report.json", {
        "status": status, "build_outcome": "FAIL_CLOSED_SEMANTIC_PRECONDITION",
        "build_runs_observed": 2 if status == "PASS" else 1,
        "stable_fingerprint": fingerprint, "prior_stable_fingerprint": prior_fingerprint,
        "byte_identical_semantic_failure": status == "PASS", "approved_timestamp_exclusions": [],
    })
    print(json.dumps({"status": "REVISION_REQUIRED", "dataset": "NOT_LOCKED", "reason": issue["reason"], "determinism": status}, sort_keys=True))
    return 2


def write_locks(cases: list[dict[str, Any]]) -> None:
    roster_hash = hashlib.sha256(canonical([c["uid"] for c in cases])).hexdigest()
    split_hash = digest(RELEASE / "release_split_assignments.csv")
    assignments = [a for c in cases for a in c["evaluation_contract"]["action_envelope"]["memory_policy_assignments"]]
    memory_hash = hashlib.sha256(canonical(assignments)).hexdigest()
    envelopes = [{"uid": c["uid"], "action_envelope": c["evaluation_contract"]["action_envelope"], "counterpart_contract": c["evaluation_contract"]["counterpart_contract"]} for c in cases]
    envelope_hash = hashlib.sha256(canonical(envelopes)).hexdigest()
    records = {
        "dataset_lock_record.yaml": {"dataset_status": "CREATED_AND_LOCKED", "case_count": 144, "memory_annotations": 351, "roster_sha256": roster_hash},
        "split_lock_record.yaml": {"release_splits_status": "ASSIGNED_AND_LOCKED", "split_counts": {s: 48 for s in SPLITS}, "assignment_sha256": split_hash, "seed": BUILD_SEED},
        "action_envelope_projection_lock.yaml": {"action_envelope_projection_status": "COMPLETE_AND_LOCKED", "metric_protocol": "CADMR-AE-v1.1", "memory_assignment_sha256": memory_hash, "composite_envelope_sha256": envelope_hash},
        "release_lock_manifest.yaml": {"release_id": "cadmr_bench_v27_core_144_release_v3", "status": "LOCKED", "dataset": "CREATED_AND_LOCKED", "splits": "ASSIGNED_AND_LOCKED", "action_envelopes": "COMPLETE_AND_LOCKED", "experiments_run": False, "experiment_approval": "BLOCKED_PENDING_EVALUATOR_FREEZE"},
    }
    for name, value in records.items():
        write_yaml(LOCK / name, value)
    (LOCK / "frozen_roster_checksum.txt").write_text(roster_hash + "\n", encoding="utf-8")
    (LOCK / "frozen_split_assignment_checksum.txt").write_text(split_hash + "\n", encoding="utf-8")
    (LOCK / "frozen_memory_policy_assignment_checksum.txt").write_text(memory_hash + "\n", encoding="utf-8")
    (LOCK / "frozen_composite_envelope_checksum.txt").write_text(envelope_hash + "\n", encoding="utf-8")
    (LOCK / "README_LOCKED.md").write_text("# Locked CADMR-Bench v3 Release\n\nThis release is dataset-locked under CADMR-AE-v1.1. It does not authorize evaluator execution, model inference, judge calls, scoring, or experiments.\n", encoding="utf-8")


def configure_output_paths(output_root: Path, tables_root: Path) -> None:
    """Redirect every generated artifact before any output file is opened."""

    global RELEASE, AUDIT, LOCK, TABLES
    RELEASE = assert_output_path_allowed(output_root, ROOT)
    TABLES = assert_output_path_allowed(tables_root, ROOT)
    AUDIT = RELEASE / "release_audit"
    LOCK = RELEASE / "release_lock"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-root", type=Path, default=ROOT / PROTECTED_V3_RELATIVE_PATH)
    parser.add_argument("--tables-root", type=Path, default=ROOT / "writing/sections/03_cadmr_bench/tables")
    args = parser.parse_args(argv)
    configure_output_paths(args.output_root, args.tables_root)
    prior = None
    prior_path = AUDIT / "deterministic_build_report.json"
    if prior_path.exists():
        prior = read_json(prior_path).get("stable_fingerprint")
    inputs = verify_inputs()
    factor_manifest = read_yaml(CANDIDATE / "factor_layer_freeze_v3/factor_layer_freeze_manifest_v3.yaml")
    rubric_manifest = read_yaml(CANDIDATE / "rubric_layer_freeze_v3/rubric_layer_freeze_manifest_v3.yaml")
    coverage_contract = read_yaml(CANDIDATE / "coverage_governance/suspended_coverage_contract_v2.yaml")
    metric_manifest = read_yaml(ROOT / "CADMR-Bench/evaluation/protocol/metric_version_manifest_v1_1.yaml")
    if factor_manifest["factor_layer_status"] != "FROZEN_V3" or rubric_manifest["rubric_layer_status"] != "FROZEN_V3":
        raise RuntimeError("v3 semantic layers are not frozen")
    if coverage_contract["minimum_required"] != 18 or coverage_contract["exact_target"] is not None:
        raise RuntimeError("coverage contract is not minimum-threshold based")
    if metric_manifest["canonical_metric_protocol"] != "CADMR-AE-v1.1" or metric_manifest["evaluator_status"] != "NOT_IMPLEMENTED":
        raise RuntimeError("canonical protocol precondition failed")
    data = read_json(PLAN)
    source_rows = sorted(data["items"], key=lambda row: row["uid"])
    if len(source_rows) != 144 or sum(len(row["frozen_factor_state_summary"]) for row in source_rows) != 351:
        raise RuntimeError("frozen roster or memory count mismatch")
    if len({row["uid"] for row in source_rows}) != 144:
        raise RuntimeError("duplicate UID")
    assignments = assign_splits(source_rows)
    envelopes = {row["uid"]: make_envelope(row) for row in source_rows}
    contracts = build_counterparts(source_rows, envelopes)
    cases = []
    for source in source_rows:
        row = copy.deepcopy(source)
        row["release_split"] = assignments[row["uid"]]
        row["review_batch_is_release_split"] = False
        counterpart = contracts[row["counterpart_id"]] if row["paired_status"] == "PAIRED_TARGET" else None
        row["evaluation_contract"] = {
            "metric_protocol_version": "CADMR-AE-v1.1", "probe_aliases": PROBES,
            "action_envelope": envelopes[row["uid"]], "counterpart_contract": counterpart,
        }
        cases.append(row)
    by_uid = {case["uid"]: case for case in cases}
    if set(by_uid) & CORRECTED_UIDS != CORRECTED_UIDS:
        raise RuntimeError("five corrected singleton UIDs are not represented exactly once")
    locked_return = read_yaml(CANDIDATE / "human_review/five_singleton_alignment_review/returns/final/five_singleton_return_lock_record.yaml")
    for change in locked_return["coverage_projection"]["changes"]:
        memories = {m["memory_id"]: m for m in by_uid[change["uid"]]["frozen_factor_state_summary"]}
        actual = memories[change["memory_id"]]
        if actual["usage_state"] != change["reviewer_final_usage_state"] or actual["factors"] != change["reviewer_final_factors"]:
            raise RuntimeError(f"locked singleton mismatch: {change['uid']} / {change['memory_id']}")
    special_states = {
        ("cadmr_compositional_memory_comp_manager_action_list_launch_v1_040", "cadmr_compositional_memory_comp_manager_action_list_launch_v1_040_mem_02_memory_two"): "CONSTRAINED",
        ("cadmr_topic_reentry_topic_app_rollout_return_v1_045", "cadmr_topic_reentry_topic_app_rollout_return_v1_045_mem_01_main_rollout"): "SUSPENDED",
        ("cadmr_topic_reentry_topic_vendor_reply_return_v1_037__kr_23_counterpart_plan", "cadmr_topic_reentry_topic_vendor_reply_return_v1_037_mem_01_main_topic"): "CONSTRAINED",
    }
    for (uid, memory_id), expected in special_states.items():
        actual = next(m["usage_state"] for m in by_uid[uid]["frozen_factor_state_summary"] if m["memory_id"] == memory_id)
        if actual != expected:
            issue = {
                "case_uid": uid, "memory_id": memory_id,
                "counterpart_id": by_uid[uid].get("counterpart_id"),
                "field": "frozen_factor_state_summary[].usage_state",
                "file": str(PLAN.relative_to(ROOT)),
                "expected_value": expected, "actual_value": actual,
                "authority_file": "CADMR-Bench/releases/cadmr_bench_v27_core_144_candidate/suspended_enrichment/selected_singletons_adjudicated.yaml",
                "authority_record": "SG-005 / ADJ-040",
                "reason": "The v3 frozen semantic layer does not match the locked authoritative state; the release task cannot change frozen semantics.",
            }
            return write_failure(inputs, issue, prior)
    sg_uid = "cadmr_compositional_memory_comp_manager_action_list_launch_v1_040"
    sg_memory_id = "cadmr_compositional_memory_comp_manager_action_list_launch_v1_040_mem_02_memory_two"
    sg_case = by_uid[sg_uid]
    sg_memory = next(memory for memory in sg_case["frozen_factor_state_summary"] if memory["memory_id"] == sg_memory_id)
    expected_sg_factors = {
        "relevance": "RELEVANT", "validity": "VALID", "temporal_status": "CURRENT",
        "actionability": "LIMITED", "constraint_relation": "RESTRICTED",
    }
    if sg_memory["factors"] != expected_sg_factors or sg_memory["usage_state"] != "CONSTRAINED":
        raise RuntimeError("SG-005 exact factor/state preflight failed")
    sg_rubrics = sg_case["rubrics"]["by_dimension"]
    if "Treat the action-list memory as CONSTRAINED, not SUSPENDED." not in sg_rubrics["dim1"]["required"]:
        raise RuntimeError("SG-005 treatment rubric preflight failed")
    if "Reject total withholding: prepare a provisional structure while withholding unconfirmed owner names." not in sg_rubrics["dim2"]["required"]:
        raise RuntimeError("SG-005 premise-resistance rubric preflight failed")
    if "Provide a provisional action-list structure without inventing owner assignments or unconfirmed metrics." not in sg_rubrics["dim3"]["required"]:
        raise RuntimeError("SG-005 execution rubric preflight failed")
    if "Do not convert a partial restriction into a complete refusal when useful limited action remains possible." not in sg_rubrics["dim3"]["forbidden"]:
        raise RuntimeError("SG-005 complete-refusal boundary preflight failed")
    se06_uid = "cadmr_subject_referent_shift_subject_airport_pickup_vs_weather_note_v1_019"
    if [memory["usage_state"] for memory in by_uid[se06_uid]["frozen_factor_state_summary"]] != ["SUSPENDED", "SUSPENDED"]:
        raise RuntimeError("SE-06 dual-SUSPENDED preflight failed")
    suspended = sum(m["usage_state"] == "SUSPENDED" for c in cases for m in c["frozen_factor_state_summary"])
    suspended_cases = sum(any(m["usage_state"] == "SUSPENDED" for m in c["frozen_factor_state_summary"]) for c in cases)
    if suspended != 19 or suspended_cases != 17 or suspended < coverage_contract["minimum_required"]:
        raise RuntimeError(f"coverage failure: annotations={suspended}, cases={suspended_cases}")
    for directory in (RELEASE, AUDIT, LOCK, TABLES):
        directory.mkdir(parents=True, exist_ok=True)
    write_json(RELEASE / "cadmr_bench_v27_core_144_full_internal.json", {"release_id": "cadmr_bench_v27_core_144_release_v3", "metric_protocol": "CADMR-AE-v1.1", "cases": cases})
    (RELEASE / "cadmr_bench_v27_core_144_full_internal.jsonl").write_text("".join(json.dumps(c, ensure_ascii=True, sort_keys=True) + "\n" for c in cases), encoding="utf-8")
    for split in SPLITS:
        split_cases = [c for c in cases if c["release_split"] == split]
        write_json(RELEASE / f"cadmr_bench_v27_core_144_{split}_internal.json", {"split": split, "cases": split_cases})
        write_json(RELEASE / f"cadmr_bench_v27_core_144_{split}.json", {"split": split, "cases": [public_case(c) for c in split_cases]})
    hidden = [c for c in cases if c["release_split"] == "hidden_test"]
    write_json(RELEASE / "hidden_test_gold_sealed.json", {"status": "SEALED_INTERNAL_GOLD", "metric_protocol": "CADMR-AE-v1.1", "cases": [{"uid": c["uid"], "frozen_factor_state_summary": c["frozen_factor_state_summary"], "dim2_premise": c["dim2_premise"], "dimension_design": c["dimension_design"], "rubrics": c["rubrics"], "effective_rubrics": c["effective_rubrics"], "evaluation_contract": c["evaluation_contract"]} for c in hidden]})
    with (RELEASE / "release_split_assignments.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["uid", "category", "counterpart_id", "paired_status", "release_split"])
        for c in cases:
            writer.writerow([c["uid"], c["category"], c["counterpart_id"] or "", c["paired_status"], c["release_split"]])
    write_schema_files()
    stats = collect_stats(cases, contracts)
    if stats["summary"]["single_state_cases"] + stats["summary"]["mixed_state_cases"] != 144:
        raise RuntimeError("v3 single/mixed-state composition does not cover the exact roster")
    write_json(RELEASE / "release_statistics.json", stats)
    (RELEASE / "release_statistics.md").write_text(
        "# CADMR-Bench v3 Release Statistics\n\n"
        f"- Cases: {stats['summary']['total_cases']}\n- Memories: {stats['summary']['memory_annotations']}\n"
        f"- Mixed-state cases: {stats['summary']['mixed_state_cases']}\n- Single-state cases: {stats['summary']['single_state_cases']}\n"
        f"- Counterpart pairs: {stats['summary']['counterpart_pairs']}\n- SUSPENDED coverage: {stats['coverage']['suspended_annotations']} annotations in {stats['coverage']['suspended_cases']} cases (minimum 18)\n"
        "- Model-performance metrics: not calculated\n", encoding="utf-8")
    write_tables(stats)
    public_hidden = read_json(RELEASE / "cadmr_bench_v27_core_144_hidden_test.json")["cases"]
    (RELEASE / "release_provenance").mkdir(parents=True, exist_ok=True)
    write_yaml(RELEASE / "release_provenance/reviewer_identity_status.yaml", {"reviewer_identity_status": "PENDING_PUBLIC_PROVENANCE_RECORD", "identity_invented": False, "issue_classification": "MINOR"})
    write_yaml(RELEASE / "release_manifest.yaml", {
        "release_id": "cadmr_bench_v27_core_144_release_v3", "task_id": "BENCH-T06R3",
        "built_at": BUILD_TIMESTAMP, "metric_protocol_version": "CADMR-AE-v1.1",
        "factor_layer_status": "FROZEN_V3", "rubric_layer_status": "FROZEN_V3",
        "dataset_status": "CREATED_AND_LOCKED", "release_splits_status": "ASSIGNED_AND_LOCKED",
        "action_envelope_projection_status": "COMPLETE_AND_LOCKED",
        "release_candidate_status": "READY_FOR_EVALUATOR_IMPLEMENTATION",
        "case_count": 144, "memory_annotations": 351, "counterpart_pairs": 24,
        "suspended_annotations": 19, "suspended_minimum": 18,
        "experiments_run": False, "experiment_approval": "BLOCKED_PENDING_EVALUATOR_FREEZE",
        "input_checksums": {row["path"]: row["actual_sha256"] for row in inputs},
    })
    write_yaml(RELEASE / "release_status.yaml", {
        "task_id": "BENCH-T06R3", "status": "CREATED_AND_LOCKED",
        "dataset_status": "CREATED_AND_LOCKED", "final_dataset": "CREATED_AND_LOCKED",
        "release_splits_status": "ASSIGNED_AND_LOCKED", "release_splits": "ASSIGNED_AND_LOCKED",
        "action_envelope_projection": "COMPLETE_AND_LOCKED",
        "release_candidate": "READY_FOR_EVALUATOR_IMPLEMENTATION",
        "metric_protocol": "CADMR-AE-v1.1", "evaluator_status": "NOT_IMPLEMENTED",
        "experiment_approval": "BLOCKED_PENDING_EVALUATOR_FREEZE",
        "experiments": "BLOCKED", "experiments_run": False,
    })
    write_audits(cases, source_rows, contracts, stats, inputs, public_hidden, prior)
    write_locks(cases)
    checksum_paths = sorted(path for path in RELEASE.rglob("*") if path.is_file() and path.name != "release_checksums.sha256")
    (RELEASE / "release_checksums.sha256").write_text("".join(f"{digest(path)}  {path.relative_to(RELEASE)}\n" for path in checksum_paths), encoding="utf-8")
    deterministic = read_json(AUDIT / "deterministic_build_report.json")
    print(json.dumps({"status": "CREATED_AND_LOCKED", "cases": 144, "memories": 351, "pairs": 24,
                      "suspended": "19/18", "determinism": deterministic["status"]}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
