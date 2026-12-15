import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from lxml import etree

from mathfixer.pandoc_backend import NS
from mathfixer.word_transfer import make_equation, unicode_math


class WordTransferTests(unittest.TestCase):
    def test_linear(self):
        for xml, answer in [
            ("<mroot><mi>x</mi><mn>3</mn></mroot>", "√(3&x)"),
            ("<msubsup><mi>a</mi><mi>i</mi><mn>2</mn></msubsup>", "a_(i)^(2)"),
            ("<mtable><mtr><mtd><mi>a</mi></mtd><mtd><mi>b</mi></mtd></mtr></mtable>", "■(a&b)"),
        ]:
            self.assertEqual(unicode_math(xml), answer)
        with self.assertRaises(ValueError):
            unicode_math("<unknown/>")

    @unittest.skipUnless(shutil.which("pandoc"), "requires Pandoc")
    def test_quadratic(self):
        with TemporaryDirectory() as work:
            path = Path(work) / "equation.docx"
            make_equation(path, r"\frac{-b\pm\sqrt{b^{2}-4ac}}{2a}")
            with ZipFile(path) as archive:
                root = etree.fromstring(archive.read("word/document.xml"))
                for tag in ("oMath", "f", "rad", "sSup"):
                    self.assertEqual(len(root.findall(".//m:" + tag, NS)), 1)
                self.assertIn("±", "".join(root.itertext()))
