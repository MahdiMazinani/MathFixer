# MathFixer 2.5.0

## Start with version 2.5

Use Quick formula (Ctrl+Shift+M) to paste text, MathML, a MathType text export or a screenshot of a single typeset formula. Drop an image file or use Win+Shift+S and paste with Ctrl+V in the first box. Recognition runs locally. Check every symbol against the image and edit the proposed LaTeX. The last 15 copied or inserted formulas stay in memory until you clear history or exit.

For an editable equation, open the target document in desktop Word for Windows. Put the cursor in editable text without selecting anything and choose Insert in Word. The document stays unsaved. Native Word copy uses Word itself to copy an equation. Both native actions require desktop Word and Pandoc. Copy for Word (Ctrl+Enter) offers Presentation MathML with a linear text fallback. For plain text, press Alt+= in Word, select UnicodeMath or LaTeX matching the copy button, paste and select Professional.

Use Equation style to choose an installed math font, point size and color for new equations. Word controls final font support and spacing. In review, edit one row, apply the edit to similar rows, confirm the count and check before saving. Only visible rows with the same normalized math and risk level are eligible. Failed, ambiguous and independently edited rows are skipped.

Under Advanced tools, compare a selected Word file with its result, or choose two Word or PDF files. The local gallery contains full-page images. Keep it private. Word rendering requires Word or LibreOffice, and DOCM requires Word. Daily GitHub checks are opt-in. The app sends no document data during the version check and installs nothing automatically.

Extract the full Windows ZIP. Keep the _internal directory beside MathFixer.exe. The optional embedded Python package uses runtime instead. Search the review list by formula, context, position or format. Use Keep original to exclude an item, then regenerate from the original file. Approve identical visible rows selects only matching proposals with the same risk. High-risk rows require individual review. For a Python installation, install the GUI extra and Pandoc as described below.

1. Add examples/academic-fa.docx and choose **Scan only**. Scanning writes no output.
2. Double-click a row to inspect the location, context, reason and locally typeset preview. Edit the expression in the lower editor. Fonts and spacing can differ in Office Math.
3. Check the desired Word or TEX changes, save, then **Apply selected changes**. Selection is per document. Unreviewed documents in the queue use automatic items only. The academic example has seven automatic items and two that require approval.
4. **Scan & repair files** is the direct route. Inferred equations and ambiguous repairs stay unchanged without approval. **Cancel processing** stops queued work and interrupts local converters. Already published files remain. A pending provider request may take until its timeout to return.
5. Under **Advanced tools** choose project mode, JSON template rules, PDF comparison, Word export or opt-in AI diagnostics. Project copying is off at startup. Add only the main file and choose a separate empty destination outside the source project.
6. In single-file mode, included chapters receive diagnostics but are left unchanged. Try project mode on examples/paper/main.tex. PDF generation for this example requires XeLaTeX.

**Validation scope.** Review scientific meaning and final typography. The engine checks package preservation and surrounding text. The TEX scanner recognizes common math environments and leaves unsupported constructs for manual review.
