"""Additional behavior tests for MathFixer 2.0.8 (main, bb7c75d).

From an editable install of the checkout, run
    python tests/test_mathfixer_regressions.py -v

These cases reproduced defects on 2.0.8 and must pass on 2.3.
Pandoc integration and PySide6 checks are skipped when unavailable.
Only disposable sample documents are used. The AI provider is simulated.
"""

from __future__ import annotations

import io
import json
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout, suppress
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch
from xml.sax.saxutils import escape
from zipfile import ZipFile

from lxml import etree

from mathfixer import DetectionMode, repair, scan
from mathfixer.cli import main
from mathfixer.features.ai_assistant import AIFinding
from mathfixer.features.latex_project import repair_latex_workspace
from mathfixer.features.project_conversion import word_to_latex_project
from mathfixer.pandoc_backend import NS
from mathfixer.repair import repair_formula

PANDOC = unittest.skipUnless(shutil.which("pandoc"), "Pandoc is required")


def make_word(path: Path, text: str) -> None:
    """Create one ordinary Word paragraph without another test dependency."""
    with ZipFile(path, "w") as archive:
        archive.writestr(
            "[Content_Types].xml",
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            "</Types>",
        )
        archive.writestr(
            "_rels/.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            "</Relationships>",
        )
        archive.writestr(
            "word/document.xml",
            f'<w:document xmlns:w="{NS["w"]}" xmlns:m="{NS["m"]}"><w:body>'
            f"<w:p><w:r><w:t>{escape(text)}</w:t></w:r></w:p>"
            "<w:sectPr/></w:body></w:document>",
        )


class DocumentCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.tex = self.root / "paper.tex"
        self.doc = self.root / "paper.docx"

    def fix_tex(self, text: str) -> str:
        self.tex.write_bytes(text.encode("utf-8"))
        target = self.root / "out.tex"
        report = repair(self.tex, target)
        self.assertTrue(report.success)
        self.assertEqual(self.tex.read_bytes(), text.encode("utf-8"))
        return target.read_text(encoding="utf-8")


class WordCases(DocumentCase):
    def test_control_standalone_interval(self):
        self.assertEqual(repair_formula("$[0,1)$"), ("[0,1)", []))

    def test_interval_in_a_membership_expression(self):
        normalized, _ = repair_formula(r"$x \in [0,1)$")
        self.assertEqual(normalized, r"x \in [0,1)")

    def test_safe_mode_preserves_prices(self):
        make_word(self.doc, "Budget $10 to $20.")
        self.assertEqual(scan(self.doc, mode=DetectionMode.SAFE).detected, 0)

    @PANDOC
    def test_persian_prose_stays_outside_office_math(self):
        make_word(self.doc, "قضیه $$x^2 = 4$$ برقرار است.")
        output = self.root / "fixed.docx"
        report = repair(self.doc, output)
        self.assertTrue(report.validation["valid"])
        with ZipFile(output) as package:
            root = etree.fromstring(package.read("word/document.xml"))
        ordinary = "".join(root.xpath(".//w:t/text()", namespaces=NS))
        self.assertEqual(" ".join(ordinary.split()), "قضیه برقرار است.")
        self.assertEqual(report.converted, 1)

    @PANDOC
    def test_partial_conversion_accounts_for_every_candidate(self):
        make_word(self.doc, r"$x^2$ and $\unknowncmd{y}$")
        report = repair(self.doc, self.root / "fixed.docx", fail_on_formula_error=False)
        self.assertEqual(report.detected, 2)
        self.assertEqual(report.converted, 1)
        self.assertTrue(any(w.code == "PANDOC_FORMULA_FAILED" for w in report.warnings))
        self.assertEqual(report.converted + report.skipped, report.detected)

    @PANDOC
    def test_project_export_keeps_original_and_unrelated_files(self):
        # Both the source and the destination are within this test's private directory.
        folder = self.root / "synthetic-project"
        folder.mkdir()
        source = folder / "draft.docx"
        notes = folder / "notes.txt"
        make_word(source, "Example")
        original = source.read_bytes()
        notes.write_bytes(b"Unrelated note")
        # A refusal is acceptable if the destination contains the source.
        with suppress(ValueError, FileExistsError):
            word_to_latex_project(source, folder, overwrite=True)
        self.assertTrue(source.is_file() and notes.is_file(), "Source or note was removed")
        self.assertEqual(source.read_bytes(), original)
        self.assertEqual(notes.read_bytes(), b"Unrelated note")


