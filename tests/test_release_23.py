"""Integration contracts for the 2.3 desktop, command line and engines."""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from threading import Event, Timer
from zipfile import ZipFile

from lxml import etree
from pypdf import PdfWriter

from mathfixer import DetectionMode, repair, scan
from mathfixer.core.output_naming import plan_output
from mathfixer.core.tasks import Cancelled, cancellable
from mathfixer.detector import detect_formulas
from mathfixer.features.latex_project import repair_latex_workspace
from mathfixer.features.pdf_compare import compare_pdfs
from mathfixer.pandoc_backend import NS, _run_bounded
from mathfixer.repair import repair_formula

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
PAPER = EXAMPLES / "academic-fa.docx"


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "source" / "main.tex"
        self.source.parent.mkdir()
        self.source.write_bytes(b"Title\r\n$x=frac12$\r\n")

    def test_project_overwrite_refuses_edits_and_unrelated_folder(self):
        target = self.root / "output"
        for overwrite in (False, True):
            repair_latex_workspace(self.source, target, overwrite=overwrite)
            self.assertEqual((target / "main.tex").read_bytes(), b"Title\r\n$x=\\frac{1}{2}$\r\n")
        (target / "main.tex").write_bytes(b"manual edits")
        with self.assertRaises(FileExistsError):
            repair_latex_workspace(self.source, target, overwrite=True)
        self.assertEqual((target / "main.tex").read_bytes(), b"manual edits")
        for path in (self.root, self.source.parent / "a" / "b"):
            with self.assertRaises(ValueError):
                repair_latex_workspace(self.source, path, overwrite=True)

    def test_all_outputs_checked_before_publication(self):
        target = self.root / "out.tex"
        with self.assertRaises(ValueError):
            repair(self.source, target, report_path=self.source, overwrite=True)
        self.assertFalse(target.exists())
        self.assertEqual(self.source.read_bytes(), b"Title\r\n$x=frac12$\r\n")
        reserved = set()
        for ext, stem in [(".docx", "paper_fixed"), (".tex", "paper_fixed_2")]:
            p = plan_output(
                self.root / f"paper{ext}",
                self.root,
                "_fixed",
                reports=True,
                overwrite=True,
                reserved=reserved,
            )
            self.assertEqual(p.stem, stem)

    def test_tex_protects_math_like_literals_and_prose(self):
        literal = (
            r"The fraction and \verb|$frac12$|. \% "
            r"\begin{lstlisting}$frac34$\end{lstlisting}"
            r" $\text{fraction and frac12} + \operatorname{frac34}$ "
            r"\label{fraction} % $frac89$" + "\r\n"
        )
        self.source.write_bytes((literal + r"\begin{align}x&=frac45\end{align}").encode())
        target = self.root / "fixed.tex"
        report = repair(self.source, target)
        self.assertEqual(report.converted, 1)
        self.assertEqual(
            target.read_bytes(), (literal + r"\begin{align}x&=\frac{4}{5}\end{align}").encode()
        )
        self.assertNotIn("context", report.to_dict()["changes"][0])

    def test_markdown_and_intervals(self):
        text = "قضیه **$x^2$** و " + chr(96) + "$ignore$" + chr(96) + " و $$y=2$$"
        items = detect_formulas(text, part="main", paragraph_index=0)
        self.assertEqual([x.source for x in items], ["**$x^2$**", "$$y=2$$"])
        self.assertEqual(items[0].normalized, "x^2")
        for formula in (r"y \in (0,1]", r"f(x) = 2, x \in [0,\infty)", r"A=[0,1)\cup(2,3]"):
            self.assertEqual(repair_formula(formula), (formula, []))

    def test_ambiguous_candidates_need_review(self):
        for text, level in (("x = 2", "review"), ("$y = (1 + x$", "ambiguous")):
            (item,) = detect_formulas(text, part="p", paragraph_index=1)
            self.assertEqual(item.review_level, level)
            self.assertFalse(item.enabled)

    @unittest.skipUnless(shutil.which("pandoc"), "Pandoc is required")
    def test_academic_rtl_document_with_table_footer_footnote_and_multiple_lines(self):
        original = PAPER.read_bytes()
        first = self.root / "auto.docx"
        report = repair(PAPER, first, mode=DetectionMode.BALANCED)
        self.assertEqual((report.detected, report.converted, report.skipped), (9, 7, 2))
        self.assertTrue(report.validation["valid"])
        self.assertEqual([c.status for c in report.candidates].count("needs_review"), 2)
        final = self.root / "approved.docx"
        report = repair(
            PAPER, final, enabled_candidate_ids={c.candidate_id for c in report.candidates}
        )
        self.assertEqual(report.converted, 9)
        with ZipFile(final) as doc:
            for part in ("word/footnotes.xml", "word/footer1.xml", "word/document.xml"):
                root = etree.fromstring(doc.read(part))
                self.assertTrue(root.xpath(".//m:oMath", namespaces=NS))
            self.assertTrue(root.xpath(".//w:tbl//m:oMath", namespaces=NS))
            prose = "".join(root.xpath(".//w:t/text()", namespaces=NS))
            self.assertIn("Budget $10 to $20.", prose)
            self.assertIn("دو ریشه داریم", prose)
            self.assertNotIn(r"\begin{aligned}", prose)
        self.assertEqual(PAPER.read_bytes(), original)

    def test_cancel_before_publication_and_during_child_process(self):
        cancel = Event()
        timer = Timer(0.1, cancel.set)
        timer.start()
        self.addCleanup(timer.cancel)
        with cancellable(cancel), self.assertRaises(Cancelled):
            _run_bounded([sys.executable, "-c", "import time; time.sleep(8)"], timeout=5)
        cancel.clear()
        with cancellable(cancel), self.assertRaises(Cancelled):
            cancel.set()
            repair(self.source, self.root / "cancelled.tex")
        self.assertFalse((self.root / "cancelled.tex").exists())

    def test_page_at_a_time_and_missing_page(self):
        for name, count in (("left", 2), ("right", 1)):
            pdf = PdfWriter()
            for _ in range(count):
                pdf.add_blank_page(width=160, height=160)
            with (self.root / f"{name}.pdf").open("wb") as stream:
                pdf.write(stream)
        events = []
        result = compare_pdfs(
            self.root / "left.pdf",
            self.root / "right.pdf",
            self.root / "diff",
            progress=lambda percent, message: events.append(percent),
        )
        self.assertFalse(result.passed)
        self.assertEqual(len(result.pages), 2)
        self.assertEqual(len(events), 2)

    @unittest.skipUnless(find_spec("PySide6") and find_spec("ziamath"), "GUI extras required")
    def test_preview_edit_and_opt_out(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QApplication

        from mathfixer.gui import PreviewDialog, QueueItem
        from mathfixer.preview import render_formula

        app = QApplication.instance() or QApplication([])
        self.assertFalse(render_formula(r"\frac{1}{2}").isNull())
        self.source.write_bytes(b"$frac12$ and $frac34$")
        item = QueueItem(self.source)
        item.store(scan(self.source))
        dialog = PreviewDialog(item, "fa")
        dialog.editor.setPlainText(r"\frac{1}{3}")
        dialog.table.item(1, 0).setCheckState(Qt.CheckState.Unchecked)
        dialog.accept()
        app.processEvents()
        target = self.root / "out.tex"
        report = repair(
            self.source,
            target,
            enabled_change_ids=item.enabled_ids,
            change_overrides=item.overrides,
            report_path=self.root / "out.json",
        )
        item.store(report)
        self.assertEqual(len(item.selected), 1)
        self.assertEqual(target.read_bytes(), b"$\\frac{1}{3}$ and $frac34$")
        rows = json.loads((self.root / "out.json").read_text(encoding="utf-8"))["candidates"]
        self.assertEqual([c["status"] for c in rows], ["converted", "disabled"])


if __name__ == "__main__":
    unittest.main()
