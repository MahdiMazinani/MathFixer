"""Offline smoke test for the extracted Windows bundle."""

import sys
import tempfile
from pathlib import Path

from PySide6.QtWidgets import QApplication

from mathfixer import __version__, repair, scan
from mathfixer.gui import MainWindow
from mathfixer.pandoc_backend import PandocBackend
from mathfixer.preview import render_formula


def main():
    app = QApplication([])
    base = Path(sys.executable).resolve().parent.parent
    print("MathFixer", __version__, "Python", sys.version)
    window = MainWindow()
    assert Path(PandocBackend().executable) == base / "runtime" / "pandoc.exe"
    assert not render_formula(r"\frac{1}{2}").isNull()
    with tempfile.TemporaryDirectory() as tmp:
        doc = base / "examples" / "academic-fa.docx"
        window.add_paths([str(doc)])
        assert len(window.items) == 1 and window.scan_only_button.isEnabled()
        report = repair(doc, Path(tmp) / "test.docx")
        print(report.pandoc_version)
        assert report.converted == 7 and report.validation["valid"]
        assert scan(base / "examples" / "paper" / "main.tex").changes
    print("Preview, Word, TeX and Pandoc checks passed.")
    window.close()
    app.quit()


if __name__ == "__main__":
    main()
