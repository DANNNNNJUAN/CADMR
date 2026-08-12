import importlib.util
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "CADMR-Bench/scripts/lock_long_v7r3_protocol.py"
OUT = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/long_v7r3_protocol_lock"


def load_module():
    spec = importlib.util.spec_from_file_location("long_protocol_lock", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_authorities_and_core_post_lock_audit_pass():
    module = load_module()
    rows = module.verify_authorities()
    assert all(row["verification"] == "PASS" for row in rows)
    audit = module.audit_core()
    assert audit["status"] == "PASS"
    assert audit["counts"]["records"] == 480
    assert audit["counts"]["pair_groups"] == 72
    assert audit["counts"]["probes"] == 1440


def test_protocol_rules_are_grounded_and_typed():
    rows = load_module().rules()
    assert len(rows) >= 30
    assert len({row["rule_id"] for row in rows}) == len(rows)
    assert all(row["supporting_artifacts"] for row in rows)
    assert all(row["rule_class"] in {
        "CORE_DERIVED", "SEMANTIC_NECESSITY", "VALIDATED_V7R3_DESIGN",
        "NEGATIVE_EVIDENCE_MITIGATION", "DETERMINISTIC_RELEASE_REQUIREMENT",
        "HUMAN_REVIEW_REQUIREMENT",
    } for row in rows)


def test_locked_package_is_protocol_only_and_checksum_complete():
    manifest = __import__("yaml").safe_load((OUT / "manifest.yaml").read_text())
    assert manifest["task_status"] == "LONG_V7R3_DERIVED_PROTOCOL_LOCKED"
    assert manifest["protocol_status"] == "LOCKED"
    assert manifest["long_dataset_status"] == "NOT_GENERATED"
    assert manifest["generated_long_histories"] == 0
    assert manifest["human_decisions_modified"] == 0
    assert {path.name for path in OUT.glob("*.jsonl")} == {
        "source_authority_ledger.jsonl", "protocol_rule_ledger.jsonl",
        "negative_evidence_ledger.jsonl",
    }
    assert not any("history" in path.name and "ledger" not in path.name for path in OUT.iterdir())
    for line in (OUT / "SHA256SUMS.txt").read_text().splitlines():
        expected, name = line.split(None, 1)
        assert load_module().digest(OUT / name.strip()) == expected


def test_session_contract_and_classifier_are_preregistered():
    manifest = __import__("yaml").safe_load((OUT / "manifest.yaml").read_text())
    if manifest["protocol_status"] == "NOT_LOCKED":
        assert not (OUT / "session_semantic_contract.schema.json").exists()
        assert not (OUT / "surface_classifier_preregistration.json").exists()
        return
    schema = json.loads((OUT / "session_semantic_contract.schema.json").read_text())
    assert schema["properties"]["message_necessity_class"]["enum"] == ["TWO", "FOUR", "SIX"]
    classifier = json.loads((OUT / "surface_classifier_preregistration.json").read_text())
    assert classifier["group_disjoint"] is True
    assert "0.75" in classifier["pass_rule"]
    assert classifier["hyperparameter_tuning"] == "FORBIDDEN"
