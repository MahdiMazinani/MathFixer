"""Plain UnicodeMath and native Office Math for one reviewed formula."""

from __future__ import annotations

import os
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from lxml import etree

from .math_validation import compare_math
from .models import FormulaCandidate, FormulaKind
from .pandoc_backend import NS, W_NS, PandocBackend, _run_bounded


def unicode_math(xml: str) -> str:
    """Linear Word input. Refuse unknown layouts instead of losing their structure."""

    def read(node):
        kind = node.tag.split("}")[-1]
        if kind in {"mn", "mo", "mi"}:
            return (node.text or "").replace("\u2062", "").replace("\u2061", "⁡")
        if kind == "mtext":
            return '"' + (node.text or "").replace('"', r"\"") + '"'
        if kind == "mspace":
            return " "
        parts = [read(child) for child in node]
        joined = "".join(parts)
        if kind in {"math", "mrow", "mstyle", "mtd", "mpadded"}:
            return joined
        if kind == "mfrac":
            return f"({parts[0]})/({parts[1]})"
        if kind == "msqrt":
            return f"√({joined})"
        if kind == "mroot":
            return f"√({parts[1]}&{parts[0]})"
        if kind in {"msup", "msub", "msubsup", "mover", "munder", "munderover"}:
            base = parts[0]
            if kind == "mover" and parts[1] in {"¯", "→", "^", "ˆ", "~", "˙", "¨"}:
                return (
                    f"({base})"
                    + {"¯": "̅", "→": "⃗", "^": "̂", "ˆ": "̂", "~": "̃", "˙": "̇", "¨": "̈"}[parts[1]]
                )
            if len(base) > 1 and not base.isalpha():
                base = f"({base})"
            if kind in {"msup", "mover"}:
                return base + "^(" + parts[1] + ")"
            sub = base + "_(" + parts[1] + ")"
            return sub if len(parts) == 2 else sub + "^(" + parts[2] + ")"
        if kind == "mtr":
            return "&".join(parts)
        if kind == "mtable":
            return "■(" + "@".join(parts) + ")"
        if kind == "mfenced":
            return node.get("open", "(") + ",".join(parts) + node.get("close", ")")
        raise ValueError("Unsupported UnicodeMath layout")

    return read(ET.fromstring(xml))


def make_equation(path: Path, tex: str, *, backend=None, style=None):
    if not tex.strip() or len(tex) > 2048:
        raise ValueError("Invalid equation")
    item = FormulaCandidate(
        "word/document.xml", 0, 0, len(tex), tex, tex, FormulaKind.LATEX_INLINE, False, 1.0
    )
    converted, _ = (backend or PandocBackend()).convert_many([item])
    equation = converted.get(item.candidate_id)
    if equation is None or compare_math(tex, equation)[1]:
        raise ValueError("Word conversion failed validation")
    if style:
        style.apply(equation)
    root = etree.Element(f"{{{W_NS}}}document", nsmap=NS)
    body = etree.SubElement(root, f"{{{W_NS}}}body")
    etree.SubElement(body, f"{{{W_NS}}}p").append(equation)
    with ZipFile(path, "x") as archive:
        archive.writestr(
            "[Content_Types].xml",
            """<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
        <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
        <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
        </Types>""",
        )
        archive.writestr(
            "_rels/.rels",
            """<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
        <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
        </Relationships>""",
        )
        archive.writestr(
            "word/document.xml", etree.tostring(root, encoding="UTF-8", xml_declaration=True)
        )


# Only the fixed command and the action flag reach PowerShell. All math is in the DOCX.
WORD_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
$word = [Runtime.InteropServices.Marshal]::GetActiveObject('Word.Application')
if (!$word.Visible -or !$word.Documents.Count) { throw 'Open Word first' }
if ($insert) {
    $target = $word.Selection.Range.Duplicate
    if ($target.Start -ne $target.End -or $target.Document.ReadOnly) { throw 'Place the cursor in editable text' }
}
$tempDoc = $null
try {
    $m = [Type]::Missing
    $path = (Resolve-Path -LiteralPath 'equation.docx').Path
    $tempDoc = $word.Documents.Open($path,$false,$true,$false,$m,$m,$m,$m,$m,$m,$m,$false)
    if ($tempDoc.OMaths.Count -ne 1) { throw 'Expected one equation' }
    $source = $tempDoc.OMaths.Item(1).Range
    if ($insert) {
        $target.FormattedText = $source.FormattedText
        $target.Collapse(0)
        $target.Select()
    } else {
        $source.Copy()
    }
} finally {
    if ($null -ne $tempDoc) { $tempDoc.Close(0) }
}
"""


def transfer(tex, insert, style=None, *, progress=None):
    if os.name != "nt":
        raise RuntimeError("Requires desktop Word for Windows")
    shell = Path(os.environ["SYSTEMROOT"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    with TemporaryDirectory(prefix="MathFixer-") as work:
        make_equation(Path(work) / "equation.docx", tex, style=style)
        script = ("$insert=$true\n" if insert else "$insert=$false\n") + WORD_SCRIPT
        result = _run_bounded(
            [str(shell), "-NoProfile", "-NonInteractive", "-Command", script],
            timeout=30,
            cwd=Path(work),
        )
        if result.returncode:
            raise RuntimeError("Word could not transfer the equation")
    return insert
