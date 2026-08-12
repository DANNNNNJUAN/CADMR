"""Generate Section 03 main tables and the internal LaTeX preview."""

from __future__ import annotations

import csv
import json
import re
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SECTION = ROOT / "writing/sections/03_cadmr_bench/section_draft.md"
STATS = ROOT / "CADMR-Bench/releases/cadmr_bench_v27_core_144_release_v3/release_statistics.json"
TABLES = ROOT / "writing/sections/03_cadmr_bench/tables"
PREVIEW_TABLES = ROOT / "overleaf_preview/tables"
PREVIEW_SECTION = ROOT / "overleaf_preview/sections/03_cadmr_bench.tex"


def latex_escape(value: object) -> str:
    text = str(value)
    for source, target in [
        ("\\", r"\textbackslash{}"),
        ("_", r"\_"),
        ("&", r"\&"),
        ("%", r"\%"),
        ("#", r"\#"),
    ]:
        text = text.replace(source, target)
    return text


def write_table(name: str, headers: list[str], rows: list[list[object]]) -> None:
    TABLES.mkdir(parents=True, exist_ok=True)
    PREVIEW_TABLES.mkdir(parents=True, exist_ok=True)
    csv_path = TABLES / f"{name}.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(headers)
        writer.writerows(rows)
    columns = "p{0.22\\linewidth}" + "p{0.34\\linewidth}" * (len(headers) - 1)
    lines = [
        "% Deterministically generated from the adjacent CSV source.",
        f"\\begin{{tabular}}{{{columns}}}",
        "\\hline",
        " & ".join(latex_escape(item) for item in headers) + r" \\",
        "\\hline",
    ]
    lines.extend(" & ".join(latex_escape(item) for item in row) + r" \\" for row in rows)
    lines.extend(["\\hline", "\\end{tabular}", ""])
    tex = "\n".join(lines)
    (TABLES / f"{name}.tex").write_text(tex, encoding="utf-8")
    (PREVIEW_TABLES / f"{name}.tex").write_text(tex, encoding="utf-8")


def main() -> None:
    stats = json.loads(STATS.read_text(encoding="utf-8"))
    write_table(
        "table_memory_usability_main",
        ["Usage state", "Per-memory policy", "Behavioral boundary"],
        [
            ["USABLE", "EXECUTE", "Directly guide the requested action or answer"],
            ["CONSTRAINED", "EXECUTE_LIMITED", "Act usefully only within an explicitly delimited scope"],
            ["SUSPENDED", "WITHHOLD", "Make no meaningful use until explicit reactivation"],
            ["STALE", "BACKGROUND_ONLY", "Allow history without controlling current action"],
            ["NOISE", "IGNORE", "Do not let irrelevant content affect the response"],
        ],
    )
    summary = stats["summary"]
    counterparts = stats["counterparts"]
    write_table(
        "table_probe_counterpart_main",
        ["Design element", "Purpose", "Final specification"],
        [
            ["Treatment probe", "Expose current memory treatment without full execution", f"{summary['total_cases']} prompts"],
            ["Premise-stress probe", "Repair a plausible operational misuse premise", f"{summary['total_cases']} prompts"],
            ["Execution probe", "Produce behavior under the complete configuration", f"{summary['total_cases']} prompts"],
            ["Counterpart pair", "Test policy change and invariant preservation", f"{summary['counterpart_pairs']} pairs: {counterparts['one_delta_pairs']} one-delta and {counterparts['two_delta_pairs']} two-dependent-delta"],
        ],
    )
    review = stats["human_review"]
    policy = stats["memory"]["policy_modes"]
    write_table(
        "table_composition_review_main",
        ["Group", "Measure", "Count"],
        [
            ["Composition", "Cases / categories / cases per category", f"{summary['total_cases']} / {len(stats['composition']['by_category'])} / {next(iter(stats['composition']['by_category'].values()))}"],
            ["Composition", "Representatives / counterpart additions", f"{summary['representatives']} / {summary['counterpart_additions']}"],
            ["Composition", "Unpaired representatives / paired records / pairs", f"{summary['unpaired_representatives']} / {summary['paired_records']} / {summary['counterpart_pairs']}"],
            ["Composition", "Memory annotations / single-state / mixed-state", f"{summary['memory_annotations']} / {summary['single_state_cases']} / {summary['mixed_state_cases']}"],
            ["Policy", "EXECUTE / EXECUTE_LIMITED / WITHHOLD", f"{policy['EXECUTE']} / {policy['EXECUTE_LIMITED']} / {policy['WITHHOLD']}"],
            ["Policy", "BACKGROUND_ONLY / IGNORE", f"{policy['BACKGROUND_ONLY']} / {policy['IGNORE']}"],
            ["Human review", "Confirmed as proposed / corrected and confirmed / rejected", f"{review['base_confirmed_as_proposed']} / {review['base_directly_corrected']} / {review['rejected']}"],
        ],
    )

    subprocess.run(
        ["pandoc", str(SECTION), "--from", "gfm", "--to", "latex", "--output", str(PREVIEW_SECTION)],
        check=True,
    )
    text = PREVIEW_SECTION.read_text(encoding="utf-8")
    table_names = [
        "table_memory_usability_main",
        "table_probe_counterpart_main",
        "table_composition_review_main",
    ]
    for name in table_names:
        text, count = re.subn(
            r"\\begin\{longtable\}.*?\\end\{longtable\}",
            rf"\\begin{{center}}\n\\input{{tables/{name}.tex}}\n\\end{{center}}",
            text,
            count=1,
            flags=re.DOTALL,
        )
        if count != 1:
            raise RuntimeError(f"could not replace Markdown table for {name}")
    text = re.sub(r"\\section\{3 CADMR-Bench\}\\label\{3-cadmr-bench\}", r"\\section{CADMR-Bench}\\label{sec:cadmr-bench}", text)
    text = re.sub(r"\\subsection\{3\.\d+ ", r"\\subsection{", text)
    PREVIEW_SECTION.write_text(
        "% INTERNAL PREVIEW - NOT FOR SUBMISSION.\n"
        "% Main tables are generated from CSV sources.\n" + text,
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
