#!/usr/bin/env python3
"""cv-publish — render a CV or cover-letter markdown file to PDF through LaTeX.

Cover letters after a "# Cover letters" heading are dropped, so the PDF is the
CV alone. The look lives in cv-template/preamble.tex.

    cv-publish.py <variant.md> <output.pdf> [--pages N]
    cv-publish.py --watch <variant.md> <output.pdf>
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from cv_latex import render_tex
from cv_markdown import without_cover_letters
from cv_watch import has_changed

POLL_SECONDS = 1.0


class RenderError(Exception):
    pass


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
            raise RenderError(f"tectonic failed\n{done.stderr.strip()}")
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(Path(workdir) / "cv.pdf", destination)


def page_count(pdf: Path) -> int:
    pdfinfo = require_binary("pdfinfo", "brew install poppler")
    report = subprocess.run([pdfinfo, str(pdf)], capture_output=True, text=True, check=True).stdout
    for line in report.splitlines():
        if line.startswith("Pages:"):
            return int(line.split()[1])
    raise RenderError(f"pdfinfo reported no page count for {pdf}")


def render(variant: Path, output: Path) -> int:
    compile_pdf(render_tex(without_cover_letters(variant.read_text())), output)
    return page_count(output)


def open_in_viewer(pdf: Path) -> None:
    opener = "open" if sys.platform == "darwin" else "xdg-open"
    try:
        subprocess.run([opener, str(pdf)])
    except OSError:
        print(f"cv-publish: {opener} not found, open {pdf} yourself", flush=True)


def watch(variant: Path, output: Path) -> None:
    last_seen = None
    opened = False
    while True:
        try:
            modified = variant.stat().st_mtime
        except OSError:
            time.sleep(POLL_SECONDS)
            continue
        if last_seen is None or has_changed(last_seen, modified):
            last_seen = modified
            started = time.monotonic()
            try:
                pages = render(variant, output)
            except (RenderError, OSError) as error:
                print(f"cv-publish: {error}", flush=True)
            else:
                seconds = time.monotonic() - started
                print(f"{time.strftime('%H:%M:%S')}  {pages} page(s)  {seconds:.1f}s", flush=True)
                if not opened:
                    open_in_viewer(output)
                    opened = True
        time.sleep(POLL_SECONDS)


def main() -> None:
    parser = argparse.ArgumentParser(prog="cv-publish", description=__doc__)
    parser.add_argument("variant", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--pages", type=int, help="exit 1 if the PDF has a different page count")
    parser.add_argument("--watch", action="store_true", help="re-render each time the markdown is saved")
    args = parser.parse_args()
    if not args.variant.exists():
        sys.exit(f"cv-publish: no such file: {args.variant}")

    if args.watch and args.pages is not None:
        parser.error("--pages cannot be used with --watch")
    if args.watch:
        try:
            watch(args.variant, args.output)
        except KeyboardInterrupt:
            sys.exit(0)

    try:
        pages = render(args.variant, args.output)
    except RenderError as error:
        sys.exit(f"cv-publish: {error}")
    print(f"{args.output} — {pages} page(s)")
    if args.pages is not None and pages != args.pages:
        sys.exit(1)


if __name__ == "__main__":
    main()
