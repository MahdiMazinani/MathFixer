"""Optional per-run formatting, applied only to newly generated math."""

from __future__ import annotations

import re
from dataclasses import dataclass

from lxml import etree

from .pandoc_backend import M_NS, W_NS


@dataclass(frozen=True)
class EquationStyle:
    font: str = "Cambria Math"
    points: int = 12
    color: str = "#000000"

    def __post_init__(self):
        if not re.fullmatch(r"[\w .()+-]{1,80}", self.font) or not self.font.strip():
            raise ValueError("Invalid font")
        if not 6 <= self.points <= 96 or not re.fullmatch("#[0-9A-Fa-f]{6}", self.color):
            raise ValueError("Invalid equation style")

    def apply(self, native):
        w = "{" + W_NS + "}"
        for run in native.iter("{" + M_NS + "}r"):
            props = run.find(w + "rPr")
            if props is None:
                props = etree.Element(w + "rPr")
                run.insert(1 if run.find("{" + M_NS + "}rPr") is not None else 0, props)
            for tag in ("rFonts", "sz", "szCs", "color"):
                for el in props.findall(w + tag):
                    props.remove(el)
            fonts = etree.Element(w + "rFonts")
            for key in ("ascii", "hAnsi", "cs", "eastAsia"):
                fonts.set(w + key, self.font)
            props.insert(0, fonts)
            for tag, value in (
                ("color", self.color[1:].upper()),
                ("sz", str(self.points * 2)),
                ("szCs", str(self.points * 2)),
            ):
                etree.SubElement(props, w + tag, {w + "val": value})

    def mathml(self, xml):
        root = etree.fromstring(xml.encode())
        root.set("mathcolor", self.color)
        root.set("mathsize", f"{self.points}pt")
        root.set("fontfamily", self.font)
        return etree.tostring(root, encoding="unicode")
