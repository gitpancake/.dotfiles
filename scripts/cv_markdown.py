from __future__ import annotations

import re

COVER_LETTERS = re.compile(r"^#{1,2} Cover letters\s*$", re.MULTILINE)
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


def without_cover_letters(markdown: str) -> str:
    return COVER_LETTERS.split(markdown)[0].rstrip().rstrip("-").rstrip() + "\n"
