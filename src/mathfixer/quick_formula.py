"""One local formula, from editable text to the MathML pasted by Word."""

from __future__ import annotations

import contextlib
import re
import sys
from xml.etree import ElementTree as ET

from PySide6.QtCore import QMimeData, Qt, QThreadPool, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from .i18n import tr
from .math_syntax import pasted_markup
from .preview import render_svg
from .repair import repair_formula
from .word_transfer import transfer, unicode_math
from .workers import TaskWorker

LIMIT = 2048
MATHML = "http://www.w3.org/1998/Math/MathML"
WORD_FORMATS = ("MathML", "MathML Presentation")


def fix_single(source: str) -> str:
    """Apply the document repairs to exactly one expression without scanning prose."""
    value = source.strip()
    if not value or len(value) > LIMIT:
        raise ValueError("Paste one short expression")
    fence = chr(96)
    if value.startswith(fence * 3) and value.endswith(fence * 3):
        value = re.sub(r"^(?:tex|latex|math)\s*\n", "", value[3:-3].strip(), flags=re.I)
    elif value.startswith(fence) and value.endswith(fence):
        value = value[1:-1].strip()
    if value.startswith("**") and value.endswith("**"):
        value = value[2:-2].strip()
    if value.startswith("<math"):
        mark = pasted_markup(value)
        if not mark:
            raise ValueError("Unsupported math markup")
        value = mark[0]
    # One damaged opener/closer is fine, but never silently join separate equations.
    inside = value.lstrip("$").rstrip("$")
    if re.search(r"(?<!\\)\$", inside) or re.search(r"\\[)\]]\s*.*?\\[(\[]", value, re.S):
        raise ValueError("Multiple expressions")
    if value.startswith("\\\\") and re.match(r"\\\\[a-zA-Z]", value) and r"\begin" not in value:
        value = value[1:]
    value = re.sub(r"^(?:\$+)?(frac|dfrac|tfrac)(\d)(\d)(?:\$+)?$", r"\\\1{\2}{\3}", value)
    value = re.sub(r"^(\d+)\s*/\s*(\d+)$", r"\\frac{\1}{\2}", value)
    if "\n" in value and not re.search(r"\\begin\{", value):
        lines = [
            line.strip()
            for line in value.splitlines()
            if line.strip() not in ("$$", r"\[", r"\]", "")
        ]
        if sum("=" in line for line in lines) > 1:
            raise ValueError("Multiple expressions")
    fixed, _ = repair_formula(value, plain_math=True)
    if not fixed:
        raise ValueError("Empty expression")
    return fixed


def word_mathml(tex: str) -> str:
    from latex2mathml.converter import convert

    if not tex.strip() or len(tex) > LIMIT or re.search(r"(?<!\\)\$", tex):
        raise ValueError("Expected unwrapped LaTeX")
    # Aligned rows need table markup instead of literal '&' in MathML.
    aligned = re.fullmatch(r"\\begin\{(aligned|align\*?)\}(.*)\\end\{\1\}", tex, re.S)
    if aligned:
        rows = aligned[2].split(r"\\")
        cols = max(len(r.split("&")) for r in rows)
        tex = r"\begin{array}{" + ("rl" * cols)[:cols] + "}" + aligned[2] + r"\end{array}"
    xml = convert(tex)
    root = ET.fromstring(xml)
    if root.tag != "{" + MATHML + "}math" or not "".join(root.itertext()).strip():
        raise ValueError("Empty result")
    arity = {
        "mfrac": 2,
        "mroot": 2,
        "msup": 2,
        "msub": 2,
        "msubsup": 3,
        "mover": 2,
        "munder": 2,
        "munderover": 3,
    }
    for node in root.iter():
        tag = node.tag.rsplit("}", 1)[-1]
        if tag == "merror" or (tag == "mi" and re.search(r"\\[A-Za-z]+", node.text or "")):
            raise ValueError("Unsupported command")
        if tag in arity and len(node) != arity[tag]:
            raise ValueError("Incomplete expression")
        if tag in ("mfrac", "mroot", "msqrt") and any(
            not "".join(c.itertext()).strip() for c in node
        ):
            raise ValueError("Missing argument")
    return xml


def word_mime(xml: str, fallback: str = "") -> QMimeData:
    data = QMimeData()
    raw = (xml + "\0").encode("utf-16-le")
    for name in WORD_FORMATS:
        data.setData(f'application/x-qt-windows-mime;value="{name}"', raw)
    data.setData("application/mathml+xml", xml.encode("utf-8"))
    try:
        data.setText(unicode_math(xml))
    except ValueError:
        if not fallback:
            raise
        data.setText(fallback)
    return data


def math_preview(xml):
    import ziamath

    ziamath.config.svg2 = False
    return render_svg(ziamath.Math(xml, size=34).svg().encode("utf-8"))