class TexCases(DocumentCase):
    def test_control_missing_backslash_in_math(self):
        self.assertEqual(self.fix_tex("$x=frac12$"), r"$x=\frac{1}{2}$")

    def test_keep_fraction_as_prose(self):
        text = r"\begin{document}The fraction is $x=\frac{1}{2}$.\end{document}"
        self.assertEqual(self.fix_tex(text), text)

    def test_protect_code_comments_and_keys(self):
        text = "% frac12\n" + r"\verb|frac12| \label{fraction} \cite{fraction}"
        self.assertEqual(self.fix_tex(text), text)

    def test_windows_line_endings(self):
        self.assertEqual(self.fix_tex("First line\r\n$x=frac12$"), "First line\n$x=\\frac{1}{2}$")

    def test_windows_line_endings_in_an_included_chapter(self):
        source = self.root / "project"
        source.mkdir()
        main_tex = source / "main.tex"
        main_tex.write_bytes(b"\\input{chapter}")
        (source / "chapter.tex").write_bytes(b"Intro\r\n$x=frac12$")
        dest = self.root / "fixed"
        repair_latex_workspace(main_tex, dest)
        self.assertEqual(
            (dest / "chapter.tex").read_text(encoding="utf-8"), "Intro\n$x=\\frac{1}{2}$"
        )

    def test_persian_chapter_uses_parent_preamble(self):
        self.tex.write_text(
            r"\documentclass{book}\usepackage{xepersian}\settextfont{Vazirmatn}"
            r"\setlatintextfont{TeX Gyre Termes}\begin{document}\input{part}\end{document}",
            encoding="utf-8",
        )
        (self.root / "part.tex").write_text("متن فصل اول", encoding="utf-8")
        codes = {entry.code for entry in scan(self.tex).findings}
        self.assertFalse(codes & {"PERSIAN_PACKAGE", "PERSIAN_FONT", "LATIN_FONT"}, codes)

    def test_inactive_include_does_not_raise_an_error(self):
        self.tex.write_bytes(b"% \\input{removed-draft}\n")
        self.assertNotIn("MISSING_INCLUDE", {entry.code for entry in scan(self.tex).findings})

    def test_cli_mixed_batch_does_not_lose_first_report(self):
        make_word(self.doc, "Sample")
        self.tex.write_bytes(b"Sample")
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            status = main(["convert", str(self.doc), str(self.tex), "--report"])
        reports = list(self.root.glob("*.report.json"))
        inputs = {Path(json.loads(p.read_text(encoding="utf-8"))["input_path"]) for p in reports}
        self.assertIn(self.doc, inputs, "The first report was replaced")
        if status == 0:
            self.assertEqual(inputs, {self.doc, self.tex})


@unittest.skipUnless(find_spec("PySide6"), "PySide6 is required")
class DesktopCases(DocumentCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        super().setUp()
        from PySide6.QtCore import QSettings

        from mathfixer.gui import MainWindow

        prefs = QSettings(str(self.root / "settings.ini"), QSettings.Format.IniFormat)
        with patch("mathfixer.gui.QSettings", return_value=prefs):
            self.window = MainWindow()
        self.addCleanup(self.window.close)
        self.window.latex_project_checkbox.setChecked(False)
        self.window.reports.setChecked(True)

    def run_queue(self):
        from PySide6.QtCore import QEventLoop, QTimer
        from PySide6.QtWidgets import QMessageBox

        window = self.window
        event_loop = QEventLoop()
        poll = QTimer()
        poll.timeout.connect(lambda: event_loop.quit() if not window._busy else None)
        timer = QTimer()
        timer.setSingleShot(True)
        timer.timeout.connect(event_loop.quit)
        with patch.object(QMessageBox, "information"), patch.object(QMessageBox, "critical"):
            window.process_all()
            poll.start(25)
            timer.start(30_000)
            event_loop.exec()
            timer.stop()
            poll.stop()
            window.pool.waitForDone(5_000)
            self.app.processEvents()
        item = window.items[0]
        self.assertFalse(window._busy, "Desktop test timed out")
        self.assertIsNotNone(item.html_report, item.error)
        return json.loads(item.html_report.with_suffix(".json").read_text(encoding="utf-8"))

    def test_dashboard_only_counts_applied_conversions(self):
        make_word(self.doc, "$x$ and $y$")
        self.window.add_paths([str(self.doc)])
        self.window.items[0].enabled_ids = set()
        report = self.run_queue()
        self.assertEqual(report["converted"], 0)
        self.assertEqual(report["skipped"], 2)
        self.assertEqual(int(self.window.metric_values["fixed"].text()), report["converted"])

    def test_optional_diagnostics_survive_repair(self):
        self.tex.write_bytes(b"Hello")
        self.window.add_paths([str(self.tex)])
        providers = self.window.ai_provider
        providers.setCurrentIndex(providers.findData("ollama"))
        demo = AIFinding("Example", "Test finding", "Review text")
        with patch(
            "mathfixer.gui.analyze_latex_with_configured_provider", return_value=[demo]
        ) as stub:
            report = self.run_queue()
        stub.assert_called_once()
        self.assertIn("AI_SUGGESTION", {entry["code"] for entry in report["findings"]})


if __name__ == "__main__":
    unittest.main()
