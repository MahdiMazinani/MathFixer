# MathFixer 2.4 verification

## Windows

The PyInstaller build now keeps Qt, Python, data and Pandoc in the installed
folder. Keep the executable and _internal together. The old one-file installer
is still the public release until a new release is published. Installing the
new build or extracting it into a fresh folder is necessary for the new startup path.

On the development branch the Windows CI job downloads the hash-checked
2.3 portable ZIP and polls for the first visible MathFixer window on the same
runner. The first pair includes cold disk effects. Two additional pairs test
repeat launches. Search the frozen-exe-smoke log for WINDOW_MS. These are
window visibility times. They exclude installation, Pandoc readiness and opening
a document. Each trial closes its own window. The final checks run a conversion
from both the folder and the installed copy.

## What to check

Open examples/word-184.docx in balanced mode. Row 145 should keep both prices
and convert only the final equation. Row 167 should propose a fraction and
keep the input until approval. Rows can contain multiple equations. Check
the header, footer, footnote, endnote, comment and existing native fractions.

Input labels describe markup. Markdown and delimited TeX cover clipboard text
from chat clients and editors. Plain Unicode covers some PDF and Docs copies.
Wiki math and a subset of Presentation MathML (rows, identifiers, numbers,
operators, fractions, roots and scripts) require review. The program does not
identify a particular chat provider, recover images, or read proprietary MathType
OLE data. Word must expose text for it to be scanned.

Structural checks compare normalized TeX to Pandoc Office Math before insertion.
Supported constructs use ordered operands, fractions, square roots, scripts,
signs and fences. Partial coverage includes simple bounds and matrix dimensions.
Reports distinguish structural from partial checks. Unsupported constructs can
escape checks. Neither mode proves mathematical equivalence. Suspect output
is skipped with a warning. A statement about document validity concerns the
package, not the mathematical truth of every equation.

## Repeatable checks

Run these commands from the checkout with Pandoc available and GUI extras installed.

~~~sh
python -m unittest discover -s tests -v
python tests/gui_smoke.py
python tests/bench_documents.py
~~~

The synthetic corpus has 300 standard, 200 damaged, 150 advanced, 150 Persian,
150 negative and 50 Word-layout cases. Each is a distinct input, with repeated
patterns and different parameters. The suite asserts 850 detections, 650 native
conversions, 200 pending reviews and preservation of the 350 untreated inputs.
This controlled corpus cannot estimate the error rate on real theses.

The benchmark constructs explicit page breaks with ten equations per page.
Each size starts with an empty cross-document formula cache. Within a document
there are 500 distinct expressions. Runtime depends on content and hardware.
Unchanged ZIP members are copied in chunks. Story XML is still parsed in memory.
The process keeps up to 512 small converted fragments in RAM. Closing the
application clears this cache. Explicit GUI scans reuse up to 32 MiB of story
data after rechecking the input. Time remaining is a rough per-task estimate.
