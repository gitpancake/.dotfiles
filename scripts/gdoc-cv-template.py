import importlib.util
import json
import sys
import urllib.request
from pathlib import Path

spec = importlib.util.spec_from_file_location("gf", Path(__file__).resolve().with_name("gdoc-fill.py"))
gf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gf)

DOC = sys.argv[1]
ACCENT = {"red": 0.184, "green": 0.329, "blue": 0.588}
SHADE = {"red": 0.922, "green": 0.945, "blue": 0.976}
MUTED = {"red": 0.25, "green": 0.25, "blue": 0.27}

LINES = [
    ("{{full_name}}", "name"),
    ("{{location}} | {{email}} | {{phone}} | {{website}}", "contact"),
    ("Profile", "section"),
    ("{{profile}}", "body"),
    ("Experience", "section"),
    ("{{job1_title}}", "role"),
    ("{{job1_company}} | {{job1_location}} · {{job1_dates}}", "company"),
    ("{{job1_bullet1}}", "bullet"),
    ("{{job1_bullet2}}", "bullet"),
    ("{{job2_title}}", "role"),
    ("{{job2_company}} | {{job2_location}} · {{job2_dates}}", "company"),
    ("{{job2_bullet1}}", "bullet"),
    ("{{job2_bullet2}}", "bullet"),
    ("{{job3_title}}", "role"),
    ("{{job3_company}} | {{job3_location}} · {{job3_dates}}", "company"),
    ("{{job3_bullet1}}", "bullet"),
    ("{{job3_bullet2}}", "bullet"),
    ("{{job3_bullet3}}", "bullet"),
    ("{{job4_title}}", "role"),
    ("{{job4_company}} | {{job4_location}} · {{job4_dates}}", "company"),
    ("{{job4_bullet1}}", "bullet"),
    ("{{job4_bullet2}}", "bullet"),
    ("Education", "section"),
    ("{{education_degree}}", "role"),
    ("{{education_institution}} | {{education_location}} · {{education_dates}}", "company"),
    ("Interests", "section"),
    ("{{interests}}", "bullet"),
    ("Fun fact: {{fun_fact}}", "bullet_lead"),
    ("Cover Letter", "section"),
    ("Hey {{company}} team, thanks for your interest in my application! I can offer two ways for you to better understand what I'm about:", "body"),
    ("Want to know the story that brings me to you today? Read on!", "number"),
    ("Want to know more about where my curiosity leads without the narrative? Check out my website: {{website}}", "number"),
    ("{{cover_intro}}", "body"),
    ("{{cover_motivation}}", "body"),
    ("{{cover_qualities_lead}}", "body"),
    ("{{quality_1}}", "bullet"),
    ("{{quality_2}}", "bullet"),
    ("{{quality_3}}", "bullet"),
    ("{{cover_company_fit}}", "body"),
    ("{{cover_collaboration}}", "body"),
    ("{{cover_closing}}", "body"),
    ("{{cover_ps}}", "ps"),
]


def api(token, url, body, method="POST"):
    request = urllib.request.Request(url, data=json.dumps(body).encode(), method=method)
    request.add_header("Authorization", f"Bearer {token}")
    request.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(request) as response:
        return json.loads(response.read() or b"{}")


def paragraph_ranges(token):
    request = urllib.request.Request(f"{gf.DOCS_API}/{DOC}")
    request.add_header("Authorization", f"Bearer {token}")
    document = json.loads(urllib.request.urlopen(request).read())
    found = []
    for element in document["body"]["content"]:
        paragraph = element.get("paragraph")
        if not paragraph:
            continue
        text = "".join(
            run["textRun"]["content"]
            for run in paragraph.get("elements", [])
            if "textRun" in run
        )
        found.append((element["startIndex"], element["endIndex"], text.rstrip("\n")))
    return found


