#!/usr/bin/env python3
"""gdoc-render — render a markdown subset into a Google Doc, replacing its contents.

Companion to gdoc-fill.py, which it borrows auth from. Handles the shape a CV needs:
headings, role lines, bullets, paragraphs, a bold run at the start of a line, and a
page break before each cover letter.

Text goes in with one insertText, then styles are applied by paragraph position, so
no index arithmetic has to survive the edits. Page breaks are inserted last and in
reverse order, because inserting one shifts every index after it.

    gdoc-render.py <doc-url-or-id> <markdown-file>
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
import urllib.request
from pathlib import Path

HELPER = Path(__file__).resolve().parent / "gdoc-fill.py"
spec = importlib.util.spec_from_file_location("gdoc_fill", HELPER)
gf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gf)

INK = {"red": 0.0, "green": 0.0, "blue": 0.0}
RULE = {"red": 0.78, "green": 0.78, "blue": 0.80}
MUTED = {"red": 0.25, "green": 0.25, "blue": 0.27}
BOLD_LEAD = re.compile(r"^\*\*(.+?)\*\*(.*)$")


def parse(markdown: str) -> list[tuple[str, str, int, bool]]:
    lines: list[tuple[str, str, int, bool]] = []
    in_letters = False

    def add(text: str, kind: str, bold: int = 0) -> None:
        lines.append((text, kind, bold, False))

    for raw in markdown.splitlines():
        line = raw.rstrip()
        if line.strip() == "***":
            add("", "pagebreak")
            continue
        if line.strip() in ("---", ""):
            continue
        if line.startswith("# "):
            title = line[2:].strip()
            if title.lower().startswith("cover letter"):
                in_letters = True
                continue
            add(title, "title")
        elif line.startswith("## "):
            add(line[3:].strip(), "letterhead" if in_letters else "section")
        elif line.startswith("- "):
            body = line[2:].strip()
            match = BOLD_LEAD.match(body)
            if match:
                add(match.group(1) + match.group(2), "bullet", len(match.group(1)))
            else:
                add(body, "bullet")
        else:
            match = BOLD_LEAD.match(line)
            if match:
                lead, rest = match.group(1), match.group(2)
                kind = "role" if "\u00b7" in rest or "\u2014" in rest else "leadin"
                add(lead + rest, kind, len(lead))
            elif not lines:
                add(line, "body")
            else:
                prev = lines[-1][1]
                if prev == "title":
                    kind = "contact"
                elif prev == "role":
                    kind = "descriptor"
                else:
                    kind = "body"
                add(line.replace("**", ""), kind)
    return lines


def api(token: str, doc_id: str, requests: list[dict]) -> dict:
    if not requests:
        return {}
    url = f"{gf.DOCS_API}/{doc_id}:batchUpdate"
    request = urllib.request.Request(
        url, data=json.dumps({"requests": requests}).encode(), method="POST"
    )
    request.add_header("Authorization", f"Bearer {token}")
    request.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(request) as response:
            return json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as exc:
        sys.exit(f"gdoc-render: batchUpdate failed\n{exc.read().decode()[:800]}")


def paragraph_spans(token: str, doc_id: str) -> list[tuple[int, int]]:
    request = urllib.request.Request(f"{gf.DOCS_API}/{doc_id}")
    request.add_header("Authorization", f"Bearer {token}")
    document = json.loads(urllib.request.urlopen(request).read())
    return [
        (element["startIndex"], element["endIndex"])
        for element in document["body"]["content"]
        if "paragraph" in element
    ]


def document_end(token: str, doc_id: str) -> int:
    request = urllib.request.Request(f"{gf.DOCS_API}/{doc_id}")
    request.add_header("Authorization", f"Bearer {token}")
    document = json.loads(urllib.request.urlopen(request).read())
    return document["body"]["content"][-1]["endIndex"]


def styles_for(kind: str, span: dict, bold_len: int, start: int) -> list[dict]:
    if kind == "title":
        return [
            {"updateParagraphStyle": {"range": span, "paragraphStyle": {"namedStyleType": "TITLE"}, "fields": "namedStyleType"}},
            {"updateTextStyle": {"range": span, "textStyle": {"foregroundColor": {"color": {"rgbColor": INK}}, "bold": True}, "fields": "foregroundColor,bold"}},
        ]
    if kind == "contact":
        return [{"updateTextStyle": {"range": span, "textStyle": {"foregroundColor": {"color": {"rgbColor": MUTED}}, "fontSize": {"magnitude": 10, "unit": "PT"}}, "fields": "foregroundColor,fontSize"}}]
    if kind in ("section", "letterhead"):
        return [
            {"updateParagraphStyle": {"range": span, "paragraphStyle": {
                "namedStyleType": "HEADING_2",
                "shading": {"backgroundColor": {}},
                "borderLeft": {"color": {}, "width": {"magnitude": 0, "unit": "PT"}, "padding": {"magnitude": 0, "unit": "PT"}, "dashStyle": "SOLID"},
                "borderBottom": {"color": {"color": {"rgbColor": RULE}}, "width": {"magnitude": 1, "unit": "PT"}, "padding": {"magnitude": 1, "unit": "PT"}, "dashStyle": "SOLID"},
                "spaceAbove": {"magnitude": 14, "unit": "PT"},
                "spaceBelow": {"magnitude": 6, "unit": "PT"},
            }, "fields": "namedStyleType,shading,borderLeft,borderBottom,spaceAbove,spaceBelow"}},
            {"updateTextStyle": {"range": span, "textStyle": {"foregroundColor": {"color": {"rgbColor": INK}}, "bold": True}, "fields": "foregroundColor,bold"}},
        ]
    if kind == "role":
        return [
            {"updateParagraphStyle": {"range": span, "paragraphStyle": {"spaceAbove": {"magnitude": 8, "unit": "PT"}}, "fields": "spaceAbove"}},
            {"updateTextStyle": {"range": {"startIndex": start, "endIndex": start + bold_len}, "textStyle": {"bold": True}, "fields": "bold"}},
        ]
    if kind in ("leadin", "bullet") and bold_len:
        return [{"updateTextStyle": {"range": {"startIndex": start, "endIndex": start + bold_len}, "textStyle": {"bold": True}, "fields": "bold"}}]
    return []


def main() -> None:
    doc_id = gf.document_id(sys.argv[1])
    lines = parse(Path(sys.argv[2]).read_text())
    token = gf.access_token(None)

    end = document_end(token, doc_id)
    if end > 2:
        api(token, doc_id, [{"deleteContentRange": {"range": {"startIndex": 1, "endIndex": end - 1}}}])

    api(token, doc_id, [{"insertText": {"location": {"index": 1}, "text": "\n".join(text for text, _, _, _ in lines)}}])

    # inserting at index 1 inherits the previous render's list formatting, which
    # would bullet every paragraph; clear it before the real bullets go on
    filled = document_end(token, doc_id)
    if filled > 2:
        api(token, doc_id, [{"deleteParagraphBullets": {"range": {"startIndex": 1, "endIndex": filled - 1}}}])

    spans = paragraph_spans(token, doc_id)
    if len(spans) < len(lines):
        sys.exit(f"gdoc-render: expected {len(lines)} paragraphs, document has {len(spans)}")

    styles: list[dict] = []
    bullets: list[list] = []
    breaks: list[int] = []
    for index, ((start, stop), (_, kind, bold_len, break_before)) in enumerate(zip(spans, lines)):
        span = {"startIndex": start, "endIndex": stop}
        styles.extend(styles_for(kind, span, bold_len, start))
        if kind == "bullet":
            if bullets and bullets[-1][1] == start:
                bullets[-1][1] = stop
            else:
                bullets.append([start, stop])
        if kind == "letterhead":
            breaks.append(start)
        elif kind == "pagebreak":
            breaks.append(start)

    api(token, doc_id, styles)
    api(token, doc_id, [
        {"createParagraphBullets": {"range": {"startIndex": s, "endIndex": e}, "bulletPreset": "BULLET_DISC_CIRCLE_SQUARE"}}
        for s, e in bullets
    ])
    for start in sorted(breaks, reverse=True):
        api(token, doc_id, [{"insertPageBreak": {"location": {"index": start}}}])

    print(f"{len(lines)} paragraphs, {len(styles)} style ops, {len(bullets)} bullet runs, {len(breaks)} page breaks")
    print(f"https://docs.google.com/document/d/{doc_id}/edit")


if __name__ == "__main__":
    main()
