"""Recognize clipboard and dropped formula representations without network access."""

from __future__ import annotations

import re
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, Signal
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QPlainTextEdit

from .formula_ocr import IMAGE_SUFFIXES, MAX_PIXELS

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


def image_source(mime):
    if mime.hasUrls():
        urls = mime.urls()
        if len(urls) == 1 and urls[0].isLocalFile():
            path = Path(urls[0].toLocalFile())
            if path.suffix.lower() in IMAGE_SUFFIXES:
                return path
    if mime.hasImage():
        img = mime.imageData()
        if isinstance(img, QImage):
            if img.width() * img.height() > MAX_PIXELS:
                return b""
            png = QBuffer()
            png.open(QIODevice.OpenModeFlag.WriteOnly)
            img.save(png, "PNG")
            return bytes(png.data())
    return None


class FormulaEdit(QPlainTextEdit):
    image = Signal(object)

    def canInsertFromMimeData(self, mime):
        return (
            mime.hasImage()
            or mime.hasUrls()
            or bool(math_clipboard(mime))
            or super().canInsertFromMimeData(mime)
        )

    def insertFromMimeData(self, mime):
        xml = math_clipboard(mime)
        if xml:
            self.insertPlainText(xml)
            return
        photo = image_source(mime)
        if photo is not None:
            self.image.emit(photo)
        elif not mime.hasUrls():
            super().insertFromMimeData(mime)
