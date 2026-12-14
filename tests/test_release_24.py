from __future__ import annotations

import os
import shutil
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from lxml import etree
from test_corpus_24 import paragraph, write_doc

from mathfixer import ConversionAbortedError, repair, scan, scan_document
from mathfixer.detector import detect_formulas
from mathfixer.docx_engine import NS
from mathfixer.math_validation import M, compare_math
from mathfixer.pandoc_backend import PandocBackend


def detect(value):
    return detect_formulas(value, part="word/document.xml", paragraph_index=0)


class Pasted(unittest.TestCase):
    def test_currency_alongside_math(self):
        for prefix in (
            "Price $10 to $20. Solve ",
            "قیمت $۱۰ تا $۲۰؛ ",
            "USD $12.95, then ",
            r"Cost \$20. ",
        ):
            for value in ("$x+2=5$", "$1 + 2 = 3$", r"\(v=2\)"):
                (x,) = detect(prefix + value)
                self.assertEqual((x.start, x.source), (len(prefix), value))

    def test_price_arithmetic_and_unmarked_persian_prose(self):
        for prefix in ("Price $10 + $20. Solve ", "Pay $20 + tax. Solve ", "$3 - $2, "):
            self.assertEqual([x.source for x in detect(prefix + "$x=2$.")], ["$x=2$"])
        self.assertEqual(detect("$$a+b=c$")[0].normalized, "a+b=c")
        items = detect("اگر x = 1 باشد، آنگاه x+1=2.")
        self.assertEqual([x.source for x in items], ["x = 1", "x+1=2"])
        self.assertFalse(any(c.enabled for c in items))
        self.assertEqual(detect(r"$2 \pi$")[0].normalized, r"2 \pi")

    def test_assisted_not_guessed(self):
        for raw, expected in [
            (r"$frac{a}{b}$", r"\frac{a}{b}"),
            ("sqrt{x+1}", r"\sqrt{x+1}"),
            ("1/2 + 3/4", r"\frac{1}{2} + \frac{3}{4}"),
            ("sin(x)^2 + cos(x)^2", r"\sin(x)^2 + \cos(x)^2"),
            ("x ∈ [0,1)", r"x \in [0,1)"),
            ("<math><mfrac><mi>x</mi><mn>2</mn></mfrac></math>", r"\frac{x}{2}"),
            ("<math>x^2+y^2</math>", "x^2+y^2"),
            ("$x^2+1", "x^2+1"),
        ]:
            (c,) = detect(raw)
            self.assertFalse(c.enabled, raw)
            self.assertEqual(c.normalized, expected)
        self.assertEqual(detect(r"$\text{frac{a}{b}}$")[0].normalized, r"\text{frac{a}{b}}")
        self.assertFalse(detect("<math><unknown>x</unknown></math>"))
        self.assertFalse(detect("notes 01/02/2026"))

    def test_bidi_and_persian(self):
        src = "می‌توان از $x=\u200b۳٫۵$ استفاده کرد."
        (c,) = detect(src)
        self.assertFalse(c.enabled)
        self.assertEqual(c.normalized, "x=۳٫۵")
        self.assertEqual(src[: c.start], "می‌توان از ")
        self.assertEqual(src[c.end :], " استفاده کرد.")
        for text in ["x₁ + x₂ = ۴", "x² − 5x + 6 = 0", "x = ٣"]:
            self.assertFalse(detect(text)[0].enabled)


