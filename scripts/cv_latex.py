from __future__ import annotations

import re
from pathlib import Path

from cv_markdown import parse

REPLACEMENTS = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}


def escape(text: str) -> str:
    return "".join(REPLACEMENTS.get(char, char) for char in text)

LINK = re.compile(
    r"(?P<email>[\w.+-]+@[\w-]+(?:\.[\w-]+)+)"
    r"|(?P<url>(?:https?://)?(?:www\.)?(?:[\w-]+\.)+(?:com|dev|io|ai|co|uk|net|org|app|me|xyz|page|ca)\b(?:/[^\s·|,]*)?)",
    re.IGNORECASE,
)
YEAR = re.compile(r"\b\d{4}\b")


def linkify(text: str) -> str:
    pieces: list[str] = []
    cursor = 0
    for match in LINK.finditer(text):
        pieces.append(escape(text[cursor:match.start()]))
        target = match.group()
        if match.group("email"):
            address = f"mailto:{target}"
        elif target.lower().startswith("http"):
            address = target
        else:
            address = f"https://{target}"
        pieces.append(rf"\href{{{escape_url(address)}}}{{{escape(target)}}}")
        cursor = match.end()
    pieces.append(escape(text[cursor:]))
    return "".join(pieces)


def escape_url(address: str) -> str:
    return address.replace("%", r"\%").replace("#", r"\#").replace("_", r"\_").replace("&", r"\&").replace("~", r"\string~")


def role_cells(text: str, bold: int) -> tuple[str, str]:
    left, separator, right = text.partition("·")
    if not separator or not YEAR.search(right):
        left, right = text, ""
    left, right = left.strip(), right.strip()
    lead = text[:bold]
    if lead and left.startswith(lead):
        return rf"\textbf{{{escape(lead)}}}{escape(left[len(lead):])}", escape(right)
    return escape(left), escape(right)


def bold_lead(text: str, bold: int) -> str:
    if not bold:
        return escape(text)
    return rf"\textbf{{{escape(text[:bold])}}}{escape(text[bold:])}"


def emit(line: tuple[str, str, int, bool]) -> str | None:
    text, kind, bold, _ = line
    if kind == "title":
        return rf"\cvname{{{escape(text)}}}"
    if kind == "contact":
        return rf"\cvcontact{{{linkify(text)}}}"
    if kind == "section":
        return rf"\cvsection{{{escape(text)}}}"
    if kind == "role":
        left, right = role_cells(text, bold)
        return rf"\cvrole{{{left}}}{{{right}}}"
    if kind == "descriptor":
        return rf"\cvdescriptor{{{escape(text)}}}"
    if kind == "bullet":
        return rf"\cvbullet{{{bold_lead(text, bold)}}}"
    if kind == "leadin":
        return rf"\cvlead{{{escape(text[:bold])}}}{{{escape(text[bold:])}}}"
    if kind == "pagebreak":
        return r"\cvpagebreak"
    if kind == "body":
        return rf"\cvparagraph{{{escape(text)}}}"
    return None


def document_body(lines: list[tuple[str, str, int, bool]]) -> str:
    return "\n".join(chunk for chunk in map(emit, lines) if chunk) + "\n"


PREAMBLE = Path(__file__).resolve().parent / "cv-template" / "preamble.tex"


def render_tex(markdown: str) -> str:
    return PREAMBLE.read_text() + "\n" + document_body(parse(markdown)) + "\\end{document}\n"
