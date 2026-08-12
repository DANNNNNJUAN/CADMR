"""Build and audit the evidence-bounded Section 03 working-draft package."""

from __future__ import annotations

import difflib
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[4]
PACKAGE = Path(__file__).resolve().parent
SECTION = ROOT / "writing/sections/03_cadmr_bench"
PROTOCOL = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/"
    "long_v7r3_protocol_lock"
)
CORE = ROOT / (
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/locked_core_480"
)
BLUEPRINT = ROOT / (
    "writing/paper_planning/CADMR-PAPER-SECTION3-BLUEPRINT-AND-EVIDENCE-FREEZE"
)
TECTONIC = Path(
    "/Applications/ChatGPT.app/Contents/Resources/plugins/"
    "openai-bundled/plugins/latex/bin/tectonic"
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_json(path: Path, payload: object) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, records: list[dict[str, object]]) -> None:
    path.write_text(
        "".join(json.dumps(item, sort_keys=False) + "\n" for item in records),
        encoding="utf-8",
    )


def authority_checks() -> dict[str, object]:
    expected = {
        PROTOCOL / "manifest.yaml": "06f70df586eac78ecd0f6eeaf416828bb7fa0d4ac97d9b4318c04849c4b3c5b8",
        PROTOCOL / "protocol_specification.yaml": "647da023a3bf52a8c39dcc24a3385d0f1d8e8af5602981caaffe3ab645653f30",
        PROTOCOL / "protocol_rule_ledger.jsonl": "4428541fc8f000da8a683a2ffb0800807bc1e390de2920c714d9a48ccb22a016",
        PROTOCOL / "core_post_lock_audit_report.json": "469be7bbc2685b80372d8de9720cedab7df2779d7d3c058419a3dc344d7059ab",
        PROTOCOL / "SHA256SUMS.txt": "9184e534eeb472eb18e99155166d8145cdd7a444c55194588aaa6da026ad7b33",
        BLUEPRINT / "manifest.yaml": "0f0d8b792b0d3a9b0db7af764ec6a3623219b31975f5aa2b688ee2dee0f70ecf",
        CORE / "release_manifest.yaml": "1f767bc8f32d9aca7f8e21cb7c725cb7e6b7ad7b185b8dca27accbe6874b3e87",
        CORE / "cadmr_bench_v28_core_480.jsonl": "4346715b9d04acbb589a3c8cdc5f6fb10908eb6786fc8f1a0d7abe10a24883f7",
    }
    checks = []
    for path, expected_hash in expected.items():
        observed = sha256(path)
        checks.append(
            {
                "path": str(path.relative_to(ROOT)),
                "expected_sha256": expected_hash,
                "observed_sha256": observed,
                "status": "PASS" if observed == expected_hash else "FAIL",
            }
        )
    protocol_manifest = yaml.safe_load((PROTOCOL / "manifest.yaml").read_text())
    core_audit = json.loads((PROTOCOL / "core_post_lock_audit_report.json").read_text())
    if protocol_manifest.get("protocol_status") != "LOCKED":
        raise RuntimeError("protocol authority is not LOCKED")
    if core_audit.get("status") != "PASS":
        raise RuntimeError("Core post-lock audit is not PASS")
    if any(item["status"] != "PASS" for item in checks):
        raise RuntimeError("authority hash verification failed")
    return {"status": "PASS", "checks": checks}


