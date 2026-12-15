# MathFixer 2.6.0

Install Pandoc and run the following from the repository root with Python 3.12.

```sh
python -m pip install -e ".[gui,dev]"
python -m unittest discover -s tests
python tests/gui_smoke.py
```

The desktop regression in tests/test_desktop_26.py exercises examples/word-184.docx with and without a cached scan. Balanced mode selects 187 of 188 candidates. The remaining mismatched interval needs review because changing its closing delimiter can alter its meaning. Existing Word equations are counted separately. Explicit exclusions take priority. Safe mode, CLI and API defaults remain conservative. A valid preview cannot prove mathematical equivalence.

On Windows, run scripts/build_windows.ps1 and scripts/build_installer.ps1. Check the desktop and Start menu icons. Launch with a fresh profile and confirm English, then switch to Persian and relaunch. Open a disposable Word document. Paste a fraction into Quick formula, use Ctrl+Enter, paste in Word and edit its numerator. Check Insert in Word separately. These live operations require desktop Word, a visible document and the bundled Pandoc.

در حالت متعادل برنامهٔ دسکتاپ، ۱۸۷ مورد از ۱۸۸ مورد فایل نمونه انتخاب می‌شود. در یک مورد تغییر نوع پرانتز ممکن است معنای ریاضی را عوض کند. آن مورد را دستی بررسی کنید. برای کپی بومی، یک سند در Word ویندوز باز کنید.
