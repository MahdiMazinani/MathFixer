"""Recognize clipboard and dropped formula representations without network access."""

from __future__ import annotations

import re

from PySide6.QtWidgets import QPlainTextEdit

WORD_FORMATS = ("MathML", "MathML Presentation")


def kind(text):
    if not text:
        return ""
    if "MathType!" in text or "MathType" in text[:512] and "<math" in text:
        return "MathType"
    if re.match(r"(?:<\?xml[^>]+>\s*)?<(?:\w+:)?math\b", text):
        return "MathML"
    if re.search(r"[\\$]|^(?:d?frac|sqrt)\s*[{0-9]", text):
        return "LaTeX"
    if re.search(r"[√∫∑±∈≤≥∞²³⁰-⁹₀-₉α-ωΑ-Ω]", text):
        return "UnicodeMath"
    return "Math"


def clean_export(value):
    if "MathType!" in value and not value.startswith("<"):
        value = "\n".join(
            line for line in value.splitlines() if not line.lstrip().startswith("%")
        ).strip()
    if value.startswith("<?xml"):
        value = re.sub(r"^<\?xml[^>]+\?>\s*", "", value)
    return re.sub(r"^(\$\$?|\\\[|\\\()?\s*\\displaystyle\b\s*", r"\1", value)


def math_clipboard(mime):
    for fmt in [
        "application/mathml+xml",
        *(f'application/x-qt-windows-mime;value="{n}"' for n in WORD_FORMATS),
    ]:
        if mime.hasFormat(fmt):
            data = bytes(mime.data(fmt))
            if len(data) > 65536:
                continue
            try:
                encoding = "utf-16-le" if b"\x00" in data[:16] else "utf-8"
                result = data.decode(encoding).strip("\ufeff\x00 \r\n")
                if kind(result) in {"MathML", "MathType"}:
                    return result
            except UnicodeError:
                continue
    return ""


class FormulaEdit(QPlainTextEdit):
    def canInsertFromMimeData(self, mime):
        return bool(math_clipboard(mime)) or (
            not mime.hasUrls() and super().canInsertFromMimeData(mime)
        )

    def insertFromMimeData(self, mime):
        xml = math_clipboard(mime)
        if xml:
            self.insertPlainText(xml)
            return
        if not mime.hasUrls():
            super().insertFromMimeData(mime)
