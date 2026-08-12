"""Offline citation-request import and audit helpers for the writing workflow."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import yaml


ROOT = Path(__file__).resolve().parents[1]
REQUEST_STATUSES = {"MISSING", "REQUESTED", "CANDIDATE_FOUND", "VERIFIED", "INSERTED", "AUDITED"}
CLAIM_TYPES = {
    "BACKGROUND",
    "PRIOR_WORK_DESCRIPTION",
    "BENCHMARK_DESCRIPTION",
    "COMPARATIVE_GAP",
    "METHOD_ATTRIBUTION",
    "EMPIRICAL_CONTEXT",
}
SENSITIVITIES = {"OPTIONAL", "REQUIRED", "COMPARATIVE", "NOVELTY_SENSITIVE"}
AUDIT_RESULTS = {"DIRECT", "PARTIAL", "CONTEXTUAL_ONLY", "UNSUPPORTED"}


def read_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


def write_yaml(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        yaml.safe_dump(data, handle, sort_keys=False, allow_unicode=False)


def import_verified_citations(input_path: Path, root: Path = ROOT) -> list[str]:
    """Import only human-verified metadata supplied in a local YAML package."""
    supplied = read_yaml(input_path).get("verified_citations", [])
    request_path = root / "writing" / "citation_requests.yaml"
    manifest_path = root / "writing" / "citation_manifest.yaml"
    requests_data = read_yaml(request_path)
    manifest = read_yaml(manifest_path)
    requests = {item.get("request_id"): item for item in requests_data.get("citation_requests", [])}
    citations = manifest.setdefault("verified_citations", [])
    by_key = {item.get("citation_key"): item for item in citations}
    bib_path = root / "references" / "references.bib"
    bib_text = bib_path.read_text(encoding="utf-8") if bib_path.exists() else ""
    imported: list[str] = []

    for item in supplied:
        request_id = item.get("request_id")
        if request_id not in requests:
            raise SystemExit(f"Unknown citation request: {request_id}")
        if item.get("verification_completed") is not True:
            raise SystemExit(f"{request_id}: verification_completed must be true")
        key = item.get("citation_key")
        bibtex = item.get("bibtex")
        if not key or not isinstance(bibtex, str) or not bibtex.strip():
            raise SystemExit(f"{request_id}: citation_key and exact supplied BibTeX are required")
        metadata = {
            field: value
            for field, value in item.items()
            if field not in {
                "request_id",
                "verification_completed",
                "bibtex",
                "insert_citation",
                "insertion_explanation",
                "support_assessment",
            }
        }
        metadata["verification_status"] = "VERIFIED"
        if key in by_key and by_key[key] != metadata:
            raise SystemExit(f"{request_id}: supplied metadata conflicts with existing key {key}")
        if key not in by_key:
            citations.append(metadata)
            by_key[key] = metadata
        if f"{{{key}," not in bib_text:
            bib_text = bib_text.rstrip() + "\n\n" + bibtex.strip() + "\n"
        request = requests[request_id]
        keys = list(request.get("verified_citation_keys", []))
        if key not in keys:
            keys.append(key)
        request["verified_citation_keys"] = keys
        support = item.get("support_assessment")
        if support is not None:
            if support not in AUDIT_RESULTS:
                raise SystemExit(f"{request_id}: invalid support_assessment {support}")
            request["support_assessment"] = support
        inserted = False
        if item.get("insert_citation") is True:
            if support != "DIRECT":
                raise SystemExit(f"{request_id}: automatic insertion requires DIRECT support")
            inserted = _insert_verified_key(root, request, str(key))
        request["status"] = "INSERTED" if inserted else "VERIFIED"
        if item.get("insertion_explanation"):
            request["insertion_explanation"] = item["insertion_explanation"]
        imported.append(str(key))

    write_yaml(request_path, requests_data)
    write_yaml(manifest_path, manifest)
    bib_path.parent.mkdir(parents=True, exist_ok=True)
    bib_path.write_text(bib_text, encoding="utf-8")
    _sync_section_citation_status(root, requests_data)
    return imported


def _insert_verified_key(root: Path, request: dict[str, Any], key: str) -> bool:
    sentence = str(request.get("exact_sentence", ""))
    if not sentence:
        return False
    if f"@{key}" in sentence:
        request["insertion_explanation"] = f"Verified key @{key} was already present in the exact sentence."
        return True
    replacement = sentence[:-1] + f" [@{key}]." if sentence.endswith(".") else sentence + f" [@{key}]"
    changed: list[str] = []
    section_dir = root / "writing" / "sections" / str(request.get("section_id"))
    for name in ["final.md", "merged_draft.md"]:
        path = section_dir / name
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        if sentence in text:
            path.write_text(text.replace(sentence, replacement, 1), encoding="utf-8")
            changed.append(str(path.relative_to(root)))
    if changed:
        request["exact_sentence"] = replacement
        request["insertion_explanation"] = (
            f"Inserted verified key @{key} into the exact sentence in " + ", ".join(changed) + "."
        )
        return True
    return False


def audit_citations(root: Path = ROOT, output_path: Path | None = None) -> dict[str, int]:
    request_path = root / "writing" / "citation_requests.yaml"
    data = read_yaml(request_path)
    counts = {result: 0 for result in AUDIT_RESULTS}
    rows: list[str] = []
    for request in data.get("citation_requests", []):
        section_id = request.get("section_id")
        section_dir = root / "writing" / "sections" / str(section_id)
        texts = []
        for name in ["final.md", "merged_draft.md"]:
            path = section_dir / name
            if path.exists():
                texts.append(path.read_text(encoding="utf-8"))
        exact_sentence = str(request.get("exact_sentence", ""))
        inserted = any(exact_sentence in text for text in texts)
        has_explanation = bool(request.get("insertion_explanation"))
        assessment = str(request.get("support_assessment", "UNSUPPORTED"))
        if assessment not in AUDIT_RESULTS:
            assessment = "UNSUPPORTED"
        if request.get("status") in {"VERIFIED", "INSERTED", "AUDITED"} and not inserted and not has_explanation:
            assessment = "UNSUPPORTED"
        request["audit_result"] = assessment
        if request.get("status") in {"INSERTED", "AUDITED"}:
            request["status"] = "AUDITED"
        counts[assessment] += 1
        rows.append(
            f"| {request.get('request_id')} | {section_id} | {request.get('status')} | "
            f"{assessment} | {'yes' if inserted else 'no'} |"
        )
    write_yaml(request_path, data)
    _sync_section_citation_status(root, data)
    report = output_path or root / "writing" / "reviews" / "paper_level" / "citation_audit.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(
        "# Citation Audit\n\n"
        "This audit is offline. It checks registered support assessments, exact manuscript sentences, "
        "verified keys, and insertion records; it does not search for references.\n\n"
        "| Request | Section | Status | Support | Exact sentence present |\n"
        "|---|---|---|---|---|\n"
        + "\n".join(rows)
        + "\n",
        encoding="utf-8",
    )
    return counts


def _sync_section_citation_status(root: Path, requests_data: dict[str, Any]) -> None:
    registry_path = root / "writing" / "section_registry.yaml"
    registry = read_yaml(registry_path)
    requests = requests_data.get("citation_requests", [])
    for section in registry.get("sections", []):
        sid = section.get("section_id")
        scoped = [item for item in requests if item.get("section_id") == sid]
        if not scoped:
            status = "NOT_CHECKED"
        elif all(
            item.get("status") == "AUDITED" and item.get("audit_result") in {"DIRECT", "PARTIAL"}
            for item in scoped
            if item.get("sensitivity") == "REQUIRED"
        ) and all(item.get("status") == "AUDITED" for item in scoped):
            status = "CITATION_COMPLETE"
        elif any(item.get("status") in {"VERIFIED", "INSERTED", "AUDITED"} for item in scoped):
            status = "PARTIALLY_VERIFIED"
        else:
            status = "CITATION_PENDING"
        section["citation_status"] = status
        state_path = root / "writing" / "sections" / str(sid) / "section_state.yaml"
        if state_path.exists():
            state = read_yaml(state_path)
            state["citation_status"] = status
            write_yaml(state_path, state)
    write_yaml(registry_path, registry)


def generate_request_package(root: Path = ROOT) -> str:
    requests = read_yaml(root / "writing" / "citation_requests.yaml").get("citation_requests", [])
    pending = [item for item in requests if item.get("status") in {"MISSING", "REQUESTED", "CANDIDATE_FOUND"}]
    return yaml.safe_dump({"citation_requests": pending}, sort_keys=False, allow_unicode=False).strip()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Manage offline citation requests")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("package")
    importer = sub.add_parser("import-verified")
    importer.add_argument("--input", required=True)
    auditor = sub.add_parser("audit")
    auditor.add_argument("--output")
    args = parser.parse_args(argv)
    if args.command == "package":
        print(generate_request_package(ROOT))
    elif args.command == "import-verified":
        keys = import_verified_citations(Path(args.input), ROOT)
        print("Imported verified citation keys: " + (", ".join(keys) if keys else "NONE"))
    else:
        counts = audit_citations(ROOT, Path(args.output) if args.output else None)
        print(yaml.safe_dump(counts, sort_keys=True).strip())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
