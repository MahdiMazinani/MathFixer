"""Desktop navigation, layout and state regressions, without network or Word."""

import os
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch


@unittest.skipUnless(find_spec("PySide6") and find_spec("ziamath"), "GUI extras required")
class DesktopUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from PySide6.QtCore import QSettings

        from mathfixer.gui import MainWindow

        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.settings = QSettings(str(Path(self.temp.name) / "ui.ini"), QSettings.Format.IniFormat)
        with patch("mathfixer.gui.QSettings", return_value=self.settings):
            self.w = MainWindow()
        self.w.resize(820, 600)
        self.w.show()
        self.app.processEvents()

    def tearDown(self):
        self.w.close()
        self.w.pool.waitForDone(5000)
        self.app.processEvents()
        self.w.deleteLater()

    def test_file_flow(self):
        from PySide6.QtWidgets import QFileDialog

        from mathfixer.detector import detect_formulas

        w = self.w
        self.assertTrue(w.home.isVisible())
        self.assertTrue(w.queue.isHidden() or not w.queue.isVisible())
        self.assertFalse(w.process_button.isVisible())
        doc = str(Path(self.temp.name) / "one.docx")
        with patch.object(QFileDialog, "getOpenFileNames", return_value=([doc], "")):
            w.dropzone.pick.click()
        self.app.processEvents()
        self.assertTrue(w.work.isVisible())
        self.assertEqual(w.queue.currentRow(), 0)
        self.assertFalse(w.review_button.isVisible())
        item = w.items[0]
        item.candidates = detect_formulas("$x^2$", part="word/document.xml", paragraph_index=0)
        item.scanned = True
        w.refresh_queue()
        self.assertTrue(w.review_button.isVisible())
        self.assertTrue(w.metrics.isVisible())
        w._set_busy(True)
        self.assertFalse(w.remove_button.isEnabled())
        self.assertTrue(w.cancel_button.isVisible())
        w._set_busy(False)
        item.output = Path(self.temp.name) / "out.docx"
        item.output.touch()
        w.refresh_queue()
        with patch("mathfixer.main_window.QDesktopServices.openUrl") as open_url:
            w.open_file_button.click()
            self.assertEqual(Path(open_url.call_args.args[0].toLocalFile()), item.output)
        w.remove_button.click()
        self.assertFalse(w.items)
        self.assertTrue(w.home.isVisible())

    def test_preferences_language_and_theme(self):
        from PySide6.QtCore import Qt

        w = self.w
        w.pref_button.click()
        self.assertTrue(w.preferences.isVisible())
        self.assertEqual(w.preferences.layoutDirection(), Qt.LayoutDirection.RightToLeft)
        w.suffix.setText("_chosen")
        w.ai_provider.setCurrentIndex(w.ai_provider.findData("ollama"))
        w.pdf_checkbox.setChecked(True)
        w.preferences.accept()
        w.theme_button.click()
        self.assertEqual(w.theme_name, "dark")
        w.language_combo.setCurrentIndex(w.language_combo.findData("en"))
        self.app.processEvents()
        self.assertEqual(w.layoutDirection(), Qt.LayoutDirection.LeftToRight)
        self.assertEqual(w.suffix.text(), "_chosen")
        self.assertEqual(w.ai_provider.currentData(), "ollama")
        self.assertTrue(w.pdf_checkbox.isChecked())
        self.assertEqual(w.settings.value("theme"), "dark")

    def test_quick_tile_and_format_menu(self):
        from mathfixer.quick_formula import QuickFormulaDialog

        w = self.w
        w.text_tile.click()
        q = w.findChild(QuickFormulaDialog)
        self.assertTrue(q.isVisible())
        self.assertFalse(q.recent.isVisible())
        q.example()
        q.refresh()
        self.assertTrue(q.formats.isEnabled())
        self.assertIn(q.linear, q.formats.menu().actions())
        q.remember()
        self.assertTrue(q.recent.isVisible())
        q.forget()
        self.assertFalse(w.formula_history)
        q.reject()

    def test_preview_fits_above_buttons(self):
        from mathfixer.detector import detect_formulas
        from mathfixer.gui import PreviewDialog, QueueItem

        rows = detect_formulas("$x^2$ and $y^2$", part="word/document.xml", paragraph_index=1)
        dialog = PreviewDialog(QueueItem(Path("a.docx"), rows), "fa", self.w)
        dialog.resize(800, 615)
        dialog.show()
        self.app.processEvents()
        self.assertLess(dialog.image.geometry().bottom(), dialog.buttons.geometry().top())
        self.assertIn("2", dialog.table.item(0, 1).text())
        dialog.search.setText("zzzz")
        self.assertFalse(dialog.tools.isEnabled())
        dialog.reject()

    def test_compare_requires_two_distinct_inputs_and_directory(self):
        from mathfixer.compare_dialog import CompareDialog

        folder = Path(self.temp.name)
        one, two = folder / "one.pdf", folder / "two.docx"
        one.touch()
        two.touch()
        dialog = CompareDialog(self.w, one, one)
        dialog.fields[2].setText(str(folder))
        self.assertFalse(dialog.start.isEnabled())
        dialog.fields[1].setText(str(two))
        self.assertTrue(dialog.start.isEnabled())
        dialog.start.click()
        self.assertEqual(dialog.paths, (one, two, folder))
        self.assertTrue(dialog.result())

    def test_screenshot_and_preview_both_fit_after_resizing(self):
        from PySide6.QtGui import QPixmap

        from mathfixer.quick_formula import QuickFormulaDialog

        q = QuickFormulaDialog("fa", self.w)
        q.example()
        q.show()
        q.refresh()
        q.original.show()
        photo = QPixmap(960, 300)
        photo.fill()
        q.original.setPixmap(photo)
        for width in (740, 625, 935):
            q.resize(width, 560)
            self.app.processEvents()
            for box in (q.original, q.preview):
                self.assertLessEqual(box.pixmap().width(), box.contentsRect().width())
                self.assertLessEqual(box.pixmap().height(), box.contentsRect().height())
        q.reject()
