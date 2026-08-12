"""Validate the BENCH-LONG-T02R regenerated Pilot-12 without modifying it."""

from __future__ import annotations

from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys
import zipfile

import yaml


ROOT = Path(__file__).resolve().parents[2]
CORE_ROOT = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/pilot_12_regenerated"
LONG_ROOT = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/pilot_12_regenerated"
OLD_LONG = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/pilot_24"
HISTORICAL = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/historical_failures/pilot_24_rejected"
V27 = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_release_v3"
REVIEW_ZIP = ROOT / "tmp/CADMR_Bench_v28_Pilot24_Human_Review_Return.zip"

EXPECTED_HASHES = {
    REVIEW_ZIP: "2cd730de4b08f88e12971733cb8931a20f2272e846ca1219235058e025228a4f",
    OLD_LONG / "pilot_human_review_queue.jsonl": "bbaeb3b80889c34d57204391773dda266d5edfca7d9cf182e542393baf687c87",
    V27 / "release_checksums.sha256": "02f19f8532d61a42adab58589a9b9eee89989cf41e6c4885926fe598282f59de",
    V27 / "cadmr_bench_v27_core_144_full_internal.json": "a54a7cb1dd949c49f3eaf9bf19940d7a2f22066fa914f885e3245add6bb4768f",
}
REPORTS = [
    "pilot_semantic_safety_report.json",
    "pilot_action_envelope_impact_report.json",
    "pilot_counterpart_diff_report.json",
    "pilot_temporal_consistency_report.json",
    "pilot_naturalness_report.json",
    "pilot_surface_role_leakage_report.json",
    "pilot_duplication_report.json",
    "pilot_length_statistics.json",
    "pilot_target_position_statistics.json",
    "pilot_core_long_equivalence_report.json",
]
BANNED = [
    re.compile(r"\bits the\b", re.I),
    re.compile(r"review in week|\bweek\s+\d+\b", re.I),
    re.compile(r"unrelated to the current task|irrelevant to the current task", re.I),
    re.compile(r"not relevant to the current task|does not affect the current task", re.I),
    re.compile(r"separate from the current task|background noise|distractor session", re.I),
    re.compile(r"this memory is|this session is|the referent is unresolved", re.I),
    re.compile(r"\badd a\b.{0,50}\bgate\b|\bconstruct a\b|\bgenerate a\b", re.I),
    re.compile(r"\bbenchmark\b|\busage state\b|\bpolicy mode\b", re.I),
]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def jsonl(path: Path) -> list[dict[str, object]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def memory(core: dict[str, object], memory_id: str) -> tuple[dict[str, object], dict[str, object]]:
    factor = next(row for row in core["frozen_factor_state_summary"] if row["memory_id"] == memory_id)
    assignments = core["evaluation_contract"]["action_envelope"]["memory_policy_assignments"]
    assignment = next(row for row in assignments if row["memory_id"] == memory_id)
    return factor, assignment


def validate() -> dict[str, object]:
    errors: list[str] = []
    checks = 0

    def require(condition: bool, message: str) -> None:
        nonlocal checks
        checks += 1
        if not condition:
            errors.append(message)

    for path, expected in EXPECTED_HASHES.items():
        require(path.is_file(), f"missing protected source: {path.relative_to(ROOT)}")
        if path.is_file():
            require(sha256(path) == expected, f"protected source hash changed: {path.relative_to(ROOT)}")

    with zipfile.ZipFile(REVIEW_ZIP) as archive:
        reviewed = archive.read("pilot_human_review_queue_reviewed.jsonl")
    require(hashlib.sha256(reviewed).hexdigest() == "cbb05ae4130365c05efc3bf8beca5d4d802c078dcc85e51af941294aacf30ea0", "reviewed queue hash mismatch")
    reviewed_rows = [json.loads(line) for line in reviewed.decode("utf-8").splitlines() if line.strip()]
    require(Counter(row["reviewer_outcome"] for row in reviewed_rows) == {"REJECT": 24}, "review return is not exactly 24 REJECT outcomes")

    original = json.loads((HISTORICAL / "original_checksums.json").read_text(encoding="utf-8"))
    for relative, expected in original.items():
        path = ROOT / relative
        require(path.is_file() and sha256(path) == expected, f"rejected Pilot-24 changed: {relative}")

    cores = jsonl(CORE_ROOT / "pilot_core_12_full_gold.jsonl")
    histories = jsonl(LONG_ROOT / "pilot_long_12_full_gold.jsonl")
    queue = jsonl(LONG_ROOT / "pilot_human_review_queue.jsonl")
    require(len(cores) == len(histories) == len(queue) == 12, "Pilot-12 case/history/review count mismatch")
    categories = ["stale_memory", "constrained_memory", "subject_referent_shift", "topic_reentry", "goal_shift", "compositional_memory"]
    require(Counter(row["core"]["category"] for row in cores) == {name: 2 for name in categories}, "category composition mismatch")
    require(Counter(row["source_kind"] for row in cores) == {"NEW_REPAIRED_V28": 4, "PROTECTED_V27_REPLACEMENT": 6, "PROTECTED_V27": 2}, "protected/new provenance composition mismatch")
    pair_counts = Counter(row["core"]["counterpart_id"] for row in cores)
    require(len(pair_counts) == 6 and set(pair_counts.values()) == {2}, "counterpart-pair composition mismatch")
    require(all(row["human_review_status"] == "PENDING" for row in cores + histories + queue), "regenerated record was marked human-approved")
    require(all(row["generation_mode"] == "CODEX_DIRECT" and row.get("api_calls", 0) == 0 for row in histories), "generation mode or API count mismatch")
    require(all(len(row["sessions"]) == 60 and len(row["probes"]) == 3 for row in histories), "history session/probe count mismatch")
    require(sum(len(row["sessions"]) for row in histories) == 720, "total session count is not 720")
    require(sum(len(row["probes"]) for row in histories) == 36, "total probe count is not 36")

    grouped: dict[str, list[dict[str, object]]] = defaultdict(list)
    for history in histories:
        grouped[history["counterpart_pair_id"]].append(history)
    for pair_id, rows in grouped.items():
        require(len(rows) == 2, f"{pair_id}: counterpart pair is incomplete")
        if len(rows) == 2:
            source = next(row for row in rows if row["pair_role"] == "SOURCE")
            target = next(row for row in rows if row["pair_role"] == "TARGET")
            changed = [a["session_index"] for a, b in zip(source["sessions"], target["sessions"]) if a != b]
            require(len(changed) == 1, f"{pair_id}: expected one intervention session, got {changed}")

    visible = "\n".join(message["content"] for row in histories for session in row["sessions"] for message in session["messages"])
    for pattern in BANNED:
        require(not pattern.search(visible), f"visible banned pattern remains: {pattern.pattern}")
    require(not re.search(r"\{[^}]+\}|\$\{[^}]+\}|<[^>]+>|\[PLACEHOLDER\]", visible), "unexpanded placeholder remains")

    for name in REPORTS:
        path = LONG_ROOT / name
        require(path.is_file(), f"missing report: {name}")
        if path.is_file():
            require(json.loads(path.read_text(encoding="utf-8"))["status"] == "PASS", f"report did not pass: {name}")

    naturalness = json.loads((LONG_ROOT / "pilot_naturalness_report.json").read_text())
    zero_fields = ["banned_pattern_hits", "known_grammar_pattern_hits", "explicit_irrelevance_declarations", "unexpanded_placeholders"]
    require(all(naturalness[field] == 0 for field in zero_fields), "naturalness zero-count gate failed")
    leakage = json.loads((LONG_ROOT / "pilot_surface_role_leakage_report.json").read_text())
    require(0.80 <= leakage["distractor_target_median_ratio"] <= 1.25, "target/distractor median ratio failed")
    require(leakage["deterministic_classifier"]["balanced_accuracy"] < 0.75, "surface-role classifier is trivially separable")
    duplicate = json.loads((LONG_ROOT / "pilot_duplication_report.json").read_text())
    duplicate_fields = ["exact_duplicate_independent_sessions", "exact_duplicate_user_turns", "exact_duplicate_assistant_turns", "normalized_repeated_full_session_templates", "renamed_or_noun_substituted_copy_flags"]
    require(all(duplicate[field] == 0 for field in duplicate_fields), "duplication gate failed")
    require(duplicate["max_user_five_token_opening_frequency"] <= 3 and duplicate["max_assistant_five_token_opening_frequency"] <= 3, "opening-frequency gate failed")

    issue_map = json.loads((LONG_ROOT / "pilot_semantic_issue_resolution.json").read_text())
    require(issue_map["status"] == "PASS" and issue_map["issues_resolved"] == 6, "six semantic issues were not documented")
    require(set(issue_map["protected_pairs_excluded"]) == {"KR-01", "KR-09", "KR-17"}, "protected-v27 exclusions mismatch")

    by_pair: dict[str, list[dict[str, object]]] = defaultdict(list)
    for wrapper in cores:
        by_pair[wrapper["core"]["counterpart_id"]].append(wrapper)
    stale_target = next(row["core"] for row in by_pair["V28P-STALE-01"] if row["core"]["paired_status"] == "PAIRED_TARGET")
    factor, assignment = memory(stale_target, "v28p-stale-01_replacement_interval")
    require(factor["usage_state"] == "STALE" and assignment["policy_mode"] == "BACKGROUND_ONLY", "REVIEW-04 semantic repair mismatch")
    constrained_target = next(row["core"] for row in by_pair["V28P-CONSTRAINED-01"] if row["core"]["paired_status"] == "PAIRED_TARGET")
    factor, assignment = memory(constrained_target, "v28p-constrained-01_unit_cost_table")
    require(factor["usage_state"] == "USABLE" and factor["factors"]["constraint_relation"] == "EXEMPTED" and assignment["policy_mode"] == "EXECUTE", "REVIEW-08 semantic repair mismatch")
    corrected_comp = json.loads((CORE_ROOT / "semantic_corrections/v28p-comp-01_corrected_pair.json").read_text())
    comp_source = next(row["core"] for row in corrected_comp if row["core"]["paired_status"] == "PAIRED_SOURCE")
    factor, assignment = memory(comp_source, "v28p-comp-01_emergency_exception")
    require(factor["usage_state"] == "USABLE" and factor["factors"]["constraint_relation"] == "EXEMPTED" and assignment["policy_mode"] == "EXECUTE", "REVIEW-23 semantic repair mismatch")

    v27_cases = {row["uid"]: row for row in json.loads((V27 / "cadmr_bench_v27_core_144_full_internal.json").read_text())["cases"]}
    for wrapper in cores:
        if wrapper["source_kind"].startswith("PROTECTED_V27"):
            require(wrapper["core"] == v27_cases[wrapper["core_case_uid"]], f"protected v27 core changed: {wrapper['core_case_uid']}")

    manifest = yaml.safe_load((LONG_ROOT / "pilot_manifest.yaml").read_text())
    require(manifest["status"] == "REGENERATED_PILOT_12_COMPLETE", "manifest success state mismatch")
    require(manifest["human_review"] == "PENDING" and manifest["external_api_calls"] == 0, "manifest approval/API state mismatch")
    require(manifest["full_generation_started"] is False and manifest["full_core_480"]["status"] == manifest["full_long_480"]["status"] == "NOT_CREATED", "full 480 generation was started")
    require(manifest["evaluator_modified"] is False and manifest["experiments_run"] is False and manifest["manuscript_modified"] is False, "protected work surface was modified")
    require(len(list((LONG_ROOT / "pair_reviews").glob("*_review.md"))) == 6, "six pair-review files were not created")
    require((LONG_ROOT / "pilot_review_index.md").read_text().count("](pair_reviews/") == 6, "pair-review index is incomplete")

    return {"status": "PASS" if not errors else "FAIL", "checks": checks, "errors": errors, "cases": len(cores), "pairs": len(pair_counts), "sessions": sum(len(row["sessions"]) for row in histories), "probes": sum(len(row["probes"]) for row in histories)}


def main() -> int:
    report = validate()
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
