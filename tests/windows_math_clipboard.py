"""Run only on an isolated GitHub Windows runner. Replaces the test clipboard."""

import ctypes
import os
import sys

from PySide6.QtWidgets import QApplication

from mathfixer.quick_formula import WORD_FORMATS, QuickFormulaDialog

if sys.platform != "win32" or os.environ.get("GITHUB_ACTIONS") != "true":
    raise SystemExit("This smoke test is for disposable Windows CI runners only.")

app = QApplication([])
q = QuickFormulaDialog("fa")
q.source.setPlainText(r"frac{x²}{۳}")
q.copy_word()
app.processEvents()
assert "<mfrac>" in q.xml and "<msup>" in q.xml
user = ctypes.windll.user32
user.RegisterClipboardFormatW.argtypes = [ctypes.c_wchar_p]
for name in WORD_FORMATS:
    fmt = user.RegisterClipboardFormatW(name)
    assert fmt and user.IsClipboardFormatAvailable(fmt), name
    print(name, "is registered on the Windows clipboard")
assert user.IsClipboardFormatAvailable(13)  # CF_UNICODETEXT
assert "<math" not in app.clipboard().text() and "/" in app.clipboard().text()
app.clipboard().clear()
q.reject()