def style_requests(ranges):
    requests = []
    bullet_runs = []
    for (start, end, _), (_, kind) in zip(ranges, LINES):
        span = {"startIndex": start, "endIndex": end}
        if kind == "name":
            requests.append({"updateParagraphStyle": {"range": span, "paragraphStyle": {"namedStyleType": "TITLE", "spaceBelow": {"magnitude": 2, "unit": "PT"}}, "fields": "namedStyleType,spaceBelow"}})
            requests.append({"updateTextStyle": {"range": span, "textStyle": {"foregroundColor": {"color": {"rgbColor": ACCENT}}, "bold": True}, "fields": "foregroundColor,bold"}})
        elif kind == "contact":
            requests.append({"updateTextStyle": {"range": span, "textStyle": {"foregroundColor": {"color": {"rgbColor": MUTED}}, "fontSize": {"magnitude": 10, "unit": "PT"}}, "fields": "foregroundColor,fontSize"}})
        elif kind == "section":
            requests.append({"updateParagraphStyle": {"range": span, "paragraphStyle": {
                "namedStyleType": "HEADING_2",
                "shading": {"backgroundColor": {"color": {"rgbColor": SHADE}}},
                "borderLeft": {"color": {"color": {"rgbColor": ACCENT}}, "width": {"magnitude": 3, "unit": "PT"}, "padding": {"magnitude": 6, "unit": "PT"}, "dashStyle": "SOLID"},
                "spaceAbove": {"magnitude": 14, "unit": "PT"},
                "spaceBelow": {"magnitude": 6, "unit": "PT"},
            }, "fields": "namedStyleType,shading,borderLeft,spaceAbove,spaceBelow"}})
            requests.append({"updateTextStyle": {"range": span, "textStyle": {"foregroundColor": {"color": {"rgbColor": ACCENT}}, "bold": True}, "fields": "foregroundColor,bold"}})
        elif kind == "role":
            requests.append({"updateParagraphStyle": {"range": span, "paragraphStyle": {"namedStyleType": "NORMAL_TEXT", "spaceAbove": {"magnitude": 8, "unit": "PT"}}, "fields": "namedStyleType,spaceAbove"}})
            requests.append({"updateTextStyle": {"range": span, "textStyle": {"bold": True}, "fields": "bold"}})
        elif kind == "company":
            requests.append({"updateTextStyle": {"range": span, "textStyle": {"italic": True, "foregroundColor": {"color": {"rgbColor": MUTED}}}, "fields": "italic,foregroundColor"}})
        elif kind == "ps":
            requests.append({"updateTextStyle": {"range": span, "textStyle": {"italic": True}, "fields": "italic"}})
        elif kind == "bullet_lead":
            requests.append({"updateTextStyle": {"range": {"startIndex": start, "endIndex": start + len("Fun fact:")}, "textStyle": {"bold": True}, "fields": "bold"}})

        if kind in ("bullet", "bullet_lead", "number"):
            bullet_runs.append((start, end, kind))
    return requests, bullet_runs


def bullet_requests(bullet_runs):
    grouped = []
    for start, end, kind in bullet_runs:
        preset = "NUMBERED_DECIMAL_ALPHA_ROMAN" if kind == "number" else "BULLET_DISC_CIRCLE_SQUARE"
        if grouped and grouped[-1][2] == preset and grouped[-1][1] == start:
            grouped[-1][1] = end
        else:
            grouped.append([start, end, preset])
    return [
        {"createParagraphBullets": {"range": {"startIndex": s, "endIndex": e}, "bulletPreset": p}}
        for s, e, p in grouped
    ]


token = gf.access_token(None)
text = "\n".join(line for line, _ in LINES)
api(token, f"{gf.DOCS_API}/{DOC}:batchUpdate", {"requests": [{"insertText": {"location": {"index": 1}, "text": text}}]})

ranges = paragraph_ranges(token)
if len(ranges) < len(LINES):
    sys.exit(f"expected {len(LINES)} paragraphs, document has {len(ranges)}")

styles, bullet_runs = style_requests(ranges)
api(token, f"{gf.DOCS_API}/{DOC}:batchUpdate", {"requests": styles})
api(token, f"{gf.DOCS_API}/{DOC}:batchUpdate", {"requests": bullet_requests(bullet_runs)})
print(f"wrote {len(LINES)} paragraphs, {len(styles)} style ops, {len(bullet_requests(bullet_runs))} list ops")
