import hashlib
import importlib.util
import json
from pathlib import Path

import pytest
import yaml


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "CADMR-Bench/scripts/build_long_v2_naturalized_overlay.py"
SOURCE = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/pilot_12_regenerated/pilot_long_12_full_gold.jsonl"
OUTPUT = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/long_v2_naturalized"


def load_module():
    spec = importlib.util.spec_from_file_location("long_v2_naturalized", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_jsonl(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def test_noise_rewrite_is_grounded_and_removes_generator_markers():
    module = load_module()
    source = load_jsonl(SOURCE)[0]
    session = next(row for row in source["sessions"] if row["role_label"] == "IRRELEVANT_NOISE")
    messages, flags = module.rewrite_noise(session)
    text = " ".join(row["content"].lower() for row in messages)
    assert len(messages) == 2
    assert "REPEATED_OPENING_SYNTAX" in flags
    assert "REPEATED_TWO_OPTION_STRUCTURE" in flags
    assert not any(marker in text for marker in module.GENERATOR_MARKERS)
    assert not any(marker in text for marker in module.LATENT_FUTURE_MARKERS)
    assert "benchmark" not in text and "semantic_effect" not in text


def test_per_history_allocation_and_semantic_invariance():
    module = load_module()
    source = load_jsonl(SOURCE)
    target = [module.naturalize_history(row)[0] for row in source]
    report = module.validate_histories(source, target)
    assert report["status"] == "PASS"
    assert report["message_count_distribution"] == {"2": 516, "4": 168, "6": 36}
    assert all(
        sorted(len(session["messages"]) for session in row["sessions"]).count(2) == 43
        for row in target
    )
    assert report["semantic_effect_changes"] == 0
    assert report["execution_critical_evidence_changes"] == 0
    assert report["counterpart_pair_invariant_changes"] == 0


def test_fail_closed_on_label_or_evidence_change():
    module = load_module()
    source = load_jsonl(SOURCE)
    target = [module.naturalize_history(row)[0] for row in source]
    target[0]["sessions"][0]["role_label"] = "TARGET_EVIDENCE"
    target[1]["sessions"][7]["messages"][0]["content"] = "changed evidence"
    report = module.validate_histories(source, target)
    assert report["status"] == "FAIL"
    assert report["execution_critical_evidence_changes"] == 1


def test_overlay_artifacts_and_checksums_when_present():
    if not OUTPUT.exists():
        pytest.skip("overlay not built yet")
    manifest = yaml.safe_load((OUTPUT / "manifest.yaml").read_text())
    assert manifest["status"] == "LONG_V2_NATURALIZED_OVERLAY_READY"
    assert manifest["human_review"] == "PENDING"
    assert manifest["semantic_invariance"] == "PASS"
    report = json.loads((OUTPUT / "semantic_invariance_report.json").read_text())
    assert report["status"] == "PASS"
    checksums = {}
    for line in (OUTPUT / "SHA256SUMS.txt").read_text().splitlines():
        digest, name = line.split("  ", 1)
        checksums[name] = digest
        expected = {
            str(path.relative_to(OUTPUT)) for path in OUTPUT.rglob("*")
            if path.is_file()
            and path.name != "SHA256SUMS.txt"
            and "pilot_audit" not in path.relative_to(OUTPUT).parts
        }
    assert set(checksums) == expected
    assert all(hashlib.sha256((OUTPUT / name).read_bytes()).hexdigest() == digest for name, digest in checksums.items())


def test_builder_is_non_destructive_and_refuses_overwrite(tmp_path):
    module = load_module()
    before = module.verify_sources()
    target = tmp_path / "overlay"
    result = module.execute(target)
    assert result["semantic_invariance"] == "PASS"
    assert module.verify_sources() == before
    with pytest.raises(RuntimeError, match="output already exists"):
        module.execute(target)
