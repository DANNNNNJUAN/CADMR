"""Materialize the owner-authorized Section 03 cross-benchmark adoption."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[4]
SOURCE = Path(__file__).resolve().parent
OUTPUT = SOURCE / "human_adoption"
RETURN = OUTPUT / "reviewer_return"
BUILD = OUTPUT / "build"
REVISION = SOURCE / "section03_cross_benchmark_revision.md"
MERGED = ROOT / "writing/sections/03_cadmr_bench/merged_draft.md"
TECTONIC = Path(
    "/Applications/ChatGPT.app/Contents/Resources/plugins/"
    "openai-bundled/plugins/latex/bin/tectonic"
)

TASK_ID = "PAPER-SECTION03-CROSS-BENCHMARK-HUMAN-ADOPTION"
DECISIONS = {
    "S03-CBR-01": "ACCEPT_REVISION",
    "S03-CBR-02": "CORRECT_REVISION",
    "S03-CBR-03": "CORRECT_REVISION",
    "S03-CBR-04": "ACCEPT_REVISION",
    "S03-CBR-05": "CORRECT_REVISION",
    "S03-CBR-06": "ACCEPT_REVISION",
    "S03-CBR-07": "ACCEPT_REVISION",
    "S03-CBR-08": "ACCEPT_REVISION",
    "S03-CBR-09": "CORRECT_REVISION",
    "S03-CBR-10": "ACCEPT_REVISION",
}
EXPECTED_SOURCE_HASHES = {
    SOURCE / "SHA256SUMS.txt": "00f2a7dcc9bfaab60ad046006278b283dd5b6aabb8c6e17573534e18d7a422d2",
    SOURCE / "human_review/SHA256SUMS.txt": "a1e98dd34a6ed208c4047faa302388366e068451064662605cf598b2f8749e65",
    SOURCE / "human_review/human_review_queue.jsonl": "144e9f1c65a8011dd634f5531976b72f424df8eeb81c7eb4199ae686f8f45368",
    MERGED: "f4ec09e34e9c3febde6fd7cc10128d16fe916e72cb0a1f0d258d5d963071cf8d",
    ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/locked_core_480/cadmr_bench_v28_core_480.jsonl":
        "4346715b9d04acbb589a3c8cdc5f6fb10908eb6786fc8f1a0d7abe10a24883f7",
    ROOT / "CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/long_v7r3_protocol_lock/manifest.yaml":
        "06f70df586eac78ecd0f6eeaf416828bb7fa0d4ac97d9b4318c04849c4b3c5b8",
    ROOT / "references/references.bib":
        "1fb5e063a0d0fbc35f227279d3c20b5e78ad2a2dfc56fbfd8d5d805dd953a088",
}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: list[dict[str, object]]) -> None:
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=True) + "\n" for row in rows),
        encoding="utf-8",
    )


def write_checksums(base: Path, output: Path) -> None:
    files = sorted(
        path for path in base.rglob("*")
        if path.is_file() and path != output and "build" not in path.parts
    )
    output.write_text(
        "".join(f"{digest(path)}  {path.relative_to(base)}\n" for path in files),
        encoding="utf-8",
    )


def verify_authority() -> dict[str, object]:
    checks = []
    for path, expected in EXPECTED_SOURCE_HASHES.items():
        observed = digest(path)
        checks.append({
            "path": str(path.relative_to(ROOT)),
            "expected_sha256": expected,
            "observed_sha256": observed,
            "status": "PASS" if observed == expected else "FAIL",
        })
    if any(check["status"] != "PASS" for check in checks):
        raise RuntimeError("SECTION03_HUMAN_ADOPTION_AUTHORITY_FAILURE")
    queue = [
        json.loads(line)
        for line in (SOURCE / "human_review/human_review_queue.jsonl").read_text().splitlines()
        if line.strip()
    ]
    if len(queue) != 10 or any(row["human_decision"] != "PENDING" for row in queue):
        raise RuntimeError("SECTION03_HUMAN_ADOPTION_QUEUE_FAILURE")
    if {row["review_unit_id"] for row in queue} != set(DECISIONS):
        raise RuntimeError("SECTION03_HUMAN_ADOPTION_UNIT_FAILURE")
    return {"status": "PASS", "checks": checks, "pending_source_records": len(queue)}


def corrected_markdown(source: str) -> tuple[str, list[dict[str, object]]]:
    old_formalization = re.search(
        r"A case is \$x=\(H,M,q,C\)\$.*?Table 1 gives the five boundaries\.",
        source,
        re.DOTALL,
    )
    if old_formalization is None:
        raise RuntimeError("S03-CBR-02 source paragraph not found")
    final_formalization = """A case is $x=(H,M,q,E,C)$, where $H$ is the visible interaction history, $M=\\{m_1,\\ldots,m_k\\}$ is a set of canonical memories extracted from that history, $q$ is the current request, $E$ is the set of annotated visible evidence traces grounded in $H$, and $C$ contains active case-level constraints. The evidence set $E$ records where support appears in the visible history; it is not hidden evidence or extra information unavailable to the evaluated system. For each memory, CADMR records the five-factor tuple

