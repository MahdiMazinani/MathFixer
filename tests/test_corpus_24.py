"""Reproducible, generated QA corpus. Each row has an independent expectation."""

import shutil
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile

from lxml import etree
from smoke_document import CONTENT_TYPES, RELS

from mathfixer import repair, scan
from mathfixer.docx_engine import NS


def cases():
    for n in range(1, 31):
        for tex in (
            f"x+{n}",
            f"y={n}-a",
            rf"\frac{{x}}{{{n}}}",
            rf"\sqrt{{x+{n}}}",
            f"a_{{{n}}}",
            f"b^{{{n}}}",
            rf"x\in[0,{n})",
            rf"\sin({n}x)",
            rf"{n}\pi r^2",
            rf"x^2+{n}x=0",
        ):
            a, b = [("$", "$"), ("$$", "$$"), (r"\(", r"\)"), (r"\[", r"\]")][n % 4]
            yield "standard", a + tex + b, tex, "auto"
    for n in range(1, 26):
        for src, dst in (
            (f"$frac{{{n}}}{{x}}$", rf"\frac{{{n}}}{{x}}"),
            (f"$sqrt{{{n}}}$", rf"\sqrt{{{n}}}"),
            (f"$x^{n}+1", f"x^{n}+1"),
            (f"$x+({n}$", f"x+({n})"),
            (rf"$\frac{{{n}}}{{y$", rf"\frac{{{n}}}{{y}}"),
            (rf"\(x={n}", f"x={n}"),
            (rf"\[a_{n}=x", f"a_{n}=x"),
            (f"$binom{{{n}}}{{2}}$", rf"\binom{{{n}}}{{2}}"),
        ):
            yield "damaged", src, dst, "review"
    for n in range(1, 26):
        for tex in (
            rf"\sum_{{i=1}}^{{{n}}}i^2",
            rf"\int_0^{{{n}}}x^2\,dx",
            rf"\begin{{pmatrix}}1&{n}\\0&1\end{{pmatrix}}",
            rf"\frac{{x+{n}}}{{1+\frac{{1}}{{x}}}}",
            rf"\lim_{{x\to {n}}} f(x)",
            rf"\prod_{{i=1}}^{{{n}}}a_i",
        ):
            yield "advanced", "$" + tex + "$", tex, "auto"
    for n in range(1, 26):
        fa = str(n).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))
        for sentence in (
            "رابطهٔ @ برقرار است.",
            "مقدار «@» را می‌نویسیم.",
            "مدل A و مقدار @، فصل دوم",
            "گام " + fa + "؛ @ درست است؟",
            "می‌دانیم \u200e@\u200e.",
            "در سال ۱۴۰۵ (@) گزارش شد.",
        ):
            tex = "x=" + fa if "گام" in sentence else "x=" + str(n)
            yield "persian", sentence.replace("@", "$" + tex + "$"), tex, "auto"
    for n in range(1, 16):
        money, more, high = ("$" + str(i) for i in (n, n + 1, n + 4))
        for value in (
            f"Budget {money} to {more}.",
            f"قیمت از {money} تا {high} تغییر کرد.",
            "USD " + chr(92) + money + ".00",
            f"https://example.org/a?id={n}",
            f"notes_{n}.docx",
            f"SELECT name FROM files WHERE id={n}",
            f"تاریخ ۱۴۰۴/۰۱/{n:02}",
            f"Code <code>$x={n}$</code>",
            chr(96) + f"$a={n}$" + chr(96),
            f"Chapter {n}: fraction and square root",
        ):
            yield "negative", value, None, "keep"
    for n in range(1, 51):
        yield "word", f"Before $u={n}$ after", f"u={n}", "auto"


def paragraph(text, style=-1):
    if style < 0:
        return "<w:p><w:r><w:t>" + escape(text) + "</w:t></w:r></w:p>"
    runs = (
        "<w:r><w:t>Before $u</w:t></w:r>"
        + [
            "",
            '<w:proofErr w:type="spellStart"/>',
            "<w:r><w:lastRenderedPageBreak/></w:r>",
            "",
            "",
        ][style % 5]
    )
    runs += "<w:r><w:rPr><w:b/></w:rPr><w:t>" + escape(text[9:]) + "</w:t></w:r>"
    if style % 5 == 1:
        runs += '<w:proofErr w:type="spellEnd"/>'
    if style % 5 == 3:
        runs = (
            f'<w:bookmarkStart w:id="{style}" w:name="entry{style}"/>'
            + runs
            + f'<w:bookmarkEnd w:id="{style}"/>'
        )
    line = "<w:p>" + runs + "</w:p>"
    if style % 5 == 4:
        line = (
            '<w:tbl><w:tblGrid><w:gridCol w:w="7000"/></w:tblGrid><w:tr><w:tc>'
            + line
            + "</w:tc></w:tr></w:tbl>"
        )
    return line


def write_doc(path, body):
    with ZipFile(path, "w", ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", CONTENT_TYPES)
        z.writestr("_rels/.rels", RELS)
        z.writestr(
            "word/document.xml",
            f'<w:document xmlns:w="{NS["w"]}"><w:body>{body}<w:sectPr/></w:body></w:document>',
        )


class Corpus(unittest.TestCase):
    @unittest.skipUnless(shutil.which("pandoc"), "Requires Pandoc")
    def test_1000(self):
        rows = list(cases())
        self.assertEqual(len(set(x[1] for x in rows)), 1000)
        self.assertEqual(
            Counter(x[0] for x in rows),
            dict(standard=300, damaged=200, advanced=150, persian=150, negative=150, word=50),
        )
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder, "test.docx")
            target = Path(folder, "after.docx")
            write_doc(
                source,
                "".join(
                    paragraph(text, i if category == "word" else -1)
                    for i, (category, text, _, _) in enumerate(rows)
                ),
            )
            result = scan(source)
            found = {c.paragraph_index: c for c in result.candidates}
            errors = []
            for i, (_, text, expected, state) in enumerate(rows):
                c = found.get(i)
                if (c.normalized if c else None) != expected or (
                    c and c.enabled != (state == "auto")
                ):
                    errors.append((text, expected, c.normalized if c else None))
            self.assertFalse(errors, repr(errors[:6]))
            self.assertEqual(len(result.candidates), 850)
            report = repair(source, target)
            self.assertEqual(
                report.converted,
                650,
                [(c.source, c.detail) for c in report.candidates if c.detail][:5],
            )
            self.assertTrue(report.validation["valid"])
            with ZipFile(target) as z:
                doc = etree.fromstring(z.read("word/document.xml"))
                for p, (_, text, _, state) in zip(
                    doc.xpath(".//w:p", namespaces=NS), rows, strict=True
                ):
                    self.assertEqual(
                        len(p.xpath(".//m:oMath", namespaces=NS)), int(state == "auto"), text
                    )
                    if state != "auto":
                        self.assertEqual("".join(p.xpath(".//w:t/text()", namespaces=NS)), text)
            print(
                "QA corpus: 850/850 detected, 0/150 false positives, 650 automatic, 200 pending, 350 preserved"
            )
