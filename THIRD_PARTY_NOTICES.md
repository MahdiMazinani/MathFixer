# Third-party notices

## Pandoc

MathFixer can bundle the unmodified Pandoc command-line executable and invokes it
as a separate subprocess for isolated formula conversion.

- Project: Pandoc — universal markup converter
- Copyright: John MacFarlane and Pandoc contributors
- License: GNU General Public License, version 2 or later, with additional
  third-party notices listed by the Pandoc project
- Official source and releases: https://github.com/jgm/pandoc
- License text: https://github.com/jgm/pandoc/blob/main/COPYING.md
- Copyright and component notices: https://github.com/jgm/pandoc/blob/main/COPYRIGHT

The exact Pandoc version in a Windows executable is the version reported by
`pandoc --version` on the machine that ran `scripts/build_windows.ps1`.

MathFixer's own source remains under its stated license. Anyone distributing a
binary that contains Pandoc is responsible for satisfying Pandoc's GPL source,
notice, and license requirements for the exact bundled version.

## PySide6 Essentials / Qt

The desktop interface uses PySide6 Essentials and Qt under their respective
open-source licensing terms. Distributors must preserve the notices and comply
with the applicable LGPL/GPL option for the exact bundled version.

- Project and licensing: https://doc.qt.io/qtforpython-6/licenses.html

## lxml, Pillow, pypdf and pypdfium2/PDFium

MathFixer uses lxml for OOXML processing, Pillow for image operations, pypdf for
PDF structure validation, and pypdfium2/PDFium for sandboxable page rendering.
All projects retain their own copyright and license notices. Binary distributors
must preserve the notices for the exact bundled versions.

- lxml: https://github.com/lxml/lxml
- Pillow: https://github.com/python-pillow/Pillow
- pypdf: https://github.com/py-pdf/pypdf
- pypdfium2 and PDFium notices: https://github.com/pypdfium2-team/pypdfium2

## Preview and embeddable distribution

The equation preview uses ZiaMath, ZiaFont and latex2mathml. The Windows folder
distribution also includes the CPython embeddable runtime and the Pandoc executable
from the pypandoc-binary distribution. Component metadata, bundled fonts, licenses
and the Pandoc copyright file are retained under runtime. The launcher source is
in scripts/portable_launcher.c. See docs/PORTABLE.md for exact package versions.

- https://pypi.org/project/ziamath/
- https://pypi.org/project/ziafont/
- https://pypi.org/project/latex2mathml/
- https://pypi.org/project/pypandoc-binary/
- https://www.python.org/downloads/release/python-31210/

## Local formula recognition

The desktop bundle uses RapidLaTeXOCR 0.0.9 and the model assets from
https://github.com/RapidAI/RapidLaTeXOCR/releases/tag/v0.0.0
based on https://github.com/lukas-blecher/LaTeX-OCR.
Runtime dependencies include ONNX Runtime, NumPy, OpenCV, Hugging Face
Tokenizers, PyYAML, Requests, tqdm and chardet.

MIT License

Copyright (c) 2023 RapidAI

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

## Vazirmatn

The desktop UI includes the unmodified Vazirmatn variable font from
https://github.com/google/fonts/tree/main/ofl/vazirmatn.
Copyright 2015 The Vazirmatn Project Authors.
The SIL Open Font License 1.1 is included beside the font in mathfixer/resources/OFL.txt.
