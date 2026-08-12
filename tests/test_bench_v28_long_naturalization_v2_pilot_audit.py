import importlib.util
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "CADMR-Bench/scripts/audit_long_v2_naturalized_pilot.py"


def load_module():
    spec = importlib.util.spec_from_file_location("long_v2_pilot_audit", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_pilot_audit_is_read_only_and_reproducible(tmp_path):
    module = load_module()
    protected_before = {path: module.sha256_file(path) for path in module.PROTECTED_HASHES}
    output = tmp_path / "pilot_audit"

    report = module.run(output)

    assert report["task_status"] == "COMPLETE"
    assert report["scale_readiness"] == "LONG_V2_PILOT_REVISION_REQUIRED"
    assert report["source_immutability"] == "PASS"
    assert protected_before == {path: module.sha256_file(path) for path in module.PROTECTED_HASHES}
    assert len(list(output.iterdir())) == 11


def test_distribution_noise_expansion_and_advisories(tmp_path):
    module = load_module()
    output = tmp_path / "pilot_audit"
    module.run(output)

    distribution = json.loads((output / "message_distribution_audit.json").read_text())
    assert distribution["identical_43_14_3_template"] is True
    assert distribution["distribution_template_risk"] is True
    assert distribution["expanded_sessions"] == 204
    assert distribution["semantic_transition_sessions_expanded"] == 52

    noise = json.loads((output / "noise_leakage_audit.json").read_text())
    assert noise["noise_sessions_inspected"] == 464
    assert noise["suspected_leakage_count"] == 0
    assert noise["result"] == "PASS"

    expansion = json.loads((output / "expansion_quality_audit.json").read_text())
    assert expansion["four_message_sessions"] == 168
    assert expansion["six_message_sessions"] == 36
    assert expansion["sessions_with_filler_only_expansion"] == 204
    assert expansion["sessions_with_new_evidence"] == 0

    advisories = [json.loads(line) for line in (output / "spot_check_advisory.jsonl").read_text().splitlines()]
    assert len(advisories) == 24
    assert all("human_decision" not in row for row in advisories)
    assert sum(row["advisory"] == "RECOMMEND_MINOR_REWRITE" for row in advisories) == 12
    assert sum(row["advisory"] == "RECOMMEND_REJECT_PILOT_PATTERN" for row in advisories) == 12


def test_manifest_and_checksum_contract(tmp_path):
    module = load_module()
    output = tmp_path / "pilot_audit"
    module.run(output)

    manifest = yaml.safe_load((output / "manifest.yaml").read_text())
    assert manifest["audit_role"] == "READ_ONLY_AI_ADVISORY"
    assert manifest["human_decisions_pending"] == 24
    assert manifest["human_decisions_modified"] == 0
    assert manifest["long_480_generated"] is False

    checksums = module.parse_checksum_file(output / "SHA256SUMS.txt")
    expected = {path.name for path in output.iterdir() if path.name != "SHA256SUMS.txt"}
    assert set(checksums) == expected
    assert all(module.sha256_file(output / name) == digest for name, digest in checksums.items())


def test_read_only_audit_does_not_advance_paper_progress():
    from scripts.paper_workflow import task_progress

    assert task_progress({
        "status": "COMPLETE",
        "task_type": "LONG_NATURALIZATION_PILOT_AUDIT",
        "paper_progress_impact": "NONE",
    }) is None