@unittest.skipUnless(shutil.which("pandoc"), "Requires Pandoc")
class Native(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.src = Path(d.name, "before.docx")
        self.dst = Path(d.name, "after.docx")

    def test_office_mutations(self):
        for formula, tag, replacement in [
            (r"\frac{a}{b}", "num", "b"),
            (r"\frac{a}{b}", "den", "a"),
            ("x^2", "sup", "3"),
            ("a_i", "sub", "j"),
            (r"\int_0^1 x\,dx", "sub", "1"),
            (r"\int_0^1 x\,dx", "sup", "0"),
            ("x+1", "oMath", "y"),
            (r"x\in[0,1)", "oMath", "z"),
            (r"\begin{pmatrix}a&b\\c&d\end{pmatrix}", "mr", "42"),
        ]:
            (c,) = detect("$" + formula + "$")
            native = PandocBackend().convert_many([c])[0][c.candidate_id]
            self.assertFalse(compare_math(formula, native)[1], formula)
            parent = next(native.iter(M + tag))
            next(parent.iter(M + "t")).text = replacement
            self.assertTrue(compare_math(formula, native)[1], formula)

    def test_block_wrong_math(self):
        write_doc(self.src, paragraph("سلام $x+2$"))
        c = scan(self.src).candidates[0]
        bad = etree.fromstring(f'<m:oMath xmlns:m="{NS["m"]}"><m:r><m:t>x-2</m:t></m:r></m:oMath>')
        with patch.object(PandocBackend, "convert_many", return_value=({c.candidate_id: bad}, [])):
            report = repair(self.src, self.dst)
        self.assertEqual(report.converted, 0)
        self.assertEqual(report.candidates[0].status, "needs_review")
        self.assertEqual(scan(self.dst).candidates[0].source, c.source)

    def test_cache_and_stale_review(self):
        write_doc(self.src, paragraph("$x=3$"))
        saved = scan_document(self.src)
        with patch("mathfixer.docx_engine.scan_document", side_effect=AssertionError):
            repair(self.src, self.dst, previous_scan=saved)
        with patch.object(PandocBackend, "_convert_batch", side_effect=AssertionError):
            repair(self.src, self.dst, overwrite=True)
        write_doc(self.src, paragraph("$x=4$"))
        with self.assertRaises(ConversionAbortedError):
            repair(
                self.src, self.dst, overwrite=True, previous_scan=saved, enabled_candidate_ids=set()
            )

    def test_184_actual_file(self):
        src = Path(__file__).resolve().parents[1] / "examples" / "word-184.docx"
        original = src.read_bytes()
        result = repair(src, self.dst)
        self.assertTrue(result.validation["valid"])
        self.assertEqual(src.read_bytes(), original)
        with ZipFile(self.dst) as doc:
            root = etree.fromstring(doc.read("word/document.xml"))

            def row(num):
                return root.xpath(f'//w:tr[w:tc[1]//w:t="{num}"]/w:tc[2]', namespaces=NS)[0]

            self.assertEqual(
                "".join(row(145).xpath(".//w:t/text()", namespaces=NS)), "Price $10 to $20. Solve ."
            )
            self.assertEqual("".join(row(145).xpath(".//m:t/text()", namespaces=NS)), "x+2=5")
            self.assertIn("$frac{a}{b}$", "".join(row(167).itertext()))
        frac = next(x for x in result.candidates if x.source == "$frac{a}{b}$")
        self.assertEqual(frac.status, "needs_review")
        repair(src, self.dst, overwrite=True, enabled_candidate_ids={frac.candidate_id})
        with ZipFile(self.dst) as doc:
            root = etree.fromstring(doc.read("word/document.xml"))
            self.assertEqual(len(row(167).xpath(".//m:f", namespaces=NS)), 1)


@unittest.skipUnless(find_spec("PySide6") and find_spec("ziamath"), "GUI extras required")
class Preview(unittest.TestCase):
    def test_filter_reset_preview_and_bulk(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QApplication

        from mathfixer.gui import PreviewDialog, QueueItem

        app = QApplication.instance() or QApplication([])
        item = QueueItem(Path("a.docx"), detect("$frac{a}{b}$ and $x$ and $frac{a}{b}$"))
        dlg = PreviewDialog(item, "fa")
        dlg.show()
        app.processEvents()
        dlg.search.setText("missing string")
        self.assertFalse(dlg.editor.isEnabled())
        dlg.search.setText("frac")
        dlg.filter.setCurrentIndex(dlg.filter.findData("review"))
        self.assertTrue(dlg.table.isRowHidden(1))
        dlg._approve_same()
        self.assertEqual(dlg.table.item(2, 0).checkState(), Qt.CheckState.Checked)
        dlg.editor.setPlainText("x+2")
        dlg._reset()
        dlg._render()
        self.assertFalse(dlg.image.pixmap().isNull())
        dlg._keep()
        dlg.accept()
        self.assertEqual(item.selected, {c.candidate_id for c in item.candidates[1:]})
        self.assertFalse(item.overrides)
