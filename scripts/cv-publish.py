#!/usr/bin/env python3
"""cv-publish — render a CV or cover-letter markdown file to PDF through LaTeX.

Cover letters after a "# Cover letters" heading are dropped, so the PDF is the
CV alone. The look lives in cv-template/preamble.tex.

    cv-publish.py <variant.md> <output.pdf> [--pages N]
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from cv_latex import render_tex
from cv_markdown import without_cover_letters


def require_binary(name: str, install: str) -> str:
    path = shutil.which(name)
    if not path:
        sys.exit(f"cv-publish: {name} not found. Install it: {install}")
    return path


def compile_pdf(tex: str, destination: Path) -> None:
    tectonic = require_binary("tectonic", "brew install tectonic")
    with tempfile.TemporaryDirectory() as workdir:
        source = Path(workdir) / "cv.tex"
        source.write_text(tex)
        done = subprocess.run(
            [tectonic, "--outdir", workdir, str(source)], capture_output=True, text=True
        )
        if done.returncode:
            sys.exit(f"cv-publish: tectonic failed\n{done.stderr.strip()}")
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(Path(workdir) / "cv.pdf", destination)


def page_count(pdf: Path) -> int:
    pdfinfo = require_binary("pdfinfo", "brew install poppler")
    report = subprocess.run([pdfinfo, str(pdf)], capture_output=True, text=True, check=True).stdout
    for line in report.splitlines():
        if line.startswith("Pages:"):
            return int(line.split()[1])
    sys.exit(f"cv-publish: pdfinfo reported no page count for {pdf}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="cv-publish", description=__doc__)
    parser.add_argument("variant", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--pages", type=int, help="exit 1 if the PDF has a different page count")
    args = parser.parse_args()
    if not args.variant.exists():
        sys.exit(f"cv-publish: no such file: {args.variant}")

    compile_pdf(render_tex(without_cover_letters(args.variant.read_text())), args.output)
    pages = page_count(args.output)
    print(f"{args.output} — {pages} page(s)")
    if args.pages is not None and pages != args.pages:
        sys.exit(1)


if __name__ == "__main__":
    main()
