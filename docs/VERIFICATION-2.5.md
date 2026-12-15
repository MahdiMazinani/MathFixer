# MathFixer 2.5

The Windows installer and PyInstaller portable folder include Pandoc and the four local OCR assets. Keep the entire folder together. The separate minimal embedded Python build supports text input only. Windows builds require Python 3.12. To run from source with image recognition, install Pandoc and run these commands from the repository root.

~~~shell
python -m pip install -e ".[gui,ocr,dev]"
python scripts/prepare_ocr.py
python -m unittest discover -s tests
python tests/gui_smoke.py
mathfixer-gui
~~~

Model setup downloads about 179 MB once from RapidAI on GitHub and checks each SHA-256. The default directory is ~/.mathfixer/formula_models. For a source install, MATHFIXER_MODELS can point at an offline copy. Inference never requests a model download. Check small letters, signs and indices manually. The app does not extract every image from DOCX or decode binary MathType MTEF. Use a single cropped screenshot, MathML or a MathType TeX export. History is session-only. Clearing it has no effect on the Windows clipboard or an open editor.

## Verification

- Windows CI checks native clipboard format registration, non-XML text, the packaged recognition engine and conversion with both portable and installed executables. It checks the Word script syntax and explicitly logs a skip for live automation when Office is absent.
- On a disposable Windows desktop with Word and Pandoc installed, run python tests/windows_word_smoke.py --disposable-desktop. This replaces the clipboard. It creates a separate Word instance and checks that two editable equations appear after insertion and paste, the number survives and the sample remains one page. Record the printed Office build. This test injects an isolated instance. Separately check attachment to a running instance through the GUI.
- Repeat on Windows 10 and 11 with the target Office builds. Open a scratch DOCX, position the caret and test both native actions. With selected text or a read-only document, insertion should fail without changing text. Test Undo and save a copy. Reopen it and edit a numerator. Verify plain text, UnicodeMath and LaTeX independently.
- For a real thesis, work on an authorized local copy. Review formula numbers, SEQ and REF fields, bookmarks, headers, footnotes, tables, RTL line breaks and pagination. Use one PDF engine for both files. Check each highlighted page and any page-count mismatch. A pixel comparison cannot prove mathematical equivalence. Generated reports include page images and local paths.
- The two included DOCX fixtures are synthetic. Neither those fixtures nor the Windows CI clipboard check establish compatibility with every Word build or real thesis template.

## نصب از کد منبع

برای استفاده از تصویر در اجرای پایتون، Python 3.12 و Pandoc نصب کنید و فرمان‌های بالا را اجرا کنید. در نسخهٔ کامل ویندوز مدل همراه برنامه است. اجرای اول تشخیص تصویر ممکن است چند ثانیه طول بکشد. مدل برای یک فرمول چاپی در هر تصویر طراحی شده است. در آزمون پایان‌نامه، شماره و ارجاع فرمول‌ها، پاورقی‌ها، جدول‌ها و تغییر صفحه‌بندی را در نسخه‌ای جداگانه بررسی کنید. گزارش تصویری شامل محتوای سند است.