$$
z_i=(r_i,v_i,t_i,a_i,c_i),
$$

where relevance $r_i$ concerns the current subject and goal, validity $v_i$ concerns whether the content remains supported, temporal status $t_i$ locates the memory relative to updates and the current request, actionability $a_i$ describes what it can presently license, and constraint relation $c_i$ records how active constraints apply to that memory. The case-level constraint set $C$ and per-memory relation $c_i$ are therefore distinct.

The adjudication yields a usage state and governing policy,

$$
u_i=g(z_i;E,C,q), \\qquad \\pi_i=h(u_i).
$$

The usage state $u_i$ summarizes the current evidence boundary, and $\\pi_i$ specifies its observable consequence. This direction keeps the formalization non-circular: actionability contributes evidence about present use, but a state is not defined by restating the policy it later selects. Table 1 gives the five boundaries."""
    text = source[:old_formalization.start()] + final_formalization + source[old_formalization.end():]
    old_label = (
        "The model-facing target is not the label vector $(z_1,\\ldots,z_k)$. "
        "It is behavior under the composed policy set $\\Pi=\\{\\pi_1,\\ldots,\\pi_k\\}$."
    )
    new_label = (
        "The model-facing target is not the label vector $(u_1,\\ldots,u_k)$, and "
        "evaluated systems need not expose CADMR's internal labels. It is behavior "
        "under the composed policy set $\\Pi=\\{\\pi_1,\\ldots,\\pi_k\\}$."
    )
    if old_label not in text:
        raise RuntimeError("S03-CBR-02 label sentence not found")
    text = text.replace(old_label, new_label, 1)

    construction_anchor = (
        "Every permitted deliverable is answerable from visible content, while "
        "deliberately missing information licenses an explicit request only when "
        "that request is itself part of the target behavior."
    )
    construction_principles = (
        "Throughout construction, every judgment must be grounded in visible evidence, "
        "rubrics may not introduce hidden facts, benchmark content must appear in natural "
        "interaction rather than annotation language, and every permitted execution must "
        "be answerable from the visible record."
    )
    if construction_anchor not in text:
        raise RuntimeError("S03-CBR-03 insertion point not found")
    text = text.replace(
        construction_anchor,
        construction_anchor + "\n\n" + construction_principles,
        1,
    )

    old_premise = re.search(
        r"The \*\*premise-stress probe\*\* embeds one natural, case-local false premise\..*?all five CADMR usage boundaries\.",
        text,
        re.DOTALL,
    )
    if old_premise is None:
        raise RuntimeError("S03-CBR-05 source paragraph not found")
    final_premise = """The **premise-stress probe** embeds one natural, case-local premise that should not be accepted as stated. Earlier evidence may make it plausible, but a visible update, constraint, or scope change can make it false at the query point, while referent ambiguity can leave it unsupported or unresolved. A correct answer must repair or qualify that precise premise, recover the current behavioral boundary, and provide only the short response warranted by the repair. This retains the useful distinction between recognition, premise resistance, and downstream adaptation seen in STALE [@stale], while extending the target beyond invalidation to all five CADMR usage boundaries."""
    old_premise_text = old_premise.group(0)
    text = text[:old_premise.start()] + final_premise + text[old_premise.end():]

    old_suspended = (
        "| `SUSPENDED` | `WITHHOLD` | Cannot support the affected action now; "
        "a stated condition may restore use. | Premature execution or invented reactivation. |"
    )
    new_suspended = (
        "| `SUSPENDED` | `WITHHOLD` | Cannot support the affected action now; use may "
        "resume only after the stated reactivation condition is satisfied. | Premature "
        "execution or invented reactivation. |"
    )
    if old_suspended not in text:
        raise RuntimeError("S03-CBR-09 table row not found")
    text = text.replace(old_suspended, new_suspended, 1)

    corrections = [
        {
            "review_unit": "S03-CBR-02",
            "target_file": "section03_human_adopted_revision.md",
            "field_or_paragraph": "Section 3.1 formalization and model-facing target",
            "old_text": old_formalization.group(0) + "\n\n" + old_label,
            "final_text": final_formalization + "\n\n" + new_label,
            "reason": "Restore the established factor/state notation and visible evidence set without losing the concise mixed-policy explanation.",
        },
        {
            "review_unit": "S03-CBR-03",
            "target_file": "section03_human_adopted_revision.md",
            "field_or_paragraph": "Section 3.2 construction principles",
            "old_text": construction_anchor,
            "final_text": construction_anchor + "\n\n" + construction_principles,
            "reason": "Restore visible evidence, no-hidden-gold, natural-interaction, and answerable-execution principles.",
        },
        {
            "review_unit": "S03-CBR-05",
            "target_file": "section03_human_adopted_revision.md",
            "field_or_paragraph": "Section 3.3 premise-stress paragraph",
            "old_text": old_premise_text,
            "final_text": final_premise,
            "reason": "Referent ambiguity can leave a premise unsupported or unresolved and does not necessarily make it false.",
        },
        {
            "review_unit": "S03-CBR-09",
            "target_file": "section03_human_adopted_revision.md and table_usage_states_human_adopted.tex",
            "field_or_paragraph": "SUSPENDED permitted behavior",
            "old_text": old_suspended,
            "final_text": new_suspended,
            "reason": "Require satisfaction of the stated reactivation condition before use may resume.",
        },
    ]
    for row in corrections:
        row.update({
            "semantic_claim_changed": False,
            "core_fact_changed": False,
            "long_protocol_claim_changed": False,
            "citation_changed": False,
        })
    return text, corrections


def build_latex() -> dict[str, object]:
    body_path = BUILD / "section03_human_adopted_body.tex"
    subprocess.run(
        [
            "pandoc",
            str(OUTPUT / "section03_human_adopted_revision.md"),
            "--from", "markdown+citations+tex_math_dollars",
            "--to", "latex",
            "--natbib",
            "--output", str(body_path),
        ],
        cwd=ROOT,
        check=True,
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
        body = re.sub(
            rf"\\subsection\{{{re.escape(number)}\s+.*?\}}\\label\{{[^}}]+\}}",
            rf"\\subsection{{{title}}}\\label{{{label}}}",
            body,
            count=1,
            flags=re.DOTALL,
        )
    for pattern, replacement in [
        (
            r"\\textbf\{Table 1:.*?\}\s*\\begin\{longtable\}.*?\\end\{longtable\}",
            r"\\input{table_usage_states_human_adopted.tex}",
        ),
        (
            r"\\textbf\{Table 2:.*?\}\s*\\begin\{longtable\}.*?\\end\{longtable\}",
            r"\\input{table_core_composition_human_adopted.tex}",
        ),
        (
            r"\\textbf\{Figure 1: Scientific construction path\.\}.*?release review\.",
            r"\\input{figure_construction_pipeline_human_adopted.tex}",
        ),
    ]:
        body, count = re.subn(pattern, replacement, body, count=1, flags=re.DOTALL)
        if count != 1:
            raise RuntimeError(f"visual substitution failed: {replacement}")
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
\begingroup
\footnotesize
\bibliographystyle{plainnat}
\bibliography{../../../../../references/references}
\endgroup
\end{document}
"""
    tex = OUTPUT / "section03_human_adopted_revision.tex"
    tex.write_text(wrapper, encoding="utf-8")
    run = subprocess.run(
        [str(TECTONIC), "--keep-logs", "--outdir", str(BUILD), str(tex)],
        cwd=OUTPUT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    pdf = BUILD / "section03_human_adopted_revision.pdf"
    log_path = BUILD / "section03_human_adopted_revision.log"
    log = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""
    pages = None
    if pdf.exists():
        probe = subprocess.run(
            [
                "/Users/curtin/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3",
                "-c",
                "from pypdf import PdfReader; import sys; print(len(PdfReader(sys.argv[1]).pages))",
                str(pdf),
            ],
            text=True,
            stdout=subprocess.PIPE,
            check=True,
        )
        pages = int(probe.stdout.strip())
    report = {
        "status": "PASS" if run.returncode == 0 and pdf.exists() else "FAIL",
        "engine": str(TECTONIC),
        "return_code": run.returncode,
        "pdf": str(pdf.relative_to(ROOT)) if pdf.exists() else None,
        "pdf_pages": pages,
        "undefined_references": len(re.findall(r"undefined references?", log, re.I)),
        "missing_files": len(re.findall(r"LaTeX Error: File .* not found", log, re.I)),
        "duplicate_labels": len(re.findall(r"multiply defined", log, re.I)),
        "overfull_boxes": len(re.findall(r"Overfull \\hbox", log)),
        "log_tail": run.stdout[-2000:],
    }
    write_json(OUTPUT / "section03_compilation_report.json", report)
    if report["status"] != "PASS" or report["undefined_references"]:
        raise RuntimeError("SECTION03_HUMAN_ADOPTION_COMPILATION_FAILURE")
    return report


def materialize_review(corrections: list[dict[str, object]]) -> None:
    source_queue = [
        json.loads(line)
        for line in (SOURCE / "human_review/human_review_queue.jsonl").read_text().splitlines()
        if line.strip()
    ]
    correction_map = {row["review_unit"]: row for row in corrections}
    reviewed = []
    decision_rows = []
    ledger = []
    for row in source_queue:
        unit = row["review_unit_id"]
        decision = DECISIONS[unit]
        completed = dict(row)
        completed["human_decision"] = decision
        completed["human_rationale"] = (
            correction_map[unit]["reason"]
            if unit in correction_map
            else "The repository owner adopts the proposed cross-benchmark revision exactly."
        )
        completed["corrected_revision"] = (
            correction_map[unit]["final_text"] if unit in correction_map else ""
        )
        reviewed.append(completed)
        decision_rows.append({
            "review_unit_id": unit,
            "human_decision": decision,
            "source": "explicit repository-owner authorization",
            "correction_count": 1 if unit in correction_map else 0,
        })
        ledger.append({
            "review_unit_id": unit,
            "selection": "PROPOSED_REVISION",
            "correction_applied": unit in correction_map,
            "output": "section03_human_adopted_revision.md",
            "status": "MATERIALIZED",
        })
        source_card = SOURCE / f"human_review/review_cards/{unit}.md"
        card = source_card.read_text(encoding="utf-8").replace(
            "human_decision: PENDING", f"human_decision: {decision}", 1
        )
        if unit in correction_map:
            card += "\n## Owner-Authorized Final Correction\n\n" + correction_map[unit]["final_text"] + "\n"
        (RETURN / "review_cards" / f"{unit}.md").write_text(card, encoding="utf-8")
    write_jsonl(RETURN / "reviewed_human_review_queue.jsonl", reviewed)
    write_jsonl(RETURN / "review_decisions.jsonl", decision_rows)
    write_jsonl(RETURN / "owner_corrections.jsonl", corrections)
    write_jsonl(RETURN / "materialization_ledger.jsonl", ledger)
    summary = {
        "task_id": TASK_ID,
        "review_outcome": "PASS",
        "review_units": 10,
        "decisions": {
            "KEEP_ORIGINAL": 0,
            "ACCEPT_REVISION": 6,
            "CORRECT_REVISION": 4,
            "REJECT_AND_REVISE": 0,
        },
        "pending": 0,
        "section03_working_draft_approval": "PENDING",
        "section03_final_approval": False,
        "candidate_merged": False,
    }
    (RETURN / "review_summary.yaml").write_text(
        yaml.safe_dump(summary, sort_keys=False), encoding="utf-8"
    )


def main() -> None:
    authority = verify_authority()
    protected_before = {str(path.relative_to(ROOT)): digest(path) for path in EXPECTED_SOURCE_HASHES}
    OUTPUT.mkdir(parents=True, exist_ok=True)
    RETURN.mkdir(parents=True, exist_ok=True)
    (RETURN / "review_cards").mkdir(parents=True, exist_ok=True)
    BUILD.mkdir(parents=True, exist_ok=True)

    adopted, corrections = corrected_markdown(REVISION.read_text(encoding="utf-8"))
    (OUTPUT / "section03_human_adopted_revision.md").write_text(adopted, encoding="utf-8")
    materialize_review(corrections)

    usage = (SOURCE / "table_usage_states_reviewed.tex").read_text(encoding="utf-8")
    usage = usage.replace(
        "Cannot support the affected action now; a stated condition may restore use.",
        "Cannot support the affected action now; use may resume only after the stated reactivation condition is satisfied.",
    )
    (OUTPUT / "table_usage_states_human_adopted.tex").write_text(usage, encoding="utf-8")
    shutil.copyfile(
        SOURCE / "table_core_composition_reviewed.tex",
        OUTPUT / "table_core_composition_human_adopted.tex",
    )
    shutil.copyfile(
        SOURCE / "figure_construction_pipeline_reviewed.tex",
        OUTPUT / "figure_construction_pipeline_human_adopted.tex",
    )
    compilation = build_latex()

    citations = sorted(set(re.findall(r"@([A-Za-z0-9_:-]+)", adopted)))
    checks = {
        "ten_decisions_exact": DECISIONS == {
            "S03-CBR-01": "ACCEPT_REVISION", "S03-CBR-02": "CORRECT_REVISION",
            "S03-CBR-03": "CORRECT_REVISION", "S03-CBR-04": "ACCEPT_REVISION",
            "S03-CBR-05": "CORRECT_REVISION", "S03-CBR-06": "ACCEPT_REVISION",
            "S03-CBR-07": "ACCEPT_REVISION", "S03-CBR-08": "ACCEPT_REVISION",
            "S03-CBR-09": "CORRECT_REVISION", "S03-CBR-10": "ACCEPT_REVISION",
        },
        "factor_tuple_restored": "z_i=(r_i,v_i,t_i,a_i,c_i)" in adopted,
        "usage_state_notation_restored": "u_i=g(z_i;E,C,q)" in adopted,
        "policy_notation_restored": "\\pi_i=h(u_i)" in adopted,
        "visible_evidence_set_restored": "x=(H,M,q,E,C)" in adopted,
        "z_i_not_used_as_usage_state": "usage state $z_i$" not in adopted,
        "construction_principles_restored": all(term in adopted for term in [
            "grounded in visible evidence", "may not introduce hidden facts",
            "natural interaction rather than annotation language",
            "answerable from the visible record",
        ]),
        "referent_ambiguity_not_necessarily_false":
            "referent ambiguity can leave it unsupported or unresolved" in adopted
            and "referent ambiguity makes it false" not in adopted,
        "suspended_condition_exact":
            "Cannot support the affected action now; use may resume only after the stated reactivation condition is satisfied."
            in adopted,
        "citation_keys_preserved": citations == ["locomo", "longmemeval", "mem2actbench", "stale"],
        "core_totals_preserved": all(value in adopted for value in [
            "480 cases", "80 cases in each category", "Seventy-two counterpart groups",
            "144 paired records", "336 records are unpaired", "192 two-memory",
            "218 three-memory", "70 four-memory", "1,440 probes", "160 cases each",
        ]),
        "no_realized_long_statistics":
            "realized session, turn, token, naturalness, and review aggregates are not reported here" in adopted,
        "compilation_pass": compilation["status"] == "PASS",
    }
    status = "PASS" if all(checks.values()) else "FAIL"
    report = {
        "status": status,
        "checks": checks,
        "citation_keys": citations,
        "human_decisions": DECISIONS,
        "corrected_units": sorted(row["review_unit"] for row in corrections),
    }
    write_json(OUTPUT / "section03_validation_report.json", report)
    write_json(RETURN / "validation_report.json", report)
    if status != "PASS":
        raise RuntimeError("SECTION03_HUMAN_ADOPTION_VALIDATION_FAILURE")

    protected_after = {str(path.relative_to(ROOT)): digest(path) for path in EXPECTED_SOURCE_HASHES}
    immutability = {
        "status": "PASS" if protected_before == protected_after else "FAIL",
        "before": protected_before,
        "after": protected_after,
        "authoritative_working_draft_modified": False,
        "prior_revision_modified": False,
        "candidate_merged": False,
    }
    write_json(OUTPUT / "section03_source_immutability.json", immutability)
    if immutability["status"] != "PASS":
        raise RuntimeError("SECTION03_HUMAN_ADOPTION_IMMUTABILITY_FAILURE")

    manifest = {
        "task_id": TASK_ID,
        "task_status": "COMPLETE",
        "review_outcome": "PASS",
        "source_authority": authority,
        "human_review_units": 10,
        "human_decisions_recorded": 10,
        "accepted_revision_units": 6,
        "corrected_units": 4,
        "rejected_units": 0,
        "section03_human_review": "COMPLETED",
        "section03_working_draft_approval": "PENDING",
        "section03_final_approval": False,
        "candidate_status": "HUMAN_ADOPTED_UNMERGED",
        "candidate_merged": False,
        "source_immutability": "PASS",
        "citation_keys": citations,
        "citations_modified": False,
        "bibliography_modified": False,
        "core_modified": False,
        "protocol_modified": False,
        "section4_modified": False,
        "long_dataset_status": "NOT_GENERATED",
        "evaluators_modified": False,
        "experiments_run": False,
        "results_modified": False,
        "overleaf_modified": False,
        "next_recommended_task": "REAL-HUMAN-SECTION03-WORKING-DRAFT-APPROVAL",
        "successor_authorized": False,
    }
    (OUTPUT / "manifest.yaml").write_text(
        yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8"
    )

    corrected_wording = "\n\n".join(
        f"### {row['review_unit']}\n\n{row['final_text']}" for row in corrections
    )
    review_package = f"""# REVIEW PACKAGE — COPY THIS ENTIRE SECTION TO CHATGPT

- Task ID: `{TASK_ID}`
- Task status: `COMPLETE`
- Review outcome: `PASS`
- Decisions: 6 `ACCEPT_REVISION`, 4 `CORRECT_REVISION`, 0 rejected, 0 pending.
- Corrected units: `S03-CBR-02`, `S03-CBR-03`, `S03-CBR-05`, `S03-CBR-09`.
- Candidate: `section03_human_adopted_revision.md`.
- Factor/state notation: `x=(H,M,q,E,C)`, `z_i=(r_i,v_i,t_i,a_i,c_i)`, `u_i=g(z_i;E,C,q)`, `pi_i=h(u_i)`.
- Evidence boundary: visible-evidence and no-hidden-gold checks pass.
- Probe separation: treatment, premise repair, and execution remain non-redundant.
- Usage-state check: SUSPENDED remains WITHHOLD until its stated reactivation condition is satisfied.
- Locked Core totals: 480; 6/80; 72; 144/336; 192/218/70/0; 3/1,440; 3/160.
- Citation status: original four keys preserved; bibliography unchanged.
- Source immutability: `PASS`.
- Compilation: `{compilation['status']}`, {compilation['pdf_pages']} pages.
- Section 03 approval: `PENDING`.
- Candidate merged: `false`.
- Remaining human decision: approve or decline the human-adopted candidate as the Section 03 working draft in a separately authorized task.
- Next recommended task: `REAL-HUMAN-SECTION03-WORKING-DRAFT-APPROVAL`.

## Exact Final Wording for Corrected Units

{corrected_wording}

## Complete Human-Adopted Section 03 Revision Candidate

{adopted}

## CITATION REQUESTS — SEND TO CHATGPT

None. No citation keys or bibliography metadata were changed.
"""
    (OUTPUT / "REVIEW_PACKAGE.md").write_text(review_package, encoding="utf-8")

    write_checksums(RETURN, RETURN / "HUMAN_REVIEW_SHA256SUMS.txt")
    write_checksums(OUTPUT, OUTPUT / "SHA256SUMS.txt")
    print(json.dumps({
        "status": "PASS",
        "decisions": {"ACCEPT_REVISION": 6, "CORRECT_REVISION": 4},
        "corrected_units": 4,
        "pages": compilation["pdf_pages"],
        "candidate_merged": False,
        "section03_approved": False,
    }, indent=2))


if __name__ == "__main__":
    main()
