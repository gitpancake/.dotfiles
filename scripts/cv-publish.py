#!/usr/bin/env python3
"""cv-publish — render a tailored CV variant and export it as a PDF.

One Google Doc backs every variant, because a service account has no Drive
storage and so cannot create files. A variant is therefore rendered into that
doc, exported, and the master rendered back, leaving the doc canonical.

Cover letters are dropped before rendering, so the export is the CV alone and
the page count is whatever the CV actually occupies - no PDF splitting.

    cv-publish.py <variant.md> <output.pdf> [--keep-letters]
"""

from __future__ import annotations

import importlib.util
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent


def required_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        sys.exit(f"cv-publish: {name} is not set. Export it in ~/.zshenv.local.")
    return value


DOC_ID = required_env("CV_DOC_ID")
MASTER = Path(required_env("CV_MASTER"))


def load(name: str):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


gf = load("gdoc-fill")


def render(markdown: Path) -> None:
    for script in ("gdoc-render.py", "gdoc-cv-finish.py"):
        done = subprocess.run(
            [sys.executable, str(HERE / script), DOC_ID, str(markdown)],
            capture_output=True, text=True,
        )
        if done.returncode:
            sys.exit(f"cv-publish: {script} failed on {markdown}\n{done.stderr.strip()}")


def export(destination: Path) -> int:
    token = gf.access_token(None)
    url = f"https://www.googleapis.com/drive/v3/files/{DOC_ID}/export?mimeType=application/pdf"
    request = urllib.request.Request(url)
    request.add_header("Authorization", f"Bearer {token}")
    data = urllib.request.urlopen(request).read()
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(data)
    return len(re.findall(rb"/Type\s*/Page[^s]", data))


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 2:
        sys.exit(__doc__)
    variant, destination = Path(args[0]), Path(args[1])
    if not variant.exists():
        sys.exit(f"cv-publish: no such file: {variant}")

    text = variant.read_text()
    if "--keep-letters" not in sys.argv:
        text = text.split("# Cover letters")[0].rstrip().rstrip("-").rstrip() + "\n"

    handle, temporary = tempfile.mkstemp(suffix=".md")
    try:
        with os.fdopen(handle, "w") as scratch:
            scratch.write(text)
        render(Path(temporary))
        pages = export(destination)
    finally:
        os.unlink(temporary)

    print(f"{destination} — {pages} page(s)")
    if MASTER.exists():
        render(MASTER)
        print(f"doc restored to {MASTER}")
    else:
        print(f"cv-publish: master not found at {MASTER}; doc still holds the variant", file=sys.stderr)


if __name__ == "__main__":
    main()
