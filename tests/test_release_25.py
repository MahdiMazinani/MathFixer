import os
import shutil
import tempfile
import unittest
from importlib.util import find_spec
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from lxml import etree
from PIL import Image
from test_pdf_compare import write_blank_pdf

from mathfixer.conversion_service import compare_pdf_task
from mathfixer.detector import detect_formulas
from mathfixer.equation_style import EquationStyle
from mathfixer.formula_ocr import recognize
from mathfixer.math_syntax import pasted_markup
from mathfixer.pandoc_backend import NS
from mathfixer.updates import latest
from mathfixer.word_transfer import make_equation


class Features(unittest.TestCase):
    def test_mathml(self):
        for xml, tex in [
            ("<mroot><mi>x</mi><mn>3</mn></mroot>", r"\sqrt[3]{x}"),
            ("<mfenced><mi>x</mi><mi>y</mi></mfenced>", "(x,y)"),
            ("<msubsup><mi>x</mi><mn>1</mn><mn>2</mn></msubsup>", "{x}_{1}^{2}"),
            (
                "<mtable><mtr><mtd><mi>a</mi></mtd><mtd><mi>b</mi></mtd></mtr></mtable>",
                r"\begin{matrix}a&b\end{matrix}",
            ),
            (
                '<semantics><mi>y</mi><annotation encoding="application/x-tex">x</annotation></semantics>',
                "y",
            ),
        ]:
            self.assertEqual(pasted_markup("<math>" + xml + "</math>")[0], tex)
        self.assertIsNone(pasted_markup("<math><merror/></math>"))

    def test_ocr_offline(self):
        data = BytesIO()
        img = Image.new("RGB", (80, 35), "white")
        img.save(data, "PNG")
        with self.assertRaises(ValueError):
            recognize(data.getvalue())
        img.putpixel((10, 20), (0, 0, 0))
        data = BytesIO()
        img.save(data, "PNG")
        with (
            tempfile.TemporaryDirectory() as work,
            patch("mathfixer.formula_ocr.model_folder", return_value=Path(work)),
            self.assertRaises(FileNotFoundError),
        ):
            recognize(data.getvalue())

    @patch("mathfixer.updates.urlopen")
    def test_updates(self, urlopen):
        for tag, want in [("v2.10.1", "2.10.1"), ("v2.4.99", "")]:
            urlopen.return_value = BytesIO(('{"tag_name":"' + tag + '"}').encode())
            self.assertEqual(latest(), want)
        urlopen.return_value = BytesIO(b'{"tag_name":"v3.0.0-rc1","prerelease":true}')
        with self.assertRaises(ValueError):
            latest()

    def test_gallery(self):
        with tempfile.TemporaryDirectory() as work:
            output = Path(work)
            before = output / "a&b.pdf"
            after = output / "b.pdf"
            write_blank_pdf(before)
            write_blank_pdf(after)
            report = compare_pdf_task(before, after, output, language="fa")
            folder = Path(report.pages[0].image_path).parent
            self.assertNotEqual(folder, output)
            html = (folder / "index.html").read_text(encoding="utf-8")
            self.assertIn("a&amp;b.pdf", html)
            self.assertIn('dir="rtl"', html)
            self.assertTrue((folder / "page-001-before.png").is_file())
            self.assertTrue((folder / "page-001-after.png").is_file())

    @unittest.skipUnless(shutil.which("pandoc"), "Pandoc required")
    def test_style(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "one.docx"
            make_equation(path, "x^2", style=EquationStyle("Cambria Math", 16, "#abc123"))
            with ZipFile(path) as archive:
                root = etree.fromstring(archive.read("word/document.xml"))
            self.assertEqual(set(root.xpath("//m:r/w:rPr/w:sz/@w:val", namespaces=NS)), {"32"})
            self.assertEqual(
                set(root.xpath("//m:r/w:rPr/w:color/@w:val", namespaces=NS)), {"ABC123"}
            )
            with self.assertRaises(ValueError):
                EquationStyle("Bad<font>", -10, "abc")


@unittest.skipUnless(find_spec("PySide6") and find_spec("ziamath"), "GUI required")
class Desktop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def test_mathtype_and_history(self):
        from mathfixer.quick_formula import QuickFormulaDialog, word_mime

        q = QuickFormulaDialog("fa")
        self.addCleanup(q.reject)
        q.source.setPlainText("% MathType!MTEF!2!1!\n% data\n\\[\\displaystyle \\frac{a}{b}\\]")
        self.assertEqual(q.detected.text(), "MathType")
        self.assertEqual(q.output.toPlainText(), r"\frac{a}{b}")
        q.refresh()
        self.assertTrue(q.xml)
        q.remember()
        q.remember()
        self.assertEqual(len(q.history), 1)
        mime = word_mime(q.xml)
        q.clear()
        q.source.insertFromMimeData(mime)
        self.assertEqual(q.detected.text(), "MathML")
        q.clear()
        q.recall(1)
        self.assertEqual(q.output.toPlainText(), r"\frac{a}{b}")
        q.forget()
        self.assertFalse(q.history)

    def test_clipboard_image(self):
        from PySide6.QtCore import QMimeData
        from PySide6.QtGui import QImage

        from mathfixer.formula_input import FormulaEdit

        edit = FormulaEdit()
        mime = QMimeData()
        img = QImage(100, 50, QImage.Format.Format_RGB32)
        img.fill(0)
        mime.setImageData(img)
        output = []
        edit.image.connect(output.append)
        edit.insertFromMimeData(mime)
        self.assertTrue(output[0].startswith(b"\x89PNG"))

    def test_bulk_review(self):
        from PySide6.QtWidgets import QMessageBox

        from mathfixer.preview import PreviewDialog
        from mathfixer.queue_manager import QueueItem

        rows = detect_formulas(
            "$x^2$ and $x^2$ and $x^2$ and $x^2$ and $x^3$",
            part="word/document.xml",
            paragraph_index=0,
        )
        rows[2].review_level = "ambiguous"
        item = QueueItem(Path("a.docx"), rows)
        q = PreviewDialog(item, "en")
        q.table.setRowHidden(3, True)
        q.editor.setPlainText("x^4")
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            q.apply_similar()
        q.accept()
        self.assertEqual(set(item.overrides), {c.candidate_id for c in rows[:2]})
