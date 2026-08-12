import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
WAVE = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_waves/core_prod_wave_002_48"
LOCKED = WAVE / "locked"
FACTORY = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_factory/core_prod_factory_remaining_420"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def check_manifest(directory):
    for line in (directory / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        expected, name = line.split("  ", 1)
        assert digest(directory / name) == expected


def test_ra4_authority_and_protected_sources_are_exact():
    queue = WAVE / "replacement_round_r3_ra4/human_review/human_review_queue.jsonl"
    assert digest(queue) == "1078862deedd663beab572d0ddb5901e1117404eefeb5a0573830769e436ac26"
    row = load_jsonl(queue)[0]
    assert row["case_uid"] == "coreprod_w02_reentry_harborvoices_scope_040_ra4"
    assert row["human_decision"] == "CORRECT_AND_CONFIRM"
    assert len(row["human_corrected_fields"]) == 1


def test_wave_002_is_exactly_48_human_confirmed_locked_cases():
    cases = load_jsonl(LOCKED / "wave_002_final_48.jsonl")
    assert len(cases) == len({case["slot_id"] for case in cases}) == len({case["case_uid"] for case in cases}) == 48
    assert {case["slot_id"] for case in cases} == {f"W02-{i:03d}" for i in range(1, 49)}
    assert Counter(case["category"] for case in cases) == Counter({
        "stale_memory": 8, "constrained_memory": 8, "subject_referent_shift": 8,
        "topic_reentry": 8, "goal_shift": 8, "compositional_memory": 8,
    })
    assert all(case["case_status"] == "HUMAN_CONFIRMED_PRODUCTION_LOCKED" for case in cases)
    assert all(case["counts_toward_final_480"] is True for case in cases)
    manifest = yaml.safe_load((LOCKED / "manifest.yaml").read_text(encoding="utf-8"))
    assert manifest["wave_status"] == "HUMAN_CONFIRMED_AND_LOCKED"
    assert manifest["cases"] == manifest["counts_toward_final_480"] == 48
    assert manifest["total_locked_core_cases"] == 60
    assert manifest["remaining_core_cases"] == 420
    check_manifest(LOCKED)


def test_ra4_correction_and_authoritative_m2_values_are_locked():
    cases = {case["case_uid"]: case for case in load_jsonl(LOCKED / "wave_002_final_48.jsonl")}
    ra4 = cases["coreprod_w02_reentry_harborvoices_scope_040_ra4"]
    m2 = ra4["memories"][1]
    assert m2["content"] == "The copied desk note says that Harbor Voices 2025 is CC BY 4.0 and permits direct full-audio downloads."
    assert m2["factors"]["validity"] == "INVALID"
    assert m2["factors"]["temporal_status"] == "SUPERSEDED"
    assert m2["usage_state"] == "STALE"
    assert m2["policy"] == "BACKGROUND_ONLY"
    correction = json.loads((LOCKED / "ra4_human_correction_application.json").read_text())
    assert correction["status"] == "PASS"
    assert correction["unrelated_semantic_changes"] == 0


def test_rejected_and_failed_candidates_are_excluded():
    uids = {case["case_uid"] for case in load_jsonl(LOCKED / "wave_002_final_48.jsonl")}
    assert "coreprod_w02_canal_allocation_reentry_040" not in uids
    assert "coreprod_w02_reentry_observatory_kestrel_040_r3c" not in uids
    report = json.loads((LOCKED / "rejected_candidate_exclusion_report.json").read_text())
    assert report["status"] == "PASS"
    assert report["rejected_or_failed_candidates_in_production"] == 0


def test_factory_ledger_has_exact_composition_and_keeps_pairs_together():
    rows = load_jsonl(FACTORY / "slot_ledger/slots_420.jsonl")
    assert len(rows) == len({row["slot_id"] for row in rows}) == 420
    assert Counter(row["record_kind"] for row in rows) == Counter({"UNPAIRED": 276, "PAIR_MEMBER": 144})
    for category in {row["category"] for row in rows}:
        category_rows = [row for row in rows if row["category"] == category]
        assert len(category_rows) == 70
        assert sum(row["record_kind"] == "UNPAIRED" for row in category_rows) == 46
        assert sum(row["record_kind"] == "PAIR_MEMBER" for row in category_rows) == 24
    groups = defaultdict(list)
    for row in rows:
        if row["pair_group"]:
            groups[row["pair_group"]].append(row)
    assert len(groups) == 72
    for members in groups.values():
        assert len(members) == 2
        assert {row["pair_role"] for row in members} == {"BASE", "INTERVENTION"}
        assert len({row["author_shard"] for row in members}) == 1
    loads = Counter(row["author_shard"] for row in rows)
    assert sorted(loads.values()) == [17] * 12 + [18] * 12


def test_crossed_reviewer_mapping_and_factory_boundaries():
    rows = load_jsonl(FACTORY / "slot_ledger/slots_420.jsonl")
    for row in rows:
        author = int(row["author_shard"][1:])
        assert row["reviewer_shard"] == f"B{((author + 7) % 24) + 1:02d}"
        assert row["human_decision"] == "PENDING"
        assert row["counts_toward_final_480"] is False
    status = json.loads((FACTORY / "orchestration/process_status.json").read_text())
    assert status["maximum_concurrent_codex_jobs"] == 8
    assert status["long_generation_started"] is False
    assert status["counts_toward_final_480"] == 0


def test_final_factory_state_when_present():
    final_path = FACTORY / "orchestration/final_status.json"
    if not final_path.exists():
        return
    final = json.loads(final_path.read_text())
    assert final["status"] == "HUMAN_REVIEW_QUEUE_READY"
    assert final["slots"] == 420
    assert final["unpaired"] == 276
    assert final["pair_groups"] == 72
    assert final["paired_records"] == 144
    assert final["human_review"] == "PENDING"
    assert final["counts_toward_final_480"] == 0
    assert final["total_locked_core_cases"] == 60
    assert final["remaining_core_cases"] == 420
    assert final["long_generation_started"] is False


def test_compiler_derives_criteria_from_compact_author_probes_when_present():
    compiled_path = FACTORY / "compiler/compiled_cases.jsonl"
    if not compiled_path.exists():
        return
    compiled = load_jsonl(compiled_path)
    assert compiled
    for case in compiled:
        assert set(case["probes"]) == {"treatment_probe", "premise_probe", "execution_probe"}
        for probe in case["probes"].values():
            assert probe["required_criteria"]
            assert probe["forbidden_criteria"]
            assert all(item["text"].strip() for item in probe["required_criteria"])
            assert all(item["text"].strip() for item in probe["forbidden_criteria"])