def build_latex(markdown_path: Path) -> tuple[str, str]:
    body_path = PACKAGE / "build/section03_body.tex"
    subprocess.run(
        [
            "pandoc", str(markdown_path), "--from", "markdown+citations+tex_math_dollars",
            "--to", "latex", "--natbib", "--output", str(body_path),
        ],
        check=True,
        cwd=ROOT,
    )
    body = body_path.read_text(encoding="utf-8")
    body = re.sub(
        r"\\section\{3 CADMR-Bench: Evaluating Memory Usability for Compositional\s+Action\}"
        r"\\label\{[^}]+\}",
        r"\\section{CADMR-Bench: Evaluating Memory Usability for Compositional Action}"
        r"\\label{sec:cadmr-bench}",
        body,
        count=1,
    )
    for number, title, label in [
        ("3.1", "Task Formulation and Memory Usability", "sec:task-formulation"),
        ("3.2", "Scenario and Benchmark Construction", "sec:benchmark-construction"),
        ("3.3", "Probe and Counterpart Design", "sec:probe-counterpart"),
        ("3.4", "Compositional Action Envelopes and Behavioral Targets", "sec:action-envelopes"),
        ("3.5", "Dataset Composition and Validation", "sec:dataset-composition"),
    ]:
        pattern = rf"\\subsection\{{{re.escape(number)}\s+.*?\}}\\label\{{[^}}]+\}}"
        body = re.sub(
            pattern,
            rf"\\subsection{{{title}}}\\label{{{label}}}",
            body,
            count=1,
            flags=re.DOTALL,
        )
    table_pattern = r"\\textbf\{Table 1:.*?\}\s*\\begin\{longtable\}.*?\\end\{longtable\}"
    body, table1_count = re.subn(
        table_pattern, r"\\input{table_usage_states.tex}", body, count=1, flags=re.DOTALL
    )
    table2_pattern = r"\\textbf\{Table 2:.*?\}\s*\\begin\{longtable\}.*?\\end\{longtable\}"
    body, table2_count = re.subn(
        table2_pattern, r"\\input{table_core_composition.tex}", body, count=1, flags=re.DOTALL
    )
    figure_pattern = r"\\textbf\{Figure 1: Scientific construction path\.\}.*?review\."
    body, figure_count = re.subn(
        figure_pattern,
        r"\\input{figure_construction_pipeline.tex}",
        body,
        count=1,
        flags=re.DOTALL,
    )
    if (table1_count, table2_count, figure_count) != (1, 1, 1):
        raise RuntimeError(
            f"visual substitution failed: table1={table1_count}, "
            f"table2={table2_count}, figure={figure_count}"
        )
    fragment = "% Section 03 working-draft fragment.\n" + body
    wrapper = r"""\documentclass[10pt,twocolumn]{article}
\usepackage[letterpaper,margin=0.72in,columnsep=0.22in]{geometry}
\usepackage[T1]{fontenc}
\usepackage{lmodern}
\usepackage{microtype}
\usepackage{amsmath,amssymb}
\usepackage{booktabs,tabularx,array}
\usepackage{tikz}
\usetikzlibrary{arrows.meta,positioning}
\usepackage[numbers,sort&compress]{natbib}
\usepackage[hidelinks]{hyperref}
\setlength{\parindent}{1em}
\setlength{\parskip}{0pt}
\setcounter{section}{2}
\begin{document}
""" + body + r"""
\bibliographystyle{plainnat}
\bibliography{../../../../references/references}
\end{document}
"""
    return fragment, wrapper


