"""Run from the checkout using python tests/bench_documents.py."""

import tempfile
import time
from pathlib import Path

from test_corpus_24 import paragraph, write_doc

from mathfixer import repair
from mathfixer.pandoc_backend import PandocBackend

with tempfile.TemporaryDirectory() as directory:
    for count in (100, 250, 500):
        src = Path(directory, f"{count}.docx")
        dst = src.with_suffix(".out.docx")
        pages = []
        for i in range(count):
            lines = [paragraph("بخش " + str(i + 1) + "، داده‌های آزمایشی برای بررسی فرمول‌ها.")]
            for j in range(10):
                lines.append(
                    paragraph(
                        r"رابطهٔ $x_{" + str(j) + r"}=\frac{a}{b}+" + str(i % 50) + "$ برقرار است."
                    )
                )
            pages.append("".join(lines))
        write_doc(src, '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'.join(pages))
        PandocBackend._recent.clear()
        start = time.perf_counter()
        report = repair(src, dst, pandoc_total_timeout=120)
        assert report.converted == 10 * count and report.validation["valid"]
        print(
            f"{count} pages / {report.converted} equations / {time.perf_counter() - start:.3f}s",
            flush=True,
        )
