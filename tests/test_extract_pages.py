import importlib.util
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "scripts" / "extract_pages.py"
SPEC = importlib.util.spec_from_file_location("extract_pages", SCRIPT)
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)


class ExtractPagesTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)
        self.pdf = self.root / "paper.pdf"
        self.pdf.write_bytes(b"%PDF synthetic test marker")

    def tearDown(self):
        self.folder.cleanup()

    def test_absent_destination_and_multi_page_slots(self):
        destination = self.root / "new" / "nested" / "pages.txt"
        fake = {"pdftotext": lambda unused: ["page one\n", "", "page three\n"]}
        result = MOD.extract(self.pdf, destination, "pdftotext", fake)
        self.assertEqual(result[:3], ("text", "pdftotext", 3))
        self.assertEqual(destination.read_text(encoding="utf-8"), "page one\n\f\fpage three\n")

    def test_valid_but_blank_pdf_is_detected_and_pages_retained(self):
        destination = self.root / "pages.txt"
        fake = {"pdftotext": lambda unused: ["", " \n", ""]}
        result = MOD.extract(self.pdf, destination, "pdftotext", fake)
        self.assertEqual(result[:3], ("empty", "pdftotext", 3))
        self.assertEqual(destination.read_text(encoding="utf-8"), "\f \n\f")

    def test_unreadable_input_removes_stale_destination(self):
        destination = self.root / "pages.txt"
        destination.write_text("stale verified-looking text", encoding="utf-8")

        def fail(unused):
            raise MOD.ExtractionError("unreadable PDF")

        result = MOD.extract(self.pdf, destination, "pdftotext", {"pdftotext": fail})
        self.assertEqual(result[0], "error")
        self.assertFalse(destination.exists())

    def test_auto_uses_pypdf_as_final_fallback(self):
        calls = []

        def fail(name):
            def inner(unused):
                calls.append(name)
                raise MOD.ExtractionError(f"{name} absent")
            return inner

        def succeed(unused):
            calls.append("pypdf")
            return ["fallback text"]

        fake = {"pdftotext": fail("pdftotext"), "pymupdf": fail("pymupdf"), "pypdf": succeed}
        result = MOD.extract(self.pdf, self.root / "pages.txt", "auto", fake)
        self.assertEqual(calls, ["pdftotext", "pymupdf", "pypdf"])
        self.assertEqual(result[:3], ("text", "pypdf", 1))

    def test_pdftotext_terminal_separator_is_not_an_extra_page(self):
        self.assertEqual(MOD._pages_from_pdftotext("one\f\fthree\f"), ["one", "", "three"])


if __name__ == "__main__":
    unittest.main()
