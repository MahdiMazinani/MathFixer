"""One-expression GUI tests do not need a file, an installation of Word, or Pandoc."""

from __future__ import annotations

import os
import unittest
from importlib.util import find_spec
from unittest.mock import patch
from xml.etree import ElementTree as ET


@unittest.skipUnless(find_spec("PySide6") and find_spec("ziamath"), "GUI extras required")
class QuickFormulaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication

        from mathfixer import quick_formula

        cls.app = QApplication.instance() or QApplication([])
        cls.mod = quick_formula

    def test_repairs(self):
        for raw, tex, tag in [
            ("frac{a}{b}", r"\frac{a}{b}", "mfrac"),
            (r"$\frac{1}{2$", r"\frac{1}{2}", "mfrac"),
            ("1/2", r"\frac{1}{2}", "mfrac"),
            (r"**$x²$**", "x^{2}", "msup"),
            ("√(x)", r"\sqrt{x}", "msqrt"),
            (r"\(x_1\)", "x_1", "msub"),
            ("frac12", r"\frac{1}{2}", "mfrac"),
            ("x ∈ [0,1)", r"x \in [0,1)", "mo"),
            (
                r"\begin{pmatrix}a&b\\c&d\end{pmatrix}",
                r"\begin{pmatrix}a&b\\c&d\end{pmatrix}",
                "mtable",
            ),
        ]:
            with self.subTest(raw=raw):
                self.assertEqual(self.mod.fix_single(raw), tex)
                xml = self.mod.word_mathml(tex)
                self.assertIsNotNone(ET.fromstring(xml).find(".//{*}" + tag))
                self.assertFalse(self.mod.math_preview(xml).isNull())

    def test_guard_invalid(self):
        for value in ("", "x=1\ny=2", "$x$ and $y$", r"\(x\) \(y\)", "x" * 2050):
            with self.assertRaises(ValueError):
                self.mod.fix_single(value)
        for value in (r"\frac{a}", r"\notAValidCommand{x}", r"\frac{}{b}"):
            with self.assertRaises(ValueError):
                self.mod.word_mathml(value)

    def test_quick_without_files(self):
        from mathfixer.gui import MainWindow

        w = MainWindow()
        self.addCleanup(w.close)
        w.quick_button.click()
        q = w.findChild(self.mod.QuickFormulaDialog)
        self.assertFalse(q.word.isEnabled())
        self.assertFalse(w.items)
        with (
            patch.object(self.mod.QApplication, "clipboard") as cb,
            patch.object(q, "native_transfer") as native,
            patch.object(self.mod.sys, "platform", "win32"),
        ):
            from PySide6.QtCore import QMimeData

            mime = QMimeData()
            mime.setText("frac{a}{b}")
            cb.return_value.mimeData.return_value = mime
            q.paste()
            self.assertEqual(q.output.toPlainText(), r"\frac{a}{b}")
            q.copy_word()
            native.assert_called_once_with(False)
            q.output.setPlainText(r"\sqrt{x}")
            self.assertFalse(q.word.isEnabled())
            q.copy_word()
            self.assertEqual(native.call_count, 2)
            q.copy_latex()
            cb.return_value.setText.assert_called_once_with(r"\sqrt{x}")
            q.output.setPlainText(r"\frac{1}")
            q.copy_word()
            self.assertFalse(q.word.isEnabled())
            self.assertEqual(native.call_count, 2)
            cb.return_value.setMimeData.assert_not_called()
            q.clear()
            self.assertFalse(q.xml)
            self.assertFalse(q.latex.isEnabled())
        q.reject()
