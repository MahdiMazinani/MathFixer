# MathFixer 2.6.0

## Start with version 2.6

English is the default on first launch. Choose Persian in the language menu. In Balanced mode the desktop app automatically selects standalone formulas that pass syntax and preview checks. Use Safe mode for conservative detection. Check any remaining ambiguous delimiters before conversion.

Press Ctrl+Shift+M and paste LaTeX, UnicodeMath, MathML or a MathType text export. Check the preview and edit the expression as needed. Image input has been removed.

Open a document in desktop Word for Windows. Use Native Word copy (Ctrl+Enter) and paste with Ctrl+V, or use Insert in Word at an empty selection. Both actions need Pandoc, included in Windows builds. More formats offers LaTeX and UnicodeMath.

Use Equation style to choose an installed math font, point size and color for new equations. Word controls final font support and spacing. In review, edit one row, apply the edit to similar rows, confirm the count and check before saving. Only visible rows with the same normalized math and risk level are eligible. Failed, ambiguous and independently edited rows are skipped.

Use More to compare the selected Word file with its result, or Compare files to choose two Word or PDF files. The local gallery contains full-page images. Keep it private. Word rendering requires Word or LibreOffice, and DOCM requires Word. Daily GitHub checks are opt-in. The app sends no document data during the version check and installs nothing automatically.

Extract the full Windows ZIP. Keep the _internal directory beside MathFixer.exe. The optional embedded Python package uses runtime instead. Search the review list by formula, context, position or format. Use Keep original to exclude an item, then regenerate from the original file. Approve identical visible rows selects only matching proposals with the same risk. High-risk rows require individual review. For a Python installation, install the GUI extra and Pandoc as described below.

1. Add examples/academic-fa.docx and choose **Scan only**. Scanning writes no output.
2. Double-click a row to inspect the location, context, reason and locally typeset preview. Edit the expression in the lower editor. Fonts and spacing can differ in Office Math.
3. Check the desired Word or TEX changes, save, then **Apply selected changes**. Selection is per document. Unreviewed documents in the queue use automatic items only. The academic example has seven automatic items and two that require approval.
4. **Scan and repair** is the direct route. Inferred equations and ambiguous repairs stay unchanged without approval. **Cancel processing** stops queued work and interrupts local converters. Already published files remain. A pending provider request may take until its timeout to return.
5. Under **Settings** choose project mode, JSON template rules, Word export or opt-in AI diagnostics. Project copying is off at startup. Add only the main file and choose a separate empty destination outside the source project.
6. In single-file mode, included chapters receive diagnostics but are left unchanged. Try project mode on examples/paper/main.tex. PDF generation for this example requires XeLaTeX.

**Validation scope.** Review scientific meaning and final typography. The engine checks package preservation and surrounding text. The TEX scanner recognizes common math environments and leaves unsupported constructs for manual review.
