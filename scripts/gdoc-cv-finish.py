#!/usr/bin/env python3
"""Typography pass over a CV rendered by gdoc-render.py.

Two things the renderer cannot do by itself. It inserts text at index 1, so the
body inherits whatever style the first paragraph carried - a template that once
used italics leaves the whole document italic. And a page break inserted at the
start of a shaded heading paints an empty band at the foot of the page before.

Paragraph positions come from parsing the same markdown the renderer used, so
the CV body, its section headings and the cover letters are identified exactly
rather than inferred from where the page breaks landed.

    gdoc-cv-finish.py <doc-url-or-id> <markdown-file>
"""

from __future__ import annotations

import importlib.util
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(name: str):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


gf = load("gdoc-fill")
gr = load("gdoc-render")

MARGIN = {"magnitude": 43.2, "unit": "PT"}
PT = lambda n: {"magnitude": n, "unit": "PT"}


def fetch(token: str, doc_id: str) -> dict:
    request = urllib.request.Request(f"{gf.DOCS_API}/{doc_id}")
    request.add_header("Authorization", f"Bearer {token}")
    return json.loads(urllib.request.urlopen(request).read())


def apply(token: str, doc_id: str, requests: list[dict]) -> None:
    request = urllib.request.Request(
        f"{gf.DOCS_API}/{doc_id}:batchUpdate",
        data=json.dumps({"requests": requests}).encode(),
        method="POST",
    )
    request.add_header("Authorization", f"Bearer {token}")
    request.add_header("Content-Type", "application/json")
    try:
        urllib.request.urlopen(request)
    except urllib.error.HTTPError as exc:
        sys.exit(f"gdoc-cv-finish: {exc.read().decode()[:800]}")


def paragraph_spans(document: dict) -> list[tuple[int, int]]:
    return [
        (element["startIndex"], element["endIndex"])
        for element in document["body"]["content"]
        if "paragraph" in element
    ]


def main() -> None:
    doc_id = gf.document_id(sys.argv[1])
    lines = gr.parse(Path(sys.argv[2]).read_text())
    token = gf.access_token(None)
    spans = paragraph_spans(fetch(token, doc_id))

    # insertPageBreak adds a paragraph of its own, so every break shifts the
    # paragraphs after it. Walk the markdown once to map line -> paragraph.
    at, seen = [], 0
    for _, kind, _, _ in lines:
        if kind in ("pagebreak", "letterhead"):
            seen += 1
        at.append(len(at) + seen)
    if len(spans) != at[-1] + 1:
        sys.exit(f"gdoc-cv-finish: expected {at[-1] + 1} paragraphs, document has {len(spans)}")

    letterheads = [i for i, (_, kind, _, _) in enumerate(lines) if kind == "letterhead"]
    cv_last = letterheads[0] - 1 if letterheads else len(lines) - 1
    cv_end = spans[at[cv_last]][1]

    title, contact, summary = spans[at[0]], spans[at[1]], spans[at[2]]
    body = {"startIndex": 1, "endIndex": spans[-1][1] - 1}

    requests = [
        {"updateDocumentStyle": {"documentStyle": {
            "marginTop": MARGIN, "marginBottom": MARGIN,
            "marginLeft": MARGIN, "marginRight": MARGIN},
            "fields": "marginTop,marginBottom,marginLeft,marginRight"}},
        {"updateTextStyle": {"range": body, "textStyle": {"italic": False}, "fields": "italic"}},
        {"updateParagraphStyle": {"range": {"startIndex": 1, "endIndex": cv_end},
            "paragraphStyle": {"lineSpacing": 105, "spaceBelow": PT(0)},
            "fields": "lineSpacing,spaceBelow"}},
        {"updateTextStyle": {"range": {"startIndex": summary[0], "endIndex": cv_end},
            "textStyle": {"fontSize": PT(10)}, "fields": "fontSize"}},
        {"updateTextStyle": {"range": {"startIndex": title[0], "endIndex": title[1]},
            "textStyle": {"fontSize": PT(22)}, "fields": "fontSize"}},
        {"updateParagraphStyle": {"range": {"startIndex": title[0], "endIndex": title[1]},
            "paragraphStyle": {"spaceAbove": PT(0), "spaceBelow": PT(0)},
            "fields": "spaceAbove,spaceBelow"}},
        {"updateTextStyle": {"range": {"startIndex": contact[0], "endIndex": contact[1]},
            "textStyle": {"fontSize": PT(9)}, "fields": "fontSize"}},
        {"updateParagraphStyle": {"range": {"startIndex": summary[0], "endIndex": summary[1]},
            "paragraphStyle": {"spaceAbove": PT(5)}, "fields": "spaceAbove"}},
    ]

    # prose paragraphs need air; the global spaceBelow of 0 above suits the
    # CV's bullets and turns a cover letter into a wall of text
    sections = [i for i, (_, kind, _, _) in enumerate(lines) if kind == "section"]
    last_lead_body = sections[0] - 1 if sections else None
    for index, (_, kind, _, _) in enumerate(lines):
        if kind == "body" and index != last_lead_body:
            start, end = spans[at[index]]
            requests.append({"updateParagraphStyle": {
                "range": {"startIndex": start, "endIndex": end},
                "paragraphStyle": {"spaceBelow": PT(8)}, "fields": "spaceBelow"}})

    for index, (text, kind, _, _) in enumerate(lines):
        if index > cv_last:
            break
        start, end = spans[at[index]]
        if kind == "section":
            requests += [
                {"updateTextStyle": {"range": {"startIndex": start, "endIndex": end},
                    "textStyle": {"fontSize": PT(11)}, "fields": "fontSize"}},
                {"updateParagraphStyle": {"range": {"startIndex": start, "endIndex": end},
                    "paragraphStyle": {"spaceAbove": PT(10), "spaceBelow": PT(3)},
                    "fields": "spaceAbove,spaceBelow"}},
            ]
        if kind == "descriptor":
            requests += [
                {"updateTextStyle": {"range": {"startIndex": start, "endIndex": end},
                    "textStyle": {"italic": True}, "fields": "italic"}},
                {"updateParagraphStyle": {"range": {"startIndex": start, "endIndex": end},
                    "paragraphStyle": {"spaceAbove": PT(0), "spaceBelow": PT(0)},
                    "fields": "spaceAbove,spaceBelow"}},
            ]
        if kind == "leadin":
            requests.append({"updateParagraphStyle": {
                "range": {"startIndex": start, "endIndex": end},
                "paragraphStyle": {"spaceAbove": PT(4)}, "fields": "spaceAbove"}})
        if text.startswith(("MSc ", "BSc ")):
            requests.append({"updateParagraphStyle": {
                "range": {"startIndex": start, "endIndex": end},
                "paragraphStyle": {"spaceAbove": PT(3)}, "fields": "spaceAbove"}})

    # the empty paragraph each letter's page break created inherits the
    # heading's band; clear it so no stripe lands at the foot of the page before
    for index in letterheads:
        start, end = spans[at[index] - 1]
        requests.append({"updateParagraphStyle": {
            "range": {"startIndex": start, "endIndex": end},
            "paragraphStyle": {"shading": {"backgroundColor": {}}, "borderLeft": {
                "color": {}, "width": PT(0), "padding": PT(0), "dashStyle": "SOLID"}},
            "fields": "shading,borderLeft"}})

    apply(token, doc_id, requests)
    print(f"{len(requests)} ops; CV ends at paragraph {cv_last}, index {cv_end}")


if __name__ == "__main__":
    main()