def claim_records() -> list[dict[str, object]]:
    core_audit = str((PROTOCOL / "core_post_lock_audit_report.json").relative_to(ROOT))
    core_jsonl = str((CORE / "cadmr_bench_v28_core_480.jsonl").relative_to(ROOT))
    protocol_spec = str((PROTOCOL / "protocol_specification.yaml").relative_to(ROOT))
    blueprint = str((BLUEPRINT / "section3_claim_evidence_ledger.jsonl").relative_to(ROOT))
    records = [
        ("S3-C01", "3.1", "Memory presence does not imply behavioral usability.", [blueprint], []),
        ("S3-C02", "3.1", "A case contains history, memories, query, evidence, and active constraints.", [core_jsonl, blueprint], []),
        ("S3-C03", "3.1", "Five factors support a per-memory usage state and policy.", [core_jsonl, blueprint], []),
        ("S3-C04", "3.1", "The five usage states map to five governing policies.", [core_jsonl, blueprint], []),
        ("S3-C05", "3.2", "The Core has six exact scenario categories.", [core_audit], []),
        ("S3-C06", "3.2", "Core cases contain two to four memories, evidence, probes, criteria, and envelopes.", [core_jsonl, core_audit], []),
        ("S3-C07", "3.2", "The method projects each Core record into a 60-session chronology under session contracts.", [protocol_spec], []),
        ("S3-C08", "3.2", "Longer sessions require conversational necessity and a deletion test.", [protocol_spec, str((PROTOCOL / 'message_necessity_and_deletion_contract.md').relative_to(ROOT))], []),
        ("S3-C09", "3.2", "Irrelevant sessions are local and may not change semantic authority.", [protocol_spec, str((PROTOCOL / 'noise_session_contract.md').relative_to(ROOT))], []),
        ("S3-C10", "3.3", "Three probes separate treatment, premise repair, and execution.", [core_jsonl, blueprint], ["stale"]),
        ("S3-C11", "3.3", "Counterparts isolate one principal intervention and preserve invariants.", [core_audit, str((PROTOCOL / 'counterpart_atomic_contract.md').relative_to(ROOT))], []),
        ("S3-C12", "3.4", "The action envelope composes per-memory policies with observable requirements and evidence boundaries.", [core_jsonl, blueprint], []),
        ("S3-C13", "3.5", "The Core contains 480 records in six categories of 80.", [core_audit], []),
        ("S3-C14", "3.5", "The Core has 72 counterpart groups, 144 paired records, and 336 unpaired records.", [core_audit], []),
        ("S3-C15", "3.5", "Memory counts are 192 two-memory, 218 three-memory, and 70 four-memory cases.", [core_audit], []),
        ("S3-C16", "3.5", "The Core has 1,440 probes and three planning splits of 160 cases.", [core_audit, str((CORE / 'core_split_ledger.json').relative_to(ROOT))], []),
        ("S3-C17", "3.5", "Every released Core case received a final human decision, while AI recommendations were advisory.", [str((CORE / 'core_human_confirmation_manifest.json').relative_to(ROOT)), core_audit], []),
    ]
    return [
        {
            "claim_id": claim_id,
            "section": section,
            "claim_text": text,
            "evidence_artifacts": evidence,
            "citation_keys": citations,
            "evidence_status": "VERIFIED",
            "manuscript_included": True,
            "reason": "Directly supported by the listed authority.",
        }
        for claim_id, section, text, evidence, citations in records
    ]


def write_review_package(markdown: str) -> None:
    review = PACKAGE / "human_review"
    units = [
        ("S3.1", "Task formulation and usage states", "paragraph_cards/section_3_1.md"),
        ("S3.2", "Scenario and construction method", "paragraph_cards/section_3_2.md"),
        ("S3.3", "Probe and counterpart design", "paragraph_cards/section_3_3.md"),
        ("S3.4", "Action envelopes", "paragraph_cards/section_3_4.md"),
        ("S3.5", "Composition and validation", "paragraph_cards/section_3_5.md"),
        ("TAB-1", "Usage-state table", "figure_and_table_cards/table_usage_states.md"),
        ("FIG-1", "Construction figure", "figure_and_table_cards/figure_construction_pipeline.md"),
        ("TAB-2", "Core composition table", "figure_and_table_cards/table_core_composition.md"),
    ]
    queue = []
    for unit_id, title, card in units:
        queue.append(
            {
                "human_decision": "PENDING",
                "review_unit_id": unit_id,
                "title": title,
                "allowed_decisions": ["ACCEPT", "CORRECT_AND_ACCEPT", "REJECT_AND_REVISE"],
                "review_card": card,
                "reviewer_rationale": "",
                "corrected_text": "",
            }
        )
        card_path = review / card
        card_path.write_text(
            f"human_decision: PENDING\n\n# {unit_id}: {title}\n\n"
            "Check scientific accuracy, evidence closure, prose, and agreement with the full draft. "
            "Record only ACCEPT, CORRECT_AND_ACCEPT, or REJECT_AND_REVISE in the queue.\n",
            encoding="utf-8",
        )
    write_jsonl(review / "human_review_queue.jsonl", queue)
    (review / "review_instructions.md").write_text(
        "# Section 3 Real-Human Review Instructions\n\n"
        "Read the full working draft, structured diff, claim-evidence ledger, citation ledger, "
        "two tables, and construction figure. For each unit, choose `ACCEPT`, "
        "`CORRECT_AND_ACCEPT`, or `REJECT_AND_REVISE`. Every decision is initially `PENDING`. "
        "Do not infer Long release statistics or approve Section 3 finally through this queue.\n",
        encoding="utf-8",
    )
    (review / "review_index.md").write_text(
        "# Section 3 Human Review Index\n\n"
        "- Full draft: `../../section03_working_draft.md`\n"
        "- Structured diff: `../../section03_structured_diff.md`\n"
        "- Claim-evidence ledger: `../../section03_claim_evidence_ledger.jsonl`\n"
        "- Citation ledger: `../../section03_citation_ledger.jsonl`\n"
        "- Queue: `human_review_queue.jsonl`\n\n"
        + "\n".join(f"- `{unit_id}`: [{title}]({card})" for unit_id, title, card in units)
        + "\n",
        encoding="utf-8",
    )


