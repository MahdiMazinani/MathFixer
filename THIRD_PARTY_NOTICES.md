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

Windows builds use the Pandoc executable from pypandoc-binary 1.17. Run the bundled executable with --version to identify the exact upstream version.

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

## Vazirmatn

The desktop UI includes the unmodified Vazirmatn variable font from
https://github.com/google/fonts/tree/main/ofl/vazirmatn.
Copyright 2015 The Vazirmatn Project Authors.
The SIL Open Font License 1.1 is included beside the font in mathfixer/resources/OFL.txt.
