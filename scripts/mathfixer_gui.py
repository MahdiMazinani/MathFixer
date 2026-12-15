from __future__ import annotations

import sys
import traceback
from pathlib import Path


def _bundled_self_test(input_path: Path, output_path: Path) -> int:
    """CI entry point that proves the frozen EXE can run its embedded Pandoc."""
    try:
        from PySide6.QtWidgets import QApplication

        from mathfixer.docx_engine import convert_document
        from mathfixer.preview import render_formula
        from mathfixer.quick_formula import fix_single, math_preview, word_mathml, word_mime

        app = QApplication.instance() or QApplication([])
        if render_formula(r"\frac{1}{2}").isNull():
            raise RuntimeError("Bundled formula preview could not render.")
        xml = word_mathml(fix_single("frac{a}{b}"))
        if "<mfrac>" not in xml or math_preview(xml).isNull() or word_mime(xml).text() != "(a)/(b)":
            raise RuntimeError("Bundled quick formula conversion failed.")
        from PySide6.QtCore import QBuffer, QIODevice

        from mathfixer.ocr_pack import install, manifest, read_photo

        if len(sys.argv) == 5:
            install(manifest(), Path(sys.argv[4]))
            png = QBuffer()
            png.open(QIODevice.OpenModeFlag.WriteOnly)
            render_formula("x^2+y^2=z^2").save(png, "PNG")
            prediction = read_photo(bytes(png.data()))
            if not all(ch in prediction for ch in "xyz="):
                raise RuntimeError(f"Optional OCR smoke failed {prediction!r}")
        app.processEvents()

        report = convert_document(
            input_path,
            output_path,
            overwrite=True,
            fail_on_formula_error=False,
            create_pdf=False,
            pandoc_timeout=15,
            pandoc_total_timeout=20,
        )
        if not report.success or not output_path.is_file():
            raise RuntimeError("The bundled conversion did not publish a validated DOCX output.")
        return 0
    except Exception:
        output_path.with_suffix(".error.txt").write_text(traceback.format_exc(), encoding="utf-8")
        return 2


def main() -> int:
    if len(sys.argv) in (4, 5) and sys.argv[1] == "--self-test":
        return _bundled_self_test(Path(sys.argv[2]), Path(sys.argv[3]))
    from mathfixer.gui import run

    return run()


if __name__ == "__main__":
    raise SystemExit(main())
