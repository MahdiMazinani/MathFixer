# MathFixer 2.3.0 verification

Tested locally on Linux with Python 3.12.16, Pandoc 3.1.11.1 and PySide6 6.12.1.
The comparison baseline was the main branch at `bb7c75d` (2.0.8).

| Check | Result |
| --- | --- |
| Python wheel installed outside the source path | 81 of 81 tests passed, including all 16 cases from the original review |
| GUI worker with Qt offscreen | Converted DOCX, preserved existing output, passed recovery checks |
| Persian Word fixture | 9 detected, 7 converted automatically, 2 left for review. Explicit approval converted all 9. Original input unchanged |
| LaTeX | Compiled the fraction example and the supplied multi-file paper with XeLaTeX |
| PDF comparison | Identical 32-page blank A4 documents passed at 96 dpi. Peak process RSS was 289.0 MiB on the baseline and 71.3 MiB on 2.3.0 |
| Lint | Ruff passed |
| Windows x64 ZIP | Assembled on Linux. Checked archive integrity and required files |

The memory measurement used separate processes and synthetic pages. Real-world
memory use varies with page dimensions, resolution and content. The academic
fixtures are authored test documents. They do not measure error rates on a
collection of real theses.

## Reproduce the functional checks

Install Pandoc, XeLaTeX and a compatible Python. From the repository root run

~~~bash
python -m pip install -e ".[dev,gui]"
ruff check .
python -m unittest discover -s tests -v
python tests/gui_smoke.py
mathfixer project-repair examples/paper/main.tex ../paper-23 --report --pdf
~~~

Set `QT_QPA_PLATFORM=offscreen` for headless Qt. Use an unused output folder.
For a wheel check, install the built wheel with its GUI extras in a clean
environment, clear PYTHONPATH and rerun the tests from the checkout.

## Remaining native checks

Windows and Microsoft Word were unavailable locally. The portable ZIP is
unsigned. Run the included Check-MathFixer.cmd on Windows x64, then open
the automatic and reviewed DOCX results in Word. Verify native equation editing,
paragraph direction, the table, footnote and footer. The Windows CI workflow
also exercises the portable launcher and the separate PyInstaller build.
The optional AI diagnostics test uses a simulated provider. No documents
were sent to a live AI service.
