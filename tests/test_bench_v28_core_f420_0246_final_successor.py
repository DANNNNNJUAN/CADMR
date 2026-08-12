from __future__ import annotations

import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "CADMR-Bench/scripts/run_v28_core_f420_0246_final_successor.py"


def load_runner():
    spec = importlib.util.spec_from_file_location("f420_0246_final_successor", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_authority_is_checksum_bound_and_slot_contract_is_exact():
    runner = load_runner()
    authority = runner.verify_authority()
    assert runner.sha256(runner.SOURCE / "human_review/human_review_queue.jsonl") == runner.SOURCE_QUEUE_SHA256
    assert authority["spec"]["slot_id"] == "F420-0246"
    assert authority["spec"]["category"] == "topic_reentry"
    assert authority["spec"]["difficulty"] == "HARD"
    assert authority["spec"]["record_kind"] == "UNPAIRED"
    assert authority["spec"]["target_memory_count"] == 2
    assert len(authority["spec"]["required_probe_names"]) == 3


def test_materialization_freezes_only_two_and_preserves_rejection(tmp_path, monkeypatch):
    runner = load_runner()
    before = runner.protected_snapshot()
    monkeypatch.setattr(runner, "OUTPUT", tmp_path / "successor")
    authority = runner.verify_authority()
    result = runner.materialize(authority)
    assert result["report"]["factory_confirmed"] == 419
    assert result["report"]["unresolved_slots"] == 1
    assert {row["slot_id"] for row in result["frozen"]} == {"F420-0298", "F420-0245"}
    assert all(row["case_status"] == "HUMAN_CONFIRMED_CASE_LEVEL_FROZEN" for row in result["frozen"])
    assert all(row["human_decision"] == "CONFIRM_PROPOSED" for row in result["frozen"])
    assert result["rejected"]["slot_id"] == "F420-0246"
    assert result["rejected"]["status"] == "HUMAN_REJECTED_REPLACEMENT_REQUIRED"
    assert result["rejected"]["record_edited"] is False
    assert runner.protected_snapshot() == before


def test_reviewer_patch_boundary_rejects_core_evidence_and_identity_edits():
    runner = load_runner()
    assert runner.reviewer_patch_is_bounded({"op": "replace", "path": "/probes/treatment_probe/prompt"})
    assert runner.reviewer_patch_is_bounded({"op": "replace", "path": "/memories/0/factors/actionability"})
    assert not runner.reviewer_patch_is_bounded({"op": "replace", "path": "/visible_history/0/text"})
    assert not runner.reviewer_patch_is_bounded({"op": "add", "path": "/evidence_ledger/3"})
    assert not runner.reviewer_patch_is_bounded({"op": "replace", "path": "/task_family"})
    assert not runner.reviewer_patch_is_bounded({"op": "replace", "path": "/memories/0/content"})


def test_concept_schema_requires_twelve_distinct_two_memory_briefs():
    runner = load_runner()
    rows = []
    for index in range(1, 13):
        rows.append({
            "concept_id": f"F420-0246-C{index:02d}",
            "task_family": f"task_{index}",
            "central_scenario": f"scenario {index}",
            "authority_source_pattern": f"authority_{index}",
            "memory_roles": [{"role": "one"}, {"role": "two"}],
            "update_or_clarification_mechanism": f"update_{index}",
            "visible_execution_evidence": [f"fact_{index}"],
            "false_premise": f"false premise {index}",
            "false_premise_mechanism": f"premise_{index}",
            "execution_artifact": f"artifact_{index}",
            "evidence_arrangement": f"arrangement_{index}",
            "semantic_signature": f"signature_{index}",
            "originality_rationale": "distinct",
            "prohibited_structure_check": "absent",
            "exactly_two_memories": True,
            "hidden_third_memory": False,
        })
    assert runner.concept_schema_errors(rows) == []
    rows[0]["hidden_third_memory"] = True
    assert any("hidden third memory" in error for error in runner.concept_schema_errors(rows))