class QuickFormulaDialog(QDialog):
    def __init__(self, language, parent=None):
        super().__init__(parent)
        self.t = lambda key: tr(language, key)
        self.setLayoutDirection(
            Qt.LayoutDirection.RightToLeft if language == "fa" else Qt.LayoutDirection.LeftToRight
        )
        self.setWindowTitle(self.t("quick_math"))
        self.resize(740, 570)
        self.xml = ""
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.refresh)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(10)

        def action(key, callback):
            b = QPushButton(self.t(key))
            b.setAutoDefault(False)
            b.clicked.connect(callback)
            return b

        def heading(key):
            row = QHBoxLayout()
            title = QLabel(self.t(key))
            title.setObjectName("section")
            row.addWidget(title)
            row.addStretch()
            layout.addLayout(row)
            return row

        def editor(key):
            edit = QPlainTextEdit()
            edit.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
            edit.setAccessibleName(self.t(key))
            edit.setStyleSheet('QPlainTextEdit {font: 12pt "Consolas"; padding: 8px;}')
            edit.setMinimumHeight(72)
            edit.setTabChangesFocus(True)
            layout.addWidget(edit, 1)
            return edit

        top = heading("quick_input")
        top.addWidget(action("quick_example", self.example))
        top.addWidget(action("quick_clear", self.clear))
        top.addWidget(action("quick_paste", self.paste))
        self.source = editor("quick_input")
        self.source.setPlaceholderText(r"frac{a+b}{c}    ·    x² + y² = z²    ·    \sqrt{x+1}")
        second = heading("quick_fixed")
        second.addWidget(action("quick_reset", self.repair))
        self.output = editor("quick_fixed")
        self.output.setPlaceholderText(self.t("quick_edit"))
        heading("quick_preview")
        self.preview = QLabel()
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setTextFormat(Qt.TextFormat.PlainText)
        self.preview.setWordWrap(True)
        self.preview.setMinimumHeight(110)
        self.preview.setStyleSheet(
            "background: white; color:#344963; border-radius:10px; padding:10px"
        )
        layout.addWidget(self.preview, 2)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setMinimumHeight(34)
        layout.addWidget(self.status)
        self.job = None
        self.linear = action("copy_linear", self.copy_linear)
        self.native = action("copy_native", lambda: self.native_transfer(False))
        self.insert = action("insert_native", lambda: self.native_transfer(True))
        tools = QHBoxLayout()
        for button in (self.linear, self.native, self.insert):
            tools.addWidget(button)
        layout.addLayout(tools)
        bottom = QHBoxLayout()
        bottom.addWidget(action("quick_close", self.reject))
        bottom.addStretch()
        self.latex = action("quick_latex", self.copy_latex)
        bottom.addWidget(self.latex)
        self.word = action("quick_copy", self.copy_word)
        self.word.setObjectName("primary")
        self.word.setToolTip("Ctrl+Enter")
        bottom.addWidget(self.word)
        layout.addLayout(bottom)
        self.shortcut = QShortcut(QKeySequence("Ctrl+Return"), self)
        self.shortcut.activated.connect(self.copy_word)
        self.source.textChanged.connect(self.repair)
        self.output.textChanged.connect(self.edited)
        self.repair()
        self.source.setFocus()

    def paste(self):
        text = QApplication.clipboard().text()
        if text.strip():
            self.source.setPlainText(text)
        else:
            self.status.setText(self.t("quick_empty_clip"))

    def clear(self):
        self.source.clear()
        self.repair()
        self.source.setFocus()

    def example(self):
        self.source.setPlainText(r"frac{-b\pm\sqrt{b²-4ac}}{2a}")

    def repair(self):
        raw = self.source.toPlainText().strip()
        try:
            fixed = fix_single(raw) if raw else ""
        except ValueError:
            fixed = ""
        self.output.blockSignals(True)
        self.output.setPlainText(fixed)
        self.output.blockSignals(False)
        self.edited()
        if raw and not fixed:
            self.status.setText(self.t("quick_too_long" if len(raw) > LIMIT else "quick_one"))

    def edited(self):
        self.timer.stop()
        self.xml = ""
        self.set_ready(False)
        ready = bool(self.output.toPlainText().strip())
        self.latex.setEnabled(ready)
        self.preview.setText(self.t("quick_wait" if ready else "quick_hint"))
        self.status.clear()
        if ready:
            self.timer.start(180)

    def refresh(self):
        self.timer.stop()
        self.xml = ""
        self.set_ready(False)
        try:
            xml = word_mathml(self.output.toPlainText().strip())
            pix = math_preview(xml)
            if pix.width() > self.width() - 80:
                pix = pix.scaledToWidth(
                    max(100, self.width() - 80), Qt.TransformationMode.SmoothTransformation
                )
        except Exception:
            self.preview.setText(self.t("no_preview"))
            self.status.setText(self.t("quick_invalid"))
            return
        self.xml = xml
        self.preview.setPixmap(pix)
        self.status.setText(self.t("quick_check"))
        self.set_ready(True)

    def set_ready(self, ready):
        self.word.setEnabled(ready)
        self.native.setEnabled(ready and sys.platform == "win32")
        self.insert.setEnabled(self.native.isEnabled())
        self.linear.setEnabled(False)
        if ready:
            with contextlib.suppress(ValueError):
                self.linear.setEnabled(bool(unicode_math(self.xml)))

    def copy_linear(self):
        if self.xml and self.linear.isEnabled():
            QApplication.clipboard().setText(unicode_math(self.xml))
            self.status.setText(self.t("linear_done"))

    def native_transfer(self, insert):
        if self.xml and self.job is None:
            self.status.setText(self.t("native_wait"))
            self.setEnabled(False)
            self.job = TaskWorker(transfer, self.output.toPlainText().strip(), insert)
            self.job.signals.completed.connect(self.transferred)
            self.job.signals.failed.connect(self.transfer_error)
            QThreadPool.globalInstance().start(self.job)

    def transferred(self, insert):
        self.job = None
        self.setEnabled(True)
        self.status.setText(self.t("native_inserted" if insert else "native_copied"))

    def transfer_error(self, details):
        self.job = None
        self.setEnabled(True)
        self.status.setText(self.t("native_error"))

    def copy_word(self):
        if self.timer.isActive():
            self.refresh()
        if not self.xml:
            return
        QApplication.clipboard().setMimeData(word_mime(self.xml, self.output.toPlainText().strip()))
        self.status.setText(self.t("quick_done"))

    def copy_latex(self):
        tex = self.output.toPlainText().strip()
        if tex:
            QApplication.clipboard().setText(tex)
            self.status.setText(self.t("quick_latex_done"))
