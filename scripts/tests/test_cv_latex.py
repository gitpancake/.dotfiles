import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cv_latex import document_body, escape, render_tex
from cv_markdown import parse, without_cover_letters

SCRIPTS = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).resolve().parent / "fixtures"
HAS_TECTONIC = shutil.which("tectonic") and shutil.which("pdfinfo") and shutil.which("pdftotext")


def body(markdown):
    return document_body(parse(markdown))


class EscapeTests(unittest.TestCase):
    def test_every_special_character_is_neutralised(self):
        self.assertEqual(escape("a & b"), r"a \& b")
        self.assertEqual(escape("30%"), r"30\%")
        self.assertEqual(escape("$3M"), r"\$3M")
        self.assertEqual(escape("#1"), r"\#1")
        self.assertEqual(escape("a_b"), r"a\_b")
        self.assertEqual(escape("{x}"), r"\{x\}")
        self.assertEqual(escape("~"), r"\textasciitilde{}")
        self.assertEqual(escape("^"), r"\textasciicircum{}")
        self.assertEqual(escape("\\"), r"\textbackslash{}")

    def test_replacements_are_not_re_escaped(self):
        self.assertEqual(escape("\\{"), r"\textbackslash{}\{")


class LineKindTests(unittest.TestCase):
    def test_title_contact_section(self):
        out = body("# Jane Doe\n\njane@example.com · janedoe.dev\n\n## Experience\n")
        self.assertIn(r"\cvname{Jane Doe}", out)
        self.assertIn(r"\cvcontact{\href{mailto:jane@example.com}{jane@example.com} · \href{https://janedoe.dev}{janedoe.dev}}", out)
        self.assertIn(r"\cvsection{Experience}", out)

    def test_role_with_dates_splits_right(self):
        out = body("# N\n\n## E\n\n**Engineer** — Acme, Leeds · 2020 – 2023\n")
        self.assertIn(r"\cvrole{\textbf{Engineer} — Acme, Leeds}{2020 – 2023}", out)

    def test_role_without_year_is_one_left_line(self):
        out = body("# N\n\n## E\n\n**Earlier** — A · B · C\n")
        self.assertIn(r"\cvrole{\textbf{Earlier} — A · B · C}{}", out)

    def test_education_role_without_city(self):
        out = body("# N\n\n## E\n\n**MSc Computer Science** — University of Leeds · 2018 – 2019\n")
        self.assertIn(r"\cvrole{\textbf{MSc Computer Science} — University of Leeds}{2018 – 2019}", out)

    def test_descriptor_bullet_lead_pagebreak(self):
        out = body("# N\n\n## E\n\n**Eng** — A · 2020\nBuilt things\n- did $3M\n- **Bold:** rest\n**Skills:** go\n***\n")
        self.assertIn(r"\cvdescriptor{Built things}", out)
        self.assertIn(r"\cvbullet{did \$3M}", out)
        self.assertIn(r"\cvbullet{\textbf{Bold:} rest}", out)
        self.assertIn(r"\cvlead{Skills:}{ go}", out)
        self.assertIn(r"\cvpagebreak", out)

    def test_letter_paragraphs(self):
        out = body("# Jane\n\ncontact line\n\nDear X,\n\nSecond.\n")
        self.assertEqual(out.count(r"\cvparagraph"), 2)


class LinkTests(unittest.TestCase):
    def test_fixture_contact_line_links_email_and_website(self):
        tex = render_tex((FIXTURES / "sample-cv.md").read_text())
        self.assertIn(r"\href{mailto:jane@example.com}", tex)
        self.assertIn(r"\href{https://janeexample.dev}", tex)


class ContactLinkTests(unittest.TestCase):
    def test_dotted_tech_names_are_not_links(self):
        out = body("# N\n\nRemote · Node.js · example.com/~jane\n")
        self.assertNotIn("href{https://Node.js}", out)
        self.assertIn(r"\href{https://example.com/\string~jane}", out)


class LetterStrippingTests(unittest.TestCase):
    def test_a_bullet_mentioning_the_phrase_is_kept(self):
        self.assertIn("tail", without_cover_letters("- Wrote # Cover letters tooling\n- tail\n"))

    def test_cover_letters_are_dropped(self):
        text = (FIXTURES / "sample-cv.md").read_text()
        self.assertNotIn("Hiring Team", without_cover_letters(text))
        self.assertIn("Skills", without_cover_letters(text))


@unittest.skipUnless(HAS_TECTONIC, "tectonic, pdfinfo and pdftotext required")
class CompileTests(unittest.TestCase):
    def publish(self, fixture, *extra):
        out = Path(tempfile.mkdtemp()) / "out.pdf"
        done = subprocess.run(
            [sys.executable, str(SCRIPTS / "cv-publish.py"), str(FIXTURES / fixture), str(out), *extra],
            capture_output=True, text=True,
        )
        return done, out

    def text_of(self, pdf):
        return subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True).stdout

    def test_cv_compiles_to_one_page_with_text_in_order(self):
        done, out = self.publish("sample-cv.md", "--pages", "1")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("— 1 page(s)", done.stdout)
        text = self.text_of(out)
        self.assertNotIn("Hiring Team", text)
        for literal in ("$3M", "30%", "·", "–", "—", "~12"):
            self.assertIn(literal, text)
        positions = [text.index(word) for word in ("Jane Example", "Experience", "Staff Engineer", "Education", "Skills")]
        self.assertEqual(positions, sorted(positions))

    def line_of(self, text, needle):
        return next(line for line in text.splitlines() if needle in line)

    def test_roles_use_the_full_line_width(self):
        done, out = self.publish("sample-cv.md")
        self.assertEqual(done.returncode, 0, done.stderr)
        text = self.text_of(out)
        self.assertIn("Apr 2024", self.line_of(text, "Contractor"))
        self.assertIn("Leeds", self.line_of(text, "Distributed Computing"))
        self.assertIn("2018 – 2019", self.line_of(text, "Distributed Computing"))

    def test_gap_under_a_heading_is_the_same_for_every_first_line(self):
        done, out = self.publish("sample-cv.md")
        self.assertEqual(done.returncode, 0, done.stderr)
        html = subprocess.run(["pdftotext", "-bbox-layout", str(out), "-"], capture_output=True, text=True).stdout
        lines = [
            (float(m.group(2)), float(m.group(3)), " ".join(re.findall(r">([^<]+)</word>", m.group(4))))
            for m in re.finditer(r'<line xMin="([\d.]+)" yMin="([\d.]+)" xMax="[\d.]+" yMax="([\d.]+)">(.*?)</line>', html, re.S)
        ]
        gaps = {}
        for (_, heading_bottom, heading), (next_top, _, _) in zip(lines, lines[1:]):
            if heading in ("Experience", "Talks", "Languages"):
                gaps[heading] = next_top - heading_bottom
        self.assertEqual(set(gaps), {"Experience", "Talks", "Languages"})
        self.assertLess(max(gaps.values()) - min(gaps.values()), 0.5, gaps)

    def test_page_mismatch_exits_1_and_keeps_pdf(self):
        done, out = self.publish("sample-cv.md", "--pages", "2")
        self.assertEqual(done.returncode, 1)
        self.assertTrue(out.exists())

    def test_letter_renders(self):
        done, out = self.publish("sample-letter.md")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("Second paragraph", self.text_of(out))


if __name__ == "__main__":
    unittest.main()
