"""Build the task-local, non-authoritative reviewer preview."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


PACKAGE = Path(__file__).resolve().parent
PREVIEW = PACKAGE / "preview"
CANDIDATES = PACKAGE / "candidates"


def manuscript_body(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    start = text.find("# ")
    if start < 0:
        raise RuntimeError(f"No manuscript heading in {path}")
    return text[start:]


def pandoc_fragment(source: Path, output: Path) -> None:
    process = subprocess.run(
        ["pandoc", "--from", "markdown", "--to", "latex"],
        input=manuscript_body(source),
        text=True,
        capture_output=True,
        check=True,
    )
    output.write_text(process.stdout, encoding="utf-8")


def main() -> None:
    sections = PREVIEW / "sections"
    sections.mkdir(parents=True, exist_ok=True)
    mapping = {
        "01_introduction.md": "01_introduction.tex",
        "02_related_work.md": "02_related_work.tex",
        "03_cadmr_bench.md": "03_cadmr_bench.tex",
        "04_cadmr_framework.md": "04_cadmr_framework.tex",
        "10_appendix.md": "10_appendix.tex",
    }
    for source_name, output_name in mapping.items():
        pandoc_fragment(CANDIDATES / source_name, sections / output_name)

    framework = sections / "04_cadmr_framework.tex"
    text = framework.read_text(encoding="utf-8")
    markers = (
        "Figure~\\ref{fig:cadmr-framework-overview}",
        "Figure\\textasciitilde{}\\ref{fig:cadmr-framework-overview}",
    )
    marker = next((value for value in markers if value in text), None)
    if marker is None:
        raise RuntimeError("Framework figure reference is missing from preview")
    text = text.replace(marker, "\\input{sections/figure_framework_overview.tex}\n\n" + marker, 1)
    framework.write_text(text, encoding="utf-8")

    shutil.copyfile(
        Path("overleaf_preview/references.bib"), PREVIEW / "references.bib"
    )
    main_tex = r"""% TASK-LOCAL REVIEW PREVIEW. NOT OVERLEAF-READY.
\documentclass[11pt]{article}
\usepackage[letterpaper,margin=0.78in]{geometry}
\usepackage[T1]{fontenc}
\usepackage[utf8]{inputenc}
\usepackage{lmodern,microtype}
\usepackage{amsmath,amssymb,booktabs,longtable,array,calc,graphicx}
\usepackage{xcolor,tikz}
\usetikzlibrary{arrows.meta,positioning}
\usepackage[round,authoryear]{natbib}
\usepackage[hidelinks]{hyperref}
\setlength{\parindent}{0pt}
\setlength{\parskip}{5pt plus 1pt minus 1pt}
\setlength{\emergencystretch}{3em}
\begin{document}
\begin{center}\fbox{\parbox{0.9\linewidth}{\centering
\textbf{Revision candidate.} Human review and rendered layout review are pending.}}
\end{center}
\input{sections/01_introduction.tex}
\clearpage\input{sections/02_related_work.tex}
\clearpage\input{sections/03_cadmr_bench.tex}
\clearpage\input{sections/04_cadmr_framework.tex}
\clearpage\input{sections/10_appendix.tex}
\bibliographystyle{plainnat}
\bibliography{references}
\end{document}
"""
    (PREVIEW / "review_preview.tex").write_text(main_tex, encoding="utf-8")

    required = [
        r"\usepackage{xcolor,tikz}",
        r"\usetikzlibrary{arrows.meta,positioning}",
        r"\input{sections/figure_framework_overview.tex}",
    ]
    combined = main_tex + framework.read_text(encoding="utf-8")
    missing = [value for value in required if value not in combined]
    if missing:
        raise RuntimeError(f"Static preview assembly failed: {missing}")


if __name__ == "__main__":
    main()
