"""Regression checks for short or repeated verse silently disappearing from print."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import pymupdf


GATE = Path(__file__).parent / "gates" / "verse-integrity.py"


class VerseIntegrityTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.pdf = self.root / "book.pdf"

    def proof(self, *pages):
        with pymupdf.open() as doc:
            for rows in pages:
                page = doc.new_page(width=360, height=500)
                for x, y, text in rows:
                    page.insert_text((x, y), text)
            doc.save(self.pdf)

    def source(self, name, text):
        path = self.root / name
        path.write_text(text, encoding="utf-8")
        return path

    def check(self, *args):
        return subprocess.run([sys.executable, GATE, self.pdf, *args],
                              capture_output=True, text=True)

    def test_gutenberg_lines_with_inline_type_and_anchors(self):
        src = self.source("original.html", """
            <p>Title page</p><div class="poem">Go <i>west</i>!<br>
            Then <span class="pagenum"><a>[9]</a></span>rest<a class="fnanchor">[A]</a>.
            </div><p>Publisher's address</p>""")
        self.proof([(40, 40, "Go west!"), (40, 60, "Then rest.")])
        result = self.check(src)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("2/2", result.stdout)

    def test_one_printed_refrain_cannot_count_twice_or_as_a_part_of_prose(self):
        src = self.source("master.md", ":::verse\nStay!\nStay!\n:::\n")
        self.proof([(40, 40, "Stay!"), (40, 60, "We should stay.")])
        result = self.check("--if-marked", src)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("verse line 2: Stay!", result.stdout)

    def test_a_running_head_cannot_replace_a_dropped_refrain(self):
        src = self.source("poem.txt", "Start here.\nExcelsior!\nPress on.\nExcelsior!\n")
        first = [(40, 40, "Start here."), (40, 60, "Excelsior!"), (40, 80, "Press on.")]
        self.proof(first, [(40, 20, "EXCELSIOR"), (40, 60, "A different poem.")])
        result = self.check(src)
        self.assertEqual(result.returncode, 1, (result.stdout, result.stderr))
        self.assertIn("3/4", result.stdout)
        self.pdf.unlink()
        self.proof(first, [(40, 20, "EXCELSIOR"), (40, 60, "Excelsior!")])
        self.assertEqual(self.check(src).returncode, 0)

    def test_an_isolated_index_entry_cannot_replace_a_distant_repeat(self):
        src = self.source("poem.txt", "Again.\nVerse two.\nAgain.\n")
        self.proof([(40, 40, "Again."), (40, 60, "Verse two.")], [], [],
                   [(40, 50, "Index of First Lines"), (40, 80, "Again.")])
        self.assertEqual(self.check(src).returncode, 1)

    def test_mixed_markdown_forms_in_order_outside_code_examples(self):
        src = self.source("house.md", "@VERSE: One | Two\n\n::: verse\nThree\n:::\n"
                          '<div class="poem">Four<br>Five</div>\n'
                          "~~~text\n@VERSE: Example\n:::verse\nExample two\n:::\n~~~\n")
        self.proof([(40, 40 + 20 * i, txt) for i, txt in enumerate(("One", "Two", "Three", "Four", "Five"))])
        result = self.check("--if-marked", src)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("5/5", result.stdout)

    def test_multiple_sources_follow_the_printed_order(self):
        first = self.source("one.txt", "Go west.\n")
        second = self.source("two.txt", "Go east.\n")
        self.proof([(40, 40, "Go west."), (40, 60, "Go east.")])
        self.assertEqual(self.check(first, second).returncode, 0)
        self.assertEqual(self.check(second, first).returncode, 1)

    def test_turned_line_and_marginal_number(self):
        src = self.source("proof.html", '<div class="verse"><span class="l">One by one, '
                          'then two.</span><span class="l">Count 10.</span></div>')
        self.proof([(40, 40, "One by one,"), (290, 40, "5"), (50, 60, "then two."),
                    (40, 80, "Count"), (290, 80, "10")])
        result = self.check(src)
        self.assertEqual(result.returncode, 0, (result.stdout, result.stderr))

    def test_turnover_cannot_join_different_pages(self):
        src = self.source("master.txt", "First and last.\n")
        self.proof([(40, 40, "First and")], [(40, 40, "last.")])
        self.assertEqual(self.check(src).returncode, 1)

    def test_empty_or_broken_explicit_sources_fail(self):
        self.proof([(40, 40, "Any text")])
        prose = self.source("prose.md", "A prose paragraph.\n")
        self.assertEqual(self.check("--if-marked", prose).returncode, 0)
        self.assertEqual(self.check(prose).returncode, 2)
        broken = self.source("broken.md", ":::verse\nA line.\n")
        self.assertEqual(self.check("--if-marked", broken).returncode, 2)
        self.pdf.unlink()
        self.assertNotEqual(self.check(self.source("one.txt", "A line.")).returncode, 0)


if __name__ == "__main__":
    unittest.main()
