import shutil
import unittest
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from lxml import etree

from mathfixer.conversion_service import convert_word_task, scan_any_document
from mathfixer.docx_engine import NS
from mathfixer.models import DetectionMode

SAMPLE = Path(__file__).resolve().parents[1] / "examples/word-184.docx"


class ScriptFences(unittest.TestCase):
    def test_split_fence_and_changed_operands(self):
        from mathfixer.math_validation import compare_math

        node = etree.fromstring(f"""<m:oMath xmlns:m="{NS["m"]}">
            <m:r><m:t>(a+[b]</m:t></m:r>
            <m:sSup><m:e><m:r><m:t>)</m:t></m:r></m:e>
            <m:sup><m:r><m:t>3</m:t></m:r></m:sup></m:sSup></m:oMath>""")
        self.assertEqual(compare_math("(a+[b])^3", node), ("structure", ""))
        for tex in ("(a+[b])^4", "(a-[b])^3", "(a+[c])^3", "(a+[b]]^3", "(a+[b]^3)"):
            self.assertTrue(compare_math(tex, node)[1], tex)


@unittest.skipUnless(
    find_spec("latex2mathml") and shutil.which("pandoc"), "GUI and Pandoc required"
)
class DesktopConversion(unittest.TestCase):
    def test_preview_approval(self):
        scan = scan_any_document(SAMPLE, mode=DetectionMode.BALANCED)
        pending = [c.source for c in scan.report.candidates if not c.enabled]
        self.assertEqual(pending, [r"$\left(x+1\right]$"])
        with TemporaryDirectory() as work:
            for i, previous in enumerate((None, scan)):
                output = Path(work) / f"out{i}.docx"
                report, _ = convert_word_task(SAMPLE, output, previous_scan=previous)
                self.assertEqual((report.detected, report.converted, report.skipped), (188, 187, 1))
                self.assertTrue(report.validation["valid"])
                with ZipFile(output) as doc:
                    root = etree.fromstring(doc.read("word/document.xml"))
                    self.assertIn(pending[0], "".join(root.xpath("//w:t/text()", namespaces=NS)))
            report, _ = convert_word_task(
                SAMPLE, Path(work) / "none.docx", previous_scan=scan, enabled_candidate_ids=set()
            )
            self.assertEqual(report.converted, 0)

    def test_uncertain_inputs(self):
        from mathfixer.detector import detect_formulas
        from mathfixer.formula_check import preview_ready

        for text in (
            "x = 2",
            "Budget $10 to $20.",
            "x = price + 4",
            r"$\left(x+1\right]$",
            r"\unknown{x} + x^2",
            "x = a_file.docx",
        ):
            for c in detect_formulas(text, part="p", paragraph_index=1):
                self.assertFalse(preview_ready(c), text)
        safe = scan_any_document(SAMPLE, mode=DetectionMode.SAFE)
        self.assertTrue(any(not c.enabled for c in safe.report.candidates))