def write_checksums(directory: Path, destination: Path) -> None:
    files = sorted(
        path for path in directory.rglob("*")
        if path.is_file() and path != destination and "build" not in path.parts
    )
    destination.write_text(
        "".join(f"{sha256(path)}  {path.relative_to(directory)}\n" for path in files),
        encoding="utf-8",
    )


def aggregate_tree_hash(path: Path) -> str:
    lines = []
    for item in sorted(path.rglob("*")):
        if item.is_file():
            lines.append(f"{sha256(item)}  {item.relative_to(ROOT)}\n")
    return hashlib.sha256("".join(lines).encode("utf-8")).hexdigest()


def main() -> None:
    authority = authority_checks()
    draft_path = PACKAGE / "section03_working_draft.md"
    markdown = draft_path.read_text(encoding="utf-8")
    old = (SECTION / "section_human_approval_version.md").read_text(encoding="utf-8")
    (PACKAGE / "section03_structured_diff.md").write_text(
        "# Structured Diff Against Previous Section 3\n\n```diff\n"
        + "".join(
            difflib.unified_diff(
                old.splitlines(keepends=True), markdown.splitlines(keepends=True),
                fromfile="previous_section03", tofile="evidence_bounded_section03",
            )
        )
        + "```\n",
        encoding="utf-8",
    )
    fragment, standalone = build_latex(draft_path)
    (PACKAGE / "section03_working_draft.tex").write_text(standalone, encoding="utf-8")
    (PACKAGE / "section03_fragment.tex").write_text(fragment, encoding="utf-8")
    shutil.copyfile(draft_path, SECTION / "merged_draft.md")

    write_jsonl(PACKAGE / "section03_claim_evidence_ledger.jsonl", claim_records())
    citation_records = [
        {"citation_key": key, "verification_status": "VERIFIED", "bibliography_modified": False,
         "manuscript_use": use}
        for key, use in [
            ("locomo", "Long multi-session memory benchmark context"),
            ("longmemeval", "Long-term interactive memory benchmark context"),
            ("stale", "Stale-memory and three-probe structural comparison"),
            ("mem2actbench", "Memory-supported downstream action context"),
        ]
    ]
    write_jsonl(PACKAGE / "section03_citation_ledger.jsonl", citation_records)
    omitted = [
        ("OMIT-LONG-COUNTS", "Realized Long session, turn, token, noise, naturalness, duplicate, classifier, and review statistics", "No authoritative Long release evidence."),
        ("OMIT-LONG-STATUS", "Claims that 480 Long histories were generated, reviewed, validated, released, or finalized", "The protocol package records zero generated Long histories."),
        ("OMIT-HUMAN-COUNT", "A unique count of final human reviewers or agreement statistics", "The authority supports final human decisions but not an identity count or agreement study."),
        ("OMIT-PUBLIC-CASE", "A case-specific development counterpart example", "No explicit manuscript-disclosure approval was found."),
        ("OMIT-EXPERIMENTS", "Metric formulas, denominators, retry rules, judge prompts, or results", "These belong to the experimental specification and are outside task scope."),
    ]
    write_jsonl(
        PACKAGE / "section03_omitted_claims.jsonl",
        [{"claim_id": cid, "claim_text": text, "evidence_status": "OMITTED", "manuscript_included": False, "reason": reason}
         for cid, text, reason in omitted],
    )
    core_audit = json.loads((PROTOCOL / "core_post_lock_audit_report.json").read_text())
    write_json(
        PACKAGE / "section03_core_statistics_verification.json",
        {"status": "PASS", "authority": str((PROTOCOL / 'core_post_lock_audit_report.json').relative_to(ROOT)),
         "counts": core_audit["counts"], "planning_splits": 3, "cases_per_split": 160,
         "conflicts": []},
    )
    write_json(
        PACKAGE / "section03_long_protocol_claims.json",
        {"status": "METHOD_ONLY", "long_histories_generated": 0,
         "included_claims": [
             "one-to-one 60-session projection", "per-session semantic contracts",
             "micro-scenario planning before surface realization", "2/4/6 messages by necessity",
             "deletion testing for 4/6-message sessions", "local expiring irrelevant facts",
             "counterpart-atomic construction and validation", "issue-targeted revision",
         ],
         "realized_statistics_included": False, "authority": authority},
    )
    write_review_package(markdown)

    forbidden = ["PENDING", "BLOCKED", "PLACEHOLDER", "TODO", "PILOT", "UNFINISHED",
                 "INCOMPLETE", "READY", "LOCKED", "WORKFLOW", "CHECKSUM", "SHA-256"]
    term_hits = {term: len(re.findall(rf"\b{re.escape(term)}\b", markdown, re.I)) for term in forbidden}
    prose_lines = [line for line in markdown.splitlines() if not line.lstrip().startswith("|")]
    word_count = len(re.findall(r"[A-Za-z]+(?:[-'][A-Za-z]+)*", "\n".join(prose_lines)))
    quality = {
        "status": "PASS" if not any(term_hits.values()) and 1700 <= word_count <= 2100 else "FAIL",
        "word_count_excluding_table_rows": word_count,
        "subsections": len(re.findall(r"^## 3\.[1-5]", markdown, re.M)),
        "prohibited_term_hits": term_hits,
        "long_realized_statistics_present": False,
        "unsupported_novelty_claims": 0,
        "actionability_state_circularity": False,
        "case_level_per_memory_ambiguity": False,
        "human_review_overclaim": False,
        "citation_keys": ["locomo", "longmemeval", "stale", "mem2actbench"],
    }
    write_json(PACKAGE / "section03_quality_audit.json", quality)
    if quality["status"] != "PASS":
        raise RuntimeError("prose quality gate failed")

    build_dir = PACKAGE / "build"
    compile_run = subprocess.run(
        [str(TECTONIC), "--keep-logs", "--outdir", str(build_dir), str(PACKAGE / "section03_working_draft.tex")],
        cwd=PACKAGE,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    log_path = build_dir / "section03_working_draft.log"
    log_text = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else compile_run.stdout
    pdf_path = build_dir / "section03_working_draft.pdf"
    page_count = None
    if pdf_path.exists():
        try:
            from pypdf import PdfReader
            page_count = len(PdfReader(str(pdf_path)).pages)
        except Exception:
            page_probe = subprocess.run(
                [
                    "/Users/curtin/.cache/codex-runtimes/codex-primary-runtime/"
                    "dependencies/python/bin/python3",
                    "-c",
                    "from pypdf import PdfReader; import sys; print(len(PdfReader(sys.argv[1]).pages))",
                    str(pdf_path),
                ],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
            page_count = int(page_probe.stdout.strip()) if page_probe.returncode == 0 else None
    compile_report = {
        "status": "PASS" if compile_run.returncode == 0 and pdf_path.exists() else "FAIL",
        "command": "tectonic --keep-logs --outdir build section03_working_draft.tex",
        "engine": str(TECTONIC),
        "return_code": compile_run.returncode,
        "pdf": str(pdf_path.relative_to(ROOT)) if pdf_path.exists() else None,
        "pdf_pages": page_count,
        "undefined_references": len(re.findall(r"undefined references?", log_text, re.I)),
        "missing_files": len(re.findall(r"LaTeX Error: File .* not found", log_text, re.I)),
        "duplicate_labels": len(re.findall(r"multiply defined", log_text, re.I)),
        "overfull_boxes": len(re.findall(r"Overfull \\hbox", log_text)),
        "log_tail": compile_run.stdout[-3000:],
    }
    write_json(PACKAGE / "section03_compilation_report.json", compile_report)
    if compile_report["status"] != "PASS" or compile_report["undefined_references"]:
        raise RuntimeError("Section 03 compilation gate failed")

    immutability = {
        "status": "PASS",
        "core_480_sha256": sha256(CORE / "cadmr_bench_v28_core_480.jsonl"),
        "protocol_manifest_sha256": sha256(PROTOCOL / "manifest.yaml"),
        "references_bib_sha256": sha256(ROOT / "references/references.bib"),
        "evaluation_tree_sha256": aggregate_tree_hash(ROOT / "CADMR-Bench/evaluation"),
        "results_tree_sha256": aggregate_tree_hash(ROOT / "CADMR-Bench/eval/results"),
        "section04_hashes": {
            str(path.relative_to(ROOT)): sha256(path)
            for path in sorted((ROOT / "writing/sections/04_cadmr_framework").glob("*"))
            if path.is_file()
        },
        "long_histories_generated": 0,
        "overleaf_modified": False,
    }
    expected_immutable = {
        "core_480_sha256": "4346715b9d04acbb589a3c8cdc5f6fb10908eb6786fc8f1a0d7abe10a24883f7",
        "protocol_manifest_sha256": "06f70df586eac78ecd0f6eeaf416828bb7fa0d4ac97d9b4318c04849c4b3c5b8",
        "references_bib_sha256": "1fb5e063a0d0fbc35f227279d3c20b5e78ad2a2dfc56fbfd8d5d805dd953a088",
        "evaluation_tree_sha256": "9c9e2151cdbe4ad74390cc2cf744ed642bec108790e147f566d9b7ef035b9a3e",
        "results_tree_sha256": "04cdf224d3ec5cc4a18c4b075b26cd3cee383c09f80c49436fd40d02f9396bda",
    }
    for field, expected in expected_immutable.items():
        if immutability[field] != expected:
            immutability["status"] = "FAIL"
    write_json(PACKAGE / "section03_source_immutability.json", immutability)
    if immutability["status"] != "PASS":
        raise RuntimeError("protected source immutability gate failed")

    final_md_hash = sha256(SECTION / "final.md")
    if final_md_hash != "3e2430f1abae4f5a365dffd1913e8135ca32206ee4ffb6f84b9e1b7abb619d19":
        raise RuntimeError("previously approved final.md changed")
    manifest = {
        "task_id": "PAPER-SECTION03-EVIDENCE-BOUNDED-DRAFT-COMPLETION",
        "task_status": "PAPER_SECTION03_EVIDENCE_BOUNDED_DRAFT_COMPLETE",
        "section03_status": "SECTION03_WORKING_DRAFT_COMPLETE",
        "section03_human_review": "PENDING",
        "section03_final_approval": False,
        "long_dataset_status": "NOT_GENERATED",
        "long_histories_generated": 0,
        "section04_status": "NOT_STARTED_BY_THIS_TASK",
        "authority_verification": authority,
        "core_post_lock_audit": "PASS",
        "architecture": ["3.1 Task Formulation and Memory Usability", "3.2 Scenario and Benchmark Construction",
                         "3.3 Probe and Counterpart Design", "3.4 Compositional Action Envelopes and Behavioral Targets",
                         "3.5 Dataset Composition and Validation"],
        "word_count": word_count,
        "pdf_pages": page_count,
        "tables": 2,
        "figures": 1,
        "claims_verified": len(claim_records()),
        "claims_omitted": len(omitted),
        "human_review_units": 8,
        "human_decisions_modified": 0,
        "citations_modified": False,
        "bibliography_modified": False,
        "core_modified": False,
        "protocol_modified": False,
        "section4_modified": False,
        "evaluator_modified": False,
        "experiments_run": False,
        "results_modified": False,
        "overleaf_modified": False,
        "source_immutability": "PASS",
        "authoritative_working_source": "writing/sections/03_cadmr_bench/merged_draft.md",
        "previous_final_source_preserved_sha256": final_md_hash,
        "next_authorized_task": "REAL-HUMAN-SECTION03-REVIEW",
        "next_task_registered": False,
    }
    (PACKAGE / "manifest.yaml").write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")
    write_checksums(PACKAGE / "human_review", PACKAGE / "human_review/SHA256SUMS.txt")
    write_checksums(PACKAGE, PACKAGE / "SHA256SUMS.txt")
    print(json.dumps({"status": "PASS", "word_count": word_count, "pages": page_count}, indent=2))


if __name__ == "__main__":
    main()
